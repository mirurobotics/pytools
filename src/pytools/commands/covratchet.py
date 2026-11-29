from __future__ import annotations

import argparse
from pathlib import Path
from typing import Final

from pytools.services.covratchet.covratchet import run_covratchet
from pytools.services.pytestcov.pytestcov import CoverageError

_DESCRIPTION: Final = (
    "Run the test suite once with coverage and raise each module's .covgate "
    "minimum to its measured coverage, rounded down to two decimals. Never "
    "lowers a minimum, and skips modules whose minimum is 0."
)


def add_covratchet_command(
    commands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    parser = commands.add_parser(
        "covratchet",
        help="Raise .covgate thresholds to current coverage, never lowering them",
        description=_DESCRIPTION,
    )
    parser.set_defaults(handler=_run)


def _run(_args: argparse.Namespace) -> None:
    try:
        run_covratchet(Path.cwd())
    except CoverageError as err:
        raise SystemExit(str(err)) from err
