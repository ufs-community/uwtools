"""
Tests for uwtools.ecflow module.
"""

import os
import re
import socket
import sys
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from importlib import reload
from io import StringIO
from pathlib import Path
from textwrap import dedent
from types import SimpleNamespace as ns
from unittest.mock import Mock, PropertyMock, patch

import ecflow as ecflowlib  # type: ignore[import-untyped]
import yaml
from ecflow import Defs, DState, Suite, Task  # type: ignore[import-untyped]
from pytest import fixture, mark, raises

from uwtools import ecflow
from uwtools.config.formats.yaml import YAMLConfig
from uwtools.ecflow import _ECFlowDef
from uwtools.exceptions import UWConfigError, UWError, UWSSLCertificateError
from uwtools.strings import STR
from uwtools.utils.file import _stdinproxy

# Fixtures


@fixture
def assets(tmp_path, minimal_config):
    yaml_file = tmp_path / "config.yaml"
    YAMLConfig(minimal_config).dump(yaml_file)
    script_path = tmp_path / "scripts"
    script_path.mkdir(exist_ok=True, parents=True)
    expected = f"#{ecflowlib.__version__}\n# enddef\n"
    return yaml_file, script_path, expected


@fixture
def instance(minimal_config):
    return _ECFlowDef(minimal_config)


@fixture
def minimal_config():
    return {"ecflow": {"suitedef": {}}}


@fixture
def server_mocks():
    """
    Patch the collaborators of ecflow.server() and yield handles to the mocks.

    The default config is a minimal valid secure-server config; tests that need
    different data can reassign `m.cfg.data` before calling ecflow.server().
    """
    cfg = Mock()
    cfg.data = {"ecflow": {"server": {STR.ECF_HOME: "/ecf"}}}
    with (
        patch.object(ecflow, "YAMLConfig", return_value=cfg) as yamlconfig,
        patch.object(ecflow, "_ServerThread") as thread_cls,
        patch.object(ecflow, "_server_wait") as server_wait,
        patch.object(ecflow, "_ssl_check") as ssl_check,
        patch.object(ecflow, "_ssl_provision") as ssl_provision,
        patch.object(ecflow, "validate") as validate,
        patch.object(ecflow.signal, "signal") as signal,
    ):
        thread = thread_cls.return_value
        thread.error = None
        yield ns(
            cfg=cfg,
            config_path=Path("/some/server.yaml"),
            server_wait=server_wait,
            signal=signal,
            ssl_check=ssl_check,
            ssl_provision=ssl_provision,
            thread=thread,
            thread_cls=thread_cls,
            validate=validate,
            yamlconfig=yamlconfig,
        )


# Helpers


def assert_repeat_date_output(path: Path) -> None:
    lines = [line.strip() for line in (path / "suite.def").read_text().splitlines()]
    assert "repeat date YMD 20240101 20240131 4" in lines


def assert_repeat_datelist_output(path: Path) -> None:
    lines = [line.strip() for line in (path / "suite.def").read_text().splitlines()]
    assert 'repeat datelist YMD "20240101" "20240131"' in lines


def write_repeat_date_config(path: Path, start: str, end: str) -> Path:
    config = path / "config.yaml"
    text = f"""
    ecflow:
      suitedef:
        suite_forecast:
          repeat_date:
            variable: YMD
            start: {start}
            end: {end}
            step: 4
    """
    config.write_text(dedent(text))
    return config


def write_repeat_datelist_config(path: Path, items: list[str]) -> Path:
    config = path / "config.yaml"
    text = """
    ecflow:
      suitedef:
        suite_forecast:
          repeat_datelist:
            variable: YMD
            list: [%s]
    """ % ", ".join(items)
    config.write_text(dedent(text))
    return config


def write_repeat_datetime_config(path: Path, start: str, end: str, step: str | None) -> Path:
    config = path / "config.yaml"
    text = f"""
    ecflow:
      suitedef:
        suite_forecast:
          repeat_datetime:
            variable: DT
            start: {start}
            end: {end}
    """
    config.write_text(dedent(text) + (f"        step: {step}\n" if step else ""))
    return config


# Tests


def test_ecflow_realize__cfg_to_file(tmp_path, assets):
    cfgfile, _, expected = assets
    ecflow.realize(config=YAMLConfig(cfgfile), output_path=tmp_path)
    output = (tmp_path / "suite.def").read_text()
    assert output == expected


def test_ecflow_realize__cfg_to_stdout(capsys, assets):
    cfgfile, _, expected = assets
    ecflow.realize(config=YAMLConfig(cfgfile))
    output = capsys.readouterr().out
    assert output == expected


def test_ecflow_realize__file_to_file(tmp_path, assets):
    cfgfile, _, expected = assets
    ecflow.realize(config=cfgfile, output_path=tmp_path)
    output = (tmp_path / "suite.def").read_text()
    assert output == expected


def test_ecflow_realize__file_to_stdout(capsys, assets):
    cfgfile, _, expected = assets
    ecflow.realize(config=cfgfile)
    output = capsys.readouterr().out
    assert output == expected


@mark.parametrize(
    ("fmt", "type_"),
    [
        ("{}", date),
        ("{}T00:00:00", datetime),
        ("{} 00:00:00", datetime),
        ("!datetime {}", datetime),
        ("!datetime {} 00:00:00", datetime),
        ('"{}"', str),
        ('"{}T00:00:00"', str),
        ('"{} 00:00:00"', str),
    ],
)
def test_ecflow_realize__repeat_date(fmt, type_, tmp_path):
    start, end = fmt.format("2024-01-01"), fmt.format("2024-01-31")
    config = write_repeat_date_config(tmp_path, start, end)
    cfgobj = YAMLConfig(config)
    cfgobj.realize()
    repeat_date = cfgobj.data["ecflow"]["suitedef"]["suite_forecast"]["repeat_date"]
    assert all(type(repeat_date[k]) is type_ for k in ("end", "start"))
    ecflow.realize(config=config, output_path=tmp_path)
    assert_repeat_date_output(tmp_path)


@mark.parametrize(
    ("start", "end", "where", "shown"),
    [
        ("2024-01-01T12:30:00", "2024-01-31", "repeat_date start", "2024-01-01T12:30:00"),
        ("2024-01-01", "2024-01-31 00:00:01", "repeat_date end", "2024-01-31T00:00:01"),
    ],
)
def test_ecflow_realize__repeat_date_not_midnight(end, shown, start, tmp_path, where):
    config = write_repeat_date_config(tmp_path, start, end)
    with raises(UWConfigError) as e:
        ecflow.realize(config=config, output_path=tmp_path)
    assert str(e.value) == f"{where}: time must be 00:00:00, not {shown}"
    assert not (tmp_path / "suite.def").exists()


@mark.parametrize(
    ("fmt", "type_"),
    [
        ("{}", date),
        ("{}T00:00:00", datetime),
        ("{} 00:00:00", datetime),
        ("!datetime {}", datetime),
        ("!datetime {} 00:00:00", datetime),
        ('"{}"', str),
        ('"{}T00:00:00"', str),
        ('"{} 00:00:00"', str),
    ],
)
def test_ecflow_realize__repeat_datelist(fmt, type_, tmp_path, uwcaplog):
    items = [fmt.format("2024-01-01"), fmt.format("2024-01-31")]
    config = write_repeat_datelist_config(tmp_path, items)
    cfgobj = YAMLConfig(config)
    cfgobj.realize()
    repeat = cfgobj.data["ecflow"]["suitedef"]["suite_forecast"]["repeat_datelist"]
    assert all(type(x) is type_ for x in repeat["list"])
    ecflow.realize(config=config, output_path=tmp_path)
    assert_repeat_datelist_output(tmp_path)
    assert not [r for r in uwcaplog.records if r.levelname == "WARNING"]


@mark.parametrize(
    ("items", "where", "shown"),
    [
        (["2024-01-01T12:30:00", '"2024-01-31"'], "repeat_datelist list[0]", "2024-01-01T12:30:00"),
        (["2024-01-01", '"2024-01-31 00:00:01"'], "repeat_datelist list[1]", "2024-01-31T00:00:01"),
    ],
)
def test_ecflow_realize__repeat_datelist_not_midnight(items, shown, tmp_path, where):
    config = write_repeat_datelist_config(tmp_path, items)
    with raises(UWConfigError) as e:
        ecflow.realize(config=config, output_path=tmp_path)
    assert str(e.value) == f"{where}: time must be 00:00:00, not {shown}"
    assert not (tmp_path / "suite.def").exists()


@mark.parametrize(
    ("fmt", "type_", "hhmmss"),
    [
        ("{}", date, "000000"),
        ("{}T00:00:00", datetime, "000000"),
        ("{} 00:00:00", datetime, "000000"),
        ("!datetime {}", datetime, "000000"),
        ('"{}"', str, "000000"),
        ('"{}T00:00:00"', str, "000000"),
        ('"{} 00:00:00"', str, "000000"),
        ("{}T06:30:00", datetime, "063000"),
        ("{} 06:30:00", datetime, "063000"),
        ("!datetime {}T06:30:00", datetime, "063000"),
        ("!datetime {} 06:30:00", datetime, "063000"),
        ('"{}T06:30:00"', str, "063000"),
        ('"{} 06:30:00"', str, "063000"),
    ],
)
def test_ecflow_realize__repeat_datetime(fmt, hhmmss, type_, tmp_path, uwcaplog):
    start, end = fmt.format("2024-01-01"), fmt.format("2024-01-31")
    config = write_repeat_datetime_config(tmp_path, start, end, step=None)
    cfgobj = YAMLConfig(config)
    cfgobj.realize()
    repeat = cfgobj.data["ecflow"]["suitedef"]["suite_forecast"]["repeat_datetime"]
    assert all(type(repeat[k]) is type_ for k in ("end", "start"))
    ecflow.realize(config=config, output_path=tmp_path)
    lines = [line.strip() for line in (tmp_path / "suite.def").read_text().splitlines()]
    assert f"repeat datetime DT 20240101T{hhmmss} 20240131T{hhmmss} 24:00:00" in lines
    assert not [r for r in uwcaplog.records if r.levelname == "WARNING"]


@mark.parametrize("key", ["end", "start"])
@mark.parametrize("tagged", [False, True])
def test_ecflow_realize__repeat_datetime__subsecond(key, tagged, tmp_path):
    start = "2024-01-01T06:30:00"
    end = "2024-01-31T06:30:00"
    value = f"{start if key == 'start' else end}.500000"
    if key == "start":
        start = value
    else:
        end = value
    config = write_repeat_datetime_config(
        tmp_path,
        f"!datetime {start}" if tagged else start,
        f"!datetime {end}" if tagged else end,
        step=None,
    )
    with raises(UWConfigError) as e:
        ecflow.realize(config=config, output_path=tmp_path)
    assert str(e.value) == (
        f"repeat_datetime {key}: time must have whole-second precision, not {value}"
    )
    assert not (tmp_path / "suite.def").exists()


@mark.parametrize(
    ("step", "expected"),
    [
        (None, "24:00:00"),
        ('"6:00:00"', "06:00:00"),
        ('"00:00:01"', "00:00:01"),
        ('"24:00:00"', "24:00:00"),
        ('"100:30:00"', "100:30:00"),
        ('"00:120:00"', "02:00:00"),
        ('"0:0:90"', "00:01:30"),
        ('"1:2:3"', "01:02:03"),
        ('"0:6000:00"', "100:00:00"),
        ('"0006:00:00"', "06:00:00"),
        ("!timedelta 24:00:00", "24:00:00"),
        ("!timedelta 100:30:00", "100:30:00"),
        ("!timedelta 6", "06:00:00"),
        ("!timedelta 1:30", "01:30:00"),
        ("!timedelta 0:00:01", "00:00:01"),
    ],
)
def test_ecflow_realize__repeat_datetime_step(expected, step, tmp_path):
    config = write_repeat_datetime_config(
        tmp_path, '"2024-01-01T12:00:00"', '"2024-01-31T18:30:00"', step
    )
    ecflow.realize(config=config, output_path=tmp_path)
    lines = [line.strip() for line in (tmp_path / "suite.def").read_text().splitlines()]
    assert f"repeat datetime DT 20240101T120000 20240131T183000 {expected}" in lines


@mark.parametrize(
    ("step", "shown"),
    [("0", "0:00:00"), ("-1", "-1 day, 23:00:00"), ("1:00:00.5", "1:00:00.500000")],
)
def test_ecflow_realize__repeat_datetime_step_timedelta_invalid(shown, step, tmp_path):
    config = write_repeat_datetime_config(
        tmp_path, '"2024-01-01"', '"2024-01-31"', f"!timedelta {step}"
    )
    with raises(UWConfigError) as e:
        ecflow.realize(config=config, output_path=tmp_path)
    assert str(e.value) == (
        f"repeat_datetime step must be a positive whole number of seconds, not {shown}"
    )


def test_ecflow_realize__write_scripts(capsys, assets):
    cfgfile, script_path, expected = assets
    with patch.object(ecflow._ECFlowDef, "write_ecf_scripts") as write_scripts:
        ecflow.realize(config=cfgfile, scripts_path=script_path)
        write_scripts.assert_called_once_with(script_path)
    output = capsys.readouterr().out
    assert output == expected


@mark.parametrize(
    "config", [{STR.ECF_HOME: "/ecf"}, YAMLConfig({STR.ECF_HOME: "/ecf"}), Path("s.yaml")]
)
def test_ecflow_server__accepts_config_types(server_mocks, config):
    ecflow.server(config=config, port=3141)
    server_mocks.yamlconfig.assert_called_once_with(config)


def test_ecflow_server__ecf_ssl_false_skips_ssl(server_mocks):
    m = server_mocks
    m.cfg.data = {"ecflow": {"server": {STR.ECF_HOME: "/ecf", STR.ECF_SSL: False}}}
    ecflow.server(config=m.config_path, port=3141)
    m.ssl_provision.assert_not_called()


def test_ecflow_server__ecf_ssl_string_checks_named_cert(server_mocks):
    m = server_mocks
    m.cfg.data = {"ecflow": {"server": {STR.ECF_HOME: "/ecf", STR.ECF_SSL: "myhost.3141"}}}
    ecflow.server(config=m.config_path, port=3141)
    m.ssl_provision.assert_not_called()
    m.ssl_check.assert_called_once_with("myhost.3141")


def test_ecflow_server__ecf_ssl_string_missing_cert_raises(server_mocks):
    m = server_mocks
    m.cfg.data = {"ecflow": {"server": {STR.ECF_HOME: "/ecf", STR.ECF_SSL: "myhost.3141"}}}
    m.ssl_check.side_effect = UWSSLCertificateError
    msg = "Named SSL certificate files not found for ECF_SSL=myhost.3141"
    with raises(UWSSLCertificateError, match=msg):
        ecflow.server(config=m.config_path, port=3141)
    m.ssl_provision.assert_not_called()


def test_ecflow_server__ecf_ssl_true_provisions_and_sets_env(server_mocks):
    m = server_mocks
    m.cfg.data = {"ecflow": {"server": {STR.ECF_HOME: "/ecf", STR.ECF_SSL: True}}}
    m.ssl_check.side_effect = UWSSLCertificateError
    ecflow.server(config=m.config_path, port=3141)
    m.ssl_provision.assert_called_once_with()


def test_ecflow_server__insecure_skips_ssl(server_mocks):
    ecflow.server(config=server_mocks.config_path, port=3141, insecure=True)
    server_mocks.ssl_provision.assert_not_called()
    server_mocks.ssl_check.assert_not_called()


def test_ecflow_server__insecure_unsets_ecf_ssl_env(server_mocks):
    m = server_mocks
    m.cfg.data = {"ecflow": {"server": {STR.ECF_HOME: "/ecf", STR.ECF_SSL: True}}}
    ecflow.server(config=m.config_path, port=3141, insecure=True)
    env, _ = m.thread_cls.call_args.kwargs["args"]
    assert STR.ECF_SSL not in env


def test_ecflow_server__no_report_passes_none(server_mocks):
    m = server_mocks
    ecflow.server(config=m.config_path, port=54321)
    assert m.server_wait.call_args.args[2] is None


def test_ecflow_server__raises_on_thread_error(server_mocks):
    m = server_mocks
    m.thread.error = "ecflow_server failed on port 3141: boom"
    with raises(UWError, match="ecflow_server failed on port 3141"):
        ecflow.server(config=m.config_path, port=3141)


@mark.parametrize("env", [None, {}])
def test_ecflow__server_report_no_op(capsys, env):
    ecflow._server_report(port=54321, env=env)
    assert not capsys.readouterr().out


def test_ecflow_server__env_include_config(server_mocks):
    m = server_mocks
    m.cfg.data = {"ecflow": {"server": {STR.ECF_HOME: "/ecf", STR.ECF_LOG: "my.log"}}}
    with patch.object(ecflow.socket, "gethostname", return_value="server.hostname.com"):
        ecflow.server(config=m.config_path, port=54321, report=True)
    assert m.server_wait.call_args.args[2] == {
        STR.ECF_HOME: "/ecf",
        STR.ECF_HOST: "server.hostname.com",
        STR.ECF_LOG: "my.log",
        STR.ECF_SSL: "1",
    }


def test_ecflow_server__env_insecure_omits_ssl(server_mocks):
    m = server_mocks
    with patch.object(ecflow.socket, "gethostname", return_value="server.hostname.com"):
        ecflow.server(config=m.config_path, port=54321, insecure=True, report=True)
    assert m.server_wait.call_args.args[2] == {
        STR.ECF_HOME: "/ecf",
        STR.ECF_HOST: "server.hostname.com",
    }


def test_ecflow_server__secure_sets_ecf_ssl_env(server_mocks):
    ecflow.server(config=server_mocks.config_path, port=3141)
    env, port = server_mocks.thread_cls.call_args.kwargs["args"]
    assert env[STR.ECF_SSL] == "1"
    assert port == 3141


@mark.parametrize("ecf_ssl", [None, True, False])
def test_ecflow_server__ssl_provision(ecf_ssl, server_mocks):
    server_mocks.ssl_check.side_effect = UWSSLCertificateError
    server_mocks.cfg.data["ecflow"]["server"][STR.ECF_SSL] = ecf_ssl
    ecflow.server(config=server_mocks.config_path, port=3141)
    if ecf_ssl in [None, True]:
        server_mocks.ssl_provision.assert_called_once_with()
    else:
        server_mocks.ssl_provision.assert_not_called()


def test_ecflow_server__starts_thread_and_waits(server_mocks):
    m = server_mocks
    ecflow.server(config=m.config_path, port=3141)
    m.signal.assert_called_once_with(ecflow.signal.SIGINT, m.signal.call_args.args[1])
    m.thread.start.assert_called_once()
    m.server_wait.assert_called_once()
    m.thread.join.assert_called_once()


@mark.parametrize("proc", [True, False])
def test_ecflow_server__terminate(proc, server_mocks, uwcaplog):
    m = server_mocks
    if not proc:
        m.thread.proc = None  # it's a Mock otherwise
    # terminate() is nested in server() and so is normally inaccessible, but is passed as the second
    # argument to signal() which is mocked in server_mocks, so get a reference to it from signal()'s
    # call args, then call it.
    with patch.object(ecflow, "_server_start"):
        ecflow.server(config=m.config_path, port=54321)
    terminate = m.signal.call_args.args[1]
    with patch.object(ecflow, "_client") as _client:
        terminate(2, None)
    m.thread.terminal.set.assert_called_once_with()
    if proc:
        assert "Halting" in uwcaplog.text
        _client().halt_server.assert_called_once_with()
        assert "Checkpointing" in uwcaplog.text
        _client().checkpt.assert_called_once_with()
        assert "Terminating" in uwcaplog.text
        _client().terminate_server.assert_called_once_with()
        m.thread.proc.wait.assert_called_once_with()


def test_ecflow_server__validates_config(server_mocks):
    m = server_mocks
    ecflow.server(config=m.config_path, port=3141)
    m.validate.assert_called_once_with(m.cfg)


def test_ecflow_validate__dict(minimal_config):
    assert ecflow.validate(minimal_config)


@mark.parametrize(
    ("start", "valid"), [("2026-12-11T{{ ec.HH }}:00:00", True), ("{{ ec.HH }}", False)]
)
def test_ecflow_validate__expand(logged, start, valid):
    repeat = {"variable": "CYCLE", "start": start, "end": "2026-12-31T00:00:00"}
    families = {"expand": {"HH": ["00", "06"]}, "repeat_datetime": repeat}
    config = {"ecflow": {"suitedef": {"suite_s": {"families_slot_{{ ec.HH }}": families}}}}
    if valid:
        assert ecflow.validate(config)
    else:
        with raises(UWConfigError):
            ecflow.validate(config)
        for hh in ["00", "06"]:
            assert logged(f"suitedef.suite_s.family_slot_{hh}.repeat_datetime.start")


def test_ecflow_validate__invalid(tmp_path):
    yaml_file = tmp_path / "ecflow.yaml"
    yaml_file.write_text("not_ecflow: {}\n")
    with raises(UWConfigError) as e:
        ecflow.validate(yaml_file)
    assert "YAML validation errors" in str(e.value)


def test_ecflow_validate__path(tmp_path, minimal_config):
    path = tmp_path / "config.yaml"
    YAMLConfig(minimal_config).dump(path)
    assert ecflow.validate(path)


def test_ecflow_validate__stdin(minimal_config):
    _stdinproxy.cache_clear()
    with StringIO(yaml.safe_dump(minimal_config)) as sio, patch.object(sys, "stdin", new=sio):
        assert ecflow.validate()


def test_ecflow_validate__suite_only():
    config: dict = {"ecflow": {"suitedef": {"suite_mysuite": {}}}}
    assert ecflow.validate(config)


def test_ecflow_validate__suite_with_optional_properties():
    config = {
        "ecflow": {
            "suitedef": {
                "scheduler": "slurm",
                "vars": {"FOO": "bar"},
                "suite_mysuite": {},
            }
        }
    }
    assert ecflow.validate(config)


def test_ecflow_validate__suite_with_scheduling_attributes():
    config = {
        "ecflow": {
            "suitedef": {
                "suite_rt": {
                    "clock": "real",
                    "family_cycle": {
                        "autoarchive": {"days": 2},
                        "task_prep": {
                            "script": {"body": "echo prep"},
                            "time": ["03:45"],
                            "date": ["1.*.*"],
                            "day": ["monday"],
                            "today": ["09:30"],
                            "cron": [{"time": "14:00", "days_of_week": [1, 3, 5]}],
                            "autocancel": {"days": 3},
                        },
                    },
                }
            }
        }
    }
    assert ecflow.validate(config)


@mark.parametrize(
    "addon",
    [
        {"clock": "bogus"},
        {"day": ["funday"]},
        {"date": ["not-a-date"]},
        {"autoarchive": {"days": 2, "time": "03:00"}},
        {"autocancel": {}},
    ],
)
def test_ecflow_validate__scheduling_attributes_invalid(addon):
    config = {"ecflow": {"suitedef": {"suite_rt": addon}}}
    with raises(UWConfigError):
        ecflow.validate(config)


def test_ecflow_validate__yamlconfig(minimal_config):
    assert ecflow.validate(YAMLConfig(minimal_config))


class Test_ECFlowDef:  # noqa: N801
    """
    Tests for class uwtools.ecflow._ECFlowDef.
    """

    def test_ecflow__ECFlowDef__init__expands_once(self):
        tasks = {"expand": {"N": ["1"]}, "script": {"body": "run.sh"}}
        config = {"ecflow": {"suitedef": {"suite_s": {"tasks_t{{ ec.N }}": tasks}}}}
        with patch.object(ecflow, "_expand", wraps=ecflow._expand) as expand:
            ecf = _ECFlowDef(config=config)
        expand.assert_called_once()
        assert "task_t1" in ecf._config["suite_s"]

    def test_ecflow__ECFlowDef__init__scheduling_attributes_round_trip(self):
        config = {
            "ecflow": {
                "suitedef": {
                    "suite_rt": {
                        "clock": "real",
                        "family_cycle": {
                            "autoarchive": {"days": 2},
                            "task_prep": {
                                "script": {"body": "echo prep"},
                                "time": ["03:45", "15:45"],
                                "date": ["1.*.*"],
                                "day": ["monday"],
                                "today": ["09:30"],
                                "cron": [{"time": "14:00", "days_of_week": [1, 3, 5]}],
                                "autocancel": {"days": 3},
                            },
                        },
                    }
                }
            }
        }
        suite_def = str(_ECFlowDef(config=config))
        for expected in (
            "clock real",
            "autoarchive 2",
            "time 03:45",
            "time 15:45",
            "date 1.*.*",
            "day monday",
            "today 09:30",
            "cron -w 1,3,5 14:00",
            "autocancel 3",
        ):
            assert expected in suite_def

    def test_ecflow__ECFlowDef__init__full_workflow(self, tmp_path):
        config = {
            "ecflow": {
                "suitedef": {
                    "suite_test": {
                        "vars": {
                            "SUITE_VAR": "value",
                        },
                        "family_prep": {
                            "task_setup": {
                                "trigger": "1==1",
                                "script": {
                                    "body": "/path/to/prep.sh",
                                },
                            },
                        },
                        "task_run": {
                            "trigger": "/test/prep/setup == complete",
                            "script": {
                                "body": "/path/to/run.sh",
                            },
                        },
                    }
                }
            }
        }
        ecf = _ECFlowDef(config=config)
        # Verify suite definition was created.
        suite_def = str(ecf)
        assert "suite test" in suite_def
        assert "family prep" in suite_def
        assert "task setup" in suite_def
        assert "task run" in suite_def
        ecf.write_suite_definition(tmp_path)
        assert (tmp_path / "suite.def").is_file()
        ecf.write_ecf_scripts(tmp_path)
        assert (tmp_path / "test" / "run.ecf").is_file()

    def test_ecflow__ECFlowDef__init__missing_ecflow_key(self):
        config: dict = {"not_ecflow": {}}
        with raises(UWConfigError):
            _ECFlowDef(config=config)

    def test_ecflow__ECFlowDef__init__with_config_object(self, minimal_config):
        cfg = YAMLConfig(minimal_config)
        ecf = _ECFlowDef(config=cfg)
        assert ecf._config == {}
        assert isinstance(ecf._d, Defs)

    def test_ecflow__ECFlowDef__init__with_dict(self, minimal_config):
        ecf = _ECFlowDef(config=minimal_config)
        assert ecf._config == {}
        assert ecf._scheduler is None
        assert isinstance(ecf._d, Defs)

    def test_ecflow__ECFlowDef__init__with_expand(self):
        config = {
            "ecflow": {
                "suitedef": {
                    "suite_ensemble": {
                        "tasks_member_{{ ec.MEM }}": {
                            "expand": {
                                "MEM": ["01", "02", "03"],
                            },
                            "script": {
                                "body": "hello.exe",
                            },
                        },
                    }
                }
            }
        }
        ecf = _ECFlowDef(config=config)
        suite_def = str(ecf)
        # All three members should be created.
        assert "task member_01" in suite_def
        assert "task member_02" in suite_def
        assert "task member_03" in suite_def

    def test_ecflow__ECFlowDef__init__with_path(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("ecflow:\n  suitedef:\n    scheduler: pbs\n")
        ecf = _ECFlowDef(config=config_file)
        assert ecf._scheduler == "pbs"
        assert isinstance(ecf._d, Defs)

    def test_ecflow__ECFlowDef__init__with_scheduler(self):
        config = {"ecflow": {"suitedef": {"scheduler": "slurm"}}}
        ecf = _ECFlowDef(config=config)
        assert ecf._scheduler == "slurm"

    def test_ecflow__ECFlowDef__str__(self, instance):
        result = str(instance)
        assert isinstance(result, str)

    # Public

    def test_ecflow__ECFlowDef_write_ecf_scripts__no_scripts(self, instance, logged, tmp_path):
        instance.write_ecf_scripts(tmp_path)
        assert logged("No scripts are configured for this workflow")

    def test_ecflow__ECFlowDef_write_ecf_scripts__with_scripts(self, instance, tmp_path):
        instance._scripts = {"/test/hello.ecf": "#!/bin/bash\necho hello"}
        instance.write_ecf_scripts(tmp_path)
        outfile = tmp_path / "test" / "hello.ecf"
        assert outfile.is_file()
        assert "echo hello" in outfile.read_text()

    def test_ecflow__ECFlowDef_write_ecf_scripts__with_string_path(self, instance, tmp_path):
        instance._scripts = {"/suite/task.ecf": "#!/bin/bash\necho test"}
        instance.write_ecf_scripts(tmp_path)
        outfile = tmp_path / "suite" / "task.ecf"
        assert outfile.is_file()

    def test_ecflow__ECFlowDef_write_suite_definition(self, instance, tmp_path):
        suite = Suite("test")
        instance._d.add(suite)
        instance.write_suite_definition(tmp_path)
        suite_file = tmp_path / "suite.def"
        assert suite_file.is_file()
        assert "test" in suite_file.read_text()

    def test_ecflow__ECFlowDef_write_suite_definition__creates_directory(self, instance, tmp_path):
        suite = Suite("test")
        instance._d.add(suite)
        nested_path = tmp_path / "nested" / "output"
        instance.write_suite_definition(nested_path)
        assert (nested_path / "suite.def").is_file()

    # Private

    @mark.parametrize("prefix", ["family", "task"])
    def test_ecflow__ECFlowDef__add_node__bad_name_family_task(self, instance, prefix):
        with raises(UWConfigError) as e:
            instance._add_node({f"{prefix}_%bad%": {}}, Suite("test"), instance._d)
        assert re.match(r"^Invalid node name .* '%bad%': .*$", str(e.value))

    def test_ecflow__ECFlowDef__add_node__bad_name_suite(self):
        with raises(UWConfigError) as e:
            _ECFlowDef({"ecflow": {"suitedef": {"suite_%bad%": {}}}})
        assert re.match(r"^Invalid node name .* '%bad%': .*$", str(e.value))

    def test_ecflow__ECFlowDef__add_node__basic(self, instance):
        suite = Suite("test")
        config: dict = {}
        instance._add_node(config, suite, instance._d)
        assert "test" in str(instance._d)

    def test_ecflow__ECFlowDef__add_node__unrecognized_tag(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"unknown_tag": "value"}
        with raises(AssertionError, match="Unrecognized tag: unknown"):
            instance._add_node(config, task, suite)

    def test_ecflow__ECFlowDef__add_node__with_autoarchive_days(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"autoarchive": {"days": 2}}
        instance._add_node(config, task, suite)
        autoarchive = suite.find_task("t1").get_autoarchive()
        assert autoarchive.days() is True
        assert autoarchive.idle() is False
        assert "autoarchive 2" in str(autoarchive)

    def test_ecflow__ECFlowDef__add_node__with_autoarchive_time(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"autoarchive": {"time": "01:30", "relative": True, "idle": True}}
        instance._add_node(config, task, suite)
        autoarchive = suite.find_task("t1").get_autoarchive()
        assert autoarchive.days() is False
        assert autoarchive.relative() is True
        assert autoarchive.idle() is True
        assert "autoarchive +01:30 -i" in str(autoarchive)

    def test_ecflow__ECFlowDef__add_node__with_autoarchive_time_relative_plus(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"autoarchive": {"time": "+01:30"}}
        instance._add_node(config, task, suite)
        autoarchive = suite.find_task("t1").get_autoarchive()
        assert autoarchive.relative() is True
        assert "autoarchive +01:30" in str(autoarchive)

    def test_ecflow__ECFlowDef__add_node__with_autocancel_days(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"autocancel": {"days": 3}}
        instance._add_node(config, task, suite)
        assert "autocancel 3" in str(suite.find_task("t1").get_autocancel())

    def test_ecflow__ECFlowDef__add_node__with_autocancel_time(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"autocancel": {"time": "02:00"}}
        instance._add_node(config, task, suite)
        assert "autocancel 02:00" in str(suite.find_task("t1").get_autocancel())

    def test_ecflow__ECFlowDef__add_node__with_autocancel_time_relative_plus(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"autocancel": {"time": "+02:00"}}
        instance._add_node(config, task, suite)
        assert "autocancel +02:00" in str(suite.find_task("t1").get_autocancel())

    @mark.parametrize(("kind", "expected"), [("real", "clock real"), ("hybrid", "clock hybrid")])
    def test_ecflow__ECFlowDef__add_node__with_clock(self, instance, kind, expected):
        suite = Suite("test")
        config = {"clock": kind}
        instance._add_node(config, suite, instance._d)
        assert expected in str(instance._d)

    def test_ecflow__ECFlowDef__add_node__with_complete(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"complete": "t1:data"}
        instance._add_node(config, task, suite)
        assert str(suite.find_task("t1").get_complete()) == "t1:data"

    def test_ecflow__ECFlowDef__add_node__with_cron_list(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"cron": ["09:00", {"time": "14:00", "months": [1, 2]}]}
        instance._add_node(config, task, suite)
        assert [str(cron) for cron in suite.find_task("t1").crons] == [
            "cron 09:00",
            "cron -m 1,2 14:00",
        ]

    def test_ecflow__ECFlowDef__add_node__with_cron_object(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"cron": [{"time": "14:00", "days_of_week": [1, 3, 5]}]}
        instance._add_node(config, task, suite)
        assert [str(cron) for cron in suite.find_task("t1").crons] == ["cron -w 1,3,5 14:00"]

    def test_ecflow__ECFlowDef__add_node__with_cron_string(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"cron": ["14:00"]}
        instance._add_node(config, task, suite)
        assert [str(cron) for cron in suite.find_task("t1").crons] == ["cron 14:00"]

    @mark.parametrize(
        ("config", "expected"),
        [
            ({"date": ["1.*.*"]}, ["date 1.*.*"]),
            ({"date": ["1.*.*", "31.12.2026"]}, ["date 1.*.*", "date 31.12.2026"]),
        ],
    )
    def test_ecflow__ECFlowDef__add_node__with_date(self, instance, config, expected):
        suite = Suite("test")
        task = Task("t1")
        instance._add_node(config, task, suite)
        assert [str(date) for date in suite.find_task("t1").dates] == expected

    @mark.parametrize(
        ("config", "expected"),
        [
            ({"day": ["monday"]}, ["day monday"]),
            ({"day": ["monday", "friday"]}, ["day monday", "day friday"]),
        ],
    )
    def test_ecflow__ECFlowDef__add_node__with_day(self, instance, config, expected):
        suite = Suite("test")
        task = Task("t1")
        instance._add_node(config, task, suite)
        assert [str(day) for day in suite.find_task("t1").days] == expected

    def test_ecflow__ECFlowDef__add_node__with_defstatus(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"defstatus": "complete"}
        instance._add_node(config, task, suite)
        assert task.get_defstatus() == DState.complete

    def test_ecflow__ECFlowDef__add_node__with_events(self, instance):
        suite = Suite("test")
        config = {"events": ["event1", "event2"]}
        task = Task("t1")
        instance._add_node(config, task, suite)
        assert task.find_event("event1") is not None
        assert task.find_event("event2") is not None
        assert [event.name() for event in task.events] == ["event1", "event2"]

    def test_ecflow__ECFlowDef__add_node__with_events_multiarg(self, instance):
        suite = Suite("test")
        config = {"events": [[1, "event1"], [2, "event2"]]}
        task = Task("t1")
        instance._add_node(config, task, suite)
        assert task.find_event("event1") is not None
        assert task.find_event("event2") is not None
        assert [event.name() for event in task.events] == ["event1", "event2"]

    def test_ecflow__ECFlowDef__add_node__with_family(self, instance):
        suite = Suite("test")
        config: dict = {"family_myfam": {"task_t1": {}}}
        with patch.object(instance, "_add_node", wraps=instance._add_node) as mock:
            instance._add_node(config, suite, instance._d)
        # Called for suite, family, and task.
        assert mock.call_count == 3

    def test_ecflow__ECFlowDef__add_node__with_inlimits(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"inlimits": [["limit1", "/path"], ["limit2", "/path2"]]}
        instance._add_node(config, task, suite)
        assert list(task.inlimits)

    def test_ecflow__ECFlowDef__add_node__with_labels(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"labels": [["label1", "value1"], ["label2", "value2"]]}
        instance._add_node(config, task, suite)
        assert [n.name() for n in suite.find_task("t1").labels] == ["label1", "label2"]

    def test_ecflow__ECFlowDef__add_node__with_late(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"late": {"submitted": "+00:15", "active": "+01:00"}}
        instance._add_node(config, task, suite)
        assert suite.find_task("t1").get_late().submitted().minute() == 15
        assert suite.find_task("t1").get_late().active().hour() == 1

    def test_ecflow__ECFlowDef__add_node__with_limits(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"limits": [["limit1", 5], ["limit2", 10]]}
        instance._add_node(config, task, suite)
        assert list(task.limits)

    def test_ecflow__ECFlowDef__add_node__with_meters(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"meters": [["meter1", 0, 100, 50]]}
        instance._add_node(config, task, suite)
        assert task.find_meter("meter1") is not None

    def test_ecflow__ECFlowDef__add_node__with_repeat(self, instance):
        suite = Suite("test")
        task = Task("t1")
        config = {"repeat_int": {"variable": "STEP", "start": 0, "end": 10}}
        instance._add_node(config, task, suite)
        assert task.get_repeat().name() == "STEP"

    def test_ecflow__ECFlowDef__add_node__with_script_last(self, instance):
        suite = Suite("test")
        task = Task("t1")
        # Place script LAST so loop exits after processing it.
        script_config = {"body": "echo hi"}
        config = {"trigger": "1==1", "script": script_config}
        instance._add_node(config, task, suite)
        # Verify both trigger and script were processed.
        assert task.get_trigger() is not None
        assert len(instance._scripts) == 1

    def test_ecflow__ECFlowDef__add_node__with_script_then_continue(self, instance):
        suite = Suite("test")
        task = Task("t1")
        # Place script FIRST so loop must continue to process trigger afterward.
        script_config = {"body": "echo hi"}
        config = {"script": script_config, "trigger": "1==1"}
        instance._add_node(config, task, suite)
        # Verify script was created and loop continued to process trigger.
        assert len(instance._scripts) == 1
        assert task.get_trigger() is not None

    def test_ecflow__ECFlowDef__add_node__with_task(self, instance):
        suite = Suite("test")
        config: dict = {"task_hello": {}}
        with patch.object(instance, "_add_node", wraps=instance._add_node) as mock:
            instance._add_node(config, suite, instance._d)
        # Called twice: once for suite, once for task
        assert mock.call_count == 2

    @mark.parametrize(
        ("config", "expected"),
        [
            ({"time": ["03:45"]}, ["time 03:45"]),
            ({"time": ["04:00", "16:00"]}, ["time 04:00", "time 16:00"]),
        ],
    )
    def test_ecflow__ECFlowDef__add_node__with_time(self, instance, config, expected):
        suite = Suite("test")
        task = Task("t1")
        instance._add_node(config, task, suite)
        assert [str(time) for time in suite.find_task("t1").times] == expected

    @mark.parametrize(
        ("config", "expected"),
        [
            ({"today": ["09:30"]}, ["today 09:30"]),
            ({"today": ["09:30", "21:30"]}, ["today 09:30", "today 21:30"]),
        ],
    )
    def test_ecflow__ECFlowDef__add_node__with_today(self, instance, config, expected):
        suite = Suite("test")
        task = Task("t1")
        instance._add_node(config, task, suite)
        assert [str(today) for today in suite.find_task("t1").todays] == expected

    def test_ecflow__ECFlowDef__add_node__with_trigger(self, instance):
        suite = Suite("test")
        task = Task("t1")
        suite.add(task)
        config = {"trigger": "t1 == complete"}
        task2 = Task("t2")
        instance._add_node(config, task2, suite)
        assert str(task2.get_trigger()) == "t1 == complete"

    def test_ecflow__ECFlowDef__add_node__with_vars(self, instance):
        suite = Suite("test")
        config = {"vars": {"VAR1": "value1"}}
        instance._add_node(config, suite, instance._d)
        assert "VAR1" in str(instance._d)

    def test_ecflow__ECFlowDef__add_repeat__date(self, instance):
        node = Task("t1")
        config = {"variable": "YMD", "step": 4, "start": "2024-01-01", "end": "2024-01-31"}
        start_config = deepcopy(config)
        instance._add_repeat(config, "date", node)
        assert config == start_config
        expected = ["YMD", 20240101, 20240131, 4]
        repeat = node.get_repeat()
        actual = [repeat.__getattribute__(a)() for a in ("name", "start", "end", "step")]
        assert actual == expected

    def test_ecflow__ECFlowDef__add_repeat__datelist(self, instance):
        node = Task("t1")
        config = {"variable": "YMD", "list": ["2024-01-01", "2024-01-31T00:00:00"]}
        start_config = deepcopy(config)
        instance._add_repeat(config, "datelist", node)
        assert config == start_config
        assert str(node.get_repeat()).strip() == 'repeat datelist YMD "20240101" "20240131"'

    def test_ecflow__ECFlowDef__add_repeat__datetime(self, instance):
        task = Task("t1")
        config = {
            "variable": "DT",
            "start": "2024-01-01",
            "end": "2024-01-01T12:00:00",
            "step": "01:00:00",
        }
        instance._add_repeat(config.copy(), "datetime", task)
        assert str(task.get_repeat()).strip() == (
            "repeat datetime DT 20240101T000000 20240101T120000 01:00:00"
        )

    @mark.parametrize("key", ["end", "start"])
    def test_ecflow__ECFlowDef__add_repeat__datetime__subsecond(self, instance, key):
        node = Task("t1")
        config = {
            "variable": "DT",
            "start": datetime(2024, 1, 1, tzinfo=UTC),
            "end": datetime(2024, 1, 2, tzinfo=UTC),
        }
        config[key] = datetime(2024, 1, 1, microsecond=500000, tzinfo=UTC)
        with raises(UWConfigError) as e:
            instance._add_repeat(config, "datetime", node)
        assert str(e.value) == (
            f"repeat_datetime {key}: time must have whole-second precision, "
            "not 2024-01-01T00:00:00.500000+00:00"
        )
        assert node.get_repeat().empty()

    def test_ecflow__ECFlowDef__add_repeat__day(self, instance):
        node = Task("t1")
        config = {"step": 1}
        instance._add_repeat(config.copy(), "day", node)
        assert node.get_repeat().step() == 1

    def test_ecflow__ECFlowDef__add_repeat__enumerated(self, instance):
        node = Task("t1")
        config = {"variable": "MEMBER", "list": ["m01", "m02", "m03"]}
        instance._add_repeat(config.copy(), "enumerated", node)
        assert 'repeat enumerated MEMBER "m01" "m02" "m03"' in node.get_repeat().__str__()

    def test_ecflow__ECFlowDef__add_repeat__int(self, instance):
        node = Task("t1")
        config = {"variable": "STEP", "start": 0, "end": 10, "step": 5}
        instance._add_repeat(config.copy(), "int", node)
        expected = ["STEP", 0, 10, 5]
        repeat = node.get_repeat()
        actual = [repeat.__getattribute__(a)() for a in ("name", "start", "end", "step")]
        assert actual == expected

    def test_ecflow__ECFlowDef__add_repeat__string(self, instance):
        node = Task("t1")
        config = {"variable": "VAR", "list": ["a", "b"]}
        instance._add_repeat(config.copy(), "string", node)
        assert str(node.get_repeat()).strip() == 'repeat string VAR "a" "b"'

    def test_ecflow__ECFlowDef__add_repeat__unknown_type(self, instance):
        node = Mock()
        config = {"name": "X"}
        with raises(UnboundLocalError):
            instance._add_repeat(config, "unknown", node)

    def test_ecflow__ECFlowDef__add_workflow_components__extern(self, instance):
        instance._config = {"extern": ["/path/to/ext1", "/path/to/ext2"]}
        instance._add_workflow_components()
        # Externs are added to the Defs object
        def_str = str(instance._d)
        assert "/path/to/ext1" in def_str
        assert "/path/to/ext2" in def_str

    def test_ecflow__ECFlowDef__add_workflow_components__suite(self, instance):
        instance._config = {"suite_test": {}}
        with patch.object(instance, "_add_node") as mock_add_node:
            instance._add_workflow_components()
        mock_add_node.assert_called_once()

    def test_ecflow__ECFlowDef__add_workflow_components__vars(self, instance):
        instance._config = {"vars": {"FOO": "bar"}}
        with patch.object(instance._d, "add_variable") as mock_add_var:
            instance._add_workflow_components()
        mock_add_var.assert_called_once_with({"FOO": "bar"})

    def test_ecflow__ECFlowDef__prepare_ecf_script__body_only(self, instance):
        suite = Suite("test")
        task = Task("t1")
        suite.add(task)
        instance._d.add(suite)
        config = {"body": "echo hello"}
        instance._prepare_ecf_script(config, task)
        expected = """
        #!/usr/bin/env bash

        echo hello
        """
        assert instance._scripts["/test/t1"] == dedent(expected).strip()

    def test_ecflow__ECFlowDef__prepare_ecf_script__with_includes(self, instance):
        suite = Suite("test")
        task = Task("t1")
        suite.add(task)
        instance._d.add(suite)
        config = {
            "body": "run.sh",
            "includes": {
                "entry": ["<head.h>", "<env.h>"],
                "exit": ["<tail.h>"],
            },
        }
        instance._prepare_ecf_script(config, task)
        result = instance._scripts["/test/t1"]
        assert "%include <head.h>" in result
        assert "%include <env.h>" in result
        assert "%include <tail.h>" in result
        assert "run.sh" in result

    def test_ecflow__ECFlowDef__prepare_ecf_script__with_manual(self, instance):
        suite = Suite("test")
        task = Task("t1")
        suite.add(task)
        instance._d.add(suite)
        config = {"body": "run.sh", "manual": "This is the manual page."}
        instance._prepare_ecf_script(config, task)
        result = instance._scripts["/test/t1"]
        assert "%manual" in result
        assert "This is the manual page." in result
        assert "%end" in result

    def test_ecflow__ECFlowDef__prepare_ecf_script__with_scheduler(self, instance):
        suite = Suite("test")
        task = Task("t1")
        suite.add(task)
        instance._d.add(suite)
        instance._scheduler = "slurm"
        config = {
            "body": "run.sh",
            "batchargs": {"account": "myacct", "nodes": 1, "walltime": "00:10:00"},
        }
        instance._prepare_ecf_script(config, task)
        result = instance._scripts["/test/t1"]
        assert "#SBATCH" in result
        assert "run.sh" in result


@mark.parametrize("insecure", [True, False])
def test_ecflow__client(insecure):
    portnum = 54321
    with (
        patch.object(ecflow, "Client") as Client,
        patch.dict(os.environ, {STR.ECF_SSL: "oldval"}),
    ):
        ecflow._client(port=portnum, insecure=insecure, prefix=None)
        assert os.environ[STR.ECF_SSL] == "oldval"  # restored
    Client.assert_called_once_with(socket.gethostname(), str(portnum))
    if insecure:
        Client().enable_ssl.assert_not_called()
    else:
        Client().enable_ssl.assert_called_once_with()


@mark.parametrize(("prefix", "expected"), [(None, "1"), ("myhost.54321", "myhost.54321")])
def test_ecflow__client__certificate_selection(expected, prefix):
    # ecFlow selects the client certificate based on ECF_SSL, which must be set when enable_ssl() is
    # called, then unset again since it was not originally set.
    portnum = 54321
    enable_ssl = Mock(side_effect=lambda: ecf_ssl.append(os.environ[STR.ECF_SSL]))
    ecf_ssl: list[str] = []
    with (
        patch.object(ecflow, "Client", return_value=Mock(enable_ssl=enable_ssl)),
        patch.dict(os.environ),
    ):
        os.environ.pop(STR.ECF_SSL, None)
        ecflow._client(port=portnum, insecure=False, prefix=prefix)
        assert STR.ECF_SSL not in os.environ  # restored
    assert ecf_ssl == [expected]


def test_ecflow__expand():
    families = {"expand": {"N": ["1", "2"]}, "vars": {"N": "{{ ec.N }}"}}
    config = {"ecflow": {"server": {}, "suitedef": {"suite_s": {"families_f{{ ec.N }}": families}}}}
    expanded = ecflow._expand(config)
    assert expanded["ecflow"]["suitedef"]["suite_s"] == {
        "family_f1": {"vars": {"N": "1"}},
        "family_f2": {"vars": {"N": "2"}},
    }
    assert "families_f{{ ec.N }}" in config["ecflow"]["suitedef"]["suite_s"]


@mark.parametrize("config", [{}, {"ecflow": {"server": {}}}, {"ecflow": {"suitedef": None}}])
def test_ecflow__expand__no_suitedef(config):
    assert ecflow._expand(config) == config


def test_ecflow__expand_block():
    config = {
        "expand": {"A": ["1", "2"], "B": ["x", "y"]},
        "vars": {"V": "{{ ec.Z }}{{ ec.A }}{{ ec.B }}"},
    }
    blocks = list(ecflow._expand_block(config, "t{{ ec.A }}", {"Z": "z"}, "p"))
    assert blocks == [
        ("t1", {"vars": {"V": "z1x"}}, {"A": "1", "B": "x", "Z": "z"}),
        ("t2", {"vars": {"V": "z2y"}}, {"A": "2", "B": "y", "Z": "z"}),
    ]


@mark.parametrize(
    ("expand", "msg"),
    [
        (None, "p.expand must map variable names to lists of values"),
        ({}, "p.expand must map variable names to lists of values"),
        ({"A": "1"}, "p.expand must map variable names to lists of values"),
        ({"A": ["1"], "B": ["x", "y"]}, "All expand variables under p must be the same length"),
    ],
)
def test_ecflow__expand_block__bad(expand, msg):
    with raises(UWConfigError, match=re.escape(msg)):
        list(ecflow._expand_block({"expand": expand}, "t", {}, "p"))


def test_ecflow__expand_nodes():
    config = {
        "families_f{{ ec.A }}": {
            "expand": {"A": ["1", "2"]},
            "tasks_t{{ ec.A }}{{ ec.B }}": {"expand": {"B": ["a"]}},
        },
        "family_g": {"tasks_u{{ ec.C }}": {"expand": {"C": ["3"]}}},
        "task_h": {"vars": {"X": "{{ ec.A }}"}},
        "trigger": "1==1",
    }
    assert ecflow._expand_nodes(config, {}, "p") == {
        "family_f1": {"task_t1a": {}},
        "family_f2": {"task_t2a": {}},
        "family_g": {"task_u3": {}},
        "task_h": {"vars": {"X": "{{ ec.A }}"}},
        "trigger": "1==1",
    }


@mark.parametrize(
    "config",
    [
        {"tasks_t{{ ec.A }}": {"expand": {"A": ["1", "1"]}}},
        {"task_t1": {}, "tasks_t{{ ec.A }}": {"expand": {"A": ["1"]}}},
        {"tasks_t{{ ec.A }}": {"expand": {"A": ["1"]}}, "task_t1": {}},
    ],
)
def test_ecflow__expand_nodes__duplicate(config):
    with raises(
        UWConfigError, match=r"Expanding p\.tasks_t\{\{ ec\.A \}\} defines duplicate node task_t1"
    ):
        ecflow._expand_nodes(config, {}, "p")


@mark.parametrize(
    ("value", "expected"),
    [
        ("6:00:00", "06:00:00"),
        ("0:0:1", "00:00:01"),
        ("1:2:3", "01:02:03"),
        ("00:120:00", "02:00:00"),
        ("0:0:90", "00:01:30"),
        ("0:6000:00", "100:00:00"),
        ("100:30:00", "100:30:00"),
        ("0006:00:00", "06:00:00"),
        (timedelta(seconds=1), "00:00:01"),
        (timedelta(hours=6), "06:00:00"),
        (timedelta(days=1), "24:00:00"),
        (timedelta(hours=100, minutes=30, seconds=15), "100:30:15"),
    ],
)
def test_ecflow__hhmmss(expected, value):
    assert ecflow._hhmmss(value) == expected


@mark.parametrize(
    ("value", "shown"),
    [
        ("0:00:00", "0:00:00"),
        (timedelta(0), "0:00:00"),
        (timedelta(hours=-1), "-1 day, 23:00:00"),
        (timedelta(hours=1, microseconds=500000), "1:00:00.500000"),
    ],
)
def test_ecflow__hhmmss__invalid(shown, value):
    with raises(UWConfigError) as e:
        ecflow._hhmmss(value)
    assert str(e.value) == (
        f"repeat_datetime step must be a positive whole number of seconds, not {shown}"
    )


class Test_ServerThread:  # noqa: N801
    """
    Tests for class uwtools.ecflow._ServerThread.
    """

    def test_ecflow__ServerThread__init(self):
        thread = ecflow._ServerThread(target=lambda: None)
        assert thread.error is None
        assert isinstance(thread.initial, ecflow.Event)
        assert not thread.initial.is_set()
        assert thread.port is None
        assert thread.proc is None
        assert isinstance(thread.terminal, ecflow.Event)
        assert not thread.terminal.is_set()


def test_ecflow__node():
    task = ecflow._node(cls=Task, name="foo")
    assert isinstance(task, Task)


def test_ecflow__node__bad_name():
    with raises(UWConfigError) as e:
        ecflow._node(cls=Task, name=".bad.")
    assert "Invalid node name" in str(e)


def test_ecflow__openssl__not_found():
    with (
        patch.object(ecflow.shutil, "which", return_value=None),
        raises(UWError, match="openssl not found on PATH"),
    ):
        ecflow._openssl()


def test_ecflow__server_report(capsys):
    ecflow._server_report(port=54321, env={STR.ECF_HOST: "host.com", STR.ECF_SSL: "1"})
    report = yaml.safe_load(capsys.readouterr().out)
    assert report == {STR.ECF_HOST: "host.com", STR.ECF_SSL: "1", STR.ECF_PORT: "54321"}


def test_ecflow__server_start__doa(tmp_path):
    thread = ecflow._ServerThread()
    with (
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd") as run_shell_cmd,
    ):
        thread.terminal.set()
        ecflow._server_start(env={STR.ECF_HOME: tmp_path}, port=9999)
    run_shell_cmd.assert_not_called()  # main loop never entered
    assert thread.error is None
    assert thread.initial.is_set()
    assert thread.port is None
    assert thread.proc is None


def test_ecflow__server_start__bad_ecf_home(tmp_path):
    ecf_home = tmp_path / "home"
    tmp_path.chmod(0o555)
    thread = ecflow._ServerThread()
    with patch.object(ecflow, "current_thread", return_value=thread):
        ecflow._server_start(env={STR.ECF_HOME: ecf_home}, port=9999)
    assert thread.error == f"Failed to create ECF_HOME directory {ecf_home}"
    assert not thread.initial.is_set()
    assert thread.port is None
    assert thread.proc is None
    tmp_path.chmod(0o755)


def test_ecflow__server_start__fixed_port_ssl(tmp_path):
    def f(*_args, **_kwargs):
        run_shell_cmd.call_args.kwargs["callback"](proc)
        thread.terminal.set()
        return True, "all good"

    header = tmp_path / "server.h"
    assert not header.is_file()
    proc = object()
    thread = ecflow._ServerThread()
    with (
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd", side_effect=f) as run_shell_cmd,
    ):
        ecflow._server_start(env={STR.ECF_HOME: tmp_path, STR.ECF_SSL: "1"}, port=3141)
    assert run_shell_cmd.call_args.kwargs["cmd"] == ["ecflow_server"]
    assert run_shell_cmd.call_args.kwargs["cwd"] == tmp_path
    assert thread.error is None
    assert thread.initial.is_set()
    assert thread.port == 3141
    assert thread.proc is proc
    assert header.is_file()
    expected = """
    export ECF_HOST=%ECF_HOST%
    export ECF_JOB=%ECF_JOB%
    export ECF_JOBOUT=%ECF_JOBOUT%
    export ECF_NAME=%ECF_NAME%
    export ECF_PASS=%ECF_PASS%
    export ECF_PORT=%ECF_PORT%
    export ECF_SSL=%ECF_SSL%
    export ECF_TRYNO=%ECF_TRYNO%
    export PATH={conda}/bin/:$PATH
    """.format(conda=os.environ["CONDA_PREFIX"])
    assert header.read_text() == dedent(expected).lstrip()


def test_ecflow__server_start__fixed_port_insecure(tmp_path):
    def f(*_args, **_kwargs):
        run_shell_cmd.call_args.kwargs["callback"](None)
        thread.terminal.set()
        return True, "all good"

    header = tmp_path / "server.h"
    thread = ecflow._ServerThread()
    with (
        patch.dict(os.environ, {STR.ECF_SSL: "1"}),  # inherited ECF_SSL
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd", side_effect=f) as run_shell_cmd,
    ):
        ecflow._server_start(env={STR.ECF_HOME: tmp_path}, port=3141)
    assert run_shell_cmd.call_args.kwargs["cmd"] == ["ecflow_server"]
    assert STR.ECF_SSL not in run_shell_cmd.call_args.kwargs["env"]
    expected = """
    export ECF_HOST=%ECF_HOST%
    export ECF_JOB=%ECF_JOB%
    export ECF_JOBOUT=%ECF_JOBOUT%
    export ECF_NAME=%ECF_NAME%
    export ECF_PASS=%ECF_PASS%
    export ECF_PORT=%ECF_PORT%
    export ECF_TRYNO=%ECF_TRYNO%
    export PATH={conda}/bin/:$PATH
    """.format(conda=os.environ["CONDA_PREFIX"])
    assert header.read_text() == dedent(expected).lstrip()


def test_ecflow__server_start__fixed_port_other_failure(tmp_path, uwcaplog):
    thread = ecflow._ServerThread()
    success, output = False, "ABJECT FAILURE"
    with (
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd", return_value=(success, output)),
    ):
        ecflow._server_start(env={STR.ECF_HOME: tmp_path}, port=3141)
    assert "ABJECT FAILURE" in uwcaplog.text
    assert thread.error == "ecflow_server failed on port 3141"
    assert thread.initial.is_set()
    assert thread.port is None
    assert thread.proc is None
    assert thread.terminal.is_set()


def test_ecflow__server_start__fixed_port_unavailable(tmp_path):
    thread = ecflow._ServerThread()
    success, output = False, "bind: Address already in use"
    with (
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd", return_value=(success, output)),
    ):
        ecflow._server_start(env={STR.ECF_HOME: tmp_path}, port=3141)
    assert thread.error == "Requested port 3141 is unavailable"
    assert thread.initial.is_set()
    assert thread.port is None
    assert thread.proc is None
    assert thread.terminal.is_set()


def test_ecflow__server_start__launch_failure(tmp_path):
    thread = ecflow._ServerThread()
    err = FileNotFoundError(2, "No such file or directory", "ecflow_server")
    with (
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd", side_effect=err),
    ):
        ecflow._server_start(env={STR.ECF_HOME: tmp_path}, port=3141)
    assert thread.error is not None
    assert thread.error.startswith("Failed to launch ecflow_server:")
    assert thread.initial.is_set()
    assert thread.port is None
    assert thread.proc is None
    assert thread.terminal.is_set()


def test_ecflow__server_start__random_port_failure(tmp_path, uwcaplog):
    thread = ecflow._ServerThread()
    success, output = False, "bad\nnews"
    with (
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd", return_value=(success, output)),
        patch.object(ecflow.random, "randint", return_value=31415),
    ):
        ecflow._server_start(env={STR.ECF_HOME: tmp_path}, port=None)
    lines = uwcaplog.text.split("\n")
    assert "bad" in lines
    assert "news" in lines
    assert thread.error == "ecflow_server failed on port 31415"
    assert thread.initial.is_set()
    assert thread.port is None
    assert thread.proc is None
    assert thread.terminal.is_set()


def test_ecflow__server_start__random_port_retries_until_available(tmp_path):
    def f(*_args, **_kwargs):
        port = run_shell_cmd.call_args.kwargs["env"][STR.ECF_PORT]
        if int(port) == ports[0]:
            return False, "ecf: bind: Address already in use"
        run_shell_cmd.call_args.kwargs["callback"](None)
        return True, "all good"

    cwd = tmp_path / "ecf"
    assert not cwd.exists()
    thread = ecflow._ServerThread()
    ports = [12345, 54321]
    with (
        patch.object(ecflow, "current_thread", return_value=thread),
        patch.object(ecflow, "run_shell_cmd", side_effect=f) as run_shell_cmd,
        patch.object(ecflow.random, "randint", side_effect=ports),
    ):
        ecflow._server_start(env={STR.ECF_HOME: cwd}, port=None)
    assert thread.port == 54321
    assert thread.error is None
    assert cwd.is_dir()


@mark.parametrize("env", [{"FOO": "bar"}, None])
@mark.parametrize("insecure", [True, False])
@mark.parametrize("ping_effect", [None, [RuntimeError("Failed to connect"), None]])
def test_ecflow__server_wait__ok(env, insecure, ping_effect, uwcaplog):
    portnum = 54321
    thread = ecflow._ServerThread()
    ping = Mock(side_effect=ping_effect)
    with (
        patch.object(ecflow, "_client", return_value=Mock(ping=ping)) as _client,
        patch.object(ecflow, "_server_report") as _server_report,
        patch.object(ecflow, "sleep") as sleep,
        patch.object(
            ecflow._ServerThread,
            "port",
            new=PropertyMock(side_effect=[None, portnum, portnum]),
            create=True,
        ) as port,
    ):
        ecflow._server_wait(thread, insecure=insecure, env=env, prefix="myhost.54321")
    _client.assert_called_with(portnum, insecure, "myhost.54321")
    _server_report.assert_called_once_with(portnum, env)
    assert f"Server started on port {portnum}" in uwcaplog.text
    if ping_effect:
        assert _client.call_count == 2
        assert port.call_count == 3
        assert sleep.call_count == 2
    else:
        assert _client.call_count == 1
        assert port.call_count == 2
        assert sleep.call_count == 1


def test_ecflow__server_wait__no_op(uwcaplog):
    # The outer loop terminates without thread.port ever being set, so _server_wait() exits without
    # any actions being taken.
    thread = ecflow._ServerThread()
    with (
        patch.object(ecflow, "_client") as _client,
        patch.object(ecflow, "_server_report") as _server_report,
        patch.object(ecflow, "sleep") as sleep,
        patch.object(thread.terminal, "is_set", Mock(side_effect=[False, True])),
    ):
        ecflow._server_wait(thread, insecure=False, env=None, prefix=None)
    _client.assert_not_called()
    _server_report.assert_not_called()
    assert not uwcaplog.text
    sleep.assert_called_once()


def test_ecflow__server_wait__unhandled_exception(uwcaplog):
    portnum = 54321
    thread = ecflow._ServerThread()
    thread.port = portnum
    msg = "UNMITIGATED DISASTER"
    ping = Mock(side_effect=RuntimeError(msg))
    with (
        patch.object(ecflow, "_client", return_value=Mock(ping=ping)) as _client,
        patch.object(ecflow, "_server_report") as _server_report,
        patch.object(ecflow, "sleep") as sleep,
        raises(UWError) as e,
    ):
        ecflow._server_wait(thread, insecure=False, env=None, prefix=None)
    _client.assert_called_once_with(portnum, False, None)
    _server_report.assert_not_called()
    assert msg in uwcaplog.text
    assert str(e.value) == "Could not start server on port 54321"
    sleep.assert_not_called()


def test_ecflow__ssl_check__all_files_exist(logged, tmp_path):
    ssl_dir = tmp_path / ".ecflowrc" / "ssl"
    ssl_dir.mkdir(parents=True)
    prefix = "myhost.3141"
    fns = [f"{prefix}.{ext}" for ext in ("crt", "key", "pem")]
    for fn in fns:
        (ssl_dir / fn).touch()
    with patch.object(ecflow, "_SSL_DIR", ssl_dir):
        ecflow._ssl_check(prefix)
    assert logged("Using SSL certificates %s in %s" % (", ".join(fns), ssl_dir))


@mark.parametrize("excluded", ["dh2048.pem", "server.crt", "server.key"])
@mark.parametrize("ssl_dir_exists", [True, False])
def test_ecflow__ssl_check__missing_default_files_raises(
    excluded, ssl_dir_exists, tmp_path, uwcaplog
):
    ssl_dir = tmp_path / "ssl"
    if ssl_dir_exists:
        ssl_dir.mkdir()
        fns = ["dh2048.pem", "server.crt", "server.key"]
        fns.remove(excluded)
        for fn in fns:
            (ssl_dir / fn).touch()
    with patch.object(ecflow, "_SSL_DIR", ssl_dir), raises(UWSSLCertificateError):
        ecflow._ssl_check(None)
    msgs = [
        "Missing SSL certificate file(s): %s" % (ssl_dir / excluded),
        "Provide these files or remove %s to automatically generate" % ssl_dir,
    ]
    for msg in msgs:
        if ssl_dir_exists:
            assert msg in uwcaplog.text


@mark.parametrize("excluded", ["crt", "key", "pem"])
def test_ecflow__ssl_check__missing_named_files_raises(excluded, tmp_path, uwcaplog):
    prefix = "myhost.3141"
    for extension in [x for x in ("crt", "key", "pem") if x != excluded]:
        (tmp_path / f"{prefix}.{extension}").touch()
    with patch.object(ecflow, "_SSL_DIR", tmp_path), raises(UWSSLCertificateError):
        ecflow._ssl_check(prefix)
    msg = "Missing SSL certificate file(s): %s" % (tmp_path / f"{prefix}.{excluded}")
    assert msg in uwcaplog.text


def test_ecflow__ssl_generate_cert__failure(tmp_path):
    cert_path = tmp_path / "server.crt"
    key_path = tmp_path / "server.key"
    with (
        patch.object(ecflow, "run_shell_cmd", return_value=(False, "error")),
        raises(UWError, match="Failed to generate SSL certificate"),
    ):
        ecflow._ssl_generate_cert(cert_path, key_path)
    assert not cert_path.is_file()
    assert not key_path.is_file()


def test_ecflow__ssl_generate_cert__success(tmp_path):
    cert_path = tmp_path / "server.crt"
    key_path = tmp_path / "server.key"
    ecflow._ssl_generate_key(key_path)
    ecflow._ssl_generate_cert(cert_path, key_path)
    assert cert_path.is_file()
    # umask 077 in the shell command yields owner-only permissions on generated files.
    assert oct(cert_path.stat().st_mode)[-3:] == "600"


def test_ecflow__ssl_generate_dhparam__failure(tmp_path):
    path = tmp_path / "dh2048.pem"
    with (
        patch.object(ecflow, "run_shell_cmd", return_value=(False, "error")),
        raises(UWError, match="Failed to generate DH parameters"),
    ):
        ecflow._ssl_generate_dhparam(path)
    assert not path.is_file()


def test_ecflow__ssl_generate_dhparam__success(tmp_path):
    # DH-parameter generation is slow and entropy-dependent, so (unlike the key and cert tests,
    # which exercise real openssl) mock the subprocess call and assert the command string. The
    # resulting 0600 permissions are verified for real by the key and cert tests, which share the
    # umask 077 shell mechanism.
    path = tmp_path / "dh2048.pem"
    with patch.object(ecflow, "run_shell_cmd", return_value=(True, "")) as mock_run:
        ecflow._ssl_generate_dhparam(path)
    mock_run.assert_called_once()
    cmd = mock_run.call_args.kwargs["cmd"]
    assert "umask 077" in cmd
    assert f"dhparam -out {path} 2048" in cmd


def test_ecflow__ssl_generate_key__failure(tmp_path):
    path = tmp_path / "server.key"
    with (
        patch.object(ecflow, "run_shell_cmd", return_value=(False, "error")),
        raises(UWError, match="Failed to generate SSL private key"),
    ):
        ecflow._ssl_generate_key(path)
    assert not path.is_file()


def test_ecflow__ssl_generate_key__success(tmp_path):
    path = tmp_path / "server.key"
    ecflow._ssl_generate_key(path)
    assert path.is_file()
    # umask 077 in the shell command yields owner-only permissions on generated files.
    assert oct(path.stat().st_mode)[-3:] == "600"


def test_ecflow__ssl_provision__creates_dir_and_files(logged, tmp_path):
    ssl_dir = tmp_path / ".ecflowrc" / "ssl"

    def fake_run(cmd, **_kwargs):
        # Emulate openssl by creating the file named after its "-out" argument.
        parts = cmd.split()
        Path(parts[parts.index("-out") + 1]).touch()
        return (True, "")

    with (
        patch.object(ecflow, "_SSL_DIR", ssl_dir),
        patch.object(ecflow, "run_shell_cmd", side_effect=fake_run),
    ):
        ecflow._ssl_provision()
    assert ssl_dir.is_dir()
    assert (ssl_dir / "server.key").is_file()
    assert (ssl_dir / "server.crt").is_file()
    assert (ssl_dir / "dh2048.pem").is_file()
    assert logged("SSL certificate files written to %s" % ssl_dir)


@mark.parametrize(
    ("key", "expected"),
    [
        ("task_foo", ("task", "foo")),
        ("family_my_family", ("family", "my_family")),
        ("suite_prod", ("suite", "prod")),
        ("vars", ("vars", "")),
        ("task_foo_bar_baz", ("task", "foo_bar_baz")),
    ],
)
def test_ecflow__tag_name(key, expected):
    assert ecflow._tag_name(key) == expected


@mark.parametrize("valid", [True, False])
def test_ecflow__validate(valid):
    suite = {"suite_s": {}} if valid else {"suite_s": {"clock": "bogus"}}
    config = {"ecflow": {"suitedef": suite}}
    if valid:
        ecflow._validate(config)
    else:
        with raises(UWConfigError):
            ecflow._validate(config)


@mark.parametrize(
    "value",
    [
        "2024-01-31",
        "2024-01-31T00:00:00",
        "2024-01-31 00:00:00",
        date(2024, 1, 31),
        datetime(2024, 1, 31, tzinfo=UTC).replace(tzinfo=None),
    ],
)
def test_ecflow__yyyymmdd(value):
    assert ecflow._yyyymmdd(value, "somewhere") == 20240131


@mark.parametrize(
    ("value", "shown"),
    [
        ("2024-01-31T12:30:00", "2024-01-31T12:30:00"),
        ("2024-01-31 00:00:01", "2024-01-31T00:00:01"),
        (datetime(2024, 1, 31, 23, 59, 59, tzinfo=UTC).replace(tzinfo=None), "2024-01-31T23:59:59"),
    ],
)
def test_ecflow__yyyymmdd__not_midnight(shown, value):
    with raises(UWConfigError) as e:
        ecflow._yyyymmdd(value, "somewhere")
    assert str(e.value) == f"somewhere: time must be 00:00:00, not {shown}"


def test_ecflow_import_error():
    with (
        patch.dict(sys.modules, {"ecflow": None}),
        raises(ImportError, match="ecFlow Python library could not be imported"),
    ):
        reload(ecflow)
