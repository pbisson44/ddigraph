"""Load the graph into NetworkX for in-memory analysis.

>>> from ddigraph.backends.networkx import to_networkx
>>> G = to_networkx("survey.xml")  # doctest: +SKIP

The result is the ``nx.MultiDiGraph`` of a
:class:`~ddigraph.lens.networkx.NetworkXLens` the file's IR stream was
written to, laid out as :mod:`ddigraph.lens.networkx` says: a node's id is
its key, its type labels are ``node_labels`` (a sorted list), and an edge's
key is ``(type, ordinal)``, so loading the same file twice changes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ddigraph.backends import GraphSource, graph_chunks, stream_dataset, write
from ddigraph.logging import get_logger

if TYPE_CHECKING:
    import networkx as nx

logger = get_logger(__name__)


def to_networkx(
    source: GraphSource,
    *,
    graph: nx.MultiDiGraph | None = None,
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    huge_tree: bool = False,
) -> nx.MultiDiGraph:
    """Build (or extend) a NetworkX graph from a DDI or RDF source.

    Args:
        source: A DDI XML path, an RDF path, or an IR stream.
        graph: Add to this graph, one a previous call returned, instead of a
            new one. Nodes the datasets share, by key, are one node.
        flavor: Force a DDI flavor. DDI XML only.
        dataset_id: The dataset the nodes join; for DDI XML it defaults to
            the file name.
        dataset_name: A readable name for the Dataset node. DDI XML only.
        chunk_size: Nodes per streamed chunk. DDI XML only.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``). DDI XML only.

    Returns:
        The graph.

    Raises:
        ImportError: If ``networkx`` is not installed.
        ValueError: If the source cannot be read as an IR stream.
    """
    from ddigraph.lens.networkx import NetworkXLens

    try:
        lens = NetworkXLens(graph)
    except ImportError as exc:
        raise ImportError(
            "The NetworkX backend needs networkx, which is optional. "
            'Install it with: pip install "ddigraph[networkx]"'
        ) from exc

    chunks = graph_chunks(
        source,
        flavor=flavor,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        huge_tree=huge_tree,
    )
    result = write(lens, chunks, dataset_id=stream_dataset(source, dataset_id))
    logger.info(
        "Built NetworkX graph",
        extra={"nodes": result.nodes, "relationships": result.relationships},
    )
    return lens.graph


__all__ = ["to_networkx"]
