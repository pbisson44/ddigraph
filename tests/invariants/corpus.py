"""What every invariant runs over: the DDI fixtures and generated documents.

Each module in ``tests/invariants`` checks one invariant on every file in
``tests/fixtures/*.xml`` and on documents :mod:`ddigraph.testing` draws.
A generated run takes the ``ci`` profile (``tests/conftest.py``) by default;
its deep twin is marked ``slow`` and takes the loaded profile, so
``HYPOTHESIS_PROFILE=deep pytest -m slow tests/invariants`` runs each one
deeply.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import pytest
from hypothesis import HealthCheck, settings, strategies as st

from ddigraph import ir, testing
from ddigraph.ir.model import GraphChunk, ParseReport

if TYPE_CHECKING:
    from neo4j import Driver

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures"
FIXTURES = sorted(FIXTURE_DIR.glob("*.xml"))

#: Parametrize a test over every fixture, by its file name.
fixtures = pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)

#: The URI of the live Neo4j the live invariants empty, if any.
LIVE_URI = os.environ.get("DOCS_NEO4J_URI")

#: Skip a ``live`` test unless ``DOCS_NEO4J_URI`` names a Neo4j it may empty.
needs_neo4j = pytest.mark.skipif(
    not LIVE_URI, reason="set DOCS_NEO4J_URI to a Neo4j 5 server it may empty"
)

# Each takes no deadline: a document can take longer to draw and read than it allows.
#: The ``ci`` profile, whatever profile is loaded.
CI = settings(
    settings.get_profile("ci"), deadline=None, suppress_health_check=[HealthCheck.too_slow]
)
#: The loaded profile: ``deep`` under ``HYPOTHESIS_PROFILE=deep``.
DEEP = settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])

#: The two runs of a generated check: ``ci`` by default, and the deep one, marked slow.
PROFILES = pytest.mark.parametrize(
    "profile",
    [pytest.param(CI, id="ci"), pytest.param(DEEP, id="deep", marks=pytest.mark.slow)],
)


class Document(NamedTuple):
    """A generated document.

    Attributes:
        flavor: ``codebook``, ``lifecycle`` or ``cdi``.
        text: The XML.
    """

    flavor: str
    text: str


#: A document of any flavor.
documents = st.one_of(
    testing.codebooks().map(lambda text: Document("codebook", text)),
    testing.fragment_instances().map(lambda text: Document("lifecycle", text)),
    testing.cdi_wrappers().map(lambda text: Document("cdi", text)),
)


@contextmanager
def written(*texts: str) -> Iterator[list[Path]]:
    """Write each text to a file of its own, named ``a.xml``, ``b.xml`` and so on.

    Yields:
        The paths, in order; the files go when the block ends.
    """
    with tempfile.TemporaryDirectory() as folder:
        paths = [Path(folder) / f"{chr(ord('a') + at)}.xml" for at in range(len(texts))]
        for path, text in zip(paths, texts, strict=True):
            path.write_text(text, encoding="utf-8")
        yield paths


@contextmanager
def live_driver() -> Iterator[Driver]:
    """Connect to the server ``DOCS_NEO4J_URI`` names, with only the Neo4j lens's schema.

    ``DOCS_NEO4J_AUTH`` gives ``user/password`` (default ``neo4j/password``).

    Yields:
        A driver; every constraint and index not named ``ddigraph_*`` is gone.
    """
    from neo4j import GraphDatabase

    from ddigraph.graph.bootstrap import bootstrap_schema

    assert LIVE_URI, "set DOCS_NEO4J_URI"
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with GraphDatabase.driver(LIVE_URI, auth=(user, password)) as driver:
        bootstrap_schema(driver, drop_legacy=True)
        yield driver


def emptied(driver: Driver) -> Driver:
    """Delete every node in the database, and return the driver."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    return driver


def flavor_of(path: Path) -> str:
    """Return a DDI file's flavor, as the provenance of its Dataset node gives it."""
    chunks = ir.parse(path, dataset_id=path.stem)
    provenance = next(iter(chunks)).nodes[0].provenance
    assert provenance is not None
    return provenance.flavor


def agree(a: list[GraphChunk], b: list[GraphChunk]) -> bool:
    """Return whether two streams give each real node they share one label and properties.

    When they do not, which file was written last decides the node: the
    last write sets its properties (rule 3 of :mod:`ddigraph.lens.memory`).
    """
    first = {node.key: node for chunk in a for node in chunk.nodes if node.unresolved is None}
    return all(
        (node.label, node.properties) == (first[node.key].label, first[node.key].properties)
        for chunk in b
        for node in chunk.nodes
        if node.key in first and node.unresolved is None
    )


def read(
    path: Path, *, chunk_size: int = 200, resolve: ir.Resolve = "exact"
) -> tuple[list[GraphChunk], ParseReport]:
    """Read a file's stream and report, with its stem as the dataset ID.

    Args:
        path: The DDI file.
        chunk_size: Nodes per chunk.
        resolve: How versioned references are resolved.

    Returns:
        The chunks, and the report the frontend filled in.
    """
    report = ParseReport()
    chunks = list(
        ir.parse(path, dataset_id=path.stem, chunk_size=chunk_size, resolve=resolve, report=report)
    )
    return chunks, report


__all__ = [
    "CI",
    "DEEP",
    "FIXTURES",
    "FIXTURE_DIR",
    "LIVE_URI",
    "PROFILES",
    "Document",
    "agree",
    "documents",
    "emptied",
    "fixtures",
    "flavor_of",
    "live_driver",
    "needs_neo4j",
    "read",
    "written",
]
