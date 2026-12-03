from __future__ import annotations

import math
from collections import OrderedDict
from copy import copy, deepcopy
from datetime import datetime, timedelta
from functools import cache, partial
from importlib import import_module
from typing import TYPE_CHECKING

import yaml
from f90nml import Namelist  # type: ignore[import-untyped]

from uwtools.exceptions import UWConfigError
from uwtools.logging import log
from uwtools.strings import FORMAT
from uwtools.utils.time import to_datetime, to_iso8601, to_timedelta

if TYPE_CHECKING:
    from collections.abc import Callable

INCLUDE_TAG = "!include"
YAMLKey = bool | float | int | str


class _UWYAMLDumper(yaml.Dumper):
    def ignore_aliases(self, _data: object) -> bool:
        return True

    def serialize_node(self, node: yaml.Node, parent: yaml.Node | None, index: object) -> None:
        # Work at the node level so scalars inside tagged mappings and sequences are handled too.
        if isinstance(node, yaml.ScalarNode) and node.tag in UWYAMLReplace.TAGS:
            node.tag = self.resolve(yaml.ScalarNode, node.value, (node.style is None, False))
        super().serialize_node(node, parent, index)


class _UWYAMLLoader(yaml.SafeLoader):
    pass


# Public functions


def _represent_namelist(dumper: yaml.Dumper, data: Namelist) -> yaml.nodes.MappingNode:
    """
    Convert an f90nml Namelist to an OrderedDict, then represent as a YAML mapping.

    :param dumper: The YAML dumper.
    :param data: The f90nml Namelist to serialize.
    :return: A YAML mapping.
    """
    namelist_dict = data.todict()
    return dumper.represent_mapping("tag:yaml.org,2002:map", namelist_dict)


def _represent_ordereddict(dumper: yaml.Dumper, data: OrderedDict) -> yaml.nodes.MappingNode:
    """
    Recursrively convert an OrderedDict to a dict, then represent as a YAML mapping.

    :param dumper: The YAML dumper.
    :param data: The OrderedDict to serialize.
    :return: A YAML mapping.
    """
    return dumper.represent_mapping("tag:yaml.org,2002:map", from_od(data))


def add_yaml_representers() -> None:
    """
    Add representers to the YAML dumper for custom types.
    """

    def timedelta2str(dumper: yaml.dumper.Dumper, data: timedelta) -> yaml.ScalarNode:
        seconds = int(data.total_seconds())
        hours = seconds // 3600
        seconds %= 3600
        minutes = seconds // 60
        seconds %= 60
        s = f"{hours}:{minutes:02d}:{seconds:02d}"
        return dumper.represent_scalar("!timedelta", s)

    yaml.add_representer(Namelist, _represent_namelist)
    yaml.add_representer(OrderedDict, _represent_ordereddict)
    yaml.add_representer(
        datetime,
        lambda dumper, data: dumper.represent_scalar(
            "tag:yaml.org,2002:timestamp", to_iso8601(data)
        ),
    )
    yaml.add_representer(timedelta, timedelta2str)
    for tag_class in [UWYAMLConvert, UWYAMLExtend, UWYAMLGlob, UWYAMLRemove, UWYAMLReplace]:
        yaml.add_representer(tag_class, tag_class.represent)


def depth(d: dict) -> int:
    """
    The depth of a dictionary.

    :param d: The dictionary whose depth to calculate.
    :return: The length of the longest path to a value in the dictionary.
    """
    return (max(map(depth, d.values()), default=0) + 1) if isinstance(d, dict) else 0


def format_to_config(fmt: str) -> type:
    """
    Maps a CLI format name to its corresponding Config class.

    :param fmt: The format name as known to the CLI.
    :return: The appropriate Config class.
    """
    lookup = {
        FORMAT.fieldtable: "FieldTableConfig",
        FORMAT.ini: "INIConfig",
        FORMAT.nml: "NMLConfig",
        FORMAT.sh: "SHConfig",
        FORMAT.yaml: "YAMLConfig",
    }
    if fmt not in lookup:
        raise log_and_error("Format '%s' should be one of: %s" % (fmt, ", ".join(lookup)))
    cfgclass: type = getattr(import_module(f"uwtools.config.formats.{fmt}"), lookup[fmt])
    return cfgclass


def from_od(d: OrderedDict | dict) -> dict:
    """
    Return a (nested) dict with content equivalent to the given (nested) OrderedDict.

    :param d: A (possibly nested) OrderedDict.
    """
    return {key: from_od(val) if isinstance(val, dict) else val for key, val in d.items()}


def log_and_error(msg: str) -> Exception:
    """
    Log an error message and return an exception for the caller to potentially raise.

    :param msg: The error message to log and to associate with raised exception.
    :return: An exception containing the same error message.
    """
    log.error(msg)
    return UWConfigError(msg)


@cache
def uw_yaml_loader() -> type[yaml.SafeLoader]:
    """
    A loader with basic UW constructors added.
    """
    loader = _UWYAMLLoader
    for tag_class in (UWYAMLConvert, UWYAMLExtend, UWYAMLGlob, UWYAMLRemove, UWYAMLReplace):
        for tag in tag_class.TAGS:
            loader.add_constructor(tag, tag_class)
    return loader


def dict_to_yaml_str(d: dict, sort: bool = False) -> str:
    """
    Return a uwtools-conventional YAML representation of the given dict.

    :param d: A dict object.
    :param sort: Sort dict/mapping keys?
    """

    add_yaml_representers()
    return yaml.dump(
        d,
        Dumper=_UWYAMLDumper,
        default_flow_style=False,
        indent=2,
        sort_keys=sort,
        width=math.inf,
    ).strip()


class UWYAMLTag:
    """
    A base class for custom UW YAML tags.
    """

    def __init__(self, loader: yaml.SafeLoader, node: yaml.nodes.Node) -> None:
        self.loader_type = type(loader)
        self.node = node
        self.tag: str = node.tag
        self.value: str = node.value

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UWYAMLTag):
            return NotImplemented
        return self.tag == other.tag and self.value == other.value

    def __hash__(self):
        return hash(str(self))

    def __repr__(self) -> str:
        return ("%s %s" % (self.tag, self.value)).strip()

    @staticmethod
    def represent(_dumper: yaml.Dumper, data: UWYAMLTag) -> yaml.nodes.Node:
        """
        Serialize a scalar value as "!type value".

        Implements the interface required by pyyaml's add_representer() function. See the pyyaml
        documentation for details.

        Returns a copy of the node to prevent pyyaml from seeing the same node object at multiple
        positions in the tree and emitting anchors and aliases to eliminate repetition.
        """
        return deepcopy(data.node)


class UWYAMLTaggedStr(UWYAMLTag):
    """
    Support for YAML tags that target str values.
    """

    def __init__(self, loader: yaml.SafeLoader, node: yaml.nodes.ScalarNode) -> None:
        super().__init__(loader, node)
        if not isinstance(self.value, str):
            hint = (
                "%s %s" % (node.tag, node.value)
                if node.start_mark is None
                else node.start_mark.buffer.replace("\n\x00", "")
            )
            msg = "Value tagged %s must be type 'str' (not '%s') in: %s" % (
                node.tag,
                node.value.__class__.__name__,
                hint,
            )
            raise UWConfigError(msg)


class UWYAMLConvert(UWYAMLTaggedStr):
    """
    Support for YAML tags that specify type conversions.
    """

    TAGS = ("!bool", "!datetime", "!dict", "!float", "!int", "!list", "!timedelta")
    TaggedValT = bool | datetime | dict | float | int | list | timedelta

    def __repr__(self) -> str:
        try:
            return "%s %s" % (self.tag, self.converted)
        except yaml.constructor.ConstructorError:
            return self.tagged_string

    def __str__(self) -> str:
        try:
            return str(self.converted)
        except yaml.constructor.ConstructorError:
            return self.tagged_string

    @property
    def converted(self) -> UWYAMLConvert.TaggedValT:
        """
        Return the original YAML value converted to the type specified by the tag.

        :raises: Appropriate exception if the value cannot be represented as the required type.
        """
        load_as = lambda t, v: t(yaml.load(v, Loader=self.loader_type))
        converters: list[Callable[..., UWYAMLConvert.TaggedValT]] = [
            partial(load_as, bool),  # !bool
            to_datetime,  # !datetime
            partial(load_as, dict),  # !dict
            partial(load_as, float),  # !float
            partial(load_as, int),  # !int
            partial(load_as, list),  # !list
            to_timedelta,  # !timedelta
        ]
        return dict(zip(UWYAMLConvert.TAGS, converters, strict=True))[self.tag](self.value)

    @property
    def tagged_string(self) -> str:
        """
        Return the string representation of the value, with tag.
        """
        return f"{self.tag} '{self.value}'"


class UWYAMLExtend(UWYAMLTag):
    """
    Support for a YAML tag that extends a sequence.
    """

    TAGS = ("!extend",)


class UWYAMLGlob(UWYAMLTaggedStr):
    """
    Support for a YAML tag that specifies a glob pattern.
    """

    TAGS = ("!glob",)


class UWYAMLRemove(UWYAMLTag):
    """
    Support for a YAML tag that removes a key-value pair.
    """

    TAGS = ("!remove",)


class UWYAMLReplace(UWYAMLTag):
    """
    Support for a YAML tag that replaces, rather than merges with, a value.
    """

    TAGS = ("!replace",)

    @property
    def replacement(self) -> object:
        """
        Return the tagged value, constructed as if it had not been tagged.
        """
        loader = self.loader_type("")
        node = copy(self.node)
        match node:
            case yaml.MappingNode():
                node.tag = loader.DEFAULT_MAPPING_TAG
            case yaml.SequenceNode():
                node.tag = loader.DEFAULT_SEQUENCE_TAG
            case yaml.ScalarNode(style=None):  # plain scalar: infer type from text, e.g. 42 -> int
                node.tag = loader.resolve(yaml.ScalarNode, node.value, implicit=(True, False))
            case _:  # quoted scalar: always a string
                node.tag = loader.DEFAULT_SCALAR_TAG
        return loader.construct_object(node, deep=True)
