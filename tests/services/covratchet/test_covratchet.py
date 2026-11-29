from pathlib import Path

import pytest

from pytools.services.covratchet.covratchet import run_covratchet
from pytools.services.pytestcov.pytestcov import (
    CoverageError,
    Min,
    ModuleCoverage,
    Skip,
    Threshold,
)


def test_run_covratchet_raises_minimum_below_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "90\n")
    out = _ratchet([_module(covgate_file, Min(90.0), 95.5)], capsys)
    assert covgate_file.read_text() == "95.5\n"
    assert "⬆️  app: 90.0% → 95.5%" in out
    assert "Done. Updated: 1, Unchanged: 0" in out


def test_run_covratchet_keeps_minimum_above_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "90\n")
    out = _ratchet([_module(covgate_file, Min(90.0), 85.0)], capsys)
    assert covgate_file.read_text() == "90\n"
    assert "─  app: 85.0% (threshold: 90.0%)" in out
    assert "Done. Updated: 0, Unchanged: 1" in out


def test_run_covratchet_keeps_minimum_at_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "90\n")
    _ratchet([_module(covgate_file, Min(90.0), 90.0)], capsys)
    assert covgate_file.read_text() == "90\n"


def test_run_covratchet_keeps_minimum_without_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "90\n")
    out = _ratchet([_module(covgate_file, Min(90.0), None)], capsys)
    assert covgate_file.read_text() == "90\n"
    assert "─  app: 0.0% (threshold: 90.0%)" in out


def test_run_covratchet_skips_zero_threshold(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "0\n")
    out = _ratchet([_module(covgate_file, Skip(), 50.0)], capsys)
    assert covgate_file.read_text() == "0\n"
    assert "⏭️  app: skipped (threshold: 0)" in out
    assert "Done. Updated: 0, Unchanged: 1" in out


def _write_covgate(directory: Path, content: str) -> Path:
    covgate_file = directory / ".covgate"
    covgate_file.write_text(content)
    return covgate_file


def _ratchet(modules: list[ModuleCoverage], capsys: pytest.CaptureFixture[str]) -> str:
    run_covratchet(modules)
    return capsys.readouterr().out


def test_run_covratchet_fails_on_unwritable_covgate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = tmp_path / "missing" / ".covgate"
    with pytest.raises(CoverageError):
        run_covratchet([_module(covgate_file, Min(90.0), 95.5)])
    assert "Done." not in capsys.readouterr().out


def _module(
    covgate_file: Path, threshold: Threshold, coverage: float | None
) -> ModuleCoverage:
    return ModuleCoverage(
        name="app",
        covgate_file=covgate_file,
        threshold=threshold,
        coverage=coverage,
    )
