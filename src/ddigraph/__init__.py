"""ddigraph - DDI to Knowledge Graph transformation toolkit.

This package transforms DDI (Data Documentation Initiative) XML
metadata into a Neo4j knowledge graph, reads and writes RDF, and writes to
NetworkX, pandas and Gremlin through :mod:`ddigraph.backends`. Any DDI
flavor can also be streamed as the canonical graph IR
(:mod:`ddigraph.ir.model`) through :func:`ddigraph.iter_graph`, which is
how you drive a store this package does not ship a lens for; the lenses in
:mod:`ddigraph.lens` and the modules in :mod:`ddigraph.backends` are worked
examples.
The high-level entry points are:

* :func:`ddigraph.load` -- sync load of a DDI file into a Neo4j target.
* :func:`ddigraph.aload` -- async equivalent of ``load``.
* :func:`ddigraph.detect` -- identify the DDI flavor (codebook,
  lifecycle, cdi) of a file without loading.
* :func:`ddigraph.bootstrap` -- create the indexes/constraints DDI
  ingestion needs.
* :func:`ddigraph.export` -- write a DDI file out as RDF, JSON or CSV.
  Needs no database.
* :func:`ddigraph.iter_graph` -- stream any DDI flavor as IR
  :class:`ddigraph.GraphChunk` values (:class:`ddigraph.ir.model.GraphChunk`),
  for building your own consumer.
* :func:`ddigraph.preview` -- summarise a DDI file's graph shape as
  text, Mermaid or a self-contained HTML page. Needs no database.

Typical usage::

    import ddigraph

    ddigraph.bootstrap(target="bolt://localhost:7687")
    result = ddigraph.load("survey.xml", target="bolt://localhost:7687")
    print(result.nodes_written, "nodes,", result.relationships_written, "relationships")

When ``target`` is omitted, connection details come from the env-driven
:class:`~ddigraph.config.Settings` model (``DDIGRAPH_NEO4J_URI``,
``DDIGRAPH_NEO4J_USER``, ``DDIGRAPH_NEO4J_PASSWORD``).

The public API surface ships in two tiers:

* **Supported** -- ``load``, ``aload``, ``detect``, ``bootstrap``,
  ``abootstrap``, ``export``, ``iter_graph``, ``preview``,
  ``LoadResult``, ``ExportResult``, ``GraphChunk``, ``Settings``,
  ``__version__``.
  These names follow semantic versioning across minor releases.
* **Power-user** -- ``FlavorName``, ``detect_ddi_format``.
  Importable from ``ddigraph`` for fine-grained control, but they
  carry no stability guarantee across minor releases. Pin a version
  if you depend on them.
"""

from importlib.metadata import PackageNotFoundError, version
from typing import TYPE_CHECKING, Any

from ddigraph.config import Settings
from ddigraph.exporter import ExportResult, export
from ddigraph.graph.view import iter_graph
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import GraphChunk
from ddigraph.previewer import preview

if TYPE_CHECKING:
    from ddigraph.api import (
        FlavorName,
        LoadResult,
        abootstrap,
        aload,
        bootstrap,
        detect,
        load,
    )

#: The names :mod:`ddigraph.api` gives, imported on first use: it loads the
#: Neo4j driver, which a command that needs no database should not wait for.
_API_NAMES = frozenset(
    {"FlavorName", "LoadResult", "abootstrap", "aload", "bootstrap", "detect", "load"}
)


def __getattr__(name: str) -> Any:
    """Import the :mod:`ddigraph.api` names on first use."""
    if name in _API_NAMES:
        from ddigraph import api

        return getattr(api, name)
    raise AttributeError(f"module 'ddigraph' has no attribute {name!r}")


try:
    __version__ = version("ddigraph")
except PackageNotFoundError:
    # Running from a source tree that was never installed. Deliberately not
    # a real release number: a hard-coded fallback silently goes stale (it
    # sat at "0.4.0" through three patch releases), and a version that
    # cannot be trusted should look untrustworthy.
    __version__ = "0.0.0.dev0"

# Intentionally split into two tiers (supported / power-user) with a
# blank-line break instead of alphabetised; see the module docstring.
__all__ = [  # noqa: RUF022 (tier ordering is intentional)
    # Supported public API -- the 90 % case, semver-stable across
    # minor releases. See the module docstring for details.
    "ExportResult",
    "GraphChunk",
    "LoadResult",
    "Settings",
    "__version__",
    "abootstrap",
    "aload",
    "bootstrap",
    "detect",
    "export",
    "iter_graph",
    "load",
    "preview",
    # Power-user surface. Importable from ``ddigraph`` but carries no
    # stability guarantee across minor releases.
    "FlavorName",
    "detect_ddi_format",
]
