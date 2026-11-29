from dataclasses import dataclass

from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import ModuleCoverage


@dataclass(frozen=True)
class CovgateOptions:
    default_threshold: float = 80.0
    tightness: bool = True
    tightness_tolerance: float = 0.5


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


type _Status = _Below | _Loose | _Meets


def run_covgate(modules: list[ModuleCoverage], opts: CovgateOptions) -> bool:
    write_line(
        "\nChecking per-module coverage "
        f"(default minimum: {opts.default_threshold}%)...\n"
    )
    has_failures = False
    for module in modules:
        status = _status_of(module, opts)
        has_failures |= isinstance(status, _Below | _Loose)
        write_line(_status_line(module.name, status))
    write_line("")
    if has_failures:
        write_line(
            "ERROR: One or more modules are below their minimum coverage threshold"
            " or have loose .covgate thresholds"
        )
        return False
    write_line("✅ All modules meet minimum coverage requirement")
    return True


def _status_of(module: ModuleCoverage, opts: CovgateOptions) -> _Status:
    actual = module.coverage
    minimum = opts.default_threshold if module.threshold is None else module.threshold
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
        case _Below(actual, minimum):
            return f"❌ {name}: {actual}% (requires {minimum}%)"
        case _Loose(actual, minimum, gap, at_least):
            return (
                f"❌ {name}: {actual}% (requires {minimum}%; loose: required lags"
                f" actual by {gap}pp; update .covgate to >= {at_least})"
            )
        case _Meets(actual, minimum):
            return f"✅ {name}: {actual}% (requires {minimum}%)"
