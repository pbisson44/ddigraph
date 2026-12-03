"""Tests for :mod:`ddigraph.lens.rdf`: the laws and rules, the IRIs, the refusals, and Turtle."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_lens_memory import FIXTURES, LawTests, dataset, node, rel

from ddigraph import ir, urn
from ddigraph.conform import canonical, diff
from ddigraph.ir.model import GraphChunk, Node, Relationship, Text, user_id_properties
from ddigraph.lens.memory import MemoryLens
from ddigraph.rdf import vocabulary
from ddigraph.schema._generated.model import NODE_PROPERTIES, RELATIONSHIPS

rdflib = pytest.importorskip("rdflib")

# Not XSD: pytest reads every module-level name while collecting, and reading
# a name the XSD namespace lacks warns. The tests say rdflib.namespace.XSD.
from rdflib import BNode, Graph, Literal, URIRef  # noqa: E402
from rdflib.namespace import DCTERMS, RDF, RDFS  # noqa: E402

from ddigraph.lens import rdf  # noqa: E402
from ddigraph.lens.rdf import RDFLens  # noqa: E402

EX = "http://example.org/"


def _subject(lens: RDFLens, key: str) -> Any:
    return lens.graph.value(None, URIRef(rdf.KEY), Literal(key))


class TestRDFLens(LawTests):
    def make(self) -> RDFLens:
        return RDFLens()

    def set_user_property(self, lens: Any, key: str, name: str, value: str) -> None:
        lens.graph.add((_subject(lens, key), URIRef(EX + name), Literal(value)))

    def user_property(self, lens: Any, key: str, name: str) -> object:
        value = lens.graph.value(_subject(lens, key), URIRef(EX + name))
        return None if value is None else str(value)

    def set_user_edge_property(self, lens: Any, rel: Relationship, name: str, value: str) -> None:
        lens.graph.add((URIRef(rdf.statement_iri(rel)), URIRef(EX + name), Literal(value)))

    def user_edge_property(self, lens: Any, rel: Relationship, name: str) -> object:
        value = lens.graph.value(URIRef(rdf.statement_iri(rel)), URIRef(EX + name))
        return None if value is None else str(value)

    def holds(self, lens: Any, item: Node) -> bool:
        iri = URIRef(urn.text(item.identity))
        return any(term == iri or item.key in term for triple in lens.graph for term in triple)


def _turtle(lens: RDFLens) -> str:
    return str(lens.graph.serialize(format="turtle"))


def _from_turtle(text: str) -> RDFLens:
    return RDFLens(Graph().parse(data=text, format="turtle"))


# -- the layout -----------------------------------------------------------------------------


def test_a_node_is_its_identity_as_an_iri_with_its_key_types_and_properties() -> None:
    lens = RDFLens()
    home = dataset("a")
    study = node("Study", "s", name=Text("survey"), title=Text("The survey", "en"), label=Text("S"))
    lens.write([GraphChunk([home, study])], dataset_id="a")
    subject = URIRef(urn.text(study.identity))

    assert str(subject) == "urn:ddigraph:scoped:d:s"
    assert set(lens.graph.predicate_objects(subject)) == {
        (URIRef(rdf.KEY), Literal(study.key)),
        (RDF.type, URIRef(vocabulary.DISCO + "Study")),
        (RDF.type, URIRef(vocabulary.DDIGRAPH + "Study")),
        (URIRef(rdf.NAME), Literal("survey")),
        (DCTERMS.title, Literal("The survey", lang="en")),
        (RDFS.label, Literal("S")),
        (DCTERMS.isPartOf, URIRef(urn.text(home.identity))),
    }


def test_a_skos_node_takes_the_skos_labelling_predicates() -> None:
    lens = RDFLens()
    category = node("Category", "c", label=Text("Old"), description=Text("Over 65"))
    lens.write([GraphChunk([category])], dataset_id="a")
    subject = URIRef(urn.text(category.identity))

    assert lens.graph.value(subject, URIRef(vocabulary.SKOS + "prefLabel")) == Literal("Old")
    assert lens.graph.value(subject, URIRef(vocabulary.SKOS + "definition")) == Literal("Over 65")


_SKOS_LABELLING = {URIRef(vocabulary.SKOS + "prefLabel"), URIRef(vocabulary.SKOS + "definition")}
_PLAIN_LABELLING = {
    URIRef(vocabulary.property_iri(name, skos_typed=False)) for name in ("label", "description")
}
_LIFE = node("Category", "x", flavor="lifecycle", label=Text("A"), description=Text("E"))
_CDI = node("CDIConceptualVariable", "x", flavor="cdi", label=Text("B"), description=Text("D"))
_LIFE_STUB = node("Category", "x", flavor="lifecycle", unresolved="not_in_file")


@pytest.mark.parametrize(
    ("writes", "label"),
    [
        ([("life", _LIFE), ("cdi", _CDI)], "B"),
        ([("cdi", _CDI), ("life", _LIFE)], "A"),
        ([("cdi", _CDI), ("life", _LIFE_STUB)], "B"),  # the stub makes the node a skos:Concept
    ],
    ids=["skos-first", "skos-last", "skos-stub"],
)
def test_a_skos_and_a_plain_label_of_one_node_share_one_value_per_property(
    writes: list[tuple[str, Node]], label: str
) -> None:
    memory, lens = MemoryLens(), RDFLens()
    for written, item in writes:
        for each in (memory, lens):
            each.write([GraphChunk([dataset(written), item])], dataset_id=written)
    subject = URIRef(urn.text(_LIFE.identity))

    for dataset_id in ("life", "cdi", None):
        expected = canonical(memory.read(dataset_id=dataset_id))
        assert diff(expected, canonical(lens.read(dataset_id=dataset_id))) == []
    for dataset_id in ("life", "cdi"):
        read = canonical(lens.read(dataset_id=dataset_id))
        assert next(i for i in read.nodes if i.key == _LIFE.key).properties["label"] == Text(label)
    predicates = set(lens.graph.predicates(subject))
    assert predicates & _SKOS_LABELLING == _SKOS_LABELLING
    assert not predicates & _PLAIN_LABELLING


def test_a_relabelling_reload_leaves_no_old_labelling_triple() -> None:
    lens = RDFLens()
    concept = node("Concept", "c", label=Text("Old"), description=Text("Old too"))
    lens.write([GraphChunk([dataset("a"), concept])], dataset_id="a")
    subject = URIRef(urn.text(concept.identity))

    lens.write([GraphChunk([dataset("a"), node("Universe", "c")])], dataset_id="a")

    assert not set(lens.graph.predicates(subject)) & (_SKOS_LABELLING | _PLAIN_LABELLING)
    lens.write(
        [GraphChunk([dataset("a"), node("Universe", "c", label=Text("New"))])], dataset_id="a"
    )
    assert set(lens.graph.objects(subject, RDFS.label)) == {Literal("New")}
    again = [GraphChunk([dataset("a"), node("Concept", "c")])]
    lens.write(again, dataset_id="a")

    assert not set(lens.graph.predicates(subject)) & (_SKOS_LABELLING | _PLAIN_LABELLING)
    assert diff(canonical(again), canonical(lens.read())) == []


def test_a_stub_carries_its_reason() -> None:
    lens = RDFLens()
    stub = node("Concept", "c", unresolved="not_in_file")
    lens.write([GraphChunk([stub])], dataset_id="a")

    reason = lens.graph.value(URIRef(urn.text(stub.identity)), URIRef(rdf.UNRESOLVED_REASON))
    assert reason == Literal("not_in_file")


def test_a_relationship_is_a_plain_triple_and_a_statement() -> None:
    lens = RDFLens()
    variable, category = node("Variable", "v"), node("Category", "c")
    uses = rel("USES_CATEGORY", variable, category, ordinal=2, resolution="exact")
    lens.write([GraphChunk([variable, category], [uses])], dataset_id="a")
    start, end = URIRef(urn.text(variable.identity)), URIRef(urn.text(category.identity))
    relation = URIRef(vocabulary.project_predicate_iri("USES_CATEGORY"))
    statement = URIRef(rdf.statement_iri(uses))

    assert (
        str(statement) == f"urn:ddigraph:relationship:{variable.key}:USES_CATEGORY:{category.key}:2"
    )
    assert (start, relation, end) in lens.graph
    assert set(lens.graph.predicate_objects(statement)) == {
        (RDF.type, RDF.Statement),
        (RDF.subject, start),
        (RDF.predicate, relation),
        (RDF.object, end),
        (URIRef(rdf.ORDINAL), Literal(2)),
        (URIRef(rdf.RESOLUTION), Literal("exact")),
    }
    unordered = rel("USES_CONCEPT", variable, category)
    assert rdf.statement_iri(unordered).endswith(f":USES_CONCEPT:{category.key}")


@pytest.mark.parametrize(
    ("type_", "start", "end", "published", "inverted"),
    [
        ("USES_CODELIST", "Variable", "CodeList", vocabulary.DISCO + "responseDomain", False),
        ("HAS_CATEGORY", "CodeList", "Category", vocabulary.SKOS + "inScheme", True),
    ],
)
def test_a_relationship_takes_its_published_predicate_beside_the_project_one(
    type_: str, start: str, end: str, published: str, inverted: bool
) -> None:
    lens = RDFLens()
    first, second = node(start, "s", flavor="lifecycle"), node(end, "e", flavor="lifecycle")
    edge = rel(type_, first, second, ordinal=0) if inverted else rel(type_, first, second)
    lens.write([GraphChunk([dataset("a"), first, second], [edge])], dataset_id="a")
    one, other = URIRef(urn.text(first.identity)), URIRef(urn.text(second.identity))

    assert (one, URIRef(vocabulary.project_predicate_iri(type_)), other) in lens.graph
    assert ((other, URIRef(published), one) if inverted else (one, URIRef(published), other)) in (
        lens.graph
    )
    assert [item.relationships for item in lens.read(dataset_id="a")] == [[edge]]
    lens.purge("a")
    assert len(lens.graph) == 0


def test_a_category_is_in_the_scheme_of_the_code_list_that_holds_its_code() -> None:
    """A code with an ID is a node, so the category is in its code list's scheme, not the code's.

    DDI 3.2 and 3.3 give every Code an ID: ``CodeList -CONTAINS-> Code
    -HAS_CATEGORY-> Category``. The edges come in either order; here the
    code's comes first.
    """
    lens = RDFLens()
    code_list = node("CodeList", "cl", flavor="lifecycle")
    code = node("Code", "c1", flavor="lifecycle")
    category = node("Category", "cat", flavor="lifecycle")
    first = GraphChunk(
        [dataset("a"), category, code], [rel("HAS_CATEGORY", code, category, ordinal=0)]
    )
    second = GraphChunk([code_list], [rel("CONTAINS", code_list, code, ordinal=0)])
    lens.write([first, second], dataset_id="a")
    in_scheme = URIRef(vocabulary.SKOS + "inScheme")
    concept = URIRef(urn.text(category.identity))

    assert set(lens.graph.objects(concept, in_scheme)) == {URIRef(urn.text(code_list.identity))}
    assert (URIRef(urn.text(code.identity)), RDF.type, None) in lens.graph
    lens.purge("a")
    assert len(lens.graph) == 0


def test_a_category_of_a_code_no_code_list_holds_is_in_no_scheme() -> None:
    lens = RDFLens()
    code = node("Code", "c1", flavor="lifecycle")
    category = node("Category", "cat", flavor="lifecycle")
    edge = rel("HAS_CATEGORY", code, category, ordinal=0)
    lens.write([GraphChunk([dataset("a"), code, category], [edge])], dataset_id="a")

    assert (None, URIRef(vocabulary.SKOS + "inScheme"), None) not in lens.graph


def test_a_concept_map_s_ends_are_its_xkos_source_and_target_concepts() -> None:
    """DDI-CDI names both ends of many classes HAS_SOURCE and HAS_TARGET.

    Only a concept map's are XKOS terms: a correspondence table's source is
    a level, which ``xkos:sourceConcept`` would call a concept.
    """
    lens = RDFLens()
    concept_map = node("CDIConceptMap", "map", flavor="cdi")
    source = node("CDIConcept", "from", flavor="cdi")
    target = node("CDIConcept", "to", flavor="cdi")
    table = node("CDICorrespondenceTable", "table", flavor="cdi")
    level = node("CDIGenericEntity", "level", flavor="cdi", entity_type="Level")
    edges = [
        rel("HAS_SOURCE", concept_map, source),
        rel("HAS_TARGET", concept_map, target),
        rel("HAS_CONCEPT_MAP", table, concept_map),
        rel("HAS_SOURCE", table, level),
    ]
    nodes = [dataset("a"), concept_map, source, target, table, level]
    lens.write([GraphChunk(nodes, edges)], dataset_id="a")

    def iri(item: Node) -> URIRef:
        return URIRef(urn.text(item.identity))

    def pairs(name: str) -> set[tuple[Any, Any]]:
        return set(lens.graph.subject_objects(URIRef(vocabulary.XKOS + name)))

    assert pairs("sourceConcept") == {(iri(concept_map), iri(source))}
    assert pairs("targetConcept") == {(iri(concept_map), iri(target))}
    assert pairs("madeOf") == {(iri(table), iri(concept_map))}
    read = [edge for chunk in lens.read(dataset_id="a") for edge in chunk.relationships]
    assert sorted(read, key=repr) == sorted(edges, key=repr)
    lens.purge("a")
    assert len(lens.graph) == 0


def test_a_member_is_part_of_its_dataset_node_until_the_dataset_goes() -> None:
    lens = RDFLens()
    shared = node("Variable", "v")
    lens.write([GraphChunk([dataset("a"), shared])], dataset_id="a")
    lens.write([GraphChunk([dataset("b"), shared])], dataset_id="b")
    subject = URIRef(urn.text(shared.identity))
    homes = {URIRef(urn.text(dataset(name).identity)) for name in ("a", "b")}

    assert set(lens.graph.objects(subject, DCTERMS.isPartOf)) == homes
    lens.purge("a")
    assert set(lens.graph.objects(subject, DCTERMS.isPartOf)) == {
        URIRef(urn.text(dataset("b").identity))
    }


def test_a_node_two_flavors_hold_has_the_classes_of_both_labels() -> None:
    lens = RDFLens()
    lens.write([GraphChunk([node("Category", "c", flavor="lifecycle")])], dataset_id="a")
    lens.write([GraphChunk([node("CDICategory", "c", flavor="cdi")])], dataset_id="b")

    assert set(lens.graph.objects(URIRef("urn:ddigraph:scoped:d:c"), RDF.type)) == {
        URIRef(vocabulary.SKOS + "Concept"),
        URIRef(vocabulary.CDI + "Category"),
        URIRef(vocabulary.DDIGRAPH + "Category"),
        URIRef(vocabulary.DDIGRAPH + "CDICategory"),
    }


def test_a_cdi_node_carries_its_cdi_class_and_loses_it_with_its_label() -> None:
    lens = RDFLens()
    lens.write([GraphChunk([node("CDIConcept", "c", flavor="cdi")])], dataset_id="a")
    subject = URIRef("urn:ddigraph:scoped:d:c")

    assert URIRef(vocabulary.CDI + "Concept") in set(lens.graph.objects(subject, RDF.type))
    lens.write([GraphChunk([node("CDICategory", "c", flavor="cdi")])], dataset_id="a")
    assert set(lens.graph.objects(subject, RDF.type)) == {
        URIRef(vocabulary.SKOS + "Concept"),
        URIRef(vocabulary.CDI + "Category"),
        URIRef(vocabulary.DDIGRAPH + "CDICategory"),
    }


def test_a_cdi_export_types_each_cdi_node_with_its_cdi_class() -> None:
    lens, stream = RDFLens(), list(ir.parse(FIXTURES / "cdi_sample.xml", dataset_id="cdi"))
    lens.write(stream, dataset_id="cdi")
    typed = 0
    for subject in set(lens.graph.subjects(URIRef(rdf.KEY), None)):
        types = {str(type_) for type_ in lens.graph.objects(subject, RDF.type)}
        (label,) = {vocabulary.label_for_class_iri(type_) or "" for type_ in types} - {""}
        official = {type_ for type_ in types if type_.startswith(vocabulary.CDI)}
        if label in ("Dataset", "CDIGenericEntity"):
            assert official == set()
        else:
            assert official == {vocabulary.CDI + label.removeprefix("CDI")}, label
            typed += 1

    assert typed == 8
    assert diff(canonical(stream), canonical(lens.read(dataset_id="cdi"))) == []  # read as before


def test_a_membership_holds_the_provenance_and_the_dataset_node_its_own() -> None:
    lens = RDFLens()
    variable, home = node("Variable", "v", line=7), dataset("a b")
    lens.write([GraphChunk([home, variable])], dataset_id="a b")
    membership = URIRef(rdf.membership_iri("a b", variable.key))

    assert str(membership) == f"urn:ddigraph:membership:a%20b:{variable.key}"
    assert set(lens.graph.predicate_objects(membership)) == {
        (RDF.type, URIRef(rdf.MEMBERSHIP)),
        (URIRef(rdf.MEMBER), URIRef(urn.text(variable.identity))),
        (URIRef(rdf.DATASET), Literal("a b")),
        (URIRef(rdf.SOURCE), Literal("hand.xml")),
        (URIRef(rdf.FLAVOR), Literal("codebook")),
        (URIRef(rdf.LINE), Literal(7)),
    }
    home_iri = URIRef(urn.text(home.identity))
    assert lens.graph.value(home_iri, URIRef(rdf.SOURCE)) == Literal("hand.xml")
    assert (None, URIRef(rdf.MEMBER), home_iri) not in lens.graph


@pytest.mark.parametrize("items", [[3, 1], [1.5, 0.5], [True, False], ["b", "a"]])
def test_values_are_literals_and_lists_keep_their_order(items: list[Any]) -> None:
    lens = RDFLens()
    category = node("Category", "c", external_references=items, label=Text("x"))
    lens.write([GraphChunk([category])], dataset_id="a")
    subject = URIRef(urn.text(category.identity))
    head = lens.graph.value(subject, URIRef(vocabulary.property_iri("external_references")))

    assert list(rdflib.collection.Collection(lens.graph, head)) == [Literal(i) for i in items]
    assert Literal(3).datatype == rdflib.namespace.XSD.integer
    assert lens.graph.value(subject, URIRef(vocabulary.SKOS + "prefLabel")) == Literal("x")


@pytest.mark.parametrize("label", ["Variable", "Category"])
def test_external_references_are_a_list_under_their_own_predicate(label: str) -> None:
    lens = RDFLens()
    item = node(label, "n", external_references=["urn:x:2", "urn:x:1"])
    lens.write([GraphChunk([item])], dataset_id="a")
    subject = URIRef(urn.text(item.identity))
    head = lens.graph.value(subject, URIRef(vocabulary.DDIGRAPH + "externalReferences"))

    assert list(rdflib.collection.Collection(lens.graph, head)) == [
        Literal("urn:x:2"),
        Literal("urn:x:1"),
    ]
    assert (None, URIRef(vocabulary.SKOS + "exactMatch"), None) not in lens.graph


# -- determinism and the Turtle file --------------------------------------------------------


@pytest.mark.parametrize("path", sorted(FIXTURES.glob("*.xml")), ids=lambda path: path.name)
def test_two_writes_of_one_stream_serialise_to_the_same_turtle(path: Path) -> None:
    stream = list(ir.parse(path, dataset_id=path.stem, chunk_size=1))
    first, second = RDFLens(), RDFLens()
    first.write(stream, dataset_id=path.stem)
    second.write(stream, dataset_id=path.stem)
    text = _turtle(first)

    assert _turtle(second) == text
    first.write(stream, dataset_id=path.stem)
    assert _turtle(first) == text
    back = canonical(_from_turtle(text).read(dataset_id=path.stem))
    assert diff(canonical(stream), back) == []


def test_lists_and_texts_survive_a_turtle_file() -> None:
    stream = [
        GraphChunk(
            [
                dataset("a"),
                node("Category", "c", external_references=[3, 2], label=Text("x")),
                node("Variable", "v", external_references=["z", "a"], label=Text("y", "en")),
                node("Variable", "w", external_references=[2.5, 0.5]),
                node("Universe", "u", external_references=[False, True]),
            ]
        )
    ]
    lens, other = RDFLens(), RDFLens()
    lens.write(stream, dataset_id="a")
    other.write(stream, dataset_id="a")

    text = _turtle(lens)

    assert "_:" not in text  # every blank node is a list, written inline
    assert _turtle(other) == text
    assert diff(canonical(stream), canonical(_from_turtle(text).read(dataset_id="a"))) == []


def test_a_reload_and_a_purge_leave_no_triple_behind() -> None:
    lens = RDFLens()
    variable = node("Variable", "v", external_references=["a", "b"])
    category = node("Category", "c", external_references=["c"])
    edges = [rel("USES_CATEGORY", variable, category, ordinal=0)]
    stream = [GraphChunk([dataset("a"), variable, category], edges)]
    lens.write(stream, dataset_id="a")
    size = len(lens.graph)

    lens.write(stream, dataset_id="a")

    assert len(lens.graph) == size
    assert lens.purge("a") == 3
    assert len(lens.graph) == 0


def test_the_lens_reads_the_graph_it_is_given() -> None:
    graph = Graph()
    RDFLens(graph).write([GraphChunk([dataset("a")])], dataset_id="a")
    assert [item.key for item in canonical(RDFLens(graph).read()).nodes] == [dataset("a").key]


# -- user IDs -------------------------------------------------------------------------------


def _with_user_ids(*pairs: tuple[str, str]) -> Node:
    ids: dict[str, Any] = user_id_properties(pairs)
    return node("CodeList", "cl", flavor="lifecycle", **ids)


def _user_ids(lens: RDFLens) -> set[Any]:
    """Return every user ID the graph holds, as a subject or as an object."""
    terms = {term for triple in lens.graph for term in (triple[0], triple[2])}
    return {term for term in terms if str(term).startswith(rdf.USER_ID_PREFIX)}


def test_a_user_id_is_a_resource_with_its_value_and_its_type() -> None:
    lens = RDFLens()
    code_list = _with_user_ids(("IMDB", "100"), ("", "a b:c"))
    lens.write([GraphChunk([dataset("a"), code_list])], dataset_id="a")
    subject = URIRef(urn.text(code_list.identity))
    imdb = URIRef(rdf.user_id_iri(code_list.key, "IMDB", "100"))
    plain = URIRef(rdf.user_id_iri(code_list.key, "", "a b:c"))

    assert str(plain) == f"urn:ddigraph:user-id:{code_list.key}::a%20b%3Ac"
    assert set(lens.graph.objects(subject, URIRef(rdf.USER_ID))) == {imdb, plain}
    assert set(lens.graph.predicate_objects(imdb)) == {
        (RDF.type, URIRef(rdf.USER_ID_CLASS)),
        (URIRef(rdf.USER_ID_TYPE), Literal("IMDB")),
        (URIRef(rdf.USER_ID_VALUE), Literal("100")),
    }
    assert set(lens.graph.predicate_objects(plain)) == {
        (RDF.type, URIRef(rdf.USER_ID_CLASS)),
        (URIRef(rdf.USER_ID_VALUE), Literal("a b:c")),
    }
    lists = {rdf.predicate(name, "CodeList") for name in ("user_ids", "user_id_types")}
    assert not lists & {str(term) for term in lens.graph.predicates()}
    back = canonical(_from_turtle(_turtle(lens)).read(dataset_id="a"))
    assert diff(canonical([GraphChunk([dataset("a"), code_list])]), back) == []


def test_a_rewrite_and_a_purge_leave_no_old_user_id() -> None:
    lens = RDFLens()
    before = _with_user_ids(("IMDB", "100"), ("SSME", "CL5"))
    lens.write([GraphChunk([dataset("a"), before])], dataset_id="a")
    after = _with_user_ids(("IMDB", "101"))
    lens.write([GraphChunk([dataset("a"), after])], dataset_id="a")

    assert _user_ids(lens) == {URIRef(rdf.user_id_iri(after.key, "IMDB", "101"))}

    lens.write([GraphChunk([dataset("a"), _with_user_ids()])], dataset_id="a")

    assert _user_ids(lens) == set()
    assert (None, URIRef(rdf.USER_ID), None) not in lens.graph

    lens.write([GraphChunk([dataset("a"), before])], dataset_id="a")
    lens.purge("a")

    assert len(lens.graph) == 0


def test_a_stub_keeps_the_user_ids_of_the_node_it_stands_for() -> None:
    """A stub owns no property, so writing one leaves the node's user IDs alone."""
    lens = RDFLens()
    code_list = _with_user_ids(("IMDB", "100"))
    lens.write([GraphChunk([dataset("a"), code_list])], dataset_id="a")
    stub = node("CodeList", "cl", flavor="lifecycle", unresolved="not_in_file")
    lens.write([GraphChunk([dataset("b"), stub])], dataset_id="b")

    assert _user_ids(lens) == {URIRef(rdf.user_id_iri(code_list.key, "IMDB", "100"))}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("no value", "a user ID without its ddigraph:userIdValue"),
        ("empty value", "a user ID with an empty value"),
        ("two values", "2 values of .*userIdValue"),
        ("two types", "2 values of .*userIdType"),
        ("number", "is not a string"),
        ("twice", "two user IDs of one type and value"),
    ],
)
def test_the_reader_refuses_a_user_id_it_did_not_write(change: str, message: str) -> None:
    lens = RDFLens()
    code_list = _with_user_ids(("IMDB", "100"))
    lens.write([GraphChunk([dataset("a"), code_list])], dataset_id="a")
    graph = lens.graph
    user_id = URIRef(rdf.user_id_iri(code_list.key, "IMDB", "100"))
    value, type_ = URIRef(rdf.USER_ID_VALUE), URIRef(rdf.USER_ID_TYPE)
    if change == "no value":
        graph.remove((user_id, value, None))
    elif change == "empty value":
        graph.set((user_id, value, Literal("")))
    elif change == "two values":
        graph.add((user_id, value, Literal("101")))
    elif change == "two types":
        graph.add((user_id, type_, Literal("SSME")))
    elif change == "number":
        graph.set((user_id, value, Literal(100)))
    else:  # a user's resource beside the lens's, with the same type and value
        other = URIRef(EX + "id")
        graph.add((URIRef(urn.text(code_list.identity)), URIRef(rdf.USER_ID), other))
        graph.add((other, type_, Literal("IMDB")))
        graph.add((other, value, Literal("100")))

    with pytest.raises(ValueError, match=message):
        list(lens.read(dataset_id="a"))


# -- the reader never guesses ---------------------------------------------------------------


def _stream() -> list[GraphChunk]:
    variable, concept = node("Variable", "v", name=Text("age")), node("Concept", "c")
    return [GraphChunk([dataset("a"), variable, concept], [rel("USES_CONCEPT", variable, concept)])]


def _written() -> tuple[RDFLens, Any]:
    lens = RDFLens()
    stream = _stream()
    lens.write(stream, dataset_id="a")
    return lens, URIRef(urn.text(stream[0].nodes[1].identity))


def _renamed(lens: RDFLens, old: Any, new: Any) -> None:
    """Move every triple of ``old``, as subject or object, to ``new``."""
    for predicate, value in list(lens.graph.predicate_objects(old)):
        lens.graph.remove((old, predicate, value))
        lens.graph.add((new, predicate, value))
    for subject, predicate in list(lens.graph.subject_predicates(old)):
        lens.graph.remove((subject, predicate, old))
        lens.graph.add((subject, predicate, new))


@pytest.mark.parametrize(
    ("iri", "message"),
    [
        (URIRef("http://example.org/v"), "not the IRI of an identity"),
        (URIRef(""), "not the IRI of an identity"),
        (URIRef("urn:ddigraph:scoped::v"), "not the IRI of an identity"),
        (BNode("v"), "is not an IRI"),
    ],
)
def test_the_reader_refuses_a_node_that_is_no_identity(iri: Any, message: str) -> None:
    lens, subject = _written()
    _renamed(lens, subject, iri)

    for dataset_id in ("a", None):
        with pytest.raises(ValueError, match=message):
            list(lens.read(dataset_id=dataset_id))


def test_the_reader_refuses_a_key_that_disagrees_with_the_iri() -> None:
    lens, subject = _written()
    lens.graph.set((subject, URIRef(rdf.KEY), Literal("0" * 32)))

    with pytest.raises(ValueError, match="is not the IRI's key"):
        list(lens.read())
    lens.graph.add((subject, URIRef(rdf.KEY), Literal(urn.key(urn.parse(str(subject))))))
    with pytest.raises(ValueError, match="is not the IRI's key"):
        list(lens.read(dataset_id="a"))

    lens, subject = _written()  # the key the lens wrote, and a wrong second one
    lens.graph.add((subject, URIRef(rdf.KEY), Literal("0" * 32)))
    for dataset_id in ("a", None):
        with pytest.raises(ValueError, match="is not the IRI's key"):
            list(lens.read(dataset_id=dataset_id))


def test_the_reader_refuses_a_statement_end_that_is_no_identity() -> None:
    lens, subject = _written()
    statement = lens.graph.value(None, RDF.subject, subject)
    lens.graph.set((statement, RDF.object, URIRef("http://example.org/c")))

    with pytest.raises(ValueError, match="not the IRI of an identity"):
        list(lens.read(dataset_id="a"))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("label", "2 codebook labels"),
        ("value", "two values with no language, or two of one language"),
        ("languages", "two values with no language, or two of one language"),
        ("list", "is not an rdf:List"),
        ("cycle", "is a cyclic rdf:List"),
        ("item", "2 values of .*#first"),
        ("literal", "is not a literal"),
        ("language", "has a language, which only a text property"),
        ("tagged item", "has a language, which only a text property"),
        ("predicate", "is no relationship type of the spec"),
        ("predicates", "2 values of .*#predicate"),
        ("subjects", "2 values of .*#subject"),
        ("objects", "2 values of .*#object"),
        ("ordinals", "2 values of .*ordinal"),
        ("resolutions", "2 values of .*resolution"),
        ("reasons", "2 values of .*unresolvedReason"),
        ("provenance", "no provenance"),
        ("line", "is not an integer"),
        ("sources", "2 values of .*source"),
        ("flavors", "2 values of .*flavor"),
        ("lines", "2 values of .*line"),
        ("member", "without its ddigraph:member"),
        ("members", "2 values of .*member"),
        ("dataset", "without its ddigraph:dataset"),
        ("datasets", "2 values of .*dataset"),
        ("memberships", "2 memberships in 'a'"),
    ],
)
def test_the_reader_refuses_what_it_did_not_write(change: str, message: str) -> None:
    lens, subject = _written()
    graph = lens.graph
    references = URIRef(vocabulary.property_iri("external_references"))
    statement = graph.value(None, RDF.subject, subject)
    membership = graph.value(None, URIRef(rdf.MEMBER), subject)
    concept = URIRef("urn:ddigraph:scoped:d:c")
    cell = BNode()
    second = {
        "predicates": (statement, RDF.predicate, URIRef(EX + "related")),
        "subjects": (statement, RDF.subject, concept),
        "objects": (statement, RDF.object, subject),
        "ordinals": (statement, URIRef(rdf.ORDINAL), Literal(1)),
        "resolutions": (statement, URIRef(rdf.RESOLUTION), Literal("exact")),
        "reasons": (subject, URIRef(rdf.UNRESOLVED_REASON), Literal("not_in_file")),
        "sources": (membership, URIRef(rdf.SOURCE), Literal("other.xml")),
        "flavors": (membership, URIRef(rdf.FLAVOR), Literal("cdi")),
        "lines": (membership, URIRef(rdf.LINE), Literal(8)),
        "members": (membership, URIRef(rdf.MEMBER), concept),
        "datasets": (membership, URIRef(rdf.DATASET), Literal("b")),
    }
    first = {  # what the lens wrote none of
        "ordinals": Literal(0),
        "resolutions": Literal("latest-declared"),
        "reasons": Literal("x"),
        "lines": Literal(7),
    }
    if change in second:
        start, term, _value = second[change]
        if change in first:
            graph.add((start, term, first[change]))
        graph.add(second[change])
    elif change == "label":
        graph.add((subject, RDF.type, URIRef(vocabulary.DDIGRAPH + "Concept")))
    elif change == "value":
        graph.add((subject, URIRef(rdf.NAME), Literal("years")))
    elif change == "languages":  # a tag's case does not make it another language
        graph.add((subject, URIRef(rdf.NAME), Literal("âge", lang="fr")))
        graph.add((subject, URIRef(rdf.NAME), Literal("Âge", lang="FR")))
    elif change == "list":
        graph.add((subject, references, BNode()))
    elif change == "cycle":  # the list's rest is the list
        graph.add((subject, references, cell))
        graph.add((cell, RDF.first, Literal("a")))
        graph.add((cell, RDF.rest, cell))
    elif change == "item":
        graph.add((subject, references, cell))
        graph.add((cell, RDF.first, Literal("a")))
        graph.add((cell, RDF.first, Literal("b")))
        graph.add((cell, RDF.rest, RDF.nil))
    elif change == "literal":
        graph.set((subject, URIRef(rdf.NAME), URIRef(EX + "age")))
    elif change == "language":
        graph.set((subject, URIRef(vocabulary.property_iri("ddi_id")), Literal("v", lang="en")))
    elif change == "tagged item":  # a list never holds a Text
        graph.add((subject, references, cell))
        graph.add((cell, RDF.first, Literal("a", lang="en")))
        graph.add((cell, RDF.rest, RDF.nil))
    elif change == "predicate":
        graph.set((statement, RDF.predicate, URIRef(EX + "related")))
    elif change == "provenance":
        graph.remove((membership, URIRef(rdf.SOURCE), None))
    elif change == "line":
        graph.set((membership, URIRef(rdf.LINE), Literal("seven")))
    elif change == "member":
        graph.remove((membership, URIRef(rdf.MEMBER), None))
    elif change == "memberships":  # a second membership resource of the node in "a"
        other = URIRef(EX + "membership")
        graph.add((other, RDF.type, URIRef(rdf.MEMBERSHIP)))
        graph.add((other, URIRef(rdf.MEMBER), subject))
        graph.add((other, URIRef(rdf.DATASET), Literal("a")))
        graph.add((other, URIRef(rdf.SOURCE), Literal("other.xml")))
        graph.add((other, URIRef(rdf.FLAVOR), Literal("codebook")))
    else:
        graph.remove((membership, URIRef(rdf.DATASET), None))

    with pytest.raises(ValueError, match=message):
        list(lens.read(dataset_id=None if change in ("dataset", "datasets") else "a"))
    if change == "memberships":  # read() finds the two as well
        with pytest.raises(ValueError, match=message):
            list(lens.read())


def test_a_statement_the_lens_did_not_write_is_left_alone() -> None:
    lens, subject = _written()
    graph = lens.graph
    asserted = URIRef(EX + "assertedBy")
    # A user's reification of the name triple, three times: no IRI under the lens's prefix.
    users = [BNode(), BNode(rdf.STATEMENT_PREFIX + "x"), URIRef(EX + "statement")]
    for statement in users:
        graph.add((statement, RDF.type, RDF.Statement))
        graph.add((statement, RDF.subject, subject))
        graph.add((statement, RDF.predicate, URIRef(rdf.NAME)))
        graph.add((statement, RDF.object, Literal("age")))
        graph.add((statement, asserted, Literal("me")))

    for dataset_id in ("a", None):
        assert diff(canonical(_stream()), canonical(lens.read(dataset_id=dataset_id))) == []
    lens.purge("a")
    assert [(statement, asserted, Literal("me")) in graph for statement in users] == [True] * 3


def test_a_typed_literal_the_lens_does_not_write_is_refused() -> None:
    lens = RDFLens()
    sequence = node("Sequence", "s", flavor="lifecycle", construct_count=1)
    lens.write([GraphChunk([sequence])], dataset_id="a")
    count = URIRef(vocabulary.property_iri("construct_count"))
    date = Literal("2026-11-01", datatype=rdflib.namespace.XSD.date)
    lens.graph.set((URIRef(urn.text(sequence.identity)), count, date))

    with pytest.raises(ValueError, match="not a value this lens writes"):
        list(lens.read())


def test_the_lens_terms_are_no_other_predicate() -> None:
    properties = {
        rdf.predicate(prop.name, label)
        for (_flavor, label), spec in NODE_PROPERTIES.items()
        for prop in spec
    }
    relations = {vocabulary.project_predicate_iri(spec.type) for spec in RELATIONSHIPS}

    assert len(set(rdf.TERMS)) == len(rdf.TERMS)
    assert not (set(rdf.TERMS) - {rdf.NAME}) & properties
    assert not set(rdf.TERMS) & relations
    assert not properties & relations
    assert len(relations) == len({spec.type for spec in RELATIONSHIPS})  # one predicate per type


def test_name_and_title_are_separate_predicates_for_every_label() -> None:
    for (_flavor, label), spec in NODE_PROPERTIES.items():
        predicates = [rdf.predicate(prop.name, label) for prop in spec]
        assert len(set(predicates)) == len(predicates), label
