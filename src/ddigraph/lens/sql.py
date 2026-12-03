"""The SQL lens: the IR in plain tables, on PostgreSQL or DuckDB.

>>> import duckdb
>>> from ddigraph import ir
>>> from ddigraph.lens.sql import SQLLens
>>> lens = SQLLens(duckdb.connect())  # doctest: +SKIP
>>> lens.write(ir.parse("survey.xml", dataset_id="survey"), dataset_id="survey")  # doctest: +SKIP

:class:`SQLLens` takes a psycopg 3 connection (the ``postgres`` extra) or a
DuckDB one (the ``duckdb`` extra), and makes its tables there when it is
made, unless they are there already. Every name starts with ``ddigraph_``:

* ``ddigraph_nodes``: one row per node: ``key`` (the primary key),
  ``identity`` (:func:`ddigraph.urn.text`), ``unresolved_reason`` (stubs
  only), and the Dataset node's own provenance in ``source``, ``flavor``
  and ``line``.
* ``ddigraph_labels``: the type labels, ``(key, flavor, type_label)``. A
  node holds one type label per flavor (rule 3 of
  :mod:`ddigraph.lens.memory`). A label that several flavors share, such as
  ``Category``, is a row for each of them, so a join on ``(key, flavor)``
  gives each membership its label.
* ``ddigraph_properties``: one row per node and property, ``(key, name)``,
  with the value in the column of its type: ``string_value`` (a str
  property, or a text property's string, whose language is in
  ``language``), ``integer_value``, ``float_value``, ``boolean_value``, or
  ``list_value``, a list as JSON text.
* ``ddigraph_relationships``: ``(start_key, type, end_key, ordinal,
  resolution)``, one row per relationship, which ``(start_key, type,
  end_key, ordinal)`` identifies.
* ``ddigraph_relationship_properties``: a relationship's properties, by its
  identity, in the columns of ``ddigraph_properties``.
* ``ddigraph_memberships``: ``(dataset, key, source, flavor, line)``, one row
  per node and dataset that holds it, with the node's provenance there.

**Why a column per type, and not JSON.** A typed column keeps each value's
type with nothing to decode, and SQL compares, sorts and indexes it as the
type it is. JSON would not keep every type: PostgreSQL's ``jsonb`` holds a
number as a decimal, so the float ``1e+20`` would come back as an integer.
A text's language is a column of its own, so it stays as written. A list,
which a query only tests for, is JSON text that msgspec writes and reads,
which keeps each item's type.

**Strings** compare and sort by code point, as Python and the other lenses
compare them: PostgreSQL's columns use the ``"C"`` collation, and DuckDB
compares UTF-8 bytes by default. PostgreSQL cannot hold the character
U+0000, so psycopg refuses a value that holds it.

The lens follows every rule of :mod:`ddigraph.lens.memory`, with the
checks defined there. A write runs one transaction per chunk, so a refused
chunk writes nothing, and the chunks before it stay written. A property or
column the lens does not own is kept as it is: a row of
``ddigraph_properties`` under another name, or a column a user adds to
``ddigraph_nodes``. :meth:`SQLLens.apply` writes a store delta
(:meth:`ddigraph.store.Store.diff_rows`) as
:meth:`ddigraph.lens.neo4j.Neo4jLens.apply` does.

:mod:`ddigraph.query` runs on the lens (:func:`ddigraph.query.run`): plain
SQL on PostgreSQL, and on DuckDB, SQL/PGQ when the duckpgq extension is
loaded on the connection. The lens never installs an extension:
:meth:`SQLLens.property_graph` only makes the property graph over its
tables once duckpgq is loaded.
"""

from __future__ import annotations

import contextlib
from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from itertools import batched, groupby
from typing import TYPE_CHECKING, Any, Literal, NamedTuple, cast

import msgspec

from ddigraph import urn
from ddigraph.ir.model import GraphChunk, Node, Provenance, Relationship, Scalar, Text, Value
from ddigraph.lens import WriteResult
from ddigraph.lens.memory import (
    DATASET_LABEL,
    MEMBERSHIP_TYPE,
    EdgeId,
    check_node,
    check_relationship,
    chunked,
    edge_id,
    flavor_of,
    label_in,
    node_properties,
    relationship_properties,
    replaced,
    type_labels,
)
from ddigraph.lens.neo4j import ApplyResult
from ddigraph.schema._generated.model import LABELS, NODE_PROPERTIES, RELATIONSHIPS, Property

if TYPE_CHECKING:
    import duckdb
    import psycopg

    from ddigraph.store import Change

#: The databases the lens runs on.
type Dialect = Literal["postgres", "duckdb"]

#: The tables the lens makes, in the order it makes them.
TABLES = (
    "ddigraph_nodes",
    "ddigraph_labels",
    "ddigraph_properties",
    "ddigraph_relationships",
    "ddigraph_relationship_properties",
    "ddigraph_memberships",
)

#: The name of the property graph :meth:`SQLLens.property_graph` makes for duckpgq.
GRAPH = "ddigraph_graph"

#: The value columns of a property row, in order.
VALUE_COLUMNS = (
    "string_value",
    "integer_value",
    "float_value",
    "boolean_value",
    "language",
    "list_value",
)

# -- the one place the two databases differ: their column types ------------------------------

#: Each dialect's column types. PostgreSQL's text uses the "C" collation, so it compares and
#: sorts by code point, as DuckDB's VARCHAR does.
_TYPES: dict[Dialect, dict[str, str]] = {
    "postgres": {
        "text": 'text COLLATE "C"',
        "int": "bigint",
        "float": "double precision",
        "bool": "boolean",
    },
    "duckdb": {"text": "VARCHAR", "int": "BIGINT", "float": "DOUBLE", "bool": "BOOLEAN"},
}

_VALUES = (
    "  string_value {text},\n  integer_value {int},\n  float_value {float},\n"
    "  boolean_value {bool},\n  language {text},\n  list_value {text}"
)
_EDGE_COLUMNS = (
    "  start_key {text} NOT NULL,\n  type {text} NOT NULL,\n  end_key {text} NOT NULL,\n"
    "  ordinal {int}"
)
_DDL = (
    "CREATE TABLE IF NOT EXISTS ddigraph_nodes (\n  key {text} PRIMARY KEY,\n"
    "  identity {text} NOT NULL,\n  unresolved_reason {text},\n  source {text},\n"
    "  flavor {text},\n  line {int}\n)",
    "CREATE TABLE IF NOT EXISTS ddigraph_labels (\n  key {text} NOT NULL,\n"
    "  flavor {text} NOT NULL,\n  type_label {text} NOT NULL,\n"
    "  PRIMARY KEY (key, flavor, type_label)\n)",
    "CREATE TABLE IF NOT EXISTS ddigraph_properties (\n  key {text} NOT NULL,\n"
    f"  name {{text}} NOT NULL,\n{_VALUES},\n  PRIMARY KEY (key, name)\n)",
    f"CREATE TABLE IF NOT EXISTS ddigraph_relationships (\n{_EDGE_COLUMNS},\n"
    "  resolution {text}\n)",
    f"CREATE TABLE IF NOT EXISTS ddigraph_relationship_properties (\n{_EDGE_COLUMNS},\n"
    f"  name {{text}} NOT NULL,\n{_VALUES}\n)",
    "CREATE TABLE IF NOT EXISTS ddigraph_memberships (\n  dataset {text} NOT NULL,\n"
    "  key {text} NOT NULL,\n  source {text} NOT NULL,\n  flavor {text} NOT NULL,\n"
    "  line {int},\n  PRIMARY KEY (dataset, key)\n)",
    "CREATE INDEX IF NOT EXISTS ddigraph_labels_type_label ON ddigraph_labels (type_label)",
    "CREATE INDEX IF NOT EXISTS ddigraph_relationships_start\n"
    "  ON ddigraph_relationships (start_key, type, end_key)",
    "CREATE INDEX IF NOT EXISTS ddigraph_relationships_end ON ddigraph_relationships (end_key)",
    "CREATE INDEX IF NOT EXISTS ddigraph_relationship_properties_edge\n"
    "  ON ddigraph_relationship_properties (start_key, type, end_key)",
    "CREATE INDEX IF NOT EXISTS ddigraph_memberships_key ON ddigraph_memberships (key)",
)

#: The property graph duckpgq matches in: every node, and every relationship as an edge.
_PROPERTY_GRAPH = (
    f"CREATE OR REPLACE PROPERTY GRAPH {GRAPH}\n"
    "VERTEX TABLES (ddigraph_nodes LABEL ddigraph_node)\n"
    "EDGE TABLES (ddigraph_relationships\n"
    "  SOURCE KEY (start_key) REFERENCES ddigraph_nodes (key)\n"
    "  DESTINATION KEY (end_key) REFERENCES ddigraph_nodes (key)\n"
    "  LABEL ddigraph_relationship)"
)
_DUCKPGQ_LOADED = "SELECT 1 FROM duckdb_extensions() WHERE extension_name = 'duckpgq' AND loaded"

# -- statements: every value is a $n parameter. {keys} is a list of them, and {rows} a list
# of rows of them, (...), (...), so that one statement writes a whole batch.

#: What the database holds of some nodes: 0 rows give their labels, 1 rows their
#: memberships' datasets and flavors, 2 rows their properties' names, and a 3 row that
#: the node is stored.
_STATES = (
    "SELECT 0, key, type_label, NULL FROM ddigraph_labels WHERE key IN ({keys})\n"
    "UNION ALL SELECT 1, key, dataset, flavor FROM ddigraph_memberships WHERE key IN ({keys})\n"
    "UNION ALL SELECT 2, key, name, NULL FROM ddigraph_properties WHERE key IN ({keys})\n"
    "UNION ALL SELECT 3, key, NULL, NULL FROM ddigraph_nodes WHERE key IN ({keys})"
)
_STORED = "SELECT key FROM ddigraph_nodes WHERE key IN ({keys})"
#: The relationships that start at some nodes, by identity.
_EDGES_FROM = (
    "SELECT start_key, type, end_key, ordinal FROM ddigraph_relationships\n"
    "WHERE start_key IN ({keys})"
)

# A write knows, from what it read in its own transaction, which rows are stored: it
# inserts the new ones and updates the others. A list of rows that is no table's casts
# each value, so that a column of NULLs has a type.
_DELETE_LABELS = "DELETE FROM ddigraph_labels WHERE key IN ({keys})"
_INSERT_LABELS = "INSERT INTO ddigraph_labels (key, flavor, type_label) VALUES {rows}"
_INSERT_NODES = (
    "INSERT INTO ddigraph_nodes (key, identity, unresolved_reason, source, flavor, line)\n"
    "VALUES {rows}"
)
_NODE_TYPES = ("TEXT", "TEXT", "TEXT", "TEXT", "TEXT", "BIGINT")
_UPDATE_NODES = (
    "UPDATE ddigraph_nodes AS n SET identity = d.identity,\n"
    "  unresolved_reason = d.unresolved_reason, source = d.source, flavor = d.flavor,\n"
    "  line = d.line\n"
    "FROM (VALUES {rows}) AS d (key, identity, unresolved_reason, source, flavor, line)\n"
    "WHERE n.key = d.key"
)
_DELETE_PROPERTIES = (
    "DELETE FROM ddigraph_properties AS p WHERE EXISTS (\n"
    "  SELECT 1 FROM (VALUES {rows}) AS d (key, name) WHERE d.key = p.key AND d.name = p.name\n"
    ")"
)
_INSERT_PROPERTIES = (
    f"INSERT INTO ddigraph_properties (key, name, {', '.join(VALUE_COLUMNS)})\nVALUES {{rows}}"
)
_INSERT_MEMBERSHIPS = (
    "INSERT INTO ddigraph_memberships (dataset, key, source, flavor, line) VALUES {rows}"
)
_MEMBERSHIP_TYPES = ("TEXT", "TEXT", "TEXT", "TEXT", "BIGINT")
_UPDATE_MEMBERSHIPS = (
    "UPDATE ddigraph_memberships AS m SET source = d.source, flavor = d.flavor, line = d.line\n"
    "FROM (VALUES {rows}) AS d (dataset, key, source, flavor, line)\n"
    "WHERE m.dataset = d.dataset AND m.key = d.key"
)

#: The relationship r is the row d of a list of rows: the same identity.
_SAME_EDGE = (
    "r.start_key = d.start_key AND r.type = d.type AND r.end_key = d.end_key\n"
    "  AND r.ordinal IS NOT DISTINCT FROM d.ordinal"
)
_EDGE_TYPES = ("TEXT", "TEXT", "TEXT", "BIGINT", "TEXT")
_DELETE_EDGE_PROPERTIES = (
    "DELETE FROM ddigraph_relationship_properties AS r WHERE EXISTS (\n"
    "  SELECT 1 FROM (VALUES {rows}) AS d (start_key, type, end_key, ordinal, name)\n"
    f"  WHERE {_SAME_EDGE} AND r.name = d.name\n"
    ")"
)
_INSERT_RELATIONSHIPS = (
    "INSERT INTO ddigraph_relationships (start_key, type, end_key, ordinal, resolution)\n"
    "VALUES {rows}"
)
_UPDATE_RELATIONSHIPS = (
    "UPDATE ddigraph_relationships AS r SET resolution = d.resolution\n"
    "FROM (VALUES {rows}) AS d (start_key, type, end_key, ordinal, resolution)\n"
    f"WHERE {_SAME_EDGE}"
)
_INSERT_EDGE_PROPERTIES = (
    "INSERT INTO ddigraph_relationship_properties\n"
    f"  (start_key, type, end_key, ordinal, name, {', '.join(VALUE_COLUMNS)})\n"
    "VALUES {rows}"
)

# Read: keyed by whether one dataset ($1) is read (True) or all (False). The keys of a
# dataset are its members and its Dataset node, which is no member and names it.
_IN_DATASET = (
    "SELECT key FROM ddigraph_memberships WHERE dataset = $1\n"
    "  UNION SELECT p.key FROM ddigraph_properties AS p\n"
    "  JOIN ddigraph_labels AS l ON l.key = p.key AND l.type_label = 'Dataset'\n"
    "  WHERE p.name = 'dataset_id' AND p.string_value = $1"
)
_NODE_COLUMNS = "key, identity, unresolved_reason, source, flavor, line"
_PROPERTY_COLUMNS = f"key, name, {', '.join(VALUE_COLUMNS)}"
_EDGE_PROPERTY_COLUMNS = f"start_key, type, end_key, ordinal, name, {', '.join(VALUE_COLUMNS)}"
_READ: dict[bool, tuple[str, str, str, str, str, str]] = {
    True: (
        f"SELECT {_NODE_COLUMNS} FROM ddigraph_nodes WHERE key IN ({_IN_DATASET})",
        f"SELECT key, type_label FROM ddigraph_labels WHERE key IN ({_IN_DATASET})",
        f"SELECT {_PROPERTY_COLUMNS} FROM ddigraph_properties WHERE key IN ({_IN_DATASET})",
        "SELECT key, dataset, source, flavor, line FROM ddigraph_memberships WHERE dataset = $1",
        "SELECT start_key, type, end_key, ordinal, resolution FROM ddigraph_relationships\n"
        f"WHERE start_key IN ({_IN_DATASET}) AND end_key IN ({_IN_DATASET})",
        f"SELECT {_EDGE_PROPERTY_COLUMNS} FROM ddigraph_relationship_properties\n"
        f"WHERE start_key IN ({_IN_DATASET}) AND end_key IN ({_IN_DATASET})",
    ),
    False: (
        f"SELECT {_NODE_COLUMNS} FROM ddigraph_nodes",
        "SELECT key, type_label FROM ddigraph_labels",
        f"SELECT {_PROPERTY_COLUMNS} FROM ddigraph_properties",
        "SELECT key, dataset, source, flavor, line FROM ddigraph_memberships",
        "SELECT start_key, type, end_key, ordinal, resolution FROM ddigraph_relationships",
        f"SELECT {_EDGE_PROPERTY_COLUMNS} FROM ddigraph_relationship_properties",
    ),
}

# Purge: the dataset's members that no other dataset holds, and its Dataset node.
_PURGED = (
    "SELECT m.key FROM ddigraph_memberships AS m WHERE m.dataset = $1\n"
    "  AND NOT EXISTS (\n"
    "    SELECT 1 FROM ddigraph_memberships AS o WHERE o.key = m.key AND o.dataset <> $1\n"
    "  )\n"
    "UNION SELECT p.key FROM ddigraph_properties AS p\n"
    "JOIN ddigraph_labels AS l ON l.key = p.key AND l.type_label = 'Dataset'\n"
    "WHERE p.name = 'dataset_id' AND p.string_value = $1\n"
    "  AND NOT EXISTS (SELECT 1 FROM ddigraph_memberships AS o WHERE o.key = p.key)"
)
_LEAVE_DATASET = "DELETE FROM ddigraph_memberships WHERE dataset = $1"
# What deleting nodes deletes, the edges to and from them included: {keys} are $1 to $n.
_DELETE_NODES = (
    "DELETE FROM ddigraph_relationship_properties\n"
    "WHERE start_key IN ({keys}) OR end_key IN ({keys})",
    "DELETE FROM ddigraph_relationships WHERE start_key IN ({keys}) OR end_key IN ({keys})",
    "DELETE FROM ddigraph_properties WHERE key IN ({keys})",
    "DELETE FROM ddigraph_labels WHERE key IN ({keys})",
    "DELETE FROM ddigraph_memberships WHERE key IN ({keys})",
    "DELETE FROM ddigraph_nodes WHERE key IN ({keys})",
)

# A delta. A node or relationship another dataset holds is that dataset's too, so each
# keeps what a purge of this dataset would keep: d.dataset is the dataset of the delta.
_KEPT = (
    "EXISTS (SELECT 1 FROM ddigraph_memberships AS a\n"
    "    WHERE a.key = d.start_key AND a.dataset <> d.dataset)\n"
    "  AND EXISTS (SELECT 1 FROM ddigraph_memberships AS b\n"
    "    WHERE b.key = d.end_key AND b.dataset <> d.dataset)"
)
_UNLINK = tuple(
    f"DELETE FROM {table} AS r WHERE EXISTS (\n"
    "  SELECT 1 FROM (VALUES {rows}) AS d (start_key, type, end_key, ordinal, dataset)\n"
    f"  WHERE {_SAME_EDGE}\n  AND NOT ({_KEPT})\n"
    ")"
    for table in ("ddigraph_relationship_properties", "ddigraph_relationships")
)
# Of the nodes that leave the dataset ($1), those no other dataset holds: {keys} from $2.
_GONE = (
    "SELECT m.key FROM ddigraph_memberships AS m\n"
    "WHERE m.dataset = $1 AND m.key IN ({keys}) AND NOT EXISTS (\n"
    "  SELECT 1 FROM ddigraph_memberships AS o WHERE o.key = m.key AND o.dataset <> $1\n"
    ")"
)
_LEAVE = "DELETE FROM ddigraph_memberships WHERE dataset = $1 AND key IN ({keys})"

#: The most keys, or rows, one statement lists.
_KEYS_PER_STATEMENT = 1000
_ROWS_PER_STATEMENT = 500

#: The order :meth:`SQLLens.apply` writes a delta's kinds of row in.
_PHASES: dict[str, int] = {
    "removed_relationship": 0,
    "removed": 1,
    "added": 2,
    "changed": 2,
    "added_relationship": 3,
}

#: Label -> the flavors that have it, each a row of ddigraph_labels.
_FLAVORS: dict[str, tuple[str, ...]] = {}
for _flavor, _labels in sorted(LABELS.items()):
    for _label in _labels:
        _FLAVORS[_label] = (*_FLAVORS.get(_label, ()), _flavor)

#: The relationship types a stream may hold; a read leaves out any other.
_STREAM_TYPES = frozenset(spec.type for spec in RELATIONSHIPS) - {MEMBERSHIP_TYPE}

#: A property row's values, in :data:`VALUE_COLUMNS` order.
type _Values = tuple[str | None, int | None, float | None, bool | None, str | None, str | None]

_decode_list = msgspec.json.Decoder(list[str | int | float | bool]).decode


class _State(NamedTuple):
    """What the database holds of a node a write is given."""

    stored: bool  # it has a row in ddigraph_nodes
    labels: list[str]  # its type labels, sorted
    flavors: list[str]  # the flavors of the other datasets that hold it
    member: bool  # the dataset written holds it
    alone: bool  # in a delta, the dataset alone holds it, so a purge of it would delete it
    names: frozenset[str]  # the names of its stored properties


_NEW = _State(False, [], [], False, False, frozenset())


class _Database:
    """A psycopg or DuckDB connection, behind the few calls the lens makes."""

    def __init__(self, connection: object) -> None:
        root = type(connection).__module__.partition(".")[0]
        self.connection = connection
        if root == "psycopg":
            import psycopg

            self.dialect: Dialect = "postgres"
            self._postgres = cast("psycopg.Connection[Any]", connection)
            self._cursor = psycopg.RawCursor(self._postgres)
        elif root in ("duckdb", "_duckdb"):
            self.dialect = "duckdb"
            self._duckdb = cast("duckdb.DuckDBPyConnection", connection)
        else:
            raise TypeError(
                f"The SQL lens takes a psycopg or a DuckDB connection, not a "
                f"{type(connection).__name__}"
            )

    def rows(self, sql: str, parameters: Sequence[object] = ()) -> list[tuple[Any, ...]]:
        """Run a statement, and return the rows it gives; a DELETE gives none on PostgreSQL."""
        if self.dialect == "postgres":
            self._cursor.execute(sql, parameters or None)
            return [] if self._cursor.description is None else self._cursor.fetchall()
        rows: list[tuple[Any, ...]] = self._duckdb.execute(sql, parameters or None).fetchall()
        return rows

    def run(self, sql: str, parameters: Sequence[object] = ()) -> None:
        """Run a statement that gives no rows."""
        if self.dialect == "postgres":
            self._cursor.execute(sql, parameters or None)
        else:
            self._duckdb.execute(sql, parameters or None)

    def keys(self, template: str, keys: Sequence[str]) -> list[tuple[Any, ...]]:
        """Run a statement whose ``{keys}`` lists keys, a batch of keys at a time.

        Returns:
            The rows it gives, of every batch.
        """
        found: list[tuple[Any, ...]] = []
        for part in batched(keys, _KEYS_PER_STATEMENT):
            found += self.rows(template.format(keys=_marks(len(part))), part)
        return found

    def batch(
        self, template: str, rows: Sequence[Sequence[object]], types: Sequence[str] = ()
    ) -> None:
        """Run a statement whose ``{rows}`` lists rows, a batch of rows at a time.

        Args:
            template: The statement.
            rows: The rows of parameters, all of one length.
            types: The SQL type of each column, cast in every row, for a list
                of rows that is no table's (its NULLs have no type otherwise);
                empty for none.
        """
        for part in batched(rows, _ROWS_PER_STATEMENT):
            listed, parameters = [], []
            for row in part:
                marks = []
                for at, value in enumerate(row):
                    parameters.append(value)
                    mark = f"${len(parameters)}"
                    marks.append(f"CAST({mark} AS {types[at]})" if types else mark)
                listed.append(f"({', '.join(marks)})")
            self.run(template.format(rows=", ".join(listed)), parameters)

    @contextlib.contextmanager
    def transaction(self) -> Iterator[None]:
        """Run a block in a transaction: committed when it ends, rolled back when it raises."""
        if self.dialect == "postgres":
            with self._postgres.transaction():
                yield
            return
        self._duckdb.begin()
        try:
            yield
        except BaseException:
            self._duckdb.rollback()
            raise
        self._duckdb.commit()


class _Writes:
    """The rows a chunk writes, each kind in one batch; a key or edge comes once."""

    def __init__(self) -> None:
        self.keys: set[str] = set()
        self.edges: set[EdgeId] = set()
        self.relabelled: list[str] = []
        self.labels: list[tuple[str, str, str]] = []
        self.new_nodes: list[tuple[str, str, str | None, str | None, str | None, int | None]] = []
        self.nodes: list[tuple[str, str, str | None, str | None, str | None, int | None]] = []
        self.dropped: list[tuple[str, str]] = []
        self.properties: list[tuple[object, ...]] = []
        self.new_memberships: list[tuple[str, str, str, str, int | None]] = []
        self.memberships: list[tuple[str, str, str, str, int | None]] = []
        self.dropped_edge_properties: list[tuple[object, ...]] = []
        self.new_relationships: list[tuple[object, ...]] = []
        self.relationships: list[tuple[object, ...]] = []
        self.edge_properties: list[tuple[object, ...]] = []

    def node(
        self,
        node: Node,
        owned: dict[str, Property],
        labels: list[str],
        state: _State,
        dataset_id: str,
    ) -> None:
        """Add a checked node, with the type labels it ends with (rules 1 and 3).

        A real node sets every property the spec owns for its label, and a
        stub sets nothing on a stored node. A node the dataset alone holds,
        in a delta, is written as new: the properties its old labels own go.
        """
        assert node.provenance is not None  # check_node refuses a node without one
        key, provenance = node.key, node.provenance
        self.keys.add(key)
        if state.stored:
            self.relabelled.append(key)
        self.labels += [
            (key, flavor, label) for label in labels for flavor in _FLAVORS.get(label, ())
        ]
        if node.unresolved is None or not state.stored or state.alone:
            own: tuple[str | None, str | None, int | None] = (None, None, None)
            if node.label == DATASET_LABEL:  # it keeps its own provenance
                own = (provenance.source, provenance.flavor, provenance.line)
            row = (key, urn.text(node.identity), node.unresolved, *own)
            (self.nodes if state.stored else self.new_nodes).append(row)
            cleared = set(replaced(owned)) | (_owned_names(state.labels) if state.alone else set())
            self.dropped += [(key, name) for name in sorted(cleared & state.names)]
            self.properties += [
                (key, name, *_columns(value)) for name, value in node.properties.items()
            ]
        if node.label != DATASET_LABEL:
            membership = (dataset_id, key, provenance.source, provenance.flavor, provenance.line)
            (self.memberships if state.member else self.new_memberships).append(membership)

    def relationship(self, rel: Relationship, owned: dict[str, Property], stored: bool) -> None:
        """Add a checked relationship (rule 4), which is ``stored`` or new."""
        identity = edge_id(rel)
        self.edges.add(identity)
        self.dropped_edge_properties += [(*identity, name) for name in owned]
        row = (*identity, rel.resolution)
        (self.relationships if stored else self.new_relationships).append(row)
        self.edge_properties += [
            (*identity, name, *_columns(value)) for name, value in rel.properties.items()
        ]

    def run(self, db: _Database) -> None:
        """Write every row, each kind in one statement per batch, in an order that works."""
        db.keys(_DELETE_LABELS, self.relabelled)
        db.batch(_INSERT_LABELS, self.labels)
        db.batch(_INSERT_NODES, self.new_nodes)
        db.batch(_UPDATE_NODES, self.nodes, _NODE_TYPES)
        db.batch(_DELETE_PROPERTIES, self.dropped, ("TEXT", "TEXT"))
        db.batch(_INSERT_PROPERTIES, self.properties)
        db.batch(_INSERT_MEMBERSHIPS, self.new_memberships)
        db.batch(_UPDATE_MEMBERSHIPS, self.memberships, _MEMBERSHIP_TYPES)
        db.batch(_DELETE_EDGE_PROPERTIES, self.dropped_edge_properties, _EDGE_TYPES)
        db.batch(_INSERT_RELATIONSHIPS, self.new_relationships)
        db.batch(_UPDATE_RELATIONSHIPS, self.relationships, _EDGE_TYPES)
        db.batch(_INSERT_EDGE_PROPERTIES, self.edge_properties)


class SQLLens:
    """The Lens over plain tables in PostgreSQL or DuckDB.

    Making the lens makes its tables and indexes, unless they are there
    already (:meth:`ddl`), in a transaction of its own.

    Args:
        connection: A psycopg 3 connection, or a DuckDB one. The lens runs
            each write, purge and read in a transaction of its own, so a
            psycopg connection works in autocommit mode or not.
        batch_size: The rows per transaction that :meth:`apply` writes.

    Raises:
        TypeError: If the connection is neither.
        ValueError: If ``batch_size`` is below 1.
    """

    def __init__(self, connection: object, *, batch_size: int = 1000) -> None:
        if batch_size < 1:
            raise ValueError(f"batch_size must be 1 or more, not {batch_size}")
        self._db = _Database(connection)
        self._batch_size = batch_size
        self._graph = False
        with self._db.transaction():
            for statement in self.ddl():
                self._db.run(statement)

    @property
    def connection(self) -> object:
        """The connection the lens runs its statements on."""
        return self._db.connection

    @property
    def dialect(self) -> Dialect:
        """``postgres`` or ``duckdb``: the database of the connection."""
        return self._db.dialect

    def ddl(self) -> list[str]:
        """Return the statements that make the tables and indexes, each ``IF NOT EXISTS``."""
        return [statement.format(**_TYPES[self.dialect]) for statement in _DDL]

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Write a stream, one transaction per chunk, adding each node to the dataset.

        Args:
            chunks: The stream, as a frontend yields it.
            dataset_id: The dataset every node joins.
            dry_run: Make the same checks and counts, and write nothing.

        Returns:
            What was written: every node and relationship of the stream.

        Raises:
            ValueError: If the stream breaks a rule of :mod:`ddigraph.lens.memory`;
                the chunk it is in writes nothing, and the ones before it stay.
        """
        result = WriteResult(dry_run=dry_run)
        seen: set[str] = set()
        for chunk in chunks:
            with self._db.transaction():
                self._put(chunk, dataset_id, seen, result, dry_run=dry_run)
        return result

    def apply(
        self, changes: Iterable[tuple[Change, Node | Relationship]], *, dataset_id: str
    ) -> ApplyResult:
        """Apply a store delta to the dataset, ``batch_size`` rows per transaction.

        ``changes`` is :meth:`ddigraph.store.Store.diff_rows`, or a whole
        generation (:meth:`ddigraph.store.Store.changes` from 0). Rows of one
        kind go in batches, in the order given, as
        :meth:`ddigraph.lens.neo4j.Neo4jLens.apply` writes them:

        * a removed relationship goes, unless another dataset holds both of
          its ends, as a purge would keep it;
        * a removed node leaves the dataset, and is deleted, with its
          relationships, when no other dataset holds it;
        * an added or changed node is written as :meth:`write` writes it,
          but a stored node that this dataset alone holds is written as new:
          its other type labels go, with the properties each owns, so a node
          the file turned into a stub becomes one;
        * an added relationship is written; both ends must be stored.

        A delta stopped part way and applied again from its start gives the
        graph a whole one gives.

        Args:
            changes: The rows, each with its kind.
            dataset_id: The dataset.

        Returns:
            The rows of each kind written.

        Raises:
            ValueError: If a row breaks the checks of :meth:`write`, or a
                relationship's end is not stored; its batch writes nothing.
        """
        result = ApplyResult()
        for phase, group in groupby(changes, key=lambda change: _PHASES[change[0]]):
            for rows in batched((row for _, row in group), self._batch_size):
                with self._db.transaction():
                    if phase == 0:
                        self._unlink(cast(tuple[Relationship, ...], rows), dataset_id)
                        result.relationships_removed += len(rows)
                    elif phase == 1:
                        keys = [row.key for row in cast(tuple[Node, ...], rows)]
                        self._delete(self._leave(keys, dataset_id))
                        result.nodes_removed += len(rows)
                    else:
                        written = WriteResult()
                        chunk = (
                            GraphChunk(nodes=cast(list[Node], list(rows)))
                            if phase == 2
                            else GraphChunk(relationships=cast(list[Relationship], list(rows)))
                        )
                        self._put(chunk, dataset_id, None, written, delta=True)
                        result.nodes += written.nodes
                        result.stubs += written.stubs
                        result.relationships += written.relationships
        return result

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds (rule 5).

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted, the Dataset node included.
        """
        with self._db.transaction():
            gone = [key for (key,) in self._db.rows(_PURGED, [dataset_id])]
            self._db.run(_LEAVE_DATASET, [dataset_id])
            self._delete(gone)
        return len(gone)

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read one dataset, or everything, as an IR stream (rule 2).

        Args:
            dataset_id: The dataset to read; None reads everything.

        Yields:
            The chunks.

        Raises:
            ValueError: If a stored node has no type label of its flavor, or
                more than one.
        """
        parameters = [] if dataset_id is None else [dataset_id]
        with self._db.transaction():
            found = [self._db.rows(statement, parameters) for statement in _READ[bool(parameters)]]
        node_rows, label_rows, property_rows, membership_rows, edge_rows, edge_property_rows = found
        labels: dict[str, set[str]] = defaultdict(set)  # a label shared by flavors is two rows
        for key, label in label_rows:
            labels[key].add(label)
        values: dict[str, dict[str, _Values]] = defaultdict(dict)
        for key, name, *value in property_rows:
            values[key][name] = cast(_Values, tuple(value))
        held: dict[str, dict[str, Provenance]] = defaultdict(dict)
        for key, dataset, source, flavor, line in membership_rows:
            held[key][dataset] = Provenance(source, flavor, line)

        nodes = []
        for key, identity, reason, source, flavor, line in node_rows:
            memberships = held.get(key)
            if memberships:
                provenance = memberships[min(memberships)]
            else:  # a Dataset node, which keeps its own provenance and names its dataset
                named = values[key].get("dataset_id", _EMPTY)[0]
                if DATASET_LABEL not in labels[key] or dataset_id not in (None, named):
                    continue
                provenance = Provenance(source, flavor, line)
            label = label_in(labels[key], provenance, key)
            owned = node_properties(label, flavor_of(label, provenance))
            nodes.append(
                Node(
                    key=key,
                    label=label,
                    identity=urn.parse(identity),
                    properties=_properties(values[key], owned),
                    provenance=provenance,
                    unresolved=reason,
                )
            )

        keys = {node.key for node in nodes}
        edge_values: dict[EdgeId, dict[str, _Values]] = defaultdict(dict)
        for start, type_, end, ordinal, name, *value in edge_property_rows:
            edge_values[start, type_, end, ordinal][name] = cast(_Values, tuple(value))
        relationships = [
            Relationship(
                type=type_,
                start=start,
                end=end,
                properties=_properties(
                    edge_values[start, type_, end, ordinal], relationship_properties(type_)
                ),
                ordinal=ordinal,
                resolution=resolution,
            )
            for start, type_, end, ordinal, resolution in edge_rows
            if start in keys and end in keys and type_ in _STREAM_TYPES
        ]
        yield from chunked(nodes, relationships)

    def fetch(self, sql: str, parameters: Sequence[object] = ()) -> list[tuple[Any, ...]]:
        """Run a statement that gives rows, such as a query of :func:`ddigraph.query.to_sql`.

        Args:
            sql: The statement, its parameters written ``$1``, ``$2``...
            parameters: Its parameters, in order.

        Returns:
            Its rows, each a tuple, from a transaction of its own.
        """
        with self._db.transaction():
            return self._db.rows(sql, parameters)

    def property_graph(self) -> bool:
        """Make the property graph that :func:`ddigraph.query.to_pgq` matches in, if it can.

        The graph, ``ddigraph_graph``, has every row of ``ddigraph_nodes``
        as a vertex labelled ``ddigraph_node``, and every row of
        ``ddigraph_relationships`` as an edge labelled
        ``ddigraph_relationship``. The lens makes it once, on DuckDB, when
        the duckpgq extension is loaded on the connection. It never installs
        or loads the extension: run ``INSTALL duckpgq FROM community`` and
        ``LOAD duckpgq`` on the connection first.

        Returns:
            Whether the graph is there: False on PostgreSQL, and on DuckDB
            without duckpgq loaded.
        """
        if self.dialect != "duckdb" or not self._db.rows(_DUCKPGQ_LOADED):
            return False
        if not self._graph:
            self._db.run(_PROPERTY_GRAPH)
            self._graph = True
        return True

    # -- the steps -------------------------------------------------------------------------

    def _put(
        self,
        chunk: GraphChunk,
        dataset_id: str,
        seen: set[str] | None,
        result: WriteResult,
        *,
        dry_run: bool = False,
        delta: bool = False,
    ) -> None:
        """Check one chunk and write it, in the transaction open, counting it in ``result``.

        Args:
            chunk: The chunk.
            dataset_id: The dataset every node joins.
            seen: The keys of the nodes the stream gave so far, which this adds
                the chunk's to; a relationship end not in it must be stored.
                None when every end must be stored.
            result: The counts, which this adds the chunk's to.
            dry_run: Check and count, and write nothing.
            delta: Write a stored node that the dataset alone holds as new,
                as :meth:`apply` does.
        """
        nodes = [(node, check_node(node, dataset_id)) for node in chunk.nodes]
        states = self._states([node.key for node, _ in nodes], dataset_id, delta)
        writes = _Writes()
        for node, owned in nodes:
            if seen is not None:
                seen.add(node.key)
            result.nodes += 1
            result.stubs += node.unresolved is not None
            if dry_run:
                state = states.get(node.key, _NEW)
                type_labels(state.labels, node, state.flavors)
                continue
            if node.key in writes.keys:  # a key twice in one chunk: write the first one first
                self._flush(writes)
                writes = _Writes()
                states |= self._states([node.key], dataset_id, delta)
            state = states.get(node.key, _NEW)
            labels = type_labels([] if state.alone else state.labels, node, state.flavors)
            writes.node(node, owned, labels, state, dataset_id)

        edges = [(rel, check_relationship(rel)) for rel in chunk.relationships]
        ends = {
            e for rel, _ in edges for e in (rel.start, rel.end) if seen is None or e not in seen
        }
        missing = ends - self._stored(sorted(ends))
        stored = set() if dry_run else self._edges_from([rel.start for rel, _ in edges])
        for rel, owned in edges:
            for end in (rel.start, rel.end):
                if end in missing:
                    raise ValueError(f"{rel.type} {rel.start} -> {rel.end}: no node {end}")
            result.relationships += 1
            if dry_run:
                continue
            if edge_id(rel) in writes.edges:  # an edge twice in one chunk: the later one wins
                self._flush(writes)
                writes = _Writes()
            writes.relationship(rel, owned, edge_id(rel) in stored)
            stored.add(edge_id(rel))
        if not dry_run:
            self._flush(writes)

    def _flush(self, writes: _Writes) -> None:
        writes.run(self._db)

    def _states(self, keys: list[str], dataset_id: str, delta: bool) -> dict[str, _State]:
        """Return what the database holds of each of some nodes, by key.

        ``alone`` is set only for a ``delta``, and never for a node another
        dataset also holds.
        """
        stored: set[str] = set()
        labels: dict[str, set[str]] = defaultdict(set)
        flavors: dict[str, list[str]] = defaultdict(list)
        member: set[str] = set()
        names: dict[str, set[str]] = defaultdict(set)
        for kind, key, name, flavor in self._db.keys(_STATES, list(dict.fromkeys(keys))):
            if kind == 0:
                labels[key].add(name)
            elif kind == 2:
                names[key].add(name)
            elif kind == 3:
                stored.add(key)
            elif name == dataset_id:
                member.add(key)
            else:
                flavors[key].append(flavor)
        return {
            key: _State(
                key in stored,
                sorted(labels[key]),
                flavors[key],
                key in member,
                delta and key in member and not flavors[key],
                frozenset(names[key]),
            )
            for key in keys
        }

    def _stored(self, keys: list[str]) -> set[str]:
        """Return the keys, of those given, of the nodes that are stored."""
        return {key for (key,) in self._db.keys(_STORED, keys)}

    def _edges_from(self, keys: list[str]) -> set[EdgeId]:
        """Return the identities of the relationships that start at some nodes."""
        found = self._db.keys(_EDGES_FROM, list(dict.fromkeys(keys)))
        return {(start, type_, end, ordinal) for start, type_, end, ordinal in found}

    def _delete(self, keys: list[str]) -> None:
        """Delete nodes, with everything of theirs: the edges to and from them included."""
        for statement in _DELETE_NODES:
            self._db.keys(statement, keys)

    def _unlink(self, rels: Sequence[Relationship], dataset_id: str) -> None:
        """Remove relationships as :meth:`apply` removes them, after checking each."""
        for rel in rels:
            check_relationship(rel)
        rows = [(*edge_id(rel), dataset_id) for rel in rels]
        for statement in _UNLINK:
            self._db.batch(statement, rows, _EDGE_TYPES)

    def _leave(self, keys: list[str], dataset_id: str) -> list[str]:
        """Take nodes out of the dataset, and return those no other dataset holds."""
        gone: list[str] = []
        for part in batched(keys, _KEYS_PER_STATEMENT):
            marks = _marks(len(part), first=2)
            gone += [key for (key,) in self._db.rows(_GONE.format(keys=marks), [dataset_id, *part])]
            self._db.run(_LEAVE.format(keys=marks), [dataset_id, *part])
        return gone


#: The values of a property a row does not hold.
_EMPTY: _Values = (None, None, None, None, None, None)


def _marks(count: int, *, first: int = 1) -> str:
    """Return ``count`` parameter marks from ``$first``: ``$1, $2, $3``."""
    return ", ".join(f"${at}" for at in range(first, first + count))


def _owned_names(labels: Iterable[str]) -> set[str]:
    """Return the names of the properties the spec owns for some labels, in every flavor."""
    return {
        prop.name
        for label in labels
        for flavor in _FLAVORS.get(label, ())
        for prop in NODE_PROPERTIES[flavor, label]
    }


def _columns(value: Value) -> _Values:
    """Return a checked value in the columns of its type (:data:`VALUE_COLUMNS`)."""
    if isinstance(value, Text):
        return (value.value, None, None, None, value.lang, None)
    if isinstance(value, bool):
        return (None, None, None, value, None, None)
    if isinstance(value, int):
        return (None, value, None, None, None, None)
    if isinstance(value, float):
        return (None, None, value, None, None, None)
    if isinstance(value, str):
        return (value, None, None, None, None, None)
    return (None, None, None, None, None, msgspec.json.encode(value).decode())


def _properties(stored: dict[str, _Values], owned: dict[str, Property]) -> dict[str, Value]:
    """Return the owned properties of a node or relationship, each from its type's column."""
    properties: dict[str, Value] = {}
    for name, prop in owned.items():
        string, integer, real, boolean, language, listed = stored.get(name, _EMPTY)
        found: Value | None
        if prop.type == "text":
            found = None if string is None else Text(string, language)
        elif prop.type == "list":
            found = None if listed is None else cast(list[Scalar], _decode_list(listed))
        else:
            found = {"str": string, "int": integer, "float": real, "bool": boolean}[prop.type]
        if found is not None:
            properties[name] = found
    return properties


__all__ = ["GRAPH", "TABLES", "VALUE_COLUMNS", "Dialect", "SQLLens"]
