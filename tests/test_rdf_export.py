"""Tests for ``ddigraph export``: RDF through the RDF lens, and the IR as JSON and CSV.

``tests/test_export_arrow.py`` and ``tests/test_export_neo4j_import.py`` test the
Arrow and neo4j-admin formats.

The golden file follows the repo's snapshot convention (see
``tests/fixtures/ir/`` and ``tests/test_conform.py``). It is the Turtle export
of ``tests/fixtures/fragment_instance.xml``, read from the repository root
so its provenance names the file the same way everywhere, and
``scripts/live_smoke.sh`` loads it. Regenerate with:

    REGEN=1 .venv/bin/python -m pytest tests/test_rdf_export.py

and review the diff in the same commit as the change that caused it.
"""

from __future__ import annotations

import csv
import inspect
import json
import os
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from ddigraph import exporter as export_mod, urn
from ddigraph.conform import canonical
from ddigraph.exporter import FORMATS, NODE_COLUMNS, RDF_FORMATS, RELATIONSHIP_COLUMNS, export
from ddigraph.graph.view import iter_graph
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Text
from ddigraph.lens.rdf import KEY
from ddigraph.rdf import vocabulary as v
from ddigraph.rdf.reader import read_graph
from ddigraph.rdf.writer import build_graph
from ddigraph.schema._generated.model import NODE_PROPERTIES, RELATIONSHIPS

if TYPE_CHECKING:
    from rdflib import Graph as RDFGraph

# Skips the whole module on a base install; rdflib ships in the dev extra,
# so CI always has it.
rdflib = pytest.importorskip("rdflib")

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CODEBOOK = FIXTURES / "codebook_sample.xml"
CDI = FIXTURES / "cdi_sample.xml"
GOLDEN = FIXTURES / "rdf_export_snapshot.ttl"
ALL = [LIFECYCLE, CODEBOOK, CDI]


def _graph(path: Path) -> RDFGraph:
    return build_graph(iter_graph(path))


def _golden_stream() -> list[GraphChunk]:
    """The stream the snapshot holds: the fixture by its path from the repository root."""
    return list(iter_graph(Path("tests/fixtures/fragment_instance.xml")))


def _nodes(graph: RDFGraph) -> set[Any]:
    """Return the subjects the lens wrote as nodes: those with a ``ddigraph:key``."""
    return set(graph.subjects(rdflib.URIRef(KEY), None))


def _stream(*nodes: Node) -> list[GraphChunk]:
    """Return a stream of a Dataset node ``d`` and the given Codebook nodes."""
    identity = urn.Scoped(dataset="d", local_id=DATASET_LOCAL_ID)
    dataset = Node(
        key=urn.key(identity),
        label="Dataset",
        identity=identity,
        properties={"dataset_id": "d", "key_scheme": "b3-128/1"},
        provenance=Provenance("x.xml", "codebook"),
    )
    return [GraphChunk(nodes=[dataset, *nodes])]


def _category(**properties: object) -> Node:
    identity = urn.Scoped(dataset="d", local_id="c1")
    return Node(
        key=urn.key(identity),
        label="Category",
        identity=identity,
        properties={"dataset_id": "d", **properties},  # type: ignore[dict-item]
        provenance=Provenance("x.xml", "codebook", 3),
    )


# ---------------------------------------------------------------------------
# Golden file
# ---------------------------------------------------------------------------


def test_turtle_output_matches_the_snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    """Byte-equality guard over the whole serialisation.

    Any change to the vocabulary, the literal typing, or the triple layout
    shows up here as a reviewable diff rather than as a silent change in
    what consumers receive.
    """
    monkeypatch.chdir(REPO_ROOT)
    actual = build_graph(_golden_stream()).serialize(format="turtle")

    if os.environ.get("REGEN"):
        GOLDEN.write_text(actual, encoding="utf-8")
        pytest.skip("regenerated rdf_export_snapshot.ttl")

    assert GOLDEN.exists(), "run REGEN=1 pytest tests/test_rdf_export.py to create the snapshot"
    assert actual == GOLDEN.read_text(encoding="utf-8")


def test_the_snapshot_reads_back_as_the_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    """``scripts/live_smoke.sh`` loads the snapshot, so ``read_graph`` must read it."""
    monkeypatch.chdir(REPO_ROOT)

    assert canonical(read_graph(GOLDEN)) == canonical(_golden_stream())


# ---------------------------------------------------------------------------
# Vocabulary conformance of real output
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fixture", ALL)
def test_output_declares_exactly_one_project_namespace(fixture: Path) -> None:
    """The failure 0.5.0 fixed: four competing namespaces."""
    serialized = _graph(fixture).serialize(format="turtle")
    ddi_namespaces = {
        line.split("<")[1].split(">")[0]
        for line in serialized.splitlines()
        if line.startswith("@prefix") and "ddigraph" in line
    }

    assert ddi_namespaces == {v.DDIGRAPH}
    assert "ddialliance.org/ontology" not in serialized
    assert "example.org" not in serialized


@pytest.mark.parametrize("fixture", ALL)
def test_no_predicate_is_a_neo4j_relationship_name(fixture: Path) -> None:
    """``ddi:USES_CODELIST`` leaking into predicate space was the old bug."""
    for _s, predicate, _o in _graph(fixture):
        local = str(predicate).rsplit("#", 1)[-1].rsplit("/", 1)[-1]
        assert "_" not in local, f"{predicate} leaks a raw relationship name"
        assert not local.isupper()


@pytest.mark.parametrize("fixture", ALL)
def test_every_node_carries_a_project_type(fixture: Path) -> None:
    """The RDF lens reads a node's label back from it."""
    graph = _graph(fixture)

    for subject in _nodes(graph):
        types = {str(o) for o in graph.objects(subject, rdflib.RDF.type)}
        assert any(t.startswith(v.DDIGRAPH) for t in types), f"{subject} has no project type"


def test_aligned_nodes_carry_both_types() -> None:
    """Standard class for interop, project class for identity."""
    graph = _graph(LIFECYCLE)
    categories = set(graph.subjects(rdflib.RDF.type, rdflib.URIRef(v.SKOS + "Concept")))
    assert categories

    for subject in categories:
        assert (subject, rdflib.RDF.type, rdflib.URIRef(v.DDIGRAPH + "Category")) in graph


def test_relationships_use_their_project_predicate() -> None:
    """The lens writes ``ddigraph:hasCategory``; the vocabulary relates it to SKOS."""
    graph = _graph(LIFECYCLE)
    has_category = rdflib.URIRef(v.project_predicate_iri("HAS_CATEGORY"))

    [(scheme, concept)] = graph.subject_objects(has_category)
    assert (scheme, rdflib.RDF.type, rdflib.URIRef(v.SKOS + "ConceptScheme")) in graph
    assert (concept, rdflib.RDF.type, rdflib.URIRef(v.SKOS + "Concept")) in graph
    assert not list(graph.subject_objects(rdflib.URIRef(v.SKOS + "member")))


def test_a_category_of_a_code_with_an_id_is_in_its_code_list_scheme(tmp_path: Path) -> None:
    """DDI 3.2 and 3.3 give each Code an ID, which makes the code a node of its own.

    The category still belongs to the code list's ``skos:ConceptScheme``:
    nothing may put it in the code's scheme, which is no scheme at all.
    """
    text = LIFECYCLE.read_text(encoding="utf-8")
    identity = "<r:Agency>test.org</r:Agency><r:ID>code1</r:ID><r:Version>1.0</r:Version>"
    coded = text.replace("<l:Code>", "<l:Code>" + identity, 1)
    assert coded != text
    path = tmp_path / "coded.xml"
    path.write_text(coded, encoding="utf-8")
    graph = _graph(path)
    type_ = rdflib.RDF.type

    [(concept, scheme)] = graph.subject_objects(rdflib.URIRef(v.SKOS + "inScheme"))
    assert (concept, type_, rdflib.URIRef(v.SKOS + "Concept")) in graph
    assert (scheme, type_, rdflib.URIRef(v.SKOS + "ConceptScheme")) in graph
    assert (scheme, type_, rdflib.URIRef(v.DDIGRAPH + "CodeList")) in graph
    codes = set(graph.subjects(type_, rdflib.URIRef(v.DDIGRAPH + "Code")))
    assert len(codes) == 1


def test_each_correspondence_is_made_of_concept_maps_that_link_two_concepts() -> None:
    """XKOS reads both kinds of DDI-CDI correspondence, with XKOS terms only."""
    graph = _graph(FIXTURES / "cdi_correspondence.xml")
    rows = graph.query(
        f"""
        PREFIX skos: <{v.SKOS}>
        PREFIX xkos: <{v.XKOS}>
        SELECT ?correspondence ?from ?to WHERE {{
          ?correspondence a xkos:Correspondence ; xkos:madeOf ?map .
          ?map a xkos:ConceptAssociation ;
               xkos:sourceConcept/skos:prefLabel ?from ;
               xkos:targetConcept/skos:prefLabel ?to .
        }}
        """
    )
    # urn:ddi:{agency}:{id}:{version}
    found = sorted((str(row[0]).split(":")[3], str(row[1]), str(row[2])) for row in rows)  # type: ignore[index]

    assert found == [
        ("age-2020-2025", "18 to 64", "18 to 64 years"),
        ("age-2020-2025", "Under 18", "0 to 17"),
        ("ind-2017-2022", "Farming", "Agriculture"),
    ]
    # The table's source level is no concept, so only the maps have one.
    association = rdflib.URIRef(v.XKOS + "ConceptAssociation")
    concept_maps = set(graph.subjects(rdflib.RDF.type, association))
    for term in ("sourceConcept", "targetConcept"):
        assert set(graph.subjects(rdflib.URIRef(v.XKOS + term), None)) == concept_maps
    assert len(set(graph.subjects(rdflib.URIRef(v.DDIGRAPH + "hasSource"), None))) == 4


def test_skos_subjects_use_skos_labelling_predicates() -> None:
    """A concept must not be labelled with ``rdfs:label``."""
    graph = _graph(LIFECYCLE)

    for concept in graph.subjects(rdflib.RDF.type, rdflib.URIRef(v.SKOS + "Concept")):
        assert (concept, rdflib.URIRef(v.SKOS + "prefLabel"), None) in graph
        assert (concept, rdflib.RDFS.label, None) not in graph


# ---------------------------------------------------------------------------
# IRIs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fixture", ALL, ids=lambda p: p.stem)
def test_relationship_ends_and_members_are_written_nodes(fixture: Path) -> None:
    """A relationship, its statement and a membership name nodes the graph describes."""
    graph = _graph(fixture)
    nodes = _nodes(graph)
    relations = {rdflib.URIRef(v.project_predicate_iri(spec.type)) for spec in RELATIONSHIPS}
    ends = {rdflib.RDF.subject, rdflib.RDF.object, rdflib.URIRef(v.DDIGRAPH + "member")}

    for subject, predicate, obj in graph:
        if predicate in relations:
            assert subject in nodes and obj in nodes, (subject, predicate, obj)
        elif predicate in ends:
            assert obj in nodes, (subject, predicate, obj)


def test_lifecycle_subjects_keep_the_ddi_urn_intact() -> None:
    """``demo/load_rdf.py`` flattened colons and destroyed the URN."""
    subjects = {str(s) for s in _nodes(_graph(LIFECYCLE))}

    assert "urn:ddi:test.org:inst1:1.0" in subjects
    assert not any("urn_ddi_" in s for s in subjects)


def test_a_codebook_node_iri_is_its_scoped_identity() -> None:
    """Every IRI is the node's identity; there is no ``base`` any more."""
    subjects = {str(s) for s in _nodes(_graph(CODEBOOK))}

    assert "urn:ddigraph:scoped:codebook_sample:v1" in subjects
    assert "base" not in inspect.signature(export).parameters


# ---------------------------------------------------------------------------
# Literals
# ---------------------------------------------------------------------------


def test_a_language_is_a_tag_on_the_text_and_on_nothing_else() -> None:
    """``code`` is a notation, not prose: tagging it would claim the symbol is French."""
    graph = build_graph(_stream(_category(label=Text("Moins de 18 ans", "fr-CA"), code="1")))

    skos = rdflib.Namespace(v.SKOS)
    subject = next(iter(graph.subjects(rdflib.RDF.type, skos.Concept)))
    pref_label = graph.value(subject, skos.prefLabel)
    notation = graph.value(subject, skos.notation)

    assert pref_label == rdflib.Literal("Moins de 18 ans", lang="fr-CA")
    assert notation == rdflib.Literal("1")


def test_a_text_without_a_language_is_not_given_one() -> None:
    """Absent metadata stays absent. Defaulting to ``@en`` would invent it."""
    graph = build_graph(_stream(_category(label=Text("Under 18"))))

    subject = next(iter(graph.subjects(rdflib.RDF.type, rdflib.URIRef(v.SKOS + "Concept"))))
    pref_label = graph.value(subject, rdflib.URIRef(v.SKOS + "prefLabel"))

    assert isinstance(pref_label, rdflib.Literal)
    assert pref_label.language is None


# ---------------------------------------------------------------------------
# RDF export
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fmt", sorted(RDF_FORMATS))
def test_every_rdf_format_reads_back_as_the_ir(fmt: str, tmp_path: Path) -> None:
    """What we write parses back with the same triples, and ``read_graph`` gives the IR."""
    out = tmp_path / f"out{export_mod.EXTENSIONS[fmt]}"
    result = export(LIFECYCLE, out, format=fmt)

    reparsed = rdflib.Graph().parse(str(out), format=RDF_FORMATS[fmt])

    assert result.triples == len(reparsed)
    assert canonical(read_graph(out)) == canonical(iter_graph(LIFECYCLE))


@pytest.mark.parametrize("fixture", ALL)
def test_export_counts_the_stream(fixture: Path, tmp_path: Path) -> None:
    """One exporter, three input formats; the counts are the stream's."""
    chunks = list(iter_graph(fixture))
    result = export(fixture, tmp_path / "out.ttl", format="turtle")

    assert result.nodes == sum(len(chunk.nodes) for chunk in chunks) > 0
    assert result.relationships == sum(len(chunk.relationships) for chunk in chunks)
    assert result.triples is not None and result.triples > 0


def test_the_dataset_id_names_the_dataset(tmp_path: Path) -> None:
    out = tmp_path / "out.ttl"
    export(CODEBOOK, out, dataset_id="survey")

    chunks = list(read_graph(out, dataset_id="survey"))
    assert chunks[0].nodes[0].properties["dataset_id"] == "survey"


@pytest.mark.parametrize("format", RDF_FORMATS)
def test_a_padded_dataset_id_names_the_dataset_without_its_spaces(
    format: str, tmp_path: Path
) -> None:
    """The reader drops the whitespace, as the JSON export and the CLI do."""
    out = tmp_path / f"out{export_mod.EXTENSIONS[format]}"
    result = export(CODEBOOK, out, format=format, dataset_id=" survey ")

    chunks = list(read_graph(out, format=RDF_FORMATS[format], dataset_id="survey"))
    assert chunks[0].nodes[0].properties["dataset_id"] == "survey"
    assert sum(len(chunk.nodes) for chunk in chunks) == result.nodes


# ---------------------------------------------------------------------------
# JSON and CSV
# ---------------------------------------------------------------------------


def _json(fixture: Path, tmp_path: Path, **kwargs: object) -> dict[str, object]:
    out = tmp_path / "graph.json"
    export(fixture, out, format="json", **kwargs)  # type: ignore[arg-type]
    payload: dict[str, object] = json.loads(out.read_text(encoding="utf-8"))
    return payload


def test_json_export_carries_a_summary(tmp_path: Path) -> None:
    payload = _json(CODEBOOK, tmp_path)
    result = export(CODEBOOK, tmp_path / "again.json", format="json")

    summary = payload["summary"]
    assert isinstance(summary, dict)
    assert summary["nodes"] == result.nodes == len(payload["nodes"])  # type: ignore[arg-type]
    assert summary["relationships"] == result.relationships
    assert sum(summary["nodes_by_label"].values()) == result.nodes
    assert result.triples is None


def test_json_nodes_and_relationships_are_the_ir(tmp_path: Path) -> None:
    """Each record holds what the IR node or relationship holds."""
    payload = _json(CODEBOOK, tmp_path)
    chunks = list(iter_graph(CODEBOOK))
    node = next(n for c in chunks for n in c.nodes if n.label == "Variable")
    rel = next(r for c in chunks for r in c.relationships if r.ordinal is not None)
    assert node.provenance is not None

    record = next(r for r in payload["nodes"] if r["key"] == node.key)  # type: ignore[attr-defined]
    assert record == {
        "key": node.key,
        "label": "Variable",
        "identity": urn.text(node.identity),
        "provenance": {
            "source": node.provenance.source,
            "flavor": "codebook",
            "line": node.provenance.line,
        },
        "unresolved": None,
        "properties": {
            name: {"value": value.value, "lang": value.lang} if isinstance(value, Text) else value
            for name, value in sorted(node.properties.items())
        },
    }
    assert {
        "start": rel.start,
        "type": rel.type,
        "end": rel.end,
        "ordinal": rel.ordinal,
        "resolution": rel.resolution,
        "properties": {},
    } in payload["relationships"]  # type: ignore[operator]


@pytest.mark.parametrize("fixture", ALL, ids=lambda p: p.stem)
def test_json_relationships_join_to_exactly_one_node(fixture: Path, tmp_path: Path) -> None:
    payload = _json(fixture, tmp_path)
    keys = [node["key"] for node in payload["nodes"]]  # type: ignore[attr-defined]

    assert len(keys) == len(set(keys))
    for rel in payload["relationships"]:  # type: ignore[attr-defined]
        assert rel["start"] in keys and rel["end"] in keys, rel


def test_json_does_not_depend_on_the_chunk_size(tmp_path: Path) -> None:
    """Nodes by key, the Dataset node first; relationships by their identity."""
    small = _json(CODEBOOK, tmp_path / "small", chunk_size=1)
    large = _json(CODEBOOK, tmp_path / "large", chunk_size=10_000)

    assert small == large
    labels = [node["label"] for node in small["nodes"]]  # type: ignore[attr-defined]
    keys = [node["key"] for node in small["nodes"]][1:]  # type: ignore[attr-defined]
    assert labels[0] == "Dataset" and keys == sorted(keys)
    edges = [
        (rel["start"], rel["type"], rel["end"], rel["ordinal"] is not None, rel["ordinal"] or 0)
        for rel in small["relationships"]  # type: ignore[attr-defined]
    ]
    assert edges == sorted(edges)


def test_json_dataset_node_carries_the_dataset_name(tmp_path: Path) -> None:
    payload = _json(CODEBOOK, tmp_path, dataset_name="Survey")
    dataset = payload["nodes"][0]  # type: ignore[index]

    assert dataset["label"] == "Dataset"
    assert dataset["properties"]["name"] == {"value": "Survey", "lang": None}


def test_json_writes_a_stub_and_its_reason(tmp_path: Path) -> None:
    fixture = FIXTURES / "ir_cdi_valid.xml"
    payload = _json(fixture, tmp_path)
    nodes: list[dict[str, object]] = payload["nodes"]  # type: ignore[assignment]
    stubs = {(n.key, n.unresolved) for c in iter_graph(fixture) for n in c.nodes if n.unresolved}

    assert stubs
    assert {(n["key"], n["unresolved"]) for n in nodes if n["unresolved"] is not None} == stubs


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_csv_export_writes_a_directory_of_two_files(tmp_path: Path) -> None:
    """A graph does not fit one rectangle, so CSV gets two."""
    out = tmp_path / "csvout"
    result = export(CDI, out, format="csv")

    nodes, relationships = _rows(out / "nodes.csv"), _rows(out / "relationships.csv")
    assert result.format == "csv"
    assert len(nodes) == result.nodes and len(relationships) == result.relationships
    assert tuple(next(iter(nodes)))[: len(NODE_COLUMNS)] == NODE_COLUMNS
    assert tuple(next(iter(relationships)))[: len(RELATIONSHIP_COLUMNS)] == RELATIONSHIP_COLUMNS


def test_csv_splits_a_text_and_joins_a_list(tmp_path: Path) -> None:
    """A Text ``p`` is ``p`` and ``p_lang``; a list is joined with ``|``; None is empty."""
    category = _category(label=Text("Oui", "fr"), external_references=["a", "b"])

    export_mod._export_csv(_stream(category), tmp_path)
    [_dataset, row] = _rows(tmp_path / "nodes.csv")

    assert row["node_label"] == "Category"
    assert (row["label"], row["label_lang"], row["external_references"]) == ("Oui", "fr", "a|b")
    assert (row["line"], row["unresolved"], row["identity"]) == (
        "3",
        "",
        "urn:ddigraph:scoped:d:c1",
    )
    assert _dataset["label_lang"] == ""


@pytest.mark.parametrize("fixture", ALL, ids=lambda p: p.stem)
def test_csv_rows_keep_the_node_type(fixture: Path, tmp_path: Path) -> None:
    """A ``label`` property must not overwrite the node's type."""
    export(fixture, tmp_path, format="csv")

    types = {row["key"]: row["node_label"] for row in _rows(tmp_path / "nodes.csv")}
    assert types == {node.key: node.label for chunk in iter_graph(fixture) for node in chunk.nodes}


def _cells(names: set[str]) -> set[str]:
    """Return the CSV columns properties of these names can fill: ``p`` and ``p_lang``."""
    return names | {f"{name}_lang" for name in names}


def test_csv_columns_are_no_property_of_the_spec() -> None:
    """A property would overwrite the column of the same name."""
    node = _cells({p.name for props in NODE_PROPERTIES.values() for p in props})
    relationship = _cells({p.name for rel in RELATIONSHIPS for p in rel.properties})

    assert not node & set(NODE_COLUMNS)
    assert not relationship & set(RELATIONSHIP_COLUMNS)


def test_csv_does_not_depend_on_the_chunk_size(tmp_path: Path) -> None:
    export(CODEBOOK, tmp_path / "small", format="csv", chunk_size=1)
    export(CODEBOOK, tmp_path / "large", format="csv", chunk_size=10_000)

    for name in ("nodes.csv", "relationships.csv"):
        small = (tmp_path / "small" / name).read_text(encoding="utf-8")
        assert small == (tmp_path / "large" / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Arguments and extras
# ---------------------------------------------------------------------------


def test_unknown_format_is_rejected(tmp_path: Path) -> None:
    """Fail on the argument, not part-way through writing."""
    with pytest.raises(ValueError, match="Unknown export format"):
        export(LIFECYCLE, tmp_path / "out.xyz", format="yaml")


def test_export_reads_the_file_as_the_flavor_it_is_given(tmp_path: Path) -> None:
    """A forced flavor replaces detection, so an unknown one is refused."""
    with pytest.raises(ValueError, match="Unknown flavor 'nope'"):
        export(CODEBOOK, tmp_path / "out.json", format="json", flavor="nope")


@pytest.mark.parametrize("format", sorted(RDF_FORMATS))
def test_an_rdf_export_writes_utf_8_without_a_warning(format: str, tmp_path: Path) -> None:
    """Without an encoding, rdflib's N-Triples writer warns that it writes UTF-8 anyway."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        export(LIFECYCLE, tmp_path / "out", format=format)
    (tmp_path / "out").read_bytes().decode("utf-8")


def test_a_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="readable file"):
        export(tmp_path / "nope.xml", tmp_path / "out.json", format="json")


def test_missing_rdflib_gives_an_actionable_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RDF formats need an extra; say which one."""
    import builtins

    real_import = builtins.__import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name == "rdflib":
            raise ImportError("no rdflib")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(ImportError, match=r"ddigraph\[rdf\]"):
        export(LIFECYCLE, tmp_path / "out.ttl", format="turtle")


def test_plain_formats_need_no_optional_extra() -> None:
    """JSON, CSV and the neo4j-admin files must work on a base install; Arrow needs pyarrow."""
    assert set(export_mod.PLAIN_FORMATS) == {"json", "csv", "neo4j-import"}
    assert set(FORMATS) == set(RDF_FORMATS) | set(export_mod.PLAIN_FORMATS) | {"arrow"}


def test_build_graph_writes_to_the_dataset_it_is_given() -> None:
    """A dataset_id that is not the stream's own is refused, not ignored."""
    from ddigraph import ir
    from ddigraph.rdf.writer import build_graph

    fixture = Path(__file__).parent / "fixtures" / "codebook_sample.xml"
    graph = build_graph(ir.parse(fixture, dataset_id="survey"), dataset_id="survey")
    assert len(graph) > 0

    with pytest.raises(ValueError, match="written to 'other'"):
        build_graph(ir.parse(fixture, dataset_id="survey"), dataset_id="other")
