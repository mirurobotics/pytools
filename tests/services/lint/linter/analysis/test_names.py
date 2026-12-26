import typing
from collections.abc import Callable
from typing import Final

import pytest

from pytools.services.lint.linter.analysis import names
from pytools.services.lint.linter.analysis.analysis import CheckInput

type Parse = Callable[[str], CheckInput]

_KINDS: Final = """\
first = 1
class Second[Third]:
    fourth = 1
def fifth(sixth):
    seventh = 1
def test_eighth():
    pass
"""
_MULTILINE_EXCEPT: Final = """\
try:
    pass
except (
    E
) as name:
    pass
"""
_SAME_LINE_EXCEPT: Final = """\
try:
    pass
except (
    E
) as name: pass
"""
_MULTILINE_MATCH_AS: Final = """\
match a:
    case (
        [1]
    ) as name:
        pass
"""
_MAPPING_REST: Final = """\
match a:
    case {
        "k": 1,
        **name
    }:
        pass
"""


def test_scopes_match_the_nested_scope_type() -> None:
    nested = typing.get_args(names._Nested.__value__)
    assert set(names.SCOPES) == set(nested)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param("", True, id="unbound"),
        pytest.param("def len(value): pass\n", False, id="def"),
        pytest.param("len = count\n", False, id="assignment"),
        pytest.param("def run(len): pass\n", False, id="parameter"),
        pytest.param("from sizes import len\n", False, id="import"),
    ],
)
def test_unbound_builtins_drops_rebound_names(
    parse: Parse, source: str, expected: bool
) -> None:
    unbound = names.unbound_builtins(parse(source), frozenset({"len"}))
    assert ("len" in unbound) == expected


def test_declared_names_gives_each_kind_in_line_order(parse: Parse) -> None:
    found = [(name.text, name.kind) for name in names.declared_names(parse(_KINDS))]
    assert found == [
        ("first", names.NameKind.MODULE_VAR),
        ("Second", names.NameKind.CLASS),
        ("Third", names.NameKind.TYPE_PARAM),
        ("fourth", names.NameKind.CLASS_VAR),
        ("fifth", names.NameKind.FUNC),
        ("sixth", names.NameKind.LOCAL_VAR),
        ("seventh", names.NameKind.LOCAL_VAR),
        ("test_eighth", names.NameKind.TEST_FUNC),
    ]


def test_declared_names_binds_dict_comp_walrus_outside(parse: Parse) -> None:
    file = parse("{(first := item): (second := item) for item in items}\n")
    assert {name.text: name.kind for name in names.declared_names(file)} == {
        "first": names.NameKind.MODULE_VAR,
        "second": names.NameKind.MODULE_VAR,
        "item": names.NameKind.LOCAL_VAR,
    }


@pytest.mark.parametrize(
    ("source", "line", "last_line"),
    [
        pytest.param("name = 1\n", 1, 1, id="binding"),
        pytest.param(_MULTILINE_EXCEPT, 5, 5, id="except-header-end"),
        pytest.param(_SAME_LINE_EXCEPT, 5, 5, id="except-same-line-body"),
        pytest.param(_MULTILINE_MATCH_AS, 4, 4, id="match-as-pattern-end"),
        pytest.param(_MAPPING_REST, 2, 5, id="mapping-rest-pattern"),
    ],
)
def test_declared_names_gives_lines(
    parse: Parse, source: str, line: int, last_line: int
) -> None:
    declared = names.declared_names(parse(source))
    assert [(name.line, name.last_line) for name in declared] == [(line, last_line)]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        pytest.param("name", True, id="plain"),
        pytest.param("__init__", True, id="dunder"),
        pytest.param("_name", False, id="leading-underscore"),
        pytest.param("__name", False, id="leading-double-underscore"),
        pytest.param("_name__", False, id="trailing-dunder-only"),
    ],
)
def test_is_public_name(name: str, expected: bool) -> None:
    assert names.is_public_name(name) is expected
