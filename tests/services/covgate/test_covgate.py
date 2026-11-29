import dataclasses
from pathlib import Path

import pytest

from pytools.services.covgate.covgate import CovgateOptions, run_covgate
from pytools.services.pytestcov.pytestcov import ModuleCoverage


def test_run_covgate_passes_module_above_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(90.0, 90.4)], _opts(), capsys)
    assert passed
    assert "Checking per-module coverage (default minimum: 80.0%)" in out
    assert "✅ app: 90.4% (requires 90.0%)" in out
    assert "All modules meet minimum coverage requirement" in out


def test_run_covgate_passes_module_at_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(90.0, 90.0)], _opts(), capsys)
    assert passed
    assert "✅ app: 90.0% (requires 90.0%)" in out


def test_run_covgate_fails_when_any_module_is_below(
    capsys: pytest.CaptureFixture[str],
) -> None:
    modules = [
        _module(90.0, 89.99),
        dataclasses.replace(_module(90.0, 90.0), name="parser"),
    ]
    passed, out = _check(modules, _opts(), capsys)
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
def test_run_covgate_uses_default_threshold_without_covgate(
    capsys: pytest.CaptureFixture[str], coverage: float, passed: bool
) -> None:
    result, out = _check([_module(None, coverage)], _opts(), capsys)
    assert result is passed
    assert f"app: {coverage}% (requires 80.0%)" in out


def test_run_covgate_passes_module_at_zero_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(0.0, 0.0)], _opts(), capsys)
    assert passed
    assert "✅ app: 0.0% (requires 0.0%)" in out


def test_run_covgate_fails_module_with_loose_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(90.0, 95.5)], _opts(), capsys)
    line = (
        "❌ app: 95.5% (requires 90.0%; loose: required lags actual by 5.5pp;"
        " update .covgate to >= 95.0)"
    )
    assert not passed
    assert line in out


@pytest.mark.parametrize(
    ("coverage", "tolerance", "passed"),
    [
        pytest.param(90.5, 0.5, True, id="at tolerance"),
        pytest.param(90.51, 0.5, False, id="over tolerance"),
        pytest.param(92.0, 2.0, True, id="custom tolerance"),
    ],
)
def test_run_covgate_allows_gap_up_to_tolerance(
    capsys: pytest.CaptureFixture[str], coverage: float, tolerance: float, passed: bool
) -> None:
    opts = dataclasses.replace(_opts(), tightness_tolerance=tolerance)
    result, _out = _check([_module(90.0, coverage)], opts, capsys)
    assert result is passed


def test_run_covgate_passes_loose_minimum_without_tightness(
    capsys: pytest.CaptureFixture[str],
) -> None:
    opts = dataclasses.replace(_opts(), tightness=False)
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


def _opts() -> CovgateOptions:
    return CovgateOptions(
        default_threshold=80.0, tightness=True, tightness_tolerance=0.5
    )


def _module(threshold: float | None, coverage: float) -> ModuleCoverage:
    return ModuleCoverage(
        name="app",
        covgate_file=Path("src/app/.covgate"),
        threshold=threshold,
        coverage=coverage,
    )
