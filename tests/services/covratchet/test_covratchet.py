from dataclasses import replace
from pathlib import Path

import pytest

from pytools.services.covpolicy.covpolicy import CoveragePolicy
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


@pytest.mark.parametrize(
    ("name", "coverage", "text"),
    [
        pytest.param("app", 89.99, "89.99\n", id="below minimum"),
        pytest.param("gen", 95.5, "50\n", id="exempt"),
    ],
)
def test_run_covratchet_creates_no_ineligible_covgate(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
    coverage: float,
    text: str,
) -> None:
    old_file = tmp_path / ".covgate"
    old_file.write_text("50\n")
    old = replace(_module(old_file, 50.0, coverage), name=name)
    new = replace(old, covgate_file=tmp_path / "new.covgate", threshold=None)
    out = _ratchet([old, new], capsys)
    assert not new.covgate_file.exists()
    assert old_file.read_text() == text
    assert f"─  {name}: {coverage}% (no .covgate)" in out


def _ratchet(modules: list[ModuleCoverage], capsys: pytest.CaptureFixture[str]) -> str:
    run_covratchet(modules, _policy())
    return capsys.readouterr().out


def test_run_covratchet_fails_on_unwritable_covgate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    covgate_file = tmp_path / "missing" / ".covgate"
    with pytest.raises(CoverageError):
        run_covratchet([_module(covgate_file, 90.0, 95.5)], _policy())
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


def _policy() -> CoveragePolicy:
    return CoveragePolicy(90.0, {"gen": "generated"}, frozenset({"app"}))
