import runpy
import sys

import pytest

from pytools import __main__ as entry
from pytools.services.lint.lint import LintError
from pytools.services.pytestcov.pytestcov import CoverageError


def test_main_runs_command_line_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    argvs: list[list[str]] = []
    monkeypatch.setattr(entry, "run", argvs.append)
    monkeypatch.setattr(sys, "argv", ["pytools", "lint", "--no-fix"])
    assert entry.main() == 0
    assert argvs == [["lint", "--no-fix"]]


@pytest.mark.parametrize(
    "err", [CoverageError("too low"), LintError("too low")], ids=["coverage", "lint"]
)
def test_main_returns_one_on_command_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], err: Exception
) -> None:
    def fail(_argv: list[str]) -> None:
        raise err

    monkeypatch.setattr(entry, "run", fail)
    assert entry.main() == 1
    assert capsys.readouterr().err == "too low\n"


def test_main_runs_as_script(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["pytools", "--help"])
    with pytest.raises(SystemExit) as raised:
        runpy.run_path(entry.__file__, run_name="__main__")
    assert raised.value.code == 0
