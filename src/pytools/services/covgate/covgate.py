from dataclasses import dataclass

from pytools.services.covpolicy.covpolicy import (
    BELOW_MIN_KEY,
    POLICY_FILE,
    CoveragePolicy,
)
from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import ModuleCoverage


@dataclass(frozen=True)
class CovgateOptions:
    tightness: bool = True
    tightness_tolerance: float = 0.5


@dataclass(frozen=True)
class _Requirement:
    minimum: float
    module_setting: str | None


@dataclass(frozen=True)
class _Exempt:
    actual: float
    reason: str


@dataclass(frozen=True)
class _LowCovgate:
    actual: float
    minimum: float
    min_coverage: float


@dataclass(frozen=True)
class _Recovered:
    actual: float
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
    module_setting: str


@dataclass(frozen=True)
class _Meets:
    actual: float
    minimum: float


type _Status = _Exempt | _LowCovgate | _Recovered | _Below | _Loose | _Meets


def run_covgate(
    modules: list[ModuleCoverage], policy: CoveragePolicy, opts: CovgateOptions
) -> bool:
    write_line(f"\nChecking per-module coverage (minimum: {policy.min_coverage}%)...\n")
    has_failures = False
    for module in modules:
        status = _status_of(module, policy, opts)
        has_failures |= not isinstance(status, _Exempt | _Meets)
        write_line(_status_line(module.name, status))
    for name in _unmeasured_entries(modules, policy):
        has_failures = True
        write_line(f"❌ {name}: not measured; remove it from {POLICY_FILE}")
    write_line("")
    if has_failures:
        write_line(
            "ERROR: One or more modules are below their minimum coverage"
            f" or need their .covgate or {POLICY_FILE} entry updated"
        )
        return False
    write_line("✅ All modules meet minimum coverage requirement")
    return True


def _status_of(
    module: ModuleCoverage, policy: CoveragePolicy, opts: CovgateOptions
) -> _Status:
    actual = module.coverage
    if module.name in policy.exempt:
        return _Exempt(actual, policy.exempt[module.name])
    if module.threshold is not None and module.threshold < policy.min_coverage:
        return _LowCovgate(actual, module.threshold, policy.min_coverage)
    if module.name in policy.below_min and actual >= policy.min_coverage:
        return _Recovered(actual, policy.min_coverage)
    required = _requirement_of(module, policy)
    return _compare(actual, required, opts)


def _requirement_of(module: ModuleCoverage, policy: CoveragePolicy) -> _Requirement:
    if module.threshold is not None:
        return _Requirement(module.threshold, ".covgate")
    if module.name in policy.below_min:
        return _Requirement(policy.below_min[module.name], f"its {BELOW_MIN_KEY} score")
    return _Requirement(policy.min_coverage, None)


def _compare(actual: float, required: _Requirement, opts: CovgateOptions) -> _Status:
    minimum = required.minimum
    if actual < minimum:
        return _Below(actual, minimum)
    if required.module_setting is None or not opts.tightness:
        return _Meets(actual, minimum)
    if _is_loose(actual, minimum, opts.tightness_tolerance):
        gap = round(actual - minimum, 2)
        at_least = _tight_minimum(actual, opts.tightness_tolerance)
        return _Loose(actual, minimum, gap, at_least, required.module_setting)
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
        case _Exempt(actual, reason):
            return f"─  {name}: {actual}% (exempt: {reason})"
        case _LowCovgate(actual, minimum, min_coverage):
            return (
                f"❌ {name}: {actual}% (.covgate {minimum}% is below the repository"
                f" minimum {min_coverage}%; raise or delete .covgate)"
            )
        case _Recovered(actual, min_coverage):
            return (
                f"❌ {name}: {actual}% (reached the repository minimum"
                f" {min_coverage}%; remove it from {BELOW_MIN_KEY})"
            )
        case _Below(actual, minimum):
            return f"❌ {name}: {actual}% (requires {minimum}%)"
        case _Loose(actual, minimum, gap, at_least, module_setting):
            return (
                f"❌ {name}: {actual}% (requires {minimum}%; loose: required lags"
                f" actual by {gap}pp; update {module_setting} to >= {at_least})"
            )
        case _Meets(actual, minimum):
            return f"✅ {name}: {actual}% (requires {minimum}%)"


def _unmeasured_entries(
    modules: list[ModuleCoverage], policy: CoveragePolicy
) -> list[str]:
    listed = policy.exempt.keys() | policy.below_min.keys()
    return sorted(listed - {module.name for module in modules})
