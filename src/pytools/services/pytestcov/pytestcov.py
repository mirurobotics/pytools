import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Final

_GENERATED_LINE: Final = r"# Code generated .* DO NOT EDIT\."
SRC_DIR: Final = "src"
COVGATE_FILE: Final = ".covgate"


class CoverageError(Exception):
    pass


@dataclass(frozen=True)
class ModuleCoverage:
    name: str
    covgate_file: Path
    threshold: float | None
    coverage: float


def measure(root: Path) -> list[ModuleCoverage]:
    src = root / SRC_DIR
    generated = {file for file in src.rglob("*.py") if _is_generated(file)}
    files = [file for file in _run_pytest_cov(root) if file.path not in generated]
    coverage = _coverage_by_directory(src, files)
    if not coverage:
        raise CoverageError(f"no measured source files under {src}")
    return [
        _module_coverage(src, directory, percent)
        for directory, percent in sorted(coverage.items())
    ]


def _is_generated(file: Path) -> bool:
    try:
        lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as err:
        raise CoverageError(f"could not read {file}: {err}") from err
    for line in lines:
        if re.fullmatch(_GENERATED_LINE, line):
            return True
        if line and not line.startswith("#"):
            return False
    return False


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
            *_source_flags(root),
            f"--cov-report=json:{report}",
            "--cov-fail-under=0",
        ]
        tested = subprocess.run(command, cwd=root, check=False)  # noqa: S603
        if tested.returncode != 0:
            raise CoverageError(f"pytest failed (exit status: {tested.returncode})")
        return _parse_report(root, report)


def _source_flags(root: Path) -> list[str]:
    src = root / SRC_DIR
    directories = {src, *(file.parent for file in src.rglob("*.py"))}
    return [f"--cov={path.relative_to(root)}" for path in sorted(directories)]


def _parse_report(root: Path, report: Path) -> list[_FileCoverage]:
    try:
        files = json.loads(report.read_text())["files"]
        return [
            _file_coverage(root / name, entry["summary"])
            for name, entry in files.items()
        ]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise CoverageError(f"could not parse coverage report: {err}") from err


def _file_coverage(path: Path, summary: dict[str, int]) -> _FileCoverage:
    covered = summary["covered_lines"] + summary.get("covered_branches", 0)
    total = summary["num_statements"] + summary.get("num_branches", 0)
    return _FileCoverage(path, covered, total)


def _coverage_by_directory(src: Path, files: list[_FileCoverage]) -> dict[Path, float]:
    by_directory: dict[Path, list[_FileCoverage]] = defaultdict(list)
    for file in files:
        if file.total > 0 and file.path.is_relative_to(src):
            by_directory[file.path.parent].append(file)
    return {
        directory: _percent_covered(found) for directory, found in by_directory.items()
    }


def _percent_covered(files: list[_FileCoverage]) -> float:
    total = sum(file.total for file in files)
    hundredths = sum(file.covered for file in files) * 10000 // total
    return hundredths / 100


def _module_coverage(src: Path, directory: Path, coverage: float) -> ModuleCoverage:
    covgate_file = directory / COVGATE_FILE
    return ModuleCoverage(
        name=_display_name(src, directory),
        covgate_file=covgate_file,
        threshold=_read_threshold(covgate_file),
        coverage=coverage,
    )


def _display_name(src: Path, directory: Path) -> str:
    relative = directory.relative_to(src)
    return SRC_DIR if relative == Path() else str(relative)


def _read_threshold(covgate_file: Path) -> float | None:
    try:
        text = covgate_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as err:
        raise CoverageError(f"could not read {covgate_file}: {err}") from err
    return parse_threshold(text, covgate_file)


def parse_threshold(text: str, covgate_file: Path) -> float:
    lines = text.splitlines()
    try:
        minimum = float(lines[0] if lines else "")
    except ValueError as err:
        raise CoverageError(f"could not parse {covgate_file}: {err}") from err
    if not is_percent(minimum):
        raise CoverageError(f"{covgate_file} must be between 0 and 100")
    return minimum


def is_percent(value: float) -> bool:
    return 0 <= value <= 100


def module_directory(name: str) -> Path:
    return Path(SRC_DIR) if name == SRC_DIR else Path(SRC_DIR, name)


def write_threshold(covgate_file: Path, minimum: float) -> None:
    try:
        covgate_file.write_text(f"{minimum}\n")
    except OSError as err:
        raise CoverageError(f"could not write {covgate_file}: {err}") from err
