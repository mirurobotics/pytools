import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pytools.services.pytestcov.pytestcov import CoverageError

POLICY_FILE: Final = "pytools.toml"
_MIN_COVERAGE_KEY: Final = "min_coverage"
_EXEMPT_KEY: Final = "coverage_exempt"
BELOW_MIN_KEY: Final = "coverage_below_min"
_LOWEST_MIN_COVERAGE: Final = 80.0


@dataclass(frozen=True)
class CoveragePolicy:
    min_coverage: float
    exempt: Mapping[str, str]
    below_min: Mapping[str, float]


def load_policy(root: Path) -> CoveragePolicy:
    try:
        text = (root / POLICY_FILE).read_text(encoding="utf-8")
    except FileNotFoundError:
        return parse_policy("")
    except (OSError, UnicodeDecodeError) as err:
        raise CoverageError(f"could not read {POLICY_FILE}: {err}") from err
    return parse_policy(text)


def parse_policy(text: str) -> CoveragePolicy:
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise CoverageError(f"could not parse {POLICY_FILE}: {err}") from err
    unknown = sorted(raw.keys() - {_MIN_COVERAGE_KEY, _EXEMPT_KEY, BELOW_MIN_KEY})
    if unknown:
        raise CoverageError(f"{POLICY_FILE}: unknown keys: {', '.join(unknown)}")
    min_coverage = _parse_min_coverage(raw)
    exempt = _parse_exempt(raw)
    below_min = _parse_below_min(raw, min_coverage)
    in_both = sorted(exempt.keys() & below_min.keys())
    if in_both:
        raise CoverageError(
            f"{POLICY_FILE}: in both {_EXEMPT_KEY} and {BELOW_MIN_KEY}: "
            f"{', '.join(in_both)}"
        )
    return CoveragePolicy(min_coverage, exempt, below_min)


def _parse_min_coverage(raw: dict[str, object]) -> float:
    value = raw.get(_MIN_COVERAGE_KEY, _LOWEST_MIN_COVERAGE)
    minimum = _parse_number(_MIN_COVERAGE_KEY, value)
    if not _LOWEST_MIN_COVERAGE <= minimum <= 100:
        raise CoverageError(
            f"{POLICY_FILE}: {_MIN_COVERAGE_KEY} must be between "
            f"{_LOWEST_MIN_COVERAGE} and 100, got {minimum}"
        )
    return minimum


def _parse_exempt(raw: dict[str, object]) -> dict[str, str]:
    exempt: dict[str, str] = {}
    for name, reason in _parse_table(raw, _EXEMPT_KEY).items():
        if not isinstance(reason, str) or not reason.strip():
            raise CoverageError(
                f'{POLICY_FILE}: {_EXEMPT_KEY}."{name}" must be a non-empty reason'
            )
        exempt[name] = reason
    return exempt


def _parse_below_min(raw: dict[str, object], min_coverage: float) -> dict[str, float]:
    below_min: dict[str, float] = {}
    for name, value in _parse_table(raw, BELOW_MIN_KEY).items():
        key = f'{BELOW_MIN_KEY}."{name}"'
        score = _parse_number(key, value)
        if not 0 <= score < min_coverage:
            raise CoverageError(
                f"{POLICY_FILE}: {key} must be at least 0 and below "
                f"{_MIN_COVERAGE_KEY} ({min_coverage}), got {score}"
            )
        below_min[name] = score
    return below_min


def _parse_table(raw: dict[str, object], key: str) -> dict[str, object]:
    table = raw.get(key, {})
    if not isinstance(table, dict):
        raise CoverageError(f"{POLICY_FILE}: {key} must be a table")
    return table


def _parse_number(key: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise CoverageError(f"{POLICY_FILE}: {key} must be a number, got {value!r}")
    return float(value)
