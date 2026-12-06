"""Write the graph to backends other than Neo4j.

Each module writes the canonical graph IR to one target:

* :mod:`ddigraph.backends.networkx` -- an in-memory ``nx.MultiDiGraph``,
  through :class:`ddigraph.lens.networkx.NetworkXLens`.
* :mod:`ddigraph.backends.pandas` -- node, membership and relationship
  DataFrames, through :class:`ddigraph.lens.pandas.PandasLens`.
* :mod:`ddigraph.backends.gremlin` -- upserts into any TinkerPop server.

They share one input contract, :func:`graph_chunks`: a DDI XML file, an RDF
file ddigraph wrote, or an IR stream you already have. Every stream starts
with its Dataset node, which names the dataset :func:`write` adds the
stream's nodes to.

Every backend library is an optional extra and is imported only when it is
used, so ``import ddigraph.backends.networkx`` works on a base install and
fails only when called.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from ddigraph.lens import WriteResult
from ddigraph.lens.memory import DATASET_LABEL

if TYPE_CHECKING:
    from ddigraph.ir import Engine
    from ddigraph.ir.model import GraphChunk
    from ddigraph.lens import Lens

#: What every backend accepts: a path, or an IR stream.
GraphSource = str | Path | Iterable["GraphChunk"]


def graph_chunks(
    source: GraphSource,
    *,
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    huge_tree: bool = False,
    memory_limit: int = 256 * 2**20,
    engine: Engine = "auto",
) -> Iterator[GraphChunk]:
    """Stream IR chunks from a DDI XML file, an RDF file, or an existing stream.

    RDF is recognised by extension, exactly as ``ddigraph load`` does, so a
    Turtle export round-trips into any backend.

    Args:
        source: A DDI XML path, an RDF path, or an IR stream.
        flavor: Force a DDI flavor. DDI XML only.
        dataset_id: The dataset to read: for DDI XML it defaults to the file
            name, and an RDF file must then hold one dataset.
        dataset_name: A readable name for the Dataset node. DDI XML only.
        chunk_size: Nodes per chunk. DDI XML only.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``). DDI XML only.
        memory_limit: The bytes the parse may use for sorting
            (``Settings.memory_limit_mb``, in MB). DDI XML only.
        engine: Which code reads the file (``Settings.engine``; see
            :func:`ddigraph.ir.parse`). DDI XML only.

    Yields:
        GraphChunk: The stream, starting with its Dataset node.
    """
    if not isinstance(source, (str, Path)):
        yield from source
        return

    from ddigraph.validation import is_rdf_path

    if is_rdf_path(source):
        from ddigraph.rdf.reader import read_graph

        yield from read_graph(source, dataset_id=dataset_id)
        return

    from ddigraph.graph.view import iter_graph

    yield from iter_graph(
        source,
        flavor=flavor,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        huge_tree=huge_tree,
        memory_limit=memory_limit,
        engine=engine,
    )


def dataset_of(chunk: GraphChunk) -> str:
    """Return the dataset a stream belongs to, from its first chunk.

    Args:
        chunk: The first chunk of a stream.

    Returns:
        The ``dataset_id`` of the Dataset node the chunk starts with.

    Raises:
        ValueError: If the chunk does not start with a Dataset node.
    """
    first = chunk.nodes[0] if chunk.nodes else None
    if first is None or first.label != DATASET_LABEL:
        raise ValueError("The stream does not start with its Dataset node; pass dataset_id")
    return str(first.properties["dataset_id"])


def stream_dataset(source: GraphSource, dataset_id: str | None) -> str | None:
    """Return the dataset to write a :func:`graph_chunks` stream to.

    A file's stream starts with its Dataset node, which names the dataset as
    the reader normalised it (``" survey "`` becomes ``"survey"``), so a
    path gives None. A stream the caller made keeps ``dataset_id``, which it
    may need for want of a Dataset node.

    Args:
        source: What :func:`graph_chunks` read.
        dataset_id: The ``dataset_id`` the caller passed.

    Returns:
        The ``dataset_id`` argument for :func:`write`.
    """
    return None if isinstance(source, (str, Path)) else dataset_id


def write(
    lens: Lens, chunks: Iterable[GraphChunk], *, dataset_id: str | None = None
) -> WriteResult:
    """Write a stream to a lens.

    Args:
        lens: The lens.
        chunks: The stream.
        dataset_id: The dataset the stream's nodes join; when None, the one
            its first chunk names (:func:`dataset_of`).

    Returns:
        What the lens wrote; nothing for an empty stream.

    Raises:
        ValueError: If the dataset is not given and the stream does not
            start with its Dataset node, or the lens refuses the stream.
    """
    stream = iter(chunks)
    first = next(stream, None)
    if first is None:
        return WriteResult()
    dataset = dataset_of(first) if dataset_id is None else dataset_id
    return lens.write(itertools.chain([first], stream), dataset_id=dataset)


def flatten(value: object) -> object:
    """Render a list as one ``|``-joined string; pass anything else through.

    The convention the CSV export already uses. Backends that cannot store a
    list -- GraphML files, most Gremlin providers -- need it.
    """
    if isinstance(value, (list, tuple, set)):
        return "|".join(str(item) for item in value)
    return value


__all__ = ["GraphSource", "dataset_of", "flatten", "graph_chunks", "stream_dataset", "write"]
