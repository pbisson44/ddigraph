"""Sort a stream that may not fit in memory.

:func:`external_sort` keeps items in memory until their encoded size passes
a budget, then writes them out as a sorted run, and at the end merges the
runs with :func:`heapq.merge`. A stream that fits in the budget is sorted
in memory and never touches the disk.

>>> list(external_sort([3, 1, 2], key=lambda item: item, type_=int, memory_limit=1 << 20))
[1, 2, 3]

The sort is stable: items with equal keys come out in the order they went
in, whether or not the stream spilled. Run files live in a temporary folder
that is removed when the result is exhausted or closed.
"""

from __future__ import annotations

import heapq
import shutil
import struct
import tempfile
from collections.abc import Callable, Generator, Iterable, Iterator
from pathlib import Path
from typing import Any, BinaryIO

import msgspec

#: The share of ``memory_limit`` the in-memory buffer may hold, as encoded
#: bytes: a Python object takes a few times its encoded size, and the rest
#: of the process needs room too.
BUFFER_SHARE = 4

#: What each buffered item costs beyond its encoded bytes.
ITEM_OVERHEAD = 64

#: The most run files a merge opens at once; past it, the oldest runs are
#: first merged into one, so the sort never runs out of file handles.
FAN_IN = 64

_LENGTH = struct.Struct("<I")


def external_sort[T](
    items: Iterable[T],
    *,
    key: Callable[[T], Any],
    type_: type[T] | Any,
    memory_limit: int,
    directory: Path | None = None,
) -> Generator[T, None, None]:
    """Yield ``items`` sorted by ``key``, spilling to disk past a memory budget.

    Args:
        items: The items, in any order. Each must encode with msgspec's
            MessagePack encoder and decode back as ``type_``.
        key: The sort key of an item.
        type_: The items' type, for decoding a spilled run, such as
            :class:`ddigraph.ir.model.Node` or ``tuple[str, int]``.
        memory_limit: The bytes the sort may use. The buffer holds about
            ``memory_limit // BUFFER_SHARE`` bytes of encoded items before
            it spills a run.
        directory: Where to make the temporary folder for runs; the
            system's temporary folder when None.

    Yields:
        The items, sorted by ``key``; equal keys keep their input order.

    Raises:
        ValueError: If ``memory_limit`` is not positive.
    """
    if memory_limit <= 0:
        raise ValueError(f"memory_limit must be positive, not {memory_limit}")
    budget = memory_limit // BUFFER_SHARE
    encoder = msgspec.msgpack.Encoder()
    buffer: list[T] = []
    used = 0
    folder: Path | None = None
    runs: list[Path] = []
    streams: list[Generator[T, None, None]] = []
    try:
        for item in items:
            buffer.append(item)
            used += len(encoder.encode(item)) + ITEM_OVERHEAD
            if used >= budget:
                if folder is None:
                    folder = Path(tempfile.mkdtemp(prefix="ddigraph-sort-", dir=directory))
                runs.append(_spill(sorted(buffer, key=key), folder / f"run-{len(runs):06d}"))
                buffer, used = [], 0
        buffer.sort(key=key)
        if not runs:
            yield from buffer
            return
        decoder = msgspec.msgpack.Decoder(type_)
        assert folder is not None  # a run was spilled, so the folder exists
        while len(runs) > FAN_IN:
            # Merge the oldest runs into one that takes their place, first,
            # so equal keys keep their input order.
            group = [_read(path, decoder) for path in runs[:FAN_IN]]
            try:
                merged = _spill(heapq.merge(*group, key=key), folder / f"merged-{len(runs):06d}")
            finally:
                for stream in group:
                    stream.close()
            for path in runs[:FAN_IN]:
                path.unlink()
            runs = [merged, *runs[FAN_IN:]]
        streams = [_read(path, decoder) for path in runs]
        yield from heapq.merge(*streams, iter(buffer), key=key)
    finally:
        # Close the run files first: Windows cannot remove a file that is open.
        for stream in streams:
            stream.close()
        if folder is not None:
            shutil.rmtree(folder, ignore_errors=True)


def _spill[T](items: Iterable[T], path: Path) -> Path:
    """Write sorted items to a run file, each as a length-prefixed MessagePack record."""
    encoder = msgspec.msgpack.Encoder()
    with path.open("wb") as handle:
        for item in items:
            blob = encoder.encode(item)
            handle.write(_LENGTH.pack(len(blob)))
            handle.write(blob)
    return path


def _read[T](path: Path, decoder: msgspec.msgpack.Decoder[T]) -> Generator[T, None, None]:
    """Yield the items of a run file in order."""
    with path.open("rb") as handle:
        yield from _records(handle, decoder)


def _records[T](handle: BinaryIO, decoder: msgspec.msgpack.Decoder[T]) -> Iterator[T]:
    while header := handle.read(_LENGTH.size):
        (length,) = _LENGTH.unpack(header)
        yield decoder.decode(handle.read(length))


__all__ = ["BUFFER_SHARE", "FAN_IN", "ITEM_OVERHEAD", "external_sort"]
