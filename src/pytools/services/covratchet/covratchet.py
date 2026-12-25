from dataclasses import dataclass

from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import ModuleCoverage, write_threshold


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


type _Outcome = _NoCovgate | _Raised | _Kept


def run_covratchet(modules: list[ModuleCoverage]) -> None:
    write_line("\nUpdating .covgate files (ratchet up only)...\n")
    updated = 0
    for module in modules:
        outcome = _outcome_of(module)
        if isinstance(outcome, _Raised):
            write_threshold(module.covgate_file, outcome.actual)
            updated += 1
        write_line(_outcome_line(module.name, outcome))
    write_line(f"\nDone. Updated: {updated}, Unchanged: {len(modules) - updated}")


def _outcome_of(module: ModuleCoverage) -> _Outcome:
    actual = module.coverage
    if module.threshold is None:
        return _NoCovgate(actual)
    minimum = module.threshold
    if actual > minimum:
        return _Raised(actual, minimum)
    return _Kept(actual, minimum)


def _outcome_line(name: str, outcome: _Outcome) -> str:
    match outcome:
        case _NoCovgate(actual):
            return f"─  {name}: {actual}% (no .covgate)"
        case _Raised(actual, minimum):
            return f"⬆️  {name}: {minimum}% → {actual}%"
        case _Kept(actual, minimum):
            return f"─  {name}: {actual}% (threshold: {minimum}%)"
