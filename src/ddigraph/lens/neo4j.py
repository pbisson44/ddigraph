"""The Neo4j lens: the IR in a Neo4j 5 database, and back.

Every node is ``:DDINode`` plus one type label for each flavor that holds
it, merged on ``key``, with its ``identity`` text, its ``content_hash`` and
the properties the mapping spec owns for its label; a stub is
``:Unresolved`` too, with its ``unresolved_reason``. So a DDI-L Category
that a CDI file only refers to is ``:Category:CDICategory``, and each
dataset reads it with its own flavor's label. A ``text`` property ``p`` is
two values, ``p`` and ``p_lang``. The lens checks a stream with the checks
every lens shares (:mod:`ddigraph.lens.memory`), so it accepts the streams
the other lenses accept. The statements are the ones generated into
:mod:`ddigraph.schema._generated.model`, so the lens writes only the
labels, types and properties the spec has.

A write adds each node to its dataset with an
``(n)-[:IN_DATASET {source, flavor, line}]->(d:Dataset)`` edge, which keeps
the node's provenance in that dataset. The Dataset node is in no dataset: it
keeps its own provenance as its ``source``, ``flavor`` and ``line``
properties. ``IN_DATASET`` is the lens's own record, never a relationship
of the stream.

:meth:`Neo4jLens.apply` writes the rows of a store delta
(:meth:`ddigraph.store.Store.diff_rows`), or a whole generation, and the
dataset's ``(:DDILoad {dataset_id, generation, key_scheme, updated})``
marker records which store generation the database holds. The marker is no
``:DDINode``, so a read never sees it. :meth:`Neo4jLens.write` and
:meth:`Neo4jLens.purge` remove it, since the graph is then no generation.

:meth:`Neo4jLens.bucket_hashes` hashes what the database holds of a dataset
in the store's Merkle buckets (:mod:`ddigraph.store.merkle`), and
:meth:`Neo4jLens.repair` brings the buckets that differ from the store's
HEAD back to it, through :meth:`Neo4jLens.apply`: anti-entropy.
"""

from __future__ import annotations

import contextlib
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence, Set as AbstractSet
from datetime import datetime
from itertools import batched, chain, groupby
from operator import attrgetter, itemgetter
from typing import TYPE_CHECKING, Any, NamedTuple, cast

import msgspec

from ddigraph import urn
from ddigraph.ir.model import (
    DATASET_LOCAL_ID,
    GraphChunk,
    Node,
    Provenance,
    Relationship,
    Text,
    Value,
)
from ddigraph.lens import WriteResult
from ddigraph.lens.memory import check_held, check_node, check_relationship
from ddigraph.schema._generated import model
from ddigraph.schema._generated.model import Property
from ddigraph.store import merge_delta, merkle

if TYPE_CHECKING:
    from neo4j import Driver, ManagedTransaction, Record, SummaryCounters

    from ddigraph.store import Change, EdgeId, Store

_DATASET = "Dataset"
_SYSTEM = "system"
_LANG = "_lang"

#: The labels of each flavor, for telling a node's type label from others.
_LABELS = {flavor: frozenset(labels) for flavor, labels in model.LABELS.items()}
#: Every flavor's type labels.
_TYPED = frozenset[str]().union(*_LABELS.values())
#: Each relationship type's spec entry; a type's entries share ordering and properties.
_TYPES = {rel.type: rel for rel in model.RELATIONSHIPS}

# Each statement below names its labels and types itself, or takes a label
# from model.py; every value comes in a parameter.
_DATASET_PROVENANCE = (
    "UNWIND $rows AS row\n"
    "MATCH (d:DDINode:Dataset {key: row.key})\n"
    "SET d.source = row.source, d.flavor = row.flavor, d.line = row.line"
)
_MEMBERSHIP = (
    "UNWIND $rows AS row\n"
    "MATCH (n:DDINode {key: row.key})\n"
    "MATCH (d:DDINode:Dataset {key: row.dataset})\n"
    "MERGE (n)-[m:IN_DATASET]->(d)\n"
    "SET m.source = row.source, m.flavor = row.flavor, m.line = row.line"
)
# The labels of the nodes a chunk writes that are already stored, and the flavors of the
# other datasets that hold each.
_STORED_LABELS = (
    "UNWIND $rows AS row\n"
    "MATCH (n:DDINode {key: row.key})\n"
    "RETURN n.key AS key, labels(n) AS labels,\n"
    "  [(n)-[m:IN_DATASET]->(d:DDINode) WHERE d.key <> $dataset | m.flavor] AS flavors"
)
# The keys, of those given, that are stored.
_STORED_KEYS = "UNWIND $keys AS key\nMATCH (n:DDINode {key: key})\nRETURN n.key AS key"
_ADD_LABEL = "UNWIND $rows AS row\nMATCH (n:DDINode {{key: row.key}})\nSET n:{label}"
_REMOVE_LABEL = "UNWIND $rows AS row\nMATCH (n:DDINode {{key: row.key}})\nREMOVE n:{label}"

# Read: keyed by whether one dataset is read (True) or all (False).
_READ_DATASETS = {
    True: "MATCH (d:DDINode:Dataset {key: $dataset}) RETURN properties(d) AS node",
    False: "MATCH (d:DDINode:Dataset) RETURN properties(d) AS node ORDER BY d.key",
}
# A page of members after the key $after, each with its memberships.
_READ_MEMBERS = {
    True: (
        "MATCH (n:DDINode)-[m:IN_DATASET]->(d:DDINode {key: $dataset})\n"
        "WHERE n.key > $after\n"
        "RETURN properties(n) AS node, labels(n) AS labels,\n"
        "  [m {.*, dataset_id: d.dataset_id}] AS memberships\n"
        "ORDER BY n.key LIMIT $limit"
    ),
    False: (
        "MATCH (n:DDINode)\n"
        "WHERE n.key > $after\n"
        "WITH n, [(n)-[m:IN_DATASET]->(d:DDINode:Dataset) | m {.*, dataset_id: d.dataset_id}]\n"
        "  AS memberships\n"
        "WHERE memberships <> []\n"
        "RETURN properties(n) AS node, labels(n) AS labels, memberships\n"
        "ORDER BY n.key LIMIT $limit"
    ),
}
# The relationships of a page's nodes whose other end is read too, and is a
# Dataset node or has a key no greater: so each comes once, with its later end.
_READ_RELATIONSHIPS = {
    True: (
        "UNWIND $keys AS page_key\n"
        "MATCH (x:DDINode {key: page_key})-[r]-(y:DDINode)\n"
        "WHERE type(r) <> 'IN_DATASET' AND (y.key = $dataset OR y.key <= page_key\n"
        "  AND EXISTS { (y)-[:IN_DATASET]->(:DDINode {key: $dataset}) })\n"
        "RETURN startNode(r).key AS start, type(r) AS type, endNode(r).key AS end,\n"
        "  properties(r) AS properties"
    ),
    False: (
        "UNWIND $keys AS page_key\n"
        "MATCH (x:DDINode {key: page_key})-[r]-(y:DDINode)\n"
        "WHERE type(r) <> 'IN_DATASET' AND (y:Dataset OR y.key <= page_key\n"
        "  AND EXISTS { (y)-[:IN_DATASET]->(:DDINode:Dataset) })\n"
        "RETURN startNode(r).key AS start, type(r) AS type, endNode(r).key AS end,\n"
        "  properties(r) AS properties"
    ),
}

# Purge: a batch of members leaves the dataset, and those in no other go.
_PURGE_MEMBERS = (
    "MATCH (n:DDINode)-[m:IN_DATASET]->(:DDINode {key: $dataset})\n"
    "WITH n, m LIMIT $limit\n"
    "WITH n, m, EXISTS {\n"
    "  (n)-[:IN_DATASET]->(other:DDINode) WHERE other.key <> $dataset\n"
    "} AS shared\n"
    "DELETE m\n"
    "WITH n, shared WHERE NOT shared\n"
    "DETACH DELETE n"
)
_PURGE_DATASET = "MATCH (d:DDINode:Dataset {key: $dataset}) DETACH DELETE d"

# The marker of the store generation a dataset's graph is.
_MARKER = (
    "MATCH (m:DDILoad {dataset_id: $dataset_id})\n"
    "RETURN m.generation AS generation, m.key_scheme AS key_scheme, m.updated AS updated"
)
_MOVE_MARKER = (
    "MERGE (m:DDILoad {dataset_id: $dataset_id})\n"
    "SET m.generation = $generation, m.key_scheme = $key_scheme, m.updated = $updated"
)
_DROP_MARKER = "MATCH (m:DDILoad {dataset_id: $dataset_id}) DELETE m"
_ANY_NODE = "MATCH (n:DDINode) RETURN n.key AS key LIMIT 1"

# A delta's statements. A node or relationship another dataset holds is that
# dataset's too, so each keeps what a purge of this dataset would keep.

# The labels of the stored nodes a delta's chunk writes, the flavors of the other datasets
# that hold each, and whether the dataset alone holds it, so that a purge of the dataset
# would delete it.
_STORED_NODES = (
    "UNWIND $rows AS row\n"
    "MATCH (n:DDINode {key: row.key})\n"
    "RETURN n.key AS key, labels(n) AS labels,\n"
    "  [(n)-[m:IN_DATASET]->(d:DDINode) WHERE d.key <> $dataset | m.flavor] AS flavors,\n"
    "  EXISTS { (n)-[:IN_DATASET]->(:DDINode {key: $dataset}) }\n"
    "  AND NOT EXISTS { (n)-[:IN_DATASET]->(d:DDINode) WHERE d.key <> $dataset } AS alone"
)
# Remove what a node's old form set; a stub's row also sets it as a stub.
_CLEAR = "UNWIND $rows AS row\nMATCH (n:DDINode {key: row.key})\nSET n += row.cleared"
_RESET_STUB = (
    "UNWIND $rows AS row\n"
    "MATCH (n:DDINode {{key: row.key}})\n"
    "SET n += row.cleared, n:{label}:Unresolved, n.identity = row.identity,\n"
    "  n.unresolved_reason = row.unresolved_reason"
)
# A relationship goes unless another dataset holds both of its ends, as a purge keeps it.
# It is matched by its ordinal, or by having none, so an edge of the same type between the
# same nodes with another ordinal stays.
_UNLINK = (
    "UNWIND $rows AS row\n"
    "MATCH (a:DDINode {{key: row.start}})-[r:{type}]->(b:DDINode {{key: row.end}})\n"
    "WHERE r.ordinal {ordinal}\n"
    "  AND NOT (EXISTS {{ (a)-[:IN_DATASET]->(x:DDINode) WHERE x.key <> $dataset }}\n"
    "  AND EXISTS {{ (b)-[:IN_DATASET]->(y:DDINode) WHERE y.key <> $dataset }})\n"
    "DELETE r"
)
# Nodes leave the dataset, and those in no other go, as a purge takes them. A Dataset node
# never goes: a delta never removes one, and one a repair finds in another dataset is that
# dataset's.
_LEAVE = (
    "UNWIND $keys AS key\n"
    "MATCH (n:DDINode {key: key})-[m:IN_DATASET]->(:DDINode {key: $dataset})\n"
    "WITH n, m, EXISTS {\n"
    "  (n)-[:IN_DATASET]->(other:DDINode) WHERE other.key <> $dataset\n"
    "} AS shared\n"
    "DELETE m\n"
    "WITH n, shared WHERE NOT shared AND NOT n:Dataset\n"
    "DETACH DELETE n"
)

# Repair reads a dataset bucket by bucket, by key prefix, through the key's index.
# The members whose keys start with one of $prefixes, by key, each with its membership in
# the dataset (a row per membership) and the other datasets that hold it.
_BUCKET_MEMBERS = (
    "UNWIND $prefixes AS prefix\n"
    "MATCH (n:DDINode) WHERE n.key STARTS WITH prefix\n"
    "MATCH (n)-[m:IN_DATASET]->(d:DDINode {key: $dataset})\n"
    "RETURN properties(n) AS node, labels(n) AS labels,\n"
    "  [m {.*, dataset_id: d.dataset_id}] AS memberships,\n"
    "  [(n)-[:IN_DATASET]->(o:DDINode) WHERE o.key <> $dataset | o.dataset_id] AS others\n"
    "ORDER BY n.key"
)
# The members whose keys fall in no bucket, which no store holds: a key that is no text,
# or none, included. One row per node.
_STRAYS = (
    "MATCH (n:DDINode)-[:IN_DATASET]->(:DDINode {key: $dataset})\n"
    "WHERE NOT coalesce(n.key =~ '(?s)[0-9a-f]{3}.*', false)\n"
    "WITH DISTINCT n RETURN n.key AS key ORDER BY key"
)
# They leave the dataset, as _LEAVE takes a node, found as _STRAYS finds them, not by key.
_LEAVE_STRAYS = (
    "MATCH (n:DDINode)-[m:IN_DATASET]->(:DDINode {key: $dataset})\n"
    "WHERE NOT coalesce(n.key =~ '(?s)[0-9a-f]{3}.*', false)\n"
    "WITH n, m, EXISTS {\n"
    "  (n)-[:IN_DATASET]->(other:DDINode) WHERE other.key <> $dataset\n"
    "} AS shared\n"
    "DELETE m\n"
    "WITH n, shared WHERE NOT shared AND NOT n:Dataset\n"
    "DETACH DELETE n"
)
# A node that a repair wrote keeps one membership in the dataset, and the Dataset node none.
_ONE_MEMBERSHIP = (
    "UNWIND $keys AS key\n"
    "MATCH (:DDINode {key: key})-[m:IN_DATASET]->(:DDINode {key: $dataset})\n"
    "WITH key, collect(m) AS memberships\n"
    "UNWIND CASE key WHEN $dataset THEN memberships ELSE tail(memberships) END AS m\n"
    "DELETE m"
)
# The copies of a relationship, by its type, ends and ordinal, past the first row.keep of them,
# which a repair deletes whichever datasets hold its ends.
_DROP_COPIES = (
    "UNWIND $rows AS row\n"
    "MATCH (:DDINode {key: row.start})-[r]->(:DDINode {key: row.end})\n"
    "WHERE type(r) = row.type\n"
    "  AND (r.ordinal = row.ordinal OR r.ordinal IS NULL AND row.ordinal IS NULL\n"
    "    OR r.ordinal <> r.ordinal AND row.ordinal <> row.ordinal)\n"
    "WITH row, collect(r) AS copies\n"
    "UNWIND copies[row.keep..] AS r\n"
    "DELETE r"
)
# The relationships between the dataset's nodes whose start is in those buckets, and
# whether another dataset holds both of their ends, so that a delta keeps them.
_BUCKET_RELATIONSHIPS = (
    "UNWIND $prefixes AS prefix\n"
    "MATCH (x:DDINode) WHERE x.key STARTS WITH prefix\n"
    "  AND (x.key = $dataset OR EXISTS { (x)-[:IN_DATASET]->(:DDINode {key: $dataset}) })\n"
    "MATCH (x)-[r]->(y:DDINode)\n"
    "WHERE type(r) <> 'IN_DATASET'\n"
    "  AND (y.key = $dataset OR EXISTS { (y)-[:IN_DATASET]->(:DDINode {key: $dataset}) })\n"
    "RETURN x.key AS start, type(r) AS type, y.key AS end, properties(r) AS properties,\n"
    "  EXISTS { (x)-[:IN_DATASET]->(o:DDINode) WHERE o.key <> $dataset }\n"
    "  AND EXISTS { (y)-[:IN_DATASET]->(o:DDINode) WHERE o.key <> $dataset } AS shared"
)

#: The buckets one repair query reads.
_BUCKETS_PER_READ = 64

#: What rebuilding a node from values a tool other than ddigraph wrote may raise.
_DRIFT = (AttributeError, KeyError, TypeError, ValueError)

#: The field of :class:`RepairResult` that counts each kind of row.
_COUNTS: dict[str, str] = {
    "added": "added",
    "removed": "removed",
    "changed": "changed",
    "added_relationship": "added_relationships",
    "removed_relationship": "removed_relationships",
}

#: The order :meth:`Neo4jLens.apply` writes a delta's kinds of row in.
_PHASES: dict[str, int] = {
    "removed_relationship": 0,
    "removed": 1,
    "added": 2,
    "changed": 2,
    "added_relationship": 3,
}


class Marker(NamedTuple):
    """A dataset's ``:DDILoad`` marker: the store generation its graph is.

    Attributes:
        generation: The generation's number.
        key_scheme: The node key scheme the generation was written with.
        updated: The generation's ``created`` time, in UTC, so a store
            whose generation of that number is another one does not match.
    """

    generation: int
    key_scheme: str
    updated: datetime


class ApplyResult(msgspec.Struct):
    """What :meth:`Neo4jLens.apply` wrote: the rows of each kind it was given.

    Attributes:
        nodes: Nodes written (added or changed), stubs included.
        stubs: Stub nodes among ``nodes``.
        relationships: Relationships written (added).
        nodes_removed: Nodes that left the dataset; those no other dataset
            holds were deleted.
        relationships_removed: Relationships removed; those whose two ends
            another dataset holds were kept.
    """

    nodes: int = 0
    stubs: int = 0
    relationships: int = 0
    nodes_removed: int = 0
    relationships_removed: int = 0


class RepairResult(msgspec.Struct):
    """What :meth:`Neo4jLens.repair` found and did.

    Attributes:
        dataset_id: The dataset.
        generation: The store's HEAD, which the database now holds, and its
            ``:DDILoad`` marker names, unless ``dry_run``.
        buckets: The key prefixes of the buckets in which the database
            differed from HEAD, sorted.
        added: Nodes HEAD holds and the database did not.
        removed: Nodes the database held and HEAD does not; those no other
            dataset holds were deleted. A member whose key falls in no
            bucket counts here, in no bucket.
        changed: Nodes both held, written as HEAD holds them: a node the
            database held otherwise, or with two memberships.
        added_relationships: Relationships HEAD holds and the database did
            not, or held otherwise.
        removed_relationships: Relationships the database held and HEAD
            does not, or holds otherwise.
        dry_run: Whether nothing was written: the counts are what a repair
            would write.
    """

    dataset_id: str
    generation: int
    buckets: list[str] = msgspec.field(default_factory=list)
    added: int = 0
    removed: int = 0
    changed: int = 0
    added_relationships: int = 0
    removed_relationships: int = 0
    dry_run: bool = False


class _Group(NamedTuple):
    """What the database holds of a dataset in a group of buckets."""

    nodes: list[Node]  # by key, the Dataset node included; a node twice per extra membership
    relationships: list[Relationship]  # by identity
    # Nodes another dataset holds: their membership's provenance, and the other datasets.
    filled: dict[str, tuple[Provenance | None, list[str]]]
    kept: set[EdgeId]  # relationships whose two ends another dataset holds
    # Relationships whose ordinal is no number, which no store holds, and no other row sorts
    # with: (start, type, end, ordinal), in no order.
    odd: list[tuple[str, str, str, Any]]


class _Fixes(NamedTuple):
    """What a repair writes besides the rows it gives :meth:`Neo4jLens.apply`."""

    memberships: set[str]  # nodes that hold more than one membership in the dataset
    stubs: set[str]  # real nodes no dataset that holds them holds real: written as stubs
    copies: list[dict[str, Any]]  # relationships of which only row["keep"] copies stay


class _Label(NamedTuple):
    """How a chunk's node is labelled, and the row of a stub."""

    flavor: str
    label: str
    stub: dict[str, Any] | None


class _Batch(NamedTuple):
    """One chunk, ready to write: its statements and what it counts."""

    statements: list[tuple[str, list[dict[str, Any]]]]
    labels: dict[str, _Label]  # by key
    ends: list[str]  # relationship ends the stream has not given so far: they must be stored
    nodes: int
    stubs: int
    relationships: int
    create: bool  # the statements CREATE: the database holds none of the rows
    dataset: str  # the key of the dataset's Dataset node


class Neo4jLens:
    """The Lens over a Neo4j 5 database.

    Args:
        driver: A sync driver for the server.
        database: The database to use; None for the server's default.
        batch_size: Nodes per chunk that :meth:`read` yields, nodes per
            transaction that :meth:`purge` deletes, and rows per transaction
            that :meth:`apply` writes.

    Raises:
        ValueError: If ``batch_size`` is below 1.
    """

    def __init__(
        self, driver: Driver, *, database: str | None = None, batch_size: int = 1000
    ) -> None:
        if batch_size < 1:
            raise ValueError(f"batch_size must be 1 or more, not {batch_size}")
        self._driver = driver
        self._database = database
        self._batch_size = batch_size

    @property
    def driver(self) -> Driver:
        """The driver the lens sends its statements through."""
        return self._driver

    @property
    def database(self) -> str | None:
        """The database the lens uses; None for the server's default."""
        return self._database

    def ddl(self) -> list[str]:
        """Return the key constraint and the range indexes, each ``IF NOT EXISTS``."""
        return list(model.DDL)

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Write a stream, one transaction per chunk, adding each node to the dataset.

        A node is merged on its key: a real node sets every property the spec
        owns for its label, so one it no longer has goes, and its type label
        replaces any other of its flavor, a stub's included. A stub creates a
        node only where none is; to a node with no type label of its flavor
        it adds its own, and changes nothing else. A write that would leave
        another dataset that holds a node with no type label of its flavor,
        or two, is refused: ``lifecycle`` and ``lifecycle4`` share labels, as
        do ``cdi`` and ``cdi11``. A relationship is merged on its ends, type
        and ordinal. A chunk is checked before its transaction starts, or in
        it, so a refused chunk writes nothing; the chunks before it stay
        written. A relationship's end that the stream has not given so far
        must be stored already. Before the first chunk is written, the
        dataset's ``:DDILoad`` marker goes, since its graph is then no
        longer the store generation the marker names.

        Args:
            chunks: The stream, starting with the Dataset node of ``dataset_id``.
            dataset_id: The dataset every node joins.
            dry_run: Check and count the stream, and write nothing. It
                sends a query only for a relationship's end that the stream
                has not given, so it does not check the stored nodes'
                labels: the write may still refuse a node for them.

        Returns:
            The nodes and relationships written.

        Raises:
            ValueError: If the stream does not start with the dataset's Dataset
                node or holds another one, a node has no provenance, or a
                label, type or property is not in the spec, or a value or
                ordinal does not fit it (:mod:`ddigraph.lens.memory`), or a
                relationship's end is neither in the stream nor stored, or a
                node would leave another dataset with no type label of its
                flavor, or two.
        """
        result = WriteResult(dry_run=dry_run)
        with self._driver.session(database=self._database) as session:
            for index, batch in enumerate(_batches(chunks, dataset_id)):
                if dry_run and batch.ends:
                    session.execute_read(_check_ends, batch.ends)
                elif not dry_run:
                    if index == 0:
                        session.execute_write(_drop_marker, dataset_id)
                    session.execute_write(_write, batch)
                _count(result, batch)
        return result

    def apply(
        self,
        changes: Iterable[tuple[Change, Node | Relationship]],
        *,
        dataset_id: str,
        create: bool = False,
    ) -> ApplyResult:
        """Apply a store delta to the dataset, ``batch_size`` rows per transaction.

        ``changes`` is :meth:`ddigraph.store.Store.diff_rows`, or a whole
        generation as ``added`` nodes, the Dataset node first, then
        ``added_relationship`` rows. Rows of one kind go in batches, in the
        order given:

        * a removed relationship goes, unless another dataset holds both of
          its ends, as a purge would keep it;
        * a removed node leaves the dataset, and is deleted, with its
          relationships, when no other dataset holds it;
        * an added or changed node is written as :meth:`write` writes it.
          A stored node that this dataset alone holds, which a purge would
          delete, first loses what its old form set: its other type labels,
          of any flavor, and the properties the spec owns for each. So a
          node the file turned into a stub becomes one;
        * an added relationship is merged; both ends must be stored.

        Each batch is checked before its transaction starts, as in
        :meth:`write`, and gives the same graph when applied again, so a
        delta stopped part way and applied again from its start converges.

        Args:
            changes: The rows, each with its kind.
            dataset_id: The dataset; its Dataset node must be stored, or be
                the first row.
            create: CREATE every node and relationship instead of merging
                it, for a database that holds none of them.

        Returns:
            The rows of each kind written.

        Raises:
            ValueError: If a row breaks the checks of :meth:`write`, or a
                relationship's end is not stored.
        """
        return self._apply(changes, dataset_id, create)

    def _apply(
        self,
        changes: Iterable[tuple[Change, Node | Relationship]],
        dataset_id: str,
        create: bool,
        *,
        check: bool = True,
        demote: AbstractSet[str] = frozenset(),
    ) -> ApplyResult:
        """Apply a delta as :meth:`apply` does.

        Args:
            changes: The rows, each with its kind.
            dataset_id: The dataset.
            create: CREATE every node and relationship instead of merging it.
            check: Check each removed relationship; a repair, which removes
                them as the database holds them, does not.
            demote: The keys of stub rows to write as stubs even though
                another dataset holds them: as if the dataset alone held
                them, but keeping the type labels of the other datasets'
                flavors.
        """
        dataset = _dataset_key(dataset_id)
        result = ApplyResult()
        with self._driver.session(database=self._database) as session:
            for phase, group in groupby(changes, key=lambda change: _PHASES[change[0]]):
                for rows in batched((row for _, row in group), self._batch_size):
                    if phase == 0:
                        unlinked = cast(tuple[Relationship, ...], rows)
                        session.execute_write(_unlink, _unlinks(unlinked, check), dataset)
                        result.relationships_removed += len(rows)
                    elif phase == 1:
                        keys = [row.key for row in cast(tuple[Node, ...], rows)]
                        session.execute_write(_counters, _LEAVE, {"keys": keys, "dataset": dataset})
                        result.nodes_removed += len(rows)
                    else:
                        chunk = (
                            GraphChunk(nodes=cast(list[Node], list(rows)))
                            if phase == 2
                            else GraphChunk(relationships=cast(list[Relationship], list(rows)))
                        )
                        batch = _batch(chunk, dataset_id, None, create)
                        session.execute_write(_write, batch, dataset, demote)
                        result.nodes += batch.nodes
                        result.stubs += batch.stubs
                        result.relationships += batch.relationships
        return result

    def marker(self, dataset_id: str) -> Marker | None:
        """Return the dataset's ``:DDILoad`` marker.

        Args:
            dataset_id: The dataset.

        Returns:
            The marker; None when there is none, or more than one.
        """
        with self._driver.session(database=self._database) as session:
            records = session.execute_read(_records, _MARKER, {"dataset_id": dataset_id})
        if len(records) != 1 or None in records[0].values():
            return None
        record = records[0]
        return Marker(record["generation"], record["key_scheme"], record["updated"].to_native())

    def move_marker(self, dataset_id: str, marker: Marker) -> None:
        """Set the dataset's ``:DDILoad`` marker, in a transaction of its own.

        Args:
            dataset_id: The dataset.
            marker: The store generation the dataset's graph now is.
        """
        parameters = {"dataset_id": dataset_id, **marker._asdict()}
        with self._driver.session(database=self._database) as session:
            session.execute_write(_counters, _MOVE_MARKER, parameters)

    def drop_marker(self, dataset_id: str) -> None:
        """Remove the dataset's ``:DDILoad`` marker, if it has one.

        Args:
            dataset_id: The dataset, whose graph is about to stop being the
                store generation the marker names.
        """
        with self._driver.session(database=self._database) as session:
            session.execute_write(_drop_marker, dataset_id)

    def empty(self) -> bool:
        """Return whether the database holds no ``:DDINode``."""
        with self._driver.session(database=self._database) as session:
            return not session.execute_read(_records, _ANY_NODE, {})

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, ``batch_size`` members per transaction.

        The dataset's ``:DDILoad`` marker goes first, so a purge stopped part
        way leaves none. Then the dataset's members leave it, and those no
        other dataset holds are deleted with their relationships; then its
        Dataset node goes.

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted, the Dataset node included.
        """
        parameters = {"dataset": _dataset_key(dataset_id), "limit": self._batch_size}
        deleted = 0
        with self._driver.session(database=self._database) as session:
            session.execute_write(_drop_marker, dataset_id)
            while True:
                counters = session.execute_write(_counters, _PURGE_MEMBERS, parameters)
                deleted += counters.nodes_deleted
                if not counters.relationships_deleted:
                    break
            deleted += session.execute_write(_counters, _PURGE_DATASET, parameters).nodes_deleted
        return deleted

    def bucket_hashes(self, dataset_id: str) -> tuple[str, ...]:
        """Return the hashes of the Merkle buckets of what the database holds of a dataset.

        The rows are those :meth:`read` gives for the dataset, hashed as the
        store hashes a generation's (:func:`ddigraph.store.merkle.bucket_hash`),
        so a database that holds exactly a generation gives that
        generation's buckets. The dataset is read a few buckets at a time,
        by key prefix through the key's index. A node with no type label of
        its flavor, or two, or a value of the wrong type, which :meth:`read`
        refuses, or ``:Unresolved`` that disagrees with its reason, is hashed
        with no label, a node with two memberships in the dataset twice, and a
        relationship whose ordinal is no number, or that has a value of no IR
        type such as a date, with no type, so its bucket differs.

        Args:
            dataset_id: The dataset.

        Returns:
            The 4,096 hashes, in hex, in the order of
            :data:`ddigraph.store.merkle.PREFIXES`.

        Raises:
            ValueError: If a member's key falls in no bucket: no store holds
                such a key, and a repair removes the member.
        """
        strays = self._strays(dataset_id)
        if strays:
            raise ValueError(
                f"Members of dataset {dataset_id!r} have keys that fall in no bucket, such as "
                f"{strays[0]!r} ({len(strays)} in all): no store holds such a key, and a repair "
                "removes them"
            )
        return self._hashes(dataset_id)

    def _hashes(self, dataset_id: str) -> tuple[str, ...]:
        """Return :meth:`bucket_hashes`, without looking for keys that fall in no bucket."""
        hashes: list[str] = []
        for prefixes, group in zip(
            batched(merkle.PREFIXES, _BUCKETS_PER_READ),
            self._groups(dataset_id, merkle.PREFIXES),
            strict=True,
        ):
            nodes: dict[str, list[Node]] = defaultdict(list)
            relationships: dict[str, list[Relationship]] = defaultdict(list)
            for node in group.nodes:
                nodes[node.key[:3]].append(node)
            for rel in group.relationships:
                relationships[rel.start[:3]].append(rel)
            for start, _type, end, _ordinal in group.odd:  # as an edge of no type: no store has one
                relationships[start[:3]].append(Relationship("", start, end))
            hashes += [merkle.bucket_hash(nodes[at], relationships[at]) for at in prefixes]
        return tuple(hashes)

    def _strays(self, dataset_id: str) -> list[Any]:
        """Return the keys of the dataset's members that fall in no bucket, one per node.

        A key may be no text, or None, as a tool other than ddigraph wrote it.
        """
        parameters = {"dataset": _dataset_key(dataset_id)}
        with self._driver.session(database=self._database) as session:
            records = session.execute_read(_records, _STRAYS, parameters)
        return [record["key"] for record in records]

    def repair(self, store: Store, dataset_id: str, *, dry_run: bool = False) -> RepairResult:
        """Bring what the database holds of a dataset back to the store's HEAD.

        The database's buckets (:meth:`bucket_hashes`) are compared with
        HEAD's. In each bucket that differs, the rows of both sides are read
        and diffed, and the difference goes through :meth:`apply`, so a node
        or relationship another dataset holds is handled as a delta handles
        it. A relationship is removed as the database holds it, even one
        whose ordinal does not fit its type; one whose ordinal is no number,
        or that has a value of no IR type such as a date, is deleted. A node
        or relationship the database holds twice is written once; a member
        whose key falls in no bucket leaves the
        dataset, and the Dataset node is no member. Two differences are
        none, as a load leaves them: a stub of HEAD that a real node of
        another dataset filled, and a relationship HEAD lacks whose two ends
        another dataset holds. A stub filled by no dataset that holds the
        node is written as a stub again: the database holds the generation
        of each dataset that its ``:DDILoad`` marker names, so a dataset
        filled the stub when that generation of the store holds the node
        real (:meth:`ddigraph.store.Store.stubs`), or when it has no marker
        that names a generation of the store. Then the dataset's marker
        moves to HEAD. Only the dataset's nodes, their memberships and the
        relationships between them are compared, so a property the spec does
        not own, a label or relationship type it does not have, and the
        other datasets' nodes are never touched.

        Every bucket that differs is read before the first write, so the
        rows a repair writes are held in memory, and a dry run finds what
        the repair writes. A repair that writes holds the dataset's lock in
        the store (:meth:`ddigraph.store.Store.lock`), so no load of the
        dataset runs meanwhile, and drops the marker before its first write.

        Args:
            store: The store that holds the dataset.
            dataset_id: The dataset.
            dry_run: Find the differences, and write nothing.

        Returns:
            The buckets that differed and the rows of each kind written.

        Raises:
            ValueError: If the store has no HEAD of the dataset, a bucket of
                HEAD does not match its hash, a manifest or segment it reads
                is damaged, another process holds the dataset's lock, or a
                row breaks the checks of :meth:`apply`.
        """
        store.manifest(dataset_id)  # the store holds the dataset, before the lock makes a folder
        with contextlib.nullcontext() if dry_run else store.lock(dataset_id):
            head = store.manifest(dataset_id)
            strays = self._strays(dataset_id)
            pairs = zip(
                merkle.PREFIXES,
                store.buckets(dataset_id, head.number),
                self._hashes(dataset_id),
                strict=True,
            )
            prefixes = [prefix for prefix, wanted, held in pairs if wanted != held]
            store.check_buckets(dataset_id, prefixes, head.number)
            result = RepairResult(dataset_id, head.number, dry_run=dry_run)
            fixes = _Fixes(set(), set(), [])
            rows = list(
                self._repairs(store, head.number, dataset_id, prefixes, strays, result, fixes)
            )
            if dry_run:
                return result
            if prefixes or strays:
                self.drop_marker(dataset_id)
            if fixes.copies:  # before apply, which merges HEAD's on what is left
                self._write_fix(_DROP_COPIES, {"rows": fixes.copies})
            self._apply(rows, dataset_id, False, check=False, demote=fixes.stubs)
            if fixes.memberships:  # apply wrote HEAD's to each of them
                keys, dataset = sorted(fixes.memberships), _dataset_key(dataset_id)
                self._write_fix(_ONE_MEMBERSHIP, {"keys": keys, "dataset": dataset})
            if strays:
                self._write_fix(_LEAVE_STRAYS, {"dataset": _dataset_key(dataset_id)})
            self.move_marker(dataset_id, Marker(head.number, head.key_scheme, head.created))
        return result

    def _write_fix(self, statement: str, parameters: dict[str, Any]) -> None:
        """Run one statement of a repair, in a transaction of its own."""
        with self._driver.session(database=self._database) as session:
            session.execute_write(_counters, statement, parameters)

    def _repairs(  # noqa: C901 - known debt, see the quality page
        self,
        store: Store,
        generation: int,
        dataset_id: str,
        prefixes: list[str],
        strays: list[Any],
        result: RepairResult,
        fixes: _Fixes,
    ) -> Iterator[tuple[Change, Node | Relationship]]:
        """Yield the rows that bring some buckets of the database to a store generation.

        The Dataset node comes first when it differs, since :meth:`apply`
        needs it stored. The members whose keys fall in no bucket are only
        counted: :data:`_LEAVE_STRAYS` removes them, since their keys may
        not be text. Each row is counted in ``result`` as it is yielded, and
        ``fixes`` gathers what :meth:`apply` does not write. The database is
        read again for each pass of the merge, so the rows must all be read
        before the first is written.

        A node with two memberships is read once, as no node of a store, so
        HEAD's is written. A relationship held twice is removed in the first
        pass and left out of the last, so HEAD's is written; the unlink keeps
        one whose two ends another dataset holds, so its extra copies go in
        ``fixes``, as does a relationship whose ordinal is no number or that
        has a value of no IR type.
        """
        dataset = _dataset_key(dataset_id)
        filled: dict[str, tuple[Provenance | None, list[str]]] = {}
        kept: set[EdgeId] = set()
        twice: dict[EdgeId, int] = defaultdict(int)  # the extra copies of each
        odd: list[tuple[str, str, str, Any]] = []
        searched: tuple[dict[str, int], dict[str, tuple[str, ...]]] | None = None

        def nodes() -> Iterator[Node]:
            for group in self._groups(dataset_id, prefixes):
                filled.update(group.filled)
                for key, same in groupby(group.nodes, key=attrgetter("key")):
                    node, *copies = same
                    if copies:
                        fixes.memberships.add(key)
                        node = _unread(key)
                    yield node

        def relationships(last: bool) -> Iterator[Relationship]:
            before: EdgeId | None = None
            # The delete of an odd copy takes every copy of its identity, so HEAD's is written.
            dropped = {edge for edge in odd if edge[3] is None or isinstance(edge[3], int | float)}
            for group in self._groups(dataset_id, prefixes):
                kept.update(group.kept)
                if not last:
                    odd.extend(group.odd)
                for rel in group.relationships:
                    edge = _edge_id(rel)
                    if edge == before and not last:
                        twice[edge] += 1
                    before = edge
                    if not (last and (edge in twice or edge in dropped)):
                        yield rel

        def filled_by_another(key: str, others: list[str]) -> bool:
            nonlocal searched
            if searched is None:  # read the markers and the store once, for the first stub
                loaded = self._loaded(store, dataset_id)
                stubs = store.stubs(dataset_id, loaded)
                searched = loaded, {stub.key: stub.held_by for stub in stubs}
            loaded, holders = searched
            return any(other not in loaded or other in holders.get(key, ()) for other in others)

        held = self._dataset(dataset_id)
        wanted = next(store.read(dataset_id, generation)).nodes[0]
        first = held is None or merkle.encoded(held) != merkle.encoded(wanted)
        last = iter((False, True))  # the first pass of the relationships, then the last
        changes = merge_delta(
            lambda: (nodes(), store.bucket_nodes(dataset_id, prefixes, generation)),
            lambda: (
                relationships(next(last)),
                store.bucket_relationships(dataset_id, prefixes, generation),
            ),
        )
        if first:
            changes = chain([("added" if held is None else "changed", wanted)], changes)
        found: set[str] = set()
        for change, row in changes:
            if isinstance(row, Node):
                if row.key == dataset and row is not wanted and first:
                    continue  # it came first; else it is a member of its own dataset
                if change == "changed" and row.unresolved is not None and row.key in filled:
                    provenance, others = filled[row.key]
                    if not filled_by_another(row.key, others):
                        fixes.stubs.add(row.key)
                    elif provenance == row.provenance:
                        continue  # another dataset's real node filled the stub
                found.add(row.key[:3])
            else:
                if change == "removed_relationship" and _edge_id(row) in kept:
                    continue  # a delta keeps it for the other dataset
                found.add(row.start[:3])
            setattr(result, _COUNTS[change], getattr(result, _COUNTS[change]) + 1)
            yield change, row
        for edge, copies in twice.items():
            if edge in kept:
                start, kind, end, ordinal = edge
                fixes.copies.append(
                    {"start": start, "type": kind, "end": end, "ordinal": ordinal, "keep": 1}
                )
                result.removed_relationships += copies
                found.add(start[:3])
        for start, kind, end, ordinal in odd:
            fixes.copies.append(
                {"start": start, "type": kind, "end": end, "ordinal": ordinal, "keep": 0}
            )
            result.removed_relationships += 1
            found.add(start[:3])
        result.buckets = sorted(found)
        result.removed += len(strays)  # in no bucket: removed after the rows, by _LEAVE_STRAYS

    def _loaded(self, store: Store, dataset_id: str) -> dict[str, int]:
        """Return the store generation the marker of each other dataset names.

        A dataset whose marker names no generation the store holds as the
        marker describes it, or that has no marker, is left out.
        """
        loaded: dict[str, int] = {}
        for other in store.datasets():
            marker = self.marker(other) if other != dataset_id else None
            if marker is None:
                continue
            for generation in store.generations(other):
                if marker == Marker(generation.number, generation.key_scheme, generation.created):
                    loaded[other] = generation.number
        return loaded

    def _dataset(self, dataset_id: str) -> Node | None:
        """Return the dataset's Dataset node as the database holds it; None when it holds none.

        One whose values cannot be read is drift that a repair writes over:
        it comes as a node of no label (:func:`_unread`).
        """
        parameters = {"dataset": _dataset_key(dataset_id)}
        with self._driver.session(database=self._database) as session:
            records = session.execute_read(_records, _READ_DATASETS[True], parameters)
        if not records:
            return None
        try:
            return _dataset_node(records[0]["node"])
        except _DRIFT:
            return _unread(parameters["dataset"])

    def _groups(self, dataset_id: str, prefixes: Sequence[str]) -> Iterator[_Group]:
        """Read what the database holds of a dataset in some buckets, a few buckets at a time.

        Args:
            dataset_id: The dataset.
            prefixes: The buckets' key prefixes, sorted.

        Yields:
            One group per :data:`_BUCKETS_PER_READ` prefixes, in order.
        """
        dataset = _dataset_key(dataset_id)
        held = self._dataset(dataset_id)
        for group in batched(prefixes, _BUCKETS_PER_READ):
            parameters = {"prefixes": list(group), "dataset": dataset}
            with self._driver.session(database=self._database) as session:
                members = session.execute_read(_records, _BUCKET_MEMBERS, parameters)
                edges = session.execute_read(_records, _BUCKET_RELATIONSHIPS, parameters)
            nodes = [_sorted(_bucket_node(record)) for record in members]
            # Whether another dataset filled a stub is decided from the store (filled_by_another
            # in _repairs), not from the node, whose drift only its holder's repair can fix.
            filled = {
                record["node"]["key"]: (_membership(record), record["others"])
                for record in members
                if record["others"]
            }
            if held is not None and held.key[:3] in group:
                nodes = sorted([*nodes, _sorted(held)], key=lambda node: node.key)
            fit: list[Record] = []
            odd: list[tuple[str, str, str, Any]] = []
            for record in edges:
                if not isinstance(record["end"], str):
                    continue  # its end is a member whose key falls in no bucket, which leaves
                ordinal = record["properties"].get("ordinal")
                # NaN is no ordinal: it equals nothing, so an unlink never matches it.
                fits = ordinal is None or (isinstance(ordinal, int | float) and ordinal == ordinal)
                if fits and _readable(record):
                    fit.append(record)
                elif record["type"] in _TYPES:
                    odd.append((record["start"], record["type"], record["end"], ordinal))
            kept = {
                (
                    record["start"],
                    record["type"],
                    record["end"],
                    record["properties"].get("ordinal"),
                )
                for record in fit
                if record["shared"]
            }
            rels = [_sorted(rel) for rel in _relationships(fit)]
            yield _Group(nodes, rels, filled, kept, odd)

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read the stored graph back as an IR stream.

        The Dataset node (or every one) comes first, then the members by key,
        ``batch_size`` nodes per chunk. Each relationship comes with the
        chunk of its later end. Each node has the provenance of its
        membership in the dataset read, or with no dataset, in the one with
        the lowest ``dataset_id``.

        Args:
            dataset_id: Read only this dataset's nodes and the relationships
                between them; None reads every node in a dataset.

        Yields:
            Chunks whose nodes and relationships follow the IR rules.

        Raises:
            ValueError: If a stored node has no type label of its flavor, or
                more than one.
            TypeError: If a value the spec owns is of no IR type, such as a
                date.
        """
        one = dataset_id is not None
        parameters: dict[str, Any] = {"dataset": None}
        if dataset_id is not None:
            parameters["dataset"] = _dataset_key(dataset_id)
        with self._driver.session(database=self._database) as session:
            records = session.execute_read(_records, _READ_DATASETS[one], parameters)
            datasets = [_dataset_node(record["node"]) for record in records]
            for start in range(0, len(datasets), self._batch_size):
                yield GraphChunk(datasets[start : start + self._batch_size])
            if not datasets:
                return
            parameters |= {"after": "", "limit": self._batch_size}
            while True:
                members, edges = session.execute_read(_page, one, parameters)
                if not members:
                    return
                nodes = [_member_node(record) for record in members]
                yield GraphChunk(nodes, _relationships(edges))
                parameters["after"] = nodes[-1].key


def _dataset_key(dataset_id: str) -> str:
    """Return the key of a dataset's Dataset node, as the frontends make it."""
    return urn.key(urn.Scoped(dataset_id, DATASET_LOCAL_ID))


def _batches(chunks: Iterable[GraphChunk], dataset_id: str) -> Iterator[_Batch]:
    """Check each chunk of a stream and turn it into the statements that write it."""
    dataset = _dataset_key(dataset_id)
    started = False
    seen: set[str] = set()
    for chunk in chunks:
        for node in chunk.nodes:
            where = f"{node.label} {node.key}"
            if not started and (node.label != _DATASET or node.key != dataset):
                raise ValueError(f"{where}: the stream must start with its dataset's Dataset node")
            if started and node.label == _DATASET:
                raise ValueError(f"{where}: a stream holds one Dataset node")
            started = True
        yield _batch(chunk, dataset_id, seen, create=False)


def _batch(chunk: GraphChunk, dataset_id: str, seen: set[str] | None, create: bool) -> _Batch:
    """Check one chunk and turn it into the statements that write it.

    Args:
        chunk: The chunk.
        dataset_id: The dataset every node joins.
        seen: The keys of the nodes the stream gave so far, which this adds
            the chunk's to; a relationship end not in it must be stored.
            None when every end must be stored.
        create: CREATE the rows instead of merging them.
    """
    dataset = _dataset_key(dataset_id)
    nodes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    provenance: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []
    labels: dict[str, _Label] = {}
    stubs = 0
    for node in chunk.nodes:
        owned = check_node(node, dataset_id)
        assert node.provenance is not None  # check_node refuses a node without one
        if seen is not None:
            seen.add(node.key)
        source = {
            "source": node.provenance.source,
            "flavor": node.provenance.flavor,
            "line": node.provenance.line,
        }
        flavor = _SYSTEM if node.label == _DATASET else node.provenance.flavor
        statement = model.NODE_CYPHER[flavor, node.label]
        row: dict[str, Any] = {"key": node.key, "identity": urn.text(node.identity)}
        if node.unresolved is None:
            row["content_hash"] = urn.content_hash(dict[str, object](node.properties))
            row |= _columns(node.properties, owned)
        else:
            statement = model.STUB_CYPHER[node.label]
            row["unresolved_reason"] = node.unresolved
            stubs += 1
        labels[node.key] = _Label(flavor, node.label, None if node.unresolved is None else row)
        nodes[_created(statement) if create else statement].append(row)
        if node.label == _DATASET:
            provenance.append({"key": node.key, **source})
        else:
            members.append({"key": node.key, "dataset": dataset, **source})

    relationships: dict[str, list[dict[str, Any]]] = defaultdict(list)
    ends: set[str] = set()
    for rel in chunk.relationships:
        owned = check_relationship(rel)
        ends.update(end for end in (rel.start, rel.end) if seen is None or end not in seen)
        row = {"start": rel.start, "end": rel.end, "resolution": rel.resolution}
        if rel.ordinal is not None:
            row["ordinal"] = rel.ordinal
        row |= _columns(rel.properties, owned)
        statement = model.RELATIONSHIP_CYPHER[rel.type]
        relationships[_created(statement) if create else statement].append(row)

    statements = [*nodes.items()]
    if provenance:
        statements.append((_DATASET_PROVENANCE, provenance))
    if members:
        statements.append((_created(_MEMBERSHIP) if create else _MEMBERSHIP, members))
    statements += relationships.items()
    return _Batch(
        statements,
        labels,
        sorted(ends),
        len(chunk.nodes),
        stubs,
        len(chunk.relationships),
        create,
        dataset,
    )


def _created(statement: str) -> str:
    """Return a MERGE statement's CREATE twin, for rows the database does not hold.

    A stub's ``ON CREATE SET`` becomes a plain ``SET``.
    """
    return statement.replace("MERGE ", "CREATE ", 1).replace("ON CREATE SET", "SET")


def _columns(properties: Mapping[str, Value], owned: Mapping[str, Property]) -> dict[str, Any]:
    """Return a row's columns for checked properties: a text ``p`` is ``p`` and ``p_lang``."""
    columns: dict[str, Any] = {}
    for name in owned:
        if name not in properties:
            continue
        value = properties[name]
        if isinstance(value, Text):
            columns[name], columns[name + _LANG] = value.value, value.lang
        else:
            columns[name] = value
    return columns


def _count(result: WriteResult, batch: _Batch) -> None:
    result.nodes += batch.nodes
    result.stubs += batch.stubs
    result.relationships += batch.relationships


def _check_ends(tx: ManagedTransaction, ends: list[str]) -> None:
    """Check that the relationship ends a chunk has not given itself are stored.

    Raises:
        ValueError: If one is not.
    """
    if ends:
        stored = {record["key"] for record in tx.run(_STORED_KEYS, keys=ends)}
        missing = [end for end in ends if end not in stored]
        if missing:
            raise ValueError(f"a relationship ends at no node: {', '.join(missing)}")


def _write(
    tx: ManagedTransaction,
    batch: _Batch,
    dataset: str | None = None,
    demote: AbstractSet[str] = frozenset(),
) -> None:
    """Write one chunk: set the type labels of its stored nodes, then run its statements.

    A real node drops any other type label of its flavor. A stub adds its
    label to a node with no type label of its flavor, one that only datasets
    of another flavor hold, so each dataset can read the node. A chunk that
    CREATEs its nodes has none stored. A node that would leave another
    dataset that holds it with no type label of that dataset's flavor, or
    two, is refused (:func:`ddigraph.lens.memory.check_held`).

    In a delta of the dataset whose Dataset node's key is ``dataset``, a
    stored node that dataset alone holds is written as new: if the chunk has
    it as a stub, or with another type label of any flavor, the properties
    the spec owns for its old labels go with those labels, and a stub then
    gets its label, ``:Unresolved``, its identity and its reason. A stub
    whose key is in ``demote`` is written so too, but keeps the type labels
    of the flavors of the other datasets that hold it.

    Raises:
        ValueError: If a relationship ends at a node neither the stream nor
            the database holds, or a node is refused; the transaction then
            writes nothing.
    """
    _check_ends(tx, batch.ends)
    if batch.labels and not batch.create:
        rows = [{"key": key} for key in batch.labels]
        added: dict[str, list[dict[str, str]]] = defaultdict(list)
        removed: dict[str, list[dict[str, str]]] = defaultdict(list)
        cleared: list[dict[str, Any]] = []
        stubs: dict[str, list[dict[str, Any]]] = defaultdict(list)
        stored = (
            tx.run(_STORED_LABELS, rows=rows, dataset=batch.dataset)
            if dataset is None
            else tx.run(_STORED_NODES, rows=rows, dataset=dataset)
        )
        for record in stored:
            key = record["key"]
            flavor, label, stub = batch.labels[key]
            alone = dataset is not None and (record["alone"] or key in demote)
            # A node a purge would delete keeps no type label of another flavor either.
            held = (_TYPED if alone else _LABELS[flavor]).intersection(record["labels"])
            # A demoted stub keeps those of the other datasets' flavors.
            others = {f for f in record["flavors"] if f != flavor} if key in demote else ()
            dropped = held.difference(*(_LABELS[f] for f in others))
            written = set(record["labels"])
            if stub is None or alone or not held:
                written = written - dropped | {label}
            check_held(written, record["flavors"], f"{label} {key}")
            if alone and stub is not None:
                stubs[label].append({**stub, "cleared": _cleared(held)})
            elif alone and held - {label}:
                cleared.append({"key": key, "cleared": _cleared(held - {label})})
            if stub is not None and not held:
                added[label].append({"key": key})
            elif stub is None or alone:
                for other in dropped - {label}:
                    removed[other].append({"key": key})
        if cleared:
            tx.run(_CLEAR, rows=cleared).consume()
        for label, stub_rows in stubs.items():
            tx.run(_RESET_STUB.format(label=label), rows=stub_rows).consume()
        for label, keys in added.items():
            tx.run(_ADD_LABEL.format(label=label), rows=keys).consume()
        for label, keys in removed.items():
            tx.run(_REMOVE_LABEL.format(label=label), rows=keys).consume()
    for statement, rows in batch.statements:
        tx.run(statement, rows=rows).consume()


def _cleared(labels: frozenset[str]) -> dict[str, None]:
    """Return the columns a node of these labels has, each None, so ``SET n +=`` removes them.

    They are ``content_hash``, ``unresolved_reason`` and every property the
    spec owns for the labels, in each flavor that has the label, a text
    property's ``_lang`` twin included.
    """
    names = {"content_hash", "unresolved_reason"}
    for flavor, flavor_labels in _LABELS.items():
        for label in flavor_labels & labels:
            for prop in model.NODE_PROPERTIES[flavor, label]:
                names.add(prop.name)
                if prop.type == "text":
                    names.add(prop.name + _LANG)
    return dict.fromkeys(sorted(names))


def _unlinks(rels: Iterable[Relationship], check: bool) -> dict[str, list[dict[str, Any]]]:
    """Group relationships to remove by the statement that removes them.

    Args:
        rels: The relationships. Each is of a type of the spec.
        check: Check each first; a relationship read from the database, as
            it holds it, may not fit its type, and is removed all the same.

    Raises:
        ValueError: If ``check`` and one breaks
            :func:`~ddigraph.lens.memory.check_relationship`.
    """
    statements: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rel in rels:
        if check:
            check_relationship(rel)
        ordinal = "= row.ordinal" if rel.ordinal is not None else "IS NULL"
        statement = _UNLINK.format(type=rel.type, ordinal=ordinal)
        statements[statement].append({"start": rel.start, "end": rel.end, "ordinal": rel.ordinal})
    return statements


def _unlink(
    tx: ManagedTransaction, statements: dict[str, list[dict[str, Any]]], dataset: str
) -> None:
    """Remove a batch of relationships, as :meth:`Neo4jLens.apply` removes them."""
    for statement, rows in statements.items():
        tx.run(statement, rows=rows, dataset=dataset).consume()


def _drop_marker(tx: ManagedTransaction, dataset_id: str) -> None:
    """Remove the dataset's ``:DDILoad`` marker, if it has one."""
    tx.run(_DROP_MARKER, dataset_id=dataset_id).consume()


def _counters(tx: ManagedTransaction, query: str, parameters: dict[str, Any]) -> SummaryCounters:
    return tx.run(query, parameters).consume().counters


def _records(tx: ManagedTransaction, query: str, parameters: dict[str, Any]) -> list[Record]:
    return list(tx.run(query, parameters))


def _page(
    tx: ManagedTransaction, one: bool, parameters: dict[str, Any]
) -> tuple[list[Record], list[Record]]:
    """Read a page of members, and the relationships that come with them."""
    members = _records(tx, _READ_MEMBERS[one], parameters)
    keys = [record["node"]["key"] for record in members]
    edges = _records(tx, _READ_RELATIONSHIPS[one], parameters | {"keys": keys}) if keys else []
    return members, edges


def _values(stored: Mapping[str, Any], owned: tuple[model.Property, ...]) -> dict[str, Value]:
    """Return the owned properties of a stored node or edge; ``p`` and ``p_lang`` are a Text.

    Raises:
        TypeError: If a value is of no IR type, such as a date.
    """
    values: dict[str, Value] = {}
    for prop in owned:
        value = _value(stored.get(prop.name))
        if value is not None and prop.type == "text":
            value = Text(value, _value(stored.get(prop.name + _LANG)))
        if value is not None:
            values[prop.name] = value
    return values


def _value(value: Any) -> Any:
    """Return a stored value, or raise TypeError if it is of no IR type, such as a date."""
    items = value if isinstance(value, list) else [value]
    if value is not None and not all(isinstance(item, str | int | float | bool) for item in items):
        raise TypeError(f"{value!r} is of no IR type")
    return value


def _provenance(stored: Mapping[str, Any]) -> Provenance:
    """Return the provenance a membership or a Dataset node keeps."""
    return Provenance(
        _value(stored["source"]), _value(stored["flavor"]), _value(stored.get("line"))
    )


def _dataset_node(stored: Mapping[str, Any]) -> Node:
    """Rebuild a Dataset node, with the provenance it keeps."""
    return _node(stored, _DATASET, _SYSTEM, _provenance(stored))


def _sorted[T: (Node, Relationship)](row: T) -> T:
    """Return a row with its property names sorted, as a store holds it."""
    return msgspec.structs.replace(row, properties=dict(sorted(row.properties.items())))


def _bucket_node(record: Record) -> Node:
    """Rebuild a member node as :func:`_member_node` does, or with no label when it cannot.

    A node with no type label of its flavor, or two, or with no identity,
    or a value of the wrong type, or ``:Unresolved`` without its reason or
    a reason without it, is drift that a repair writes over: it gets an
    empty label and identity, and no properties, so it differs from every
    node of a store.
    """
    try:
        node = _member_node(record)
    except _DRIFT:
        return _unread(record["node"]["key"])
    if ("Unresolved" in record["labels"]) != (node.unresolved is not None):
        return _unread(node.key)
    return node


def _membership(record: Record) -> Provenance | None:
    """Return the provenance of a member's membership in the dataset; None when it is drift."""
    try:
        return _provenance(min(record["memberships"], key=itemgetter("dataset_id")))
    except _DRIFT:
        return None


def _unread(key: str) -> Node:
    """Return a node of no label, identity or property: it differs from every node of a store."""
    return Node(key, "", urn.Scoped("", ""))


def _member_node(record: Record) -> Node:
    """Rebuild a member node, with the provenance of its membership in the lowest dataset."""
    stored = record["node"]
    provenance = _provenance(min(record["memberships"], key=itemgetter("dataset_id")))
    found = [label for label in record["labels"] if label in _LABELS[provenance.flavor]]
    if len(found) != 1:
        raise ValueError(f"node {stored['key']}: {len(found)} {provenance.flavor} labels {found}")
    return _node(stored, found[0], provenance.flavor, provenance)


def _node(stored: Mapping[str, Any], label: str, flavor: str, provenance: Provenance) -> Node:
    return Node(
        key=stored["key"],
        label=label,
        identity=urn.parse(stored["identity"]),
        properties=_values(stored, model.NODE_PROPERTIES[flavor, label]),
        provenance=provenance,
        unresolved=_value(stored.get("unresolved_reason")),
    )


def _relationships(records: list[Record]) -> list[Relationship]:
    """Rebuild a page's relationships of spec types, sorted by identity.

    Raises:
        TypeError: If a value the spec owns is of no IR type, such as a date.
    """
    found: list[Relationship] = []
    for record in records:
        spec = _TYPES.get(record["type"])
        if spec is None:
            continue
        stored = record["properties"]
        found.append(
            Relationship(
                type=record["type"],
                start=record["start"],
                end=record["end"],
                properties=_values(stored, spec.properties),
                ordinal=stored.get("ordinal"),
                resolution=_value(stored.get("resolution")),
            )
        )
    return sorted(found, key=_edge_order)


def _readable(record: Record) -> bool:
    """Return whether a relationship's resolution and the values the spec owns are of IR types."""
    try:
        _relationships([record])
    except TypeError:
        return False
    return True


def _edge_order(rel: Relationship) -> tuple[str, str, str, bool, int]:
    """Sort key for an edge's identity: an unordered edge before ordered ones."""
    return (rel.start, rel.type, rel.end, rel.ordinal is not None, rel.ordinal or 0)


def _edge_id(rel: Relationship) -> EdgeId:
    return (rel.start, rel.type, rel.end, rel.ordinal)


__all__ = ["ApplyResult", "Marker", "Neo4jLens", "RepairResult"]
