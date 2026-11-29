from dataclasses import dataclass

from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import ModuleCoverage


@dataclass(frozen=True)
class CovgateOptions:
    default_threshold: float
    tightness: bool
    tightness_tolerance: float


@dataclass(frozen=True)
class _NoFiles:
    pass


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


type _Status = _NoFiles | _Below | _Loose | _Meets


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
    if module.coverage is None:
        return _NoFiles()
    if module.threshold is None:
        return _status_against(module.coverage, opts.default_threshold, None)
    checks_tightness = opts.tightness and module.coverage > 0
    tolerance = opts.tightness_tolerance if checks_tightness else None
    return _status_against(module.coverage, module.threshold, tolerance)


def _status_against(actual: float, minimum: float, tolerance: float | None) -> _Status:
    if actual < minimum:
        return _Below(actual, minimum)
    gap = round(actual - minimum, 2)
    if tolerance is not None and gap > tolerance:
        return _Loose(actual, minimum, gap, round(actual - tolerance, 2))
    return _Meets(actual, minimum)


def _status_line(name: str, status: _Status) -> str:
    match status:
        case _NoFiles():
            return f"⚠️  {name}: no source files found in coverage data"
        case _Below(actual, minimum):
            return f"❌ {name}: {actual}% (requires {minimum}%)"
        case _Loose(actual, minimum, gap, at_least):
            return (
                f"❌ {name}: {actual}% (requires {minimum}%; loose: required lags"
                f" actual by {gap}pp; update .covgate to >= {at_least})"
            )
        case _Meets(actual, minimum):
            return f"✅ {name}: {actual}% (requires {minimum}%)"
