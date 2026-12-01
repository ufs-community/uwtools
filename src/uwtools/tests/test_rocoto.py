"""
Tests for uwtools.rocoto module.
"""

import sqlite3
import sys
import warnings
from contextlib import contextmanager
from datetime import UTC
from io import StringIO
from itertools import combinations
from unittest.mock import DEFAULT as D
from unittest.mock import Mock, PropertyMock, patch

from lxml import etree
from pytest import fixture, mark, raises, warns

from uwtools import rocoto
from uwtools.config.formats.yaml import YAMLConfig
from uwtools.exceptions import UWConfigError, UWConfigKeyError, UWConfigRealizeError, UWError
from uwtools.tests.support import fixture_path, schema_validator
from uwtools.utils.file import _stdinproxy

# Fixtures


@fixture
def assets(tmp_path):
    return fixture_path("hello_workflow.yaml"), tmp_path / "rocoto.xml"


@fixture
def rocoto_iterator_args(utc, tmp_path):
    return {
        "cycle": utc(2025, 7, 21, 12),
        "database": tmp_path / "rocoto.db",
        "rate": 11,
        "task": "foo",
        "workflow": tmp_path / "rocoto.xml",
    }


@fixture
def validation_assets(tmp_path):
    xml_file_good = fixture_path("hello_workflow.xml")
    xml_string_good = xml_file_good.read_text()
    xml_string_bad = "<bad/>"
    xml_file_bad = tmp_path / "bad.xml"
    xml_file_bad.write_text(xml_string_bad)
    return xml_file_bad, xml_file_good, xml_string_bad, xml_string_good


# Tests


@mark.parametrize("both", [False, True])
def test_rocoto__deprecated_workflow_key(both):

    # NB: Remove this test when support for the deprecated 'workflow' key is removed.

    config = {"workflow": {"a": 1}}
    if both:
        config["rocoto"] = {"b": 2}
    with warns(DeprecationWarning, match="Key 'workflow' is deprecated: Use 'rocoto' instead"):
        result = rocoto._deprecated_workflow_key(config)
    assert result == ({"rocoto": {"b": 2}, "workflow": {"a": 1}} if both else {"rocoto": {"a": 1}})


def test_rocoto__deprecated_workflow_key__not_present():
    config = {"rocoto": {"a": 1}}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert rocoto._deprecated_workflow_key(config) == {"rocoto": {"a": 1}}


def test_rocoto_iterate(rocoto_iterator_args):
    with patch.object(rocoto, "_RocotoIterator") as _RocotoIterator:
        rocoto.iterate(**rocoto_iterator_args)
    _RocotoIterator.assert_called_once_with(*rocoto_iterator_args.values())


def test_rocoto_realize__cfg_to_file(assets):
    cfgfile, outfile = assets
    rocoto.realize(config=YAMLConfig(cfgfile), output_file=outfile)
    assert rocoto.validate_xml_file(xml_file=outfile)


def test_rocoto_realize__cfg_to_stdout(capsys, assets):
    cfgfile, outfile = assets
    rocoto.realize(config=YAMLConfig(cfgfile))
    outfile.write_text(capsys.readouterr().out)
    assert rocoto.validate_xml_file(xml_file=outfile)


def test_rocoto_realize__cfg_to_stdout_key_path(capsys, assets):
    # Test that rocoto: block not at the root of the config can be accessed via key_path.
    cfgfile, outfile = assets
    config = YAMLConfig(cfgfile)
    config["path"] = {"to": {"rocoto": config["rocoto"]}}
    del config["rocoto"]
    rocoto.realize(config=config, key_path=["path", "to"])
    outfile.write_text(capsys.readouterr().out)
    assert rocoto.validate_xml_file(xml_file=outfile)


def test_rocoto_realize__file_to_file(assets):
    cfgfile, outfile = assets
    rocoto.realize(config=cfgfile, output_file=outfile)
    assert rocoto.validate_xml_file(xml_file=outfile)


def test_rocoto_realize__file_to_stdout(capsys, assets):
    cfgfile, outfile = assets
    rocoto.realize(config=cfgfile)
    outfile.write_text(capsys.readouterr().out)
    assert rocoto.validate_xml_file(xml_file=outfile)


def test_rocoto_realize__full_featured(tmp_path):
    config = {
        "rocoto": {
            "attrs": {
                "corethrottle": 3,
                "cyclelifespan": "0:01:00:00",
                "duthrottle": 4,
                "realtime": False,
                "scheduler": "slurm",
            },
            "cycledef": [{"spec": "202311291200 202312011200 06:00:00"}],
            "log": {"value": "/path/to/log"},
            "tasks": {
                "task_foo": {
                    "command": "/bin/true",
                    "cores": 1,
                    "dependency": {
                        "some": {
                            "attrs": {"threshold": 0.5},
                            "bool_a": True,
                            "bool_b": False,
                            "not": {"cycleexistdep": {"attrs": {"cycle_offset": "-06:00:00"}}},
                            "rb": {"command": "true"},
                        }
                    },
                    "envars": {"FOO": None},
                    "nodesize": 12,
                    "rewind": {"rb": {"command": "true"}, "sh_cleanup": {"command": "rm -f x"}},
                    "walltime": "00:01:00",
                }
            },
        }
    }
    xml = rocoto.realize(config=YAMLConfig(config), output_file=tmp_path / "rocoto.xml")
    assert rocoto.validate_xml_string(xml)


def test_rocoto_realize__invalid_xml(assets):
    cfgfile, outfile = assets
    with patch.object(rocoto, "validate_xml_string") as vrxs:
        vrxs.return_value = False
        with raises(UWError):
            rocoto.realize(config=cfgfile, output_file=outfile)


def test_rocoto_realize__unrendered_xml(assets, logged):
    cfgfile, outfile = assets
    template = "Hello {{ world }}."
    with (
        patch.object(rocoto, "_RocotoXML", return_value=template),
        raises(UWConfigRealizeError, match=r"Rocoto XML could not be totally realized"),
    ):
        rocoto.realize(config=cfgfile, output_file=outfile)
    assert logged(template)
    assert logged("Value(s) needed to render this XML are:")
    assert logged("world")


@mark.parametrize(
    "f",
    [
        YAMLConfig,  # test a YAMLConfig object
        lambda x: x,  # test a filesystem path
        lambda x: YAMLConfig(x).data,  # test a dict
    ],
)
def test_rocoto_validate(assets, f):
    cfgfile, _ = assets
    config = rocoto.validate(config=f(cfgfile))
    assert config["rocoto"]["cycledef"]


def test_rocoto_validate__deprecated_workflow_key(assets):

    # NB: Remove this test when support for the deprecated 'workflow' key is removed.

    cfgfile, _ = assets
    config = YAMLConfig(cfgfile)
    config["workflow"] = config.data.pop("rocoto")
    config["unrelated"] = "{{ missing }}"
    with warns(DeprecationWarning, match="deprecated"):
        assert "rocoto" in rocoto.validate(config=config)


@mark.parametrize(
    "f",
    [
        YAMLConfig,  # test a YAMLConfig object
        lambda x: x,  # test a filesystem path
    ],
)
def test_rocoto_validate__fail(f, tmp_path):
    cfgfile = tmp_path / "bad.yaml"
    cfgfile.write_text("not: ok")
    with raises(UWConfigError):
        rocoto.validate(config=f(cfgfile))


def test_rocoto_validate__key_path(assets):
    cfgfile, _ = assets
    data = YAMLConfig(cfgfile).data
    config = rocoto.validate(
        config={"a": {"b": data}, "scheduler": data["scheduler"]}, key_path=["a", "b"]
    )
    assert config["rocoto"]["cycledef"]


@mark.parametrize(
    ("config", "key_path", "error", "message"),
    [
        ({"a": {}}, ["a", "missing"], UWConfigKeyError, "Bad key path: a.missing"),
        ({"a": []}, ["a", 0], UWConfigKeyError, "Bad key path: a.0"),
        ({"a": 1}, ["a", "b"], UWConfigKeyError, "Bad key path: a.b"),
        ({"a": 1}, ["a"], UWConfigError, "Value at a must be a dictionary"),
    ],
)
def test_rocoto_validate__key_path_invalid(config, key_path, error, message):
    with raises(error, match=message):
        rocoto.validate(config=config, key_path=key_path)


def test_rocoto_validate__realized(assets):
    cfgfile, _ = assets
    assert rocoto.validate(config=cfgfile)["rocoto"]["attrs"]["scheduler"] == "slurm"


def test_rocoto_validate__stdin(assets):
    cfgfile, _ = assets
    _stdinproxy.cache_clear()
    with StringIO(cfgfile.read_text()) as sio, patch.object(sys, "stdin", new=sio):
        assert rocoto.validate()["rocoto"]["cycledef"]


@mark.parametrize("unrendered_key", [False, True])
def test_rocoto_validate__unrendered(assets, unrendered_key):
    cfgfile, _ = assets
    config = YAMLConfig(cfgfile).data
    task = config["rocoto"]["tasks"]["task_hello"]
    if unrendered_key:
        task["envars"]["{{ missing }}"] = task["envars"].pop("person")
        location = "rocoto.tasks.task_hello.envars.{{ missing }}"
    else:
        task["command"] = "{{ missing }}"
        location = "rocoto.tasks.task_hello.command"
    with raises(UWConfigRealizeError, match="Rocoto config could not be totally realized") as e:
        rocoto.validate(config=config)
    assert location in str(e.value)


@mark.parametrize("action", ["realize", "validate"])
@mark.parametrize("key_path", [None, ["nested"]])
def test_rocoto_validate__unrelated_unrendered(assets, action, key_path):
    cfgfile, outfile = assets
    config = YAMLConfig(cfgfile).data
    config["unrelated"] = "{{ missing }}"
    if key_path:
        config = {"nested": config, "scheduler": config["scheduler"]}
    if action == "realize":
        assert "<workflow" in rocoto.realize(
            config=YAMLConfig(config), output_file=outfile, key_path=key_path
        )
    else:
        assert "rocoto" in rocoto.validate(config=config, key_path=key_path)


def test_rocoto_validate_xml_file__fail(validation_assets):
    xml_file_bad, _, _, _ = validation_assets
    assert rocoto.validate_xml_file(xml_file=xml_file_bad) is False


def test_rocoto_validate_xml_file__pass(validation_assets):
    _, xml_file_good, _, _ = validation_assets
    assert rocoto.validate_xml_file(xml_file=xml_file_good) is True


def test_rocoto_validate_xml_string__fail(validation_assets):
    _, _, xml_string_bad, _ = validation_assets
    assert rocoto.validate_xml_string(xml_string=xml_string_bad) is False


def test_rocoto_validate_xml_string__pass(validation_assets):
    _, _, _, xml_string_good = validation_assets
    assert rocoto.validate_xml_string(xml_string=xml_string_good) is True


class TestRocotoIterator:
    """
    Tests for class uwtools.rocoto._RocotoIterator.
    """

    # Fixtures

    @fixture
    def instance(self, rocoto_iterator_args):
        return rocoto._RocotoIterator(**rocoto_iterator_args)

    # Helpers

    def check_mock_calls_counts(self, mocks, _report, _run, _state_type, sleep):
        assert mocks["_report"].call_count == _report
        assert mocks["_run"].call_count == _run
        assert mocks["_state_type"].call_count == _state_type
        assert mocks["sleep"].call_count == sleep

    def dbsetup(self, instance):
        instance._database.touch()
        columns = ", ".join(
            [
                "id integer primary key",
                "taskname varchar(64)",
                "cycle datetime",
                "state varchar(64)",
            ]
        )
        instance._cursor.execute(f"create table jobs ({columns});")

    @contextmanager
    def mocks(self):
        with (
            patch.object(rocoto, "sleep") as sleep,
            patch.object(rocoto._RocotoIterator, "_report") as _report,
            patch.object(rocoto._RocotoIterator, "_run") as _run,
            patch.object(
                rocoto._RocotoIterator, "_state_type", new_callable=PropertyMock
            ) as _state_type,
        ):
            _run.return_value = True
            yield dict(sleep=sleep, _report=_report, _run=_run, _state_type=_state_type)

    # Tests

    def test_rocoto__RocotoIterator__init_and_del(self, rocoto_iterator_args):
        rr = rocoto._RocotoIterator(**rocoto_iterator_args)
        con = Mock()
        rr._con = con
        del rr
        con.close.assert_called_once_with()

    def test_rocoto__RocotoIterator_iterate__active(self, instance):
        with self.mocks() as mocks:
            mocks["_state_type"].side_effect = [instance.State.ACTIVE, instance.State.INACTIVE]
            assert instance.iterate() is True
            self.check_mock_calls_counts(mocks, _report=2, _run=2, _state_type=2, sleep=1)

    def test_rocoto__RocotoIterator_iterate__inactive(self, instance):
        with self.mocks() as mocks:
            mocks["_state_type"].side_effect = [instance.State.INACTIVE]
            assert instance.iterate() is True
            self.check_mock_calls_counts(mocks, _report=1, _run=1, _state_type=1, sleep=0)

    def test_rocoto__RocotoIterator_iterate__transient(self, instance):
        with self.mocks() as mocks:
            mocks["_state_type"].side_effect = [
                None,
                instance.State.ACTIVE,
                instance.State.TRANSIENT,
                instance.State.INACTIVE,
            ]
            assert instance.iterate() is True
            self.check_mock_calls_counts(mocks, _report=4, _run=4, _state_type=4, sleep=3)

    def test_rocoto__RocotoIterator_iterate__run_failure(self, instance):
        with self.mocks() as mocks:
            mocks["_run"].return_value = False
            assert instance.iterate() is False
            self.check_mock_calls_counts(mocks, _report=0, _run=1, _state_type=0, sleep=0)

    def test_rocoto__RocotoIterator__connection(self, instance):
        instance._database.touch()
        # Run twice to exercise both branches of "if" condition:
        for _ in range(2):
            assert isinstance(instance._connection, sqlite3.Connection)

    def test_rocoto__RocotoIterator__connection__no_file(self, instance):
        assert instance._connection is None

    def test_rocoto__RocotoIterator__cursor(self, instance):
        instance._database.touch()
        assert isinstance(instance._cursor, sqlite3.Cursor)

    def test_rocoto__RocotoIterator__cursor__no_file(self, instance):
        assert instance._cursor is None

    @mark.parametrize(("all_", "task_arg"), [(False, "-t foo"), (True, "-a")])
    def test_rocoto__RocotoIterator__iterate(self, all_, task_arg, instance, logged):
        instance._task = None if all_ else "foo"
        retval = (True, "")
        with patch.object(rocoto, "run_shell_cmd", return_value=retval) as run_shell_cmd:
            assert instance._run() is True
        run_shell_cmd.assert_called_once_with(
            "rocotorun -d %s -w %s %s" % (instance._database, instance._workflow, task_arg),
            quiet=True,
        )
        assert logged("Iterating workflow")

    @mark.parametrize(
        ("all_", "expected"),
        [(False, {"taskname": "foo", "cycle": 1753099200}), (True, {"cycle": 1753099200})],
    )
    def test_rocoto__RocotoIterator__query_data(self, all_, expected, instance):
        instance._task = None if all_ else "foo"
        assert instance._query_data == expected

    @mark.parametrize("all_", [False, True])
    def test_rocoto__RocotoIterator__query_stmt(self, all_, instance):
        instance._task = None if all_ else "foo"
        clause = "" if all_ else " and taskname=:taskname"
        stmt = "select state from jobs where cycle=:cycle%s order by id desc" % clause  # noqa: S608
        assert instance._query_stmt == stmt

    @mark.parametrize("create_database", [True, False])
    def test_rocoto__RocotoIterator__report(self, create_database, instance, logged):
        if create_database:
            instance._database.touch()
        retval = (True, "foo\nbar\n")
        with patch.object(rocoto, "run_shell_cmd", return_value=retval) as run_shell_cmd:
            instance._report()
        if create_database:
            for line in ["foo", "bar"]:
                assert logged(line)
            run_shell_cmd.assert_called_once_with(
                "rocotostat -d %s -w %s" % (instance._database, instance._workflow), quiet=True
            )
        else:
            run_shell_cmd.assert_not_called()

    @mark.parametrize(
        ("all_", "expected"),
        [
            (False, "Task 'foo' for cycle 2025-07-21 12:00:00: %s"),
            (True, "Tasks for cycle 2025-07-21 12:00:00: %s"),
        ],
    )
    def test_rocoto__RocotoIterator__state_msg(self, all_, expected, instance):
        instance._task = None if all_ else "foo"
        assert instance._state_msg == expected

    @mark.parametrize("set_up_database", [True, False])
    def test_rocoto__RocotoIterator__state_type(self, set_up_database, instance, logged):
        if set_up_database:
            self.dbsetup(instance)
            instance._cursor.execute(
                "insert into jobs values (:id, :taskname, :cycle, :state)",
                {
                    "id": 1,
                    "taskname": "foo",
                    "cycle": instance._cycle.replace(tzinfo=UTC).timestamp(),
                    "state": "COMPLETE",
                },
            )
        if set_up_database:
            assert instance._state_type is instance.State.INACTIVE
            assert logged(f"Task '{instance._task}' for cycle {instance._cycle}: inactive")
        else:
            assert instance._state_type is None

    @mark.parametrize(
        ("rows", "expected", "msg"),
        [
            ([], None, None),
            (
                [(1, "foo", "COMPLETE"), (2, "bar", "RUNNING")],
                rocoto._RocotoIterator.State.ACTIVE,
                "active",
            ),
        ],
    )
    def test_rocoto__RocotoIterator__state_type__all(self, expected, instance, logged, msg, rows):
        instance._task = None
        self.dbsetup(instance)
        for id_, taskname, state in rows:
            instance._cursor.execute(
                "insert into jobs values (:id, :taskname, :cycle, :state)",
                {
                    "id": id_,
                    "taskname": taskname,
                    "cycle": instance._cycle.replace(tzinfo=UTC).timestamp(),
                    "state": state,
                },
            )
        assert instance._state_type is expected
        if msg:
            assert logged(f"Tasks for cycle {instance._cycle}: {msg}")

    def test_rocoto__RocotoIterator__state_type__none(self, instance):
        self.dbsetup(instance)
        assert instance._state_type is None

    def test_rocoto__RocotoIterator__state_type_from_state(self, instance):
        for state_type in instance.State:
            for state in instance._states[state_type]:
                assert instance._state_type_from_state(state) is state_type
        with raises(AssertionError) as e:
            instance._state_type_from_state("foo")
        assert str(e.value) == "Unexpected state: foo"

    def test_rocoto__RocotoIterator__state_type_from_states(self, instance):
        assert instance._state_type_from_states([]) is None
        actives = instance._states[instance.State.ACTIVE]
        transients = instance._states[instance.State.TRANSIENT]
        inactives = instance._states[instance.State.INACTIVE]
        ati = [*actives, *transients, *inactives]
        for states in combinations(ati, 3):
            if any(state in actives for state in states):
                expected = instance.State.ACTIVE
            elif any(state in transients for state in states):
                expected = instance.State.TRANSIENT
            else:
                expected = instance.State.INACTIVE
            assert instance._state_type_from_states(states=states) is expected

    def test_rocoto__RocotoIterator__states(self, instance):
        assert list(instance._states.keys()) == [
            instance.State.ACTIVE,
            instance.State.INACTIVE,
            instance.State.TRANSIENT,
        ]


class TestRocotoXML:
    """
    Tests for class uwtools.rocoto._RocotoXML.
    """

    # Fixtures

    @fixture
    def instance(self, assets):
        cfgfile, _ = assets
        return rocoto._RocotoXML(config=cfgfile)

    @fixture
    def root(self):
        return rocoto.Element("root")

    # Tests

    def test__RocotoXML__instantiate_deprecated_workflow_key(self, assets):

        # NB: Remove this test when support for the deprecated 'workflow' key is removed.

        cfgfile, _ = assets
        config = YAMLConfig(cfgfile)
        config["workflow"] = config.data.pop("rocoto")
        with warns(DeprecationWarning, match="deprecated"):
            assert rocoto._RocotoXML(config=config)._root.tag == "workflow"

    def test__RocotoXML__instantiate_from_cfgobj(self, assets):
        cfgfile, _ = assets
        assert rocoto._RocotoXML(config=YAMLConfig(cfgfile))._root.tag == "workflow"

    def test_rocoto__RocotoXML_dump(self, instance, tmp_path):
        path = tmp_path / "out.xml"
        instance.dump(path=path)
        assert rocoto.validate_xml_file(path)

    @mark.parametrize("config", ["bar", 42])
    def test_rocoto__RocotoXML__add_compound_time_string__basic(self, config, instance, root):
        instance._add_compound_time_string(e=root, config=config, tag="foo")
        child = root[0]
        assert child.tag == "foo"
        assert child.text == str(config)

    def test_rocoto__RocotoXML__add_compound_time_string__cyclestr(self, instance, root):
        config = {"cyclestr": {"attrs": {"offset": "00:05:00"}, "value": "qux"}}
        errors = schema_validator("rocoto", "$defs", "cycleString")
        assert not errors(config)
        instance._add_compound_time_string(e=root, config=config, tag="foo")
        cyclestr = root[0][0]
        assert cyclestr.get("offset") == "00:05:00"
        assert cyclestr.text == "qux"

    def test_rocoto__RocotoXML__add_compound_time_string__list(self, instance, root):
        config = [
            "cycle-",
            {"cyclestr": {"value": "%s"}},
            "-valid-",
            {"cyclestr": {"value": "%s", "attrs": {"offset": "00:06:00"}}},
            ".log",
        ]
        errors = schema_validator("rocoto", "$defs", "compoundTimeString")
        assert not errors(config)
        xml = "<a>{}</a>".format(
            "".join(
                [
                    "cycle-",
                    "<cyclestr>%s</cyclestr>",
                    "-valid-",
                    '<cyclestr offset="00:06:00">%s</cyclestr>',
                    ".log",
                ]
            )
        )
        instance._add_compound_time_string(e=root, config=config, tag="a")
        assert etree.tostring(root[0]).decode("utf-8") == xml

    def test_rocoto__RocotoXML__add_metatask(self, instance, root):
        config = {
            "attrs": {"mode": "parallel", "throttle": 42},
            "var": {"baz": "3", "qux": "4"},
            "metatask_nest": {
                "var": {"bar": "1 2 3"},
                "task_bar": {
                    "cores": 2,
                    "walltime": "00:10:00",
                    "command": "echo hello",
                },
            },
        }
        errors = schema_validator("rocoto", "$defs")
        metataskname = "metatask_test"
        assert not errors({metataskname: config})
        orig = instance._add_metatask
        with patch.multiple(instance, _add_metatask=D, _add_task=D) as mocks:
            orig(e=root, config=config, name_attr=metataskname)
        metatask = root[0]
        assert metatask.tag == "metatask"
        assert metatask.get("mode") == "parallel"
        assert metatask.get("name") == metataskname
        assert metatask.get("throttle") == "42"
        assert {e.get("name"): e.text for e in metatask.xpath("var")} == {"baz": "3", "qux": "4"}
        mocks["_add_metatask"].assert_called_once_with(
            metatask,
            {
                "var": {"bar": "1 2 3"},
                "task_bar": {"cores": 2, "walltime": "00:10:00", "command": "echo hello"},
            },
            "nest",
        )

    def test_rocoto__RocotoXML__add_task(self, instance, root):
        config = {
            "attrs": {"foo": "1", "bar": "2"},
            "account": "baz",
            "dependency": {"taskdep": {"attrs": {"task": "task_foo"}}},
            "envars": {"A": "apple"},
            "walltime": "00:12:00",
            "command": "echo hello",
            "cores": 2,
            "rewind": {"sh": {"command": "rm -f /some/file"}},
        }
        taskname = "task_test"
        errors = schema_validator("rocoto", "$defs")
        assert not errors({taskname: config})
        with patch.multiple(
            instance, _add_task_dependency=D, _add_task_envar=D, _add_task_rewind=D
        ) as mocks:
            instance._add_task(e=root, config=config, name_attr=taskname)
        task = root[0]
        assert task.tag == "task"
        assert task.get("name") == taskname
        assert task.get("foo") == "1"
        assert task.get("bar") == "2"
        mocks["_add_task_dependency"].assert_called_once_with(
            task, {"taskdep": {"attrs": {"task": "task_foo"}}}
        )
        mocks["_add_task_envar"].assert_called_once_with(task, "A", "apple")
        mocks["_add_task_rewind"].assert_called_once_with(
            task, {"sh": {"command": "rm -f /some/file"}}
        )

    @mark.parametrize("nodesize", [12, {"cyclestr": {"value": "@H"}}])
    def test_rocoto__RocotoXML__add_task__nodesize(self, instance, nodesize, root):
        config = {"command": "c", "cores": 1, "nodesize": nodesize, "walltime": "00:00:01"}
        errors = schema_validator("rocoto", "$defs", "task")
        assert not errors(config)
        instance._add_task(e=root, config=config, name_attr="foo")
        e = root[0].xpath("nodesize")[0]
        if isinstance(nodesize, dict):
            assert e.xpath("cyclestr")[0].text == "@H"
        else:
            assert e.text == str(nodesize)

    @mark.parametrize("cores", [1, "1"])
    def test_rocoto__RocotoXML__add_task__cores_int_or_str(self, cores, instance, root):
        # Ensure that either int or str "cores" values are accepted.
        config = {"command": "c", "cores": cores, "walltime": "00:00:01"}
        instance._add_task(e=root, config=config, name_attr="foo")

    def test_rocoto__RocotoXML__add_task_dependency__and(self, instance, root):
        config = {"and": {"or_get_obs": {"taskdep": {"attrs": {"task": "foo"}}}}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        and_ = dependency[0]
        assert and_.tag == "and"
        assert and_.xpath("or[1]/taskdep")[0].get("task") == "foo"

    @mark.parametrize(("value", "tag"), [(True, "true"), (False, "false")])
    def test_rocoto__RocotoXML__add_task_dependency_bool(self, instance, root, tag, value):
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors({"bool": value})
        instance._add_task_dependency_bool(e=root, config=value)
        child = root[0]
        assert child.tag == tag
        assert len(child) == 0
        assert child.text is None

    @mark.parametrize("key", ["bool", "bool_foo"])
    @mark.parametrize(("value", "tag"), [(True, "true"), (False, "false")])
    def test_rocoto__RocotoXML__add_task_dependency__bool(self, instance, key, root, tag, value):
        config = {key: value}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        assert root[0][0].tag == tag

    def test_rocoto__RocotoXML__add_task_dependency_cycleexistdep(self, instance, root):
        config = {"attrs": {"cycle_offset": "-06:00:00"}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors({"cycleexistdep": config})
        instance._add_task_dependency_cycleexistdep(e=root, config=config)
        child = root[0]
        assert child.tag == "cycleexistdep"
        assert child.get("cycle_offset") == "-06:00:00"

    def test_rocoto__RocotoXML__add_task_dependency__cycleexistdep(self, instance, root):
        config = {"not": {"cycleexistdep": {"attrs": {"cycle_offset": "-06:00:00"}}}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        assert root.xpath("dependency/not/cycleexistdep")[0].get("cycle_offset") == "-06:00:00"

    @mark.parametrize(
        "value",
        ["/some/file", {"cyclestr": {"value": "@Y@m@d@H", "attrs": {"offset": "06:00:00"}}}],
    )
    def test_rocoto__RocotoXML__add_task_dependency_datadep(self, instance, root, value):
        age = "00:00:02:00"
        minsize = "1K"
        config = {"datadep": {"attrs": {"age": age, "minsize": minsize}, "value": value}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        child = dependency[0]
        assert child.tag == "datadep"
        assert child.get("age") == age
        assert child.get("minsize") == minsize
        assert child.text == value if isinstance(value, str) else value["cyclestr"]["value"]

    def test_rocoto__RocotoXML__add_task_dependency__fail(self, instance, root):
        config = {"unrecognized": "whatever"}
        with raises(UWConfigError):
            instance._add_task_dependency(e=root, config=config)

    def test_rocoto__RocotoXML__add_task_dependency__fail_bad_operand(self, instance, root):
        config = {"and": {"unrecognized": "whatever"}}
        with raises(UWConfigError):
            instance._add_task_dependency(e=root, config=config)

    def test_rocoto__RocotoXML__add_task_dependency_metataskdep(self, instance, root):
        config = {"metataskdep": {"attrs": {"metatask": "foo"}}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        child = dependency[0]
        assert child.tag == "metataskdep"
        assert child.get("metatask") == "foo"

    @mark.parametrize(
        "tag_config",
        [("and", {"strneq": {"left": "&RUN_GSI;", "right": "YES"}})],
    )
    def test_rocoto__RocotoXML__add_task_dependency__operator(self, instance, root, tag_config):
        tag, config = tag_config
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency_child(e=root, config=config, tag=tag)
        for tag in config:
            assert tag == next(iter(config))

    def test_rocoto__RocotoXML__add_task_dependency__operator_datadep_operand(self, instance, root):
        value = "/some/file"
        config = {"value": value}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors({"datadep": config})
        instance._add_task_dependency_child(e=root, config=config, tag="datadep")
        e = root[0]
        assert e.tag == "datadep"
        assert e.text == value

    def test_rocoto__RocotoXML__add_task_dependency__operator_task_operand(self, instance, root):
        taskname = "some-task"
        config = {"attrs": {"task": taskname}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors({"taskdep": config})
        instance._add_task_dependency_child(e=root, config=config, tag="taskdep")
        e = root[0]
        assert e.tag == "taskdep"
        assert e.get("task") == taskname

    def test_rocoto__RocotoXML__add_task__dependency__operator_timedep_operand(
        self, instance, root
    ):
        value = 20230103120000
        config = value
        errors = schema_validator("rocoto", "$defs", "compoundTimeString")
        assert not errors(config)
        instance._add_task_dependency_child(e=root, config=config, tag="timedep")
        e = root[0]
        assert e.tag == "timedep"
        assert e.text == str(value)

    def test_rocoto__RocotoXML__add_task__dependency_sh__no_attrs(self, instance, root):
        config = {"sh_foo": {"command": "ls"}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        sh = dependency[0]
        assert sh.tag == "sh"
        assert sh.get("name") == "foo"
        assert sh.text == "ls"

    def test_rocoto__RocotoXML__add_task_dependency_sh__with_attrs(self, instance, root):
        config = {"sh_foo": {"attrs": {"runopt": "-c", "shell": "/bin/bash"}, "command": "ls"}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        sh = dependency[0]
        assert sh.tag == "sh"
        assert sh.get("name") == "foo"
        assert sh.get("runopt") == "-c"
        assert sh.get("shell") == "/bin/bash"
        assert sh.text == "ls"

    @mark.parametrize(("key", "name"), [("rb", ""), ("rb_foo", "foo")])
    def test_rocoto__RocotoXML__add_task_dependency__rb(self, instance, key, name, root):
        config = {key: {"command": "true"}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        rb = root[0][0]
        assert rb.tag == "rb"
        assert rb.get("name") == name
        assert rb.text == "true"

    @mark.parametrize("command", ["true", {"cyclestr": {"value": "@Y > 2000"}}])
    def test_rocoto__RocotoXML__add_task_dependency_rb(self, command, instance, root):
        config = {"command": command}
        errors = schema_validator("rocoto", "$defs", "rb")
        assert not errors(config)
        instance._add_task_dependency_rb(e=root, config=config, name_attr="foo")
        rb = root[0]
        assert rb.tag == "rb"
        assert rb.get("name") == "foo"
        if isinstance(command, dict):
            assert rb.xpath("cyclestr")[0].text == "@Y > 2000"
        else:
            assert rb.text == command

    def test_rocoto__RocotoXML__add_task_dependency_sh(self, instance, root):
        config = {"attrs": {"shell": "/bin/bash"}, "command": "ls"}
        errors = schema_validator("rocoto", "$defs", "sh")
        assert not errors(config)
        instance._add_task_dependency_sh(e=root, config=config, name_attr="foo")
        sh = root[0]
        assert sh.tag == "sh"
        assert sh.get("name") == "foo"
        assert sh.get("shell") == "/bin/bash"
        assert sh.text == "ls"

    def test_rocoto__RocotoXML__add_task_dependency__some(self, instance, root):
        config = {
            "some": {
                "attrs": {"threshold": 0.5},
                "taskdep_a": {"attrs": {"task": "a"}},
                "taskdep_b": {"attrs": {"task": "b"}},
            }
        }
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        some = root[0][0]
        assert some.tag == "some"
        assert [x.get("task") for x in some.xpath("taskdep")] == ["a", "b"]

    def test_rocoto__RocotoXML__add_task_dependency_some(self, instance, root):
        config = {"attrs": {"threshold": 0.5}, "taskdep": {"attrs": {"task": "a"}}, "bool": True}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors({"some": config})
        instance._add_task_dependency_some(e=root, config=config)
        some = root[0]
        assert some.tag == "some"
        assert some.get("threshold") == "0.5"
        assert [x.tag for x in some] == ["taskdep", "true"]
        assert some[0].get("task") == "a"

    def test_rocoto__RocotoXML__add_task_dependency__streq(self, instance, root):
        config = {"streq": {"left": "&RUN_GSI;", "right": "YES"}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        streq = dependency[0]
        assert streq.tag == "streq"
        assert streq[0].text == "&RUN_GSI;"
        assert streq[1].text == "YES"

    @mark.parametrize(
        "config",
        [
            ("streq", {"left": "&RUN_GSI;", "right": "YES"}),
            ("strneq", {"left": "&RUN_GSI;", "right": "YES"}),
        ],
    )
    def test_rocoto__RocotoXML__add_task_dependency_strequality(self, config, instance, root):
        errors = schema_validator("rocoto", "$defs", "dependency")
        tag, config = config
        assert not errors({tag: config})
        instance._add_task_dependency_strequality(e=root, config=config, tag=tag)
        element = root[0]
        assert tag == element.tag
        for idx, val in enumerate(config.values()):
            assert element[idx].text == val

    def test_rocoto__RocotoXML__add_task_dependency_taskdep(self, instance, root):
        config = {"taskdep": {"attrs": {"task": "foo"}}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        child = dependency[0]
        assert child.tag == "taskdep"
        assert child.get("task") == "foo"

    def test_rocoto__RocotoXML__add_task_dependency_taskvalid(self, instance, root):
        config = {"taskvalid": {"attrs": {"task": "foo"}}}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        taskvalid = dependency[0]
        assert taskvalid.tag == "taskvalid"
        assert taskvalid.get("task") == "foo"

    @mark.parametrize(
        "value",
        [
            "202301031200",
            202301031200,
            {"cyclestr": {"value": "@Y@m@d@H", "attrs": {"offset": "06:00:00"}}},
        ],
    )
    def test_rocoto__RocotoXML__add_task_dependency_timedep(self, instance, root, value):
        config = {"timedep": value}
        errors = schema_validator("rocoto", "$defs", "dependency")
        assert not errors(config)
        instance._add_task_dependency(e=root, config=config)
        dependency = root[0]
        assert dependency.tag == "dependency"
        child = dependency[0]
        assert child.tag == "timedep"
        if isinstance(value, dict):
            assert child.xpath("cyclestr")[0].text == value["cyclestr"]["value"]
        else:
            assert child.text == str(value)

    def test_rocoto__RocotoXML__add_task_envar(self, instance, root):
        instance._add_task_envar(root, "foo", "bar")
        envar = root[0]
        name, value = envar
        assert name.tag == "name"
        assert name.text == "foo"
        assert value.tag == "value"
        assert value.text == "bar"

    def test_rocoto__RocotoXML__add_task_envar__compound(self, instance, root):
        instance._add_task_envar(root, "foo", {"cyclestr": {"value": "bar_@Y"}})
        envar = root[0]
        name, value = envar
        child = value[0]
        assert name.tag == "name"
        assert name.text == "foo"
        assert value.tag == "value"
        assert value.text is None
        assert child.text == "bar_@Y"

    def test_rocoto__RocotoXML__add_task_envar__no_value(self, instance, root):
        instance._add_task_envar(root, "foo", None)
        envar = root[0]
        assert len(envar) == 1
        assert envar[0].tag == "name"
        assert envar[0].text == "foo"

    def test_rocoto__RocotoXML__add_task_rewind(self, instance, root):
        config = {
            "rb_foo": {"command": "puts 1"},
            "sh": {"attrs": {"shell": "/bin/bash"}, "command": "rm -f /some/file"},
        }
        errors = schema_validator("rocoto", "$defs", "task", "properties", "rewind")
        assert not errors(config)
        instance._add_task_rewind(e=root, config=config)
        rewind = root[0]
        assert rewind.tag == "rewind"
        rb, sh = rewind
        assert rb.tag == "rb"
        assert rb.get("name") == "foo"
        assert rb.text == "puts 1"
        assert sh.tag == "sh"
        assert sh.get("shell") == "/bin/bash"
        assert sh.text == "rm -f /some/file"

    def test_rocoto__RocotoXML__add_workflow(self, instance):
        config = {
            "rocoto": {
                "attrs": {"realtime": True, "scheduler": "slurm"},
                "cycledef": [],
                "log": {"attrs": {"verbosity": 10}, "value": "1"},
                "tasks": {
                    "task_foo": {
                        "command": "echo hello",
                        "cores": 1,
                        "walltime": "00:01:00",
                    },
                },
            }
        }
        errors = schema_validator("rocoto")
        assert not errors(config)
        with patch.multiple(
            instance, _add_workflow_cycledef=D, _add_workflow_log=D, _add_workflow_tasks=D
        ) as mocks:
            instance._add_workflow(config=config)
        workflow = instance._root
        assert workflow.tag == "workflow"
        assert workflow.get("realtime") == "True"
        assert workflow.get("scheduler") == "slurm"
        mocks["_add_workflow_cycledef"].assert_called_once_with(workflow, [])
        mocks["_add_workflow_log"].assert_called_once_with(workflow, config["rocoto"])
        mocks["_add_workflow_tasks"].assert_called_once_with(workflow, config["rocoto"]["tasks"])

    def test_rocoto__RocotoXML__add_workflow_cycledef(self, instance, root):
        config: list[dict] = [
            {"attrs": {"group": "g1"}, "spec": "t1"},
            {"attrs": {"group": "g2"}, "spec": "t2"},
        ]
        errors = schema_validator("rocoto", "$defs")
        assert not errors({"cycledef": config})
        instance._add_workflow_cycledef(e=root, config=config)
        for i, item in enumerate(config):
            assert root[i].get("group") == item["attrs"]["group"]
            assert root[i].tag == "cycledef"
            assert root[i].text == item["spec"]

    def test_rocoto__RocotoXML__add_workflow_log__basic(self, instance, root):
        val = "/path/to/logfile"
        instance._add_workflow_log(e=root, config={"log": {"value": val}})
        log = root[0]
        assert log.tag == "log"
        assert log.text == val

    def test_rocoto__RocotoXML__add_workflow_log__cyclestr(self, instance, root):
        val = "/path/to/logfile-@Y@m@d@H"
        instance._add_workflow_log(e=root, config={"log": {"value": {"cyclestr": {"value": val}}}})
        log = root[0]
        assert log.tag == "log"
        assert log.xpath("cyclestr")[0].text == val

    def test_rocoto__RocotoXML__add_workflow_log__verbosity(self, instance, root):
        val = "10"
        config = {"log": {"attrs": {"verbosity": 10}, "value": {"cyclestr": {"value": val}}}}
        instance._add_workflow_log(e=root, config=config)
        log = root[0]
        assert log.attrib["verbosity"] == "10"

    def test_rocoto__RocotoXML__add_workflow_tasks(self, instance, root):
        config = {"metatask_foo": "1", "task_bar": "2"}
        with patch.multiple(instance, _add_metatask=D, _add_task=D) as mocks:
            instance._add_workflow_tasks(e=root, config=config)
        mocks["_add_metatask"].assert_called_once_with(root, "1", "foo")
        mocks["_add_task"].assert_called_once_with(root, "2", "bar")

    def test_rocoto__RocotoXML__doctype__entities(self, instance):
        assert '<!ENTITY ACCOUNT "myaccount">' in instance._doctype
        assert '<!ENTITY FOO "test.log">' in instance._doctype

    def test_rocoto__RocotoXML__doctype__entities_none(self, instance):
        del instance._config["rocoto"]["entities"]
        assert instance._doctype is None

    def test_rocoto__RocotoXML__insert_doctype(self, instance):
        with patch.object(rocoto._RocotoXML, "_doctype", new_callable=PropertyMock) as _doctype:
            _doctype.return_value = "bar"
            assert instance._insert_doctype("foo\nbaz\n") == "foo\nbar\nbaz\n"

    def test_rocoto__RocotoXML__insert_doctype__none(self, instance):
        with patch.object(rocoto._RocotoXML, "_doctype", new_callable=PropertyMock) as _doctype:
            _doctype.return_value = None
            assert instance._insert_doctype("foo\nbaz\n") == "foo\nbaz\n"

    def test_rocoto__RocotoXML__set_and_render_jobname(self, instance):
        config = {"join": "{{jobname}}.log"}
        cfg = instance._set_and_render_jobname(config, "foo")
        assert cfg["join"] == "foo.log"
        assert cfg["jobname"] == "foo"

    def test_rocoto__RocotoXML__set_attrs(self, instance, root):
        config = {"attrs": {"foo": "1", "bar": "2"}}
        instance._set_attrs(e=root, config=config)
        assert root.get("foo") == "1"
        assert root.get("bar") == "2"

    def test_rocoto__RocotoXML__tag_name(self, instance):
        assert instance._tag_name("foo") == ("foo", "")
        assert instance._tag_name("foo_bar") == ("foo", "bar")
        assert instance._tag_name("foo_bar_baz") == ("foo", "bar_baz")
