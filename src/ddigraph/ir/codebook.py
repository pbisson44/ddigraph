"""The DDI Codebook 2.x frontend: a file in, IR chunks out.

Codebook IDs are :class:`~ddigraph.urn.Scoped` to the dataset; an element without one is
:class:`~ddigraph.urn.Derived` from its parent. The Dataset node is emitted
once, in the first chunk, and edges across chunks are kept.

How a file is read:

* An element is a node when its tag has a label: the tags ddigraph 0.5's
  Codebook parser read, ``catgry`` included. Any other element with an
  ``ID``, which ``GLOBALS`` gives every Codebook element, is a
  ``DDIGenericIdentifiable``, but for the root: the Dataset node stands
  for it.
* A node's parent is the nearest enclosing node that is not a
  ``DDIGenericIdentifiable``, or the Dataset node when there is none: a
  ``<var>`` in ``<dataDscr>`` hangs off the Dataset, and its ``<catgry>`` off
  the ``<var>``. A Derived identity names that parent's key, the role the
  spec gives the label, :func:`ddigraph.urn.content_hash` of the node's
  properties, and an ordinal that counts the siblings with the same parent,
  role and hash read before it. So inserting an unrelated element changes no
  other key. A generic element is read at its end event, so an identical
  generic element nested in it is counted first.
* A node holds the properties the spec owns for its label that the element
  gives, read where ddigraph 0.5 read them. ``ddi_id`` is the
  ``ID`` attribute, so ``reusable_id`` holds only an ``<ID>`` child. Text
  keeps the ``xml:lang`` in scope where it is read. A
  ``ControlConstructReference`` is a ``USES_CONSTRUCT`` edge, so it is not
  in ``external_references``.
* An element whose key an earlier element has is dropped, with every node
  whose parent it is, and recorded as a :class:`~ddigraph.ir.model.Conflict`.
  Its parent's link to it, such as a ``<var>``'s to its ``<catgry>``, still
  ends at the node kept. A generic element comes before what is inside it.
* Every link from one node to another is a reference: by containment (a
  ``<catgry>`` in a ``<var>``) or by ID (``<location fileid>``,
  ``varGrp/@var``). Once the file is read, a reference is resolved, or ends
  at a stub (reason ``not_in_file``), or names a node whose label the
  relationship type cannot end at (reason ``wrong_label``, and no edge).
* Codebook references are not versioned, so ``exact`` and
  ``latest-declared`` read them alike; ``fail`` raises on the first
  reference that is not resolved.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from lxml import etree

from ddigraph import urn
from ddigraph.ir._stream import KEPT, READ, Claim, Kept, Reference, Stream
from ddigraph.ir.model import (
    GraphChunk,
    ParseReport,
    Relationship,
    Scalar,
    Text,
    Value,
    language_tag,
)
from ddigraph.schema._generated import model
from ddigraph.utils.parsing import (
    any_namespace,
    checked_events,
    close_iterparse_context,
    extract_reference_value,
    extract_references_by_suffix,
    get_all_child_text,
    get_text,
    log_recovered_errors,
    secure_iterparse,
    strip_namespace,
)

if TYPE_CHECKING:
    from ddigraph.ir import Resolve

_FLAVOR = "codebook"
_GENERIC = "DDIGenericIdentifiable"
#: The labels whose ``ControlConstructReference`` is a ``USES_CONSTRUCT`` edge.
_QUESTIONS = frozenset({"Question", "QuestionItem", "QuestionGrid", "QuestionFlow"})
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# Lowercase tag -> label. The tags are those ddigraph 0.5's Codebook parser read.
_LABELS: dict[str, str] = {
    **dict.fromkeys(
        (
            "anlyinfo boundpoly catlevel codinginstructions cohort controlledvocabused cubecoord "
            "dataaccs datacoll datadscr derivation developmentactivity dimensns diststmt dmns "
            "docsrc extlink filecitation filecommand filederivation filestrc filetxt frameunit "
            "geobndbox geomap invalrng link location locmap measure metadataaccs method "
            "othrstdymat physloc point polygon prodstmt range recdimnsn recgrp resource rspstmt "
            "serstmt setavail sourcecitation sources standard standardscompliance stdyinfo "
            "subject sumdscr targetsamplesize titlstmt usestmt valrng varrange verstmt"
        ).split(),
        _GENERIC,
    ),
    **dict.fromkeys(("var", "variable"), "Variable"),
    **dict.fromkeys(("catgry", "category"), "Category"),
    "filedscr": "DataFile",
    "stdydscr": "Study",
    **dict.fromkeys(("catgryscheme", "categoryscheme"), "CodeScheme"),
    **dict.fromkeys(("producer", "distrbtr", "org", "organization"), "Organization"),
    **dict.fromkeys(("qstn", "question"), "Question"),
    **dict.fromkeys(("sername", "series"), "Series"),
    "group": "Group",
    **dict.fromkeys(("colldate", "datacollectionevent"), "DataCollectionEvent"),
    **dict.fromkeys(("qstnitem", "questionitem"), "QuestionItem"),
    "logicalrecord": "LogicalRecord",
    "physicalstructure": "PhysicalStructure",
    **dict.fromkeys(("othermat", "othermaterial"), "OtherMaterial"),
    **dict.fromkeys(("vargrp", "vargroup"), "VarGroup"),
    **dict.fromkeys(("catgrygrp", "categorygroup"), "CategoryGroup"),
    **dict.fromkeys(("qstngrid", "questiongrid"), "QuestionGrid"),
    **dict.fromkeys(("qstnflow", "questionflow"), "QuestionFlow"),
    **dict.fromkeys(("sampproc", "samplingprocedure"), "SamplingProcedure"),
    "weight": "Weight",
    "representation": "Representation",
    "codelist": "CodeList",
    "methodology": "MethodologyNote",
    "processingevent": "ProcessingEvent",
    "software": "Software",
    "accessconditions": "AccessCondition",
    **dict.fromkeys(("citation", "bibliographiccitation"), "Citation"),
    "concept": "Concept",
    **dict.fromkeys(
        (
            "coverage geogcover geographiccoverage temporalcoverage timeprd topicalcoverage nation"
        ).split(),
        "Coverage",
    ),
    **dict.fromkeys(("fundag", "funding", "fundinginformation"), "Funding"),
    **dict.fromkeys(("contributor", "authenty", "respstmt"), "Contributor"),
    **dict.fromkeys(
        ("instrument", "collectioninstrument", "qstnnaire", "questionnaire"),
        "CollectionInstrument",
    ),
    **dict.fromkeys(
        "sequence loop ifthenelse repeatuntil repeatwhile statementitem computationitem".split(),
        "ControlConstruct",
    ),
    "universe": "Universe",
    **dict.fromkeys(("representedvariable", "repvar"), "RepresentedVariable"),
    **dict.fromkeys(("comparison", "comparisoninformation"), "Comparison"),
    **dict.fromkeys(("accesspolicy", "archive"), "AccessPolicy"),
    "ncube": "NCube",
    "ncubegrp": "NCubeGroup",
    **dict.fromkeys(("docdscr", "documentdescription"), "DocumentDescription"),
    "sampleframe": "SampleFrame",
    **dict.fromkeys(("qualitystatement", "qualitystmt"), "QualityStatement"),
    "studyauthorization": "StudyAuthorization",
    "studydevelopment": "StudyDevelopment",
    **dict.fromkeys(("expostevaluation", "exposteval"), "ExPostEvaluation"),
}

# Where a property's value comes from, tried in order: an ElementPath
# relative to the element, in any namespace (the first match with text
# wins), "." for the element's own text, "@name" for an attribute, or _TAG
# for the element's tag. These follow ddigraph 0.5's Codebook parser.
type _Sources = tuple[str, ...]
_TAG = "!tag"
_NAME: _Sources = ("name", ".//Name")
_LABEL: _Sources = ("labl", "label", ".//Label")
_DESCRIPTION: _Sources = ("Description", "description", "Content", "content", ".")
_RATIONALE: _Sources = (".//Rationale", "rationale")
_LANGUAGE: _Sources = (f"@{_XML_LANG}", ".//Language", ".//language")
_QUESTION: _Sources = ("qstnLit", "qstnText", "labl", ".")
_LABEL_OR_TEXT: _Sources = ("labl", ".")
_TEXT: _Sources = (".",)
_INSTRUMENT_LABEL: _Sources = (
    ".//labl",
    ".//Label",
    ".//name",
    ".//instrumentName",
    ".//InstrumentName",
    ".",
)

_COMMON: dict[str, _Sources] = {
    "urn": ("@URN", "@urn", "URN", "urn"),
    "agency": ("@agency", "@AGENCY", "agency", "Agency"),
    "version": ("@version", "@VERSION", "version", "Version"),
    "reusable_id": ("ID",),
    "reusable_version": ("Version",),
    "reusable_urn": ("URN",),
    "reusable_agency": ("Agency",),
    "reusable_type_of_object": ("TypeOfObject",),
}
_TEXTUAL: dict[str, _Sources] = {
    "name": _NAME,
    "label": _LABEL,
    "description": _DESCRIPTION,
    "rationale": _RATIONALE,
    "language": _LANGUAGE,
}
_NAMED: dict[str, _Sources] = {"name": _NAME, "label": _LABEL, "description": _DESCRIPTION}

# Per label, what it reads beyond _COMMON.
_OWN_RECIPES: dict[str, dict[str, _Sources]] = {
    "Study": _TEXTUAL
    | {
        "name": (*_NAME, ".//titl"),
        "label": (*_LABEL, ".//titl"),
        "title": (".//titl",),
        "abstract": (".//abstract",),
        "description": (*_DESCRIPTION, ".//abstract"),
    },
    "Variable": _TEXTUAL
    | {
        "name": ("@name", *_NAME, *_LABEL),
        "description": ("txt", *_DESCRIPTION),
        "question_text": ("qstn/qstnLit", "qstn/qstnText", "qstn/labl", "qstn"),
    },
    "Question": _TEXTUAL | {"question_text": _QUESTION, "label": (*_LABEL, *_QUESTION)},
    "QuestionItem": _TEXTUAL
    | {
        "question_text": _QUESTION,
        "label": (*_LABEL, *_QUESTION),
        "name": ("@name", "@Name", *_NAME, *_LABEL, *_QUESTION),
    },
    "QuestionGrid": _TEXTUAL | {"question_text": _QUESTION, "label": (*_LABEL, *_QUESTION)},
    "QuestionFlow": _TEXTUAL | {"question_text": _TEXT, "label": (*_LABEL, ".")},
    "Concept": _TEXTUAL
    | {
        "label": (*_LABEL, "name", "conceptName", "."),
        "name": (*_NAME, "labl", "conceptName", "."),
    },
    "Universe": _TEXTUAL | {"label": (*_LABEL, *_DESCRIPTION)},
    "Category": _TEXTUAL
    | {"label": (*_LABEL, "."), "name": (*_NAME, *_LABEL, "."), "code": ("catValu",)},
    "CodeScheme": {
        "name": (*_NAME, "labl"),
        "label": _LABEL,
        "description": _DESCRIPTION,
        "language": _LANGUAGE,
    },
    "CodeList": {
        "name": _NAME,
        "label": (*_LABEL, "."),
        "description": _DESCRIPTION,
        "language": _LANGUAGE,
    },
    "DataFile": {
        "name": (".//fileName",),
        "label": (".//fileName",),
        "uri": (".//fileURI", "@URI"),
    },
    "Organization": {
        "name": ("producerName", "orgName", "."),
        "label": ("producerName", "orgName", "."),
        "abbreviation": ("abbr",),
    },
    "Series": _TEXTUAL | {"label": (*_LABEL, ".")},
    "Group": {"label": _LABEL_OR_TEXT},
    "DataCollectionEvent": {"label": _TEXT},
    "LogicalRecord": {"label": _LABEL_OR_TEXT},
    "PhysicalStructure": {"label": _LABEL_OR_TEXT},
    "Representation": {"label": _LABEL_OR_TEXT},
    "OtherMaterial": {"label": _LABEL_OR_TEXT, "uri": ("URI", "@URI")},
    "VarGroup": {"label": ("labl",), "description": _TEXT},
    "CategoryGroup": {"label": ("labl",), "description": _TEXT},
    "SamplingProcedure": {"description": _TEXT},
    "Weight": {"description": _TEXT},
    "MethodologyNote": {"description": _TEXT},
    "ProcessingEvent": {"description": _TEXT},
    "AccessCondition": {"description": _TEXT},
    "Comparison": {"description": _TEXT, "comparison_type": (_TAG,)},
    "AccessPolicy": {"description": _TEXT, "policy_type": (_TAG,)},
    "Software": {"name": ("name", "."), "version": ("@version", "version")},
    "Funding": {
        "agency": ("@agency", "fundAg", "fundingAgency", "sponsor"),
        "grant_number": ("@grantNo", "grantNo", "grantNumber", "contractNumber"),
    },
    "Citation": {
        "title": ("titl", "title", "titlStmt/titl", "titleStmt/titl"),
        "bibliographic": ("biblCit", "bibliographicCitation"),
        "authors": ("AuthEnty", "author", "responsibleParty"),
    },
    "Coverage": {
        "coverage_type": (_TAG,),
        "description": ("keyword", "topcClas", "geogCover", "nation", "temporal", "."),
        "start_date": ("@start", "start", "startDate", "eventStart"),
        "end_date": ("@end", "end", "endDate", "eventEnd"),
    },
    "Contributor": {
        "name": ("AuthEnty", "name", "contributorName", "."),
        "role": ("@role", "role", "roleName"),
    },
    "CollectionInstrument": {
        "urn": ("URN", "@URN", "@urn", "urn"),
        "agency": ("Agency", "@agency", "@AGENCY", "agency"),
        "version": ("Version", "@version", "@VERSION", "version"),
        "label": _INSTRUMENT_LABEL,
        "name": (".//InstrumentName//String", ".//InstrumentName", "name"),
        "description": (
            *_INSTRUMENT_LABEL[:-1],
            ".//Description",
            ".//Content",
            ".//content",
            ".//Rationale",
            ".//rationale",
            ".",
        ),
        "instrument_type": (".//TypeOfInstrument", _TAG),
        "element_type": (_TAG,),
    },
    "ControlConstruct": {"label": ("labl", "label", "."), "construct_type": (_TAG,)},
    "RepresentedVariable": {"label": ("labl", "label", ".")},
    "NCube": _NAMED,
    "NCubeGroup": _NAMED,
    "SampleFrame": _NAMED,
    "QualityStatement": _NAMED | {"standard": (".//standard", ".//qualityStandard")},
    "StudyAuthorization": _NAMED
    | {"authorization_statement": (".//authorizationStatement", ".//authStmt")},
    "StudyDevelopment": _NAMED | {"activity_type": (".//developmentActivity", ".//activityType")},
    "ExPostEvaluation": _NAMED | {"completion_date": (".//completionDate",)},
    "DocumentDescription": _NAMED
    | {
        "label": (*_LABEL, ".//titl", ".//title"),
        "title": (".//titl", ".//title"),
        "producer": (".//producer", ".//producerName"),
    },
    _GENERIC: _NAMED,
}
_RECIPES = {label: _COMMON | recipe for label, recipe in _OWN_RECIPES.items()}


def _reference_values(elem: etree._Element, local_name: str) -> list[str]:
    """Return the reference value of every descendant named ``local_name``."""
    values = (
        extract_reference_value(target)
        for target in elem.iter()
        if strip_namespace(target.tag) == local_name
    )
    return [value for value in values if value]


def _external_references(elem: etree._Element, label: str) -> list[str]:
    """Return the value of every ``*Reference`` descendant that is not an edge.

    A question's ``ControlConstructReference`` is a ``USES_CONSTRUCT`` edge.
    """
    values: list[str] = []
    for target in elem.iter(etree.Element):
        tag = strip_namespace(target.tag)
        if not tag.endswith("Reference"):
            continue
        if label in _QUESTIONS and tag.endswith("ControlConstructReference"):
            continue
        value = extract_reference_value(target)
        if value:
            values.append(value)
    return values


# List properties, read when the label owns them.
_LISTS: dict[str, Callable[[etree._Element, str], list[str]]] = {
    "external_references": _external_references,
    "external_instrument_locations": lambda e, _: get_all_child_text(
        e, "ExternalInstrumentLocation", recursive=True
    ),
    "fielded_languages": lambda e, _: get_all_child_text(e, "FieldedLanguages", recursive=True),
    "development_results_references": lambda e, _: _reference_values(
        e, "DevelopmentResultsReference"
    ),
}

# (parent label, child label) -> (type, whether the parent is the start).
# A link the parent makes still ends at the node kept when the child is a
# Conflict; one the child makes is dropped with it.
_CONTAINS: dict[tuple[str, str], tuple[str, bool]] = {
    ("Variable", "Question"): ("ASKED_AS", True),
    ("Variable", "Universe"): ("IN_UNIVERSE", True),
    ("Variable", "Concept"): ("USES_CONCEPT", True),
    ("RepresentedVariable", "Concept"): ("USES_CONCEPT", True),
    ("Variable", "Category"): ("USES_CATEGORY", True),
    ("Variable", "QuestionItem"): ("USES_QUESTION_ITEM", True),
    ("Question", "QuestionItem"): ("PART_OF", False),
    ("QuestionGrid", "QuestionItem"): ("IN_GRID", False),
    ("QuestionFlow", "QuestionItem"): ("IN_FLOW", False),
    ("CodeScheme", "Category"): ("IN_SCHEME", False),
}

_OWNED: dict[str, dict[str, str]] = {
    label: {prop.name: prop.type for prop in model.NODE_PROPERTIES[(_FLAVOR, label)]}
    for label in model.LABELS[_FLAVOR]
}
_ORDERED = frozenset(spec.type for spec in model.RELATIONSHIPS if spec.ordered)

#: The text properties a node holds with no language: a name names the
#: object, such as a variable, whatever language is in force where it is.
_UNTAGGED = frozenset({"name"})


def _spec_ends(ends: tuple[str, ...]) -> list[str]:
    """Return the labels a spec end names, as ``Label`` (codebook) or ``Dataset``."""
    labels: list[str] = []
    for end in ends:
        flavor, _, label = end.partition(".")
        if flavor == "system":
            labels.append(label)
        elif flavor == _FLAVOR:
            labels.extend([label] if label else model.LABELS[_FLAVOR])
    return labels


# Every (type, start label, end label) the spec allows, IN_DATASET aside: a
# lens writes dataset membership. Edges to and from the Dataset follow.
_ALLOWED = frozenset(
    (spec.type, start, end)
    for spec in model.RELATIONSHIPS
    if spec.type != "IN_DATASET"
    for start in _spec_ends(spec.start)
    for end in _spec_ends(spec.end)
)
_TO_DATASET = {start: type_ for type_, start, end in _ALLOWED if end == "Dataset"}
_FROM_DATASET = {end: type_ for type_, start, end in _ALLOWED if start == "Dataset"}


def _label(elem: etree._Element) -> str | None:
    """Return the label of ``elem``'s node, or None when it is not a node."""
    if not isinstance(elem.tag, str):
        return None  # a comment or processing instruction
    tag = strip_namespace(elem.tag).lower()
    label = _LABELS.get(tag)
    if label is None and tag.endswith("construct"):
        return "ControlConstruct"
    if label is None and elem.get("ID") is not None and elem.getparent() is not None:
        return _GENERIC
    return label


def _is_parent(label: str | None) -> bool:
    """Return whether a node of ``label`` is the parent of the nodes inside it."""
    return label is not None and label != _GENERIC


def _inside_node(elem: etree._Element) -> bool:
    """Return whether ``elem`` is inside a node that reads it."""
    return any(_is_parent(_label(node)) for node in elem.iterancestors())


def _lang(elem: etree._Element) -> str | None:
    """Return the ``xml:lang`` in scope at ``elem``, read by ``model.language_tag``."""
    for node in chain((elem,), elem.iterancestors()):
        lang = node.get(_XML_LANG)
        if lang is not None:
            return language_tag(lang)
    return None


def _first(elem: etree._Element, sources: _Sources) -> tuple[str, etree._Element] | None:
    """Return the first value ``sources`` find, with the element it came from."""
    for source in sources:
        if source == _TAG:
            return strip_namespace(elem.tag), elem
        if source.startswith("@"):
            value = elem.get(source[1:])
            if value:
                return value, elem
            continue
        targets = (elem,) if source == "." else elem.iterfind(any_namespace(source))
        for target in targets:
            text = get_text(target)
            if text:
                return text, target
    return None


def _split(value: str | None) -> list[str]:
    """Return the IDs of an ``IDREFS`` attribute."""
    return (value or "").split()


def _attributes(elem: etree._Element, path: str, name: str, other: str) -> list[str]:
    """Return attribute ``name``, or else ``other``, of each element at ``path``."""
    values = (
        target.get(name) or target.get(other) for target in elem.iterfind(any_namespace(path))
    )
    return [value for value in values if value]


def _references(elem: etree._Element, label: str) -> tuple[str, str, list[str]] | None:
    """Return the IDs ``elem`` refers to, where ddigraph 0.5 read them.

    Args:
        elem: The element.
        label: Its label.

    Returns:
        The relationship type, the label its end must have, and the IDs in
        document order; None when the label refers to nothing by ID.
    """
    if label == "Variable":
        ids = [
            found[0]
            for location in elem.iterfind(any_namespace("location"))
            if (found := _first(location, ("@fileid", "@FILEID")))
        ]
        return "IN_FILE", "DataFile", ids
    if label == "VarGroup":
        ids = [
            *_split(elem.get("var")),
            *_attributes(elem, ".//varRef", "IDREF", "idref"),
            *_attributes(elem, ".//var", "ID", "id"),
        ]
        return "GROUPS", "Variable", ids
    if label == "CategoryGroup":
        ids = [
            *_split(elem.get("catgry")),
            *_attributes(elem, ".//catgryRef", "IDREF", "idref"),
            *_attributes(elem, ".//CategoryRef", "IDREF", "idref"),
            *_attributes(elem, ".//catgry", "ID", "id"),
            *_attributes(elem, ".//Category", "ID", "id"),
        ]
        return "GROUPS", "Category", ids
    if label == "NCubeGroup":
        ids = [
            *_split(elem.get("nCube")),
            *(
                text
                for path in (".//nCubeRef", ".//ncubeRef")
                for target in elem.iterfind(any_namespace(path))
                if (text := get_text(target))
            ),
        ]
        return "GROUPS", "NCube", ids
    if label in _QUESTIONS:
        ids = extract_references_by_suffix(elem, "ControlConstructReference")
        return "USES_CONSTRUCT", "ControlConstruct", ids
    if label == "CollectionInstrument":
        found = _first(elem, (".//ControlConstructReference",))
        ids = [found[0]] if found else _reference_values(elem, "ControlConstructReference")[:1]
        return "USES_CONSTRUCT", "ControlConstruct", ids
    if label == "RepresentedVariable":
        # A <concept> child is a node of its own, linked by containment.
        found = _first(elem, ("@concept", "conceptRef"))
        return "USES_CONCEPT", "Concept", [found[0]] if found else []
    return None


class _End(NamedTuple):
    """One end of a reference: a node's key, label and identity."""

    key: str
    label: str
    identity: urn.Identity

    @classmethod
    def of(cls, identity: urn.Identity, label: str) -> _End:
        """Return the end for a node of ``label`` with ``identity``."""
        return cls(urn.key(identity), label, identity)


class _Parent(NamedTuple):
    """The node the nodes inside an element hang off, and the ``proc`` of its claim."""

    end: _End
    proc: int


class _Stream(Stream):
    """Turns the elements of one file into claims, with Codebook's identities and links."""

    # A Codebook ID is an xs:ID, which never holds a colon, so no valid
    # reference names the Dataset node; one read past the XSD that does is a
    # reference of the wrong label, as it always was.
    REFUSES_DATASET = False

    def __init__(
        self,
        path: Path,
        *,
        dataset_id: str,
        dataset_name: str | None,
        chunk_size: int,
        resolve: Resolve,
        report: ParseReport,
        memory_limit: int,
    ) -> None:
        super().__init__(
            path,
            _FLAVOR,
            dataset_id=dataset_id,
            dataset_name=dataset_name,
            chunk_size=chunk_size,
            resolve=resolve,
            report=report,
            memory_limit=memory_limit,
        )
        self.dataset_id = dataset_id
        # The place in document order of each generic element around the
        # one read now: it comes first, but is read at its own end event.
        self.places: dict[etree._Element, int] = {}
        # Next ordinal of a Derived identity whose parent is the Dataset. It
        # grows with the top-level elements that have no ID, the one table
        # of the stream that is not bounded by memory_limit.
        self.top_ordinals: dict[tuple[int, str, str], int] = {}

    def end(self, elem: etree._Element) -> None:
        """Read an element at its end event, unless an enclosing node will."""
        label = _label(elem)
        if label is None or _inside_node(elem):
            return
        # Every labelled ancestor is a generic element: it comes first, but is
        # read at its own end event, after this one. The outermost comes first.
        in_generic = False
        for ancestor in reversed(list(elem.iterancestors())):
            if _label(ancestor) != _GENERIC:
                continue
            in_generic = True
            if (ancestor.get("ID") or ancestor.get("id")) and ancestor not in self.places:
                self.places[ancestor] = self.place()
        if label == _GENERIC:
            # Nothing hangs off a generic node, and what is inside it is read.
            place = self.places.pop(elem, None)
            self.element(elem, label, None, self.top_ordinals, {}, place)
            return
        self.walk(elem, label)
        elem.clear()
        parent = elem.getparent()
        if parent is not None:
            # Free what is read. A generic ancestor reads its text at its own
            # end event, so inside one only the nodes already read go.
            for sibling in list(elem.itersiblings(preceding=True)):
                if not in_generic or _label(sibling) is not None:
                    parent.remove(sibling)

    def walk(self, root: etree._Element, label: str) -> None:
        """Read a node and every node inside it, parents first, in document order.

        What hangs off an element that turns out to be a Conflict is read
        too, and goes with it once the file is read.
        """
        ordinals: dict[tuple[int, str, str], int] = {}
        positions: dict[tuple[int, str], int] = {}
        stack: list[tuple[etree._Element, str | None, _Parent | None]] = [(root, label, None)]
        while stack:
            elem, elem_label, parent = stack.pop()
            if elem_label is not None:
                counts = self.top_ordinals if parent is None else ordinals
                node = self.element(elem, elem_label, parent, counts, positions)
                if _is_parent(elem_label):
                    parent = node
            stack.extend((child, _label(child), parent) for child in reversed(elem))

    def element(
        self,
        elem: etree._Element,
        label: str,
        parent: _Parent | None,
        ordinals: dict[tuple[int, str, str], int],
        positions: dict[tuple[int, str], int],
        place: int | None = None,
    ) -> _Parent:
        """Write one element's node and its links.

        Args:
            elem: The element.
            label: Its label.
            parent: The node it hangs off; None for the Dataset.
            ordinals: The next Derived ordinal, by parent, role and hash.
            positions: The next ordinal of an ordered link, by parent and type.
            place: Its place in document order, when it was taken earlier.

        Returns:
            The node, for the nodes that hang off it.
        """
        properties = _properties(elem, label, self.dataset_id)
        local_id = elem.get("ID") or elem.get("id")
        if local_id:
            identity: urn.Identity = urn.Scoped(self.dataset_id, local_id)
        else:
            parent_key = self.dataset_key if parent is None else parent.end.key
            role = model.ROLES[(_FLAVOR, label)]
            digest = urn.content_hash(dict[str, object](properties))
            # Counted per parent element, not per key: only the kept element
            # of a key has children that are kept.
            slot = (-1 if parent is None else parent.proc, role, digest)
            ordinal = ordinals.get(slot, 0)
            ordinals[slot] = ordinal + 1
            identity = urn.Derived(parent_key, role, digest, ordinal)
        node = _End.of(identity, label)
        line = elem.sourceline
        owner = -1 if parent is None else parent.proc
        key, proc = self.claim(
            label, identity, properties, line, parent=owner, seq=place, key=node.key
        )

        contains = None if parent is None else _CONTAINS.get((parent.end.label, label))
        if contains is not None and parent is not None:
            type_, outward = contains
            position = None
            if type_ in _ORDERED:
                position = positions.get((parent.proc, type_), 0)
                positions[(parent.proc, type_)] = position + 1
            if outward:
                # The parent's link: it ends at the node kept, even if this is a Conflict.
                self.refer(proc, READ, type_, parent.end, node, position, line)
            else:
                self.refer(proc, KEPT, type_, node, parent.end, position, line)

        if label in _TO_DATASET:
            to_dataset = Relationship(_TO_DATASET[label], key, self.dataset_key)
            self.edge(proc, KEPT, to_dataset, once=False)
        if label in _FROM_DATASET:
            from_dataset = Relationship(_FROM_DATASET[label], self.dataset_key, key)
            self.edge(proc, KEPT, from_dataset, once=False)
        references = _references(elem, label)
        if references is not None:
            type_, end_label, ids = references
            for index, ref in enumerate(ids):
                end = _End.of(urn.Scoped(self.dataset_id, ref), end_label)
                at = index if type_ in _ORDERED else None
                self.refer(proc, KEPT, type_, node, end, at, line)
        return _Parent(node, proc)

    def refer(
        self,
        owner: int,
        need: int,
        type_: str,
        start: _End,
        end: _End,
        ordinal: int | None,
        line: int | None,
    ) -> None:
        """Hold a reference from ``start`` to ``end``, which ``owner`` makes.

        Args:
            owner: The ``proc`` of the element it belongs to.
            need: What that element must be for the reference to count.
            type_: The relationship type.
            start: The node that refers.
            end: The node referred to, with the label the reference expects.
            ordinal: Its position, for an ordered type.
            line: The line of the referring element.
        """
        self.hold(
            owner,
            need,
            rel_type=type_,
            start=start.key,
            start_label=start.label,
            ordinal=ordinal,
            target=end.identity,
            label=end.label,
            line=line,
            end=end.key,
        )

    def settle(
        self, reference: Reference, end: Kept | None, how: str, label: str
    ) -> tuple[Relationship | None, str | None, str]:
        """Return a reference's edge, and why it is not resolved, by the labels it joins.

        A reference to a node the file has is resolved when the spec allows
        its type from the start's label to that node's; one to a stub, when
        it allows it to the stub's label, which the first reference to it
        expected. Every other reference is ``wrong_label``, and has no edge.
        """
        if (reference.rel_type, reference.start_label, label) not in _ALLOWED:
            to = "" if end is None else f" to {label}"
            what = f"a {reference.rel_type} reference from {reference.start_label}{to}"
            return None, "wrong_label", f"{self.source}: {what} is not resolved (wrong_label)"
        relationship = Relationship(
            reference.rel_type,
            reference.start,
            reference.end,
            ordinal=reference.ordinal,
            resolution="exact",
        )
        if end is not None:
            return relationship, None, ""
        what = f"a {reference.rel_type} reference to {urn.text(reference.target)}"
        return relationship, how, f"{self.source}: {what} is not resolved ({how})"


def _properties(elem: etree._Element, label: str, dataset_id: str) -> dict[str, Value]:
    """Return the properties the spec owns for ``label`` that ``elem`` gives."""
    owned = _OWNED[label]
    properties: dict[str, Value] = {"dataset_id": dataset_id}
    local_id = elem.get("ID") or elem.get("id")
    if local_id:
        properties["ddi_id"] = local_id
    for name, sources in _RECIPES[label].items():
        found = _first(elem, sources)
        if found is not None:
            value, source = found
            if owned[name] != "text":
                properties[name] = value
            else:
                properties[name] = Text(value, None if name in _UNTAGGED else _lang(source))
    for name, read in _LISTS.items():
        if name in owned:
            values: list[Scalar] = list(read(elem, label))
            if values:
                properties[name] = values
    if label == _GENERIC:
        properties["element_tag"] = strip_namespace(elem.tag).lower()
    return properties


def chunks(
    path: Path,
    *,
    dataset_id: str,
    dataset_name: str | None,
    chunk_size: int,
    recover: bool,
    huge_tree: bool,
    resolve: Resolve,
    report: ParseReport,
    memory_limit: int,
) -> Iterator[GraphChunk]:
    """Stream a DDI Codebook 2.x file as IR chunks.

    Args:
        path: The file.
        dataset_id: The dataset the nodes belong to.
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per chunk.
        recover: Read past XML syntax errors the parser can recover from.
        huge_tree: Lift libxml2's size limits, for files you trust.
        resolve: How versioned references are resolved.
        report: Filled in with conflicts and reference counts.
        memory_limit: The bytes the stream may use for sorting.

    Yields:
        The chunks: the Dataset node first, then the nodes in document
        order, the stubs, and the relationships.

    Raises:
        ValueError: If ``dataset_id`` is empty, or ``resolve`` is ``fail``
            and a reference is not resolved.
    """
    dataset_id = dataset_id.strip()
    if not dataset_id:
        raise ValueError("dataset_id must be a non-empty string")
    with _Stream(
        path,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        resolve=resolve,
        report=report,
        memory_limit=memory_limit,
    ) as stream:
        yield from stream.run(_claims(stream, path, recover=recover, huge_tree=huge_tree))


def _claims(stream: _Stream, path: Path, *, recover: bool, huge_tree: bool) -> Iterator[Claim]:
    """Read the file into ``stream``, element by element, and yield the claims."""
    with path.open("rb") as xml_file:
        context = secure_iterparse(xml_file, events=("end",), recover=recover, huge_tree=huge_tree)
        try:
            for _, elem in checked_events(context, path, huge_tree=huge_tree):
                stream.end(elem)
                yield from stream.take()
            if recover:
                log_recovered_errors(context, stream.dataset_id)
        finally:
            close_iterparse_context(context)


__all__ = ["chunks"]
