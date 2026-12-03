"""Generated graph model: labels, owned properties, relationships, DDL and Cypher.

Auto-generated from ``src/ddigraph/mm/overlay/*.toml`` by
``scripts/generate_schema_definitions.py``. Do not edit by hand.

Re-run::

    python scripts/generate_schema_definitions.py

to regenerate after changing the spec.

Every node is ``:DDINode`` plus its label, merged on ``key``. A label
is named by its flavor and its name, as a label can belong to two flavors;
a relationship end is ``flavor.Label``, or a flavor for all its labels.
Each statement reads one parameter, ``$rows``, a list of maps:

* :data:`NODE_CYPHER`, per flavor and label: ``key``, ``identity``,
  ``content_hash`` and every owned property. A ``text`` property ``p`` is
  two columns, ``p`` (its value) and ``p_lang`` (its language). A column
  missing from a row removes its property, other properties are never
  touched, and a stub with the same key is filled in place.
* :data:`STUB_CYPHER`, per label: ``key``, ``identity`` and
  ``unresolved_reason``. It creates an ``:Unresolved`` stub, and leaves
  a node that already exists as it is.
* :data:`RELATIONSHIP_CYPHER`, per type: the ``start`` and ``end`` keys,
  ``ordinal`` for an ordered type, ``resolution`` and every owned property.
  Both ends must exist.
"""

from typing import Literal, NamedTuple


class Property(NamedTuple):
    """A property a lens owns."""

    name: str
    type: Literal["str", "int", "float", "bool", "text", "list"]
    required: bool


class Relationship(NamedTuple):
    """A relationship type; an end is ``flavor.Label`` or a flavor."""

    type: str
    start: tuple[str, ...]
    end: tuple[str, ...]
    ordered: bool
    properties: tuple[Property, ...]


NODE_LABEL = "DDINode"
STUB_LABEL = "Unresolved"

# The SHA-256 of the metamodel files (src/ddigraph/mm/model/*.yaml) the
# generated tables come from: ddigraph.mm.model.model_hash(). A store
# manifest records it.
MODEL_HASH: str = "b1dc9e29aedab5a41e82b4dadf889b2cd81317a1602761aeca89cc9f745b75bc"

# The identity kinds of each flavor, in the order they are tried.
IDENTITY: dict[str, tuple[str, ...]] = {
    "cdi": ("urn", "scoped"),
    "cdi11": ("urn", "scoped"),
    "codebook": ("scoped", "derived"),
    "lifecycle": ("urn",),
    "lifecycle4": ("urn",),
    "system": ("scoped",),
}

# The labels of each flavor.
LABELS: dict[str, tuple[str, ...]] = {
    "cdi": (
        "CDIActivity",
        "CDIAgent",
        "CDICategory",
        "CDICategorySet",
        "CDIClassificationFamily",
        "CDIClassificationIndex",
        "CDIClassificationItem",
        "CDIClassificationSeries",
        "CDICode",
        "CDICodeList",
        "CDIConcept",
        "CDIConceptMap",
        "CDIConceptSystem",
        "CDIConceptSystemCorrespondence",
        "CDIConceptualVariable",
        "CDICorrespondenceTable",
        "CDIDataSet",
        "CDIDataStore",
        "CDIDataStructure",
        "CDIInstanceVariable",
        "CDILogicalRecord",
        "CDIPhysicalDataSet",
        "CDIPhysicalRecordSegment",
        "CDIPopulation",
        "CDIProcessingAgent",
        "CDIRepresentedVariable",
        "CDIStatisticalClassification",
        "CDIUnitType",
        "CDIUniverse",
        "CDIValueDomain",
        "CDIVariableRelationship",
        "CDIDataStructureComponent",
        "CDIGenericEntity",
    ),
    "cdi11": (
        "CDIActivity",
        "CDIAgent",
        "CDICategory",
        "CDICategorySet",
        "CDIClassificationFamily",
        "CDIClassificationIndex",
        "CDIClassificationItem",
        "CDIClassificationSeries",
        "CDICode",
        "CDICodeList",
        "CDIConcept",
        "CDIConceptMap",
        "CDIConceptSystem",
        "CDIConceptSystemCorrespondence",
        "CDIConceptualVariable",
        "CDICorrespondenceTable",
        "CDIDataSet",
        "CDIDataStructure",
        "CDIDataStructureComponent",
        "CDIInstanceVariable",
        "CDILogicalRecord",
        "CDILogicalRecordRepository",
        "CDIPhysicalDataSet",
        "CDIPopulation",
        "CDIProcessingAgent",
        "CDIRepresentedVariable",
        "CDISegment",
        "CDIStatisticalClassification",
        "CDIUnitType",
        "CDIUniverse",
        "CDIValueDomain",
        "CDIVariableRelationship",
        "CDIGenericEntity",
    ),
    "codebook": (
        "Study",
        "Variable",
        "Question",
        "QuestionItem",
        "QuestionGrid",
        "QuestionFlow",
        "Concept",
        "Universe",
        "Category",
        "CodeScheme",
        "CodeList",
        "DataFile",
        "Organization",
        "Series",
        "Group",
        "VarGroup",
        "CategoryGroup",
        "DataCollectionEvent",
        "LogicalRecord",
        "PhysicalStructure",
        "OtherMaterial",
        "SamplingProcedure",
        "Weight",
        "Representation",
        "MethodologyNote",
        "ProcessingEvent",
        "Software",
        "AccessCondition",
        "Citation",
        "Coverage",
        "Funding",
        "Contributor",
        "CollectionInstrument",
        "ControlConstruct",
        "RepresentedVariable",
        "Comparison",
        "AccessPolicy",
        "NCube",
        "NCubeGroup",
        "DocumentDescription",
        "SampleFrame",
        "QualityStatement",
        "StudyAuthorization",
        "StudyDevelopment",
        "ExPostEvaluation",
        "DDIGenericIdentifiable",
    ),
    "lifecycle": (
        "Access",
        "ActionToMinimizeLosses",
        "AggregationVariables",
        "ApprovalReview",
        "ApprovalReviewDocument",
        "Archive",
        "Attribute",
        "AuthorizedSource",
        "Category",
        "CategoryGroup",
        "CategoryMap",
        "CategoryScheme",
        "ClassificationCorrespondenceTable",
        "ClassificationFamily",
        "ClassificationIndex",
        "ClassificationItem",
        "ClassificationLevel",
        "ClassificationSeries",
        "Code",
        "CodeList",
        "CodeListGroup",
        "CodeListScheme",
        "CognitiveExpertReviewActivity",
        "CognitiveInterviewActivity",
        "Collection",
        "CollectionEvent",
        "CollectionSituation",
        "Comparison",
        "ComputationItem",
        "Concept",
        "ConceptGroup",
        "ConceptMap",
        "ConceptScheme",
        "ConceptualComponent",
        "ConceptualVariable",
        "ConceptualVariableGroup",
        "ConceptualVariableScheme",
        "ContentReviewActivity",
        "ControlConstructGroup",
        "ControlConstructScheme",
        "CoordinateRegion",
        "DDIInstance",
        "DDIProfile",
        "DataCaptureDevelopment",
        "DataCollection",
        "DataCollectionMethodology",
        "DataRelationship",
        "DataSet",
        "DefaultAccess",
        "DevelopmentActivity",
        "DevelopmentActivityGroup",
        "DevelopmentActivityScheme",
        "DevelopmentImplementation",
        "DevelopmentPlan",
        "DevelopmentResults",
        "DevelopmentStep",
        "DeviationFromSampleDesign",
        "Embargo",
        "FocusGroupActivity",
        "FundingDocument",
        "GeneralInstruction",
        "GenerationInstruction",
        "GeographicLevel",
        "GeographicLocation",
        "GeographicLocationGroup",
        "GeographicLocationScheme",
        "GeographicStructure",
        "GeographicStructureGroup",
        "GeographicStructureScheme",
        "GrossFileStructure",
        "GrossRecordStructure",
        "Group",
        "Identifiable",
        "IfThenElse",
        "InParameter",
        "Individual",
        "InformationClassification",
        "Instruction",
        "InstructionGroup",
        "Instrument",
        "InstrumentGroup",
        "InstrumentScheme",
        "InterviewerInstructionScheme",
        "ItemMap",
        "LifecycleEvent",
        "LocalGroupContent",
        "LocalHoldingPackage",
        "LocalResourcePackageContent",
        "LocalStudyUnitContent",
        "LocationValue",
        "LogicalProduct",
        "LogicalRecord",
        "Loop",
        "ManagedDateTimeRepresentation",
        "ManagedItemMap",
        "ManagedMissingValuesRepresentation",
        "ManagedNumericRepresentation",
        "ManagedRepresentationGroup",
        "ManagedRepresentationScheme",
        "ManagedScaleRepresentation",
        "ManagedTextRepresentation",
        "MeasureDefinition",
        "MeasurementConstruct",
        "MeasurementGroup",
        "MeasurementItem",
        "MeasurementScheme",
        "Methodology",
        "ModeOfCollection",
        "NCube",
        "NCubeGroup",
        "NCubeInstance",
        "NCubeScheme",
        "Organization",
        "OrganizationGroup",
        "OrganizationScheme",
        "OtherMaterial",
        "OtherMaterialGroup",
        "OtherMaterialScheme",
        "OutParameter",
        "PhysicalDataProduct",
        "PhysicalInstance",
        "PhysicalInstanceGroup",
        "PhysicalRecordSegment",
        "PhysicalStructure",
        "PhysicalStructureGroup",
        "PhysicalStructureScheme",
        "PretestActivity",
        "ProcessingEvent",
        "ProcessingEventGroup",
        "ProcessingEventScheme",
        "ProcessingInstructionGroup",
        "ProcessingInstructionScheme",
        "QualityScheme",
        "QualityStandard",
        "QualityStandardGroup",
        "QualityStatement",
        "QualityStatementGroup",
        "QuestionBlock",
        "QuestionConstruct",
        "QuestionGrid",
        "QuestionGroup",
        "QuestionMap",
        "QuestionScheme",
        "RecordLayout",
        "RecordLayoutGroup",
        "RecordLayoutScheme",
        "RecordRelationship",
        "Relation",
        "RepeatUntil",
        "RepeatWhile",
        "RepresentationMap",
        "RepresentedVariable",
        "RepresentedVariableGroup",
        "RepresentedVariableScheme",
        "ResourcePackage",
        "Sample",
        "SampleFrame",
        "SampleFrameAccess",
        "SampleStep",
        "SamplingInformationGroup",
        "SamplingInformationScheme",
        "SamplingPlan",
        "SamplingProcedure",
        "SamplingStage",
        "Sequence",
        "SpatialCoverage",
        "Split",
        "SplitJoin",
        "StandardWeight",
        "StatementItem",
        "StatisticalClassification",
        "StudyUnit",
        "SubUniverseClass",
        "TemporalCoverage",
        "TimeMethod",
        "TopicalCoverage",
        "TranslationActivity",
        "UnitType",
        "UnitTypeGroup",
        "UnitTypeScheme",
        "Universe",
        "UniverseGroup",
        "UniverseMap",
        "UniverseScheme",
        "Variable",
        "VariableGroup",
        "VariableMap",
        "VariableScheme",
        "VariableStatistics",
        "Weighting",
        "WeightingMethodology",
        "QuestionItem",
    ),
    "lifecycle4": (
        "Access",
        "ActionToMinimizeLosses",
        "AggregationVariables",
        "ApprovalReview",
        "Archive",
        "Attribute",
        "AuthorizedSource",
        "Category",
        "CategoryGroup",
        "CategoryScheme",
        "ClassificationCorrespondenceTable",
        "ClassificationFamily",
        "ClassificationIndex",
        "ClassificationItem",
        "ClassificationLevel",
        "ClassificationSeries",
        "Code",
        "CodeList",
        "CodeListGroup",
        "CodeListScheme",
        "CognitiveExpertReviewActivity",
        "CognitiveInterviewActivity",
        "CollectionEvent",
        "CollectionSituation",
        "Comparison",
        "ComputationItem",
        "Concept",
        "ConceptGroup",
        "ConceptScheme",
        "ConceptualComponent",
        "ConceptualVariable",
        "ConceptualVariableGroup",
        "ConceptualVariableScheme",
        "ContentReviewActivity",
        "ControlConstructGroup",
        "ControlConstructScheme",
        "CoordinateRegion",
        "DDIInstance",
        "DDIProfile",
        "DataCaptureDevelopment",
        "DataCollection",
        "DataCollectionMethodology",
        "DataRelationship",
        "DataSet",
        "DefaultAccess",
        "DevelopmentActivityGroup",
        "DevelopmentActivityScheme",
        "DevelopmentImplementation",
        "DevelopmentPlan",
        "DevelopmentResults",
        "DevelopmentStep",
        "DeviationFromSampleDesign",
        "Embargo",
        "FocusGroupActivity",
        "GeneralInstruction",
        "GenerationInstruction",
        "GenericMap",
        "GeographicLevel",
        "GeographicLocation",
        "GeographicLocationGroup",
        "GeographicLocationScheme",
        "GeographicStructure",
        "GeographicStructureGroup",
        "GeographicStructureScheme",
        "GrossFileStructure",
        "GrossRecordStructure",
        "Group",
        "Identifiable",
        "IfThenElse",
        "InLineNCubeRecordLayout",
        "InParameter",
        "Individual",
        "InformationClassification",
        "Instruction",
        "InstructionGroup",
        "Instrument",
        "InstrumentGroup",
        "InstrumentScheme",
        "InterviewerInstructionScheme",
        "ItemMap",
        "LifecycleEvent",
        "LocalHoldingPackage",
        "LocationValue",
        "LogicalProduct",
        "LogicalRecord",
        "Loop",
        "ManagedCategoryRepresentation",
        "ManagedCodeRepresentation",
        "ManagedDateTimeRepresentation",
        "ManagedDistributionRepresentation",
        "ManagedExternalCategoryRepresentation",
        "ManagedGeographicLocationCodeRepresentation",
        "ManagedGeographicRepresentation",
        "ManagedGeographicStructureCodeRepresentation",
        "ManagedLocationRepresentation",
        "ManagedMissingValuesRepresentation",
        "ManagedNominalRepresentation",
        "ManagedNumericRepresentation",
        "ManagedRankingRepresentation",
        "ManagedRepresentationGroup",
        "ManagedRepresentationScheme",
        "ManagedScaleRepresentation",
        "ManagedTextRepresentation",
        "MeasureDefinition",
        "MeasurementConstruct",
        "MeasurementGroup",
        "MeasurementItem",
        "MeasurementScheme",
        "Methodology",
        "ModeOfCollection",
        "NCube",
        "NCubeGroup",
        "NCubeInstance",
        "NCubeInstanceI",
        "NCubeInstanceT",
        "NCubeScheme",
        "Organization",
        "OrganizationGroup",
        "OrganizationScheme",
        "OtherMaterial",
        "OtherMaterialGroup",
        "OtherMaterialScheme",
        "OutParameter",
        "PhysicalDataProduct",
        "PhysicalInstance",
        "PhysicalInstanceGroup",
        "PhysicalRecordSegment",
        "PhysicalStructure",
        "PhysicalStructureGroup",
        "PhysicalStructureScheme",
        "Population",
        "PopulationGroup",
        "PopulationScheme",
        "PretestActivity",
        "ProcessingEvent",
        "ProcessingEventGroup",
        "ProcessingEventScheme",
        "ProcessingInstructionGroup",
        "ProcessingInstructionScheme",
        "ProprietaryRecordLayout",
        "QualityScheme",
        "QualityStandard",
        "QualityStandardGroup",
        "QualityStatement",
        "QualityStatementGroup",
        "QuestionBlock",
        "QuestionConstruct",
        "QuestionGrid",
        "QuestionGroup",
        "QuestionItem",
        "QuestionScheme",
        "RecordLayout",
        "RecordLayoutGroup",
        "RecordLayoutScheme",
        "RecordRelationship",
        "Relation",
        "RepeatUntil",
        "RepeatWhile",
        "RepresentationMap",
        "RepresentedVariable",
        "RepresentedVariableGroup",
        "RepresentedVariableScheme",
        "ResourcePackage",
        "Sample",
        "SampleFrame",
        "SampleFrameAccess",
        "SampleStep",
        "SamplingInformationGroup",
        "SamplingInformationScheme",
        "SamplingPlan",
        "SamplingProcedure",
        "SamplingStage",
        "Sequence",
        "SpatialCoverage",
        "Split",
        "SplitJoin",
        "StandardWeight",
        "StatementItem",
        "StatisticalClassification",
        "StudyUnit",
        "SubUniverseClass",
        "TabularNCubeRecordLayout",
        "TemporalCoverage",
        "TimeMethod",
        "TopicalCoverage",
        "TranslationActivity",
        "UnitType",
        "UnitTypeGroup",
        "UnitTypeScheme",
        "Universe",
        "UniverseGroup",
        "UniverseScheme",
        "Variable",
        "VariableGroup",
        "VariableScheme",
        "VariableStatistics",
        "Weighting",
        "WeightingMethodology",
    ),
    "system": ("Dataset",),
}

# The role a derived identity names, by flavor and label.
ROLES: dict[tuple[str, str], str] = {
    ("codebook", "Study"): "study",
    ("codebook", "Variable"): "variable",
    ("codebook", "Question"): "question",
    ("codebook", "QuestionItem"): "question_item",
    ("codebook", "QuestionGrid"): "question_grid",
    ("codebook", "QuestionFlow"): "question_flow",
    ("codebook", "Concept"): "concept",
    ("codebook", "Universe"): "universe",
    ("codebook", "Category"): "category",
    ("codebook", "CodeScheme"): "code_scheme",
    ("codebook", "CodeList"): "code_list",
    ("codebook", "DataFile"): "data_file",
    ("codebook", "Organization"): "organization",
    ("codebook", "Series"): "series",
    ("codebook", "Group"): "group",
    ("codebook", "VarGroup"): "var_group",
    ("codebook", "CategoryGroup"): "category_group",
    ("codebook", "DataCollectionEvent"): "data_collection_event",
    ("codebook", "LogicalRecord"): "logical_record",
    ("codebook", "PhysicalStructure"): "physical_structure",
    ("codebook", "OtherMaterial"): "other_material",
    ("codebook", "SamplingProcedure"): "sampling_procedure",
    ("codebook", "Weight"): "weight",
    ("codebook", "Representation"): "representation",
    ("codebook", "MethodologyNote"): "methodology_note",
    ("codebook", "ProcessingEvent"): "processing_event",
    ("codebook", "Software"): "software",
    ("codebook", "AccessCondition"): "access_condition",
    ("codebook", "Citation"): "citation",
    ("codebook", "Coverage"): "coverage",
    ("codebook", "Funding"): "funding",
    ("codebook", "Contributor"): "contributor",
    ("codebook", "CollectionInstrument"): "collection_instrument",
    ("codebook", "ControlConstruct"): "control_construct",
    ("codebook", "RepresentedVariable"): "represented_variable",
    ("codebook", "Comparison"): "comparison",
    ("codebook", "AccessPolicy"): "access_policy",
    ("codebook", "NCube"): "ncube",
    ("codebook", "NCubeGroup"): "ncube_group",
    ("codebook", "DocumentDescription"): "document_description",
    ("codebook", "SampleFrame"): "sample_frame",
    ("codebook", "QualityStatement"): "quality_statement",
    ("codebook", "StudyAuthorization"): "study_authorization",
    ("codebook", "StudyDevelopment"): "study_development",
    ("codebook", "ExPostEvaluation"): "ex_post_evaluation",
    ("codebook", "DDIGenericIdentifiable"): "generic_identifiable",
}

# The properties every flavor's labels share.
_CDI_PROPERTIES: tuple[Property, ...] = (
    Property("ddi_id", "str", True),
    Property("agency", "str", False),
    Property("version", "str", False),
    Property("urn", "str", False),
    Property("dataset_id", "str", False),
    Property("name", "text", False),
    Property("label", "text", False),
    Property("description", "text", False),
)

_CDI11_PROPERTIES: tuple[Property, ...] = (
    Property("ddi_id", "str", True),
    Property("agency", "str", False),
    Property("version", "str", False),
    Property("urn", "str", False),
    Property("dataset_id", "str", False),
    Property("name", "text", False),
    Property("label", "text", False),
    Property("description", "text", False),
)

_CODEBOOK_PROPERTIES: tuple[Property, ...] = (
    Property("dataset_id", "str", True),
    Property("ddi_id", "str", False),
    Property("urn", "str", False),
    Property("agency", "str", False),
    Property("version", "str", False),
    Property("name", "text", False),
    Property("label", "text", False),
    Property("reusable_id", "str", False),
    Property("reusable_version", "str", False),
    Property("reusable_urn", "str", False),
    Property("reusable_agency", "str", False),
    Property("reusable_type_of_object", "str", False),
)

_LIFECYCLE_PROPERTIES: tuple[Property, ...] = (
    Property("ddi_id", "str", True),
    Property("agency", "str", True),
    Property("version", "str", True),
    Property("urn", "str", False),
    Property("name", "text", False),
    Property("name_translations", "list", False),
    Property("name_translation_langs", "list", False),
    Property("label", "text", False),
    Property("label_translations", "list", False),
    Property("label_translation_langs", "list", False),
    Property("description", "text", False),
    Property("description_translations", "list", False),
    Property("description_translation_langs", "list", False),
    Property("user_ids", "list", False),
    Property("user_id_types", "list", False),
)

_LIFECYCLE4_PROPERTIES: tuple[Property, ...] = (
    Property("ddi_id", "str", True),
    Property("agency", "str", True),
    Property("version", "str", True),
    Property("urn", "str", False),
    Property("name", "text", False),
    Property("label", "text", False),
)

# The properties a lens owns, by flavor and label.
NODE_PROPERTIES: dict[tuple[str, str], tuple[Property, ...]] = {
    ("cdi", "CDIActivity"): _CDI_PROPERTIES,
    ("cdi", "CDIAgent"): (
        *_CDI_PROPERTIES,
        Property("agent_type", "str", False),
    ),
    ("cdi", "CDICategory"): _CDI_PROPERTIES,
    ("cdi", "CDICategorySet"): _CDI_PROPERTIES,
    ("cdi", "CDIClassificationFamily"): _CDI_PROPERTIES,
    ("cdi", "CDIClassificationIndex"): _CDI_PROPERTIES,
    ("cdi", "CDIClassificationItem"): (
        *_CDI_PROPERTIES,
        Property("code", "str", False),
    ),
    ("cdi", "CDIClassificationSeries"): _CDI_PROPERTIES,
    ("cdi", "CDICode"): (
        *_CDI_PROPERTIES,
        Property("value", "str", False),
    ),
    ("cdi", "CDICodeList"): _CDI_PROPERTIES,
    ("cdi", "CDIConcept"): _CDI_PROPERTIES,
    ("cdi", "CDIConceptMap"): _CDI_PROPERTIES,
    ("cdi", "CDIConceptSystem"): _CDI_PROPERTIES,
    ("cdi", "CDIConceptSystemCorrespondence"): _CDI_PROPERTIES,
    ("cdi", "CDIConceptualVariable"): _CDI_PROPERTIES,
    ("cdi", "CDICorrespondenceTable"): _CDI_PROPERTIES,
    ("cdi", "CDIDataSet"): (
        *_CDI_PROPERTIES,
        Property("dataset_type", "str", False),
    ),
    ("cdi", "CDIDataStore"): _CDI_PROPERTIES,
    ("cdi", "CDIDataStructure"): (
        *_CDI_PROPERTIES,
        Property("structure_type", "str", False),
    ),
    ("cdi", "CDIInstanceVariable"): _CDI_PROPERTIES,
    ("cdi", "CDILogicalRecord"): _CDI_PROPERTIES,
    ("cdi", "CDIPhysicalDataSet"): _CDI_PROPERTIES,
    ("cdi", "CDIPhysicalRecordSegment"): _CDI_PROPERTIES,
    ("cdi", "CDIPopulation"): _CDI_PROPERTIES,
    ("cdi", "CDIProcessingAgent"): (
        *_CDI_PROPERTIES,
        Property("agent_type", "str", False),
    ),
    ("cdi", "CDIRepresentedVariable"): _CDI_PROPERTIES,
    ("cdi", "CDIStatisticalClassification"): _CDI_PROPERTIES,
    ("cdi", "CDIUnitType"): _CDI_PROPERTIES,
    ("cdi", "CDIUniverse"): _CDI_PROPERTIES,
    ("cdi", "CDIValueDomain"): (
        *_CDI_PROPERTIES,
        Property("domain_type", "str", False),
    ),
    ("cdi", "CDIVariableRelationship"): _CDI_PROPERTIES,
    ("cdi", "CDIDataStructureComponent"): (
        *_CDI_PROPERTIES,
        Property("component_type", "str", False),
    ),
    ("cdi", "CDIGenericEntity"): (
        *_CDI_PROPERTIES,
        Property("entity_type", "str", True),
        Property("value", "str", False),
    ),
    ("cdi11", "CDIActivity"): _CDI11_PROPERTIES,
    ("cdi11", "CDIAgent"): (
        *_CDI11_PROPERTIES,
        Property("agent_type", "str", False),
    ),
    ("cdi11", "CDICategory"): _CDI11_PROPERTIES,
    ("cdi11", "CDICategorySet"): _CDI11_PROPERTIES,
    ("cdi11", "CDIClassificationFamily"): _CDI11_PROPERTIES,
    ("cdi11", "CDIClassificationIndex"): _CDI11_PROPERTIES,
    ("cdi11", "CDIClassificationItem"): (
        *_CDI11_PROPERTIES,
        Property("code", "str", False),
    ),
    ("cdi11", "CDIClassificationSeries"): _CDI11_PROPERTIES,
    ("cdi11", "CDICode"): (
        *_CDI11_PROPERTIES,
        Property("value", "str", False),
    ),
    ("cdi11", "CDICodeList"): _CDI11_PROPERTIES,
    ("cdi11", "CDIConcept"): _CDI11_PROPERTIES,
    ("cdi11", "CDIConceptMap"): _CDI11_PROPERTIES,
    ("cdi11", "CDIConceptSystem"): _CDI11_PROPERTIES,
    ("cdi11", "CDIConceptSystemCorrespondence"): _CDI11_PROPERTIES,
    ("cdi11", "CDIConceptualVariable"): _CDI11_PROPERTIES,
    ("cdi11", "CDICorrespondenceTable"): _CDI11_PROPERTIES,
    ("cdi11", "CDIDataSet"): (
        *_CDI11_PROPERTIES,
        Property("dataset_type", "str", False),
    ),
    ("cdi11", "CDIDataStructure"): (
        *_CDI11_PROPERTIES,
        Property("structure_type", "str", False),
    ),
    ("cdi11", "CDIDataStructureComponent"): (
        *_CDI11_PROPERTIES,
        Property("component_type", "str", False),
    ),
    ("cdi11", "CDIInstanceVariable"): _CDI11_PROPERTIES,
    ("cdi11", "CDILogicalRecord"): _CDI11_PROPERTIES,
    ("cdi11", "CDILogicalRecordRepository"): _CDI11_PROPERTIES,
    ("cdi11", "CDIPhysicalDataSet"): _CDI11_PROPERTIES,
    ("cdi11", "CDIPopulation"): _CDI11_PROPERTIES,
    ("cdi11", "CDIProcessingAgent"): (
        *_CDI11_PROPERTIES,
        Property("agent_type", "str", False),
    ),
    ("cdi11", "CDIRepresentedVariable"): _CDI11_PROPERTIES,
    ("cdi11", "CDISegment"): _CDI11_PROPERTIES,
    ("cdi11", "CDIStatisticalClassification"): _CDI11_PROPERTIES,
    ("cdi11", "CDIUnitType"): _CDI11_PROPERTIES,
    ("cdi11", "CDIUniverse"): _CDI11_PROPERTIES,
    ("cdi11", "CDIValueDomain"): (
        *_CDI11_PROPERTIES,
        Property("domain_type", "str", False),
    ),
    ("cdi11", "CDIVariableRelationship"): _CDI11_PROPERTIES,
    ("cdi11", "CDIGenericEntity"): (
        *_CDI11_PROPERTIES,
        Property("entity_type", "str", True),
        Property("value", "str", False),
    ),
    ("codebook", "Study"): (
        *_CODEBOOK_PROPERTIES,
        Property("title", "text", False),
        Property("abstract", "text", False),
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "Variable"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("question_text", "text", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "Question"): (
        *_CODEBOOK_PROPERTIES,
        Property("question_text", "text", False),
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "QuestionItem"): (
        *_CODEBOOK_PROPERTIES,
        Property("question_text", "text", False),
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "QuestionGrid"): (
        *_CODEBOOK_PROPERTIES,
        Property("question_text", "text", False),
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "QuestionFlow"): (
        *_CODEBOOK_PROPERTIES,
        Property("question_text", "text", False),
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "Concept"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
    ),
    ("codebook", "Universe"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "Category"): (
        *_CODEBOOK_PROPERTIES,
        Property("code", "str", False),
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "CodeScheme"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "CodeList"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "DataFile"): (
        *_CODEBOOK_PROPERTIES,
        Property("uri", "str", False),
    ),
    ("codebook", "Organization"): (
        *_CODEBOOK_PROPERTIES,
        Property("abbreviation", "str", False),
    ),
    ("codebook", "Series"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("rationale", "text", False),
        Property("language", "str", False),
        Property("external_references", "list", False),
    ),
    ("codebook", "Group"): _CODEBOOK_PROPERTIES,
    ("codebook", "VarGroup"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "CategoryGroup"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "DataCollectionEvent"): _CODEBOOK_PROPERTIES,
    ("codebook", "LogicalRecord"): _CODEBOOK_PROPERTIES,
    ("codebook", "PhysicalStructure"): _CODEBOOK_PROPERTIES,
    ("codebook", "OtherMaterial"): (
        *_CODEBOOK_PROPERTIES,
        Property("uri", "str", False),
    ),
    ("codebook", "SamplingProcedure"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "Weight"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "Representation"): _CODEBOOK_PROPERTIES,
    ("codebook", "MethodologyNote"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "ProcessingEvent"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "Software"): _CODEBOOK_PROPERTIES,
    ("codebook", "AccessCondition"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "Citation"): (
        *_CODEBOOK_PROPERTIES,
        Property("title", "text", False),
        Property("bibliographic", "text", False),
        Property("authors", "str", False),
    ),
    ("codebook", "Coverage"): (
        *_CODEBOOK_PROPERTIES,
        Property("coverage_type", "str", False),
        Property("description", "text", False),
        Property("start_date", "str", False),
        Property("end_date", "str", False),
    ),
    ("codebook", "Funding"): (
        *_CODEBOOK_PROPERTIES,
        Property("grant_number", "str", False),
    ),
    ("codebook", "Contributor"): (
        *_CODEBOOK_PROPERTIES,
        Property("role", "str", False),
    ),
    ("codebook", "CollectionInstrument"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("instrument_type", "str", False),
        Property("element_type", "str", False),
        Property("external_instrument_locations", "list", False),
        Property("fielded_languages", "list", False),
        Property("development_results_references", "list", False),
    ),
    ("codebook", "ControlConstruct"): (
        *_CODEBOOK_PROPERTIES,
        Property("construct_type", "str", False),
    ),
    ("codebook", "RepresentedVariable"): _CODEBOOK_PROPERTIES,
    ("codebook", "Comparison"): (
        *_CODEBOOK_PROPERTIES,
        Property("comparison_type", "str", False),
        Property("description", "text", False),
    ),
    ("codebook", "AccessPolicy"): (
        *_CODEBOOK_PROPERTIES,
        Property("policy_type", "str", False),
        Property("description", "text", False),
    ),
    ("codebook", "NCube"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "NCubeGroup"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "DocumentDescription"): (
        *_CODEBOOK_PROPERTIES,
        Property("title", "text", False),
        Property("description", "text", False),
        Property("producer", "str", False),
    ),
    ("codebook", "SampleFrame"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
    ),
    ("codebook", "QualityStatement"): (
        *_CODEBOOK_PROPERTIES,
        Property("description", "text", False),
        Property("standard", "str", False),
    ),
    ("codebook", "StudyAuthorization"): (
        *_CODEBOOK_PROPERTIES,
        Property("authorization_statement", "text", False),
        Property("description", "text", False),
    ),
    ("codebook", "StudyDevelopment"): (
        *_CODEBOOK_PROPERTIES,
        Property("activity_type", "str", False),
        Property("description", "text", False),
    ),
    ("codebook", "ExPostEvaluation"): (
        *_CODEBOOK_PROPERTIES,
        Property("completion_date", "str", False),
        Property("description", "text", False),
    ),
    ("codebook", "DDIGenericIdentifiable"): (
        *_CODEBOOK_PROPERTIES,
        Property("element_tag", "str", True),
        Property("description", "text", False),
    ),
    ("lifecycle", "Access"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ActionToMinimizeLosses"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "AggregationVariables"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ApprovalReview"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ApprovalReviewDocument"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Archive"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Attribute"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "AuthorizedSource"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Category"): (
        *_LIFECYCLE_PROPERTIES,
        Property("category_label", "text", False),
        Property("category_label_translations", "list", False),
        Property("category_label_translation_langs", "list", False),
    ),
    ("lifecycle", "CategoryGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CategoryMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CategoryScheme"): (
        *_LIFECYCLE_PROPERTIES,
        Property("category_count", "int", False),
    ),
    ("lifecycle", "ClassificationCorrespondenceTable"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ClassificationFamily"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ClassificationIndex"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ClassificationItem"): (
        *_LIFECYCLE_PROPERTIES,
        Property("code", "str", False),
    ),
    ("lifecycle", "ClassificationLevel"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ClassificationSeries"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Code"): (
        *_LIFECYCLE_PROPERTIES,
        Property("value", "str", False),
    ),
    ("lifecycle", "CodeList"): (
        *_LIFECYCLE_PROPERTIES,
        Property("code_count", "int", False),
    ),
    ("lifecycle", "CodeListGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CodeListScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CognitiveExpertReviewActivity"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CognitiveInterviewActivity"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Collection"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CollectionEvent"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CollectionSituation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Comparison"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ComputationItem"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Concept"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ConceptGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ConceptMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ConceptScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ConceptualComponent"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ConceptualVariable"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ConceptualVariableGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ConceptualVariableScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ContentReviewActivity"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ControlConstructGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ControlConstructScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "CoordinateRegion"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DDIInstance"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DDIProfile"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DataCaptureDevelopment"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DataCollection"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DataCollectionMethodology"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DataRelationship"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DataSet"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DefaultAccess"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DevelopmentActivity"): (
        *_LIFECYCLE_PROPERTIES,
        Property("activity_type", "str", False),
    ),
    ("lifecycle", "DevelopmentActivityGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DevelopmentActivityScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DevelopmentImplementation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DevelopmentPlan"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DevelopmentResults"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DevelopmentStep"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "DeviationFromSampleDesign"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Embargo"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "FocusGroupActivity"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "FundingDocument"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeneralInstruction"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GenerationInstruction"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeographicLevel"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeographicLocation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeographicLocationGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeographicLocationScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeographicStructure"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeographicStructureGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GeographicStructureScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GrossFileStructure"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "GrossRecordStructure"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Group"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Identifiable"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "IfThenElse"): (
        *_LIFECYCLE_PROPERTIES,
        Property("condition", "str", False),
    ),
    ("lifecycle", "InParameter"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Individual"): (
        *_LIFECYCLE_PROPERTIES,
        Property("given_name", "str", False),
        Property("family_name", "str", False),
    ),
    ("lifecycle", "InformationClassification"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Instruction"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "InstructionGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Instrument"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "InstrumentGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "InstrumentScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "InterviewerInstructionScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ItemMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LifecycleEvent"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LocalGroupContent"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LocalHoldingPackage"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LocalResourcePackageContent"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LocalStudyUnitContent"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LocationValue"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LogicalProduct"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "LogicalRecord"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Loop"): (
        *_LIFECYCLE_PROPERTIES,
        Property("condition", "str", False),
    ),
    ("lifecycle", "ManagedDateTimeRepresentation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ManagedItemMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ManagedMissingValuesRepresentation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ManagedNumericRepresentation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ManagedRepresentationGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ManagedRepresentationScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ManagedScaleRepresentation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ManagedTextRepresentation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "MeasureDefinition"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "MeasurementConstruct"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "MeasurementGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "MeasurementItem"): (
        *_LIFECYCLE_PROPERTIES,
        Property("measurement_text", "text", False),
        Property("measurement_text_translations", "list", False),
        Property("measurement_text_translation_langs", "list", False),
    ),
    ("lifecycle", "MeasurementScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Methodology"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ModeOfCollection"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "NCube"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "NCubeGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "NCubeInstance"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "NCubeScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Organization"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "OrganizationGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "OrganizationScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "OtherMaterial"): (
        *_LIFECYCLE_PROPERTIES,
        Property("url", "str", False),
    ),
    ("lifecycle", "OtherMaterialGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "OtherMaterialScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "OutParameter"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PhysicalDataProduct"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PhysicalInstance"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PhysicalInstanceGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PhysicalRecordSegment"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PhysicalStructure"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PhysicalStructureGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PhysicalStructureScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "PretestActivity"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ProcessingEvent"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ProcessingEventGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ProcessingEventScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ProcessingInstructionGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ProcessingInstructionScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QualityScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QualityStandard"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QualityStandardGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QualityStatement"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QualityStatementGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QuestionBlock"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QuestionConstruct"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QuestionGrid"): (
        *_LIFECYCLE_PROPERTIES,
        Property("response_type", "str", False),
    ),
    ("lifecycle", "QuestionGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QuestionMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QuestionScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RecordLayout"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RecordLayoutGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RecordLayoutScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RecordRelationship"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Relation"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RepeatUntil"): (
        *_LIFECYCLE_PROPERTIES,
        Property("condition", "str", False),
    ),
    ("lifecycle", "RepeatWhile"): (
        *_LIFECYCLE_PROPERTIES,
        Property("condition", "str", False),
    ),
    ("lifecycle", "RepresentationMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RepresentedVariable"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RepresentedVariableGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "RepresentedVariableScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "ResourcePackage"): (
        *_LIFECYCLE_PROPERTIES,
        Property("title", "text", False),
        Property("title_translations", "list", False),
        Property("title_translation_langs", "list", False),
    ),
    ("lifecycle", "Sample"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SampleFrame"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SampleFrameAccess"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SampleStep"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SamplingInformationGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SamplingInformationScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SamplingPlan"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SamplingProcedure"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SamplingStage"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Sequence"): (
        *_LIFECYCLE_PROPERTIES,
        Property("construct_count", "int", False),
    ),
    ("lifecycle", "SpatialCoverage"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Split"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "SplitJoin"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "StandardWeight"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "StatementItem"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "StatisticalClassification"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "StudyUnit"): (
        *_LIFECYCLE_PROPERTIES,
        Property("title", "text", False),
        Property("title_translations", "list", False),
        Property("title_translation_langs", "list", False),
    ),
    ("lifecycle", "SubUniverseClass"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "TemporalCoverage"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "TimeMethod"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "TopicalCoverage"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "TranslationActivity"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "UnitType"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "UnitTypeGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "UnitTypeScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Universe"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "UniverseGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "UniverseMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "UniverseScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Variable"): (
        *_LIFECYCLE_PROPERTIES,
        Property("representation_type", "str", False),
    ),
    ("lifecycle", "VariableGroup"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "VariableMap"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "VariableScheme"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "VariableStatistics"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "Weighting"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "WeightingMethodology"): _LIFECYCLE_PROPERTIES,
    ("lifecycle", "QuestionItem"): (
        *_LIFECYCLE_PROPERTIES,
        Property("question_text", "text", False),
        Property("question_text_translations", "list", False),
        Property("question_text_translation_langs", "list", False),
        Property("response_type", "str", False),
    ),
    ("lifecycle4", "Access"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ActionToMinimizeLosses"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "AggregationVariables"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ApprovalReview"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Archive"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Attribute"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "AuthorizedSource"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Category"): (
        *_LIFECYCLE4_PROPERTIES,
        Property("category_label", "text", False),
    ),
    ("lifecycle4", "CategoryGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CategoryScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ClassificationCorrespondenceTable"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ClassificationFamily"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ClassificationIndex"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ClassificationItem"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ClassificationLevel"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ClassificationSeries"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Code"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CodeList"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CodeListGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CodeListScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CognitiveExpertReviewActivity"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CognitiveInterviewActivity"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CollectionEvent"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CollectionSituation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Comparison"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ComputationItem"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Concept"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ConceptGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ConceptScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ConceptualComponent"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ConceptualVariable"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ConceptualVariableGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ConceptualVariableScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ContentReviewActivity"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ControlConstructGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ControlConstructScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "CoordinateRegion"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DDIInstance"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DDIProfile"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DataCaptureDevelopment"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DataCollection"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DataCollectionMethodology"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DataRelationship"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DataSet"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DefaultAccess"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DevelopmentActivityGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DevelopmentActivityScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DevelopmentImplementation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DevelopmentPlan"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DevelopmentResults"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DevelopmentStep"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "DeviationFromSampleDesign"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Embargo"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "FocusGroupActivity"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeneralInstruction"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GenerationInstruction"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GenericMap"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeographicLevel"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeographicLocation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeographicLocationGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeographicLocationScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeographicStructure"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeographicStructureGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GeographicStructureScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GrossFileStructure"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "GrossRecordStructure"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Group"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Identifiable"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "IfThenElse"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "InLineNCubeRecordLayout"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "InParameter"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Individual"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "InformationClassification"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Instruction"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "InstructionGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Instrument"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "InstrumentGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "InstrumentScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "InterviewerInstructionScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ItemMap"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "LifecycleEvent"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "LocalHoldingPackage"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "LocationValue"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "LogicalProduct"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "LogicalRecord"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Loop"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedCategoryRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedCodeRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedDateTimeRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedDistributionRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedExternalCategoryRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedGeographicLocationCodeRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedGeographicRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedGeographicStructureCodeRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedLocationRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedMissingValuesRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedNominalRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedNumericRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedRankingRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedRepresentationGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedRepresentationScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedScaleRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ManagedTextRepresentation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "MeasureDefinition"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "MeasurementConstruct"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "MeasurementGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "MeasurementItem"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "MeasurementScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Methodology"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ModeOfCollection"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "NCube"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "NCubeGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "NCubeInstance"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "NCubeInstanceI"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "NCubeInstanceT"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "NCubeScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Organization"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "OrganizationGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "OrganizationScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "OtherMaterial"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "OtherMaterialGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "OtherMaterialScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "OutParameter"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PhysicalDataProduct"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PhysicalInstance"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PhysicalInstanceGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PhysicalRecordSegment"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PhysicalStructure"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PhysicalStructureGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PhysicalStructureScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Population"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PopulationGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PopulationScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "PretestActivity"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ProcessingEvent"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ProcessingEventGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ProcessingEventScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ProcessingInstructionGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ProcessingInstructionScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ProprietaryRecordLayout"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QualityScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QualityStandard"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QualityStandardGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QualityStatement"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QualityStatementGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QuestionBlock"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QuestionConstruct"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QuestionGrid"): (
        *_LIFECYCLE4_PROPERTIES,
        Property("response_type", "str", False),
    ),
    ("lifecycle4", "QuestionGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QuestionItem"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "QuestionScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RecordLayout"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RecordLayoutGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RecordLayoutScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RecordRelationship"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Relation"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RepeatUntil"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RepeatWhile"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RepresentationMap"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RepresentedVariable"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RepresentedVariableGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "RepresentedVariableScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "ResourcePackage"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Sample"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SampleFrame"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SampleFrameAccess"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SampleStep"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SamplingInformationGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SamplingInformationScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SamplingPlan"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SamplingProcedure"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SamplingStage"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Sequence"): (
        *_LIFECYCLE4_PROPERTIES,
        Property("construct_count", "int", False),
    ),
    ("lifecycle4", "SpatialCoverage"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Split"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SplitJoin"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "StandardWeight"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "StatementItem"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "StatisticalClassification"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "StudyUnit"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "SubUniverseClass"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "TabularNCubeRecordLayout"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "TemporalCoverage"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "TimeMethod"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "TopicalCoverage"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "TranslationActivity"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "UnitType"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "UnitTypeGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "UnitTypeScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Universe"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "UniverseGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "UniverseScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Variable"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "VariableGroup"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "VariableScheme"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "VariableStatistics"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "Weighting"): _LIFECYCLE4_PROPERTIES,
    ("lifecycle4", "WeightingMethodology"): _LIFECYCLE4_PROPERTIES,
    ("system", "Dataset"): (
        Property("dataset_id", "str", True),
        Property("key_scheme", "str", True),
        Property("name", "text", False),
        Property("label", "text", False),
        Property("urn", "str", False),
        Property("agency", "str", False),
        Property("version", "str", False),
        Property("reusable_id", "str", False),
        Property("reusable_version", "str", False),
        Property("reusable_urn", "str", False),
        Property("reusable_agency", "str", False),
        Property("reusable_type_of_object", "str", False),
    ),
}

# Every relationship type, once per pair of ends it joins.
RELATIONSHIPS: tuple[Relationship, ...] = (
    Relationship("GROUPS", ("cdi",), ("cdi",), True, ()),
    Relationship("HAS_CATEGORY", ("cdi",), ("cdi",), True, ()),
    Relationship("APPLIES_TO", ("cdi",), ("cdi",), False, ()),
    Relationship("CIRCUMSCRIBES", ("cdi",), ("cdi",), False, ()),
    Relationship("CORRESPONDS_TO", ("cdi",), ("cdi",), False, ()),
    Relationship("DENOTES", ("cdi",), ("cdi",), False, ()),
    Relationship("EXCLUDES", ("cdi",), ("cdi",), False, ()),
    Relationship("FOR", ("cdi",), ("cdi",), False, ()),
    Relationship("FORMATS", ("cdi",), ("cdi",), False, ()),
    Relationship("FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("GENERATES", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_CLASSIFICATION_ITEM", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_CODE", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_COMPONENT", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_CONCEPT", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_CONCEPT_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_CONCEPT_MAP", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_CONTACT", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_INTERNAL", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_LOGICAL_RECORD", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_PHYSICAL_RECORD_SEGMENT", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_PRECONDITION", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_RULING_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_SOURCE", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_STATISTICAL_CLASSIFICATION", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_SUB_ACTIVITY", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_SUB_CONTROL_LOGIC", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_SUB_STEP", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_TARGET", ("cdi",), ("cdi",), False, ()),
    Relationship("HAS_VALUE_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("IDENTIFIES", ("cdi",), ("cdi",), False, ()),
    Relationship("INDEXES", ("cdi",), ("cdi",), False, ()),
    Relationship("INFORMS", ("cdi",), ("cdi",), False, ()),
    Relationship("INVOKES", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_BASED_ON", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_BOUNDED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_COMPOSED_OF", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_DEFINED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_DESCRIBED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_INDEXED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_MAINTAINED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_OWNED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_PREDECESSOR_OF", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_REPRESENTED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_STORED_IN", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_STRUCTURED_BY", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_SUCCESSOR_OF", ("cdi",), ("cdi",), False, ()),
    Relationship("IS_VARIANT_OF", ("cdi",), ("cdi",), False, ()),
    Relationship("MAPS", ("cdi",), ("cdi",), False, ()),
    Relationship("MAPS_TO", ("cdi",), ("cdi",), False, ()),
    Relationship("MEASURES", ("cdi",), ("cdi",), False, ()),
    Relationship("OPERATES_ON", ("cdi",), ("cdi",), False, ()),
    Relationship("ORGANIZES", ("cdi",), ("cdi",), False, ()),
    Relationship("PERFORMS", ("cdi",), ("cdi",), False, ()),
    Relationship("PRODUCES", ("cdi",), ("cdi",), False, ()),
    Relationship("QUALIFIES", ("cdi",), ("cdi",), False, ()),
    Relationship("RECEIVES", ("cdi",), ("cdi",), False, ()),
    Relationship("REFERENCES", ("cdi",), ("cdi",), False, ()),
    Relationship("REFERS_TO", ("cdi",), ("cdi",), False, ()),
    Relationship("REFINES", ("cdi",), ("cdi",), False, ()),
    Relationship("REPRESENTS", ("cdi",), ("cdi",), False, ()),
    Relationship("RESTRICTS", ("cdi",), ("cdi",), False, ()),
    Relationship("STRUCTURES", ("cdi",), ("cdi",), False, ()),
    Relationship("TAKES_CONCEPTS_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("TAKES_SENTINEL_CONCEPTS_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("TAKES_SENTINEL_VALUES_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("TAKES_SUBSTANTIVE_CONCEPTS_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("TAKES_SUBSTANTIVE_VALUES_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("TAKES_VALUES_FROM", ("cdi",), ("cdi",), False, ()),
    Relationship("TO", ("cdi",), ("cdi",), False, ()),
    Relationship("USES", ("cdi",), ("cdi",), False, ()),
    Relationship("USES_INDEX", ("cdi",), ("cdi",), False, ()),
    Relationship(
        "IN_DATASET",
        ("cdi11",),
        ("system.Dataset",),
        False,
        (
            Property("source", "str", True),
            Property("flavor", "str", True),
            Property("line", "int", False),
        ),
    ),
    Relationship("GROUPS", ("cdi11",), ("cdi11",), True, ()),
    Relationship("HAS_CATEGORY", ("cdi11",), ("cdi11",), True, ()),
    Relationship("CIRCUMSCRIBES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("CORRESPONDS_TO", ("cdi11",), ("cdi11",), False, ()),
    Relationship("DENOTES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("EXCLUDES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("FOR", ("cdi11",), ("cdi11",), False, ()),
    Relationship("FORMATS", ("cdi11",), ("cdi11",), False, ()),
    Relationship("FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("GENERATES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_CLASSIFICATION_ITEM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_CODE", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_COMPONENT", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_CONCEPT", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_CONCEPT_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_CONCEPT_MAP", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_CONTACT", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_INTERNAL", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_LOGICAL_RECORD", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_PRECONDITION", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_RULING_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_SEGMENT", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_SOURCE", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_STATISTICAL_CLASSIFICATION", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_SUB_ACTIVITY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_SUB_CONTROL_LOGIC", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_SUB_STEP", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_TARGET", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_VALUE_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("HAS_WEIGHT", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IDENTIFIES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("INDEXES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("INFORMS", ("cdi11",), ("cdi11",), False, ()),
    Relationship("INVOKES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_BASED_ON", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_BOUNDED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_COMPOSED_OF", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_DEFINED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_DESCRIBED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_INDEXED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_MAINTAINED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_OWNED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_PREDECESSOR_OF", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_REPRESENTED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_STORED_IN", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_STRUCTURED_BY", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_SUCCESSOR_OF", ("cdi11",), ("cdi11",), False, ()),
    Relationship("IS_VARIANT_OF", ("cdi11",), ("cdi11",), False, ()),
    Relationship("MAPS", ("cdi11",), ("cdi11",), False, ()),
    Relationship("MAPS_TO", ("cdi11",), ("cdi11",), False, ()),
    Relationship("MEASURES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("OPERATES_ON", ("cdi11",), ("cdi11",), False, ()),
    Relationship("ORGANIZES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("PERFORMS", ("cdi11",), ("cdi11",), False, ()),
    Relationship("PRODUCES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("QUALIFIES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("RECEIVES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("REFERENCES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("REFERS_TO", ("cdi11",), ("cdi11",), False, ()),
    Relationship("REFINES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("REPRESENTS", ("cdi11",), ("cdi11",), False, ()),
    Relationship("RESTRICTS", ("cdi11",), ("cdi11",), False, ()),
    Relationship("STRUCTURES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("TAKES_CONCEPTS_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("TAKES_SENTINEL_CONCEPTS_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("TAKES_SENTINEL_VALUES_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("TAKES_SUBSTANTIVE_CONCEPTS_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("TAKES_SUBSTANTIVE_VALUES_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("TAKES_VALUES_FROM", ("cdi11",), ("cdi11",), False, ()),
    Relationship("TO", ("cdi11",), ("cdi11",), False, ()),
    Relationship("USES", ("cdi11",), ("cdi11",), False, ()),
    Relationship("USES_INDEX", ("cdi11",), ("cdi11",), False, ()),
    Relationship(
        "DESCRIBES", ("codebook.Study", "codebook.Citation"), ("system.Dataset",), False, ()
    ),
    Relationship("ASSOCIATED_WITH", ("codebook.Organization",), ("system.Dataset",), False, ()),
    Relationship("COVERS", ("codebook.Coverage",), ("system.Dataset",), False, ()),
    Relationship("FUNDS", ("codebook.Funding",), ("system.Dataset",), False, ()),
    Relationship("CONTRIBUTES_TO", ("codebook.Contributor",), ("system.Dataset",), False, ()),
    Relationship(
        "INSTRUMENT_FOR", ("codebook.CollectionInstrument",), ("system.Dataset",), False, ()
    ),
    Relationship("REPRESENTS", ("codebook.RepresentedVariable",), ("system.Dataset",), False, ()),
    Relationship("HAS_COMPARISON", ("codebook.Comparison",), ("system.Dataset",), False, ()),
    Relationship("GOVERNED_BY", ("system.Dataset",), ("codebook.AccessPolicy",), False, ()),
    Relationship("USES_CONSTRUCT", ("codebook.ControlConstruct",), ("system.Dataset",), False, ()),
    Relationship(
        "USES_CONSTRUCT",
        (
            "codebook.CollectionInstrument",
            "codebook.Question",
            "codebook.QuestionItem",
            "codebook.QuestionGrid",
            "codebook.QuestionFlow",
        ),
        ("codebook.ControlConstruct",),
        False,
        (),
    ),
    Relationship("IN_SCHEME", ("codebook.Category",), ("codebook.CodeScheme",), False, ()),
    Relationship(
        "USES_CONCEPT",
        ("codebook.Variable", "codebook.RepresentedVariable"),
        ("codebook.Concept",),
        False,
        (),
    ),
    Relationship("IN_FILE", ("codebook.Variable",), ("codebook.DataFile",), False, ()),
    Relationship("IN_UNIVERSE", ("codebook.Variable",), ("codebook.Universe",), False, ()),
    Relationship("ASKED_AS", ("codebook.Variable",), ("codebook.Question",), False, ()),
    Relationship(
        "USES_QUESTION_ITEM", ("codebook.Variable",), ("codebook.QuestionItem",), False, ()
    ),
    Relationship("PART_OF", ("codebook.QuestionItem",), ("codebook.Question",), False, ()),
    Relationship("USES_CATEGORY", ("codebook.Variable",), ("codebook.Category",), True, ()),
    Relationship("IN_GRID", ("codebook.QuestionItem",), ("codebook.QuestionGrid",), True, ()),
    Relationship("IN_FLOW", ("codebook.QuestionItem",), ("codebook.QuestionFlow",), True, ()),
    Relationship("GROUPS", ("codebook.VarGroup",), ("codebook.Variable",), True, ()),
    Relationship("GROUPS", ("codebook.CategoryGroup",), ("codebook.Category",), True, ()),
    Relationship("GROUPS", ("codebook.NCubeGroup",), ("codebook.NCube",), True, ()),
    Relationship("CONTAINS", ("lifecycle",), ("lifecycle",), True, ()),
    Relationship("HAS_CONSTRUCT", ("lifecycle",), ("lifecycle",), True, ()),
    Relationship("HAS_CATEGORY", ("lifecycle",), ("lifecycle",), True, ()),
    Relationship("USES_VARIABLE", ("lifecycle",), ("lifecycle",), True, ()),
    Relationship("ELSE_IF", ("lifecycle",), ("lifecycle",), True, ()),
    Relationship("AGENCYORGANIZATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("AGGREGATIONVARIABLES", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("APPROVALREVIEW", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("APPROVALREVIEWDOCUMENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ARCHIVE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ARCHIVEORGANIZATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ASKS_QUESTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ASSIGNS_VARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ATTACHMENTREGION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ATTRIBUTE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("AUTHORIZEDSOURCE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("AUTHORIZINGAGENCY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("BASEDONSAMPLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("BASED_ON", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CATEGORYMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CLASSIFICATIONCORRESPONDENCETABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CLASSIFICATIONINDEX", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CLASSIFICATIONITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CLASSIFICATIONLEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CLASSIFICATIONSERIES", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CODE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CODELISTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CODESCLASSIFICATIONITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("COMPARISON", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("COMPLIANCECONCEPT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("COMPONENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("COMPONENTSAMPLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONCEPTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONCEPTMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONCEPTUALCOMPONENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONCEPTUALVARIABLEGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONDITIONALVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONTACT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONTACTORGANIZATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONTACTPERSON", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONTRIBUTOR", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CONTROLCONSTRUCTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CREATOR", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CURRENTSTATISTICALCLASSIFICATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("CUSTODIAN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DATACAPTUREDEVELOPMENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DATACOLLECTORORGANIZATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DATETIMEDOMAIN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DATETIMEREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DDIPROFILE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEFAULTDATETIMEDATATYPE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEFAULTMISSINGVALUES", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEFAULTNUMERICDATATYPE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEFAULTTEXTDATATYPE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEFAULTVARIABLESCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEFINED_BY_CONCEPT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEFININGCATEGORY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEPENDENTVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEPOSITORYGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEPOSITORYOBJECT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEPOSITORYRESOURCEPACKAGE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEPOSITORYSTUDYUNIT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DERIVEDFROM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEVELOPMENTACTIVITYGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEVELOPMENTIMPLEMENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEVELOPMENTPLAN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("DEVELOPMENTRESULTS", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ELSE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("EMBARGO", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ENFORCEMENTAGENCYORGANIZATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("EVALUATOR", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("EXCLUDEDCLASSIFICATIONITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("EXCLUDEDGEOGRAPHICLEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("EXCLUDEDLOCATIONVALUE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("EXCLUDESCONCEPT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("FILTERVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("FUNDINGDOCUMENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GENERALINSTRUCTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GENERATIONINSTRUCTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GEOGRAPHICLAYERBASE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GEOGRAPHICLEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GEOGRAPHICLOCATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GEOGRAPHICLOCATIONGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GEOGRAPHICSTRUCTURE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GEOGRAPHICSTRUCTUREGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GEOGRAPHYSTRUCTUREVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GROUPINGCONCEPT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("GROUPINGUNIVERSE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_DATA_COLLECTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_DATA_RELATIONSHIP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_EXTERNAL_URL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_INSTRUCTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_PHYSICAL_INSTANCE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_RELATED_MATERIAL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_REPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_REPRESENTED_VARIABLE_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HAS_VALUE_REPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("HIGHESTLEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IDENTIFYINGVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IMPUTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INCLUDESCONCEPT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INDEPENDENTVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INFORMATIONCLASSIFICATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INPUTMEASUREMENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INPUTQUESTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INPUTVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INSTRUCTIONGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("INSTRUMENTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_CATEGORY_GROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_CLASSIFICATION_FAMILY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_CODELIST_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_CONCEPTUAL_VARIABLE_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_CONCEPT_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_CONTROL_CONSTRUCT_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_DEVELOPMENT_ACTIVITY_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_GEOGRAPHIC_LOCATION_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_GEOGRAPHIC_STRUCTURE_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_INSTRUCTION_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_INSTRUMENT_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_MEASUREMENT_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_NCUBE_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_PROCESSING_EVENT_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_PROCESSING_INSTRUCTION_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_QUESTION_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_REPRESENTED_VARIABLE_GROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_SAMPLING_INFORMATION_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_UNIT_TYPE_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_UNIVERSE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_UNIVERSE_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("IN_VARIABLE_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("KEYVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOCALGROUPCONTENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOCALHOLDINGPACKAGE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOCALOBJECT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOCALRESOURCEPACKAGECONTENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOCALSTUDYUNITCONTENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOCATIONVALUE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOGICALPRODUCT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOGICALRECORD", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOOP_VARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("LOWESTLEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MAINTENANCEUNIT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDDATETIMEREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDITEMMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDMISSINGVALUESREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDNUMERICREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDREPRESENTATIONGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDREPRESENTATIONSCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDSCALEREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MANAGEDTEXTREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MEASUREDEFINITION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MEASUREMENTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MISSINGVALUES", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("MISSINGVALUESDOMAIN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("NCUBE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("NCUBEGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("NCUBEINSTANCE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("NCUBEMEASUREDEFINITION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("NUMERICDOMAIN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("NUMERICREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ORGANIZATIONGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ORGANIZATIONSCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("ORIGINALARCHIVEORGANIZATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("OTHERMATERIAL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("OTHERMATERIALGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("OTHERMATERIALSCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("OVERRIDDENCODE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("OWNER", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PARENTCLASSIFICATIONITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PARENTGEOGRAPHICLEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PHYSICALDATAPRODUCT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PHYSICALINSTANCEGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PHYSICALSTRUCTURE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PHYSICALSTRUCTUREGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PHYSICALSTRUCTURELINK", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PHYSICALSTRUCTURESCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PREDECESSOR", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PROCESSINGEVENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PROCESSINGEVENTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PROCESSINGINSTRUCTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PROCESSINGINSTRUCTIONGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("PUBLISHER", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("QUALITYSCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("QUALITYSTANDARD", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("QUALITYSTANDARDGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("QUALITYSTATEMENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("QUALITYSTATEMENTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("QUESTIONGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("QUESTIONMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RECOMMENDEDSAMPLEFRAME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RECORDLAYOUT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RECORDLAYOUTGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RECORDLAYOUTSCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("REFERENCES_INDIVIDUAL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("REFERENCES_ORGANIZATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("REFERENCES_QUESTION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("REFERENCES_VARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RELATEDMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RELATEDTO", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RELATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("REPRESENTATIONMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RESOURCEOBJECT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RESPONSEDOMAIN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RESPONSIBLEAGENCY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("RESPONSIBLEFORSAMPLING", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("REVIEWOBJECT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLEFRAME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLEFRAMEUSED", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLELOCATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLESIZEFORMULA", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLINGINFORMATIONGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLINGPLAN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLINGPLANIMPLEMENTED", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLINGSTAGE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SAMPLINGUNIT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SCALEDOMAIN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SCALEREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SIMILARCONCEPT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCECLASSIFICATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCECLASSIFICATIONITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCEFRAME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCEITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCELEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCELINKVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCELOGICALRECORD", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCESCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCEVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SOURCE_PARAM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SPATIALCOVERAGE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("STANDARDWEIGHT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("STUDYUNIT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SUBCATEGORY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SUBCLASSOF", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SUBUNIVERSECLASS", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SUCCESSOR", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SUCCESSORCLASSIFICATIONITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("SUMMARYDATA", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGETCLASSIFICATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGETCLASSIFICATIONITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGETITEM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGETLEVEL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGETLINKVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGETLOGICALRECORD", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGETSCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TARGET_PARAM", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TEMPORALCOVERAGE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TEXTDOMAIN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TEXTREPRESENTATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("THEN", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("TOPICALCOVERAGE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("UNITTYPE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("UNITTYPECLASSIFIED", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("UNITTYPEGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("UNIVERSEGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("UNIVERSEMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("UNTIL", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_CATEGORY_SCHEME", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_CODELIST", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_CONCEPT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_CONCEPTUAL_VARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_DEVELOPMENT_ACTIVITY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_INSTRUMENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_MEASUREMENT", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_METHODOLOGY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_REPRESENTED_VARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_RESOURCE_PACKAGE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("USES_STATISTICAL_CLASSIFICATION", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("VARIABLEGROUP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("VARIABLEMAP", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("VARIABLESTATISTICS", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("VARIABLEVALUE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("VARIANTOF", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("VERSIONRESPONSIBILITY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("WEIGHTING", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("WEIGHTINGMETHODOLOGY", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("WEIGHTINGPROCESS", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("WEIGHTVARIABLE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship("WHILE", ("lifecycle",), ("lifecycle",), False, ()),
    Relationship(
        "IN_DATASET",
        ("lifecycle4",),
        ("system.Dataset",),
        False,
        (
            Property("source", "str", True),
            Property("flavor", "str", True),
            Property("line", "int", False),
        ),
    ),
    Relationship("HAS_ENTRY_POINT", ("system.Dataset",), ("lifecycle4",), False, ()),
    Relationship("CONTAINS", ("lifecycle4",), ("lifecycle4",), True, ()),
    Relationship("HAS_CONSTRUCT", ("lifecycle4",), ("lifecycle4",), True, ()),
    Relationship("HAS_CATEGORY", ("lifecycle4",), ("lifecycle4",), True, ()),
    Relationship("USES_VARIABLE", ("lifecycle4",), ("lifecycle4",), True, ()),
    Relationship("ELSE_IF", ("lifecycle4",), ("lifecycle4",), True, ()),
    Relationship("AGENCYORGANIZATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("APPROVALREVIEW", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("APPROVALREVIEWDOCUMENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ARCHIVE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ARCHIVEORGANIZATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ASKS_QUESTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("AUTHORIZINGAGENCY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("BASEDONSAMPLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("BASED_ON", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("BROADER", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CATEGORYMAP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CLASSIFICATIONCORRESPONDENCETABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CLASSIFICATIONINDEX", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CLASSIFICATIONITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CLASSIFICATIONLEVEL", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CLASSIFICATIONSERIES", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CODEDDATAASNUMERIC", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CODEDDATAASTEXT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CODELISTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CODESCLASSIFICATIONITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("COMPARISON", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("COMPLIANCECONCEPT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("COMPONENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("COMPONENTSAMPLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONCEPTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONCEPTMAP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONCEPTUALCOMPONENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONCEPTUALVARIABLEGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONDITIONALVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONTACT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONTACTORGANIZATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONTACTPERSON", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONTRIBUTOR", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONTROLCONSTRUCTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CONTROLLEDVOCABULARYCODELIST", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CREATOR", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CURRENTSTATISTICALCLASSIFICATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("CUSTODIAN", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DATACAPTUREDEVELOPMENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DATACOLLECTORORGANIZATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DDIPROFILE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEFAULTDATETIMEDATATYPE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEFAULTMISSINGVALUES", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEFAULTNUMERICDATATYPE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEFAULTTEXTDATATYPE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEFAULTVARIABLESCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEFINED_BY_CONCEPT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEFININGCATEGORY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEPENDENTVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEPOSITORYGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEPOSITORYOBJECT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEPOSITORYRESOURCEPACKAGE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEPOSITORYSTUDYUNIT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DERIVEDFROM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEVELOPMENTACTIVITYGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEVELOPMENTIMPLEMENTATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEVELOPMENTPLAN", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("DEVELOPMENTRESULTS", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ELSE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ENFORCEMENTAGENCYORGANIZATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("EVALUATOR", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("EXCLUDEDCLASSIFICATIONITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("EXCLUDESCONCEPT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("FILTERVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("FUNDINGDOCUMENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GENERALINSTRUCTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GENERATIONINSTRUCTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GEOGRAPHICLOCATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GEOGRAPHICLOCATIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GEOGRAPHICSTRUCTURE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GEOGRAPHICSTRUCTUREGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GEOGRAPHYSTRUCTUREVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GROUPINGCONCEPT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GROUPINGPOPULATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("GROUPINGUNIVERSE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_DATA_COLLECTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_DATA_RELATIONSHIP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_INSTRUCTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_PHYSICAL_INSTANCE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_RELATED_MATERIAL", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_REPRESENTATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_REPRESENTED_VARIABLE_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("HAS_VALUE_REPRESENTATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IDENTIFYINGVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IMPUTATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INCLUDESCONCEPT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INDEPENDENTVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INFORMATIONCLASSIFICATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INLINENCUBERECORDLAYOUT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INPUTMEASUREMENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INPUTQUESTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INPUTVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INSTRUCTIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("INSTRUMENTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_CATEGORY_GROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_CLASSIFICATION_FAMILY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_CODELIST_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_CONCEPTUAL_VARIABLE_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_CONCEPT_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_CONTROL_CONSTRUCT_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_DEVELOPMENT_ACTIVITY_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_GEOGRAPHIC_LOCATION_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_GEOGRAPHIC_STRUCTURE_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_INSTRUCTION_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_INSTRUMENT_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_MEASUREMENT_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_NCUBE_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_PROCESSING_EVENT_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_PROCESSING_INSTRUCTION_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_QUESTION_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_REPRESENTED_VARIABLE_GROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_SAMPLING_INFORMATION_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_UNIT_TYPE_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_UNIVERSE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_UNIVERSE_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("IN_VARIABLE_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("KEYVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("LOCALGROUPCONTENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("LOCALHOLDINGPACKAGE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("LOCALOBJECT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("LOCALRESOURCEPACKAGECONTENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("LOCALSTUDYUNITCONTENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("LOGICALPRODUCT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("MAINTENANCEUNIT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("MANAGEDITEMMAP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("MANAGEDREPRESENTATIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("MANAGEDREPRESENTATIONSCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("MEASUREMENTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("MISSINGVALUES", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("NARROWER", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("NCUBE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("NCUBEGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("NCUBEINSTANCE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("NCUBEINSTANCEI", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("NCUBEINSTANCET", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ORGANIZATIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ORGANIZATIONSCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("ORIGINALARCHIVEORGANIZATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("OTHERMATERIAL", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("OTHERMATERIALGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("OTHERMATERIALSCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("OVERRIDDENCODE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("OWNER", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PARENTCLASSIFICATIONITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PHYSICALDATAPRODUCT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PHYSICALINSTANCEGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PHYSICALSTRUCTURE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PHYSICALSTRUCTUREGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PHYSICALSTRUCTURELINK", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PHYSICALSTRUCTURESCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("POPULATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("POPULATIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("POPULATIONSCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PREDECESSOR", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PROCESSINGEVENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PROCESSINGEVENTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PROCESSINGINSTRUCTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PROCESSINGINSTRUCTIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PROPRIETARYRECORDLAYOUT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("PUBLISHER", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("QUALITYSCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("QUALITYSTANDARD", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("QUALITYSTANDARDGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("QUALITYSTATEMENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("QUALITYSTATEMENTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("QUESTIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("QUESTIONMAP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RECOMMENDEDSAMPLEFRAME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RECORDLAYOUT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RECORDLAYOUTGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RECORDLAYOUTSCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("REFERENCES_INDIVIDUAL", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("REFERENCES_ORGANIZATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("REFERENCES_QUESTION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("REFERENCES_VARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RELATED", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RELATEDTO", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RELATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("REPRESENTATIONMAP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RESPONSEDOMAIN", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RESPONSIBLEAGENCY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("RESPONSIBLEFORSAMPLING", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("REVIEWOBJECT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLEFRAME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLEFRAMEUSED", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLELOCATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLESIZEFORMULA", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLINGINFORMATIONGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLINGPLAN", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLINGPLANIMPLEMENTED", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLINGSTAGE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SAMPLINGUNIT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SIMILARCONCEPT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCECLASSIFICATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCECLASSIFICATIONITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCEFRAME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCEITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCELEVEL", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCELINKVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCESCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SOURCEVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("STUDYUNIT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SUBCATEGORY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SUBCLASSOF", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SUBUNIVERSECLASS", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SUCCESSOR", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("SUCCESSORCLASSIFICATIONITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("TABULARNCUBERECORDLAYOUT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("TARGETCLASSIFICATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("TARGETCLASSIFICATIONITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("TARGETITEM", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("TARGETLEVEL", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("TARGETLINKVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("TARGETSCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("THEN", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("UNITTYPE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("UNITTYPECLASSIFIED", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("UNITTYPEGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("UNIVERSEGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("UNIVERSEMAP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("UNTIL", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_CATEGORY_SCHEME", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_CODELIST", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_CONCEPT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_CONCEPTUAL_VARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_DEVELOPMENT_ACTIVITY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_INSTRUMENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_MEASUREMENT", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_METHODOLOGY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_REPRESENTED_VARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_RESOURCE_PACKAGE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("USES_STATISTICAL_CLASSIFICATION", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("VARIABLEGROUP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("VARIABLEMAP", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("VARIABLESTATISTICS", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("VARIANTOF", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("VERSIONRESPONSIBILITY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("WEIGHTING", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("WEIGHTINGMETHODOLOGY", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("WEIGHTINGPROCESS", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("WEIGHTVARIABLE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship("WHILE", ("lifecycle4",), ("lifecycle4",), False, ()),
    Relationship(
        "IN_DATASET",
        ("codebook", "lifecycle", "cdi"),
        ("system.Dataset",),
        False,
        (
            Property("source", "str", True),
            Property("flavor", "str", True),
            Property("line", "int", False),
        ),
    ),
    Relationship("HAS_ENTRY_POINT", ("system.Dataset",), ("lifecycle",), False, ()),
)

# The schema statements, in order: the key constraint, the node indexes,
# then each label's indexes. Every name starts with ddigraph_.
DDL: tuple[str, ...] = (
    (
        "CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS\n"
        "FOR (n:DDINode) REQUIRE n.key IS UNIQUE"
    ),
    ("CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS\nFOR (n:DDINode) ON (n.urn)"),
    ("CREATE RANGE INDEX ddigraph_DDINode_ddi_id IF NOT EXISTS\nFOR (n:DDINode) ON (n.ddi_id)"),
    (
        "CREATE RANGE INDEX ddigraph_DDINode_dataset_id IF NOT EXISTS\n"
        "FOR (n:DDINode) ON (n.dataset_id)"
    ),
    ("CREATE RANGE INDEX ddigraph_CDIActivity_name IF NOT EXISTS\nFOR (n:CDIActivity) ON (n.name)"),
    (
        "CREATE RANGE INDEX ddigraph_CDIAgent_agent_type IF NOT EXISTS\n"
        "FOR (n:CDIAgent) ON (n.agent_type)"
    ),
    ("CREATE RANGE INDEX ddigraph_CDIAgent_name IF NOT EXISTS\nFOR (n:CDIAgent) ON (n.name)"),
    ("CREATE RANGE INDEX ddigraph_CDICategory_name IF NOT EXISTS\nFOR (n:CDICategory) ON (n.name)"),
    (
        "CREATE RANGE INDEX ddigraph_CDICategorySet_name IF NOT EXISTS\n"
        "FOR (n:CDICategorySet) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIClassificationFamily_name IF NOT EXISTS\n"
        "FOR (n:CDIClassificationFamily) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIClassificationIndex_name IF NOT EXISTS\n"
        "FOR (n:CDIClassificationIndex) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIClassificationItem_code IF NOT EXISTS\n"
        "FOR (n:CDIClassificationItem) ON (n.code)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIClassificationItem_name IF NOT EXISTS\n"
        "FOR (n:CDIClassificationItem) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIClassificationSeries_name IF NOT EXISTS\n"
        "FOR (n:CDIClassificationSeries) ON (n.name)"
    ),
    ("CREATE RANGE INDEX ddigraph_CDICode_value IF NOT EXISTS\nFOR (n:CDICode) ON (n.value)"),
    ("CREATE RANGE INDEX ddigraph_CDICodeList_name IF NOT EXISTS\nFOR (n:CDICodeList) ON (n.name)"),
    ("CREATE RANGE INDEX ddigraph_CDIConcept_name IF NOT EXISTS\nFOR (n:CDIConcept) ON (n.name)"),
    (
        "CREATE RANGE INDEX ddigraph_CDIConceptMap_name IF NOT EXISTS\n"
        "FOR (n:CDIConceptMap) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIConceptSystem_name IF NOT EXISTS\n"
        "FOR (n:CDIConceptSystem) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIConceptSystemCorrespondence_name IF NOT EXISTS\n"
        "FOR (n:CDIConceptSystemCorrespondence) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIConceptualVariable_name IF NOT EXISTS\n"
        "FOR (n:CDIConceptualVariable) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDICorrespondenceTable_name IF NOT EXISTS\n"
        "FOR (n:CDICorrespondenceTable) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIDataSet_dataset_type IF NOT EXISTS\n"
        "FOR (n:CDIDataSet) ON (n.dataset_type)"
    ),
    ("CREATE RANGE INDEX ddigraph_CDIDataSet_name IF NOT EXISTS\nFOR (n:CDIDataSet) ON (n.name)"),
    (
        "CREATE RANGE INDEX ddigraph_CDIDataStore_name IF NOT EXISTS\n"
        "FOR (n:CDIDataStore) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIDataStructure_name IF NOT EXISTS\n"
        "FOR (n:CDIDataStructure) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIDataStructure_structure_type IF NOT EXISTS\n"
        "FOR (n:CDIDataStructure) ON (n.structure_type)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIDataStructureComponent_component_type IF NOT EXISTS\n"
        "FOR (n:CDIDataStructureComponent) ON (n.component_type)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIDataStructureComponent_name IF NOT EXISTS\n"
        "FOR (n:CDIDataStructureComponent) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIGenericEntity_entity_type IF NOT EXISTS\n"
        "FOR (n:CDIGenericEntity) ON (n.entity_type)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIInstanceVariable_name IF NOT EXISTS\n"
        "FOR (n:CDIInstanceVariable) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDILogicalRecord_name IF NOT EXISTS\n"
        "FOR (n:CDILogicalRecord) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIPhysicalDataSet_name IF NOT EXISTS\n"
        "FOR (n:CDIPhysicalDataSet) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIPhysicalRecordSegment_name IF NOT EXISTS\n"
        "FOR (n:CDIPhysicalRecordSegment) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIPopulation_name IF NOT EXISTS\n"
        "FOR (n:CDIPopulation) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIProcessingAgent_agent_type IF NOT EXISTS\n"
        "FOR (n:CDIProcessingAgent) ON (n.agent_type)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIProcessingAgent_name IF NOT EXISTS\n"
        "FOR (n:CDIProcessingAgent) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIRepresentedVariable_name IF NOT EXISTS\n"
        "FOR (n:CDIRepresentedVariable) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIStatisticalClassification_name IF NOT EXISTS\n"
        "FOR (n:CDIStatisticalClassification) ON (n.name)"
    ),
    ("CREATE RANGE INDEX ddigraph_CDIUnitType_name IF NOT EXISTS\nFOR (n:CDIUnitType) ON (n.name)"),
    ("CREATE RANGE INDEX ddigraph_CDIUniverse_name IF NOT EXISTS\nFOR (n:CDIUniverse) ON (n.name)"),
    (
        "CREATE RANGE INDEX ddigraph_CDIValueDomain_domain_type IF NOT EXISTS\n"
        "FOR (n:CDIValueDomain) ON (n.domain_type)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIValueDomain_name IF NOT EXISTS\n"
        "FOR (n:CDIValueDomain) ON (n.name)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_CDIVariableRelationship_name IF NOT EXISTS\n"
        "FOR (n:CDIVariableRelationship) ON (n.name)"
    ),
    ("CREATE RANGE INDEX ddigraph_CodeList_name IF NOT EXISTS\nFOR (n:CodeList) ON (n.name)"),
    ("CREATE RANGE INDEX ddigraph_Contributor_name IF NOT EXISTS\nFOR (n:Contributor) ON (n.name)"),
    (
        "CREATE RANGE INDEX ddigraph_Coverage_coverage_type IF NOT EXISTS\n"
        "FOR (n:Coverage) ON (n.coverage_type)"
    ),
    (
        "CREATE RANGE INDEX ddigraph_DDIGenericIdentifiable_element_tag IF NOT EXISTS\n"
        "FOR (n:DDIGenericIdentifiable) ON (n.element_tag)"
    ),
    ("CREATE RANGE INDEX ddigraph_Dataset_name IF NOT EXISTS\nFOR (n:Dataset) ON (n.name)"),
    ("CREATE RANGE INDEX ddigraph_Funding_agency IF NOT EXISTS\nFOR (n:Funding) ON (n.agency)"),
    ("CREATE RANGE INDEX ddigraph_Individual_name IF NOT EXISTS\nFOR (n:Individual) ON (n.name)"),
    ("CREATE RANGE INDEX ddigraph_Instrument_name IF NOT EXISTS\nFOR (n:Instrument) ON (n.name)"),
    (
        "CREATE RANGE INDEX ddigraph_QuestionConstruct_name IF NOT EXISTS\n"
        "FOR (n:QuestionConstruct) ON (n.name)"
    ),
    ("CREATE RANGE INDEX ddigraph_Sequence_name IF NOT EXISTS\nFOR (n:Sequence) ON (n.name)"),
    ("CREATE RANGE INDEX ddigraph_Software_name IF NOT EXISTS\nFOR (n:Software) ON (n.name)"),
)

# The statement that writes nodes, by flavor and label.
NODE_CYPHER: dict[tuple[str, str], str] = {
    ("cdi", "CDIActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIActivity, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIAgent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIAgent, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.agent_type = row.agent_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDICategory"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICategory, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDICategorySet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICategorySet, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIClassificationFamily"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationFamily, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIClassificationIndex"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationIndex, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIClassificationItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.code = row.code\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIClassificationSeries"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationSeries, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDICode"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICode, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.value = row.value\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDICodeList"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICodeList, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIConcept"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConcept, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIConceptMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptMap, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIConceptSystem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptSystem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIConceptSystemCorrespondence"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptSystemCorrespondence, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIConceptualVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptualVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDICorrespondenceTable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICorrespondenceTable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIDataSet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIDataSet, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.dataset_type = row.dataset_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIDataStore"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIDataStore, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIDataStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIDataStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.structure_type = row.structure_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIInstanceVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIInstanceVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDILogicalRecord"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDILogicalRecord, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIPhysicalDataSet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIPhysicalDataSet, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIPhysicalRecordSegment"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIPhysicalRecordSegment, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIPopulation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIPopulation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIProcessingAgent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIProcessingAgent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.agent_type = row.agent_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIRepresentedVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIRepresentedVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIStatisticalClassification"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIStatisticalClassification, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIUnitType"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIUnitType, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIUniverse"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIUniverse, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIValueDomain"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIValueDomain, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.domain_type = row.domain_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIVariableRelationship"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIVariableRelationship, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIDataStructureComponent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIDataStructureComponent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.component_type = row.component_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi", "CDIGenericEntity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIGenericEntity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.entity_type = row.entity_type, n.value = row.value\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIActivity, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIAgent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIAgent, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.agent_type = row.agent_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDICategory"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICategory, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDICategorySet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICategorySet, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIClassificationFamily"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationFamily, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIClassificationIndex"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationIndex, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIClassificationItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.code = row.code\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIClassificationSeries"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIClassificationSeries, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDICode"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICode, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.value = row.value\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDICodeList"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICodeList, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIConcept"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConcept, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIConceptMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptMap, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIConceptSystem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptSystem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIConceptSystemCorrespondence"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptSystemCorrespondence, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIConceptualVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIConceptualVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDICorrespondenceTable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDICorrespondenceTable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIDataSet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIDataSet, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.dataset_type = row.dataset_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIDataStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIDataStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.structure_type = row.structure_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIDataStructureComponent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIDataStructureComponent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.component_type = row.component_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIInstanceVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIInstanceVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDILogicalRecord"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDILogicalRecord, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDILogicalRecordRepository"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDILogicalRecordRepository, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIPhysicalDataSet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIPhysicalDataSet, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIPopulation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIPopulation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIProcessingAgent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIProcessingAgent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.agent_type = row.agent_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIRepresentedVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIRepresentedVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDISegment"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDISegment, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIStatisticalClassification"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIStatisticalClassification, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIUnitType"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIUnitType, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIUniverse"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIUniverse, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.dataset_id = row.dataset_id, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIValueDomain"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIValueDomain, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.domain_type = row.domain_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIVariableRelationship"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIVariableRelationship, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("cdi11", "CDIGenericEntity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CDIGenericEntity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.dataset_id = row.dataset_id, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.entity_type = row.entity_type, n.value = row.value\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "Study"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Study, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object, n.title = row.title,\n"
        "  n.title_lang = row.title_lang, n.abstract = row.abstract,\n"
        "  n.abstract_lang = row.abstract_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.rationale = row.rationale,\n"
        "  n.rationale_lang = row.rationale_lang, n.language = row.language,\n"
        "  n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.title_translations, n.title_translation_langs, n.abstract_translations,\n"
        "  n.abstract_translation_langs, n.description_translations,\n"
        "  n.description_translation_langs, n.rationale_translations,\n"
        "  n.rationale_translation_langs"
    ),
    ("codebook", "Variable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Variable, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.question_text = row.question_text,\n"
        "  n.question_text_lang = row.question_text_lang,\n"
        "  n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs,\n"
        "  n.question_text_translations, n.question_text_translation_langs"
    ),
    ("codebook", "Question"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Question, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.question_text = row.question_text,\n"
        "  n.question_text_lang = row.question_text_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.question_text_translations, n.question_text_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "QuestionItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.question_text = row.question_text,\n"
        "  n.question_text_lang = row.question_text_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.question_text_translations, n.question_text_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "QuestionGrid"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionGrid, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.question_text = row.question_text,\n"
        "  n.question_text_lang = row.question_text_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.question_text_translations, n.question_text_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "QuestionFlow"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionFlow, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.question_text = row.question_text,\n"
        "  n.question_text_lang = row.question_text_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.question_text_translations, n.question_text_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "Concept"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Concept, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "Universe"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Universe, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "Category"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Category, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object, n.code = row.code,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "CodeScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeScheme, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "CodeList"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeList, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "DataFile"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataFile, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object, n.uri = row.uri\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "Organization"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Organization, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.abbreviation = row.abbreviation\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "Series"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Series, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.rationale = row.rationale, n.rationale_lang = row.rationale_lang,\n"
        "  n.language = row.language, n.external_references = row.external_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs,\n"
        "  n.rationale_translations, n.rationale_translation_langs"
    ),
    ("codebook", "Group"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Group, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "VarGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VarGroup, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "CategoryGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CategoryGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "DataCollectionEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataCollectionEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "LogicalRecord"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LogicalRecord, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "PhysicalStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "OtherMaterial"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OtherMaterial, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object, n.uri = row.uri\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "SamplingProcedure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingProcedure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "Weight"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Weight, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "Representation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Representation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "MethodologyNote"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MethodologyNote, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "ProcessingEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "Software"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Software, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "AccessCondition"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:AccessCondition, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "Citation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Citation, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object, n.title = row.title,\n"
        "  n.title_lang = row.title_lang, n.bibliographic = row.bibliographic,\n"
        "  n.bibliographic_lang = row.bibliographic_lang, n.authors = row.authors\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.title_translations, n.title_translation_langs, n.bibliographic_translations,\n"
        "  n.bibliographic_translation_langs"
    ),
    ("codebook", "Coverage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Coverage, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.coverage_type = row.coverage_type, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.start_date = row.start_date,\n"
        "  n.end_date = row.end_date\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "Funding"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Funding, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.grant_number = row.grant_number\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "Contributor"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Contributor, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object, n.role = row.role\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "CollectionInstrument"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CollectionInstrument, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.instrument_type = row.instrument_type, n.element_type = row.element_type,\n"
        "  n.external_instrument_locations = row.external_instrument_locations,\n"
        "  n.fielded_languages = row.fielded_languages,\n"
        "  n.development_results_references = row.development_results_references\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "ControlConstruct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ControlConstruct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.construct_type = row.construct_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "RepresentedVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentedVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("codebook", "Comparison"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Comparison, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.comparison_type = row.comparison_type, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "AccessPolicy"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:AccessPolicy, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.policy_type = row.policy_type, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "NCube"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCube, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "NCubeGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeGroup, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "DocumentDescription"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DocumentDescription, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object, n.title = row.title,\n"
        "  n.title_lang = row.title_lang, n.description = row.description,\n"
        "  n.description_lang = row.description_lang, n.producer = row.producer\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.title_translations, n.title_translation_langs, n.description_translations,\n"
        "  n.description_translation_langs"
    ),
    ("codebook", "SampleFrame"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SampleFrame, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.ddi_id = row.ddi_id, n.urn = row.urn,\n"
        "  n.agency = row.agency, n.version = row.version, n.name = row.name,\n"
        "  n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "QualityStatement"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStatement, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.standard = row.standard\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "StudyAuthorization"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StudyAuthorization, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.authorization_statement = row.authorization_statement,\n"
        "  n.authorization_statement_lang = row.authorization_statement_lang,\n"
        "  n.description = row.description, n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.authorization_statement_translations,\n"
        "  n.authorization_statement_translation_langs, n.description_translations,\n"
        "  n.description_translation_langs"
    ),
    ("codebook", "StudyDevelopment"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StudyDevelopment, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.activity_type = row.activity_type, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "ExPostEvaluation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ExPostEvaluation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.completion_date = row.completion_date, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("codebook", "DDIGenericIdentifiable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DDIGenericIdentifiable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.dataset_id = row.dataset_id,\n"
        "  n.ddi_id = row.ddi_id, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.reusable_id = row.reusable_id, n.reusable_version = row.reusable_version,\n"
        "  n.reusable_urn = row.reusable_urn, n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object,\n"
        "  n.element_tag = row.element_tag, n.description = row.description,\n"
        "  n.description_lang = row.description_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.description_translations, n.description_translation_langs"
    ),
    ("lifecycle", "Access"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Access, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ActionToMinimizeLosses"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ActionToMinimizeLosses, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "AggregationVariables"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:AggregationVariables, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ApprovalReview"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ApprovalReview, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ApprovalReviewDocument"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ApprovalReviewDocument, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Archive"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Archive, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Attribute"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Attribute, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "AuthorizedSource"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:AuthorizedSource, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Category"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Category, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.category_label = row.category_label,\n"
        "  n.category_label_lang = row.category_label_lang,\n"
        "  n.category_label_translations = row.category_label_translations,\n"
        "  n.category_label_translation_langs = row.category_label_translation_langs\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CategoryGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CategoryGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CategoryMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CategoryMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CategoryScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CategoryScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.category_count = row.category_count\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ClassificationCorrespondenceTable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationCorrespondenceTable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ClassificationFamily"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationFamily, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ClassificationIndex"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationIndex, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ClassificationItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.code = row.code\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ClassificationLevel"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationLevel, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ClassificationSeries"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationSeries, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Code"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Code, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.value = row.value\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CodeList"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeList, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.code_count = row.code_count\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CodeListGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeListGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CodeListScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeListScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CognitiveExpertReviewActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CognitiveExpertReviewActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CognitiveInterviewActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CognitiveInterviewActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Collection"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Collection, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CollectionEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CollectionEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CollectionSituation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CollectionSituation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Comparison"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Comparison, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ComputationItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ComputationItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Concept"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Concept, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ConceptGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ConceptMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ConceptScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ConceptualComponent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualComponent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ConceptualVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ConceptualVariableGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualVariableGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ConceptualVariableScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualVariableScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ContentReviewActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ContentReviewActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ControlConstructGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ControlConstructGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ControlConstructScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ControlConstructScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "CoordinateRegion"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CoordinateRegion, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DDIInstance"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DDIInstance, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DDIProfile"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DDIProfile, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DataCaptureDevelopment"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataCaptureDevelopment, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DataCollection"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataCollection, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DataCollectionMethodology"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataCollectionMethodology, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DataRelationship"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataRelationship, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DataSet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataSet, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DefaultAccess"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DefaultAccess, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DevelopmentActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.activity_type = row.activity_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DevelopmentActivityGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentActivityGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DevelopmentActivityScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentActivityScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DevelopmentImplementation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentImplementation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DevelopmentPlan"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentPlan, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DevelopmentResults"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentResults, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DevelopmentStep"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentStep, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "DeviationFromSampleDesign"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DeviationFromSampleDesign, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Embargo"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Embargo, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "FocusGroupActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:FocusGroupActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "FundingDocument"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:FundingDocument, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeneralInstruction"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeneralInstruction, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GenerationInstruction"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GenerationInstruction, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeographicLevel"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLevel, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeographicLocation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLocation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeographicLocationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLocationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeographicLocationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLocationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeographicStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeographicStructureGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicStructureGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GeographicStructureScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicStructureScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GrossFileStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GrossFileStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "GrossRecordStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GrossRecordStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Group"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Group, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Identifiable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Identifiable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "IfThenElse"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:IfThenElse, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.condition = row.condition\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "InParameter"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InParameter, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Individual"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Individual, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.given_name = row.given_name, n.family_name = row.family_name\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "InformationClassification"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InformationClassification, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Instruction"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Instruction, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "InstructionGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InstructionGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Instrument"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Instrument, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "InstrumentGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InstrumentGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "InstrumentScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InstrumentScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "InterviewerInstructionScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InterviewerInstructionScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ItemMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ItemMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LifecycleEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LifecycleEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LocalGroupContent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LocalGroupContent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LocalHoldingPackage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LocalHoldingPackage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LocalResourcePackageContent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LocalResourcePackageContent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LocalStudyUnitContent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LocalStudyUnitContent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LocationValue"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LocationValue, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LogicalProduct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LogicalProduct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "LogicalRecord"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LogicalRecord, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Loop"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Loop, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.condition = row.condition\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedDateTimeRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedDateTimeRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedItemMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedItemMap, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedMissingValuesRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedMissingValuesRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedNumericRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedNumericRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedRepresentationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedRepresentationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedRepresentationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedRepresentationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedScaleRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedScaleRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ManagedTextRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedTextRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "MeasureDefinition"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasureDefinition, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "MeasurementConstruct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementConstruct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "MeasurementGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "MeasurementItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.measurement_text = row.measurement_text,\n"
        "  n.measurement_text_lang = row.measurement_text_lang,\n"
        "  n.measurement_text_translations = row.measurement_text_translations,\n"
        "  n.measurement_text_translation_langs = row.measurement_text_translation_langs\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "MeasurementScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Methodology"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Methodology, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ModeOfCollection"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ModeOfCollection, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "NCube"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCube, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "NCubeGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeGroup, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "NCubeInstance"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeInstance, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "NCubeScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeScheme, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Organization"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Organization, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "OrganizationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OrganizationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "OrganizationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OrganizationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "OtherMaterial"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OtherMaterial, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.url = row.url\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "OtherMaterialGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OtherMaterialGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "OtherMaterialScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OtherMaterialScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "OutParameter"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OutParameter, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PhysicalDataProduct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalDataProduct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PhysicalInstance"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalInstance, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PhysicalInstanceGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalInstanceGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PhysicalRecordSegment"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalRecordSegment, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PhysicalStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PhysicalStructureGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalStructureGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PhysicalStructureScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalStructureScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "PretestActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PretestActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ProcessingEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ProcessingEventGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingEventGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ProcessingEventScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingEventScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ProcessingInstructionGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingInstructionGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ProcessingInstructionScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingInstructionScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QualityScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QualityStandard"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStandard, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QualityStandardGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStandardGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QualityStatement"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStatement, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QualityStatementGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStatementGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QuestionBlock"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionBlock, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QuestionConstruct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionConstruct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QuestionGrid"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionGrid, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.response_type = row.response_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QuestionGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QuestionMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QuestionScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RecordLayout"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordLayout, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RecordLayoutGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordLayoutGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RecordLayoutScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordLayoutScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RecordRelationship"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordRelationship, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Relation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Relation, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RepeatUntil"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepeatUntil, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.condition = row.condition\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RepeatWhile"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepeatWhile, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.condition = row.condition\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RepresentationMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentationMap, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RepresentedVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentedVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RepresentedVariableGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentedVariableGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "RepresentedVariableScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentedVariableScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "ResourcePackage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ResourcePackage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.title = row.title, n.title_lang = row.title_lang,\n"
        "  n.title_translations = row.title_translations,\n"
        "  n.title_translation_langs = row.title_translation_langs\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Sample"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Sample, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SampleFrame"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SampleFrame, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SampleFrameAccess"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SampleFrameAccess, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SampleStep"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SampleStep, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SamplingInformationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingInformationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SamplingInformationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingInformationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SamplingPlan"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingPlan, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SamplingProcedure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingProcedure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SamplingStage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingStage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Sequence"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Sequence, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.construct_count = row.construct_count\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SpatialCoverage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SpatialCoverage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Split"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Split, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SplitJoin"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SplitJoin, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "StandardWeight"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StandardWeight, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "StatementItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StatementItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "StatisticalClassification"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StatisticalClassification, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "StudyUnit"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StudyUnit, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.title = row.title, n.title_lang = row.title_lang,\n"
        "  n.title_translations = row.title_translations,\n"
        "  n.title_translation_langs = row.title_translation_langs\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "SubUniverseClass"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SubUniverseClass, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "TemporalCoverage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TemporalCoverage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "TimeMethod"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TimeMethod, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "TopicalCoverage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TopicalCoverage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "TranslationActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TranslationActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "UnitType"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UnitType, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "UnitTypeGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UnitTypeGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "UnitTypeScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UnitTypeScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Universe"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Universe, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "UniverseGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UniverseGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "UniverseMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UniverseMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "UniverseScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UniverseScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Variable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Variable, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.representation_type = row.representation_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "VariableGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VariableGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "VariableMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VariableMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "VariableScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VariableScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "VariableStatistics"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VariableStatistics, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "Weighting"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Weighting, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "WeightingMethodology"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:WeightingMethodology, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle", "QuestionItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.name_translations = row.name_translations,\n"
        "  n.name_translation_langs = row.name_translation_langs, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.label_translations = row.label_translations,\n"
        "  n.label_translation_langs = row.label_translation_langs,\n"
        "  n.description = row.description, n.description_lang = row.description_lang,\n"
        "  n.description_translations = row.description_translations,\n"
        "  n.description_translation_langs = row.description_translation_langs,\n"
        "  n.user_ids = row.user_ids, n.user_id_types = row.user_id_types,\n"
        "  n.question_text = row.question_text,\n"
        "  n.question_text_lang = row.question_text_lang,\n"
        "  n.question_text_translations = row.question_text_translations,\n"
        "  n.question_text_translation_langs = row.question_text_translation_langs,\n"
        "  n.response_type = row.response_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason"
    ),
    ("lifecycle4", "Access"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Access, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ActionToMinimizeLosses"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ActionToMinimizeLosses, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "AggregationVariables"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:AggregationVariables, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ApprovalReview"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ApprovalReview, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Archive"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Archive, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Attribute"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Attribute, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "AuthorizedSource"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:AuthorizedSource, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Category"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Category, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.category_label = row.category_label,\n"
        "  n.category_label_lang = row.category_label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs,\n"
        "  n.category_label_translations, n.category_label_translation_langs"
    ),
    ("lifecycle4", "CategoryGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CategoryGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CategoryScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CategoryScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ClassificationCorrespondenceTable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationCorrespondenceTable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ClassificationFamily"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationFamily, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ClassificationIndex"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationIndex, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ClassificationItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ClassificationLevel"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationLevel, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ClassificationSeries"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ClassificationSeries, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Code"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Code, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CodeList"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeList, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CodeListGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeListGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CodeListScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CodeListScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CognitiveExpertReviewActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CognitiveExpertReviewActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CognitiveInterviewActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CognitiveInterviewActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CollectionEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CollectionEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CollectionSituation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CollectionSituation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Comparison"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Comparison, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ComputationItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ComputationItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Concept"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Concept, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ConceptGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ConceptScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ConceptualComponent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualComponent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ConceptualVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ConceptualVariableGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualVariableGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ConceptualVariableScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ConceptualVariableScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ContentReviewActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ContentReviewActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ControlConstructGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ControlConstructGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ControlConstructScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ControlConstructScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "CoordinateRegion"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:CoordinateRegion, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DDIInstance"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DDIInstance, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DDIProfile"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DDIProfile, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DataCaptureDevelopment"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataCaptureDevelopment, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DataCollection"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataCollection, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DataCollectionMethodology"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataCollectionMethodology, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DataRelationship"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataRelationship, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DataSet"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DataSet, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DefaultAccess"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DefaultAccess, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DevelopmentActivityGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentActivityGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DevelopmentActivityScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentActivityScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DevelopmentImplementation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentImplementation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DevelopmentPlan"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentPlan, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DevelopmentResults"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentResults, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DevelopmentStep"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DevelopmentStep, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "DeviationFromSampleDesign"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:DeviationFromSampleDesign, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Embargo"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Embargo, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "FocusGroupActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:FocusGroupActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeneralInstruction"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeneralInstruction, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GenerationInstruction"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GenerationInstruction, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GenericMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GenericMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeographicLevel"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLevel, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeographicLocation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLocation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeographicLocationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLocationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeographicLocationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicLocationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeographicStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeographicStructureGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicStructureGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GeographicStructureScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GeographicStructureScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GrossFileStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GrossFileStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "GrossRecordStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:GrossRecordStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Group"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Group, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Identifiable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Identifiable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "IfThenElse"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:IfThenElse, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "InLineNCubeRecordLayout"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InLineNCubeRecordLayout, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "InParameter"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InParameter, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Individual"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Individual, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "InformationClassification"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InformationClassification, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Instruction"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Instruction, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "InstructionGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InstructionGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Instrument"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Instrument, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "InstrumentGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InstrumentGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "InstrumentScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InstrumentScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "InterviewerInstructionScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:InterviewerInstructionScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ItemMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ItemMap, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "LifecycleEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LifecycleEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "LocalHoldingPackage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LocalHoldingPackage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "LocationValue"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LocationValue, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "LogicalProduct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LogicalProduct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "LogicalRecord"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:LogicalRecord, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Loop"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Loop, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedCategoryRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedCategoryRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedCodeRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedCodeRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedDateTimeRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedDateTimeRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedDistributionRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedDistributionRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedExternalCategoryRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedExternalCategoryRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedGeographicLocationCodeRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedGeographicLocationCodeRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedGeographicRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedGeographicRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedGeographicStructureCodeRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedGeographicStructureCodeRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedLocationRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedLocationRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedMissingValuesRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedMissingValuesRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedNominalRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedNominalRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedNumericRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedNumericRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedRankingRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedRankingRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedRepresentationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedRepresentationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedRepresentationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedRepresentationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedScaleRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedScaleRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ManagedTextRepresentation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ManagedTextRepresentation, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "MeasureDefinition"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasureDefinition, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "MeasurementConstruct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementConstruct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "MeasurementGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "MeasurementItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "MeasurementScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:MeasurementScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Methodology"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Methodology, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ModeOfCollection"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ModeOfCollection, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "NCube"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCube, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "NCubeGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeGroup, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "NCubeInstance"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeInstance, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "NCubeInstanceI"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeInstanceI, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "NCubeInstanceT"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeInstanceT, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "NCubeScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:NCubeScheme, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Organization"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Organization, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "OrganizationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OrganizationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "OrganizationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OrganizationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "OtherMaterial"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OtherMaterial, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "OtherMaterialGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OtherMaterialGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "OtherMaterialScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OtherMaterialScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "OutParameter"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:OutParameter, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PhysicalDataProduct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalDataProduct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PhysicalInstance"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalInstance, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PhysicalInstanceGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalInstanceGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PhysicalRecordSegment"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalRecordSegment, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PhysicalStructure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalStructure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PhysicalStructureGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalStructureGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PhysicalStructureScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PhysicalStructureScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Population"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Population, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PopulationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PopulationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PopulationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PopulationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "PretestActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:PretestActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ProcessingEvent"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingEvent, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ProcessingEventGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingEventGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ProcessingEventScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingEventScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ProcessingInstructionGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingInstructionGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ProcessingInstructionScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProcessingInstructionScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ProprietaryRecordLayout"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ProprietaryRecordLayout, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QualityScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QualityStandard"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStandard, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QualityStandardGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStandardGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QualityStatement"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStatement, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QualityStatementGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QualityStatementGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QuestionBlock"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionBlock, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QuestionConstruct"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionConstruct, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QuestionGrid"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionGrid, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.response_type = row.response_type\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QuestionGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QuestionItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "QuestionScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:QuestionScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RecordLayout"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordLayout, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RecordLayoutGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordLayoutGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RecordLayoutScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordLayoutScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RecordRelationship"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RecordRelationship, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Relation"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Relation, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RepeatUntil"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepeatUntil, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RepeatWhile"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepeatWhile, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RepresentationMap"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentationMap, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RepresentedVariable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentedVariable, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RepresentedVariableGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentedVariableGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "RepresentedVariableScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:RepresentedVariableScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "ResourcePackage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:ResourcePackage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Sample"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Sample, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SampleFrame"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SampleFrame, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SampleFrameAccess"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SampleFrameAccess, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SampleStep"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SampleStep, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SamplingInformationGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingInformationGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SamplingInformationScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingInformationScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SamplingPlan"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingPlan, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SamplingProcedure"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingProcedure, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SamplingStage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SamplingStage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Sequence"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Sequence, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang,\n"
        "  n.construct_count = row.construct_count\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SpatialCoverage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SpatialCoverage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Split"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Split, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SplitJoin"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SplitJoin, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "StandardWeight"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StandardWeight, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "StatementItem"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StatementItem, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "StatisticalClassification"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StatisticalClassification, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "StudyUnit"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:StudyUnit, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "SubUniverseClass"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:SubUniverseClass, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "TabularNCubeRecordLayout"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TabularNCubeRecordLayout, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "TemporalCoverage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TemporalCoverage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "TimeMethod"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TimeMethod, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "TopicalCoverage"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TopicalCoverage, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "TranslationActivity"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:TranslationActivity, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "UnitType"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UnitType, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "UnitTypeGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UnitTypeGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "UnitTypeScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UnitTypeScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Universe"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Universe, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "UniverseGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UniverseGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "UniverseScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:UniverseScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Variable"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Variable, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "VariableGroup"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VariableGroup, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "VariableScheme"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VariableScheme, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "VariableStatistics"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:VariableStatistics, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "Weighting"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Weighting, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.ddi_id = row.ddi_id, n.agency = row.agency, n.version = row.version,\n"
        "  n.urn = row.urn, n.name = row.name, n.name_lang = row.name_lang,\n"
        "  n.label = row.label, n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("lifecycle4", "WeightingMethodology"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:WeightingMethodology, n.identity = row.identity,\n"
        "  n.content_hash = row.content_hash, n.ddi_id = row.ddi_id,\n"
        "  n.agency = row.agency, n.version = row.version, n.urn = row.urn,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
    ("system", "Dataset"): (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "SET n:Dataset, n.identity = row.identity, n.content_hash = row.content_hash,\n"
        "  n.dataset_id = row.dataset_id, n.key_scheme = row.key_scheme,\n"
        "  n.name = row.name, n.name_lang = row.name_lang, n.label = row.label,\n"
        "  n.label_lang = row.label_lang, n.urn = row.urn, n.agency = row.agency,\n"
        "  n.version = row.version, n.reusable_id = row.reusable_id,\n"
        "  n.reusable_version = row.reusable_version, n.reusable_urn = row.reusable_urn,\n"
        "  n.reusable_agency = row.reusable_agency,\n"
        "  n.reusable_type_of_object = row.reusable_type_of_object\n"
        "REMOVE n:Unresolved, n.unresolved_reason, n.name_translations,\n"
        "  n.name_translation_langs, n.label_translations, n.label_translation_langs"
    ),
}

# The statement that writes stubs, by label.
STUB_CYPHER: dict[str, str] = {
    "Access": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Access:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "AccessCondition": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:AccessCondition:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "AccessPolicy": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:AccessPolicy:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ActionToMinimizeLosses": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ActionToMinimizeLosses:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "AggregationVariables": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:AggregationVariables:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ApprovalReview": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ApprovalReview:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ApprovalReviewDocument": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ApprovalReviewDocument:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Archive": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Archive:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Attribute": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Attribute:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "AuthorizedSource": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:AuthorizedSource:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIActivity:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIAgent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIAgent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDICategory": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDICategory:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDICategorySet": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDICategorySet:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIClassificationFamily": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIClassificationFamily:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIClassificationIndex": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIClassificationIndex:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIClassificationItem": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIClassificationItem:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIClassificationSeries": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIClassificationSeries:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDICode": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDICode:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDICodeList": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDICodeList:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIConcept": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIConcept:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIConceptMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIConceptMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIConceptSystem": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIConceptSystem:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIConceptSystemCorrespondence": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIConceptSystemCorrespondence:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIConceptualVariable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIConceptualVariable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDICorrespondenceTable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDICorrespondenceTable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIDataSet": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIDataSet:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIDataStore": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIDataStore:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIDataStructure": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIDataStructure:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIDataStructureComponent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIDataStructureComponent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIGenericEntity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIGenericEntity:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIInstanceVariable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIInstanceVariable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDILogicalRecord": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDILogicalRecord:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDILogicalRecordRepository": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDILogicalRecordRepository:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIPhysicalDataSet": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIPhysicalDataSet:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIPhysicalRecordSegment": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIPhysicalRecordSegment:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIPopulation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIPopulation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIProcessingAgent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIProcessingAgent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIRepresentedVariable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIRepresentedVariable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDISegment": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDISegment:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIStatisticalClassification": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIStatisticalClassification:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIUnitType": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIUnitType:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIUniverse": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIUniverse:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIValueDomain": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIValueDomain:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CDIVariableRelationship": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CDIVariableRelationship:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Category": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Category:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CategoryGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CategoryGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CategoryMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CategoryMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CategoryScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CategoryScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Citation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Citation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ClassificationCorrespondenceTable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ClassificationCorrespondenceTable:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ClassificationFamily": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ClassificationFamily:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ClassificationIndex": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ClassificationIndex:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ClassificationItem": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ClassificationItem:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ClassificationLevel": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ClassificationLevel:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ClassificationSeries": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ClassificationSeries:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Code": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Code:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CodeList": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CodeList:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CodeListGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CodeListGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CodeListScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CodeListScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CodeScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CodeScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CognitiveExpertReviewActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CognitiveExpertReviewActivity:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "CognitiveInterviewActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CognitiveInterviewActivity:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "Collection": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Collection:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CollectionEvent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CollectionEvent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CollectionInstrument": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CollectionInstrument:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CollectionSituation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CollectionSituation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Comparison": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Comparison:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ComputationItem": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ComputationItem:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Concept": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Concept:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ConceptGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ConceptGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ConceptMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ConceptMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ConceptScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ConceptScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ConceptualComponent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ConceptualComponent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ConceptualVariable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ConceptualVariable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ConceptualVariableGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ConceptualVariableGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ConceptualVariableScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ConceptualVariableScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ContentReviewActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ContentReviewActivity:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Contributor": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Contributor:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ControlConstruct": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ControlConstruct:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ControlConstructGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ControlConstructGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ControlConstructScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ControlConstructScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "CoordinateRegion": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:CoordinateRegion:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Coverage": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Coverage:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DDIGenericIdentifiable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DDIGenericIdentifiable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DDIInstance": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DDIInstance:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DDIProfile": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DDIProfile:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DataCaptureDevelopment": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DataCaptureDevelopment:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DataCollection": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DataCollection:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DataCollectionEvent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DataCollectionEvent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DataCollectionMethodology": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DataCollectionMethodology:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DataFile": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DataFile:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DataRelationship": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DataRelationship:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DataSet": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DataSet:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Dataset": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Dataset:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DefaultAccess": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DefaultAccess:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DevelopmentActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DevelopmentActivity:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DevelopmentActivityGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DevelopmentActivityGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DevelopmentActivityScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DevelopmentActivityScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DevelopmentImplementation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DevelopmentImplementation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DevelopmentPlan": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DevelopmentPlan:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DevelopmentResults": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DevelopmentResults:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DevelopmentStep": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DevelopmentStep:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DeviationFromSampleDesign": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DeviationFromSampleDesign:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "DocumentDescription": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:DocumentDescription:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Embargo": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Embargo:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ExPostEvaluation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ExPostEvaluation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "FocusGroupActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:FocusGroupActivity:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Funding": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Funding:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "FundingDocument": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:FundingDocument:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeneralInstruction": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeneralInstruction:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GenerationInstruction": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GenerationInstruction:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GenericMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GenericMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeographicLevel": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeographicLevel:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeographicLocation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeographicLocation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeographicLocationGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeographicLocationGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeographicLocationScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeographicLocationScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeographicStructure": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeographicStructure:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeographicStructureGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeographicStructureGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GeographicStructureScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GeographicStructureScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GrossFileStructure": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GrossFileStructure:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "GrossRecordStructure": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:GrossRecordStructure:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Group": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Group:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Identifiable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Identifiable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "IfThenElse": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:IfThenElse:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "InLineNCubeRecordLayout": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:InLineNCubeRecordLayout:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "InParameter": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:InParameter:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Individual": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Individual:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "InformationClassification": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:InformationClassification:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Instruction": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Instruction:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "InstructionGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:InstructionGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Instrument": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Instrument:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "InstrumentGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:InstrumentGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "InstrumentScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:InstrumentScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "InterviewerInstructionScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:InterviewerInstructionScheme:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ItemMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ItemMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "LifecycleEvent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LifecycleEvent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "LocalGroupContent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LocalGroupContent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "LocalHoldingPackage": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LocalHoldingPackage:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "LocalResourcePackageContent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LocalResourcePackageContent:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "LocalStudyUnitContent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LocalStudyUnitContent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "LocationValue": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LocationValue:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "LogicalProduct": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LogicalProduct:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "LogicalRecord": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:LogicalRecord:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Loop": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Loop:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedCategoryRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedCategoryRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedCodeRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedCodeRepresentation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedDateTimeRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedDateTimeRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedDistributionRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedDistributionRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedExternalCategoryRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedExternalCategoryRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedGeographicLocationCodeRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedGeographicLocationCodeRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedGeographicRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedGeographicRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedGeographicStructureCodeRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedGeographicStructureCodeRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedItemMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedItemMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedLocationRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedLocationRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedMissingValuesRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedMissingValuesRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedNominalRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedNominalRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedNumericRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedNumericRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedRankingRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedRankingRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedRepresentationGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedRepresentationGroup:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedRepresentationScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedRepresentationScheme:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedScaleRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedScaleRepresentation:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ManagedTextRepresentation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ManagedTextRepresentation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "MeasureDefinition": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:MeasureDefinition:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "MeasurementConstruct": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:MeasurementConstruct:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "MeasurementGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:MeasurementGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "MeasurementItem": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:MeasurementItem:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "MeasurementScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:MeasurementScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Methodology": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Methodology:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "MethodologyNote": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:MethodologyNote:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ModeOfCollection": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ModeOfCollection:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "NCube": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:NCube:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "NCubeGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:NCubeGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "NCubeInstance": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:NCubeInstance:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "NCubeInstanceI": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:NCubeInstanceI:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "NCubeInstanceT": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:NCubeInstanceT:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "NCubeScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:NCubeScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Organization": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Organization:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "OrganizationGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:OrganizationGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "OrganizationScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:OrganizationScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "OtherMaterial": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:OtherMaterial:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "OtherMaterialGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:OtherMaterialGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "OtherMaterialScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:OtherMaterialScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "OutParameter": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:OutParameter:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PhysicalDataProduct": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PhysicalDataProduct:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PhysicalInstance": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PhysicalInstance:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PhysicalInstanceGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PhysicalInstanceGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PhysicalRecordSegment": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PhysicalRecordSegment:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PhysicalStructure": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PhysicalStructure:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PhysicalStructureGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PhysicalStructureGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PhysicalStructureScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PhysicalStructureScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Population": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Population:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PopulationGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PopulationGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PopulationScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PopulationScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "PretestActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:PretestActivity:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ProcessingEvent": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ProcessingEvent:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ProcessingEventGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ProcessingEventGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ProcessingEventScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ProcessingEventScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ProcessingInstructionGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ProcessingInstructionGroup:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ProcessingInstructionScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ProcessingInstructionScheme:Unresolved,\n"
        "  n.identity = row.identity, n.unresolved_reason = row.unresolved_reason"
    ),
    "ProprietaryRecordLayout": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ProprietaryRecordLayout:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QualityScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QualityScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QualityStandard": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QualityStandard:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QualityStandardGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QualityStandardGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QualityStatement": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QualityStatement:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QualityStatementGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QualityStatementGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Question": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Question:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionBlock": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionBlock:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionConstruct": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionConstruct:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionFlow": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionFlow:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionGrid": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionGrid:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionItem": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionItem:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "QuestionScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:QuestionScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RecordLayout": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RecordLayout:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RecordLayoutGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RecordLayoutGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RecordLayoutScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RecordLayoutScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RecordRelationship": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RecordRelationship:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Relation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Relation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RepeatUntil": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RepeatUntil:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RepeatWhile": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RepeatWhile:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Representation": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Representation:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RepresentationMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RepresentationMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RepresentedVariable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RepresentedVariable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RepresentedVariableGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RepresentedVariableGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "RepresentedVariableScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:RepresentedVariableScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "ResourcePackage": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:ResourcePackage:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Sample": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Sample:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SampleFrame": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SampleFrame:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SampleFrameAccess": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SampleFrameAccess:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SampleStep": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SampleStep:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SamplingInformationGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SamplingInformationGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SamplingInformationScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SamplingInformationScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SamplingPlan": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SamplingPlan:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SamplingProcedure": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SamplingProcedure:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SamplingStage": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SamplingStage:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Sequence": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Sequence:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Series": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Series:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Software": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Software:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SpatialCoverage": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SpatialCoverage:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Split": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Split:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SplitJoin": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SplitJoin:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "StandardWeight": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:StandardWeight:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "StatementItem": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:StatementItem:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "StatisticalClassification": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:StatisticalClassification:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Study": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Study:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "StudyAuthorization": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:StudyAuthorization:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "StudyDevelopment": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:StudyDevelopment:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "StudyUnit": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:StudyUnit:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "SubUniverseClass": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:SubUniverseClass:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "TabularNCubeRecordLayout": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:TabularNCubeRecordLayout:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "TemporalCoverage": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:TemporalCoverage:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "TimeMethod": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:TimeMethod:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "TopicalCoverage": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:TopicalCoverage:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "TranslationActivity": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:TranslationActivity:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "UnitType": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:UnitType:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "UnitTypeGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:UnitTypeGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "UnitTypeScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:UnitTypeScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Universe": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Universe:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "UniverseGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:UniverseGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "UniverseMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:UniverseMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "UniverseScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:UniverseScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "VarGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:VarGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Variable": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Variable:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "VariableGroup": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:VariableGroup:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "VariableMap": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:VariableMap:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "VariableScheme": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:VariableScheme:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "VariableStatistics": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:VariableStatistics:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Weight": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Weight:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "Weighting": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:Weighting:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
    "WeightingMethodology": (
        "UNWIND $rows AS row\n"
        "MERGE (n:DDINode {key: row.key})\n"
        "ON CREATE SET n:WeightingMethodology:Unresolved, n.identity = row.identity,\n"
        "  n.unresolved_reason = row.unresolved_reason"
    ),
}

# The statement that writes edges, by relationship type.
RELATIONSHIP_CYPHER: dict[str, str] = {
    "AGENCYORGANIZATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:AGENCYORGANIZATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "AGGREGATIONVARIABLES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:AGGREGATIONVARIABLES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "APPLIES_TO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:APPLIES_TO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "APPROVALREVIEW": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:APPROVALREVIEW]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "APPROVALREVIEWDOCUMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:APPROVALREVIEWDOCUMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ARCHIVE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ARCHIVE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ARCHIVEORGANIZATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ARCHIVEORGANIZATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ASKED_AS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ASKED_AS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ASKS_QUESTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ASKS_QUESTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ASSIGNS_VARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ASSIGNS_VARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ASSOCIATED_WITH": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ASSOCIATED_WITH]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ATTACHMENTREGION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ATTACHMENTREGION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ATTRIBUTE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ATTRIBUTE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "AUTHORIZEDSOURCE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:AUTHORIZEDSOURCE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "AUTHORIZINGAGENCY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:AUTHORIZINGAGENCY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "BASEDONSAMPLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:BASEDONSAMPLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "BASED_ON": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:BASED_ON]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "BROADER": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:BROADER]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CATEGORYMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CATEGORYMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CIRCUMSCRIBES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CIRCUMSCRIBES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CLASSIFICATIONCORRESPONDENCETABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CLASSIFICATIONCORRESPONDENCETABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CLASSIFICATIONINDEX": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CLASSIFICATIONINDEX]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CLASSIFICATIONITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CLASSIFICATIONITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CLASSIFICATIONLEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CLASSIFICATIONLEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CLASSIFICATIONSERIES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CLASSIFICATIONSERIES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CODE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CODE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CODEDDATAASNUMERIC": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CODEDDATAASNUMERIC]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CODEDDATAASTEXT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CODEDDATAASTEXT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CODELISTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CODELISTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CODESCLASSIFICATIONITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CODESCLASSIFICATIONITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "COMPARISON": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:COMPARISON]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "COMPLIANCECONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:COMPLIANCECONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "COMPONENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:COMPONENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "COMPONENTSAMPLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:COMPONENTSAMPLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONCEPTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONCEPTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONCEPTMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONCEPTMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONCEPTUALCOMPONENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONCEPTUALCOMPONENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONCEPTUALVARIABLEGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONCEPTUALVARIABLEGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONDITIONALVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONDITIONALVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTACT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTACT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTACTORGANIZATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTACTORGANIZATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTACTPERSON": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTACTPERSON]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTAINS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTAINS {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTRIBUTES_TO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTRIBUTES_TO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTRIBUTOR": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTRIBUTOR]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTROLCONSTRUCTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTROLCONSTRUCTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CONTROLLEDVOCABULARYCODELIST": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CONTROLLEDVOCABULARYCODELIST]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CORRESPONDS_TO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CORRESPONDS_TO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "COVERS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:COVERS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CREATOR": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CREATOR]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CURRENTSTATISTICALCLASSIFICATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CURRENTSTATISTICALCLASSIFICATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "CUSTODIAN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:CUSTODIAN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DATACAPTUREDEVELOPMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DATACAPTUREDEVELOPMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DATACOLLECTORORGANIZATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DATACOLLECTORORGANIZATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DATETIMEDOMAIN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DATETIMEDOMAIN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DATETIMEREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DATETIMEREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DDIPROFILE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DDIPROFILE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEFAULTDATETIMEDATATYPE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEFAULTDATETIMEDATATYPE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEFAULTMISSINGVALUES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEFAULTMISSINGVALUES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEFAULTNUMERICDATATYPE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEFAULTNUMERICDATATYPE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEFAULTTEXTDATATYPE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEFAULTTEXTDATATYPE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEFAULTVARIABLESCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEFAULTVARIABLESCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEFINED_BY_CONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEFINED_BY_CONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEFININGCATEGORY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEFININGCATEGORY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DENOTES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DENOTES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEPENDENTVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEPENDENTVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEPOSITORYGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEPOSITORYGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEPOSITORYOBJECT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEPOSITORYOBJECT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEPOSITORYRESOURCEPACKAGE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEPOSITORYRESOURCEPACKAGE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEPOSITORYSTUDYUNIT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEPOSITORYSTUDYUNIT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DERIVEDFROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DERIVEDFROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DESCRIBES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DESCRIBES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEVELOPMENTACTIVITYGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEVELOPMENTACTIVITYGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEVELOPMENTIMPLEMENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEVELOPMENTIMPLEMENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEVELOPMENTPLAN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEVELOPMENTPLAN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "DEVELOPMENTRESULTS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:DEVELOPMENTRESULTS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ELSE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ELSE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ELSE_IF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ELSE_IF {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "EMBARGO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:EMBARGO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ENFORCEMENTAGENCYORGANIZATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ENFORCEMENTAGENCYORGANIZATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "EVALUATOR": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:EVALUATOR]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "EXCLUDEDCLASSIFICATIONITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:EXCLUDEDCLASSIFICATIONITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "EXCLUDEDGEOGRAPHICLEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:EXCLUDEDGEOGRAPHICLEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "EXCLUDEDLOCATIONVALUE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:EXCLUDEDLOCATIONVALUE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "EXCLUDES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:EXCLUDES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "EXCLUDESCONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:EXCLUDESCONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "FILTERVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:FILTERVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "FOR": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:FOR]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "FORMATS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:FORMATS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "FUNDINGDOCUMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:FUNDINGDOCUMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "FUNDS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:FUNDS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GENERALINSTRUCTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GENERALINSTRUCTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GENERATES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GENERATES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GENERATIONINSTRUCTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GENERATIONINSTRUCTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GEOGRAPHICLAYERBASE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GEOGRAPHICLAYERBASE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GEOGRAPHICLEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GEOGRAPHICLEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GEOGRAPHICLOCATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GEOGRAPHICLOCATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GEOGRAPHICLOCATIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GEOGRAPHICLOCATIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GEOGRAPHICSTRUCTURE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GEOGRAPHICSTRUCTURE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GEOGRAPHICSTRUCTUREGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GEOGRAPHICSTRUCTUREGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GEOGRAPHYSTRUCTUREVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GEOGRAPHYSTRUCTUREVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GOVERNED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GOVERNED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GROUPINGCONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GROUPINGCONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GROUPINGPOPULATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GROUPINGPOPULATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GROUPINGUNIVERSE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GROUPINGUNIVERSE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "GROUPS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:GROUPS {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CATEGORY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CATEGORY {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CLASSIFICATION_ITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CLASSIFICATION_ITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CODE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CODE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_COMPARISON": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_COMPARISON]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_COMPONENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_COMPONENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CONCEPT_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CONCEPT_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CONCEPT_MAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CONCEPT_MAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CONSTRUCT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CONSTRUCT {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_CONTACT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_CONTACT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_DATA_COLLECTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_DATA_COLLECTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_DATA_RELATIONSHIP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_DATA_RELATIONSHIP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_ENTRY_POINT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_ENTRY_POINT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_EXTERNAL_URL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_EXTERNAL_URL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_INSTRUCTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_INSTRUCTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_INTERNAL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_INTERNAL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_LOGICAL_RECORD": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_LOGICAL_RECORD]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_PHYSICAL_INSTANCE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_PHYSICAL_INSTANCE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_PHYSICAL_RECORD_SEGMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_PHYSICAL_RECORD_SEGMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_PRECONDITION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_PRECONDITION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_RELATED_MATERIAL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_RELATED_MATERIAL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_REPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_REPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_REPRESENTED_VARIABLE_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_REPRESENTED_VARIABLE_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_RULING_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_RULING_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_SEGMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_SEGMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_SOURCE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_SOURCE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_STATISTICAL_CLASSIFICATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_STATISTICAL_CLASSIFICATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_SUB_ACTIVITY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_SUB_ACTIVITY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_SUB_CONTROL_LOGIC": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_SUB_CONTROL_LOGIC]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_SUB_STEP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_SUB_STEP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_TARGET": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_TARGET]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_VALUE_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_VALUE_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_VALUE_REPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_VALUE_REPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HAS_WEIGHT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HAS_WEIGHT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "HIGHESTLEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:HIGHESTLEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IDENTIFIES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IDENTIFIES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IDENTIFYINGVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IDENTIFYINGVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IMPUTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IMPUTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INCLUDESCONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INCLUDESCONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INDEPENDENTVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INDEPENDENTVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INDEXES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INDEXES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INFORMATIONCLASSIFICATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INFORMATIONCLASSIFICATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INFORMS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INFORMS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INLINENCUBERECORDLAYOUT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INLINENCUBERECORDLAYOUT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INPUTMEASUREMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INPUTMEASUREMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INPUTQUESTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INPUTQUESTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INPUTVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INPUTVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INSTRUCTIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INSTRUCTIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INSTRUMENTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INSTRUMENTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INSTRUMENT_FOR": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INSTRUMENT_FOR]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "INVOKES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:INVOKES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_CATEGORY_GROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_CATEGORY_GROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_CLASSIFICATION_FAMILY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_CLASSIFICATION_FAMILY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_CODELIST_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_CODELIST_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_CONCEPTUAL_VARIABLE_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_CONCEPTUAL_VARIABLE_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_CONCEPT_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_CONCEPT_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_CONTROL_CONSTRUCT_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_CONTROL_CONSTRUCT_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_DATASET": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_DATASET]->(b)\n"
        "SET r.resolution = row.resolution, r.source = row.source, r.flavor = row.flavor,\n"
        "  r.line = row.line"
    ),
    "IN_DEVELOPMENT_ACTIVITY_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_DEVELOPMENT_ACTIVITY_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_FILE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_FILE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_FLOW": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_FLOW {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_GEOGRAPHIC_LOCATION_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_GEOGRAPHIC_LOCATION_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_GEOGRAPHIC_STRUCTURE_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_GEOGRAPHIC_STRUCTURE_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_GRID": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_GRID {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_INSTRUCTION_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_INSTRUCTION_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_INSTRUMENT_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_INSTRUMENT_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_MEASUREMENT_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_MEASUREMENT_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_NCUBE_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_NCUBE_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_PROCESSING_EVENT_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_PROCESSING_EVENT_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_PROCESSING_INSTRUCTION_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_PROCESSING_INSTRUCTION_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_QUESTION_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_QUESTION_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_REPRESENTED_VARIABLE_GROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_REPRESENTED_VARIABLE_GROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_SAMPLING_INFORMATION_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_SAMPLING_INFORMATION_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_UNIT_TYPE_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_UNIT_TYPE_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_UNIVERSE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_UNIVERSE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_UNIVERSE_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_UNIVERSE_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IN_VARIABLE_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IN_VARIABLE_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_BASED_ON": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_BASED_ON]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_BOUNDED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_BOUNDED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_COMPOSED_OF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_COMPOSED_OF]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_DEFINED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_DEFINED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_DESCRIBED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_DESCRIBED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_INDEXED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_INDEXED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_MAINTAINED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_MAINTAINED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_OWNED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_OWNED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_PREDECESSOR_OF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_PREDECESSOR_OF]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_REPRESENTED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_REPRESENTED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_STORED_IN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_STORED_IN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_STRUCTURED_BY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_STRUCTURED_BY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_SUCCESSOR_OF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_SUCCESSOR_OF]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "IS_VARIANT_OF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:IS_VARIANT_OF]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "KEYVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:KEYVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOCALGROUPCONTENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOCALGROUPCONTENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOCALHOLDINGPACKAGE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOCALHOLDINGPACKAGE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOCALOBJECT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOCALOBJECT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOCALRESOURCEPACKAGECONTENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOCALRESOURCEPACKAGECONTENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOCALSTUDYUNITCONTENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOCALSTUDYUNITCONTENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOCATIONVALUE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOCATIONVALUE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOGICALPRODUCT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOGICALPRODUCT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOGICALRECORD": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOGICALRECORD]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOOP_VARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOOP_VARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "LOWESTLEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:LOWESTLEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MAINTENANCEUNIT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MAINTENANCEUNIT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDDATETIMEREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDDATETIMEREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDITEMMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDITEMMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDMISSINGVALUESREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDMISSINGVALUESREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDNUMERICREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDNUMERICREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDREPRESENTATIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDREPRESENTATIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDREPRESENTATIONSCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDREPRESENTATIONSCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDSCALEREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDSCALEREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MANAGEDTEXTREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MANAGEDTEXTREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MAPS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MAPS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MAPS_TO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MAPS_TO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MEASUREDEFINITION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MEASUREDEFINITION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MEASUREMENTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MEASUREMENTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MEASURES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MEASURES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MISSINGVALUES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MISSINGVALUES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "MISSINGVALUESDOMAIN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:MISSINGVALUESDOMAIN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NARROWER": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NARROWER]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NCUBE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NCUBE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NCUBEGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NCUBEGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NCUBEINSTANCE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NCUBEINSTANCE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NCUBEINSTANCEI": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NCUBEINSTANCEI]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NCUBEINSTANCET": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NCUBEINSTANCET]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NCUBEMEASUREDEFINITION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NCUBEMEASUREDEFINITION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NUMERICDOMAIN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NUMERICDOMAIN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "NUMERICREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:NUMERICREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "OPERATES_ON": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:OPERATES_ON]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ORGANIZATIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ORGANIZATIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ORGANIZATIONSCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ORGANIZATIONSCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ORGANIZES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ORGANIZES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "ORIGINALARCHIVEORGANIZATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:ORIGINALARCHIVEORGANIZATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "OTHERMATERIAL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:OTHERMATERIAL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "OTHERMATERIALGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:OTHERMATERIALGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "OTHERMATERIALSCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:OTHERMATERIALSCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "OVERRIDDENCODE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:OVERRIDDENCODE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "OWNER": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:OWNER]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PARENTCLASSIFICATIONITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PARENTCLASSIFICATIONITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PARENTGEOGRAPHICLEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PARENTGEOGRAPHICLEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PART_OF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PART_OF]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PERFORMS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PERFORMS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PHYSICALDATAPRODUCT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PHYSICALDATAPRODUCT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PHYSICALINSTANCEGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PHYSICALINSTANCEGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PHYSICALSTRUCTURE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PHYSICALSTRUCTURE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PHYSICALSTRUCTUREGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PHYSICALSTRUCTUREGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PHYSICALSTRUCTURELINK": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PHYSICALSTRUCTURELINK]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PHYSICALSTRUCTURESCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PHYSICALSTRUCTURESCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "POPULATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:POPULATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "POPULATIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:POPULATIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "POPULATIONSCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:POPULATIONSCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PREDECESSOR": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PREDECESSOR]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PROCESSINGEVENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PROCESSINGEVENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PROCESSINGEVENTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PROCESSINGEVENTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PROCESSINGINSTRUCTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PROCESSINGINSTRUCTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PROCESSINGINSTRUCTIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PROCESSINGINSTRUCTIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PRODUCES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PRODUCES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PROPRIETARYRECORDLAYOUT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PROPRIETARYRECORDLAYOUT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "PUBLISHER": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:PUBLISHER]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUALIFIES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUALIFIES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUALITYSCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUALITYSCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUALITYSTANDARD": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUALITYSTANDARD]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUALITYSTANDARDGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUALITYSTANDARDGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUALITYSTATEMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUALITYSTATEMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUALITYSTATEMENTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUALITYSTATEMENTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUESTIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUESTIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "QUESTIONMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:QUESTIONMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RECEIVES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RECEIVES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RECOMMENDEDSAMPLEFRAME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RECOMMENDEDSAMPLEFRAME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RECORDLAYOUT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RECORDLAYOUT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RECORDLAYOUTGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RECORDLAYOUTGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RECORDLAYOUTSCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RECORDLAYOUTSCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REFERENCES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REFERENCES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REFERENCES_INDIVIDUAL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REFERENCES_INDIVIDUAL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REFERENCES_ORGANIZATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REFERENCES_ORGANIZATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REFERENCES_QUESTION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REFERENCES_QUESTION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REFERENCES_VARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REFERENCES_VARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REFERS_TO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REFERS_TO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REFINES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REFINES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RELATED": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RELATED]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RELATEDMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RELATEDMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RELATEDTO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RELATEDTO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RELATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RELATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REPRESENTATIONMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REPRESENTATIONMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REPRESENTS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REPRESENTS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RESOURCEOBJECT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RESOURCEOBJECT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RESPONSEDOMAIN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RESPONSEDOMAIN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RESPONSIBLEAGENCY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RESPONSIBLEAGENCY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RESPONSIBLEFORSAMPLING": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RESPONSIBLEFORSAMPLING]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "RESTRICTS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:RESTRICTS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "REVIEWOBJECT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:REVIEWOBJECT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLEFRAME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLEFRAME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLEFRAMEUSED": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLEFRAMEUSED]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLELOCATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLELOCATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLESIZEFORMULA": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLESIZEFORMULA]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLINGINFORMATIONGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLINGINFORMATIONGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLINGPLAN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLINGPLAN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLINGPLANIMPLEMENTED": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLINGPLANIMPLEMENTED]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLINGSTAGE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLINGSTAGE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SAMPLINGUNIT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SAMPLINGUNIT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SCALEDOMAIN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SCALEDOMAIN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SCALEREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SCALEREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SIMILARCONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SIMILARCONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCECLASSIFICATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCECLASSIFICATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCECLASSIFICATIONITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCECLASSIFICATIONITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCEFRAME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCEFRAME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCEITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCEITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCELEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCELEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCELINKVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCELINKVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCELOGICALRECORD": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCELOGICALRECORD]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCESCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCESCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCEVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCEVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SOURCE_PARAM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SOURCE_PARAM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SPATIALCOVERAGE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SPATIALCOVERAGE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "STANDARDWEIGHT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:STANDARDWEIGHT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "STRUCTURES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:STRUCTURES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "STUDYUNIT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:STUDYUNIT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SUBCATEGORY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SUBCATEGORY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SUBCLASSOF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SUBCLASSOF]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SUBUNIVERSECLASS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SUBUNIVERSECLASS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SUCCESSOR": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SUCCESSOR]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SUCCESSORCLASSIFICATIONITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SUCCESSORCLASSIFICATIONITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "SUMMARYDATA": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:SUMMARYDATA]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TABULARNCUBERECORDLAYOUT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TABULARNCUBERECORDLAYOUT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TAKES_CONCEPTS_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TAKES_CONCEPTS_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TAKES_SENTINEL_CONCEPTS_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TAKES_SENTINEL_CONCEPTS_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TAKES_SENTINEL_VALUES_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TAKES_SENTINEL_VALUES_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TAKES_SUBSTANTIVE_CONCEPTS_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TAKES_SUBSTANTIVE_CONCEPTS_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TAKES_SUBSTANTIVE_VALUES_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TAKES_SUBSTANTIVE_VALUES_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TAKES_VALUES_FROM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TAKES_VALUES_FROM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGETCLASSIFICATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGETCLASSIFICATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGETCLASSIFICATIONITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGETCLASSIFICATIONITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGETITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGETITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGETLEVEL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGETLEVEL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGETLINKVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGETLINKVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGETLOGICALRECORD": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGETLOGICALRECORD]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGETSCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGETSCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TARGET_PARAM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TARGET_PARAM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TEMPORALCOVERAGE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TEMPORALCOVERAGE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TEXTDOMAIN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TEXTDOMAIN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TEXTREPRESENTATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TEXTREPRESENTATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "THEN": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:THEN]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TO": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TO]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "TOPICALCOVERAGE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:TOPICALCOVERAGE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "UNITTYPE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:UNITTYPE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "UNITTYPECLASSIFIED": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:UNITTYPECLASSIFIED]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "UNITTYPEGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:UNITTYPEGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "UNIVERSEGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:UNIVERSEGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "UNIVERSEMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:UNIVERSEMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "UNTIL": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:UNTIL]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_CATEGORY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_CATEGORY {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_CATEGORY_SCHEME": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_CATEGORY_SCHEME]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_CODELIST": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_CODELIST]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_CONCEPT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_CONCEPT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_CONCEPTUAL_VARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_CONCEPTUAL_VARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_CONSTRUCT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_CONSTRUCT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_DEVELOPMENT_ACTIVITY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_DEVELOPMENT_ACTIVITY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_INDEX": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_INDEX]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_INSTRUMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_INSTRUMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_MEASUREMENT": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_MEASUREMENT]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_METHODOLOGY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_METHODOLOGY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_QUESTION_ITEM": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_QUESTION_ITEM]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_REPRESENTED_VARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_REPRESENTED_VARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_RESOURCE_PACKAGE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_RESOURCE_PACKAGE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_STATISTICAL_CLASSIFICATION": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_STATISTICAL_CLASSIFICATION]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "USES_VARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:USES_VARIABLE {ordinal: row.ordinal}]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "VARIABLEGROUP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:VARIABLEGROUP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "VARIABLEMAP": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:VARIABLEMAP]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "VARIABLESTATISTICS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:VARIABLESTATISTICS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "VARIABLEVALUE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:VARIABLEVALUE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "VARIANTOF": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:VARIANTOF]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "VERSIONRESPONSIBILITY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:VERSIONRESPONSIBILITY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "WEIGHTING": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:WEIGHTING]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "WEIGHTINGMETHODOLOGY": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:WEIGHTINGMETHODOLOGY]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "WEIGHTINGPROCESS": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:WEIGHTINGPROCESS]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "WEIGHTVARIABLE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:WEIGHTVARIABLE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
    "WHILE": (
        "UNWIND $rows AS row\n"
        "MATCH (a:DDINode {key: row.start})\n"
        "MATCH (b:DDINode {key: row.end})\n"
        "MERGE (a)-[r:WHILE]->(b)\n"
        "SET r.resolution = row.resolution"
    ),
}

__all__ = [
    "DDL",
    "IDENTITY",
    "LABELS",
    "MODEL_HASH",
    "NODE_CYPHER",
    "NODE_LABEL",
    "NODE_PROPERTIES",
    "RELATIONSHIPS",
    "RELATIONSHIP_CYPHER",
    "ROLES",
    "STUB_CYPHER",
    "STUB_LABEL",
    "Property",
    "Relationship",
]
