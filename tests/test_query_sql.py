"""Tests for :mod:`ddigraph.query.sql`: the SQL and SQL/PGQ compilers, and the SQL engines.

The engines are the SQL lens on DuckDB in memory (by default), on DuckDB with
duckpgq (when it loads: see ``duckpgq_directory`` in ``tests/test_lens_sql.py``),
and on the PostgreSQL server ``DOCS_POSTGRES_URI`` names (skipped without it).
Each must give the reference evaluator's rows, as ``conform query`` checks.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from test_lens_memory import dataset, node, rel
from test_lens_sql import (  # the two fixtures are used by name
    POSTGRES_URI,
    drop_tables,
    duckdb,
    duckpgq_directory,  # noqa: F401
    duckpgq_lens,
    postgres,  # noqa: F401
)

from ddigraph.conform import __main__ as cli, queries
from ddigraph.conform.queries import DUCKPGQ_CHECK, QueryCheck, run_queries, same_rows
from ddigraph.ir.model import GraphChunk, Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.lens.sql import SQLLens
from ddigraph.query import (
    Query,
    and_,
    asc,
    compare,
    count,
    desc,
    edge,
    evaluate,
    exists,
    is_in,
    key,
    lang,
    missing,
    node as pattern,
    not_,
    or_,
    prop,
    run,
    sql as compiler,
    to_pgq,
    to_sql,
)
from ddigraph.query.generate import NO_DATASET

FIXTURES = Path(__file__).parent / "fixtures"
LIFECYCLE = FIXTURES / "fragment_instance.xml"

# -- a small graph with every case that sets engines apart ----------------------------------

V1 = node("Variable", "v1", name=Text("age"), label=Text("Age", "en"))
V2 = node("Variable", "v2", name=Text("o'k"), label=Text("Âge", "EN"))
V3 = node("Variable", "v3", name=Text("😀"), label=Text("x"))
V4 = node("Variable", "v4", label=Text("\uff21", "fr"))
V5 = node("Variable", "v5", name=Text("b"))
C1 = node("Concept", "c1", label=Text("Age"))
C2 = node("Concept", "c2")
EDGES = [
    rel("USES_CONCEPT", V1, C1),
    rel("USES_CONCEPT", V2, C1),
    rel("USES_CONCEPT", V3, C2),
    rel("USES_CATEGORY", V1, C1, ordinal=0),
    rel("USES_CATEGORY", V1, C1, ordinal=1),  # two relationships between the same nodes
    rel("BROADER", C1, C2),
    rel("BROADER", C2, C1),
    rel("BROADER", C1, C1),  # a loop
]
STREAMS = {
    "a": [GraphChunk([dataset("a"), V1, V2, V3, V4, C1, C2], EDGES)],
    "b": [GraphChunk([dataset("b"), V1, V5])],
}

QUERIES = {
    "an edge gives a row per relationship": Query(
        match=[pattern("v", "Variable"), pattern("c", "Concept"), edge("v", "USES_CATEGORY", "c")],
        returns=[key("v")],
    ),
    "two edge patterns may match one relationship": Query(
        match=[
            pattern("v", "Variable"),
            pattern("c"),
            edge("v", "USES_CATEGORY", "c"),
            edge("v", "USES_CATEGORY", "c"),
        ],
        returns=[key("v"), key("c")],
    ),
    "a loop": Query(match=[pattern("c"), edge("c", "BROADER", "c")], returns=[key("c")]),
    "a reach of two steps walks a relationship twice": Query(
        match=[pattern("a", "Concept"), pattern("b"), edge("a", "BROADER", "b", hops=(2, 2))],
        returns=[key("a"), key("b")],
        distinct=True,
    ),
    "unknown drops the row": Query(
        match=[pattern("v", "Variable")],
        returns=[key("v"), prop("v", "name")],
        where=or_(not_(compare(prop("v", "name"), "==", "age")), missing(prop("v", "label"))),
    ),
    "a language compares without case": Query(
        match=[pattern("v", "Variable")],
        returns=[prop("v", "label")],
        where=is_in(lang("v", "label"), ["EN"]),
    ),
    "strings compare by code point": Query(
        match=[pattern("v", "Variable")],
        returns=[prop("v", "name")],
        where=and_(compare(prop("v", "name"), ">", "\uff21"), exists(prop("v", "name"))),
    ),
    "a quote in a literal": Query(
        match=[pattern("v", "Variable")],
        returns=[key("v")],
        where=is_in(prop("v", "name"), ["o'k", "it's"]),
    ),
    "texts sort by string, then language": Query(
        match=[pattern("v", "Variable")],
        returns=[prop("v", "label"), key("v")],
        order_by=[desc(prop("v", "label")), asc(key("v"))],
        limit=3,
    ),
    "texts sort with missing ones last": Query(
        match=[pattern("c")],
        returns=[prop("c", "label")],
        order_by=[asc(prop("c", "label"))],
        distinct=True,
    ),
    "a count of distinct rows": Query(
        match=[pattern("v", "Variable"), pattern("c"), edge("v", "USES_CONCEPT", "c")],
        returns=[count()],
        distinct=True,
    ),
    "a limit of 0": Query(
        match=[pattern("v")], returns=[key("v")], order_by=[asc(key("v"))], limit=0
    ),
    "a dataset and its Dataset node": Query(
        match=[pattern("v")], returns=[key("v")], dataset_id="b"
    ),
    "a dataset no graph holds": Query(
        match=[pattern("v")], returns=[key("v")], dataset_id=NO_DATASET
    ),
}


def _write(lens: MemoryLens | SQLLens) -> None:
    for dataset_id, stream in STREAMS.items():
        lens.write(stream, dataset_id=dataset_id)


@pytest.fixture(scope="module")
def reference() -> MemoryLens:
    lens = MemoryLens()
    _write(lens)
    return lens


@pytest.fixture(
    params=["duckdb", "duckpgq", pytest.param("postgres", marks=pytest.mark.live)],
)
def engine(request: pytest.FixtureRequest) -> SQLLens:
    """The small graph in the SQL lens on one engine."""
    if request.param == "duckdb":
        lens = SQLLens(duckdb.connect())
    elif request.param == "duckpgq":
        lens = duckpgq_lens(request.getfixturevalue("duckpgq_directory"))
    else:
        connection = request.getfixturevalue("postgres")
        drop_tables(connection)
        lens = SQLLens(connection)
    _write(lens)
    return lens


@pytest.mark.parametrize("name", QUERIES)
def test_each_engine_gives_the_reference_rows(
    name: str, engine: SQLLens, reference: MemoryLens
) -> None:
    query = QUERIES[name]
    expected = evaluate(query, reference)

    assert same_rows(query, expected, run(query, engine)), (expected, run(query, engine))


def test_the_cases_are_the_ones_named(reference: MemoryLens) -> None:
    def rows(name: str) -> list[Any]:
        return evaluate(QUERIES[name], reference)

    assert rows("an edge gives a row per relationship") == [(V1.key,), (V1.key,)]
    assert len(rows("two edge patterns may match one relationship")) == 4
    assert rows("a loop") == [(C1.key,)]
    assert set(rows("a reach of two steps walks a relationship twice")) == {
        (C1.key, C1.key),
        (C1.key, C2.key),
        (C2.key, C1.key),
        (C2.key, C2.key),
    }
    assert sorted(rows("unknown drops the row")) == sorted(
        [(V2.key, Text("o'k")), (V3.key, Text("😀")), (V5.key, Text("b"))]
    )
    assert sorted(rows("a language compares without case"), key=repr) == sorted(
        [(Text("Âge", "EN"),), (Text("Age", "en"),)], key=repr
    )
    assert rows("strings compare by code point") == [(Text("😀"),)]
    assert rows("a quote in a literal") == [(V2.key,)]
    assert [row[0] for row in rows("texts sort by string, then language")] == [
        Text("\uff21", "fr"),
        Text("Âge", "EN"),
        Text("x"),
    ]
    assert sorted(rows("a dataset and its Dataset node")) == sorted(
        [(dataset("b").key,), (V1.key,), (V5.key,)]
    )
    assert rows("a dataset no graph holds") == []


@pytest.mark.parametrize("with_duckpgq", [False, True])
def test_a_literal_may_hold_u0000_on_duckdb(
    with_duckpgq: bool, request: pytest.FixtureRequest
) -> None:
    """PostgreSQL text cannot hold U+0000; DuckDB's can, as SQL and as SQL/PGQ."""
    if with_duckpgq:
        lens = duckpgq_lens(request.getfixturevalue("duckpgq_directory"))
    else:
        lens = SQLLens(duckdb.connect())
    odd = node("Variable", "odd", name=Text("a\x00b"))
    lens.write([GraphChunk([dataset("a"), odd, V1])], dataset_id="a")
    query = Query(
        match=[pattern("v", "Variable")],
        returns=[prop("v", "name")],
        where=is_in(prop("v", "name"), ["a\x00b", "zzz"]),
    )

    assert run(query, lens) == [(Text("a\x00b"),)]


@pytest.mark.parametrize("with_duckpgq", [False, True])
def test_a_literal_keeps_its_line_breaks_in_a_sorted_query(
    with_duckpgq: bool, request: pytest.FixtureRequest
) -> None:
    """to_pgq writes each literal into the text, so the text of a sorted query is not indented."""
    if with_duckpgq:
        lens = duckpgq_lens(request.getfixturevalue("duckpgq_directory"))
    else:
        lens = SQLLens(duckdb.connect())
    names = ["a\nb", "a\r\nb", "a\x0bb", "a\x85b", "a\u2028b"]
    variables = [node("Variable", f"line-{at}", name=Text(name)) for at, name in enumerate(names)]
    lens.write([GraphChunk([dataset("a"), *variables, V1])], dataset_id="a")
    query = Query(
        match=[pattern("v", "Variable")],
        returns=[key("v")],
        where=is_in(prop("v", "name"), names),
        order_by=[asc(key("v"))],
    )

    assert run(query, lens) == sorted((variable.key,) for variable in variables)


#: Three Variables among 300 nodes, with a chain of BROADER Concepts.
_VARIABLES = [node("Variable", f"many-v{at}") for at in range(3)]
_CONCEPTS = [node("Concept", f"many-c{at}") for at in range(297)]
_MANY = [
    GraphChunk(
        [dataset("a"), *_VARIABLES, *_CONCEPTS],
        [rel("USES_CONCEPT", v, c) for v, c in zip(_VARIABLES, _CONCEPTS, strict=False)]
        + [rel("BROADER", c, d) for c, d in pairwise(_CONCEPTS)],
    )
]
_FOUR = [pattern(var, "Variable") for var in "abcd"]


@pytest.mark.parametrize(
    "query",
    [
        Query(match=_FOUR, returns=[count()]),
        Query(match=_FOUR, returns=[count()], dataset_id="a"),
        Query(
            match=[*_FOUR, pattern("e", "Concept"), edge("a", "USES_CONCEPT", "e", hops=(1, 2))],
            returns=[key("e")],
            distinct=True,
        ),
    ],
    ids=["labels", "labels and a dataset", "labels and a reach"],
)
@pytest.mark.parametrize("with_duckpgq", [False, True])
def test_duckdb_tests_each_node_pattern_before_it_joins_them(
    query: Query, with_duckpgq: bool, request: pytest.FixtureRequest, tmp_path: Path
) -> None:
    """Joining all 300 nodes of each pattern first would be 300**4 rows: more than 64 MB holds."""
    config = {
        "memory_limit": "64MB",
        "max_temp_directory_size": "0KB",
        "temp_directory": str(tmp_path),
    }
    if with_duckpgq:
        config["extension_directory"] = str(request.getfixturevalue("duckpgq_directory"))
    connection = duckdb.connect(config=config)
    if with_duckpgq:
        connection.execute("LOAD duckpgq")
    lens, reference = SQLLens(connection), MemoryLens()
    for target in (lens, reference):
        target.write(_MANY, dataset_id="a")

    assert same_rows(query, evaluate(query, reference), run(query, lens))


def test_duckpgq_tests_each_reach_before_it_joins_the_patterns(
    request: pytest.FixtureRequest,
) -> None:
    """A reach tested after the GRAPH_TABLE would let duckpgq join 297**4 rows first (84 s)."""
    connection = duckdb.connect(
        config={"extension_directory": str(request.getfixturevalue("duckpgq_directory"))}
    )
    connection.execute("LOAD duckpgq")
    lens = SQLLens(connection)
    lens.write(_MANY, dataset_id="a")
    chain = [pattern(var, "Concept") for var in "abcd"]
    hops = [edge(a, "BROADER", b, hops=(1, 2)) for a, b in pairwise("abcd")]
    query = Query(match=[*chain, *hops], returns=[key("a"), key("d")], distinct=True)
    timer = threading.Timer(10, connection.interrupt)  # the old text runs for minutes
    timer.start()
    try:
        found = run(query, lens)
    finally:
        timer.cancel()

    assert sorted(found) == sorted(lens.fetch(*to_sql(query, "duckdb")))
    assert len(found) == 1170


# -- the text --------------------------------------------------------------------------------


_TEXT = Query(
    match=[
        pattern("v", "Variable"),
        pattern("c"),
        edge("v", "USES_CONCEPT", "c"),
        edge("c", "BROADER", "c", hops=(1, 3)),
    ],
    returns=[prop("v", "label"), key("c")],
    where=and_(compare(prop("v", "name"), "<", "o'k"), not_(is_in(lang("v", "label"), ["EN"]))),
    distinct=True,
    order_by=[asc(prop("v", "label")), desc(key("c"))],
    limit=5,
    dataset_id="survey",
)


def test_to_sql_makes_every_literal_a_parameter_and_writes_the_names() -> None:
    text, parameters = to_sql(_TEXT, "duckdb")

    assert parameters == [_TEXT.dataset_key(), "survey", "o'k", "en", 5]
    assert "o'k" not in text and "survey" not in text
    assert "v0 (key) AS MATERIALIZED (" in text and "v1 (key) AS MATERIALIZED (" in text
    assert "key IN (SELECT key FROM ddigraph_labels WHERE type_label = 'Variable')" in text
    assert "WHERE dataset = $2\n      UNION ALL SELECT CAST($1 AS TEXT))" in text
    assert "FROM v0 AS n0, v1 AS n1, ddigraph_relationships AS e0" in text
    assert "e0.type = 'USES_CONCEPT'" in text
    assert "reach0 (start_key, end_key, hops)" in text
    assert "r.hops < 3" in text
    assert "(n1.key, n1.key) IN (SELECT start_key, end_key FROM reach0 WHERE hops >= 1)" in text
    assert "p0.name = 'label'" in text and "p1.name = 'name'" in text
    assert "lower(p0.language) IN ($4)" in text
    assert "ORDER BY c0 ASC NULLS LAST" in text
    assert "c2 DESC NULLS LAST" in text
    assert text.endswith("LIMIT $5")
    assert "COLLATE" not in text


def test_to_sql_compares_and_sorts_strings_by_code_point_on_postgres() -> None:
    text, parameters = to_sql(_TEXT)

    assert parameters == to_sql(_TEXT, "duckdb")[1]
    assert '(p1.string_value COLLATE "C" < $3)' in text
    assert 'lower(p0.language) COLLATE "C" IN ($4)' in text
    assert 'c0 COLLATE "C" ASC NULLS LAST' in text
    assert "coalesce(lower(c1), '') COLLATE \"C\" ASC" in text


def test_to_sql_takes_postgres_or_duckdb() -> None:
    with pytest.raises(ValueError, match="SQL dialect 'mysql'"):
        to_sql(_TEXT, "mysql")  # type: ignore[arg-type]


def test_to_pgq_matches_in_the_graph_and_writes_each_literal() -> None:
    text = to_pgq(_TEXT)

    assert "$" not in text
    assert "FROM GRAPH_TABLE (ddigraph_graph" in text
    assert (
        "MATCH (n0:ddigraph_node WHERE n0.key IN (SELECT key FROM v0))"
        "-[e0:ddigraph_relationship WHERE e0.type = 'USES_CONCEPT']->"
        "(n1:ddigraph_node WHERE n1.key IN (SELECT key FROM v1))"
    ) in text
    assert "COLUMNS (n0.key AS n0, n1.key AS n1)\n" in text
    assert "reach0 (start_key, end_key, hops) AS (" in text  # a reach stays SQL
    assert "(n1.key, n1.key) IN (SELECT start_key, end_key FROM reach0 WHERE hops >= 1)" in text
    assert "(p1.string_value < 'o''k')" in text
    assert "WHERE dataset = 'survey'" in text
    assert text.endswith("LIMIT 5")


@pytest.mark.parametrize(
    ("value", "written"),
    [
        ("plain", "'plain'"),
        ("it's", "'it''s'"),
        ("a\x00b", "('a' || chr(0) || 'b')"),
        ("\\", "'\\'"),
        (True, "true"),
        (False, "false"),
        (-(2**63), "-9223372036854775808"),
        (0.1, "CAST('0.1' AS DOUBLE)"),
        (1e20, "CAST('1e+20' AS DOUBLE)"),
    ],
)
def test_to_pgq_writes_a_literal_safely(value: Any, written: str) -> None:
    assert compiler._written(value) == written


def test_a_name_that_is_no_name_of_the_model_is_never_written() -> None:
    with pytest.raises(ValueError, match="is no name of the model"):
        compiler._name("x') OR (1 = 1")


def test_a_node_alone_is_a_vertex_of_the_match() -> None:
    query = Query(match=[pattern("v", "Variable"), pattern("w")], returns=[count()])

    text = to_pgq(query)

    assert (
        "MATCH (n0:ddigraph_node WHERE n0.key IN (SELECT key FROM v0)),\n      (n1:ddigraph_node)\n"
    ) in text
    assert "SELECT count(*) AS c0" in text


# -- run, and conform query ------------------------------------------------------------------


def test_run_writes_sql_without_duckpgq_and_sql_pgq_with_it(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    used: list[str] = []

    def spy(name: str, real: Callable[..., Any]) -> Callable[..., Any]:
        def wrapper(*args: Any, **options: Any) -> Any:
            used.append(name)
            return real(*args, **options)

        return wrapper

    import ddigraph.query as query_package

    monkeypatch.setattr(query_package, "to_sql", spy("sql", to_sql))
    monkeypatch.setattr(query_package, "to_pgq", spy("pgq", to_pgq))
    query = QUERIES["a loop"]
    plain = SQLLens(duckdb.connect())
    graph = duckpgq_lens(request.getfixturevalue("duckpgq_directory"))
    for lens in (plain, graph):
        _write(lens)

    assert run(query, plain) == run(query, graph) == [(C1.key,)]
    assert used == ["sql", "pgq"]


def test_conform_query_checks_duckdb_with_and_without_duckpgq(
    request: pytest.FixtureRequest,
) -> None:
    results = run_queries(
        FIXTURES,
        lenses=["duckdb"],
        generated=15,
        duckdb_extension_directory=request.getfixturevalue("duckpgq_directory"),
    )

    differing = {name: check for name, check in results.items() if check.differences or check.error}
    assert not differing, next(iter(differing.items()))
    files = {path.relative_to(FIXTURES).as_posix() for path in FIXTURES.rglob("*.xml")}
    assert set(results) == {
        f"{name} -> duckdb{suffix}" for name in files for suffix in ("", DUCKPGQ_CHECK)
    }


def test_conform_query_says_when_duckpgq_does_not_load(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / LIFECYCLE.name).write_bytes(LIFECYCLE.read_bytes())
    empty = tmp_path / "no-extensions"
    empty.mkdir()

    code = cli.main(
        [
            "query",
            "--corpus",
            str(corpus),
            "--generated",
            "4",
            "--lens",
            "duckdb",
            "--duckdb-extension-directory",
            str(empty),
        ]
    )

    assert code == 0
    assert capsys.readouterr().out.splitlines() == [
        "fragment_instance.xml -> duckdb: 0 differences in 4 queries",
        "Total: 0 differences in 4 queries over 1 checks",
        "Not checked: duckdb (SQL/PGQ) (duckpgq does not load: run INSTALL duckpgq FROM "
        "community in DuckDB, or give --duckdb-extension-directory)",
    ]


def test_conform_query_needs_a_server_for_postgres(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DDIGRAPH_POSTGRES_URI", raising=False)

    assert cli.main(["query", "--corpus", str(tmp_path), "--lens", "postgres"]) == 2
    assert "give --postgres-uri, or set DDIGRAPH_POSTGRES_URI" in capsys.readouterr().err
    with pytest.raises(ValueError, match="needs a PostgreSQL server"):
        run_queries(tmp_path, lenses=["postgres"])


def test_conform_query_passes_the_sql_options(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []

    def record(*args: Any, **options: Any) -> dict[str, QueryCheck]:
        calls.append(options)
        return {}

    monkeypatch.setattr(cli, "run_queries", record)
    argv = ["query", "--corpus", str(tmp_path), "--lens", "postgres", "duckdb"]
    extra = ["--postgres-uri", "postgresql://x/y", "--duckdb-extension-directory", "ext"]

    assert cli.main(argv) == 0
    assert cli.main([*argv, *extra]) == 0
    assert (calls[0]["postgres_uri"], calls[0]["duckdb_extension_directory"]) == (None, None)
    assert (calls[1]["postgres_uri"], calls[1]["duckdb_extension_directory"]) == (
        "postgresql://x/y",
        Path("ext"),
    )


def test_a_postgres_lens_that_cannot_be_set_up_is_a_finding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / LIFECYCLE.name).write_bytes(LIFECYCLE.read_bytes())

    def refused(*args: Any, **options: Any) -> Any:
        raise ConnectionError("no server")

    monkeypatch.setattr(queries, "_lens_postgres", refused)
    results = run_queries(corpus, lenses=["postgres"], generated=1, postgres_uri="postgresql://x")

    assert results == {
        "fragment_instance.xml -> postgres": QueryCheck(0, error="ConnectionError: no server")
    }


@pytest.mark.live
@pytest.mark.skipif(not POSTGRES_URI, reason="set DOCS_POSTGRES_URI to check PostgreSQL")
def test_conform_query_finds_no_difference_on_postgres() -> None:
    results = run_queries(FIXTURES, lenses=["postgres"], generated=15, postgres_uri=POSTGRES_URI)

    differing = {name: check for name, check in results.items() if check.differences or check.error}
    assert not differing, next(iter(differing.items()))
    assert len(results) == len(list(FIXTURES.rglob("*.xml")))
