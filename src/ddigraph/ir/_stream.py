"""What the frontends share: from what a file holds to the chunks of its stream, in bounded memory.

A frontend reads its file once, and decides nothing while it reads. For each
element that is a node, it makes a :class:`Claim`: the key the element
claims, its place in document order, and the node it is read through, if it
is nested in one. It writes the node, the references the node makes and its
other edges to a spool, a temporary file, each tagged with the claim it
belongs to. Then:

1. The claims are sorted by key with :func:`ddigraph.store.sort.external_sort`,
   which marks the first and last claim of each key, and sorted back into
   document order. One pass in that order decides each element. It is
   *kept* when it is read and no element read before it claimed its key; a
   *conflict* when it is read but an earlier one has its key; and *skipped*
   when the node it is read through was not kept, since what a dropped
   element holds goes with it.
2. The spool is read back in order. Each kept node goes out, and each
   reference and edge whose element was kept (or read, for the links from
   a parent to its children) goes to a second spool.
3. References are resolved by a sort-merge join on their end. The kept
   nodes and the references are sorted the same way: by agency, ID and
   version for a DDI URN, so the highest version of an agency and ID ends
   its run, and by key for any other identity. A reference with no end
   gets a stub; the first reference to it in document order gives its
   label and line.
4. The references' edges, and the edges a reference may repeat, are sorted
   by start, type, ordinal and end, and each is written once: the first of
   each kind.

The stream is the Dataset node, the kept nodes in document order, the stubs,
the edges written as they are (DDI-L's ``CONTAINS``, and the Codebook links
to and from the Dataset node) in document order, then the sorted edges, cut
into chunks of ``chunk_size`` nodes or relationships.

Errors are raised in document order, as the file meets them. An error in a
kept element's references, a :meth:`Stream.fail`, waits in the spool, and an
error the frontend raises while it reads stops the reading and waits at the
spool's end; both are raised as the spool is read back, so the kept nodes
read before them come first.

What stays in memory is a buffer per sort, two sorts at a time, the first
records of each spool, as many as a sort's buffer holds, and the elements
of one top-level element of the file; so a small file touches no disk. A
key whose first claim was skipped also waits in memory until a claim that is
read takes it, or its last claim passes: only a file whose dropped elements
hold keys found nowhere before makes such keys. And the Codebook frontend
counts the identical elements with no ID at the top level of the file, for
their :class:`ddigraph.urn.Derived` ordinal: about 200 bytes for each such
element, until the file is read.
"""

from __future__ import annotations

import io
import shutil
import struct
import tempfile
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from functools import partial
from itertools import chain
from pathlib import Path
from types import TracebackType
from typing import Any, BinaryIO, Final, Self

import msgspec

from ddigraph import urn
from ddigraph.ir.model import (
    DATASET_LOCAL_ID,
    Conflict,
    GraphChunk,
    Node,
    ParseReport,
    Provenance,
    Relationship,
    Text,
    Value,
)
from ddigraph.store.sort import BUFFER_SHARE, external_sort

#: What an element was decided to be, in order: what its edges may need of it.
SKIPPED: Final = 0
READ: Final = 1
KEPT: Final = 2

#: The most sorts a stream runs at once; each may use this share of ``memory_limit``.
SORTS: Final = 2

#: The most memory one sort takes, however much ``memory_limit`` allows. A
#: bigger buffer makes no faster parse, since the merge reads up to
#: :data:`ddigraph.store.sort.FAN_IN` runs in one pass; it only makes the
#: parse's memory grow with the file until the buffer is full.
SORT_MEMORY: Final = 16 * 2**20

_LENGTH = struct.Struct("<I")


class Claim(msgspec.Struct, array_like=True):
    """An element that is a node: the key it claims, and where it is.

    Attributes:
        key: The key.
        seq: Its place in document order, which decides who keeps a key.
        proc: Its place in the spool, which its references and edges name.
        parent: The ``proc`` of the node it is read through, or -1.
        label: The node's label.
        line: The element's line.
        first: Whether it is the first claim of its key in document order.
        last: Whether it is the last one.
        first_label: The label of the first claim of its key.
        first_line: The line of the first claim of its key.
    """

    key: str
    seq: int
    proc: int
    parent: int
    label: str
    line: int | None
    first: bool = False
    last: bool = False
    first_label: str = ""
    first_line: int | None = None


class Verdict(msgspec.Struct, array_like=True):
    """What a claim was decided to be: :data:`KEPT`, :data:`READ` or :data:`SKIPPED`."""

    proc: int
    verdict: int


class Payload(msgspec.Struct, tag="n", array_like=True):
    """A node, written when its element is read."""

    proc: int
    node: Node


class Reference(msgspec.Struct, tag="r", array_like=True):
    """A reference, resolved once the file is read.

    Attributes:
        owner: The ``proc`` of the element it belongs to, or -1 for the Dataset node.
        need: What the element must be for the reference to count: :data:`KEPT` or :data:`READ`.
        seq: Its place among the references, in document order.
        rel_type: The relationship type.
        start: The key of the node it starts at.
        start_label: That node's label.
        ordinal: Its position, for an ordered type.
        target: The identity it names.
        end: That identity's key.
        label: The label of a stub for it (DDI-L, DDI-CDI), or the label its end
            should have (Codebook).
        line: The line of the referring element.
        tag: The referring element's tag, for messages.
    """

    owner: int
    need: int
    seq: int
    rel_type: str
    start: str
    start_label: str
    ordinal: int | None
    target: urn.Identity
    end: str
    label: str
    line: int | None
    tag: str


class Edge(msgspec.Struct, tag="e", array_like=True):
    """An edge between nodes the file has, whatever the references resolve to.

    Attributes:
        owner: The ``proc`` of the element it belongs to.
        need: What that element must be for the edge to be written.
        relationship: The edge.
        once: Whether it is written once with the references, after them: a
            reference that is the same edge wins. If not, it is written as it
            is.
    """

    owner: int
    need: int
    relationship: Relationship
    once: bool


class Failure(msgspec.Struct, tag="f", array_like=True):
    """An error in an element, raised only if the element is kept."""

    owner: int
    message: str


class Kept(msgspec.Struct, tag="k", array_like=True):
    """A kept node, as references find it."""

    key: str
    label: str
    identity: urn.Identity


class Candidate(msgspec.Struct, array_like=True):
    """An edge that may be written more than once; the first by ``(rank, seq)`` is."""

    relationship: Relationship
    rank: int
    seq: int


type _Read = Payload | Reference | Edge | Failure
type _Filtered = Kept | Reference | Edge


def end_order(identity: urn.Identity, key: str) -> tuple[Any, ...]:
    """Return where a node, or a reference to it, sorts for the join.

    A DDI URN sorts by agency, ID and version value, so the versions of one
    agency and ID are a run that ends with the highest; any other identity
    sorts by its key, ``key``. The first three items name the run.
    """
    if isinstance(identity, urn.Urn):
        version = identity.version
        return ("u", identity.agency, identity.id, urn.version_key(version), version)
    return ("k", key, "")


class _Spool[T]:
    """MessagePack records read back in the order they were written.

    They stay in memory up to ``budget`` encoded bytes; past it, they all go
    to a temporary file, so a small file's parse touches no disk.
    """

    def __init__(self, folder: Callable[[], Path], name: str, type_: Any, budget: int) -> None:
        self._folder = folder
        self._name = name
        self._type = type_
        self._budget = budget
        self._encoder = msgspec.msgpack.Encoder()
        self._memory: io.BytesIO | None = io.BytesIO()
        self._path: Path | None = None
        self._handle: BinaryIO | None = None
        self._open = True

    def write(self, item: T) -> None:
        """Append a record."""
        assert self._open, "the spool is read"
        blob = self._encoder.encode(item)
        if self._memory is not None and self._memory.tell() + len(blob) >= self._budget:
            self._path = self._folder() / self._name
            self._handle = self._path.open("wb", buffering=1 << 20)
            self._handle.write(self._memory.getbuffer())
            self._memory = None
        handle = self._memory if self._memory is not None else self._handle
        assert handle is not None
        handle.write(_LENGTH.pack(len(blob)))
        handle.write(blob)

    def close(self) -> None:
        """Stop writing, and close the file if there is one; reading does it too."""
        self._open = False
        if self._handle is not None:
            self._handle.close()
            self._handle = None

    def read(self) -> Iterator[T]:
        """Yield the records in order."""
        self.close()
        decoder = msgspec.msgpack.Decoder(self._type)
        if self._memory is not None:
            handle: BinaryIO = io.BytesIO(self._memory.getvalue())
        else:
            assert self._path is not None
            handle = self._path.open("rb", buffering=1 << 20)
        with handle:
            while header := handle.read(_LENGTH.size):
                (length,) = _LENGTH.unpack(header)
                yield decoder.decode(handle.read(length))


def _marked(claims: Iterable[Claim]) -> Iterator[Claim]:
    """Mark the first and last claim of each key, in claims sorted by key and then seq."""
    first: Claim | None = None
    previous: Claim | None = None
    for claim in claims:
        if previous is not None:
            previous.last = claim.key != previous.key
            yield previous
        if first is None or claim.key != first.key:
            first = claim
            claim.first = True
        claim.first_label, claim.first_line = first.label, first.line
        previous = claim
    if previous is not None:
        previous.last = True
        yield previous


def _once(candidates: Iterable[Candidate]) -> Iterator[Relationship]:
    """Yield the first of each edge, in candidates sorted by :func:`_edge_order`."""
    written: tuple[str, str, str, int | None] | None = None
    for candidate in candidates:
        rel = candidate.relationship
        edge = (rel.start, rel.type, rel.end, rel.ordinal)
        if edge != written:
            written = edge
            yield rel


def _edge_order(candidate: Candidate) -> tuple[str, str, int, str, int, int]:
    """Sort edges by start, type and ordinal, so a node's ordered edges come in order."""
    rel = candidate.relationship
    ordinal = -1 if rel.ordinal is None else rel.ordinal
    return rel.start, rel.type, ordinal, rel.end, candidate.rank, candidate.seq


class Stream:
    """Turn what a frontend reads into the chunks of one stream, as the module describes.

    A frontend makes one in a ``with`` block, which removes its spools, and
    yields from :meth:`run`, given the claims it reads. While it reads, it
    calls :meth:`claim` for each node, then :meth:`hold`, :meth:`edge` and
    :meth:`fail` for what the node holds, and passes on what :meth:`take`
    returns.

    References resolve by DDI URN version, as ``resolve`` says; the
    Codebook frontend's subclass resolves them by label.
    """

    #: Whether a reference may not name the Dataset node's identity.
    REFUSES_DATASET = True

    def __init__(
        self,
        path: Path,
        flavor: str,
        *,
        dataset_id: str,
        dataset_name: str | None,
        chunk_size: int,
        resolve: str,
        report: ParseReport,
        memory_limit: int,
    ) -> None:
        self.source = path.as_posix()
        self.flavor = flavor
        self.resolve = resolve
        self.report = report
        self._size = chunk_size
        self._memory = max(1, min(memory_limit // SORTS, SORT_MEMORY))
        self._folder: Path | None = None
        self._read: _Spool[_Read] = self._spool("read", _Read)
        self._claims: list[Claim] = []
        self._conflicts: list[tuple[int, Conflict]] = []
        # What the frontend raised while it read, raised once the spool is read back.
        self._error: Exception | None = None
        self._places = 0
        self._procs = 0
        self._references = 0
        properties: dict[str, Value] = {"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME}
        if dataset_name:
            properties["name"] = Text(dataset_name)
        self.dataset = urn.Scoped(dataset_id, DATASET_LOCAL_ID)
        self.dataset_key, _ = self.claim("Dataset", self.dataset, properties, None)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._read.close()
        if self._folder is not None:
            shutil.rmtree(self._folder, ignore_errors=True)

    def _spool(self, name: str, type_: Any) -> _Spool[Any]:
        """Return a spool that keeps a sort's buffer of records in memory before its file."""
        return _Spool(self._spill, name, type_, self._memory // BUFFER_SHARE)

    def _spill(self) -> Path:
        """Return the folder of the spools' files, which it makes the first time."""
        if self._folder is None:
            self._folder = Path(tempfile.mkdtemp(prefix="ddigraph-parse-"))
        return self._folder

    def provenance(self, line: int | None) -> Provenance:
        """Return the provenance of an element of this file, at ``line``."""
        return Provenance(self.source, self.flavor, line)

    def place(self) -> int:
        """Return the next place in document order, for a claim made later."""
        self._places += 1
        return self._places - 1

    def claim(
        self,
        label: str,
        identity: urn.Identity,
        properties: dict[str, Value],
        line: int | None,
        *,
        parent: int = -1,
        seq: int | None = None,
        key: str | None = None,
    ) -> tuple[str, int]:
        """Write a node, which is kept unless an earlier element claimed its key.

        Args:
            label: The node's label.
            identity: Its identity.
            properties: Its properties.
            line: The element's line.
            parent: The ``proc`` of the node it is read through: it is
                skipped unless that one is kept. -1 when there is none.
            seq: Its place in document order, from :meth:`place`; the next
                place when None.
            key: ``urn.key(identity)``, when the caller has it.

        Returns:
            The node's key, and the ``proc`` its references and edges name.
        """
        key = urn.key(identity) if key is None else key
        proc = self._procs
        self._procs += 1
        self._read.write(
            Payload(proc, Node(key, label, identity, properties, self.provenance(line)))
        )
        place = self.place() if seq is None else seq
        self._claims.append(Claim(key, place, proc, parent, label, line))
        return key, proc

    def hold(
        self,
        owner: int,
        need: int,
        *,
        rel_type: str,
        start: str,
        start_label: str,
        ordinal: int | None,
        target: urn.Identity,
        label: str,
        line: int | None,
        tag: str = "",
        end: str | None = None,
    ) -> None:
        """Keep a reference until the file is read; see :class:`Reference`.

        ``end`` is ``urn.key(target)``, when the caller has it. When
        :attr:`REFUSES_DATASET` and the reference names the Dataset node's
        identity, it is a :meth:`fail` of its element instead.
        """
        end = urn.key(target) if end is None else end
        if self.REFUSES_DATASET and end == self.dataset_key:
            message = (
                f"{self.source}:{line}: <{tag}> refers to {DATASET_LOCAL_ID}, "
                "the identity ddigraph keeps for the Dataset node"
            )
            self.fail(owner, message)
            return
        seq = self._references
        self._references += 1
        self._read.write(
            Reference(
                owner,
                need,
                seq,
                rel_type,
                start,
                start_label,
                ordinal,
                target,
                end,
                label,
                line,
                tag,
            )
        )

    def edge(self, owner: int, need: int, relationship: Relationship, *, once: bool) -> None:
        """Write an edge if its element turns out to be ``need``; see :class:`Edge`."""
        self._read.write(Edge(owner, need, relationship, once))

    def fail(self, owner: int, message: str) -> None:
        """Raise ``ValueError(message)`` while the stream is read, if ``owner`` is kept.

        One whose owner is -1, the Dataset node, is always raised.
        """
        self._read.write(Failure(owner, message))

    def take(self) -> list[Claim]:
        """Return the claims made since the last call."""
        claims, self._claims = self._claims, []
        return claims

    def run(self, claims: Iterable[Claim]) -> Iterator[GraphChunk]:
        """Read the file through ``claims``, then yield the stream.

        Args:
            claims: The frontend's claims; reading them reads the file.

        Yields:
            The chunks: the Dataset node first, then the kept nodes in
            document order, the stubs, and the relationships.

        Raises:
            Exception: What the frontend raises while it reads, such as a
                ``ValueError`` or an XML syntax error, or a ``ValueError``
                for a :meth:`fail` of a kept element: the first in document
                order. Or ``ValueError`` if ``resolve`` is ``fail`` and a
                reference is not resolved. Chunks of the kept nodes read
                before the error may have been yielded by then, so a caller
                that must fail before writing anything reads the whole
                stream first.
        """
        sort = partial(external_sort, memory_limit=self._memory)
        filtered: _Spool[_Filtered] = self._spool("filtered", _Filtered)
        edges: _Spool[Candidate] = self._spool("edges", Candidate)
        try:
            by_key = sort(
                chain(self.take(), self._reading(claims)),
                key=lambda c: (c.key, c.seq),
                type_=Claim,
            )
            by_seq = sort(_marked(by_key), key=lambda c: c.seq, type_=Claim)
            nodes = self._filter(self._decide(by_seq), filtered)
            kept = sort(
                (item for item in filtered.read() if isinstance(item, Kept)),
                key=lambda item: end_order(item.identity, item.key),
                type_=Kept,
            )
            references = sort(
                (item for item in filtered.read() if isinstance(item, Reference)),
                key=lambda item: (end_order(item.target, item.end), item.seq),
                type_=Reference,
            )
            stubs = self._join(kept, references, filtered, edges)
            direct = (
                item.relationship
                for item in filtered.read()
                if isinstance(item, Edge) and not item.once
            )
            later = (
                Candidate(item.relationship, 1, at)
                for at, item in enumerate(filtered.read())
                if isinstance(item, Edge) and item.once
            )
            once = _once(sort(chain(edges.read(), later), key=_edge_order, type_=Candidate))
            yield from self._chunks(chain(nodes, stubs, direct, once))
        finally:
            filtered.close()
            edges.close()

    def _reading(self, claims: Iterable[Claim]) -> Iterator[Claim]:
        """Yield ``claims``, which read the file; an error they raise stops the reading.

        The error is kept for :meth:`_filter`, which raises it at the spool's
        end, after the errors of the kept elements read before it.
        """
        try:
            yield from claims
        except Exception as error:  # noqa: BLE001 - kept, and raised after the claims made before it
            self._error = error
            yield from self.take()  # the claims made before the error

    def _chunks(self, items: Iterable[Node | Relationship]) -> Iterator[GraphChunk]:
        """Cut ``items`` into chunks of ``chunk_size`` nodes or relationships."""
        chunk = GraphChunk()
        for item in items:
            if isinstance(item, Node):
                chunk.nodes.append(item)
            else:
                chunk.relationships.append(item)
            if len(chunk.nodes) >= self._size or len(chunk.relationships) >= self._size:
                yield chunk
                chunk = GraphChunk()
        if chunk:
            yield chunk

    def _decide(self, claims: Iterable[Claim]) -> Iterator[Verdict]:
        """Decide each claim, in claims sorted by ``seq`` and marked by :func:`_marked`."""
        # Whether each claim of the current top-level element was kept: a
        # claim is read only through one of them.
        kept_here: dict[int, bool] = {}
        # Keys whose first claim was skipped: None until a claim that is
        # read takes the key, then that claim's label and line.
        waiting: dict[str, tuple[str, int | None] | None] = {}
        for claim in claims:
            if claim.parent < 0:
                kept_here.clear()
            read = claim.parent < 0 or kept_here.get(claim.parent, False)
            holder: tuple[str, int | None] | None
            if claim.first:
                kept, holder = read, None
                if not read and not claim.last:
                    waiting[claim.key] = None
            elif claim.key in waiting:
                holder = waiting[claim.key]
                kept = read and holder is None
                if kept:
                    waiting[claim.key] = (claim.label, claim.line)
                if claim.last:
                    del waiting[claim.key]
            else:
                kept, holder = False, (claim.first_label, claim.first_line)
            kept_here[claim.proc] = kept
            if read and not kept:
                assert holder is not None
                kept_label, kept_line = holder
                conflict = Conflict(
                    claim.key,
                    kept_label,
                    self.provenance(kept_line),
                    self.provenance(claim.line),
                )
                self._conflicts.append((claim.proc, conflict))
            yield Verdict(claim.proc, KEPT if kept else READ if read else SKIPPED)

    def _report_conflicts(self, upto: int | None = None) -> None:
        """Add the conflicts to the report, in document order.

        Args:
            upto: On an error in the element at this place in the spool, the
                last place whose conflicts are reported: the file was read
                up to there, as far as the report goes. None for all.
        """
        self._conflicts.sort(key=lambda found: found[0])
        self.report.conflicts.extend(
            conflict for proc, conflict in self._conflicts if upto is None or proc <= upto
        )

    def _filter(self, verdicts: Iterator[Verdict], filtered: _Spool[_Filtered]) -> Iterator[Node]:
        """Yield the kept nodes, and write what the kept and read elements hold to ``filtered``.

        Raises:
            Exception: For a :meth:`fail` of a kept element, or what the
                frontend raised while it read, whichever the spool meets first.
        """
        # Verdicts come in document order and the spool in its own order;
        # they differ only where an element's place was taken before it was
        # written, so few wait here.
        early: dict[int, int] = {}
        # The first verdict comes once the whole file is read: only then is
        # the spool complete.
        found = next(verdicts)
        early[found.proc] = found.verdict
        owner, verdict = -1, KEPT
        for item in self._read.read():
            if isinstance(item, Payload):
                while item.proc not in early:
                    found = next(verdicts)
                    early[found.proc] = found.verdict
                owner, verdict = item.proc, early.pop(item.proc)
                if verdict == KEPT:
                    node = item.node
                    filtered.write(Kept(node.key, node.label, node.identity))
                    yield node
                continue
            assert item.owner < 0 or item.owner == owner, "an element's items follow its node"
            if isinstance(item, Failure):
                if verdict == KEPT or item.owner < 0:
                    deque(verdicts, maxlen=0)  # decide every claim, for its conflict
                    self._report_conflicts(upto=owner)
                    raise ValueError(item.message)
            elif item.owner < 0 or verdict >= item.need:
                filtered.write(item)
        deque(verdicts, maxlen=0)  # decide every claim, for its conflict
        if self._error is not None:
            self._report_conflicts()  # every claim was read before the error
            raise self._error

    def _join(
        self,
        kept: Iterator[Kept],
        references_in: Iterator[Reference],
        filtered: _Spool[_Filtered],
        edges: _Spool[Candidate],
    ) -> Iterator[Node]:
        """Resolve the references, yield the stubs, and write the edges to ``edges``.

        Raises:
            ValueError: If ``resolve`` is ``fail`` and a reference is not
                resolved: the first in document order. The report then
                counts the references before it, and the conflicts read
                before its element.
        """
        latest = self.resolve == "latest-declared"
        references = resolved = 0
        # The references not resolved, by reason, and where each reason is first met.
        unresolved: dict[str, int] = {}
        first: dict[str, int] = {}
        # The first reference not resolved: its place, its element's place and why.
        failure: tuple[int, int, str] | None = None
        stub: Node | None = None
        for reference, end, how in _ends(kept, references_in, latest=latest):
            if end is not None:
                label = end.label
            else:
                # The references to one end come together, the first in document order first.
                if stub is None or stub.identity != reference.target:
                    stub = self.stub(reference, how)
                    if self.resolve != "fail":
                        yield stub
                label = stub.label
            relationship, reason, message = self.settle(reference, end, how, label)
            if relationship is not None:
                edges.write(Candidate(relationship, 0, reference.seq))
            references += 1
            if reason is None:
                resolved += 1
                continue
            unresolved[reason] = unresolved.get(reason, 0) + 1
            first[reason] = min(first.get(reason, reference.seq), reference.seq)
            if failure is None or reference.seq < failure[0]:
                failure = (reference.seq, reference.owner, message)
        if failure is not None and self.resolve == "fail":
            seq, owner, message = failure
            before = sum(
                1 for item in filtered.read() if isinstance(item, Reference) and item.seq < seq
            )
            self.report.references += before
            self.report.resolved += before
            self._report_conflicts(upto=owner if owner >= 0 else None)
            raise ValueError(message)
        self._report_conflicts()
        self.report.references += references
        self.report.resolved += resolved
        for reason in sorted(unresolved, key=first.__getitem__):
            self.report.unresolved[reason] = (
                self.report.unresolved.get(reason, 0) + unresolved[reason]
            )

    def settle(
        self, reference: Reference, end: Kept | None, how: str, label: str
    ) -> tuple[Relationship | None, str | None, str]:
        """Return a reference's edge, and why it is not resolved, if it is not.

        Args:
            reference: The reference.
            end: The kept node it ends at, or None.
            how: How it was resolved, or the reason it was not.
            label: The label of the node it ends at: ``end``'s, or its stub's.

        Returns:
            The edge to write, if any; the reason the reference is not
            resolved, or None when it is; and the message ``fail`` raises
            for it.
        """
        if end is not None:
            relationship = Relationship(
                reference.rel_type,
                reference.start,
                end.key,
                ordinal=reference.ordinal,
                resolution=how,
            )
            return relationship, None, ""
        message = (
            f"{self.source}:{reference.line}: <{reference.tag}> refers to "
            f"{urn.text(reference.target)}, which is not in the file ({how})"
        )
        relationship = Relationship(
            reference.rel_type,
            reference.start,
            reference.end,
            ordinal=reference.ordinal,
            resolution="exact",
        )
        return relationship, how, message

    def stub(self, reference: Reference, how: str) -> Node:
        """Return the stub for the end of an unresolved reference, the first to it."""
        return Node(
            reference.end,
            reference.label,
            reference.target,
            provenance=self.provenance(reference.line),
            unresolved=how,
        )


def _ends(
    kept: Iterator[Kept], references: Iterator[Reference], *, latest: bool
) -> Iterator[tuple[Reference, Kept | None, str]]:
    """Join references to the kept nodes they end at; both sorted by :func:`end_order`.

    Yields:
        Each reference, the kept node it ends at or None, and how it was
        resolved (``exact``, ``latest-declared``) or the reason it was not
        (``not_in_file``, ``version_not_in_file``). ``latest`` takes the
        highest version of the reference's agency and ID, even when the
        version named is in the file too; the edge says ``exact`` only when
        that highest version is the one named.
    """
    nodes = ((end_order(node.identity, node.key), node) for node in kept)
    head = next(nodes, None)
    passed: tuple[Any, ...] | None = None  # the run of the last kept node passed
    run: tuple[Any, ...] | None = None  # in ``latest``, the run read last, and its highest
    highest: tuple[tuple[Any, ...], Kept] | None = None
    for reference in references:
        target = end_order(reference.target, reference.end)
        if latest:
            if target[:3] != run:
                run, highest = target[:3], None
                while head is not None and head[0][:3] < run:
                    head = next(nodes, None)
                while head is not None and head[0][:3] == run:
                    highest, head = head, next(nodes, None)
            if highest is None:
                yield reference, None, "not_in_file"
            else:
                yield reference, highest[1], "exact" if highest[0] == target else "latest-declared"
            continue
        while head is not None and head[0] < target:
            passed = head[0][:3]
            head = next(nodes, None)
        if head is not None and head[0] == target:
            yield reference, head[1], "exact"
            continue
        versions = passed == target[:3] or (head is not None and head[0][:3] == target[:3])
        yield reference, None, "version_not_in_file" if versions else "not_in_file"


__all__ = [
    "KEPT",
    "READ",
    "SKIPPED",
    "SORTS",
    "SORT_MEMORY",
    "Claim",
    "Kept",
    "Reference",
    "Stream",
    "end_order",
]
