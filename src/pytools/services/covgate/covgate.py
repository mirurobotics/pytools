import sys
from pathlib import Path
from typing import Final

from pytools.services.pytestcov.pytestcov import (
    SRC_DIR,
    CoverageError,
    ModuleCoverage,
    measure,
)

_HEADER: Final = (
    f"Checking per-module coverage (modules discovered by .covgate under {SRC_DIR})..."
)


def run_covgate(root: Path) -> None:
    modules = measure(root)
    statuses = "\n".join(_status(module) for module in modules)
    _write(f"\n{_HEADER}\n\n{statuses}\n")
    if any(_is_below(module) for module in modules):
        raise CoverageError(
            "ERROR: One or more modules are below their minimum coverage threshold"
        )
    _write("✅ All modules meet minimum coverage requirement")


def _status(module: ModuleCoverage) -> str:
    if module.threshold is None:
        return f"⏭️  {module.name}: skipped (threshold: 0)"
    if module.coverage is None:
        return f"⚠️  {module.name}: no source files found in coverage data"
    mark = "❌" if _is_below(module) else "✅"
    return f"{mark} {module.name}: {module.coverage}% (requires {module.threshold}%)"


def _is_below(module: ModuleCoverage) -> bool:
    if module.threshold is None or module.coverage is None:
        return False
    return module.coverage < module.threshold


def _write(message: str) -> None:
    sys.stdout.write(f"{message}\n")
    sys.stdout.flush()
