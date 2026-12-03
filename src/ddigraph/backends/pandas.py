"""Load the graph into pandas DataFrames.

>>> from ddigraph.backends.pandas import to_dataframes
>>> frames = to_dataframes("survey.xml")  # doctest: +SKIP
>>> frames.of("Variable")  # doctest: +SKIP

A graph does not fit one rectangle, so there are three: one row per node,
one per node and dataset that holds it, and one per relationship. They are
the frames of a :class:`~ddigraph.lens.pandas.PandasLens` the file's IR
stream was written to, laid out as :mod:`ddigraph.lens.pandas` says: a
node's type labels are ``node_labels`` (a sorted list), and a
relationship's ``start`` and ``end`` join to a node's ``key``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ddigraph.backends import GraphSource, graph_chunks, stream_dataset, write
from ddigraph.logging import get_logger

if TYPE_CHECKING:
    import pandas as pd

logger = get_logger(__name__)


@dataclass(slots=True)
class GraphFrames:
    """The graph as three DataFrames.

    Attributes:
        nodes: One row per node: ``key``, ``node_labels``, ``identity`` and
            the rest of :data:`ddigraph.lens.pandas.NODE_COLUMNS`, then a
            column per owned property -- so a given row leaves most columns
            empty.
        memberships: One row per node and dataset that holds it.
        relationships: One row per relationship.
    """

    nodes: pd.DataFrame
    memberships: pd.DataFrame
    relationships: pd.DataFrame

    def of(self, label: str) -> pd.DataFrame:
        """Return the nodes of one type, with only the columns it uses.

        Args:
            label: A node label such as ``"Variable"``.

        Returns:
            The rows whose ``node_labels`` hold the label, minus every
            column that is empty for all of them.
        """
        rows = self.nodes[self.nodes["node_labels"].map(lambda labels: label in labels)]
        return rows.dropna(axis="columns", how="all").reset_index(drop=True)


def to_dataframes(
    source: GraphSource,
    *,
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    huge_tree: bool = False,
) -> GraphFrames:
    """Build node, membership and relationship DataFrames from a DDI or RDF source.

    Args:
        source: A DDI XML path, an RDF path, or an IR stream.
        flavor: Force a DDI flavor. DDI XML only.
        dataset_id: The dataset the nodes join; for DDI XML it defaults to
            the file name.
        dataset_name: A readable name for the Dataset node. DDI XML only.
        chunk_size: Nodes per streamed chunk. DDI XML only.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``). DDI XML only.

    Returns:
        GraphFrames: The three frames.

    Raises:
        ImportError: If ``pandas`` is not installed.
        ValueError: If the source cannot be read as an IR stream.
    """
    from ddigraph.lens.pandas import PandasLens

    try:
        lens = PandasLens()
    except ImportError as exc:
        raise ImportError(
            "The pandas backend needs pandas, which is optional. "
            'Install it with: pip install "ddigraph[pandas]"'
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
        "Built pandas DataFrames",
        extra={"nodes": result.nodes, "relationships": result.relationships},
    )
    return GraphFrames(
        nodes=lens.nodes, memberships=lens.memberships, relationships=lens.relationships
    )


__all__ = ["GraphFrames", "to_dataframes"]
