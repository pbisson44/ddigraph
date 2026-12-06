"""Stream any DDI flavor as the canonical graph IR.

:func:`iter_graph` is a thin wrapper over :func:`ddigraph.ir.parse`: it
gives every flavor a default dataset ID, the file name, so a Codebook file
needs none either, and checks the path names a readable file. Provenance
keeps the path as it is given. It yields
:class:`ddigraph.ir.model.GraphChunk` values, whose rules are in
:mod:`ddigraph.ir.model`: the first chunk holds the Dataset node, each node
comes once, by key, and each relationship comes after both of its ends.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from ddigraph import ir
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import GraphChunk
from ddigraph.logging import get_logger
from ddigraph.paths import default_dataset_id, validate_readable_xml_path

logger = get_logger(__name__)


def iter_graph(
    path: str | Path,
    *,
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    recover: bool = True,
    huge_tree: bool = False,
    resolve: ir.Resolve = "exact",
    memory_limit: int = 256 * 2**20,
    engine: ir.Engine = "auto",
) -> Iterator[GraphChunk]:
    """Stream a DDI file as IR chunks.

    Args:
        path: A DDI Codebook, DDI-L FragmentInstance or DDI-CDI file.
        flavor: ``codebook``, ``lifecycle`` or ``cdi``; detected when None.
        dataset_id: The dataset the nodes belong to; for every flavor it
            defaults to the file name (:func:`ddigraph.paths.default_dataset_id`).
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per chunk.
        recover: Read past XML syntax errors the parser can recover from.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``).
        resolve: How versioned references are resolved (see
            :data:`ddigraph.ir.Resolve`).
        memory_limit: The bytes the parse may use for sorting
            (``Settings.memory_limit_mb``, in MB).
        engine: Which code reads the file (``Settings.engine``; see
            :func:`ddigraph.ir.parse`).

    Returns:
        The chunks, in the order :func:`ddigraph.ir.parse` gives.

    Raises:
        ValueError: If the path is not a readable file, or for what
            :func:`ddigraph.ir.parse` refuses.
        ddigraph.utils.parsing.XMLLimitError: If the file is past a size
            limit that ``huge_tree`` lifts.
        ImportError: If ``engine`` is ``rust`` and ``ddigraph-core`` is not
            installed.
    """
    validate_readable_xml_path(path)
    resolved = flavor or detect_ddi_format(path, huge_tree=huge_tree)
    logger.debug(
        "Streaming graph view",
        extra={"path": str(path), "flavor": resolved, "chunk_size": chunk_size},
    )
    return ir.parse(
        path,
        flavor=resolved,
        dataset_id=default_dataset_id(path) if dataset_id is None else dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        recover=recover,
        huge_tree=huge_tree,
        resolve=resolve,
        memory_limit=memory_limit,
        engine=engine,
    )


__all__ = ["GraphChunk", "iter_graph"]
