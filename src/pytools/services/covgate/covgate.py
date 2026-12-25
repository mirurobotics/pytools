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
class _Exempt:
    actual: float
    reason: str


@dataclass(frozen=True)
class _Misconfigured:
    actual: float
    problem: str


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


type _Status = _Exempt | _Misconfigured | _Below | _Loose | _Meets


def run_covgate(
    modules: list[ModuleCoverage], policy: CoveragePolicy, opts: CovgateOptions
) -> bool:
    write_line(f"\nChecking per-module coverage (minimum: {policy.min_coverage}%)...\n")
    has_failures = False
    for module in modules:
        status = _status_of(module, policy, opts)
        has_failures |= not isinstance(status, _Exempt | _Meets)
        write_line(_status_line(module.name, status))
    for name in _stale_entries(modules, policy):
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
    problem = _problem_of(module, policy)
    if problem is not None:
        return _Misconfigured(actual, problem)
    if module.name in policy.exempt:
        return _Exempt(actual, policy.exempt[module.name])
    minimum = policy.min_coverage if module.threshold is None else module.threshold
    if actual < minimum:
        return _Below(actual, minimum)
    checks_tightness = module.threshold is not None and opts.tightness
    if checks_tightness and _is_loose(actual, minimum, opts.tightness_tolerance):
        gap = round(actual - minimum, 2)
        at_least = _tight_minimum(actual, opts.tightness_tolerance)
        return _Loose(actual, minimum, gap, at_least)
    return _Meets(actual, minimum)


def _problem_of(module: ModuleCoverage, policy: CoveragePolicy) -> str | None:
    is_listed = module.name in policy.below_min
    if module.name in policy.exempt:
        return None if module.threshold is None else "exempt; delete its .covgate"
    if is_listed and module.coverage >= policy.min_coverage:
        return f"reached {policy.min_coverage}%; remove it from {BELOW_MIN_KEY}"
    if is_listed and module.threshold is None:
        return f"in {BELOW_MIN_KEY} without a .covgate; add one with its coverage"
    if is_listed or module.threshold is None or module.threshold >= policy.min_coverage:
        return None
    return (
        f".covgate {module.threshold}% is below the repository minimum"
        f" {policy.min_coverage}%; raise it, adding tests if coverage is short"
    )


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
        case _Misconfigured(actual, problem):
            return f"❌ {name}: {actual}% ({problem})"
        case _Below(actual, minimum):
            return f"❌ {name}: {actual}% (requires {minimum}%)"
        case _Loose(actual, minimum, gap, at_least):
            return (
                f"❌ {name}: {actual}% (requires {minimum}%; loose: required lags"
                f" actual by {gap}pp; update .covgate to >= {at_least})"
            )
        case _Meets(actual, minimum):
            return f"✅ {name}: {actual}% (requires {minimum}%)"


def _stale_entries(modules: list[ModuleCoverage], policy: CoveragePolicy) -> list[str]:
    listed = policy.exempt.keys() | policy.below_min
    return sorted(listed - {module.name for module in modules})
