"""DDI-Codebook 2.6 and DDI-CDI 1.0 files read through ``ddigraph.ir.parse``.

These checks came from the tests of ddigraph 0.5's Codebook and CDI parsers:
each element they read is a node of the IR, with the same values.
"""

from pathlib import Path

import pytest

from ddigraph import ir, urn
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import GraphChunk, Node, ParseReport, Text, Value

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def sample_ddi_c26(tmp_path: Path) -> Path:
    """DDI Codebook XML with DDI-C 2.6 elements."""
    xml = tmp_path / "codebook_c26.xml"
    xml.write_text(
        """
        <codeBook>
            <stdyDscr ID="s1">
                <citation><titlStmt><titl>Study</titl></titlStmt></citation>
            </stdyDscr>
            <nCube ID="nc1">
                <labl>Income by Age</labl>
                <txt>A data cube of income by age</txt>
            </nCube>
            <nCubeGrp ID="ncg1">
                <labl>Demographic Cubes</labl>
                <txt>Group of demographic cubes</txt>
                <nCubeRef>nc1</nCubeRef>
            </nCubeGrp>
            <docDscr ID="doc1">
                <citation><titlStmt><titl>Codebook Document</titl></titlStmt></citation>
                <prodStmt><producer>Statistics Canada</producer></prodStmt>
            </docDscr>
            <sampleFrame ID="sf1">
                <labl>Population Frame 2020</labl>
                <txt>Frame description</txt>
            </sampleFrame>
            <qualityStatement ID="qs1">
                <labl>ISO Quality</labl>
                <txt>Quality description</txt>
                <standard>ISO 8000</standard>
            </qualityStatement>
            <studyAuthorization ID="sa1">
                <labl>Ethics Board</labl>
                <txt>Authorization description</txt>
                <authorizationStatement>Approved</authorizationStatement>
            </studyAuthorization>
            <studyDevelopment ID="sd1">
                <labl>Pilot Phase</labl>
                <txt>Development description</txt>
                <developmentActivity>pilot_testing</developmentActivity>
            </studyDevelopment>
            <exPostEvaluation ID="epe1">
                <labl>Post-collection Review</labl>
                <txt>Evaluation description</txt>
                <completionDate>2024-01-01</completionDate>
            </exPostEvaluation>
        </codeBook>
        """,
        encoding="utf-8",
    )
    return xml


@pytest.fixture
def sample_cdi_xml(tmp_path: Path) -> Path:
    """DDI-CDI 1.0 XML with Wrapper root and core entity types."""
    xml = tmp_path / "cdi.xml"
    xml.write_text(
        """
        <Wrapper xmlns="http://ddi-cdi/1.0">
            <Concept>
                <Identifier><StringValue>concept-001</StringValue></Identifier>
                <ObjectName>Employment Status</ObjectName>
                <LabelForDisplay>Employment Status</LabelForDisplay>
                <Description>Current employment status</Description>
            </Concept>
            <Organization>
                <Identifier><StringValue>org-001</StringValue></Identifier>
                <ObjectName>Statistics Canada</ObjectName>
                <LabelForDisplay>StatCan</LabelForDisplay>
            </Organization>
            <Individual>
                <Identifier><StringValue>ind-001</StringValue></Identifier>
                <ObjectName>John Doe</ObjectName>
            </Individual>
            <Category>
                <Identifier><StringValue>cat-001</StringValue></Identifier>
                <ObjectName>Employed</ObjectName>
                <LabelForDisplay>Employed</LabelForDisplay>
            </Category>
            <CodeList>
                <Identifier><StringValue>cl-001</StringValue></Identifier>
                <ObjectName>Employment Codes</ObjectName>
                <CodeList_has_Code>
                    <Identifier><StringValue>code-001</StringValue></Identifier>
                </CodeList_has_Code>
            </CodeList>
            <Code>
                <Identifier><StringValue>code-001</StringValue></Identifier>
                <ObjectName>EMP01</ObjectName>
                <Notation>1</Notation>
                <Code_denotes_Category>
                    <Identifier><StringValue>cat-001</StringValue></Identifier>
                </Code_denotes_Category>
            </Code>
            <StatisticalClassification>
                <Identifier><StringValue>sc-001</StringValue></Identifier>
                <ObjectName>ISCO-08</ObjectName>
                <LabelForDisplay>International Standard Classification</LabelForDisplay>
                <Version>2008</Version>
            </StatisticalClassification>
            <InstanceVariable>
                <Identifier><StringValue>iv-001</StringValue></Identifier>
                <ObjectName>emp_status</ObjectName>
                <LabelForDisplay>Employment Status</LabelForDisplay>
            </InstanceVariable>
            <WideDataStructure>
                <Identifier><StringValue>ds-001</StringValue></Identifier>
                <ObjectName>Survey Structure</ObjectName>
            </WideDataStructure>
            <WideDataSet>
                <Identifier><StringValue>dset-001</StringValue></Identifier>
                <ObjectName>Labour Force Survey 2024</ObjectName>
                <DataSet_isStructuredBy_DataStructure>
                    <Identifier><StringValue>ds-001</StringValue></Identifier>
                </DataSet_isStructuredBy_DataStructure>
            </WideDataSet>
        </Wrapper>
        """,
        encoding="utf-8",
    )
    return xml


def _parse(path: Path, chunk_size: int = 500) -> tuple[list[GraphChunk], ParseReport]:
    report = ParseReport()
    return list(ir.parse(path, dataset_id="ds1", chunk_size=chunk_size, report=report)), report


def _nodes(chunks: list[GraphChunk]) -> list[Node]:
    return [node for chunk in chunks for node in chunk.nodes]


def _by_id(chunks: list[GraphChunk]) -> dict[str, Node]:
    return {str(n.properties["ddi_id"]): n for n in _nodes(chunks) if "ddi_id" in n.properties}


def _edges(chunks: list[GraphChunk]) -> set[tuple[str, str, str]]:
    """Return ``(type, start ID, end ID)`` for each relationship between nodes with IDs."""
    ids = {n.key: str(n.properties["ddi_id"]) for n in _nodes(chunks) if "ddi_id" in n.properties}
    return {
        (rel.type, ids[rel.start], ids[rel.end])
        for chunk in chunks
        for rel in chunk.relationships
        if rel.start in ids and rel.end in ids
    }


# ============================================================================
# DDI-C 2.6
# ============================================================================


@pytest.mark.parametrize(
    ("label", "id_", "name", "value"),
    [
        ("NCube", "nc1", "label", Text("Income by Age")),
        ("NCubeGroup", "ncg1", "label", Text("Demographic Cubes")),
        ("DocumentDescription", "doc1", "title", Text("Codebook Document")),
        ("SampleFrame", "sf1", "label", Text("Population Frame 2020")),
        ("QualityStatement", "qs1", "standard", "ISO 8000"),
        ("StudyAuthorization", "sa1", "authorization_statement", Text("Approved")),
        ("StudyDevelopment", "sd1", "activity_type", "pilot_testing"),
        ("ExPostEvaluation", "epe1", "completion_date", "2024-01-01"),
    ],
)
def test_each_ddi_c26_element_is_a_node(
    sample_ddi_c26: Path, label: str, id_: str, name: str, value: Value
) -> None:
    node = _by_id(_parse(sample_ddi_c26)[0])[id_]
    assert node.label == label
    assert node.identity == urn.Scoped("ds1", id_)
    assert node.properties[name] == value


def test_an_ncube_group_groups_its_ncube(sample_ddi_c26: Path) -> None:
    assert ("GROUPS", "ncg1", "nc1") in _edges(_parse(sample_ddi_c26)[0])


def test_a_ddi_c26_file_is_codebook(sample_ddi_c26: Path) -> None:
    assert detect_ddi_format(sample_ddi_c26) == "codebook"


# ============================================================================
# DDI-CDI 1.0
# ============================================================================


@pytest.mark.parametrize(
    ("root", "flavor"),
    [
        ('<Wrapper xmlns="http://ddi-cdi/1.0"/>', "cdi"),
        ('<Concept xmlns="http://ddi-cdi/1.0"/>', "cdi"),
    ],
)
def test_a_wrapper_or_a_cdi_namespace_is_cdi(tmp_path: Path, root: str, flavor: str) -> None:
    path = tmp_path / "root.xml"
    path.write_text(root, encoding="utf-8")
    assert detect_ddi_format(path) == flavor


@pytest.mark.parametrize(
    ("label", "id_", "properties"),
    [
        ("CDIConcept", "concept-001", {"name": Text("Employment Status")}),
        ("CDIAgent", "org-001", {"name": Text("Statistics Canada"), "agent_type": "Organization"}),
        ("CDIAgent", "ind-001", {"agent_type": "Individual"}),
        ("CDICategory", "cat-001", {"label": Text("Employed")}),
        ("CDICodeList", "cl-001", {"name": Text("Employment Codes")}),
        ("CDICode", "code-001", {"name": Text("EMP01"), "value": "1"}),
        ("CDIStatisticalClassification", "sc-001", {"name": Text("ISCO-08")}),
        ("CDIInstanceVariable", "iv-001", {"name": Text("emp_status")}),
        ("CDIDataStructure", "ds-001", {"structure_type": "wide"}),
        ("CDIDataSet", "dset-001", {"dataset_type": "wide"}),
    ],
)
def test_each_cdi_entity_is_a_node(
    sample_cdi_xml: Path, label: str, id_: str, properties: dict[str, Value]
) -> None:
    node = _by_id(_parse(sample_cdi_xml)[0])[id_]
    assert node.label == label
    assert node.identity == urn.Scoped("ds1", id_)
    assert {name: node.properties.get(name) for name in properties} == properties


def test_cdi_associations_are_relationships(sample_cdi_xml: Path) -> None:
    assert _edges(_parse(sample_cdi_xml)[0]) == {
        ("HAS_CODE", "cl-001", "code-001"),
        ("DENOTES", "code-001", "cat-001"),
        ("IS_STRUCTURED_BY", "dset-001", "ds-001"),
    }


def test_an_empty_wrapper_holds_only_the_dataset(tmp_path: Path) -> None:
    xml = tmp_path / "empty_cdi.xml"
    xml.write_text('<Wrapper xmlns="http://ddi-cdi/1.0"></Wrapper>')
    assert [node.label for node in _nodes(_parse(xml)[0])] == ["Dataset"]


def test_chunks_hold_at_most_chunk_size_nodes(tmp_path: Path) -> None:
    entities = "".join(
        f"<Concept><Identifier><StringValue>c-{i:03d}</StringValue></Identifier></Concept>"
        for i in range(15)
    )
    xml = tmp_path / "many_cdi.xml"
    xml.write_text(f'<Wrapper xmlns="http://ddi-cdi/1.0">{entities}</Wrapper>')
    chunks, _report = _parse(xml, chunk_size=5)
    assert len(chunks) > 3
    assert all(len(chunk.nodes) <= 5 for chunk in chunks)
    assert len(_nodes(chunks)) == 16


def test_a_duplicate_cdi_id_keeps_the_first_and_is_reported(tmp_path: Path) -> None:
    xml = tmp_path / "dup_cdi.xml"
    xml.write_text(
        """
        <Wrapper xmlns="http://ddi-cdi/1.0">
            <Concept>
                <Identifier><StringValue>dup-001</StringValue></Identifier>
                <ObjectName>First</ObjectName>
            </Concept>
            <Concept>
                <Identifier><StringValue>dup-001</StringValue></Identifier>
                <ObjectName>Duplicate</ObjectName>
            </Concept>
        </Wrapper>
        """
    )
    chunks, report = _parse(xml)
    concepts = [node for node in _nodes(chunks) if node.label == "CDIConcept"]
    assert [node.properties["name"] for node in concepts] == [Text("First")]
    assert [conflict.key for conflict in report.conflicts] == [concepts[0].key]
