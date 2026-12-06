"""Read an RDF file that ddigraph wrote back into the canonical graph IR.

:func:`read_graph` parses the file and reads one dataset back through the
RDF lens (:class:`ddigraph.lens.rdf.RDFLens`), so it reads exactly what an
RDF export (``ddigraph export --format turtle``, or any ``RDFLens`` graph)
holds, and refuses what the lens refuses: an IRI that is not an identity,
a key that disagrees with its IRI, two values where the lens writes one.
The lens is imported when a file is read, since it imports this package.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from ddigraph.ir.model import GraphChunk
from ddigraph.lens.memory import DATASET_LABEL
from ddigraph.logging import get_logger
from ddigraph.rdf.vocabulary import project_class_iri
from ddigraph.utils.parsing import secure_iterparse

if TYPE_CHECKING:
    from rdflib import Graph

logger = get_logger(__name__)

#: Serialisation name per file extension, for callers that do not say.
EXTENSION_FORMATS: dict[str, str] = {
    ".ttl": "turtle",
    ".turtle": "turtle",
    ".nt": "nt",
    ".n3": "n3",
    ".jsonld": "json-ld",
    ".json": "json-ld",
    ".rdf": "xml",
    ".xml": "xml",
    ".owl": "xml",
}

# The rdflib parsers that read XML with expat, which expands the entities a
# DOCTYPE declares, and those that fetch a JSON-LD @context they are given.
_XML_FORMATS = frozenset({"xml", "application/rdf+xml", "trix", "application/trix"})
_JSON_LD_FORMATS = frozenset({"json-ld", "application/ld+json"})


def read_graph(
    source: str | Path,
    *,
    format: str | None = None,
    dataset_id: str | None = None,
) -> Iterator[GraphChunk]:
    """Stream one dataset of an RDF file as IR chunks.

    Args:
        source: A Turtle, N-Triples, JSON-LD or RDF/XML file that ddigraph
            wrote.
        format: The serialisation, as ``rdflib`` names it; inferred from the
            file extension when None.
        dataset_id: The dataset to read; None reads the file's only one.

    Returns:
        The chunks. The first starts with the dataset's Dataset node, whose
        ``dataset_id`` property names it.

    Raises:
        ValueError: If the path is not a readable file, the file holds no
            dataset ``dataset_id`` (or, when it is None, not exactly one),
            or, as the stream is read, the graph holds what the RDF lens
            refuses.
        ImportError: If ``rdflib`` is not installed.
    """
    from ddigraph.lens.rdf import RDFLens

    path = Path(source)
    if not path.is_file():
        raise ValueError(f"RDF path must reference a readable file: {path}")
    graph = _parse(path, format)
    held = datasets(graph)
    if dataset_id is None:
        if len(held) != 1:
            raise ValueError(
                f"{path} holds {len(held)} datasets {held}; name the one to read with dataset_id"
            )
        dataset_id = held[0]
    elif dataset_id not in held:
        raise ValueError(f"{path} holds no dataset {dataset_id!r}; it holds {held}")
    logger.info(
        "Read RDF graph", extra={"path": str(path), "triples": len(graph), "dataset_id": dataset_id}
    )
    return RDFLens(graph).read(dataset_id=dataset_id)


def datasets(graph: Graph) -> list[str]:
    """Return the IDs of the datasets an RDF lens graph holds.

    Args:
        graph: A graph laid out as :mod:`ddigraph.lens.rdf` says.

    Returns:
        The ``dataset_id`` of each Dataset node, sorted.
    """
    from rdflib import URIRef
    from rdflib.namespace import RDF

    from ddigraph.lens.rdf import predicate

    named = URIRef(predicate("dataset_id", DATASET_LABEL))
    nodes = graph.subjects(RDF.type, URIRef(project_class_iri(DATASET_LABEL)))
    return sorted({str(value) for node in nodes for value in graph.objects(node, named)})


def _parse(path: Path, format: str | None) -> Graph:
    """Parse a file into an ``rdflib.Graph``.

    Raises:
        ValueError: If an XML file has a DOCTYPE, or a JSON-LD file names a
            context to fetch (an ``@context`` string or an ``@import``):
            ddigraph writes neither, and rdflib would expand the DOCTYPE's
            entities or fetch the context, from the network or a local file.
    """
    try:
        from rdflib import Graph as RDFGraph
        from rdflib.util import guess_format
    except ImportError as exc:  # pragma: no cover - exercised by the CLI path
        raise ImportError(
            "Reading RDF needs rdflib, which is an optional extra. "
            'Install it with: pip install "ddigraph[rdf]"'
        ) from exc

    graph = RDFGraph()
    resolved = format or EXTENSION_FORMATS.get(path.suffix.lower()) or guess_format(str(path))
    if resolved in _XML_FORMATS and _has_doctype(path):
        raise ValueError(f"{path} has a DOCTYPE; ddigraph reads RDF/XML without one")
    if resolved in _JSON_LD_FORMATS:
        _refuse_remote_contexts(path, json.loads(path.read_bytes()))
    if resolved is None:
        # Unknown extension: let rdflib sniff rather than assume Turtle and
        # fail with a syntax error pointing at the wrong parser.
        graph.parse(str(path))
    else:
        graph.parse(str(path), format=resolved)
    return graph


def _has_doctype(path: Path) -> bool:
    """Return whether an XML file has a DOCTYPE, which comes before its root element.

    Only the file's start, up to the root's start tag, is checked, so
    libxml2's size limits, which rdflib's parser does not have, do not
    apply to the text after it.
    """
    with path.open("rb") as stream:
        _, root = next(secure_iterparse(stream, events=("start",)))
    return bool(root.getroottree().docinfo.doctype)


def _refuse_remote_contexts(path: Path, value: object) -> None:
    """Refuse a JSON-LD document that names a context to fetch, at any depth."""
    if isinstance(value, list):
        for item in value:
            _refuse_remote_contexts(path, item)
    elif isinstance(value, dict):
        if "@import" in value or _names_a_file(value.get("@context")):
            raise ValueError(f"{path} names a JSON-LD context to fetch; ddigraph reads none")
        for item in value.values():
            _refuse_remote_contexts(path, item)


def _names_a_file(context: object) -> bool:
    """Return whether an ``@context`` holds a string, in lists at any depth, as rdflib reads it."""
    return isinstance(context, str) or (
        isinstance(context, list) and any(_names_a_file(item) for item in context)
    )


__all__ = ["EXTENSION_FORMATS", "datasets", "read_graph"]
