"""File export for DDI graphs: RDF, JSON, CSV, Arrow and neo4j-admin import files.

Every format writes the canonical graph IR that :func:`ddigraph.ir.parse`
reads from the file, for DDI Codebook, DDI-Lifecycle and DDI-CDI alike:

* ``turtle``, ``ntriples``, ``jsonld`` and ``rdfxml`` write the graph of an
  RDF lens (:mod:`ddigraph.lens.rdf`) the stream was written to, so
  :func:`ddigraph.rdf.reader.read_graph` reads an export back. Every node's
  IRI is its identity's text form.
* ``json`` writes one file: a summary, the nodes and the relationships.
* ``csv`` writes ``nodes.csv`` and ``relationships.csv`` into
  ``destination``, treated as a directory, because a graph does not fit one
  rectangle.
* ``arrow`` writes the same two tables as Arrow IPC files, ``nodes.arrow``
  and ``relationships.arrow``, with the same columns and rows, except that a
  list stays a list and a number a number. It needs the ``arrow`` extra
  (pyarrow).
* ``neo4j-import`` writes the files ``neo4j-admin database import full``
  reads to build a new Neo4j database, and ``import.sh``, the command that
  imports them (see below).

In JSON, CSV and Arrow a node is its ``key``, type label, ``identity`` (the
text form, :func:`ddigraph.urn.text`), provenance (``source``, ``flavor``,
``line``), ``unresolved`` (a stub's reason) and properties; a relationship
is its ``start`` and ``end`` keys, ``type``, ``ordinal``, ``resolution`` and
properties. The type label is ``label`` in JSON, where the properties have
their own object, and ``node_label`` in CSV and Arrow, where they share the
row and most nodes have a ``label`` property. A
:class:`~ddigraph.ir.model.Text` is its value and its language:
``{"value", "lang"}`` in JSON, columns ``p`` and ``p_lang`` in CSV and
Arrow. In CSV a list is joined with ``|``. Nodes come sorted by key, the
Dataset node first, and relationships by ``(start, type, end, ordinal)``,
so an export does not depend on the chunk size.

The ``neo4j-import`` files hold what :class:`~ddigraph.lens.neo4j.Neo4jLens`
writes for the stream, and the stream must pass the same checks
(:mod:`ddigraph.lens.memory`). ``nodes.csv`` has each node's ``key``
(``key:ID``), its labels (``:LABEL``: ``DDINode``, its type label, and
``Unresolved`` on a stub), ``identity``, ``content_hash`` (a stub has its
``unresolved_reason`` instead), the Dataset node's own ``source``,
``flavor`` and ``line``, and a typed column for each property of the spec,
a text ``p`` as ``p`` and ``p_lang``. ``relationships.csv`` has an
``IN_DATASET`` edge from each node to the Dataset node, with the node's
provenance, and then the stream's relationships, ``HAS_ENTRY_POINT``
included, with their ``ordinal`` and ``resolution``. Labels and list items
are joined with U+001F, and a list becomes a string array, so a list must
hold strings, none of which holds U+001F. XML does not allow that
character, but a parse that reads past XML errors reads ``&#x1F;`` as it.
The columns come from the spec, so this format streams: memory stays flat
however large the file. The rows come in stream order, which the chunk size
does not change. The import creates no constraint or index: run ``ddigraph
bootstrap`` once the database is started.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from ddigraph import ir, urn
from ddigraph.ir.detect import normalize_dataset_id
from ddigraph.ir.model import (
    DATASET_LOCAL_ID,
    GraphChunk,
    Node,
    Provenance,
    Relationship,
    Text,
    Value,
)
from ddigraph.lens.memory import (
    DATASET_LABEL,
    MEMBERSHIP_TYPE,
    check_node,
    check_relationship,
    edge_id,
    edge_order,
)
from ddigraph.logging import get_logger
from ddigraph.paths import default_dataset_id, validate_readable_xml_path
from ddigraph.schema._generated import model

logger = get_logger(__name__)

#: Export format -> the ``rdflib`` serializer name it corresponds to.
RDF_FORMATS: dict[str, str] = {
    "turtle": "turtle",
    "ntriples": "nt",
    "jsonld": "json-ld",
    "rdfxml": "xml",
}

#: Formats that do not go through ``rdflib`` and need no optional extra.
PLAIN_FORMATS: tuple[str, ...] = ("json", "csv", "neo4j-import")

#: Every value accepted by ``--format``; ``arrow`` needs the ``arrow`` extra.
FORMATS: tuple[str, ...] = (*RDF_FORMATS, *PLAIN_FORMATS, "arrow")

#: Formats that write a directory of files rather than one file.
DIRECTORY_FORMATS: tuple[str, ...] = ("csv", "neo4j-import", "arrow")

#: Conventional file extension per format, used to suggest an output name.
EXTENSIONS: dict[str, str] = {
    "turtle": ".ttl",
    "ntriples": ".nt",
    "jsonld": ".jsonld",
    "rdfxml": ".rdf",
    "json": ".json",
}

#: The first columns of ``nodes.csv`` and ``relationships.csv``; properties follow, sorted.
#: No property of the spec has one of these names, so a property never overwrites one.
NODE_COLUMNS = ("key", "node_label", "identity", "source", "flavor", "line", "unresolved")
RELATIONSHIP_COLUMNS = ("start", "type", "end", "ordinal", "resolution")

#: The ``neo4j-admin database import full`` options the ``neo4j-import`` files need:
#: labels and list items are joined with U+001F, and a text may hold a line break.
IMPORT_OPTIONS = ("--array-delimiter=U+001F", "--multiline-fields=true")

#: Joins the labels and the list items of a ``neo4j-import`` cell.
_ARRAY_DELIMITER = "\x1f"

#: The ``neo4j-admin`` column type of each property type; a ``str`` or ``text``
#: column is a string, the default, and a list is a string array.
_IMPORT_TYPES = {"int": "long", "float": "double", "bool": "boolean", "list": "string[]"}

#: ``import.sh``: the command that imports the files beside it. It runs in their folder,
#: since ``neo4j-admin`` reads a ``=`` or ``,`` in a ``--nodes`` path as labels or a second
#: file; the report goes where it would without the ``cd``.
_IMPORT_SCRIPT = f"""#!/bin/sh
# Import the graph in this folder into a new Neo4j 5 database with neo4j-admin.
# Written by ddigraph export --format neo4j-import.
# Usage: sh import.sh [DATABASE]    (default: neo4j)
start=$PWD
cd "$(dirname "$0")" || exit 1
exec neo4j-admin database import full \\
  --nodes=nodes.csv \\
  --relationships=relationships.csv \\
  --report-file="$start/import.report" \\
  {" ".join(IMPORT_OPTIONS)} \\
  "${{1:-neo4j}}"
"""


@dataclass(slots=True)
class ExportResult:
    """Summary of one :func:`export` call.

    Attributes:
        path: Where the output was written: a file, or a directory for the
            :data:`DIRECTORY_FORMATS`.
        format: The format written.
        nodes: Number of nodes in the stream, stubs included.
        relationships: Number of relationships in the stream.
        triples: Number of RDF triples emitted, or ``None`` for the other formats.
    """

    path: Path
    format: str
    nodes: int
    relationships: int
    triples: int | None = None


def export(
    source: str | Path,
    destination: str | Path,
    *,
    format: str = "turtle",
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    huge_tree: bool = False,
    memory_limit: int = 256 * 2**20,
    engine: ir.Engine = "auto",
) -> ExportResult:
    """Export a DDI file to disk.

    Args:
        source: Path to a DDI Codebook, DDI-L FragmentInstance or DDI-CDI file.
        destination: Output file, or output directory when ``format`` is one
            of :data:`DIRECTORY_FORMATS`.
        format: One of :data:`FORMATS`.
        flavor: Force a DDI flavor instead of sniffing the file.
        dataset_id: The dataset the nodes belong to; defaults to the file
            name (:func:`ddigraph.paths.default_dataset_id`). Surrounding
            whitespace is dropped, as :func:`ddigraph.ir.parse` does.
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per streamed chunk.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``).
        memory_limit: The bytes the parse may use for sorting
            (``Settings.memory_limit_mb``, in MB).
        engine: Which code reads the file (``Settings.engine``; see
            :func:`ddigraph.ir.parse`).

    Returns:
        ExportResult: What was written, and how much of it.

    Raises:
        ValueError: If ``format`` is not one of :data:`FORMATS`, the source
            is not a readable file, or it cannot be read as a graph (see
            :func:`ddigraph.ir.parse`). For ``neo4j-import``, also if the
            stream breaks a rule of :mod:`ddigraph.lens.memory` or a list
            holds something other than strings; the files may then be
            partly written.
        ImportError: If an RDF format is requested without ``rdflib``,
            ``arrow`` without ``pyarrow``, or the ``rust`` engine without
            ``ddigraph-core``.
    """
    if format not in FORMATS:
        raise ValueError(f"Unknown export format {format!r}. Expected one of: {', '.join(FORMATS)}")

    out = Path(destination)
    validate_readable_xml_path(source)
    target = normalize_dataset_id(default_dataset_id(source) if dataset_id is None else dataset_id)
    chunks = ir.parse(
        source,
        flavor=flavor,
        dataset_id=target,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        huge_tree=huge_tree,
        memory_limit=memory_limit,
        engine=engine,
    )

    if format in RDF_FORMATS:
        result = _export_rdf(chunks, out, format=format)
    elif format == "json":
        result = _export_json(chunks, out)
    elif format == "csv":
        result = _export_csv(chunks, out)
    elif format == "arrow":
        result = _export_arrow(chunks, out)
    else:
        result = _export_neo4j_import(chunks, out, dataset_id=target)

    logger.info(
        "Exported DDI graph",
        extra={
            "source": str(source),
            "destination": str(result.path),
            "format": format,
            "nodes": result.nodes,
            "relationships": result.relationships,
        },
    )
    return result


def _counted(chunks: Iterable[GraphChunk], tally: dict[str, int]) -> Iterator[GraphChunk]:
    """Pass chunks through while counting, so nothing is buffered twice."""
    for chunk in chunks:
        tally["nodes"] += len(chunk.nodes)
        tally["relationships"] += len(chunk.relationships)
        yield chunk


def _export_rdf(chunks: Iterable[GraphChunk], destination: Path, *, format: str) -> ExportResult:
    """Write the stream to an RDF lens, to the dataset its Dataset node names, and serialise."""
    from ddigraph.rdf.writer import build_graph

    tally = {"nodes": 0, "relationships": 0}
    graph = build_graph(_counted(chunks, tally))

    destination.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(destination=str(destination), format=RDF_FORMATS[format], encoding="utf-8")

    return ExportResult(
        path=destination,
        format=format,
        nodes=tally["nodes"],
        relationships=tally["relationships"],
        triples=len(graph),
    )


def _sorted(chunks: Iterable[GraphChunk]) -> tuple[list[Node], list[Relationship]]:
    """Return the stream's nodes and relationships in the order the exports write them."""
    nodes: list[Node] = []
    relationships: list[Relationship] = []
    for chunk in chunks:
        nodes.extend(chunk.nodes)
        relationships.extend(chunk.relationships)
    nodes.sort(key=lambda node: (node.label != DATASET_LABEL, node.key))
    relationships.sort(key=lambda rel: edge_order(edge_id(rel)))
    return nodes, relationships


def _node_record(node: Node) -> dict[str, object]:
    """Return a node as the JSON export writes it."""
    provenance = node.provenance
    return {
        "key": node.key,
        "label": node.label,
        "identity": urn.text(node.identity),
        "provenance": None
        if provenance is None
        else {"source": provenance.source, "flavor": provenance.flavor, "line": provenance.line},
        "unresolved": node.unresolved,
        "properties": _json_properties(node.properties),
    }


def _relationship_record(rel: Relationship) -> dict[str, object]:
    """Return a relationship as the JSON export writes it."""
    return {
        "start": rel.start,
        "type": rel.type,
        "end": rel.end,
        "ordinal": rel.ordinal,
        "resolution": rel.resolution,
        "properties": _json_properties(rel.properties),
    }


def _json_properties(properties: Mapping[str, Value]) -> dict[str, object]:
    """Return properties sorted by name, each Text as ``{"value", "lang"}``."""
    return {
        name: {"value": value.value, "lang": value.lang} if isinstance(value, Text) else value
        for name, value in sorted(properties.items())
    }


def _export_json(chunks: Iterable[GraphChunk], destination: Path) -> ExportResult:
    """Write one JSON document holding a summary, the nodes and the relationships."""
    nodes, relationships = _sorted(chunks)
    payload = {
        "summary": {
            "nodes": len(nodes),
            "relationships": len(relationships),
            "nodes_by_label": dict(sorted(Counter(node.label for node in nodes).items())),
            "relationships_by_type": dict(
                sorted(Counter(rel.type for rel in relationships).items())
            ),
        },
        "nodes": [_node_record(node) for node in nodes],
        "relationships": [_relationship_record(rel) for rel in relationships],
    }

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return ExportResult(
        path=destination, format="json", nodes=len(nodes), relationships=len(relationships)
    )


def _export_csv(chunks: Iterable[GraphChunk], destination: Path) -> ExportResult:
    """Write ``nodes.csv`` and ``relationships.csv`` into a directory.

    Node types do not share a column set, so the property columns are the
    sorted union of every one seen. That needs all rows in hand before the
    first is written, which is why this path buffers where the RDF path
    streams.
    """
    nodes, relationships = _sorted(chunks)
    destination.mkdir(parents=True, exist_ok=True)
    _write_csv(destination / "nodes.csv", NODE_COLUMNS, [_node_row(node) for node in nodes])
    _write_csv(
        destination / "relationships.csv",
        RELATIONSHIP_COLUMNS,
        [_relationship_row(rel) for rel in relationships],
    )
    return ExportResult(
        path=destination, format="csv", nodes=len(nodes), relationships=len(relationships)
    )


def _export_arrow(chunks: Iterable[GraphChunk], destination: Path) -> ExportResult:
    """Write ``nodes.arrow`` and ``relationships.arrow``: the CSV export's tables, typed.

    Raises:
        ImportError: If ``pyarrow`` is not installed; nothing is read then.
    """
    try:
        import pyarrow  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "Arrow export needs pyarrow, which is an optional extra. "
            'Install it with: pip install "ddigraph[arrow]"'
        ) from exc

    nodes, relationships = _sorted(chunks)
    destination.mkdir(parents=True, exist_ok=True)
    _write_arrow(destination / "nodes.arrow", NODE_COLUMNS, [_node_row(node) for node in nodes])
    _write_arrow(
        destination / "relationships.arrow",
        RELATIONSHIP_COLUMNS,
        [_relationship_row(rel) for rel in relationships],
    )
    return ExportResult(
        path=destination, format="arrow", nodes=len(nodes), relationships=len(relationships)
    )


def _node_row(node: Node) -> dict[str, object]:
    """Return a node as a row of ``nodes.csv`` and ``nodes.arrow``."""
    row: dict[str, object] = {
        "key": node.key,
        "node_label": node.label,
        "identity": urn.text(node.identity),
        "unresolved": node.unresolved,
    }
    return row | _provenance(node.provenance) | _properties(node.properties)


def _relationship_row(rel: Relationship) -> dict[str, object]:
    """Return a relationship as a row of ``relationships.csv`` and ``relationships.arrow``."""
    row: dict[str, object] = {
        "start": rel.start,
        "type": rel.type,
        "end": rel.end,
        "ordinal": rel.ordinal,
        "resolution": rel.resolution,
    }
    return row | _properties(rel.properties)


def _provenance(provenance: Provenance | None) -> dict[str, object]:
    """Return a provenance as the cells ``source``, ``flavor`` and ``line``; None as none."""
    if provenance is None:
        return {}
    return {"source": provenance.source, "flavor": provenance.flavor, "line": provenance.line}


def _properties(properties: Mapping[str, Value]) -> dict[str, object]:
    """Return properties as cells: a Text ``p`` is ``p`` and ``p_lang``, the rest as they are."""
    cells: dict[str, object] = {}
    for name, value in properties.items():
        if isinstance(value, Text):
            cells[name] = value.value
            cells[f"{name}_lang"] = value.lang
        else:
            cells[name] = value
    return cells


def _columns(first: tuple[str, ...], rows: list[dict[str, object]]) -> list[str]:
    """Return ``first``, then every other column the rows have, sorted."""
    return [*first, *sorted({column for row in rows for column in row} - set(first))]


def _write_csv(path: Path, first: tuple[str, ...], rows: list[dict[str, object]]) -> None:
    """Write rows under ``first`` and then every other column seen, sorted; None is empty."""
    columns = _columns(first, rows)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: _csv_value(row.get(column)) for column in columns})


def _csv_value(value: object) -> object:
    """Return a cell: empty for None, a list joined with ``|``, the value otherwise."""
    if value is None:
        return ""
    if isinstance(value, list):
        return "|".join(str(item) for item in value)
    return value


def _write_arrow(path: Path, first: tuple[str, ...], rows: list[dict[str, object]]) -> None:
    """Write rows as an Arrow IPC file, with the columns :func:`_write_csv` gives them.

    Each column's type is the one pyarrow reads from its values, so a list is
    a list and a number a number; a column with no value is of type null.
    """
    import pyarrow as pa
    import pyarrow.ipc

    columns = _columns(first, rows)
    table = pa.table({column: [row.get(column) for row in rows] for column in columns})
    with pa.OSFile(str(path), "wb") as sink, pyarrow.ipc.new_file(sink, table.schema) as writer:
        writer.write_table(table)


def _import_columns(properties: Iterable[model.Property]) -> list[tuple[str, str]]:
    """Return the ``(cell, header)`` of each property column, sorted by property name.

    A ``text`` property ``p`` is two string columns, ``p`` and ``p_lang``, as
    the Neo4j lens writes it.
    """
    kinds = {prop.name: prop.type for prop in properties}
    columns: list[tuple[str, str]] = []
    for name, kind in sorted(kinds.items()):
        if kind == "text":
            columns += [(name, name), (f"{name}_lang", f"{name}_lang")]
        elif kind in _IMPORT_TYPES:
            columns.append((name, f"{name}:{_IMPORT_TYPES[kind]}"))
        else:
            columns.append((name, name))
    return columns


#: The ``(cell, header)`` of each column of the ``neo4j-import`` ``nodes.csv``.
_IMPORT_NODE_COLUMNS = (
    ("key", "key:ID"),
    ("labels", ":LABEL"),
    ("identity", "identity"),
    ("content_hash", "content_hash"),
    ("unresolved_reason", "unresolved_reason"),
    ("source", "source"),
    ("flavor", "flavor"),
    ("line", "line:long"),
    *_import_columns(prop for props in model.NODE_PROPERTIES.values() for prop in props),
)
#: The ``(cell, header)`` of each column of the ``neo4j-import`` ``relationships.csv``.
_IMPORT_RELATIONSHIP_COLUMNS = (
    ("start", ":START_ID"),
    ("end", ":END_ID"),
    ("type", ":TYPE"),
    ("ordinal", "ordinal:long"),
    ("resolution", "resolution"),
    *_import_columns(prop for rel in model.RELATIONSHIPS for prop in rel.properties),
)


def _export_neo4j_import(
    chunks: Iterable[GraphChunk], destination: Path, *, dataset_id: str
) -> ExportResult:
    """Write ``nodes.csv``, ``relationships.csv`` and ``import.sh`` as the stream comes.

    Each node's ``IN_DATASET`` edge is written as the node comes. A stream
    gives every node before its relationships, so the rows of a stream come
    in the same order whatever its chunk size.
    """
    dataset = urn.key(urn.Scoped(dataset_id, DATASET_LOCAL_ID))
    destination.mkdir(parents=True, exist_ok=True)
    nodes = relationships = 0
    with (
        (destination / "nodes.csv").open("w", newline="", encoding="utf-8") as node_file,
        (destination / "relationships.csv").open("w", newline="", encoding="utf-8") as edge_file,
    ):
        node_rows = _import_writer(node_file, _IMPORT_NODE_COLUMNS)
        edge_rows = _import_writer(edge_file, _IMPORT_RELATIONSHIP_COLUMNS)
        for chunk in chunks:
            for node in chunk.nodes:
                node_rows(_import_node(node, dataset_id))
                if node.label != DATASET_LABEL:
                    membership = {"start": node.key, "end": dataset, "type": MEMBERSHIP_TYPE}
                    edge_rows(membership | _provenance(node.provenance))
            for rel in chunk.relationships:
                check_relationship(rel)
                edge_rows(_relationship_row(rel))
            nodes += len(chunk.nodes)
            relationships += len(chunk.relationships)
    (destination / "import.sh").write_text(_IMPORT_SCRIPT, encoding="utf-8", newline="\n")
    return ExportResult(
        path=destination, format="neo4j-import", nodes=nodes, relationships=relationships
    )


def _import_node(node: Node, dataset_id: str) -> dict[str, object]:
    """Return a node's cells in ``nodes.csv``: what the Neo4j lens sets on it.

    Raises:
        ValueError: If the node breaks a rule of :mod:`ddigraph.lens.memory`.
    """
    check_node(node, dataset_id)
    labels = [model.NODE_LABEL, node.label]
    row: dict[str, object] = {"key": node.key, "identity": urn.text(node.identity)}
    if node.unresolved is None:
        row["content_hash"] = urn.content_hash(dict[str, object](node.properties))
        row |= _properties(node.properties)
    else:
        labels.append(model.STUB_LABEL)
        row["unresolved_reason"] = node.unresolved
    if node.label == DATASET_LABEL:
        row |= _provenance(node.provenance)
    return row | {"labels": labels}


def _import_writer(
    handle: TextIO, columns: tuple[tuple[str, str], ...]
) -> Callable[[dict[str, object]], None]:
    """Write the header to ``handle``, and return what writes a row of cells under it.

    A string is quoted, so an empty one stays a value; a missing cell is
    left empty, which ``neo4j-admin`` reads as no property.
    """
    handle.write(",".join(header for _, header in columns) + "\n")
    writer = csv.writer(handle, quoting=csv.QUOTE_STRINGS, lineterminator="\n")

    def write(row: dict[str, object]) -> None:
        writer.writerow([_import_cell(row.get(cell)) for cell, _ in columns])

    return write


def _import_cell(value: object) -> object:
    """Return a ``neo4j-import`` cell: a list joined with U+001F, the value otherwise.

    Raises:
        ValueError: If a list holds something other than strings, which a
            string array column would change, or a string that holds
            U+001F, which the import would split.
    """
    if not isinstance(value, list):
        return value
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"neo4j-import writes a list as strings, so it cannot hold {value!r}")
    if any(_ARRAY_DELIMITER in item for item in value):
        raise ValueError(
            f"neo4j-import joins a list's items with U+001F, so no item can hold it: {value!r}"
        )
    return _ARRAY_DELIMITER.join(value)


__all__ = [
    "DIRECTORY_FORMATS",
    "EXTENSIONS",
    "FORMATS",
    "IMPORT_OPTIONS",
    "NODE_COLUMNS",
    "PLAIN_FORMATS",
    "RDF_FORMATS",
    "RELATIONSHIP_COLUMNS",
    "ExportResult",
    "export",
]
