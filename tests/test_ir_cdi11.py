"""Tests for ``ddigraph.ir.cdi11``: a DDI-CDI 1.1 (beta) file as an IR stream.

DDI-CDI 1.1 keeps the 1.0 namespace, so a file is read as one only with
``flavor="cdi11"``. The frontend shares :func:`ddigraph.ir.cdi.read` with
1.0, so ``tests/test_ir_cdi.py`` covers the reading rules; these tests check
the 1.1 tables and labels, the two fixtures in
``tests/fixtures/experimental/cdi11/``, and that every lens keeps its laws
over them.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from ir_checks import assert_conforms
from lens_laws import assert_get_put, assert_isolation, assert_put_get
from lxml import etree

from ddigraph import ir, urn
from ddigraph.conform import canonical
from ddigraph.ir import cdi, cdi11
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import GraphChunk, Node, ParseReport, Text
from ddigraph.lens import Lens
from ddigraph.lens.memory import MemoryLens
from ddigraph.mm import load_spec
from ddigraph.rdf import vocabulary
from ddigraph.schema._generated import model
from ddigraph.schema._generated.cdi import CDI_GENERATED_ENTITIES as CDI10_ENTITIES
from ddigraph.schema._generated.cdi11 import CDI_GENERATED_ASSOCIATIONS, CDI_GENERATED_ENTITIES
from ddigraph.validation import validate

FIXTURES = Path(__file__).parent / "fixtures" / "experimental" / "cdi11"
FILES = sorted(FIXTURES.glob("*.xml"))
RECORDS = FIXTURES / "cdi11_records.xml"
SCOPED = FIXTURES / "cdi11_scoped.xml"
NAMESPACE = "http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/"

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

#: An edge as the tests compare it: type, start, end (as identity text), ordinal.
type _Edge = tuple[str, str, str, int | None]


def _parse(path: Path, **options: object) -> tuple[list[GraphChunk], ParseReport]:
    report = ParseReport()
    stream = ir.parse(path, flavor="cdi11", report=report, **options)  # type: ignore[arg-type]
    return assert_conforms(stream, "cdi11", report), report


def _nodes(chunks: list[GraphChunk]) -> dict[str, Node]:
    """Return the nodes by their identity's text."""
    return {urn.text(node.identity): node for chunk in chunks for node in chunk.nodes}


def _edges(chunks: list[GraphChunk]) -> set[_Edge]:
    texts = {node.key: urn.text(node.identity) for chunk in chunks for node in chunk.nodes}
    return {
        (rel.type, texts[rel.start], texts[rel.end], rel.ordinal)
        for chunk in chunks
        for rel in chunk.relationships
    }


def _urn(id_: str, version: str = "1") -> str:
    return urn.text(urn.Urn("example.org", id_, version))


def _scoped(local_id: str) -> str:
    return urn.text(urn.Scoped("cdi11_scoped", local_id))


# -- the tables ---------------------------------------------------------------------------


def test_a_class_1_1_keeps_keeps_its_1_0_label() -> None:
    """1.1 drops two labelled classes; the two that take their places get labels of their own."""
    kept = {tag: entry for tag, entry in cdi._CLASSES.items() if tag in CDI_GENERATED_ENTITIES}
    assert set(cdi._CLASSES) - set(kept) == {"DataStore", "PhysicalRecordSegment"}
    assert cdi11._CLASSES == {
        **kept,
        "LogicalRecordRepository": ("CDILogicalRecordRepository", {}),
        "Segment": ("CDISegment", {}),
    }
    assert {"LogicalRecordRepository", "Segment"} <= set(CDI_GENERATED_ENTITIES) - set(
        CDI10_ENTITIES
    )


def test_a_class_new_in_1_1_is_generic_and_an_association_is_no_class() -> None:
    assert cdi11._label("StatisticsCollection") == cdi.GENERIC
    assert cdi11._label("WideDataSet") == "CDIDataSet"
    assert cdi11._label("Wrapper") == cdi.GENERIC
    assert cdi11._label("DataStore") is None
    assert cdi11._label("Code_denotes_Category") is None


def test_every_association_has_a_relationship_type_of_the_spec() -> None:
    types = {rel.type for rel in model.RELATIONSHIPS if rel.end == ("cdi11",)}
    assert set(cdi11.ASSOCIATION_TYPES) == {assoc.tag for assoc in CDI_GENERATED_ASSOCIATIONS}
    assert set(cdi11.ASSOCIATION_TYPES.values()) == types == cdi11.TABLES.types
    assert cdi11.ASSOCIATION_TYPES["LogicalRecordRepository_has_LogicalRecord"] == (
        "HAS_LOGICAL_RECORD"
    )
    assert cdi11.ASSOCIATION_TYPES["PhysicalDataSet_has_Segment"] == "HAS_SEGMENT"
    assert cdi11.ASSOCIATION_TYPES["Statistics_hasWeight_InstanceVariable"] == "HAS_WEIGHT"
    assert cdi11.ASSOCIATION_TYPES["CodeList_has_Code"] == "HAS_CODE"
    for correspondence in ("ConceptSystemCorrespondence", "CorrespondenceTable"):
        assert cdi11.ASSOCIATION_TYPES[f"{correspondence}_has_ConceptMap"] == "HAS_CONCEPT_MAP"
    ordered = {rel.type for rel in model.RELATIONSHIPS if rel.end == ("cdi11",) and rel.ordered}
    assert ordered == {"GROUPS", "HAS_CATEGORY"}
    # And every node is in its dataset.
    assert any(
        rel.type == "IN_DATASET" and rel.start == ("cdi11",) and rel.end == ("system.Dataset",)
        for rel in model.RELATIONSHIPS
    )


def test_the_labels_are_the_frontends_and_share_the_1_0_properties() -> None:
    """A node a cdi and a cdi11 dataset both hold owns the same properties in each."""
    labels = set(model.LABELS["cdi11"])
    assert labels == {label for label, _properties in cdi11._CLASSES.values()} | {cdi.GENERIC}
    for label in labels & set(model.LABELS["cdi"]):
        assert model.NODE_PROPERTIES[("cdi11", label)] == model.NODE_PROPERTIES[("cdi", label)]
    # No index of its own: the Neo4j DDL stays as it is.
    assert not any(label.indexes for label in load_spec().labels if label.flavor == "cdi11")


def test_each_label_takes_its_ddi_cdi_class_in_rdf() -> None:
    """A label only 1.1 has takes its class from the 1.1 ontology, which keeps the 1.0 namespace."""
    for label in set(model.LABELS["cdi11"]) - {cdi.GENERIC}:
        assert vocabulary.CDI + label.removeprefix("CDI") in vocabulary.class_iris(label), label


def test_every_association_fits_its_classes_in_the_model() -> None:
    """``<Source>_<verb>_<Target>``: Source, or an ancestor, has the slot, ranging over Target."""
    pytest.importorskip("yaml")
    from ddigraph.mm.model import load_model

    classes = load_model("cdi11").classes

    def lineage(name: str) -> list[str]:
        chain = [name]
        while chain[-1] in classes and classes[chain[-1]].is_a is not None:
            chain.append(str(classes[chain[-1]].is_a))
        return chain

    for tag in cdi11.ASSOCIATION_TYPES:
        match = re.fullmatch(r"([A-Z]\w*)_(\w+)_([A-Z]\w*)", tag)
        assert match is not None, tag
        source, _verb, target = match.groups()
        slots = [classes[name].attributes.get(tag) for name in lineage(source)]
        [slot] = [slot for slot in slots if slot is not None]
        assert slot.range in lineage(target), tag
        assert slot.annotations["reference"] == "true", tag


def test_the_emission_audit_finds_every_class() -> None:
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    import xsd_coverage

    report = xsd_coverage.emission_coverage("ddi_cdi11")
    assert (report["coverage_pct"], report["missing"]) == (100.0, {})


# -- reading a file as 1.1 --------------------------------------------------------------


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_each_fixture_is_valid_against_the_bundled_schema(path: Path) -> None:
    result = validate(path, flavor="cdi11")
    assert result.valid, result.issues[:5]
    assert result.schema.parent.parent.name == "ddi-cdi-1.1"


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
@pytest.mark.parametrize("resolve", ["exact", "latest-declared"])
def test_each_fixture_conforms(path: Path, resolve: str) -> None:
    """Each object with an identifier is a node, and each association a reference."""
    chunks, report = _parse(path, chunk_size=3, resolve=resolve)
    assert chunks[0].nodes[0].label == "Dataset"
    objects = [
        elem
        for elem in etree.parse(str(path)).iter()
        if isinstance(elem.tag, str) and cdi11._label(etree.QName(elem).localname) is not None
    ]
    identified = [elem for elem in objects if elem.find(f"{{{NAMESPACE}}}identifier") is not None]
    nodes = [node for chunk in chunks for node in chunk.nodes if node.label != "Dataset"]
    assert len([node for node in nodes if node.unresolved is None]) == len(identified)
    associations = [sub for elem in objects for sub in elem if "_" in etree.QName(sub).localname]
    assert report.references == len(associations)
    assert {node.provenance.flavor for node in nodes if node.provenance} == {"cdi11"}


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_the_stream_does_not_depend_on_the_chunk_size(path: Path) -> None:
    forms = {size: canonical(_parse(path, chunk_size=size)[0]) for size in (1, 4, 200)}
    assert forms[1] == forms[4] == forms[200]


def test_the_records_fixture_gives_its_nodes_edges_and_stubs() -> None:
    chunks, report = _parse(RECORDS)
    nodes = _nodes(chunks)

    assert {text: node.label for text, node in nodes.items() if node.label != "Dataset"} == {
        _urn("repo-survey"): "CDILogicalRecordRepository",
        _urn("rec-person"): "CDILogicalRecord",
        _urn("var-income"): "CDIInstanceVariable",
        _urn("file-person"): "CDIPhysicalDataSet",
        _urn("seg-person"): "CDISegment",
        _urn("seg-household"): "CDISegment",
        _urn("stats-income"): "CDIGenericEntity",
        _urn("stats-low-income"): "CDIGenericEntity",
        _urn("cat-low"): "CDICategory",
        _urn("rec-household"): "CDILogicalRecord",
        _urn("var-weight"): "CDIInstanceVariable",
    }
    assert nodes[_urn("repo-survey")].properties == {
        "ddi_id": "repo-survey",
        "agency": "example.org",
        "version": "1",
        "urn": "urn:ddi:example.org:repo-survey:1",
        "name": Text("Survey records"),
    }
    assert nodes[_urn("var-income")].properties["label"] == Text("Total income", "en")
    assert nodes[_urn("stats-income")].properties["entity_type"] == "StatisticsCollection"
    assert nodes[_urn("stats-low-income")].properties["entity_type"] == "CategoryStatistics"
    stubs = {text for text, node in nodes.items() if node.unresolved is not None}
    # A stub takes its label from the 1.1 tables: 1.0 has no Segment.
    assert stubs == {_urn("rec-household"), _urn("seg-household"), _urn("var-weight")}
    assert all(nodes[text].unresolved == "not_in_file" for text in stubs)

    assert _edges(chunks) == {
        ("HAS_LOGICAL_RECORD", _urn("repo-survey"), _urn("rec-person"), None),
        ("HAS_LOGICAL_RECORD", _urn("repo-survey"), _urn("rec-household"), None),
        ("HAS", _urn("rec-person"), _urn("var-income"), None),
        ("IS_DESCRIBED_BY", _urn("var-income"), _urn("stats-income"), None),
        ("USES", _urn("file-person"), _urn("rec-person"), None),
        ("HAS_SEGMENT", _urn("file-person"), _urn("seg-person"), None),
        ("HAS_SEGMENT", _urn("file-person"), _urn("seg-household"), None),
        ("MAPS_TO", _urn("seg-person"), _urn("rec-person"), None),
        ("HAS_WEIGHT", _urn("stats-income"), _urn("var-weight"), None),
        ("HAS", _urn("stats-low-income"), _urn("stats-income"), None),
        ("HAS_WEIGHT", _urn("stats-low-income"), _urn("var-income"), None),
        ("FOR", _urn("stats-low-income"), _urn("cat-low"), None),
    }
    assert (report.references, report.resolved, report.unresolved) == (12, 9, {"not_in_file": 3})


def test_the_scoped_fixture_gives_scoped_identities_and_ordered_categories() -> None:
    chunks, report = _parse(SCOPED)
    nodes = _nodes(chunks)

    assert nodes[_scoped("concept-income")].label == "CDIConcept"
    assert nodes[_scoped("concept-income")].properties == {
        "ddi_id": "concept-income",
        "dataset_id": "cdi11_scoped",
        "name": Text("Income"),
    }
    assert nodes[_scoped("https://example.org/categories/high")].label == "CDICategory"
    # The Concept with no identifier has no node; the Wrapper inside DDICDIModels is none.
    assert sorted(node.label for node in nodes.values() if node.unresolved is None) == [
        "CDICategory",
        "CDICategory",
        "CDICategorySet",
        "CDIConcept",
        "CDIDataSet",
        "CDIGenericEntity",
        "Dataset",
    ]
    assert nodes[_urn("file-income", "2")].properties["entity_type"] == "TabularTextDataSet"
    assert _edges(chunks) == {
        ("HAS_CATEGORY", _urn("income-levels", "2"), _urn("cat-middle", "2"), 0),
        ("HAS_CATEGORY", _urn("income-levels", "2"), _urn("cat-top", "2"), 1),
        ("HAS", _urn("ds-income", "2"), _urn("var-income"), None),
    }
    assert nodes[_urn("cat-top", "2")].label == "CDICategory"
    assert nodes[_urn("var-income")].label == "CDIInstanceVariable"
    assert (report.resolved, report.unresolved) == (1, {"not_in_file": 2})


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "shared.xml"
    path.write_text(f'<Wrapper xmlns="{NAMESPACE}">{body}</Wrapper>', encoding="utf-8")
    return path


_CATEGORY = (
    "<Category><identifier><ddiIdentifier><dataIdentifier>c</dataIdentifier>"
    "<registrationAuthorityIdentifier>example.org</registrationAuthorityIdentifier>"
    "<versionIdentifier>1</versionIdentifier></ddiIdentifier></identifier>"
    "<name><name>Shared</name></name></Category>"
)


def test_a_1_1_file_is_read_as_1_0_unless_the_flavor_is_named(tmp_path: Path) -> None:
    """The namespace is the same, so detection says cdi, and 1.0 knows no 1.1 class."""
    assert {detect_ddi_format(path) for path in FILES} == {"cdi"}
    with pytest.raises(ValueError, match="<LogicalRecordRepository> is not a DDI-CDI class"):
        list(ir.parse(RECORDS))

    path = _write(tmp_path, _CATEGORY)
    flavors = {
        flavor: {
            node.provenance.flavor
            for chunk in ir.parse(path, flavor=flavor)
            for node in chunk.nodes
            if node.provenance and node.label != "Dataset"
        }
        for flavor in (None, "cdi11")
    }
    assert flavors == {None: {"cdi"}, "cdi11": {"cdi11"}}


def test_a_node_a_1_0_and_a_1_1_dataset_hold_reads_back_in_each(tmp_path: Path) -> None:
    path = _write(tmp_path, _CATEGORY)
    lens = MemoryLens()
    lens.write(ir.parse(path, dataset_id="one"), dataset_id="one")
    lens.write(ir.parse(path, flavor="cdi11", dataset_id="eleven"), dataset_id="eleven")

    for dataset_id, flavor in (("one", "cdi"), ("eleven", "cdi11")):
        expected = canonical(ir.parse(path, flavor=flavor, dataset_id=dataset_id))
        assert canonical(lens.read(dataset_id=dataset_id)) == expected


# -- the lens laws ------------------------------------------------------------------------


def _memory() -> Lens:
    return MemoryLens()


def _rdf() -> Lens:
    pytest.importorskip("rdflib")
    from ddigraph.lens.rdf import RDFLens

    return RDFLens()


def _networkx() -> Lens:
    pytest.importorskip("networkx")
    from ddigraph.lens.networkx import NetworkXLens

    return NetworkXLens()


def _pandas() -> Lens:
    pytest.importorskip("pandas")
    from ddigraph.lens.pandas import PandasLens

    return PandasLens()


def _oxigraph() -> Lens:
    pytest.importorskip("pyoxigraph")
    pytest.importorskip("rdflib")
    from ddigraph.lens.oxigraph import OxigraphLens

    return OxigraphLens()


_LENSES = [_memory, _rdf, _networkx, _pandas, _oxigraph]


@pytest.mark.parametrize("make", _LENSES, ids=lambda make: make.__name__.strip("_"))
def test_each_lens_keeps_its_laws(make: Callable[[], Lens]) -> None:
    for path in FILES:
        lens = make()
        assert_put_get(lens, ir.parse(path, flavor="cdi11", chunk_size=1), path.stem)
        assert_get_put(lens, path.stem)
    streams = [(path.stem, ir.parse(path, flavor="cdi11")) for path in FILES]
    assert_isolation(make(), streams[0], streams[1])


def _identified(tag: str) -> str:
    """Return a ``tag`` element of the DDI identifier example.org:x:1."""
    return (
        f"<{tag}><identifier><ddiIdentifier><dataIdentifier>x</dataIdentifier>"
        "<registrationAuthorityIdentifier>example.org</registrationAuthorityIdentifier>"
        f"<versionIdentifier>1</versionIdentifier></ddiIdentifier></identifier></{tag}>"
    )


@pytest.mark.parametrize("make", _LENSES, ids=lambda make: make.__name__.strip("_"))
def test_a_class_1_1_renames_reads_back_in_a_1_0_and_a_1_1_dataset(
    tmp_path: Path, make: Callable[[], Lens]
) -> None:
    """1.1 names a DataStore a LogicalRecordRepository, a label 1.0 does not have."""
    lens, expected = make(), {}
    for flavor, tag in (("cdi", "DataStore"), ("cdi11", "LogicalRecordRepository")):
        path = _write(tmp_path, _identified(tag))
        expected[flavor] = canonical(ir.parse(path, flavor=flavor, dataset_id=flavor))
        lens.write(ir.parse(path, flavor=flavor, dataset_id=flavor), dataset_id=flavor)
    for flavor, stream in expected.items():
        assert canonical(lens.read(dataset_id=flavor)) == stream


@pytest.mark.parametrize("make", _LENSES, ids=lambda make: make.__name__.strip("_"))
@pytest.mark.parametrize("first", ["cdi", "cdi11"])
def test_a_write_that_would_leave_the_other_version_no_label_is_refused(
    tmp_path: Path, make: Callable[[], Lens], first: str
) -> None:
    """A 1.1 StatisticsCollection is a CDIGenericEntity, a label 1.0 has too."""
    bodies = {"cdi": _identified("DataStore"), "cdi11": _identified("StatisticsCollection")}
    second = "cdi11" if first == "cdi" else "cdi"
    lens = make()
    path = _write(tmp_path, bodies[first])
    lens.write(ir.parse(path, flavor=first, dataset_id="first"), dataset_id="first")
    held = canonical(lens.read(dataset_id="first"))
    path = _write(tmp_path, bodies[second])
    with pytest.raises(ValueError, match=f"a {first} dataset holds the node too"):
        lens.write(ir.parse(path, flavor=second, dataset_id="second"), dataset_id="second")
    lens.purge("second")
    assert canonical(lens.read(dataset_id="first")) == held


_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")


@pytest.mark.live
@pytest.mark.skipif(not _LIVE_URI, reason="set DOCS_NEO4J_URI to run the Neo4j lens live")
def test_the_neo4j_lens_keeps_its_laws() -> None:
    """Live: this empties the server ``DOCS_NEO4J_URI`` names, constraints and indexes too."""
    from neo4j import GraphDatabase
    from test_lens_neo4j import _drop_schema, _empty

    from ddigraph.lens.neo4j import Neo4jLens

    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with GraphDatabase.driver(str(_LIVE_URI), auth=(user, password)) as driver:
        _empty(driver)
        _drop_schema(driver)
        for statement in model.DDL:
            driver.execute_query(statement)
        for path in FILES:
            _empty(driver)
            lens = Neo4jLens(driver)
            assert_put_get(lens, ir.parse(path, flavor="cdi11", chunk_size=1), path.stem)
            assert_get_put(lens, path.stem)
        _empty(driver)
        streams = [(path.stem, ir.parse(path, flavor="cdi11")) for path in FILES]
        assert_isolation(Neo4jLens(driver), streams[0], streams[1])
