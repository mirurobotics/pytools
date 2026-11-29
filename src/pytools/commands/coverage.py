from __future__ import annotations

import argparse
from pathlib import Path
from typing import Final

from pytools.services.covgate.covgate import run_covgate
from pytools.services.covratchet.covratchet import run_covratchet
from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import CoverageError, ModuleCoverage, measure

_COVGATE_DESCRIPTION: Final = (
    "Run the test suite once with coverage and fail if any module is below its "
    "minimum. A module is a directory under src with a .covgate file, whose first "
    "line is the module's minimum coverage percent (0 skips the module)."
)
_COVRATCHET_DESCRIPTION: Final = (
    "Run the test suite once with coverage and raise each module's .covgate "
    "minimum to its measured coverage, rounded down to two decimals. Never "
    "lowers a minimum, and skips modules whose minimum is 0."
)


def add_coverage_commands(
    commands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    covgate = commands.add_parser(
        "covgate",
        help="Check per-module coverage against .covgate thresholds",
        description=_COVGATE_DESCRIPTION,
    )
    covgate.set_defaults(handler=_run, on_coverage=_check_gate)
    covratchet = commands.add_parser(
        "covratchet",
        help="Raise .covgate thresholds to current coverage, never lowering them",
        description=_COVRATCHET_DESCRIPTION,
    )
    covratchet.set_defaults(handler=_run, on_coverage=run_covratchet)


def _run(args: argparse.Namespace) -> None:
    write_line("Running tests with coverage instrumentation...\n")
    try:
        modules = measure(Path.cwd())
        args.on_coverage(modules)
    except CoverageError as err:
        raise SystemExit(str(err)) from err


def _check_gate(modules: list[ModuleCoverage]) -> None:
    if not run_covgate(modules):
        raise SystemExit(1)
