"""``ddigraph repair`` and ``Neo4jLens.repair``, without a database.

The CLI's options, output and errors; then ``bucket_hashes`` and ``repair``
against a fake database that answers the reads a repair sends, and records
its writes. ``tests/test_repair_live.py`` repairs drift on a live Neo4j 5.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import msgspec
import pytest
from neo4j import Driver
from neo4j.time import Date, DateTime
from test_store_stubs import _dataset, concept, holding, referring

from ddigraph import cli, ir, urn
from ddigraph.conform import canonical
from ddigraph.ir.model import GraphChunk, Node, Relationship
from ddigraph.lens import neo4j as lens_neo4j
from ddigraph.lens.memory import check_node
from ddigraph.lens.neo4j import Marker, Neo4jLens, RepairResult
from ddigraph.store import Store, merkle

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.xml"))
CODEBOOK = Path(__file__).parent / "fixtures" / "codebook_sample.xml"


class _Driver:
    closed = False

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Each repair the CLI asks for, with a fake driver and a repair that finds two buckets."""
    found: list[dict[str, Any]] = []
    driver = _Driver()

    def repair(lens: Neo4jLens, store: Store, dataset_id: str, *, dry_run: bool) -> RepairResult:
        if dataset_id == "absent":
            raise ValueError("The store has no generation HEAD of dataset 'absent'")
        found.append(
            {
                "store": store.root,
                "dataset_id": dataset_id,
                "dry_run": dry_run,
                "batch_size": lens._batch_size,
                "database": lens.database,
                "driver": driver,
                "lens_driver": lens.driver,
            }
        )
        return RepairResult(dataset_id, 3, ["0a1", "f00"], 1, 2, 3, 4, 5, dry_run)

    monkeypatch.setattr(cli, "_create_driver", lambda settings: driver)
    monkeypatch.setattr(Neo4jLens, "repair", repair)
    return found


def _run(capsys: pytest.CaptureFixture[str], *argv: str | Path) -> str:
    capsys.readouterr()
    cli.main([str(arg) for arg in argv])
    return capsys.readouterr().out


def test_repair_prints_what_it_found_and_did(
    calls: list[dict[str, Any]], capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    out = _run(capsys, "repair", "survey", "--store", tmp_path, "--neo4j-database", "graph")

    assert out == (
        "Dataset 'survey' against generation 3: 2 buckets differed; wrote nodes: 1 added, "
        "2 removed, 3 changed; relationships: 4 added, 5 removed\n"
    )
    [call] = calls
    assert call["store"] == tmp_path
    assert (call["dataset_id"], call["dry_run"], call["database"]) == ("survey", False, "graph")
    assert call["lens_driver"] is call["driver"]
    assert call["driver"].closed


def test_repair_dry_run_and_json(
    calls: list[dict[str, Any]], capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    out = _run(capsys, "repair", "survey", "--dry-run", "--store", tmp_path)
    found = json.loads(_run(capsys, "repair", "survey", "--json", "--store", tmp_path))

    assert "would write nodes: 1 added" in out
    assert [call["dry_run"] for call in calls] == [True, False]
    assert found == {
        "dataset_id": "survey",
        "generation": 3,
        "buckets": ["0a1", "f00"],
        "added": 1,
        "removed": 2,
        "changed": 3,
        "added_relationships": 4,
        "removed_relationships": 5,
        "dry_run": False,
    }


def test_repair_takes_the_store_and_chunk_size_settings(
    calls: list[dict[str, Any]],
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DDIGRAPH_STORE_DIR", str(tmp_path / "env"))
    monkeypatch.setenv("DDIGRAPH_CHUNK_SIZE", "7")

    _run(capsys, "repair", "survey")

    assert (calls[0]["store"], calls[0]["batch_size"]) == (tmp_path / "env", 7)


def test_repair_of_a_dataset_the_store_lacks_stops_with_its_message(
    calls: list[dict[str, Any]], capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    with pytest.raises(SystemExit, match="no generation HEAD of dataset 'absent'"):
        _run(capsys, "repair", "absent", "--store", tmp_path)
    assert calls == []


# -- bucket_hashes and repair, against a fake database ------------------------------------------


def _properties(node: Node, dataset_id: str) -> dict[str, Any]:
    """A node's properties as the Neo4j lens stores them: a text ``p`` is ``p`` and ``p_lang``."""
    stored: dict[str, Any] = {"key": node.key, "identity": urn.text(node.identity)}
    stored |= lens_neo4j._columns(node.properties, check_node(node, dataset_id))
    if node.unresolved is not None:
        stored["unresolved_reason"] = node.unresolved
    return stored


class _Database:
    """What a Neo4j database holds of one dataset, answering the reads a repair sends.

    Every node is a member, alone in the dataset unless ``others`` names the
    other datasets that hold it, and a relationship is read when both its
    ends are members, or the Dataset node. ``twice`` names the nodes with a
    second membership, ``strays`` the members whose keys fall in no bucket,
    and ``markers`` the ``:DDILoad`` marker of each dataset that has one. A
    write is only recorded: its function's name, its statement and its last
    argument, the statement's parameters.
    """

    def __init__(self, dataset_id: str, chunks: Iterable[GraphChunk]) -> None:
        self.members: dict[str, dict[str, Any]] = {}
        self.relationships: list[dict[str, Any]] = []
        self.dataset: dict[str, Any] | None = None
        self.twice: set[str] = set()
        self.strays: list[Any] = []
        self.markers: dict[str, Marker] = {}
        self.writes: list[str] = []
        self.statements: list[object] = []
        self.parameters: list[object] = []
        for chunk in chunks:
            for node in chunk.nodes:
                assert node.provenance is not None
                origin = msgspec.structs.asdict(node.provenance)
                if node.label == "Dataset":
                    self.dataset = _properties(node, dataset_id) | origin
                    continue
                self.members[node.key] = {
                    "node": _properties(node, dataset_id),
                    "labels": [
                        "DDINode",
                        node.label,
                        *["Unresolved"] * (node.unresolved is not None),
                    ],
                    "memberships": [origin | {"dataset_id": dataset_id}],
                    "others": [],
                }
            for rel in chunk.relationships:
                properties = {"ordinal": rel.ordinal, "resolution": rel.resolution}
                self.relationships.append(
                    {
                        "start": rel.start,
                        "type": rel.type,
                        "end": rel.end,
                        "properties": {k: v for k, v in properties.items() if v is not None},
                        "shared": False,
                    }
                )

    def session(self, **_options: object) -> _Database:
        return self

    def __enter__(self) -> _Database:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute_read(self, _work: object, query: str, parameters: dict[str, Any]) -> list[Any]:
        if query == lens_neo4j._READ_DATASETS[True]:
            return [] if self.dataset is None else [{"node": self.dataset}]
        if query == lens_neo4j._STRAYS:
            return [{"key": key} for key in self.strays]
        if query == lens_neo4j._MARKER:
            marker = self.markers.get(parameters["dataset_id"])
            if marker is None:
                return []
            return [marker._asdict() | {"updated": DateTime.from_native(marker.updated)}]
        prefixes = tuple(parameters["prefixes"])
        if query == lens_neo4j._BUCKET_MEMBERS:
            keys = [key for key in sorted(self.members) if key.startswith(prefixes)]
            return [self.members[key] for key in keys for _ in range(1 + (key in self.twice))]
        assert query == lens_neo4j._BUCKET_RELATIONSHIPS
        held = set(self.members) | ({self.dataset["key"]} if self.dataset else set())
        return [
            rel
            for rel in self.relationships
            if rel["start"].startswith(prefixes) and {rel["start"], rel["end"]} <= held
        ]

    def execute_write(self, work: Any, *args: object) -> SimpleNamespace:
        self.writes.append(work.__name__)
        self.statements.append(args[0])
        self.parameters.append(args[-1])
        return SimpleNamespace(nodes_deleted=0, relationships_deleted=0)


def _lens(database: _Database) -> Neo4jLens:
    return Neo4jLens(cast(Driver, database))


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_bucket_hashes_hash_what_the_database_holds_as_the_store_hashes_it(
    path: Path, tmp_path: Path
) -> None:
    store = Store(tmp_path)
    store.write(path.stem, ir.parse(path, dataset_id=path.stem), memory_limit=1 << 24)
    database = _Database(path.stem, store.read(path.stem))

    assert _lens(database).bucket_hashes(path.stem) == store.buckets(path.stem)
    if not database.members:
        return  # the Dataset node alone
    database.members[min(database.members)]["labels"] = ["DDINode"]  # its type label lost
    found = _lens(database).bucket_hashes(path.stem)
    assert [at for at, held in enumerate(found) if held != store.buckets(path.stem)[at]] == [
        merkle.bucket(min(database.members))
    ]


class _Applied(list[list[tuple[str, Any]]]):
    """The rows each repair gives ``Neo4jLens.apply``, and in ``demoted`` the stubs it demotes."""

    def __init__(self) -> None:
        super().__init__()
        self.demoted: list[set[str]] = []


@pytest.fixture
def applied(monkeypatch: pytest.MonkeyPatch) -> _Applied:
    """What each repair applies; it removes relationships unchecked, as it read them."""
    found = _Applied()

    def apply(
        lens: Neo4jLens,
        rows: Iterable[tuple[str, Any]],
        dataset_id: str,
        create: bool,
        *,
        check: bool,
        demote: set[str],
    ) -> None:
        assert (create, check) == (False, False)
        found.append(list(rows))
        found.demoted.append(set(demote))

    monkeypatch.setattr(Neo4jLens, "_apply", apply)
    return found


def _drifted(store: Store) -> tuple[_Database, dict[str, Node]]:
    """The codebook dataset as a database holds it after drift, and the nodes it touched."""
    database = _Database("codebook", store.read("codebook"))
    rows = canonical(store.read("codebook"))
    variables = [node for node in rows.nodes if node.label == "Variable"]
    gone, renamed, unlabelled = variables
    del database.members[gone.key]
    database.relationships = [
        rel for rel in database.relationships if gone.key not in (rel["start"], rel["end"])
    ]
    database.members[renamed.key]["node"]["name"] = "drifted"
    database.members[renamed.key]["node"]["reviewer_note"] = "the spec does not own it"
    database.members[unlabelled.key]["labels"] = ["DDINode"]
    stray = {"start": renamed.key, "type": "IN_FILE", "end": unlabelled.key}
    database.relationships.append(stray | {"properties": {}, "shared": False})
    return database, {"gone": gone, "renamed": renamed, "unlabelled": unlabelled}


def test_repair_writes_only_what_differs_then_moves_the_marker(
    tmp_path: Path, applied: _Applied
) -> None:
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database, touched = _drifted(store)
    gone, renamed, unlabelled = touched["gone"], touched["renamed"], touched["unlabelled"]
    edges = [
        rel
        for rel in canonical(store.read("codebook")).relationships
        if gone.key in (rel.start, rel.end)
    ]

    planned = _lens(database).repair(store, "codebook", dry_run=True)
    assert (applied, database.writes) == ([], [])
    done = _lens(database).repair(store, "codebook")

    [rows] = applied
    stray = Relationship("IN_FILE", renamed.key, unlabelled.key)
    changed = sorted([renamed, unlabelled], key=lambda node: node.key)
    nodes = sorted(
        [("added", gone), *(("changed", node) for node in changed)], key=lambda row: row[1].key
    )
    assert rows == [
        ("removed_relationship", stray),
        *nodes,
        *(("added_relationship", rel) for rel in edges),
    ]
    assert database.writes == ["_drop_marker", "_counters"]  # then apply; the marker moves last
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert (done.added, done.changed, done.removed) == (1, 2, 0)
    assert (done.added_relationships, done.removed_relationships) == (len(edges), 1)
    assert done.buckets == sorted(
        {gone.key[:3], renamed.key[:3], unlabelled.key[:3]} | {rel.start[:3] for rel in edges}
    )
    assert done.generation == 1


def test_repair_of_a_database_that_holds_the_generation_writes_only_the_marker(
    tmp_path: Path, applied: _Applied
) -> None:
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database = _Database("codebook", store.read("codebook"))

    result = _lens(database).repair(store, "codebook")

    assert result == RepairResult("codebook", 1)
    assert applied == [[]]
    assert database.writes == ["_counters"]  # the marker


def test_repair_leaves_a_filled_stub_and_an_edge_another_dataset_holds(
    tmp_path: Path, applied: _Applied
) -> None:
    store = Store(tmp_path)
    store.write("a", referring(), memory_limit=1 << 24)
    database = _Database("a", store.read("a"))
    x, y = concept("x", "b"), concept("y", "a")
    filled = database.members[x.key]
    filled["node"], filled["labels"] = _properties(x, "b"), ["DDINode", "Concept"]
    filled["others"] = ["b"]  # a dataset the store does not hold
    edge = {"start": x.key, "type": "BROADER", "end": y.key, "properties": {}}
    database.relationships.append(edge | {"shared": True})

    assert _nothing(_lens(database).repair(store, "a", dry_run=True))
    # Once no other dataset holds them, both are drift.
    filled["others"] = []
    database.relationships[-1]["shared"] = False
    result = _lens(database).repair(store, "a", dry_run=True)
    assert (result.changed, result.removed_relationships) == (1, 1)


def test_repair_writes_the_dataset_node_first_when_it_differs(
    tmp_path: Path, applied: _Applied
) -> None:
    store = Store(tmp_path)
    store.write("a", referring(), memory_limit=1 << 24)
    wanted = next(store.read("a")).nodes[0]
    database = _Database("a", store.read("a"))
    database.dataset = None
    database.members.clear()
    database.relationships.clear()

    added = _lens(database).repair(store, "a")
    database = _Database("a", store.read("a"))
    assert database.dataset is not None
    database.dataset["line"] = 99
    changed = _lens(database).repair(store, "a")

    assert applied[0][0] == ("added", wanted)
    assert [kind for kind, _row in applied[0]] == ["added"] * 3 + ["added_relationship"]
    assert applied[1] == [("changed", wanted)]
    assert (added.added, changed.changed) == (3, 1)


def _nothing(result: RepairResult) -> bool:
    return result == RepairResult(result.dataset_id, result.generation, dry_run=result.dry_run)


def test_repair_writes_once_what_the_database_holds_twice(
    tmp_path: Path, applied: _Applied
) -> None:
    """A second membership, or a copy of an edge: a merge would remove what HEAD holds.

    So the node is read once, as no node of a store, and HEAD's is written,
    then the extra membership goes; the edge goes, copies and all, and
    HEAD's is written again.
    """
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database = _Database("codebook", store.read("codebook"))
    rows = canonical(store.read("codebook"))
    node = next(node for node in rows.nodes if node.label == "Variable")
    rel = rows.relationships[0]
    database.twice.add(node.key)
    database.relationships.insert(0, dict(database.relationships[0]))

    planned = _lens(database).repair(store, "codebook", dry_run=True)
    assert (applied, database.writes) == ([], [])
    done = _lens(database).repair(store, "codebook")

    assert applied == [
        [("removed_relationship", rel), ("changed", node), ("added_relationship", rel)]
    ]
    assert database.writes == ["_drop_marker", "_counters", "_counters"]
    assert database.statements[1] == lens_neo4j._ONE_MEMBERSHIP
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert done.buckets == sorted({node.key[:3], rel.start[:3]})


def test_repair_deletes_the_copy_of_an_edge_another_dataset_holds(
    tmp_path: Path, applied: _Applied
) -> None:
    """The unlink keeps an edge whose two ends another dataset holds, copies and all.

    So the copies past the first go by a statement of their own, before
    HEAD's edge is merged on the one left.
    """
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database = _Database("codebook", store.read("codebook"))
    rel = canonical(store.read("codebook")).relationships[0]
    database.relationships[0]["shared"] = True
    database.relationships.insert(0, dict(database.relationships[0]))

    planned = _lens(database).repair(store, "codebook", dry_run=True)
    done = _lens(database).repair(store, "codebook")

    assert applied == [[("added_relationship", rel)]]
    copies = {"start": rel.start, "type": rel.type, "end": rel.end, "ordinal": rel.ordinal}
    assert database.writes == ["_drop_marker", "_counters", "_counters"]
    assert database.statements[1] == lens_neo4j._DROP_COPIES
    assert database.parameters[1] == {"rows": [copies | {"keep": 1}]}
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert (done.added_relationships, done.removed_relationships) == (1, 1)
    assert done.buckets == [rel.start[:3]]


def test_repair_writes_over_values_of_a_type_the_lens_never_writes(
    tmp_path: Path, applied: _Applied
) -> None:
    """Values a tool other than ddigraph wrote are drift, not an error.

    An identity that is no text, and a Dataset node without its source, are
    written as HEAD holds them. An edge whose ordinal is no number sorts
    with no other edge: it is deleted, and HEAD's edge is written.
    """
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database = _Database("codebook", store.read("codebook"))
    rows = canonical(store.read("codebook"))
    variable = next(node for node in rows.nodes if node.label == "Variable")
    database.members[variable.key]["node"]["identity"] = 5
    assert database.dataset is not None
    del database.dataset["source"]
    edge = next(rel for rel in rows.relationships if rel.ordinal is not None)
    ordered = next(rel for rel in database.relationships if rel["start"] == edge.start)
    assert (ordered["end"], ordered["properties"]["ordinal"]) == (edge.end, edge.ordinal)
    ordered["properties"]["ordinal"] = str(edge.ordinal)
    wanted = next(store.read("codebook")).nodes[0]

    planned = _lens(database).repair(store, "codebook", dry_run=True)
    done = _lens(database).repair(store, "codebook")

    assert applied == [[("changed", wanted), ("changed", variable), ("added_relationship", edge)]]
    odd = {"start": edge.start, "type": edge.type, "end": edge.end, "ordinal": str(edge.ordinal)}
    assert (database.statements[1], database.parameters[1]) == (
        lens_neo4j._DROP_COPIES,
        {"rows": [odd | {"keep": 0}]},
    )
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert (done.changed, done.added_relationships, done.removed_relationships) == (2, 1, 1)
    assert done.buckets == sorted({wanted.key[:3], variable.key[:3], edge.start[:3]})


def test_repair_writes_over_dates_in_a_member_a_membership_the_dataset_node_and_an_edge(
    tmp_path: Path, applied: _Applied
) -> None:
    """A date is of no IR type, so it is drift that a repair writes over, as other odd values."""
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database = _Database("codebook", store.read("codebook"))
    rows = canonical(store.read("codebook"))
    variables = sorted(
        (node for node in rows.nodes if node.label == "Variable"), key=lambda node: node.key
    )[:2]
    database.members[variables[0].key]["node"]["name"] = Date(2024, 1, 1)
    database.members[variables[1].key]["memberships"][0]["line"] = Date(2024, 1, 1)
    assert database.dataset is not None
    database.dataset["source"] = DateTime(2024, 1, 1, 12, 0, 0)
    edge = next(rel for rel in rows.relationships if rel.ordinal is None)
    held = next(rel for rel in database.relationships if rel["start"] == edge.start)
    assert (held["type"], held["end"]) == (edge.type, edge.end)
    held["properties"]["resolution"] = Date(2024, 1, 1)
    wanted = next(store.read("codebook")).nodes[0]

    found = _lens(database).bucket_hashes("codebook")
    planned = _lens(database).repair(store, "codebook", dry_run=True)
    done = _lens(database).repair(store, "codebook")

    buckets = sorted({wanted.key[:3], edge.start[:3], *(node.key[:3] for node in variables)})
    differ = [
        prefix
        for prefix, at, head in zip(merkle.PREFIXES, found, store.buckets("codebook"), strict=True)
        if at != head
    ]
    assert differ == buckets
    changed = [("changed", node) for node in variables]
    assert applied == [[("changed", wanted), *changed, ("added_relationship", edge)]]
    odd = {"start": edge.start, "type": edge.type, "end": edge.end, "ordinal": None}
    assert (database.statements[1], database.parameters[1]) == (
        lens_neo4j._DROP_COPIES,
        {"rows": [odd | {"keep": 0}]},
    )
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert (done.changed, done.added_relationships, done.removed_relationships) == (3, 1, 1)
    assert done.buckets == buckets


def test_repair_writes_over_an_unresolved_label_that_disagrees_with_the_reason(
    tmp_path: Path, applied: _Applied
) -> None:
    """A stub that lost ``:Unresolved``, and a real node that got it, are drift."""
    store = Store(tmp_path)
    store.write("a", referring(), memory_limit=1 << 24)
    database = _Database("a", store.read("a"))
    concepts = [node for node in canonical(store.read("a")).nodes if node.label == "Concept"]
    assert _lens(database).bucket_hashes("a") == store.buckets("a")
    for node in concepts:
        labels = database.members[node.key]["labels"]
        if node.unresolved is None:
            labels.append("Unresolved")
        else:
            labels.remove("Unresolved")

    found = _lens(database).bucket_hashes("a")
    result = _lens(database).repair(store, "a")

    assert [at for at, held in enumerate(found) if held != store.buckets("a")[at]] == sorted(
        merkle.bucket(node.key) for node in concepts
    )
    assert applied == [[("changed", node) for node in concepts]]
    assert (result.changed, result.buckets) == (2, sorted(node.key[:3] for node in concepts))


def test_repair_takes_the_dataset_node_out_of_its_own_dataset(
    tmp_path: Path, applied: _Applied
) -> None:
    """A Dataset node that is a member of its dataset is written, and loses that membership."""
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database = _Database("codebook", store.read("codebook"))
    assert database.dataset is not None
    key = database.dataset["key"]
    membership = {"source": "x.xml", "flavor": "codebook", "dataset_id": "codebook"}
    database.members[key] = {
        "node": database.dataset,
        "labels": ["DDINode", "Dataset"],
        "memberships": [membership],
        "others": [],
    }
    wanted = next(store.read("codebook")).nodes[0]

    planned = _lens(database).repair(store, "codebook", dry_run=True)
    done = _lens(database).repair(store, "codebook")

    assert applied == [[("changed", wanted)]]
    assert (database.statements[1], database.parameters[1]) == (
        lens_neo4j._ONE_MEMBERSHIP,
        {"keys": [key], "dataset": key},
    )
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert (done.changed, done.buckets) == (1, [key[:3]])


def test_a_repair_reads_what_differs_before_it_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Concept left the dataset: its node, then its edge, are written back.

    The merge reads the database again for each of its passes. Were the
    node written as soon as it is found, the last pass would find its edge,
    and leave it out.
    """
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database = _Database("codebook", store.read("codebook"))
    rows = canonical(store.read("codebook"))
    lost = next(node for node in rows.nodes if node.label == "Concept")
    [edge] = [rel for rel in rows.relationships if lost.key in (rel.start, rel.end)]
    member = database.members.pop(lost.key)
    written: list[tuple[str, Any]] = []

    def apply(
        lens: Neo4jLens, changes: Iterable[tuple[str, Any]], *args: object, **options: object
    ) -> None:
        for kind, row in changes:  # one row per transaction, as at a batch size of 1
            if kind == "added":
                database.members[row.key] = member
            written.append((kind, row))

    monkeypatch.setattr(Neo4jLens, "_apply", apply)
    planned = _lens(database).repair(store, "codebook", dry_run=True)
    done = _lens(database).repair(store, "codebook")

    assert written == [("added", lost), ("added_relationship", edge)]
    assert done == msgspec.structs.replace(planned, dry_run=False)
    assert done.buckets == sorted({lost.key[:3], edge.start[:3]})


def test_members_whose_keys_fall_in_no_bucket_are_refused_and_repaired(
    tmp_path: Path, applied: _Applied
) -> None:
    """``read`` gives them, so ``bucket_hashes`` cannot leave them out: no store holds them."""
    store = Store(tmp_path)
    store.write("a", referring(), memory_limit=1 << 24)
    database = _Database("a", store.read("a"))
    database.strays = ["ZZZ-custom", "ZZZ-other", 12345, None]  # one per node, as the read is

    with pytest.raises(ValueError, match=r"fall in no bucket, such as 'ZZZ-custom' \(4 in all\)"):
        _lens(database).bucket_hashes("a")
    result = _lens(database).repair(store, "a")

    assert applied[0] == []
    assert result == RepairResult("a", 1, removed=4)
    assert database.writes == ["_drop_marker", "_counters", "_counters"]
    assert database.statements[1] == lens_neo4j._LEAVE_STRAYS  # by what they are, not by key
    assert database.parameters[1] == {"dataset": _dataset("a").key}


def _marker(store: Store, dataset_id: str, generation: int) -> Marker:
    """The marker of a database that holds a generation of the store."""
    found = store.manifest(dataset_id, generation)
    return Marker(generation, found.key_scheme, found.created)


def test_a_stub_no_holder_holds_real_is_written_as_a_stub_again(
    tmp_path: Path, applied: _Applied
) -> None:
    """Datasets ``a`` and ``c`` hold X as a stub, and the database holds X real.

    The database holds the generation of ``c`` its marker names, which has X
    as a stub: no dataset that holds X filled it, so a repair of ``a``
    writes it as a stub. ``b`` filled it if the generation its marker names
    holds X real, even when its HEAD no longer does. A dataset the store
    does not hold, or that has no marker that names a generation of the
    store, may have filled it. In these cases X is left as it is.
    """
    store = Store(tmp_path)
    store.write("a", referring(), memory_limit=1 << 24)
    store.write("b", holding(), memory_limit=1 << 24)
    store.write("b", [GraphChunk(nodes=[_dataset("b")])], memory_limit=1 << 24)  # not loaded
    stubs = [GraphChunk(nodes=[_dataset("c"), concept("x", "c", stub=True)])]
    store.write("c", stubs, memory_limit=1 << 24)
    database = _Database("a", store.read("a"))
    database.markers = {"b": _marker(store, "b", 1), "c": _marker(store, "c", 1)}
    x = concept("x", "b")
    filled = database.members[x.key]
    filled["node"], filled["labels"] = _properties(x, "b"), ["DDINode", "Concept"]
    stub = next(node for node in canonical(store.read("a")).nodes if node.key == x.key)

    for others in (["c", "b"], ["c", "elsewhere"]):
        filled["others"] = others
        assert _nothing(_lens(database).repair(store, "a"))
    filled["others"] = ["c"]
    del database.markers["c"]
    assert _nothing(_lens(database).repair(store, "a"))
    database.markers["c"] = _marker(store, "c", 1)._replace(generation=2)  # not in the store
    assert _nothing(_lens(database).repair(store, "a"))
    # Generation 1 of another store: the same number, written at another time.
    database.markers["c"] = _marker(store, "c", 1)._replace(
        updated=datetime(2000, 1, 1, tzinfo=UTC)
    )
    assert _nothing(_lens(database).repair(store, "a"))
    database.markers["c"] = _marker(store, "c", 1)._replace(key_scheme="another")
    assert _nothing(_lens(database).repair(store, "a"))
    database.markers["c"] = _marker(store, "c", 1)
    result = _lens(database).repair(store, "a")

    assert applied[-1] == [("changed", stub)]
    assert applied.demoted == [set()] * 6 + [{x.key}]
    assert (result.changed, result.buckets) == (1, [x.key[:3]])


def test_repair_checks_the_buckets_it_reads_and_writes_nothing_if_one_is_damaged(
    tmp_path: Path, applied: _Applied
) -> None:
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database, touched = _drifted(store)
    row = b"\xa3key\xd9 " + touched["renamed"].key.encode()  # its key, as msgspec writes it
    nodes = tmp_path / "codebook" / "000001" / "nodes.seg"
    data = nodes.read_bytes()
    assert data.count(row) == 1
    nodes.write_bytes(data.replace(row, row[:-1] + (b"1" if row.endswith(b"0") else b"0")))

    for dry_run in (True, False):
        with pytest.raises(
            ValueError, match=r"Bucket .* does not match its manifest: the store is damaged"
        ):
            _lens(database).repair(store, "codebook", dry_run=dry_run)
    assert (applied, database.writes) == ([], [])


def test_repair_writes_only_while_it_holds_the_datasets_lock(
    tmp_path: Path, applied: _Applied
) -> None:
    store = Store(tmp_path)
    store.write("codebook", ir.parse(CODEBOOK, dataset_id="codebook"), memory_limit=1 << 24)
    database, _touched = _drifted(store)

    with Store(tmp_path).lock("codebook"):  # as another process holds it
        planned = _lens(database).repair(store, "codebook", dry_run=True)
        with pytest.raises(ValueError, match="Another process is writing dataset 'codebook'"):
            _lens(database).repair(store, "codebook")
    assert (applied, database.writes) == ([], [])
    assert planned.changed == 2
    assert _lens(database).repair(store, "codebook") == msgspec.structs.replace(
        planned, dry_run=False
    )


def test_a_repair_removes_a_relationship_as_the_database_holds_it() -> None:
    """Even one whose ordinal does not fit its type; and only the edge of that ordinal."""
    loose = Relationship("USES_CATEGORY", "a", "b")  # an ordered type, with no ordinal
    numbered = Relationship("IN_UNIVERSE", "a", "b", ordinal=5)  # an unordered one, with one

    with pytest.raises(ValueError, match="an edge of this type needs an ordinal"):
        lens_neo4j._unlinks([loose], check=True)
    statements = lens_neo4j._unlinks([loose, numbered], check=False)

    assert [(statement.splitlines()[2], rows) for statement, rows in statements.items()] == [
        ("WHERE r.ordinal IS NULL", [{"start": "a", "end": "b", "ordinal": None}]),
        ("WHERE r.ordinal = row.ordinal", [{"start": "a", "end": "b", "ordinal": 5}]),
    ]


class _Transaction:
    """A transaction that answers which nodes of a chunk are stored, and records its writes."""

    def __init__(self, stored: list[dict[str, Any]]) -> None:
        self.stored = stored
        self.runs: list[tuple[str, dict[str, Any]]] = []

    def run(self, query: str, **parameters: Any) -> Any:
        self.runs.append((query, parameters))
        if query == lens_neo4j._STORED_NODES:
            return self.stored
        return SimpleNamespace(consume=lambda: None)


def test_a_demoted_stub_loses_what_its_real_form_set_and_keeps_the_other_flavors_labels() -> None:
    """X is real in the database, with a lifecycle label; a CDI dataset holds it as a stub too."""
    stub = concept("x", "a", stub=True)
    batch = lens_neo4j._batch(GraphChunk(nodes=[stub]), "a", None, False)
    labels = ["DDINode", "Concept", "CDIConcept"]
    record = {"key": stub.key, "labels": labels, "flavors": ["cdi"], "alone": False}
    dataset = lens_neo4j._dataset_key("a")

    kept = _Transaction([record])
    lens_neo4j._write(cast(Any, kept), batch, dataset)
    demoted = _Transaction([record])
    lens_neo4j._write(cast(Any, demoted), batch, dataset, {stub.key})

    reset = lens_neo4j._RESET_STUB.format(label="Concept")
    assert reset not in [query for query, _ in kept.runs]
    [rows] = [parameters["rows"] for query, parameters in demoted.runs if query == reset]
    assert [row["key"] for row in rows] == [stub.key]
    assert {"label", "label_lang", "name", "description"} <= set(rows[0]["cleared"])
    assert not [query for query, _ in demoted.runs if "REMOVE n:" in query]
