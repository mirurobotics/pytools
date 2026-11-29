from __future__ import annotations

import argparse
from pathlib import Path
from typing import Final

from pytools.services.covgate.covgate import run_covgate
from pytools.services.pytestcov.pytestcov import CoverageError

_DESCRIPTION: Final = (
    "Run the test suite once with coverage and fail if any module is below its "
    "minimum. A module is a directory under src with a .covgate file, whose first "
    "line is the module's minimum coverage percent (0 skips the module)."
)


def add_covgate_command(
    commands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    parser = commands.add_parser(
        "covgate",
        help="Check per-module coverage against .covgate thresholds",
        description=_DESCRIPTION,
    )
    parser.set_defaults(handler=_run)


def _run(_args: argparse.Namespace) -> None:
    try:
        run_covgate(Path.cwd())
    except CoverageError as err:
        raise SystemExit(str(err)) from err
