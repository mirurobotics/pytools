import ast
from pathlib import Path
from typing import Final, TypeGuard

from pytools.services.lint.linter.analysis.analysis import (
    CheckInput,
    Diagnostic,
    Rule,
    walk_outside,
)
from pytools.services.lint.linter.analysis.names import alias_name, unbound_builtins
from pytools.services.lint.linter.analysis.nolint import has_nolint_at_or_above

_EXIT_FUNCS: Final = frozenset({"sys.exit", "os._exit", "os.abort", "exit", "quit"})
_EXIT_ERROR: Final = "SystemExit"
_BUILTINS: Final = frozenset({"exit", "quit", _EXIT_ERROR})


def check(file: CheckInput) -> list[Diagnostic]:
    if _is_test_file(Path(file.path)):
        return []
    builtins = {name: name for name in unbound_builtins(file, _BUILTINS)}
    full_names = builtins | _imported_names(file.tree)
    return [
        Diagnostic(
            file.path,
            node.lineno,
            f"{ending} ends the program; raise an error or return an exit code,"
            " since only the __main__ block may end the program",
        )
        for node in walk_outside(_stmts_outside_main_block(file.tree), ())
        if isinstance(node, ast.Call | ast.Raise)
        and (ending := _program_ending(node, full_names)) is not None
        and not _has_nolint(file, node)
    ]


def _is_test_file(path: Path) -> bool:
    return "tests" in path.parent.parts or path.name.startswith("test_")


def _imported_names(tree: ast.Module) -> dict[str, str]:
    full_names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            full_names |= _module_names(node)
        elif isinstance(node, ast.ImportFrom):
            full_names |= _member_names(node)
    return full_names


def _module_names(node: ast.Import) -> dict[str, str]:
    renamed = {alias.asname: alias.name for alias in node.names if alias.asname}
    plain = [alias_name(alias) for alias in node.names if not alias.asname]
    return renamed | {name: name for name in plain}


def _member_names(node: ast.ImportFrom) -> dict[str, str]:
    module = "." * node.level + (node.module or "")
    return {
        alias.asname or alias.name: _qualified(module, alias.name)
        for alias in node.names
    }


def _stmts_outside_main_block(tree: ast.Module) -> list[ast.stmt]:
    return [
        part
        for stmt in tree.body
        for part in (stmt.orelse if _is_main_block(stmt) else [stmt])
    ]


def _is_main_block(stmt: ast.stmt) -> TypeGuard[ast.If]:
    match stmt:
        case ast.If(
            test=ast.Compare(
                left=ast.Name(id="__name__"),
                ops=[ast.Eq()],
                comparators=[ast.Constant(value="__main__")],
            )
        ):
            return True
        case _:
            return False


def _program_ending(
    node: ast.Call | ast.Raise, full_names: dict[str, str]
) -> str | None:
    if isinstance(node, ast.Call):
        func = _full_name(node.func, full_names)
        return func if func in _EXIT_FUNCS else None
    raised = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
    error = _full_name(raised, full_names)
    return error if error == _EXIT_ERROR else None


def _full_name(expr: ast.expr | None, full_names: dict[str, str]) -> str | None:
    match expr:
        case ast.Name(id=name):
            return full_names.get(name)
        case ast.Attribute(value=ast.Name(id=name), attr=attr) if name in full_names:
            return _qualified(full_names[name], attr)
        case _:
            return None


def _qualified(module: str, name: str) -> str:
    return name if module == "builtins" else f"{module}.{name}"


def _has_nolint(file: CheckInput, node: ast.Call | ast.Raise) -> bool:
    last = node.end_lineno or node.lineno
    return has_nolint_at_or_above(file, Rule.PROGRAMEXIT, node.lineno, last)
