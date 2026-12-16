.. _ecflow_workflows:

ecFlow Workflows
================

:ecflow:`ecFlow<>` is a workflow manager developed by `ECMWF <https://www.ecmwf.int/>`_ and popular in the meteorological community. It defines workflows as suites of tasks with dependencies, resource requirements, and scheduling logic. ecFlow uses a suite definition file (e.g. ``suite.def``) to describe the workflow, and ``ecf`` scripts to carry out individual tasks.

The ``uw ecflow`` tool defines a UW YAML language that can be easily manipulated like any other key-value configuration file and translated into the artifacts required by ecFlow: a suite definition file and, optionally, a set of ``ecf`` scripts.

Top-Level Structure
-------------------

UW YAML for ecFlow nests under a top-level ``ecflow`` key, and the suite definition under a ``suitedef`` child:

.. code-block:: yaml

   ecflow:
     suitedef:
       ...

Suite-Definition Root Level Keys
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The following keys may appear at the top of the suite definition, directly under ``ecflow.suitedef``:

.. code-block:: yaml

   ecflow:
     suitedef:
       extern:
         - /other_suite/family/task
       scheduler: slurm
       suite_forecast:
         ...
       suites_example:
         ...
       vars:
         ECF_HOME: /path/to/ecf
         ACCOUNT: myproject

``extern:``

An optional list of external node paths to declare in the suite definition. Useful for triggering tasks across suites.

``scheduler:``

The batch scheduler to target when generating ``ecf`` scripts. Supported values are ``slurm``, ``pbs``, and ``lsf``. When set, scheduler directives defined under ``batchargs:`` in a ``task_<name>`` block are automatically added to generated ``ecf`` scripts. Omit this key if scripts are not needed or if no batch directives are required.

``suite_<name>:``

A suite definition. The portion of the key following ``suite_`` becomes the suite name in ecFlow. For example, ``suite_forecast`` creates a suite named ``forecast``. See `Suite and Node Structure`_ for the contents of a suite.

``suites_<name>:``

An expand block for generating multiple suites from a parameterized template. See `Expand Blocks`_.

.. _ecflow_suite_level_vars:

``vars:``

A mapping of variable name/value pairs set as ecFlow edit variables at the workflow (``Defs``) level. These become globally accessible within the suite.

Variables beginning with ``ECF_`` are reserved by ecFlow and a defined set are supported: :ecflow:`suite definition variables<ug/user_manual/ecflow_variables/ecflow_suite_definition_variables.html>`, and :ecflow:`generated variables<ug/user_manual/ecflow_variables/generated_variables.html>`. Values for the latter are automatically supplied by the ecFlow server for use in ``ecf`` scripts, but can be overridden by users in a suite-definition file. Apart from the supported set, variables starting with ``ECF_`` are not permitted.

See the :ecflow:`ecFlow documentation<ug/user_manual/ecflow_variables/index.html>` for more information on available variables and their meanings.

.. _suite_and_node_structure:

Suite and Node Structure
------------------------

Suites, families, and tasks are defined as nested YAML blocks. Keys are prefixed with ``suite_``, ``family_``, or ``task_`` to indicate their type; the remainder of the key is used as the node name.

.. literalinclude:: /sections/user_guide/cli/tools/ecflow/workflow.yaml
   :language: yaml

This example defines a suite ``workflow`` containing a family ``data_prep`` with tasks ``fetch`` and ``process``, and a top-level task ``run_model``.

  .. include:: /shared/ecflow_task_naming.rst

Node Attributes
^^^^^^^^^^^^^^^

The following attributes may be set on suite, family, or task nodes, at any level in the config hierarchy:

``complete:``

A string expression that, when true, marks a node complete without running it (see :ecflow:`ecflow.Complete <python_api/reference/Complete.html>`). Only one ``complete:`` is allowed per node. As with ``trigger:``, node references are relative to the node's parent. For example, to stop a polling task once the task that uses its data has completed:

.. code-block:: yaml

   family_acquire:
     complete: prep == complete
     task_wait:
       events: [data]
       cron: ["00:00 23:55 00:05"]
   task_prep:
     trigger: acquire/wait:data

Basing ``complete:`` on the polling task's own event would not work here: each ``cron`` requeue clears the event.

``defstatus:``

Sets the default status of a node (see :ecflow:`ecflow.DState <python_api/reference/DState.html>`). Accepted values are ``complete``, ``suspended``, ``aborted``, ``queued``, ``submitted``, ``active``, and ``unknown``. For example:

.. code-block:: yaml

   task_get_obs:
     defstatus: complete

``events:``

A list of named events attached to a node (see :ecflow:`ecflow.Event <python_api/reference/Event.html>`). Each item may be a string (event name) or a two-element list ``[number, name]``. For example:

.. code-block:: yaml

   task_get_obs:
     events:
       - obs_ready
       - [2, model_ready]

``inlimits:``

A list of limits that a node consumes (see :ecflow:`ecflow.InLimit <python_api/reference/InLimit.html>`). Each item may be a one-, two-, or three-element list ``[limit_name]``, ``[limit_path, limit_name]``, or ``[limit_path, limit_name, tokens]``. For example:

.. code-block:: yaml

   task_run_model:
     inlimits:
       - [/forecast, max_jobs]

``labels:``

A list of label name/value pairs on a node (see :ecflow:`ecflow.Label <python_api/reference/Label.html>`). Each item is a two-element list ``[name, value]``. For example:

.. code-block:: yaml

   task_run_model:
     labels:
       - [progress, "0%"]

``late:``

Defines late notification thresholds for a node (see :ecflow:`ecflow.Late <python_api/reference/Late.html>`). Accepts ``submitted``, ``active``, and ``complete`` as keys, each with a time value. For example:

.. code-block:: yaml

   task_run_model:
     late:
       active: "02:00:00"
       submitted: "00:05:00"

``limits:``

A list of limits defined on a suite or family (see :ecflow:`ecflow.Limit <python_api/reference/Limit.html>`). Each item is a two-element list ``[name, max_count]``. For example:

.. code-block:: yaml

   suite_forecast:
     limits:
       - [max_jobs, 4]

``meters:``

A list of meters on a node (see :ecflow:`ecflow.Meter <python_api/reference/Meter.html>`). Each item is a three- or four-element list ``[name, min, max]`` or ``[name, min, max, threshold]``. For example:

.. code-block:: yaml

   task_run_model:
     meters:
       - [progress, 0, 100]

``trigger:``

A string expression defining the conditions under which a node may run (see :ecflow:`ecflow.Trigger <python_api/reference/Trigger.html>`). Only one ``trigger:`` is allowed per node. For example:

.. code-block:: yaml

   task_run_model:
     trigger: /forecast/prep/get_obs == complete

``vars:``

A mapping of variable name/value pairs to set as ecFlow edit variables on the node (see :ecflow:`ecflow.Variable <python_api/reference/Variable.html>`). For example:

.. code-block:: yaml

   task_run_model:
     vars:
       MEMBER: "001"

See :ref:`this section <ecflow_suite_level_vars>` for more information on ``ECF_`` and other variables that can be set on nodes to override those set at the suite level.

Scheduling Attributes
^^^^^^^^^^^^^^^^^^^^^^

The following time- and calendar-based attributes control when nodes run. Except where noted, each may be set on suite, family, or task nodes. The ``time:``, ``today:``, ``date:``, ``day:``, and ``cron:`` attributes each take a list of values, so a node may carry several of each.

``autoarchive:``

Automatically archives a completed (or idle) suite or family to disk to reduce checkpoint size (see :ecflow:`ecflow.Autoarchive <python_api/reference/Autoarchive.html>`). Specify exactly one of ``days:`` (an integer) or ``time:`` (an ``HH:MM`` string, optionally prefixed with ``+`` for a time relative to node state). The optional ``relative:`` (boolean, for the ``time:`` form) and ``idle:`` (boolean; when true, also archive queued or aborted nodes) flags default to ``false``. For example:

.. code-block:: yaml

   family_cycle:
     autoarchive:
       days: 2

``autocancel:``

Automatically deletes a node some time after it completes (see :ecflow:`ecflow.Autocancel <python_api/reference/Autocancel.html>`). Specify exactly one of ``days:`` (an integer) or ``time:`` (an ``HH:MM`` string, optionally prefixed with ``+`` for a time relative to completion). The optional ``relative:`` (boolean, for the ``time:`` form) flag defaults to ``false``. For example:

.. code-block:: yaml

   task_cleanup:
     autocancel:
       days: 3

``clock:``

Sets the suite clock (see :ecflow:`ecflow.Clock <python_api/reference/Clock.html>`). **Only valid on a suite.** Accepts ``real`` (the clock follows real time) or ``hybrid`` (the suite date does not advance). For example:

.. code-block:: yaml

   suite_rtaigfs:
     clock: real

``cron:``

A repeating time dependency (see :ecflow:`ecflow.Cron <python_api/reference/Cron.html>`). Each entry is either an ecFlow time string (e.g. ``14:00``, or a ``start end increment`` series) or a mapping with a required ``time:`` plus optional ``days_of_week:`` (integers 0-6, Sunday-Saturday), ``days_of_month:`` (integers 1-31), and ``months:`` (integers 1-12). For example:

.. code-block:: yaml

   task_housekeeping:
     cron:
       - time: "14:00"
         days_of_week: [1, 3, 5]

``date:``

A date dependency (see :ecflow:`ecflow.Date <python_api/reference/Date.html>`). Each value is a ``day.month.year`` string in which any field may be ``*`` to wildcard it (e.g. ``1.*.*`` for the first of every month). For example:

.. code-block:: yaml

   task_monthly:
     date:
       - "1.*.*"

``day:``

A day-of-week dependency (see :ecflow:`ecflow.Day <python_api/reference/Day.html>`). Each value is a lowercase weekday name (``monday`` through ``sunday``). For example:

.. code-block:: yaml

   task_weekly:
     day:
       - monday

``time:``

A time dependency that holds a node until the given wall-clock time (see :ecflow:`ecflow.Time <python_api/reference/Time.html>`). Each value is an ecFlow time string: a single ``HH:MM`` (optionally prefixed with ``+`` for a time relative to suite or repeated-node start), or a ``start end increment`` series. For example:

.. code-block:: yaml

   task_prep:
     time:
       - "03:45"

``today:``

Like ``time:``, but the dependency does not wrap to the following day (see :ecflow:`ecflow.Today <python_api/reference/Today.html>`). Accepts the same values as ``time:``. For example:

.. code-block:: yaml

   task_prep:
     today:
       - "09:30"

Repeat Attributes
^^^^^^^^^^^^^^^^^

Only one ``repeat_*:`` attribute is allowed per node. The available repeat types are:

``repeat_date:``

Repeats over a date range (see :ecflow:`ecflow.RepeatDate <python_api/reference/RepeatDate.html>`). Requires ``variable``, ``start``, and ``end``; ``step`` is optional (defaults to  ``1``). See :ref:`ecflow_date_values` for the accepted ``start`` and ``end`` values. For example:

.. code-block:: yaml

   suite_forecast:
     repeat_date:
       variable: YMD
       start: 2024-01-01
       end: 2024-01-31
       step: 1

``repeat_datelist:``

Repeats over an explicit list of dates (see :ecflow:`ecflow.RepeatDateList <python_api/reference/RepeatDateList.html>`). Requires ``variable`` and ``list``. See :ref:`ecflow_date_values` for the accepted ``list`` values. For example:

.. code-block:: yaml

   suite_forecast:
     repeat_datelist:
       variable: YMD
       list:
         - 2024-01-01
         - 2024-01-15
         - 2024-02-01

``repeat_datetime:``

Repeats over a datetime range (see :ecflow:`ecflow.RepeatDateTime <python_api/reference/RepeatDateTime.html>`). Requires ``variable``, ``start``, and ``end``. See :ref:`ecflow_date_values` for the accepted ``start`` and ``end`` values.

The ``step`` value is optional (defaults to ``24:00:00``), must be positive, and can be written either as

* A quoted ``hours:minutes:seconds`` string, where each part is a whole number of any size (e.g. ``"6:00:00"`` for 6 hours or ``"0:120:0"`` for 120 minutes)
* A :ref:`!timedelta <custom_yaml_tags>` value.

For example:

.. code-block:: yaml

   suite_forecast:
     repeat_datetime:
       variable: DT
       start: 2024-01-01T06:30:00
       end: 2024-01-31T00:00:00
       step: "36:00:00"            # quoted string
       #     !timedelta 36:00:00   # uwtools-tagged timedelta

``repeat_day:``

Repeats by day increment (see :ecflow:`ecflow.RepeatDay <python_api/reference/RepeatDay.html>`). Requires ``step``, the number of days between repeats. For example, to repeat every other day:

.. code-block:: yaml

   suite_forecast:
     repeat_day:
       step: 2

``repeat_enumerated:``

Repeats over an explicit list of strings (see :ecflow:`ecflow.RepeatEnumerated <python_api/reference/RepeatEnumerated.html>`). Requires ``variable`` and ``list``. Every item must be a string, so quote items that YAML would otherwise read as another type, e.g. ``"001"`` or ``"true"``:

.. code-block:: yaml

   family_ensemble:
     repeat_enumerated:
       variable: MEMBER
       list:
         - m01
         - m02
         - "003"

``repeat_int:``

Repeats over an integer range (see :ecflow:`ecflow.RepeatInteger <python_api/reference/RepeatInteger.html>`). Requires ``variable``, ``start``, and ``end``; ``step`` is optional (defaults to ``1``). For example, to repeat over forecast hours 0, 6, 12, ..., 120:

.. code-block:: yaml

   family_post:
     repeat_int:
       variable: FHR
       start: 0
       end: 120
       step: 6

``repeat_string:``

Repeats over an explicit list of strings (see :ecflow:`ecflow.RepeatString <python_api/reference/RepeatString.html>`). Requires ``variable`` and ``list``. As with ``repeat_enumerated:``, every item must be a string:

.. code-block:: yaml

   family_stages:
     repeat_string:
       variable: STAGE
       list:
         - prep
         - run
         - post

.. _ecflow_date_values:

Date and Datetime Values
^^^^^^^^^^^^^^^^^^^^^^^^

The ``start`` and ``end`` values of ``repeat_date:`` and ``repeat_datetime:``, and the ``list`` items of ``repeat_datelist:``, can be written in any of the following forms. A time may follow the date after either ``T`` or a space, and a value without a time means ``00:00:00``. All the values in each group below are equivalent:

.. code-block:: yaml

   # 2024-01-01 at 00:00:00
   - 2024-01-01                       # YAML date
   - 2024-01-01T00:00:00              # YAML datetime
   - !datetime 2024-01-01             # uwtools-tagged datetime
   - "2024-01-01"                     # quoted string

   # 2024-01-01 at 06:30:00
   - 2024-01-01T06:30:00              # YAML datetime
   - 2024-01-01 06:30:00              # YAML datetime, space-separated
   - !datetime 2024-01-01T06:30:00    # uwtools-tagged datetime
   - "2024-01-01T06:30:00"            # quoted string
   - "2024-01-01 06:30:00"            # quoted string, space-separated

Quoted strings must match one of the forms shown exactly, i.e. ``YYYY-MM-DD``, optionally followed by ``T`` or a space and ``HH:MM:SS``.

``repeat_datetime:`` requires whole-second precision. A YAML or ``!datetime`` value with a fractional second is rejected rather than rounded or truncated.

Only ``repeat_datetime:`` uses the time. ``repeat_date:`` and ``repeat_datelist:`` produce ``YYYYMMDD`` values in the generated suite definition, so their values must have no time or a time of ``00:00:00``. Any other time is an error.

Task Script Block
-----------------

Tasks are required to have a ``script:`` block that defines the ``ecf`` script to generate. The value of  ``script:`` may be

* A string specifying a path to an ``ecf`` script to be passed verbatim to ecFlow. The script can reference ecFlow ``%<VAR>%`` variables, which will be rendered by the server when converting the ``ecf`` script to a final job script, but must otherwise be complete. **Note** that this option is discouraged in most cases, as it will inhibit workflow portability and bypasses correctness checks supplied by ``uwtools``.

.. code-block:: yaml

   script: /path/to/script.sh

or

* A YAML mapping with the following required and optional keys:

``batchargs:``

Optional. Batch-scheduler directives to add to the ``ecf`` script. See :ref:`batchargs: <batchargs>` for more information.

``body:``

Required. Executable statements for the task. This may be a single command, including the path to a script to execute, or a multiline YAML string specifying a series of statements to execute in a bash shell.

.. code-block:: yaml

   script:
     body: |
       statement1
       statement2
       # etc.

``includes:``

Optional: Subkeys ``entry:`` and ``exit:`` specify sequences of files (typically with ``.h`` extensions) to include before and after the ``body`` statements, respectively, translated to ecFlow ``%include`` statements. By default, the ecFlow server looks for include under the directory specified by ``ecflow.server.vars.ECF_HOME`` in the config; this can be overridden by defining ``ecflow.server.vars.ECF_INCLUDE`` (see :ecflow:`here <glossary.html#term-ECF_INCLUDE>`). The include file ``server.h``, which exports several crucial environment variables, is created by ``uw ecflow server`` at startup time and is available for inclusion in application ``ecf`` files.

.. code-block:: yaml

   script:
     includes:
       entry:
       - server.h
       - prep.h
       exit:
       - post.h

In this example ``prep.h`` and ``post.h`` would need to be placed by the application in the ``ECF_HOME`` directory, or in a directory specified by ``ECF_INCLUDE``.

``manual:``

Optional. A brief description of the task's purpose, embedded in the ``ecf`` script's ``%manual`` section. The manual can, for example, be viewed in the :ecflow:`ecFlow GUI <ug/ecflow_ui/index.html#ecflow-ui>`.

Expand Blocks
-------------

The ``expand:`` mechanism generates multiple nodes from a parameterized template. It is used with the plural forms of node prefixes: ``suites_``, ``families_``, and ``tasks_``.

The ``expand:`` key under a node block defines one or more variables to expand on, and their lists of values. The other keys in the block are treated as a template, rendered once for each element in the value lists, with ``{{ ec.VARNAME }}`` placeholders substituted. This implies that, when using the ``uw ecflow`` tool, ``ec`` is a reserved top-level key and should not be explicitly defined in YAML.

.. code-block:: yaml

   ecflow:
     suite_ensemble:
       tasks_member_{{ ec.MEM }}:
         expand:
           MEM: ["01", "02", "03"]
         script:
           body: /path/to/run.sh
           manual: Run ensemble member {{ ec.MEM }}

This expands to three tasks named ``member_01``, ``member_02``, and ``member_03``.

Multiple value lists may be specified, provided they all have the same length:

.. code-block:: yaml

   tasks_member_{{ ec.MEM }}_{{ ec.LABEL }}:
     expand:
       MEM: ["01", "02"]
       LABEL: ["ctrl", "pert"]

This expands to two tasks, ``member_01_ctrl`` and ``member_02_pert``.

Configs are validated after expansion, so ``{{ ec.VARNAME }}`` placeholders may appear in any value, including format-checked values like ``repeat_datetime`` dates. Validation errors name the expanded node, e.g. ``family_slot_01``.

Server Configuration
--------------------

The ``uw ecflow server`` command reads configuration from an ``ecflow.server`` block:

.. code-block:: yaml

   ecflow:
     server:
       ECF_HOME: /path/to/run

All keys in the ``server:`` block are passed as environment variables to ``ecflow_server``. Only ``ECF_HOME`` is required. All supported variables, and values accepted by UW YAML for ecFlow, are described :ecflow:`in ecFlow documentation <glossary.html#term-ecflow_server>`. The lone exception is ``ECF_SSL``, which accepts values as described below.

``ECF_SSL``

Optionally controls SSL-based server security. Accepts a boolean or a certificate-filename prefix string:

* ``true``: The default when ``--insecure`` is not specified. Enable SSL using the default certificate triplet (``server.crt`` / ``server.key`` / ``dh2048.pem``) in ``$HOME/.ecflowrc/ssl``. If these do not exist, ``uw ecflow server`` will generate them.
* ``false``: Disable SSL. Equivalent to specifying ``--insecure``.
* A certificate-filename prefix string (e.g. ``myhost.8888``): Enable SSL using the specified certificate files. Files with the given prefix and the extensions ``.crt``, ``.key``, and ``.pem`` must exist under ``$HOME/.ecflowrc/ssl/``.

For example, to use a certificate-filename prefix when running on a static port:

.. code-block:: yaml

   ecflow:
     server:
       ECF_SSL: myhost.8888

The ``--port`` value passed to ``uw ecflow server`` must match the port in the prefix. The three files ``myhost.8888.crt``, ``myhost.8888.key``, and ``myhost.8888.pem`` must already exist in ``$HOME/.ecflowrc/ssl``; they are not auto-generated.

When ``--insecure`` is given to ``uw ecflow server``, SSL is disabled entirely regardless of the ``ECF_SSL`` setting.

Generated Artifacts
-------------------

``suite.def``

The ecFlow suite definition file, written to ``<output-path>/suite.def`` if ``--output-path`` is given, otherwise to ``stdout``.

``ecf`` scripts

One ``ecf`` script per task, written under the directory specified by ``--scripts-path``. Each script is nested under this directory in the same manner as it is in the suite definition. :ref:`This suite definition <suite_and_node_structure>` will create ``<scripts-path>/workflow/data_prep/fetch.ecf``, ``<scripts-path>/workflow/data_prep/process.ecf``, and ``<scripts-path>/workflow/run_model.ecf``. Scripts are only generated when ``--scripts-path`` is specified.

Demonstration Workflow
----------------------

:ref:`View or run a simple ecFlow demonstration workflow. <demonstration_workflow>`
