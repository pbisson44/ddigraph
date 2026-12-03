"""The NetworkX lens: the IR as a ``networkx.MultiDiGraph``.

>>> from ddigraph import ir
>>> from ddigraph.lens.networkx import NetworkXLens
>>> lens = NetworkXLens()  # doctest: +SKIP
>>> lens.write(ir.parse("survey.xml"), dataset_id="survey")  # doctest: +SKIP
>>> lens.graph.nodes[key]["node_labels"]  # doctest: +SKIP

A node's id is its key, and an edge's key is ``(type, ordinal)``, so two
relationships of one type between the same nodes are two edges only when
their ordinals differ. Node attributes:

* ``node_labels`` -- the node's type labels, a sorted list with one per
  flavor that holds it, as in Neo4j (``label`` is a DDI property). Most
  nodes have one; a DDI-L Category that a CDI file also holds, by its URN,
  is ``["CDICategory", "Category"]``, and each dataset reads it with the
  label of its flavor;
* ``identity`` -- the identity's text form (:func:`ddigraph.urn.text`);
* ``unresolved_reason`` -- on a stub only;
* each owned property, a ``text`` property ``p`` as ``p`` and ``p_lang``
  (absent when the text has no language);
* ``memberships`` -- dataset ID -> :class:`~ddigraph.ir.model.Provenance`,
  on every node but the Dataset node, which keeps its own ``provenance``.

Edge attributes are ``resolution`` (absent when None) and the owned
properties. The lens follows the rules in :mod:`ddigraph.lens.memory`. An
attribute it does not own, such as one a user adds, is never changed.
``networkx`` comes with the ``networkx`` extra and is imported only when a
lens is made.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator
from typing import TYPE_CHECKING, Any

from ddigraph.ir.model import GraphChunk, Node, Relationship
from ddigraph.lens.memory import (
    DATASET_LABEL,
    LensBase,
    chunked,
    node_from_columns,
    put_node_columns,
    put_relationship_columns,
    relationship_from_columns,
)
from ddigraph.schema._generated.model import RELATIONSHIPS, Property

if TYPE_CHECKING:
    import networkx as nx

#: The node attributes the lens keeps beside the properties.
SYSTEM_ATTRIBUTES = ("node_labels", "identity", "unresolved_reason", "memberships", "provenance")

#: The relationship types of the spec.
_TYPES = frozenset(spec.type for spec in RELATIONSHIPS)


def _is_edge_key(key: object) -> bool:
    """Return whether an edge key is one the lens writes: ``(type, ordinal)`` of the spec."""
    if not (isinstance(key, tuple) and len(key) == 2):
        return False
    type_, ordinal = key
    return type_ in _TYPES and (ordinal is None or type(ordinal) is int)


class NetworkXLens(LensBase):
    """A lens over a ``networkx.MultiDiGraph``.

    The graph may hold nodes and edges the lens did not write, such as a
    user's. :meth:`read` and :meth:`purge` skip a node without
    ``node_labels`` and an edge whose key is not the ``(type, ordinal)`` of
    a relationship type of the spec. Purging a node removes its edges, a
    user's included, as ``networkx`` does.

    Attributes:
        graph: The graph, keyed as the module docstring says.
    """

    def __init__(self, graph: nx.MultiDiGraph | None = None) -> None:
        """Wrap a graph.

        Args:
            graph: The graph to write to and read from; a new, empty one
                when None.

        Raises:
            ImportError: If ``networkx`` is not installed.
        """
        if graph is None:
            import networkx

            graph = networkx.MultiDiGraph()
        self.graph = graph

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read one dataset, or everything, as an IR stream.

        Args:
            dataset_id: The dataset to read; None reads everything.

        Yields:
            The chunks.
        """
        nodes = []
        for key, attributes in self.graph.nodes(data=True):
            if "node_labels" not in attributes:
                continue
            if DATASET_LABEL in attributes["node_labels"]:
                if dataset_id in (None, attributes.get("dataset_id")):
                    nodes.append(node_from_columns(key, attributes, attributes["provenance"]))
                continue
            held = attributes["memberships"]
            dataset = min(held) if dataset_id is None else dataset_id
            if dataset in held:
                nodes.append(node_from_columns(key, attributes, held[dataset]))
        keys = {node.key for node in nodes}
        relationships = [
            relationship_from_columns((start, edge[0], end, edge[1]), attributes)
            for start, end, edge, attributes in self.graph.edges(keys=True, data=True)
            if start in keys and end in keys and _is_edge_key(edge)
        ]
        yield from chunked(nodes, relationships)

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds.

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted.
        """
        gone = []
        for key, attributes in self.graph.nodes(data=True):
            if "node_labels" not in attributes:
                continue
            if DATASET_LABEL in attributes["node_labels"]:
                if attributes.get("dataset_id") == dataset_id:
                    gone.append(key)
                continue
            held = attributes["memberships"]
            if held.pop(dataset_id, None) is not None and not held:
                gone.append(key)
        self.graph.remove_nodes_from(gone)
        return len(gone)

    def _stored(self, key: str) -> bool:
        return key in self.graph

    def _held(self, node: Node, dataset_id: str) -> tuple[Collection[str], list[str]]:
        attributes = self.graph.nodes[node.key] if node.key in self.graph else {}
        held = attributes.get("memberships", {})
        flavors = [provenance.flavor for at, provenance in held.items() if at != dataset_id]
        return attributes.get("node_labels", ()), flavors

    def _put_node(self, node: Node, owned: dict[str, Property], dataset_id: str) -> None:
        _labels, flavors = self._held(node, dataset_id)
        if node.key not in self.graph:
            self.graph.add_node(node.key)
        attributes: dict[str, Any] = self.graph.nodes[node.key]
        put_node_columns(attributes, node, owned, flavors)
        if node.label == DATASET_LABEL:
            attributes["provenance"] = node.provenance
        else:
            attributes.setdefault("memberships", {})[dataset_id] = node.provenance

    def _put_relationship(self, rel: Relationship, owned: dict[str, Property]) -> None:
        key = (rel.type, rel.ordinal)
        if not self.graph.has_edge(rel.start, rel.end, key):
            self.graph.add_edge(rel.start, rel.end, key=key)
        put_relationship_columns(self.graph.edges[rel.start, rel.end, key], rel, owned)


__all__ = ["SYSTEM_ATTRIBUTES", "NetworkXLens"]
