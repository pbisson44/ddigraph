"""The DDI-Lifecycle 3.x FragmentInstance frontend: a file in, IR chunks out.

Every fragment is a :class:`~ddigraph.urn.Urn`, made of its ``Agency``,
``ID`` and ``Version``, or of its DDI URN when it lacks one of them. So is
an element nested in a fragment that the spec has a label for and that has
an identity of its own, such as a ``Code`` in its ``CodeList`` or an
``InParameter`` in its ``ComputationItem``: it is a node too, and its parent
``CONTAINS`` it, in document order. A reference belongs to the nearest node
that holds it, and its tag gives its relationship type.

When two elements claim one key, the first in document order is kept, and a
nested element whose key is already used is dropped with what it holds.
References are resolved after every fragment is read, by the rule
``resolve`` names. One that cannot be resolved ends at a stub, labelled by
the reference's ``TypeOfObject`` when the spec has that label and
``Identifiable`` when it does not. A reference the spec knows by its tag
is one even with no ``TypeOfObject``, which the XSD asks for, when it has
an identity: its stub takes the label its tag names (``CodeList`` for a
``CodeListReference``) when the spec has it, and ``Identifiable`` when it
does not. A ``TopLevelReference`` becomes a
``HAS_ENTRY_POINT`` edge from the Dataset node, and so does every
Instrument and StudyUnit the file holds.

A text, such as a name, a label or a description, keeps each of its
languages: the first text of each, in document order. The node holds the
primary one under the property's name and the others beside it, as
:func:`ddigraph.ir.model.split_texts` writes them. A text is the node's own:
one inside a reference or a nested node is not. So is a user ID: the
item's ``r:UserID`` children are ``user_ids`` and ``user_id_types``
(:func:`ddigraph.ir.model.user_id_properties`).

The DDI-CDI frontend reads its file the same way, through
:class:`ddigraph.ir._stream.Stream`, which decides conflicts and resolves
references in bounded memory. The experimental DDI-L 4.0 frontend,
:mod:`ddigraph.ir.lifecycle4`, reads its file with this module's helpers,
given its own :class:`Tables`.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from lxml import etree  # type: ignore[import-untyped,unused-ignore]

from ddigraph import urn
from ddigraph.ir._stream import KEPT, READ, Claim, Stream
from ddigraph.ir.detect import root_element
from ddigraph.ir.model import (
    GraphChunk,
    ParseReport,
    Relationship,
    Text,
    Value,
    language_tag,
    split_texts,
    user_id_properties,
)
from ddigraph.schema._generated import model
from ddigraph.schema._generated.lifecycle import FRAGMENT_GENERATED_REFERENCES
from ddigraph.utils.parsing import (
    checked_events,
    close_iterparse_context,
    get_child_text,
    get_text,
    log_recovered_errors,
    secure_iterparse,
    strip_namespace,
)

if TYPE_CHECKING:
    from ddigraph.ir import Resolve

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

#: The label of a stub whose ``TypeOfObject`` the spec has no label for.
UNKNOWN_TYPE = "Identifiable"

_LABELS = frozenset(model.LABELS["lifecycle"])
_TYPES = frozenset(
    rel.type
    for rel in model.RELATIONSHIPS
    if rel.start == ("lifecycle",) and rel.end == ("lifecycle",)
)
_ORDERED = frozenset(rel.type for rel in model.RELATIONSHIPS if rel.ordered)

#: The labels every one of whose nodes is an entry point, as ddigraph 0.5 marked them.
_ENTRY_POINTS = frozenset({"Instrument", "StudyUnit"})

#: The control constructs a Sequence's ``construct_count`` counts.
_CONSTRUCTS = frozenset(
    {
        "Sequence",
        "IfThenElse",
        "QuestionConstruct",
        "MeasurementConstruct",
        "Loop",
        "RepeatWhile",
        "RepeatUntil",
        "StatementItem",
        "ComputationItem",
    }
)

#: The elements DDI-L wraps text in.
_HOLDERS = ("String", "Content")

#: The labels whose name is in a ``ConstructName``, or else a ``Name``.
_CONSTRUCT_NAMED = frozenset(
    {
        "ComputationItem",
        "DevelopmentStep",
        "IfThenElse",
        "Loop",
        "MeasurementConstruct",
        "QuestionConstruct",
        "RepeatUntil",
        "RepeatWhile",
        "SampleStep",
        "SamplingStage",
        "Sequence",
        "Split",
        "SplitJoin",
        "StatementItem",
    }
)

#: The labels whose name is read from a ``Name`` only. Every other label's is
#: read from ``<Label>Name``, or else a ``Name``; an Instrument's from its
#: ``InstrumentName`` only.
_NAME_ONLY = frozenset(
    {
        "Access",
        "Archive",
        "Collection",
        "ConceptualComponent",
        "DDIProfile",
        "DataCollection",
        "DataCollectionMethodology",
        "DevelopmentActivity",
        "Group",
        "Identifiable",
        "Individual",
        "LocalHoldingPackage",
        "LogicalProduct",
        "Methodology",
        "OtherMaterial",
        "PhysicalDataProduct",
        "PhysicalInstance",
        "ResourcePackage",
        "StatisticalClassification",
        "StudyUnit",
    }
)

#: The response domain each ``*Domain`` element names, as ``response_type``.
_RESPONSE_DOMAINS = {
    "CodeDomain": "code",
    "TextDomain": "text",
    "NumericDomain": "numeric",
    "DateTimeDomain": "datetime",
    "ScaleDomain": "scale",
    "GeographicDomain": "geographic",
    "DistributionDomain": "distribution",
    "LocationDomain": "location",
    "RankingDomain": "ranking",
    "NominalDomain": "nominal",
}

#: The representation each ``*Representation`` element names, as ``representation_type``.
_REPRESENTATIONS = {
    "CodeRepresentation": "code",
    "TextRepresentation": "text",
    "NumericRepresentation": "numeric",
    "DateTimeRepresentation": "datetime",
}

#: The relationship types whose name says more than the reference's tag.
_REFERENCE_NAMES = {
    "AssignedVariableReference": "ASSIGNS_VARIABLE",
    "BasedOnReference": "BASED_ON",
    "CategoryGroupReference": "IN_CATEGORY_GROUP",
    "CategoryReference": "HAS_CATEGORY",
    "CategorySchemeReference": "USES_CATEGORY_SCHEME",
    "ClassificationFamilyReference": "IN_CLASSIFICATION_FAMILY",
    "CodeListReference": "USES_CODELIST",
    "CodeListSchemeReference": "IN_CODELIST_SCHEME",
    "ConceptReference": "USES_CONCEPT",
    "ConceptSchemeReference": "IN_CONCEPT_SCHEME",
    "ConceptualVariableReference": "USES_CONCEPTUAL_VARIABLE",
    "ConceptualVariableSchemeReference": "IN_CONCEPTUAL_VARIABLE_SCHEME",
    "ControlConstructReference": "HAS_CONSTRUCT",
    "ControlConstructSchemeReference": "IN_CONTROL_CONSTRUCT_SCHEME",
    "DataCollectionReference": "HAS_DATA_COLLECTION",
    "DataRelationshipReference": "HAS_DATA_RELATIONSHIP",
    "DefiningConceptReference": "DEFINED_BY_CONCEPT",
    "DevelopmentActivityReference": "USES_DEVELOPMENT_ACTIVITY",
    "DevelopmentActivitySchemeReference": "IN_DEVELOPMENT_ACTIVITY_SCHEME",
    "ElseConstructReference": "ELSE",
    "ExternalURLReference": "HAS_EXTERNAL_URL",
    "GeographicLocationSchemeReference": "IN_GEOGRAPHIC_LOCATION_SCHEME",
    "GeographicStructureSchemeReference": "IN_GEOGRAPHIC_STRUCTURE_SCHEME",
    "IndividualReference": "REFERENCES_INDIVIDUAL",
    "InstructionReference": "HAS_INSTRUCTION",
    "InstrumentReference": "USES_INSTRUMENT",
    "InstrumentSchemeReference": "IN_INSTRUMENT_SCHEME",
    "InterviewerInstructionReference": "HAS_INSTRUCTION",
    "InterviewerInstructionSchemeReference": "IN_INSTRUCTION_SCHEME",
    "LoopVariableReference": "LOOP_VARIABLE",
    "ManagedRepresentationReference": "HAS_REPRESENTATION",
    "MeasurementItemReference": "USES_MEASUREMENT",
    "MeasurementReference": "USES_MEASUREMENT",
    "MeasurementSchemeReference": "IN_MEASUREMENT_SCHEME",
    "MethodologyReference": "USES_METHODOLOGY",
    "NCubeSchemeReference": "IN_NCUBE_SCHEME",
    "OrganizationReference": "REFERENCES_ORGANIZATION",
    "PhysicalInstanceReference": "HAS_PHYSICAL_INSTANCE",
    "ProcessingEventSchemeReference": "IN_PROCESSING_EVENT_SCHEME",
    "ProcessingInstructionSchemeReference": "IN_PROCESSING_INSTRUCTION_SCHEME",
    "QuestionBlockReference": "ASKS_QUESTION",
    "QuestionGridReference": "ASKS_QUESTION",
    "QuestionItemReference": "ASKS_QUESTION",
    "QuestionReference": "REFERENCES_QUESTION",
    "QuestionSchemeReference": "IN_QUESTION_SCHEME",
    "RelatedOtherMaterialReference": "HAS_RELATED_MATERIAL",
    "RepresentedVariableGroupReference": "IN_REPRESENTED_VARIABLE_GROUP",
    "RepresentedVariableReference": "USES_REPRESENTED_VARIABLE",
    "RepresentedVariableSchemeReference": "HAS_REPRESENTED_VARIABLE_SCHEME",
    "ResourcePackageReference": "USES_RESOURCE_PACKAGE",
    "SamplingInformationSchemeReference": "IN_SAMPLING_INFORMATION_SCHEME",
    "SourceParameterReference": "SOURCE_PARAM",
    "StatisticalClassificationReference": "USES_STATISTICAL_CLASSIFICATION",
    "TargetParameterReference": "TARGET_PARAM",
    "ThenConstructReference": "THEN",
    "UnitTypeSchemeReference": "IN_UNIT_TYPE_SCHEME",
    "UniverseReference": "IN_UNIVERSE",
    "UniverseSchemeReference": "IN_UNIVERSE_SCHEME",
    "UntilConstructReference": "UNTIL",
    "ValueRepresentationReference": "HAS_VALUE_REPRESENTATION",
    "VariableReference": "REFERENCES_VARIABLE",
    "VariableSchemeReference": "IN_VARIABLE_SCHEME",
    "VariableUsedReference": "USES_VARIABLE",
    "WhileConstructReference": "WHILE",
}

#: The relationship type of each ``*Reference`` element of the XSDs: its tag
#: without ``Reference``, in upper case (``ArchiveReference`` is ``ARCHIVE``),
#: or the name :data:`_REFERENCE_NAMES` gives it. ``ExternalURLReference`` is
#: in no XSD; ddigraph has always read it.
REFERENCE_TYPES: dict[str, str] = {
    **{
        ref.tag: _REFERENCE_NAMES.get(ref.tag, ref.tag.removesuffix("Reference").upper())
        for ref in FRAGMENT_GENERATED_REFERENCES
    },
    "ExternalURLReference": "HAS_EXTERNAL_URL",
}


class Tables(NamedTuple):
    """What reading one version of DDI-L needs: its flavor's labels and types.

    Attributes:
        labels: The labels of the flavor in the spec.
        types: The relationship types the spec has between two of its nodes.
        references: The relationship type of each reference element, by tag.
        owned: The names of the properties the spec owns for each label: a
            node keeps only these of the properties read.
        fragments: Whether each item is in a ``Fragment`` of the root (DDI-L
            3), or is a child of the root itself (DDI-L 4.0).
        copies: Whether an element may be a copy of the object it names, not
            looked into (DDI-L 4.0): see :func:`_is_copy`.
    """

    labels: frozenset[str]
    types: frozenset[str]
    references: dict[str, str]
    owned: dict[str, frozenset[str]]
    fragments: bool = True
    copies: bool = False


def _owned(flavor: str) -> dict[str, frozenset[str]]:
    """Return the names of the properties the spec owns for each label of a flavor."""
    return {
        label: frozenset(prop.name for prop in model.NODE_PROPERTIES[flavor, label])
        for label in model.LABELS[flavor]
    }


#: The DDI-L 3 tables.
_LIFECYCLE = Tables(_LABELS, _TYPES, REFERENCE_TYPES, _owned("lifecycle"))

#: The element that holds each construct's condition.
_CONDITIONS = {
    "IfThenElse": "IfCondition",
    "Loop": "LoopWhile",
    "RepeatWhile": "WhileCondition",
    "RepeatUntil": "UntilCondition",
}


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
    """Stream a DDI-Lifecycle 3.x FragmentInstance file as IR chunks.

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
        ValueError: If the root element is not ``FragmentInstance``; if a
            fragment's element has no label in the spec, or an element or
            a reference of a kept element has no identity; if a reference
            of a kept element has no relationship type in the spec or names
            the Dataset node's identity; or if ``resolve`` is ``fail`` and a
            reference cannot be resolved exactly.
    """
    root, _tag = root_element(path, huge_tree=huge_tree, recover=recover)
    if root != "FragmentInstance":
        raise ValueError(
            f"{path}: only FragmentInstance documents can be loaded; this file's "
            f"root element is <{root}>. Save the DDI-L content as a FragmentInstance "
            "and load that file."
        )
    with Stream(
        path,
        "lifecycle",
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        resolve=resolve,
        report=report,
        memory_limit=memory_limit,
    ) as stream:
        claims = _claims(stream, path, dataset_id, recover=recover, huge_tree=huge_tree)
        yield from stream.run(claims)


def _claims(
    stream: Stream,
    path: Path,
    dataset_id: str,
    *,
    recover: bool,
    huge_tree: bool,
    tables: Tables = _LIFECYCLE,
) -> Iterator[Claim]:
    """Read the file into ``stream``, one fragment at a time, and yield the claims.

    With ``tables`` of a flavor whose items are no ``Fragment`` (DDI-L 4.0),
    each child of the root but a ``TopLevelReference`` is an item.
    """
    with path.open("rb") as xml_file:
        context = secure_iterparse(xml_file, events=("end",), recover=recover, huge_tree=huge_tree)
        try:
            for _event, elem in checked_events(context, path, huge_tree=huge_tree):
                tag = strip_namespace(elem.tag)
                parent = elem.getparent()
                if tag == "TopLevelReference" and parent is not None and parent.getparent() is None:
                    _hold(
                        stream, path, elem, -1, stream.dataset_key, "HAS_ENTRY_POINT", None, tables
                    )
                elif tag == "Fragment" and tables.fragments:
                    content = next(
                        (c for c in _elements(elem) if strip_namespace(c.tag) != "Fragment"), None
                    )
                    if content is not None:
                        _read(stream, path, content, tables)
                elif not tables.fragments and parent is not None and parent.getparent() is None:
                    _read(stream, path, elem, tables)
                else:
                    continue
                # Free what is read, so memory does not grow with the file.
                elem.clear()
                if parent is not None:
                    while elem.getprevious() is not None:
                        del parent[0]
                yield from stream.take()
            if recover:
                log_recovered_errors(context, dataset_id)
        finally:
            close_iterparse_context(context)


def _read(stream: Stream, path: Path, content: etree._Element, tables: Tables = _LIFECYCLE) -> None:
    """Write a fragment's element and the nodes nested in it, in document order.

    Every nested node is written: a nested element whose key is already used
    is dropped with what it holds once the file is read, but its parent
    still ``CONTAINS`` the node kept under that key, since a Code whose
    version did not change is in each version of its CodeList. ``tables``
    are the flavor's, and a node keeps the properties they own for its
    label: a 4.0 file may hold an element in its DDI-L 3 shape.

    Raises:
        ValueError: If the element has no label in the spec or no identity.
    """
    tag = strip_namespace(content.tag)
    if tag not in tables.labels:
        raise ValueError(
            f"{path}:{content.sourceline}: <{tag}> is not a DDI-L element "
            "the mapping spec has a label for"
        )
    identity = _identity(content)
    if identity is None:
        raise ValueError(
            f"{path}:{content.sourceline}: <{tag}> has no Agency, ID and Version, and no DDI URN"
        )
    # A stack, not recursion, so a deep document cannot exhaust the call stack.
    # Each item: the element, its identity, the proc and key of its parent, its ordinal.
    pending: list[tuple[etree._Element, urn.Urn, int, str | None, int | None]] = [
        (content, identity, -1, None, None)
    ]
    while pending:
        elem, identity, parent, parent_key, ordinal = pending.pop()
        label = strip_namespace(elem.tag)
        references, nested = _split(elem, tables)
        read = _properties(label, elem, identity, references, tables)
        properties = {name: value for name, value in read.items() if name in tables.owned[label]}
        key, proc = stream.claim(label, identity, properties, elem.sourceline, parent=parent)
        if parent_key is not None:
            # Written when the child is read but dropped too: its key is the kept node's.
            contains = Relationship("CONTAINS", parent_key, key, ordinal=ordinal)
            stream.edge(proc, READ, contains, once=False)
        if label in _ENTRY_POINTS:
            entry = Relationship("HAS_ENTRY_POINT", stream.dataset_key, key)
            stream.edge(proc, KEPT, entry, once=True)
        positions: dict[str, int] = {}
        for reference in references:
            try:
                rel_type = _relationship_type(path, reference, tables)
                position = None
                if rel_type in _ORDERED:
                    position = positions.get(rel_type, 0)
                    positions[rel_type] = position + 1
                _hold(stream, path, reference, proc, key, rel_type, position, tables)
            except ValueError as error:
                # Raised only if the element is kept, as a dropped one is not read.
                stream.fail(proc, str(error))
                break
        pending.extend(
            (child, child_identity, proc, key, position)
            for position, (child, child_identity) in reversed(list(enumerate(nested)))
        )


def _elements(elem: etree._Element) -> Iterator[etree._Element]:
    """Yield an element's child elements, skipping comments and processing instructions."""
    return (child for child in elem if isinstance(child.tag, str))


def _identity(elem: etree._Element) -> urn.Urn | None:
    """Return an element's or a reference's identity: its Agency, ID and Version, or its URN."""
    agency, id_, version = (get_child_text(elem, name) for name in ("Agency", "ID", "Version"))
    if agency and id_ and version:
        return urn.Urn(agency, id_, version)
    # A canonical DDI URN: urn:ddi:{agency}:{id}:{version}. Neither the agency
    # nor the version holds a colon; the ID may.
    text = get_child_text(elem, "URN")
    if text is None or text[:8].lower() != "urn:ddi:":
        return None
    agency, _, rest = text[8:].partition(":")
    id_, _, version = rest.rpartition(":")
    return urn.Urn(agency, id_, version) if agency and id_ and version else None


def _is_reference(elem: etree._Element, tables: Tables = _LIFECYCLE) -> bool:
    """Return whether an element is a reference: a ``*Reference``, or a tag of the ``tables``.

    It has a ``TypeOfObject``. In DDI-L 3, a tag of the ``tables`` with no
    ``TypeOfObject``, which the XSD asks for, is a reference too when it has
    an identity; ``ExternalURLReference``, which holds a URL, has none. In
    DDI-L 4.0, such an element is a copy of the object (:func:`_is_copy`).
    """
    tag = strip_namespace(elem.tag)
    if any(strip_namespace(child.tag) == "TypeOfObject" for child in _elements(elem)):
        return tag.endswith("Reference") or tag in tables.references
    return tag in tables.references and not tables.copies and _identity(elem) is not None


#: The DDI-L 4.0 slots that hold a copy of another LocationValue, by the
#: XSD's own word ("Provides a reference to the LocationValue..."), though
#: their names do not end in ``Reference``.
_LOCATION_VALUE_COPIES = frozenset(
    {
        "PrecedesLocationValue",
        "PrecedesPartialLocationValue",
        "SupersedesLocationValue",
        "SupersedesPartialLocationValue",
    }
)


def _is_copy(elem: etree._Element) -> bool:
    """Return whether an element that is no reference is a DDI-L 4.0 copy of an object.

    4.0 types some ``*Reference`` elements, each ``<Name>_IdentifiableType``,
    and the four LocationValue slots of :data:`_LOCATION_VALUE_COPIES` as the
    object they name, not as a reference: such an element has the object's
    identity and what the object holds. It is the object's, not its holder's,
    so nothing in it is a node or a relationship of the holder.
    """
    tag = strip_namespace(elem.tag)
    named = tag.endswith(("Reference", "_IdentifiableType")) or tag in _LOCATION_VALUE_COPIES
    return named and _identity(elem) is not None


def _split(
    elem: etree._Element, tables: Tables = _LIFECYCLE
) -> tuple[list[etree._Element], list[tuple[etree._Element, urn.Urn]]]:
    """Return the references a node's element makes and the nodes nested in it.

    Neither a reference nor a nested node is looked into: what they hold is
    theirs. With the ``tables`` of DDI-L 4.0, nor is a copy of an object.
    """
    references: list[etree._Element] = []
    nested: list[tuple[etree._Element, urn.Urn]] = []
    stack = list(reversed(list(_elements(elem))))
    while stack:
        child = stack.pop()
        if _is_reference(child, tables):
            references.append(child)
            continue
        if tables.copies and _is_copy(child):
            continue
        if strip_namespace(child.tag) in tables.labels:
            identity = _identity(child)
            if identity is not None:
                nested.append((child, identity))
                continue
        stack.extend(reversed(list(_elements(child))))
    return references, nested


def _relationship_type(path: Path, reference: etree._Element, tables: Tables = _LIFECYCLE) -> str:
    """Return the relationship type of a reference, from its tag and the flavor's ``tables``.

    Raises:
        ValueError: If the spec has no relationship type for the tag.
    """
    tag = strip_namespace(reference.tag)
    parent = reference.getparent()
    if tag == "ThenConstructReference" and parent is not None:
        if strip_namespace(parent.tag) == "ElseIf":
            return "ELSE_IF"
    rel_type = tables.references.get(tag)
    if rel_type not in tables.types:
        raise ValueError(
            f"{path}:{reference.sourceline}: <{tag}> is a reference "
            "the mapping spec has no relationship type for"
        )
    return rel_type


def _hold(
    stream: Stream,
    path: Path,
    reference: etree._Element,
    owner: int,
    start: str,
    rel_type: str,
    ordinal: int | None,
    tables: Tables = _LIFECYCLE,
) -> None:
    """Hold a reference from the node ``start``, which the element ``owner`` makes.

    Its stub, if it gets one, has a label of the flavor's ``tables``: the
    one its ``TypeOfObject`` names, or, with none, the one its tag names.

    Raises:
        ValueError: If the reference names no identity.
    """
    tag = strip_namespace(reference.tag)
    target = _identity(reference)
    if target is None:
        raise ValueError(
            f"{path}:{reference.sourceline}: <{tag}> has no Agency, ID and Version, and no DDI URN"
        )
    kind = get_child_text(reference, "TypeOfObject")
    if kind is None:  # the XSD asks for one: the tag names the label
        kind = tag.removesuffix("Reference")
    stream.hold(
        owner,
        KEPT,
        rel_type=rel_type,
        start=start,
        start_label="",
        ordinal=ordinal,
        target=target,
        label=kind if kind in tables.labels else UNKNOWN_TYPE,
        line=reference.sourceline,
        tag=tag,
    )


def _language(elem: etree._Element) -> str | None:
    """Return the ``xml:lang`` in force at an element: its own, or its nearest ancestor's.

    An empty one means no language, as in XML; see :func:`~ddigraph.ir.model.language_tag`.
    """
    for holder in (elem, *elem.iterancestors()):
        lang = holder.get(XML_LANG)
        if lang is not None:
            return language_tag(str(lang))
    return None


def _texts(elem: etree._Element, *names: str) -> list[Text]:
    """Return the texts of the children of ``elem`` named one of ``names``, with their languages.

    DDI-L wraps text in ``r:String`` or ``r:Content``, one per language:
    each one with text is a text. A child with no such text gives its own.
    The texts are in document order.
    """
    found: list[Text] = []
    for child in _elements(elem):
        if strip_namespace(child.tag) not in names:
            continue
        holders = [sub for sub in _elements(child) if strip_namespace(sub.tag) in _HOLDERS]
        texts = [Text(value, _language(sub)) for sub in holders if (value := get_text(sub))]
        if not texts and (value := get_text(child)):
            texts = [Text(value, _language(child))]
        found.extend(texts)
    return found


def _user_ids(elem: etree._Element) -> Iterator[tuple[str, str]]:
    """Yield the item's own ``r:UserID`` elements, its children, as ``(type, value)``.

    The type is the ``typeOfUserID`` attribute, or ``""``; a user ID with
    no text is left out. A nested item's user IDs are its own.
    """
    for child in _elements(elem):
        if strip_namespace(child.tag) == "UserID" and (value := get_text(child)):
            yield child.get("typeOfUserID", ""), value


def _own(elem: etree._Element, tables: Tables = _LIFECYCLE) -> Iterator[etree._Element]:
    """Yield the elements a node's element holds itself, in document order.

    As in :func:`_split`, neither a reference nor a nested node is looked
    into, nor, with the ``tables`` of DDI-L 4.0, a copy of an object: what
    they hold is not the node's.
    """
    stack = list(reversed(list(_elements(elem))))
    while stack:
        child = stack.pop()
        if _is_reference(child, tables) or (tables.copies and _is_copy(child)):
            continue
        if strip_namespace(child.tag) in tables.labels and _identity(child) is not None:
            continue
        yield child
        stack.extend(reversed(list(_elements(child))))


def _inner_texts(
    elem: etree._Element, tables: Tables, containers: tuple[str, ...], *names: str
) -> list[Text]:
    """Return the texts :func:`_texts` finds in the node's own elements named in ``containers``."""
    found: list[Text] = []
    for child in _own(elem, tables):
        if strip_namespace(child.tag) in containers:
            found.extend(_texts(child, *names))
    return found


def _condition(elem: etree._Element, container: str) -> str | None:
    """Return a construct's condition: the first text of a part in a ``container``.

    DDI-L 3.3 holds it in ``r:Command/r:CommandContent``; older files in an
    ``Expression``, a ``Code`` or the ``Command`` itself.
    """
    parts = ("{*}Expression", "{*}Code", "{*}Command", "{*}CommandContent")
    for child in elem.iter(f"{{*}}{container}"):
        for part in child.iter(*parts):
            text = get_text(part)
            if text:
                return text
    return None


def _kind(elements: Iterator[etree._Element], kinds: dict[str, str]) -> str | None:
    """Return the kind of the first of ``elements`` whose tag ``kinds`` names."""
    for child in elements:
        if isinstance(child.tag, str) and strip_namespace(child.tag) in kinds:
            return kinds[strip_namespace(child.tag)]
    return None


def _names(label: str) -> tuple[str, ...]:
    """Return the elements that may hold a node's name, as ddigraph 0.5 read them."""
    if label == "Instrument":
        return ("InstrumentName",)
    if label in _CONSTRUCT_NAMED:
        return ("ConstructName", "Name")
    if label in _NAME_ONLY:
        return ("Name",)
    return (f"{label}Name", "Name")


def _properties(
    label: str,
    elem: etree._Element,
    identity: urn.Urn,
    references: list[etree._Element],
    tables: Tables = _LIFECYCLE,
) -> dict[str, Value]:
    """Return the properties the spec owns for a node, read as ddigraph 0.5 read them.

    Each text property keeps one text per language, the primary one under
    its name and the others beside it (:func:`~ddigraph.ir.model.split_texts`).
    The item's own user IDs are two lists in step (:func:`_user_ids`).
    """
    agency, id_, version = identity.agency, identity.id, identity.version
    found: dict[str, Value | None] = {
        "ddi_id": id_,
        "agency": agency,
        "version": version,
        "urn": f"urn:ddi:{agency}:{id_}:{version}",
    }
    found |= split_texts("name", _texts(elem, *_names(label)))
    found |= split_texts("label", _texts(elem, "Label"))
    found |= split_texts("description", _texts(elem, "Description"))
    found |= user_id_properties(_user_ids(elem))
    if label == "Category":
        found |= split_texts("category_label", _texts(elem, "CategoryName", "Label"))
    elif label == "Code":
        found["value"] = get_child_text(elem, "Value")
    elif label == "CodeList":
        codes = elem.iter("{*}Code")
        found["code_count"] = sum(1 for code in codes if get_child_text(code, "Value")) or None
    elif label == "CategoryScheme":
        found["category_count"] = sum(1 for _ in elem.iter("{*}Category")) or None
    elif label == "QuestionItem":
        containers = ("QuestionText", "LiteralText")
        texts = _inner_texts(elem, tables, containers, "Text", "String")
        found |= split_texts("question_text", texts)
        found["response_type"] = _kind(_elements(elem), _RESPONSE_DOMAINS)
    elif label == "QuestionGrid":
        found["response_type"] = _kind(elem.iter(), _RESPONSE_DOMAINS)
    elif label == "MeasurementItem":
        containers = ("MeasurementText", "LiteralText")
        texts = _inner_texts(elem, tables, containers, "Text", "String")
        found |= split_texts("measurement_text", texts)
    elif label in _CONDITIONS:
        found["condition"] = _condition(elem, _CONDITIONS[label])
    elif label == "Sequence":
        objects = (get_child_text(reference, "TypeOfObject") for reference in references)
        found["construct_count"] = sum(1 for kind in objects if kind in _CONSTRUCTS) or None
    elif label == "Variable":
        representation = next(elem.iterchildren("{*}VariableRepresentation"), None)
        if representation is not None:
            kinds = _REPRESENTATIONS
            found["representation_type"] = _kind(_elements(representation), kinds)
    elif label in ("StudyUnit", "ResourcePackage"):
        found |= split_texts("title", _inner_texts(elem, tables, ("Title",), "String"))
    return {name: value for name, value in found.items() if value is not None}


__all__ = ["REFERENCE_TYPES", "Tables", "chunks"]
