from dataclasses import dataclass

from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import ModuleCoverage


@dataclass(frozen=True)
class CovgateOptions:
    tightness: bool = True
    tightness_tolerance: float = 0.5


@dataclass(frozen=True)
class _LowCovgate:
    actual: float
    minimum: float
    min_coverage: float


@dataclass(frozen=True)
class _Below:
    actual: float
    minimum: float


@dataclass(frozen=True)
class _Loose:
    actual: float
    minimum: float
    gap: float
    at_least: float


@dataclass(frozen=True)
class _Meets:
    actual: float
    minimum: float


type _Status = _LowCovgate | _Below | _Loose | _Meets


def run_covgate(
    modules: list[ModuleCoverage], min_coverage: float, opts: CovgateOptions
) -> bool:
    write_line(f"\nChecking per-module coverage (minimum: {min_coverage}%)...\n")
    has_failures = False
    for module in modules:
        status = _status_of(module, min_coverage, opts)
        has_failures |= not isinstance(status, _Meets)
        write_line(_status_line(module.name, status))
    write_line("")
    if has_failures:
        write_line(
            "ERROR: One or more modules are below their minimum coverage"
            " or need their .covgate updated"
        )
        return False
    write_line("✅ All modules meet minimum coverage requirement")
    return True


def _status_of(
    module: ModuleCoverage, min_coverage: float, opts: CovgateOptions
) -> _Status:
    actual = module.coverage
    if module.threshold is not None and module.threshold < min_coverage:
        return _LowCovgate(actual, module.threshold, min_coverage)
    minimum = min_coverage if module.threshold is None else module.threshold
    if actual < minimum:
        return _Below(actual, minimum)
    checks_tightness = module.threshold is not None and opts.tightness
    if checks_tightness and _is_loose(actual, minimum, opts.tightness_tolerance):
        gap = round(actual - minimum, 2)
        at_least = _tight_minimum(actual, opts.tightness_tolerance)
        return _Loose(actual, minimum, gap, at_least)
    return _Meets(actual, minimum)


def _tight_minimum(actual: float, tolerance: float) -> float:
    nearest = round(actual - tolerance, 2)
    if _is_loose(actual, nearest, tolerance):
        return round(nearest + 0.01, 2)
    return nearest


def _is_loose(actual: float, minimum: float, tolerance: float) -> bool:
    return round(actual - minimum, 2) > tolerance


def _status_line(name: str, status: _Status) -> str:
    match status:
        case _LowCovgate(actual, minimum, min_coverage):
            return (
                f"❌ {name}: {actual}% (.covgate {minimum}% is below the repository"
                f" minimum {min_coverage}%; raise it, with tests if coverage is short)"
            )
        case _Below(actual, minimum):
            return f"❌ {name}: {actual}% (requires {minimum}%)"
        case _Loose(actual, minimum, gap, at_least):
            return (
                f"❌ {name}: {actual}% (requires {minimum}%; loose: required lags"
                f" actual by {gap}pp; update .covgate to >= {at_least})"
            )
        case _Meets(actual, minimum):
            return f"✅ {name}: {actual}% (requires {minimum}%)"
