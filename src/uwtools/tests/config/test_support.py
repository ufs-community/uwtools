"""
Tests for uwtools.config.jinja2 module.
"""

from collections import OrderedDict
from datetime import datetime, timedelta
from io import StringIO
from textwrap import dedent
from unittest.mock import patch

import f90nml  # type: ignore[import-untyped]
import yaml
from pytest import fixture, mark, raises

from uwtools.config import support
from uwtools.config.formats.yaml import YAMLConfig
from uwtools.exceptions import UWConfigError

# Fixtures


@fixture
def loader():
    yaml.add_representer(support.UWYAMLConvert, support.UWYAMLTag.represent)
    return yaml.SafeLoader("")


# Tests


def test__UWYAMLDumper_serialize_node():
    dumper = support._UWYAMLDumper(StringIO())
    node = yaml.ScalarNode(tag="!replace", value="42")
    with patch.object(yaml.Dumper, "serialize_node") as serialize:
        dumper.serialize_node(node, None, None)
    serialize.assert_called_once_with(node, None, None)
    assert node.tag == "tag:yaml.org,2002:int"


def test_config_support_add_yaml_representers():
    support.add_yaml_representers()
    representers = yaml.Dumper.yaml_representers
    for x in [
        OrderedDict,
        datetime,
        f90nml.Namelist,
        support.UWYAMLConvert,
        support.UWYAMLGlob,
        support.UWYAMLRemove,
        support.UWYAMLReplace,
        timedelta,
    ]:
        assert x in representers


def test_config_support_add_yaml_representers__represent_namelist():
    support.add_yaml_representers()
    namelist = f90nml.reads("&namelist\n key = value\n/\n")
    expected = "{namelist: {key: value}}"
    assert yaml.dump(namelist, default_flow_style=True).strip() == expected


def test_config_support_add_yaml_representers__represent_ordereddict():
    support.add_yaml_representers()
    ordereddict_values = OrderedDict([("example", OrderedDict([("key", "value")]))])
    expected = "{example: {key: value}}"
    assert yaml.dump(ordereddict_values, default_flow_style=True).strip() == expected


def test_config_support_add_yaml_representers__represent_timedelta(tmp_path):
    support.add_yaml_representers()
    s = """
    start: !datetime 2025-01-01T00
    stop: !datetime 2025-01-03T03
    raw: !timedelta '{{ ((stop - start) * 0.8).total_seconds() / 3600 }}'
    """
    path = tmp_path / "config.yaml"
    path.write_text(dedent(s))
    config = YAMLConfig(config=path)
    config.realize()
    assert config["raw"] == timedelta(days=1, seconds=60480)
    config.dump(path)
    assert path.read_text().strip().split("\n")[-1] == "raw: !timedelta '40:48:00'"


@mark.parametrize(
    ("d", "n"), [({1: 42}, 1), ({1: {2: 42}}, 2), ({1: {2: {3: 42}}}, 3), ({1: {}}, 2)]
)
def test_config_support_depth(d, n):
    assert support.depth(d) == n


def test_config_support_dict_to_yaml_str(capsys):
    xs = " ".join("x" * 999)
    expected = f"xs: {xs}"
    cfgobj = YAMLConfig({"xs": xs})
    assert repr(cfgobj) == expected
    assert str(cfgobj) == expected
    cfgobj.dump()
    assert capsys.readouterr().out.strip() == expected


def test_config_support_dict_to_yaml_str__no_anchors_or_aliases(capsys, tmp_path):
    yaml1 = """
    a: &a
      foo: bar
    b: *a
    c: *a
    """
    yaml2 = """
    a:
      foo: bar
    b:
      foo: bar
    c:
      foo: bar
    """
    path = tmp_path / "a.yaml"
    path.write_text(dedent(yaml1))
    expected = dedent(yaml2).strip()
    cfgobj = YAMLConfig(path)
    assert repr(cfgobj) == expected
    assert str(cfgobj) == expected
    cfgobj.dump()
    assert capsys.readouterr().out.strip() == expected


def test_config_support_from_od():
    assert support.from_od(d=OrderedDict([("example", OrderedDict([("key", "value")]))])) == {
        "example": {"key": "value"}
    }


def test_config_support_log_and_error(logged):
    msg = "Something bad happened"
    with raises(UWConfigError) as e:
        raise support.log_and_error(msg)
    assert msg in str(e.value)
    assert logged(msg)


def test_config_support_UWYAMLTag__eq():
    node = yaml.nodes.Node(tag="!foo", value="bar", start_mark=None, end_mark=None)
    tag0, tag1 = [support.UWYAMLTag(yaml.SafeLoader("data"), node=node) for _ in range(2)]
    assert tag0 == tag1


def test_config_support_UWYAMLTag__hash():
    node = yaml.nodes.Node(tag="!foo", value="bar", start_mark=None, end_mark=None)
    tag = support.UWYAMLTag(yaml.SafeLoader("data"), node=node)
    assert hash(tag) == hash("!foo bar")


class TestUWYAMLConvert:
    """
    Tests for class uwtools.config.support.UWYAMLConvert.
    """

    def comp(self, ts: support.UWYAMLConvert, s: str):
        assert yaml.dump(ts, default_flow_style=True).strip() == s

    @mark.parametrize(
        ("tag", "val", "val_type"),
        [
            ("!bool", True, "bool"),
            ("!dict", {1: 2}, "dict"),
            ("!float", 3.14, "float"),
            ("!int", 42, "int"),
            ("!list", [1, 2], "list"),
        ],
    )
    def test_UWYAMLConvert__bad_non_str(self, loader, tag, val, val_type):
        with raises(UWConfigError) as e:
            support.UWYAMLConvert(loader, yaml.ScalarNode(tag=tag, value=val))
        msg = "Value tagged %s must be type 'str' (not '%s') in: %s %s"
        assert str(e.value) == msg % (tag, val_type, tag, val)

    # These tests bypass YAML parsing, constructing nodes with explicit string values. They then
    # demonstrate that those nodes' convert() methods return representations in the type specified
    # by the tag.

    @mark.parametrize(("value", "expected"), [("False", False), ("True", True)])
    def test_UWYAMLConvert__bool_values(self, expected, loader, value):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!bool", value=value))
        assert ts.converted == expected

    def test_UWYAMLConvert__datetime_no(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!datetime", value="foo"))
        with raises(UWConfigError, match="Invalid isoformat string"):
            assert ts.converted

    def test_UWYAMLConvert__datetime_ok(self, loader, utc):
        ts = support.UWYAMLConvert(
            loader, yaml.ScalarNode(tag="!datetime", value="2024-08-09 12:22:42")
        )
        assert ts.converted == utc(2024, 8, 9, 12, 22, 42)
        self.comp(ts, "!datetime '2024-08-09 12:22:42'")

    def test_UWYAMLConvert__dict_no(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!dict", value="42"))
        with raises(TypeError):
            assert ts.converted

    def test_UWYAMLConvert__dict_ok(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!dict", value="{a0: 0,a1: 1,}"))
        assert ts.converted == {"a0": 0, "a1": 1}
        self.comp(ts, "!dict '{a0: 0,a1: 1,}'")

    def test_UWYAMLConvert__float_no(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!float", value="foo"))
        with raises(ValueError, match="could not convert string to float"):
            assert ts.converted

    def test_UWYAMLConvert__float_ok(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!float", value="3.14"))
        assert ts.converted == 3.14
        self.comp(ts, "!float '3.14'")

    def test_UWYAMLConvert__int_no(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!int", value="foo"))
        with raises(ValueError, match="invalid literal"):
            assert ts.converted

    def test_UWYAMLConvert__int_ok(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!int", value="42"))
        assert ts.converted == 42
        self.comp(ts, "!int '42'")

    def test_UWYAMLConvert__list_no(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!list", value="null"))
        with raises(TypeError):
            assert ts.converted

    def test_UWYAMLConvert__list_ok(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!list", value="[1,2,3,]"))
        assert ts.converted == [1, 2, 3]
        self.comp(ts, "!list '[1,2,3,]'")

    def test_UWYAMLConvert__timedelta_no(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!timedelta", value="null"))
        with raises(ValueError, match="could not convert string to float"):
            assert ts.converted

    @mark.parametrize("value", ["49", "49:00", "49:00:00"])
    def test_UWYAMLConvert__timedelta_ok(self, loader, value):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!timedelta", value=value))
        assert ts.converted == timedelta(hours=49)
        self.comp(ts, f"!timedelta '{value}'")

    def test_UWYAMLConvert_tagged_string(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!list", value="{{ foo }}"))
        assert ts.tagged_string == "!list '{{ foo }}'"
        with raises(yaml.constructor.ConstructorError):
            assert ts.converted

    def test_UWYAMLConvert___repr__(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!list", value="[ 1,2,3, ]"))
        assert repr(ts) == "!list [1, 2, 3]"

    def test_UWYAMLConvert___str__(self, loader):
        ts = support.UWYAMLConvert(loader, yaml.ScalarNode(tag="!list", value="[ 1,2,3, ]"))
        assert str(ts) == "[1, 2, 3]"


class TestUWYAMLGlob:
    """
    Tests for class uwtools.config.support.UWYAMLGlob.
    """

    def test_UWYAMLGlob(self, loader):
        yaml.add_representer(support.UWYAMLGlob, support.UWYAMLTag.represent)
        node = support.UWYAMLGlob(loader, yaml.ScalarNode(tag="!glob", value="/path/to/*"))
        assert repr(node) == "!glob /path/to/*"
        assert str(node) == "!glob /path/to/*"


class TestUWYAMLRemove:
    """
    Tests for class uwtools.config.support.UWYAMLRemove.
    """

    def test_UWYAMLRemove(self, loader):
        yaml.add_representer(support.UWYAMLRemove, support.UWYAMLTag.represent)
        node = support.UWYAMLRemove(loader, yaml.ScalarNode(tag="!remove", value=""))
        assert repr(node) == "!remove"
        assert str(node) == "!remove"

    def test_UWYAMLRemove__dump(self, tmp_path):
        expected = "ns: !remove [1, 2, 3]"
        old = tmp_path / "old.yaml"
        old.write_text(expected)
        c = YAMLConfig(old)
        new = tmp_path / "new.yaml"
        c.dump(new)
        assert new.read_text().strip() == expected


class TestUWYAMLReplace:
    """
    Tests for class uwtools.config.support.UWYAMLReplace.
    """

    def test_UWYAMLReplace(self, loader):
        node = support.UWYAMLReplace(loader, yaml.ScalarNode(tag="!replace", value=""))
        assert repr(node) == "!replace"
        assert str(node) == "!replace"

    def test_UWYAMLReplace__dump(self, tmp_path):
        expected = "a: !replace {b: 1}"
        old = tmp_path / "old.yaml"
        old.write_text(expected)
        c = YAMLConfig(old)
        new = tmp_path / "new.yaml"
        c.dump(new)
        assert new.read_text().strip() == expected

    @mark.parametrize(
        ("scalar", "expected"),
        [("", None), ("'42'", "42"), ("42", 42), ("true", True)],
    )
    def test_UWYAMLReplace__dump_scalar(self, expected, scalar, tmp_path):
        source = tmp_path / "source.yaml"
        source.write_text(f"x: !replace {scalar}")
        update = YAMLConfig(source)
        dumped = tmp_path / "dumped.yaml"
        update.dump(dumped)
        assert "!replace" not in dumped.read_text()
        for config in (update, YAMLConfig(dumped)):
            base = YAMLConfig({"x": {"old": 1}})
            base.update_from(config)
            assert base["x"] == expected
            assert type(base["x"]) is type(expected)

    def test_UWYAMLReplace__dump_scalar_nested(self, tmp_path):
        source = tmp_path / "source.yaml"
        source.write_text("x: !replace {items: !replace [!replace 42]}")
        dumped = tmp_path / "dumped.yaml"
        YAMLConfig(source).dump(dumped)
        assert dumped.read_text().strip() == "x: !replace {items: !replace [42]}"
        base = YAMLConfig({"x": {"old": 1}})
        base.update_from(YAMLConfig(dumped))
        assert base["x"] == {"items": [42]}

    @mark.parametrize(
        ("text", "expected"),
        [
            ("!replace", None),
            ("!replace 42", 42),
            ("!replace '42'", "42"),
            ("!replace [1, {a: 2}]", [1, {"a": 2}]),
            ("!replace {a: {b: [1, 2]}}", {"a": {"b": [1, 2]}}),
        ],
    )
    def test_UWYAMLReplace__replacement(self, expected, text):
        node = yaml.load(text, Loader=support.uw_yaml_loader())
        assert isinstance(node, support.UWYAMLReplace)
        assert node.replacement == expected
