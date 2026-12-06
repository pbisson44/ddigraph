"""Turn an IR stream into RDF, through the RDF lens.

:func:`build_graph` writes a stream to a fresh
:class:`ddigraph.lens.rdf.RDFLens` and returns its graph, laid out as
:mod:`ddigraph.lens.rdf` says, so :func:`ddigraph.rdf.reader.read_graph`
reads it back. :mod:`ddigraph.rdf.vocabulary` decides which IRI every label,
relationship and property maps to.

``rdflib`` is imported only when a graph is built, never at module scope --
``tests/test_extras_lazy_imports.py`` fails the build otherwise, because a
top-level import would turn an optional extra back into a hard runtime
dependency of ``pip install ddigraph``.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from ddigraph.backends import write
from ddigraph.ir.model import GraphChunk
from ddigraph.logging import get_logger

if TYPE_CHECKING:
    from rdflib import Graph

logger = get_logger(__name__)


def build_graph(chunks: Iterable[GraphChunk], *, dataset_id: str | None = None) -> Graph:
    """Write an IR stream to a new RDF graph.

    Args:
        chunks: The stream, such as :func:`ddigraph.ir.parse` yields.
        dataset_id: The dataset the stream is written to; when None, the
            one its Dataset node names (:func:`ddigraph.backends.dataset_of`).

    Returns:
        An ``rdflib.Graph`` with every vocabulary prefix bound; empty for an
        empty stream.

    Raises:
        ValueError: If ``dataset_id`` is None and the stream does not start
            with a Dataset node, or the stream breaks a rule of
            :mod:`ddigraph.lens.memory`.
        ImportError: If ``rdflib`` is not installed.
    """
    try:
        from ddigraph.lens.rdf import RDFLens

        lens = RDFLens()
    except ImportError as exc:
        raise ImportError(
            "RDF export needs rdflib, which is an optional extra. "
            'Install it with: pip install "ddigraph[rdf]"'
        ) from exc

    result = write(lens, chunks, dataset_id=dataset_id)
    logger.info(
        "Built RDF graph",
        extra={
            "nodes": result.nodes,
            "relationships": result.relationships,
            "triples": len(lens.graph),
        },
    )
    return lens.graph


__all__ = ["build_graph"]
