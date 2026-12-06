"""The store: each dataset's graph, kept on disk as numbered generations.

A :class:`Store` keeps, under its root folder:

* ``{dataset}/``, one folder per dataset. Its name is the dataset ID with
  every character but ``a-z``, ``0-9``, ``-`` and ``_`` percent-encoded, so
  no two IDs share a folder, even on a case-insensitive file system. A name
  longer than :data:`NAME_LIMIT` characters is cut, and ends in ``~`` and 32
  hex digits of the ID's SHA-256; the manifests hold the ID itself. On
  Windows without long paths, a whole path must still fit in 260
  characters, so a store's root there should be short.
* ``{dataset}/{n:06d}/``, one folder per generation, which holds
  ``nodes.seg``, ``relationships.seg`` and ``MANIFEST.json``.
* ``{dataset}/HEAD``, the current generation's number.
* ``{dataset}/LOCK``, the file a writer locks.

A generation is written once and never changed. Its segments hold the
nodes sorted by key and the relationships sorted by ``(start, type, end,
ordinal)``, an unordered edge before its ordered ones, with property names
sorted, so one stream always gives the same bytes. A segment is a sequence
of blocks: each is an 8-byte little-endian length, then a MessagePack array
of up to :data:`BLOCK_ROWS` rows, each a :class:`~ddigraph.ir.model.Node` or
:class:`~ddigraph.ir.model.Relationship` as msgspec encodes it. The manifest,
a :class:`Generation` in JSON, lists each block's first key and byte offset,
so a reader can seek.

The manifest also holds the generation's Merkle buckets
(:mod:`ddigraph.store.merkle`): the hashes of the 4,096 buckets its nodes
and relationships fall in by key prefix, written as the segments are, and
their root. Both segments are sorted by key, so each bucket is one run of
each, which a reader finds by the block index. A manifest written before
buckets has none; what needs them reads them from the segments, and never
writes to that generation.

A write is atomic. It writes the generation's folder and fsyncs each file
and the folder, then writes ``HEAD.tmp``, fsyncs it, replaces ``HEAD`` with
it and fsyncs the dataset's folder. A crash at any point leaves ``HEAD`` on
the last complete generation. A generation folder with no manifest, or one
``HEAD`` never named, is never read. A folder above ``HEAD``, left by a
killed write, goes on the next write or :meth:`Store.gc`; one at or below
``HEAD`` with no manifest, left by a stopped gc, goes on the next gc. A
numbered folder that holds a file a write does not make, or is a link, was
not made by the store: a write or gc that would remove it refuses instead,
before it removes any folder. The files a file browser leaves, such as
``.DS_Store``, do not count.

One process at a time writes or gcs a dataset: :meth:`Store.write` and
:meth:`Store.gc` hold the dataset's lock (:meth:`Store.lock`), the ``LOCK``
file locked with ``fcntl.flock`` (``msvcrt.locking`` on Windows), and a
second writer fails at once with a ValueError. The OS lets go of the lock
when the process holding it ends, even when it is killed, so a crash never
leaves a dataset locked. ``LOCK`` stays in the folder once made, even when
the dataset's first write is refused: removing it could let two writers
lock two files of one name.

:meth:`Store.diff_rows` streams the delta between two generations in the
order a database applies it, in the memory of a few blocks, reading only
the buckets whose hashes differ, and :meth:`Store.diff` lists it.
:meth:`Store.changes` gives the delta from a generation, or from nothing.
:meth:`Store.stubs` lists the nodes a dataset refers to but does not hold,
and the other datasets that hold each.

The transaction time of a generation is when it was written
(:attr:`Generation.created`, in UTC); :meth:`Store.as_of` finds the
generation that was current at a given time.
"""

from __future__ import annotations

import bisect
import contextlib
import hashlib
import itertools
import os
import re
import shutil
import struct
import sys
import threading
from collections.abc import Callable, Generator, Iterable, Iterator, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, BinaryIO, Literal, cast

import msgspec

from ddigraph import urn
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Relationship, Value
from ddigraph.schema._generated.model import MODEL_HASH
from ddigraph.store import merkle
from ddigraph.store.sort import external_sort

#: The most rows a segment block holds.
BLOCK_ROWS = 1000

#: The file in a dataset's folder that names its current generation.
HEAD = "HEAD"

#: The file in a dataset's folder that a writer locks.
LOCK = "LOCK"

#: The files of a generation's folder.
MANIFEST = "MANIFEST.json"
NODES = "nodes.seg"
RELATIONSHIPS = "relationships.seg"

#: The label of a stream's Dataset node.
_DATASET_LABEL = "Dataset"

#: Where a write keeps the stream's relationships until the nodes are written.
_STAGING = "relationships.staging"

#: The files a write makes in a generation's folder, beside its sorts' ``ddigraph-sort-*``.
_GENERATION_FILES = frozenset({MANIFEST, NODES, RELATIONSHIPS, _STAGING})

#: The files macOS Finder and Windows Explorer leave in a folder they show.
_BROWSER_FILES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})

#: Each block, and each staged relationship, is prefixed by its length.
_LENGTH = struct.Struct("<Q")

#: The longest name a dataset's folder gets.
NAME_LIMIT = 100

#: The characters a dataset folder's name keeps as they are.
_SAFE = frozenset("abcdefghijklmnopqrstuvwxyz0123456789-_")

#: Names Windows keeps for devices, which no folder may have.
_RESERVED = frozenset(
    {"con", "prn", "aux", "nul", *(f"{port}{n}" for port in ("com", "lpt") for n in range(10))}
)

#: A generation folder's name: its number, with at least six digits.
_NUMBERED = re.compile(r"[0-9]{6,}")

#: A relationship's identity: ``(start, type, end, ordinal)``.
type EdgeId = tuple[str, str, str, int | None]

#: The kind of a row :meth:`Store.diff_rows` yields.
type Change = Literal["removed_relationship", "removed", "added", "changed", "added_relationship"]

_encode = msgspec.msgpack.Encoder().encode
_node_blocks = msgspec.msgpack.Decoder(list[Node])
_relationship_blocks = msgspec.msgpack.Decoder(list[Relationship])
_raw_blocks = msgspec.msgpack.Decoder(list[msgspec.Raw])
_nodes = msgspec.msgpack.Decoder(Node)
_relationships = msgspec.msgpack.Decoder(Relationship)


class Block(msgspec.Struct, frozen=True):
    """Where one block of a segment starts.

    Attributes:
        first: The key of the block's first row: a node's key, or a
            relationship's ``(start, type, end, ordinal)``.
        offset: The byte offset of the block's length prefix.
    """

    first: str | EdgeId
    offset: int


class Segment(msgspec.Struct, frozen=True):
    """One segment file of a generation.

    Attributes:
        rows: The nodes or relationships it holds.
        sha256: The SHA-256 of the file, in hex.
        blocks: Its blocks, in order.
    """

    rows: int
    sha256: str
    blocks: tuple[Block, ...]


class Generation(msgspec.Struct, frozen=True):
    """A generation's manifest.

    Attributes:
        number: The generation's number, from 1.
        created: When it was written, in UTC: its transaction time.
        key_scheme: The node key scheme, :data:`ddigraph.urn.KEY_SCHEME`.
        dataset_id: The dataset.
        dataset_key: The key of the dataset's Dataset node.
        nodes: The nodes segment, ``nodes.seg``.
        relationships: The relationships segment, ``relationships.seg``.
        model_hash: The hash of the metamodel the generated tables of the
            ddigraph that wrote it come from
            (``ddigraph.schema._generated.model.MODEL_HASH``); empty in a
            manifest written before the field existed.
        buckets: The hash of each of the 4,096 Merkle buckets, in hex, in
            the order of :data:`ddigraph.store.merkle.PREFIXES`; empty in a
            manifest written before the field existed
            (:meth:`Store.buckets` reads them from the segments then).
        root: The root of ``buckets`` (:func:`ddigraph.store.merkle.root`);
            empty when ``buckets`` is.
    """

    number: int
    created: datetime
    key_scheme: str
    dataset_id: str
    dataset_key: str
    nodes: Segment
    relationships: Segment
    model_hash: str = ""
    buckets: tuple[str, ...] = ()
    root: str = ""


class Delta(msgspec.Struct):
    """How a newer generation differs from an older one.

    A relationship's identity is ``(start, type, end, ordinal)``, so a
    relationship is only added or removed: one whose identity both hold with
    a different resolution or properties is removed, then added.

    Attributes:
        added: Nodes only the newer one holds, by key.
        removed: Nodes only the older one holds, by key.
        changed: Nodes both hold with a different label, identity,
            properties, provenance or unresolved reason, as the newer one
            holds them, by key.
        added_relationships: Relationships the newer one holds and the older
            one does not, in ``(start, type, end, ordinal)`` order.
        removed_relationships: Relationships the older one holds and the
            newer one does not, in the same order.
    """

    added: list[Node] = msgspec.field(default_factory=list)
    removed: list[Node] = msgspec.field(default_factory=list)
    changed: list[Node] = msgspec.field(default_factory=list)
    added_relationships: list[Relationship] = msgspec.field(default_factory=list)
    removed_relationships: list[Relationship] = msgspec.field(default_factory=list)


class Stub(msgspec.Struct, frozen=True):
    """An open stub of a dataset: a node it refers to and does not hold.

    Attributes:
        key: The node's key.
        label: The label the reference gives it.
        identity: Its identity, in text form (:func:`ddigraph.urn.text`).
        reason: Why the reference did not resolve.
        held_by: The other datasets whose HEAD, or the generation
            :meth:`Store.stubs` was given, holds the node as a real node,
            sorted; a later load of any of them fills the stub.
    """

    key: str
    label: str
    identity: str
    reason: str
    held_by: tuple[str, ...] = ()


class Store:
    """Each dataset's graph, as numbered generations in a folder.

    Only :meth:`write`, :meth:`gc` and :meth:`lock` change the folder; every
    other method only reads it, and making a store creates nothing.

    Attributes:
        root: The folder the store keeps its datasets in.
    """

    def __init__(self, root: Path) -> None:
        """Open the store in ``root``, which need not exist yet.

        Args:
            root: The folder, such as ``Settings.store_dir``.
        """
        self.root = Path(root)
        # The datasets whose lock this store holds, each with the thread holding it.
        self._held: dict[str, int] = {}

    def write(self, dataset_id: str, chunks: Iterable[GraphChunk], *, memory_limit: int) -> int:
        """Write a stream as the dataset's next generation, and make it HEAD.

        The stream must follow the IR rules (:mod:`ddigraph.ir.model`) and
        hold the dataset's Dataset node. The write holds the dataset's lock
        (:meth:`lock`). Folders that ``HEAD`` never named, left by a crashed
        write, are removed first.

        Args:
            dataset_id: The dataset.
            chunks: The stream, as :func:`ddigraph.ir.parse` yields it.
            memory_limit: The bytes the sorts may use; past it they spill
                to the generation's folder.

        Returns:
            The new generation's number.

        Raises:
            ValueError: If ``dataset_id`` is empty, another process holds
                the dataset's lock, ``HEAD`` is damaged, a folder to remove
                was not made by the store, or the stream holds no Dataset
                node of ``dataset_id``, a Dataset node of another dataset,
                a node key or relationship identity twice, or a key or
                start that does not start with three lower-case hex digits
                (:func:`ddigraph.store.merkle.bucket`); or as the stream
                raises it. The generation's folder is then removed;
                the dataset's folder stays, with its ``LOCK`` file.
        """
        with self.lock(dataset_id):
            return self._write(dataset_id, chunks, memory_limit)

    def _write(self, dataset_id: str, chunks: Iterable[GraphChunk], memory_limit: int) -> int:
        """Write a generation, as :meth:`write` does, holding the dataset's lock."""
        folder = self._folder(dataset_id)
        _fsync_folder(self.root)
        head = self.head(dataset_id)
        _remove(
            [folder / _name(number) for number in _numbers(folder) if head is None or number > head]
        )
        number = (head or 0) + 1
        target = folder / _name(number)
        target.mkdir()
        try:
            dataset_key = urn.key(urn.Scoped(dataset_id, DATASET_LOCAL_ID))
            buckets = merkle.digests()
            with (target / _STAGING).open("wb") as staging:
                nodes = _write_segment(
                    target / NODES,
                    external_sort(
                        _split(chunks, staging, dataset_id, dataset_key),
                        key=_node_key,
                        type_=Node,
                        memory_limit=memory_limit,
                        directory=target,
                    ),
                    _node_key,
                    buckets,
                    _node_key,
                )
            staged = _staged(target / _STAGING)
            try:
                relationships = _write_segment(
                    target / RELATIONSHIPS,
                    external_sort(
                        staged,
                        key=_edge_order,
                        type_=Relationship,
                        memory_limit=memory_limit,
                        directory=target,
                    ),
                    _edge_id,
                    buckets,
                    _edge_start,
                )
            finally:
                staged.close()
            (target / _STAGING).unlink()
            created = datetime.now(UTC)
            if head is not None:
                # Each generation is created after the last, even on a clock
                # that ticks every 15.6 ms, so as_of tells them all apart.
                last = self._manifest(dataset_id, head).created
                created = max(created, last + timedelta(microseconds=1))
            hashes = tuple(digest.hexdigest() for digest in buckets)
            generation = Generation(
                number=number,
                created=created,
                key_scheme=urn.KEY_SCHEME,
                dataset_id=dataset_id,
                dataset_key=dataset_key,
                nodes=nodes,
                relationships=relationships,
                model_hash=MODEL_HASH,
                buckets=hashes,
                root=merkle.root(hashes),
            )
            manifest = msgspec.json.format(msgspec.json.encode(generation)) + b"\n"
            _write_file(target / MANIFEST, manifest)
            _fsync_folder(target)
        except BaseException:
            with contextlib.suppress(OSError):
                _remove([target])
            raise
        _write_file(folder / f"{HEAD}.tmp", f"{number}\n".encode())
        os.replace(folder / f"{HEAD}.tmp", folder / HEAD)
        _fsync_folder(folder)
        return number

    def read(self, dataset_id: str, generation: int | None = None) -> Iterator[GraphChunk]:
        """Stream a generation in IR order.

        The first chunk is the Dataset node alone. Then come the other
        nodes, sorted by key, then the relationships, sorted by identity,
        each chunk at most :data:`BLOCK_ROWS` of them, so every node comes
        before the relationships that use it.

        Args:
            dataset_id: The dataset.
            generation: The generation's number; None reads HEAD.

        Returns:
            The chunks. Once a segment is read to its end, it raises
            ValueError if the file does not match its manifest.

        Raises:
            ValueError: If the dataset has no such generation.
        """
        return self._chunks(self._manifest(dataset_id, generation))

    def diff(self, dataset_id: str, old: int, new: int) -> Delta:
        """List how generation ``new`` differs from generation ``old``.

        The lists hold every row :meth:`diff_rows` yields, so a large change
        is held in memory; :meth:`diff_rows` streams it instead.

        Args:
            dataset_id: The dataset.
            old: The older generation's number.
            new: The newer generation's number.

        Returns:
            The rows that differ; empty when the two hold the same graph.

        Raises:
            ValueError: If the dataset has no such generation, or a
                segment does not match its manifest.
        """
        delta = Delta()
        lists: dict[Change, list[Any]] = {
            "removed_relationship": delta.removed_relationships,
            "removed": delta.removed,
            "added": delta.added,
            "changed": delta.changed,
            "added_relationship": delta.added_relationships,
        }
        for change, row in self.diff_rows(dataset_id, old, new):
            lists[change].append(row)
        return delta

    def diff_rows(
        self, dataset_id: str, old: int, new: int
    ) -> Iterator[tuple[Change, Node | Relationship]]:
        """Stream how generation ``new`` differs from generation ``old``, row by row.

        The rows come in the order a database applies them: the removed
        relationships, the removed nodes, the added and changed nodes, then
        the added relationships, each kind in key order. A row of each kind
        is yielded as the segments are merged, so memory does not grow with
        the change. A ``changed`` node is the newer one, and a relationship
        whose resolution or properties changed is removed, then added.

        Only the buckets whose hashes differ are read, each one seeking to
        its first block, and each is checked against its hash before the
        first row is yielded. When either generation was written before
        buckets, the whole segments are merged instead, each read twice.

        Args:
            dataset_id: The dataset.
            old: The older generation's number.
            new: The newer generation's number.

        Returns:
            The rows, each with its kind. It raises ValueError, before the
            first row, if a bucket it reads does not match its hash; when
            it merges whole segments, once a segment is read to its end, if
            the file does not match its manifest.

        Raises:
            ValueError: If the dataset has no such generation.
        """
        before, after = self._manifest(dataset_id, old), self._manifest(dataset_id, new)
        if not (before.buckets and after.buckets):
            return self._merged_rows(before, after)
        pairs = zip(merkle.PREFIXES, before.buckets, after.buckets, strict=True)
        return self._merkle_rows(
            before, after, [prefix for prefix, was, now in pairs if was != now]
        )

    def changes(
        self, dataset_id: str, since: int, to: int | None = None
    ) -> Iterator[tuple[Change, Node | Relationship]]:
        """Stream the delta from generation ``since`` to generation ``to``.

        Args:
            dataset_id: The dataset.
            since: The generation a consumer holds; 0 when it holds none.
            to: The generation it wants; None for HEAD.

        Returns:
            The rows of :meth:`diff_rows`; with ``since`` 0, the whole of
            generation ``to`` as ``added`` nodes, the Dataset node first,
            then ``added_relationship`` rows.

        Raises:
            ValueError: If the dataset has no such generation.
        """
        if since == 0:
            return _added(self.read(dataset_id, to))
        return self.diff_rows(dataset_id, since, self._manifest(dataset_id, to).number)

    def manifest(self, dataset_id: str, generation: int | None = None) -> Generation:
        """Return a complete generation's manifest.

        Args:
            dataset_id: The dataset.
            generation: The generation's number; None for HEAD.

        Raises:
            ValueError: If the dataset has no such generation.
        """
        return self._manifest(dataset_id, generation)

    def buckets(self, dataset_id: str, generation: int | None = None) -> tuple[str, ...]:
        """Return the hashes of a generation's 4,096 Merkle buckets.

        A generation written before buckets has none in its manifest; they
        are then read from its segments, in one pass that checks each file
        against its manifest.

        Args:
            dataset_id: The dataset.
            generation: The generation's number; None for HEAD.

        Returns:
            The hashes, in hex, in the order of
            :data:`ddigraph.store.merkle.PREFIXES`.

        Raises:
            ValueError: If the dataset has no such generation, or a segment
                it reads does not match its manifest.
        """
        return self._hashes(self._manifest(dataset_id, generation))

    def bucket_nodes(
        self, dataset_id: str, prefixes: Sequence[str], generation: int | None = None
    ) -> Iterator[Node]:
        """Stream the nodes of some of a generation's buckets, by key.

        Each bucket is found by the manifest's block index, so only the
        blocks that hold those buckets are read. The rows are not checked:
        :meth:`check_buckets` checks them.

        Args:
            dataset_id: The dataset.
            prefixes: The buckets' key prefixes, sorted.
            generation: The generation's number; None for HEAD.

        Raises:
            ValueError: If the dataset has no such generation, or a block
                is cut short or does not decode.
        """
        return _rows(self._node_rows(self._manifest(dataset_id, generation), prefixes))

    def bucket_relationships(
        self, dataset_id: str, prefixes: Sequence[str], generation: int | None = None
    ) -> Iterator[Relationship]:
        """Stream the relationships of some of a generation's buckets, by identity.

        As :meth:`bucket_nodes`, for the relationships whose start is in
        those buckets.
        """
        found = self._manifest(dataset_id, generation)
        return _rows(self._relationship_rows(found, prefixes))

    def check_buckets(
        self, dataset_id: str, prefixes: Sequence[str], generation: int | None = None
    ) -> None:
        """Check some of a generation's buckets against their hashes.

        Args:
            dataset_id: The dataset.
            prefixes: The buckets' key prefixes, sorted.
            generation: The generation's number; None for HEAD.

        Raises:
            ValueError: If the dataset has no such generation, or a bucket
                does not match its hash: the store is damaged.
        """
        self._check(self._manifest(dataset_id, generation), prefixes)

    def stubs(self, dataset_id: str, generations: Mapping[str, int] | None = None) -> list[Stub]:
        """List the open stubs of a dataset's HEAD, and the datasets that hold each.

        A stub is a node the dataset refers to and does not hold. Each other
        dataset's HEAD, or the generation ``generations`` names, is searched
        for the stubs' keys by its block index, so only the blocks that may
        hold one are read.

        Args:
            dataset_id: The dataset.
            generations: The other datasets to search, each with the number
                of the generation to search instead of its HEAD, such as the
                one a database holds; None searches every other dataset's
                HEAD.

        Returns:
            The stubs, by key.

        Raises:
            ValueError: If the dataset has no HEAD, a generation to search
                is not in the store, or a segment or manifest it reads is
                damaged.
        """
        head = self._manifest(dataset_id, None)
        found = [node for node in self._nodes(head) if node.unresolved is not None]
        keys = [node.key for node in found]
        holders: dict[str, list[str]] = {}
        searched: Mapping[str, int | None] = (
            dict.fromkeys(self.datasets()) if generations is None else generations
        )
        for other, number in sorted(searched.items()):
            if other == dataset_id:
                continue
            held = self._manifest(other, number)
            for node in _find_nodes(self._path(held, NODES), held.nodes, keys):
                if node.unresolved is None:
                    holders.setdefault(node.key, []).append(other)
        return [
            Stub(
                node.key,
                node.label,
                urn.text(node.identity),
                cast(str, node.unresolved),
                tuple(holders.get(node.key, ())),
            )
            for node in found
        ]

    def _merged_rows(
        self, before: Generation, after: Generation
    ) -> Iterator[tuple[Change, Node | Relationship]]:
        """Return the rows :meth:`diff_rows` describes, merging the whole segments."""
        return merge_delta(
            lambda: (self._nodes(before), self._nodes(after)),
            lambda: (self._relationships(before), self._relationships(after)),
        )

    def _merkle_rows(
        self, before: Generation, after: Generation, prefixes: list[str]
    ) -> Iterator[tuple[Change, Node | Relationship]]:
        """Yield the rows :meth:`diff_rows` describes, reading only some buckets.

        Raises:
            ValueError: Before the first row, if a bucket does not match its hash.
        """
        self._check(before, prefixes)
        self._check(after, prefixes)
        yield from merge_delta(
            lambda: (
                _rows(self._node_rows(before, prefixes)),
                _rows(self._node_rows(after, prefixes)),
            ),
            lambda: (
                _rows(self._relationship_rows(before, prefixes)),
                _rows(self._relationship_rows(after, prefixes)),
            ),
        )

    def generations(self, dataset_id: str) -> list[Generation]:
        """Return the dataset's complete generations, oldest first.

        A generation is complete when it has a manifest and ``HEAD`` named
        it: its number is HEAD's or lower.

        Args:
            dataset_id: The dataset.

        Returns:
            Their manifests; empty for a dataset the store does not hold.
        """
        head = self.head(dataset_id)
        folder = self._folder(dataset_id)
        manifests = [
            folder / _name(number) / MANIFEST
            for number in _numbers(folder)
            if head is not None and number <= head
        ]
        return [_load_manifest(manifest) for manifest in manifests if manifest.is_file()]

    def head(self, dataset_id: str) -> int | None:
        """Return the number of the dataset's current generation.

        Args:
            dataset_id: The dataset.

        Returns:
            The number ``HEAD`` holds; None when the dataset has none.

        Raises:
            ValueError: If ``HEAD`` holds anything but a whole number of 1
                or more, which the store never writes: the store is damaged.
        """
        return _head(self._folder(dataset_id))

    def as_of(self, dataset_id: str, when: datetime) -> int | None:
        """Return the generation that was current at a time.

        Args:
            dataset_id: The dataset.
            when: The time; a naive one is taken as UTC.

        Returns:
            The newest complete generation created at or before ``when``;
            None when there is none.
        """
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        found = None
        for generation in self.generations(dataset_id):
            if generation.created <= when:
                found = generation.number
        return found

    def datasets(self) -> list[str]:
        """Return the IDs of the datasets that have a HEAD, sorted.

        Each ID comes from its HEAD's manifest, since a cut folder name does
        not hold the whole ID. A folder with no numbered generation folder,
        such as ``.git``, is no dataset's, whatever its HEAD holds.

        Raises:
            ValueError: If a dataset's HEAD holds no generation number, names
                no manifest, or its manifest does not decode: the store is
                damaged.
        """
        if not self.root.is_dir():
            return []
        found = []
        for entry in self.root.iterdir():
            if not (entry / HEAD).is_file() or not _numbers(entry):
                continue
            manifest = entry / _name(cast(int, _head(entry))) / MANIFEST
            if not manifest.is_file():
                raise ValueError(f"{entry / HEAD} names no manifest: the store is damaged")
            found.append(_load_manifest(manifest).dataset_id)
        return sorted(found)

    def gc(self, dataset_id: str, *, keep: int) -> list[int]:
        """Remove all but the newest ``keep`` complete generations, and never HEAD.

        Folders that are not complete generations, left by a killed write or
        a stopped gc, go too.

        It holds the dataset's lock (:meth:`lock`), so it never runs during
        a write or a ``ddigraph load --store`` of the dataset.

        Args:
            dataset_id: The dataset.
            keep: How many complete generations to keep; HEAD is kept even
                when it is 0.

        Returns:
            The numbers of the folders removed, in order.

        Raises:
            ValueError: If ``keep`` is negative, another process holds
                the dataset's lock, ``HEAD`` is damaged, or a folder to
                remove was not made by the store; then no folder is removed.
        """
        if keep < 0:
            raise ValueError(f"keep must be 0 or more, not {keep}")
        if not self._folder(dataset_id).is_dir():
            return []
        with self.lock(dataset_id):
            return self._gc(dataset_id, keep)

    def _gc(self, dataset_id: str, keep: int) -> list[int]:
        """Remove generations, as :meth:`gc` does, holding the dataset's lock."""
        folder = self._folder(dataset_id)
        complete = [generation.number for generation in self.generations(dataset_id)]
        kept = set(complete[max(0, len(complete) - keep) :] if keep else ())
        head = self.head(dataset_id)
        if head is not None:
            kept.add(head)
        removed = [number for number in _numbers(folder) if number not in kept]
        _remove([folder / _name(number) for number in removed])
        if removed:
            _fsync_folder(folder)
        return removed

    @contextlib.contextmanager
    def lock(self, dataset_id: str) -> Iterator[None]:
        """Hold the dataset's lock for the block, so no other process writes or gcs it.

        The lock is the dataset folder's ``LOCK`` file, made if need be,
        locked with ``fcntl.flock`` (``msvcrt.locking`` on Windows). The OS
        lets go of it when this process ends, even when it is killed.
        :meth:`write` and :meth:`gc` take it themselves; inside the block,
        this thread can call them on this store, so a caller can hold the
        lock across several steps.

        Args:
            dataset_id: The dataset.

        Yields:
            Nothing; the lock is held until the block ends.

        Raises:
            ValueError: If ``dataset_id`` is empty, or another process,
                store or thread holds the lock: it does not wait.
        """
        me = threading.get_ident()
        if self._held.get(dataset_id) == me:
            yield
            return
        folder = self._folder(dataset_id)
        folder.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(folder / LOCK, os.O_RDWR | os.O_CREAT, 0o666)
        try:
            try:
                _lock(descriptor)
            except OSError as exc:
                raise ValueError(
                    f"Another process is writing dataset {dataset_id!r} of the store in "
                    f"{self.root}: it holds {folder / LOCK}. Try again once it ends."
                ) from exc
            self._held[dataset_id] = me
            try:
                yield
            finally:
                del self._held[dataset_id]
                _unlock(descriptor)
        finally:
            os.close(descriptor)

    def _folder(self, dataset_id: str) -> Path:
        """Return a dataset's folder.

        Raises:
            ValueError: If ``dataset_id`` is empty.
        """
        if not dataset_id:
            raise ValueError("dataset_id must be a non-empty string")
        return self.root / _folder_name(dataset_id)

    def _manifest(self, dataset_id: str, number: int | None) -> Generation:
        """Return a complete generation's manifest; HEAD's when ``number`` is None.

        Raises:
            ValueError: If the dataset has no such complete generation.
        """
        head = self.head(dataset_id)
        wanted = head if number is None else number
        if head is not None and wanted is not None and 0 < wanted <= head:
            path = self._folder(dataset_id) / _name(wanted) / MANIFEST
            if path.is_file():
                return _load_manifest(path)
        which = "HEAD" if number is None else number
        raise ValueError(f"The store has no generation {which} of dataset {dataset_id!r}")

    def _path(self, generation: Generation, segment: str) -> Path:
        """Return the path of one of a generation's segments."""
        return self._folder(generation.dataset_id) / _name(generation.number) / segment

    def _nodes(self, generation: Generation) -> Iterator[Node]:
        """Yield a generation's nodes, sorted by key."""
        for block in _blocks(self._path(generation, NODES), generation.nodes, _node_blocks):
            yield from block

    def _relationships(self, generation: Generation) -> Iterator[Relationship]:
        """Yield a generation's relationships, sorted by identity."""
        path = self._path(generation, RELATIONSHIPS)
        for block in _blocks(path, generation.relationships, _relationship_blocks):
            yield from block

    def _node_rows(
        self, generation: Generation, prefixes: Sequence[str]
    ) -> Iterator[tuple[str, Node, msgspec.Raw]]:
        """Yield the nodes of some buckets, each with its bucket and its bytes."""
        path = self._path(generation, NODES)
        return _bucket_rows(path, generation.nodes, _node_blocks, _node_key, prefixes)

    def _relationship_rows(
        self, generation: Generation, prefixes: Sequence[str]
    ) -> Iterator[tuple[str, Relationship, msgspec.Raw]]:
        """Yield the relationships of some buckets, each with its bucket and its bytes."""
        path = self._path(generation, RELATIONSHIPS)
        return _bucket_rows(
            path, generation.relationships, _relationship_blocks, _edge_start, prefixes
        )

    def _hashes(self, generation: Generation) -> tuple[str, ...]:
        """Return a generation's bucket hashes: its manifest's, or read from its segments."""
        if generation.buckets:
            return generation.buckets
        found = merkle.digests()
        nodes = self._path(generation, NODES)
        for block in _blocks(nodes, generation.nodes, _raw_blocks):
            for raw in block:
                merkle.add(found, _decode(_nodes, raw, nodes).key, bytes(raw))
        relationships = self._path(generation, RELATIONSHIPS)
        for block in _blocks(relationships, generation.relationships, _raw_blocks):
            for raw in block:
                merkle.add(found, _decode(_relationships, raw, relationships).start, bytes(raw))
        return tuple(digest.hexdigest() for digest in found)

    def _check(self, generation: Generation, prefixes: Sequence[str]) -> None:
        """Check some of a generation's buckets against their hashes.

        Raises:
            ValueError: If a bucket does not match its hash.
        """
        hashes = self._hashes(generation)
        found = {prefix: hashlib.sha256() for prefix in prefixes}
        rows = itertools.chain(
            self._node_rows(generation, prefixes), self._relationship_rows(generation, prefixes)
        )
        for prefix, _row, raw in rows:
            found[prefix].update(_LENGTH.pack(len(raw)))
            found[prefix].update(raw)
        for prefix, digest in found.items():
            if digest.hexdigest() != hashes[merkle.bucket(prefix)]:
                folder = self._folder(generation.dataset_id) / _name(generation.number)
                raise ValueError(
                    f"Bucket {prefix} of {folder} does not match its manifest: the store is damaged"
                )

    def _chunks(self, generation: Generation) -> Iterator[GraphChunk]:
        """Yield a generation's chunks, as :meth:`read` describes them."""
        nodes = self._path(generation, NODES)
        yield GraphChunk(nodes=[_find_node(nodes, generation.nodes, generation.dataset_key)])
        for block in _blocks(nodes, generation.nodes, _node_blocks):
            rest = [node for node in block if node.key != generation.dataset_key]
            if rest:
                yield GraphChunk(nodes=rest)
        path = self._path(generation, RELATIONSHIPS)
        for edges in _blocks(path, generation.relationships, _relationship_blocks):
            yield GraphChunk(relationships=edges)


def _folder_name(dataset_id: str) -> str:
    """Return a dataset's folder name: its ID with every unsafe character percent-encoded.

    Upper-case letters are encoded too, so two IDs never share a folder on a
    case-insensitive file system, and so is the first character of a name
    Windows keeps for a device. A name longer than :data:`NAME_LIMIT` is cut
    to fit, and ends in ``~``, which no uncut name holds, and 32 hex digits
    of the ID's SHA-256.
    """
    name = "".join(
        char if char in _SAFE else "".join(f"%{byte:02X}" for byte in char.encode())
        for char in dataset_id
    )
    if name in _RESERVED:
        name = f"%{ord(name[0]):02X}{name[1:]}"
    if len(name) > NAME_LIMIT:
        digest = hashlib.sha256(dataset_id.encode()).hexdigest()[:32]
        name = f"{name[: NAME_LIMIT - 33]}~{digest}"
    return name


def _name(number: int) -> str:
    """Return a generation folder's name."""
    return f"{number:06d}"


def _numbers(folder: Path) -> list[int]:
    """Return the numbers of a dataset's generation folders, sorted; complete or not."""
    if not folder.is_dir():
        return []
    return sorted(
        int(entry.name)
        for entry in folder.iterdir()
        if _NUMBERED.fullmatch(entry.name) and entry.name == _name(int(entry.name))
    )


def _remove(folders: list[Path]) -> None:
    """Remove generation folders, each manifest first, so a crash leaves them incomplete.

    Raises:
        ValueError: If a folder is a link, or holds what neither a write nor
            a file browser makes there, so the store did not make it; no
            folder is removed.
    """
    for folder in folders:
        if (
            folder.is_symlink()
            or not folder.is_dir()
            or any(
                entry.name not in _GENERATION_FILES | _BROWSER_FILES
                and not entry.name.startswith("ddigraph-sort-")
                for entry in folder.iterdir()
            )
        ):
            raise ValueError(
                f"{folder} was not made by the store, so it is not removed: "
                f"move it out of {folder.parent}"
            )
    for folder in folders:
        (folder / MANIFEST).unlink(missing_ok=True)
        shutil.rmtree(folder)


def _head(folder: Path) -> int | None:
    """Return the number a dataset folder's ``HEAD`` holds; None when it has none.

    Raises:
        ValueError: If ``HEAD`` holds anything but a whole number of 1 or more.
    """
    path = folder / HEAD
    try:
        text = path.read_bytes().strip()
    except FileNotFoundError:
        return None
    if not text.isdigit() or int(text) < 1:
        raise ValueError(f"{path} holds no generation number: the store is damaged")
    return int(text)


def _load_manifest(path: Path) -> Generation:
    """Read a generation's manifest.

    Raises:
        ValueError: If it does not decode: the store is damaged.
    """
    try:
        generation = msgspec.json.decode(path.read_bytes(), type=Generation)
    except (msgspec.DecodeError, UnicodeDecodeError) as error:
        raise ValueError(f"{path} is no manifest: the store is damaged") from error
    if len(generation.buckets) not in (0, merkle.BUCKETS):
        raise ValueError(f"{path} is no manifest: the store is damaged")
    return generation


def _sorted(properties: dict[str, Value]) -> dict[str, Value]:
    """Return the properties with their names in sorted order."""
    return dict(sorted(properties.items()))


def _node_key(node: Node) -> str:
    return node.key


def _edge_id(rel: Relationship) -> EdgeId:
    return (rel.start, rel.type, rel.end, rel.ordinal)


def _edge_start(rel: Relationship) -> str:
    return rel.start


def _edge_order(rel: Relationship) -> tuple[str, str, str, bool, int]:
    """Sort key for relationships: an unordered edge before its ordered ones."""
    return (rel.start, rel.type, rel.end, rel.ordinal is not None, rel.ordinal or 0)


def _split(
    chunks: Iterable[GraphChunk], staging: BinaryIO, dataset_id: str, dataset_key: str
) -> Iterator[Node]:
    """Yield a stream's nodes, and write its relationships to ``staging``.

    Raises:
        ValueError: If a Dataset node is not the dataset's, or the stream
            holds none.
    """
    found = False
    for chunk in chunks:
        for node in chunk.nodes:
            if (node.label == _DATASET_LABEL) != (node.key == dataset_key):
                raise ValueError(
                    f"{node.label} {node.key}: the only Dataset node a generation of "
                    f"{dataset_id!r} holds is that dataset's, {dataset_key}"
                )
            found = found or node.key == dataset_key
            yield msgspec.structs.replace(node, properties=_sorted(node.properties))
        for rel in chunk.relationships:
            blob = _encode(msgspec.structs.replace(rel, properties=_sorted(rel.properties)))
            staging.write(_LENGTH.pack(len(blob)))
            staging.write(blob)
    if not found:
        raise ValueError(f"The stream holds no Dataset node of {dataset_id!r}")


def _staged(path: Path) -> Generator[Relationship]:
    """Yield the relationships :func:`_split` staged."""
    with path.open("rb") as handle:
        size = os.fstat(handle.fileno()).st_size
        while (data := _frame(handle, size, path)) is not None:
            yield _relationships.decode(data)


def _write_segment[T: (Node, Relationship)](
    path: Path,
    rows: Generator[T],
    key: Callable[[T], Any],
    buckets: list[Any],
    start: Callable[[T], str],
) -> Segment:
    """Write sorted rows as a segment of blocks, fsync it, and describe it.

    Each row's bytes are added to the digest of its bucket in ``buckets``
    (:func:`ddigraph.store.merkle.add`), by ``start``: a node's key, or a
    relationship's start. ``rows`` is closed before this returns or raises,
    so a sort's run files are closed and removed before the caller removes
    the folder they are in.

    Raises:
        ValueError: If two rows have the same key, or a row's ``start`` is
            no node key.
    """
    digest = hashlib.sha256()
    blocks: list[Block] = []
    block: list[msgspec.Raw] = []
    count = offset = 0
    previous: Any = None
    with path.open("wb") as handle, contextlib.closing(rows):
        for row in rows:
            at = key(row)
            if at == previous:
                raise ValueError(f"The stream holds {at} twice")
            if not block:
                blocks.append(Block(first=at, offset=offset))
            previous = at
            data = _encode(row)
            merkle.add(buckets, start(row), data)
            block.append(msgspec.Raw(data))
            count += 1
            if len(block) == BLOCK_ROWS:
                offset += _write_block(handle, block, digest)
                block = []
        if block:
            _write_block(handle, block, digest)
        handle.flush()
        os.fsync(handle.fileno())
    return Segment(rows=count, sha256=digest.hexdigest(), blocks=tuple(blocks))


def _write_block(handle: BinaryIO, block: list[msgspec.Raw], digest: Any) -> int:
    """Write one block with its length prefix; return the bytes written."""
    data = _encode(block)
    framed = _LENGTH.pack(len(data)) + data
    handle.write(framed)
    digest.update(framed)
    return len(framed)


def _blocks[T](
    path: Path, segment: Segment, decoder: msgspec.msgpack.Decoder[list[T]]
) -> Iterator[list[T]]:
    """Yield a segment's blocks, then check the file against its manifest.

    Raises:
        ValueError: If the file is cut short or a block does not decode;
            once the file is read, if its SHA-256 or row count is not the
            manifest's.
    """
    digest = hashlib.sha256()
    rows = 0
    with path.open("rb") as handle:
        size = os.fstat(handle.fileno()).st_size
        while (data := _frame(handle, size, path)) is not None:
            digest.update(_LENGTH.pack(len(data)) + data)
            block = _decode(decoder, data, path)
            rows += len(block)
            yield block
    if digest.hexdigest() != segment.sha256 or rows != segment.rows:
        raise ValueError(f"{path} does not match its manifest: the store is damaged")


def _decode[T](decoder: msgspec.msgpack.Decoder[T], data: bytes, path: Path) -> T:
    """Decode a segment's block.

    Raises:
        ValueError: If the block does not decode: the store is damaged.
    """
    try:
        return decoder.decode(data)
    except (msgspec.DecodeError, UnicodeDecodeError) as error:
        raise ValueError(f"{path} does not match its manifest: the store is damaged") from error


def _frame(handle: BinaryIO, size: int, path: Path) -> bytes | None:
    """Read the length-prefixed frame at the handle's position.

    Args:
        handle: The open file.
        size: The file's size, in bytes.
        path: The file, for the error message.

    Returns:
        The frame's bytes; None at the end of the file.

    Raises:
        ValueError: If the file ends inside the frame.
    """
    header = handle.read(_LENGTH.size)
    if not header:
        return None
    if len(header) < _LENGTH.size or _LENGTH.unpack(header)[0] > size - handle.tell():
        raise ValueError(f"{path} is cut short: the store is damaged")
    return handle.read(_LENGTH.unpack(header)[0])


def _find_node(path: Path, segment: Segment, key: str) -> Node:
    """Read one node, seeking to its block by the manifest's index.

    Raises:
        ValueError: If the segment has no node with that key.
    """
    for node in _find_nodes(path, segment, [key]):
        return node
    raise ValueError(f"{path} has no node {key}: the store is damaged")


def _find_nodes(path: Path, segment: Segment, keys: Iterable[str]) -> Iterator[Node]:
    """Yield the nodes a nodes segment holds of some keys, reading only the blocks that may.

    Each key's block is found by the manifest's index, and each block is
    read once, so memory holds one block and the keys.

    Raises:
        ValueError: If a block it reads is cut short or does not decode.
    """
    wanted = set(keys)
    firsts = [cast(str, block.first) for block in segment.blocks]
    blocks = sorted({bisect.bisect_right(firsts, key) - 1 for key in wanted} - {-1})
    if not blocks:
        return
    with path.open("rb") as handle:
        size = os.fstat(handle.fileno()).st_size
        for at in blocks:
            handle.seek(segment.blocks[at].offset)
            data = _frame(handle, size, path)
            for node in _decode(_node_blocks, data, path) if data is not None else ():
                if node.key in wanted:
                    yield node


def _bucket_rows[T](
    path: Path,
    segment: Segment,
    decoder: msgspec.msgpack.Decoder[list[T]],
    start: Callable[[T], str],
    prefixes: Sequence[str],
) -> Iterator[tuple[str, T, msgspec.Raw]]:
    """Yield a segment's rows of some buckets, each with its bucket and its bytes.

    The segment is sorted by ``start``, so a bucket is a run of rows. The
    manifest's index finds the block a bucket starts in, so the blocks
    before it are never read, and a block is read once however many of its
    buckets are wanted.

    Args:
        path: The segment file.
        segment: Its manifest entry.
        decoder: Decodes one of its blocks.
        start: A row's node key, or its start.
        prefixes: The buckets' key prefixes, sorted.

    Raises:
        ValueError: If a block it reads is cut short or does not decode.
    """
    if not segment.blocks:
        return
    firsts = [
        block.first if isinstance(block.first, str) else block.first[0] for block in segment.blocks
    ]
    loaded, at = -1, 0
    rows: list[T] = []
    raws: list[msgspec.Raw] = []
    with path.open("rb") as handle:
        size = os.fstat(handle.fileno()).st_size
        for prefix in prefixes:
            # The last block that starts before the bucket may hold its first rows.
            first = max(bisect.bisect_left(firsts, prefix) - 1, 0)
            if first > loaded:
                loaded, at, rows = first - 1, 0, []
            while True:
                if at == len(rows):
                    if loaded + 1 == len(segment.blocks):
                        break
                    loaded, at = loaded + 1, 0
                    handle.seek(segment.blocks[loaded].offset)
                    data = _frame(handle, size, path)
                    if data is None:
                        raise ValueError(f"{path} is cut short: the store is damaged")
                    rows, raws = _decode(decoder, data, path), _decode(_raw_blocks, data, path)
                    continue
                found = start(rows[at])[:3]
                if found > prefix:
                    break
                if found == prefix:
                    yield prefix, rows[at], raws[at]
                at += 1


def _rows[T](found: Iterator[tuple[str, T, msgspec.Raw]]) -> Iterator[T]:
    """Yield the rows of :func:`_bucket_rows` alone."""
    return (row for _prefix, row, _raw in found)


def _added(chunks: Iterator[GraphChunk]) -> Iterator[tuple[Change, Node | Relationship]]:
    """Yield a whole generation as the rows of a delta from nothing: all added."""
    for chunk in chunks:
        for node in chunk.nodes:
            yield "added", node
        for rel in chunk.relationships:
            yield "added_relationship", rel


def merge_delta(
    nodes: Callable[[], tuple[Iterator[Node], Iterator[Node]]],
    relationships: Callable[[], tuple[Iterator[Relationship], Iterator[Relationship]]],
) -> Iterator[tuple[Change, Node | Relationship]]:
    """Merge two graphs' rows into the delta from the first to the second.

    The rows come as :meth:`Store.diff_rows` gives them: the removed
    relationships, the removed nodes, the added and changed nodes, then the
    added relationships, each kind in key order. A row is the same in both
    when its bytes are.

    Args:
        nodes: Returns fresh iterators of the old and the new graph's
            nodes, each sorted by key; it is called twice.
        relationships: The same for their relationships, each sorted by
            identity, an unordered edge before its ordered ones.

    Yields:
        The rows, each with its kind.
    """
    for was, now in _pairs(*relationships(), _edge_order):
        if was is not None and not _same(was, now):
            yield "removed_relationship", was
    for was_node, now_node in _pairs(*nodes(), _node_key):
        if now_node is None:
            yield "removed", cast(Node, was_node)
    for was_node, now_node in _pairs(*nodes(), _node_key):
        if was_node is None:
            yield "added", cast(Node, now_node)
        elif now_node is not None and not _same(was_node, now_node):
            yield "changed", now_node
    for was, now in _pairs(*relationships(), _edge_order):
        if now is not None and not _same(was, now):
            yield "added_relationship", now


def _same(was: Node | Relationship | None, now: Node | Relationship | None) -> bool:
    """Return whether a row is in both generations, exactly the same."""
    return was is not None and now is not None and _encode(was) == _encode(now)


def _pairs[T](
    left: Iterator[T], right: Iterator[T], key: Callable[[T], Any]
) -> Iterator[tuple[T | None, T | None]]:
    """Merge two sorted streams, pairing the rows whose keys are equal."""
    a, b = next(left, None), next(right, None)
    while a is not None or b is not None:
        if b is None or (a is not None and key(a) < key(b)):
            yield a, None
            a = next(left, None)
        elif a is None or key(b) < key(a):
            yield None, b
            b = next(right, None)
        else:
            yield a, b
            a, b = next(left, None), next(right, None)


def _write_file(path: Path, data: bytes) -> None:
    """Write a file and fsync it."""
    with path.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _lock(descriptor: int) -> None:
    """Lock an open lock file, or raise OSError at once if another holds it."""
    if sys.platform == "win32":  # pragma: no cover - Windows
        import msvcrt

        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(descriptor: int) -> None:
    """Unlock a lock file :func:`_lock` locked."""
    if sys.platform == "win32":  # pragma: no cover - Windows
        import msvcrt

        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(descriptor, fcntl.LOCK_UN)


def _fsync_folder(path: Path) -> None:
    """Fsync a folder, so the entries made in it last."""
    if os.name == "nt":
        return  # pragma: no cover - Windows cannot open a folder; NTFS journals its entries
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


__all__ = [
    "BLOCK_ROWS",
    "HEAD",
    "LOCK",
    "MANIFEST",
    "NAME_LIMIT",
    "NODES",
    "RELATIONSHIPS",
    "Block",
    "Change",
    "Delta",
    "EdgeId",
    "Generation",
    "Segment",
    "Store",
    "Stub",
    "merge_delta",
]
