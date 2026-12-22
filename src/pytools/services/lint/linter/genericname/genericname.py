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
    """Report the file if its package or module name says nothing about its contents."""
    path = Path(file.path)
    is_package = path.name == "__init__.py"
    name = path.parent.resolve().name if is_package else path.stem
    if name.lstrip("_") not in _GENERIC_NAMES:
        return []
    if has_nolint_on_lines(file.comments, Rule.GENERICNAME, 1, module_header_end(file)):
        return []
    kind = "package" if is_package else "module"
    message = f'{kind} name "{name}" is generic; name it after what it holds'
    return [Diagnostic(file.path, 1, message)]
