"""The pandas lens: the IR as three DataFrames.

>>> from ddigraph import ir
>>> from ddigraph.lens.pandas import PandasLens
>>> lens = PandasLens()  # doctest: +SKIP
>>> lens.write(ir.parse("survey.xml"), dataset_id="survey")  # doctest: +SKIP
>>> lens.nodes[lens.nodes.node_labels.map(lambda labels: "Variable" in labels)]  # doctest: +SKIP

* :attr:`PandasLens.nodes` -- one row per node: ``key``, ``node_labels``
  (a sorted list with one type label per flavor that holds the node, as in
  Neo4j; most nodes have one), ``identity`` (:func:`ddigraph.urn.text`),
  ``unresolved_reason`` (stubs only), the Dataset node's own provenance in
  ``source``, ``flavor`` and ``line``, then a column per owned property, a
  ``text`` property ``p`` as ``p`` and ``p_lang``.
* :attr:`PandasLens.memberships` -- one row per node and dataset that holds
  it: ``key``, ``dataset_id``, ``source``, ``flavor`` and ``line``.
* :attr:`PandasLens.relationships` -- one row per relationship: ``start``,
  ``type``, ``end``, ``ordinal``, ``resolution``, then a column per owned
  property.

Every column holds Python objects (``dtype=object``), so an integer column
with gaps stays integers, and ``None`` marks a missing value. Rows are
sorted by key. The lens follows the rules in :mod:`ddigraph.lens.memory`;
a column it does not own, such as one a user adds, is kept as it is. Each
write reads the frames and builds them again, and a write that raises
leaves them as they were. ``pandas`` comes with the ``pandas`` extra and is
imported only when a lens is made.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator
from typing import TYPE_CHECKING, Any

from ddigraph.ir.model import GraphChunk, Node, Provenance, Relationship
from ddigraph.lens import WriteResult
from ddigraph.lens.memory import (
    DATASET_LABEL,
    EdgeId,
    LensBase,
    chunked,
    edge_id,
    edge_order,
    node_from_columns,
    put_node_columns,
    put_relationship_columns,
    relationship_from_columns,
)
from ddigraph.schema._generated.model import Property

if TYPE_CHECKING:
    import pandas as pd

#: The first columns of each frame, in order; property columns follow, as they come.
NODE_COLUMNS = ("key", "node_labels", "identity", "unresolved_reason", "source", "flavor", "line")
MEMBERSHIP_COLUMNS = ("key", "dataset_id", "source", "flavor", "line")
RELATIONSHIP_COLUMNS = ("start", "type", "end", "ordinal", "resolution")

_PROVENANCE_COLUMNS = ("source", "flavor", "line")

type _Row = dict[str, Any]


class PandasLens(LensBase):
    """A lens over three pandas DataFrames.

    Attributes:
        nodes: One row per node.
        memberships: One row per node and dataset that holds it.
        relationships: One row per relationship.
    """

    def __init__(self) -> None:
        """Start with three empty frames.

        Raises:
            ImportError: If ``pandas`` is not installed.
        """
        self.nodes = _frame([], NODE_COLUMNS)
        self.memberships = _frame([], MEMBERSHIP_COLUMNS)
        self.relationships = _frame([], RELATIONSHIP_COLUMNS)
        self._node_rows: dict[str, _Row] = {}
        self._membership_rows: dict[str, dict[str, _Row]] = {}
        self._relationship_rows: dict[EdgeId, _Row] = {}

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Write a stream, adding each node to the dataset.

        Args:
            chunks: The stream, as a frontend yields it.
            dataset_id: The dataset every node joins.
            dry_run: Count what would be written, and write nothing.

        Returns:
            What was written.

        Raises:
            ValueError: If the stream breaks a rule in :mod:`ddigraph.lens.memory`;
                the frames are left as they were.
        """
        self._load()
        result = super().write(chunks, dataset_id=dataset_id, dry_run=dry_run)
        if not dry_run:
            self._save()
        return result

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read one dataset, or everything, as an IR stream.

        Args:
            dataset_id: The dataset to read; None reads everything.

        Yields:
            The chunks.
        """
        self._load()
        nodes = []
        for key, row in self._node_rows.items():
            if DATASET_LABEL in row["node_labels"]:
                if dataset_id in (None, row.get("dataset_id")):
                    nodes.append(node_from_columns(key, row, _provenance(row)))
                continue
            held = self._membership_rows.get(key, {})
            dataset = min(held, default=None) if dataset_id is None else dataset_id
            if dataset in held:
                nodes.append(node_from_columns(key, row, _provenance(held[dataset])))
        keys = {node.key for node in nodes}
        relationships = [
            relationship_from_columns(edge, row)
            for edge, row in self._relationship_rows.items()
            if edge[0] in keys and edge[2] in keys
        ]
        yield from chunked(nodes, relationships)

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds.

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted.
        """
        self._load()
        gone = set()
        for key, row in self._node_rows.items():
            if DATASET_LABEL in row["node_labels"]:
                if row.get("dataset_id") == dataset_id:
                    gone.add(key)
                continue
            held = self._membership_rows.get(key, {})
            if held.pop(dataset_id, None) is not None and not held:
                gone.add(key)
        for key in gone:
            del self._node_rows[key]
            self._membership_rows.pop(key, None)
        self._relationship_rows = {
            edge: row
            for edge, row in self._relationship_rows.items()
            if edge[0] not in gone and edge[2] not in gone
        }
        self._save()
        return len(gone)

    def _load(self) -> None:
        """Read the frames into rows, leaving out missing values."""
        self._node_rows = {row["key"]: row for row in _rows(self.nodes)}
        self._membership_rows = {}
        for row in _rows(self.memberships):
            self._membership_rows.setdefault(row["key"], {})[row["dataset_id"]] = row
        self._relationship_rows = {
            (row["start"], row["type"], row["end"], row.get("ordinal")): row
            for row in _rows(self.relationships)
        }

    def _save(self) -> None:
        """Build the frames again from the rows, sorted."""
        nodes = [self._node_rows[key] for key in sorted(self._node_rows)]
        self.nodes = _frame(nodes, self.nodes.columns)
        memberships = [
            row
            for key in sorted(self._membership_rows)
            for _dataset, row in sorted(self._membership_rows[key].items())
        ]
        self.memberships = _frame(memberships, self.memberships.columns)
        edges = sorted(self._relationship_rows, key=edge_order)
        relationships = [self._relationship_rows[edge] for edge in edges]
        self.relationships = _frame(relationships, self.relationships.columns)

    def _stored(self, key: str) -> bool:
        return key in self._node_rows

    def _held(self, node: Node, dataset_id: str) -> tuple[Collection[str], list[str]]:
        held = self._membership_rows.get(node.key, {})
        flavors = [membership["flavor"] for at, membership in held.items() if at != dataset_id]
        return self._node_rows.get(node.key, {}).get("node_labels", ()), flavors

    def _put_node(self, node: Node, owned: dict[str, Property], dataset_id: str) -> None:
        assert node.provenance is not None  # checked by the write loop
        _labels, flavors = self._held(node, dataset_id)
        row = self._node_rows.setdefault(node.key, {"key": node.key})
        put_node_columns(row, node, owned, flavors)
        if node.label == DATASET_LABEL:
            _set_provenance(row, node.provenance)
        else:
            held = self._membership_rows.setdefault(node.key, {})
            membership = held.setdefault(dataset_id, {"key": node.key, "dataset_id": dataset_id})
            _set_provenance(membership, node.provenance)

    def _put_relationship(self, rel: Relationship, owned: dict[str, Property]) -> None:
        edge = edge_id(rel)
        row = self._relationship_rows.setdefault(
            edge, {"start": rel.start, "type": rel.type, "end": rel.end}
        )
        if rel.ordinal is not None:
            row["ordinal"] = rel.ordinal
        put_relationship_columns(row, rel, owned)


def _set_provenance(row: _Row, provenance: Provenance) -> None:
    for column in _PROVENANCE_COLUMNS:
        row.pop(column, None)
    row.update(source=provenance.source, flavor=provenance.flavor)
    if provenance.line is not None:
        row["line"] = provenance.line


def _provenance(row: _Row) -> Provenance:
    return Provenance(source=row["source"], flavor=row["flavor"], line=row.get("line"))


def _rows(frame: pd.DataFrame) -> list[_Row]:
    """Return a frame's rows as dicts, without their missing values."""
    return [
        {column: value for column, value in row.items() if not _missing(value)}
        for row in frame.to_dict("records")
    ]


def _missing(value: object) -> bool:
    """Return whether a cell is empty: None, NaN or another pandas missing marker."""
    import pandas

    return value is None or bool(pandas.api.types.is_scalar(value) and pandas.isna(value))


def _frame(rows: list[_Row], columns: Iterable[str]) -> pd.DataFrame:
    """Build a frame of Python objects: ``columns`` in order, then any new ones, sorted."""
    import pandas

    found = sorted({column for row in rows for column in row} - set(columns))
    names = [*columns, *found]
    data = {column: [row.get(column) for row in rows] for column in names}
    return pandas.DataFrame(data, columns=names, dtype=object)


__all__ = ["MEMBERSHIP_COLUMNS", "NODE_COLUMNS", "RELATIONSHIP_COLUMNS", "PandasLens"]
