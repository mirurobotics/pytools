import tomllib
from pathlib import Path
from typing import Final

from pytools.services.pytestcov.pytestcov import CoverageError

_CONFIG_FILE: Final = "pytools.toml"
_MIN_COVERAGE_KEY: Final = "min_coverage"
_LOWEST_MIN_COVERAGE: Final = 80.0


def load_min_coverage(root: Path) -> float:
    try:
        text = (root / _CONFIG_FILE).read_text(encoding="utf-8")
    except FileNotFoundError:
        return _LOWEST_MIN_COVERAGE
    except (OSError, UnicodeDecodeError) as err:
        raise CoverageError(f"could not read {_CONFIG_FILE}: {err}") from err
    return _parse_min_coverage(text)


def _parse_min_coverage(text: str) -> float:
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise CoverageError(f"could not parse {_CONFIG_FILE}: {err}") from err
    unknown = sorted(raw.keys() - {_MIN_COVERAGE_KEY})
    if unknown:
        raise CoverageError(f"{_CONFIG_FILE}: unknown keys: {', '.join(unknown)}")
    value = raw.get(_MIN_COVERAGE_KEY, _LOWEST_MIN_COVERAGE)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise CoverageError(f"{_CONFIG_FILE}: {_MIN_COVERAGE_KEY} must be a number")
    if not _LOWEST_MIN_COVERAGE <= value <= 100:
        raise CoverageError(
            f"{_CONFIG_FILE}: {_MIN_COVERAGE_KEY} must be between "
            f"{_LOWEST_MIN_COVERAGE} and 100, got {value}"
        )
    return float(value)
