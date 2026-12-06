"""Anti-entropy on a live Neo4j 5: ``Neo4jLens.bucket_hashes`` and ``Neo4jLens.repair``.

Every test empties the server ``DOCS_NEO4J_URI`` names (``DOCS_NEO4J_AUTH``
gives ``user/password``, default ``neo4j/password``), so point it only at a
server you can empty. A dataset is loaded as ``ddigraph load --store`` loads
it: written to the store, applied whole, with its marker on the generation.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import msgspec
import pytest
from neo4j import Driver, GraphDatabase
from test_store_stubs import _dataset, concept, holding, referring

from ddigraph import ir
from ddigraph.conform import canonical
from ddigraph.graph.bootstrap import bootstrap_schema
from ddigraph.ir.model import GraphChunk, Relationship
from ddigraph.lens.neo4j import Marker, Neo4jLens, RepairResult
from ddigraph.store import Store, merkle

pytestmark = pytest.mark.live

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.xml"))
CODEBOOK = Path(__file__).parent / "fixtures" / "codebook_sample.xml"
REUSABLE = Path(__file__).parent / "fixtures" / "reusable_fragments.xml"
CDI = Path(__file__).parent / "fixtures" / "ir_cdi_valid.xml"

_NODES = "MATCH (n:DDINode) RETURN n.key AS key, labels(n) AS labels, properties(n) AS properties"
_EDGES = (
    "MATCH (a:DDINode)-[r]->(b:DDINode)\n"
    "RETURN a.key AS start, type(r) AS type, b.key AS end, properties(r) AS properties"
)


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with only the lens's schema."""
    uri = os.environ.get("DOCS_NEO4J_URI")
    if not uri:
        pytest.skip("set DOCS_NEO4J_URI to a Neo4j 5 server it may empty")
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        bootstrap_schema(driver, drop_legacy=True)
        yield driver


@pytest.fixture
def lens(driver: Driver) -> Neo4jLens:
    driver.execute_query("MATCH (n) DETACH DELETE n")
    return Neo4jLens(driver, batch_size=7)


def _load(lens: Neo4jLens, store: Store, dataset_id: str, chunks: Any) -> None:
    """Write a stream as the dataset's next generation, and apply it whole, as a load does."""
    number = store.write(dataset_id, chunks, memory_limit=1 << 24)
    lens.apply(store.changes(dataset_id, 0, number), dataset_id=dataset_id)
    generation = store.manifest(dataset_id, number)
    lens.move_marker(dataset_id, Marker(number, generation.key_scheme, generation.created))


def _dump(driver: Driver) -> tuple[list[Any], list[Any]]:
    """Every :DDINode, every relationship between them, and the markers, sorted."""
    nodes = driver.execute_query(_NODES).records
    edges = driver.execute_query(_EDGES).records
    return (
        sorted(((r["key"], sorted(r["labels"]), r["properties"]) for r in nodes), key=repr),
        sorted(((r["start"], r["type"], r["end"], r["properties"]) for r in edges), key=repr),
    )


def _nothing(result: RepairResult) -> bool:
    counts = (result.added, result.removed, result.changed)
    edges = (result.added_relationships, result.removed_relationships)
    return result.buckets == [] and counts == (0, 0, 0) and edges == (0, 0)


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_a_database_that_holds_a_generation_has_its_buckets(
    path: Path, lens: Neo4jLens, tmp_path: Path
) -> None:
    store = Store(tmp_path)
    _load(lens, store, path.stem, ir.parse(path, dataset_id=path.stem))

    found = lens.bucket_hashes(path.stem)

    assert found == store.buckets(path.stem)
    assert merkle.root(found) == store.manifest(path.stem).root
    assert _nothing(lens.repair(store, path.stem))


def _keys(driver: Driver, label: str) -> list[str]:
    query = f"MATCH (n:DDINode:{label})-[:IN_DATASET]->() RETURN n.key AS key ORDER BY key"
    return [record["key"] for record in driver.execute_query(query).records]


def _drift(driver: Driver) -> None:
    """Change the codebook dataset in Neo4j behind the store's back, one way of each kind."""
    first, second, third = _keys(driver, "Variable")
    concepts = _keys(driver, "Concept")
    run = driver.execute_query
    run("MATCH (n:DDINode {key: $key}) DETACH DELETE n", key=first)
    run("MATCH (n:DDINode {key: $key}) SET n.name = 'drifted'", key=second)
    run("MATCH (n:DDINode {key: $key}) REMOVE n:Variable", key=third)
    run(
        "MATCH (a:DDINode {key: $a}), (b:DDINode {key: $b}) CREATE (a)-[:USES_CONCEPT]->(b)",
        a=concepts[0],
        b=concepts[1],
    )
    run("MATCH (:DDINode)-[r:IN_UNIVERSE]->(:DDINode) WITH r LIMIT 1 DELETE r")
    run("MATCH (n:DDINode {key: $key})-[m:IN_DATASET]->() DELETE m", key=concepts[2])
    run("MATCH (n:DDINode:Study) SET n.reviewer_note = 'kept'")


def test_repair_brings_drift_back_to_head_and_keeps_what_a_user_set(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    store = Store(tmp_path)
    _load(lens, store, "codebook", ir.parse(CODEBOOK, dataset_id="codebook"))
    head = canonical(store.read("codebook"))
    _drift(driver)
    drifted = _dump(driver)

    planned = lens.repair(store, "codebook", dry_run=True)

    assert _dump(driver) == drifted
    assert planned.dry_run and planned.generation == 1
    assert (planned.added, planned.changed) == (2, 2)  # deleted, left; renamed, unlabelled
    assert (planned.removed, planned.removed_relationships) == (0, 1)  # the stray edge
    assert planned.added_relationships >= 2  # the deleted one, and the deleted node's
    assert len(planned.buckets) >= 4

    done = lens.repair(store, "codebook")

    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert canonical(lens.read(dataset_id="codebook")) == head
    assert lens.bucket_hashes("codebook") == store.buckets("codebook")
    assert _nothing(lens.repair(store, "codebook"))
    note = "MATCH (n:DDINode:Study) RETURN n.reviewer_note AS note"
    assert [record["note"] for record in driver.execute_query(note).records] == ["kept"]
    generation = store.manifest("codebook")
    assert lens.marker("codebook") == Marker(1, generation.key_scheme, generation.created)


def test_repair_brings_a_database_that_holds_another_generation_to_head(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    store = Store(tmp_path)
    _load(lens, store, "codebook", ir.parse(CODEBOOK, dataset_id="codebook"))
    store.write("codebook", ir.parse(REUSABLE, dataset_id="codebook"), memory_limit=1 << 24)
    delta = store.diff("codebook", 1, 2)

    result = lens.repair(store, "codebook")

    assert (result.generation, result.added, result.removed, result.changed) == (
        2,
        len(delta.added),
        len(delta.removed),
        len(delta.changed),
    )
    assert (result.added_relationships, result.removed_relationships) == (
        len(delta.added_relationships),
        len(delta.removed_relationships),
    )
    assert canonical(lens.read(dataset_id="codebook")) == canonical(store.read("codebook"))
    assert lens.marker("codebook") == Marker(
        2, store.manifest("codebook").key_scheme, store.manifest("codebook").created
    )
    assert _nothing(lens.repair(store, "codebook"))


def test_repair_writes_a_deleted_dataset_node_first(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """Without its Dataset node, a dataset has no members: all of it is written again."""
    store = Store(tmp_path)
    _load(lens, store, "codebook", ir.parse(CODEBOOK, dataset_id="codebook"))
    before = _dump(driver)
    driver.execute_query("MATCH (d:DDINode:Dataset) DETACH DELETE d")

    result = lens.repair(store, "codebook")

    assert result.added == store.manifest("codebook").nodes.rows
    assert _dump(driver) == before
    assert _nothing(lens.repair(store, "codebook"))


def test_repair_finds_nothing_in_what_another_dataset_holds(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """A stub another dataset's node filled, and an edge between two nodes it holds, stay.

    Dataset ``a`` holds Y, a stub of X and a stub of Z; ``b`` holds X, Z and an
    edge X -> Z, which ``a`` reads, since it holds both ends, and lacks.
    """
    store = Store(tmp_path)
    x, z = concept("x", "b"), concept("z", "b")
    a = [*referring(), GraphChunk(nodes=[concept("z", "a", stub=True)])]
    b = [*holding("z"), GraphChunk(relationships=[Relationship("BROADER", x.key, z.key)])]
    _load(lens, store, "a", a)
    _load(lens, store, "b", b)
    graph = _dump(driver)

    assert _nothing(lens.repair(store, "a"))
    assert _nothing(lens.repair(store, "b"))
    assert _dump(driver) == graph
    read = canonical(lens.read(dataset_id="a"))
    assert [(rel.start, rel.end) for rel in read.relationships] == sorted(
        [(concept("y", "a").key, x.key), (x.key, z.key)]
    )


def test_a_stub_counts_as_filled_by_the_generation_the_database_holds(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """Dataset ``b``'s next generation drops X and is written to the store only.

    The database still holds ``b``'s generation 1, which has X real, as its
    marker says: so nothing drifted, and a repair of ``a`` changes nothing.
    """
    store = Store(tmp_path)
    _load(lens, store, "a", referring())
    _load(lens, store, "b", holding("z"))
    graph = _dump(driver)
    store.write("b", [GraphChunk(nodes=[_dataset("b"), concept("z", "b")])], memory_limit=1 << 24)

    assert _nothing(lens.repair(store, "a", dry_run=True))
    assert _nothing(lens.repair(store, "a"))
    assert _dump(driver) == graph


@pytest.mark.parametrize(
    "drift",
    ["SET x:Unresolved", "SET x.label = date()", "SET x.unresolved_reason = 'x'"],
    ids=["a stray :Unresolved", "a date", "a reason"],
)
def test_drift_on_a_filled_stub_is_for_its_holder_to_repair(
    drift: str, driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """Dataset ``a`` holds X as a stub that ``b``'s real X filled: only ``b``'s repair fixes X."""
    store = Store(tmp_path)
    _load(lens, store, "a", referring())
    _load(lens, store, "b", holding())
    before = _dump(driver)
    driver.execute_query(f"MATCH (x:DDINode {{key: $key}}) {drift}", key=concept("x", "b").key)

    assert _nothing(lens.repair(store, "a"))
    assert not _nothing(lens.repair(store, "b"))
    assert _nothing(lens.repair(store, "a"))
    assert _dump(driver) == before


def test_repair_never_deletes_the_dataset_node_of_another_dataset(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """``b``'s Dataset node is given a stray membership in ``a``: a repair of ``a`` takes it out."""
    store = Store(tmp_path)
    _load(lens, store, "a", referring())
    _load(lens, store, "b", holding("z"))
    graph = _dump(driver)
    driver.execute_query(
        "MATCH (b:DDINode {key: $b}), (a:DDINode {key: $a})\n"
        "CREATE (b)-[:IN_DATASET {source: 'x.xml', flavor: 'lifecycle'}]->(a)",
        a=_dataset("a").key,
        b=_dataset("b").key,
    )

    assert lens.repair(store, "a").removed == 1
    assert _dump(driver) == graph
    assert _nothing(lens.repair(store, "a"))
    assert _nothing(lens.repair(store, "b"))


@pytest.mark.parametrize("repaired", ["a", "b"])
def test_repair_removes_the_copy_of_an_edge_another_dataset_holds(
    repaired: str, driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """``b`` holds X -> Z, and ``a`` holds filled stubs of X and Z; X -> Z is copied.

    For ``a``, which lacks the edge, and for ``b``, which holds it, the copy
    goes and the edge stays.
    """
    store = Store(tmp_path)
    x, z = concept("x", "b"), concept("z", "b")
    a = [*referring(), GraphChunk(nodes=[concept("z", "a", stub=True)])]
    b = [*holding("z"), GraphChunk(relationships=[Relationship("BROADER", x.key, z.key)])]
    _load(lens, store, "a", a)
    _load(lens, store, "b", b)
    graph = _dump(driver)
    driver.execute_query(
        "MATCH (x:DDINode {key: $x})-[r:BROADER]->(z:DDINode {key: $z})\n"
        "CREATE (x)-[copy:BROADER]->(z) SET copy = properties(r)",
        x=x.key,
        z=z.key,
    )

    planned = lens.repair(store, repaired, dry_run=True)
    done = lens.repair(store, repaired)

    assert (done.removed_relationships, done.buckets) == (1, [x.key[:3]])
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert _dump(driver) == graph
    assert _nothing(lens.repair(store, "a"))
    assert _nothing(lens.repair(store, "b"))


def test_a_purge_keeps_a_filled_stub_real_and_a_repair_makes_it_a_stub_again(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """As the store page says: the purge keeps the node for ``a``, and changes nothing else."""
    store = Store(tmp_path)
    _load(lens, store, "a", referring())
    alone = _dump(driver)
    _load(lens, store, "b", holding())
    lens.purge("b")
    x = concept("x", "b")
    query = "MATCH (n:DDINode {key: $key}) RETURN n.label AS label, n.unresolved_reason AS reason"
    assert [dict(record) for record in driver.execute_query(query, key=x.key).records] == [
        {"label": "x in b", "reason": None}
    ]

    result = lens.repair(store, "a")

    assert (result.changed, result.buckets) == (1, [x.key[:3]])
    assert _dump(driver) == alone
    assert _nothing(lens.repair(store, "a"))


#: Drift of the codebook dataset that one repair must also bring back, by what it does.
MORE_DRIFT = {
    "an ordered edge loses its ordinal": (
        "MATCH (:DDINode)-[r:USES_CATEGORY]->(:DDINode) WITH r LIMIT 1 REMOVE r.ordinal"
    ),
    "an unordered edge gets an ordinal": (
        "MATCH (:DDINode)-[r:IN_UNIVERSE]->(:DDINode) WITH r LIMIT 1 SET r.ordinal = 5"
    ),
    "an ordered edge with no ordinal beside one with": (
        "MATCH (a:DDINode)-[:USES_CATEGORY]->(b:DDINode) WITH a, b LIMIT 1\n"
        "CREATE (a)-[:USES_CATEGORY]->(b)"
    ),
    "a stray ordered edge with no ordinal": (
        "MATCH (v:DDINode:Variable)-[:IN_DATASET]->(:DDINode) WITH v ORDER BY v.key LIMIT 2\n"
        "WITH collect(v) AS variables\n"
        "WITH variables[0] AS a, variables[1] AS b CREATE (a)-[:HAS_CATEGORY]->(b)"
    ),
    "a copy of an edge": (
        "MATCH (a:DDINode)-[r:IN_UNIVERSE]->(b:DDINode) WITH a, b, r LIMIT 1\n"
        "CREATE (a)-[copy:IN_UNIVERSE]->(b) SET copy = properties(r)"
    ),
    "a second membership": (
        "MATCH (n:DDINode:Variable)-[m:IN_DATASET]->(d:DDINode) WITH n, m, d LIMIT 1\n"
        "CREATE (n)-[copy:IN_DATASET]->(d) SET copy = properties(m)"
    ),
    "a member whose key falls in no bucket": (
        "MATCH (d:DDINode:Dataset)\n"
        "CREATE (:DDINode:Variable {key: 'ZZZ-custom', identity: 'urn:ddi:example.org:z:1'})\n"
        "  -[:IN_DATASET {source: 'z.xml', flavor: 'codebook'}]->(d)"
    ),
    "a lost membership of a node with an edge": (
        "MATCH (n:DDINode:Concept)-[m:IN_DATASET]->() WITH m ORDER BY n.key LIMIT 1 DELETE m"
    ),
    "an ordinal that is no number": (
        "MATCH (:DDINode)-[r:USES_CATEGORY]->(:DDINode) WITH r ORDER BY r.ordinal LIMIT 1\n"
        "SET r.ordinal = toString(r.ordinal)"
    ),
    "an unordered edge with an ordinal that is no number": (
        "MATCH (:DDINode)-[r:IN_UNIVERSE]->(:DDINode) WITH r LIMIT 1 SET r.ordinal = 'first'"
    ),
    "an identity that is no text": (
        "MATCH (n:DDINode:Variable)-[:IN_DATASET]->() WITH n ORDER BY n.key LIMIT 1\n"
        "SET n.identity = 5"
    ),
    "a Dataset node without its source": "MATCH (d:DDINode:Dataset) REMOVE d.source",
    "an ordinal that is NaN": (
        "MATCH (:DDINode)-[r:USES_CATEGORY]->(:DDINode) WITH r ORDER BY r.ordinal LIMIT 1\n"
        "SET r.ordinal = 0.0 / 0.0"
    ),
    "an unordered edge with an ordinal that is NaN": (
        "MATCH (:DDINode)-[r:IN_UNIVERSE]->(:DDINode) WITH r LIMIT 1 SET r.ordinal = 0.0 / 0.0"
    ),
    "a member whose key is no text": (
        "MATCH (n:DDINode:Variable)<-[]-(:DDINode)\n"
        "WITH DISTINCT n ORDER BY n.key LIMIT 1 SET n.key = 12345"
    ),
    "a member with no key": (
        "MATCH (n:DDINode:Variable)-[:IN_DATASET]->() WITH n ORDER BY n.key LIMIT 1\nREMOVE n.key"
    ),
    "a Dataset node in its own dataset": (
        "MATCH (d:DDINode:Dataset)\n"
        "CREATE (d)-[:IN_DATASET {source: 'x.xml', flavor: 'codebook'}]->(d)"
    ),
    "a value that is a date": (
        "MATCH (n:DDINode:Variable)-[:IN_DATASET]->() WITH n ORDER BY n.key LIMIT 1\n"
        "SET n.name = date('2024-01-01')"
    ),
    "a membership line that is a time": (
        "MATCH (n:DDINode:Variable)-[m:IN_DATASET]->() WITH m ORDER BY n.key LIMIT 1\n"
        "SET m.line = localtime('12:00')"
    ),
    "a Dataset source that is a datetime": (
        "MATCH (d:DDINode:Dataset) SET d.source = datetime('2024-01-01T12:00:00Z')"
    ),
    "an edge resolution that is a date": (
        "MATCH (:DDINode)-[r:IN_UNIVERSE]->(:DDINode) WITH r LIMIT 1 SET r.resolution = date()"
    ),
    "a copy of an edge with a date in it": (
        "MATCH (a:DDINode)-[r:IN_UNIVERSE]->(b:DDINode) WITH a, b, r ORDER BY a.key LIMIT 1\n"
        "CREATE (a)-[copy:IN_UNIVERSE]->(b) SET copy = properties(r), copy.resolution = date()"
    ),
}

#: Drift on the stubs of ``ir_cdi_valid.xml``, whose ``:Unresolved`` label goes with its reason.
STUB_DRIFT = {
    "a stub loses :Unresolved": (
        "MATCH (n:DDINode:Unresolved) WITH n ORDER BY n.key LIMIT 1 REMOVE n:Unresolved"
    ),
    "a real node gets :Unresolved": (
        "MATCH (n:DDINode)-[:IN_DATASET]->() WHERE n.unresolved_reason IS NULL\n"
        "WITH n ORDER BY n.key LIMIT 1 SET n:Unresolved"
    ),
}


@pytest.mark.parametrize(
    ("path", "drift"),
    [
        *((CODEBOOK, drift) for drift in MORE_DRIFT.values()),
        *((CDI, drift) for drift in STUB_DRIFT.values()),
    ],
    ids=[*MORE_DRIFT, *STUB_DRIFT],
)
def test_one_repair_brings_each_drift_back_to_head(
    path: Path, drift: str, driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """At one row per transaction, so the dry run would differ if a write came before a read."""
    lens = Neo4jLens(driver, batch_size=1)
    store = Store(tmp_path)
    _load(lens, store, path.stem, ir.parse(path, dataset_id=path.stem))
    head = canonical(store.read(path.stem))
    before = _dump(driver)
    assert driver.execute_query(drift).summary.counters.contains_updates

    planned = lens.repair(store, path.stem, dry_run=True)
    done = lens.repair(store, path.stem)

    assert not _nothing(done)
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert canonical(lens.read(dataset_id=path.stem)) == head
    assert _dump(driver) == before
    assert _nothing(lens.repair(store, path.stem))


def test_repair_makes_a_stub_that_no_dataset_holds_real_a_stub_again(
    driver: Driver, lens: Neo4jLens, tmp_path: Path
) -> None:
    """Datasets ``a`` and ``c`` hold X as a stub, and someone makes X real in Neo4j."""
    store = Store(tmp_path)
    _load(lens, store, "a", referring())
    _load(lens, store, "c", [GraphChunk(nodes=[_dataset("c"), concept("x", "c", stub=True)])])
    graph = _dump(driver)
    x = concept("x", "a")
    driver.execute_query(
        "MATCH (n:DDINode {key: $key})\n"
        "SET n.label = 'bogus' REMOVE n.unresolved_reason, n:Unresolved",
        key=x.key,
    )

    result = lens.repair(store, "a")

    assert (result.changed, result.buckets) == (1, [x.key[:3]])
    assert _dump(driver) == graph
    assert _nothing(lens.repair(store, "a"))
    assert _nothing(lens.repair(store, "c"))
