"""The ddigraph RDF vocabulary: one namespace, one predicate convention.

Before 0.5.0 there was no vocabulary, only four competing guesses at one.
``demo/load_rdf.py`` minted ``http://ddialliance.org/ontology#``,
``demo/sdmx_from_physical_instance.py`` used
``http://ddialliance.org/ontology/ddi-l/3_3#``, and ``docs/backends/rdf.md``
used ``http://ddi.example.org/`` in one example and
``http://ddialliance.org/Specification/DDI-Lifecycle/3.3/`` in another --
none of them owned by this project. Predicates were equally unsettled:
Neo4j relationship names leaked out verbatim as ``ddi:USES_CODELIST`` while
the documentation promised ``ddi:usesCodeList``, and Python attribute names
leaked out as ``ddi:question_text``. Nothing produced that way can be joined
to anyone else's data.

This module fixes the vocabulary in three layers.

**Reuse a published standard where one exists.** The DDI Alliance publishes
two RDF vocabularies that cover much of this ground: DISCO, built directly
from DDI Codebook and DDI Lifecycle, and XKOS, which extends SKOS for
statistical classifications. Code lists and categories map onto SKOS itself.
Those alignments are hand-curated below and are the reason an exported graph
can join to anything else in the linked-data world.

**Mint one project namespace for the rest.** DISCO defines 16 classes; the
mapping spec has about 270 node labels. Everything without a standard
equivalent gets a term under :data:`DDIGRAPH`, versioned independently of
the package (see :data:`VOCABULARY_VERSION`) because a namespace that
changed every release would recreate the problem this module exists to solve.

**Emit both types, always.** The standard alignment is many-to-one:
``Question`` and ``QuestionItem`` both map to ``disco:Question``;
``CodeScheme``, ``CodeList`` and ``CategoryScheme`` all map to
``skos:ConceptScheme``. A reader cannot recover the original label from the
standard type alone, so :func:`class_iris` returns *both* the standard class
and the project-namespace class. Interop consumers read the former and
ignore the latter; the RDF lens (:mod:`ddigraph.lens.rdf`) reads the latter
and round-trips exactly.

**A CDI node also carries its DDI-CDI class.** The class of a CDI label is
the ``owl:Class`` of the bundled DDI-CDI 1.0 ontology whose local name is the
label without its ``CDI`` prefix, so a ``CDICategory`` is a ``cdi:Category``.
A label only the experimental ``cdi11`` flavor has takes its class from the
DDI-CDI 1.1 ontology, which keeps the 1.0 namespace: a ``CDISegment`` is a
``cdi:Segment``.
Every element the label holds is of that class or of a subclass of it: a
``CDIDataStructure`` holds a ``WideDataStructure``, say. The table
(:data:`~ddigraph.rdf._cdi_classes.CDI_CLASSES`) is generated from the
ontology by ``scripts/generate_vocabulary.py``; ``CDIGenericEntity`` has no
class, since its elements are of many.

**Relationships are written the same way.** Each is written under its
project predicate (:func:`project_predicate_iri`), which the RDF lens reads.
Where a published predicate exists (:func:`predicate_iri`), the lens also
writes the published triple, turned round where the published predicate runs
the other way (:func:`is_inverted_predicate`). The vocabulary document
(``scripts/generate_vocabulary.py``) declares the project term a subproperty
of the published one, or its inverse, so the two always agree. A few types
align only from one start label (:func:`start_predicate_iri`): a concept
map's ``HAS_SOURCE`` is ``xkos:sourceConcept``, while a correspondence
table's is its source level. The document declares nothing for those.

No ``rdflib`` import appears here on purpose: these are plain strings, so the
tables can be imported and tested from a base install.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from ddigraph.ir.lifecycle import REFERENCE_TYPES
from ddigraph.rdf._cdi_classes import CDI, CDI_CLASSES

# The vocabulary version is NOT the package version. Consumers key their
# queries on these IRIs; bumping the namespace every minor release would
# break every one of them. It changes only on a breaking vocabulary change.
VOCABULARY_VERSION = "1.0"

# Project namespace. Resolvable: the documentation site is published at this
# host, so the IRI dereferences to ``docs/<lang>/ns/1.0.md``, which describes
# the vocabulary and links the generated ``vocabulary.ttl`` beside it. Change
# VOCABULARY_VERSION and that page has to move with it, or every exported
# triple points at a 404 -- tests/test_vocabulary_document.py enforces this.
DDIGRAPH = f"https://pbisson44.github.io/ddigraph/ns/{VOCABULARY_VERSION}/"

# Published vocabularies we align to. DISCO and XKOS are the DDI Alliance's
# own RDF work; the rest are the usual linked-data furniture.
DISCO = "http://rdf-vocabulary.ddialliance.org/discovery#"
XKOS = "http://rdf-vocabulary.ddialliance.org/xkos#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
DCTERMS = "http://purl.org/dc/terms/"
DCAT = "http://www.w3.org/ns/dcat#"
FOAF = "http://xmlns.com/foaf/0.1/"
PROV = "http://www.w3.org/ns/prov#"
OWL = "http://www.w3.org/2002/07/owl#"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
XSD = "http://www.w3.org/2001/XMLSchema#"
SH = "http://www.w3.org/ns/shacl#"

#: Prefixes bound on every graph this package writes.
PREFIXES: dict[str, str] = {
    "ddigraph": DDIGRAPH,
    "disco": DISCO,
    "xkos": XKOS,
    "skos": SKOS,
    "dcterms": DCTERMS,
    "dcat": DCAT,
    "foaf": FOAF,
    "prov": PROV,
    "cdi": CDI,
    "owl": OWL,
    "rdfs": RDFS,
    "xsd": XSD,
}

# ---------------------------------------------------------------------------
# Class alignment
# ---------------------------------------------------------------------------

#: Labels that denote a controlled vocabulary container.
SCHEME_LABELS: frozenset[str] = frozenset(
    {"CodeScheme", "CodeList", "CategoryScheme", "ConceptScheme"}
)

#: Labels that denote a member of a controlled vocabulary.
CONCEPT_LABELS: frozenset[str] = frozenset({"Category", "Concept"})

# Hand-curated alignment to published vocabularies. Only terms with a genuine
# standard equivalent belong here -- a wrong alignment is worse than none,
# because consumers act on it. Everything absent falls through to DDIGRAPH.
_STANDARD_CLASSES: dict[str, str] = {
    # DISCO -- the DDI Alliance's own discovery vocabulary.
    "Study": DISCO + "Study",
    "StudyUnit": DISCO + "Study",
    "Group": DISCO + "StudyGroup",
    "Series": DISCO + "StudyGroup",
    "Variable": DISCO + "Variable",
    "RepresentedVariable": DISCO + "RepresentedVariable",
    "Question": DISCO + "Question",
    "QuestionItem": DISCO + "Question",
    "QuestionScheme": DISCO + "Questionnaire",
    "Universe": DISCO + "Universe",
    "DataFile": DISCO + "DataFile",
    "LogicalRecord": DISCO + "LogicalDataSet",
    "Instrument": DISCO + "Instrument",
    "CollectionInstrument": DISCO + "Instrument",
    "Representation": DISCO + "Representation",
    "AnalysisUnit": DISCO + "AnalysisUnit",
    # SKOS -- code lists and their members, the highest-value interop surface.
    "CodeScheme": SKOS + "ConceptScheme",
    "CodeList": SKOS + "ConceptScheme",
    "CategoryScheme": SKOS + "ConceptScheme",
    "ConceptScheme": SKOS + "ConceptScheme",
    "Category": SKOS + "Concept",
    "Concept": SKOS + "Concept",
    # XKOS -- statistical classification structure on top of SKOS. A
    # classification is a skos:ConceptScheme and its items skos:Concepts.
    "StatisticalClassification": SKOS + "ConceptScheme",
    "ClassificationItem": SKOS + "Concept",
    "ClassificationLevel": XKOS + "ClassificationLevel",
    "ClassificationCorrespondenceTable": XKOS + "Correspondence",
    "CategoryGroup": XKOS + "ClassificationLevel",
    "ConceptGroup": XKOS + "ClassificationLevel",
    # General-purpose vocabularies.
    "Organization": FOAF + "Organization",
    "Individual": FOAF + "Person",
    # Not dcterms:Dataset -- DCMI Terms defines no such class; ``Dataset``
    # lives in the separate DCMI Type vocabulary. DCAT is what data catalogs
    # read.
    "Dataset": DCAT + "Dataset",
    "DataSet": DCAT + "Dataset",
    "ProcessingEvent": PROV + "Activity",
    "DataCollectionEvent": PROV + "Activity",
    "Software": PROV + "SoftwareAgent",
    # DDI-CDI curated entities that share the same concepts.
    "CDIConcept": SKOS + "Concept",
    "CDIConceptSystem": SKOS + "ConceptScheme",
    "CDICategory": SKOS + "Concept",
    "CDICodeList": SKOS + "ConceptScheme",
    "CDIInstanceVariable": DISCO + "Variable",
    "CDIRepresentedVariable": DISCO + "RepresentedVariable",
    "CDIConceptualVariable": DISCO + "RepresentedVariable",
    "CDIUniverse": DISCO + "Universe",
    "CDIPopulation": DISCO + "Universe",
    "CDILogicalRecord": DISCO + "LogicalDataSet",
    # XKOS: "Each major version of a classification is represented ... by a
    # skos:ConceptScheme". A ClassificationLevel is a level *within* one.
    "CDIStatisticalClassification": SKOS + "ConceptScheme",
    "CDIClassificationItem": SKOS + "Concept",
    "CDICategorySet": SKOS + "ConceptScheme",
    "CDIDataSet": DCAT + "Dataset",
    # XKOS correspondence tables: a Correspondence is made of
    # ConceptAssociations, each linking source and target concepts.
    "CDICorrespondenceTable": XKOS + "Correspondence",
    "CDIConceptSystemCorrespondence": XKOS + "Correspondence",
    "CDIConceptMap": XKOS + "ConceptAssociation",
    "CDIActivity": PROV + "Activity",
    "CDIAgent": PROV + "Agent",
    "CDIProcessingAgent": PROV + "SoftwareAgent",
}

# ---------------------------------------------------------------------------
# Property alignment
# ---------------------------------------------------------------------------

# Record attribute -> standard predicate. ``label`` is handled by
# :func:`property_iri` instead, because its correct predicate depends on
# whether the subject is SKOS-typed.
_STANDARD_PROPERTIES: dict[str, str] = {
    "description": DCTERMS + "description",
    "urn": DCTERMS + "identifier",
    "agency": DCTERMS + "publisher",
    "version": OWL + "versionInfo",
    "code": SKOS + "notation",
    "name": DCTERMS + "title",
    "title": DCTERMS + "title",
    "rationale": SKOS + "scopeNote",
    "purpose": DISCO + "purpose",
    "question_text": DISCO + "questionText",
    "start_date": DISCO + "startDate",
    "end_date": DISCO + "endDate",
}

# ---------------------------------------------------------------------------
# Relationship alignment
# ---------------------------------------------------------------------------

_STANDARD_PREDICATES: dict[str, str] = {
    "USES_CONCEPT": DISCO + "concept",
    "USES_CONCEPT_SCHEME": DISCO + "concept",
    "ASKS_QUESTION": DISCO + "question",
    "USES_QUESTION_ITEM": DISCO + "question",
    "ASKED_AS": DISCO + "question",
    "USES_CODELIST": DISCO + "responseDomain",
    "IN_UNIVERSE": DISCO + "universe",
    "IN_FILE": DISCO + "dataFile",
    "REPRESENTS": DISCO + "representation",
    "BASED_ON": DISCO + "basedOn",
    "INSTRUMENT_FOR": DISCO + "instrument",
    "IN_DATASET": DCTERMS + "isPartOf",
    "PART_OF": DCTERMS + "isPartOf",
    "IN_SCHEME": SKOS + "inScheme",
    # Container -> member edges. SKOS models this from the member's side:
    # ``skos:inScheme`` is the property a concept carries, and ``skos:member``
    # belongs to ``skos:Collection``, not ``skos:ConceptScheme``. So the
    # project term of each is the inverse of the published one -- see
    # :func:`is_inverted_predicate`.
    #
    # HAS_CATEGORY is not among them. A DDI-L Code with an ID of its own is a
    # node, so the edge starts at the Code, not at its code list, and
    # ``hasCategory`` is the inverse of ``skos:inScheme`` only when it starts
    # at a code list. The RDF lens writes the category's ``skos:inScheme``
    # itself, to the code list either way (:mod:`ddigraph.lens.rdf`).
    "HAS_CODE": SKOS + "inScheme",
    "HAS_CONCEPT": SKOS + "inScheme",
    "HAS_CLASSIFICATION_ITEM": SKOS + "inScheme",
    # DDI-CDI classification structure (XKOS).
    "HAS_CONCEPT_MAP": XKOS + "madeOf",
    # "NACE rev. 2 followed NACE rev. 1.1": A xkos:follows B when A comes
    # after B, which is IS_SUCCESSOR_OF as it stands and IS_PREDECESSOR_OF
    # turned around.
    "IS_SUCCESSOR_OF": XKOS + "follows",
    "IS_PREDECESSOR_OF": XKOS + "follows",
}

# Relationship types whose RDF form runs opposite to the graph edge. The
# graph points container -> member; SKOS wants member -> container. And
# IS_PREDECESSOR_OF is xkos:follows read from the other end.
_INVERTED_PREDICATES: frozenset[str] = frozenset(
    {"HAS_CODE", "HAS_CONCEPT", "HAS_CLASSIFICATION_ITEM", "IS_PREDECESSOR_OF"}
)

#: The published predicate of a relationship type from one start label, for
#: a type that aligns from that label only. DDI-CDI names both ends of many
#: classes HAS_SOURCE and HAS_TARGET: a correspondence table's source is a
#: level and an agent relationship's is an agent. Only a concept map's ends
#: are the concepts XKOS links (:func:`start_predicate_iri`).
START_PREDICATES: Mapping[tuple[str, str], str] = MappingProxyType(
    {
        ("CDIConceptMap", "HAS_SOURCE"): XKOS + "sourceConcept",
        ("CDIConceptMap", "HAS_TARGET"): XKOS + "targetConcept",
    }
)

#: The relationship types :data:`START_PREDICATES` aligns from some label.
START_PREDICATE_TYPES: frozenset[str] = frozenset(rel_type for _label, rel_type in START_PREDICATES)


def to_lower_camel(name: str) -> str:
    """Convert an identifier to ``lowerCamelCase``.

    Handles the two shapes that reach RDF predicates: ``SCREAMING_SNAKE``
    relationship types (``USES_CODELIST``) and ``snake_case`` record
    attributes (``question_text``). A name already free of separators is
    lowercased only in its first character, so ``PascalCase`` survives.

    Args:
        name: The identifier to convert.

    Returns:
        The ``lowerCamelCase`` form, or an empty string for empty input.
    """
    if not name:
        return ""
    if "_" in name:
        # The emptiness check has to come before the unpack, not after it:
        # a separator-only name such as ``"_"`` leaves no parts at all, and
        # ``head, *tail = []`` raises ValueError rather than reaching a
        # guard on ``head``.
        parts = [part for part in name.split("_") if part]
        if not parts:
            return ""
        head, *tail = parts
        return head.lower() + "".join(part.capitalize() for part in tail)
    if name.isupper():
        return name.lower()
    return name[0].lower() + name[1:]


def _lifecycle_terms() -> dict[str, str]:
    """Recover word boundaries for single-word lifecycle relationship types.

    :data:`~ddigraph.ir.lifecycle.REFERENCE_TYPES` defaults an uncurated ``*Reference`` tag
    to ``tag.replace("Reference", "").upper()``, which flattens
    ``AgencyOrganizationReference`` to ``AGENCYORGANIZATION``. Camel-casing
    that yields ``agencyorganization`` -- correct but unreadable, and it
    throws away structure the schema still holds. The source tag keeps the
    boundaries, so it is used instead wherever the rel type carries no
    underscore of its own.

    Where several tags collapse onto one rel type the candidates are sorted
    so the choice is deterministic across runs.
    """
    candidates: dict[str, set[str]] = {}
    for tag, rel_type in REFERENCE_TYPES.items():
        if "_" in rel_type:
            # A curated name: the rel type is the deliberate wording and
            # already camel-cases well (ASKS_QUESTION -> asksQuestion).
            continue
        stem = tag[: -len("Reference")] if tag.endswith("Reference") else tag
        if stem:
            candidates.setdefault(rel_type, set()).add(to_lower_camel(stem))
    return {rel: sorted(terms)[0] for rel, terms in candidates.items() if terms}


_LIFECYCLE_TERMS: dict[str, str] = _lifecycle_terms()


def project_predicate_iri(rel_type: str) -> str:
    """Return the project-namespace predicate for a relationship type.

    Always minted, never a published term, so it is unique per relationship
    type and therefore reversible.

    Args:
        rel_type: A relationship type such as ``"HAS_CATEGORY"``.

    Returns:
        The IRI under :data:`DDIGRAPH`.
    """
    term = _LIFECYCLE_TERMS.get(rel_type) or to_lower_camel(rel_type)
    return DDIGRAPH + term


def label_for_class_iri(iri: str) -> str | None:
    """Recover a graph label from a project-namespace class IRI.

    Args:
        iri: A class IRI.

    Returns:
        The label, or ``None`` when the IRI is not a project class -- which
        is how the RDF lens ignores the standard ``rdf:type`` alongside it.
    """
    if iri.startswith(DDIGRAPH):
        return iri[len(DDIGRAPH) :]
    return None


def project_class_iri(label: str) -> str:
    """Return the project-namespace class IRI for a graph label.

    This is the identity type: it is emitted for every node regardless of
    whether a standard alignment also exists, and it is what the RDF lens
    reads the label back from.

    Args:
        label: A graph node label, e.g. ``"QuestionItem"``.

    Returns:
        The IRI under :data:`DDIGRAPH`.
    """
    return DDIGRAPH + label


def standard_class_iri(label: str) -> str | None:
    """Return the published-vocabulary class for a label, if one exists.

    Args:
        label: A graph node label.

    Returns:
        A DISCO, SKOS, XKOS, FOAF, PROV or DCTERMS class IRI, or ``None``
        when the label has no standard equivalent.
    """
    return _STANDARD_CLASSES.get(label)


def class_iris(label: str) -> tuple[str, ...]:
    """Return every ``rdf:type`` a node with this label should carry.

    Args:
        label: A graph node label.

    Returns:
        The standard class when an alignment exists, then the DDI-CDI class
        of a CDI label that has one, then the project class. The project IRI
        is always present and always last, so round-tripping never depends
        on the alignment tables.
    """
    found = (standard_class_iri(label), CDI_CLASSES.get(label), project_class_iri(label))
    return tuple(iri for iri in found if iri)


def predicate_iri(rel_type: str) -> str:
    """Return the published predicate a relationship type aligns with.

    The RDF lens writes this triple beside the :func:`project_predicate_iri`
    one; the vocabulary document relates the two terms.

    Args:
        rel_type: A relationship type such as ``"USES_CODELIST"``.

    Returns:
        A published-vocabulary predicate where one is curated, otherwise the
        project predicate.
    """
    standard = _STANDARD_PREDICATES.get(rel_type)
    if standard:
        return standard
    term = _LIFECYCLE_TERMS.get(rel_type) or to_lower_camel(rel_type)
    return DDIGRAPH + term


def is_inverted_predicate(rel_type: str) -> bool:
    """Return True when the published predicate runs opposite to the graph edge.

    The graph models controlled vocabularies container-first
    (``CDICodeList -HAS_CODE-> CDICode``) because that is how the XML nests.
    SKOS models them member-first: a concept carries ``skos:inScheme``, and
    ``skos:member`` belongs to ``skos:Collection`` rather than
    ``skos:ConceptScheme``.

    Args:
        rel_type: A relationship type such as ``"HAS_CODE"``.

    Returns:
        True when the project term is the ``owl:inverseOf`` of
        :func:`predicate_iri`, not a subproperty of it.
    """
    return rel_type in _INVERTED_PREDICATES


def start_predicate_iri(rel_type: str, start_labels: Iterable[str]) -> str | None:
    """Return the published predicate of an edge that aligns only from its start's label.

    The RDF lens writes it beside the :func:`project_predicate_iri` triple,
    in the graph's direction. :func:`predicate_iri` gives nothing for the
    type, since the alignment does not hold from every start.

    >>> start_predicate_iri("HAS_SOURCE", ["CDIConceptMap"]) == XKOS + "sourceConcept"
    True
    >>> start_predicate_iri("HAS_SOURCE", ["CDICorrespondenceTable"]) is None
    True

    Args:
        rel_type: A relationship type such as ``"HAS_SOURCE"``.
        start_labels: The labels of the edge's start node.

    Returns:
        The published predicate (:data:`START_PREDICATES`), or None when the
        type does not align from any of the labels.
    """
    if rel_type not in START_PREDICATE_TYPES:
        return None
    for label in start_labels:
        found = START_PREDICATES.get((label, rel_type))
        if found:
            return found
    return None


def property_iri(field: str, *, skos_typed: bool = False) -> str:
    """Return the RDF predicate for a record attribute.

    Args:
        field: A record attribute name such as ``"question_text"``.
        skos_typed: True when the subject is a ``skos:Concept`` or
            ``skos:ConceptScheme``. SKOS defines its own labelling
            predicates, and mixing ``rdfs:label`` into a concept scheme is
            the sort of thing that makes downstream SKOS tooling unhappy.

    Returns:
        The predicate IRI.
    """
    if field == "label":
        return SKOS + "prefLabel" if skos_typed else RDFS + "label"
    if field == "description" and skos_typed:
        return SKOS + "definition"
    standard = _STANDARD_PROPERTIES.get(field)
    if standard:
        return standard
    return DDIGRAPH + to_lower_camel(field)


def is_skos_typed(label: str) -> bool:
    """Return True when a label maps onto a SKOS concept or scheme.

    Args:
        label: A graph node label.

    Returns:
        True when :func:`standard_class_iri` resolves into the SKOS
        namespace, which is what decides labelling predicates.
    """
    standard = standard_class_iri(label)
    return bool(standard and standard.startswith(SKOS))


__all__ = [
    "CDI",
    "CONCEPT_LABELS",
    "DCTERMS",
    "DDIGRAPH",
    "DISCO",
    "FOAF",
    "OWL",
    "PREFIXES",
    "PROV",
    "RDF",
    "RDFS",
    "SCHEME_LABELS",
    "SH",
    "SKOS",
    "START_PREDICATES",
    "START_PREDICATE_TYPES",
    "VOCABULARY_VERSION",
    "XKOS",
    "XSD",
    "class_iris",
    "is_inverted_predicate",
    "is_skos_typed",
    "label_for_class_iri",
    "predicate_iri",
    "project_class_iri",
    "project_predicate_iri",
    "property_iri",
    "standard_class_iri",
    "start_predicate_iri",
    "to_lower_camel",
]
