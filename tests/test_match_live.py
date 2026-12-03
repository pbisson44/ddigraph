"""Candidate links on a live Neo4j 5: ``ddigraph match --neo4j``.

The gate: after a ``--neo4j`` run, a lens read and the store are unchanged,
since the lens never reads a ``CANDIDATE_SAME_AS`` edge and a candidate is
never a fact. Every test empties the server ``DOCS_NEO4J_URI`` names
(``DOCS_NEO4J_AUTH`` gives ``user/password``, default ``neo4j/password``), so
point it only at a server you can empty. It needs Splink (the ``match`` extra).
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from neo4j import Driver, GraphDatabase
from test_match import PLENTY, WAVE_1, WAVE_2, dataset, write
from test_store_cli import _tree

from ddigraph import cli, ir, urn
from ddigraph.conform import canonical
from ddigraph.graph.bootstrap import bootstrap_schema
from ddigraph.ir.model import GraphChunk, Node, Provenance, Text
from ddigraph.lens.neo4j import Marker, Neo4jLens
from ddigraph.store import Store

pytestmark = pytest.mark.live

_CANDIDATES = (
    "MATCH (a:DDINode)-[c:CANDIDATE_SAME_AS]->(b:DDINode)\n"
    "RETURN a.key AS start, b.key AS end, c.score AS score, c.model AS model,\n"
    "  c.generation AS generation\n"
    "ORDER BY start, end"
)
_RUNS = (
    "MATCH (a:DDINode)-[c:CANDIDATE_SAME_AS]->(b:DDINode)\n"
    "RETURN coalesce(a.ddi_id, a.dataset_id) AS start, coalesce(b.ddi_id, b.dataset_id) AS end,\n"
    "  c.datasets AS datasets, c.generation AS generation\n"
    "ORDER BY start, end, datasets"
)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "codebook_sample.xml"


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with only the lens's schema."""
    pytest.importorskip("splink")
    uri = os.environ.get("DOCS_NEO4J_URI")
    if not uri:
        pytest.skip("set DOCS_NEO4J_URI to a Neo4j 5 server it may empty")
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        bootstrap_schema(driver, drop_legacy=True)
        yield driver


@pytest.fixture
def store(driver: Driver, tmp_path: Path) -> Store:
    """Waves 1 and 2 as datasets ``a`` and ``b``, in the store and loaded as a load does."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    found = Store(tmp_path / "store")
    lens = Neo4jLens(driver, batch_size=3)
    for dataset_id, rows in (("a", WAVE_1), ("b", WAVE_2)):
        write(found, dataset_id, rows)
        generation = found.manifest(dataset_id)
        lens.apply(found.changes(dataset_id, 0), dataset_id=dataset_id)
        marker = Marker(generation.number, generation.key_scheme, generation.created)
        lens.move_marker(dataset_id, marker)
    return found


def _load(driver: Driver, store: Store, dataset_id: str, chunks: list[GraphChunk]) -> None:
    """Write the next generation of a dataset, and load it as a delta load does."""
    since = len(store.generations(dataset_id)) if dataset_id in store.datasets() else 0
    store.write(dataset_id, chunks, memory_limit=PLENTY)
    generation = store.manifest(dataset_id)
    lens = Neo4jLens(driver)
    lens.apply(store.changes(dataset_id, since), dataset_id=dataset_id)
    lens.move_marker(
        dataset_id, Marker(generation.number, generation.key_scheme, generation.created)
    )


def _variables(dataset_id: str, *rows: tuple[str, str, str]) -> list[GraphChunk]:
    """A dataset of Lifecycle variables, whose URNs other datasets may hold too."""
    nodes = []
    for ddi_id, name, label in rows:
        identity = urn.Urn("int.example", ddi_id, "1")
        properties: dict[str, Any] = {
            "ddi_id": ddi_id,
            "agency": "int.example",
            "version": "1",
            "name": Text(name),
        }
        nodes.append(
            Node(
                urn.key(identity),
                "Variable",
                identity,
                {**properties, "label": Text(label, "en")},
                provenance=Provenance(f"{dataset_id}.xml", "lifecycle", 3),
            )
        )
    return [GraphChunk(nodes=[dataset(dataset_id)]), GraphChunk(nodes=nodes)]


def _runs(driver: Driver) -> list[dict[str, Any]]:
    return [record.data() for record in driver.execute_query(_RUNS).records]


def _match(store: Store, out: Path, *options: str, pair: Sequence[str] = "ab") -> None:
    """Run ``ddigraph match a b --neo4j`` against the live server, or ``b a`` with ``pair``."""
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    cli.main(
        [
            "match",
            *pair,
            "--out",
            str(out),
            "--neo4j",
            "--store",
            str(store.root),
            "--neo4j-uri",
            os.environ["DOCS_NEO4J_URI"],
            "--neo4j-user",
            user,
            "--neo4j-password",
            password,
            *options,
        ]
    )


def _written(driver: Driver) -> list[dict[str, Any]]:
    return [record.data() for record in driver.execute_query(_CANDIDATES).records]


def test_a_neo4j_run_leaves_the_lens_read_and_the_store_unchanged(
    driver: Driver, store: Store, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lens = Neo4jLens(driver, batch_size=3)
    reads = {dataset_id: canonical(lens.read(dataset_id=dataset_id)) for dataset_id in "ab"}
    every = canonical(lens.read())
    files = _tree(store.root)
    out = tmp_path / "candidates.jsonl"

    _match(store, out, "--threshold", "0")

    lines = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert lines
    assert _written(driver) == lines
    assert capsys.readouterr().out.splitlines()[-1] == (
        f"Neo4j: {len(lines)} CANDIDATE_SAME_AS edges written, 0 from an earlier run removed"
    )
    assert {dataset_id: canonical(lens.read(dataset_id=dataset_id)) for dataset_id in "ab"} == (
        reads
    )
    assert canonical(lens.read()) == every
    assert _tree(store.root) == files
    # Nor does a repair see anything to put back.
    for dataset_id in "ab":
        repaired = lens.repair(store, dataset_id, dry_run=True)
        assert (repaired.buckets, repaired.removed_relationships) == ([], 0)


def test_a_later_run_replaces_the_candidates_of_the_earlier_one(
    driver: Driver, store: Store, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "candidates.jsonl"
    _match(store, out, "--threshold", "0")
    every = _written(driver)
    _match(store, out, "--threshold", "0")
    assert _written(driver) == every

    _match(store, out)
    kept = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert _written(driver) == kept
    assert len(kept) < len(every)
    assert capsys.readouterr().out.splitlines()[-1] == (
        f"Neo4j: {len(kept)} CANDIDATE_SAME_AS edges written, "
        f"{len(every)} from an earlier run removed"
    )

    # Another label's run leaves these alone, and so does a run the other way round.
    _match(store, tmp_path / "questions.jsonl", "--label", "Question")
    assert _written(driver) == kept
    _match(store, tmp_path / "reverse.jsonl", pair="ba")
    reverse = [
        json.loads(line)
        for line in (tmp_path / "reverse.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert reverse
    by_pair = sorted([*kept, *reverse], key=lambda row: (row["start"], row["end"]))
    assert _written(driver) == by_pair


def test_a_rerun_replaces_the_edge_of_a_node_that_left_the_dataset(
    driver: Driver, tmp_path: Path
) -> None:
    """X leaves dataset a, but c still holds it, so Neo4j keeps the node."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    store = Store(tmp_path / "store")
    income = ("X", "income", "Household income")
    age = ("Z", "age", "Age")
    _load(driver, store, "a", _variables("a", income, age))
    _load(driver, store, "c", _variables("c", income))
    _load(
        driver,
        store,
        "b",
        _variables("b", ("Y", "income", "Household income total"), ("Q", "agex", "Age of person")),
    )
    out = tmp_path / "candidates.jsonl"
    _match(store, out, "--threshold", "0")
    assert _runs(driver) == [
        {"start": "X", "end": "Y", "datasets": ["a", "b"], "generation": [1, 1]},
        {"start": "Z", "end": "Q", "datasets": ["a", "b"], "generation": [1, 1]},
    ]

    _load(driver, store, "a", _variables("a", age))
    _match(store, out, "--threshold", "0")

    assert _runs(driver) == [
        {"start": "Z", "end": "Q", "datasets": ["a", "b"], "generation": [2, 1]}
    ]


def test_a_run_the_other_way_round_keeps_the_edges_between_nodes_both_hold(
    driver: Driver, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    driver.execute_query("MATCH (n) DETACH DELETE n")
    store = Store(tmp_path / "store")
    rows = (("X", "income", "Household income"), ("Y", "incomes", "Household income total"))
    for dataset_id in "ab":
        _load(driver, store, dataset_id, _variables(dataset_id, *rows))
    out = tmp_path / "candidates.jsonl"

    _match(store, out, "--threshold", "0")
    _match(store, out, "--threshold", "0", pair="ba")
    _match(store, out, "--threshold", "0")

    assert capsys.readouterr().out.splitlines()[-1] == (
        "Neo4j: 2 CANDIDATE_SAME_AS edges written, 2 from an earlier run removed"
    )
    assert [(run["start"], run["end"], run["datasets"]) for run in _runs(driver)] == [
        ("X", "Y", ["a", "b"]),
        ("X", "Y", ["b", "a"]),
        ("Y", "X", ["a", "b"]),
        ("Y", "X", ["b", "a"]),
    ]


def test_a_rerun_replaces_the_candidates_between_dataset_nodes(
    driver: Driver, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A Dataset node has no IN_DATASET edge, yet a rerun still finds its candidates."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    store = Store(tmp_path / "store")
    for wave in ("wave1", "wave2"):
        name = f"Survey of households, {wave}"
        _load(driver, store, wave, list(ir.parse(FIXTURE, dataset_id=wave, dataset_name=name)))
    out = tmp_path / "candidates.jsonl"

    for _ in range(2):
        _match(store, out, "--label", "Dataset", "--threshold", "0", pair=("wave1", "wave2"))

    assert capsys.readouterr().out.splitlines()[-1] == (
        "Neo4j: 1 CANDIDATE_SAME_AS edges written, 1 from an earlier run removed"
    )
    assert _runs(driver) == [
        {"start": "wave1", "end": "wave2", "datasets": ["wave1", "wave2"], "generation": [1, 1]}
    ]
