from pathlib import Path

import pytest

from pytools.services.mincoverage.mincoverage import load_min_coverage
from pytools.services.pytestcov.pytestcov import CoverageError


def test_load_min_coverage_defaults_without_file(tmp_path: Path) -> None:
    assert load_min_coverage(tmp_path) == 80.0


@pytest.mark.parametrize(
    ("text", "minimum"),
    [
        pytest.param("", 80.0, id="empty file"),
        pytest.param("min_coverage = 80", 80.0, id="lowest"),
        pytest.param("min_coverage = 100.0", 100.0, id="highest"),
    ],
)
def test_load_min_coverage_reads_file(
    tmp_path: Path, text: str, minimum: float
) -> None:
    (tmp_path / "pytools.toml").write_text(text)
    assert load_min_coverage(tmp_path) == minimum


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"\xff", id="not utf-8"),
        pytest.param(b"min_coverage =", id="bad toml"),
        pytest.param(b"min_covrage = 90", id="unknown key"),
        pytest.param(b"min_coverage = 79.99", id="below floor"),
        pytest.param(b"min_coverage = 100.01", id="above 100"),
        pytest.param(b"min_coverage = nan", id="nan"),
        pytest.param(b"min_coverage = true", id="bool"),
    ],
)
def test_load_min_coverage_rejects_invalid_file(tmp_path: Path, content: bytes) -> None:
    (tmp_path / "pytools.toml").write_bytes(content)
    with pytest.raises(CoverageError):
        load_min_coverage(tmp_path)
