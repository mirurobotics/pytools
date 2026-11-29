from dataclasses import dataclass
from typing import Final

from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import SRC_DIR, ModuleCoverage, Skip

_HEADER: Final = (
    f"Checking per-module coverage (modules discovered by .covgate under {SRC_DIR})..."
)


@dataclass(frozen=True)
class _Skipped:
    pass


@dataclass(frozen=True)
class _NoFiles:
    pass


@dataclass(frozen=True)
class _Below:
    actual: float
    minimum: float


@dataclass(frozen=True)
class _Meets:
    actual: float
    minimum: float


type _Status = _Skipped | _NoFiles | _Below | _Meets


def run_covgate(modules: list[ModuleCoverage]) -> bool:
    write_line(f"\n{_HEADER}\n")
    has_failures = False
    for module in modules:
        status = _status_of(module)
        has_failures |= isinstance(status, _Below)
        write_line(_status_line(module.name, status))
    write_line("")
    if has_failures:
        write_line(
            "ERROR: One or more modules are below their minimum coverage threshold"
        )
        return False
    write_line("✅ All modules meet minimum coverage requirement")
    return True


def _status_of(module: ModuleCoverage) -> _Status:
    if isinstance(module.threshold, Skip):
        return _Skipped()
    if module.coverage is None:
        return _NoFiles()
    actual, minimum = module.coverage, module.threshold.percent
    if actual < minimum:
        return _Below(actual, minimum)
    return _Meets(actual, minimum)


def _status_line(name: str, status: _Status) -> str:
    match status:
        case _Skipped():
            return f"⏭️  {name}: skipped (threshold: 0)"
        case _NoFiles():
            return f"⚠️  {name}: no source files found in coverage data"
        case _Below(actual, minimum):
            return f"❌ {name}: {actual}% (requires {minimum}%)"
        case _Meets(actual, minimum):
            return f"✅ {name}: {actual}% (requires {minimum}%)"
