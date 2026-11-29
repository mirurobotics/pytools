import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

SRC_DIR: Final = "src"
_COVGATE_FILE: Final = ".covgate"


@dataclass(frozen=True)
class Skip:
    pass


@dataclass(frozen=True)
class Min:
    percent: float


type Threshold = Skip | Min


class CoverageError(Exception):
    pass


@dataclass(frozen=True)
class ModuleCoverage:
    name: str
    covgate_file: Path
    threshold: Threshold
    coverage: float | None


def measure(root: Path) -> list[ModuleCoverage]:
    src = root / SRC_DIR
    covgate_files = sorted(path for path in src.rglob(_COVGATE_FILE) if path.is_file())
    if not covgate_files:
        raise CoverageError(f"no {_COVGATE_FILE} files under {src}")
    thresholds = {path: _read_threshold(path) for path in covgate_files}
    files = _run_pytest_cov(root)
    return [
        _module_coverage(src, path, threshold, files)
        for path, threshold in thresholds.items()
    ]


def _read_threshold(covgate_file: Path) -> Threshold:
    try:
        lines = covgate_file.read_text().splitlines()
    except OSError as err:
        raise CoverageError(f"could not read {covgate_file}: {err}") from err
    try:
        minimum = float(lines[0] if lines else "")
    except ValueError as err:
        raise CoverageError(f"could not parse {covgate_file}: {err}") from err
    if not 0 <= minimum <= 100:
        raise CoverageError(f"{covgate_file} must be between 0 and 100")
    if minimum == 0:
        return Skip()
    return Min(minimum)


@dataclass(frozen=True)
class _FileCoverage:
    path: Path
    covered: int
    total: int


def _run_pytest_cov(root: Path) -> list[_FileCoverage]:
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "coverage.json"
        command = [
            sys.executable,
            "-m",
            "pytest",
            f"--cov={SRC_DIR}",
            f"--cov-report=json:{report}",
            "--cov-fail-under=0",
        ]
        tested = subprocess.run(command, cwd=root, check=False)  # noqa: S603
        if tested.returncode != 0:
            raise CoverageError(f"pytest failed (exit status: {tested.returncode})")
        return _parse_report(root, report)


def _parse_report(root: Path, report: Path) -> list[_FileCoverage]:
    try:
        files = json.loads(report.read_text())["files"]
    except (OSError, ValueError, KeyError) as err:
        raise CoverageError(f"could not parse coverage report: {err}") from err
    summaries = {root / name: entry["summary"] for name, entry in files.items()}
    return [_file_coverage(path, summary) for path, summary in summaries.items()]


def _file_coverage(path: Path, summary: dict[str, int]) -> _FileCoverage:
    covered = summary["covered_lines"] + summary.get("covered_branches", 0)
    total = summary["num_statements"] + summary.get("num_branches", 0)
    return _FileCoverage(path, covered, total)


def _module_coverage(
    src: Path, covgate_file: Path, threshold: Threshold, files: list[_FileCoverage]
) -> ModuleCoverage:
    directory = covgate_file.parent
    return ModuleCoverage(
        name=_display_name(src, directory),
        covgate_file=covgate_file,
        threshold=threshold,
        coverage=_coverage_under(directory, files),
    )


def _display_name(src: Path, directory: Path) -> str:
    relative = directory.relative_to(src)
    return SRC_DIR if relative == Path() else str(relative)


def _coverage_under(directory: Path, files: list[_FileCoverage]) -> float | None:
    found = [file for file in files if file.path.is_relative_to(directory)]
    if not found:
        return None
    total = sum(file.total for file in found)
    if total == 0:
        return 0.0
    hundredths = sum(file.covered for file in found) * 10000 // total
    return hundredths / 100


def write_threshold(covgate_file: Path, minimum: float) -> None:
    try:
        covgate_file.write_text(f"{minimum}\n")
    except OSError as err:
        raise CoverageError(f"could not write {covgate_file}: {err}") from err
