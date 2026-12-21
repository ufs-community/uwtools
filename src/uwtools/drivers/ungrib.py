"""
A driver for the ungrib component.
"""

from __future__ import annotations

from datetime import timedelta
from functools import cached_property
from pathlib import Path

from iotaa import Asset, collection, task

from uwtools.config.formats.nml import NMLConfig
from uwtools.drivers.driver import DriverTimeInvariant
from uwtools.drivers.support import set_driver_docstring
from uwtools.exceptions import UWConfigError
from uwtools.strings import STR
from uwtools.utils.tasks import file
from uwtools.utils.time import to_datetime, to_iso8601, to_timedelta


class Ungrib(DriverTimeInvariant):
    """
    A driver for ungrib.
    """

    PREFIX = "FILE"

    # Workflow tasks

    @collection
    def gribfiles(self):
        """
        Symlinks to all the GRIB files.
        """
        yield self.taskname("GRIB files")
        files = [Path(p) for p in self.config["gribfiles"]]
        yield [
            self._gribfile(src, self.rundir / f"GRIBFILE.{_ext(i)}") for i, src in enumerate(files)
        ]

    @task
    def namelist_file(self):
        """
        The namelist file.
        """
        fmttime = lambda key: to_datetime(
            self.config[STR.cycle] if STR.cycle in self.config else self.config[key]
        ).strftime("%Y-%m-%d_%H:00:00")
        d = {
            "update_values": {
                "share": {
                    "end_date": fmttime(STR.stop),
                    "interval_seconds": int(self._step.total_seconds()),
                    "max_dom": 1,
                    "start_date": fmttime(STR.start),
                    "wrf_core": "ARW",
                },
                "ungrib": {
                    "out_format": "WPS",
                    "prefix": self.PREFIX,
                },
            }
        }
        path = self.rundir / "namelist.wps"
        yield self.taskname(str(path))
        yield Asset(path, path.is_file)
        yield None
        self.create_user_updated_config(
            config_class=NMLConfig,
            config_values=d,
            path=path,
        )

    @collection
    def provisioned_rundir(self):
        """
        Run directory provisioned with all required content.
        """
        yield self.taskname("provisioned run directory")
        yield [
            self.gribfiles(),
            self.namelist_file(),
            self.runscript(),
            self.vtable(),
        ]

    @task
    def vtable(self):
        """
        A symlink to the Vtable file.
        """
        path = self.rundir / "Vtable"
        yield self.taskname(str(path))
        yield Asset(path, path.is_symlink)
        infile = Path(self.config["vtable"])
        yield file(path=infile)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(Path(self.config["vtable"]))

    # Public helper methods

    @classmethod
    def driver_name(cls) -> str:
        """
        The name of this driver.
        """
        return STR.ungrib

    @property
    def output(self) -> dict[str, list[Path]]:
        """
        Returns a description of the file(s) created when this component runs.
        """
        keys = (STR.cycle, STR.cycle) if STR.cycle in self.config else (STR.start, STR.stop)
        bounds: list[str] = [self.config[x] for x in keys]
        start, stop = map(to_datetime, bounds)
        if stop < start:
            msg = "Value 'stop' (%s) precedes 'start' (%s)" % tuple(map(to_iso8601, [stop, start]))
            raise UWConfigError(msg)
        current = start
        paths = []
        s = int(self._step.total_seconds())
        fmt = "%Y-%m-%d_%H" + (":%M:%S" if s % 60 != 0 else ":%M" if s % 3600 != 0 else "")
        while current <= stop:
            fn = "%s:%s" % (self.PREFIX, current.strftime(fmt))
            paths.append(self.rundir / fn)
            current += timedelta(seconds=s)
        return {"paths": paths}

    # Private helper methods

    @task
    def _gribfile(self, infile: Path, link: Path):
        """
        A symlink to an input GRIB file.

        :param link: Link name.
        :param infile: File to link.
        """
        yield self.taskname(str(link))
        yield Asset(link, link.is_symlink)
        yield file(path=infile)
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(infile)

    @cached_property
    def _step(self) -> timedelta:
        if STR.cycle in self.config:
            return timedelta(hours=1)
        td = to_timedelta(self.config[STR.step])
        if td <= timedelta(0):
            raise UWConfigError("Value for 'step' (%s) must be positive" % td)
        if td.microseconds:
            raise UWConfigError("Value for 'step' (%s) must be a whole number of seconds" % td)
        return td


def _ext(n: int) -> str:
    """
    Return a 3-letter representation of the given integer.

    :param n: The integer to convert to a string representation.
    """
    b = 26
    return "{:A>3}".format(("" if n < b else _ext(n // b)) + chr(65 + n % b))[-3:]


set_driver_docstring(Ungrib)
