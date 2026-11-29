import argparse
from pathlib import Path

import pytest

from pytools.commands import coverage
from pytools.commands.coverage import add_coverage_commands
from pytools.services.covgate.covgate import CovgateOptions
from pytools.services.pytestcov.pytestcov import CoverageError, ModuleCoverage

type Call = tuple[str, list[ModuleCoverage], CovgateOptions | None]


@pytest.fixture
def service_calls(monkeypatch: pytest.MonkeyPatch) -> list[Call]:
    calls: list[Call] = []

    def run_covgate(modules: list[ModuleCoverage], opts: CovgateOptions) -> bool:
        calls.append(("covgate", modules, opts))
        return True

    def run_covratchet(modules: list[ModuleCoverage]) -> None:
        calls.append(("covratchet", modules, None))

    monkeypatch.setattr(coverage, "measure", _measure)
    monkeypatch.setattr(coverage, "run_covgate", run_covgate)
    monkeypatch.setattr(coverage, "run_covratchet", run_covratchet)
    return calls


def test_covgate_handler_passes_default_options(
    service_calls: list[Call],
) -> None:
    args = _parse(["covgate"])
    args.handler(args)
    assert service_calls == [("covgate", _measured(), CovgateOptions())]


def test_covgate_handler_passes_flag_options(
    service_calls: list[Call],
) -> None:
    args = _parse(
        [
            "covgate",
            "--default-threshold",
            "70",
            "--no-tightness",
            "--tightness-tolerance",
            "1.5",
        ]
    )
    args.handler(args)
    opts = CovgateOptions(
        default_threshold=70.0, tightness=False, tightness_tolerance=1.5
    )
    assert service_calls == [("covgate", _measured(), opts)]


@pytest.mark.parametrize("raw", ["0", "100"])
def test_covgate_accepts_percent_bounds(raw: str) -> None:
    args = _parse(["covgate", "--default-threshold", raw])
    assert args.default_threshold == float(raw)


@pytest.mark.parametrize(
    ("flag", "raw"),
    [
        pytest.param("--default-threshold", "abc", id="not a number"),
        pytest.param("--default-threshold", "-1", id="below 0"),
        pytest.param("--default-threshold", "100.01", id="above 100"),
        pytest.param("--default-threshold", "nan", id="nan"),
        pytest.param("--tightness-tolerance", "abc", id="tolerance not a number"),
        pytest.param("--tightness-tolerance", "-1", id="tolerance below 0"),
        pytest.param("--tightness-tolerance", "100.01", id="tolerance above 100"),
    ],
)
def test_covgate_rejects_invalid_percent(flag: str, raw: str) -> None:
    with pytest.raises(SystemExit) as excinfo:
        _parse(["covgate", flag, raw])
    assert excinfo.value.code == 2


def test_covratchet_handler_runs_covratchet(service_calls: list[Call]) -> None:
    args = _parse(["covratchet"])
    args.handler(args)
    assert service_calls == [("covratchet", _measured(), None)]


def test_coverage_handler_exits_on_coverage_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(coverage, "measure", _fail_measure)
    args = _parse(["covgate"])
    with pytest.raises(SystemExit) as excinfo:
        args.handler(args)
    out = capsys.readouterr().out
    assert isinstance(excinfo.value.__cause__, CoverageError)
    assert out == "Running tests with coverage instrumentation...\n\n"


def _fail_measure(_root: Path) -> list[ModuleCoverage]:
    raise CoverageError


def test_covratchet_handler_exits_on_write_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(coverage, "measure", _measure)
    monkeypatch.setattr(coverage, "run_covratchet", _fail_ratchet)
    args = _parse(["covratchet"])
    with pytest.raises(SystemExit) as excinfo:
        args.handler(args)
    assert isinstance(excinfo.value.__cause__, CoverageError)


def _fail_ratchet(_modules: list[ModuleCoverage]) -> None:
    raise CoverageError


def test_covgate_handler_exits_below_minimum(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(coverage, "measure", _measure)
    monkeypatch.setattr(coverage, "run_covgate", lambda _modules, _opts: False)
    args = _parse(["covgate"])
    with pytest.raises(SystemExit) as excinfo:
        args.handler(args)
    assert excinfo.value.code == 1


def _measure(_root: Path) -> list[ModuleCoverage]:
    return _measured()


def _measured() -> list[ModuleCoverage]:
    return [ModuleCoverage("app", Path("src/app/.covgate"), 90.0, 50.0)]


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    add_coverage_commands(parser.add_subparsers())
    return parser.parse_args(argv)
