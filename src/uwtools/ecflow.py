"""
Support for creating ecFlow suite definitions and ecf scripts.
"""

from __future__ import annotations

import json
import os
import random
import shutil
import signal
import socket
from copy import deepcopy
from datetime import time, timedelta
from pathlib import Path
from threading import Event, Thread, current_thread
from time import sleep
from typing import TYPE_CHECKING, cast

try:
    from ecflow import (  # type: ignore[import-untyped]
        Autoarchive,
        Autocancel,
        Client,
        Clock,
        Cron,
        Date,
        Defs,
        DState,
        Family,
        Late,
        Node,
        RepeatDate,
        RepeatDateList,
        RepeatDateTime,
        RepeatDay,
        RepeatEnumerated,
        RepeatInteger,
        RepeatString,
        Suite,
        Task,
    )
except ImportError as e:
    msg = (
        "The ecFlow Python library could not be imported. To use ecFlow functionality, ensure "
        "that the ecFlow executables are on PATH and the ecFlow Python libraries are on "
        "PYTHONPATH. "
    )
    raise ImportError(msg) from e

from uwtools.config.formats.yaml import YAMLConfig
from uwtools.config.validator import validate_internal
from uwtools.exceptions import UWConfigError, UWError, UWSSLCertificateError
from uwtools.logging import log
from uwtools.scheduler import JobScheduler
from uwtools.strings import STR
from uwtools.utils.file import writable
from uwtools.utils.processing import run_shell_cmd
from uwtools.utils.time import to_datetime

if TYPE_CHECKING:
    from collections.abc import Iterator
    from datetime import date, datetime
    from subprocess import Popen
    from types import FrameType

    from ecflow import NodeContainer


# Public

ECFLOW_PORT_MIN = 1024  # minimum TCP port number accepted by ecFlow
ECFLOW_PORT_MAX = 49151  # maximum TCP port number accepted by ecFlow


def realize(
    config: YAMLConfig | Path | None,
    output_path: Path | None = None,
    scripts_path: Path | None = None,
) -> str:
    """
    Realize the ecFlow suite defined in a given YAML as a Suite Definition and corresponding ecf
    scripts (if 'scripts_path' is provided).

    :param config: Path to YAML input file (None => read stdin), or YAMLConfig object.
    :param output_path: Path to write the rendered Suite Definition file (None => write to stdout).
    :param scripts_path: Path to write the rendered ecf scripts (None => do not write scripts).
    :return: Suite Definition as a string.
    """
    suite = _ECFlowDef(config)
    suite.write_suite_definition(output_path)
    if scripts_path:
        suite.write_ecf_scripts(scripts_path)
    return str(suite)


def server(
    config: dict | YAMLConfig | Path | None,
    port: int | None = None,
    insecure: bool = False,
    report: bool = False,
) -> None:
    """
    Start an ecFlow server, optionally with SSL security disabled.

    The server runs in the foreground until interrupted (e.g. via CTRL-C), then terminated.

    :param config: Config providing server settings (None => read stdin).
    :param port: TCP port to use (None => random port between ECFLOW_PORT_MIN and ECFLOW_PORT_MAX).
    :param insecure: Start the server without SSL security.
    :param report: Output server details (e.g. hostname, port) as JSON to stdout.
    :raises UWError: If the server fails to start.
    """

    def certsetup() -> None:
        try:
            _ssl_check(prefix)
        except UWSSLCertificateError as e:
            if ecf_ssl in [True, None]:
                _ssl_provision()
            else:
                msg = "Named SSL certificate files not found for ECF_SSL=%s" % ecf_ssl
                raise UWSSLCertificateError(msg) from e

    def terminate(_signum: int, _frame: FrameType | None) -> None:
        thread.terminal.set()
        thread.initial.wait()
        if thread.proc:
            assert thread.port
            c = _client(thread.port, insecure, prefix)
            log.info("Halting")
            c.halt_server()
            log.info("Checkpointing")
            c.checkpt()
            log.info("Terminating")
            c.terminate_server()
            thread.proc.wait()

    config = YAMLConfig(config)
    config.realize()
    validate(config)
    env = deepcopy(config.data[STR.ecflow][STR.server])
    env[STR.ECF_HOST] = socket.gethostname()
    ecf_ssl = env.get(STR.ECF_SSL)
    prefix = ecf_ssl if isinstance(ecf_ssl, str) else None
    insecure = insecure or ecf_ssl is False
    if insecure:
        env.pop(STR.ECF_SSL, None)
    else:
        certsetup()
        env[STR.ECF_SSL] = prefix or "1"
    thread = _ServerThread(target=_server_start, args=[env, port])
    signal.signal(signal.SIGINT, terminate)
    thread.start()
    _server_wait(thread, insecure, env if report else None, prefix)
    thread.join()
    if thread.error:
        raise UWError(thread.error)


def validate(config: dict | YAMLConfig | Path | None = None) -> bool:
    """
    Validate an ecFlow config against the internal ecFlow schema.

    :param config: A dict, a YAMLConfig, a path to a YAML file, or None (None => read stdin).
    :return: True if the config conforms to the schema.
    :raises: UWConfigError if validation fails.
    """
    if not isinstance(config, dict):
        config = (config if isinstance(config, YAMLConfig) else YAMLConfig(config)).realize().data
    _validate(_expand(config))
    return True


# Private

_SSL_DIR = Path.home() / ".ecflowrc" / "ssl"
_SSL_KEY = "server.key"
_SSL_CERT = "server.crt"
_SSL_DHPARAM = "dh2048.pem"
_SSL_FILES = [_SSL_DHPARAM, _SSL_CERT, _SSL_KEY]


class _ECFlowDef:
    """
    Generate an ecFlow definition file from a YAML config.
    """

    def __init__(self, config: dict | YAMLConfig | Path | None = None) -> None:
        log.debug("Creating ecFlow definition from %s", config or "stdin")
        cfgobj = config if isinstance(config, YAMLConfig) else YAMLConfig(config)
        config = _expand(cfgobj.realize().data)
        _validate(config)
        self._config = config[STR.ecflow][STR.suitedef]
        self._d = Defs()
        self._scheduler = self._config.get(STR.scheduler)
        self._scripts: dict[str, str] = {}
        log.debug("Adding workflow components to suite definition.")
        self._add_workflow_components()
        log.debug("Workflow components added. Scripts: %s", list(self._scripts.keys()))
        check_errors = self._d.check()
        assert not check_errors, check_errors

    def __str__(self):
        return self._d.__str__()

    # Public

    def write_ecf_scripts(self, path: Path) -> None:
        """
        The ecf scripts for this workflow.

        :param path: Where to write the ecFlow scripts.
        """
        if self._scripts:
            for subpath, content in self._scripts.items():
                outpath = (path / Path(subpath).relative_to("/")).with_suffix(".ecf")
                outpath.parent.mkdir(parents=True, exist_ok=True)
                log.debug("Writing ecf script: %s", outpath)
                outpath.write_text(content + "\n")
        else:
            log.debug("No scripts are configured for this workflow.")

    def write_suite_definition(self, path: Path | None) -> None:
        """
        The suite definition artifact.

        :param path: Where to write the suite definition.
        """
        if path:
            log.debug("Creating output directory for suite definition: %s", path)
            path.mkdir(parents=True, exist_ok=True)
            path = path / "suite.def"
            log.debug("Writing suite definition to: %s", path)
        else:
            log.debug("No output path provided, writing the suite definition to stdout.")
        with writable(path) as f:
            print(str(self).rstrip("\n"), file=f)

    # Private

    def _add_node(self, config: dict, node: Node, parent: NodeContainer) -> None:  # noqa: PLR0915
        """
        Add a suite|family|task (node) to a suite|family (parent).

        :param config: Configuration data for these components.
        :param node: The node to add to the parent.
        :param parent: The parent object to add this node to.
        """
        node = parent.add(node).get_all_nodes()[-1]
        add_items = lambda method, cfg: [method(*args) for args in cfg]
        for key, subconfig in config.items():
            tag, name = _tag_name(key)
            match tag:
                # Tree buiding cases
                case STR.family:
                    self._add_node(subconfig, _node(Family, name), node)
                case STR.task:
                    self._add_node(subconfig, _node(Task, name), node)
                # Node attribute cases
                case STR.autoarchive:
                    node.add_autoarchive(self._autoarchive(subconfig))
                case STR.autocancel:
                    node.add_autocancel(self._autocancel(subconfig))
                case STR.clock:
                    node.add_clock(Clock(subconfig == STR.hybrid))
                case STR.complete:
                    node.add_complete(subconfig)
                case STR.cron:
                    for entry in subconfig:
                        node.add_cron(self._cron(entry))
                case STR.date:
                    for date in subconfig:
                        node.add_date(Date(date))
                case STR.day:
                    for day in subconfig:
                        node.add_day(day)
                case STR.defstatus:
                    node.add_defstatus(getattr(DState, subconfig))
                case STR.events:
                    for event in subconfig:
                        if isinstance(event, list):
                            node.add_event(*event)
                        else:
                            node.add_event(event)
                case STR.inlimits:
                    add_items(node.add_inlimit, subconfig)
                case STR.labels:
                    add_items(node.add_label, subconfig)
                case STR.late:
                    node.add_late(Late(**subconfig))
                case STR.limits:
                    add_items(node.add_limit, subconfig)
                case STR.meters:
                    add_items(node.add_meter, subconfig)
                case STR.repeat:
                    self._add_repeat(subconfig, name, node)
                case STR.script:
                    self._prepare_ecf_script(subconfig, node)
                case STR.time:
                    for time_ in subconfig:
                        node.add_time(time_)
                case STR.today:
                    for today in subconfig:
                        node.add_today(today)
                case STR.trigger:
                    node.add_trigger(subconfig)
                case STR.vars:
                    node.add_variable(subconfig)
                case _:
                    msg = f"Unrecognized tag: {tag}"
                    raise AssertionError(msg)

    def _add_repeat(self, config: dict, name: str, node: Node) -> None:
        """
        Adds a repeat to a node.

        :param config: Configuration for the repeat.
        :param name: The name of the repeat.
        :param node: The node to add the repeat to.
        """
        match name:
            case STR.date:
                repeat = RepeatDate
                config = config.copy()
                for key in (STR.start, STR.end):
                    config[key] = _yyyymmdd(config[key], f"repeat_date {key}")
            case STR.datelist:
                repeat = RepeatDateList
                config = config.copy()
                config[STR.list] = [
                    _yyyymmdd(x, f"repeat_datelist list[{i}]")
                    for i, x in enumerate(config[STR.list])
                ]
            case STR.datetime:
                repeat = RepeatDateTime
                config = config.copy()
                for key in (STR.start, STR.end):
                    dt = to_datetime(config[key])
                    if dt.microsecond:
                        msg = "repeat_datetime %s: time must have whole-second precision, not %s"
                        raise UWConfigError(msg % (key, dt.isoformat()))
                    config[key] = dt.strftime("%Y%m%dT%H%M%S")
                config[STR.step] = _hhmmss(config.get(STR.step, "24:00:00"))
            case STR.day:
                repeat = RepeatDay
            case STR.enumerated:
                repeat = RepeatEnumerated
            case STR.int:
                repeat = RepeatInteger
            case STR.string:
                repeat = RepeatString
        # The schema-checked config blocks for each of these will be the variable and either the
        # start/end/[step] keys or the list key. Since they must be passed as positional arguments,
        # ensure their order is either (argument, start, end, [step]) or (argument, list).
        args = [
            config.get(k)
            for k in (STR.variable, STR.start, STR.end, STR.step, STR.list)
            if config.get(k) is not None
        ]
        node.add_repeat(repeat(*args))

    def _add_workflow_components(self) -> None:
        """
        Add suite(s) and other attributes to the suite definition.
        """
        for key, subconfig in self._config.items():
            tag, name = _tag_name(key)
            match tag:
                case STR.extern:
                    for ext in subconfig:
                        self._d.add_extern(ext)
                case STR.vars:
                    self._d.add_variable(subconfig)
                case STR.suite:
                    self._add_node(subconfig, _node(Suite, name), self._d)

    def _autoarchive(self, config: dict) -> Autoarchive:
        """
        Build an autoarchive attribute from its configuration.

        :param config: Configuration for the autoarchive ('days' or 'time', plus optional flags).
        """
        idle = config.get(STR.idle, False)
        if (days := config.get(STR.days)) is not None:
            return Autoarchive(days, idle)
        hour, minute, relative = self._time_and_relative(config)
        return Autoarchive(hour, minute, relative, idle)

    def _autocancel(self, config: dict) -> Autocancel:
        """
        Build an autocancel attribute from its configuration.

        :param config: Configuration for the autocancel ('days' or 'time', plus optional flags).
        """
        if (days := config.get(STR.days)) is not None:
            return Autocancel(days)
        hour, minute, relative = self._time_and_relative(config)
        return Autocancel(hour, minute, relative)

    def _cron(self, config: str | dict) -> Cron:
        """
        Build a cron attribute from its configuration.

        :param config: A time string, or a mapping with 'time' and optional day/month filters.
        """
        if isinstance(config, str):
            return Cron(config)
        kwargs = {
            k: config[k]
            for k in (STR.days_of_week, STR.days_of_month, STR.months)
            if config.get(k) is not None
        }
        return Cron(config[STR.time], **kwargs)

    def _prepare_ecf_script(self, config: dict, task: Task) -> None:
        """
        Prepare and store an ecf script to later write to disk.

        :param config: The configuration for the script.
        :param task: The ecFlow task node.
        """
        interpreter = "#!/usr/bin/env bash"
        directives = ""
        if self._scheduler and (batchargs := config.get(STR.batchargs)):
            props = {STR.scheduler: self._scheduler, **batchargs}
            scheduler = JobScheduler.get_scheduler(props)
            directives = "\n".join(scheduler.directives)
        fmt = lambda k: "\n\n".join(
            f"%include {x}" for x in config.get(STR.includes, {}).get(k, [])
        )
        includes_entry, includes_exit = map(fmt, [STR.entry, STR.exit])
        manual = "\n".join(["%manual", config[STR.manual], "%end"]) if STR.manual in config else ""
        sections = [interpreter, directives, includes_entry, "{body}", includes_exit, manual]
        contents = "\n\n".join(filter(None, sections)).format(body=config[STR.body])
        self._scripts[task.get_abs_node_path()] = contents

    @staticmethod
    def _time_and_relative(config: dict) -> tuple[int, int, bool]:
        """
        Parse the hour, minute, and relativity of an autoarchive/autocancel time config.

        A leading '+' on the time, or a true 'relative' flag, selects relative mode.

        :param config: Configuration containing a 'time' value and optional 'relative' flag.
        :return: The hour, minute, and whether the time is relative.
        """
        value = config[STR.time]
        hour, minute = value.lstrip("+").split(":")
        relative = value.startswith("+") or config.get(STR.relative, False)
        return int(hour), int(minute), relative


class _ServerThread(Thread):
    """
    A thread that runs an ecFlow server, tracking runtime-state attributes.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.error: str | None = None
        self.initial = Event()
        self.port: int | None = None
        self.proc: Popen | None = None
        self.terminal = Event()


def _client(port: int, insecure: bool, prefix: str | None) -> Client:
    """
    Returns an ecFlow client, optionally with SSL enabled.

    :param port: TCP port to use.
    :param insecure: Start the server without SSL security.
    :param prefix: Custom certificate-filename prefix.
    """
    hostname = socket.gethostname()
    c = Client(hostname, str(port))
    if not insecure:
        # Ensure ECF_SSL is set correctly during the enable_ssl() call:
        val = os.environ.get(STR.ECF_SSL)
        os.environ[STR.ECF_SSL] = prefix or "1"
        try:
            c.enable_ssl()
        finally:
            if val is None:
                os.environ.pop(STR.ECF_SSL, None)
            else:
                os.environ[STR.ECF_SSL] = val
    return c


def _expand(config: dict) -> dict:
    """
    Return a copy of an ecFlow config with its expand blocks replaced by the nodes they define.

    :param config: An ecFlow config.
    :raises: UWConfigError if an expand block is malformed or defines a duplicate node.
    """
    config = deepcopy(config)
    ecflow = config.get(STR.ecflow)
    if isinstance(ecflow, dict) and isinstance(ecflow.get(STR.suitedef), dict):
        path = f"{STR.ecflow}.{STR.suitedef}"
        ecflow[STR.suitedef] = _expand_nodes(ecflow[STR.suitedef], {}, path)
    return config


def _expand_block(
    config: dict, name: str, refs: dict, path: str
) -> Iterator[tuple[str, dict, dict]]:
    """
    Yield the name, config, and expand-variable values of each node an expand block defines.

    :param config: The expand block.
    :param name: The templated node name.
    :param refs: Variable/value pairs from enclosing expand blocks.
    :param path: Location of the expand block in the config, for error messages.
    :raises: UWConfigError if the expand block is malformed.
    """
    expand = config.get(STR.expand)
    if not (
        expand and isinstance(expand, dict) and all(isinstance(v, list) for v in expand.values())
    ):
        msg = "%s.%s must map variable names to lists of values" % (path, STR.expand)
        raise UWConfigError(msg)
    try:
        values = list(zip(*expand.values(), strict=True))
    except ValueError as e:
        msg = "All expand variables under %s must be the same length" % path
        raise UWConfigError(msg) from e
    template = {name: {k: v for k, v in config.items() if k != STR.expand}}
    for value in values:
        new_refs = {**refs, **dict(zip(expand.keys(), value, strict=True))}
        [(new_name, new_config)] = (
            YAMLConfig(template).realize(context={"ec": new_refs}).data.items()
        )
        yield new_name, new_config, new_refs


def _expand_nodes(config: dict, refs: dict, path: str) -> dict:
    """
    Return a copy of a node container with its expand blocks, at any depth, replaced by nodes.

    :param config: A suitedef, suite, or family config.
    :param refs: Variable/value pairs from enclosing expand blocks.
    :param path: Location of the config, for error messages.
    :raises: UWConfigError if an expand block is malformed or defines a duplicate node.
    """
    singular = {STR.suites: STR.suite, STR.families: STR.family, STR.tasks: STR.task}
    expanded: dict = {}
    for key, subconfig in config.items():
        tag, name = _tag_name(key)
        if tag in singular and isinstance(subconfig, dict):
            for new_name, new_config, new_refs in _expand_block(
                subconfig, name, refs, f"{path}.{key}"
            ):
                new_key = f"{singular[tag]}_{new_name}"
                if new_key in config or new_key in expanded:
                    msg = "Expanding %s.%s defines duplicate node %s" % (path, key, new_key)
                    raise UWConfigError(msg)
                expanded[new_key] = _expand_nodes(new_config, new_refs, f"{path}.{new_key}")
        elif tag in (STR.suite, STR.family) and isinstance(subconfig, dict):
            expanded[key] = _expand_nodes(subconfig, refs, f"{path}.{key}")
        else:
            expanded[key] = subconfig
    return expanded


def _hhmmss(value: str | timedelta) -> str:
    """
    Return an HH:MM:SS string, where hours have at least 2 digits, and minutes and seconds 2.

    :param value: An hours:minutes:seconds string, or a timedelta.
    :raises UWConfigError: If the value is not a positive whole number of seconds.
    """
    if isinstance(value, str):
        hours, minutes, seconds = map(int, value.split(":"))
        value = timedelta(hours=hours, minutes=minutes, seconds=seconds)
    if value <= timedelta(0) or value.microseconds:
        msg = "repeat_datetime step must be a positive whole number of seconds, not %s" % value
        raise UWConfigError(msg)
    seconds = int(value.total_seconds())
    return "%02d:%02d:%02d" % (seconds // 3600, seconds % 3600 // 60, seconds % 60)


def _node(cls: type[Node], name: str) -> Node:
    """
    Returns an ecFlow suite-definition node of the given type, with the given name.

    :param cls: The ecFlow suite-definiton class to instantiate.
    :param name: The name of the node.
    """
    try:
        return cls(name)
    except RuntimeError as e:
        raise UWConfigError(str(e)) from e


def _openssl() -> Path:
    """
    Return the absolute path to the openssl executable.

    :raises UWError: If openssl is not found on PATH.
    """
    path = shutil.which("openssl")
    if path is None:
        msg = "openssl not found on PATH"
        raise UWError(msg)
    return Path(path)


def _server_report(port: int, env: dict[str, str] | None) -> None:
    """
    Print ecFlow server details as JSON to stdout.

    :param port: The TCP port the server is using.
    :param env: Server variables to report, exclusive of ECF_PORT.
    """
    if env:
        vars_ = {**env, STR.ECF_PORT: str(port)}
        # Flush so downstream consumers (e.g. a piped jq) see the report while the server runs,
        # rather than only when the block-buffered stream is flushed at server exit.
        print(json.dumps(vars_, indent=2, sort_keys=True), flush=True)


def _server_start(env: dict[str, str], port: int | None) -> None:
    """
    Thread target: launch ecflow_server, hunting for a free port if none was specified.

    :param env: Environment variables from the server config.
    :param port: TCP port to use (None => random port between ECFLOW_PORT_MIN and ECFLOW_PORT_MAX).
    """

    def complain(error: str, messages: str | None = None) -> None:
        thread.terminal.set()
        thread.error = error
        if messages:
            for line in messages.split("\n"):
                log.error(line)

    def post(proc: Popen) -> None:
        keys = (
            STR.ECF_HOST,
            STR.ECF_JOB,
            STR.ECF_JOBOUT,
            STR.ECF_NAME,
            STR.ECF_PASS,
            STR.ECF_PORT,
            *([STR.ECF_SSL] if STR.ECF_SSL in env else []),  # omit ECF_SSL in insecure mode
            STR.ECF_TRYNO,
        )
        lines = [f"export {k}=%{k}%" for k in keys]
        lines.append("export PATH=%s/bin/:$PATH" % os.environ["CONDA_PREFIX"])
        Path(env[STR.ECF_HOME], "server.h").write_text("\n".join(lines) + "\n")
        thread.port = port
        thread.proc = proc
        thread.initial.set()

    cmd = ["ecflow_server"]
    cwd = Path(env[STR.ECF_HOME])
    external = dict(os.environ)
    if STR.ECF_SSL not in env:
        external.pop(STR.ECF_SSL, None)  # mask any inherited ECF_SSL
    env = {**external, **env}
    static = port is not None
    thread = cast(_ServerThread, current_thread())
    try:
        cwd.mkdir(parents=True, exist_ok=True)
    except Exception as e:  # noqa: BLE001
        complain(f"Failed to create ECF_HOME directory {cwd}", str(e))
        return
    while not thread.terminal.is_set():
        port = port if static else random.randint(ECFLOW_PORT_MIN, ECFLOW_PORT_MAX)  # noqa: S311
        log.debug("Trying to start server on port %s", port)
        env[STR.ECF_PORT] = str(port)
        try:
            success, output = run_shell_cmd(
                cmd=cmd,
                cwd=cwd,
                env=env,
                start_new_session=True,
                callback=post,
                quiet=True,
            )
        except OSError as e:
            complain(f"Failed to launch ecflow_server: {e}", thread.error)
            break
        if success or not output:
            break
        thread.port = None
        if "bind: Address already in use" in output:
            if static:
                complain(f"Requested port {port} is unavailable")
                break
            log.debug("Port %s already in use", port)
            continue  # try next random port
        complain(f"ecflow_server failed on port {port}", output)
        break
    thread.initial.set()


def _server_wait(
    thread: _ServerThread, insecure: bool, env: dict[str, str] | None, prefix: str | None
) -> None:
    """
    Wait for the server to respond to a ping, then optionally report its details.

    :param thread: The running server thread.
    :param insecure: Do not use SSL.
    :param env: Server variables to report as JSON (None => do not report).
    :param prefix: Custom certificate-filename prefix.
    """
    while not thread.terminal.is_set():
        if port := thread.port:
            try:
                _client(port, insecure, prefix).ping()
            except RuntimeError as e:
                log.debug("Error pinging server:")
                for line in str(e).split("\n"):
                    log.debug(f"  {line}")
                if "Failed to connect" not in str(e):
                    raise UWError("Could not start server on port %s" % port) from e
            else:
                log.info("Server started on port %s", port)
                _server_report(port, env)
                break
        sleep(0.2)


def _ssl_check(prefix: str | None) -> None:
    """
    Verify that the appropriate SSL certificate triplet exists in $HOME/.ecflowrc/ssl.

    The files comprising the triplet are <prefix>.{crt,key,pem} when 'prefix' is provided, otherwise
    the default files specified by _SSL_FILES.

    :param prefix: The <host>.<port> prefix identifying the certificate triplet.
    :raises UWSSLCertificateError: If one or more of the required files are missing.
    """
    fns = [f"{prefix}{ext}" for ext in (".crt", ".key", ".pem")] if prefix else _SSL_FILES
    paths = [_SSL_DIR / fn for fn in fns]
    if missing := [path for path in paths if not path.is_file()]:
        if _SSL_DIR.is_dir() or prefix:
            log.error("Missing SSL certificate file(s): %s", ", ".join(map(str, missing)))
        if _SSL_DIR.is_dir() and not prefix:
            log.error("Provide these files or remove %s to automatically generate", _SSL_DIR)
        raise UWSSLCertificateError
    log.debug("Using SSL certificates %s in %s", ", ".join(fns), _SSL_DIR)


def _ssl_generate_cert(path: Path, key_path: Path) -> None:
    """
    Generate a self-signed X.509 certificate at 'path' using the key at 'key_path'.

    :param path: Destination for the certificate file.
    :param key_path: Path to the existing RSA private key.
    :raises UWError: If openssl reports failure.
    """
    hostname = socket.gethostname()
    log.info("Generating SSL certificate: %s", path)
    cmd = "umask 077 && %s req -x509 -key %s -new -out %s -days 3650 -subj /CN=%s" % (
        _openssl(),
        key_path,
        path,
        hostname,
    )
    success, _ = run_shell_cmd(cmd=cmd, quiet=True)
    if not success:
        msg = f"Failed to generate SSL certificate at {path}"
        raise UWError(msg)


def _ssl_generate_dhparam(path: Path) -> None:
    """
    Generate 2048-bit Diffie-Hellman parameters at 'path'.

    :param path: Destination for the DH parameters file.
    :raises UWError: If openssl reports failure.
    """
    log.info("Generating DH parameters: %s", path)
    cmd = "umask 077 && %s dhparam -out %s 2048" % (_openssl(), path)
    success, _ = run_shell_cmd(cmd=cmd, quiet=True)
    if not success:
        msg = f"Failed to generate DH parameters at {path}"
        raise UWError(msg)


def _ssl_generate_key(path: Path) -> None:
    """
    Generate a 2048-bit RSA private key (no password) at 'path'.

    :param path: Destination for the private key file.
    :raises UWError: If openssl reports failure.
    """
    log.info("Generating SSL private key: %s", path)
    cmd = "umask 077 && %s genrsa -out %s 2048" % (_openssl(), path)
    success, _ = run_shell_cmd(cmd=cmd, quiet=True)
    if not success:
        msg = f"Failed to generate SSL private key at {path}"
        raise UWError(msg)


def _ssl_provision() -> None:
    """
    Provision SSL certificates in $HOME/.ecflowrc/ssl.

    :raises UWError: If or if certificate generation fails.
    """
    _SSL_DIR.mkdir(parents=True, exist_ok=True)
    _ssl_generate_key(_SSL_DIR / _SSL_KEY)
    _ssl_generate_cert(_SSL_DIR / _SSL_CERT, _SSL_DIR / _SSL_KEY)
    _ssl_generate_dhparam(_SSL_DIR / _SSL_DHPARAM)
    log.info("SSL certificate files written to %s", _SSL_DIR)


def _tag_name(key: str) -> tuple[str, str]:
    """
    Return the tag and metadata extracted from a metadata-bearing key.

    :param key: A string of the form "<tag>_<metadata>" (or simply STR.<tag>).
    :return: Tag and name of key.
    """
    # For example, key "task_foo_bar" will be split into tag "task" and name "foo_bar".
    parts = key.split("_", maxsplit=1)
    tag = parts[0]
    name = parts[1] if len(parts) > 1 else ""
    return tag, name


def _validate(config: dict) -> None:
    """
    Validate an expanded ecFlow config against the internal ecFlow schema.

    :param config: An ecFlow config whose expand blocks have been expanded.
    :raises: UWConfigError if validation fails.
    """
    validate_internal(schema_name=STR.ecflow, desc="ecFlow config", config_data=config)


def _yyyymmdd(value: str | date | datetime, where: str) -> int:
    """
    Convert an ISO8601 date or datetime value to a YYYYMMDD integer.

    :param value: The value to convert.
    :param where: A description of the value's location, for error reporting.
    :return: The YYYYMMDD integer.
    :raises UWConfigError: If the value has a time other than 00:00:00.
    """
    dt = to_datetime(value)
    if dt.time() != time.min:
        msg = "%s: time must be 00:00:00, not %s" % (where, dt.isoformat())
        raise UWConfigError(msg)
    return int(dt.strftime("%Y%m%d"))
