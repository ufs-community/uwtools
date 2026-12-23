"""
Support for creating Rocoto XML workflow documents.
"""

from __future__ import annotations

import re
import sqlite3
import warnings
from datetime import UTC
from enum import Enum, auto
from functools import reduce
from math import log10
from operator import getitem
from time import sleep
from typing import TYPE_CHECKING, Any

from jinja2 import Environment, StrictUndefined, meta
from lxml import etree
from lxml.builder import E  # type: ignore[import-not-found]
from lxml.etree import Element, SubElement, _Element

from uwtools.config.formats.yaml import YAMLConfig
from uwtools.config.jinja2 import unrendered
from uwtools.config.validator import validate_external as validate_yaml
from uwtools.exceptions import UWConfigError, UWConfigKeyError, UWConfigRealizeError, UWError
from uwtools.logging import INDENT, log
from uwtools.strings import ROCOTO
from uwtools.utils.file import readable, resource_path, writable
from uwtools.utils.processing import run_shell_cmd

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path

    from uwtools.config.support import YAMLKey


DEFAULT_ITERATION_RATE = 10  # seconds


def iterate(cycle: datetime, database: Path, rate: int, task: str | None, workflow: Path) -> bool:
    return _RocotoIterator(cycle, database, rate, task, workflow).iterate()


def realize(
    config: YAMLConfig | Path | None,
    output_file: Path | None = None,
    key_path: list[YAMLKey] | None = None,
) -> str:
    """
    Realize the Rocoto workflow defined in the given YAML as XML, validating both the YAML input and
    XML output.

    :param config: Path to YAML input file (None => read stdin), or YAMLConfig object.
    :param output_file: Path to write rendered XML file (None => write to stdout).
    :param key_path: Path of keys to the mapping containing the Rocoto config block.
    :return: An XML string.
    """
    rxml = _RocotoXML(config, key_path)
    xml_string = str(rxml).strip()
    if unrendered(xml_string):
        log.error(xml_string)
        log.error("Value(s) needed to render this XML are:")
        for var in meta.find_undeclared_variables(
            Environment(undefined=StrictUndefined).parse(xml_string)
        ):
            log.error("%s%s", INDENT, var)
        msg = "Rocoto XML could not be totally realized"
        raise UWConfigRealizeError(msg)
    if not validate_xml_string(xml_string):
        msg = "Internal error: Invalid Rocoto XML"
        raise UWError(msg)
    with writable(output_file) as f:
        print(xml_string, file=f)
    return xml_string


def validate(
    config: dict | YAMLConfig | Path | None = None,
    key_path: list[YAMLKey] | None = None,
) -> dict:
    """
    Realize and validate a Rocoto YAML config.

    :param config: A dict, a YAMLConfig, a path to a YAML file, or None (None => read stdin).
    :param key_path: Path of keys to the mapping containing the Rocoto config block.
    :return: The realized and validated Rocoto config.
    :raises: UWConfigError if config fails validation.
    :raises: UWConfigKeyError if key_path cannot be followed.
    """
    cfgobj = YAMLConfig(config)
    cfgobj.realize()
    try:
        data = reduce(getitem, key_path or [], cfgobj.data)
    except (IndexError, KeyError, TypeError) as e:
        msg = "Bad key path: %s" % ".".join(map(str, key_path or []))
        raise UWConfigKeyError(msg) from e
    if not isinstance(data, dict):
        msg = "Value at %s must be a dictionary" % ".".join(map(str, key_path or []))
        raise UWConfigError(msg)
    data = _deprecated_workflow_key(data)
    keys, vals = cfgobj.incomplete({ROCOTO.rocoto: data.get(ROCOTO.rocoto)})
    if keys or vals:
        paths = [".".join(map(str, path)) for path in [*keys, *vals]]
        msg = "Rocoto config could not be totally realized at: %s" % ", ".join(paths)
        raise UWConfigRealizeError(msg)
    validate_yaml(
        schema_file=resource_path("jsonschema/rocoto.jsonschema"),
        desc="Rocoto config",
        config_data=data,
    )
    return data


def validate_xml_file(xml_file: Path | None) -> bool:
    """
    Validate purported Rocoto XML file against its schema.

    :param xml_file: Path to XML file (None => read stdin).
    :return: Did the XML conform to the schema?
    """
    with readable(xml_file) as f:
        return validate_xml_string(xml_string=f.read())


def validate_xml_string(xml_string: str) -> bool:
    """
    Validate purported Rocoto XML against its schema.

    :param xml_string: XML to validate.
    :return: Did the XML conform to the schema?
    """
    tree = etree.fromstring(xml_string.encode("utf-8"))
    path = resource_path("rocoto/schema_with_metatasks.rng")
    schema = etree.RelaxNG(etree.fromstring(path.read_text()))
    valid: bool = schema.validate(tree)
    if valid:
        log.debug("Schema validation succeeded for Rocoto XML")
    else:
        nerr = len(schema.error_log)
        log.error("%s Rocoto XML validation error%s found", nerr, "" if nerr == 1 else "s")
        for err in list(schema.error_log):
            log.error(err)
        log.error("Invalid Rocoto XML:")
        lines = xml_string.strip().split("\n")
        fmtstr = "%{n}d %s".format(n=int(log10(len(lines))) + 1)
        for n, line in enumerate(lines):
            log.error(fmtstr, n + 1, line)
    return valid


def _deprecated_workflow_key(config: dict) -> dict:
    """
    Replace a deprecated top-level "workflow" key with "rocoto", emitting a deprecation warning.

    :param config: The Rocoto config.
    :return: The updated config.
    """

    # NB: Remove this function, and its call, when support for the deprecated 'workflow' key is
    # removed.

    if ROCOTO.workflow in config:
        msg = (
            "Key '%s' is deprecated: Use '%s' instead. Support will be removed in a future release."
        )
        warnings.warn(msg % (ROCOTO.workflow, ROCOTO.rocoto), DeprecationWarning, stacklevel=2)
        if ROCOTO.rocoto not in config:
            config[ROCOTO.rocoto] = config.pop(ROCOTO.workflow)
    return config


class _RocotoIterator:
    class State(Enum):
        ACTIVE = auto()
        INACTIVE = auto()
        TRANSIENT = auto()

    def __init__(
        self, cycle: datetime, database: Path, rate: int, task: str | None, workflow: Path
    ):
        self._cycle = cycle
        self._database = database
        self._rate = rate
        self._task = task
        self._workflow = workflow
        self._con: sqlite3.Connection | None = None
        self._cur: sqlite3.Cursor | None = None

    def __del__(self):
        if self._con:
            self._con.close()

    def iterate(self) -> bool:
        while True:
            if not self._run():
                return False
            if self._state_type is self.State.INACTIVE:
                break
            self._report()
            log.debug("Sleeping %s seconds", self._rate)
            sleep(self._rate)
        self._report()
        return True

    @property
    def _all(self) -> bool:
        return self._task is None

    @property
    def _connection(self) -> sqlite3.Connection | None:
        if not self._con:
            if not self._database.is_file():
                return None
            self._con = sqlite3.connect(self._database)
        return self._con

    @property
    def _cursor(self) -> sqlite3.Cursor | None:
        if not self._cur:
            if not (connection := self._connection):
                return None
            self._cur = connection.cursor()
        return self._cur

    @property
    def _query_data(self) -> dict:
        data: dict = {ROCOTO.cycle: int(self._cycle.replace(tzinfo=UTC).timestamp())}
        if self._task:
            data[ROCOTO.taskname] = self._task
        return data

    @property
    def _query_stmt(self) -> str:
        terms = ["cycle=:cycle"]
        if self._task:
            terms.append("taskname=:taskname")
        constraints = " and ".join(terms)
        return f"select state from jobs where {constraints} order by id desc"  # noqa: S608

    def _report(self) -> None:
        cmd = "rocotostat -d %s -w %s" % (self._database, self._workflow)
        if self._database.is_file():
            _, output = run_shell_cmd(cmd, quiet=True)
            for line in output.strip().split("\n"):
                log.info(line)

    def _run(self) -> bool:
        log.info("Iterating workflow")
        task_arg = "-a" if self._all else "-t %s" % self._task
        cmd = "rocotorun -d %s -w %s %s" % (self._database, self._workflow, task_arg)
        success, _ = run_shell_cmd(cmd, quiet=True)
        return success

    @property
    def _state_msg(self) -> str:
        x = "s" if self._all else f" '{self._task}'"
        return f"Task{x} for cycle {self._cycle}: %s"

    @property
    def _state_type(self) -> _RocotoIterator.State | None:
        state_type = None
        if cursor := self._cursor:
            result = cursor.execute(self._query_stmt, self._query_data)
            if self._all:
                state_type = self._state_type_from_states([row[0] for row in result.fetchall()])
            elif row := result.fetchone():
                state_type = self._state_type_from_states([row[0]])
            if state_type:
                desc = ROCOTO.inactive if state_type is self.State.INACTIVE else ROCOTO.active
                log.info(self._state_msg % desc)
                assert state_type in self.State
        return state_type

    def _state_type_from_state(self, state: str) -> _RocotoIterator.State:
        for state_type in self.State:
            if state in self._states[state_type]:
                return state_type
        msg = f"Unexpected state: {state}"
        raise AssertionError(msg)

    def _state_type_from_states(self, states: list[str]) -> _RocotoIterator.State | None:
        if not states:
            return None
        state_types = set(map(self._state_type_from_state, states))
        for state_type in [self.State.ACTIVE, self.State.TRANSIENT]:
            if state_type in state_types:
                return state_type
        return self.State.INACTIVE

    @property
    def _states(self) -> dict:
        return {
            self.State.ACTIVE: [
                ROCOTO.QUEUED,
                ROCOTO.RUNNING,
            ],
            self.State.INACTIVE: [
                ROCOTO.COMPLETE,
                ROCOTO.DEAD,
                ROCOTO.ERROR,
                ROCOTO.FAILED,
                ROCOTO.STUCK,
                ROCOTO.SUCCEEDED,
            ],
            self.State.TRANSIENT: [
                ROCOTO.CREATED,
                ROCOTO.DYING,
                ROCOTO.STALLED,
                ROCOTO.SUBMITTING,
            ],
        }


class _RocotoXML:
    """
    Generate a Rocoto XML document from a YAML config.
    """

    def __init__(
        self, config: dict | YAMLConfig | Path | None = None, key_path: list[YAMLKey] | None = None
    ) -> None:
        self._config = validate(config, key_path)
        self._add_workflow(self._config)

    def __str__(self) -> str:
        # Render the tree to a string, fix mangled entities (e.g. "&amp;FOO;" -> "&FOO;"), insert
        # !DOCTYPE block, then write final XML.
        xml = etree.tostring(
            self._root, pretty_print=True, encoding="utf-8", xml_declaration=True
        ).decode()
        xml = re.sub(r"&amp;([^&]+;)", r"&\1", xml)
        return self._insert_doctype(xml)

    def dump(self, path: Path | None = None) -> None:
        """
        Emit Rocoto XML document to file or stdout.

        :param path: Path to write XML document to (None => write to stdout).
        """
        with writable(path) as f:
            f.write(str(self).strip())

    def _add_compound_time_string(self, e: _Element, config: Any, tag: str) -> _Element:
        """
        Add to the given element a child element possibly containing a <cyclestr>.

        :param e: The element to add the child element to.
        :param config: Configuration data for the child element.
        :param tag: Name of child element to add.
        :return: The child element.
        """
        config = config if isinstance(config, list) else [config]
        cyclestr = lambda x: E.cyclestr(
            x[ROCOTO.cyclestr][ROCOTO.value], **x[ROCOTO.cyclestr].get(ROCOTO.attrs, {})
        )
        items = [cyclestr(x) if isinstance(x, dict) else str(x) for x in [tag, *config]]
        child: _Element = E(*items)
        e.append(child)
        return child

    def _add_metatask(self, e: _Element, config: dict, name_attr: str) -> None:
        """
        Add a <metatask> element to the <workflow>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        :param name_attr: XML name attribute for element.
        """
        e = SubElement(e, ROCOTO.metatask, name=name_attr)
        self._set_attrs(e, config)
        for key, val in config.items():
            tag, name = self._tag_name(key)
            if tag == ROCOTO.metatask:
                self._add_metatask(e, val, name)
            elif tag == ROCOTO.task:
                self._add_task(e, val, name)
            elif tag == ROCOTO.var:
                for varname, value in val.items():
                    SubElement(e, ROCOTO.var, name=varname).text = value

    def _add_task(self, e: _Element, config: dict, name_attr: str) -> None:
        """
        Add a <task> element to the <workflow>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        :param name_attr: XML name attribute for element.
        """
        e = SubElement(e, ROCOTO.task, name=name_attr)
        self._set_attrs(e, config)
        config = self._set_and_render_jobname(config, name_attr)
        for tag in (
            ROCOTO.account,
            ROCOTO.cores,
            ROCOTO.exclusive,
            ROCOTO.memory,
            ROCOTO.nodes,
            ROCOTO.partition,
            ROCOTO.queue,
            ROCOTO.shared,
            ROCOTO.walltime,
        ):
            if tag in config:
                SubElement(e, tag).text = str(config[tag])
        for tag in (
            ROCOTO.command,
            ROCOTO.deadline,
            ROCOTO.jobname,
            ROCOTO.join,
            ROCOTO.native,
            ROCOTO.stderr,
            ROCOTO.stdout,
        ):
            if tag in config:
                self._add_compound_time_string(e, config[tag], tag)
        for name, value in config.get(ROCOTO.envars, {}).items():
            self._add_task_envar(e, name, value)
        if ROCOTO.dependency in config:
            self._add_task_dependency(e, config[ROCOTO.dependency])
        if ROCOTO.hangdependency in config:
            self._add_task_hangdependency(e, config[ROCOTO.hangdependency])
        if ROCOTO.rewind in config:
            self._add_task_rewind(e, config[ROCOTO.rewind])

    def _add_task_dependency(self, e: _Element, config: dict) -> None:
        """
        Add a <dependency> element to the <task>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        e = SubElement(e, ROCOTO.dependency)
        for tag, subconfig in config.items():
            self._add_task_dependency_child(e, subconfig, tag)

    def _add_task_dependency_child(self, e: _Element, config: Any, tag: str) -> None:
        """
        Add an operator/operand element to parent element.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        :param tag: Name of new element to add.
        """
        tag, name = self._tag_name(tag)
        if tag in (ROCOTO.and_, ROCOTO.nand, ROCOTO.nor, ROCOTO.not_, ROCOTO.or_, ROCOTO.xor):
            e = SubElement(e, tag)
            for subtag, subconfig in config.items():
                self._add_task_dependency_child(e, subconfig, subtag)
        elif tag == ROCOTO.some:
            self._add_task_dependency_some(e, config)
        elif tag in (ROCOTO.streq, ROCOTO.strneq):
            self._add_task_dependency_strequality(e, config, tag)
        elif tag == ROCOTO.bool_:
            self._add_task_dependency_bool(e, config)
        elif tag == ROCOTO.cycleexistdep:
            self._add_task_dependency_cycleexistdep(e, config)
        elif tag == ROCOTO.rb:
            self._add_task_dependency_rb(e, config, name)
        elif tag == ROCOTO.sh:
            self._add_task_dependency_sh(e, config, name)
        elif tag == ROCOTO.datadep:
            self._add_task_dependency_datadep(e, config)
        elif tag == ROCOTO.taskdep:
            self._add_task_dependency_taskdep(e, config)
        elif tag == ROCOTO.metataskdep:
            self._add_task_dependency_metataskdep(e, config)
        elif tag == ROCOTO.taskvalid:
            self._add_task_dependency_taskvalid(e, config)
        elif tag == ROCOTO.timedep:
            self._add_task_dependency_timedep(e, config)
        else:
            msg = "Unhandled dependency type %s" % tag
            raise UWConfigError(msg)

    def _add_task_dependency_bool(self, e: _Element, config: bool) -> None:
        """
        Add a <true> or <false> element to the <dependency>.

        :param e: The parent element to add the new element to.
        :param config: The boolean value of the element.
        """
        SubElement(e, ROCOTO.true if config else ROCOTO.false)

    def _add_task_dependency_cycleexistdep(self, e: _Element, config: dict) -> None:
        """
        Add a <cycleexistdep> element to the <dependency>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        self._set_attrs(SubElement(e, ROCOTO.cycleexistdep), config)

    def _add_task_dependency_datadep(self, e: _Element, config: dict) -> None:
        """
        Add a <datadep> element to the <dependency>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        e = self._add_compound_time_string(e, config[ROCOTO.value], ROCOTO.datadep)
        self._set_attrs(e, config)

    def _add_task_dependency_metataskdep(self, e: _Element, config: dict) -> None:
        """
        Add a <metataskdep> element to the <dependency>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        self._set_attrs(SubElement(e, ROCOTO.metataskdep), config)

    def _add_task_dependency_rb(self, e: _Element, config: dict, name_attr: str) -> None:
        """
        Add an <rb> element to the parent element.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for the tag.
        :param name_attr: XML name attribute for element.
        """
        e = self._add_compound_time_string(e, config[ROCOTO.command], ROCOTO.rb)
        config[ROCOTO.attrs] = config.get(ROCOTO.attrs, {})
        config[ROCOTO.attrs][ROCOTO.name] = name_attr
        self._set_attrs(e, config)

    def _add_task_dependency_sh(self, e: _Element, config: dict, name_attr: str) -> None:
        """
        Add an <sh> element to the parent element.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for the tag.
        :param name_attr: XML name attribute for element.
        """
        e = self._add_compound_time_string(e, config[ROCOTO.command], ROCOTO.sh)
        config[ROCOTO.attrs] = config.get(ROCOTO.attrs, {})
        config[ROCOTO.attrs][ROCOTO.name] = name_attr
        self._set_attrs(e, config)

    def _add_task_dependency_some(self, e: _Element, config: dict) -> None:
        """
        Add a <some> element to the parent element.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        e = SubElement(e, ROCOTO.some)
        self._set_attrs(e, config)
        for subtag, subconfig in config.items():
            if subtag != ROCOTO.attrs:
                self._add_task_dependency_child(e, subconfig, subtag)

    def _add_task_dependency_strequality(self, e: _Element, config: dict, tag: str) -> None:
        """
        :param e: The parent element to add the new element to.
        :param config: Configuration data for the tag.
        :param tag: Name of new element to add.
        """
        e = SubElement(e, tag)
        for k, v in config.items():
            self._add_compound_time_string(e, v, k)

    def _add_task_dependency_taskdep(self, e: _Element, config: dict) -> None:
        """
        Add a <taskdep> element to the <dependency>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        self._set_attrs(SubElement(e, ROCOTO.taskdep), config)

    def _add_task_dependency_taskvalid(self, e: _Element, config: dict) -> None:
        """
        Add a <taskvalid> element to the <dependency>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        self._set_attrs(SubElement(e, ROCOTO.taskvalid), config)

    def _add_task_dependency_timedep(self, e: _Element, config: dict) -> None:
        """
        Add a <timedep> element to the <dependency>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        self._add_compound_time_string(e, config, ROCOTO.timedep)

    def _add_task_envar(self, e: _Element, name: str, value: Any) -> None:
        """
        Add a <envar> element to the <task>.

        :param e: The parent element to add the new element to.
        :param name: The environment variable's name.
        :param value: The environment variable's value (None => no <value> element).
        """
        e = SubElement(e, ROCOTO.envar)
        SubElement(e, ROCOTO.name).text = name
        if value is not None:
            self._add_compound_time_string(e, value, ROCOTO.value)

    def _add_task_hangdependency(self, e: _Element, config: dict) -> None:
        """
        Add a <hangdependency> element to the <task>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        e = SubElement(e, ROCOTO.hangdependency)
        for tag, subconfig in config.items():
            self._add_task_dependency_child(e, subconfig, tag)

    def _add_task_rewind(self, e: _Element, config: dict) -> None:
        """
        Add a <rewind> element to the <task>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        e = SubElement(e, ROCOTO.rewind)
        for key, subconfig in config.items():
            tag, name = self._tag_name(key)
            {ROCOTO.rb: self._add_task_dependency_rb, ROCOTO.sh: self._add_task_dependency_sh}[tag](
                e, subconfig, name
            )

    def _add_workflow(self, config: dict) -> None:
        """
        Create the root <workflow> element.

        :param config: Configuration data for this element.
        """
        config, e = config[ROCOTO.rocoto], Element(ROCOTO.workflow)
        self._set_attrs(e, config)
        self._add_workflow_cycledef(e, config[ROCOTO.cycledef])
        self._add_workflow_log(e, config)
        self._add_workflow_tasks(e, config[ROCOTO.tasks])
        self._root: _Element = e

    def _add_workflow_cycledef(self, e: _Element, config: list[dict]) -> None:
        """
        Add <cycledef> element(s) to the <workflow>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for this element.
        """
        for item in config:
            cycledef = SubElement(e, ROCOTO.cycledef)
            cycledef.text = item[ROCOTO.spec]
            self._set_attrs(cycledef, item)

    def _add_workflow_log(self, e: _Element, config: dict) -> None:
        """
        Add <log> element(s) to the <workflow>.

        :param e: The parent element to add the new element to.
        :param logfile: The path to the log file.
        """
        tag = ROCOTO.log
        e = self._add_compound_time_string(e, config[tag][ROCOTO.value], tag)
        self._set_attrs(e, config[tag])

    def _add_workflow_tasks(self, e: _Element, config: dict) -> None:
        """
        Add <task> and/or <metatask> element(s) to the <workflow>.

        :param e: The parent element to add the new element to.
        :param config: Configuration data for these elements.
        """
        for key, subconfig in config.items():
            tag, name = self._tag_name(key)
            {ROCOTO.metatask: self._add_metatask, ROCOTO.task: self._add_task}[tag](
                e, subconfig, name
            )

    @property
    def _doctype(self) -> str | None:
        """
        The <!DOCTYPE> block with <!ENTITY> definitions.

        :return: The <!DOCTYPE> block if entities are defined, otherwise None.
        """
        if entities := self._config[ROCOTO.rocoto].get(ROCOTO.entities):
            tags = (f'  <!ENTITY {key} "{val}">' for key, val in entities.items())
            return "<!DOCTYPE workflow [\n%s\n]>" % "\n".join(tags)
        return None

    def _insert_doctype(self, xml: str) -> str:
        """
        Return the given XML document with an Inserted <!DOCTYPE> block.

        :param xml: The XML document rendered as a string.
        """
        lines = xml.split("\n")
        if doctype := self._doctype:
            lines.insert(1, doctype)
        return "\n".join(lines)

    def _set_and_render_jobname(self, config: dict, taskname: str) -> dict:
        """
        In the given config, ensure 'jobname' is set, then render {{ jobname }}.

        :param config: Configuration data for this element.
        :param taskname: The name of the task being defined.
        :return: The updated dict with all jobname entries rendered.
        """
        if ROCOTO.jobname not in config:
            config[ROCOTO.jobname] = taskname
        cfg = YAMLConfig(config=config)
        cfg.realize()
        return cfg.data

    def _set_attrs(self, e: _Element, config: dict) -> None:
        """
        Set attributes on an element.

        :param e: The element to set the attributes on.
        :param config: A config containing the attribute definitions.
        """
        for attr, val in config.get(ROCOTO.attrs, {}).items():
            e.set(attr, str(val))

    def _tag_name(self, key: str) -> tuple[str, str]:
        """
        Return the tag and metadata extracted from a metadata-bearing key.

        :param key: A string of the form "<tag>_<metadata>" (or simply ROCOTO.<tag>).
        :return: Tag and name of key.
        """
        # For example, key "task_foo_bar" will be split into tag "task" and name "foo_bar".
        parts = key.split("_")
        tag = parts[0]
        name = "_".join(parts[1:]) if parts[1:] else ""
        return tag, name
