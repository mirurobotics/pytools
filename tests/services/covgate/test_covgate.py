import dataclasses
from pathlib import Path

import pytest

from pytools.services.covgate.covgate import CovgateOptions, run_covgate
from pytools.services.pytestcov.pytestcov import CoverageError, ModuleCoverage


def test_run_covgate_passes_module_above_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed = _passes([_module(90.0, 90.4)], 80.0, CovgateOptions())
    out = capsys.readouterr().out
    assert passed
    assert "Checking per-module coverage (minimum: 80.0%)" in out
    assert "✅ app: 90.4% (requires 90.0%)" in out
    assert "All modules meet minimum coverage requirement" in out


def test_run_covgate_passes_module_at_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed = _passes([_module(90.0, 90.0)], 80.0, CovgateOptions())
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
    with pytest.raises(CoverageError) as raised:
        run_covgate(modules, 80.0, CovgateOptions())
    out = capsys.readouterr().out
    assert str(raised.value)
    assert "❌ app: 89.99% (requires 90.0%)" in out
    assert "✅ parser: 90.0% (requires 90.0%)" in out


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
    result = _passes([_module(None, coverage)], 80.0, CovgateOptions())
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
    result = _passes([_module(None, coverage)], 90.0, CovgateOptions())
    out = capsys.readouterr().out
    assert result is passed
    assert f"app: {coverage}% (requires 90.0%)" in out


@pytest.mark.parametrize(
    "coverage",
    [
        pytest.param(95.0, id="coverage above repository"),
        pytest.param(89.99, id="coverage below repository"),
    ],
)
def test_run_covgate_fails_covgate_below_repository(
    capsys: pytest.CaptureFixture[str], coverage: float
) -> None:
    passed = _passes([_module(89.99, coverage)], 90.0, CovgateOptions())
    out = capsys.readouterr().out
    assert not passed
    assert f"❌ app: {coverage}% (.covgate 89.99% is below the repository" in out


def test_run_covgate_fails_module_with_loose_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed = _passes([_module(90.0, 95.5)], 80.0, CovgateOptions())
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
    passed = _passes([_module(80.0, 90.07)], 80.0, opts)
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
    assert _passes([_module(minimum, coverage)], 80.0, opts) is passed


def test_run_covgate_ignores_loose_without_tightness(
    capsys: pytest.CaptureFixture[str],
) -> None:
    opts = CovgateOptions(tightness=False)
    passed = _passes([_module(90.0, 95.5)], 80.0, opts)
    out = capsys.readouterr().out
    assert passed
    assert "✅ app: 95.5% (requires 90.0%)" in out


def _passes(
    modules: list[ModuleCoverage], min_coverage: float, opts: CovgateOptions
) -> bool:
    try:
        run_covgate(modules, min_coverage, opts)
    except CoverageError:
        return False
    return True


def _module(threshold: float | None, coverage: float) -> ModuleCoverage:
    return ModuleCoverage(
        name="app",
        covgate_file=Path("src/app/.covgate"),
        threshold=threshold,
        coverage=coverage,
    )
