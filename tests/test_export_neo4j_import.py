"""``ddigraph export --format neo4j-import``: the files ``neo4j-admin database import full`` reads.

These tests read the files back the way ``neo4j-admin`` does: a typed header,
an empty cell is no property, and labels and list items are split on U+001F.
``tests/test_neo4j_import_live.py`` runs the real import in Docker.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ddigraph import cli, exporter as export_mod, ir, urn
from ddigraph.exporter import IMPORT_OPTIONS, export
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.schema._generated.model import NODE_PROPERTIES, RELATIONSHIPS

FIXTURES = Path(__file__).parent / "fixtures"
ALL = sorted(FIXTURES.glob("*.xml"))

#: A Codebook file whose values are hard on CSV: quotes, commas, line breaks,
#: ``;``, ``|``, a backslash and languages, with lists, stubs and ordinals.
TRICKY = """<?xml version="1.0" encoding="UTF-8"?>
<codeBook xmlns:r="ddi:reusable:3_3">
  <stdyDscr ID="s1">
    <citation><titlStmt><titl xml:lang="fr">Étude « un », "deux"; trois|quatre \\ cinq
seconde ligne</titl></titlStmt></citation>
  </stdyDscr>
  <instrument ID="i1">
    <InstrumentName>Q, "1"</InstrumentName>
    <ExternalInstrumentLocation>https://example.com/a;b|c</ExternalInstrumentLocation>
    <ExternalInstrumentLocation>"quoted",x</ExternalInstrumentLocation>
    <FieldedLanguages>fr</FieldedLanguages>
    <FieldedLanguages>en</FieldedLanguages>
    <ControlConstructReference><r:ID>cc-missing</r:ID></ControlConstructReference>
  </instrument>
  <dataDscr>
    <var ID="v1" name="x;y">
      <labl xml:lang="en">A "label", with
a line break</labl>
      <r:OtherReference><r:URN>urn:ddi:a;b|c</r:URN></r:OtherReference>
      <catgry ID="c1"><catValu>1</catValu></catgry>
      <catgry><catValu>2</catValu><labl>no id</labl></catgry>
    </var>
    <var ID="v2"><labl>Second</labl></var>
  </dataDscr>
  <varGrp ID="vg1" var="v2 v1 nope"><labl>Group</labl></varGrp>
</codeBook>
"""


def tricky(folder: Path) -> Path:
    """Write :data:`TRICKY` into ``folder`` and return its path."""
    path = folder / "tricky.xml"
    path.write_text(TRICKY, encoding="utf-8")
    return path


def _decoded(path: Path) -> list[dict[str, object]]:
    """Read an import CSV as ``neo4j-admin`` does, each row as its properties and fields."""
    records: list[dict[str, object]] = []
    with path.open(encoding="utf-8", newline="") as handle:
        rows = csv.reader(handle)
        header = next(rows)
        for row in rows:
            record: dict[str, object] = {}
            for column, cell in zip(header, row, strict=True):
                name, _, kind = column.partition(":")
                if cell == "":
                    continue
                if column == ":LABEL" or kind == "string[]":
                    record[name or column] = cell.split("\x1f")
                elif kind == "long":
                    record[name] = int(cell)
                else:
                    record[name or column] = cell
            records.append(record)
    return records


def _cells(properties: dict[str, object]) -> dict[str, object]:
    """Return properties as Neo4j holds them: a Text ``p`` is ``p`` and ``p_lang``."""
    cells: dict[str, object] = {}
    for name, value in properties.items():
        if isinstance(value, Text):
            cells[name] = value.value
            if value.lang is not None:
                cells[f"{name}_lang"] = value.lang
        else:
            cells[name] = value
    return cells


def _expected(path: Path) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Return what the Neo4j lens writes for a file: its nodes, and its edges with memberships."""
    nodes: list[dict[str, object]] = []
    edges: list[dict[str, object]] = []
    dataset = urn.key(urn.Scoped(path.stem, DATASET_LOCAL_ID))
    for chunk in ir.parse(path, dataset_id=path.stem):
        for node in chunk.nodes:
            assert node.provenance is not None
            provenance = {"source": node.provenance.source, "flavor": node.provenance.flavor}
            if node.provenance.line is not None:
                provenance["line"] = node.provenance.line  # type: ignore[assignment]
            record: dict[str, object] = {"key": node.key, "identity": urn.text(node.identity)}
            if node.unresolved is None:
                record[":LABEL"] = ["DDINode", node.label]
                record["content_hash"] = urn.content_hash(dict[str, object](node.properties))
                record |= _cells(dict(node.properties))
            else:
                record[":LABEL"] = ["DDINode", node.label, "Unresolved"]
                record["unresolved_reason"] = node.unresolved
            if node.label == "Dataset":
                record |= provenance
            else:
                edges.append({":START_ID": node.key, ":END_ID": dataset, ":TYPE": "IN_DATASET"})
                edges[-1] |= provenance
            nodes.append(record)
        for rel in chunk.relationships:
            edge: dict[str, object] = {":START_ID": rel.start, ":END_ID": rel.end}
            edge[":TYPE"] = rel.type
            if rel.ordinal is not None:
                edge["ordinal"] = rel.ordinal
            if rel.resolution is not None:
                edge["resolution"] = rel.resolution
            edges.append(edge | _cells(dict(rel.properties)))
    return nodes, edges


def _sorted(records: list[dict[str, object]]) -> list[str]:
    return sorted(json.dumps(record, sort_keys=True, ensure_ascii=False) for record in records)


@pytest.mark.parametrize("fixture", [*ALL, None], ids=lambda p: p.stem if p else "tricky")
def test_the_files_hold_what_the_neo4j_lens_writes(fixture: Path | None, tmp_path: Path) -> None:
    """Every node with its labels and typed properties, every edge, and every membership."""
    path = fixture or tricky(tmp_path)
    result = export(path, tmp_path / "out", format="neo4j-import")
    nodes, edges = _expected(path)

    assert result.format == "neo4j-import" and result.path == tmp_path / "out"
    assert result.nodes == len(nodes)
    assert result.relationships == len(edges) - (len(nodes) - 1)
    assert _sorted(_decoded(result.path / "nodes.csv")) == _sorted(nodes)
    assert _sorted(_decoded(result.path / "relationships.csv")) == _sorted(edges)


def test_the_tricky_file_has_the_values_it_is_for(tmp_path: Path) -> None:
    """Pin that the file above still holds what makes the CSV hard, so its tests mean something."""
    nodes, edges = _expected(tricky(tmp_path))
    values = [value for node in nodes for value in node.values()]

    assert ["https://example.com/a;b|c", '"quoted",x'] in values
    assert any(isinstance(value, str) and '"' in value and "\n" in value for value in values)
    assert any(":LABEL" in node and "Unresolved" in node[":LABEL"] for node in nodes)  # type: ignore[operator]
    assert {edge.get("ordinal") for edge in edges} >= {0, 1, 2}


def test_the_header_has_a_typed_column_for_every_property_of_the_spec(tmp_path: Path) -> None:
    export(FIXTURES / "codebook_sample.xml", tmp_path, format="neo4j-import")
    node_header = (tmp_path / "nodes.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
    edge_header = (tmp_path / "relationships.csv").read_text(encoding="utf-8").splitlines()[0]
    properties = {prop for props in NODE_PROPERTIES.values() for prop in props}
    typed = {"str": "", "text": "", "int": ":long", "list": ":string[]"}

    assert node_header[:8] == [
        "key:ID",
        ":LABEL",
        "identity",
        "content_hash",
        "unresolved_reason",
        "source",
        "flavor",
        "line:long",
    ]
    assert set(node_header[8:]) == {prop.name + typed[prop.type] for prop in properties} | {
        f"{prop.name}_lang" for prop in properties if prop.type == "text"
    }
    assert node_header[8:] == sorted(node_header[8:], key=lambda column: column.split(":")[0])
    assert edge_header == ":START_ID,:END_ID,:TYPE,ordinal:long,resolution,flavor,line:long,source"


def test_each_property_name_has_one_type_in_the_spec() -> None:
    """The columns are the spec's, by name, so a name must have one type."""
    kinds: dict[str, set[str]] = {}
    for props in [*NODE_PROPERTIES.values(), *(rel.properties for rel in RELATIONSHIPS)]:
        for prop in props:
            kinds.setdefault(prop.name, set()).add(prop.type)

    assert {name: types for name, types in kinds.items() if len(types) > 1} == {}


def test_the_node_columns_are_no_property_of_the_spec() -> None:
    """A property would share a column with the key, labels, hash or provenance."""
    names = {prop.name for props in NODE_PROPERTIES.values() for prop in props}
    names |= {f"{name}_lang" for name in names}

    assert not names & {"key", "identity", "content_hash", "unresolved_reason"}
    assert not names & {"source", "flavor", "line"}


def test_the_files_do_not_depend_on_the_chunk_size(tmp_path: Path) -> None:
    path = FIXTURES / "codebook_sample.xml"
    export(path, tmp_path / "small", format="neo4j-import", chunk_size=1)
    export(path, tmp_path / "large", format="neo4j-import", chunk_size=10_000)

    for name in ("nodes.csv", "relationships.csv", "import.sh"):
        assert (tmp_path / "small" / name).read_bytes() == (tmp_path / "large" / name).read_bytes()


def _stream(*nodes: Node, relationships: tuple[Relationship, ...] = ()) -> list[GraphChunk]:
    """Return a stream of a Dataset node ``d``, the given nodes and relationships."""
    identity = urn.Scoped(dataset="d", local_id=DATASET_LOCAL_ID)
    dataset = Node(
        key=urn.key(identity),
        label="Dataset",
        identity=identity,
        properties={"dataset_id": "d", "key_scheme": "b3-128/1"},
        provenance=Provenance("x.xml", "codebook"),
    )
    return [GraphChunk(nodes=[dataset, *nodes], relationships=list(relationships))]


def _category(**properties: object) -> Node:
    identity = urn.Scoped(dataset="d", local_id="c1")
    return Node(
        key=urn.key(identity),
        label="Category",
        identity=identity,
        properties={"dataset_id": "d", **properties},  # type: ignore[dict-item]
        provenance=Provenance("x.xml", "codebook", 3),
    )


def test_an_empty_string_is_quoted_and_a_missing_value_is_left_empty(tmp_path: Path) -> None:
    """``neo4j-admin`` reads ``""`` as an empty string and an empty cell as no property."""
    export_mod._export_neo4j_import(_stream(_category(label=Text(""))), tmp_path, dataset_id="d")
    lines = (tmp_path / "nodes.csv").read_text(encoding="utf-8").splitlines()
    header, row = lines[0].split(","), lines[2].split(",")

    assert row[header.index("label")] == '""'
    assert row[header.index("label_lang")] == ""
    # Only the Dataset node keeps its provenance on itself; a member's is on its membership.
    assert row[header.index("line:long")] == ""
    assert row[header.index("dataset_id")] == '"d"'


def test_a_list_must_hold_strings(tmp_path: Path) -> None:
    """A string array column would turn numbers into strings, so they are refused."""
    with pytest.raises(ValueError, match=r"a list as strings, so it cannot hold \[1, 2\]"):
        export_mod._export_neo4j_import(
            _stream(_category(external_references=[1, 2])), tmp_path, dataset_id="d"
        )


def test_a_list_item_must_not_hold_the_array_delimiter(tmp_path: Path) -> None:
    """The import would split it; a parse that recovers from errors reads ``&#x1F;`` as it."""
    with pytest.raises(ValueError, match=r"no item can hold it: \['urn:ddi:a\\x1furn:ddi:b'\]"):
        export_mod._export_neo4j_import(
            _stream(_category(external_references=["urn:ddi:a\x1furn:ddi:b"])),
            tmp_path,
            dataset_id="d",
        )


def test_a_stream_the_lens_refuses_is_refused(tmp_path: Path) -> None:
    """The files hold what the Neo4j lens writes, so they pass the lens's checks."""
    with pytest.raises(ValueError, match="does not own a property 'nope'"):
        export_mod._export_neo4j_import(_stream(_category(nope="x")), tmp_path, dataset_id="d")
    category = _category()
    edge = Relationship(type="USES_CATEGORY", start=category.key, end=category.key)
    with pytest.raises(ValueError, match="needs an ordinal"):
        export_mod._export_neo4j_import(
            _stream(category, relationships=(edge,)), tmp_path, dataset_id="d"
        )


def test_the_script_runs_the_import_on_the_files_beside_it(tmp_path: Path) -> None:
    export(FIXTURES / "fragment_instance.xml", tmp_path, format="neo4j-import")
    script = (tmp_path / "import.sh").read_bytes()

    assert b"\r" not in script
    assert script.decode().splitlines()[4:] == [
        "start=$PWD",
        'cd "$(dirname "$0")" || exit 1',
        "exec neo4j-admin database import full \\",
        "  --nodes=nodes.csv \\",
        "  --relationships=relationships.csv \\",
        '  --report-file="$start/import.report" \\',
        f"  {' '.join(IMPORT_OPTIONS)} \\",
        '  "${1:-neo4j}"',
    ]
    assert IMPORT_OPTIONS == ("--array-delimiter=U+001F", "--multiline-fields=true")


@pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("sh") is None, reason="needs a POSIX shell"
)
def test_the_script_names_the_files_from_their_folder(tmp_path: Path) -> None:
    """``neo4j-admin`` reads ``=`` and ``,`` in a ``--nodes`` path, so the path holds neither.

    A ``neo4j-admin`` on the PATH prints its folder and arguments instead.
    """
    folder = tmp_path / "exports" / "date=2026-11-07,v1"
    export(FIXTURES / "fragment_instance.xml", folder, format="neo4j-import")
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir()
    fake = bin_folder / "neo4j-admin"
    fake.write_text('#!/bin/sh\npwd\nprintf "%s\\n" "$@"\n', encoding="utf-8", newline="\n")
    fake.chmod(0o755)
    caller = tmp_path / "caller"
    caller.mkdir()

    done = subprocess.run(
        ["sh", str(folder / "import.sh"), "green"],
        cwd=caller,
        env=os.environ | {"PATH": f"{bin_folder}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=True,
    )

    assert done.stdout.splitlines() == [
        str(folder),
        *("database", "import", "full", "--nodes=nodes.csv"),
        "--relationships=relationships.csv",
        f"--report-file={caller}/import.report",
        *IMPORT_OPTIONS,
        "green",
    ]


def test_the_cli_writes_the_import_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fixture = FIXTURES / "cdi_sample.xml"
    cli.main(["export", str(fixture), "--format", "neo4j-import", "-o", str(tmp_path / "out")])

    assert capsys.readouterr().out.splitlines()[:2] == [
        f"Wrote {tmp_path / 'out'}",
        "Format: neo4j-import",
    ]
    assert sorted(path.name for path in (tmp_path / "out").iterdir()) == [
        "import.sh",
        "nodes.csv",
        "relationships.csv",
    ]


def test_the_directory_formats_are_the_ones_that_write_a_folder() -> None:
    assert export_mod.DIRECTORY_FORMATS == ("csv", "neo4j-import", "arrow")
    assert set(export_mod.DIRECTORY_FORMATS) <= set(export_mod.FORMATS)
    assert not set(export_mod.DIRECTORY_FORMATS) & set(export_mod.EXTENSIONS)


def test_a_padded_dataset_id_is_the_one_the_parse_uses(tmp_path: Path) -> None:
    """The memberships end at the Dataset node the parse makes, whose ID has no padding."""
    export(FIXTURES / "cdi_sample.xml", tmp_path, format="neo4j-import", dataset_id="  padded ")
    dataset = urn.key(urn.Scoped("padded", DATASET_LOCAL_ID))
    [node] = [row for row in _decoded(tmp_path / "nodes.csv") if row["key"] == dataset]

    assert node["dataset_id"] == "padded"
    assert {row[":END_ID"] for row in _decoded(tmp_path / "relationships.csv")} >= {dataset}
