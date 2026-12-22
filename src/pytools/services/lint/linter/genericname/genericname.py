from pathlib import Path
from typing import Final

from pytools.services.lint.linter.analysis.analysis import (
    CheckInput,
    Diagnostic,
    Rule,
    module_header_end,
)
from pytools.services.lint.linter.analysis.nolint import has_nolint_on_lines

_GENERIC_NAMES: Final = frozenset(
    {"util", "utils", "helper", "helpers", "common", "misc"}
)


def check(file: CheckInput) -> list[Diagnostic]:
    """Report each folder or module in the file's path that has a generic name."""
    path = Path(file.path)
    names = [*path.parent.parts, path.stem]
    generic = [name for name in names if name.lstrip("_") in _GENERIC_NAMES]
    if has_nolint_on_lines(file.comments, Rule.GENERICNAME, 1, module_header_end(file)):
        return []
    return [Diagnostic(file.path, 1, _message(name)) for name in generic]


def _message(name: str) -> str:
    return f'name "{name}" is generic; name it for what it holds'
