import ast

from pytools.services.lint.linter.analysis.analysis import (
    CheckInput,
    Diagnostic,
    Rule,
    functions,
)
from pytools.services.lint.linter.analysis.nolint import has_def_nolint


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
    if not isinstance(annotation, ast.Subscript) or not _is_tuple(annotation.value):
        return False
    params = annotation.slice
    args = params.elts if isinstance(params, ast.Tuple) else [params]
    return len(args) > 1 and not _is_ellipsis(args[-1])


def _parse_quoted(text: str) -> ast.expr | None:
    try:
        return ast.parse(f"({text})", mode="eval").body
    except (SyntaxError, UnicodeEncodeError, RecursionError, MemoryError):
        return None


def _is_tuple(node: ast.expr) -> bool:
    return isinstance(node, ast.Name) and node.id == "tuple"


def _is_ellipsis(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is Ellipsis
