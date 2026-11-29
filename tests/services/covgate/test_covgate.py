import dataclasses
from pathlib import Path

import pytest

from pytools.services.covgate.covgate import run_covgate
from pytools.services.pytestcov.pytestcov import Min, ModuleCoverage, Skip, Threshold


def test_run_covgate_passes_module_above_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(Min(90.0), 95.5)], capsys)
    assert passed
    assert "✅ app: 95.5% (requires 90.0%)" in out
    assert "All modules meet minimum coverage requirement" in out


def test_run_covgate_passes_module_at_its_minimum(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(Min(90.0), 90.0)], capsys)
    assert passed
    assert "✅ app: 90.0% (requires 90.0%)" in out


def test_run_covgate_fails_when_any_module_is_below(
    capsys: pytest.CaptureFixture[str],
) -> None:
    modules = [
        _module(Min(90.0), 89.99),
        dataclasses.replace(_module(Min(90.0), 95.0), name="parser"),
    ]
    passed, out = _check(modules, capsys)
    assert not passed
    assert "❌ app: 89.99% (requires 90.0%)" in out
    assert "✅ parser: 95.0% (requires 90.0%)" in out
    assert "ERROR: One or more modules are below" in out


def test_run_covgate_skips_module_with_zero_threshold(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(Skip(), 10.0)], capsys)
    assert passed
    assert "⏭️  app: skipped (threshold: 0)" in out


def test_run_covgate_warns_when_module_has_no_coverage(
    capsys: pytest.CaptureFixture[str],
) -> None:
    passed, out = _check([_module(Min(90.0), None)], capsys)
    assert passed
    assert "⚠️  app: no source files found in coverage data" in out


def _check(
    modules: list[ModuleCoverage], capsys: pytest.CaptureFixture[str]
) -> tuple[bool, str]:
    passed = run_covgate(modules)
    return passed, capsys.readouterr().out


def _module(threshold: Threshold, coverage: float | None) -> ModuleCoverage:
    return ModuleCoverage(
        name="app",
        covgate_file=Path("src/app/.covgate"),
        threshold=threshold,
        coverage=coverage,
    )
