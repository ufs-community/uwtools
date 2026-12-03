"""
Support for rendering Jinja2 templates.
"""

from __future__ import annotations

import os
import re
from datetime import UTC, datetime, timedelta
from functools import cached_property
from pathlib import Path
from typing import Any, NoReturn, cast

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined, Undefined, meta
from jinja2.exceptions import UndefinedError

from uwtools.config.support import (
    UWYAMLConvert,
    UWYAMLExtend,
    UWYAMLGlob,
    UWYAMLRemove,
    UWYAMLReplace,
    format_to_config,
    uw_yaml_loader,
)
from uwtools.logging import INDENT, MSGWIDTH, log
from uwtools.utils.file import get_config_format, readable, writable
from uwtools.utils.time import to_iso8601

_ConfigVal = (
    bool
    | datetime
    | dict
    | float
    | int
    | list
    | str
    | timedelta
    | UWYAMLConvert
    | UWYAMLExtend
    | UWYAMLGlob
    | UWYAMLRemove
    | UWYAMLReplace
)


class J2Template:
    """
    Read Jinja2 templates from files or strings, and render them using the user-provided values.
    """

    def __init__(
        self,
        values: dict,
        template_source: str | Path | None = None,
        searchpath: list[str] | None = None,
    ) -> None:
        """
        :param values: Values needed to render the provided template.
        :param template_source: Jinja2 string or template file path (None => read stdin).
        :param searchpath: Colon-separated paths to search for extra templates.
        :raises: RuntimeError: If neither a template file or path is provided.
        """
        self._values = values
        self._template_source = template_source
        self._j2env = Environment(
            loader=FileSystemLoader(
                searchpath=searchpath
                or (self._template_source.parent if isinstance(self._template_source, Path) else [])
            ),
            undefined=StrictUndefined,
        )
        _register_filters(self._j2env)
        self._template = self._j2env.from_string(self._template_str)

    def __repr__(self):
        return self._template_str

    @cached_property
    def _template_str(self):
        """
        A string containing the template.
        """
        if isinstance(self._template_source, str):
            return self._template_source
        with readable(self._template_source) as f:
            return f.read()

    # Public methods

    def dump(self, output_path: Path | None) -> None:
        """
        Write rendered template to the path provided.

        :param output_path: Path to file to write.
        """
        msg = f"Writing rendered template to output file: {output_path}"
        log.debug(msg)
        with writable(output_path) as f:
            print(self.render(), file=f)

    def render(self) -> str:
        """
        Render the Jinja2 template so that it's available in memory.

        :return: A string containing a rendered Jinja2 template.
        """
        return self._template.render(self._values)

    @property
    def undeclared_variables(self) -> set[str]:
        """
        The names of variables needed to render the template.
        """
        j2_parsed = self._j2env.parse(self._template_str)
        return meta.find_undeclared_variables(j2_parsed)


# Public functions


def realize(
    val: _ConfigVal, context: dict, local: dict | None = None, keys: list[str] | None = None
) -> _ConfigVal:
    """
    Render Jinja2 syntax, wherever possible.

    Build a replacement value with Jinja2 syntax rendered. Depend on recursion for dict and list
    values; render strings; convert values tagged with explicit types; and return objects of other
    types unmodified. Rendering may fail for valid reasons -- notably a replacement value not being
    available in the given context object. In such cases, return the original value: Any unrendered
    Jinja2 syntax it contains may be rendered by later processing with better context.

    When rendering dict values, replacement values will be taken from, in priority order
      1. The full context dict
      2. Local sibling values in the dict

    :param val: A value possibly containing Jinja2 syntax.
    :param context: Values to use when rendering Jinja2 syntax.
    :param local: Local sibling values to use if a match is not found in context.
    :param keys: The dict keys leading to this value.
    :return: The input value, with Jinja2 syntax rendered.
    """
    report = lambda x: realize_debug("Rendering", x)
    rendered: _ConfigVal
    if isinstance(val, dict):
        keys = keys or []
        rendered = {}
        for k, v in val.items():
            if isinstance(v, UWYAMLRemove):
                realize_debug("Removing value at", ".".join([*keys, k]))
            else:
                kd, vd = [realize(x, context, val, [*keys, k]) for x in (k, v)]
                rendered[kd] = vd
    elif isinstance(val, list):
        rendered = [realize(v, context) for v in val]
    elif isinstance(val, str):
        report(val)
        rendered = _realize_render(val, context, local)
    elif isinstance(val, UWYAMLConvert):
        report(val.value)
        val.value = _realize_render(val.value, context, local)
        rendered = _realize_convert(val)
    elif isinstance(val, UWYAMLGlob):
        report(val.value)
        val.value = _realize_render(val.value, context, local)
        rendered = val
    elif isinstance(val, UWYAMLReplace):
        realize_debug("Replacing", val)
        rendered = realize(cast("_ConfigVal", val.replacement), context, local, keys)
    else:
        realize_debug("Accepting", val)
        rendered = val
    return rendered


def realize_debug(action: str, val: _ConfigVal | None = None) -> None:
    """
    Log a debug-level message related to realizing.

    :param action: The realizing activity being performed.
    :param val: The value being realized.
    """
    tag = "[realize]"
    args = ("%s %s", tag, action) if val is None else ("%s %s: %s", tag, action, val)
    log.debug(*args)


def render(
    values_src: dict | Path | None = None,
    values_format: str | None = None,
    input_file: Path | None = None,
    output_file: Path | None = None,
    cycle: datetime | None = None,
    leadtime: timedelta | None = None,
    overrides: dict[str, str] | None = None,
    env: bool = False,
    searchpath: list[str] | None = None,
    values_needed: bool = False,
    dry_run: bool = False,
) -> str | None:
    """
    Check and render a Jinja2 template.

    :param values_src: Source of values to render the template.
    :param values_format: Format of values when sourced from file.
    :param input_file: Path to read raw Jinja2 template from (None => read stdin).
    :param output_file: Path to write rendered Jinja2 template to (None => write to stdout).
    :param cycle: A datetime object to make available for use in templates.
    :param leadtime: A timedelta object to make available for use in templates.
    :param overrides: Supplemental override values.
    :param env: Supplement values with environment variables?
    :param searchpath: Paths to search for extra templates.
    :param values_needed: Just report variables needed to render the template?
    :param dry_run: Run in dry-run mode?
    :return: The unrendered template if values_needed is True, the rendered template, or None.
    """
    _report(locals())
    values = _supplement_values(
        values_src=values_src, values_format=values_format, overrides=overrides, env=env
    )
    values.update({"cycle": cycle} if cycle else {})
    values.update({"leadtime": leadtime} if leadtime is not None else {})
    template = J2Template(values=values, template_source=input_file, searchpath=searchpath)
    undeclared_variables = template.undeclared_variables

    # If a report of variables required to render the template was requested, make that report and
    # then return the unrendered template.

    if values_needed:
        _values_needed(undeclared_variables)
        return str(template)

    # Render the template. If there are missing values, report them and return an error to the
    # caller.

    missing = [var for var in undeclared_variables if var not in values]
    if missing:
        _log_missing_values(missing)
        return None
    try:
        rendered = template.render()
    except UndefinedError as e:
        log.error("Template render failed with error: %s", str(e))
        return None

    # Log (dry-run mode) or write the rendered template.

    return _dry_run_template(rendered) if dry_run else _write_template(output_file, rendered)


def unrendered(s: str) -> bool:
    """
    Does the supplied string contain unrendered Jinja2 variables/expressions?

    :param s: The string to check for unrendered content.
    :return: True if unrendered content was found, False otherwise.
    """
    try:
        Environment(undefined=StrictUndefined).from_string(s).render({})
    except UndefinedError:
        return True
    return False


# Private functions


def _dry_run_template(rendered_template: str) -> str:
    """
    Log the rendered template and then return as successful.

    :param rendered_template: A string containing a rendered Jinja2 template.
    :return: The passed-in rendered-template string.
    """
    for line in rendered_template.split("\n"):
        log.info(line)
    return rendered_template


def _log_missing_values(missing: list[str]) -> None:
    """
    Log values missing from template and raise an exception.

    :param missing: Variables with no corresponding values.
    """
    log.error("Value(s) required to render template not provided:")
    for key in missing:
        log.error("%s%s", INDENT, key)


def _realize_convert(val: UWYAMLConvert) -> _ConfigVal:
    """
    Convert a string tagged with an explicit type.

    If conversion cannot be performed (e.g. the value was tagged as an int but int() is not a value
    that can be represented as an int, the original value will be returned unchanged.

    :param val: A scalar value tagged with an explicit type.
    :return: The value translated to the specified type.
    """
    converted: _ConfigVal = val  # fall-back value
    realize_debug("Converting", val.value)
    try:
        converted = val.converted
    except Exception as e:  # noqa: BLE001
        realize_debug("Conversion failed", str(e))
    else:
        realize_debug("Converted", converted)
    return converted


def _realize_render(val: str, context: dict, local: dict | None = None) -> str:
    """
    Render a Jinja2 variable/expression as part of realizing.

    If the value cannot be rendered, perhaps due to missing values or syntax errors, a debug message
    will be logged and the original value will be returned unchanged.

    :param val: The value potentially containing Jinja2 syntax to render.
    :param context: Values to use when rendering Jinja2 syntax.
    :param local: Local sibling values to use if a match is not found in context.
    :return: The rendered value (potentially unchanged).
    """
    if not any(marker in val for marker in ("{{", "{%", "{#")):
        realize_debug("Rendered", val)
        return val
    env = _register_filters(Environment(undefined=StrictUndefined))
    template = env.from_string(val)
    context = _update_context(context, local)
    try:
        rendered = template.render(context)
    except Exception as e:  # noqa: BLE001
        rendered = val
        realize_debug("Rendering failed", val)
        for line in str(e).split("\n"):
            realize_debug(f"  Exception text: {line}")
    else:
        realize_debug("Rendered", rendered)
    rendered = _realize_render_datetime(rendered)
    try:
        loaded = yaml.load(rendered, Loader=uw_yaml_loader())
    except Exception as e:  # noqa: BLE001
        loaded = None
        realize_debug("Loading rendered value as YAML", rendered)
        for line in str(e).split("\n"):
            realize_debug(line)
    if isinstance(loaded, UWYAMLConvert):
        rendered = val
        realize_debug("Held", rendered)
    return rendered


def _realize_render_datetime(s: str) -> str:
    """
    Returns the given string with datetime repr strings, e.g. datetime.datetime(2026, 5, 27, 12),
    converted to ISO8601 timestamps so that they can be YAML-loaded again without error.

    :param s: A string potentially containing a datetime repr string.
    """
    orig = s
    pattern = re.compile(r"(datetime\.datetime\(([^)]+)\))")
    for old, argstr in re.findall(pattern, s):
        dtargs: Any = map(int, argstr.split(","))
        dt = datetime(*dtargs, tzinfo=UTC)  # type: ignore[misc]
        new = to_iso8601(dt)
        s = s.replace(old, new)
        log.debug("Replaced '%s' with '%s' in '%s'", old, new, orig)
    return s


def _register_filters(env: Environment) -> Environment:
    """
    Add filters to a Jinja2 Environment.

    :param env: The Environment to add the filters to.
    :return: The input Environment, with filters added.
    """

    def path_join(path_components: list[str]) -> str:
        if any(isinstance(x, Undefined) for x in path_components):
            raise UndefinedError
        return str(Path().joinpath(*path_components))

    filters = dict(env=lambda var: os.environ[var], path_join=path_join)
    env.filters.update(filters)
    return env


def _report(args: dict) -> None:
    """
    Log the names and values of arguments.

    :param args: The argument names and their values.
    """
    dashes = lambda: log.debug("-" * MSGWIDTH)
    log.debug("Internal arguments when rendering template:")
    dashes()
    for varname, value in args.items():
        log.debug("%16s: %s", varname, value)
    dashes()


def _supplement_values(
    values_src: dict | Path | None = None,
    values_format: str | None = None,
    overrides: dict[str, str] | None = None,
    env: bool = False,
) -> dict:
    """
    Optionally supplement values from given source with overrides and/or environment variables.

    :param values_src: Source of values to render the template.
    :param values_format: Format of values when sourced from file.
    :param overrides: Override values.
    :param env: Supplement values with environment variables?
    :returns: The final set of template-rendering values.
    """
    values: dict
    if isinstance(values_src, Path):
        values_format = values_format or get_config_format(values_src)
        values_src_class = format_to_config(values_format)
        values = values_src_class(values_src).data
        log.debug("Read initial template values from %s", values_src)
    else:
        values = values_src or {}
    if overrides:
        values.update(overrides)
        log.debug("Supplemented template values with overrides: %s", " ".join(overrides))
    if env:
        values.update(os.environ)
        log.debug("Supplemented template values with environment variables")
    return values


def _update_context(context: dict, local: dict | None = None) -> dict:
    """
    Update context, converting tagged values to their final representations when possible.

    Values that cannot yet be converted because they contain unrendered content are replaced with
    Pending sentinels. When Jinja2 serializes a template containing such a sentinel, UndefinedError
    is raised, the render fails gracefully, and the original value is returned unchanged, held for a
    later iteration with better context.

    :param context: Values to use when rendering Jinja2 syntax.
    :param local: Local sibling values to use if a match is not found in context.
    :return: The updated context.
    """

    class Pending:
        def __repr__(self) -> NoReturn:
            raise UndefinedError

    nil = object()

    def resolve(v: Any) -> Any:
        if isinstance(v, UWYAMLConvert):
            try:
                return v.converted
            except Exception:  # noqa: BLE001
                return nil
        if isinstance(v, UWYAMLReplace):
            return resolve(v.replacement)
        if isinstance(v, dict):
            return {k: Pending() if (r := resolve(x)) is nil else r for k, x in v.items()}
        if isinstance(v, list):
            return [resolve(x) for x in v]
        return v

    kvpairs = {**(local or {}), **context}.items()
    return {k: r for k, v in kvpairs if (r := resolve(v)) is not nil}


def _values_needed(undeclared_variables: set[str]) -> None:
    """
    Log variables needed to render the template.

    :param undeclared_variables: A set containing the variables needed to render the template.
    """
    log.info("Value(s) needed to render this template are:")
    for var in sorted(undeclared_variables):
        log.info("%s%s", INDENT, var)


def _write_template(output_file: Path | None, rendered_template: str) -> str:
    """
    Write the rendered template.

    :param output_file: Path to the file to write the rendered Jinja2 template to.
    :param rendered_template: A string containing a rendered Jinja2 template.
    :return: The passed-in rendered-template string.
    """
    with writable(output_file) as f:
        print(rendered_template, file=f)
    return rendered_template
