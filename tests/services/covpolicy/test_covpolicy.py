from pathlib import Path

import pytest

from pytools.services.covpolicy.covpolicy import (
    CoveragePolicy,
    load_policy,
    parse_policy,
)
from pytools.services.pytestcov.pytestcov import CoverageError


def test_load_policy_defaults_without_file(tmp_path: Path) -> None:
    assert load_policy(tmp_path) == CoveragePolicy(80.0, {}, {})


def test_load_policy_rejects_unreadable_file(tmp_path: Path) -> None:
    (tmp_path / "pytools.toml").write_bytes(b"\xff")
    with pytest.raises(CoverageError):
        load_policy(tmp_path)


@pytest.mark.parametrize("minimum", [80, 100.0])
def test_parse_policy_reads_every_key(minimum: float) -> None:
    score = minimum - 0.01
    text = (
        f"min_coverage = {minimum}\n"
        '[coverage_exempt]\ngen = "generated"\n'
        f'[coverage_below_min]\napp = 0\n"app/nested" = {score}\n'
    )
    assert parse_policy(text) == CoveragePolicy(
        float(minimum), {"gen": "generated"}, {"app": 0.0, "app/nested": score}
    )


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("min_coverage =", id="bad toml"),
        pytest.param("min_covrage = 90", id="unknown key"),
        pytest.param("min_coverage = 79.99", id="minimum below floor"),
        pytest.param("min_coverage = 100.01", id="minimum above 100"),
        pytest.param("min_coverage = nan", id="minimum nan"),
        pytest.param("min_coverage = true", id="minimum bool"),
        pytest.param("coverage_exempt = ['app']", id="exempt not a table"),
        pytest.param("coverage_exempt.app = 1", id="reason not a string"),
        pytest.param("coverage_exempt.app = ' '", id="blank reason"),
        pytest.param("coverage_below_min.app = '60'", id="score not a number"),
        pytest.param("coverage_below_min.app = -0.01", id="score below 0"),
        pytest.param("min_coverage = 90\ncoverage_below_min.app = 90", id="at minimum"),
        pytest.param("coverage_exempt.a = 'x'\ncoverage_below_min.a = 1", id="in both"),
    ],
)
def test_parse_policy_rejects_invalid_config(text: str) -> None:
    with pytest.raises(CoverageError):
        parse_policy(text)
