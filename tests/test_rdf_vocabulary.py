"""Tests for the ddigraph RDF vocabulary.

The vocabulary is the part of this release consumers will actually key
their queries on, so these tests care less about individual mappings than
about the properties that make the vocabulary usable at all: that it is
total, that it is unambiguous, and that nothing leaks a Neo4j
relationship name or a Python attribute name into predicate space.

``ddigraph.rdf.vocabulary`` imports no ``rdflib``, so all of this runs on
a base install.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import pytest

from ddigraph.ir.cdi import _CLASSES as CDI_ELEMENT_LABELS
from ddigraph.rdf import vocabulary as v
from ddigraph.schema._generated.model import LABELS, RELATIONSHIPS

ALL_LABELS = sorted({label for labels in LABELS.values() for label in labels})
ALL_REL_TYPES = sorted({spec.type for spec in RELATIONSHIPS})


def test_namespace_is_versioned_independently_of_the_package() -> None:
    """The namespace must not move when the package version moves.

    Consumers key queries on these IRIs. A namespace carrying the release
    version would invalidate every one of them on each minor bump, which is
    the interoperability failure this vocabulary exists to end.
    """
    import ddigraph

    assert v.VOCABULARY_VERSION not in ddigraph.__version__ or ddigraph.__version__.startswith(
        "0.0.0"
    )
    assert v.DDIGRAPH.endswith(f"/ns/{v.VOCABULARY_VERSION}/")


def test_namespace_is_owned_by_this_project() -> None:
    """No squatting on ddialliance.org or example.org, as the demos did."""
    assert v.DDIGRAPH.startswith("https://pbisson44.github.io/ddigraph/")


@pytest.mark.parametrize("label", ALL_LABELS)
def test_every_schema_label_gets_exactly_one_project_class(label: str) -> None:
    """The mapping is total: no label falls through without a class IRI."""
    iris = v.class_iris(label)

    assert iris[-1] == v.DDIGRAPH + label
    assert len(iris) == len(set(iris))
    assert all(iri.startswith(("http://", "https://")) for iri in iris)


@pytest.mark.parametrize("label", ALL_LABELS)
def test_project_class_is_always_present(label: str) -> None:
    """Round-tripping must never depend on the alignment table.

    The standard alignment is many-to-one, so the project-namespace type is
    the only thing that can identify the original label. It is emitted for
    every node, aligned or not.
    """
    assert v.project_class_iri(label) in v.class_iris(label)


def test_aligned_labels_emit_both_types() -> None:
    """Standard class first for interop, project class last for identity."""
    assert v.class_iris("QuestionItem") == (v.DISCO + "Question", v.DDIGRAPH + "QuestionItem")
    assert v.class_iris("Category") == (v.SKOS + "Concept", v.DDIGRAPH + "Category")


def test_many_to_one_alignment_stays_distinguishable() -> None:
    """The reason the reader can round-trip a collapsed alignment.

    ``Question`` and ``QuestionItem`` share ``disco:Question``; ``CodeList``
    and ``CodeScheme`` share ``skos:ConceptScheme``. The project type is what
    keeps them apart.
    """
    for a, b in [("Question", "QuestionItem"), ("CodeList", "CodeScheme")]:
        assert v.standard_class_iri(a) == v.standard_class_iri(b)
        assert v.project_class_iri(a) != v.project_class_iri(b)


def test_standard_classes_only_use_published_namespaces() -> None:
    """A wrong alignment is worse than none, so pin the namespaces."""
    published = (v.DISCO, v.SKOS, v.XKOS, v.FOAF, v.PROV, v.DCTERMS, v.DCAT)

    for label in ALL_LABELS:
        standard = v.standard_class_iri(label)
        if standard is not None:
            assert standard.startswith(published), f"{label} -> {standard}"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("USES_CODELIST", "usesCodelist"),
        ("HAS_CONSTRUCT", "hasConstruct"),
        ("IN_DATASET", "inDataset"),
        ("question_text", "questionText"),
        ("name", "name"),
        ("GROUPS", "groups"),
        ("PascalCase", "pascalCase"),
        ("", ""),
        # Separator-only input: the guard that stops an IndexError on the
        # empty head. Found by mutation testing, which changed the empty
        # return value and survived every other case.
        ("_", ""),
        ("__", ""),
        ("_leading", "leading"),
        ("trailing_", "trailing"),
    ],
)
def test_lower_camel_conversion(raw: str, expected: str) -> None:
    """The convention the docs always claimed and no code implemented."""
    assert v.to_lower_camel(raw) == expected


@pytest.mark.parametrize("rel_type", ALL_REL_TYPES)
def test_no_predicate_leaks_a_neo4j_relationship_name(rel_type: str) -> None:
    """No SCREAMING_SNAKE in predicate space.

    ``demo/load_rdf.py`` emitted ``ddi:USES_CODELIST`` verbatim while the
    documentation promised ``ddi:usesCodeList``. Whichever term wins, the
    local part must never be the raw Neo4j name.
    """
    for iri in (v.predicate_iri(rel_type), v.project_predicate_iri(rel_type)):
        local = iri.rsplit("#", 1)[-1].rsplit("/", 1)[-1]

        assert "_" not in local
        assert not local.isupper()
        assert local[0].islower()


def test_each_relationship_type_has_its_own_project_predicate() -> None:
    """The RDF lens reads a relationship's type back from its project predicate."""
    predicates = {v.project_predicate_iri(rel_type) for rel_type in ALL_REL_TYPES}

    assert len(predicates) == len(ALL_REL_TYPES)
    assert all(iri.startswith(v.DDIGRAPH) for iri in predicates)


def test_single_word_lifecycle_types_recover_word_boundaries() -> None:
    """Uncurated ``*Reference`` tags flatten; the source tag still has them.

    ``AgencyOrganizationReference`` defaults to ``AGENCYORGANIZATION``, which
    camel-cases to an unreadable ``agencyorganization``. The tag is used
    instead, giving ``agencyOrganization``.
    """
    assert v.predicate_iri("AGENCYORGANIZATION") == v.DDIGRAPH + "agencyOrganization"
    assert v.predicate_iri("CODELISTGROUP") == v.DDIGRAPH + "codeListGroup"


def test_curated_predicates_win_over_the_mechanical_rule() -> None:
    """Where a published term exists it is used instead of a minted one."""
    assert v.predicate_iri("USES_CONCEPT") == v.DISCO + "concept"
    assert v.predicate_iri("IN_DATASET") == v.DCTERMS + "isPartOf"
    assert v.predicate_iri("HAS_CODE") == v.SKOS + "inScheme"


def test_container_member_edges_are_inverted_for_skos() -> None:
    """SKOS models scheme membership from the member's side.

    The graph points ``CDICodeList -HAS_CODE-> CDICode`` because that is
    how the XML nests. In SKOS the concept carries ``skos:inScheme``, and
    ``skos:member`` belongs to ``skos:Collection``, not
    ``skos:ConceptScheme`` -- emitting the graph direction verbatim would
    produce SKOS that tooling rejects.
    """
    for rel_type in ("HAS_CODE", "HAS_CONCEPT", "HAS_CLASSIFICATION_ITEM"):
        assert v.is_inverted_predicate(rel_type)
        assert v.predicate_iri(rel_type) == v.SKOS + "inScheme"

    # An edge already pointing member -> container needs no swap.
    assert not v.is_inverted_predicate("IN_SCHEME")
    assert v.predicate_iri("IN_SCHEME") == v.SKOS + "inScheme"


def test_has_category_is_not_the_inverse_of_in_scheme() -> None:
    """A DDI-L code with an ID is a node, and its HAS_CATEGORY starts at the code.

    So ``hasCategory`` is the inverse of ``skos:inScheme`` only when it
    starts at a code list, and the vocabulary must not claim it always is:
    a reasoner would put the category in the code's scheme. The RDF lens
    writes the category's ``skos:inScheme`` to the code list itself.
    """
    assert v.predicate_iri("HAS_CATEGORY") == v.project_predicate_iri("HAS_CATEGORY")
    assert not v.is_inverted_predicate("HAS_CATEGORY")


def test_a_concept_map_s_ends_are_xkos_terms_only_from_a_concept_map() -> None:
    """DDI-CDI names both ends of many classes HAS_SOURCE and HAS_TARGET.

    A correspondence table's source is a level and an agent relationship's
    is an agent, so neither type aligns on its own: the vocabulary file must
    not declare ``hasSource`` a subproperty of ``xkos:sourceConcept``.
    """
    concept_map = ("CDIConceptMap", "DDINode")
    assert v.start_predicate_iri("HAS_SOURCE", concept_map) == v.XKOS + "sourceConcept"
    assert v.start_predicate_iri("HAS_TARGET", concept_map) == v.XKOS + "targetConcept"
    assert v.start_predicate_iri("HAS_SOURCE", ("CDICorrespondenceTable",)) is None
    assert v.start_predicate_iri("HAS_CONCEPT_MAP", concept_map) is None
    for rel_type in ("HAS_SOURCE", "HAS_TARGET"):
        assert v.predicate_iri(rel_type) == v.project_predicate_iri(rel_type)
    assert {rel_type for _label, rel_type in v.START_PREDICATES} == {"HAS_SOURCE", "HAS_TARGET"}


def test_uncertain_alignments_are_left_unmapped() -> None:
    """A wrong alignment is worse than none, because consumers act on it.

    ``GROUPS`` and ``USES_CATEGORY`` have no unambiguous SKOS equivalent --
    neither endpoint is reliably a concept scheme -- so they mint a project
    term rather than guess at ``skos:member``.
    """
    assert v.predicate_iri("GROUPS") == v.DDIGRAPH + "groups"
    assert v.predicate_iri("USES_CATEGORY") == v.DDIGRAPH + "usesCategory"


def test_skos_subjects_get_skos_labelling_predicates() -> None:
    """Mixing rdfs:label into a concept scheme upsets SKOS tooling."""
    assert v.property_iri("label", skos_typed=True) == v.SKOS + "prefLabel"
    assert v.property_iri("label", skos_typed=False) == v.RDFS + "label"
    assert v.property_iri("description", skos_typed=True) == v.SKOS + "definition"
    assert v.property_iri("description") == v.DCTERMS + "description"


def test_is_skos_typed_matches_the_class_alignment() -> None:
    """The flag the writer branches on must follow the class table."""
    assert v.is_skos_typed("Category")
    assert v.is_skos_typed("CodeList")
    assert not v.is_skos_typed("Variable")


def test_property_predicates_never_leak_snake_case() -> None:
    """``ddi:question_text`` was the third convention in play. Not any more."""
    for field in ("question_text", "response_type", "dataset_id", "reusable_urn"):
        local = v.property_iri(field).rsplit("#", 1)[-1].rsplit("/", 1)[-1]
        assert "_" not in local


def test_external_references_take_their_own_project_predicate() -> None:
    """Not ``skos:exactMatch``: that would say the node is the same thing as each reference."""
    assert v.property_iri("external_references") == v.DDIGRAPH + "externalReferences"
    assert v.property_iri("external_references", skos_typed=True) == (
        v.DDIGRAPH + "externalReferences"
    )


def test_every_bound_prefix_resolves_to_a_declared_namespace() -> None:
    """``PREFIXES`` is what gets bound on every emitted graph."""
    assert v.PREFIXES["ddigraph"] == v.DDIGRAPH
    assert v.PREFIXES["disco"] == v.DISCO
    assert v.PREFIXES["skos"] == v.SKOS
    assert all(ns.endswith(("#", "/")) for ns in v.PREFIXES.values())


# ---------------------------------------------------------------------------
# The DDI-CDI classes
# ---------------------------------------------------------------------------

#: The bundled DDI-CDI ontologies, 1.0 and the 1.1 beta, one Turtle file per package.
CDI_ONTOLOGIES = [
    Path(__file__).resolve().parent.parent / "schemas" / family / "ontology"
    for family in ("ddi-cdi", "ddi-cdi-1.1")
]

#: The labels of the two CDI flavors.
CDI_LABELS = set(LABELS["cdi"]) | set(LABELS["cdi11"])


@functools.cache
def _ontology() -> Any:
    rdflib = pytest.importorskip("rdflib")
    graph = rdflib.Graph()
    for folder in CDI_ONTOLOGIES:
        for path in sorted(folder.glob("*.ttl")):
            graph.parse(path, format="turtle")
    return graph


def test_a_cdi_label_takes_its_cdi_class_between_the_published_and_project_ones() -> None:
    assert v.class_iris("CDICategory") == (
        v.SKOS + "Concept",
        v.CDI + "Category",
        v.DDIGRAPH + "CDICategory",
    )
    assert v.class_iris("CDICode") == (v.CDI + "Code", v.DDIGRAPH + "CDICode")
    assert v.class_iris("CDIGenericEntity") == (v.DDIGRAPH + "CDIGenericEntity",)
    assert v.PREFIXES["cdi"] == v.CDI


def test_only_a_cdi_label_takes_a_cdi_class() -> None:
    typed = {label for label in ALL_LABELS if any(i.startswith(v.CDI) for i in v.class_iris(label))}

    assert typed == CDI_LABELS - {"CDIGenericEntity"}


def test_every_cdi_class_the_vocabulary_uses_is_an_owl_class_of_the_bundled_ontology() -> None:
    rdflib = pytest.importorskip("rdflib")
    ontology = _ontology()
    used = {iri for label in ALL_LABELS for iri in v.class_iris(label) if iri.startswith(v.CDI)}

    assert len(used) == len(CDI_LABELS) - 1
    for iri in sorted(used):
        assert (rdflib.URIRef(iri), rdflib.RDF.type, rdflib.OWL.Class) in ontology, iri


def test_each_cdi_element_is_of_the_cdi_class_of_its_label() -> None:
    """``CDIDataStructure`` holds a ``WideDataStructure``, a subclass of ``cdi:DataStructure``."""
    rdflib = pytest.importorskip("rdflib")
    ontology = _ontology()

    for element, (label, _properties) in sorted(CDI_ELEMENT_LABELS.items()):
        (official,) = (iri for iri in v.class_iris(label) if iri.startswith(v.CDI))
        supers = set(
            ontology.transitive_objects(rdflib.URIRef(v.CDI + element), rdflib.RDFS.subClassOf)
        )
        assert rdflib.URIRef(official) in supers, f"{element} is no {official}"
