import ast
from typing import Final

from pytools.services.lint.linter.analysis.analysis import (
    CheckInput,
    Diagnostic,
    Rule,
    functions,
)
from pytools.services.lint.linter.analysis.nolint import has_def_nolint

_TUPLES: Final = frozenset({"tuple", "Tuple"})
_UNIONS: Final = frozenset({"Optional", "Union"})


def check(file: CheckInput) -> list[Diagnostic]:
    found = [func for func in functions(file.tree) if _is_multi_value(func.returns)]
    return [
        Diagnostic(
            file.path,
            func.lineno,
            f"function {func.name} returns several values;"
            " return one named type, such as a dataclass",
        )
        for func in found
        if not has_def_nolint(file, func, Rule.RETVALS)
    ]


def _is_multi_value(annotation: ast.expr | None) -> bool:
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        return _is_multi_value(_parse_quoted(annotation.value))
    if isinstance(annotation, ast.BinOp):
        return _is_multi_value(annotation.left) or _is_multi_value(annotation.right)
    if not isinstance(annotation, ast.Subscript):
        return False
    params = annotation.slice
    args = params.elts if isinstance(params, ast.Tuple) else [params]
    name = _type_name(annotation.value)
    if name in _TUPLES:
        return len(args) > 1 and not _is_ellipsis(args[-1])
    if name == "Annotated":
        return _is_multi_value(args[0])
    return name in _UNIONS and any(_is_multi_value(arg) for arg in args)


def _parse_quoted(text: str) -> ast.expr | None:
    try:
        return ast.parse(f"({text})", mode="eval").body
    except SyntaxError:
        return None


def _type_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else None


def _is_ellipsis(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is Ellipsis
