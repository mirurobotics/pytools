import dataclasses
from pathlib import Path

import pytest

from pytools.services.covgate.covgate import CovgateOptions, run_covgate
from pytools.services.pytestcov.pytestcov import ModuleCoverage


def test_run_covgate_passes_module_above_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(90.0, 90.4)], CovgateOptions(), capsys)
    assert passed
    assert "Checking per-module coverage (default minimum: 80.0%)" in out
    assert "✅ app: 90.4% (requires 90.0%)" in out
    assert "All modules meet minimum coverage requirement" in out


def test_run_covgate_passes_module_at_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(90.0, 90.0)], CovgateOptions(), capsys)
    assert passed
    assert "✅ app: 90.0% (requires 90.0%)" in out


def test_run_covgate_fails_when_any_module_is_below(
    capsys: pytest.CaptureFixture[str],
) -> None:
    modules = [
        _module(90.0, 89.99),
        dataclasses.replace(_module(90.0, 90.0), name="parser"),
    ]
    passed, out = _check(modules, CovgateOptions(), capsys)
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
    result, out = _check([_module(None, coverage)], CovgateOptions(), capsys)
    assert result is passed
    assert f"app: {coverage}% (requires 80.0%)" in out


@pytest.mark.parametrize(
    ("coverage", "passed"),
    [
        pytest.param(70.0, True, id="at default"),
        pytest.param(69.99, False, id="below default"),
    ],
)
def test_run_covgate_applies_custom_default(
    capsys: pytest.CaptureFixture[str], coverage: float, passed: bool
) -> None:
    opts = CovgateOptions(default_threshold=70.0)
    result, out = _check([_module(None, coverage)], opts, capsys)
    assert result is passed
    assert f"app: {coverage}% (requires 70.0%)" in out


def test_run_covgate_passes_module_at_zero_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(0.0, 0.0)], CovgateOptions(), capsys)
    assert passed
    assert "✅ app: 0.0% (requires 0.0%)" in out


def test_run_covgate_fails_loose_zero_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(0.0, 50.0)], CovgateOptions(), capsys)
    assert not passed
    assert "❌ app: 50.0% (requires 0.0%; loose:" in out


def test_run_covgate_fails_module_with_loose_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(90.0, 95.5)], CovgateOptions(), capsys)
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
    passed, out = _check([_module(80.0, 90.07)], opts, capsys)
    assert not passed
    assert "update .covgate to >= 89.58)" in out


@pytest.mark.parametrize(
    ("minimum", "coverage", "tolerance", "passed"),
    [
        pytest.param(90.0, 90.5, 0.5, True, id="at tolerance"),
        pytest.param(15.51, 16.01, 0.5, True, id="at tolerance with float noise"),
        pytest.param(90.0, 90.51, 0.5, False, id="over tolerance"),
        pytest.param(90.0, 92.0, 2.0, True, id="custom tolerance"),
    ],
)
def test_run_covgate_allows_gap_up_to_tolerance(
    capsys: pytest.CaptureFixture[str],
    minimum: float,
    coverage: float,
    tolerance: float,
    passed: bool,
) -> None:
    opts = CovgateOptions(tightness_tolerance=tolerance)
    result, _out = _check([_module(minimum, coverage)], opts, capsys)
    assert result is passed


def test_run_covgate_ignores_loose_without_tightness(
    capsys: pytest.CaptureFixture[str],
) -> None:
    opts = CovgateOptions(tightness=False)
    passed, out = _check([_module(90.0, 95.5)], opts, capsys)
    assert passed
    assert "✅ app: 95.5% (requires 90.0%)" in out


def _check(
    modules: list[ModuleCoverage],
    opts: CovgateOptions,
    capsys: pytest.CaptureFixture[str],
) -> tuple[bool, str]:
    passed = run_covgate(modules, opts)
    return passed, capsys.readouterr().out


def _module(threshold: float | None, coverage: float) -> ModuleCoverage:
    return ModuleCoverage(
        name="app",
        covgate_file=Path("src/app/.covgate"),
        threshold=threshold,
        coverage=coverage,
    )
