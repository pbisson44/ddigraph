"""Write the graph to any Apache TinkerPop (Gremlin) server.

>>> from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
>>> from gremlin_python.process.anonymous_traversal import traversal
>>> from ddigraph.backends.gremlin import write_gremlin
>>> connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")  # doctest: +SKIP
>>> g = traversal().with_(connection)  # doctest: +SKIP
>>> write_gremlin(g, "survey.xml")  # doctest: +SKIP

It writes an IR stream (:mod:`ddigraph.ir.model`); there is no reader.

* **A vertex** is found by its ``key`` property, and created, with the
  node's label, only if absent. It carries ``identity`` (the text form,
  :func:`ddigraph.urn.text`), ``unresolved_reason`` on a stub, and each
  property: a :class:`~ddigraph.ir.model.Text` ``p`` as ``p`` and
  ``p_lang``. A stub never changes a vertex that exists; a real node fills
  a stub in place and drops its ``unresolved_reason``, but keeps the label
  the vertex was created with, since a TinkerPop vertex has one label for
  good.
* **An edge** is found by its two ends, its type and its ``ordinal`` (on an
  ordered edge only), and created only if absent. It carries
  ``resolution`` and its properties.
* **A membership** is an ``IN_DATASET`` edge from each node to the Dataset
  vertex, carrying ``source``, ``flavor`` and ``line``, as in Neo4j.

So loading a file twice changes nothing. Writes are batched -- one request
per ``batch_size`` vertices or edges -- because a round trip per element
dominates load time on a remote server. Two choices keep it portable across
TinkerGraph, JanusGraph, Neptune and Cosmos DB:

* **Reserved names.** ``label`` means the element label to some providers
  (Cosmos DB rejects it as a property key), and most DDI nodes have a
  ``label`` property: it is written as ``ddi_label`` (and ``ddi_label_lang``).
* **Lists** are joined with ``|``, as in the CSV export. Provider support
  for multi-properties varies too much to rely on.

Look a vertex up the way the writer does: ``g.V().has("key", key)``. On a
large graph, index ``key`` first -- how depends on the provider.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ddigraph import urn
from ddigraph.backends import GraphSource, flatten, graph_chunks
from ddigraph.ir.model import Node, Provenance, Relationship, Text, Value
from ddigraph.lens.memory import DATASET_LABEL, MEMBERSHIP_TYPE
from ddigraph.logging import get_logger

if TYPE_CHECKING:
    from collections.abc import Mapping

    from gremlin_python.process.graph_traversal import GraphTraversal, GraphTraversalSource

logger = get_logger(__name__)

#: The vertex property the writer looks vertices up by.
KEY_PROPERTY = "key"

#: Property names some providers reserve, and what they are written as.
RESERVED: dict[str, str] = {"label": "ddi_label"}


@dataclass(slots=True)
class GremlinResult:
    """Summary of one :func:`write_gremlin` call.

    Attributes:
        nodes: Vertices upserted, stubs included.
        relationships: Edges of the stream upserted.
        memberships: ``IN_DATASET`` edges upserted.
        skipped: Edges and memberships not written because an end was missing.
    """

    nodes: int = 0
    relationships: int = 0
    memberships: int = 0
    skipped: int = 0


def _columns(properties: Mapping[str, Value]) -> Iterator[tuple[str, object]]:
    """Yield each property as the Gremlin properties it is written as."""
    for name, value in properties.items():
        column = RESERVED.get(name, name)
        if isinstance(value, Text):
            yield column, value.value
            if value.lang is not None:
                yield f"{column}_lang", value.lang
        else:
            yield column, flatten(value)


def _vertex(node: Node, cardinality: Any) -> GraphTraversal:
    """An anonymous traversal that upserts one vertex and emits it."""
    from gremlin_python.process.graph_traversal import __

    created = __.add_v(node.label).property(KEY_PROPERTY, node.key)
    if node.unresolved is not None:
        created = created.property("identity", urn.text(node.identity)).property(
            "unresolved_reason", node.unresolved
        )
        return __.V().has(KEY_PROPERTY, node.key).fold().coalesce(__.unfold(), created)
    traversal = __.V().has(KEY_PROPERTY, node.key).fold().coalesce(__.unfold(), created)
    traversal = traversal.side_effect(__.properties("unresolved_reason").drop())
    for name, value in [("identity", urn.text(node.identity)), *_columns(node.properties)]:
        traversal = (
            traversal.property(cardinality, name, value)
            if cardinality is not None
            else traversal.property(name, value)
        )
    return traversal


def _edge(
    type_: str, start: str, end: str, ordinal: int | None, properties: Mapping[str, object]
) -> GraphTraversal:
    """An anonymous traversal that upserts one edge, or emits nothing.

    Nothing comes out when an end is missing, which is how
    :func:`write_gremlin` counts the edges it could not write.
    """
    from gremlin_python.process.graph_traversal import __

    found = __.in_e(type_).where(__.out_v().as_("start"))
    created = __.add_e(type_).from_("start")
    if ordinal is None:
        found = found.has_not("ordinal")
    else:
        found = found.has("ordinal", ordinal)
        created = created.property("ordinal", ordinal)
    traversal = (
        __.V()
        .has(KEY_PROPERTY, start)
        .as_("start")
        .V()
        .has(KEY_PROPERTY, end)
        .coalesce(found, created)
    )
    for name, value in properties.items():
        traversal = traversal.property(name, value)
    return traversal


def _relationship(rel: Relationship) -> GraphTraversal:
    """An anonymous traversal that upserts one relationship of the stream."""
    properties = dict(_columns(rel.properties))
    if rel.resolution is not None:
        properties["resolution"] = rel.resolution
    return _edge(rel.type, rel.start, rel.end, rel.ordinal, properties)


def _membership(key: str, provenance: Provenance, dataset: str) -> GraphTraversal:
    """An anonymous traversal that upserts a node's ``IN_DATASET`` edge to the Dataset vertex."""
    properties: dict[str, object] = {"source": provenance.source, "flavor": provenance.flavor}
    if provenance.line is not None:
        properties["line"] = provenance.line
    return _edge(MEMBERSHIP_TYPE, key, dataset, None, properties)


def _submit(g: GraphTraversalSource, branches: list[GraphTraversal]) -> int:
    """Run upserts as one request and return how many emitted a result.

    Each branch is wrapped in ``union`` from a single injected traverser, so
    a branch that finds nothing -- an edge with a missing end -- cannot stop
    the branches after it, as it would in a plain chain.
    """
    return len(g.inject(0).union(*(branch.constant(1) for branch in branches)).to_list())


def write_gremlin(
    g: GraphTraversalSource,
    source: GraphSource,
    *,
    batch_size: int = 50,
    cardinality: str | None = "single",
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    huge_tree: bool = False,
) -> GremlinResult:
    """Upsert a DDI or RDF source into a Gremlin server.

    Args:
        g: A traversal source bound to a remote connection.
        source: A DDI XML path, an RDF path, or an IR stream.
        batch_size: Vertices or edges per request.
        cardinality: ``"single"`` replaces a property's value on reload; pass
            ``None`` for a provider that only supports the default (list)
            cardinality, at the cost of repeated values when reloading.
        flavor: Force a DDI flavor. DDI XML only.
        dataset_id: The dataset to read; for DDI XML it defaults to the file
            name.
        dataset_name: A readable name for the Dataset node. DDI XML only.
        chunk_size: Nodes per streamed chunk. DDI XML only.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``). DDI XML only.

    Returns:
        GremlinResult: How many vertices and edges were written or skipped.

    Raises:
        ImportError: If ``gremlinpython`` is not installed.
        ValueError: If ``batch_size`` is not positive, or a node other than
            the Dataset node has no provenance.
    """
    try:
        from gremlin_python.process.traversal import Cardinality
    except ImportError as exc:
        raise ImportError(
            "The Gremlin backend needs gremlinpython, which is optional. "
            'Install it with: pip install "ddigraph[gremlin]"'
        ) from exc
    if batch_size < 1:
        raise ValueError(f"batch_size must be positive, got {batch_size}")

    card = getattr(Cardinality, cardinality) if cardinality is not None else None
    result = GremlinResult()

    def edges(branches: list[GraphTraversal]) -> int:
        written = 0
        for at in range(0, len(branches), batch_size):
            batch = branches[at : at + batch_size]
            done = _submit(g, batch)
            written += done
            result.skipped += len(batch) - done
        return written

    # Edges wait until every vertex is in: a vertex still in an unsent
    # batch would leave an edge to it nothing to join.
    relationships: list[GraphTraversal] = []
    members: list[tuple[str, Provenance]] = []
    dataset: str | None = None
    pending: list[Node] = []
    for chunk in graph_chunks(
        source,
        flavor=flavor,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        huge_tree=huge_tree,
    ):
        relationships.extend(_relationship(rel) for rel in chunk.relationships)
        for node in chunk.nodes:
            if node.label == DATASET_LABEL:
                dataset = node.key
            elif node.provenance is None:
                raise ValueError(f"{node.label} {node.key}: a node needs its provenance")
            else:
                members.append((node.key, node.provenance))
        pending.extend(chunk.nodes)
        while len(pending) >= batch_size:
            batch, pending = pending[:batch_size], pending[batch_size:]
            result.nodes += _submit(g, [_vertex(node, card) for node in batch])
    if pending:
        result.nodes += _submit(g, [_vertex(node, card) for node in pending])

    result.relationships = edges(relationships)
    if dataset is not None:
        result.memberships = edges([_membership(*member, dataset) for member in members])

    if result.skipped:
        logger.warning(
            "Skipped edges whose end vertex was missing", extra={"skipped": result.skipped}
        )
    logger.info(
        "Wrote to Gremlin",
        extra={
            "nodes": result.nodes,
            "relationships": result.relationships,
            "memberships": result.memberships,
        },
    )
    return result


__all__ = ["KEY_PROPERTY", "RESERVED", "GremlinResult", "write_gremlin"]
