"""The store's Merkle buckets, and the diff that reads only the buckets that differ.

A generation's manifest holds the hashes of 4,096 buckets of its rows, by
key prefix (:mod:`ddigraph.store.merkle`). :meth:`ddigraph.store.Store.diff_rows`
reads only the buckets whose hashes differ; ``Store._merged_rows``, the full
merge of the whole segments, is the brute force it must equal. The live
checks, on Neo4j, are in ``tests/test_store_live.py`` and
``tests/test_repair_live.py``.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import BinaryIO
from unittest import mock

import msgspec
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

import ddigraph.store as store_module
from ddigraph import ir, urn
from ddigraph.conform import canonical
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.lens.memory import MemoryLens, edge_id
from ddigraph.store import MANIFEST, NODES, RELATIONSHIPS, Change, Store, merkle

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.xml"))

#: Hypothesis's ci profile, unless HYPOTHESIS_PROFILE names another.
PROFILE = settings(
    settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci")),
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)

#: Enough for any test stream: nothing spills.
PLENTY = 1 << 26

DATASET = "concepts"
_PROVENANCE = Provenance("concepts.xml", "lifecycle", 3)

type Row = tuple[Change, Node | Relationship]


# -- graphs ----------------------------------------------------------------------------------


def _dataset_node(dataset_id: str = DATASET) -> Node:
    identity = urn.Scoped(dataset_id, DATASET_LOCAL_ID)
    return Node(
        urn.key(identity),
        "Dataset",
        identity,
        {"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME},
        provenance=_PROVENANCE,
    )


def _concept(number: int, form: int = 0) -> Node:
    """Concept ``number`` of a pool: form 0 and 1 are two labels of it, form 2 a stub."""
    identity = urn.Urn("example.org", f"concept-{number}", "1")
    if form == 2:
        return Node(urn.key(identity), "Concept", identity, provenance=_PROVENANCE, unresolved="x")
    label = Text(f"Concept {number}" + " (relabelled)" * form, "en")
    return Node(urn.key(identity), "Concept", identity, {"label": label}, provenance=_PROVENANCE)


def graph(
    forms: dict[int, int], edges: Iterable[tuple[int, int, str | None]] = ()
) -> list[GraphChunk]:
    """A stream: the Dataset node, concepts by number and form, and BROADER edges between them."""
    nodes = [_concept(number, form) for number, form in forms.items()]
    rels = [
        Relationship("BROADER", _concept(start).key, _concept(end).key, resolution=resolution)
        for start, end, resolution in edges
        if start in forms and end in forms
    ]
    return [GraphChunk(nodes=[_dataset_node()]), GraphChunk(nodes=nodes, relationships=rels)]


@st.composite
def graphs(draw: st.DrawFn, pool: range = range(60)) -> list[GraphChunk]:
    """A graph of some of a pool's concepts, each in one of its forms, and some edges."""
    forms = {number: draw(st.integers(0, 2)) for number in pool if draw(st.booleans())}
    edges = [
        (start, start + step, draw(st.sampled_from([None, "exact"])))
        for start in forms
        for step in (1, 3)
        if draw(st.booleans())
    ]
    return graph(forms, edges)


@st.composite
def _pairs(draw: st.DrawFn) -> tuple[list[GraphChunk], list[GraphChunk]]:
    """Two graphs: equal, a few rows apart, far apart, with no node in common, or one empty."""
    first = draw(graphs())
    kind = draw(st.sampled_from(["same", "few", "many", "new", "empty"]))
    if kind == "same":
        return first, first
    if kind == "new":
        return first, draw(graphs(range(1000, 1060)))
    if kind == "empty":
        return first, graph({})
    if kind == "many":
        return first, draw(graphs())
    nodes = list(first[1].nodes)
    for _ in range(draw(st.integers(1, 3))):
        number = draw(st.integers(0, 59))
        nodes = [node for node in nodes if node.key != _concept(number).key]
        if draw(st.booleans()):
            nodes.append(_concept(number, draw(st.integers(0, 2))))
    keys = {node.key for node in nodes}
    rels = [rel for rel in first[1].relationships if rel.start in keys and rel.end in keys]
    return first, [first[0], GraphChunk(nodes=nodes, relationships=rels[1:])]


def _write(store: Store, *graphs: list[GraphChunk], dataset_id: str = DATASET) -> None:
    for graph in graphs:
        store.write(dataset_id, graph, memory_limit=PLENTY)


def _brute_force(store: Store, old: int, new: int) -> list[Row]:
    """The full merge of two generations' whole segments."""
    before, after = store.manifest(DATASET, old), store.manifest(DATASET, new)
    return list(store._merged_rows(before, after))


def _parse(path: Path) -> list[GraphChunk]:
    return list(ir.parse(path, dataset_id=path.stem))


# -- buckets in every generation -------------------------------------------------------------


def _expected_buckets(chunks: Iterable[GraphChunk]) -> list[str]:
    """The bucket hashes of a stream, computed from the definition, one bucket at a time."""
    nodes: dict[str, list[Node]] = defaultdict(list)
    rels: dict[str, list[Relationship]] = defaultdict(list)
    for chunk in chunks:
        for node in chunk.nodes:
            nodes[node.key[:3]].append(node)
        for rel in chunk.relationships:
            rels[rel.start[:3]].append(rel)
    return [merkle.bucket_hash(nodes[prefix], rels[prefix]) for prefix in merkle.PREFIXES]


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_each_generation_holds_the_hashes_of_its_buckets_and_their_root(
    path: Path, tmp_path: Path
) -> None:
    store = Store(tmp_path)
    store.write(path.stem, _parse(path), memory_limit=PLENTY)

    generation = store.manifest(path.stem)

    assert list(generation.buckets) == _expected_buckets(_parse(path))
    assert len(generation.buckets) == merkle.BUCKETS == 4096
    assert merkle.PREFIXES[:2] == ("000", "001") and merkle.PREFIXES[-1] == "fff"
    digests = b"".join(bytes.fromhex(found) for found in generation.buckets)
    assert generation.root == hashlib.sha256(digests).hexdigest()
    assert store.buckets(path.stem) == generation.buckets


def test_a_bucket_hashes_its_rows_as_the_segments_hold_them(tmp_path: Path) -> None:
    """Nodes by key, then relationships by identity, each its bytes after their length."""
    stream = graph({1: 0, 2: 1, 3: 2}, [(1, 2, None), (2, 3, "exact")])
    store = Store(tmp_path)
    _write(store, stream)
    rows: dict[str, list[bytes]] = defaultdict(list)
    for kind, segment in (("nodes", NODES), ("rels", RELATIONSHIPS)):
        data = (tmp_path / DATASET / "000001" / segment).read_bytes()
        assert data, kind
        for raw in msgspec.msgpack.decode(data[8:], type=list[msgspec.Raw]):
            row = msgspec.msgpack.decode(raw)
            rows[(row.get("key") or row["start"])[:3]].append(bytes(raw))

    buckets = store.manifest(DATASET).buckets

    assert len(rows) >= 2
    for prefix, framed in rows.items():
        expected = b"".join(len(row).to_bytes(8, "little") + row for row in framed)
        assert buckets[merkle.bucket(prefix)] == hashlib.sha256(expected).hexdigest()
    empty = [
        found for prefix, found in zip(merkle.PREFIXES, buckets, strict=True) if prefix not in rows
    ]
    assert set(empty) == {hashlib.sha256().hexdigest()} == {merkle.EMPTY}


def test_the_hash_of_a_bucket_is_part_of_the_store_format() -> None:
    """Manifests keep these hashes, so every ddigraph must hash the same rows alike.

    The rows come in any order: nodes by key, then an unordered edge before its ordered copy.
    """
    a, b = "0" * 32, "0" * 31 + "1"
    nodes = [
        Node(b, "Concept", urn.Scoped("example.org", "b")),
        Node(
            a,
            "Concept",
            urn.Scoped("example.org", "a"),
            properties={"name": "a", "label": Text("A", "en")},
        ),
    ]
    relationships = [Relationship("BROADER", a, b, ordinal=1), Relationship("BROADER", a, b)]

    assert merkle.bucket_hash(nodes, relationships) == (
        "eff446ae22c1ff3d71b05af40b085a2aae6f06bf5c81f73934ae0297633065ea"
    )


def test_a_key_that_falls_in_no_bucket_is_refused_and_writes_nothing(tmp_path: Path) -> None:
    store = Store(tmp_path)
    upper = msgspec.structs.replace(_concept(1), key=_concept(1).key.upper())

    with pytest.raises(ValueError, match="is no node key: a key starts with three lower-case hex"):
        store.write(DATASET, [GraphChunk(nodes=[_dataset_node(), upper])], memory_limit=PLENTY)
    with pytest.raises(ValueError, match="is no node key"):
        merkle.bucket(" 1a")

    assert store.head(DATASET) is None
    assert not (tmp_path / DATASET / "000001").exists()


def _strip_buckets(store: Store, number: int, dataset_id: str = DATASET) -> Path:
    """Rewrite a manifest as one written before buckets: with neither ``buckets`` nor ``root``."""
    path = store.root / dataset_id / f"{number:06d}" / MANIFEST
    manifest = msgspec.json.decode(path.read_bytes())
    del manifest["buckets"], manifest["root"]
    path.write_bytes(msgspec.json.encode(manifest))
    return path


def test_a_manifest_written_before_buckets_still_reads_and_its_buckets_come_from_its_segments(
    tmp_path: Path,
) -> None:
    store = Store(tmp_path)
    _write(store, graph({1: 0, 2: 0}, [(1, 2, None)]), graph({1: 1, 3: 0}))
    written = store.manifest(DATASET, 1).buckets
    rows = list(store.diff_rows(DATASET, 1, 2))
    path = _strip_buckets(store, 1)
    folder = path.parent
    before = {file.name: (file.read_bytes(), file.stat().st_mtime_ns) for file in folder.iterdir()}

    old = store.manifest(DATASET, 1)

    assert (old.buckets, old.root) == ((), "")
    assert store.buckets(DATASET, 1) == written
    assert merkle.root(store.buckets(DATASET, 1)) == merkle.root(written)
    assert list(store.diff_rows(DATASET, 1, 2)) == rows == _brute_force(store, 1, 2)
    assert list(store.diff_rows(DATASET, 2, 1)) == _brute_force(store, 2, 1)
    store.check_buckets(DATASET, merkle.PREFIXES[:5], 1)
    assert canonical(store.read(DATASET, 1)) == canonical(graph({1: 0, 2: 0}, [(1, 2, None)]))
    after = {file.name: (file.read_bytes(), file.stat().st_mtime_ns) for file in folder.iterdir()}
    assert after == before  # nothing writes to an old generation


def test_a_manifest_with_another_number_of_buckets_is_damaged(tmp_path: Path) -> None:
    store = Store(tmp_path)
    _write(store, graph({1: 0}))
    path = tmp_path / DATASET / "000001" / MANIFEST
    manifest = msgspec.json.decode(path.read_bytes())
    manifest["buckets"] = manifest["buckets"][:-1]
    path.write_bytes(msgspec.json.encode(manifest))

    with pytest.raises(ValueError, match="is no manifest: the store is damaged"):
        store.manifest(DATASET)


# -- the Merkle diff -------------------------------------------------------------------------


@PROFILE
@given(_pairs(), st.sampled_from([1, 3, 1000]))
def test_the_merkle_diff_equals_the_full_merge_row_for_row(
    pair: tuple[list[GraphChunk], list[GraphChunk]], block_rows: int
) -> None:
    """Small blocks put a bucket across several blocks, and several buckets in one."""
    with (
        tempfile.TemporaryDirectory() as folder,
        mock.patch.object(store_module, "BLOCK_ROWS", block_rows),
    ):
        store = Store(Path(folder))
        _write(store, *pair)
        forward, backward = (
            list(store.diff_rows(DATASET, 1, 2)),
            list(store.diff_rows(DATASET, 2, 1)),
        )

        assert forward == _brute_force(store, 1, 2)
        assert backward == _brute_force(store, 2, 1)
        assert list(store.diff_rows(DATASET, 2, 2)) == []
        if pair[0] is pair[1]:
            assert forward == []


def test_the_merkle_diff_reads_only_the_blocks_of_the_buckets_that_differ(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = Store(tmp_path)
    forms = dict.fromkeys(range(10_000), 0)
    edges = [(number, number + 1, None) for number in forms]
    _write(store, graph(forms, edges), graph(forms | {7: 1}, edges))
    generation = store.manifest(DATASET)
    reads: list[int] = []
    frame = store_module._frame

    def counted(handle: BinaryIO, size: int, path: Path) -> bytes | None:
        reads.append(1)
        return frame(handle, size, path)

    monkeypatch.setattr(store_module, "_frame", counted)

    rows = list(store.diff_rows(DATASET, 1, 2))
    merkle_reads = len(reads)
    reads.clear()
    assert rows == _brute_force(store, 1, 2) == [("changed", _concept(7, 1))]

    # One bucket, in at most two blocks of each segment, on each side: checked, then read
    # for the removed and the added rows of each kind. The full merge reads every block
    # twice, on each side.
    assert (len(generation.nodes.blocks), len(generation.relationships.blocks)) == (11, 10)
    assert merkle_reads <= 2 * 2 * 2 * 3 < 2 * 2 * (11 + 10) <= len(reads)


def test_a_damaged_bucket_the_diff_reads_is_reported(tmp_path: Path) -> None:
    store = Store(tmp_path)
    forms = dict.fromkeys(range(50), 0)
    _write(store, graph(forms), graph(forms | {7: 1}))
    nodes = tmp_path / DATASET / "000002" / NODES
    data = nodes.read_bytes()

    nodes.write_bytes(data.replace(b"Concept 7 (relabelled)", b"Concept 7 (relabelleD)"))
    with pytest.raises(
        ValueError, match=r"Bucket [0-9a-f]{3} of .*000002 does not match its manifest"
    ):
        next(store.diff_rows(DATASET, 1, 2))
    with pytest.raises(  # the damaged generation is the older one
        ValueError, match=r"Bucket [0-9a-f]{3} of .*000002 does not match its manifest"
    ):
        next(store.diff_rows(DATASET, 2, 1))
    with pytest.raises(ValueError, match="the store is damaged"):
        store.check_buckets(DATASET, [_concept(7).key[:3]])

    # A bucket the diff does not read is not checked: the full merge alone finds it.
    nodes.write_bytes(data.replace(b"Concept 8", b"Concept B"))
    assert list(store.diff_rows(DATASET, 1, 2)) == [("changed", _concept(7, 1))]
    with pytest.raises(ValueError, match=f"{NODES} does not match its manifest"):
        _brute_force(store, 1, 2)


def test_the_rows_of_some_buckets_are_those_of_the_whole_generation(tmp_path: Path) -> None:
    stream = graph(dict.fromkeys(range(200), 0), [(n, n + 1, None) for n in range(200)])
    store = Store(tmp_path)
    with mock.patch.object(store_module, "BLOCK_ROWS", 7):
        _write(store, stream)
    whole = canonical(stream)
    prefixes = sorted({node.key[:3] for node in whole.nodes[::3]} | {"000", "fff"})

    nodes = list(store.bucket_nodes(DATASET, prefixes))
    rels = list(store.bucket_relationships(DATASET, prefixes, 1))

    assert nodes == [node for node in whole.nodes if node.key[:3] in prefixes]
    assert rels == [rel for rel in whole.relationships if rel.start[:3] in prefixes]
    assert list(store.bucket_nodes(DATASET, [])) == []
    store.check_buckets(DATASET, prefixes)


# -- composition -----------------------------------------------------------------------------


def apply_to_memory(lens: MemoryLens, rows: Iterable[Row], dataset_id: str) -> None:
    """Apply a delta to a memory lens as ``Neo4jLens.apply`` applies it to a dataset alone.

    A node no other dataset holds is written as new, so a node turned into a
    stub becomes one; a removed node leaves the dataset, and goes with its
    relationships when no other dataset holds it.
    """
    for change, row in rows:
        if isinstance(row, Relationship):
            if change == "removed_relationship":
                del lens.relationships[edge_id(row)]
            else:
                lens.write([GraphChunk(relationships=[row])], dataset_id=dataset_id)
            continue
        held = lens.memberships.get(row.key, {})
        if change != "removed":
            if held.keys() == {dataset_id}:
                del lens.nodes[row.key], lens.labels[row.key]
            lens.write([GraphChunk(nodes=[row])], dataset_id=dataset_id)
            continue
        del held[dataset_id]
        if not held:
            del lens.nodes[row.key], lens.labels[row.key], lens.memberships[row.key]
            for edge in [edge for edge in lens.relationships if row.key in (edge[0], edge[2])]:
                del lens.relationships[edge]


def _memory(*steps: Iterable[Row]) -> list[GraphChunk]:
    lens = MemoryLens()
    for rows in steps:
        apply_to_memory(lens, rows, DATASET)
    return list(lens.read(dataset_id=DATASET))


@PROFILE
@given(graphs(), graphs(), st.one_of(graphs(), graphs(range(1000, 1060)), st.just(graph({}))))
def test_deltas_compose_on_the_memory_lens(
    first: list[GraphChunk], second: list[GraphChunk], third: list[GraphChunk]
) -> None:
    """g1 then diff(g1, g2) then diff(g2, g3) reads back as g1 then diff(g1, g3), and as g3."""
    with tempfile.TemporaryDirectory() as folder:
        store = Store(Path(folder))
        _write(store, first, second, third)
        stepwise = _memory(
            store.changes(DATASET, 0, 1), *(store.changes(DATASET, n, n + 1) for n in (1, 2))
        )
        direct = _memory(store.changes(DATASET, 0, 1), store.changes(DATASET, 1, 3))
        whole = _memory(store.changes(DATASET, 0, 3))
        written = MemoryLens()
        written.write(third, dataset_id=DATASET)

    assert canonical(stepwise) == canonical(direct) == canonical(whole)
    assert canonical(whole) == canonical(written.read(dataset_id=DATASET)) == canonical(third)


# -- changes ---------------------------------------------------------------------------------


def test_changes_since_a_generation_or_since_nothing(tmp_path: Path) -> None:
    store = Store(tmp_path)
    graphs = [graph({1: 0, 2: 0}, [(1, 2, None)]), graph({1: 1, 3: 2}), graph({3: 0})]
    _write(store, *graphs)

    assert list(store.changes(DATASET, 1)) == list(store.diff_rows(DATASET, 1, 3))
    assert list(store.changes(DATASET, 1, 2)) == list(store.diff_rows(DATASET, 1, 2))
    assert list(store.changes(DATASET, 3, 1)) == list(store.diff_rows(DATASET, 3, 1))
    whole = list(store.changes(DATASET, 0, 1))
    assert whole[0] == ("added", _dataset_node())
    assert [kind for kind, _row in whole] == ["added"] * 3 + ["added_relationship"]
    assert canonical(_chunks(whole)) == canonical(graphs[0])
    assert canonical(_chunks(store.changes(DATASET, 0))) == canonical(graphs[2])
    with pytest.raises(ValueError, match="no generation 4"):
        store.changes(DATASET, 1, 4)
    with pytest.raises(ValueError, match="no generation 9"):
        store.changes(DATASET, 9)


def _chunks(rows: Iterable[Row]) -> list[GraphChunk]:
    found = list(rows)
    nodes = [row for _kind, row in found if isinstance(row, Node)]
    rels = [row for _kind, row in found if isinstance(row, Relationship)]
    return [GraphChunk(nodes=nodes, relationships=rels)]


def test_a_block_the_manifest_puts_past_the_end_of_its_segment_is_reported(
    tmp_path: Path,
) -> None:
    store = Store(tmp_path)
    with mock.patch.object(store_module, "BLOCK_ROWS", 2):
        _write(store, graph(dict.fromkeys(range(10), 0)))
    path = tmp_path / DATASET / "000001" / MANIFEST
    manifest = msgspec.json.decode(path.read_bytes())
    manifest["nodes"]["blocks"][-1]["offset"] = (path.parent / NODES).stat().st_size
    path.write_bytes(msgspec.json.encode(manifest))

    with pytest.raises(ValueError, match=f"{NODES} is cut short: the store is damaged"):
        list(store.bucket_nodes(DATASET, merkle.PREFIXES))
