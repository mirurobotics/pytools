import subprocess
from collections.abc import Iterable, Mapping
from pathlib import Path

from pytools.services.covpolicy.covpolicy import (
    POLICY_FILE,
    CoveragePolicy,
    parse_policy,
)
from pytools.services.pytestcov.pytestcov import (
    COVGATE_FILE,
    CoverageError,
    module_directory,
    parse_threshold,
)


def check_covgates_against_base(
    root: Path, ref: str, covgates: Mapping[str, float]
) -> None:
    try:
        required = _load_base_minimums(root, ref, covgates)
    except CoverageError as err:
        raise CoverageError(f"base commit {ref}: {err}") from err
    lowered = [
        f"❌ {name}: .covgate {covgates[name]}% is below the {minimum}% that base"
        f" commit {ref} required"
        for name, minimum in sorted(required.items())
        if covgates[name] < minimum
    ]
    if lowered:
        raise CoverageError("\n".join(lowered))


def _load_base_minimums(
    root: Path, ref: str, modules: Iterable[str]
) -> dict[str, float]:
    commit = _resolve_commit(root, ref)
    policy = parse_policy(_read_at_commit(root, commit, POLICY_FILE) or "")
    return {
        name: _base_minimum(root, commit, policy, name)
        for name in modules
        if name not in policy.exempt
    }


def _resolve_commit(root: Path, ref: str) -> str:
    args = ["rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"]
    return _run_git(root, args).strip()


def _base_minimum(root: Path, commit: str, policy: CoveragePolicy, name: str) -> float:
    covgate_file = module_directory(name) / COVGATE_FILE
    text = _read_at_commit(root, commit, covgate_file.as_posix())
    if text is None:
        return policy.min_coverage
    return min(parse_threshold(text, covgate_file), policy.min_coverage)


def _read_at_commit(root: Path, commit: str, path: str) -> str | None:
    if not _run_git(root, ["ls-tree", commit, "--", f"./{path}"]):
        return None
    return _run_git(root, ["show", f"{commit}:./{path}"])


def _run_git(root: Path, args: list[str]) -> str:
    command = ["git", *args]
    try:
        finished = subprocess.run(  # noqa: S603
            command, cwd=root, capture_output=True, encoding="utf-8", check=False
        )
    except (OSError, UnicodeDecodeError) as err:
        raise CoverageError(f"could not run git {args[0]}: {err}") from err
    if finished.returncode != 0:
        raise CoverageError(f"git {args[0]} failed: {finished.stderr.strip()}")
    return finished.stdout
