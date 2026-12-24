from collections.abc import Callable
from typing import Final

import pytest

from pytools.services.lint.linter.analysis.analysis import CheckInput, Diagnostic
from pytools.services.lint.linter.retvals import retvals

type Parse = Callable[[str], CheckInput]

_PAIR: Final = "def f() -> tuple[int, str]: ...\n"
_NESTED: Final = """\
class Store:
    async def load(self) -> tuple[int, str]:
        def inner() -> tuple[int, str]: ...
"""
_NOLINT_AFTER_SIGNATURE: Final = """\
def f(
    a: int,
) -> tuple[int, str]:  # nolint: retvals
    return a, ""
"""


@pytest.mark.parametrize(
    "annotation",
    [
        pytest.param("tuple[int, str]", id="two"),
        pytest.param("tuple[int, str, bool]", id="three"),
        pytest.param("tuple[int, str] | None", id="union-left"),
        pytest.param("None | tuple[int, str]", id="union-right"),
        pytest.param("'tuple[int, str]'", id="quoted"),
        pytest.param("'tuple[int, str] | None'", id="quoted-union"),
        pytest.param("'tuple[int, str]' | None", id="quoted-in-union"),
        pytest.param("'''tuple[int, str]\n| None'''", id="quoted-multiline"),
        pytest.param("tuple[int, *Ts]", id="unpacked"),
    ],
)
def test_check_reports_several_values(parse: Parse, annotation: str) -> None:
    file = parse(f"def f() -> {annotation}: ...\n")
    assert retvals.check(file) == [_several(1, "f")]


def test_check_reports_nested_functions_in_line_order(parse: Parse) -> None:
    diags = retvals.check(parse(_NESTED))
    assert diags == [_several(2, "load"), _several(3, "inner")]


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("def f(): ...\n", id="unannotated"),
        pytest.param("def f() -> int | None: ...\n", id="union"),
        pytest.param("def f() -> tuple: ...\n", id="bare-tuple"),
        pytest.param("def f() -> tuple[()]: ...\n", id="empty-tuple"),
        pytest.param("def f() -> tuple[int]: ...\n", id="one-element"),
        pytest.param("def f() -> tuple[int, ...]: ...\n", id="variable-length"),
        pytest.param("def f() -> list[tuple[int, str]]: ...\n", id="list-of-tuples"),
        pytest.param("def f() -> dict[int, str]: ...\n", id="dict"),
        pytest.param("def f() -> 'int': ...\n", id="quoted"),
        pytest.param("def f() -> 'tuple[int, str': ...\n", id="quoted-unparsable"),
        pytest.param(r"def f() -> '\ud800': ...", id="quoted-surrogate"),
        pytest.param("def f(a: tuple[int, str]) -> int: ...\n", id="parameter"),
    ],
)
def test_check_skips_one_value(parse: Parse, source: str) -> None:
    assert retvals.check(parse(source)) == []


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            "def f() -> tuple[int, str]: ...  # nolint: retvals\n", id="def-line"
        ),
        pytest.param("# nolint: retvals\n" + _PAIR, id="line-above"),
        pytest.param(_NOLINT_AFTER_SIGNATURE, id="after-signature"),
    ],
)
def test_check_skips_function_with_nolint(parse: Parse, source: str) -> None:
    assert retvals.check(parse(source)) == []


def test_check_reports_function_with_other_nolint(parse: Parse) -> None:
    file = parse("# nolint: funclen\n" + _PAIR)
    assert retvals.check(file) == [_several(2, "f")]


def _several(line: int, name: str) -> Diagnostic:
    message = (
        f"function {name} returns several values;"
        " return one named type, such as a dataclass"
    )
    return Diagnostic("a.py", line, message)
