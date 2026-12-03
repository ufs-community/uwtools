"""
Tests for the uwtools.config.base module.
"""

import os
from copy import deepcopy
from datetime import datetime
from textwrap import dedent
from typing import cast
from unittest.mock import patch
from weakref import ref

import yaml
from pytest import fixture, mark, raises

from uwtools.config import tools
from uwtools.config.formats.base import Config, _replace
from uwtools.config.formats.yaml import YAMLConfig
from uwtools.config.support import UWYAMLConvert, UWYAMLReplace, depth, uw_yaml_loader
from uwtools.exceptions import UWConfigError
from uwtools.tests.support import fixture_path
from uwtools.utils.file import FORMAT, readable

# Fixtures


@fixture
def config(tmp_path):
    path = tmp_path / "config.yaml"
    data = {"foo": 42}
    path.write_text(yaml.dump(data))
    return ConcreteConfig(config=path)


# Helpers


class ConcreteConfig(Config):
    """
    Config subclass for testing purposes.
    """

    @classmethod
    def _dict_to_str(cls, cfg): ...

    @staticmethod
    def _depth_ok(depth: int) -> bool:
        return depth >= 1

    @staticmethod
    def _get_format(): ...

    def _load(self, config_file):
        with readable(config_file) as f:
            return yaml.safe_load(f.read())

    def as_dict(self): ...

    def dump(self, path=None): ...

    @staticmethod
    def dump_dict(cfg, path=None): ...


# Tests on module functions.


def test_config_base_incomplete():
    d = {
        "{{ a }}": "ok",
        "b": None,
        "c": "{{ n }}",
        "d": {"a": 42},
        "e": [{"b": 43}],
        "f": "string",
        "g": "{% for n in range(3) %}{{ n }}{% endfor %}",
        "h": ["{{ 1 + 1 }}"],
        "i": [42],
        "j": {"c": "{{ n }}"},
    }
    c = YAMLConfig(config=d)
    keys, vals = c.incomplete()
    assert keys == [["{{ a }}"]]
    assert vals == [["c"], ["g"], ["h", 0], ["j", "c"]]


def test_config_base_incomplete__tagged_convert():
    d = yaml.load("1: !int '{{ foo }}'", uw_yaml_loader())
    c = YAMLConfig(d)
    keys, vals = c.incomplete()
    assert keys == []
    assert vals == [[1]]
    assert str(c[1]) == repr(c[1]) == "!int '{{ foo }}'"


def test_config_base__depth(config):
    assert config._depth == 1


def test_config_base__load_paths(config, tmp_path):
    paths = [tmp_path / fn for fn in ("f1", "f2")]
    for path in paths:
        path.write_text(yaml.dump({path.name: "defined"}))
    cfg = config._load_paths(config_files=paths)
    for path in paths:
        assert cfg[path.name] == "defined"


def test_config_base__parse_include(config):
    """
    Test that non-YAML handles include tags properly.
    """
    del config["foo"]
    # Create a symlink for the include file:
    include_path = fixture_path("fruit_config.yaml")
    config.data.update(
        {
            "config": {
                "salad_include": f"!include [{include_path}]",
                "meat": "beef",
                "dressing": "poppyseed",
            }
        }
    )
    config._parse_include()
    assert config["fruit"] == "papaya"
    assert config["how_many"] == 17
    assert config["config"]["meat"] == "beef"
    assert len(config["config"]) == 2


# Tests with/on instantiated objects:


@mark.parametrize("fmt", [FORMAT.nml, FORMAT.yaml])
def test_config_base__obj_compare_config(fmt, logged, salad_base):
    """
    Compare two config objects.
    """
    cfgobj = tools.format_to_config(fmt)(fixture_path(f"simple.{fmt}"))
    assert cfgobj.compare_config(salad_base) is True
    # Expect no differences:
    assert not logged(".*")
    # Create differences in base dict:
    salad_base["salad"]["dressing"] = "italian"
    salad_base["salad"]["size"] = "large"
    del salad_base["salad"]["how_many"]
    assert not cfgobj.compare_config(salad_base)
    # Expect to see the following differences logged:
    expected = """
    ---------------------------------------------------------------------
    ↓ ? = info | -/+ = line unique to - or + file | blank = matching line
    ---------------------------------------------------------------------
      salad:
        base: kale
    -   dressing: balsamic
    ?             ^  ^ ^^^
    +   dressing: italian
    ?             ^^  ^ ^
        fruit: banana
    -   how_many: 12
    +   size: large
        vegetable: tomato
    """
    for line in dedent(expected).strip("\n").split("\n"):
        assert logged(line)


def test_config_base__obj_compare_config_ini(logged, salad_base):
    """
    Compare two config objects.
    """
    cfgobj = tools.format_to_config("ini")(fixture_path("simple.ini"))
    salad_base["salad"]["how_many"] = "12"  # str "12" (not int 12) for ini
    assert cfgobj.compare_config(salad_base) is True
    # Expect no differences:
    assert not logged(".*", regex=True)
    # Create differences in base dict:
    salad_base["salad"]["dressing"] = "italian"
    salad_base["salad"]["size"] = "large"
    del salad_base["salad"]["how_many"]
    assert not cfgobj.compare_config(cfgobj.as_dict(), salad_base, header=False)
    # Expect to see the following differences logged:
    expected = """
      salad:
        base: kale
    -   dressing: italian
    ?             ^^   ^^
    +   dressing: balsamic
    ?             ^  +++ ^
        fruit: banana
    -   size: large
    +   how_many: '12'
        vegetable: tomato
    """
    for line in dedent(expected).strip("\n").split("\n"):
        assert logged(line)
    anomalous = """
    ---------------------------------------------------------------------
    ↓ ? = info | -/+ = line unique to - or + file | blank = matching line
    ---------------------------------------------------------------------
    """
    for line in dedent(anomalous).strip("\n").split("\n"):
        assert not logged(line)


def test_config_base__obj_config_from_config(config):
    assert config.config_file.name == "config.yaml"
    assert ConcreteConfig(config).data == config.data


@mark.parametrize("f", [dict, ConcreteConfig])
def test_config_base__obj_config_from_config_immutable(f):
    sub = {"shared": 1}
    original = {"foo": "bar", "baz": sub}
    config = f(deepcopy(original))
    c = ConcreteConfig(config)
    assert c.data == original
    assert config == original
    config["baz"]["shared"] = 2
    assert c.data == original


def test_config_base__obj_config_from_file(config):
    assert config.config_file.name == "config.yaml"
    assert config.config_file.is_file()


def test_config_base__obj_dereference(config, logged):
    context = {"foo": "bar"}
    with patch.object(Config, "realize", return_value=config) as realize:
        assert config.dereference(context=context) is config
    realize.assert_called_once_with(context=context)
    assert logged("Config method dereference() is deprecated")
    assert logged("Use realize() instead")


@mark.parametrize("fmt2", [FORMAT.ini, FORMAT.sh])
def test_config_base__obj_invalid_config(fmt2, tmp_path):
    """
    Test that invalid config files will error when attempting to dump.
    """
    fmt1 = FORMAT.yaml
    outfile = tmp_path / f"test_{fmt1}to{fmt2}_dump.{fmt2}"
    cfgin = tools.format_to_config(fmt1)(fixture_path("hello_workflow.yaml"))
    depthin = depth(cfgin.data)
    with raises(UWConfigError) as e:
        cast(Config, tools.format_to_config(fmt2)).dump_dict(cfg=cfgin.data, path=outfile)
    assert f"Cannot treat depth-{depthin} config as '{fmt2}'" in str(e.value)


def test_config_base__obj_realize(tmp_path):
    # Test demonstrates that:
    #   - Config realizing ignores environment variables.
    #   - Initially-unrenderable values do not cause errors.
    #   - Initially-unrenderable values may be rendered via iteration.
    #   - Finally-unrenderable values do not cause errors and are returned unmodified.
    #   - Tagged scalars in collections are handled correctly.
    yaml = """
a: !int '{{ b.c + 11 }}'
b:
  c: !int '{{ l | int + 11 }}'
d: '{{ X }}'
e:
  - !bool "False"
  - !datetime '{{ i }}'
  - !dict "{ b0: 0, b1: 1, b2: 2,}"
  - !dict "[ ['c0',0], ['c1',1], ['c2',2], ]"
  - !float '3.14'
  - !int '42'
  - !list "[ a0, a1, a2, ]"
f:
  f1: True
  f2: !float '3.14'
  f3: !dict "{ b0: 0, b1: 1, b2: 2,}"
  f4: !dict "[ ['c0',0], ['c1',1], ['c2',2], ]"
  f5: !int '42'
  f6: !list "[ 0, 1, 2, ]"
g: !bool '{{ f.f3 }}'
h: !bool 0
i: 2024-10-10 00:19:00
j: !dict "{ b0: 0, b1: 1, b2: 2,}"
k: !list "[ a0, a1, a2, ]"
l: "22"
m: !int "22.0"

""".strip()
    path = tmp_path / "config.yaml"
    path.write_text(yaml)
    config = YAMLConfig(path)
    with patch.dict(os.environ, {"N": "999"}, clear=True):
        retval = config.realize()
    assert retval is config
    assert config["a"] == 44
    assert config["b"] == {"c": 33}
    assert config["b"]["c"] == 33
    assert config["d"] == "{{ X }}"
    assert config["e"] == [
        False,
        datetime.fromisoformat("2024-10-10 00:19:00"),
        {"b0": 0, "b1": 1, "b2": 2},
        {"c0": 0, "c1": 1, "c2": 2},
        3.14,
        42,
        ["a0", "a1", "a2"],
    ]
    assert config["f"] == {
        "f1": True,
        "f2": 3.14,
        "f3": {"b0": 0, "b1": 1, "b2": 2},
        "f4": {"c0": 0, "c1": 1, "c2": 2},
        "f5": 42,
        "f6": [0, 1, 2],
    }
    assert config["g"] is True
    assert config["h"] is False
    assert config["i"] == datetime.fromisoformat("2024-10-10 00:19:00")
    assert config["j"] == {"b0": 0, "b1": 1, "b2": 2}
    assert config["k"] == ["a0", "a1", "a2"]
    assert config["l"] == "22"
    assert config["m"] == 22


@mark.parametrize("self_as_context", [False, True])
def test_config_base__obj_realize__context_is_self(self_as_context, tmp_path):
    yaml = """
    a: !int '{{ 1 + 1 }}'
    sub:
      a: !int '{{ a + 1 }}'
    """
    path = tmp_path / "config.yaml"
    path.write_text(yaml)
    config = YAMLConfig(path)
    context = YAMLConfig(path).data if self_as_context else None
    config.realize(context=context)
    assert config.data == {"a": 2, "sub": {"a": 3}}


def test_config_base__obj_realize__context_absent_from_config(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("foo: '{{ bar }}'")
    config = YAMLConfig(path)
    config.realize(context={"bar": "baz"})
    # The context should become part of the config, i.e. bar: baz should not be present.
    assert config.data == {"foo": "baz"}


def test_config_base__obj_realize__context_override(tmp_path, utc):
    yaml = "file: gfs.t{{ cycle.strftime('%H') }}z.atmanl.nc"
    path = tmp_path / "config.yaml"
    path.write_text(yaml)
    config = YAMLConfig(path)
    config.realize(context={"cycle": utc(2024, 2, 12, 6)})
    assert config["file"] == "gfs.t06z.atmanl.nc"


def test_config_base__obj_update_from(config):
    """
    Test that a config object can be updated.
    """
    config.data.update({"a": "11", "b": "12", "c": "13"})
    assert config == {"foo": 42, "a": "11", "b": "12", "c": "13"}


def test_config_base__obj_update_from_bad(tmp_path):
    yaml1 = """
    a: !list '{{ z }}'
    z: [1, 2]
    """
    path1 = tmp_path / "a.yaml"
    path1.write_text(dedent(yaml1))
    yaml2 = """
    a: !extend [3, 4]
    """
    path2 = tmp_path / "b.yaml"
    path2.write_text(dedent(yaml2))
    config1, config2 = map(YAMLConfig, [path1, path2])
    with raises(UWConfigError) as e:
        config1.update_from(config2)
    msg = (
        "At a, only literal sequences can be extended, "
        "not unrealized expressions like: !list '{{ z }}'"
    )
    assert str(e.value) == msg


def test_config_base__obj_update_from_immutatble():
    """
    Test that updating a config doesn't change the original config.
    """
    config1 = {"foo": 42}
    sub = {"bar": 42}
    config2 = {"foo": sub}
    config = YAMLConfig({})
    for cfg in (config1, config2):
        config.update_from(cfg)
    assert config1["foo"] == 42
    assert config["foo"] == sub
    assert config["foo"] is not config2["foo"]  # ensure the link is broken


@mark.parametrize("text", ["x: &d {val: 1}\ny: *d", "x: &d !replace {val: 1}\ny: *d"])
def test_config_base__obj_update_from_preserves_aliases(text):
    config = YAMLConfig({})
    config.update_from(yaml.load(text, Loader=uw_yaml_loader()))
    config.update_from({"x": {"val": 2}})
    assert config == {"x": {"val": 2}, "y": {"val": 2}}
    assert config["x"] is config["y"]


@mark.parametrize(
    ("text", "expected"),
    [
        ("42", 42),
        ("!replace 42", 42),
        ("{outer: {inner: !replace {x: 1}}}", {"outer": {"inner": {"x": 1}}}),
        ("!replace {inner: !replace {x: 1}}", {"inner": {"x": 1}}),
        ("[!replace 42, !replace {x: !replace [1, 2]}]", [42, {"x": [1, 2]}]),
    ],
)
def test_config_base__replace(expected, text):
    value = yaml.load(text, Loader=uw_yaml_loader())
    assert _replace(value) == expected


def test_config_base__replace_aliased_tags():
    value = yaml.load("{a: &x !replace {v: 1}, b: *x, c: [*x]}", Loader=uw_yaml_loader())
    replaced = _replace(value)
    assert isinstance(replaced, dict)
    assert replaced == {"a": {"v": 1}, "b": {"v": 1}, "c": [{"v": 1}]}
    assert replaced["a"] is replaced["b"] is replaced["c"][0]


def test_config_base__replace_distinct_equal_tags():
    first = yaml.load("!replace {v: 1}", Loader=uw_yaml_loader())
    second = UWYAMLReplace(first.loader_type(""), first.node)
    assert first == second
    replaced = _replace([first, second])
    assert isinstance(replaced, list)
    assert replaced == [{"v": 1}, {"v": 1}]
    assert replaced[0] is not replaced[1]


def test_config_base__replace_keeps_cached_tag_alive():
    values = yaml.load("[!replace 42]", Loader=uw_yaml_loader())
    tag_ref = ref(values[0])
    cache: dict[int, tuple[UWYAMLReplace, object]] = {}
    assert _replace(values, cache) == [42]
    assert tag_ref() is not None
    assert cache[id(tag_ref())] == (tag_ref(), 42)


def test_config_base__replace_other_tags():
    value = yaml.load("!replace {x: !int '{{ number }}'}", Loader=uw_yaml_loader())
    replaced = _replace(value)
    assert isinstance(replaced, dict)
    assert isinstance(replaced["x"], UWYAMLConvert)
    assert replaced["x"].value == "{{ number }}"
