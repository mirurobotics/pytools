from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Final

from pytools.services.covbase.covbase import check_covgates_against_base
from pytools.services.covgate.covgate import CovgateOptions, run_covgate
from pytools.services.covpolicy.covpolicy import CoveragePolicy, load_policy
from pytools.services.covratchet.covratchet import run_covratchet
from pytools.services.output.output import write_line
from pytools.services.pytestcov.pytestcov import (
    CoverageError,
    ModuleCoverage,
    is_percent,
    measure,
)

_BASE_VARIABLE: Final = "COVERAGE_BASE"
_COVGATE_DESCRIPTION: Final = (
    "Run the test suite once with coverage and fail if any module is below its "
    "minimum. A module is a directory under src with measured .py files, and its "
    "coverage counts only the files directly in it, except files that start with a "
    "'# Code generated ... DO NOT EDIT.' comment line. The repository minimum is "
    "min_coverage in pytools.toml, 80 by default and never lower; a .covgate file "
    "can raise a module's. In pytools.toml, coverage_below_min lists the modules "
    "whose .covgate may be under the minimum until they reach it, and "
    "[coverage_exempt] maps modules that can't be tested to the reason. Both name "
    "modules by their path under src, such as app/nested, and fail on one that "
    "isn't measured. A listed module needs a .covgate, and an exempt one can't have "
    "one. Unless --no-tightness is set, it also fails when a .covgate minimum lags "
    "coverage by more than --tightness-tolerance. When the COVERAGE_BASE environment "
    "variable names a git commit, it also fails if a listed module's .covgate is "
    "lower than what that commit required of the module."
)
_COVRATCHET_DESCRIPTION: Final = (
    "Run the test suite once with coverage and raise each module's .covgate "
    "minimum to its measured coverage, rounded down to two decimals, writing a "
    ".covgate for modules without one that meet the repository minimum. Never "
    "lowers a minimum, and skips exempt modules."
)


def add_coverage_commands(
    commands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    covgate = commands.add_parser(
        "covgate",
        help="Check per-module coverage against the repository and module minimums",
        description=_COVGATE_DESCRIPTION,
    )
    _bind_covgate_flags(covgate)
    covgate.set_defaults(handler=_run, on_coverage=_check_gate)
    covratchet = commands.add_parser(
        "covratchet",
        help="Raise .covgate thresholds to current coverage, never lowering them",
        description=_COVRATCHET_DESCRIPTION,
    )
    covratchet.set_defaults(handler=_run, on_coverage=_ratchet)


def _bind_covgate_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--tightness",
        action=argparse.BooleanOptionalAction,
        default=CovgateOptions.tightness,
        help="fail when a .covgate minimum lags coverage by more than the tolerance",
    )
    parser.add_argument(
        "--tightness-tolerance",
        type=_parse_percent,
        default=CovgateOptions.tightness_tolerance,
        help="max gap in percentage points between coverage and a .covgate minimum",
    )


def _parse_percent(raw: str) -> float:
    try:
        percent = float(raw)
    except ValueError as err:
        raise argparse.ArgumentTypeError(f"expected a number, got {raw!r}") from err
    if not is_percent(percent):
        raise argparse.ArgumentTypeError(
            f"expected a percent between 0 and 100, got {percent}"
        )
    return percent


def _run(args: argparse.Namespace) -> None:
    try:
        policy = load_policy(Path.cwd())
        write_line("Running tests with coverage instrumentation...\n")
        args.on_coverage(args, policy, measure(Path.cwd()))
    except CoverageError as err:
        raise SystemExit(str(err)) from err


def _check_gate(
    args: argparse.Namespace, policy: CoveragePolicy, modules: list[ModuleCoverage]
) -> None:
    base = os.environ.get(_BASE_VARIABLE)
    if base:
        check_covgates_against_base(Path.cwd(), base, _listed_covgates(policy, modules))
    if not run_covgate(modules, policy, _covgate_options(args)):
        raise SystemExit(1)


def _listed_covgates(
    policy: CoveragePolicy, modules: list[ModuleCoverage]
) -> dict[str, float]:
    return {
        module.name: module.threshold
        for module in modules
        if module.name in policy.below_min and module.threshold is not None
    }


def _covgate_options(args: argparse.Namespace) -> CovgateOptions:
    return CovgateOptions(
        tightness=args.tightness,
        tightness_tolerance=args.tightness_tolerance,
    )


def _ratchet(
    _args: argparse.Namespace, policy: CoveragePolicy, modules: list[ModuleCoverage]
) -> None:
    run_covratchet(modules, policy)
