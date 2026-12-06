"""Cross-engine query conformance: does every engine give the reference's rows?

``python -m ddigraph.conform query`` writes each corpus file (and the
generated documents :func:`ddigraph.conform.run` adds) to each lens, with the
lens set-up of :func:`ddigraph.conform.run`. It draws queries over the
file's graph (:func:`ddigraph.query.generate`), runs each on every lens
(:func:`ddigraph.query.run`) and compares the rows with those of the
reference evaluator (:func:`ddigraph.query.evaluate`) over the reference
lens: as multisets, and, for a query with an ORDER BY, also the sorted
columns row by row.

The lenses are ``memory`` (the reference lens), ``rdf`` (its graph read
back through Turtle), ``oxigraph``, ``duckdb`` (the SQL lens on DuckDB in
memory), and two that run only when named: ``neo4j``, which deletes every
node in its database, and ``postgres`` (the SQL lens on PostgreSQL), which
drops the SQL lens's tables in its own. On Neo4j 2025 or later, each query
runs in Cypher 5 and in Cypher 25; before, in Cypher 5. On DuckDB, each
query runs as SQL, then, when the duckpgq extension loads (it must be
installed, in DuckDB's extension folder or the one given), as SQL/PGQ too.
"""

from __future__ import annotations

import functools
import tempfile
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, cast

import msgspec

from ddigraph.config import Settings
from ddigraph.conform import (
    _ONLY_BY_NAME,
    _files,
    _installed,
    _lens_duckdb,
    _lens_ir,
    _lens_neo4j,
    _lens_oxigraph,
    _lens_postgres,
    _lens_rdf,
    postgres_server,
)
from ddigraph.ir.model import Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import (
    Query,
    Row,
    Version,
    cypher_version,
    evaluate,
    generate,
    run,
    to_cypher,
)

if TYPE_CHECKING:
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.rdf import RDFLens
    from ddigraph.lens.sql import SQLLens

#: Every lens ``conform query`` knows.
QUERY_LENSES = ("memory", "neo4j", "rdf", "oxigraph", "postgres", "duckdb")

#: What follows a file's name and ``-> duckdb`` in the check of DuckDB with duckpgq.
DUCKPGQ_CHECK = " (SQL/PGQ)"

#: Lens -> what makes it, written a file; ``neo4j`` needs its database open.
_MAKERS: dict[str, Callable[[Path, str | None], MemoryLens | RDFLens | OxigraphLens]] = {
    "memory": _lens_ir,
    "rdf": _lens_rdf,
    "oxigraph": _lens_oxigraph,
}


class QueryDifference(msgspec.Struct, frozen=True):
    """A query whose rows an engine gave otherwise than the reference.

    Attributes:
        number: The query's place among the file's generated queries, from 0.
        cypher: The query, as Cypher 5 text.
        expected: The reference's rows.
        actual: The engine's rows, or the error it raised, as text.
    """

    number: int
    cypher: str
    expected: list[Row]
    actual: list[Row] | str


class QueryCheck(msgspec.Struct, frozen=True):
    """What one file gave on one engine.

    Attributes:
        queries: How many queries ran.
        differences: The queries whose rows differ.
        error: Why the engine could not be set up, or the reference could
            not read the file; None when it ran.
    """

    queries: int
    differences: list[QueryDifference] = msgspec.field(default_factory=list)
    error: str | None = None


def default_query_lenses() -> list[str]:
    """Return the lenses :func:`run_queries` checks when it is given none.

    Returns:
        Each lens but ``neo4j`` and ``postgres`` whose extra is installed, in
        :data:`QUERY_LENSES` order.
    """
    return [name for name in QUERY_LENSES if name not in _ONLY_BY_NAME and _installed(name)]


def run_queries(
    corpus: Path,
    *,
    lenses: Sequence[str] = (),
    generated: int = 100,
    documents: int = 0,
    settings: Settings | None = None,
    postgres_uri: str | None = None,
    duckdb_extension_directory: Path | None = None,
) -> dict[str, QueryCheck]:
    """Run generated queries on every lens over a corpus, and compare each with the reference.

    Args:
        corpus: A folder of DDI files, read as :func:`ddigraph.conform.run`
            reads it.
        lenses: Lens names, from :data:`QUERY_LENSES`; empty means
            :func:`default_query_lenses`.
        generated: How many queries to draw over each file's graph.
        documents: How many generated documents to add, as
            :func:`ddigraph.conform.run` does.
        settings: Where the ``neo4j`` lens's database is; None reads the
            environment (``DDIGRAPH_NEO4J_URI``...).
        postgres_uri: The PostgreSQL server of the ``postgres`` lens; None
            reads ``DDIGRAPH_POSTGRES_URI``.
        duckdb_extension_directory: Where the ``duckdb`` lens looks for the
            duckpgq extension; None for DuckDB's own extension folder.

    Returns:
        A check per ``"{file} -> {lens}"``; for Neo4j, per
        ``"{file} -> neo4j (Cypher {version})"``; for DuckDB with duckpgq,
        also ``"{file} -> duckdb (SQL/PGQ)"``; and ``"{file} -> reference"``
        for a file the reference cannot read.

    Raises:
        ValueError: If ``corpus`` is not a folder, a lens name is unknown,
            ``generated`` is below 0, or ``postgres`` is named with no server.
    """
    root = Path(corpus)
    if not root.is_dir():
        raise ValueError(f"The corpus must be a folder: {root}")
    unknown = sorted(set(lenses) - set(QUERY_LENSES))
    if unknown:
        raise ValueError(
            f"Unknown lens {', '.join(unknown)}; expected one of {', '.join(QUERY_LENSES)}"
        )
    if generated < 0:
        raise ValueError(f"generated must be 0 or more, not {generated}")
    names = list(dict.fromkeys(lenses)) or default_query_lenses()
    uri = postgres_server(postgres_uri) if "postgres" in names else ""
    results: dict[str, QueryCheck] = {}
    with tempfile.TemporaryDirectory() as folder:
        for name, (path, flavor) in _files(root, documents, Path(folder)).items():
            try:
                reference = _lens_ir(path, flavor)
                queries = generate(reference, generated)
                expected = [evaluate(query, reference) for query in queries]
            except Exception as exc:  # noqa: BLE001 - a file the reference cannot read is a finding too
                results[f"{name} -> reference"] = QueryCheck(0, error=_error(exc))
                continue
            for lens in names:
                try:
                    if lens == "neo4j":
                        with _lens_neo4j(
                            path, settings=settings or Settings(), flavor=flavor
                        ) as db:
                            versions: tuple[Version, ...] = (
                                ("5", "25") if cypher_version(db) == "25" else ("5",)
                            )
                            for version in versions:
                                runner = functools.partial(run, target=db, cypher=version)
                                check = _check(queries, expected, runner)
                                results[f"{name} -> neo4j (Cypher {version})"] = check
                        continue
                    if lens == "postgres":
                        with _lens_postgres(path, uri=uri, flavor=flavor) as sql:
                            runner = functools.partial(run, target=sql)
                            results[f"{name} -> postgres"] = _check(queries, expected, runner)
                        continue
                    if lens == "duckdb":
                        with _lens_duckdb(
                            path, flavor, extension_directory=duckdb_extension_directory
                        ) as sql:
                            runner = functools.partial(run, target=sql)
                            results[f"{name} -> duckdb"] = _check(queries, expected, runner)
                            if _load_duckpgq(sql):
                                check = _check(queries, expected, runner)
                                results[f"{name} -> duckdb{DUCKPGQ_CHECK}"] = check
                        continue
                    target = _MAKERS[lens](path, flavor)
                except Exception as exc:  # noqa: BLE001 - a lens that cannot be set up is a finding, not the end
                    results[f"{name} -> {lens}"] = QueryCheck(0, error=_error(exc))
                    continue
                runner = functools.partial(run, target=target)
                results[f"{name} -> {lens}"] = _check(queries, expected, runner)
    return results


def same_rows(query: Query, expected: Sequence[Row], actual: Sequence[Row]) -> bool:
    """Return whether an engine's rows are the reference's.

    Rows compare as multisets, each value with its type (``1`` is not
    ``True``); with an ORDER BY, the sorted columns must also come in the
    same order, row by row. Rows the order leaves tied may come in any order.

    Args:
        query: The query.
        expected: The reference's rows.
        actual: The engine's rows.

    Returns:
        Whether they are the same.
    """
    if Counter(map(_typed, expected)) != Counter(map(_typed, actual)):
        return False
    if not query.order_by:
        return True
    sorted_by = [query.returns.index(order.term) for order in query.order_by]

    def keys(rows: Sequence[Row]) -> list[tuple[object, ...]]:
        return [tuple(_typed(row)[at] for at in sorted_by) for row in rows]

    return keys(expected) == keys(actual)


def _check(
    queries: list[Query], expected: list[list[Row]], runner: Callable[[Query], list[Row]]
) -> QueryCheck:
    """Run each query on an engine, and keep those whose rows differ from the reference's."""
    differences = []
    for number, (query, want) in enumerate(zip(queries, expected, strict=True)):
        try:
            got: list[Row] | str = runner(query)
        except Exception as exc:  # noqa: BLE001 - an engine that fails a query differs on it
            got = _error(exc)
        if isinstance(got, str) or not same_rows(query, want, got):
            differences.append(QueryDifference(number, to_cypher(query)[0], want, got))
    return QueryCheck(len(queries), differences)


def _load_duckpgq(lens: SQLLens) -> bool:
    """Load duckpgq on a DuckDB lens's connection, if it is installed, so queries run as SQL/PGQ.

    Returns:
        Whether it loaded.
    """
    import duckdb

    try:
        cast("duckdb.DuckDBPyConnection", lens.connection).execute("LOAD duckpgq")
    except duckdb.Error:
        return False
    return lens.property_graph()


def _typed(row: Row) -> tuple[object, ...]:
    """Return a row with each value's type beside it, a text's parts included."""
    return tuple(
        (
            type(value).__name__,
            type(value.value).__name__,
            value.value,
            type(value.lang).__name__,
            value.lang,
        )
        if isinstance(value, Text)
        else (type(value).__name__, value)
        for value in row
    )


def _error(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}"


__all__ = [
    "DUCKPGQ_CHECK",
    "QUERY_LENSES",
    "QueryCheck",
    "QueryDifference",
    "default_query_lenses",
    "run_queries",
    "same_rows",
]
