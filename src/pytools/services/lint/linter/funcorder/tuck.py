from dataclasses import dataclass

from pytools.services.lint.linter.funcorder.model import Model


def tuck(model: Model, trees: list[list[int]], waits: dict[int, set[int]]) -> set[int]:
    """Move classes with methods in place below their last user's tree; return those."""
    moved: set[int] = set()
    while (found := _next_tuck(model, trees, waits)) is not None:
        tree = trees.pop(found.start)
        trees[found.last].extend(tree)
        moved.add(tree[0])
    return moved


@dataclass(frozen=True)
class _Tuck:
    start: int
    last: int


def _next_tuck(
    model: Model, trees: list[list[int]], waits: dict[int, set[int]]
) -> _Tuck | None:
    for cls in sorted(model.classes.tucked):
        start = next((pos for pos, tree in enumerate(trees) if tree[0] == cls), None)
        if start is None:
            continue
        last = _last_user_tree(model, trees[:start], cls)
        if last is not None and _is_tuckable(model, trees, waits, start, last):
            return _Tuck(start, last)
    return None


def _last_user_tree(model: Model, trees: list[list[int]], cls: int) -> int | None:
    users = set(model.classes.tucked[cls])
    found = [pos for pos, tree in enumerate(trees) if not users.isdisjoint(tree)]
    return max(found, default=None)


def _is_tuckable(
    model: Model,
    trees: list[list[int]],
    waits: dict[int, set[int]],
    start: int,
    last: int,
) -> bool:
    tree, end = trees[start], trees[last][-1]
    if any(idx not in model.decls and idx not in model.stubs for idx in tree):
        return False
    passed = {idx for between in trees[last + 1 : start] for idx in between}
    if not model.classes.may_pass(tree, passed):
        return False
    if not max(model.needs[tree[0]], default=-1) < end < tree[0]:
        return False
    waited = {need for idx in tree for need in waits.get(idx, set())}
    callers = {caller for idx in tree for caller in model.callers.get(idx, [])}
    return passed.isdisjoint(waited | callers)
