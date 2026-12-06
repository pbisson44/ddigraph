"""The upgrade recipe turns a graph ddigraph 0.5.1 loaded into the graph 0.6 loads.

The test installs ddigraph 0.5.1 from PyPI into a throwaway venv (``uv venv``
and ``uv pip install``), and with its CLI bootstraps the server and loads a
Codebook, a DDI-L and a DDI-CDI fixture, each with a ``--dataset-id``. A
user then sets a property of their own on a 0.5 Variable, a DDI-L Category
and a Dataset node, and adds a node of their own. The recipe runs with this
tree's code:

1. ``ddigraph bootstrap --drop-legacy --dry-run`` lists the 0.5 constraints
   and drops nothing.
2. ``ddigraph bootstrap --drop-legacy``, then ``ddigraph bootstrap``.
3. Each file is loaded again with its old ``--dataset-id``.
4. :data:`COPY_USER_PROPERTIES` copies each property 0.5 never wrote from
   an old node to its new one, :data:`DELETE_OLD_NODES` deletes the nodes
   0.5 wrote, and :data:`COUNT_OLD_NODES` finds none left.

The user's own node is kept. Once it is deleted, what
:class:`~ddigraph.lens.neo4j.Neo4jLens` reads back must equal a fresh 0.6
load of the same files into an emptied database, and so must every node's
properties, but for the user's three, each on the new node of its old one.

It is live: it empties the server ``DOCS_NEO4J_URI`` names
(``DOCS_NEO4J_AUTH`` gives ``user/password``, default ``neo4j/password``),
so point it only at one you can empty. It skips when that is unset, when uv
is not installed, or when PyPI cannot be reached.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from neo4j import Driver, GraphDatabase

from ddigraph.cli import main
from ddigraph.conform import canonical, diff
from ddigraph.lens.neo4j import Neo4jLens

pytestmark = pytest.mark.live

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
_USER, _, _PASSWORD = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
FIXTURES = Path(__file__).parent / "fixtures"

#: Each file, and the dataset it is loaded into.
FILES = {"codebook_sample.xml": "cb", "fragment_instance.xml": "fi", "cdi_sample.xml": "cdi"}

#: Every node property ddigraph 0.5.x writes: the fields of its Codebook and DDI-CDI
#: records, the properties its Cypher sets, and those of its DDI-L fragments.
WRITTEN_BY_0_5 = """
    abbreviation abstract access_condition_id access_policy_id activity_type agency agent_type
    authorization_id authorization_statement authors bibliographic category_count
    category_group_id category_id category_ids category_label cdi_id citation_id code
    code_count code_list_id code_scheme_id comparison_id comparison_type completion_date
    component_type concept condition construct_count construct_id construct_type contributor_id
    control_construct_reference control_construct_references coverage_id coverage_type
    dataset_id dataset_name dataset_type ddi_id description development_id
    development_results_references doc_id domain_type element_tag element_type end_date
    entity_type evaluation_id event_id external_instrument_locations external_references
    fielded_languages file_id fragment_id funding_id grant_number group_id id identifiable_id
    instrument_id instrument_type label language logical_record_id material_id measurement_text
    name ncube_group_id ncube_id ncube_ids note_id organization_id parent_flow_id
    parent_grid_id parent_question_id physical_structure_id policy_type processing_event_id
    producer quality_id question_flow_id question_grid_id question_id question_item_id
    question_text rationale referenced_construct_id representation_id representation_type
    represented_variable_id response_type reusable_agency reusable_id reusable_type_of_object
    reusable_urn reusable_version role sample_frame_id sampling_id series_id software_id
    standard start_date structure_type study_id text title universe_id uri urn value
    var_group_id variable_id variable_ids version weight_id
""".split()

#: Every label ddigraph 0.5.x gives a node: those of its Codebook and DDI-CDI records, the
#: Dataset, and the DDI-L elements it knows. Any other DDI-L element has its tag as its label,
#: and every 0.5 DDI-L node has a ``fragment_id``.
LABELS_OF_0_5 = """
    Access AccessCondition AccessPolicy ActionToMinimizeLosses AggregationVariables
    ApprovalReview ApprovalReviewDocument Archive Attribute AuthorizedSource CDIActivity
    CDIAgent CDICategory CDICategorySet CDIClassificationFamily CDIClassificationIndex
    CDIClassificationItem CDIClassificationSeries CDICode CDICodeList CDIConcept
    CDIConceptMap CDIConceptSystem CDIConceptSystemCorrespondence CDIConceptualVariable
    CDICorrespondenceTable CDIDataSet CDIDataStore CDIDataStructure
    CDIDataStructureComponent CDIInstanceVariable CDILogicalRecord CDIPhysicalDataSet
    CDIPhysicalRecordSegment CDIPopulation CDIProcessingAgent CDIRepresentedVariable
    CDIStatisticalClassification CDIUnitType CDIUniverse CDIValueDomain
    CDIVariableRelationship Category CategoryGroup CategoryMap CategoryScheme Citation
    ClassificationCorrespondenceTable ClassificationFamily ClassificationIndex
    ClassificationItem ClassificationLevel ClassificationSeries Code CodeList CodeListGroup
    CodeListScheme CodeScheme CognitiveExpertReviewActivity CognitiveInterviewActivity
    Collection CollectionEvent CollectionInstrument CollectionSituation Comparison
    ComputationItem Concept ConceptGroup ConceptMap ConceptScheme ConceptualComponent
    ConceptualVariable ConceptualVariableGroup ConceptualVariableScheme
    ContentReviewActivity Contributor ContributorRole ControlConstruct ControlConstructGroup
    ControlConstructScheme CoordinateRegion Coverage DDIGenericIdentifiable DDIInstance
    DDIProfile DataCaptureDevelopment DataCollection DataCollectionEvent
    DataCollectionMethodology DataFile DataRelationship DataSet Dataset DefaultAccess
    DevelopmentActivity DevelopmentActivityGroup DevelopmentActivityScheme
    DevelopmentImplementation DevelopmentPlan DevelopmentResults DevelopmentStep
    DeviationFromSampleDesign DocumentDescription Embargo ExPostEvaluation
    FocusGroupActivity Funding FundingDocument GeneralInstruction GenerationInstruction
    GeographicLevel GeographicLocation GeographicLocationGroup GeographicLocationScheme
    GeographicStructure GeographicStructureGroup GeographicStructureScheme
    GrossFileStructure GrossRecordStructure Group IfThenElse InParameter Individual
    InformationClassification Instruction InstructionGroup Instrument InstrumentGroup
    InstrumentScheme InterviewerInstructionScheme ItemMap LifecycleEvent LocalGroupContent
    LocalHoldingPackage LocalResourcePackageContent LocalStudyUnitContent LocationValue
    LogicalProduct LogicalRecord Loop ManagedDateTimeRepresentation ManagedItemMap
    ManagedMissingValuesRepresentation ManagedNumericRepresentation
    ManagedRepresentationGroup ManagedRepresentationScheme ManagedScaleRepresentation
    ManagedTextRepresentation MeasureDefinition MeasurementConstruct MeasurementGroup
    MeasurementItem MeasurementScheme Methodology MethodologyNote ModeOfCollection NCube
    NCubeGroup NCubeInstance NCubeScheme Organization OrganizationGroup OrganizationScheme
    OtherMaterial OtherMaterialGroup OtherMaterialScheme OutParameter PhysicalDataProduct
    PhysicalInstance PhysicalInstanceGroup PhysicalRecordSegment PhysicalStructure
    PhysicalStructureGroup PhysicalStructureScheme PretestActivity ProcessingEvent
    ProcessingEventGroup ProcessingEventScheme ProcessingInstructionGroup
    ProcessingInstructionScheme QualityScheme QualityStandard QualityStandardGroup
    QualityStatement QualityStatementGroup Question QuestionBlock QuestionConstruct
    QuestionFlow QuestionGrid QuestionGroup QuestionItem QuestionMap QuestionScheme
    RecordLayout RecordLayoutGroup RecordLayoutScheme RecordRelationship Relation
    RepeatUntil RepeatWhile Representation RepresentationMap RepresentedVariable
    RepresentedVariableGroup RepresentedVariableScheme ResourcePackage Sample SampleFrame
    SampleFrameAccess SampleStep SamplingInformationGroup SamplingInformationScheme
    SamplingPlan SamplingProcedure SamplingStage Sequence Series Software SpatialCoverage
    Split SplitJoin StandardWeight StatementItem StatisticalClassification Study
    StudyAuthorization StudyDevelopment StudyUnit SubUniverseClass TemporalCoverage
    TimeMethod TopicalCoverage TranslationActivity UnitType UnitTypeGroup UnitTypeScheme
    Universe UniverseGroup UniverseMap UniverseScheme VarGroup Variable VariableGroup
    VariableMap VariableScheme VariableStatistics Weight Weighting WeightingMethodology
""".split()

#: The nodes 0.5 wrote: not ``:DDINode``, and a 0.5 label or a ``fragment_id``.
_OLD_NODES = """MATCH (old) WHERE NOT old:DDINode
  AND (old.fragment_id IS NOT NULL OR any(label IN labels(old) WHERE label IN $labels))"""

#: Copy what a user added to each 0.5 node, every property not in ``$written``, to the 0.6
#: node it became, unless that node has the property. A 0.5 Dataset node is the 0.6 one of
#: its ``id``; a DDI-L node, the node of its agency, ID and version; a Codebook node, the
#: node whose ``ddi_id`` is its ``id`` in a dataset it is in.
COPY_USER_PROPERTIES = (
    _OLD_NODES
    + """
CALL (old) {
  MATCH (new:DDINode:Dataset {dataset_id: old.id}) WHERE old:Dataset
  RETURN new
  UNION
  MATCH (new:DDINode {ddi_id: old.ddi_id, agency: old.agency, version: old.version})
  WHERE old.fragment_id IS NOT NULL
  RETURN new
  UNION
  MATCH (old)-[:IN_DATASET]->(home:Dataset)
  MATCH (new:DDINode {ddi_id: old.id})-[:IN_DATASET]->(:DDINode:Dataset {dataset_id: home.id})
  RETURN new
}
UNWIND [name IN keys(old) WHERE NOT name IN $written AND new[name] IS NULL] AS name
SET new[name] = old[name]
RETURN new.key AS key, name
"""
)

#: Delete every node 0.5 wrote, 10,000 to a transaction; run it outside a transaction.
DELETE_OLD_NODES = _OLD_NODES + "\nCALL (old) { DETACH DELETE old } IN TRANSACTIONS OF 10000 ROWS"

#: Count the nodes 0.5 wrote that are left: there must be none.
COUNT_OLD_NODES = _OLD_NODES + "\nRETURN count(old) AS left"

_SHOW_SCHEMA = (
    "SHOW CONSTRAINTS YIELD name RETURN name",
    "SHOW INDEXES YIELD name, type, owningConstraint\n"
    "WHERE type <> 'LOOKUP' AND owningConstraint IS NULL RETURN name",
)


def _pypi_reachable() -> bool:
    try:
        with urllib.request.urlopen("https://pypi.org/simple/ddigraph/", timeout=15):
            return True
    except OSError:
        return False


@pytest.fixture(scope="module")
def old_ddigraph(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Install ddigraph 0.5.1 from PyPI into a venv of its own, and return its CLI."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to a Neo4j 5 server it may empty")
    if shutil.which("uv") is None:
        pytest.skip("needs uv to install ddigraph 0.5.1")
    if not _pypi_reachable():
        pytest.skip("PyPI cannot be reached, so ddigraph 0.5.1 cannot be installed")
    venv = tmp_path_factory.mktemp("ddigraph-0.5.1") / "venv"
    scripts = venv / ("Scripts" if os.name == "nt" else "bin")
    subprocess.run(["uv", "venv", "--quiet", "--python", sys.executable, str(venv)], check=True)
    python = scripts / "python"
    subprocess.run(
        ["uv", "pip", "install", "--quiet", "--python", str(python), "ddigraph==0.5.1"],
        check=True,
    )
    return scripts / "ddigraph"


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    assert _LIVE_URI is not None
    with GraphDatabase.driver(_LIVE_URI, auth=(_USER, _PASSWORD)) as driver:
        yield driver


@pytest.fixture
def connected(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point this tree's CLI at the live server."""
    assert _LIVE_URI is not None
    for name, value in {"URI": _LIVE_URI, "USER": _USER, "PASSWORD": _PASSWORD}.items():
        monkeypatch.setenv(f"DDIGRAPH_NEO4J_{name}", value)


def _old(cli: Path, *args: str) -> None:
    """Run ddigraph 0.5.1's CLI on the live server, with none of this tree's settings."""
    env = {name: value for name, value in os.environ.items() if not name.startswith("DDIGRAPH_")}
    env.pop("PYTHONPATH", None)
    assert _LIVE_URI is not None
    env |= {
        "DDIGRAPH_NEO4J_URI": _LIVE_URI,
        "DDIGRAPH_NEO4J_USER": _USER,
        "DDIGRAPH_NEO4J_PASSWORD": _PASSWORD,
    }
    subprocess.run([str(cli), *args], env=env, check=True, capture_output=True)


def _schema(driver: Driver) -> set[str]:
    """Return the names of the constraints and of the indexes no constraint owns."""
    return {
        record["name"] for query in _SHOW_SCHEMA for record in driver.execute_query(query).records
    }


def _empty(driver: Driver) -> None:
    """Delete every node, constraint and index but the lookup ones."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    for record in driver.execute_query(_SHOW_SCHEMA[0]).records:
        driver.execute_query(f"DROP CONSTRAINT `{record['name'].replace('`', '``')}`")
    for record in driver.execute_query(_SHOW_SCHEMA[1]).records:
        driver.execute_query(f"DROP INDEX `{record['name'].replace('`', '``')}`")


def _load_each_file() -> None:
    for name, dataset_id in FILES.items():
        main(["load", str(FIXTURES / name), "--dataset-id", dataset_id])


def _dump(driver: Driver) -> tuple[dict[str, Any], list[Any]]:
    """Return every node's labels and properties by key, and every relationship, sorted."""
    nodes = driver.execute_query(
        "MATCH (n) RETURN n.key AS key, labels(n) AS labels, properties(n) AS properties"
    ).records
    edges = driver.execute_query(
        "MATCH (a)-[r]->(b) RETURN a.key AS start, type(r) AS type, b.key AS end,"
        " properties(r) AS properties"
    ).records
    return (
        {record["key"]: (sorted(record["labels"]), record["properties"]) for record in nodes},
        sorted(((r["start"], r["type"], r["end"], r["properties"]) for r in edges), key=repr),
    )


#: What a user sets on a 0.5 node of each kind: a Codebook Variable, a DDI-L Category and a
#: Dataset. The 0.6 node it must reach: its ``ddi_id`` (or ``dataset_id``) and its label.
_USER_PROPERTIES = {
    "MATCH (n:Variable {id: 'v1'}) SET n.note = 'checked by hand'": ("v1", "Variable", "note"),
    "MATCH (n:Category {fragment_id: 'urn:ddi:test.org:cat1:1.0'}) SET n.reviewed = true": (
        "cat1",
        "Category",
        "reviewed",
    ),
    "MATCH (n:Dataset {id: 'cb'}) SET n.owner = 'survey team'": ("cb", "Dataset", "owner"),
}


@pytest.mark.usefixtures("connected")
def test_the_recipe_migrates_a_0_5_graph_to_the_graph_0_6_loads(
    old_ddigraph: Path, driver: Driver, capsys: pytest.CaptureFixture[str]
) -> None:
    _empty(driver)
    _old(old_ddigraph, "bootstrap")
    for name, dataset_id in FILES.items():
        _old(old_ddigraph, "load", str(FIXTURES / name), "--dataset-id", dataset_id)
    for statement in _USER_PROPERTIES:
        assert driver.execute_query(statement).summary.counters.properties_set == 1, statement
    added = {name: (ddi_id, label) for ddi_id, label, name in _USER_PROPERTIES.values()}
    old_names = driver.execute_query("MATCH (n) UNWIND keys(n) AS name RETURN DISTINCT name")
    assert {record["name"] for record in old_names.records} - set(WRITTEN_BY_0_5) == set(added)
    every = driver.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"]
    assert driver.execute_query(COUNT_OLD_NODES, labels=LABELS_OF_0_5).records[0]["left"] == every
    driver.execute_query("CREATE (:Note {text: 'not from ddigraph'})")
    legacy = _schema(driver)
    assert legacy and not any(name.startswith("ddigraph_") for name in legacy)
    capsys.readouterr()

    main(["bootstrap", "--drop-legacy", "--dry-run"])
    listed = capsys.readouterr().out
    assert _schema(driver) == legacy, "a dry run dropped something"
    assert all(f"`{name}`" in listed for name in legacy)
    main(["bootstrap", "--drop-legacy"])
    main(["bootstrap"])
    assert all(name.startswith("ddigraph_") for name in _schema(driver))
    _load_each_file()
    copied = driver.execute_query(
        COPY_USER_PROPERTIES, written=WRITTEN_BY_0_5, labels=LABELS_OF_0_5
    ).records
    with driver.session() as session:
        session.run(DELETE_OLD_NODES, labels=LABELS_OF_0_5).consume()
    left = driver.execute_query(COUNT_OLD_NODES, labels=LABELS_OF_0_5).records
    notes = driver.execute_query("MATCH (n:Note) WITH n, n.text AS text DELETE n RETURN text")

    assert left[0]["left"] == 0
    assert [record["text"] for record in notes.records] == ["not from ddigraph"]
    migrated, (migrated_nodes, migrated_edges) = canonical(Neo4jLens(driver).read()), _dump(driver)
    assert sorted(record["name"] for record in copied) == sorted(added)
    for record in copied:
        labels, properties = migrated_nodes[record["key"]]
        ddi_id, label = added[record["name"]]
        assert label in labels
        assert properties.get("ddi_id", properties.get("dataset_id")) == ddi_id
        del properties[record["name"]]

    driver.execute_query("MATCH (n) DETACH DELETE n")
    _load_each_file()
    fresh = canonical(Neo4jLens(driver).read())

    assert diff(fresh, migrated) == []
    assert (migrated_nodes, migrated_edges) == _dump(driver)
