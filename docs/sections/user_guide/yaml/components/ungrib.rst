.. _ungrib_yaml:

ungrib
======

Structured YAML to run the WRF preprocessing component ``ungrib`` (part of :wps:`WPS <>`) is validated by JSON Schema and requires the ``ungrib:`` block, described below. If ``ungrib`` is to be run via a batch system, the ``platform:`` block, described :ref:`here <platform_yaml>`, is also required.

Here is a prototype UW YAML ``ungrib:`` block, explained in detail below:

.. highlight:: yaml
.. literalinclude:: /shared/drivers/ungrib.yaml

UW YAML for the ``ungrib:`` Block
---------------------------------

Specify either ``cycle:`` for a single validtime or all three of ``start:``, ``step:``, and ``stop:`` for a range of validtimes. These options are mutually exclusive: ``cycle:`` cannot be combined with any of ``start:``, ``step:``, or ``stop:``.

For example, to process a single cycle, replace the ``start:``, ``step:``, and ``stop:`` entries in the prototype above with:

.. code-block:: yaml

   cycle: 2025-07-31T00:00:00

cycle:
^^^^^^

The single validtime to process as an ISO8601 timestamp. This value sets both ``start_date`` and ``end_date`` in ``namelist.wps``. The driver sets ``interval_seconds`` to ``3600`` because `Ungrib requires a positive interval <https://github.com/wrf-model/WPS/blob/master/ungrib/src/read_namelist.F>`_, even when the starting and ending times are identical. This whole-hour interval produces output filenames of the form ``FILE:YYYY-MM-DD_HH``. Required unless ``start:``, ``step:``, and ``stop:`` are specified.

execution:
^^^^^^^^^^

See :ref:`this page <execution_yaml>` for details.

gribfiles:
^^^^^^^^^^

A list of paths to the GRIB-formatted files to be processed by ``ungrib``. 

rundir:
^^^^^^^

The path to the run directory.

start:
^^^^^^

The validtime of the initial element of ``gribfiles`` as an ISO8601 timestamp. Required unless ``cycle:`` is specified.

step:
^^^^^

The positive interval between successive elements of ``gribfiles`` as integer hours or as a string of the form ``hours[:minutes[:seconds]]``, where the ``hours``, ``minutes``, and ``seconds`` components are (possibly zero-padded) integers. Required unless ``cycle:`` is specified.

The interval must be a whole number of seconds. Output filename precision follows the total interval: whole-hour intervals produce ``FILE:YYYY-MM-DD_HH``, whole-minute intervals that are not whole hours produce ``FILE:YYYY-MM-DD_HH:MM``, and all other intervals produce ``FILE:YYYY-MM-DD_HH:MM:SS``.

stop:
^^^^^

The validtime of the final element of ``gribfiles`` as an ISO8601 timestamp. Required unless ``cycle:`` is specified.

vtable:
^^^^^^^

The path to the correct variable table for the file to be processed by ``ungrib``.
