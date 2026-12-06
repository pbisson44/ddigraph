"""Lens round-trip: writing a stream to any lens and reading it back gives the stream.

``tests/lens_laws.py`` states it once (PutGet, with GetPut and Isolation
beside it), and the lens tests run it on the ``ci`` profile: ``LawTests`` in
``tests/test_lens_memory.py`` over every fixture and generated documents,
subclassed for each in-memory lens and for the SQL lens on DuckDB and
PostgreSQL (``tests/test_lens_sql.py``), and ``tests/test_lens_neo4j.py`` for
Neo4j. This module checks that every lens has those tests, and runs the same
laws on the loaded profile, so the deep run covers them too.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterator

import pytest
from corpus import DEEP, Document, documents, emptied, live_driver, needs_neo4j, read, written
from hypothesis import given
from lens_laws import assert_get_put, assert_put_get
from neo4j import Driver

from ddigraph.conform import LENSES
from ddigraph.lens import Lens

#: Each lens ``ddigraph.conform`` checks -> its test module and its class.
_TESTED = {
    "ir": ("test_lens_memory", "ddigraph.lens.memory", "MemoryLens"),
    "networkx": ("test_lens_networkx", "ddigraph.lens.networkx", "NetworkXLens"),
    "pandas": ("test_lens_pandas", "ddigraph.lens.pandas", "PandasLens"),
    "rdf": ("test_lens_rdf", "ddigraph.lens.rdf", "RDFLens"),
    "oxigraph": ("test_lens_oxigraph", "ddigraph.lens.oxigraph", "OxigraphLens"),
}

#: Each SQL lens ``ddigraph.conform`` checks -> its LawTests class in ``test_lens_sql``.
_SQL = {"duckdb": "TestDuckDBLens", "postgres": "TestPostgresLens"}


def _lens_class(name: str) -> type[Lens]:
    _module, where, cls = _TESTED[name]
    found: type[Lens] = getattr(importlib.import_module(where), cls)
    return found


@pytest.mark.parametrize("name", sorted(_TESTED))
def test_each_in_memory_lens_runs_the_shared_laws(name: str) -> None:
    module, _where, _cls = _TESTED[name]
    law_tests = importlib.import_module("test_lens_memory").LawTests
    tests = importlib.import_module(module)

    made = {
        type(cls().make())
        for cls in vars(tests).values()
        if isinstance(cls, type) and issubclass(cls, law_tests) and cls is not law_tests
    }

    assert made == {_lens_class(name)}


def test_every_lens_conform_checks_has_its_law_tests() -> None:
    neo4j_tests = importlib.import_module("test_lens_neo4j")
    sql_tests = importlib.import_module("test_lens_sql")
    law_tests = importlib.import_module("test_lens_memory").LawTests

    assert set(LENSES) == {*_TESTED, *_SQL, "neo4j"}
    assert neo4j_tests.assert_put_get is assert_put_get
    assert neo4j_tests.assert_get_put is assert_get_put
    assert all(issubclass(getattr(sql_tests, name), law_tests) for name in _SQL.values())


def _laws(make: Callable[[], Lens], document: Document) -> None:
    with written(document.text) as [path]:
        chunks, _report = read(path, chunk_size=3)
    lens = make()
    assert_put_get(lens, chunks, path.stem)
    assert_get_put(lens, path.stem)


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(_TESTED))
def test_each_in_memory_lens_keeps_the_laws_deeply(name: str) -> None:
    make = _lens_class(name)

    @DEEP
    @given(documents)
    def check(document: Document) -> None:
        _laws(make, document)

    check()


@pytest.mark.slow
def test_the_duckdb_lens_keeps_the_laws_deeply() -> None:
    duckdb = pytest.importorskip("duckdb")
    from ddigraph.lens.sql import SQLLens

    @DEEP
    @given(documents)
    def check(document: Document) -> None:
        _laws(lambda: SQLLens(duckdb.connect()), document)

    check()


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    with live_driver() as driver:
        yield driver


@pytest.mark.slow
@pytest.mark.live
@needs_neo4j
def test_the_neo4j_lens_keeps_the_laws_deeply(driver: Driver) -> None:
    from ddigraph.lens.neo4j import Neo4jLens

    @DEEP
    @given(documents)
    def check(document: Document) -> None:
        _laws(lambda: Neo4jLens(emptied(driver)), document)

    check()
