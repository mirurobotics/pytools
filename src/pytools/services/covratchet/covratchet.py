from dataclasses import dataclass

from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import ModuleCoverage, Skip, write_threshold


@dataclass(frozen=True)
class _Skipped:
    pass


@dataclass(frozen=True)
class _Raised:
    actual: float
    minimum: float


@dataclass(frozen=True)
class _Kept:
    actual: float
    minimum: float


type _Outcome = _Skipped | _Raised | _Kept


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
    if isinstance(module.threshold, Skip):
        return _Skipped()
    actual, minimum = module.coverage or 0.0, module.threshold.percent
    if actual > minimum:
        return _Raised(actual, minimum)
    return _Kept(actual, minimum)


def _outcome_line(name: str, outcome: _Outcome) -> str:
    match outcome:
        case _Skipped():
            return f"⏭️  {name}: skipped (threshold: 0)"
        case _Raised(actual, minimum):
            return f"⬆️  {name}: {minimum}% → {actual}%"
        case _Kept(actual, minimum):
            return f"─  {name}: {actual}% (threshold: {minimum}%)"
