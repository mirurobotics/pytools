import dataclasses
from collections.abc import Callable
from typing import Final

import pytest

from pytools.services.lint.linter.analysis.analysis import CheckInput, Diagnostic
from pytools.services.lint.linter.genericname import genericname

type Parse = Callable[[str], CheckInput]

_SOURCE: Final = "a = 1\n"


@pytest.mark.parametrize(
    ("path", "names"),
    [
        pytest.param("pkg/util.py", ["util"], id="util"),
        pytest.param("pkg/utils.py", ["utils"], id="utils"),
        pytest.param("pkg/helper.py", ["helper"], id="helper"),
        pytest.param("pkg/helpers.py", ["helpers"], id="helpers"),
        pytest.param("pkg/common.py", ["common"], id="common"),
        pytest.param("pkg/misc.py", ["misc"], id="misc"),
        pytest.param("utils/a.py", ["utils"], id="top-folder"),
        pytest.param("pkg/utils/sub/a.py", ["utils"], id="nested-folder"),
        pytest.param("pkg/utils/__init__.py", ["utils"], id="package-init"),
        pytest.param("pkg/_utils.py", ["_utils"], id="private-module"),
        pytest.param("__common/a.py", ["__common"], id="private-folder"),
        pytest.param("common/pkg/utils.py", ["common", "utils"], id="two-names"),
    ],
)
def test_check_reports_generic_names(parse: Parse, path: str, names: list[str]) -> None:
    file = dataclasses.replace(parse(_SOURCE), path=path)
    assert genericname.check(file) == [_generic(path, name) for name in names]


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("pkg/a.py", id="descriptive"),
        pytest.param("pkg/string_utils.py", id="suffix"),
        pytest.param("pkg/utils_string.py", id="prefix"),
        pytest.param("tests/test_utils.py", id="test-module"),
        pytest.param("string_utils/a.py", id="folder-suffix"),
    ],
)
def test_check_skips_other_names(parse: Parse, path: str) -> None:
    file = dataclasses.replace(parse(_SOURCE), path=path)
    assert genericname.check(file) == []


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("# nolint: genericname\n" + _SOURCE, id="line-1"),
        pytest.param("a = 1  # nolint: genericname\n", id="first-statement-line"),
        pytest.param("\n# nolint: genericname\n", id="no-statements"),
    ],
)
def test_check_skips_file_with_nolint(parse: Parse, source: str) -> None:
    file = dataclasses.replace(parse(source), path="common/utils.py")
    assert genericname.check(file) == []


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("# nolint: filelen\n" + _SOURCE, id="other-rule"),
        pytest.param(
            _SOURCE + "b = 2  # nolint: genericname\n", id="after-first-statement"
        ),
    ],
)
def test_check_reports_file_without_its_nolint(parse: Parse, source: str) -> None:
    file = dataclasses.replace(parse(source), path="utils.py")
    assert genericname.check(file) == [_generic("utils.py", "utils")]


def _generic(path: str, name: str) -> Diagnostic:
    return Diagnostic(path, 1, f'name "{name}" is generic; name it for what it holds')
