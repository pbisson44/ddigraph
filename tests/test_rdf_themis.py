"""The DDI-L RDF export a SHACL validation reads, as Themis validates it.

``tests/fixtures/rdf/themis_multilingual.xml`` is a sample from the Themis
project: a code list and a category, each named in English and French. One
of its codes names a category the file does not hold. The export must keep
each language of a text, under the text's one predicate. It must conform to
the shapes and read back as the stream it was written from.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from lens_laws import assert_get_put, assert_put_get

from ddigraph import conform, ir, urn
from ddigraph.conform import canonical, diff
from ddigraph.exporter import export
from ddigraph.lens.rdf import KEY, NAME, UNRESOLVED_REASON, predicate
from ddigraph.rdf import vocabulary as v

rdflib = pytest.importorskip("rdflib")

from ddigraph.lens.rdf import RDFLens  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "rdf" / "themis_multilingual.xml"
DATASET_ID = "themis"

CODE_LIST = rdflib.URIRef("urn:ddi:ca.statcan.themis:11111111-1111-1111-1111-111111111111:1")
CATEGORY = rdflib.URIRef("urn:ddi:ca.statcan.themis:22222222-2222-2222-2222-222222222221:1")
#: The category the second code names, which the file does not hold.
ABSENT = rdflib.URIRef("urn:ddi:ca.statcan.themis:22222222-2222-2222-2222-222222222299:1")
SECOND_CODE = rdflib.URIRef("urn:ddi:ca.statcan.themis:33333333-3333-3333-3333-333333333332:1")
PREF_LABEL = rdflib.URIRef(v.SKOS + "prefLabel")
CATEGORY_LABEL = rdflib.URIRef(predicate("category_label", "Category"))


@pytest.fixture(scope="module")
def graph(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """Return the Turtle that ``ddigraph export`` writes for the sample, parsed."""
    out = tmp_path_factory.mktemp("themis") / "themis.ttl"
    export(FIXTURE, out, format="turtle", dataset_id=DATASET_ID)
    return rdflib.Graph().parse(out, format="turtle")


def _en_fr(english: str, french: str) -> set[Any]:
    return {rdflib.Literal(english, lang="en"), rdflib.Literal(french, lang="fr")}


def test_the_code_list_keeps_each_language_of_its_name_and_label(graph: Any) -> None:
    assert set(graph.objects(CODE_LIST, rdflib.URIRef(NAME))) == _en_fr("Yes / No", "Oui / Non")
    assert set(graph.objects(CODE_LIST, PREF_LABEL)) == _en_fr("Yes / No", "Oui / Non")


def test_the_category_keeps_each_language_of_its_label(graph: Any) -> None:
    assert set(graph.objects(CATEGORY, PREF_LABEL)) == _en_fr("Yes", "Oui")
    assert set(graph.objects(CATEGORY, CATEGORY_LABEL)) == _en_fr("Yes", "Oui")


def test_the_translations_have_no_predicate_of_their_own(graph: Any) -> None:
    """The IR keeps them in two lists; RDF keeps them as literals of the text's predicate."""
    found = {str(term) for term in graph.predicates()}
    assert not [term for term in found if "ranslation" in term]


def test_sparql_finds_each_user_id_with_its_item(graph: Any) -> None:
    query = f"""
        PREFIX ddigraph: <{v.DDIGRAPH}>
        SELECT ?item ?type ?value WHERE {{
            ?item ddigraph:userId ?id .
            ?id a ddigraph:UserID ;
                ddigraph:userIdValue ?value .
            OPTIONAL {{ ?id ddigraph:userIdType ?type }}
        }}
    """
    found = {(item, str(type_), str(value)) for item, type_, value in graph.query(query)}
    assert found == {
        (CODE_LIST, "IMDB", "100"),
        (CODE_LIST, "SSME", "CL5"),
        (CATEGORY, "IMDB", "CAT:1"),
    }


def test_the_ir_keeps_each_item_s_own_user_ids() -> None:
    nodes = {
        urn.text(node.identity): node.properties
        for chunk in ir.parse(FIXTURE, dataset_id=DATASET_ID)
        for node in chunk.nodes
    }
    code_list, category = nodes[str(CODE_LIST)], nodes[str(CATEGORY)]
    assert (code_list["user_ids"], code_list["user_id_types"]) == (["100", "CL5"], ["IMDB", "SSME"])
    assert (category["user_ids"], category["user_id_types"]) == (["CAT:1"], ["IMDB"])
    assert [text for text, found in nodes.items() if "user_ids" in found] == [
        str(CODE_LIST),
        str(CATEGORY),
    ]


def test_a_reference_to_a_category_not_in_the_file_keeps_its_triple(graph: Any) -> None:
    """Its target has a reason, and none of a resolved node's own values; no other node has one."""
    has_category = rdflib.URIRef(v.project_predicate_iri("HAS_CATEGORY"))
    assert (SECOND_CODE, has_category, ABSENT) in graph
    reason = rdflib.URIRef(UNRESOLVED_REASON)
    assert set(graph.subject_objects(reason)) == {(ABSENT, rdflib.Literal("not_in_file"))}
    assert {str(term) for term in graph.predicates(ABSENT)} == {
        str(rdflib.RDF.type),
        KEY,
        UNRESOLVED_REASON,
        v.DCTERMS + "isPartOf",
        v.SKOS + "inScheme",
    }


def test_sparql_finds_the_references_to_targets_not_in_the_file(graph: Any) -> None:
    query = f"""
        PREFIX ddigraph: <{v.DDIGRAPH}>
        SELECT ?code ?category ?reason WHERE {{
            ?code ddigraph:hasCategory ?category .
            ?category ddigraph:unresolvedReason ?reason .
        }}
    """
    assert [tuple(row) for row in graph.query(query)] == [
        (SECOND_CODE, ABSENT, rdflib.Literal("not_in_file"))
    ]


#: The shape the vocabulary page gives: a category a code names must be in the file.
RESOLVED_CATEGORY = f"""
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ddigraph: <{v.DDIGRAPH}> .
@prefix ex: <http://example.org/shapes/> .

ex:ResolvedCategory a sh:NodeShape ;
    sh:targetObjectsOf ddigraph:hasCategory ;
    sh:property [ sh:path ddigraph:unresolvedReason ; sh:maxCount 0 ] .
"""


def test_a_shacl_shape_finds_the_categories_not_in_the_file(graph: Any) -> None:
    pyshacl = pytest.importorskip("pyshacl")
    shapes = rdflib.Graph().parse(data=RESOLVED_CATEGORY, format="turtle")

    conforms, report, _text = pyshacl.validate(graph, shacl_graph=shapes)

    sh = rdflib.Namespace(v.SH)
    assert not conforms
    assert set(report.objects(None, sh.focusNode)) == {ABSENT}


def test_sparql_finds_the_code_list_by_its_french_name(graph: Any) -> None:
    query = f"""
        PREFIX ddigraph: <{v.DDIGRAPH}>
        SELECT ?list WHERE {{
            ?list ddigraph:name ?name .
            FILTER(str(?name) = "Oui / Non" && lang(?name) = "fr")
        }}
    """
    assert [row[0] for row in graph.query(query)] == [CODE_LIST]


@pytest.mark.parametrize("flavor", ["lifecycle", None])
def test_the_export_conforms_to_the_shapes(graph: Any, flavor: str | None) -> None:
    pyshacl = pytest.importorskip("pyshacl")
    from ddigraph.rdf.shacl import shapes_graph

    conforms, _report, text = pyshacl.validate(graph, shacl_graph=shapes_graph(flavor=flavor))
    assert conforms, text


def test_the_export_reads_back_as_the_stream(graph: Any) -> None:
    expected = canonical(ir.parse(FIXTURE, dataset_id=DATASET_ID))
    assert diff(expected, canonical(RDFLens(graph).read(dataset_id=DATASET_ID))) == []


def test_the_rdf_lens_keeps_its_laws_over_the_sample() -> None:
    lens = RDFLens()
    assert_put_get(lens, ir.parse(FIXTURE, dataset_id=DATASET_ID), DATASET_ID)
    assert_get_put(lens, DATASET_ID)


def test_every_lens_reads_the_sample_back_as_the_ir() -> None:
    """``ddigraph conform`` over the sample's folder: each lens, the RDF lens among them."""
    found = conform.run(FIXTURE.parent)
    assert f"{FIXTURE.name} -> rdf" in found
    assert {name: differences for name, differences in found.items() if differences} == {}


def test_the_rust_engine_gives_the_lxml_engine_s_ir() -> None:
    pytest.importorskip("ddigraph_core", reason="the rust engine is not installed")
    found = conform.run_engine(FIXTURE.parent)
    assert found.differences == {f"{FIXTURE.name} -> rust": []}
    assert (found.not_checked, found.skipped) == ({}, {})


def test_a_rewrite_leaves_one_literal_per_language(tmp_path: Path) -> None:
    """Writing the stream again changes nothing: the old literals go first."""
    lens = RDFLens()
    stream = list(ir.parse(FIXTURE, dataset_id=DATASET_ID))
    lens.write(stream, dataset_id=DATASET_ID)
    before = lens.graph.serialize(format="turtle")
    lens.write(stream, dataset_id=DATASET_ID)
    assert lens.graph.serialize(format="turtle") == before
    assert set(lens.graph.objects(CODE_LIST, PREF_LABEL)) == _en_fr("Yes / No", "Oui / Non")
