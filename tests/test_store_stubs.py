"""Stubs a later node fills: ``Store.stubs``, and the same graph whatever the load order.

Dataset ``a`` refers to a concept X it does not hold, so its generations
hold X as a stub; dataset ``b`` holds X. Decision 6: a later load of the
real node fills the stub in place, so loading ``a`` then ``b``, or ``b``
then ``a``, gives one graph. ``tests/test_store_live.py`` checks the same on
Neo4j, through the store and ``Neo4jLens.apply`` and through ``write``.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import BinaryIO

import pytest

import ddigraph.store as store_module
from ddigraph import urn
from ddigraph.conform import canonical
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.store import Store, Stub

PLENTY = 1 << 26
REASON = "not_in_file"


def _dataset(dataset_id: str) -> Node:
    identity = urn.Scoped(dataset_id, DATASET_LOCAL_ID)
    return Node(
        urn.key(identity),
        "Dataset",
        identity,
        {"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME},
        provenance=Provenance(f"{dataset_id}.xml", "lifecycle", 2),
    )


def concept(name: str, dataset_id: str, *, stub: bool = False) -> Node:
    """Concept ``name``, as dataset ``dataset_id`` holds it: real, or a stub."""
    identity = urn.Urn("example.org", name, "1")
    provenance = Provenance(f"{dataset_id}.xml", "lifecycle", 5)
    if stub:
        return Node(
            urn.key(identity), "Concept", identity, provenance=provenance, unresolved=REASON
        )
    label = Text(f"{name} in {dataset_id}", "en")
    return Node(urn.key(identity), "Concept", identity, {"label": label}, provenance=provenance)


def referring() -> list[GraphChunk]:
    """Dataset ``a``: concept Y, and its BROADER edge to X, which ``a`` holds as a stub."""
    y, x = concept("y", "a"), concept("x", "a", stub=True)
    return [
        GraphChunk(nodes=[_dataset("a")]),
        GraphChunk(nodes=[y, x], relationships=[Relationship("BROADER", y.key, x.key)]),
    ]


def holding(*others: str) -> list[GraphChunk]:
    """Dataset ``b``: concept X, and other concepts."""
    nodes = [concept("x", "b"), *(concept(name, "b") for name in others)]
    return [GraphChunk(nodes=[_dataset("b")]), GraphChunk(nodes=nodes)]


def _write(store: Store, dataset_id: str, chunks: Iterable[GraphChunk]) -> None:
    store.write(dataset_id, chunks, memory_limit=PLENTY)


# -- Store.stubs -----------------------------------------------------------------------------


def test_stubs_lists_each_open_stub_and_the_datasets_whose_head_holds_it(tmp_path: Path) -> None:
    store = Store(tmp_path)
    _write(store, "a", referring())
    _write(store, "b", holding("z"))
    _write(store, "c", [GraphChunk(nodes=[_dataset("c"), concept("x", "c", stub=True)])])
    _write(store, "d", [GraphChunk(nodes=[_dataset("d"), concept("z", "d")])])
    x = concept("x", "a")

    assert store.stubs("a") == [Stub(x.key, "Concept", urn.text(x.identity), REASON, ("b",))]
    assert store.stubs("c") == [Stub(x.key, "Concept", urn.text(x.identity), REASON, ("b",))]
    assert store.stubs("b") == store.stubs("d") == []
    # Only HEAD counts: once b's HEAD drops X, nobody holds it.
    _write(store, "b", [GraphChunk(nodes=[_dataset("b"), concept("z", "b")])])
    assert store.stubs("a")[0].held_by == ()
    # Unless the generations to search are given: then only those are searched.
    assert store.stubs("a", {"b": 1, "c": 1})[0].held_by == ("b",)
    assert store.stubs("a", {"a": 1, "d": 1})[0].held_by == store.stubs("a", {})[0].held_by == ()
    with pytest.raises(ValueError, match="no generation 3 of dataset 'b'"):
        store.stubs("a", {"b": 3})
    with pytest.raises(ValueError, match="no generation HEAD of dataset 'absent'"):
        store.stubs("absent")


def test_stubs_reads_only_the_blocks_of_the_other_heads_that_may_hold_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = Store(tmp_path)
    _write(store, "a", referring())
    _write(store, "b", holding(*(f"concept-{number}" for number in range(5000))))
    blocks = len(store.manifest("b").nodes.blocks)
    reads: list[Path] = []
    frame = store_module._frame

    def counted(handle: BinaryIO, size: int, path: Path) -> bytes | None:
        reads.append(path)
        return frame(handle, size, path)

    monkeypatch.setattr(store_module, "_frame", counted)

    assert [stub.held_by for stub in store.stubs("a")] == [("b",)]
    assert blocks == 6
    assert sum("b" in path.parts for path in reads) == 1


# -- one graph, whatever the order -------------------------------------------------------------


def _memory(*datasets: tuple[str, Iterable[GraphChunk]]) -> MemoryLens:
    lens = MemoryLens()
    for dataset_id, chunks in datasets:
        lens.write(chunks, dataset_id=dataset_id)
    return lens


@pytest.mark.parametrize("through_store", [False, True], ids=["write", "store"])
def test_a_later_load_of_the_real_node_fills_the_stub_in_either_order(
    through_store: bool, tmp_path: Path
) -> None:
    """On the memory lens; through the store, each generation is written as its store holds it."""
    a: Iterable[GraphChunk] = referring()
    b: Iterable[GraphChunk] = holding()
    if through_store:
        store = Store(tmp_path)
        _write(store, "a", a)
        _write(store, "b", b)
        a, b = list(store.read("a")), list(store.read("b"))

    first, then = _memory(("a", a), ("b", b)), _memory(("b", b), ("a", a))

    assert canonical(first.read()) == canonical(then.read())
    for dataset_id in ("a", "b"):
        assert canonical(first.read(dataset_id=dataset_id)) == canonical(
            then.read(dataset_id=dataset_id)
        )
    read = canonical(first.read(dataset_id="a"))
    [x] = [node for node in read.nodes if node.key == concept("x", "b").key]
    assert x.unresolved is None
    assert x.properties == concept("x", "b").properties
    assert x.provenance == concept("x", "a").provenance
    assert [(rel.start, rel.end) for rel in read.relationships] == [(concept("y", "a").key, x.key)]
