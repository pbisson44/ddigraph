"""The external sort keeps its order and stability whether or not it spills."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings, strategies as st

from ddigraph import urn
from ddigraph.ir.model import Node, Provenance
from ddigraph.store import sort
from ddigraph.store.sort import external_sort

PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


def _runs(directory: Path) -> list[Path]:
    return sorted(directory.glob("ddigraph-sort-*"))


@settings(PROFILE, deadline=None)
@given(
    st.lists(st.tuples(st.integers(0, 20), st.integers(-(2**63), 2**63 - 1))),
    st.sampled_from([64, 400, 1 << 20]),
)
def test_the_result_is_sorted_and_stable(items: list[tuple[int, int]], limit: int) -> None:
    """Equal keys keep their input order, in memory and across spilled runs."""
    result = list(
        external_sort(items, key=lambda item: item[0], type_=tuple[int, int], memory_limit=limit)
    )

    assert result == sorted(items, key=lambda item: item[0])


def test_a_large_stream_spills_and_cleans_up(tmp_path: Path) -> None:
    items = [(n % 97, n) for n in range(5_000)]
    stream = external_sort(
        items,
        key=lambda item: item[0],
        type_=tuple[int, int],
        memory_limit=4_000,
        directory=tmp_path,
    )

    first = next(stream)
    folders = _runs(tmp_path)
    assert len(folders) == 1 and len(list(folders[0].iterdir())) > 1
    assert [first, *stream] == sorted(items, key=lambda item: item[0])
    assert _runs(tmp_path) == []


def test_closing_the_result_early_removes_the_runs(tmp_path: Path) -> None:
    stream = external_sort(
        list(range(2_000)),
        key=lambda item: -item,
        type_=int,
        memory_limit=1_000,
        directory=tmp_path,
    )

    assert next(stream) == 1_999
    assert _runs(tmp_path)
    stream.close()
    assert _runs(tmp_path) == []


def test_a_small_stream_never_touches_the_disk(tmp_path: Path) -> None:
    result = external_sort(
        [3, 1, 2], key=lambda item: item, type_=int, memory_limit=1 << 20, directory=tmp_path
    )

    assert list(result) == [1, 2, 3]
    assert list(tmp_path.iterdir()) == []


def test_ir_nodes_round_trip_through_a_run(tmp_path: Path) -> None:
    nodes = []
    for n in range(300):
        identity = urn.Scoped("d", f"v{n}")
        nodes.append(
            Node(
                urn.key(identity),
                "Variable",
                identity,
                {"name": f"V{n}"},
                Provenance("a.xml", "codebook", n),
            )
        )

    result = list(
        external_sort(
            nodes, key=lambda node: node.key, type_=Node, memory_limit=2_000, directory=tmp_path
        )
    )

    assert result == sorted(nodes, key=lambda node: node.key)


def test_the_limit_must_be_positive() -> None:
    with pytest.raises(ValueError, match="memory_limit must be positive"):
        list(external_sort([1], key=lambda item: item, type_=int, memory_limit=0))


@settings(PROFILE, deadline=None)
@given(st.lists(st.tuples(st.integers(0, 5), st.integers(0, 1000)), max_size=400))
def test_a_merge_in_passes_stays_sorted_and_stable(items: list[tuple[int, int]]) -> None:
    """With more runs than FAN_IN, the oldest are merged first, keeping equal keys in order."""
    original = sort.FAN_IN
    sort.FAN_IN = 2
    try:
        result = list(
            external_sort(items, key=lambda item: item[0], type_=tuple[int, int], memory_limit=400)
        )
    finally:
        sort.FAN_IN = original

    assert result == sorted(items, key=lambda item: item[0])


def test_a_merge_never_opens_more_than_fan_in_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Many small runs would otherwise exhaust the process's file handles."""
    monkeypatch.setattr(sort, "FAN_IN", 4)
    reader, open_now, most = sort._read, [0], [0]

    def counted(path: Path, decoder: Any) -> Iterator[Any]:
        open_now[0] += 1
        most[0] = max(most[0], open_now[0])
        try:
            yield from reader(path, decoder)
        finally:
            open_now[0] -= 1

    monkeypatch.setattr(sort, "_read", counted)
    items = list(range(3_000))

    result = list(
        external_sort(
            items, key=lambda item: -item, type_=int, memory_limit=600, directory=tmp_path
        )
    )

    assert result == sorted(items, reverse=True)
    assert most[0] == 4
    assert list(tmp_path.iterdir()) == []
