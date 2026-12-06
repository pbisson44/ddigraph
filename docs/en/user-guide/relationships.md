# Graph Relationships and Reference Fields

ddigraph creates relationships from the DDI XML structure. A relationship is a
labeled link between two graph nodes. The relationship types differ between the
DDI Codebook, DDI-L FragmentInstance and DDI-CDI formats.

The mapping spec (`ddigraph.mm`) lists every relationship type, with the labels
each one joins. The frontends write only those, and every backend gets the same
ones: Neo4j, RDF, NetworkX, pandas and Gremlin. `ddigraph.mm.load_spec()`
lists them in its `relationships`.

## Relationships Every Load Writes

| Relationship | Start Label | End Label | Properties |
| -------------- | ------------- | ----------- | ------------- |
| `IN_DATASET` | Every node | Dataset | `source`, `flavor`, `line`: where the node came from in that dataset |
| `HAS_ENTRY_POINT` | Dataset | A DDI-L node | None: the file's top level, and each `Instrument` and `StudyUnit` |

A node that several datasets hold has one `IN_DATASET` edge to each.

Every other edge comes from a reference in the file, and may carry:

- **`ordinal`**, on an ordered type: the position of the reference, from 0.
  It is part of the edge's identity, so the same two nodes can be linked twice
  at two positions.
- **`resolution`**, on a reference: how its end was found, `exact` or
  `latest-declared`. See [Node identity](identity.md#references-and-versions).

The ordered types are `CONTAINS`, `ELSE_IF`, `GROUPS`, `HAS_CATEGORY`,
`HAS_CONSTRUCT`, `IN_FLOW`, `IN_GRID`, `USES_CATEGORY` and `USES_VARIABLE`.

```cypher
// The constructs of each instrument, in order
MATCH (i:Instrument)-[r:HAS_CONSTRUCT]->(c)
RETURN i.urn, r.ordinal, r.resolution, c.urn
ORDER BY i.urn, r.ordinal
```

## DDI Codebook Relationships

The Codebook frontend turns every link in the file into an edge: a child
element (a `<catgry>` in a `<var>`) or an ID reference (`<location fileid>`,
`varGrp/@var`).

### Dataset-Scoped Relationships

Every entity attaches to a Dataset via `IN_DATASET`. These edges also point at
the Dataset, or from it:

| Relationship | Start Label | End Label | Description |
| -------------- | ------------- | ----------- | ------------- |
| `IN_DATASET` | Various | Dataset | Entity belongs to dataset |
| `DESCRIBES` | Study | Dataset | Study describes dataset |
| `DESCRIBES` | Citation | Dataset | Citation describes dataset |
| `ASSOCIATED_WITH` | Organization | Dataset | Organization associated |
| `COVERS` | Coverage | Dataset | Geographic/temporal coverage |
| `FUNDS` | Funding | Dataset | Funding source |
| `CONTRIBUTES_TO` | Contributor | Dataset | Contributor role |
| `INSTRUMENT_FOR` | CollectionInstrument | Dataset | Collection instrument |
| `USES_CONSTRUCT` | ControlConstruct | Dataset | Control construct usage |
| `REPRESENTS` | RepresentedVariable | Dataset | Variable representation |
| `HAS_COMPARISON` | Comparison | Dataset | Comparison information |
| `GOVERNED_BY` | Dataset | AccessPolicy | Access policy that governs the dataset |

### Cross-Entity Relationships

| Relationship | Start Label | End Label | Ordered |
| -------------- | ------------- | ----------- | -------------- |
| `IN_SCHEME` | Category | CodeScheme | No |
| `USES_CONCEPT` | Variable, RepresentedVariable | Concept | No |
| `IN_FILE` | Variable | DataFile | No |
| `IN_UNIVERSE` | Variable | Universe | No |
| `ASKED_AS` | Variable | Question | No |
| `USES_CATEGORY` | Variable | Category | Yes |
| `USES_QUESTION_ITEM` | Variable | QuestionItem | No |
| `PART_OF` | QuestionItem | Question | No |
| `IN_GRID` | QuestionItem | QuestionGrid | Yes |
| `IN_FLOW` | QuestionItem | QuestionFlow | Yes |
| `USES_CONSTRUCT` | CollectionInstrument, Question, QuestionItem, QuestionGrid, QuestionFlow | ControlConstruct | No |
| `GROUPS` | VarGroup | Variable | Yes |
| `GROUPS` | CategoryGroup | Category | Yes |

A grid or flow item points at its parent with `IN_GRID` or `IN_FLOW`, and the
`ordinal` keeps its place in the parent:

```cypher
MATCH (item:QuestionItem)-[r:IN_GRID]->(grid:QuestionGrid)
RETURN grid.question_text AS grid, r.ordinal AS position, item.question_text AS item
ORDER BY grid, position
```

### DDI-C 2.6 Relationships

DDI Codebook 2.6 adds more entity types. These come with new relationships:

| Relationship | Start Label | End Label | Description |
| -------------- | ------------- | ----------- | ------------- |
| `IN_DATASET` | NCube | Dataset | N-dimensional data cube in dataset |
| `IN_DATASET` | NCubeGroup | Dataset | N-cube group in dataset |
| `IN_DATASET` | DocumentDescription | Dataset | Document description in dataset |
| `IN_DATASET` | SampleFrame | Dataset | Sample frame in dataset |
| `IN_DATASET` | QualityStatement | Dataset | Quality statement in dataset |
| `IN_DATASET` | StudyAuthorization | Dataset | Study authorization in dataset |
| `IN_DATASET` | StudyDevelopment | Dataset | Study development in dataset |
| `IN_DATASET` | ExPostEvaluation | Dataset | Ex-post evaluation in dataset |
| `GROUPS` | NCubeGroup | NCube | NCubeGroup groups NCube entities |

## DDI-L FragmentInstance Relationships

A fragment is a reusable, self-contained DDI object. The DDI-L frontend builds
relationships from `*Reference` elements in the XML. The mapping lives in
`ddigraph.ir.lifecycle.REFERENCE_TYPES`. A reference belongs to the nearest node
that holds it.

An element nested in a fragment that has an identity of its own, such as a
`Code` with an ID in its `CodeList`, is a node too. Its parent links to it with
`CONTAINS`, in document order (`ordinal`).

### Control Flow Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `ControlConstructReference` | `HAS_CONSTRUCT` | Sequence/Instrument contains construct |
| `ThenConstructReference` | `THEN` | IfThenElse true branch |
| `ElseConstructReference` | `ELSE` | IfThenElse false branch |
| `ElseIf/ThenConstructReference` | `ELSE_IF` | IfThenElse else-if branch |
| `UntilConstructReference` | `UNTIL` | RepeatUntil loop body |
| `WhileConstructReference` | `WHILE` | RepeatWhile loop body |
| `LoopVariableReference` | `LOOP_VARIABLE` | Loop iteration variable |

`ELSE_IF` is not in the mapping. The DDI-L frontend sets it for the `ThenConstructReference`
inside each `ElseIf` element.

### Code/Category Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `CodeListReference` | `USES_CODELIST` | Question uses code list |
| `CategoryReference` | `HAS_CATEGORY` | Code points to its category |

DDI 3.2 and 3.3 give each `Code` an ID of its own, so a code is a node: its
`CodeList` `CONTAINS` it, in order, and the code has the `HAS_CATEGORY`
edge. Only a code with no ID, as in DDI 3.1, is part of its code list, and
then the edge starts at the `CodeList`. To reach the categories either way,
use `(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)`.

### Question Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `QuestionReference` | `REFERENCES_QUESTION` | Construct asks a question |
| `QuestionItemReference` | `ASKS_QUESTION` | Reference to question item |
| `QuestionGridReference` | `ASKS_QUESTION` | Reference to question grid |
| `QuestionBlockReference` | `ASKS_QUESTION` | Reference to question block |

### Measurement Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `MeasurementReference` | `USES_MEASUREMENT` | Construct uses measurement |
| `MeasurementItemReference` | `USES_MEASUREMENT` | Reference to measurement item |

### Instruction Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `InterviewerInstructionReference` | `HAS_INSTRUCTION` | Interviewer instruction |
| `InstructionReference` | `HAS_INSTRUCTION` | General instruction |

### Variable Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `VariableReference` | `REFERENCES_VARIABLE` | Variable reference |
| `RepresentedVariableReference` | `USES_REPRESENTED_VARIABLE` | Represented variable |
| `AssignedVariableReference` | `ASSIGNS_VARIABLE` | Variable assignment |

### Parameter Flow Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `SourceParameterReference` | `SOURCE_PARAM` | Parameter data source |
| `TargetParameterReference` | `TARGET_PARAM` | Parameter data target |

An `InParameter` or `OutParameter` with an identity of its own is a node, which
its parent `CONTAINS`. A `SourceParameterReference` or `TargetParameterReference`,
inside a `Binding` or not, is an edge from the nearest node that holds it, such
as the `ComputationItem`.

### Other Relationships

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `BasedOnReference` | `BASED_ON` | Derivation source |
| `UniverseReference` | `IN_UNIVERSE` | Population reference |
| `ConceptReference` | `USES_CONCEPT` | Concept reference |
| `InstrumentReference` | `USES_INSTRUMENT` | Instrument reference |
| `ManagedRepresentationReference` | `HAS_REPRESENTATION` | Representation |

### Scheme Containment Relationships

A scheme is a named container that holds related DDI objects of one kind. These
relationships link each object back to its scheme. So you can find every member of
a scheme in one query.

| Reference Element | Relationship | Description |
| ------------------- | -------------- | ------------- |
| `QuestionSchemeReference` | `IN_QUESTION_SCHEME` | Question belongs to a question scheme |
| `ControlConstructSchemeReference` | `IN_CONTROL_CONSTRUCT_SCHEME` | Construct belongs to a control construct scheme |
| `InstrumentSchemeReference` | `IN_INSTRUMENT_SCHEME` | Instrument belongs to an instrument scheme |
| `InterviewerInstructionSchemeReference` | `IN_INSTRUCTION_SCHEME` | Instruction belongs to an instruction scheme |
| `ProcessingEventSchemeReference` | `IN_PROCESSING_EVENT_SCHEME` | Processing event belongs to a processing event scheme |
| `ProcessingInstructionSchemeReference` | `IN_PROCESSING_INSTRUCTION_SCHEME` | Processing instruction belongs to its scheme |
| `DevelopmentActivitySchemeReference` | `IN_DEVELOPMENT_ACTIVITY_SCHEME` | Development activity belongs to its scheme |
| `MeasurementSchemeReference` | `IN_MEASUREMENT_SCHEME` | Measurement item belongs to a measurement scheme |
| `SamplingInformationSchemeReference` | `IN_SAMPLING_INFORMATION_SCHEME` | Sampling information belongs to its scheme |
| `CodeListSchemeReference` | `IN_CODELIST_SCHEME` | Code list belongs to a code list scheme |
| `VariableSchemeReference` | `IN_VARIABLE_SCHEME` | Variable belongs to a variable scheme |
| `ConceptSchemeReference` | `IN_CONCEPT_SCHEME` | Concept belongs to a concept scheme |
| `UniverseSchemeReference` | `IN_UNIVERSE_SCHEME` | Universe belongs to a universe scheme |
| `ConceptualVariableSchemeReference` | `IN_CONCEPTUAL_VARIABLE_SCHEME` | Conceptual variable belongs to its scheme |
| `GeographicStructureSchemeReference` | `IN_GEOGRAPHIC_STRUCTURE_SCHEME` | Geographic structure belongs to its scheme |
| `GeographicLocationSchemeReference` | `IN_GEOGRAPHIC_LOCATION_SCHEME` | Geographic location belongs to its scheme |
| `UnitTypeSchemeReference` | `IN_UNIT_TYPE_SCHEME` | Unit type belongs to a unit type scheme |
| `ClassificationFamilyReference` | `IN_CLASSIFICATION_FAMILY` | Classification belongs to a classification family |
| `OrganizationReference` | `REFERENCES_ORGANIZATION` | Reference to an organization |
| `IndividualReference` | `REFERENCES_INDIVIDUAL` | Reference to a named individual |

### Unknown References

A `*Reference` element whose name the table does not map, such as
`<CustomReference>`, stops the load, with an error that names it. Its
`TypeOfObject` does not matter here: it only picks a stub's label.

```text
ValueError: custom.xml:93: <CustomReference> is a reference the mapping spec has no relationship type for
```

To load such a file, add the reference to `REFERENCE_TYPES` and its type to the
mapping spec. See [Contributing](../project/contributing.md#adding-new-ddi-entity-types).

## Schema Definition Access

The DDI-L frontend keeps the relationship type of each reference element in
`ddigraph.ir.lifecycle.REFERENCE_TYPES`:

<!-- runnable -->

```python
from ddigraph.ir.lifecycle import REFERENCE_TYPES

# The relationship type for a reference element
print(REFERENCE_TYPES["ControlConstructReference"])  # HAS_CONSTRUCT

# How many reference elements it maps
print(len(REFERENCE_TYPES))
```

## Worked Examples

### Ireland Labour Survey (DDI-L FragmentInstance)

The `Ireland_LabourSurvey.xml` file shows typical DDI-L relationships:

**Control construct linkage:**

```xml
<Instrument>
  <ID>e274cbba-78ea-4a7b-bf06-e6fef1e570e1</ID>
  <ControlConstructReference>
    <ID>cdbc61f8-5a7d-4c04-bf3a-75eaf9f919ab</ID>
    <TypeOfObject>Sequence</TypeOfObject>
  </ControlConstructReference>
</Instrument>
```

Creates: `(Instrument)-[:HAS_CONSTRUCT]->(Sequence)`

**Question/CodeList linkage:**

```xml
<QuestionItem>
  <ID>97cb6944-1704-483a-b32d-3e4965bd25aa</ID>
  <CodeListReference>
    <ID>20a3c76d-a966-4c32-a908-83f8a2ba341d</ID>
    <TypeOfObject>CodeList</TypeOfObject>
  </CodeListReference>
</QuestionItem>
```

Creates: `(QuestionItem)-[:USES_CODELIST]->(CodeList)`

**Conditional branching:**

```xml
<IfThenElse>
  <ID>conditional-123</ID>
  <ThenConstructReference>
    <ID>sequence-then</ID>
    <TypeOfObject>Sequence</TypeOfObject>
  </ThenConstructReference>
  <ElseConstructReference>
    <ID>sequence-else</ID>
    <TypeOfObject>Sequence</TypeOfObject>
  </ElseConstructReference>
</IfThenElse>
```

Creates:

- `(IfThenElse)-[:THEN]->(Sequence)`
- `(IfThenElse)-[:ELSE]->(Sequence)`

## Querying Relationships

### DDI Codebook Queries

```cypher
// Find all variables in a dataset
MATCH (d:Dataset {dataset_id: 'demo'})<-[:IN_DATASET]-(v:Variable)
RETURN v.name, v.label;

// Variables with their concepts
MATCH (v:Variable)-[:USES_CONCEPT]->(c:Concept)
RETURN v.name, c.name;

// Questions grouped by variable
MATCH (v:Variable)-[:ASKED_AS]->(q:Question)
RETURN v.name, q.question_text;
```

### DDI-L FragmentInstance Queries

```cypher
// Trace questionnaire flow
MATCH path = (i:Instrument)-[:HAS_CONSTRUCT*1..5]->(c)
RETURN path;

// Find conditional branches
MATCH (ite:IfThenElse)-[:THEN]->(then_branch)
OPTIONAL MATCH (ite)-[:ELSE]->(else_branch)
RETURN ite.urn, then_branch.urn, else_branch.urn;

// Questions with their code lists
MATCH (qc:QuestionConstruct)-[:REFERENCES_QUESTION]->(q:QuestionItem)
       -[:USES_CODELIST]->(cl:CodeList)
RETURN q.name, q.question_text, cl.label;

// All categories in a code list, in code order
MATCH (cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
WITH cl, cat ORDER BY coalesce(head(c).ordinal, h.ordinal)
RETURN cl.label, collect(cat.label) AS categories;
```

## Relationship Statistics

Count the relationships that start at the nodes of one dataset. Here the
dataset is `tests/fixtures/fragment_instance.xml`, loaded with
`--dataset-id fi`:

```cypher
// Count relationships by type
MATCH (n)-[:IN_DATASET]->(d:Dataset {dataset_id: 'fi'})
MATCH (n)-[r]->(m)
WHERE type(r) <> 'IN_DATASET' OR m = d
RETURN type(r) AS relationship_type, count(*) AS count
ORDER BY count DESC, relationship_type
```

Output:

| Relationship Type | Count |
| ------------------- | ------- |
| IN_DATASET | 6 |
| HAS_CONSTRUCT | 2 |
| HAS_CATEGORY | 1 |
| REFERENCES_QUESTION | 1 |
| USES_CODELIST | 1 |

The `WHERE` keeps only the `IN_DATASET` edges to `fi`. A DDI-L node can be
in more than one dataset, and its edges to the others are not counted. The
Dataset node's own `HAS_ENTRY_POINT` edge is not counted either: the Dataset
node is in no dataset.

## DDI-CDI 1.0 Relationships

The DDI-CDI frontend reads relationships from the association elements in DDI-CDI
XML files. It covers all 240 of them, between the 210 concrete top-level CDI
entity types. Every CDI label starts with `CDI`, as in `CDIConcept`. The
table below shows some common ones. The [RDF vocabulary](../ns/1.0.md) lists every
relationship type.

| Relationship | Start Label | End Label | Description |
| -------------- | ------------- | ----------- | ------------- |
| `HAS_CONCEPT` | `CDIConceptSystem` | `CDIConcept` | Concept system contains a concept |
| `HAS_CODE` | `CDICodeList` | `CDICode` | Code list contains a code |
| `DENOTES` | `CDICode` | `CDICategory` | Code stands for a category |
| `HAS_CLASSIFICATION_ITEM` | `CDIStatisticalClassification` | `CDIClassificationItem` | Classification contains an item |
| `MAPS_TO` | `CDICorrespondenceTable` | `CDIStatisticalClassification` | Correspondence table maps to a classification |
| `HAS_CONCEPT_MAP` | `CDICorrespondenceTable`, `CDIConceptSystemCorrespondence` | `CDIConceptMap` | Correspondence holds a concept map |
| `HAS_SOURCE`, `HAS_TARGET` | `CDIConceptMap` | `CDIConcept` | Concept map links a source concept to a target concept |
| `IS_STRUCTURED_BY` | `CDIDataSet` | `CDIDataStructure` | Dataset follows a structure |
| `HAS_COMPONENT` | `CDIDataStructure` | `CDIDataStructureComponent` | Structure has a component |
| `IS_DEFINED_BY` | `CDIDataStructureComponent` | `CDIRepresentedVariable` | Component is defined by a variable |
| `HAS` | `CDILogicalRecord` | `CDIInstanceVariable` | Logical record holds a variable |
| `MEASURES` | `CDIConceptualVariable` | `CDIUnitType` | Variable measures a unit type |
| `TAKES_SUBSTANTIVE_CONCEPTS_FROM` | `CDIConceptualVariable` | `CDIGenericEntity` | Variable takes its concepts from a domain (`entity_type` `SubstantiveConceptualDomain`) |
| `TAKES_SUBSTANTIVE_VALUES_FROM` | `CDIRepresentedVariable` | `CDIValueDomain` | Variable takes its values from a domain (`domain_type` `substantive`) |
| `HAS_SUB_ACTIVITY` | `CDIActivity` | `CDIActivity` | Activity contains a sub-activity |

Each end of a relationship carries the label its node was stored with. That is not
always the class the DDI-CDI model names. For example, the model says a structure
has a `DataStructureComponent`. A `MeasureComponent`, `DimensionComponent`,
`AttributeComponent` or `IdentifierComponent` is stored as
`CDIDataStructureComponent`, with the kind in `component_type`. Other component
kinds, and every entity with no label of its own, are stored as `CDIGenericEntity`,
with the XSD tag in `entity_type`.

### CDI Relationship Queries

```cypher
// Concepts in each concept system
MATCH (cs:CDIConceptSystem)-[:HAS_CONCEPT]->(c:CDIConcept)
RETURN cs.name, c.name;

// Codes and the categories they stand for
MATCH (cl:CDICodeList)-[:HAS_CODE]->(code:CDICode)-[:DENOTES]->(cat:CDICategory)
RETURN cl.name, code.value, cat.name;

// Variables in each logical record
MATCH (lr:CDILogicalRecord)-[:HAS]->(iv:CDIInstanceVariable)
RETURN lr.name, collect(iv.name) AS variables;

// Classification hierarchy
MATCH (sc:CDIStatisticalClassification)-[:HAS_CLASSIFICATION_ITEM]->(ci:CDIClassificationItem)
RETURN sc.name, ci.name;
```

See [Architecture](architecture.md) to learn how relationships flow through the
ingestion pipeline, and [Node identity](identity.md) for how a reference finds its end.
