import subprocess
from collections.abc import Mapping
from pathlib import Path

import pytest

from pytools.services.covbase.covbase import check_covgates_against_base
from pytools.services.pytestcov.pytestcov import CoverageError


@pytest.mark.parametrize(
    ("files", "name", "required"),
    [
        pytest.param({"src/app/.covgate": "60"}, "app", 60.0, id="covgate"),
        pytest.param(
            {"pytools.toml": "min_coverage = 85", "src/app/.covgate": "95"},
            "app",
            85.0,
            id="covgate above minimum",
        ),
        pytest.param(
            {"pytools.toml": "min_coverage = 85"}, "app", 85.0, id="base minimum"
        ),
        pytest.param({}, "app", 80.0, id="no policy file"),
        pytest.param(
            {"src/.covgate": "60", "src/src/.covgate": "70"}, "src", 60.0, id="src"
        ),
        pytest.param(
            {"src/cg/.covgate": "70", "src/cg/x/.covgate": "60"},
            "cg/x",
            60.0,
            id="nested",
        ),
    ],
)
def test_check_requires_base_minimum(
    tmp_path: Path, files: Mapping[str, str], name: str, required: float
) -> None:
    project = _commit_project(tmp_path, files)
    check_covgates_against_base(project, "HEAD", {name: required})
    with pytest.raises(CoverageError):
        check_covgates_against_base(project, "HEAD", {name: required - 0.01})


def test_check_reads_minimums_from_base_commit(tmp_path: Path) -> None:
    files = {"pytools.toml": "min_coverage = 85", "src/app/.covgate": "84"}
    project = _commit_project(tmp_path, files)
    (project / "pytools.toml").write_text("coverage_exempt.new = 'generated'")
    (project / "src/app/.covgate").write_text("50")
    _commit_all(tmp_path)
    check_covgates_against_base(project, "HEAD~1", {"app": 84.0, "new": 85.0})
    for lowered in ({"app": 83.99}, {"new": 84.99}):
        with pytest.raises(CoverageError):
            check_covgates_against_base(project, "HEAD~1", lowered)


def test_check_allows_any_covgate_for_base_exempt(tmp_path: Path) -> None:
    files = {"pytools.toml": "coverage_exempt.app = 'generated'"}
    project = _commit_project(tmp_path, files)
    check_covgates_against_base(project, "HEAD", {"app": 0.0})


def test_check_names_every_lowered_covgate(tmp_path: Path) -> None:
    project = _commit_project(tmp_path, {})
    covgates = {"low": 79.0, "kept": 80.0, "zero": 0.0}
    with pytest.raises(CoverageError) as excinfo:
        check_covgates_against_base(project, "HEAD", covgates)
    lines = str(excinfo.value).splitlines()
    assert [line.split(":")[0] for line in lines] == ["❌ low", "❌ zero"]


@pytest.mark.parametrize("ref", ["missing", "--all"])
def test_check_rejects_unresolvable_ref(tmp_path: Path, ref: str) -> None:
    project = _commit_project(tmp_path, {})
    with pytest.raises(CoverageError):
        check_covgates_against_base(project, ref, {})


@pytest.mark.parametrize(
    "files",
    [
        pytest.param({"pytools.toml": "min_coverage ="}, id="bad policy"),
        pytest.param({"src/app/.covgate": "abc"}, id="bad covgate"),
        pytest.param({"src/app/.covgate": "\xff"}, id="covgate not utf-8"),
    ],
)
def test_check_rejects_invalid_base_file(
    tmp_path: Path, files: Mapping[str, str]
) -> None:
    project = _commit_project(tmp_path, files)
    with pytest.raises(CoverageError):
        check_covgates_against_base(project, "HEAD", {"app": 80.0})


def _commit_project(repo: Path, files: Mapping[str, str]) -> Path:
    project = repo / "project"
    for name, text in {"README.md": "", **files}.items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="latin-1")
    _git(repo, ["init", "--quiet"])
    _commit_all(repo)
    return project


def _commit_all(repo: Path) -> None:
    _git(repo, ["add", "--all", "--force"])
    _git(repo, ["commit", "--quiet", "--no-verify", "--message", "change"])


def _git(repo: Path, args: list[str]) -> None:
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    command = ["git", *identity, "-c", "commit.gpgsign=false", *args]
    subprocess.run(command, cwd=repo, check=True)  # noqa: S603


def test_check_rejects_directory_outside_git(tmp_path: Path) -> None:
    with pytest.raises(CoverageError):
        check_covgates_against_base(tmp_path, "HEAD", {})
