"""The Rust engine: :func:`ddigraph.ir.parse` with ``engine="rust"`` or ``"auto"``.

It calls ``ddigraph_core.parse`` from ``ddigraph-core`` (``rust/`` in the
repository), which ddigraph depends on: a compiled wheel where one fits the
platform, and elsewhere a stand-in (``rust/fallback/``) whose import raises
``ModuleNotFoundError``, so :func:`available` is False. The engine reads the
file and gives back each chunk, and the parse report, as the MessagePack that
``msgspec`` decodes into :class:`~ddigraph.ir.model.GraphChunk` and
:class:`~ddigraph.ir.model.ParseReport`. This module only decodes them, so
the IR the two engines give is compared field by field
(``python -m ddigraph.conform run --engine rust``).

The Rust engine reads well-formed XML only: where lxml recovers from a
syntax error (``recover``), it stops with a ``ValueError``. It also holds the
parse in memory (``memory_limit`` is not applied) and reads fewer encodings
than lxml (a ``ValueError`` saying ``Unsupported encoding``). So
``engine="auto"`` uses it only for a file whose peak :func:`fits` the memory
limit, and :func:`or_lxml` reads with lxml a file it refuses.

:func:`validate` calls the engine's experimental validating automaton
(``ddigraph_core.validate``), for ``ddigraph.validation.validate(...,
engine="rust")``.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import msgspec

from ddigraph.ir.model import GraphChunk, ParseReport
from ddigraph.utils.parsing import XMLLimitError

if TYPE_CHECKING:
    from ddigraph.ir import Resolve

#: The prefix ``ddigraph_core`` gives the message of a safety-limit error.
_LIMIT_PREFIX = "XMLLimitError: "

#: How many times a file's size the engine's peak memory can reach, by flavor:
#: the bench measured 43 (Codebook), 11 (DDI-L) and 5.6 (DDI-CDI) times
#: (docs/en/advanced/bulk-import.md), and these add a margin of about 1.5.
#: ``engine="auto"`` reads a file with lxml when this times its size passes
#: ``memory_limit``.
PEAK = {"codebook": 64, "lifecycle": 16, "lifecycle4": 16, "cdi": 8, "cdi11": 8}

_chunk = msgspec.msgpack.Decoder(GraphChunk)
_report = msgspec.msgpack.Decoder(ParseReport)


def core() -> Any:
    """Return the ``ddigraph_core`` module.

    Raises:
        ImportError: If the compiled engine is not installed: no wheel fits
            the platform, or a checkout installs the stand-in. The message
            says how to build it.
    """
    try:
        return importlib.import_module("ddigraph_core")
    except ImportError as exc:
        raise ImportError(
            "The rust engine needs ddigraph-core's compiled engine, which this install lacks "
            "(no wheel fits this platform, or a checkout installs its stand-in). Build it "
            "from a checkout with: pip install --force-reinstall ./rust"
        ) from exc


def available() -> bool:
    """Whether the compiled engine imports: not without ddigraph-core, nor on its stand-in."""
    try:
        importlib.import_module("ddigraph_core")
    except ImportError:
        return False
    return True


def fits(path: Path, flavor: str, memory_limit: int) -> bool:
    """Whether the engine's peak for ``path`` fits ``memory_limit`` (:data:`PEAK`).

    A file that cannot be read does not fit, so lxml raises its error, as it
    would without the engine.
    """
    try:
        size = path.stat().st_size
    except OSError:
        return False
    return size * PEAK[flavor] <= memory_limit


def or_lxml(
    stream: Iterator[GraphChunk], lxml: Callable[[], Iterator[GraphChunk]]
) -> Iterator[GraphChunk]:
    """Yield the engine's chunks, or lxml's when it refuses the file.

    The engine reads the whole file before its first chunk and fills in the
    report only once it has read it, so a refusal leaves nothing to undo. A
    safety limit is raised as it is: lxml stops at the same one.

    Args:
        stream: The engine's chunks (:func:`chunks`), not yet started.
        lxml: Starts the lxml engine's chunks for the same file.

    Yields:
        The chunks of whichever engine read the file.
    """
    try:
        first = next(stream)
    except StopIteration:
        return
    except XMLLimitError:
        raise
    except ValueError:
        yield from lxml()
        return
    yield first
    yield from stream


def chunks(
    path: Path,
    *,
    flavor: str,
    dataset_id: str,
    dataset_name: str | None,
    chunk_size: int,
    huge_tree: bool,
    resolve: Resolve,
    report: ParseReport,
    memory_limit: int,
) -> Iterator[GraphChunk]:
    """Stream a DDI file of ``flavor`` as IR chunks, read by the Rust engine.

    As with the lxml engine, the file is read when the first chunk is asked
    for, so its errors come while the stream is read.

    Args:
        path: The file.
        flavor: The flavor to read it as.
        dataset_id: The dataset the nodes belong to.
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per chunk.
        huge_tree: Lift the size limits, for files you trust.
        resolve: How versioned references are resolved.
        report: Filled in with conflicts and reference counts.
        memory_limit: The bytes the parse may use for sorting.

    Yields:
        The chunks, as the lxml engine gives them.

    Raises:
        ImportError: If ``ddigraph-core`` is not installed.
        XMLLimitError: If the file passed a safety limit.
        ValueError: If the file is not well-formed XML or holds what the spec
            refuses; ``ddigraph_core.UnsupportedFlavorError``, a
            ``ValueError``, for a flavor name the engine does not know
            (``ir.parse`` refuses one first).
        OSError: If the file cannot be read: ``FileNotFoundError`` and the
            others, as ``open`` raises them.
    """
    module = core()
    try:
        encoded, encoded_report = module.parse(
            str(path),
            flavor,
            dataset_id=dataset_id,
            dataset_name=dataset_name,
            chunk_size=chunk_size,
            resolve=resolve,
            huge_tree=huge_tree,
            memory_limit=memory_limit,
        )
    except ValueError as exc:
        message = str(exc)
        if message.startswith(_LIMIT_PREFIX):
            raise XMLLimitError(message.removeprefix(_LIMIT_PREFIX)) from None
        raise
    found = _report.decode(encoded_report)
    report.conflicts.extend(found.conflicts)
    report.references += found.references
    report.resolved += found.resolved
    for reason, count in found.unresolved.items():
        report.unresolved[reason] = report.unresolved.get(reason, 0) + count
    for chunk in encoded:
        yield _chunk.decode(chunk)


def validate(path: Path, *, flavor: str, huge_tree: bool) -> tuple[str, int, str]:
    """Check a DDI file against its XSD with the Rust engine's validating automaton.

    Experimental: lxml's ``XMLSchema`` (:func:`ddigraph.validation.validate`)
    is the default and the reference. The automaton reads the file in one
    pass and stops at the first error.

    Args:
        path: The file.
        flavor: Its flavor: the automaton holds ``codebook``, ``lifecycle``
            (DDI-L 3.3) and ``cdi``; any other is unsupported.
        huge_tree: Lift the size limits, for files you trust.

    Returns:
        ``("valid", 0, "")``, ``("invalid", line, message)`` for the first
        error, or ``("unsupported", line, reason)`` when the automaton cannot
        decide.

    Raises:
        ImportError: If ``ddigraph-core`` is not installed, or is too old to
            have the automaton.
        XMLLimitError: If the file passed a safety limit.
        ValueError: If the file is not well-formed XML, as for :func:`chunks`.
        OSError: If the file cannot be read.
    """
    module = core()
    if not hasattr(module, "validate"):
        raise ImportError(
            "This ddigraph-core has no validating automaton; install a newer one "
            "(pip install --force-reinstall ./rust from a checkout)"
        )
    try:
        status, line, message = module.validate(str(path), flavor, huge_tree=huge_tree)
    except ValueError as exc:
        text = str(exc)
        if text.startswith(_LIMIT_PREFIX):
            raise XMLLimitError(text.removeprefix(_LIMIT_PREFIX)) from None
        raise
    return str(status), int(line), str(message)
