"""The store and the Neo4j lens together, on a live server.

The store's read gives the Dataset node alone, then node chunks, then chunks
of relationships only; this checks the Neo4j lens takes that order. Then
deltas compose on Neo4j as they do on the memory lens
(``tests/test_merkle.py``), and a later load fills a stub in either order
(``tests/test_store_stubs.py``). It needs a Neo4j 5 server it may empty:
``DOCS_NEO4J_URI`` (``DOCS_NEO4J_AUTH`` gives ``user/password``, default
``neo4j/password``).
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from lens_laws import assert_get_put, assert_put_get
from neo4j import Driver, GraphDatabase
from test_merkle import DATASET, graph, graphs
from test_store_stubs import concept, holding, referring

from ddigraph import ir
from ddigraph.graph.bootstrap import bootstrap_schema
from ddigraph.ir.model import GraphChunk, Node, Relationship
from ddigraph.lens.neo4j import Neo4jLens
from ddigraph.store import Change, Store

pytestmark = pytest.mark.live

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.xml"))


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with the lens's schema."""
    uri = os.environ.get("DOCS_NEO4J_URI")
    if not uri:
        pytest.skip("set DOCS_NEO4J_URI to a Neo4j 5 server it may empty")
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        bootstrap_schema(driver, drop_legacy=True)
        yield driver


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_the_neo4j_lens_keeps_the_laws_for_a_generation(
    path: Path, driver: Driver, tmp_path: Path
) -> None:
    driver.execute_query("MATCH (n) DETACH DELETE n")
    store = Store(tmp_path)
    store.write(path.stem, ir.parse(path, dataset_id=path.stem), memory_limit=1 << 20)
    lens = Neo4jLens(driver)

    assert_put_get(lens, store.read(path.stem), path.stem)
    assert_get_put(lens, path.stem)


# -- deltas compose, and a later node fills a stub, on Neo4j -----------------------------------

_NODES = "MATCH (n:DDINode) RETURN n.key AS key, labels(n) AS labels, properties(n) AS properties"
_EDGES = (
    "MATCH (a:DDINode)-[r]->(b:DDINode)\n"
    "RETURN a.key AS start, type(r) AS type, b.key AS end, properties(r) AS properties"
)
#: A few examples by default; the loaded profile when slow.
_FEW = settings(max_examples=4, deadline=None, suppress_health_check=[HealthCheck.too_slow])
_DEEP = settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])
_PROFILES = pytest.mark.parametrize(
    "profile",
    [pytest.param(_FEW, id="few"), pytest.param(_DEEP, id="deep", marks=pytest.mark.slow)],
)


def _dump(driver: Driver) -> tuple[list[Any], list[Any]]:
    """Every :DDINode with its labels and properties, and every relationship between them."""
    nodes = driver.execute_query(_NODES).records
    edges = driver.execute_query(_EDGES).records
    return (
        sorted(((r["key"], sorted(r["labels"]), r["properties"]) for r in nodes), key=repr),
        sorted(((r["start"], r["type"], r["end"], r["properties"]) for r in edges), key=repr),
    )


def _applied(driver: Driver, *deltas: Iterable[tuple[Change, Node | Relationship]]) -> Any:
    """The graph an empty database holds once each delta of the dataset is applied in turn."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    lens = Neo4jLens(driver, batch_size=5)
    for rows in deltas:
        lens.apply(rows, dataset_id=DATASET)
    return _dump(driver)


@_PROFILES
def test_deltas_compose_on_neo4j(profile: settings, driver: Driver) -> None:
    """g1 then diff(g1, g2) then diff(g2, g3) gives the graph g1 then diff(g1, g3) gives, and g3."""

    @profile
    @given(graphs(), graphs(), st.one_of(graphs(), graphs(range(1000, 1060)), st.just(graph({}))))
    def check(first: list[GraphChunk], second: list[GraphChunk], third: list[GraphChunk]) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder))
            for stream in (first, second, third):
                store.write(DATASET, stream, memory_limit=1 << 20)
            stepwise = _applied(
                driver,
                store.changes(DATASET, 0, 1),
                store.changes(DATASET, 1, 2),
                store.changes(DATASET, 2, 3),
            )
            direct = _applied(driver, store.changes(DATASET, 0, 1), store.changes(DATASET, 1, 3))
            whole = _applied(driver, store.changes(DATASET, 0, 3))
        driver.execute_query("MATCH (n) DETACH DELETE n")
        Neo4jLens(driver).write(third, dataset_id=DATASET)

        assert stepwise == direct == whole == _dump(driver)

    check()


def _fill(driver: Driver, folder: Path, order: tuple[str, ...], through_store: bool) -> Any:
    """Load datasets ``a`` and ``b`` in an order, through the store and apply or through write."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    lens = Neo4jLens(driver)
    store = Store(folder / "-".join(order))
    streams = {"a": referring(), "b": holding()}
    for dataset_id in order:
        if through_store:
            store.write(dataset_id, streams[dataset_id], memory_limit=1 << 20)
            lens.apply(store.changes(dataset_id, 0), dataset_id=dataset_id)
        else:
            lens.write(streams[dataset_id], dataset_id=dataset_id)
    return _dump(driver)


def test_a_later_load_of_the_real_node_fills_the_stub_in_either_order(
    driver: Driver, tmp_path: Path
) -> None:
    graphs_ = {
        (order, through_store): _fill(driver, tmp_path, order, through_store)
        for order in (("a", "b"), ("b", "a"))
        for through_store in (False, True)
    }

    nodes, edges = graphs_[("a", "b"), True]
    assert all(found == (nodes, edges) for found in graphs_.values())
    x, y = concept("x", "b"), concept("y", "a")
    [(_key, labels, properties)] = [node for node in nodes if node[0] == x.key]
    assert labels == ["Concept", "DDINode"]
    assert "unresolved_reason" not in properties
    assert properties["label"] == "x in b"
    assert (y.key, "BROADER", x.key, {}) in edges
    memberships = sorted(
        end for start, type_, end, _ in edges if start == x.key and type_ == "IN_DATASET"
    )
    assert len(memberships) == 2
