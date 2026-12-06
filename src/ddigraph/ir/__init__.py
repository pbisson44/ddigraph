"""The canonical graph IR and the frontends that produce it.

:func:`parse` reads a DDI file of any flavor into a stream of
:class:`GraphChunk`. The types are in :mod:`ddigraph.ir.model`; each
flavor's frontend is a module of this package (``codebook``,
``lifecycle``, ``cdi``, and the experimental ``lifecycle4`` and ``cdi11``),
and :mod:`ddigraph.ir.detect` tells the stable flavors apart.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Literal

from ddigraph.ir.model import (
    Conflict,
    GraphChunk,
    Node,
    ParseReport,
    Provenance,
    Relationship,
    Scalar,
    Text,
    Value,
)

#: How a reference to a versioned object finds its end. ``exact`` needs the
#: version named; ``latest-declared`` takes the highest version of the same
#: agency and ID in the stream (by value, never across agencies); ``fail``
#: raises on the first reference ``exact`` cannot resolve.
type Resolve = Literal["exact", "latest-declared", "fail"]

#: Which code reads the file: ``lxml``, the Python frontends; ``rust``, the
#: compiled engine of ``ddigraph-core`` (:mod:`ddigraph.ir._rust`); or ``auto``,
#: rust where it is installed and the file fits the memory limit, lxml otherwise.
type Engine = Literal["auto", "lxml", "rust"]


def parse(
    path: str | Path,
    *,
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    recover: bool = True,
    huge_tree: bool = False,
    resolve: Resolve = "exact",
    report: ParseReport | None = None,
    memory_limit: int = 256 * 2**20,
    engine: Engine = "auto",
) -> Iterator[GraphChunk]:
    """Stream a DDI file as IR chunks, in bounded memory (see ``memory_limit``).

    The first chunk holds the Dataset node. Every later node and
    relationship follows the rules in :mod:`ddigraph.ir.model`. The file is
    read once and what it holds is sorted, in memory or, past
    ``memory_limit``, in temporary files; so no chunk comes until the whole
    file is read.

    Args:
        path: The DDI XML file.
        flavor: ``codebook``, ``lifecycle`` or ``cdi``; detected when None.
            The experimental ``lifecycle4`` (DDI-Lifecycle 4.0) and ``cdi11``
            (DDI-CDI 1.1) are never detected, so they must be given.
        dataset_id: The dataset the nodes belong to, without surrounding
            whitespace. Required for Codebook, whose IDs are scoped to it;
            DDI-L and CDI default to the file name
            (:func:`ddigraph.paths.default_dataset_id`).
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per chunk.
        recover: Read past XML syntax errors the parser can recover from.
            Once the file is read, each one is logged as a ``Recovered DDI
            XML parse error`` warning, with its ``line``, ``column`` and
            ``parse_error``.
        huge_tree: Lift libxml2's size limits, for files you trust.
        resolve: How versioned references are resolved.
        report: Filled in with conflicts and reference counts; a new one
            when None.
        memory_limit: The bytes the parse may use for sorting, besides the
            elements of one top-level element of the file
            (``Settings.memory_limit_mb``). Each sort's buffer stops at
            16 MB, whatever the limit. One table still grows with the file:
            a Codebook element with no ID at the top level, such as a
            ``<var>`` with no ``ID``, costs about 200 bytes until the file
            is read, to count identical ones for its key.
        engine: ``auto`` (the default), ``lxml`` or ``rust``. ``rust`` needs
            the compiled engine of ``ddigraph-core`` and gives the same chunks.
            It reads well-formed XML only, whatever ``recover`` says, does not
            apply ``memory_limit``, and refuses an encoding outside the ones
            docs/en/advanced/rust-engine.md lists. It reads every flavor.
            ``auto`` reads with rust when the compiled engine is installed and
            its peak for this file fits ``memory_limit``, and with lxml
            otherwise, or when rust refuses the file for any reason but a
            safety limit. So it gives lxml's chunks, but for the rare cases
            that page lists.

    Yields:
        The chunks: the Dataset node first, then the nodes in document
        order, the stubs of unresolved references, and the relationships.

    Raises:
        ImportError: When ``parse`` is called, if ``engine`` is ``rust`` and
            ``ddigraph-core``'s compiled engine is not installed.
        ValueError: When ``parse`` is called, if the flavor cannot be
            detected or is unknown, ``dataset_id`` is missing for Codebook
            or empty, ``resolve`` or ``engine`` is unknown, or
            ``memory_limit`` is not positive. While the stream is read,
            if ``resolve="fail"`` meets an unresolved reference, the file
            holds what the mapping spec has no label or type for, or an
            identity or reference is incomplete or names the Dataset node's
            identity.
    """
    from ddigraph.ir import cdi, cdi11, codebook, lifecycle, lifecycle4
    from ddigraph.ir.detect import detect_ddi_format, normalize_dataset_id
    from ddigraph.paths import default_dataset_id

    frontends = {
        "codebook": codebook.chunks,
        "lifecycle": lifecycle.chunks,
        "cdi": cdi.chunks,
        "lifecycle4": lifecycle4.chunks,
        "cdi11": cdi11.chunks,
    }
    file = Path(path)
    if flavor is None:
        flavor = detect_ddi_format(file, huge_tree=huge_tree)
    if flavor not in frontends:
        raise ValueError(f"Unknown flavor {flavor!r}; expected one of {', '.join(frontends)}")
    if resolve not in ("exact", "latest-declared", "fail"):
        raise ValueError(f"Unknown resolve {resolve!r}; expected exact, latest-declared or fail")
    if memory_limit <= 0:
        raise ValueError(f"memory_limit must be positive, not {memory_limit}")
    if engine not in ("auto", "lxml", "rust"):
        raise ValueError(f"Unknown engine {engine!r}; expected auto, lxml or rust")
    if dataset_id is None:
        if flavor == "codebook":
            raise ValueError(f"{file}: a Codebook file needs a dataset_id, to scope its IDs")
        dataset_id = default_dataset_id(file)
    from ddigraph.ir import _rust

    read_by = frontends[flavor]
    known = flavor
    dataset = normalize_dataset_id(dataset_id)
    found = ParseReport() if report is None else report

    def lxml() -> Iterator[GraphChunk]:
        return read_by(
            file,
            dataset_id=dataset,
            dataset_name=dataset_name,
            chunk_size=chunk_size,
            recover=recover,
            huge_tree=huge_tree,
            resolve=resolve,
            report=found,
            memory_limit=memory_limit,
        )

    def rust() -> Iterator[GraphChunk]:
        return _rust.chunks(
            file,
            flavor=known,
            dataset_id=dataset,
            dataset_name=dataset_name,
            chunk_size=chunk_size,
            huge_tree=huge_tree,
            resolve=resolve,
            report=found,
            memory_limit=memory_limit,
        )

    if engine == "rust":
        _rust.core()  # an engine that is not installed is refused now, not mid-stream
        return rust()
    if engine == "auto" and _rust.fits(file, flavor, memory_limit) and _rust.available():
        return _rust.or_lxml(rust(), lxml)
    return lxml()


__all__ = [
    "Conflict",
    "Engine",
    "GraphChunk",
    "Node",
    "ParseReport",
    "Provenance",
    "Relationship",
    "Resolve",
    "Scalar",
    "Text",
    "Value",
    "parse",
]
