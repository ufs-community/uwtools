.. _custom_yaml_tags:

Custom Tags
===========

Tags are used to denote the type of a YAML node when converting to a Python object.

UW supports the use of standard YAML tags, denoted by `!!` as defined in the `YAML specification <https://yaml.org/>`_. Additionally, UW defines the following tags to support use cases not covered by standard tags, denoted by `!` and described in detail below. Where standard YAML tags are applied to their values immediately, application of UW YAML tags is delayed until after Jinja2 expressions in tagged values are realized.

Tags may be implicit:

.. code-block:: yaml

   boolean: true
   integer: 3
   float: 3.14

Or explicit:

.. code-block:: yaml

   boolean: !!bool "true"
   integer: !!int "3"
   float: !!float "3.14"

**NB** Values tagged with UW type-conversion tags (``!bool``, ``!datetime``, ``!dict``, ``!float``, ``!int``, ``!list``, and ``!timedelta``) must be strings. Use quotes as necessary to ensure that they are. Other custom tags have their own requirements, described below.

``!bool``
^^^^^^^^^

Converts the tagged node to a Python ``bool`` object. For example, given ``input.yaml``:

.. code-block:: yaml

   flag1: True
   flag2: !bool "{{ flag1 }}"
   flag3: !bool "0"

.. code-block:: text

   $ uw config realize -i input.yaml --output-format yaml
   flag1: True
   flag2: True
   flag3: False

``!datetime``
^^^^^^^^^^^^^

Converts the tagged node to a Python ``datetime`` object. For example, given ``input.yaml``:

.. code-block:: yaml

   date1: 2024-09-01
   date2: !datetime "{{ date1 }}"

.. code-block:: text

   $ uw config realize -i input.yaml --output-format yaml
   date1: 2024-09-01
   date2: 2024-09-01T00:00:00

The value provided to the tag must be in :python:`ISO 8601 format<datetime.html#datetime.datetime.fromisoformat>` to be interpreted correctly by the ``!datetime`` tag.

``!dict``
^^^^^^^^^

Converts the tagged node to a Python ``dict`` value. For example, given ``input.yaml``:

.. code-block:: yaml

   d1: {'k0': 0, 'k1': 1, 'k2': 2}
   d2: !dict "{ k0: 0, k1: 1, k2: 2 }"
   d3: !dict "{{ '{' }}{% for n in range(3) %} k{{ n }}:{{ n }},{% endfor %}{{ '}' }}"
   d4: !dict "[{% for n in range(3) %}[k{{ n }},{{ n }}],{% endfor %}]"

.. code-block:: text

   $ uw config realize -i input.yaml --output-format yaml
   d1: {'k0': 0, 'k1': 1, 'k2': 2}
   d2: {'k0': 0, 'k1': 1, 'k2': 2}
   d3: {'k0': 0, 'k1': 1, 'k2': 2}
   d4: {'k0': 0, 'k1': 1, 'k2': 2}

``!extend``
^^^^^^^^^^^

Extends an existing list in a base config with additional items. For example, given ``input.yaml``:

.. code-block:: yaml

   values:
   - 1
   - 2

and ``update.yaml``:

.. code-block:: yaml

   values: !extend
   - 3
   - 4

.. code-block:: text

   $ uw config realize -i input.yaml --update-file update.yaml
   values:
   - 1
   - 2
   - 3
   - 4

.. note::

   There are use cases where ``!extend`` is the ideal tool, but it also has significant limitations:

   * It must be applied to a literal YAML sequence.
   * It must be applied via a second, updating config, either via ``uw config realize`` with ``--update-file`` specified, as shown above, or via ``uw config compose``.
   * The value-to-extend in the base config must exist at the same key path as the value tagged ``!extend`` in the updating config.
   * The value-to-extend in the base config must be a literal YAML sequence; in particular, it cannot be a tagged Jinaj2 expression like ``!list '{{ x }}'`` that will only *eventually* be a extendable sequence.

.. tip::

   In light of these limitations, note that Jinja2 expressions combining and slicing Python ``list`` objects may address a larger set of use cases. They can be used within a single config, can reference values at arbitrary key paths, can prepend as well as append elements, can insert items at abitrary positions, and can even remove items. For example:

   .. code-block:: yaml
      :caption: a.yaml

      lo: [1, 2]
      hi: [7, 8]
      numbers: [3, 5, 6, 42]
      final: !list '{{ lo + numbers[:1] + [4] + numbers[1:3] + hi }}'

  .. code-block:: text

     $ uw config realize -i a.yaml --key-path final
     - 1
     - 2
     - 3
     - 4
     - 5
     - 6
     - 7
     - 8

``!float``
^^^^^^^^^^

Converts the tagged node to a Python ``float`` value. For example, given ``input.yaml``:

.. code-block:: yaml

   f2: !float "{{ 3.141 + 2.718 }}"

.. code-block:: text

   $ uw config realize -i input.yaml --output-format yaml
   f2: 5.859

``!glob``
^^^^^^^^^

Only for use in :ref:`File Blocks<files_yaml>`. See :ref:`Glob Support<files_yaml_glob_support>` for more information.

``!include``
^^^^^^^^^^^^

Load and parse the files specified in the tagged sequence value and insert their contents here. For example, given ``numbers.yaml``:

.. code-block:: yaml

   values: !include [constants.yaml]

and ``constants.yaml``:

.. code-block:: yaml

   e: 2.718
   pi: 3.141

.. code-block:: text

   $ uw config realize -i numbers.yaml --output-format yaml
   values:
     e: 2.718
     pi: 3.141

Values from files later in the sequence overwrite their predecessors, and full-value replacement, not structural merging, is performed. For example, given ``numbers.yaml``:

.. code-block:: yaml

   values: !include [e.yaml, pi.yaml]

``e.yaml``:

.. code-block:: yaml

   constants:
     e: 2.718

and ``pi.yaml``:

.. code-block:: yaml

   constants:
     pi: 3.141

.. code-block:: text

   $ uw config realize -i numbers.yaml --output-format yaml
   values:
     constants:
       pi: 3.141

``!int``
^^^^^^^^

Converts the tagged node to a Python ``int`` value. For example, given ``input.yaml``:

.. code-block:: yaml

   f1: 3
   f2: 11
   f3: !int "{{ (f1 + f2) * 10 }}"
   f4: !int '{{ leadtime.total_seconds() / 3600 }}'

.. code-block:: text

   $ uw config realize -i input.yaml --leadtime 6
   f1: 3
   f2: 11
   f3: 140
   f4: 6

``!list``
^^^^^^^^^

Converts the tagged node to a Python ``list`` value. For example, given ``input.yaml``:

.. code-block:: yaml

   l1: [1, 2, 3]
   l2: !list "[{% for n in range(3) %} a{{ n }},{% endfor %} ]"
   l3: !list "[ a0, a1, a2, ]"

.. code-block:: text

   $ uw config realize -i input.yaml --output-format yaml
   l1: [1, 2, 3]
   l2: ['a0', 'a1', 'a2']
   l3: ['a0', 'a1', 'a2']

``!remove``
^^^^^^^^^^^

Removes the tagged YAML key-value pair. For example, given ``input.yaml``:

.. code-block:: yaml

   e: 2.718
   pi: 3.141

and ``update.yaml``:

.. code-block:: yaml

   e: !remove

.. code-block:: text

   $ uw config realize -i input.yaml --update-file update.yaml --output-format yaml
   pi: 3.141

``!replace``
^^^^^^^^^^^^

Replaces a value in a base config with the tagged value, instead of merging the two. By default, when a config is updated, mappings are merged recursively: Keys present only in the base config are retained, and keys present in the updating config are added or overwrite their base-config counterparts. For example, given ``input.yaml``:

.. code-block:: yaml

   values:
     a: 1
     b: 2

and ``update.yaml``:

.. code-block:: yaml

   values:
     b: 3
     c: 4

.. code-block:: text

   $ uw config realize -i input.yaml --update-file update.yaml
   values:
     a: 1
     b: 3
     c: 4

When the updating mapping is tagged ``!replace``, the base-config mapping is discarded and the tagged mapping is used in its place. For example, given the same ``input.yaml`` and this ``update.yaml``:

.. code-block:: yaml

   values: !replace
     b: 3
     c: 4

.. code-block:: text

   $ uw config realize -i input.yaml --update-file update.yaml
   values:
     b: 3
     c: 4

.. note::

   * ``!replace`` may tag any kind of value: a mapping, a sequence, or a scalar.
   * It only has an effect when applied via a second, updating config, either via ``uw config realize`` with ``--update-file`` / ``-u`` specified, as shown above, or via ``uw config compose``. Elsewhere, the tag is ignored and the tagged value is used as-is.
   * The tag only changes behavior when both the base-config value and the tagged value are mappings. Otherwise, the result is the same as without the tag: The tagged value replaces any base-config value at the same key path, or is added if no such value exists. The tag may therefore be used defensively, when the kind of the value to be replaced is not known in advance.

``!timedelta``
^^^^^^^^^^^^^^

Converts the tagged node to a Python ``timedelta`` object. For example:


.. code-block:: yaml

   base: !datetime 2025-07-31T12:00:00
   offset: !timedelta 6
   cycle: !datetime "{{ base + offset }}"

.. code-block:: text

   $ uw config realize -i input.yaml --output-format yaml
   base: 2025-07-31T12:00:00
   offset: !timedelta '6:00:00'
   cycle: 2025-07-31T18:00:00

The value provided to the tag may be an integer number of hours, or a string of the form ``hours[:minutes[:seconds]]``, where the ``hours``, ``minutes``, and ``seconds`` components are (possibly zero-padded) integers.
