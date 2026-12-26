import argparse
from pathlib import Path

import pytest

from pytools.commands import coverage
from pytools.commands.coverage import add_coverage_commands
from pytools.services.covgate.covgate import CovgateOptions
from pytools.services.pytestcov.pytestcov import CoverageError, ModuleCoverage

type Call = tuple[object, ...]


@pytest.fixture
def service_calls(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[Call]:
    calls: list[Call] = []

    def run_covgate(*args: object) -> None:
        calls.append(("covgate", *args))

    def run_covratchet(*args: object) -> None:
        calls.append(("covratchet", *args))

    (tmp_path / "pytools.toml").write_text("min_coverage = 90")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(coverage, "measure", _measure)
    monkeypatch.setattr(coverage, "run_covgate", run_covgate)
    monkeypatch.setattr(coverage, "run_covratchet", run_covratchet)
    return calls


def test_covgate_handler_passes_default_options(
    service_calls: list[Call],
) -> None:
    args = _parse(["covgate"])
    args.handler(args)
    assert service_calls == [("covgate", _measured(), 90.0, CovgateOptions())]


def test_covgate_handler_passes_flag_options(
    service_calls: list[Call],
) -> None:
    args = _parse(
        [
            "covgate",
            "--no-tightness",
            "--tightness-tolerance",
            "1.5",
        ]
    )
    args.handler(args)
    opts = CovgateOptions(tightness=False, tightness_tolerance=1.5)
    assert service_calls == [("covgate", _measured(), 90.0, opts)]


@pytest.mark.parametrize("raw", ["0", "100"])
def test_covgate_accepts_percent_bounds(raw: str) -> None:
    args = _parse(["covgate", "--tightness-tolerance", raw])
    assert args.tightness_tolerance == float(raw)


@pytest.mark.parametrize(
    ("flag", "raw"),
    [
        pytest.param("--tightness-tolerance", "abc", id="tolerance not a number"),
        pytest.param("--tightness-tolerance", "-1", id="tolerance below 0"),
        pytest.param("--tightness-tolerance", "100.01", id="tolerance above 100"),
        pytest.param("--tightness-tolerance", "nan", id="tolerance nan"),
    ],
)
def test_covgate_rejects_invalid_percent(flag: str, raw: str) -> None:
    with pytest.raises(SystemExit) as excinfo:
        _parse(["covgate", flag, raw])
    assert excinfo.value.code == 2


def test_covratchet_handler_runs_covratchet(service_calls: list[Call]) -> None:
    args = _parse(["covratchet"])
    args.handler(args)
    assert service_calls == [("covratchet", _measured(), 90.0)]


def test_coverage_handler_raises_measure_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(coverage, "measure", _fail_measure)
    args = _parse(["covgate"])
    with pytest.raises(CoverageError):
        args.handler(args)
    out = capsys.readouterr().out
    assert out == "Running tests with coverage instrumentation...\n\n"


def _fail_measure(_root: Path) -> list[ModuleCoverage]:
    raise CoverageError


def test_covgate_rejects_bad_policy(measured_roots: list[Path], tmp_path: Path) -> None:
    (tmp_path / "pytools.toml").write_text("min_coverage = 70")
    args = _parse(["covgate"])
    with pytest.raises(CoverageError):
        args.handler(args)
    assert measured_roots == []


def test_covratchet_handler_raises_write_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(coverage, "measure", _measure)
    monkeypatch.setattr(coverage, "run_covratchet", _fail_run)
    args = _parse(["covratchet"])
    with pytest.raises(CoverageError):
        args.handler(args)


def _fail_run(*_args: object) -> None:
    raise CoverageError


def test_covgate_handler_raises_below_minimum(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(coverage, "measure", _measure)
    monkeypatch.setattr(coverage, "run_covgate", _fail_run)
    args = _parse(["covgate"])
    with pytest.raises(CoverageError):
        args.handler(args)


def _measure(_root: Path) -> list[ModuleCoverage]:
    return _measured()


def _measured() -> list[ModuleCoverage]:
    return [ModuleCoverage("app", Path("src/app/.covgate"), 90.0, 50.0)]


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    add_coverage_commands(parser.add_subparsers())
    return parser.parse_args(argv)
