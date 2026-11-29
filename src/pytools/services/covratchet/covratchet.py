import sys
from pathlib import Path

from pytools.services.pytestcov.pytestcov import (
    ModuleCoverage,
    measure,
    write_threshold,
)


def run_covratchet(root: Path) -> None:
    modules = measure(root)
    _write("\nUpdating .covgate files (ratchet up only)...\n")
    updated = 0
    for module in modules:
        if _is_raised(module):
            write_threshold(module.covgate_file, _coverage_or_zero(module))
            updated += 1
        _write(_outcome(module))
    _write(f"\nDone. Updated: {updated}, Unchanged: {len(modules) - updated}")


def _write(message: str) -> None:
    sys.stdout.write(f"{message}\n")
    sys.stdout.flush()


def _outcome(module: ModuleCoverage) -> str:
    if module.threshold is None:
        return f"⏭️  {module.name}: skipped (threshold: 0)"
    actual = _coverage_or_zero(module)
    if _is_raised(module):
        return f"⬆️  {module.name}: {module.threshold}% → {actual}%"
    return f"─  {module.name}: {actual}% (threshold: {module.threshold}%)"


def _is_raised(module: ModuleCoverage) -> bool:
    threshold = module.threshold
    return threshold is not None and _coverage_or_zero(module) > threshold


def _coverage_or_zero(module: ModuleCoverage) -> float:
    return 0.0 if module.coverage is None else module.coverage
