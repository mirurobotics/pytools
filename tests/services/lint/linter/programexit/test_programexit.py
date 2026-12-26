import dataclasses
from collections.abc import Callable
from typing import Final

import pytest

from pytools.services.lint.linter.analysis.analysis import CheckInput, Diagnostic
from pytools.services.lint.linter.programexit import programexit

type Parse = Callable[[str], CheckInput]

_MAIN_BLOCK: Final = """\
import sys

if __name__ == "__main__":
    sys.exit(1)
else:
    sys.exit(2)
"""
_NESTED: Final = """\
class Store:
    def load(self):
        def inner():
            exit()
        raise SystemExit
"""


@pytest.mark.parametrize(
    ("source", "ending"),
    [
        pytest.param("import sys; sys.exit(1)\n", "sys.exit", id="sys-exit"),
        pytest.param("import sys as s; s.exit()\n", "sys.exit", id="renamed-module"),
        pytest.param("from sys import exit; exit()\n", "sys.exit", id="imported"),
        pytest.param("from sys import exit as e; e()\n", "sys.exit", id="renamed"),
        pytest.param("import os; os._exit(1)\n", "os._exit", id="os-exit"),
        pytest.param("import os.path; os.abort()\n", "os.abort", id="os-abort"),
        pytest.param("exit(1)\n", "exit", id="builtin-exit"),
        pytest.param("quit()\n", "quit", id="builtin-quit"),
        pytest.param("from builtins import quit; quit()\n", "quit", id="from-builtins"),
        pytest.param("import builtins; builtins.exit()\n", "exit", id="builtins-attr"),
        pytest.param("raise SystemExit\n", "SystemExit", id="raise-class"),
        pytest.param("raise SystemExit('x')\n", "SystemExit", id="raise-instance"),
        pytest.param("if debug: exit()\n", "exit", id="other-if"),
        pytest.param(
            "if __name__ != '__main__': exit()\n", "exit", id="not-main-block"
        ),
    ],
)
def test_check_reports_program_exits(parse: Parse, source: str, ending: str) -> None:
    assert programexit.check(parse(source)) == [_exit(1, ending)]


def test_check_reports_nested_exits_in_line_order(parse: Parse) -> None:
    diags = programexit.check(parse(_NESTED))
    assert diags == [_exit(4, "exit"), _exit(5, "SystemExit")]


def test_check_allows_only_main_block(parse: Parse) -> None:
    assert programexit.check(parse(_MAIN_BLOCK)) == [_exit(6, "sys.exit")]


def _exit(line: int, ending: str) -> Diagnostic:
    return Diagnostic(
        "a.py",
        line,
        f"{ending} ends the program; raise an error or return an exit code,"
        " since only the __main__ block may end the program",
    )


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("raise ValueError('x')\n", id="other-error"),
        pytest.param("try: f()\nexcept SystemExit: raise\n", id="caught"),
        pytest.param("def exit(): ...\nexit()\n", id="own-function"),
        pytest.param("from .shell import exit\nexit()\n", id="own-import"),
        pytest.param("import sys\nsys.stdout.write('x')\n", id="other-sys-call"),
        pytest.param("parser.exit()\n", id="method"),
        pytest.param("f()()\n", id="called-result"),
    ],
)
def test_check_allows_other_code(parse: Parse, source: str) -> None:
    assert programexit.check(parse(source)) == []


@pytest.mark.parametrize("path", ["tests/conftest.py", "src/test_app.py"])
def test_check_skips_test_files(parse: Parse, path: str) -> None:
    file = dataclasses.replace(parse("exit()\n"), path=path)
    assert programexit.check(file) == []


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("exit()  # nolint: programexit\n", id="same-line"),
        pytest.param("# nolint: programexit\nexit()\n", id="line-above"),
        pytest.param("exit(\n    1\n)  # nolint: programexit\n", id="last-line"),
    ],
)
def test_check_respects_nolint(parse: Parse, source: str) -> None:
    assert programexit.check(parse(source)) == []
