import json
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

from pytools.services.pytestcov.pytestcov import (
    CoverageError,
    ModuleCoverage,
    _coverage_by_directory,
    _FileCoverage,
    _parse_report,
    _read_threshold,
    measure,
    write_threshold,
)

type Call = tuple[list[str], dict[str, object]]

_REPORT_FLAG: Final = "--cov-report=json:"


def test_measure_reports_each_measured_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    src = tmp_path / "src"
    _write_covgate(src, "0\n")
    _write_covgate(src / "app", "90\n")
    report = _report(
        {
            "src/main.py": {"num_statements": 4, "covered_lines": 4},
            "src/app/a.py": {"num_statements": 3, "covered_lines": 2},
            "src/app/nested/b.py": {"num_statements": 3, "covered_lines": 1},
        }
    )
    _fake_pytest(monkeypatch, 0, report)
    assert measure(tmp_path) == [
        ModuleCoverage("src", src / ".covgate", 0.0, 100.0),
        ModuleCoverage("app", src / "app" / ".covgate", 90.0, 66.66),
        ModuleCoverage(
            str(Path("app", "nested")),
            src / "app" / "nested" / ".covgate",
            None,
            33.33,
        ),
    ]


def test_measure_ignores_unmeasured_covgate(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    src = tmp_path / "src"
    _write_covgate(src / "docs", "90\n")
    _fake_pytest(monkeypatch, 0, _measured_report())
    assert measure(tmp_path) == [
        ModuleCoverage("src", src / ".covgate", None, 100.0),
    ]


def test_measure_runs_pytest_with_coverage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _fake_pytest(monkeypatch, 0, _measured_report())
    measure(tmp_path)
    command = [sys.executable, "-m", "pytest", "--cov=src", "--cov-fail-under=0"]
    assert calls == [(command, {"cwd": tmp_path, "check": False})]


def test_measure_covers_each_directory_with_python_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    nested = Path("src", "app", "nested")
    tools = Path("src", "tools")
    for directory in (tools, nested):
        (tmp_path / directory).mkdir(parents=True)
        (tmp_path / directory / "main.py").touch()
    calls = _fake_pytest(monkeypatch, 0, _measured_report())
    measure(tmp_path)
    [(command, _)] = calls
    assert [arg for arg in command if arg.startswith("--cov=")] == [
        "--cov=src",
        f"--cov={nested}",
        f"--cov={tools}",
    ]


def test_measure_fails_without_measured_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _fake_pytest(monkeypatch, 0, _report({}))
    with pytest.raises(CoverageError):
        measure(tmp_path)


def test_measure_fails_on_bad_threshold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _write_covgate(tmp_path / "src", "abc\n")
    _fake_pytest(monkeypatch, 0, _measured_report())
    with pytest.raises(CoverageError):
        measure(tmp_path)


def test_measure_fails_when_pytest_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _fake_pytest(monkeypatch, 1, _measured_report())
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


def _measured_report() -> str:
    return _report({"src/main.py": {"num_statements": 4, "covered_lines": 4}})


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
            [_FileCoverage(Path("/src/a.py"), covered=2, total=3)],
            {Path("/src"): 66.66},
            id="floor",
        ),
        pytest.param(
            [_FileCoverage(Path("/src/app/a.py"), covered=29, total=100)],
            {Path("/src/app"): 29.0},
            id="exact",
        ),
        pytest.param(
            [
                _FileCoverage(Path("/src/app/a.py"), covered=3, total=4),
                _FileCoverage(Path("/src/app/b.py"), covered=0, total=4),
                _FileCoverage(Path("/src/app/sub/c.py"), covered=1, total=3),
            ],
            {Path("/src/app"): 37.5, Path("/src/app/sub"): 33.33},
            id="own files only",
        ),
        pytest.param(
            [_FileCoverage(Path("/src/app/__init__.py"), covered=0, total=0)],
            {},
            id="no statements",
        ),
        pytest.param(
            [_FileCoverage(Path("/tests/test_a.py"), covered=4, total=4)],
            {},
            id="outside src",
        ),
    ],
)
def test_coverage_by_directory_sums_own_files(
    files: list[_FileCoverage], expected: dict[Path, float]
) -> None:
    assert _coverage_by_directory(Path("/src"), files) == expected


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        pytest.param("93.33\n", 93.33, id="minimum"),
        pytest.param("100\n", 100.0, id="maximum"),
        pytest.param("0\n", 0.0, id="zero"),
        pytest.param("  85 \nignored\n", 85.0, id="padded"),
    ],
)
def test_read_threshold_parses_first_line(
    tmp_path: Path, content: str, expected: float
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


def test_read_threshold_returns_none_without_file(tmp_path: Path) -> None:
    assert _read_threshold(tmp_path / ".covgate") is None


def test_read_threshold_fails_when_unreadable(tmp_path: Path) -> None:
    covgate_file = tmp_path / ".covgate"
    covgate_file.mkdir()
    with pytest.raises(CoverageError):
        _read_threshold(covgate_file)


def test_read_threshold_fails_on_undecodable_content(tmp_path: Path) -> None:
    covgate_file = tmp_path / ".covgate"
    covgate_file.write_bytes(b"\xff\n")
    with pytest.raises(CoverageError):
        _read_threshold(covgate_file)


def test_write_threshold_writes_minimum_line(tmp_path: Path) -> None:
    covgate_file = tmp_path / ".covgate"
    write_threshold(covgate_file, 95.5)
    assert covgate_file.read_text() == "95.5\n"


def test_write_threshold_fails_without_directory(tmp_path: Path) -> None:
    with pytest.raises(CoverageError):
        write_threshold(tmp_path / "missing" / ".covgate", 95.5)
