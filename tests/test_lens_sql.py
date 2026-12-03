"""Tests for :mod:`ddigraph.lens.sql`: the laws and rules on DuckDB and PostgreSQL, and its tables.

``TestDuckDBLens`` runs :class:`~test_lens_memory.LawTests` on DuckDB in
memory, by default. ``TestPostgresLens`` runs them on the PostgreSQL server
``DOCS_POSTGRES_URI`` names, and skips without it; every test that uses that
server drops the lens's tables there first, so point it at a throwaway
database. The delta tests check that :meth:`SQLLens.apply` gives, table for
table, the graph a write gives, as ``tests/test_store_live.py`` checks for
Neo4j.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import msgspec
import pytest
import test_lens_memory
from hypothesis import HealthCheck, given, settings, strategies as st
from lens_laws import assert_get_put, assert_put_get
from test_lens_memory import PROFILE, STRATEGIES, LawTests, dataset, node, rel
from test_merkle import DATASET, graph, graphs

from ddigraph import ir, urn
from ddigraph.conform import canonical
from ddigraph.ir.model import GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.lens import Lens, WriteResult, sql as sql_lens
from ddigraph.lens.memory import MemoryLens
from ddigraph.lens.neo4j import ApplyResult
from ddigraph.query import Query, run
from ddigraph.query.model import Key, NodePattern, Prop
from ddigraph.schema._generated.model import Property
from ddigraph.store import Change, Store

duckdb = pytest.importorskip("duckdb")

from ddigraph.lens.sql import GRAPH, TABLES, VALUE_COLUMNS, SQLLens  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"

#: Words duckpgq keeps for itself, which no name of the lens may be.
DUCKPGQ_WORDS = frozenset({"node", "edge", "label", "labels", "graph", "vertex", "edges"})

#: The variable that names a PostgreSQL server the tests may empty of the lens's tables.
POSTGRES_URI = os.environ.get("DOCS_POSTGRES_URI")

#: The variable that names a local duckpgq extension file, for the tests that need duckpgq.
DUCKPGQ_FILE = os.environ.get("DDIGRAPH_TEST_DUCKPGQ")


def drop_tables(connection: Any) -> None:
    """Drop the lens's tables: the database holds none of its rows then."""
    for table in TABLES:
        connection.execute(f"DROP TABLE IF EXISTS {table}")


@pytest.fixture(scope="session")
def postgres() -> Iterator[Any]:
    """An autocommit connection to the server ``DOCS_POSTGRES_URI`` names."""
    if not POSTGRES_URI:
        pytest.skip("set DOCS_POSTGRES_URI to a PostgreSQL database it may empty")
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(POSTGRES_URI, autocommit=True) as connection:
        yield connection


@pytest.fixture(scope="session")
def duckpgq_directory(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """An extension folder with duckpgq installed, from ``DDIGRAPH_TEST_DUCKPGQ`` or the network.

    The signature checks stay on. The tests that need duckpgq skip when it
    does not load.
    """
    folder = tmp_path_factory.mktemp("duckdb-extensions")
    connection = duckdb.connect(config={"extension_directory": str(folder)})
    source = "duckpgq FROM community"
    if DUCKPGQ_FILE:
        source = "'" + DUCKPGQ_FILE.replace("'", "''") + "'"
    try:
        connection.execute(f"INSTALL {source}")
        connection.execute("LOAD duckpgq")
    except duckdb.Error as error:
        pytest.skip(f"duckpgq does not load: {error}")
    finally:
        connection.close()
    return folder


def duckpgq_lens(folder: Path) -> SQLLens:
    """A lens on a new DuckDB database in memory, with duckpgq loaded on its connection."""
    connection = duckdb.connect(config={"extension_directory": str(folder)})
    connection.execute("LOAD duckpgq")
    return SQLLens(connection)


def table(lens: SQLLens, name: str, order: str) -> list[tuple[Any, ...]]:
    """Every row of a table of the lens, sorted."""
    return lens.fetch(f"SELECT * FROM {name} ORDER BY {order}")


def dump(lens: SQLLens) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table, sorted: what the database holds."""
    orders = {
        "ddigraph_nodes": "key",
        "ddigraph_labels": "key, flavor, type_label",
        "ddigraph_properties": "key, name",
        "ddigraph_relationships": "start_key, type, end_key, ordinal",
        "ddigraph_relationship_properties": "start_key, type, end_key, ordinal, name",
        "ddigraph_memberships": "dataset, key",
    }
    return {name: table(lens, name, order) for name, order in orders.items()}


class SQLLawTests(LawTests):
    """The laws and rules, with a user's own property as a row the lens does not own."""

    def set_user_property(self, lens: Any, key: str, name: str, value: str) -> None:
        lens.fetch(
            "INSERT INTO ddigraph_properties (key, name, string_value) VALUES ($1, $2, $3)",
            [key, name, value],
        )

    def user_property(self, lens: Any, key: str, name: str) -> object:
        [(found,)] = lens.fetch(
            "SELECT string_value FROM ddigraph_properties WHERE key = $1 AND name = $2",
            [key, name],
        )
        return found

    def set_user_edge_property(self, lens: Any, rel: Relationship, name: str, value: str) -> None:
        lens.fetch(
            "INSERT INTO ddigraph_relationship_properties"
            " (start_key, type, end_key, ordinal, name, string_value)"
            " VALUES ($1, $2, $3, $4, $5, $6)",
            [rel.start, rel.type, rel.end, rel.ordinal, name, value],
        )

    def user_edge_property(self, lens: Any, rel: Relationship, name: str) -> object:
        [(found,)] = lens.fetch(
            "SELECT string_value FROM ddigraph_relationship_properties"
            " WHERE start_key = $1 AND type = $2 AND end_key = $3"
            " AND ordinal IS NOT DISTINCT FROM $4 AND name = $5",
            [rel.start, rel.type, rel.end, rel.ordinal, name],
        )
        return found

    def holds(self, lens: Any, item: Node) -> bool:
        return any(item.key in repr(rows) for rows in dump(lens).values())


class TestDuckDBLens(SQLLawTests):
    @pytest.fixture(autouse=True)
    def _few_generated_documents(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A few generated documents by default: conform checks 300 more on DuckDB."""
        monkeypatch.setattr(test_lens_memory, "PROFILE", settings(PROFILE, max_examples=6))

    def make(self) -> SQLLens:
        return SQLLens(duckdb.connect())

    @pytest.mark.slow
    @pytest.mark.parametrize("flavor", STRATEGIES)
    def test_put_get_and_get_put_hold_for_many_generated_documents(
        self, flavor: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(test_lens_memory, "PROFILE", PROFILE)
        self.test_put_get_and_get_put_hold_for_generated_documents(flavor)


@pytest.mark.live
class TestPostgresLens(SQLLawTests):
    @pytest.fixture(autouse=True)
    def _server(self, postgres: Any) -> None:
        self.connection = postgres

    def make(self) -> SQLLens:
        drop_tables(self.connection)
        return SQLLens(self.connection)


# -- the tables ------------------------------------------------------------------------------


@pytest.fixture(params=["duckdb", pytest.param("postgres", marks=pytest.mark.live)])
def lens(request: pytest.FixtureRequest) -> SQLLens:
    """An empty lens on DuckDB in memory, or on the PostgreSQL test server."""
    if request.param == "duckdb":
        return SQLLens(duckdb.connect())
    connection = request.getfixturevalue("postgres")
    drop_tables(connection)
    return SQLLens(connection)


def test_every_name_has_the_prefix_and_none_is_a_word_duckpgq_keeps(lens: SQLLens) -> None:
    statements = "\n".join(lens.ddl())
    names = {word for word in statements.replace("(", " ").split() if word.startswith("ddigraph")}
    assert set(TABLES) <= names
    assert all(name.startswith("ddigraph_") for name in names)
    assert GRAPH.startswith("ddigraph_")
    columns = {column for name in TABLES for column in _columns(lens, name)}
    assert set(VALUE_COLUMNS) <= columns
    assert not columns & DUCKPGQ_WORDS


def _columns(lens: SQLLens, name: str) -> list[str]:
    rows = lens.fetch(
        "SELECT column_name FROM information_schema.columns WHERE table_name = $1"
        " ORDER BY ordinal_position",
        [name],
    )
    return [column for (column,) in rows]


def test_the_tables_hold_one_row_per_node_label_property_membership_and_edge(
    lens: SQLLens,
) -> None:
    variable = node("Variable", "v", line=4, name=Text("age"), label=Text("Age", "en"))
    category = node("Category", "c", external_references=[2, 1])
    uses = rel("USES_CATEGORY", variable, category, ordinal=0, resolution="exact")
    home = dataset("a")
    lens.write([GraphChunk([home, variable, category], [uses])], dataset_id="a")

    assert _columns(lens, "ddigraph_nodes") == [
        "key",
        "identity",
        "unresolved_reason",
        "source",
        "flavor",
        "line",
    ]
    tables = dump(lens)
    assert sorted(tables["ddigraph_nodes"]) == sorted(
        [
            (home.key, urn.text(home.identity), None, "hand.xml", "codebook", None),
            (variable.key, urn.text(variable.identity), None, None, None, None),
            (category.key, urn.text(category.identity), None, None, None, None),
        ]
    )
    # A label several flavors share is a row for each of them.
    assert [row for row in tables["ddigraph_labels"] if row[0] == category.key] == [
        (category.key, "codebook", "Category"),
        (category.key, "lifecycle", "Category"),
        (category.key, "lifecycle4", "Category"),
    ]
    assert (home.key, "system", "Dataset") in tables["ddigraph_labels"]
    properties = {(key, name): values for key, name, *values in tables["ddigraph_properties"]}
    assert properties[variable.key, "label"] == ["Age", None, None, None, "en", None]
    assert properties[variable.key, "name"] == ["age", None, None, None, None, None]
    assert properties[category.key, "external_references"] == [None] * 5 + ["[2,1]"]
    assert tables["ddigraph_memberships"] == sorted(
        [
            ("a", category.key, "hand.xml", "codebook", None),
            ("a", variable.key, "hand.xml", "codebook", 4),
        ]
    )
    assert tables["ddigraph_relationships"] == [
        (variable.key, "USES_CATEGORY", category.key, 0, "exact")
    ]
    assert tables["ddigraph_relationship_properties"] == []
    assert isinstance(lens, Lens)


def test_values_of_every_type_keep_it_in_their_columns(lens: SQLLens) -> None:
    values = {
        "s": node("Sequence", "s", flavor="lifecycle", construct_count=-(2**63)),
        "t": node("Sequence", "t", flavor="lifecycle", construct_count=2**63 - 1),
        "f": node("Category", "f", external_references=[1e20, -0.0, 0.1]),
        "b": node("Category", "b", external_references=[True, False]),
        "u": node("Category", "u", external_references=["é", "😀", '"q"']),
    }
    stream = [GraphChunk([dataset("a"), *values.values()])]

    assert_put_get(lens, stream, "a")
    floats = next(i for i in canonical(lens.read()).nodes if i.key == values["f"].key)
    listed = floats.properties["external_references"]
    assert isinstance(listed, list) and [type(item) for item in listed] == [float] * 3


def test_making_a_lens_again_keeps_the_tables_and_their_rows(lens: SQLLens) -> None:
    stream = list(ir.parse(CODEBOOK, dataset_id="a"))
    lens.write(stream, dataset_id="a")

    again = SQLLens(lens.connection)

    assert canonical(again.read(dataset_id="a")) == canonical(stream)
    assert again.dialect == lens.dialect


def test_a_column_a_user_adds_to_the_nodes_is_kept_by_a_reload(lens: SQLLens) -> None:
    lens.fetch("ALTER TABLE ddigraph_nodes ADD COLUMN note TEXT")
    variable = node("Variable", "v", name=Text("age"))
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")
    lens.fetch("UPDATE ddigraph_nodes SET note = 'mine' WHERE key = $1", [variable.key])

    lens.write(
        [GraphChunk([dataset("a"), node("Variable", "v", name=Text("years"))])], dataset_id="a"
    )

    assert lens.fetch("SELECT note FROM ddigraph_nodes WHERE key = $1", [variable.key]) == [
        ("mine",)
    ]


def test_a_refused_chunk_writes_nothing_and_the_chunks_before_it_stay(lens: SQLLens) -> None:
    """The refused chunk gives a node twice, so it wrote the first one before it was refused."""
    first, second = node("Variable", "v"), node("Concept", "c")
    dangling = rel("USES_CONCEPT", second, node("Concept", "nowhere"))
    with pytest.raises(ValueError, match="no node"):
        lens.write(
            [GraphChunk([dataset("a"), first]), GraphChunk([second, second], [dangling])],
            dataset_id="a",
        )

    assert {item.key for item in canonical(lens.read()).nodes} == {dataset("a").key, first.key}
    tables = dump(lens)
    assert [row[0] for row in tables["ddigraph_nodes"]] == sorted([dataset("a").key, first.key])
    assert tables["ddigraph_memberships"] == [("a", first.key, "hand.xml", "codebook", None)]


def test_a_key_or_an_edge_twice_in_one_chunk_is_written_in_turn(lens: SQLLens) -> None:
    """As the memory lens writes them: the later one wins."""
    variable, concept = node("Variable", "v", name=Text("age")), node("Concept", "c")
    later = node("Variable", "v", name=Text("years"))
    first = rel("USES_CONCEPT", variable, concept)
    second = msgspec.structs.replace(first, resolution="exact")
    stream = [GraphChunk([dataset("a"), variable, concept, later], [first, second])]

    result = lens.write(stream, dataset_id="a")

    assert result == WriteResult(nodes=4, relationships=2)
    form = canonical(lens.read(dataset_id="a"))
    assert next(i for i in form.nodes if i.key == later.key).properties == {"name": Text("years")}
    assert form.relationships == (second,)


def test_a_read_leaves_out_what_the_spec_does_not_type(lens: SQLLens) -> None:
    variable, concept = node("Variable", "v", name=Text("age")), node("Concept", "c")
    lens.write([GraphChunk([dataset("a"), variable, concept])], dataset_id="a")
    lens.fetch(
        "INSERT INTO ddigraph_relationships (start_key, type, end_key) VALUES"
        " ($1, 'MY_OWN_LINK', $2), ($1, 'IN_DATASET', $2)",
        [variable.key, concept.key],
    )

    assert canonical(lens.read()).relationships == ()


def test_a_node_no_dataset_holds_is_read_by_none(lens: SQLLens) -> None:
    """As in the memory lens: only a Dataset node keeps no membership."""
    variable = node("Variable", "v", name=Text("age"))
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")
    lens.fetch("DELETE FROM ddigraph_memberships WHERE key = $1", [variable.key])

    assert [item.key for item in canonical(lens.read()).nodes] == [dataset("a").key]


def test_a_purge_keeps_every_type_label_of_a_node_another_dataset_holds(lens: SQLLens) -> None:
    """As every lens keeps them, so a query still matches the label of the purged flavor.

    Its properties stay too, and the reference evaluator gives them, as each engine does.
    The labels are the node's own: a later CDI stub of it reads the CDI label kept.
    """
    category = node("Category", "x", flavor="lifecycle", name=Text("in-a"))
    cdi = node("CDICategory", "x", flavor="cdi", description=Text("why", "en"))
    stub = node("CDIConcept", "x", flavor="cdi", unresolved="not in the file")
    reference = MemoryLens()
    for target in (lens, reference):
        target.write([GraphChunk([dataset("a"), category])], dataset_id="a")
        target.write([GraphChunk([dataset("b"), cdi])], dataset_id="b")
        target.purge("b")

    query = Query(
        match=[NodePattern("v", "CDICategory")], returns=[Key("v"), Prop("v", "description")]
    )
    assert run(query, lens) == run(query, reference) == [(category.key, Text("why", "en"))]
    for target in (lens, reference):
        target.write([GraphChunk([dataset("c"), stub])], dataset_id="c")
    assert canonical(lens.read(dataset_id="c")) == canonical(reference.read(dataset_id="c"))
    assert {item.label for item in canonical(lens.read(dataset_id="c")).nodes} == {
        "Dataset",
        "CDICategory",
    }


def test_a_bool_or_a_float_property_has_a_column_of_its_own() -> None:
    """No property of the spec is a bool or a float yet; a list's items may be."""
    owned = {"b": Property("b", "bool", False), "f": Property("f", "float", False)}
    stored = {"b": sql_lens._columns(True), "f": sql_lens._columns(0.5)}

    assert stored == {
        "b": (None, None, None, True, None, None),
        "f": (None, None, 0.5, None, None, None),
    }
    assert sql_lens._properties(stored, owned) == {"b": True, "f": 0.5}


def test_batches_split_long_lists_of_keys_and_rows(
    lens: SQLLens, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sql_lens, "_KEYS_PER_STATEMENT", 2)
    monkeypatch.setattr(sql_lens, "_ROWS_PER_STATEMENT", 3)
    stream = list(ir.parse(CODEBOOK, dataset_id="a", chunk_size=50))

    assert_put_get(lens, stream, "a")
    assert_get_put(lens, "a")
    assert lens.purge("a") == len(canonical(stream).nodes)
    assert all(rows == [] for rows in dump(lens).values())


def test_the_lens_takes_a_psycopg_or_duckdb_connection_and_a_positive_batch() -> None:
    with pytest.raises(TypeError, match="not a str"):
        SQLLens("postgresql://localhost/db")
    with pytest.raises(ValueError, match="batch_size must be 1 or more"):
        SQLLens(duckdb.connect(), batch_size=0)


def test_the_property_graph_needs_duckdb_with_duckpgq(lens: SQLLens) -> None:
    assert lens.property_graph() is False


def test_the_property_graph_is_made_once_duckpgq_is_loaded(duckpgq_directory: Path) -> None:
    lens = duckpgq_lens(duckpgq_directory)
    lens.write(list(ir.parse(CODEBOOK, dataset_id="a")), dataset_id="a")

    assert lens.property_graph() is True
    assert lens.property_graph() is True  # made once, then kept
    [(edges,)] = lens.fetch(
        f"SELECT count(*) FROM GRAPH_TABLE ({GRAPH} MATCH (a:ddigraph_node)"
        "-[e:ddigraph_relationship]->(b:ddigraph_node) COLUMNS (e.type AS type)) g"
    )
    assert edges == len(canonical(ir.parse(CODEBOOK, dataset_id="a")).relationships)


@pytest.mark.live
def test_postgres_sorts_and_compares_text_by_code_point(postgres: Any) -> None:
    drop_tables(postgres)
    lens = SQLLens(postgres)
    lens.write(
        [
            GraphChunk(
                [dataset("a")]
                + [
                    node("Variable", name, name=Text(name))
                    for name in ("b", "B", "😀", "\uff21", "é")
                ]
            )
        ],
        dataset_id="a",
    )

    rows = lens.fetch(
        "SELECT string_value FROM ddigraph_properties WHERE name = 'name' ORDER BY string_value"
    )

    assert [value for (value,) in rows] == sorted(["b", "B", "😀", "\uff21", "é"])


# -- apply: a store delta --------------------------------------------------------------------

_FEW = settings(max_examples=4, deadline=None, suppress_health_check=[HealthCheck.too_slow])
_DEEP = settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])
_PROFILES = pytest.mark.parametrize(
    "profile",
    [pytest.param(_FEW, id="few"), pytest.param(_DEEP, id="deep", marks=pytest.mark.slow)],
)


def _applied(*deltas: Iterable[tuple[Change, Node | Relationship]]) -> Any:
    """What an empty database holds once each delta of the dataset is applied in turn."""
    lens = SQLLens(duckdb.connect(), batch_size=5)
    for rows in deltas:
        lens.apply(rows, dataset_id=DATASET)
    return dump(lens)


@_PROFILES
def test_deltas_compose_and_give_what_a_write_gives(profile: settings) -> None:
    """g1, diff(g1, g2), diff(g2, g3) give, table for table, what g1, diff(g1, g3) give, and g3."""

    @profile
    @given(graphs(), graphs(), st.one_of(graphs(), graphs(range(1000, 1060)), st.just(graph({}))))
    def check(first: list[GraphChunk], second: list[GraphChunk], third: list[GraphChunk]) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder))
            for stream in (first, second, third):
                store.write(DATASET, stream, memory_limit=1 << 20)
            stepwise = _applied(
                store.changes(DATASET, 0, 1),
                store.changes(DATASET, 1, 2),
                store.changes(DATASET, 2, 3),
            )
            direct = _applied(store.changes(DATASET, 0, 1), store.changes(DATASET, 1, 3))
            whole = _applied(store.changes(DATASET, 0, 3))
        written = SQLLens(duckdb.connect())
        written.write(third, dataset_id=DATASET)

        assert stepwise == direct == whole == dump(written)

    check()


def _item(label: str, ddi_id: str, /, *, dataset: str = "a", **fields: Any) -> Node:
    """A DDI-L node of a dataset, by its URN."""
    identity = urn.Urn("example.org", ddi_id, "1")
    unresolved = fields.pop("unresolved", None)
    return Node(
        urn.key(identity),
        label,
        identity,
        fields,
        provenance=Provenance(f"{dataset}.xml", "lifecycle"),
        unresolved=unresolved,
    )


def _home(dataset_id: str) -> Node:
    return msgspec.structs.replace(
        dataset(dataset_id), provenance=Provenance(f"{dataset_id}.xml", "lifecycle")
    )


def _properties(lens: SQLLens, key: str) -> dict[str, Any]:
    rows = lens.fetch("SELECT name, string_value FROM ddigraph_properties WHERE key = $1", [key])
    return dict(rows)


def _labels(lens: SQLLens, key: str) -> set[str]:
    rows = lens.fetch("SELECT type_label FROM ddigraph_labels WHERE key = $1", [key])
    return {label for (label,) in rows}


def test_apply_writes_a_node_its_dataset_alone_holds_as_new(lens: SQLLens) -> None:
    """Its old label and that label's properties go, as a purge then a write would take them.

    A property a user set stays.
    """
    codes = _item("CodeList", "x", name=Text("Ages"), label=Text("Age groups", "en"), code_count=3)
    lens.write([GraphChunk([_home("a"), codes])], dataset_id="a")
    lens.fetch(
        "INSERT INTO ddigraph_properties (key, name, string_value) VALUES ($1, 'note', 'mine')",
        [codes.key],
    )

    category = _item("Category", "x", label=Text("Under 18", "en"))
    assert lens.apply([("changed", category)], dataset_id="a") == ApplyResult(nodes=1)
    assert _labels(lens, category.key) == {"Category"}
    assert _properties(lens, category.key) == {"label": "Under 18", "note": "mine"}

    stub = _item("Category", "x", unresolved="not_in_file")
    lens.apply([("changed", stub)], dataset_id="a")
    assert _properties(lens, stub.key) == {"note": "mine"}
    [(reason,)] = lens.fetch(
        "SELECT unresolved_reason FROM ddigraph_nodes WHERE key = $1", [stub.key]
    )
    assert reason == "not_in_file"
    other = _item("Identifiable", "x", unresolved="wrong_label")
    lens.apply([("changed", other)], dataset_id="a")
    assert _labels(lens, other.key) == {"Identifiable"}
    read = {item.key: item for chunk in lens.read(dataset_id="a") for item in chunk.nodes}
    assert read[other.key] == other


def test_apply_leaves_a_node_another_dataset_holds_as_a_stub_write_does(lens: SQLLens) -> None:
    codes = _item("CodeList", "x", name=Text("Ages"))
    lens.write([GraphChunk([_home("a"), codes])], dataset_id="a")
    in_b = _item("CodeList", "x", dataset="b", name=Text("Ages"))
    lens.write([GraphChunk([_home("b"), in_b])], dataset_id="b")
    before = dump(lens)["ddigraph_properties"], _labels(lens, codes.key)

    result = lens.apply(
        [("changed", _item("Category", "x", unresolved="not_in_file"))], dataset_id="a"
    )

    assert result == ApplyResult(nodes=1, stubs=1)
    assert (dump(lens)["ddigraph_properties"], _labels(lens, codes.key)) == before


def test_apply_removes_rows_as_a_purge_would(lens: SQLLens) -> None:
    """What only a held goes; a node b holds stays, as does an edge whose ends b holds."""
    own, shared, kept = _item("Sequence", "s"), _item("CodeList", "c"), _item("Category", "k")
    edges = [
        Relationship("HAS_CONSTRUCT", own.key, shared.key, ordinal=0),
        Relationship("HAS_CATEGORY", shared.key, kept.key, ordinal=0),
    ]
    lens.write([GraphChunk([_home("a"), own, shared, kept], edges)], dataset_id="a")
    in_b = [_item("CodeList", "c", dataset="b"), _item("Category", "k", dataset="b")]
    lens.write([GraphChunk([_home("b"), *in_b])], dataset_id="b")
    changes: list[tuple[Change, Node | Relationship]] = [
        *(("removed_relationship", edge) for edge in edges),
        ("removed", own),
        ("removed", shared),
        ("removed", shared),  # applied again: nothing more happens
    ]

    result = lens.apply(changes, dataset_id="a")

    assert result == ApplyResult(nodes_removed=3, relationships_removed=2)
    in_a = {item.key for item in canonical(lens.read(dataset_id="a")).nodes}
    assert in_a == {_home("a").key, kept.key}
    in_b_read = {item.key for item in canonical(lens.read(dataset_id="b")).nodes}
    assert own.key not in in_b_read and {shared.key, kept.key} <= in_b_read
    assert [row[1] for row in dump(lens)["ddigraph_relationships"]] == ["HAS_CATEGORY"]


def test_apply_checks_what_it_adds_and_needs_stored_ends(lens: SQLLens) -> None:
    sequence, ghost = _item("Sequence", "s"), _item("Sequence", "ghost")
    lens.write([GraphChunk([_home("a"), sequence])], dataset_id="a")

    dangling = Relationship("HAS_CONSTRUCT", sequence.key, ghost.key, ordinal=0)
    with pytest.raises(ValueError, match=f"no node {ghost.key}"):
        lens.apply([("added_relationship", dangling)], dataset_id="a")
    with pytest.raises(ValueError, match="needs an ordinal"):
        lens.apply(
            [("removed_relationship", Relationship("HAS_CONSTRUCT", sequence.key, sequence.key))],
            dataset_id="a",
        )
    assert dump(lens)["ddigraph_relationships"] == []


def test_apply_of_a_whole_generation_writes_what_a_write_writes(tmp_path: Path) -> None:
    stream = list(ir.parse(CODEBOOK, dataset_id="a"))
    store = Store(tmp_path)
    store.write("a", stream, memory_limit=1 << 20)
    applied = SQLLens(duckdb.connect(), batch_size=7)
    written = SQLLens(duckdb.connect())

    result = applied.apply(store.changes("a", 0), dataset_id="a")
    written.write(stream, dataset_id="a")

    form = canonical(stream)
    assert result == ApplyResult(nodes=len(form.nodes), relationships=len(form.relationships))
    assert dump(applied) == dump(written)
    assert canonical(applied.read(dataset_id="a")) == form
