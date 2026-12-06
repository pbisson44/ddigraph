"""Shared checks that a lens keeps the laws in :mod:`ddigraph.lens`.

The lens tests (``tests/test_lens_*.py``) call these on every lens, so each
backend answers to one definition of PutGet, GetPut and Isolation. A
difference is reported as :func:`ddigraph.conform.diff` lists it.
"""

from __future__ import annotations

from collections.abc import Iterable

from ddigraph.conform import Canonical, canonical, diff
from ddigraph.ir.model import GraphChunk
from ddigraph.lens import Lens


def _same(expected: Canonical, actual: Canonical, what: str) -> None:
    differences = diff(expected, actual)
    shown = "\n".join(f"  {d.kind} {d.key}: {d.detail}" for d in differences[:20])
    assert not differences, f"{what}: {len(differences)} differences\n{shown}"


def assert_put_get(lens: Lens, chunks: Iterable[GraphChunk], dataset_id: str) -> Canonical:
    """Write a stream, read the dataset back, and check the two are equal.

    Args:
        lens: An empty lens, or one that holds no node of this stream.
        chunks: The stream, as a frontend yields it.
        dataset_id: The stream's dataset.

    Returns:
        The canonical form of the stream.
    """
    stream = list(chunks)
    lens.write(stream, dataset_id=dataset_id)
    expected = canonical(stream)
    _same(expected, canonical(lens.read(dataset_id=dataset_id)), "PutGet")
    return expected


def assert_get_put(lens: Lens, dataset_id: str) -> None:
    """Write back what a dataset reads as, and check nothing changed."""
    before = canonical(lens.read(dataset_id=dataset_id))
    lens.write(list(lens.read(dataset_id=dataset_id)), dataset_id=dataset_id)
    _same(before, canonical(lens.read(dataset_id=dataset_id)), "GetPut")


def assert_isolation(
    lens: Lens,
    first: tuple[str, Iterable[GraphChunk]],
    second: tuple[str, Iterable[GraphChunk]],
) -> None:
    """Write two datasets, purge the first, and check the second is as it was.

    Args:
        lens: An empty lens.
        first: The dataset to purge, and its stream.
        second: The dataset to keep, and its stream.
    """
    (first_id, first_chunks), (second_id, second_chunks) = first, second
    lens.write(list(first_chunks), dataset_id=first_id)
    lens.write(list(second_chunks), dataset_id=second_id)
    kept = canonical(lens.read(dataset_id=second_id))
    lens.purge(first_id)
    _same(kept, canonical(lens.read(dataset_id=second_id)), "Isolation")
    assert canonical(lens.read(dataset_id=first_id)).nodes == (), "the purged dataset reads back"
    _same(kept, canonical(lens.read()), "Isolation, whole graph")


__all__ = ["assert_get_put", "assert_isolation", "assert_put_get"]
