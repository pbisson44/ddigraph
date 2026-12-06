"""Tests for ``ddigraph.ir.lifecycle4``: an experimental DDI-L 4.0 ItemContainer as an IR stream.

The fixtures, in ``tests/fixtures/experimental/lifecycle4/``, are valid against
the bundled ``schemas/ddi-l4/lifecycle40.xsd``. Every stream is checked with
:func:`ir_checks.assert_conforms`. The tests then check what the frontend
decides (identities, nested nodes, edges, stubs and how each resolution mode
resolves), that detection never reads such a file, and that the lens laws hold.
With ``DOCS_NEO4J_URI`` set, the live tests run the Neo4j lens and the CLI's
load on that server and empty it first.
"""

from __future__ import annotations

import importlib
import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from ir_checks import assert_conforms
from lens_laws import assert_get_put, assert_isolation, assert_put_get
from lxml import etree

from ddigraph import cli, ir, urn
from ddigraph.conform import canonical
from ddigraph.ir import _rust, lifecycle, lifecycle4
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import GraphChunk, Node, ParseReport, Text
from ddigraph.lens import Lens
from ddigraph.lens.memory import MemoryLens
from ddigraph.schema._generated import model
from ddigraph.schema._generated.lifecycle4 import FRAGMENT_GENERATED_ENTITIES
from ddigraph.validation import validate

FIXTURES = Path(__file__).parent / "fixtures" / "experimental" / "lifecycle4"
SURVEY = FIXTURES / "survey.xml"
CONCEPTS = FIXTURES / "concepts.xml"
PATHS = sorted(FIXTURES.glob("*.xml"))

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
_USER, _, _PASSWORD = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")

#: An edge as the tests compare it: type, start, end (as identity text), ordinal, resolution.
type _Edge = tuple[str, str, str, int | None, str | None]


def _parse(path: Path, **options: Any) -> tuple[list[GraphChunk], ParseReport]:
    report = ParseReport()
    options.setdefault("dataset_id", path.stem)
    stream = ir.parse(path, flavor="lifecycle4", report=report, **options)
    return assert_conforms(stream, "lifecycle4", report), report


def _nodes(chunks: list[GraphChunk]) -> dict[str, Node]:
    """Return the nodes by their identity's text."""
    return {urn.text(node.identity): node for chunk in chunks for node in chunk.nodes}


def _edges(chunks: list[GraphChunk]) -> list[_Edge]:
    texts = {node.key: urn.text(node.identity) for chunk in chunks for node in chunk.nodes}
    return [
        (rel.type, texts[rel.start], texts[rel.end], rel.ordinal, rel.resolution)
        for chunk in chunks
        for rel in chunk.relationships
    ]


def _urn(id_: str, version: str = "1", agency: str = "example.org") -> str:
    return urn.text(urn.Urn(agency, id_, version))


def _write(tmp_path: Path, *items: str) -> Path:
    path = tmp_path / "items.xml"
    body = "".join(items)
    path.write_text(f'<ItemContainer xmlns="ddi:instance:4_0">{body}</ItemContainer>', "utf-8")
    return path


def _identification(id_: str) -> str:
    return (
        f"<URN>urn:ddi:example.org:{id_}:1</URN>"
        f"<Agency>example.org</Agency><ID>{id_}</ID><Version>1</Version>"
    )


# -- every fixture conforms, is valid and is never detected -------------------------------


@pytest.mark.parametrize("path", PATHS, ids=lambda path: path.name)
@pytest.mark.parametrize("resolve", ["exact", "latest-declared"])
def test_every_fixture_conforms(path: Path, resolve: str) -> None:
    chunks, _report = _parse(path, chunk_size=3, resolve=resolve)
    assert len(chunks) > 1


@pytest.mark.parametrize("path", PATHS, ids=lambda path: path.name)
def test_every_fixture_is_valid_against_the_bundled_schema(path: Path) -> None:
    result = validate(path, flavor="lifecycle4")
    assert (result.valid, result.issues) == (True, [])
    assert result.schema.name == "lifecycle40.xsd"


@pytest.mark.parametrize("path", PATHS, ids=lambda path: path.name)
def test_detection_refuses_every_fixture(path: Path) -> None:
    with pytest.raises(ValueError, match="ItemContainer"):
        detect_ddi_format(path)
    with pytest.raises(ValueError, match="ItemContainer"):
        list(ir.parse(path, dataset_id="d"))


@pytest.mark.parametrize("path", PATHS, ids=lambda path: path.name)
def test_the_stream_does_not_depend_on_the_chunk_size(path: Path) -> None:
    one, _ = _parse(path, chunk_size=1)
    many, _ = _parse(path, chunk_size=1000)
    assert canonical(one) == canonical(many)
    assert len(many) == 1


# -- what the survey gives ------------------------------------------------------------------


def test_each_item_and_each_nested_code_is_a_node_of_its_urn() -> None:
    chunks, report = _parse(SURVEY)
    nodes = _nodes(chunks)
    real = {text: node.label for text, node in nodes.items() if node.unresolved is None}
    assert real == {
        urn.text(urn.Scoped("survey", ":dataset")): "Dataset",
        _urn("inst-1"): "Instrument",
        _urn("seq-1"): "Sequence",
        _urn("qc-1"): "QuestionConstruct",
        _urn("st-1"): "StatementItem",
        _urn("q-1"): "QuestionItem",
        _urn("cl-1"): "CodeList",
        _urn("code-1"): "Code",
        _urn("code-2"): "Code",
        _urn("code-2a"): "Code",
        _urn("cat-1"): "Category",
        _urn("cat-2"): "Category",
        _urn("cs-1"): "CategoryScheme",
    }
    assert nodes[_urn("seq-1")].properties == {
        "ddi_id": "seq-1",
        "agency": "example.org",
        "version": "1",
        "urn": _urn("seq-1"),
        "name": Text("Main sequence", "en"),
        "label": Text("Séquence principale", "fr"),
        "construct_count": 3,
    }
    assert (report.references, report.resolved, report.conflicts) == (14, 11, [])


def test_text_keeps_its_language() -> None:
    nodes = _nodes(_parse(SURVEY)[0])
    category = nodes[_urn("cat-1")].properties
    assert (category["name"], category["label"], category["category_label"]) == (
        Text("Under 18", "en"),
        Text("Moins de 18 ans", "fr"),
        Text("Under 18", "en"),
    )
    assert nodes[_urn("q-1")].properties["label"] == Text("Âge", "fr-CA")


def test_each_reference_is_an_edge_and_nested_codes_are_contained_in_order() -> None:
    edges = _edges(_parse(SURVEY)[0])
    dataset = urn.text(urn.Scoped("survey", ":dataset"))
    assert sorted(edges, key=str) == sorted(
        [
            ("CONTAINS", _urn("cl-1"), _urn("code-1"), 0, None),
            ("CONTAINS", _urn("cl-1"), _urn("code-2"), 1, None),
            ("CONTAINS", _urn("code-2"), _urn("code-2a"), 0, None),
            ("HAS_ENTRY_POINT", dataset, _urn("inst-1"), None, "exact"),
            ("HAS_ENTRY_POINT", dataset, _urn("study-1"), None, "exact"),
            ("HAS_CONSTRUCT", _urn("inst-1"), _urn("seq-1"), 0, "exact"),
            ("HAS_CONSTRUCT", _urn("seq-1"), _urn("qc-1"), 0, "exact"),
            ("HAS_CONSTRUCT", _urn("seq-1"), _urn("qc-2"), 1, "exact"),
            ("HAS_CONSTRUCT", _urn("seq-1"), _urn("st-1"), 2, "exact"),
            ("REFERENCES_QUESTION", _urn("qc-1"), _urn("q-1"), None, "exact"),
            ("RESPONSEDOMAIN", _urn("q-1"), _urn("mcr-1"), None, "exact"),
            ("USES_CATEGORY_SCHEME", _urn("cl-1"), _urn("cs-1"), None, "exact"),
            ("HAS_CATEGORY", _urn("code-1"), _urn("cat-1"), 0, "exact"),
            ("HAS_CATEGORY", _urn("code-2"), _urn("cat-2"), 0, "exact"),
            ("HAS_CATEGORY", _urn("code-2a"), _urn("cat-1"), 0, "exact"),
            ("HAS_CATEGORY", _urn("cs-1"), _urn("cat-1"), 0, "exact"),
            ("HAS_CATEGORY", _urn("cs-1"), _urn("cat-2"), 1, "exact"),
        ],
        key=str,
    )


def test_a_reference_to_an_item_the_file_lacks_ends_at_a_stub_of_its_type_of_object() -> None:
    chunks, report = _parse(SURVEY)
    stubs = {text: (n.label, n.unresolved) for text, n in _nodes(chunks).items() if n.unresolved}
    assert stubs == {
        _urn("mcr-1"): ("ManagedCodeRepresentation", "not_in_file"),
        _urn("qc-2"): ("QuestionConstruct", "not_in_file"),
        # A TopLevelReference, which is an entry point all the same.
        _urn("study-1"): ("StudyUnit", "not_in_file"),
    }
    assert report.unresolved == {"not_in_file": 3}


# -- resolution -----------------------------------------------------------------------------


def test_exact_resolution_needs_the_version_named() -> None:
    chunks, report = _parse(CONCEPTS)
    stubs = {text: n.unresolved for text, n in _nodes(chunks).items() if n.unresolved}
    assert stubs == {
        _urn("k-1"): "version_not_in_file",
        _urn("k-0"): "not_in_file",
        _urn("k-1", "2", "other.org"): "not_in_file",
    }
    assert ("USES_CONCEPT", _urn("cat-9"), _urn("k-1"), None, "exact") in _edges(chunks)
    assert ("BROADER", _urn("k-1", "2"), _urn("k-0"), None, "exact") in _edges(chunks)
    assert (report.references, report.resolved) == (6, 2)
    assert report.unresolved == {"version_not_in_file": 2, "not_in_file": 2}


def test_latest_declared_takes_the_highest_version_of_the_same_agency_only() -> None:
    chunks, report = _parse(CONCEPTS, resolve="latest-declared")
    edges = _edges(chunks)
    assert ("USES_CONCEPT", _urn("cat-9"), _urn("k-1", "2"), None, "latest-declared") in edges
    # The scheme names version 1 and version 2 of k-1: one edge, to version 2.
    scheme = [edge for edge in edges if edge[1] == _urn("ks-1")]
    assert sorted(scheme) == [
        ("USES_CONCEPT", _urn("ks-1"), _urn("k-1", "2"), None, "exact"),
        ("USES_CONCEPT", _urn("ks-1"), _urn("k-1", "2", "other.org"), None, "exact"),
    ]
    stubs = {text: n.unresolved for text, n in _nodes(chunks).items() if n.unresolved}
    assert stubs == {_urn("k-0"): "not_in_file", _urn("k-1", "2", "other.org"): "not_in_file"}
    assert (report.references, report.resolved) == (6, 4)


@pytest.mark.parametrize("path", PATHS, ids=lambda path: path.name)
def test_resolve_fail_refuses_a_reference_the_file_cannot_resolve(path: Path) -> None:
    with pytest.raises(ValueError, match=r"which is not in the file \((version_)?not_in_file\)"):
        list(ir.parse(path, flavor="lifecycle4", dataset_id="d", resolve="fail"))


# -- the tables and what the frontend refuses ------------------------------------------------


def test_every_item_has_a_label_and_every_reference_a_type() -> None:
    assert {item.name for item in FRAGMENT_GENERATED_ENTITIES} < set(model.LABELS["lifecycle4"])
    types = {rel.type for rel in model.RELATIONSHIPS if rel.start == rel.end == ("lifecycle4",)}
    # A TopLevelReference is a HAS_ENTRY_POINT edge from the Dataset node, not a type of its own.
    assert set(lifecycle4.REFERENCE_TYPES.values()) - types == {"TOPLEVEL"}
    # Every other type comes from a 4.0 reference: CONTAINS nests, ELSE_IF orders branches.
    assert types - set(lifecycle4.REFERENCE_TYPES.values()) == {"CONTAINS", "ELSE_IF"}


def test_every_label_is_an_item_or_an_element_of_the_model() -> None:
    """A label is a 4.0 item, or an element a class of the model holds (a nested Code)."""
    pytest.importorskip("yaml")
    from ddigraph.mm.model import load_model

    slots = {name for cls in load_model("lifecycle4").classes.values() for name in cls.attributes}
    items = {item.name for item in FRAGMENT_GENERATED_ENTITIES}
    # Identifiable is the label of a stub whose TypeOfObject has no label.
    assert set(model.LABELS["lifecycle4"]) - items - slots == {lifecycle.UNKNOWN_TYPE}


@pytest.mark.parametrize(
    ("tag", "rel_type"),
    [
        ("ConceptReference", "USES_CONCEPT"),  # named as DDI-L 3 names it
        ("BroaderReference", "BROADER"),  # a 4.0 element: its tag without Reference
        ("CodedDataAsText", "CODEDDATAASTEXT"),  # a reference whose tag has no Reference
        ("DepositoryObjectReference_Versionable", "DEPOSITORYOBJECT"),
    ],
)
def test_a_reference_is_named_as_in_ddi_l_3(tag: str, rel_type: str) -> None:
    assert lifecycle4.REFERENCE_TYPES[tag] == rel_type


def test_a_reference_whose_tag_does_not_end_in_reference_is_an_edge(tmp_path: Path) -> None:
    layout = (
        f"<ProprietaryRecordLayout>{_identification('pl-1')}<CodedDataAsText>"
        f"{_identification('mtr-1')}<TypeOfObject>ManagedTextRepresentation</TypeOfObject>"
        "</CodedDataAsText></ProprietaryRecordLayout>"
    )
    chunks, _report = _parse(_write(tmp_path, layout))
    assert _edges(chunks) == [
        ("CODEDDATAASTEXT", _urn("pl-1"), _urn("mtr-1"), None, "exact"),
    ]
    assert _nodes(chunks)[_urn("mtr-1")].label == "ManagedTextRepresentation"


def _code(tag: str, attributes: str = "") -> str:
    """Return a Code of the Category cat-1 holding the Code code-1a, as the element ``tag``."""
    category = (
        f"<CategoryReference>{_identification('cat-1')}"
        "<TypeOfObject>Category</TypeOfObject></CategoryReference>"
    )
    nested = f"<Code>{_identification('code-1a')}</Code>"
    return f"<{tag}{attributes}>{_identification('code-1')}{category}{nested}</{tag}>"


_XSI = ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="CodeType"'

#: An item holding a copy of the Code code-1, by the copy's tag: 4.0 types a
#: CategoryValue's CodeReference as a CodeType, and a <Name>_IdentifiableType may be one.
_COPIES = {
    "CodeReference": (
        "VariableStatistics",
        f"<VariableStatistics>{_identification('vs-1')}<UnfilteredCategoryStatistics>"
        f"<VariableCategory><CategoryValue>{_code('CodeReference')}</CategoryValue>"
        "</VariableCategory></UnfilteredCategoryStatistics></VariableStatistics>",
    ),
    "RelatedToReference_IdentifiableType": (
        "OtherMaterial",
        f"<OtherMaterial>{_identification('om-1')}<Relationship>"
        f"{_code('RelatedToReference_IdentifiableType', _XSI)}</Relationship></OtherMaterial>",
    ),
}


@pytest.mark.parametrize(("label", "item"), _COPIES.values(), ids=_COPIES.keys())
def test_a_copy_of_an_object_is_not_read_into_the_item_that_holds_it(
    tmp_path: Path, label: str, item: str
) -> None:
    path = _write(tmp_path, item)
    assert validate(path, flavor="lifecycle4").valid
    chunks, _report = _parse(path)
    assert [node.label for chunk in chunks for node in chunk.nodes] == ["Dataset", label]
    assert _edges(chunks) == []


@pytest.mark.parametrize(("label", "item"), _COPIES.values(), ids=_COPIES.keys())
def test_a_copy_does_not_claim_the_key_of_the_object_it_copies(
    tmp_path: Path, label: str, item: str
) -> None:
    code_list = f"<CodeList>{_identification('cl-1')}{_code('Code')}</CodeList>"
    path = _write(tmp_path, item, code_list)
    assert validate(path, flavor="lifecycle4").valid
    chunks, report = _parse(path)
    assert report.conflicts == []
    assert sorted(edge[:3] for edge in _edges(chunks)) == [
        ("CONTAINS", _urn("cl-1"), _urn("code-1")),
        ("CONTAINS", _urn("code-1"), _urn("code-1a")),
        ("HAS_CATEGORY", _urn("code-1"), _urn("cat-1")),
    ]


@pytest.mark.parametrize(
    "copy",
    [
        "SupersedesLocationValue",
        "SupersedesPartialLocationValue",
        "PrecedesLocationValue",
        "PrecedesPartialLocationValue",
    ],
)
def test_a_location_value_a_location_value_supersedes_is_not_read_into_it(
    tmp_path: Path, copy: str
) -> None:
    """Each of these is a copy of a LocationValue, though its name does not end in Reference."""
    reference = (
        f"<ControlledVocabularyCodeListReference>{_identification('cl-9')}"
        "<TypeOfObject>CodeList</TypeOfObject></ControlledVocabularyCodeListReference>"
    )
    path = _write(
        tmp_path,
        f"<GeographicLocation>{_identification('gl-1')}<LocationValue>"
        f"{_identification('lv-1')}<{copy}>{_identification('lv-0')}"
        f"<DefiningCharacteristic><Characteristic>{reference}</Characteristic>"
        f"</DefiningCharacteristic></{copy}></LocationValue>"
        "</GeographicLocation>",
    )
    assert validate(path, flavor="lifecycle4").valid
    chunks, _report = _parse(path)
    assert [edge[:3] for edge in _edges(chunks)] == [
        ("CONTAINS", _urn("gl-1"), _urn("lv-1")),
    ]


def test_a_reference_element_without_an_identity_is_no_copy_and_is_read(tmp_path: Path) -> None:
    reference = (
        f"<VariableValueReference><VariableReference>{_identification('v-1')}"
        "<TypeOfObject>Variable</TypeOfObject></VariableReference></VariableValueReference>"
    )
    record = f"<LogicalRecord>{_identification('lr-1')}{reference}</LogicalRecord>"
    item = f"<DataRelationship>{_identification('dr-1')}{record}</DataRelationship>"
    path = _write(tmp_path, item)
    assert validate(path, flavor="lifecycle4").valid
    chunks, _report = _parse(path)
    assert [edge[:3] for edge in _edges(chunks)] == [
        ("CONTAINS", _urn("dr-1"), _urn("lr-1")),
        ("REFERENCES_VARIABLE", _urn("lr-1"), _urn("v-1")),
    ]


def test_an_else_if_branch_is_an_ordered_else_if_edge(tmp_path: Path) -> None:
    def then(id_: str) -> str:
        reference = f"{_identification(id_)}<TypeOfObject>Sequence</TypeOfObject>"
        return f"<ThenConstructReference>{reference}</ThenConstructReference>"

    branches = "".join(f"<ElseIf>{then(id_)}</ElseIf>" for id_ in ("s-2", "s-3"))
    construct = f"<IfThenElse>{_identification('if-1')}{then('s-1')}{branches}</IfThenElse>"
    chunks, _report = _parse(_write(tmp_path, construct))
    assert sorted(edge[:4] for edge in _edges(chunks)) == [
        ("ELSE_IF", _urn("if-1"), _urn("s-2"), 0),
        ("ELSE_IF", _urn("if-1"), _urn("s-3"), 1),
        ("THEN", _urn("if-1"), _urn("s-1"), None),
    ]


def test_a_property_the_4_0_spec_does_not_own_is_not_read(tmp_path: Path) -> None:
    """A Code with a DDI-L 3 text Value: DDI-L 3 counts it, and a 4.0 CodeList owns no count."""
    code = f"<Code>{_identification('c-1')}<Value>1</Value></Code>"
    path = _write(tmp_path, f"<CodeList>{_identification('cl-1')}{code}</CodeList>")
    chunks, _report = _parse(path)
    assert "code_count" not in _nodes(chunks)[_urn("cl-1")].properties
    assert MemoryLens().write(chunks, dataset_id="items").nodes == 3


def test_a_grid_is_coded_when_one_of_its_dimensions_has_a_code_list(tmp_path: Path) -> None:
    """As the lifecycle4 page says: in 4.0 only a grid dimension holds a CodeDomain."""
    xsi = 'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
    grids = (
        f"<QuestionGrid>{_identification('qg-1')}"
        "<GridDimension><CodeDomain/><Rank>1</Rank></GridDimension>"
        f'<ResponseDomain {xsi} xsi:type="NumericDomainType"/></QuestionGrid>'
        f"<QuestionGrid>{_identification('qg-2')}<GridDimension><Rank>1</Rank></GridDimension>"
        f'<ResponseDomain {xsi} xsi:type="CodeDomainType"/></QuestionGrid>'
    )
    nodes = _nodes(_parse(_write(tmp_path, grids))[0])
    assert nodes[_urn("qg-1")].properties["response_type"] == "code"
    assert "response_type" not in nodes[_urn("qg-2")].properties


def test_an_item_only_ddi_l_4_has_is_a_node() -> None:
    chunks, _report = _parse(CONCEPTS)
    population = _nodes(chunks)[_urn("pop-1")]
    assert (population.label, population.properties["name"]) == (
        "Population",
        Text("Residents", "en"),
    )
    assert "Population" not in model.LABELS["lifecycle"]
    edge = ("DEFINED_BY_CONCEPT", _urn("pop-1"), _urn("k-1", "2"), None, "exact")
    assert edge in _edges(chunks)


# A 4.0 item is a child of the ItemContainer, never in a DDI-L 3 Fragment.
@pytest.mark.parametrize("tag", ["Gadget", "Fragment"])
def test_an_element_the_spec_has_no_label_for_stops_the_parse(tmp_path: Path, tag: str) -> None:
    category = f"<Category>{_identification('c-1')}</Category>"
    path = _write(tmp_path, f"<{tag}>{_identification('g-1')}{category}</{tag}>")
    with pytest.raises(ValueError, match=rf"<{tag}> is not a DDI-L element the mapping spec"):
        _parse(path)


def test_an_item_without_an_identity_stops_the_parse(tmp_path: Path) -> None:
    path = _write(tmp_path, "<Category><Label xml:lang='en'>x</Label></Category>")
    with pytest.raises(ValueError, match=r"<Category> has no Agency, ID and Version"):
        _parse(path)


def test_a_root_other_than_item_container_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "fragment.xml"
    path.write_text('<FragmentInstance xmlns="ddi:instance:3_3"/>', encoding="utf-8")
    with pytest.raises(ValueError, match=r"root element is <FragmentInstance>"):
        _parse(path)


def test_each_item_is_freed_once_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """As a DDI-L 3 fragment is, so memory does not grow with the items a file holds."""
    monkeypatch.setattr(_rust, "available", lambda: False)  # the lxml frontend reads it
    held: list[int] = []  # the elements still before each item as it is read
    read = lifecycle._read

    def reading(stream: Any, path: Path, content: etree._Element, *args: Any) -> None:
        held.append(len(list(content.itersiblings(preceding=True))))
        read(stream, path, content, *args)

    monkeypatch.setattr(lifecycle, "_read", reading)
    _parse(SURVEY)

    assert (len(held), max(held)) == (9, 1)


# -- the lens laws ---------------------------------------------------------------------------

#: Each in-memory lens: the extra it needs (None for none), its module and its class.
_LENSES = {
    "memory": (None, "ddigraph.lens.memory", "MemoryLens"),
    "rdf": ("rdflib", "ddigraph.lens.rdf", "RDFLens"),
    "networkx": ("networkx", "ddigraph.lens.networkx", "NetworkXLens"),
    "pandas": ("pandas", "ddigraph.lens.pandas", "PandasLens"),
    "oxigraph": ("pyoxigraph", "ddigraph.lens.oxigraph", "OxigraphLens"),
}


def _make(name: str) -> Lens:
    """Return a new, empty lens, or skip when its extra is not installed."""
    extra, module, cls = _LENSES[name]
    if extra is not None:
        pytest.importorskip(extra)
    lens: Lens = getattr(importlib.import_module(module), cls)()
    return lens


def _stream(path: Path, dataset_id: str) -> list[GraphChunk]:
    return list(ir.parse(path, flavor="lifecycle4", dataset_id=dataset_id, chunk_size=2))


@pytest.mark.parametrize("name", _LENSES)
@pytest.mark.parametrize("path", PATHS, ids=lambda path: path.name)
def test_put_get_and_get_put_hold(name: str, path: Path) -> None:
    lens = _make(name)
    assert_put_get(lens, _stream(path, path.stem), path.stem)
    assert_get_put(lens, path.stem)


@pytest.mark.parametrize("name", _LENSES)
def test_isolation_keeps_the_items_two_datasets_share(name: str) -> None:
    first, second = _stream(SURVEY, "first"), _stream(SURVEY, "second")
    assert_isolation(_make(name), ("first", first), ("second", second))


# DDI-L 3.3 and 4.0 name one record layout apart: a RecordLayout, which both flavors label,
# and a ProprietaryRecordLayout, which only 4.0 has. A 3.3 and a 4.0 Concept share a label.
_LAYOUT_3 = (
    '<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3"'
    ' xmlns:c="ddi:conceptualcomponent:3_3"'
    ' xmlns:pr="ddi:physicaldataproduct_proprietary:3_3"><Fragment><pr:RecordLayout>'
    "<r:URN>urn:ddi:example.org:rl-1:1</r:URN><r:Agency>example.org</r:Agency>"
    "<r:ID>rl-1</r:ID><r:Version>1</r:Version></pr:RecordLayout></Fragment><Fragment>"
    "<c:Concept><r:URN>urn:ddi:example.org:k-1:1</r:URN><r:Agency>example.org</r:Agency>"
    "<r:ID>k-1</r:ID><r:Version>1</r:Version></c:Concept></Fragment></FragmentInstance>"
)
_LAYOUT_4 = (
    f"<ProprietaryRecordLayout>{_identification('rl-1')}</ProprietaryRecordLayout>"
    f"<Concept>{_identification('k-1')}</Concept>"
)


def _versions(tmp_path: Path) -> dict[str, Path]:
    """Return the 3.3 and the 4.0 file of one record layout and one concept, by flavor."""
    three = tmp_path / "three.xml"
    three.write_text(_LAYOUT_3, "utf-8")
    return {"lifecycle": three, "lifecycle4": _write(tmp_path, _LAYOUT_4)}


def _assert_a_node_keeps_its_label_in_each_flavor(
    lens: Lens, paths: dict[str, Path], first: str, second: str, *, dry_run_refused: bool = True
) -> None:
    """Write two flavors' datasets of one node with two labels: the second write is refused.

    So is its dry run, but for Neo4j's, which reads no stored label.
    """
    stream = list(ir.parse(paths[first], flavor=first, dataset_id="first"))
    lens.write(stream, dataset_id="first")
    held = canonical(stream)
    refused = list(ir.parse(paths[second], flavor=second, dataset_id="second", chunk_size=1))
    if dry_run_refused:
        with pytest.raises(ValueError, match=f"a {first} dataset holds the node too"):
            lens.write(refused, dataset_id="second", dry_run=True)
    else:
        nodes = sum(len(chunk.nodes) for chunk in refused)
        assert lens.write(refused, dataset_id="second", dry_run=True).nodes == nodes
    with pytest.raises(ValueError, match=f"a {first} dataset holds the node too"):
        lens.write(refused, dataset_id="second")
    assert canonical(lens.read(dataset_id="first")) == held
    lens.purge("second")
    assert canonical(lens.read(dataset_id="first")) == held


@pytest.mark.parametrize("name", _LENSES)
@pytest.mark.parametrize("first", ["lifecycle", "lifecycle4"])
def test_a_node_keeps_one_label_for_a_ddi_l_3_and_a_4_0_dataset(
    tmp_path: Path, name: str, first: str
) -> None:
    second = "lifecycle4" if first == "lifecycle" else "lifecycle"
    _assert_a_node_keeps_its_label_in_each_flavor(_make(name), _versions(tmp_path), first, second)


@pytest.mark.parametrize("name", _LENSES)
def test_a_node_a_ddi_l_3_and_a_4_0_dataset_label_alike_reads_back_in_each(
    tmp_path: Path, name: str
) -> None:
    item = f"<Concept>{_identification('k-1')}</Concept>"
    paths = {"lifecycle": _versions(tmp_path)["lifecycle"], "lifecycle4": _write(tmp_path, item)}
    lens = _make(name)
    for flavor, path in paths.items():
        lens.write(ir.parse(path, flavor=flavor, dataset_id=flavor), dataset_id=flavor)
    for flavor in paths:
        concept = _nodes(list(lens.read(dataset_id=flavor)))[_urn("k-1")]
        assert concept.label == "Concept"
        assert concept.provenance is not None and concept.provenance.flavor == flavor


# -- live: the Neo4j lens and the CLI -------------------------------------------------------


@pytest.fixture(scope="module")
def driver() -> Iterator[Any]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with only the lens's schema."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to run the Neo4j lens on a live server")
    from neo4j import GraphDatabase

    with GraphDatabase.driver(_LIVE_URI, auth=(_USER, _PASSWORD)) as driver:
        driver.execute_query("MATCH (n) DETACH DELETE n")
        for record in driver.execute_query("SHOW CONSTRAINTS YIELD name").records:
            driver.execute_query(f"DROP CONSTRAINT `{record['name'].replace('`', '``')}`")
        shown = driver.execute_query("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP'")
        for record in shown.records:
            driver.execute_query(f"DROP INDEX `{record['name'].replace('`', '``')}`")
        for statement in model.DDL:
            driver.execute_query(statement)
        driver.execute_query("CALL db.awaitIndexes(300)")
        yield driver


@pytest.fixture
def neo4j_lens(driver: Any) -> Lens:
    """A Neo4j lens over an empty database."""
    from ddigraph.lens.neo4j import Neo4jLens

    driver.execute_query("MATCH (n) DETACH DELETE n")
    return Neo4jLens(driver)


@pytest.mark.live
@pytest.mark.parametrize("path", PATHS, ids=lambda path: path.name)
def test_the_neo4j_lens_keeps_the_laws(neo4j_lens: Lens, path: Path) -> None:
    assert_put_get(neo4j_lens, _stream(path, path.stem), path.stem)
    assert_get_put(neo4j_lens, path.stem)


@pytest.mark.live
def test_the_neo4j_lens_keeps_isolation(neo4j_lens: Lens) -> None:
    first, second = _stream(SURVEY, "first"), _stream(SURVEY, "second")
    assert_isolation(neo4j_lens, ("first", first), ("second", second))


@pytest.mark.live
@pytest.mark.parametrize("first", ["lifecycle", "lifecycle4"])
def test_the_neo4j_lens_keeps_one_label_for_a_ddi_l_3_and_a_4_0_dataset(
    neo4j_lens: Lens, tmp_path: Path, first: str
) -> None:
    second = "lifecycle4" if first == "lifecycle" else "lifecycle"
    _assert_a_node_keeps_its_label_in_each_flavor(
        neo4j_lens, _versions(tmp_path), first, second, dry_run_refused=False
    )


@pytest.mark.live
def test_the_cli_loads_a_file_it_is_told_is_lifecycle4(
    driver: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    from ddigraph.lens.neo4j import Neo4jLens

    driver.execute_query("MATCH (n) DETACH DELETE n")
    assert _LIVE_URI is not None
    connection = ["--neo4j-uri", _LIVE_URI, "--neo4j-user", _USER, "--neo4j-password", _PASSWORD]

    cli.main(["load", "--format", "lifecycle4", str(SURVEY), "--json", *connection])

    loaded = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (loaded["flavor"], loaded["dataset_id"], loaded["stubs"]) == ("lifecycle4", "survey", 3)
    stored = canonical(Neo4jLens(driver).read(dataset_id="survey"))
    assert stored == canonical(_stream(SURVEY, "survey"))


def test_the_cli_validates_a_file_it_is_told_is_lifecycle4(
    capsys: pytest.CaptureFixture[str],
) -> None:
    cli.main(["validate", "--flavor", "lifecycle4", str(SURVEY)])
    out = capsys.readouterr().out
    assert "Flavor: lifecycle4" in out and "Result: valid" in out
