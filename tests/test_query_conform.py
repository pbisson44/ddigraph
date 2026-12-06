"""Tests for ``python -m ddigraph.conform query``: generated queries on every engine.

:func:`ddigraph.conform.queries.run_queries` writes each file to each lens
with the set-up of ``conform run``, and compares each engine's rows with the
reference evaluator's. Over the fixtures, no offline engine differs; the
Neo4j engine is checked live in ``tests/test_query_live.py``.
"""

from __future__ import annotations

import contextlib
import json
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from ddigraph import conform
from ddigraph.config import Settings
from ddigraph.conform import __main__ as cli, queries
from ddigraph.conform.queries import (
    QUERY_LENSES,
    QueryCheck,
    QueryDifference,
    default_query_lenses,
    run_queries,
    same_rows,
)
from ddigraph.ir.model import Text
from ddigraph.query import Query, Row, asc, evaluate, key, node, prop, to_cypher

FIXTURES = Path(__file__).parent / "fixtures"
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CODEBOOK = FIXTURES / "codebook_sample.xml"


def _corpus(tmp_path: Path, *files: Path) -> Path:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for path in files:
        shutil.copy(path, corpus / path.name)
    return corpus


@pytest.fixture(autouse=True)
def _no_duckpgq(monkeypatch: pytest.MonkeyPatch) -> None:
    """DuckDB runs as SQL alone here, whatever this machine installed: see test_query_sql.py."""
    monkeypatch.setattr(queries, "_load_duckpgq", lambda lens: False)


@pytest.fixture
def offline() -> list[str]:
    for library in ("rdflib", "pyoxigraph", "duckdb"):
        pytest.importorskip(library)
    return ["memory", "rdf", "oxigraph", "duckdb"]


#: The sample survey's files, which rdflib's own SPARQL engine is too slow for
#: here: it joins a query's nodes before their edges, so one four-node query of
#: the draw runs for minutes over lfs_correspondence.xml, against 0.2 s on
#: Oxigraph. The other engines, and rdflib in the other RDF tests, read them.
SAMPLE_SURVEY = "lfs_*.xml"


def test_no_offline_engine_differs_over_the_fixtures(offline: list[str], tmp_path: Path) -> None:
    others = [lens for lens in offline if lens != "rdf"]
    results = run_queries(FIXTURES, lenses=others, generated=20)
    smaller = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, smaller, ignore=shutil.ignore_patterns(SAMPLE_SURVEY))
    results |= run_queries(smaller, lenses=["rdf"], generated=20)

    differing = {name: check for name, check in results.items() if check.differences or check.error}
    assert not differing, next(iter(differing.items()))
    files = {path.relative_to(FIXTURES).as_posix() for path in FIXTURES.rglob("*.xml")}
    survey = {path.name for path in FIXTURES.glob(SAMPLE_SURVEY)}
    assert len(survey) == 4
    assert set(results) == {
        f"{name} -> {lens}"
        for name in files
        for lens in offline
        if lens != "rdf" or name not in survey
    }
    assert all(check.queries == 20 for check in results.values())


def test_generated_documents_are_checked_too(tmp_path: Path, offline: list[str]) -> None:
    results = run_queries(_corpus(tmp_path), lenses=offline, generated=20, documents=3)

    assert set(results) == {
        f"generated/{name}-0001.xml -> {lens}"
        for name in ("codebook", "lifecycle", "cdi")
        for lens in offline
    }
    assert not any(check.differences or check.error for check in results.values())


def test_the_default_lenses_are_the_installed_ones_but_neo4j_and_postgres(
    offline: list[str],
) -> None:
    assert default_query_lenses() == offline
    assert QUERY_LENSES == ("memory", "neo4j", "rdf", "oxigraph", "postgres", "duckdb")


def test_run_queries_with_no_lens_checks_the_default_ones(
    tmp_path: Path, offline: list[str]
) -> None:
    results = run_queries(_corpus(tmp_path, LIFECYCLE), generated=5)

    assert list(results) == [f"fragment_instance.xml -> {lens}" for lens in offline]


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"lenses": ["gremlin"]}, "Unknown lens gremlin"),
        ({"generated": -1}, "generated must be 0 or more"),
    ],
)
def test_run_queries_refuses_what_it_cannot_run(tmp_path: Path, options: Any, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        run_queries(tmp_path, **options)


def test_run_queries_needs_a_folder(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must be a folder"):
        run_queries(tmp_path / "missing")


def test_a_file_the_reference_cannot_read_is_a_finding(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, LIFECYCLE)
    (corpus / "broken.xml").write_text("<not ddi/>", encoding="utf-8")

    results = run_queries(corpus, lenses=["memory"], generated=3)

    broken = results["broken.xml -> reference"]
    assert broken.queries == 0 and broken.error is not None
    assert broken.error.startswith("ValueError: ")
    assert results["fragment_instance.xml -> memory"] == QueryCheck(3)


def test_a_lens_that_cannot_be_set_up_is_a_finding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(path: Path, flavor: str | None) -> Any:
        raise OSError(f"cannot write {path.name}")

    monkeypatch.setitem(queries._MAKERS, "rdf", broken)

    results = run_queries(_corpus(tmp_path, LIFECYCLE), lenses=["rdf", "memory"], generated=3)

    assert results == {
        "fragment_instance.xml -> rdf": QueryCheck(
            0, error="OSError: cannot write fragment_instance.xml"
        ),
        "fragment_instance.xml -> memory": QueryCheck(3),
    }


def test_the_engines_after_neo4j_and_duckdb_run_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("duckdb")

    @contextlib.contextmanager
    def lens(path: Path, *, settings: Settings, flavor: str | None = None) -> Iterator[str]:
        yield "db"

    reference = conform._lens_ir(LIFECYCLE)
    monkeypatch.setattr(queries, "_lens_neo4j", lens)
    monkeypatch.setattr(queries, "cypher_version", lambda target: "5")
    monkeypatch.setattr(queries, "run", lambda query, target, **_: evaluate(query, reference))

    results = run_queries(
        _corpus(tmp_path, LIFECYCLE),
        lenses=["neo4j", "duckdb", "memory"],
        generated=2,
        settings=Settings(neo4j_uri="bolt://example:7687"),
    )

    assert list(results) == [
        "fragment_instance.xml -> neo4j (Cypher 5)",
        "fragment_instance.xml -> duckdb",
        "fragment_instance.xml -> memory",
    ]


def test_zero_generated_queries_check_nothing(tmp_path: Path) -> None:
    results = run_queries(_corpus(tmp_path, LIFECYCLE), lenses=["memory"], generated=0)

    assert results == {"fragment_instance.xml -> memory": QueryCheck(0)}


def test_an_engine_that_gives_other_rows_or_fails_differs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[Query] = []

    def wrong(query: Query, target: object, **options: object) -> list[tuple[object, ...]]:
        calls.append(query)
        if len(calls) == 1:
            raise RuntimeError("the engine fell over")
        return [("not", "this")]

    monkeypatch.setattr(queries, "run", wrong)

    results = run_queries(_corpus(tmp_path, LIFECYCLE), lenses=["memory"], generated=2)

    [check] = results.values()
    first, second = check.differences
    assert (first.number, first.actual) == (0, "RuntimeError: the engine fell over")
    assert (second.number, second.actual) == (1, [("not", "this")])
    assert first.cypher.startswith("CYPHER 5\n") and first.cypher == to_cypher(calls[0])[0]
    assert isinstance(second.expected, list)


def test_neo4j_runs_each_cypher_version_the_server_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[tuple[Path, Settings, str | None]] = []
    ran: list[str | None] = []

    @contextlib.contextmanager
    def lens(path: Path, *, settings: Settings, flavor: str | None = None) -> Iterator[str]:
        opened.append((path, settings, flavor))
        yield "db"

    def run(query: Query, target: object, **options: Any) -> list[Row]:
        assert target == "db"
        ran.append(options.get("cypher"))
        return evaluate(query, conform._lens_ir(LIFECYCLE))

    monkeypatch.setattr(queries, "_lens_neo4j", lens)
    monkeypatch.setattr(queries, "run", run)
    settings = Settings(neo4j_uri="bolt://example:7687")
    corpus = _corpus(tmp_path, LIFECYCLE)

    monkeypatch.setattr(queries, "cypher_version", lambda target: "25")
    newer = run_queries(corpus, lenses=["neo4j"], generated=2, settings=settings)
    monkeypatch.setattr(queries, "cypher_version", lambda target: "5")
    older = run_queries(corpus, lenses=["neo4j"], generated=2, settings=settings)

    assert list(newer) == [
        "fragment_instance.xml -> neo4j (Cypher 5)",
        "fragment_instance.xml -> neo4j (Cypher 25)",
    ]
    assert list(older) == ["fragment_instance.xml -> neo4j (Cypher 5)"]
    assert not any(check.differences for check in [*newer.values(), *older.values()])
    assert ran == ["5", "5", "25", "25", "5", "5"]
    assert [settings_ for _, settings_, _ in opened] == [settings, settings]


def test_neo4j_reads_its_settings_from_the_environment_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    @contextlib.contextmanager
    def lens(path: Path, *, settings: Settings, flavor: str | None = None) -> Iterator[str]:
        seen.append(settings.neo4j_uri)
        raise ConnectionError("no server")
        yield "never"  # type: ignore[unreachable]

    monkeypatch.setenv("DDIGRAPH_NEO4J_URI", "bolt://from-the-environment:7687")
    monkeypatch.setattr(queries, "_lens_neo4j", lens)

    results = run_queries(_corpus(tmp_path, LIFECYCLE), lenses=["neo4j"], generated=1)

    assert seen == ["bolt://from-the-environment:7687"]
    assert results == {
        "fragment_instance.xml -> neo4j": QueryCheck(0, error="ConnectionError: no server")
    }


# --- same_rows ------------------------------------------------------------------------------

_KEYS = Query(match=[node("v")], returns=[key("v"), prop("v", "name")])
_SORTED = Query(
    match=[node("v")],
    returns=[key("v"), prop("v", "name")],
    order_by=[asc(prop("v", "name"))],
)


def test_same_rows_compares_multisets_with_types() -> None:
    assert same_rows(_KEYS, [("a", "x"), ("b", None)], [("b", None), ("a", "x")])
    assert not same_rows(_KEYS, [("a", "x")], [("a", "x"), ("a", "x")])
    assert not same_rows(_KEYS, [("a", 1)], [("a", True)])
    assert not same_rows(_KEYS, [("a", 1)], [("a", 1.0)])
    assert same_rows(_KEYS, [("a", Text("x", "en"))], [("a", Text("x", "en"))])
    assert not same_rows(_KEYS, [("a", Text("x", "en"))], [("a", Text("x", "EN"))])

    class Tag(str):
        __slots__ = ()

    assert not same_rows(_KEYS, [("a", Text("x", "en"))], [("a", Text("x", Tag("en")))])


def test_same_rows_compares_the_sorted_columns_in_order() -> None:
    rows = [("b", "x"), ("a", "y"), ("c", "y")]

    assert same_rows(_SORTED, rows, [("b", "x"), ("c", "y"), ("a", "y")])  # a tie may swap
    assert not same_rows(_SORTED, rows, [("a", "y"), ("b", "x"), ("c", "y")])
    assert same_rows(_KEYS, rows, list(reversed(rows)))


# --- the command line -----------------------------------------------------------------------


def test_main_query_prints_each_check_and_exits_0(
    tmp_path: Path, offline: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    corpus = _corpus(tmp_path, LIFECYCLE)

    code = cli.main(["query", "--corpus", str(corpus), "--generated", "5"])

    assert code == 0
    assert capsys.readouterr().out.splitlines() == [
        *(f"fragment_instance.xml -> {lens}: 0 differences in 5 queries" for lens in offline),
        f"Total: 0 differences in {5 * len(offline)} queries over {len(offline)} checks",
        "Not checked: neo4j (name it with --lens neo4j), postgres (name it with --lens postgres)",
        "Not checked: duckdb (SQL/PGQ) (duckpgq does not load: run INSTALL duckpgq FROM "
        "community in DuckDB, or give --duckdb-extension-directory)",
    ]


def test_main_query_prints_each_difference_with_its_cypher_and_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rows: list[Row] = [(str(number),) for number in range(12)]
    found = {
        "a.xml -> rdf": QueryCheck(
            7,
            [
                QueryDifference(
                    3, "CYPHER 5\nMATCH (v:DDINode)\nRETURN v.key AS `v.key`", rows, rows[:1]
                ),
                QueryDifference(4, "CYPHER 5\nRETURN 1", [], "ValueError: no"),
            ],
        ),
        "b.xml -> reference": QueryCheck(0, error="ValueError: not DDI"),
    }
    monkeypatch.setattr(cli, "run_queries", lambda *args, **options: found)

    code = cli.main(["query", "--corpus", str(tmp_path), "--lens", "rdf"])

    assert code == 1
    assert capsys.readouterr().out.splitlines() == [
        "a.xml -> rdf: 2 differences in 7 queries",
        "  query 3:",
        "    CYPHER 5",
        "    MATCH (v:DDINode)",
        "    RETURN v.key AS `v.key`",
        f"    expected 12 rows: {rows[:10]!r}, and 2 more",
        "    got 1 rows: [('0',)]",
        "  query 4:",
        "    CYPHER 5",
        "    RETURN 1",
        "    expected 0 rows: []",
        "    got an error: ValueError: no",
        "b.xml -> reference: error: ValueError: not DDI",
        "Total: 3 differences in 7 queries over 2 checks",
    ]


def test_main_query_prints_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    found = {
        "a.xml -> memory": QueryCheck(5),
        "b.xml -> reference": QueryCheck(0, error="ValueError: x"),
    }
    monkeypatch.setattr(cli, "run_queries", lambda *args, **options: found)
    monkeypatch.setattr(cli, "default_query_lenses", lambda: ["memory"])

    code = cli.main(["query", "--corpus", str(tmp_path), "--json"])

    out, err = capsys.readouterr()
    assert code == 1
    assert json.loads(out) == {
        "a.xml -> memory": {"queries": 5, "differences": 0, "error": None},
        "b.xml -> reference": {"queries": 0, "differences": 0, "error": "ValueError: x"},
    }
    assert err == (
        "Not checked: neo4j (name it with --lens neo4j), rdf (no rdf extra), "
        "oxigraph (no oxigraph extra), postgres (name it with --lens postgres), "
        "duckdb (no duckdb extra)\n"
    )


def test_main_query_passes_its_options(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []

    def record(*args: Any, **options: Any) -> dict[str, QueryCheck]:
        calls.append((args, options))
        return {}

    monkeypatch.setattr(cli, "run_queries", record)

    assert cli.main(["query", "--corpus", str(tmp_path), "--lens", "neo4j", "memory"]) == 0
    assert (
        cli.main(
            [
                "query",
                "--corpus",
                str(tmp_path),
                "--generated",
                "7",
                "--documents",
                "2",
                "--lens",
                "neo4j",
                "--neo4j-uri",
                "bolt://other:7688",
            ]
        )
        == 0
    )

    (args, first), (_, second) = calls
    assert args == (tmp_path,)
    assert first == {
        "lenses": ["neo4j", "memory"],
        "generated": 100,
        "documents": 0,
        "settings": None,
        "postgres_uri": None,
        "duckdb_extension_directory": None,
    }
    assert second["settings"].neo4j_uri == "bolt://other:7688"
    assert (second["generated"], second["documents"]) == (7, 2)


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--documents", "-1"], "--documents must be 0 or more"),
        (["--generated", "-1"], "--generated must be 0 or more"),
    ],
)
def test_main_query_refuses_a_negative_count(
    tmp_path: Path, argv: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as stopped:
        cli.main(["query", "--corpus", str(tmp_path), *argv])

    assert stopped.value.code == 2
    assert message in capsys.readouterr().err


def test_main_query_exits_2_when_the_run_cannot_start(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["query", "--corpus", str(tmp_path / "missing")])

    assert code == 2
    assert "must be a folder" in capsys.readouterr().err
