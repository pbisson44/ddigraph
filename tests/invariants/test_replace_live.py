"""Idempotent and isolated replace (live).

Loading a file twice equals loading it once, and a replace of dataset A leaves
dataset B's dump equal.

The loads go through :func:`ddigraph.load` into the Neo4j server
``DOCS_NEO4J_URI`` names, which every test empties: point it only at a
server you can empty. A dump is every node's labels and properties, by key,
and every relationship's type, ends and properties, the lens's own
``IN_DATASET`` included; dataset B's dump is its Dataset node, the nodes in
it, and the relationships between them. Pairs of datasets share nodes when
B is A's file under another dataset, or a document that holds fragments of
A or refers to them. Two files that give one node other properties are the
exception, by design: reloading A sets the node as A gives it, so a
generated pair agrees on each real node it shares.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from corpus import (
    FIXTURE_DIR,
    LIVE_URI,
    PROFILES,
    Document,
    agree,
    documents,
    emptied,
    fixtures,
    live_driver,
    needs_neo4j,
    read,
    written,
)
from hypothesis import assume, given, settings, strategies as st
from neo4j import Driver
from pydantic import SecretStr
from test_lens_memory import CDI_REFERRING, SHARING

import ddigraph
from ddigraph import urn
from ddigraph.config import Settings
from ddigraph.ir.model import DATASET_LOCAL_ID

pytestmark = [pytest.mark.live, needs_neo4j]

#: Every node, by key, with its sorted labels and its properties.
_NODES = (
    "MATCH (n) WHERE $dataset IS NULL OR n.key = $dataset\n"
    "  OR EXISTS { (n)-[:IN_DATASET]->(:DDINode {key: $dataset}) }\n"
    "RETURN n.key AS key, labels(n) AS labels, properties(n) AS properties"
)
_RELATIONSHIPS = (
    "MATCH (a)-[r]->(b) WHERE a.key IN $keys AND b.key IN $keys\n"
    "RETURN a.key AS start, type(r) AS type, b.key AS end, properties(r) AS properties"
)


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    with live_driver() as driver:
        yield driver


@pytest.fixture(scope="module")
def target() -> Settings:
    """The settings of a load into the live server."""
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    return Settings(neo4j_uri=LIVE_URI or "", neo4j_user=user, neo4j_password=SecretStr(password))


def _dump(driver: Driver, dataset_id: str | None = None) -> tuple[list[Any], list[Any]]:
    """Return the whole graph, or one dataset's part of it, sorted."""
    dataset = None if dataset_id is None else urn.key(urn.Scoped(dataset_id, DATASET_LOCAL_ID))
    nodes = driver.execute_query(_NODES, dataset=dataset).records
    keys = [record["key"] for record in nodes]
    edges = driver.execute_query(_RELATIONSHIPS, keys=keys).records
    return (
        sorted(((r["key"], sorted(r["labels"]), r["properties"]) for r in nodes), key=repr),
        sorted(((r["start"], r["type"], r["end"], r["properties"]) for r in edges), key=repr),
    )


def _load(settings: Settings, path: Path, dataset_id: str, replace: bool = False) -> None:
    ddigraph.load(path, dataset_id=dataset_id, replace=replace, settings=settings)


@fixtures
def test_loading_a_fixture_twice_equals_loading_it_once(
    path: Path, driver: Driver, target: Settings
) -> None:
    emptied(driver)
    _load(target, path, "a")
    once = _dump(driver)

    _load(target, path, "a")
    assert _dump(driver) == once
    _load(target, path, "a", replace=True)
    assert _dump(driver) == once


_SHARED = {
    "same file": ("fragment_instance.xml", None),
    "shared fragments": ("fragment_instance.xml", SHARING),
    "a CDI stub of a DDI-L node": ("fragment_instance.xml", CDI_REFERRING),
    "Codebook": ("codebook_sample.xml", None),
}


@pytest.mark.parametrize("case", _SHARED)
def test_replacing_a_dataset_leaves_another_dataset_as_it_was(
    case: str, driver: Driver, target: Settings, tmp_path: Path
) -> None:
    name, text = _SHARED[case]
    first = FIXTURE_DIR / name
    second = first if text is None else tmp_path / "second.xml"
    if text is not None:
        second.write_text(text, encoding="utf-8")
    emptied(driver)
    _load(target, first, "a")
    _load(target, second, "b")
    before, whole = _dump(driver, "b"), _dump(driver)

    _load(target, first, "a", replace=True)

    assert _dump(driver, "b") == before
    assert _dump(driver) == whole


@PROFILES
def test_a_replace_of_a_generated_document_leaves_the_other_as_it_was(
    profile: settings, driver: Driver, target: Settings
) -> None:
    @profile
    @given(documents, st.none() | documents)
    def check(document: Document, other: Document | None) -> None:
        with written(document.text, (other or document).text) as [first, second]:
            assume(agree(read(first)[0], read(second)[0]))
            emptied(driver)
            _load(target, first, "a")
            once = _dump(driver)
            _load(target, first, "a")
            assert _dump(driver) == once
            _load(target, second, "b")
            before = _dump(driver, "b")
            _load(target, first, "a", replace=True)
            assert _dump(driver, "b") == before

    check()
