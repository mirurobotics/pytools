from pathlib import Path

import pytest

from pytools.services.covratchet.covratchet import run_covratchet
from pytools.services.pytestcov.pytestcov import CoverageError, ModuleCoverage


@pytest.mark.parametrize(
    ("content", "minimum"),
    [
        pytest.param("90\n", 90.0, id="minimum"),
        pytest.param("0\n", 0.0, id="zero"),
    ],
)
def test_run_covratchet_raises_minimum_below_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str, minimum: float
) -> None:
    covgate_file = _write_covgate(tmp_path, content)
    out = _ratchet([_module(covgate_file, minimum, 95.5)], capsys)
    assert covgate_file.read_text() == "95.5\n"
    assert f"⬆️  app: {minimum}% → 95.5%" in out
    assert "Done. Updated: 1, Unchanged: 0" in out


def test_run_covratchet_raises_low_covgate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "50\n")
    _ratchet([_module(covgate_file, 50.0, 89.99)], capsys)
    assert covgate_file.read_text() == "89.99\n"


def test_run_covratchet_keeps_minimum_above_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "90\n")
    out = _ratchet([_module(covgate_file, 90.0, 85.0)], capsys)
    assert covgate_file.read_text() == "90\n"
    assert "─  app: 85.0% (threshold: 90.0%)" in out
    assert "Done. Updated: 0, Unchanged: 1" in out


def test_run_covratchet_keeps_minimum_at_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = _write_covgate(tmp_path, "90\n")
    _ratchet([_module(covgate_file, 90.0, 90.0)], capsys)
    assert covgate_file.read_text() == "90\n"


def _write_covgate(directory: Path, content: str) -> Path:
    covgate_file = directory / ".covgate"
    covgate_file.write_text(content)
    return covgate_file


def test_run_covratchet_writes_new_covgate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = tmp_path / ".covgate"
    out = _ratchet([_module(covgate_file, None, 90.0)], capsys)
    assert covgate_file.read_text() == "90.0\n"
    assert "🆕 app: 90.0%" in out
    assert "Done. Updated: 1, Unchanged: 0" in out


def test_run_covratchet_writes_none_below_minimum(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = tmp_path / ".covgate"
    out = _ratchet([_module(covgate_file, None, 89.99)], capsys)
    assert not covgate_file.exists()
    assert "─  app: 89.99% (no .covgate)" in out


def _ratchet(modules: list[ModuleCoverage], capsys: pytest.CaptureFixture[str]) -> str:
    run_covratchet(modules, 90.0)
    return capsys.readouterr().out


def test_run_covratchet_fails_on_unwritable_covgate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = tmp_path / "missing" / ".covgate"
    with pytest.raises(CoverageError):
        run_covratchet([_module(covgate_file, 90.0, 95.5)], 90.0)
    assert "Done." not in capsys.readouterr().out


def _module(
    covgate_file: Path, threshold: float | None, coverage: float
) -> ModuleCoverage:
    return ModuleCoverage(
        name="app",
        covgate_file=covgate_file,
        threshold=threshold,
        coverage=coverage,
    )
