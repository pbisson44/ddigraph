"""The DDI-CDI class of each CDI label, from the bundled ontologies.

GENERATED FILE -- do not edit by hand.
Regenerate with: python scripts/generate_vocabulary.py

A label's class is the ``owl:Class`` of ``schemas/ddi-cdi/ontology``, or
of ``schemas/ddi-cdi-1.1/ontology`` (which keeps the 1.0 namespace), whose
local name is the label without its ``CDI`` prefix. A label with no such
class, such as ``CDIGenericEntity``, has no entry.
"""

#: The namespace of the DDI-CDI 1.0 ontology.
CDI = "http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/"

#: CDI label -> its DDI-CDI class.
CDI_CLASSES: dict[str, str] = {
    "CDIActivity": CDI + "Activity",
    "CDIAgent": CDI + "Agent",
    "CDICategory": CDI + "Category",
    "CDICategorySet": CDI + "CategorySet",
    "CDIClassificationFamily": CDI + "ClassificationFamily",
    "CDIClassificationIndex": CDI + "ClassificationIndex",
    "CDIClassificationItem": CDI + "ClassificationItem",
    "CDIClassificationSeries": CDI + "ClassificationSeries",
    "CDICode": CDI + "Code",
    "CDICodeList": CDI + "CodeList",
    "CDIConcept": CDI + "Concept",
    "CDIConceptMap": CDI + "ConceptMap",
    "CDIConceptSystem": CDI + "ConceptSystem",
    "CDIConceptSystemCorrespondence": CDI + "ConceptSystemCorrespondence",
    "CDIConceptualVariable": CDI + "ConceptualVariable",
    "CDICorrespondenceTable": CDI + "CorrespondenceTable",
    "CDIDataSet": CDI + "DataSet",
    "CDIDataStore": CDI + "DataStore",
    "CDIDataStructure": CDI + "DataStructure",
    "CDIDataStructureComponent": CDI + "DataStructureComponent",
    "CDIInstanceVariable": CDI + "InstanceVariable",
    "CDILogicalRecord": CDI + "LogicalRecord",
    "CDILogicalRecordRepository": CDI + "LogicalRecordRepository",
    "CDIPhysicalDataSet": CDI + "PhysicalDataSet",
    "CDIPhysicalRecordSegment": CDI + "PhysicalRecordSegment",
    "CDIPopulation": CDI + "Population",
    "CDIProcessingAgent": CDI + "ProcessingAgent",
    "CDIRepresentedVariable": CDI + "RepresentedVariable",
    "CDISegment": CDI + "Segment",
    "CDIStatisticalClassification": CDI + "StatisticalClassification",
    "CDIUnitType": CDI + "UnitType",
    "CDIUniverse": CDI + "Universe",
    "CDIValueDomain": CDI + "ValueDomain",
    "CDIVariableRelationship": CDI + "VariableRelationship",
}

__all__ = ["CDI", "CDI_CLASSES"]
