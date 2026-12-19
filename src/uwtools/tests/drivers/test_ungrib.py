"""
Ungrib driver tests.
"""

import re
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import f90nml  # type: ignore[import-untyped]
from pytest import fixture, mark, raises

from uwtools.drivers import ungrib
from uwtools.drivers.ungrib import Ungrib
from uwtools.exceptions import UWConfigError

# Fixtures


@fixture
def config(tmp_path):
    return {
        "ungrib": {
            "execution": {
                "batchargs": {
                    "cores": 1,
                    "walltime": "00:01:00",
                },
                "executable": str(tmp_path / "ungrib.exe"),
            },
            "gribfiles": [
                str(tmp_path / "rap.t00z.wrfnatf00.grib2"),
                str(tmp_path / "rap.t00z.wrfnatf03.grib2"),
                str(tmp_path / "rap.t00z.wrfnatf06.grib2"),
            ],
            "rundir": str(tmp_path),
            "start": "2025-07-31T00:00:00",
            "step": "06:00:00",
            "stop": "2025-07-31T12:00:00",
            "vtable": str(tmp_path / "Vtable.GFS"),
        },
        "platform": {
            "account": "me",
            "scheduler": "slurm",
        },
    }


@fixture
def driverobj(config):
    return Ungrib(config=config, batch=True)


# Tests


def test_Ungrib_driver_name(driverobj):
    assert driverobj.driver_name() == Ungrib.driver_name() == "ungrib"


def test_Ungrib_gribfiles(driverobj):
    files = [Path(p) for p in driverobj._config["gribfiles"]]
    for file in files:
        file.touch()
    links = [driverobj.rundir / f"GRIBFILE.{ungrib._ext(i)}" for i in range(len(files))]
    assert not any(link.exists() for link in links)
    driverobj.gribfiles()
    assert all(link.is_symlink() for link in links)


@mark.parametrize("single_cycle", [False, True])
def test_Ungrib_namelist_file(config, single_cycle):
    if single_cycle:
        config["ungrib"]["cycle"] = config["ungrib"].pop("start")
        for key in ("step", "stop"):
            del config["ungrib"][key]
    driverobj = Ungrib(config=config, batch=True)
    dst = driverobj.rundir / "namelist.wps"
    assert not dst.is_file()
    driverobj.namelist_file()
    assert dst.is_file()
    nml = f90nml.read(dst)
    assert isinstance(nml, f90nml.Namelist)
    assert nml["share"]["interval_seconds"] == (3600 if single_cycle else 21600)
    assert nml["share"]["start_date"] == "2025-07-31_00:00:00"
    assert nml["share"]["end_date"] == (
        "2025-07-31_00:00:00" if single_cycle else "2025-07-31_12:00:00"
    )


@mark.parametrize("single_cycle", [False, True])
def test_Ungrib_output(config, single_cycle):
    if single_cycle:
        config["ungrib"]["cycle"] = config["ungrib"].pop("start")
        for key in ("step", "stop"):
            del config["ungrib"][key]
    driverobj = Ungrib(config=config, batch=True)
    times = (
        ("2025-07-31_00",) if single_cycle else ("2025-07-31_00", "2025-07-31_06", "2025-07-31_12")
    )
    assert driverobj.output["paths"] == [driverobj.rundir / f"FILE:{x}" for x in times]


def test_Ungrib_output__stop_precedes_start(driverobj):
    start = "2025-07-31T12:00:00"
    stop = "2025-07-31T00:00:00"
    driverobj._config.update(start=start, step=1, stop=stop)
    with raises(UWConfigError) as e:
        _ = driverobj.output
    assert str(e.value) == f"Value 'stop' ({stop}) precedes 'start' ({start})"


@mark.parametrize(
    ("step", "hms"),
    [
        ("00:00:01", "12:00:00"),
        ("00:00:90", "12:00:00"),
        ("00:01", "12:00"),
        ("00:120", "12"),
        ("00:90", "12:00"),
        ("01:01", "12:00"),
        ("01:01:01", "12:00:00"),
        ("1", "12"),
        (1, "12"),
        (timedelta(hours=1), "12"),
        (timedelta(hours=1, minutes=1), "12:00"),
        (timedelta(hours=1, minutes=1, seconds=1), "12:00:00"),
        (timedelta(minutes=1), "12:00"),
        (timedelta(seconds=1), "12:00:00"),
    ],
)
def test_Ungrib_output__variable_step_resolution(driverobj, hms, step):
    ts = "2025-07-31T12:00:00"
    driverobj._config.update(start=ts, step=step, stop=ts)
    assert driverobj.output["paths"] == [driverobj.rundir / f"FILE:2025-07-31_{hms}"]


def test_Ungrib_provisioned_rundir(driverobj, ready_task):
    with patch.multiple(
        driverobj,
        gribfiles=ready_task,
        namelist_file=ready_task,
        runscript=ready_task,
        vtable=ready_task,
    ):
        assert driverobj.provisioned_rundir().ready


def test_Ungrib_taskname(driverobj):
    assert driverobj.taskname("foo") == "ungrib foo"


def test_Ungrib_vtable(driverobj):
    src = driverobj.rundir / "Vtable.GFS.in"
    src.touch()
    driverobj._config["vtable"] = src
    dst = driverobj.rundir / "Vtable"
    assert not dst.is_symlink()
    driverobj.vtable()
    assert dst.is_symlink()


def test_Ungrib__gribfile(driverobj):
    src = driverobj.rundir / "GRIBFILE.AAA.in"
    src.touch()
    dst = driverobj.rundir / "GRIBFILE.AAA"
    assert not dst.is_symlink()
    driverobj._gribfile(src, dst)
    assert dst.is_symlink()


@mark.parametrize(
    ("val", "seconds"),
    [
        ("00:00:90", 90),
        ("00:120", 7200),
        ("00:90", 5400),
        ("06", 21600),
        ("06:00", 21600),
        ("06:00:00", 21600),
        ("6", 21600),
        (6, 21600),
        (timedelta(hours=6), 21600),
    ],
)
def test_Ungrib__step(driverobj, seconds, val):
    driverobj._config["step"] = val
    assert driverobj._step == timedelta(seconds=seconds)


@mark.parametrize("val", [-6, 0, timedelta(hours=-1), timedelta(microseconds=-1)])
def test_Ungrib__step__bad(driverobj, val):
    driverobj._config["step"] = val
    with raises(UWConfigError) as e:
        _ = driverobj._step
    assert re.match(r"Value for 'step' .* must be positive", str(e.value))


def test_Ungrib__step__cycle(config):
    config["ungrib"]["cycle"] = config["ungrib"].pop("start")
    for key in ("step", "stop"):
        del config["ungrib"][key]
    driverobj = Ungrib(config=config, batch=True)
    assert driverobj._step == timedelta(hours=1)


@mark.parametrize(
    "val",
    [
        timedelta(hours=1, microseconds=1),
        timedelta(microseconds=1),
        timedelta(seconds=0.5),
        timedelta(seconds=1.5),
    ],
)
def test_Ungrib__step__fractional_seconds(driverobj, val):
    driverobj._config["step"] = val
    with raises(UWConfigError) as e:
        _ = driverobj._step
    assert str(e.value) == "Value for 'step' (%s) must be a whole number of seconds" % val


def test__ext():
    assert ungrib._ext(0) == "AAA"
    assert ungrib._ext(1) == "AAB"
    assert ungrib._ext(2) == "AAC"
    assert ungrib._ext(26) == "ABA"
    assert ungrib._ext(29) == "ABD"
