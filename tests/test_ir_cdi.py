"""Tests for ``ddigraph.ir.cdi``: a DDI-CDI file as an IR stream.

Every stream is checked with :func:`ir_checks.assert_conforms`. The tests
then check the CDI frontend's own rules: identity in the XSD's dialect and
in the earlier one, the properties and associations it reads, reference
resolution and stubs, conflicts, and that the stream does not depend on the
chunk size.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from hypothesis import given, settings
from ir_checks import assert_conforms
from lxml import etree

from ddigraph import ir, urn
from ddigraph.conform import canonical
from ddigraph.ir import cdi
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import Conflict, GraphChunk, Node, ParseReport, Provenance, Text
from ddigraph.testing import cdi_wrappers
from ddigraph.validation import validate

FIXTURES = Path(__file__).parent / "fixtures"
CDI_FIXTURES = [path for path in sorted(FIXTURES.glob("*.xml")) if detect_ddi_format(path) == "cdi"]
VALID = FIXTURES / "ir_cdi_valid.xml"
NAMESPACE = "http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/"

#: An edge as the tests compare it: type, start, end (as identity text), ordinal, resolution.
type _Edge = tuple[str, str, str, int | None, str | None]


def _ddi(agency: str, id_: str, version: str) -> str:
    return (
        f"<dataIdentifier>{id_}</dataIdentifier>"
        f"<registrationAuthorityIdentifier>{agency}</registrationAuthorityIdentifier>"
        f"<versionIdentifier>{version}</versionIdentifier>"
    )


def _write(tmp_path: Path, *objects: str, root: str = "Wrapper") -> Path:
    """Write a CDI document; the object at index ``i`` starts on line ``i + 2``."""
    lines = [f'<{root} xmlns="{NAMESPACE}">', *objects, f"</{root}>"]
    path = tmp_path / "study.xml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _parse(path: Path, **options: object) -> tuple[list[GraphChunk], ParseReport]:
    report = ParseReport()
    stream = ir.parse(path, report=report, **options)  # type: ignore[arg-type]
    return assert_conforms(stream, "cdi", report), report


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


def _urn(agency: str, id_: str, version: str) -> str:
    return urn.text(urn.Urn(agency, id_, version))


def _scoped(local_id: str, dataset: str = "study") -> str:
    return urn.text(urn.Scoped(dataset, local_id))


# -- every fixture and every generated document conforms ---------------------------


@pytest.mark.parametrize("path", CDI_FIXTURES, ids=lambda path: path.name)
@pytest.mark.parametrize("resolve", ["exact", "latest-declared"])
def test_every_cdi_fixture_conforms(path: Path, resolve: str) -> None:
    """Each object with an identifier is a node, and each association a reference."""
    chunks, report = _parse(path, chunk_size=3, resolve=resolve)
    assert chunks[0].nodes[0].label == "Dataset"
    root = etree.parse(str(path)).getroot()
    objects = [child for child in root if isinstance(child.tag, str)]
    identified = [
        child
        for child in objects
        if {etree.QName(sub).localname for sub in child} & {"identifier", "Identifier"}
    ]
    nodes = [node for chunk in chunks for node in chunk.nodes if node.label != "Dataset"]
    assert len([node for node in nodes if node.unresolved is None]) == len(identified)
    associations = [sub for child in objects for sub in child if "_" in etree.QName(sub).localname]
    assert report.references == len(associations)


@pytest.mark.parametrize("path", CDI_FIXTURES, ids=lambda path: path.name)
def test_the_stream_does_not_depend_on_the_chunk_size(path: Path) -> None:
    forms = {size: canonical(_parse(path, chunk_size=size)[0]) for size in (1, 7, 200)}
    assert forms[1] == forms[7] == forms[200]


def test_a_syntax_error_comes_after_the_chunks_read_before_it(tmp_path: Path) -> None:
    """As in ddigraph 0.5, what was read before the error may already be written."""
    path = _write(tmp_path, "<Category><Identifier>c</Identifier></Category>", "<Category><name>")
    received: list[GraphChunk] = []
    with pytest.raises(etree.XMLSyntaxError):
        for chunk in ir.parse(path, chunk_size=1, recover=False):
            received.append(chunk)
    labels = [node.label for chunk in received for node in chunk.nodes]
    assert labels == ["Dataset", "CDICategory"]


def test_the_xsd_fixture_is_valid() -> None:
    result = validate(VALID)
    assert result.valid, result.issues


#: The loaded Hypothesis profile, or ``ci`` when none is: generated documents are slow.
PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


@settings(PROFILE, deadline=None)
@given(document=cdi_wrappers())
def test_generated_documents_conform(
    tmp_path_factory: pytest.TempPathFactory, document: str
) -> None:
    path = tmp_path_factory.mktemp("generated") / "study.xml"
    path.write_text(document, encoding="utf-8")
    for resolve in ("exact", "latest-declared"):
        chunks, report = _parse(path, chunk_size=3, recover=False, resolve=resolve)
        # Every association holds a ddiReference, so each is a reference.
        assert report.references == document.count("<ddiReference>")
        assert canonical(chunks) == canonical(_parse(path, chunk_size=200, resolve=resolve)[0])


# -- identity ---------------------------------------------------------------------------


def test_the_xsd_fixture_gives_its_nodes_and_edges() -> None:
    chunks, report = _parse(VALID, resolve="exact")
    nodes = _nodes(chunks)
    real = sorted(node.label for node in nodes.values() if node.unresolved is None)
    assert real == [
        "CDIAgent",
        "CDICategory",
        "CDICategory",
        "CDICategory",
        "CDICategory",
        "CDICategorySet",
        "CDICode",
        "CDICode",
        "CDICodeList",
        "CDIConcept",
        "CDIGenericEntity",
        "CDIGenericEntity",
        "Dataset",
    ]
    assert sorted(edge[0] for edge in _edges(chunks)) == [
        "DENOTES",
        "DENOTES",
        "HAS_CATEGORY",
        "HAS_CATEGORY",
        "HAS_CODE",
        "HAS_CODE",
        "HAS_CODE",
        "USES",
        "USES",
    ]
    # The Concept with no identifier has no node.
    assert [
        node.properties.get("name") for node in nodes.values() if node.label == "CDIConcept"
    ] == [Text("Employment")]
    assert (report.references, report.resolved) == (9, 7)
    assert report.unresolved == {"version_not_in_file": 1, "not_in_file": 1}


def test_identity_in_the_xsd_dialect_and_the_earlier_one(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"<Category><identifier><ddiIdentifier>{_ddi('a.b', 'c:1', '2')}</ddiIdentifier>"
        "<nonDdiIdentifier><type>t</type><value>ignored</value></nonDdiIdentifier>"
        "</identifier></Category>",
        "<Category><identifier><nonDdiIdentifier><type>t</type><value>local 1</value>"
        "</nonDdiIdentifier></identifier></Category>",
        "<Category><identifier><uri>http://example.org/c</uri></identifier></Category>",
        "<Category><Identifier><StringValue>old</StringValue></Identifier></Category>",
        "<Category><Identifier>bare</Identifier></Category>",
        "<Category><name><name>No identifier</name></name></Category>",
    )
    nodes = _nodes(_parse(path)[0])
    identities = {node.identity for node in nodes.values() if node.label == "CDICategory"}
    assert identities == {
        urn.Urn("a.b", "c:1", "2"),
        urn.Scoped("study", "local 1"),
        urn.Scoped("study", "http://example.org/c"),
        urn.Scoped("study", "old"),
        urn.Scoped("study", "bare"),
    }
    assert nodes[_urn("a.b", "c:1", "2")].provenance == Provenance(path.as_posix(), "cdi", 2)


def test_a_root_that_is_an_object_is_the_only_object(tmp_path: Path) -> None:
    path = tmp_path / "one.xml"
    path.write_text(
        f'<Concept xmlns="{NAMESPACE}"><identifier><ddiIdentifier>{_ddi("a", "k", "1")}'
        "</ddiIdentifier></identifier><Concept_uses_Concept><ddiReference>"
        f"{_ddi('a', 'k2', '1')}</ddiReference></Concept_uses_Concept></Concept>",
        encoding="utf-8",
    )
    chunks, _report = _parse(path, flavor="cdi")
    assert [node.label for node in _nodes(chunks).values()] == [
        "Dataset",
        "CDIConcept",
        "CDIConcept",
    ]
    assert _nodes(chunks)[_urn("a", "k2", "1")].unresolved == "not_in_file"
    datatype = tmp_path / "address.xml"
    datatype.write_text(
        f'<Address xmlns="{NAMESPACE}"><cityPlaceLocal>X</cityPlaceLocal></Address>'
    )
    assert [node.label for node in _nodes(_parse(datatype, flavor="cdi")[0]).values()] == [
        "Dataset"
    ]


# -- properties ------------------------------------------------------------------------------


def test_a_language_is_read_as_a_tag(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "<Category><displayLabel><languageSpecificString><content>Employed</content>"
        "<language>en_GB</language></languageSpecificString></displayLabel>"
        "<description><languageSpecificString><content>Has a job</content>"
        "<language>?</language></languageSpecificString></description>"
        f"<identifier><ddiIdentifier>{_ddi('a', 'c', '1')}</ddiIdentifier></identifier>"
        "</Category>",
    )
    properties = _nodes(_parse(path)[0])[_urn("a", "c", "1")].properties
    assert properties["label"] == Text("Employed", "en-GB")
    assert properties["description"] == Text("Has a job")


def test_properties_in_the_xsd_dialect(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "<Category><displayLabel><languageSpecificString><content>Employed</content>"
        "<language>en</language></languageSpecificString><languageSpecificString>"
        "<content>En emploi</content><language>fr</language></languageSpecificString>"
        f"</displayLabel><identifier><ddiIdentifier>{_ddi('a', 'c', '1')}</ddiIdentifier>"
        "</identifier><name><name>employed</name></name></Category>",
        "<Activity><description><languageSpecificString><content>Collect</content>"
        "</languageSpecificString></description><identifier><nonDdiIdentifier><type>t</type>"
        "<value>act</value></nonDdiIdentifier></identifier></Activity>",
        f"<Machine><identifier><ddiIdentifier>{_ddi('a', 'm', '1')}</ddiIdentifier>"
        "</identifier></Machine>",
    )
    nodes = _nodes(_parse(path)[0])
    assert nodes[_urn("a", "c", "1")].properties == {
        "ddi_id": "c",
        "agency": "a",
        "version": "1",
        "urn": "urn:ddi:a:c:1",
        "name": Text("employed"),
        "label": Text("Employed", "en"),
    }
    assert nodes[_scoped("act")].properties == {
        "ddi_id": "act",
        "dataset_id": "study",
        "description": Text("Collect"),
    }
    assert nodes[_urn("a", "m", "1")].properties["agent_type"] == "Machine"


def test_properties_in_the_earlier_dialect(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        '<Code xml:lang="de"><Identifier><StringValue>code-1</StringValue></Identifier>'
        "<ObjectName>EMP</ObjectName><LabelForDisplay>Beschäftigt</LabelForDisplay>"
        "<Description>Bezahlt</Description><Notation>1</Notation></Code>",
        "<ConceptualValue><Identifier><StringValue>v</StringValue></Identifier></ConceptualValue>",
        "<ClassificationItem><Identifier>i</Identifier><Notation>23</Notation></ClassificationItem>",
    )
    nodes = _nodes(_parse(path)[0])
    assert nodes[_scoped("code-1")].properties == {
        "ddi_id": "code-1",
        "dataset_id": "study",
        "name": Text("EMP"),
        "label": Text("Beschäftigt", "de"),
        "description": Text("Bezahlt", "de"),
        "value": "1",
    }
    item = nodes[_scoped("i")]
    assert (item.label, item.properties["code"]) == ("CDIClassificationItem", "23")
    generic = nodes[_scoped("v")]
    assert (generic.label, generic.properties["entity_type"]) == (
        "CDIGenericEntity",
        "ConceptualValue",
    )


# -- associations and their resolution -----------------------------------------------------


def test_associations_become_relationships_of_the_spec_types() -> None:
    chunks, _report = _parse(FIXTURES / "cdi_sample.xml", dataset_id="study")
    assert sorted(_edges(chunks)) == [
        ("DENOTES", _scoped("code-001"), _scoped("cat-001"), None, "exact"),
        ("HAS_CODE", _scoped("cl-001"), _scoped("code-001"), None, "exact"),
        ("HAS_CONCEPT", _scoped("cs-001"), _scoped("concept-001"), None, "exact"),
    ]


def test_ordered_associations_keep_their_position() -> None:
    chunks, _report = _parse(VALID)
    category_set = _urn("example.org", "labour-force-status", "1")
    assert [edge for edge in _edges(chunks) if edge[0] == "HAS_CATEGORY"] == [
        ("HAS_CATEGORY", category_set, _urn("example.org", "cat-employed", "1"), 0, "exact"),
        ("HAS_CATEGORY", category_set, _urn("example.org", "cat-unemployed", "1.10"), 1, "exact"),
    ]


def test_both_kinds_of_correspondence_have_their_concept_maps() -> None:
    """A correspondence table and a concept system correspondence name the link alike.

    Each holds its concept maps by ``<Source>_has_ConceptMap``, so the verb
    alone would make the table's a plain ``HAS``, as a logical record's
    variables are.
    """
    edges = _edges(_parse(FIXTURES / "cdi_correspondence.xml")[0])

    def ends(type_: str, start: str) -> list[str]:
        begin = _urn("example.org", start, "1")
        return sorted(
            end for found, origin, end, *_rest in edges if (found, origin) == (type_, begin)
        )

    maps = [_urn("example.org", name, "1") for name in ("map-adult", "map-farming", "map-young")]
    assert ends("HAS_CONCEPT_MAP", "age-2020-2025") == [maps[0], maps[2]]
    assert ends("HAS_CONCEPT_MAP", "ind-2017-2022") == [maps[1]]
    assert ends("HAS", "ind-2017-2022") == []
    # The table's levels are its source and target, as a concept map's concepts are.
    assert ends("HAS_SOURCE", "ind-2017-2022") == [_urn("example.org", "ind-2017-sections", "1")]
    assert ends("HAS_SOURCE", "map-farming") == [_urn("example.org", "ind-2017-farming", "1")]


def test_exact_ends_at_a_stub_and_latest_declared_never_crosses_agencies() -> None:
    code = _urn("example.org", "code-2", "1")
    named = _urn("example.org", "cat-unemployed", "2.0")
    chunks, _report = _parse(VALID, resolve="exact")
    assert ("DENOTES", code, named, None, "exact") in _edges(chunks)
    stub = _nodes(chunks)[named]
    assert (stub.label, stub.unresolved, stub.properties) == (
        "CDICategory",
        "version_not_in_file",
        {},
    )
    chunks, report = _parse(VALID, resolve="latest-declared")
    # 1.10 is above 1.9; other.org's 5 is never taken.
    latest = _urn("example.org", "cat-unemployed", "1.10")
    assert ("DENOTES", code, latest, None, "latest-declared") in _edges(chunks)
    assert named not in _nodes(chunks)
    assert (report.resolved, report.unresolved) == (8, {"not_in_file": 1})


def test_fail_raises_on_the_first_reference_exact_cannot_resolve() -> None:
    with pytest.raises(ValueError, match=r"ir_cdi_valid\.xml:\d+: <Code_denotes_Category> refers"):
        _parse(VALID, resolve="fail")
    _chunks, report = _parse(FIXTURES / "cdi_sample.xml", resolve="fail")
    assert report.references == report.resolved == 3


def test_a_stub_is_labelled_by_the_valid_type_or_else_the_declared_class(tmp_path: Path) -> None:
    def reference(id_: str, valid_type: str = "") -> str:
        kind = f"<validType>{valid_type}</validType>" if valid_type else ""
        return f"<ddiReference>{_ddi('a', id_, '1')}</ddiReference>{kind}"

    path = _write(
        tmp_path,
        f"<CorrespondenceTable><identifier><ddiIdentifier>{_ddi('a', 't', '1')}</ddiIdentifier>"
        f"</identifier><CorrespondenceTable_hasContact_Agent>{reference('org', 'Organization')}"
        "</CorrespondenceTable_hasContact_Agent><CorrespondenceTable_hasContact_Agent>"
        f"{reference('agent')}</CorrespondenceTable_hasContact_Agent>"
        "<CorrespondenceTable_mapsTo_StatisticalClassification>"
        f"{reference('system')}</CorrespondenceTable_mapsTo_StatisticalClassification>"
        "</CorrespondenceTable>",
    )
    nodes = _nodes(_parse(path)[0])
    assert nodes[_urn("a", "org", "1")].label == "CDIAgent"
    # Agent is abstract, so it has no label of its own.
    assert nodes[_urn("a", "agent", "1")].label == "CDIGenericEntity"
    assert nodes[_urn("a", "system", "1")].label == "CDIStatisticalClassification"


@pytest.mark.parametrize("container", sorted(cdi.CONTAINERS))
def test_a_stub_whose_valid_type_is_a_container_is_generic(tmp_path: Path, container: str) -> None:
    # As ddigraph 0.5 labelled it, not by the class the association names (CDICode).
    path = _write(
        tmp_path,
        "<CodeList><Identifier><StringValue>cl1</StringValue></Identifier><CodeList_has_Code>"
        f"<Identifier><StringValue>missing</StringValue></Identifier>"
        f"<validType>{container}</validType></CodeList_has_Code></CodeList>",
    )
    stub = _nodes(_parse(path)[0])[_scoped("missing")]
    assert (stub.label, stub.unresolved) == ("CDIGenericEntity", "not_in_file")


def test_an_association_with_no_target_is_no_reference(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"<Code><identifier><ddiIdentifier>{_ddi('a', 'c', '1')}</ddiIdentifier></identifier>"
        "<Code_denotes_Category><validType>Category</validType></Code_denotes_Category></Code>",
    )
    chunks, report = _parse(path)
    assert (report.references, _edges(chunks)) == (0, [])


# -- conflicts and what the frontend refuses ---------------------------------------------------


def test_a_second_object_with_a_key_already_used_is_dropped(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "<Concept><Identifier><StringValue>k</StringValue></Identifier>"
        "<ObjectName>first</ObjectName></Concept>",
        "<Category><identifier><nonDdiIdentifier><type>t</type><value>k</value>"
        "</nonDdiIdentifier></identifier><Category_isDefinedBy_Concept><Identifier>other"
        "</Identifier></Category_isDefinedBy_Concept></Category>",
        # The Dataset node's own identity.
        "<Concept><Identifier><StringValue>:dataset</StringValue></Identifier></Concept>",
    )
    chunks, report = _parse(path)
    nodes = _nodes(chunks)
    assert (nodes[_scoped("k")].label, nodes[_scoped("k")].properties["name"]) == (
        "CDIConcept",
        Text("first"),
    )
    assert report.references == 0
    source = path.as_posix()
    assert report.conflicts == [
        Conflict(
            urn.key(urn.Scoped("study", "k")),
            "CDIConcept",
            Provenance(source, "cdi", 2),
            Provenance(source, "cdi", 3),
        ),
        Conflict(
            urn.key(urn.Scoped("study", ":dataset")),
            "Dataset",
            Provenance(source, "cdi"),
            Provenance(source, "cdi", 4),
        ),
    ]


def test_an_error_in_a_dropped_object_is_not_raised(tmp_path: Path) -> None:
    """A dropped object's associations are not read, so what is wrong in them goes with it."""
    good = "<Concept><Identifier><StringValue>k</StringValue></Identifier></Concept>"
    bad = [
        "<Concept><Identifier><StringValue>k</StringValue></Identifier>"
        "<Concept_isNot_Anything><Identifier>x</Identifier></Concept_isNot_Anything></Concept>",
        "<Concept><Identifier><StringValue>k</StringValue></Identifier><Concept_uses_Concept>"
        f"<ddiReference>{_ddi('a', 'x', '1').split('<version')[0]}</ddiReference>"
        "</Concept_uses_Concept></Concept>",
        "<Concept><Identifier><StringValue>k</StringValue></Identifier><Concept_uses_Concept>"
        "<Identifier>:dataset</Identifier></Concept_uses_Concept></Concept>",
    ]
    _chunks, report = _parse(_write(tmp_path, good, *bad))
    assert [conflict.dropped.line for conflict in report.conflicts if conflict.dropped] == [3, 4, 5]
    assert report.references == 0
    for broken, match in zip(
        bad,
        ["no relationship type", "needs a registrationAuthorityIdentifier", "refers to :dataset"],
        strict=True,
    ):
        with pytest.raises(ValueError, match=match):
            _parse(_write(tmp_path, broken, good))


def test_objects_in_a_wrapper_inside_ddicdimodels_are_objects(tmp_path: Path) -> None:
    """A container is never a node, and what it holds is read, however deep."""
    path = _write(
        tmp_path,
        "<CategorySet><allowsDuplicates>false</allowsDuplicates>"
        f"<identifier><ddiIdentifier>{_ddi('a', 'set', '1')}</ddiIdentifier>"
        "</identifier><CategorySet_has_Category><ddiReference>"
        f"{_ddi('a', 'cat', '1')}</ddiReference><validType>Category</validType>"
        "</CategorySet_has_Category></CategorySet>",
        f"<Wrapper><identifier><ddiIdentifier>{_ddi('a', 'w', '1')}</ddiIdentifier>"
        f"</identifier><Category><identifier><ddiIdentifier>{_ddi('a', 'cat', '1')}"
        "</ddiIdentifier></identifier></Category></Wrapper>",
        root="DDICDIModels",
    )
    assert validate(path).valid
    chunks, report = _parse(path)
    assert sorted(node.label for node in _nodes(chunks).values()) == [
        "CDICategory",
        "CDICategorySet",
        "Dataset",
    ]
    assert ("HAS_CATEGORY", _urn("a", "set", "1"), _urn("a", "cat", "1"), 0, "exact") in _edges(
        chunks
    )
    assert report.unresolved == {}
    alone = _write(
        tmp_path, f"<identifier><ddiIdentifier>{_ddi('a', 'w', '1')}</ddiIdentifier></identifier>"
    )
    assert [node.label for node in _nodes(_parse(alone)[0]).values()] == ["Dataset"]


def test_a_notation_holds_the_value_of_the_code_that_uses_it() -> None:
    nodes = _nodes(_parse(VALID)[0])
    notation = nodes[_urn("example.org", "notation-1", "1")]
    assert (notation.properties["entity_type"], notation.properties["value"]) == ("Notation", "1")


@pytest.mark.parametrize(
    ("body", "match"),
    [
        (
            "<Gadget><Identifier>g</Identifier></Gadget>",
            r"study\.xml:2: <Gadget> is not a DDI-CDI class the mapping spec has a label for",
        ),
        (
            "<Code><Identifier>c</Identifier><Code_rhymesWith_Category><Identifier>x"
            "</Identifier></Code_rhymesWith_Category></Code>",
            "<Code_rhymesWith_Category> is an association the mapping spec has no relationship",
        ),
        (
            "<Code><Identifier>c</Identifier><Code_denotes_Category><Identifier>:dataset"
            "</Identifier></Code_denotes_Category></Code>",
            "<Code_denotes_Category> refers to :dataset, the identity ddigraph keeps for the "
            "Dataset node",
        ),
        (
            "<Category><identifier><ddiIdentifier><dataIdentifier>c</dataIdentifier>"
            "<registrationAuthorityIdentifier>a</registrationAuthorityIdentifier>"
            "</ddiIdentifier></identifier></Category>",
            r"study\.xml:2: <ddiIdentifier> needs a registrationAuthorityIdentifier",
        ),
        (
            f"<Code><identifier><ddiIdentifier>{_ddi('a', 'c', '1')}</ddiIdentifier>"
            "</identifier><Code_denotes_Category><ddiReference><dataIdentifier>x"
            "</dataIdentifier></ddiReference></Code_denotes_Category></Code>",
            r"study\.xml:2: <ddiReference> needs a registrationAuthorityIdentifier",
        ),
    ],
    ids=[
        "unknown class",
        "unknown association",
        "the dataset identity",
        "a partial identifier",
        "a partial reference",
    ],
)
def test_what_the_spec_does_not_know_is_refused(tmp_path: Path, body: str, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        _parse(_write(tmp_path, body))


def test_an_error_in_a_kept_object_comes_before_a_later_one(tmp_path: Path) -> None:
    """The association's error waits until the file is read, the class's does not."""
    association = (
        "<Code><Identifier>c</Identifier><Code_rhymesWith_Category><Identifier>x"
        "</Identifier></Code_rhymesWith_Category></Code>"
    )
    path = _write(tmp_path, association, "<Gadget><Identifier>g</Identifier></Gadget>")
    with pytest.raises(ValueError, match=r"study\.xml:2: <Code_rhymesWith_Category>"):
        _parse(path)


def test_a_descriptor_domain_and_a_notation_keep_what_they_say(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"<DescriptorValueDomain><identifier><ddiIdentifier>{_ddi('a', 'd', '1')}"
        "</ddiIdentifier></identifier></DescriptorValueDomain>",
        f"<Notation><identifier><ddiIdentifier>{_ddi('a', 'n', '1')}</ddiIdentifier>"
        "</identifier><content><content>A1</content></content></Notation>",
    )
    nodes = _nodes(_parse(path)[0])

    assert nodes[_urn("a", "d", "1")].properties["domain_type"] == "descriptor"
    assert nodes[_urn("a", "n", "1")].properties["value"] == "A1"
