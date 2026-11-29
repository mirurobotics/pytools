import json
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

from pytools.services.pytestcov.pytestcov import (
    CoverageError,
    Min,
    ModuleCoverage,
    Skip,
    Threshold,
    _coverage_under,
    _FileCoverage,
    _parse_report,
    _read_threshold,
    measure,
    write_threshold,
)

type Call = tuple[list[str], dict[str, object]]

_REPORT_FLAG: Final = "--cov-report=json:"


def test_measure_reports_each_covgate_module(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    src = tmp_path / "src"
    _write_covgate(src, "0\n")
    _write_covgate(src / "app", "90\n")
    _write_covgate(src / "app" / "nested", "80\n")
    _write_covgate(src / "b", "50\n")
    report = _report(
        {
            "src/main.py": {"num_statements": 4, "covered_lines": 4},
            "src/app/a.py": {"num_statements": 3, "covered_lines": 2},
            "src/app/nested/b.py": {"num_statements": 3, "covered_lines": 1},
        }
    )
    _fake_pytest(monkeypatch, 0, report)
    assert measure(tmp_path) == [
        ModuleCoverage("src", src / ".covgate", Skip(), 70.0),
        ModuleCoverage("app", src / "app" / ".covgate", Min(90.0), 50.0),
        ModuleCoverage(
            str(Path("app", "nested")),
            src / "app" / "nested" / ".covgate",
            Min(80.0),
            33.33,
        ),
        ModuleCoverage("b", src / "b" / ".covgate", Min(50.0), None),
    ]


def test_measure_runs_pytest_with_coverage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _write_covgate(tmp_path / "src", "90\n")
    calls = _fake_pytest(monkeypatch, 0, _report({}))
    measure(tmp_path)
    command = [sys.executable, "-m", "pytest", "--cov=src", "--cov-fail-under=0"]
    assert calls == [(command, {"cwd": tmp_path, "check": False})]


def test_measure_fails_without_covgate_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("")
    calls = _fake_pytest(monkeypatch, 0, _report({}))
    with pytest.raises(CoverageError):
        measure(tmp_path)
    assert calls == []


def test_measure_fails_on_bad_threshold_before_pytest(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _write_covgate(tmp_path / "src", "abc\n")
    calls = _fake_pytest(monkeypatch, 0, _report({}))
    with pytest.raises(CoverageError):
        measure(tmp_path)
    assert calls == []


def test_measure_fails_when_pytest_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _write_covgate(tmp_path / "src", "90\n")
    _fake_pytest(monkeypatch, 1, _report({}))
    with pytest.raises(CoverageError):
        measure(tmp_path)


def _fake_pytest(
    monkeypatch: pytest.MonkeyPatch, returncode: int, report: str
) -> list[Call]:
    calls: list[Call] = []

    def fake_run(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        report_arg = next(arg for arg in command if arg.startswith(_REPORT_FLAG))
        Path(report_arg.removeprefix(_REPORT_FLAG)).write_text(report)
        calls.append(([arg for arg in command if arg != report_arg], kwargs))
        return subprocess.CompletedProcess(command, returncode)

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        pytest.param("93.33\n", Min(93.33), id="minimum"),
        pytest.param("100\n", Min(100.0), id="maximum"),
        pytest.param("0\n", Skip(), id="zero skips"),
        pytest.param("  85 \nignored\n", Min(85.0), id="padded"),
    ],
)
def test_read_threshold_parses_first_line(
    tmp_path: Path, content: str, expected: Threshold
) -> None:
    assert _read_threshold(_write_covgate(tmp_path, content)) == expected


@pytest.mark.parametrize("content", ["abc\n", "", "NaN\n", "inf\n", "-1\n", "100.01\n"])
def test_read_threshold_fails_on_invalid_content(tmp_path: Path, content: str) -> None:
    covgate_file = _write_covgate(tmp_path, content)
    with pytest.raises(CoverageError):
        _read_threshold(covgate_file)


def _write_covgate(directory: Path, content: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    covgate_file = directory / ".covgate"
    covgate_file.write_text(content)
    return covgate_file


def test_read_threshold_fails_when_file_is_missing(tmp_path: Path) -> None:
    with pytest.raises(CoverageError):
        _read_threshold(tmp_path / ".covgate")


def test_parse_report_reads_line_and_branch_counts(tmp_path: Path) -> None:
    report = tmp_path / "coverage.json"
    report.write_text(
        _report(
            {
                "src/a.py": {
                    "num_statements": 10,
                    "covered_lines": 9,
                    "num_branches": 4,
                    "covered_branches": 2,
                },
                "src/b.py": {"num_statements": 4, "covered_lines": 1},
            }
        )
    )
    assert _parse_report(Path("/repo"), report) == [
        _FileCoverage(Path("/repo/src/a.py"), covered=11, total=14),
        _FileCoverage(Path("/repo/src/b.py"), covered=1, total=4),
    ]


def _report(files: dict[str, dict[str, int]]) -> str:
    entries = {name: {"summary": summary} for name, summary in files.items()}
    return json.dumps({"files": entries})


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("not json", id="not json"),
        pytest.param('{"data": []}', id="no files"),
        pytest.param("[]", id="not an object"),
        pytest.param('{"files": []}', id="files not an object"),
        pytest.param('{"files": {"a.py": {}}}', id="no summary"),
        pytest.param(_report({"a.py": {"num_statements": 4}}), id="no covered lines"),
        pytest.param(_report({"a.py": {"covered_lines": 4}}), id="no statements"),
    ],
)
def test_parse_report_fails_on_unparsable_report(tmp_path: Path, content: str) -> None:
    report = tmp_path / "coverage.json"
    report.write_text(content)
    with pytest.raises(CoverageError):
        _parse_report(tmp_path, report)


def test_parse_report_fails_without_report(tmp_path: Path) -> None:
    with pytest.raises(CoverageError):
        _parse_report(tmp_path, tmp_path / "coverage.json")


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        pytest.param(
            [_FileCoverage(Path("/src/lib.py"), covered=4, total=4)],
            None,
            id="no files",
        ),
        pytest.param(
            [_FileCoverage(Path("/src/app/a.py"), covered=0, total=0)],
            0.0,
            id="no statements",
        ),
        pytest.param(
            [_FileCoverage(Path("/src/app/a.py"), covered=2, total=3)],
            66.66,
            id="floor",
        ),
        pytest.param(
            [_FileCoverage(Path("/src/app/a.py"), covered=29, total=100)],
            29.0,
            id="exact",
        ),
        pytest.param(
            [
                _FileCoverage(Path("/src/app/a.py"), covered=1, total=3),
                _FileCoverage(Path("/src/app/sub/b.py"), covered=1, total=3),
            ],
            33.33,
            id="nested",
        ),
        pytest.param(
            [
                _FileCoverage(Path("/src/app/a.py"), covered=3, total=4),
                _FileCoverage(Path("/src/application/a.py"), covered=0, total=4),
            ],
            75.0,
            id="sibling prefix",
        ),
    ],
)
def test_coverage_under_sums_files_under_directory(
    files: list[_FileCoverage], expected: float | None
) -> None:
    assert _coverage_under(Path("/src/app"), files) == expected


def test_write_threshold_writes_minimum_line(tmp_path: Path) -> None:
    covgate_file = tmp_path / ".covgate"
    write_threshold(covgate_file, 95.5)
    assert covgate_file.read_text() == "95.5\n"


def test_write_threshold_fails_without_directory(tmp_path: Path) -> None:
    with pytest.raises(CoverageError):
        write_threshold(tmp_path / "missing" / ".covgate", 95.5)
