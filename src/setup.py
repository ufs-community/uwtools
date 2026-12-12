"""
Basic setuptools configuration.

See https://setuptools.pypa.io/en/latest/userguide/quickstart.html#basic-use for information on
this standard setuptools file.

Here it is used 1. By conda-build to install the uwtools files into the package tree; 2. By "make
devshell" to perform an "editable" install into the conda development environment, such that source
files in the clone are live-linked into the conda environment so that they can be executed in a
context where all build/run/test dependency packages are available; and 3. By pip users to install
the local package along with its dependencies from PyPI.
"""

import json
import os
import re
import warnings
from pathlib import Path

from setuptools import find_packages, setup

# Suppress a setuptools warning about the package directory in the working directory potentially
# shadowing the installed package: Here, they are one and the same.

warnings.filterwarnings("ignore", message="Editable installation")

# Suppress a setuptools warning about __pycache__ directories, which are not packages and should not
# be distributed.

warnings.filterwarnings("ignore", message=r"Package '.*\.__pycache__' is absent")

# Collect package metadata.

recipe = Path(os.environ.get("RECIPE_DIR", "../recipe"))
metasrc = recipe / "meta.json"
meta = json.loads(metasrc.read_text())
name_conda = meta["name"]
name_dist = os.environ.get("PYPI_PROJECT_NAME", name_conda)
name_py = name_conda.replace("-", "_")
readme = Path(__file__).resolve().parent.parent / "README.md"

# Define basic setup configuration.

kwargs = {
    "description": "Tools for configuring and executing weather workflows.",
    "entry_points": {"console_scripts": ["uw = %s.cli:main" % name_py]},
    "include_package_data": True,
    "name": name_dist,
    "packages": find_packages(exclude=["%s.tests" % name_py], include=[name_py, "%s.*" % name_py]),
    "version": meta["version"],
}

if readme.is_file():
    kwargs["long_description"] = readme.read_text()
    kwargs["long_description_content_type"] = "text/markdown"
elif os.environ.get("PYPI_PROJECT_NAME"):
    msg = "Required README not found: %s" % readme
    raise FileNotFoundError(msg)

# Define dependency packages for non-devshell installs.

do_not_install = ["ecflow", "python"]

if not os.environ.get("CONDEV_SHELL"):
    kwargs["install_requires"] = [
        pkg.replace(" ==", "==")
        for pkg in meta["packages"]["run"]
        if not any(re.match(rf"^{x} .*$", pkg) for x in do_not_install)
    ]

# Install.

setup(**kwargs)
