"""The DDI-CDI 1.0 frontend: a file in, IR chunks out.

It reads the dialect of the bundled CDI XSD. An object whose
``identifier`` holds a ``ddiIdentifier`` is a :class:`~ddigraph.urn.Urn`
of its ``registrationAuthorityIdentifier``, ``dataIdentifier`` and
``versionIdentifier``. An object with another identifier (a
``nonDdiIdentifier`` value or a ``uri``) is :class:`~ddigraph.urn.Scoped`
to the dataset, and so is one in the dialect earlier ddigraph versions read,
an ``Identifier`` with a ``StringValue``. An object with no identifier has
no node: a CDI identity is a URN or scoped.

The objects are the elements whose ancestors are all containers
(``Wrapper`` or ``DDICDIModels``), such as a ``Category`` in a ``Wrapper``
in ``DDICDIModels``, or else a root that is no container. A container is
never a node, even with an identifier. Each association child, such as
``Code_denotes_Category``, is a reference of the type the spec gives it:
by ``ddiReference``, or by ``Identifier`` in the earlier dialect.
When two objects claim one key, the first in document order is kept.
References are resolved after the whole file is read, as in the DDI-L
frontend; one that cannot be resolved ends at a stub, labelled by the
association's ``validType``, or else by the class the association names.

The reading code takes the tables of a DDI-CDI version (:class:`Tables`), so
the experimental DDI-CDI 1.1 frontend, :mod:`ddigraph.ir.cdi11`, shares it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from lxml import etree  # type: ignore[import-untyped,unused-ignore]

from ddigraph import urn
from ddigraph.ir._stream import KEPT, Claim, Stream
from ddigraph.ir.lifecycle import _language
from ddigraph.ir.model import GraphChunk, ParseReport, Text, Value, language_tag
from ddigraph.schema._generated import model
from ddigraph.schema._generated.cdi import CDI_GENERATED_ASSOCIATIONS, CDI_GENERATED_ENTITIES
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

#: Roots whose children are the objects.
CONTAINERS = frozenset({"Wrapper", "DDICDIModels"})

#: The label of a class with no label of its own; its class is its ``entity_type``.
GENERIC = "CDIGenericEntity"

_ORDERED = frozenset(rel.type for rel in model.RELATIONSHIPS if rel.ordered)


@dataclass(frozen=True)
class Tables:
    """What the frontend reads one version of DDI-CDI with.

    Attributes:
        flavor: The spec flavor of its nodes: ``cdi``, or ``cdi11`` for 1.1.
        classes: The classes with a label of their own, and the properties a
            node of each class gets from its class.
        entities: Every class of the version's XSD. One with no label of its
            own is a :data:`GENERIC` node, with its class as ``entity_type``.
        associations: The relationship type of each association of the XSD.
    """

    flavor: str
    classes: Mapping[str, tuple[str, dict[str, str]]]
    entities: frozenset[str]
    associations: Mapping[str, str]

    def label(self, tag: str) -> str | None:
        """Return the label of a class, or None for a tag that is no class.

        A container is :data:`GENERIC` too, as ddigraph 0.5 labelled a stub
        whose ``validType`` names one; it is never an object.
        """
        if tag in self.classes:
            return self.classes[tag][0]
        return GENERIC if tag in self.entities or tag in CONTAINERS else None

    @cached_property
    def types(self) -> frozenset[str]:
        """The relationship types the spec gives this flavor's associations, within the flavor."""
        ends = (self.flavor,)
        return frozenset(
            rel.type for rel in model.RELATIONSHIPS if rel.start == ends and rel.end == ends
        )


def association_types(
    associations: Iterable[tuple[str, str, str, str]], names: Mapping[str, str]
) -> dict[str, str]:
    """Return the relationship type of each association, ``<Source>_<verb>_<Target>``.

    Args:
        associations: The associations of an XSD, as ``(tag, source, verb, target)``.
        names: The type of each association whose verb alone would not tell
            it from others'.

    Returns:
        Tag -> its type: the name ``names`` gives it, or else its verb in
        upper snake case (``isStructuredBy`` is ``IS_STRUCTURED_BY``).
    """
    return {
        tag: names.get(tag, re.sub(r"(?<!^)([A-Z])", r"_\1", verb).upper())
        for tag, _source, verb, _target in associations
    }


#: The CDI classes with a label of their own, and the properties a node of
#: each class gets from its class. Any other class of the XSD is a
#: :data:`GENERIC` node, with its class as ``entity_type``.
_CLASSES: dict[str, tuple[str, dict[str, str]]] = {
    "Concept": ("CDIConcept", {}),
    "ConceptSystem": ("CDIConceptSystem", {}),
    "ConceptualVariable": ("CDIConceptualVariable", {}),
    "RepresentedVariable": ("CDIRepresentedVariable", {}),
    "InstanceVariable": ("CDIInstanceVariable", {}),
    "DescriptorVariable": ("CDIInstanceVariable", {}),
    "ReferenceVariable": ("CDIInstanceVariable", {}),
    "UnitType": ("CDIUnitType", {}),
    "Universe": ("CDIUniverse", {}),
    "Population": ("CDIPopulation", {}),
    "Individual": ("CDIAgent", {"agent_type": "Individual"}),
    "Organization": ("CDIAgent", {"agent_type": "Organization"}),
    "Machine": ("CDIAgent", {"agent_type": "Machine"}),
    "Category": ("CDICategory", {}),
    "CategorySet": ("CDICategorySet", {}),
    "Code": ("CDICode", {}),
    "CodeList": ("CDICodeList", {}),
    "StatisticalClassification": ("CDIStatisticalClassification", {}),
    "ClassificationItem": ("CDIClassificationItem", {}),
    "DataStructure": ("CDIDataStructure", {"structure_type": "generic"}),
    "DimensionalDataStructure": ("CDIDataStructure", {"structure_type": "dimensional"}),
    "WideDataStructure": ("CDIDataStructure", {"structure_type": "wide"}),
    "LongDataStructure": ("CDIDataStructure", {"structure_type": "long"}),
    "KeyValueStructure": ("CDIDataStructure", {"structure_type": "key_value"}),
    "AttributeComponent": ("CDIDataStructureComponent", {"component_type": "attribute"}),
    "DimensionComponent": ("CDIDataStructureComponent", {"component_type": "dimension"}),
    "MeasureComponent": ("CDIDataStructureComponent", {"component_type": "measure"}),
    "IdentifierComponent": ("CDIDataStructureComponent", {"component_type": "identifier"}),
    "DataSet": ("CDIDataSet", {"dataset_type": "generic"}),
    "DimensionalDataSet": ("CDIDataSet", {"dataset_type": "dimensional"}),
    "WideDataSet": ("CDIDataSet", {"dataset_type": "wide"}),
    "LongDataSet": ("CDIDataSet", {"dataset_type": "long"}),
    "DataStore": ("CDIDataStore", {}),
    "LogicalRecord": ("CDILogicalRecord", {}),
    "PhysicalDataSet": ("CDIPhysicalDataSet", {}),
    "Activity": ("CDIActivity", {}),
    "Step": ("CDIActivity", {}),
    "ProcessingAgent": ("CDIProcessingAgent", {"agent_type": "generic"}),
    "Curator": ("CDIProcessingAgent", {"agent_type": "curator"}),
    "Service": ("CDIProcessingAgent", {"agent_type": "service"}),
    "SubstantiveValueDomain": ("CDIValueDomain", {"domain_type": "substantive"}),
    "SentinelValueDomain": ("CDIValueDomain", {"domain_type": "sentinel"}),
    "ReferenceValueDomain": ("CDIValueDomain", {"domain_type": "reference"}),
    "DescriptorValueDomain": ("CDIValueDomain", {"domain_type": "descriptor"}),
    "CorrespondenceTable": ("CDICorrespondenceTable", {}),
    "ClassificationFamily": ("CDIClassificationFamily", {}),
    "ClassificationIndex": ("CDIClassificationIndex", {}),
    "ClassificationSeries": ("CDIClassificationSeries", {}),
    "VariableRelationship": ("CDIVariableRelationship", {}),
    "ConceptMap": ("CDIConceptMap", {}),
    "ConceptSystemCorrespondence": ("CDIConceptSystemCorrespondence", {}),
    "PhysicalRecordSegment": ("CDIPhysicalRecordSegment", {}),
}
_ENTITIES = frozenset(CDI_GENERATED_ENTITIES)

#: The associations whose verb alone (``has``, ``uses``) would not tell their
#: relationship type from others'.
_ASSOCIATION_NAMES = {
    "CategorySet_has_Category": "HAS_CATEGORY",
    "ClassificationFamily_uses_ClassificationIndex": "USES_INDEX",
    "ClassificationSeries_has_StatisticalClassification": "HAS_STATISTICAL_CLASSIFICATION",
    "CodeList_has_Code": "HAS_CODE",
    "ConceptSystemCorrespondence_has_ConceptMap": "HAS_CONCEPT_MAP",
    "ConceptSystem_has_Concept": "HAS_CONCEPT",
    "CorrespondenceTable_has_ConceptMap": "HAS_CONCEPT_MAP",
    "DataStore_has_LogicalRecord": "HAS_LOGICAL_RECORD",
    "DataStructure_has_DataStructureComponent": "HAS_COMPONENT",
    "PhysicalDataSet_has_PhysicalRecordSegment": "HAS_PHYSICAL_RECORD_SEGMENT",
    "StatisticalClassification_has_ClassificationItem": "HAS_CLASSIFICATION_ITEM",
}

#: The relationship type of each association of the XSD (:func:`association_types`).
ASSOCIATION_TYPES = association_types(CDI_GENERATED_ASSOCIATIONS, _ASSOCIATION_NAMES)

#: The DDI-CDI 1.0 tables.
TABLES = Tables("cdi", _CLASSES, _ENTITIES, ASSOCIATION_TYPES)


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
    """Stream a DDI-CDI 1.0 file as IR chunks.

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
        ValueError: If an object with an identifier is of no CDI class; if a
            kept object has an association with no relationship type in the
            spec, a reference that names the Dataset node's identity, or a
            ``ddiReference`` that lacks one of its three parts; if a
            ``ddiIdentifier`` lacks one of its parts; or if ``resolve`` is
            ``fail`` and a reference cannot be resolved exactly.
    """
    yield from read(
        TABLES,
        path,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        recover=recover,
        huge_tree=huge_tree,
        resolve=resolve,
        report=report,
        memory_limit=memory_limit,
    )


def read(
    tables: Tables,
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
    """Stream a DDI-CDI file as IR chunks, with the tables of its version.

    :func:`chunks` reads DDI-CDI 1.0 with :data:`TABLES`, and
    :func:`ddigraph.ir.cdi11.chunks` reads 1.1 with its own; the other
    arguments and the errors are those of :func:`chunks`.
    """
    with Stream(
        path,
        tables.flavor,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        resolve=resolve,
        report=report,
        memory_limit=memory_limit,
    ) as stream:
        claims = _claims(tables, stream, path, dataset_id, recover=recover, huge_tree=huge_tree)
        yield from stream.run(claims)


def _claims(
    tables: Tables,
    stream: Stream,
    path: Path,
    dataset_id: str,
    *,
    recover: bool,
    huge_tree: bool,
) -> Iterator[Claim]:
    """Read the file into ``stream``, one object at a time, and yield the claims."""
    with path.open("rb") as xml_file:
        context = secure_iterparse(
            xml_file, events=("start", "end"), recover=recover, huge_tree=huge_tree
        )
        try:
            for event, elem in checked_events(context, path, huge_tree=huge_tree):
                if event == "start" or not _is_object(elem):
                    continue
                parent = elem.getparent()
                _read(tables, stream, path, elem, dataset_id)
                elem.clear()
                if parent is not None:
                    while elem.getprevious() is not None:
                        del parent[0]
                yield from stream.take()
            if recover:
                log_recovered_errors(context, dataset_id)
        finally:
            close_iterparse_context(context)


def _read(
    tables: Tables, stream: Stream, path: Path, elem: etree._Element, dataset_id: str
) -> None:
    """Write an object and hold its associations.

    An error in an association is raised once the file is read, and only if
    the object is kept: a dropped object's associations are not read.

    Raises:
        ValueError: If the object has an identifier but no CDI class, or its
            DDI identifier lacks one of its parts.
    """
    identity = _identity(elem, dataset_id, path)
    if identity is None:
        return
    tag = strip_namespace(elem.tag)
    label = tables.label(tag)
    if label is None:
        raise ValueError(
            f"{path}:{elem.sourceline}: <{tag}> is not a DDI-CDI class "
            "the mapping spec has a label for"
        )
    properties = _properties(elem, identity, label)
    properties.update(tables.classes[tag][1] if tag in tables.classes else {"entity_type": tag})
    key, proc = stream.claim(label, identity, properties, elem.sourceline)
    positions: dict[str, int] = {}
    for child in elem:
        if not isinstance(child.tag, str) or "_" not in strip_namespace(child.tag):
            continue
        association = strip_namespace(child.tag)
        rel_type = tables.associations.get(association, "")
        if rel_type not in tables.types:
            stream.fail(
                proc,
                f"{path}:{child.sourceline}: <{association}> is an association "
                "the mapping spec has no relationship type for",
            )
            return
        try:
            target = _target(child, dataset_id, path)
        except ValueError as error:
            stream.fail(proc, str(error))
            return
        if target is None:
            continue
        position = None
        if rel_type in _ORDERED:
            position = positions.get(rel_type, 0)
            positions[rel_type] = position + 1
        valid_type = get_child_text(child, "validType") or ""
        stub = tables.label(valid_type) or tables.label(association.rsplit("_", 1)[-1]) or GENERIC
        stream.hold(
            proc,
            KEPT,
            rel_type=rel_type,
            start=key,
            start_label=label,
            ordinal=position,
            target=target,
            label=stub,
            line=child.sourceline,
            tag=association,
        )


def _is_object(elem: etree._Element) -> bool:
    """Return whether an element is an object: no container, inside containers only."""
    if strip_namespace(elem.tag) in CONTAINERS:
        return False
    return all(strip_namespace(ancestor.tag) in CONTAINERS for ancestor in elem.iterancestors())


def _label(tag: str) -> str | None:
    """Return the label of a DDI-CDI 1.0 class, or None for a tag that is no class.

    The emission audit (``scripts/xsd_coverage.py``) calls it.
    """
    return TABLES.label(tag)


def _child(elem: etree._Element | None, name: str) -> etree._Element | None:
    """Return the first child of ``elem`` with the local name ``name``."""
    if elem is None:
        return None
    for child in elem:
        if isinstance(child.tag, str) and strip_namespace(child.tag) == name:
            return child
    return None


def _ddi_urn(elem: etree._Element | None, path: Path) -> urn.Urn | None:
    """Read an ``InternationalRegistrationDataIdentifier`` as a URN; None when absent.

    Raises:
        ValueError: If the element lacks one of its three parts.
    """
    if elem is None:
        return None
    names = ("registrationAuthorityIdentifier", "dataIdentifier", "versionIdentifier")
    agency, id_, version = (get_child_text(elem, name) for name in names)
    if not (agency and id_ and version):
        raise ValueError(
            f"{path}:{elem.sourceline}: <{strip_namespace(elem.tag)}> needs a "
            "registrationAuthorityIdentifier, a dataIdentifier and a versionIdentifier"
        )
    return urn.Urn(agency, id_, version)


def _string_value(elem: etree._Element | None) -> str | None:
    """Read the earlier dialect's ``Identifier``: its ``StringValue``, or its own text."""
    return get_child_text(elem, "StringValue") or get_text(elem)


def _identity(elem: etree._Element, dataset_id: str, path: Path) -> urn.Identity | None:
    """Return an object's identity, or None when it has no identifier."""
    identifier = _child(elem, "identifier")
    found = _ddi_urn(_child(identifier, "ddiIdentifier"), path)
    if found is not None:
        return found
    value = get_child_text(_child(identifier, "nonDdiIdentifier"), "value")
    value = value or get_child_text(identifier, "uri")
    value = value or _string_value(_child(elem, "Identifier"))
    return urn.Scoped(dataset_id, value) if value else None


def _target(association: etree._Element, dataset_id: str, path: Path) -> urn.Identity | None:
    """Return the identity an association refers to, or None when it names none."""
    reference = _child(association, "ddiReference")
    if reference is not None:
        return _ddi_urn(reference, path)
    value = _string_value(_child(association, "Identifier"))
    return urn.Scoped(dataset_id, value) if value else None


def _international(elem: etree._Element | None) -> Text | None:
    """Read an ``InternationalString``: its first ``languageSpecificString``, with its language."""
    string = _child(elem, "languageSpecificString")
    content = get_child_text(string, "content")
    return Text(content, language_tag(get_child_text(string, "language"))) if content else None


def _plain(elem: etree._Element, name: str) -> Text | None:
    """Read the earlier dialect's text child ``name``, with its ``xml:lang``."""
    child = _child(elem, name)
    text = get_text(child)
    return Text(text, _language(child)) if child is not None and text else None


def _properties(elem: etree._Element, identity: urn.Identity, label: str) -> dict[str, Value]:
    """Return the properties the spec owns for an object's node."""
    found: dict[str, Value | None] = {}
    if isinstance(identity, urn.Urn):
        agency, id_, version = identity.agency, identity.id, identity.version
        found.update(ddi_id=id_, agency=agency, version=version)
        found["urn"] = f"urn:ddi:{agency}:{id_}:{version}"
    elif isinstance(identity, urn.Scoped):
        found.update(ddi_id=identity.local_id, dataset_id=identity.dataset)
    name = get_child_text(_child(elem, "name"), "name") or get_child_text(elem, "ObjectName")
    # A name names the object, whatever language it is in.
    found["name"] = Text(name, None) if name else None
    found["label"] = _international(_child(elem, "displayLabel")) or _plain(elem, "LabelForDisplay")
    found["description"] = _international(_child(elem, "description")) or _plain(
        elem, "Description"
    )
    if label == "CDICode":
        found["value"] = get_child_text(elem, "Notation", "value")
    elif strip_namespace(elem.tag) == "Notation":
        # The XSD dialect's Code uses a Notation object, which holds the value.
        found["value"] = get_child_text(_child(elem, "content"), "content")
    elif label == "CDIClassificationItem":
        found["code"] = get_child_text(elem, "Notation", "value")
    return {name: value for name, value in found.items() if value is not None}


__all__ = ["ASSOCIATION_TYPES", "TABLES", "Tables", "association_types", "chunks", "read"]
