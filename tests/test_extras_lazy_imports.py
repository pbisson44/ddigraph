"""Validate the optional-extras split documented in ``pyproject.toml``.

Step J of the simplification plan moved ``rdflib``, ``gremlinpython``,
``networkx``, ``pandas``, ``openpyxl``, and ``sdmx1`` from the core
runtime ``dependencies`` array into named extras
(``[rdf]``, ``[gremlin]``, ``[networkx]``, ``[pandas]``, ``[sdmx]``).
For that split to actually shrink the base install footprint, no module
under ``src/ddigraph/`` may import any of those packages at the top
level: a stray ``import rdflib`` would silently re-introduce the
dependency.

These tests pin the invariant. They run regardless of whether the
optional packages happen to be installed in the test environment.
"""

from __future__ import annotations

import ast
import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parent.parent / "src" / "ddigraph"

# Packages that must never be imported at module top level by any file
# under ``src/ddigraph/``. Lazy imports inside functions / methods are
# allowed -- detected by walking only the module-level ``Import`` and
# ``ImportFrom`` nodes.
_OPTIONAL_DEPS = frozenset(
    {
        "rdflib",
        "gremlin_python",
        "networkx",
        "pandas",
        "openpyxl",
        "sdmx1",
        "sdmx",
        # Not a dependency at all: a base install does not have ``xmlschema``,
        # so importing it from ``src/`` would break ``pip install ddigraph``
        # just as surely as importing ``rdflib`` would.
        "xmlschema",
        "pyshacl",
        # The ``[api]`` extra. ``ddigraph.server`` imports these inside
        # ``create_app`` and ``run``; ``python_multipart`` was ``multipart``
        # before 0.0.13.
        "fastapi",
        "starlette",
        "uvicorn",
        "python_multipart",
        "multipart",
        # The ``[arrow]`` extra: ``export --format arrow`` imports it.
        "pyarrow",
        # The ``[oxigraph]`` extra: ``ddigraph.lens.oxigraph`` imports it.
        "pyoxigraph",
        # The separate ``ddigraph-core`` distribution: ``engine="rust"`` imports it.
        "ddigraph_core",
        # The ``[sandbox]`` extra: ``ddigraph.sandbox.parse`` imports it.
        "wasmtime",
        # The ``[postgres]`` and ``[duckdb]`` extras, for the SQL lens.
        "psycopg",
        "duckdb",
        # The ``[match]`` extra: ``ddigraph.match`` imports it.
        "splink",
        # Not an extra: PyYAML is in ``[dev]``, for the build scripts that
        # write and read the metamodel; the runtime reads generated tables.
        "yaml",
    }
)


def _module_level_imports(path: Path) -> set[str]:
    """Return every package name imported at module top level in ``path``."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.add(node.module.split(".")[0])
    return names


@pytest.mark.parametrize(
    "path",
    sorted(_SRC.rglob("*.py")),
    ids=lambda path: str(path.relative_to(_SRC.parent)),
)
def test_no_top_level_optional_dep_imports(path: Path) -> None:
    """No ``src/ddigraph/`` module top-level-imports an optional extra.

    A failure means a module gained a hard dependency that
    ``pip install ddigraph`` (without extras) cannot satisfy. Either
    push the import down inside a function so it stays lazy, or update
    ``pyproject.toml`` to promote the package back into the core
    ``dependencies`` array.
    """
    leaked = _module_level_imports(path) & _OPTIONAL_DEPS
    assert not leaked, (
        f"{path.relative_to(_SRC.parent)} top-level imports optional extras: {sorted(leaked)}"
    )


def test_top_level_package_exposes_crud_entry_points() -> None:
    """``import ddigraph`` must expose the documented CRUD entry points.

    Combined with ``test_no_top_level_optional_dep_imports`` above this
    proves the base install can drive the 90% workflow without any
    optional extra. We do not re-import to avoid polluting other tests'
    cached module objects; a clean-process check belongs in a separate
    end-to-end harness.
    """
    ddigraph = importlib.import_module("ddigraph")
    for attr in ("load", "aload", "detect", "bootstrap", "LoadResult"):
        assert hasattr(ddigraph, attr), f"ddigraph.{attr} missing from public API"


#: Imports every lens module with the extras blocked, then makes each lens.
_WITHOUT_EXTRAS = """
import importlib, sys
for library in ("rdflib", "networkx", "pandas", "pyoxigraph"):
    sys.modules[library] = None
from ddigraph.ir.model import GraphChunk
from ddigraph.lens.memory import MemoryLens
assert MemoryLens().write([GraphChunk()], dataset_id="a").nodes == 0
for module, made in {
    "ddigraph.lens.networkx": "NetworkXLens",
    "ddigraph.lens.pandas": "PandasLens",
    "ddigraph.lens.rdf": "RDFLens",
    "ddigraph.lens.oxigraph": "OxigraphLens",
}.items():
    lens = getattr(importlib.import_module(module), made)
    try:
        lens()
    except ImportError:
        continue
    raise AssertionError(f"{made} was made without its extra")
import ddigraph.conform
print("ok")
"""


def test_lens_modules_import_without_their_extras() -> None:
    """A lens module imports from a base install; only making its lens needs the extra."""
    done = subprocess.run(
        [sys.executable, "-c", _WITHOUT_EXTRAS],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(_SRC.parent)},
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


#: A dry-run load of DDI XML with rdflib blocked: only an RDF file needs it.
_LOAD_WITHOUT_RDFLIB = """
import sys
sys.modules["rdflib"] = None
import ddigraph
from ddigraph.config import Settings
settings = Settings(neo4j_uri="bolt://127.0.0.1:1")
print(ddigraph.load(sys.argv[1], dry_run=True, settings=settings).nodes_written)
"""


def test_a_ddi_xml_load_needs_no_rdflib() -> None:
    fixture = _SRC.parent.parent / "tests" / "fixtures" / "fragment_instance.xml"
    done = subprocess.run(
        [sys.executable, "-c", _LOAD_WITHOUT_RDFLIB, str(fixture)],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(_SRC.parent)},
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "7"


#: The package, its CLI and the offline commands, with neo4j, pyoxigraph, yaml, the Rust
#: engine and wasmtime blocked; nor do they import the sandbox.
_NO_DRIVER = """
import sys
for library in ("neo4j", "pyoxigraph", "yaml", "ddigraph_core", "wasmtime"):
    sys.modules[library] = None
import ddigraph
from ddigraph import cli
cli.main(["detect", sys.argv[1]])
print(ddigraph.iter_graph(sys.argv[1]) is not None)
assert "ddigraph.sandbox" not in sys.modules
"""


def test_the_package_and_its_offline_commands_load_no_driver_store_or_yaml() -> None:
    """Importing the driver takes most of the CLI's start-up; only a database command needs it.

    Nor does any of them need Oxigraph (an extra), PyYAML (a build tool), the
    Rust engine (``engine="rust"``) or wasmtime (``ddigraph.sandbox``).
    """
    fixture = _SRC.parent.parent / "tests" / "fixtures" / "fragment_instance.xml"
    done = subprocess.run(
        [sys.executable, "-c", _NO_DRIVER, str(fixture)],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(_SRC.parent)},
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[-1] == "True"
