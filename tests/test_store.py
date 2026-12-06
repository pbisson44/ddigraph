"""Tests for :mod:`ddigraph.store`: each dataset's graph as numbered generations on disk.

``tests/test_store_crash.py`` kills a writing process to check that a write
is atomic, and ``tests/test_store_cli.py`` checks ``ddigraph store``.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import msgspec
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from ir_checks import assert_conforms
from lens_laws import assert_get_put, assert_put_get

from ddigraph import ir, testing, urn
from ddigraph.conform import Canonical, canonical, diff
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.schema._generated.model import MODEL_HASH
from ddigraph.store import (
    BLOCK_ROWS,
    MANIFEST,
    NAME_LIMIT,
    NODES,
    RELATIONSHIPS,
    Delta,
    Generation,
    Store,
    _folder_name,
)

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.xml"))
CODEBOOK = Path(__file__).parent / "fixtures" / "codebook_sample.xml"

#: Hypothesis's ci profile, unless HYPOTHESIS_PROFILE names another.
PROFILE = settings(
    settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci")),
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)

#: Enough for any test stream: nothing spills.
PLENTY = 1 << 26

#: Document strategies, by flavor.
STRATEGIES = {
    "codebook": testing.codebooks,
    "lifecycle": testing.fragment_instances,
    "cdi": testing.cdi_wrappers,
}


def _parse(path: Path, dataset_id: str | None = None, chunk_size: int = 200) -> list[GraphChunk]:
    return list(ir.parse(path, dataset_id=dataset_id or path.stem, chunk_size=chunk_size))


def _same(expected: Canonical, actual: Iterable[GraphChunk]) -> None:
    differences = diff(expected, canonical(actual))
    assert not differences, differences[:10]


def _segments(store: Store, dataset_id: str, number: int) -> tuple[bytes, bytes]:
    folder = store.root / _folder_name(dataset_id) / f"{number:06d}"
    return (folder / NODES).read_bytes(), (folder / RELATIONSHIPS).read_bytes()


def _generation(store: Store, dataset_id: str, number: int) -> Generation:
    [found] = [g for g in store.generations(dataset_id) if g.number == number]
    return found


def _flavor(path: Path) -> str:
    provenance = next(iter(ir.parse(path, dataset_id=path.stem))).nodes[0].provenance
    assert provenance is not None
    return provenance.flavor


# -- round trip ------------------------------------------------------------------------------


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_each_fixture_reads_back_as_written_in_ir_order(path: Path, tmp_path: Path) -> None:
    stream = _parse(path, chunk_size=3)
    store = Store(tmp_path)

    number = store.write(path.stem, stream, memory_limit=PLENTY)

    assert number == 1
    chunks = list(store.read(path.stem))
    _same(canonical(stream), chunks)
    assert chunks[0].nodes[0].label == "Dataset"
    assert_conforms(chunks, _flavor(path))
    assert all(len(chunk.nodes) + len(chunk.relationships) <= BLOCK_ROWS for chunk in chunks)


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_the_lens_laws_hold_for_what_a_fixture_reads_back_as(path: Path, tmp_path: Path) -> None:
    store = Store(tmp_path)
    store.write(path.stem, _parse(path), memory_limit=PLENTY)

    lens = MemoryLens()
    assert_put_get(lens, store.read(path.stem), path.stem)
    assert_get_put(lens, path.stem)


@pytest.mark.parametrize("flavor", STRATEGIES)
def test_generated_documents_read_back_as_written(flavor: str) -> None:
    @PROFILE
    @given(STRATEGIES[flavor]())
    def check(document: str) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"{flavor}.xml"
            path.write_text(document, encoding="utf-8")
            stream = _parse(path, chunk_size=3)
            store = Store(Path(folder) / "store")
            store.write(path.stem, stream, memory_limit=PLENTY)
            chunks = list(store.read(path.stem))
        _same(canonical(stream), chunks)
        assert_conforms(chunks, flavor)

    check()


def test_a_stream_of_many_blocks_reads_back_and_finds_its_dataset_node(tmp_path: Path) -> None:
    stream = _large_stream(3 * BLOCK_ROWS + 7)
    store = Store(tmp_path)

    store.write("large", stream, memory_limit=PLENTY)

    generation = _generation(store, "large", 1)
    assert [len(generation.nodes.blocks), len(generation.relationships.blocks)] == [4, 4]
    firsts = [str(block.first) for block in generation.nodes.blocks]
    assert firsts == sorted(firsts)
    # The Dataset node is not in the first block, so the read seeks to its block.
    assert generation.dataset_key > firsts[1]
    # A manifest read back cannot be changed in place.
    with pytest.raises(AttributeError):
        generation.nodes.blocks[0].first = ""  # type: ignore[misc]
    chunks = list(store.read("large"))
    assert chunks[0].nodes[0].key == generation.dataset_key
    assert max(len(chunk.nodes) + len(chunk.relationships) for chunk in chunks) == BLOCK_ROWS
    _same(canonical(stream), chunks)


def _large_stream(size: int, dataset_id: str = "large") -> list[GraphChunk]:
    """A synthetic stream: the Dataset node, ``size`` concepts and ``size`` edges between them."""
    provenance = Provenance(source="large.xml", flavor="lifecycle")
    dataset = urn.Scoped(dataset_id, DATASET_LOCAL_ID)
    nodes = [
        Node(
            key=urn.key(dataset),
            label="Dataset",
            identity=dataset,
            properties={"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME},
            provenance=provenance,
        )
    ]
    for at in range(size):
        identity = urn.Urn("example.org", f"concept-{at}", "1")
        label = Text(f"Concept {at}", "en")
        nodes.append(
            Node(urn.key(identity), "Concept", identity, {"label": label}, provenance=provenance)
        )
    edges = [Relationship("BROADER", nodes[at].key, nodes[at + 1].key) for at in range(1, size)] + [
        Relationship("BROADER", nodes[size].key, nodes[1].key)
    ]
    return [GraphChunk(nodes=nodes[:1]), GraphChunk(nodes=nodes[1:], relationships=edges)]


# -- determinism and spilling ----------------------------------------------------------------


def test_one_stream_written_twice_gives_byte_equal_segments_and_an_empty_diff(
    tmp_path: Path,
) -> None:
    store = Store(tmp_path)

    first = store.write("codebook", _parse(CODEBOOK, "codebook", 200), memory_limit=PLENTY)
    second = store.write("codebook", _parse(CODEBOOK, "codebook", 1), memory_limit=PLENTY)

    assert (first, second) == (1, 2)
    assert _segments(store, "codebook", 1) == _segments(store, "codebook", 2)
    assert store.diff("codebook", 1, 2) == Delta()
    one, two = _generation(store, "codebook", 1), _generation(store, "codebook", 2)
    assert (one.nodes, one.relationships) == (two.nodes, two.relationships)


def _reversed[T: (Node, Relationship)](row: T) -> T:
    """Return a node or relationship with its properties in reverse order."""
    return msgspec.structs.replace(row, properties=dict(reversed(row.properties.items())))


def test_the_order_of_a_stream_and_of_its_properties_does_not_change_the_bytes(
    tmp_path: Path,
) -> None:
    parsed = _parse(CODEBOOK, "codebook")
    nodes = [node for chunk in parsed for node in chunk.nodes]
    edges = [rel for chunk in parsed for rel in chunk.relationships]
    edges[0] = msgspec.structs.replace(edges[0], properties={"rank": 1, "role": "main"})
    stream = [GraphChunk(nodes=nodes, relationships=edges)]
    shuffled = [
        GraphChunk(nodes=[_reversed(nodes[0])]),
        GraphChunk(
            nodes=[_reversed(node) for node in nodes[:0:-1]],
            relationships=[_reversed(rel) for rel in edges[::-1]],
        ),
    ]
    store = Store(tmp_path)

    store.write("codebook", stream, memory_limit=PLENTY)
    store.write("codebook", shuffled, memory_limit=PLENTY)

    assert _segments(store, "codebook", 1) == _segments(store, "codebook", 2)
    assert store.diff("codebook", 1, 2) == Delta()


def test_a_tiny_memory_limit_spills_into_the_generation_and_gives_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spills: list[str | None] = []
    real = tempfile.mkdtemp

    def mkdtemp(prefix: str | None = None, dir: Path | None = None) -> str:
        spills.append(None if dir is None else Path(dir).name)
        return real(prefix=prefix, dir=dir)

    monkeypatch.setattr(tempfile, "mkdtemp", mkdtemp)  # where the sort makes its run folder
    stream = _large_stream(BLOCK_ROWS + 5)
    store = Store(tmp_path)

    store.write("large", stream, memory_limit=PLENTY)
    assert spills == []
    store.write("large", stream, memory_limit=4096)

    assert spills == ["000002", "000002"]  # the nodes' sort, then the relationships'
    assert _segments(store, "large", 1) == _segments(store, "large", 2)
    assert sorted(path.name for path in (tmp_path / "large" / "000002").iterdir()) == [
        MANIFEST,
        NODES,
        RELATIONSHIPS,
    ]
    _same(canonical(stream), store.read("large"))


# -- diff ------------------------------------------------------------------------------------


def _write_canonical(store: Store, dataset_id: str, graph: Canonical) -> int:
    return store.write(
        dataset_id,
        [GraphChunk(nodes=list(graph.nodes), relationships=list(graph.relationships))],
        memory_limit=PLENTY,
    )


def _apply(graph: Canonical, delta: Delta) -> Canonical:
    """Apply a delta as the delta writes do: removals, then additions and changes."""
    nodes = {node.key: node for node in graph.nodes}
    for node in delta.removed:
        del nodes[node.key]
    for node in [*delta.added, *delta.changed]:
        nodes[node.key] = node
    edges = {_edge(rel): rel for rel in graph.relationships}
    for rel in delta.removed_relationships:
        del edges[_edge(rel)]
    for rel in delta.added_relationships:
        edges[_edge(rel)] = rel
    return canonical([GraphChunk(nodes=list(nodes.values()), relationships=list(edges.values()))])


def _edge(rel: Relationship) -> tuple[str, str, str, int | None]:
    return (rel.start, rel.type, rel.end, rel.ordinal)


def test_diff_lists_added_removed_and_changed_nodes_and_edges(tmp_path: Path) -> None:
    base = canonical(_parse(CODEBOOK, "codebook"))
    dataset, (first, *middle, last) = _dataset_and_others(base)
    edge, *edges = base.relationships
    gone = next(
        node
        for node in middle
        if node.key not in (edge.start, edge.end)
        and any(node.key in (rel.start, rel.end) for rel in edges)
    )
    changed = msgspec.structs.replace(last, unresolved="not_in_file")
    kept = [node for node in middle if node is not gone]
    assert kept[0].provenance is not None
    moved = msgspec.structs.replace(  # the element moved down a line in the file
        kept[0], provenance=msgspec.structs.replace(kept[0].provenance, line=10_000)
    )
    relabelled = msgspec.structs.replace(kept[1], label="Concept")
    added = Node(
        key=urn.key(urn.Scoped("codebook", "new")),
        label="Variable",
        identity=urn.Scoped("codebook", "new"),
        properties={"name": "new"},
        provenance=Provenance("codebook_sample.xml", "codebook", 9),
    )
    rebound = msgspec.structs.replace(edge, resolution="latest-declared")
    linked = Relationship("IN_FILE", added.key, first.key)
    dropped = [rel for rel in edges if gone.key in (rel.start, rel.end)]
    newer = canonical(
        [
            GraphChunk(
                nodes=[dataset, first, added, changed, moved, relabelled, *kept[2:]],
                relationships=[rebound, linked, *[rel for rel in edges if rel not in dropped]],
            )
        ]
    )
    store = Store(tmp_path)
    _write_canonical(store, "codebook", base)
    _write_canonical(store, "codebook", newer)

    delta = store.diff("codebook", 1, 2)

    assert dropped, "the node removed has edges"
    assert delta.added == [added]
    assert delta.removed == [gone]
    assert delta.changed == sorted([changed, moved, relabelled], key=lambda node: node.key)
    assert delta.removed_relationships == _by_identity([edge, *dropped])
    assert delta.added_relationships == _by_identity([rebound, linked])
    _same(newer, _chunks(_apply(base, delta)))
    _same(base, _chunks(_apply(newer, store.diff("codebook", 2, 1))))


def test_diff_rows_stream_the_delta_in_the_order_a_database_applies_it(tmp_path: Path) -> None:
    """Removed relationships, removed nodes, added and changed nodes, then added relationships."""
    base = canonical(_parse(CODEBOOK, "codebook"))
    dataset, others = _dataset_and_others(base)
    gone, *kept = others[::2]
    added = Node(
        key=urn.key(urn.Scoped("codebook", "new")),
        label="Variable",
        identity=urn.Scoped("codebook", "new"),
        properties={"name": "new"},
        provenance=Provenance("codebook_sample.xml", "codebook", 9),
    )
    changed = [msgspec.structs.replace(node, unresolved="drawn") for node in kept[:3]]
    keys = {node.key for node in [dataset, added, *kept]}
    edges = [rel for rel in base.relationships if rel.start in keys and rel.end in keys]
    linked = Relationship("IN_FILE", added.key, dataset.key)
    newer = canonical(
        [GraphChunk(nodes=[dataset, added, *changed, *kept[3:]], relationships=[*edges, linked])]
    )
    store = Store(tmp_path)
    _write_canonical(store, "codebook", base)
    _write_canonical(store, "codebook", newer)

    rows = list(store.diff_rows("codebook", 1, 2))

    delta = store.diff("codebook", 1, 2)
    nodes = [*(("added", node) for node in delta.added), *(("changed", n) for n in delta.changed)]
    assert rows == [
        *(("removed_relationship", rel) for rel in delta.removed_relationships),
        *(("removed", node) for node in delta.removed),
        *sorted(nodes, key=lambda row: row[1].key),
        *(("added_relationship", rel) for rel in delta.added_relationships),
    ]
    assert {kind for kind, _row in rows} == {
        "removed_relationship",
        "removed",
        "added",
        "changed",
        "added_relationship",
    }
    assert delta.added == [added] and gone in delta.removed
    assert delta.changed == sorted(changed, key=lambda node: node.key)
    _same(newer, _chunks(_apply(base, delta)))


def _moved(stream: list[GraphChunk]) -> list[GraphChunk]:
    """The stream as if a line were added at the top of its file: every node changes."""
    return [
        GraphChunk(
            nodes=[
                msgspec.structs.replace(node, provenance=Provenance("large.xml", "lifecycle", 7))
                for node in chunk.nodes
            ],
            relationships=chunk.relationships,
        )
        for chunk in stream
    ]


def _peak_of_diff_rows(tmp_path: Path, size: int) -> int:
    """Return the peak memory of streaming a delta that changes every one of ``size`` nodes."""
    store = Store(tmp_path / str(size))
    store.write("large", _large_stream(size), memory_limit=PLENTY)
    store.write("large", _moved(_large_stream(size)), memory_limit=PLENTY)
    tracemalloc.start()
    try:
        changed = sum(kind == "changed" for kind, _row in store.diff_rows("large", 1, 2))
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert changed == size + 1
    return peak


def test_diff_rows_hold_a_few_blocks_however_large_the_delta(tmp_path: Path) -> None:
    """A delta that changes every node is streamed in the memory of a few segment blocks."""
    small = _peak_of_diff_rows(tmp_path, 2 * BLOCK_ROWS)
    large = _peak_of_diff_rows(tmp_path, 8 * BLOCK_ROWS)

    assert large < 1.25 * small, (small, large)


def test_a_diff_tells_ordered_edges_between_the_same_ends_apart(tmp_path: Path) -> None:
    """An ordinal is part of an edge's identity, beside the unordered edge of the same ends."""
    [dataset], nodes = (chunk.nodes for chunk in _large_stream(2, "ordered"))
    start, end = nodes[0].key, nodes[1].key

    def has(*ordinals: int | None) -> list[Relationship]:
        return [Relationship("HAS", start, end, ordinal=ordinal) for ordinal in ordinals]

    store = Store(tmp_path)
    for edges in (has(None, 1), has(None, 0, 1), has(0)):
        store.write("ordered", [GraphChunk([dataset, *nodes], edges)], memory_limit=PLENTY)

    assert store.diff("ordered", 1, 2) == Delta(added_relationships=has(0))
    assert store.diff("ordered", 2, 1) == Delta(removed_relationships=has(0))
    assert store.diff("ordered", 2, 3) == Delta(removed_relationships=has(None, 1))
    assert store.diff("ordered", 1, 3) == Delta(
        added_relationships=has(0), removed_relationships=has(None, 1)
    )
    assert [chunk.relationships for chunk in store.read("ordered", 2)][-1] == has(None, 0, 1)


def _dataset_and_others(graph: Canonical) -> tuple[Node, list[Node]]:
    """Split a graph's nodes into its Dataset node and the others, by key."""
    [dataset] = [node for node in graph.nodes if node.label == "Dataset"]
    return dataset, [node for node in graph.nodes if node is not dataset]


def _by_identity(relationships: list[Relationship]) -> list[Relationship]:
    return sorted(relationships, key=lambda rel: _order(_edge(rel)))


def _order(edge: tuple[str, str, str, int | None]) -> tuple[str, str, str, bool, int]:
    start, type_, end, ordinal = edge
    return (start, type_, end, ordinal is not None, ordinal or 0)


def _chunks(graph: Canonical) -> list[GraphChunk]:
    return [GraphChunk(nodes=list(graph.nodes), relationships=list(graph.relationships))]


def test_a_change_of_value_type_is_a_change(tmp_path: Path) -> None:
    """``1``, ``1.0`` and ``True`` are equal in Python, but not in the store."""
    base = canonical(_parse(CODEBOOK, "codebook"))
    node = base.nodes[-1]
    graphs = [
        msgspec.structs.replace(node, properties={**node.properties, "probe": value})
        for value in (1, 1.0, True)
    ]
    store = Store(tmp_path)
    for changed in graphs:
        nodes = [changed if n.key == node.key else n for n in base.nodes]
        _write_canonical(store, "codebook", Canonical(tuple(nodes), base.relationships))

    assert store.diff("codebook", 1, 2).changed == [graphs[1]]
    assert store.diff("codebook", 2, 3).changed == [graphs[2]]


#: A base graph to draw variants of: every node of the Codebook fixture, and its edges.
_BASE = canonical(_parse(CODEBOOK, "codebook"))


@st.composite
def _variants(draw: st.DrawFn) -> Canonical:
    """A variant of :data:`_BASE`: some nodes dropped or changed, and some edges dropped."""
    dataset, others = _dataset_and_others(_BASE)
    kept = [node for node in others if draw(st.booleans())]
    nodes = [dataset] + [
        msgspec.structs.replace(node, unresolved="drawn") if draw(st.booleans()) else node
        for node in kept
    ]
    keys = {node.key for node in nodes}
    edges = [
        msgspec.structs.replace(rel, resolution="latest-declared") if draw(st.booleans()) else rel
        for rel in _BASE.relationships
        if rel.start in keys and rel.end in keys and draw(st.booleans())
    ]
    return canonical([GraphChunk(nodes=nodes, relationships=edges)])


@PROFILE
@given(_variants(), _variants(), _variants())
def test_diffs_compose(a: Canonical, b: Canonical, c: Canonical) -> None:
    """Applying diff(a, c) to a gives c, as does applying diff(a, b) then diff(b, c)."""
    with tempfile.TemporaryDirectory() as folder:
        store = Store(Path(folder))
        for graph in (a, b, c):
            _write_canonical(store, "codebook", graph)
        direct = store.diff("codebook", 1, 3)
        first, then = store.diff("codebook", 1, 2), store.diff("codebook", 2, 3)

    _same(c, _chunks(_apply(a, direct)))
    _same(canonical(_chunks(_apply(a, direct))), _chunks(_apply(_apply(a, first), then)))
    for rows in msgspec.structs.astuple(direct)[:3]:
        assert [node.key for node in rows] == sorted(node.key for node in rows)
    for rows in msgspec.structs.astuple(direct)[3:]:
        assert [_order(_edge(rel)) for rel in rows] == sorted(_order(_edge(rel)) for rel in rows)


# -- generations, as_of and gc ---------------------------------------------------------------


def test_the_manifest_records_what_the_generation_holds(tmp_path: Path) -> None:
    stream = _parse(CODEBOOK, "codebook")
    store = Store(tmp_path)
    before = datetime.now(UTC)

    store.write("codebook", stream, memory_limit=PLENTY)

    generation = _generation(store, "codebook", 1)
    assert before <= generation.created <= datetime.now(UTC)
    assert generation.created.tzinfo is not None
    assert generation.key_scheme == urn.KEY_SCHEME
    assert generation.model_hash == MODEL_HASH
    assert generation.dataset_id == "codebook"
    assert generation.dataset_key == urn.key(urn.Scoped("codebook", DATASET_LOCAL_ID))
    assert generation.nodes.rows == sum(len(chunk.nodes) for chunk in stream)
    assert generation.relationships.rows == sum(len(chunk.relationships) for chunk in stream)
    nodes, relationships = _segments(store, "codebook", 1)
    assert generation.nodes.sha256 == hashlib.sha256(nodes).hexdigest()
    assert generation.relationships.sha256 == hashlib.sha256(relationships).hexdigest()
    assert (tmp_path / "codebook" / "HEAD").read_text(encoding="ascii") == "1\n"


def test_a_manifest_written_before_model_hash_still_reads(tmp_path: Path) -> None:
    """A manifest with no ``model_hash`` reads as one with an empty hash."""
    stream = _parse(CODEBOOK, "codebook")
    store = Store(tmp_path)
    store.write("codebook", stream, memory_limit=PLENTY)
    path = tmp_path / "codebook" / "000001" / MANIFEST
    manifest = msgspec.json.decode(path.read_bytes())
    del manifest["model_hash"]
    path.write_bytes(msgspec.json.encode(manifest))

    assert _generation(store, "codebook", 1).model_hash == ""
    assert canonical(store.read("codebook")) == canonical(stream)


@pytest.mark.skipif(os.name == "nt", reason="Windows cannot fsync a folder")
def test_a_write_fsyncs_each_file_and_folder_before_it_replaces_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = Store(tmp_path / "store")
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    events: list[object] = []
    real_fsync, real_replace = os.fsync, os.replace

    def fsync(descriptor: int) -> None:
        events.append(os.fstat(descriptor).st_ino)
        real_fsync(descriptor)

    def replace(source: Path, target: Path) -> None:
        events.append(("replace", Path(source).name, Path(target).name))
        real_replace(source, target)

    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(os, "replace", replace)
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)

    folder = tmp_path / "store" / "codebook"
    names = {
        path.stat().st_ino: path.relative_to(tmp_path).as_posix()
        for path in [tmp_path / "store", folder, *folder.rglob("*")]
    }
    assert [names.get(event, event) if isinstance(event, int) else event for event in events] == [
        "store",
        "store/codebook/000002/nodes.seg",
        "store/codebook/000002/relationships.seg",
        "store/codebook/000002/MANIFEST.json",
        "store/codebook/000002",
        "store/codebook/HEAD",  # HEAD.tmp, before the replace
        ("replace", "HEAD.tmp", "HEAD"),
        "store/codebook",
    ]


def test_each_generation_reads_as_it_was_written(tmp_path: Path) -> None:
    store = Store(tmp_path)
    files = [CODEBOOK, CODEBOOK.with_name("reusable_fragments.xml")]  # both Codebook
    for path in files:
        store.write("codebook", _parse(path, "codebook"), memory_limit=PLENTY)

    assert store.head("codebook") == 2
    assert [g.number for g in store.generations("codebook")] == [1, 2]
    _same(canonical(_parse(files[0], "codebook")), store.read("codebook", 1))
    _same(canonical(_parse(files[1], "codebook")), store.read("codebook", 2))
    _same(canonical(_parse(files[1], "codebook")), store.read("codebook"))


def test_as_of_gives_the_generation_current_at_a_time(tmp_path: Path) -> None:
    store = Store(tmp_path)
    for _ in range(3):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    created = [generation.created for generation in store.generations("codebook")]
    tick = timedelta(microseconds=1)

    assert store.as_of("codebook", created[0] - tick) is None
    assert store.as_of("codebook", created[0]) == 1
    assert store.as_of("codebook", created[1] - tick) == 1
    assert store.as_of("codebook", created[1]) == 2
    assert store.as_of("codebook", created[2] + timedelta(days=1)) == 3
    assert store.as_of("absent", created[2]) is None


def test_each_generation_is_created_after_the_last_on_a_clock_that_stands_still(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A coarse clock (Windows ticks every 15.6 ms) can give two writes one time."""
    now = datetime(2026, 11, 7, 12, tzinfo=UTC)
    monkeypatch.setattr("ddigraph.store.datetime", SimpleNamespace(now=lambda tz: now))
    store = Store(tmp_path)
    for _ in range(3):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    created = [generation.created for generation in store.generations("codebook")]

    tick = timedelta(microseconds=1)
    assert created == [now, now + tick, now + 2 * tick]
    assert [store.as_of("codebook", time) for time in created] == [1, 2, 3]


@pytest.fixture
def five_hours_behind_utc() -> Iterator[None]:
    """Make the local time zone UTC-5, so a naive time read as local time is 5 hours late."""
    if not hasattr(time, "tzset"):
        pytest.skip("only POSIX can change the local time zone of a running process")
    before = os.environ.get("TZ")
    os.environ["TZ"] = "EST5"
    time.tzset()
    yield
    if before is None:
        del os.environ["TZ"]
    else:
        os.environ["TZ"] = before
    time.tzset()


@pytest.mark.usefixtures("five_hours_behind_utc")
def test_as_of_takes_a_naive_time_as_utc(tmp_path: Path) -> None:
    store = Store(tmp_path)
    for _ in range(2):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    created = [
        generation.created.replace(tzinfo=None) for generation in store.generations("codebook")
    ]

    assert store.as_of("codebook", created[0] - timedelta(microseconds=1)) is None
    assert store.as_of("codebook", created[0]) == 1
    assert store.as_of("codebook", created[1]) == 2


def test_gc_keeps_the_newest_generations_and_head(tmp_path: Path) -> None:
    store = Store(tmp_path)
    for _ in range(4):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)

    assert store.gc("codebook", keep=2) == [1, 2]
    assert [g.number for g in store.generations("codebook")] == [3, 4]
    assert store.gc("codebook", keep=2) == []
    assert store.gc("codebook", keep=0) == [3]
    assert [g.number for g in store.generations("codebook")] == [4]
    assert sorted(path.name for path in (tmp_path / "codebook").iterdir()) == [
        "000004",
        "HEAD",
        "LOCK",
    ]
    _same(canonical(_parse(CODEBOOK, "codebook")), store.read("codebook"))
    assert store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY) == 5
    with pytest.raises(ValueError, match="keep must be 0 or more"):
        store.gc("codebook", keep=-1)


@pytest.mark.parametrize("keep", [3, 4, 5, 6])
def test_gc_keeps_every_generation_when_asked_to_keep_as_many_or_more(
    keep: int, tmp_path: Path
) -> None:
    store = Store(tmp_path)
    for _ in range(3):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)

    assert store.gc("codebook", keep=keep) == []
    assert [g.number for g in store.generations("codebook")] == [1, 2, 3]


def test_folders_head_never_named_are_never_read_and_go_on_gc_or_the_next_write(
    tmp_path: Path,
) -> None:
    store = Store(tmp_path)
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    folder = tmp_path / "codebook"
    (folder / "HEAD").write_text("1\n", encoding="ascii")  # as if HEAD never named 2
    (folder / "000003").mkdir()  # a write that crashed before its manifest
    (folder / "000001-notes").mkdir()  # not the store's

    assert [g.number for g in store.generations("codebook")] == [1]
    for number in (2, 3):
        with pytest.raises(ValueError, match=f"no generation {number} of dataset 'codebook'"):
            store.read("codebook", number)
    assert store.as_of("codebook", datetime.now(UTC)) == 1

    assert store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY) == 2
    assert sorted(path.name for path in folder.iterdir()) == [
        "000001",
        "000001-notes",
        "000002",
        "HEAD",
        "LOCK",
    ]
    (folder / "000003").mkdir()
    (folder / "000001" / MANIFEST).unlink()  # a gc that crashed while it removed 1

    assert store.gc("codebook", keep=5) == [1, 3]
    assert sorted(path.name for path in folder.iterdir()) == [
        "000001-notes",
        "000002",
        "HEAD",
        "LOCK",
    ]


def test_what_a_killed_first_write_left_is_never_read_and_goes_on_the_next_write(
    tmp_path: Path,
) -> None:
    store = Store(tmp_path)
    folder = tmp_path / "codebook"
    (folder / "000001").mkdir(parents=True)  # a first write killed before its manifest
    (folder / "000001" / NODES).write_bytes(b"cut")
    (folder / "HEAD.tmp").write_text("1\n", encoding="ascii")  # killed before the replace

    assert (store.datasets(), store.head("codebook"), store.generations("codebook")) == (
        [],
        None,
        [],
    )
    with pytest.raises(ValueError, match="no generation 1 of dataset 'codebook'"):
        store.read("codebook", 1)

    assert store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY) == 1
    assert sorted(path.name for path in folder.iterdir()) == ["000001", "HEAD", "LOCK"]
    assert store.datasets() == ["codebook"]
    _same(canonical(_parse(CODEBOOK, "codebook")), store.read("codebook"))


def test_a_gc_stopped_part_way_leaves_no_half_removed_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = Store(tmp_path)
    for _ in range(3):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    real_rmtree = shutil.rmtree

    def stopped(path: Path) -> None:
        (Path(path) / NODES).unlink()
        raise KeyboardInterrupt  # as if the process died here

    monkeypatch.setattr(shutil, "rmtree", stopped)
    with pytest.raises(KeyboardInterrupt):
        store.gc("codebook", keep=1)
    monkeypatch.setattr(shutil, "rmtree", real_rmtree)

    assert [g.number for g in store.generations("codebook")] == [2, 3]
    with pytest.raises(ValueError, match="no generation 1"):
        store.read("codebook", 1)
    assert store.gc("codebook", keep=1) == [1, 2]


def test_a_folder_the_store_did_not_make_is_never_removed(tmp_path: Path) -> None:
    """Say a dataset's folder already held the user's month folders, or a link."""
    store = Store(tmp_path)
    folder = tmp_path / "codebook"
    (folder / "202401").mkdir(parents=True)
    (folder / "202401" / "img1.jpg").write_bytes(b"photo")
    files = sorted(tmp_path.rglob("*"))

    with pytest.raises(ValueError, match="202401 was not made by the store, so it is not removed"):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    assert sorted(path for path in tmp_path.rglob("*") if path.name != "LOCK") == files

    shutil.move(folder / "202401", tmp_path / "202401")
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    (folder / "000005").mkdir()
    (folder / "000005" / "mine.txt").write_bytes(b"mine")
    with pytest.raises(ValueError, match="000005 was not made by the store"):
        store.gc("codebook", keep=5)
    assert (folder / "000005" / "mine.txt").read_bytes() == b"mine"

    (folder / "000005" / "mine.txt").unlink()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / MANIFEST).write_bytes(b"theirs")
    try:
        (folder / "000005").rmdir()
        (folder / "000005").symlink_to(elsewhere, target_is_directory=True)
    except OSError:  # pragma: no cover - Windows without the right to make links
        return
    with pytest.raises(ValueError, match="000005 was not made by the store"):
        store.gc("codebook", keep=5)
    assert (elsewhere / MANIFEST).read_bytes() == b"theirs"


def test_a_refused_gc_or_write_removes_no_folder_and_a_file_browsers_file_is_no_refusal(
    tmp_path: Path,
) -> None:
    store = Store(tmp_path)
    for _ in range(4):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    folder = tmp_path / "codebook"
    (folder / "000003" / "mine.txt").write_bytes(b"mine")
    (folder / "000007").mkdir()
    (folder / "000009").mkdir()
    (folder / "000009" / "mine.txt").write_bytes(b"mine")
    files = sorted(tmp_path.rglob("*"))

    with pytest.raises(ValueError, match="000003 was not made by the store"):
        store.gc("codebook", keep=1)
    assert sorted(tmp_path.rglob("*")) == files
    with pytest.raises(ValueError, match="000009 was not made by the store"):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    assert sorted(tmp_path.rglob("*")) == files

    for number in ("000003", "000009"):
        (folder / number / "mine.txt").unlink()
    for name in (".DS_Store", "Thumbs.db", "desktop.ini"):
        (folder / "000002" / name).write_bytes(b"browser")
    assert store.gc("codebook", keep=1) == [1, 2, 3, 7, 9]


@pytest.mark.parametrize("text", [b"0\n", b"-3\n", b"garbage\n", b"", b"\xe2\n"])
def test_a_damaged_head_is_reported_and_nothing_is_removed(text: bytes, tmp_path: Path) -> None:
    store = Store(tmp_path)
    for _ in range(2):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    folder = tmp_path / "codebook"
    (folder / "HEAD").write_bytes(text)
    files = sorted(tmp_path.rglob("*"))
    damaged = "HEAD holds no generation number: the store is damaged"

    with pytest.raises(ValueError, match=damaged):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    with pytest.raises(ValueError, match=damaged):
        store.gc("codebook", keep=5)
    with pytest.raises(ValueError, match=damaged):
        store.read("codebook")
    assert sorted(tmp_path.rglob("*")) == files
    with pytest.raises(ValueError, match=damaged):
        store.datasets()


def test_datasets_reports_a_head_that_names_no_manifest(tmp_path: Path) -> None:
    store = Store(tmp_path)
    for _ in range(2):
        store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    (tmp_path / "codebook" / "000002" / MANIFEST).unlink()

    with pytest.raises(ValueError, match="HEAD names no manifest: the store is damaged"):
        store.datasets()


def test_a_damaged_manifest_is_reported_with_its_path(tmp_path: Path) -> None:
    store = Store(tmp_path)
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    manifest = tmp_path / "codebook" / "000001" / MANIFEST
    manifest.write_bytes(b'{"number": 1,')

    for read in (lambda: store.read("codebook"), store.datasets):
        with pytest.raises(ValueError, match="is no manifest: the store is damaged") as caught:
            read()
        assert str(manifest) in str(caught.value)


def test_a_dataset_with_no_generation(tmp_path: Path) -> None:
    store = Store(tmp_path / "absent")

    assert store.datasets() == []
    assert store.head("codebook") is None
    assert store.generations("codebook") == []
    assert store.gc("codebook", keep=1) == []
    with pytest.raises(ValueError, match="no generation HEAD of dataset 'codebook'"):
        store.read("codebook")
    with pytest.raises(ValueError, match="no generation 1 of dataset 'codebook'"):
        store.diff("codebook", 1, 1)
    with pytest.raises(ValueError, match="non-empty"):
        store.head("")
    assert not (tmp_path / "absent").exists()


# -- refusals --------------------------------------------------------------------------------


def _refused(
    store: Store,
    dataset_id: str,
    chunks: Iterable[GraphChunk],
    match: str,
    memory_limit: int = PLENTY,
) -> None:
    paths = sorted(store.root.rglob("*"))
    with pytest.raises(ValueError, match=match):
        store.write(dataset_id, chunks, memory_limit=memory_limit)
    lock = store.root / _folder_name(dataset_id) / "LOCK"
    assert sorted(path for path in store.root.rglob("*") if path not in (lock, lock.parent)) == [
        path for path in paths if path not in (lock, lock.parent)
    ]
    assert store.datasets() == ["codebook"]


def test_a_refused_stream_writes_nothing(tmp_path: Path) -> None:
    store = Store(tmp_path)
    stream = _parse(CODEBOOK, "codebook")
    store.write("codebook", stream, memory_limit=PLENTY)
    dataset, *nodes = [node for chunk in stream for node in chunk.nodes]
    edges = [rel for chunk in stream for rel in chunk.relationships]

    _refused(store, "codebook", [GraphChunk(nodes=nodes)], "no Dataset node of 'codebook'")
    _refused(store, "other", _parse(CODEBOOK, "codebook"), "only Dataset node")
    _refused(store, "codebook", [GraphChunk(nodes=[dataset, *nodes, nodes[0]])], "twice")
    twice = [GraphChunk(nodes=[dataset, *nodes], relationships=[*edges, edges[0]])]
    _refused(store, "codebook", twice, "twice")
    # Refused while the sort merges its runs: they are closed and gone with the folder,
    # which Windows needs before it removes them.
    _refused(store, "codebook", twice, "twice", memory_limit=1)

    def failing() -> Iterable[GraphChunk]:
        yield from stream
        raise ValueError("the file is refused")

    _refused(store, "codebook", failing(), "the file is refused")
    with pytest.raises(ValueError, match="non-empty"):
        store.write("", stream, memory_limit=PLENTY)


def test_a_refused_first_write_leaves_only_the_lock_file(tmp_path: Path) -> None:
    """The lock file stays: removing it could let two writers lock two files of one name."""
    store = Store(tmp_path / "new" / "store")
    stream = _parse(CODEBOOK, "codebook")

    with pytest.raises(ValueError, match="no Dataset node of 'codebook'"):
        store.write("codebook", [GraphChunk(nodes=stream[0].nodes[1:])], memory_limit=PLENTY)

    assert [
        path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*") if path.is_file()
    ] == ["new/store/codebook/LOCK"]
    assert (store.datasets(), store.head("codebook"), store.generations("codebook")) == (
        [],
        None,
        [],
    )
    assert store.gc("codebook", keep=0) == []
    assert store.write("codebook", stream, memory_limit=PLENTY) == 1


def test_a_damaged_segment_is_reported(tmp_path: Path) -> None:
    store = Store(tmp_path)
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    nodes = tmp_path / "codebook" / "000001" / NODES
    data = nodes.read_bytes()

    nodes.write_bytes(data[:-10])
    with pytest.raises(ValueError, match="cut short"):
        list(store.read("codebook"))
    nodes.write_bytes(data.replace(b"codebook_sample.xml", b"codebook_sampl3.xml", 1))
    with pytest.raises(ValueError, match="does not match its manifest"):
        list(store.read("codebook"))
    nodes.write_bytes(data[:4])
    with pytest.raises(ValueError, match="cut short"):
        list(store.read("codebook"))
    # The first block starts after its 8-byte length. 0xc1 is a byte MessagePack
    # never uses, so the block no longer decodes.
    nodes.write_bytes(data[:8] + b"\xc1" + data[9:])
    with pytest.raises(ValueError, match=f"{NODES} does not match its manifest"):
        list(store.read("codebook"))


@pytest.mark.parametrize("key", ["0" * 32, "f" * 32], ids=["before every block", "in the last"])
def test_a_manifest_naming_a_dataset_node_its_segment_lacks_is_reported(
    tmp_path: Path, key: str
) -> None:
    store = Store(tmp_path)
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    manifest = tmp_path / "codebook" / "000001" / MANIFEST
    generation = _generation(store, "codebook", 1)
    manifest.write_bytes(msgspec.json.encode(msgspec.structs.replace(generation, dataset_key=key)))

    with pytest.raises(ValueError, match=f"has no node {key}: the store is damaged"):
        next(store.read("codebook"))


# -- the lock --------------------------------------------------------------------------------


def test_a_second_writer_of_a_dataset_fails_at_once_with_a_clear_message(tmp_path: Path) -> None:
    store = Store(tmp_path)
    store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
    other = Store(tmp_path)  # another store, as another process would open it

    with other.lock("codebook"):
        message = f"Another process is writing dataset 'codebook' of the store in {tmp_path}"
        with pytest.raises(ValueError, match=re.escape(message)):
            store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
        with pytest.raises(ValueError, match=re.escape(message)):
            store.gc("codebook", keep=0)
        assert store.write("other", _parse(CODEBOOK, "other"), memory_limit=PLENTY) == 1

    assert store.head("codebook") == 1
    assert store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY) == 2
    assert store.gc("codebook", keep=0) == [1]


def test_the_lock_is_the_dataset_folders_lock_file(tmp_path: Path) -> None:
    """The docs name it, so a user can see who holds a dataset."""
    store = Store(tmp_path)
    with store.lock("codebook"):
        assert sorted(path.name for path in (tmp_path / "codebook").iterdir()) == ["LOCK"]


def test_the_holder_of_the_lock_writes_and_gcs_inside_it(tmp_path: Path) -> None:
    """The lock is held across steps by one thread; another thread of the store is refused."""
    store = Store(tmp_path)
    refused: list[str] = []

    def write_from_another_thread() -> None:
        try:
            store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
        except ValueError as exc:
            refused.append(str(exc))

    with store.lock("codebook"), store.lock("codebook"):
        assert store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY) == 1
        assert store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY) == 2
        assert store.gc("codebook", keep=1) == [1]
        thread = threading.Thread(target=write_from_another_thread)
        thread.start()
        thread.join()

    assert len(refused) == 1 and "Another process is writing dataset 'codebook'" in refused[0]
    assert store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY) == 3


#: A child that holds a dataset's lock until it is killed.
_HOLDER = """
import pathlib, sys
from ddigraph.store import Store

with Store(pathlib.Path(sys.argv[1])).lock("codebook"):
    print("locked", flush=True)
    sys.stdin.read()
"""


def test_the_os_lets_go_of_the_lock_when_its_holder_is_killed(tmp_path: Path) -> None:
    store = Store(tmp_path)
    src = str(Path(__file__).resolve().parents[1] / "src")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([src, os.environ.get("PYTHONPATH", "")])}
    with subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(tmp_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    ) as holder:
        assert holder.stdout is not None
        assert holder.stdout.readline().strip() == "locked"
        with pytest.raises(ValueError, match="Another process is writing dataset 'codebook'"):
            store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
        holder.kill()
        holder.wait(timeout=60)

    # POSIX lets go as the process ends. Windows lets go a moment after: the time
    # "depends upon available system resources" (LockFileEx), so wait for it.
    deadline = time.monotonic() + 30
    while True:
        try:
            written = store.write("codebook", _parse(CODEBOOK, "codebook"), memory_limit=PLENTY)
            break
        except ValueError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.05)
    assert written == 1


# -- dataset folders -------------------------------------------------------------------------


#: The characters a dataset folder's name may hold.
FOLDER_CHARACTERS = set("abcdefghijklmnopqrstuvwxyz0123456789-_%ABCDEF~")

#: A file name as long as some survey files have: 98 characters, each 3 once encoded.
LONG_NAME = (
    "STATISTICS_CANADA_LABOUR_FORCE_SURVEY_PUBLIC_USE_MICRODATA_FILE"
    "_JANUARY_2024_ENGLISH_VERSION_FINAL"
)

ODD_IDS = [
    *("Data", "data", "a/b c", ".", "..", "CON", "con", "com1", "ü%2F", "x" * 40, "中:*?"),
    *("x" * 300, "x" * 301, "中" * 30, "é" * 50, LONG_NAME, LONG_NAME.lower()),
]


def test_any_dataset_id_gets_a_folder_of_its_own(tmp_path: Path) -> None:
    store = Store(tmp_path)
    path = Path(__file__).parent / "fixtures" / "cdi_sample.xml"
    for dataset_id in ODD_IDS:
        store.write(dataset_id, _parse(path, dataset_id), memory_limit=PLENTY)

    assert store.datasets() == sorted(ODD_IDS)
    names = sorted(entry.name for entry in tmp_path.iterdir())
    assert len({name.casefold() for name in names}) == len(ODD_IDS)
    assert all(set(name) <= FOLDER_CHARACTERS and len(name) <= NAME_LIMIT for name in names)
    assert {"con", "com1"}.isdisjoint(names)
    for dataset_id in ODD_IDS:
        _same(canonical(_parse(path, dataset_id)), store.read(dataset_id))


@given(st.text(min_size=1))
def test_a_folder_name_names_one_dataset_id(dataset_id: str) -> None:
    """A name decodes to its ID, unless it was cut; then it ends in a hash of the ID."""
    name = _folder_name(dataset_id)

    if "~" in name:
        digest = hashlib.sha256(dataset_id.encode()).hexdigest()[:32]
        assert (len(name), name[-33:]) == (NAME_LIMIT, f"~{digest}")
    else:
        assert unquote(name) == dataset_id
    assert name not in {"", ".", ".."}
    assert set(name) <= FOLDER_CHARACTERS
    assert len(name) <= NAME_LIMIT
