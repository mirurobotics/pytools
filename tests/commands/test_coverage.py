import argparse
from pathlib import Path

import pytest

from pytools.commands import coverage
from pytools.commands.coverage import add_coverage_commands
from pytools.services.pytestcov.pytestcov import CoverageError, Min, ModuleCoverage

type Call = tuple[str, list[ModuleCoverage]]


@pytest.fixture
def service_calls(monkeypatch: pytest.MonkeyPatch) -> list[Call]:
    calls: list[Call] = []

    def run_covgate(modules: list[ModuleCoverage]) -> bool:
        calls.append(("covgate", modules))
        return True

    def run_covratchet(modules: list[ModuleCoverage]) -> None:
        calls.append(("covratchet", modules))

    monkeypatch.setattr(coverage, "measure", _measure)
    monkeypatch.setattr(coverage, "run_covgate", run_covgate)
    monkeypatch.setattr(coverage, "run_covratchet", run_covratchet)
    return calls


def test_covgate_handler_runs_covgate(service_calls: list[Call]) -> None:
    args = _parse(["covgate"])
    args.handler(args)
    assert service_calls == [("covgate", _measured())]


def test_covratchet_handler_runs_covratchet(service_calls: list[Call]) -> None:
    args = _parse(["covratchet"])
    args.handler(args)
    assert service_calls == [("covratchet", _measured())]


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
    monkeypatch.setattr(coverage, "run_covgate", lambda _modules: False)
    args = _parse(["covgate"])
    with pytest.raises(SystemExit) as excinfo:
        args.handler(args)
    assert excinfo.value.code == 1


def _measure(_root: Path) -> list[ModuleCoverage]:
    return _measured()


def _measured() -> list[ModuleCoverage]:
    return [ModuleCoverage("app", Path("src/app/.covgate"), Min(90.0), 50.0)]


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    add_coverage_commands(parser.add_subparsers())
    return parser.parse_args(argv)
