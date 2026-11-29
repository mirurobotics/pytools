from pathlib import Path

import pytest

from pytools.commands import coverage, lint
from pytools.services.lint.lint import LintOptions
from pytools.services.pytestcov.pytestcov import ModuleCoverage


@pytest.fixture
def lint_calls(monkeypatch: pytest.MonkeyPatch) -> list[LintOptions]:
    """Record the options each lint run receives instead of running linters."""
    calls: list[LintOptions] = []
    monkeypatch.setattr(lint, "run_lint", calls.append)
    return calls


@pytest.fixture
def measured_roots(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Record the root each coverage run measures instead of running the tests."""
    roots: list[Path] = []

    def measure(root: Path) -> list[ModuleCoverage]:
        roots.append(root)
        return []

    monkeypatch.setattr(coverage, "measure", measure)
    return roots
