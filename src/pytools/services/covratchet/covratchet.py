from dataclasses import dataclass

from pytools.services.covpolicy.covpolicy import CoveragePolicy
from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import ModuleCoverage, write_threshold


@dataclass(frozen=True)
class _New:
    actual: float


@dataclass(frozen=True)
class _NoCovgate:
    actual: float


@dataclass(frozen=True)
class _Raised:
    actual: float
    minimum: float


@dataclass(frozen=True)
class _Kept:
    actual: float
    minimum: float


type _Outcome = _New | _NoCovgate | _Raised | _Kept


def run_covratchet(modules: list[ModuleCoverage], policy: CoveragePolicy) -> None:
    write_line("\nUpdating .covgate files (ratchet up only)...\n")
    updated = 0
    for module in modules:
        outcome = _outcome_of(module, policy)
        if isinstance(outcome, _New | _Raised):
            write_threshold(module.covgate_file, outcome.actual)
            updated += 1
        write_line(_outcome_line(module.name, outcome))
    write_line(f"\nDone. Updated: {updated}, Unchanged: {len(modules) - updated}")


def _outcome_of(module: ModuleCoverage, policy: CoveragePolicy) -> _Outcome:
    actual = module.coverage
    minimum = module.threshold
    is_exempt = module.name in policy.exempt
    if is_exempt or actual < policy.min_coverage:
        return _NoCovgate(actual) if minimum is None else _Kept(actual, minimum)
    if minimum is None:
        return _New(actual)
    if actual > minimum:
        return _Raised(actual, minimum)
    return _Kept(actual, minimum)


def _outcome_line(name: str, outcome: _Outcome) -> str:
    match outcome:
        case _New(actual):
            return f"🆕 {name}: {actual}%"
        case _NoCovgate(actual):
            return f"─  {name}: {actual}% (no .covgate)"
        case _Raised(actual, minimum):
            return f"⬆️  {name}: {minimum}% → {actual}%"
        case _Kept(actual, minimum):
            return f"─  {name}: {actual}% (threshold: {minimum}%)"
