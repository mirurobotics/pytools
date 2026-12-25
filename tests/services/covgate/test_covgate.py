import dataclasses
from pathlib import Path

import pytest

from pytools.services.covgate.covgate import CovgateOptions, run_covgate
from pytools.services.covpolicy.covpolicy import CoveragePolicy
from pytools.services.pytestcov.pytestcov import ModuleCoverage


def test_run_covgate_passes_module_above_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed = run_covgate([_module(90.0, 90.4)], _policy(), CovgateOptions())
    out = capsys.readouterr().out
    assert passed
    assert "Checking per-module coverage (minimum: 80.0%)" in out
    assert "✅ app: 90.4% (requires 90.0%)" in out
    assert "All modules meet minimum coverage requirement" in out


def test_run_covgate_passes_module_at_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed = run_covgate([_module(90.0, 90.0)], _policy(), CovgateOptions())
    out = capsys.readouterr().out
    assert passed
    assert "✅ app: 90.0% (requires 90.0%)" in out


def test_run_covgate_fails_when_any_module_is_below(
    capsys: pytest.CaptureFixture[str],
) -> None:
    modules = [
        _module(90.0, 89.99),
        dataclasses.replace(_module(90.0, 90.0), name="parser"),
    ]
    passed = run_covgate(modules, _policy(), CovgateOptions())
    out = capsys.readouterr().out
    assert not passed
    assert "❌ app: 89.99% (requires 90.0%)" in out
    assert "✅ parser: 90.0% (requires 90.0%)" in out
    assert "ERROR: One or more modules are below" in out


@pytest.mark.parametrize(
    ("coverage", "passed"),
    [
        pytest.param(80.0, True, id="at default"),
        pytest.param(79.99, False, id="below default"),
        pytest.param(99.0, True, id="never loose"),
    ],
)
def test_run_covgate_defaults_minimum_without_covgate(
    capsys: pytest.CaptureFixture[str], coverage: float, passed: bool
) -> None:
    result = run_covgate([_module(None, coverage)], _policy(), CovgateOptions())
    out = capsys.readouterr().out
    assert result is passed
    assert f"app: {coverage}% (requires 80.0%)" in out


@pytest.mark.parametrize(
    ("coverage", "passed"),
    [
        pytest.param(90.0, True, id="at minimum"),
        pytest.param(89.99, False, id="below minimum"),
    ],
)
def test_run_covgate_applies_repository_minimum(
    capsys: pytest.CaptureFixture[str], coverage: float, passed: bool
) -> None:
    policy = CoveragePolicy(90.0, {}, frozenset())
    result = run_covgate([_module(None, coverage)], policy, CovgateOptions())
    out = capsys.readouterr().out
    assert result is passed
    assert f"app: {coverage}% (requires 90.0%)" in out


@pytest.mark.parametrize(
    ("threshold", "coverage", "line"),
    [
        pytest.param(85.0, 85.0, "✅ app: 85.0% (requires 85.0%)", id="at its score"),
        pytest.param(0.0, 0.0, "✅ app: 0.0% (requires 0.0%)", id="untested"),
        pytest.param(85.0, 84.99, "❌ app: 84.99% (requires 85.0%)", id="below score"),
        pytest.param(70.0, 85.0, "update .covgate to >= 84.5)", id="loose"),
        pytest.param(85.0, 90.0, "❌ app: 90.0% (reached 90.0%;", id="at minimum"),
        pytest.param(None, 85.0, "❌ app: 85.0% (in coverage_below", id="no covgate"),
    ],
)
def test_run_covgate_checks_listed_module(
    capsys: pytest.CaptureFixture[str],
    threshold: float | None,
    coverage: float,
    line: str,
) -> None:
    policy = CoveragePolicy(90.0, {}, frozenset({"app"}))
    passed = run_covgate([_module(threshold, coverage)], policy, CovgateOptions())
    assert passed is line.startswith("✅")
    assert line in capsys.readouterr().out


def test_run_covgate_fails_unlisted_low_covgate(
    capsys: pytest.CaptureFixture[str],
) -> None:
    policy = CoveragePolicy(90.0, {}, frozenset())
    passed = run_covgate([_module(89.99, 95.0)], policy, CovgateOptions())
    out = capsys.readouterr().out
    assert not passed
    assert "❌ app: 95.0% (.covgate 89.99% is below the repository" in out


def test_run_covgate_passes_exempt_module(
    capsys: pytest.CaptureFixture[str],
) -> None:
    policy = CoveragePolicy(80.0, {"app": "generated"}, frozenset())
    passed = run_covgate([_module(None, 10.0)], policy, CovgateOptions())
    assert passed
    assert "─  app: 10.0% (exempt: generated)" in capsys.readouterr().out


def test_run_covgate_fails_exempt_module_with_covgate(
    capsys: pytest.CaptureFixture[str],
) -> None:
    policy = CoveragePolicy(80.0, {"app": "generated"}, frozenset())
    passed = run_covgate([_module(90.0, 90.0)], policy, CovgateOptions())
    assert not passed
    assert "❌ app: 90.0% (exempt; delete its" in capsys.readouterr().out


def test_run_covgate_fails_unmeasured_entry(
    capsys: pytest.CaptureFixture[str],
) -> None:
    policy = CoveragePolicy(80.0, {"gone": "generated"}, frozenset({"lost"}))
    passed = run_covgate([_module(None, 90.0)], policy, CovgateOptions())
    out = capsys.readouterr().out
    assert not passed
    assert "❌ gone: not measured" in out
    assert "❌ lost: not measured" in out


def test_run_covgate_fails_module_with_loose_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed = run_covgate([_module(90.0, 95.5)], _policy(), CovgateOptions())
    out = capsys.readouterr().out
    line = (
        "❌ app: 95.5% (requires 90.0%; loose: required lags actual by 5.5pp;"
        " update .covgate to >= 95.0)"
    )
    assert not passed
    assert line in out


def test_run_covgate_suggests_minimum_within_tolerance(
    capsys: pytest.CaptureFixture[str],
) -> None:
    opts = CovgateOptions(tightness_tolerance=0.495)
    passed = run_covgate([_module(80.0, 90.07)], _policy(), opts)
    out = capsys.readouterr().out
    assert not passed
    assert "update .covgate to >= 89.58)" in out


@pytest.mark.parametrize(
    ("minimum", "coverage", "tolerance", "passed"),
    [
        pytest.param(90.0, 90.5, 0.5, True, id="at tolerance"),
        pytest.param(80.02, 80.12, 0.1, True, id="at tolerance with float noise"),
        pytest.param(90.0, 90.51, 0.5, False, id="over tolerance"),
        pytest.param(90.0, 92.0, 2.0, True, id="custom tolerance"),
    ],
)
def test_run_covgate_allows_gap_up_to_tolerance(
    minimum: float,
    coverage: float,
    tolerance: float,
    passed: bool,
) -> None:
    opts = CovgateOptions(tightness_tolerance=tolerance)
    assert run_covgate([_module(minimum, coverage)], _policy(), opts) is passed


def test_run_covgate_ignores_loose_without_tightness(
    capsys: pytest.CaptureFixture[str],
) -> None:
    opts = CovgateOptions(tightness=False)
    passed = run_covgate([_module(90.0, 95.5)], _policy(), opts)
    out = capsys.readouterr().out
    assert passed
    assert "✅ app: 95.5% (requires 90.0%)" in out


def _module(threshold: float | None, coverage: float) -> ModuleCoverage:
    return ModuleCoverage(
        name="app",
        covgate_file=Path("src/app/.covgate"),
        threshold=threshold,
        coverage=coverage,
    )


def _policy() -> CoveragePolicy:
    return CoveragePolicy(80.0, {}, frozenset())
