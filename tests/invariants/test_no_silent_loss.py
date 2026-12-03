"""No silent loss.

Every concrete identifiable element in a file becomes a node or a reported
conflict, and every reference an edge or a stub, so
``references == resolved + sum(unresolved)``.

The concrete identifiable elements are those the XSD audit counts
(``scripts/xsd_coverage.py``, the emission scope), plus any Codebook element
with an ``ID`` but the root, which the Dataset node stands for: the frontend
reads some tags the 2.6 XSD lacks. A DDI-L one
must have an identity (Agency, ID and Version, or a URN), and a DDI-CDI one
is an object with an identifier. An element nested in one dropped as a
conflict goes with it. Elements are matched to nodes by line, and Codebook
elements with an ``ID`` by key too. Every reference is counted once, so
``references == resolved + sum(unresolved)``: a resolved one is an edge to a
real node, an unresolved one an edge to a stub, unless it names a node of a
label its type cannot end at (``wrong_label``), which gives no edge. A DDI-L
reference is a ``*Reference`` element, and a DDI-CDI one an association that
names its target. A Codebook file also links nodes by containment, so only
its references by ID are counted from the file: each ID a group's ``IDREFS``
attribute or a reference in the group names, and each variable's
``location/@fileid``. Each must be an edge, unless it is ``wrong_label``.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Container
from pathlib import Path

import pytest
from corpus import PROFILES, Document, documents, fixtures, flavor_of, read, written
from hypothesis import given, settings
from lxml import etree

from ddigraph import urn
from ddigraph.ir.model import Node, ParseReport

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import xsd_coverage  # noqa: E402

_CODEBOOK = frozenset(name.lower() for name in xsd_coverage._emission_targets("ddi_c"))
_LIFECYCLE = frozenset(xsd_coverage._emission_targets("ddi_l"))
_CDI_CONTAINERS = frozenset({"Wrapper", "DDICDIModels"})
#: A Codebook group's tag -> the label of what it groups, its ``IDREFS`` attribute, and the
#: tags of the elements in it whose ``IDREF`` names one more.
_GROUPS = {
    "vargrp": ("Variable", "var", ("varref",)),
    "catgrygrp": ("Category", "catgry", ("catgryref", "categoryref")),
}
_ASSOCIATION = re.compile(r"[A-Z]\w*_\w+_[A-Z]\w*")


def _local(elem: etree._Element) -> str:
    return str(etree.QName(elem).localname)


def _children(elem: etree._Element) -> dict[str, str]:
    """Return each child element's local name and stripped text."""
    return {_local(child): (child.text or "").strip() for child in elem.iterchildren(etree.Element)}


def _is_lifecycle_reference(elem: etree._Element) -> bool:
    return _local(elem).endswith("Reference") and "TypeOfObject" in _children(elem)


def _identifiable(elem: etree._Element, flavor: str) -> bool:
    """Return whether an element is a concrete identifiable one of its flavor."""
    if flavor == "codebook":
        with_id = elem.get("ID") is not None and elem.getparent() is not None
        return with_id or _local(elem).lower() in _CODEBOOK
    children = _children(elem)
    if flavor == "lifecycle":
        has_identity = all(children.get(name) for name in ("Agency", "ID", "Version"))
        has_identity = has_identity or children.get("URN", "").lower().startswith("urn:ddi:")
        return (
            _local(elem) in _LIFECYCLE
            and has_identity
            and not any(map(_is_lifecycle_reference, elem.iterancestors()))
        )
    is_object = _local(elem) not in _CDI_CONTAINERS and all(
        _local(ancestor) in _CDI_CONTAINERS for ancestor in elem.iterancestors()
    )
    return is_object and bool(children.keys() & {"identifier", "Identifier"})


def _references(root: etree._Element, flavor: str) -> int:
    """Count the references a DDI-L or DDI-CDI file makes."""
    if flavor == "lifecycle":
        return sum(map(_is_lifecycle_reference, root.iter(etree.Element)))
    return sum(
        1
        for elem in root.iter(etree.Element)
        if _ASSOCIATION.fullmatch(_local(elem))
        and _children(elem).keys() & {"ddiReference", "Identifier"}
    )


def _codebook_references(
    root: etree._Element, dataset_id: str, dropped: Container[int | None]
) -> Counter[tuple[str, str, str]]:
    """Count a Codebook file's references by ID, as (type, end key, end label).

    An element dropped as a conflict, or inside one, makes none.
    """
    found: Counter[tuple[str, str, str]] = Counter()
    for elem in root.iter(etree.Element):
        if any(e.sourceline in dropped for e in (elem, *elem.iterancestors())):
            continue
        tag = _local(elem).lower()
        if tag in _GROUPS:
            label, attribute, tags = _GROUPS[tag]
            ids = (elem.get(attribute) or "").split()
            ids += [
                ref.get("IDREF", "")
                for ref in elem.iter(etree.Element)
                if _local(ref).lower() in tags
            ]
            found.update(("GROUPS", urn.key(urn.Scoped(dataset_id, i)), label) for i in ids if i)
        elif tag == "var":
            for location in elem.iterchildren(etree.Element):
                fileid = location.get("fileid") if _local(location) == "location" else None
                if fileid:
                    found[("IN_FILE", urn.key(urn.Scoped(dataset_id, fileid)), "DataFile")] += 1
    return found


def _check(path: Path, flavor: str) -> None:
    chunks, report = read(path)
    nodes = [node for chunk in chunks for node in chunk.nodes]
    real = {node.key: node for node in nodes if node.unresolved is None and node.label != "Dataset"}
    stubs = {node.key for node in nodes if node.unresolved is not None}
    _check_elements(path, flavor, real, report)

    edges = [rel for chunk in chunks for rel in chunk.relationships if rel.resolution is not None]
    unresolved = dict(report.unresolved)
    wrong_label = unresolved.pop("wrong_label", 0)
    assert report.references == report.resolved + sum(unresolved.values()) + wrong_label
    assert sum(edge.end in real for edge in edges) == report.resolved
    assert sum(edge.end in stubs for edge in edges) == sum(unresolved.values())
    assert stubs <= {edge.end for edge in edges}, "a stub no reference ends at"
    root = etree.parse(str(path)).getroot()
    if flavor != "codebook":
        assert _references(root, flavor) == report.references
        return
    dropped = {conflict.dropped.line for conflict in report.conflicts if conflict.dropped}
    wanted: Counter[tuple[str, str]] = Counter()
    for (type_, end, label), count in _codebook_references(root, path.stem, dropped).items():
        if end not in real or real[end].label == label:  # else wrong_label, with no edge
            wanted[(type_, end)] += count
    made = Counter((edge.type, edge.end) for edge in edges)
    assert wanted <= made, wanted - made


def _check_elements(path: Path, flavor: str, real: dict[str, Node], report: ParseReport) -> None:
    root = etree.parse(str(path)).getroot()
    dropped = Counter(conflict.dropped.line for conflict in report.conflicts if conflict.dropped)
    lines: Counter[int | None] = Counter()
    for elem in root.iter(etree.Element):
        if not _identifiable(elem, flavor):
            continue
        ancestors = (a for a in elem.iterancestors() if _identifiable(a, flavor))
        if any(ancestor.sourceline in dropped for ancestor in ancestors):
            continue  # it went with the element dropped as a conflict
        lines[elem.sourceline] += 1
        local_id = elem.get("ID")
        if flavor == "codebook" and local_id is not None:
            key = urn.key(urn.Scoped(path.stem, local_id))
            assert key in real or key in {c.key for c in report.conflicts}, local_id

    found = Counter(node.provenance.line for node in real.values() if node.provenance) + dropped
    if flavor == "codebook":  # it reads more tags than the XSD has
        assert lines <= found, lines - found
    else:
        assert lines == found


@fixtures
def test_nothing_in_a_fixture_is_lost(path: Path) -> None:
    _check(path, flavor_of(path))


_TWO_LOCATIONS = (
    '<codeBook xmlns="ddi:codebook:2_6"><fileDscr ID="f1"/><fileDscr ID="f2"/><dataDscr>'
    '<var ID="v1"><location fileid="f1"/><location fileid="f2"/></var></dataDscr></codeBook>'
)


def test_every_location_of_a_variable_is_a_reference() -> None:
    with written(_TWO_LOCATIONS) as [path]:
        _check(path, "codebook")


#: Codebook elements with an ID whose tag has no label of its own: GLOBALS gives every one.
_IDS_ON_OTHER_TAGS = (
    '<codeBook xmlns="ddi:codebook:2_6" ID="cb"><notes ID="n0">Top note</notes><stdyDscr ID="s">'
    '<stdyInfo><abstract ID="abs1">An abstract</abstract>'
    '<subject><keyword ID="kw1">health</keyword></subject></stdyInfo></stdyDscr><dataDscr>'
    '<var ID="v1"><labl ID="lab1">Age</labl><txt ID="txt1">In years</txt>'
    '<notes ID="n1">A note</notes></var></dataDscr></codeBook>'
)


def test_every_codebook_element_with_an_id_is_a_node() -> None:
    with written(_IDS_ON_OTHER_TAGS.replace("><", ">\n<")) as [path]:
        _check(path, "codebook")


@pytest.mark.parametrize(
    ("flavor", "text"),
    [
        (
            "codebook",
            '<codeBook xmlns="ddi:codebook:2_6"><dataDscr>'
            '<var ID="v"><catgry ID="c"/></var><var ID="v"><catgry ID="d"/></var>'
            "</dataDscr></codeBook>",
        ),
        (
            "cdi",
            '<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">'
            "<Concept><identifier><uri>k</uri></identifier></Concept>"
            "<Concept><identifier><uri>k</uri></identifier></Concept></Wrapper>",
        ),
    ],
)
def test_an_element_dropped_as_a_conflict_is_reported(flavor: str, text: str) -> None:
    lines = text.replace("><", ">\n<")  # one element a line, so lines tell them apart
    with written(lines) as [path]:
        _chunks, report = read(path)
        assert report.conflicts
        _check(path, flavor)


@PROFILES
def test_nothing_in_a_generated_document_is_lost(profile: settings) -> None:
    @profile
    @given(documents)
    def check(document: Document) -> None:
        with written(document.text) as [path]:
            _check(path, document.flavor)

    check()
