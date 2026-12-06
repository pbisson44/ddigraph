"""``ddigraph.query`` on a live Neo4j: each Cypher version gives the evaluator's rows.

Every test is live: it skips unless ``DOCS_NEO4J_URI`` names a Neo4j 5 or
later server (``DOCS_NEO4J_AUTH`` gives ``user/password``, default
``neo4j/password``), and each test deletes every node there first. So point
it only at a server you can empty. On Neo4j 2025 or later, each query runs
in Cypher 5 and in Cypher 25; before, in Cypher 5 alone.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from neo4j import Driver, GraphDatabase
from test_query import HAND_WRITTEN, dataset_node, item, written

from ddigraph.config import Settings
from ddigraph.conform import queries
from ddigraph.conform.queries import same_rows
from ddigraph.ir.model import GraphChunk, Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.lens.neo4j import Neo4jLens
from ddigraph.query import (
    Order,
    Query,
    Version,
    compare,
    cypher_version,
    edge,
    evaluate,
    exists,
    generate,
    key,
    node,
    prop,
    run,
    to_cypher,
)
from ddigraph.schema._generated import model

pytestmark = pytest.mark.live

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")


def _auth() -> tuple[str, str]:
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    return user, password


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with the lens's schema."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to run queries on a live Neo4j")
    with GraphDatabase.driver(_LIVE_URI, auth=_auth()) as driver:
        for statement in model.DDL:
            driver.execute_query(statement)
        yield driver


@pytest.fixture(scope="module")
def versions(driver: Driver) -> list[Version]:
    """The Cypher versions the server runs: 5, and 25 from Neo4j 2025."""
    return ["5", "25"] if cypher_version(driver) == "25" else ["5"]


@pytest.fixture
def lens(driver: Driver) -> Neo4jLens:
    """A lens over an empty database."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    return Neo4jLens(driver)


def _check(built: Query, memory: MemoryLens, lens: Neo4jLens, versions: list[Version]) -> None:
    expected = evaluate(built, memory)
    for version in versions:
        actual = run(built, lens, cypher=version)
        assert same_rows(built, expected, actual), (to_cypher(built, version)[0], expected, actual)


def test_hand_written_and_generated_queries_give_the_evaluators_rows(
    lens: Neo4jLens, versions: list[Version]
) -> None:
    memory = written(MemoryLens())
    written(lens)

    for built in [*HAND_WRITTEN, *generate(memory, 150, seed=1)]:
        _check(built, memory, lens, versions)


def test_a_node_two_flavors_hold_matches_both_labels(
    lens: Neo4jLens, versions: list[Version]
) -> None:
    memory = MemoryLens()
    streams = {
        "l": [GraphChunk([dataset_node("l"), item("Category", "x", "lifecycle", "l.xml")])],
        "c": [
            GraphChunk(
                [
                    dataset_node("c", "cdi"),
                    item("CDICategory", "x", "cdi", "c.xml", name=Text("y"), description=Text("d")),
                ]
            )
        ],
    }
    for target in (memory, lens):
        for dataset_id, chunks in streams.items():
            target.write(chunks, dataset_id=dataset_id)

    for label in ("Category", "CDICategory", None):
        built = Query(match=[node("x", label)], returns=[prop("x", "name")])
        _check(built, memory, lens, versions)
    described = Query(
        match=[node("x")], returns=[prop("x", "description")], where=exists(prop("x", "name"))
    )
    _check(described, memory, lens, versions)
    assert evaluate(described, memory) == [(Text("d"),)]


def test_a_reach_in_a_dataset_may_step_through_a_node_outside_it(
    lens: Neo4jLens, versions: list[Version]
) -> None:
    memory = written(MemoryLens())
    written(lens)
    held = [item("Sequence", name, "lifecycle", "c.xml") for name in ("s1", "s3")]
    for target in (memory, lens):
        target.write([GraphChunk([dataset_node("c"), *held])], dataset_id="c")

    for hops in [(1, 2), (2, 2), (2, 3)]:
        built = Query(
            match=[node("a"), node("b"), edge("a", "BASED_ON", "b", hops=hops)],
            returns=[key("a"), key("b")],
            distinct=True,
            dataset_id="c",
        )
        _check(built, memory, lens, versions)


def test_languages_that_differ_in_case_alone_do_not_tie_in_an_order(
    lens: Neo4jLens, versions: list[Version]
) -> None:
    memory = MemoryLens()
    labels = [Text("x", "EN"), Text("x", "en"), Text("x", "en-gb"), Text("x", "en-GB")]
    held = [
        item("Variable", f"t{n}", "lifecycle", "t.xml", label=label)
        for n, label in enumerate(labels)
    ]
    for target in (memory, lens):
        target.write([GraphChunk([dataset_node("t"), *held])], dataset_id="t")

    for descending in (False, True):
        for limit in (1, 2, 3):
            built = Query(
                match=[node("v", "Variable")],
                returns=[prop("v", "label")],
                order_by=[Order(prop("v", "label"), descending)],
                limit=limit,
            )
            _check(built, memory, lens, versions)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Neo4j compares two strings by UTF-16 code units in <, <=, > and >=",
)
def test_neo4j_compares_a_character_above_u_ffff_by_code_point(
    lens: Neo4jLens, versions: list[Version]
) -> None:
    memory = MemoryLens()
    held = [
        item("Variable", "w1", "lifecycle", "w.xml", name=Text("\uff21")),
        item("Variable", "w2", "lifecycle", "w.xml", name=Text("\U00020000")),
    ]
    for target in (memory, lens):
        target.write([GraphChunk([dataset_node("w"), *held])], dataset_id="w")
    built = Query(
        match=[node("v", "Variable")],
        where=compare(prop("v", "name"), "<", "\U00020000"),
        returns=[prop("v", "name")],
    )

    _check(built, memory, lens, versions)


def test_run_picks_the_servers_cypher_version(lens: Neo4jLens, driver: Driver) -> None:
    written(lens)
    built = HAND_WRITTEN[0]

    assert run(built, lens) == run(built, lens, cypher=cypher_version(lens))
    assert run(built, driver) == run(built, lens)


def test_conform_query_finds_no_difference_on_a_fixture(driver: Driver, tmp_path: Any) -> None:
    import shutil
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "fragment_instance.xml"
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    shutil.copy(fixture, corpus / fixture.name)
    user, password = _auth()
    settings = Settings(neo4j_uri=_LIVE_URI or "", neo4j_user=user, neo4j_password=password)

    results = queries.run_queries(corpus, lenses=["neo4j"], generated=60, settings=settings)

    assert results
    assert all(check.queries == 60 and not check.differences for check in results.values())
    assert ("fragment_instance.xml -> neo4j (Cypher 25)" in results) == (
        cypher_version(driver) == "25"
    )
