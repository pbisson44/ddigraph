# DDI-L FragmentInstance Support

ddigraph supports DDI Lifecycle 3.x FragmentInstance files with **full XSD coverage** — every
independently identifiable object defined in the DDI-L 3.2 schema has a matching graph node type.
This format is very different from DDI Codebook. Instead of a flat, dataset-centric structure,
DDI-L uses reusable fragments that link to each other and form a directed graph.

## What is FragmentInstance?

In DDI-L FragmentInstance format:

- Each `<Fragment>` element contains a reusable DDI component (Instrument, Sequence, CodeList,
  QuestionItem, etc.)
- Components reference each other via `*Reference` elements (e.g., `ControlConstructReference`,
  `CodeListReference`)
- The structure naturally forms a graph, making it ideal for Neo4j

Example structure:

```xml
<FragmentInstance>
  <TopLevelReference>
    <Agency>ie.cso</Agency>
    <ID>instrument-123</ID>
    <TypeOfObject>Instrument</TypeOfObject>
  </TopLevelReference>
  <Fragment>
    <Instrument>
      <Agency>ie.cso</Agency>
      <ID>instrument-123</ID>
      <ControlConstructReference>
        <Agency>ie.cso</Agency>
        <ID>sequence-456</ID>
        <TypeOfObject>Sequence</TypeOfObject>
      </ControlConstructReference>
    </Instrument>
  </Fragment>
  <Fragment>
    <Sequence>
      <Agency>ie.cso</Agency>
      <ID>sequence-456</ID>
      <!-- More references... -->
    </Sequence>
  </Fragment>
</FragmentInstance>
```

### Only FragmentInstance loads

!!! info "Changed in 0.6.0"
    A `DDIInstance` used to be read as Codebook. Now it is refused.

ddigraph reads a DDI-L file only when its root element is
`<FragmentInstance>`. A `<DDIInstance>` is DDI-L too, so `detect` reports
it as `lifecycle`, and `validate` checks it against the DDI-L schema. But
its content is not split into `<Fragment>` elements, so the DDI-L frontend
has nothing to read in it. `load`, `preview` and `export` refuse it with a
message that names the root, before anything is written or purged:

```text
survey.xml: only FragmentInstance documents can be loaded; this file's root element is <DDIInstance>. Save the DDI-L content as a FragmentInstance and load that file.
```

Save the content as a FragmentInstance, then load that file. For DDI 3.3,
ddi-l's `ddi to-fragment` does it: see
[Use ddigraph with ddi-l and ddi2sdmx](sister-packages.md#load-a-ddiinstance). A file with any other root is refused
when its format is detected. See
[Format Detection](../reference/cli.md#format-detection).

## Quick Start

```bash
# Auto-detect format and load
ddigraph load questionnaire.xml

# Explicitly specify lifecycle format
ddigraph load questionnaire.xml --format lifecycle

# Detect format without loading
ddigraph detect questionnaire.xml
```

### Python API

```python
import ddigraph

print(ddigraph.detect("questionnaire.xml"))  # lifecycle

result = ddigraph.load("questionnaire.xml")
print(result.flavor, result.nodes_written, "nodes,", result.relationships_written, "relationships")
```

## Supported Node Types

The DDI-L frontend recognises every concrete Maintainable, Versionable and Identifiable
element defined in DDI-L 3.3 — 189 node types in total (same set as 3.1/3.2), organised below by
DDI module. The tables highlight the most commonly referenced subset; coverage for the remaining
concrete identifiables is verified by `scripts/xsd_coverage.py`.

A fragment of any other element type stops the load, with an error that
names it. Only the DDI-L types the mapping spec knows are written as labels:

```text
ValueError: bogus.xml:3: <Bogus> is not a DDI-L element the mapping spec has a label for
```

An element nested in a fragment that has a label and an identity of its own,
such as a `Code` in a `CodeList`, is a node too. Its parent `CONTAINS` it,
in document order.

### Survey Instruments and Control Constructs

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `Instrument` | `<Instrument>` | Survey instrument entry point |
| `Sequence` | `<Sequence>` | Ordered list of control constructs |
| `IfThenElse` | `<IfThenElse>` | Conditional branching (if/then/else) |
| `Loop` | `<Loop>` | Repeats a block a set number of times |
| `QuestionConstruct` | `<QuestionConstruct>` | Links a question into the flow |
| `StatementItem` | `<StatementItem>` | Displays text to the respondent |
| `ComputationItem` | `<ComputationItem>` | Calculates a derived value |
| `RepeatWhile` | `<RepeatWhile>` | Repeats while a condition is true |
| `RepeatUntil` | `<RepeatUntil>` | Repeats until a condition is true |
| `Split` | `<Split>` | Splits flow into parallel branches |
| `SplitJoin` | `<SplitJoin>` | Rejoins parallel branches |
| `DevelopmentStep` | `<DevelopmentStep>` | Step in a questionnaire development process |
| `SamplingStage` | `<SamplingStage>` | Stage in a sampling design |
| `SampleStep` | `<SampleStep>` | Single step within a sampling stage |
| `MeasurementConstruct` | `<MeasurementConstruct>` | Links a measurement item into the flow |

### Questions and Measurements

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `QuestionItem` | `<QuestionItem>` | Single question with a response domain |
| `QuestionGrid` | `<QuestionGrid>` | Matrix or grid of related questions |
| `QuestionBlock` | `<QuestionBlock>` | Reusable block of questions |
| `MeasurementItem` | `<MeasurementItem>` | A measurement instrument item |

### Data Collection Schemes

Scheme types are named containers that group related DDI objects of the same kind.

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `QuestionScheme` | `<QuestionScheme>` | Container for question items |
| `ControlConstructScheme` | `<ControlConstructScheme>` | Container for control constructs |
| `InstrumentScheme` | `<InstrumentScheme>` | Container for instruments |
| `InterviewerInstructionScheme` | `<InterviewerInstructionScheme>` | Container for interviewer instructions |
| `ProcessingEventScheme` | `<ProcessingEventScheme>` | Container for processing events |
| `ProcessingInstructionScheme` | `<ProcessingInstructionScheme>` | Container for processing instructions |
| `DevelopmentActivityScheme` | `<DevelopmentActivityScheme>` | Container for development activities |
| `MeasurementScheme` | `<MeasurementScheme>` | Container for measurement items |
| `SamplingInformationScheme` | `<SamplingInformationScheme>` | Container for sampling information |

### Variables and Value Domains

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `Variable` | `<Variable>` | Data variable |
| `ConceptualVariable` | `<ConceptualVariable>` | Conceptual variable definition |
| `RepresentedVariable` | `<RepresentedVariable>` | Variable with a value representation |
| `RepresentedVariableGroup` | `<RepresentedVariableGroup>` | Group of represented variables |
| `RepresentedVariableScheme` | `<RepresentedVariableScheme>` | Container for represented variables |
| `VariableGroup` | `<VariableGroup>` | Group of related variables |
| `VariableScheme` | `<VariableScheme>` | Container for variables |

### Codes and Categories

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `CodeList` | `<CodeList>` | List of response codes |
| `Category` | `<Category>` | One category within a code list |
| `CategoryScheme` | `<CategoryScheme>` | Container for categories |
| `CategoryGroup` | `<CategoryGroup>` | Group of related categories |
| `CodeListScheme` | `<CodeListScheme>` | Container for code lists |
| `NCubeScheme` | `<NCubeScheme>` | Container for n-dimensional data cubes |

### Statistical Classifications

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `ClassificationFamily` | `<ClassificationFamily>` | Family of related statistical classifications |
| `StatisticalClassification` | `<StatisticalClassification>` | A statistical classification system |
| `ClassificationItem` | `<ClassificationItem>` | One item within a classification |

### Concepts and Conceptual Components

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `Concept` | `<Concept>` | A conceptual definition |
| `ConceptScheme` | `<ConceptScheme>` | Container for concepts |
| `ConceptGroup` | `<ConceptGroup>` | Group of related concepts |
| `ConceptualVariableScheme` | `<ConceptualVariableScheme>` | Container for conceptual variables |
| `ConceptualVariableGroup` | `<ConceptualVariableGroup>` | Group of conceptual variables |

### Universe and Geography

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `Universe` | `<Universe>` | A population or universe definition |
| `UniverseScheme` | `<UniverseScheme>` | Container for universes |
| `UniverseGroup` | `<UniverseGroup>` | Group of related universes |
| `GeographicStructure` | `<GeographicStructure>` | Geographic classification structure |
| `GeographicStructureScheme` | `<GeographicStructureScheme>` | Container for geographic structures |
| `GeographicLocation` | `<GeographicLocation>` | A specific geographic location |
| `GeographicLocationScheme` | `<GeographicLocationScheme>` | Container for geographic locations |

### Unit Types

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `UnitType` | `<UnitType>` | Type of unit being observed or measured |
| `UnitTypeScheme` | `<UnitTypeScheme>` | Container for unit types |
| `UnitTypeGroup` | `<UnitTypeGroup>` | Group of unit types |

### Study and Data Management

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `StudyUnit` | `<StudyUnit>` | Study or survey metadata |
| `DataCollection` | `<DataCollection>` | Data collection process metadata |
| `DataCollectionMethodology` | `<DataCollectionMethodology>` | Collection methodology details |
| `SamplingProcedure` | `<SamplingProcedure>` | Sampling procedure description |
| `DevelopmentActivity` | `<DevelopmentActivity>` | A design or development activity |
| `Methodology` | `<Methodology>` | Methodology description |
| `ResourcePackage` | `<ResourcePackage>` | Package of reusable DDI resources |
| `PhysicalInstance` | `<PhysicalInstance>` | Reference to a physical data file |
| `DataRelationship` | `<DataRelationship>` | Relationship between data elements |
| `LogicalRecord` | `<LogicalRecord>` | Logical record layout |
| `RecordLayout` | `<RecordLayout>` | Physical record layout description |
| `OtherMaterial` | `<OtherMaterial>` | Reference to supplementary material |

### Module-Level Wrappers

These node types act as top-level containers that hold groups of related DDI content.

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `ConceptualComponent` | `<ConceptualComponent>` | Module grouping conceptual content |
| `LogicalProduct` | `<LogicalProduct>` | Module grouping logical product content |
| `PhysicalDataProduct` | `<PhysicalDataProduct>` | Module grouping physical data content |
| `Archive` | `<Archive>` | Module grouping archive content |
| `DDIProfile` | `<DDIProfile>` | Profile defining which DDI elements are used |
| `LocalHoldingPackage` | `<LocalHoldingPackage>` | Local holding of DDI resources |

### Archive and Organisation

| Node Label | DDI-L Element | Description |
| ------------ | --------------- | ------------- |
| `Individual` | `<Individual>` | A named person in the archive |
| `Collection` | `<Collection>` | An archival collection |
| `Access` | `<Access>` | Access conditions and restrictions |

## Relationship Types

Relationships are derived from DDI-L `*Reference` elements. The most commonly used types are
listed below; the full mapping is in `ddigraph.ir.lifecycle.REFERENCE_TYPES`. A reference
belongs to the nearest node that holds it, and each one records its `resolution`.

### Control Flow

| Reference Element | Relationship | Description |
| ------------------- | ------------ | ------------- |
| `ControlConstructReference` | `HAS_CONSTRUCT` | Sequence or instrument contains a construct |
| `ThenConstructReference` | `THEN` | IfThenElse true branch |
| `ElseConstructReference` | `ELSE` | IfThenElse false branch |
| `ElseIf/ThenConstructReference` | `ELSE_IF` | IfThenElse else-if branch (set by the DDI-L frontend) |
| `UntilConstructReference` | `UNTIL` | RepeatUntil loop body |
| `WhileConstructReference` | `WHILE` | RepeatWhile loop body |

### Questions, Codes, and Categories

| Reference Element | Relationship | Description |
| ------------------- | ------------ | ------------- |
| `QuestionReference` | `REFERENCES_QUESTION` | Construct asks a question |
| `QuestionItemReference` | `ASKS_QUESTION` | Reference to a question item |
| `QuestionGridReference` | `ASKS_QUESTION` | Construct asks a question grid |
| `QuestionBlockReference` | `ASKS_QUESTION` | Construct uses a question block |
| `CodeListReference` | `USES_CODELIST` | Question uses a code list |
| `CategoryReference` | `HAS_CATEGORY` | Code list contains a category |

### Variables, Concepts, and Universe

| Reference Element | Relationship | Description |
| ------------------- | ------------ | ------------- |
| `VariableReference` | `REFERENCES_VARIABLE` | Reference to a variable |
| `RepresentedVariableReference` | `USES_REPRESENTED_VARIABLE` | Reference to a represented variable |
| `ConceptReference` | `USES_CONCEPT` | Reference to a concept |
| `UniverseReference` | `IN_UNIVERSE` | Object belongs to a universe |
| `BasedOnReference` | `BASED_ON` | Object is derived from another |

### Scheme Containment

These relationships link individual DDI objects to the scheme that contains them.

| Reference Element | Relationship | Description |
| ------------------- | ------------ | ------------- |
| `QuestionSchemeReference` | `IN_QUESTION_SCHEME` | Question belongs to a question scheme |
| `ControlConstructSchemeReference` | `IN_CONTROL_CONSTRUCT_SCHEME` | Construct belongs to a control construct scheme |
| `InstrumentSchemeReference` | `IN_INSTRUMENT_SCHEME` | Instrument belongs to an instrument scheme |
| `CodeListSchemeReference` | `IN_CODELIST_SCHEME` | Code list belongs to a code list scheme |
| `VariableSchemeReference` | `IN_VARIABLE_SCHEME` | Variable belongs to a variable scheme |
| `ConceptSchemeReference` | `IN_CONCEPT_SCHEME` | Concept belongs to a concept scheme |
| `UniverseSchemeReference` | `IN_UNIVERSE_SCHEME` | Universe belongs to a universe scheme |
| `GeographicStructureSchemeReference` | `IN_GEOGRAPHIC_STRUCTURE_SCHEME` | Geographic structure belongs to a scheme |
| `GeographicLocationSchemeReference` | `IN_GEOGRAPHIC_LOCATION_SCHEME` | Geographic location belongs to a scheme |
| `UnitTypeSchemeReference` | `IN_UNIT_TYPE_SCHEME` | Unit type belongs to a unit type scheme |
| `ClassificationFamilyReference` | `IN_CLASSIFICATION_FAMILY` | Classification belongs to a family |

### Parameter Flow

| Reference Element | Relationship | Description |
| ------------------- | ------------ | ------------- |
| `SourceParameterReference` | `SOURCE_PARAM` | Parameter data source |
| `TargetParameterReference` | `TARGET_PARAM` | Parameter data target |

An `InParameter` or `OutParameter` with an identity of its own is a node, which its parent
`CONTAINS`. A `SourceParameterReference` or `TargetParameterReference`, inside a `Binding` or
not, is an edge from the nearest node that holds it.

A `*Reference` element whose name `REFERENCE_TYPES` does not map, such as
`<CustomReference>`, stops the load, with an error that names it. Its
`TypeOfObject` does not matter here: it only picks a stub's label.

## Node Properties

Each fragment node includes:

| Property | Description |
| ---------- | ------------- |
| `key` | Node key: a hash of `identity`, 32 hex characters, unique in the graph |
| `identity` | The DDI URN `urn:ddi:<Agency>:<ID>:<Version>`, made from the `<Agency>`, `<ID>` and `<Version>` elements (or from `<URN>` when one of them is missing) |
| `ddi_id` | Bare identifier (from `<ID>` element), shared by every version |
| `agency` | Maintaining agency (from `<Agency>` element) |
| `version` | Version string (from `<Version>` element) |
| `urn` | The DDI URN |
| `label` | Human-readable label (from `<Label>` element), with its language in `label_lang` |
| `name` | Element name (element-type-specific), with its language in `name_lang` |
| `description` | The item's own `<r:Description>`, with its language in `description_lang` |
| `p_translations`, `p_translation_langs` | The other languages of a text `p`, such as `label`, and their tags |
| `user_ids`, `user_id_types` | The item's own `<r:UserID>` values and their `typeOfUserID` (`""` for none), sorted by type, then value |
| `content_hash` | A hash of the node's properties |

A text, such as a name, a label or a description, can come in several
languages. ddigraph keeps one text per language: the first one the file
gives in that language. `p` holds the primary text. That is the one with
no language if there is one, or else the one whose tag sorts first, so
`en` comes before `fr`. `p_translations` holds the other texts, and
`p_translation_langs` their tags, in the same order. Both lists are
absent when the text has one language. The RDF export writes every
language as a literal of `p`'s predicate (see
[the vocabulary](../ns/1.0.md#texts-in-several-languages)).

A DDI-L node has no `dataset_id`: the same fragment can be in several
datasets. Each dataset that holds it has an `IN_DATASET` edge from it (see
[Replacing a file](#replacing-a-file)). [Node identity](identity.md) explains
the key and the URN.

### Type-Specific Properties

| Node Type | Additional Properties |
| ----------- | ---------------------- |
| `CodeList` | `code_count` - number of codes with a value |
| `Code` | `value` - the value a data file stores for the code, such as `1` |
| `Category` | `category_label` - category name |
| `QuestionItem` | `question_text` - question text; `response_type` - the kind of response domain |
| `IfThenElse` | `condition` - condition expression |
| `Sequence` | `construct_count` - number of child constructs |

## Versions and References

A reference names an agency, an ID and a version. By default
(`--resolve exact`), its end must have that exact version. A reference to a
version the file does not declare ends at a stub: a node with the
`Unresolved` label and an `unresolved_reason`. `--resolve latest-declared`
takes the highest version of the same agency and ID that the file declares
instead. `--resolve fail` refuses the file before anything is written.

The Ireland Labour Survey (see [below](#worked-example-ireland-labour-survey))
shows why this matters. Many of its references name versions it does not
declare:

```text
$ ddigraph load Ireland_LabourSurvey.xml
Ingestion complete: dataset_id=Ireland_LabourSurvey, nodes_written=8790, relationships_written=12275, stubs=2484, references=9096, resolved=5054, unresolved=4042, conflicts=5

$ ddigraph load Ireland_LabourSurvey.xml --resolve latest-declared --dry-run
Ingestion complete: dataset_id=Ireland_LabourSurvey, nodes_written=6457, relationships_written=12275, stubs=151, references=9096, resolved=8943, unresolved=153, conflicts=5
```

List the stubs of a dataset, by type and reason:

```cypher
MATCH (s:Unresolved)-[:IN_DATASET]->(:Dataset {dataset_id: 'Ireland_LabourSurvey'})
RETURN [l IN labels(s) WHERE NOT l IN ['DDINode', 'Unresolved']][0] AS type,
       s.unresolved_reason AS reason, count(*) AS stubs
ORDER BY stubs DESC LIMIT 5
```

```text
type          reason               stubs
OutParameter  version_not_in_file  1896
InParameter   version_not_in_file  429
QuestionItem  not_in_file          99
IfThenElse    not_in_file          42
QuestionItem  version_not_in_file  6
```

A stub's label is the reference's `TypeOfObject`, or `Identifiable` when the
spec has no such label. A reference with no `TypeOfObject` is kept too: its
stub takes the label its tag names, such as `CodeList` for a
`CodeListReference`, or else `Identifiable`. A later load of a file that declares the real node
fills the stub in place. See [Node identity](identity.md#stubs).

## Entry Points

A load adds a `HAS_ENTRY_POINT` edge from the dataset's Dataset node to two
kinds of node, so the starting points of a survey are easy to find:

- the fragment at `<TopLevelReference>`;
- every `Instrument` and `StudyUnit` the file holds.

```cypher
MATCH (d:Dataset)-[:HAS_ENTRY_POINT]->(n)
RETURN d.dataset_id, labels(n), n.urn
```

!!! info "Changed in 0.6.0"
    0.5 marked every `Instrument` and `StudyUnit` in the database with a
    label, whichever load wrote them. Now each dataset has its own
    edges, so loading one file never changes the entry points of another.

To list the entry points of one dataset:

```cypher
MATCH (:Dataset {dataset_id: 'questionnaire'})-[:HAS_ENTRY_POINT]->(n)
RETURN n
```

## Schema Bootstrap

Before loading FragmentInstance files, ensure the schema is created:

```bash
ddigraph bootstrap
```

This creates, for every flavor:

- **One unique constraint** on `key`, for every `DDINode`
- **Range indexes** on `urn`, `ddi_id` and `dataset_id`, and on `name` and
  type-specific fields such as `code`. Free text, such as `label`, `description`
  or `question_text`, has no index: a range index refuses a value over about
  8 KB. A Category or QuestionItem `name` has no index either, since a
  Codebook file fills it from a label or a question. Any other `name` over
  about 8 KB makes the Neo4j write fail.

## Performance

The DDI-L frontend streams the file, and the Neo4j lens writes it in batches:

| Aspect | Implementation |
| -------- | ---------------- |
| Parsing | Streaming `iterparse` - memory bounded |
| References | Sorted, on disk past the sort's share of memory, and resolved by a sort-merge join once the whole file is read |
| Batching | `chunk_size` nodes per chunk, one write transaction each |
| Writes | UNWIND-based Cypher, generated from the mapping spec |
| Retry | The Neo4j driver retries a chunk's transaction on transient errors |

The Ireland Labour Survey (148,479 lines, 2,762 fragments) loaded in 5.5
seconds into a local Neo4j 5, on the 4-CPU machine this page was checked on.

## Configuration

The same settings apply to every flavor:

```bash
# Adjust chunk size
ddigraph load questionnaire.xml --chunk-size 300

# Enable dry-run validation
ddigraph load questionnaire.xml --dry-run

# Purge this file's dataset ("questionnaire") before loading it again
ddigraph load questionnaire.xml --replace

# Take the highest declared version of each reference
ddigraph load questionnaire.xml --resolve latest-declared

# Full verbose output
ddigraph load questionnaire.xml --log-level DEBUG --json
```

## Replacing a file

Each DDI-L load is a dataset. Its id is `--dataset-id`. When you give
none, it is the file name without its extension, with spaces turned into
underscores. So `questionnaire.xml` is the dataset `questionnaire`, and
`Labour Survey.xml` is `Labour_Survey`. Two files can hold the same
fragment, so one node can be in several datasets: it has one `IN_DATASET`
edge to each.

`--replace` purges the dataset before it loads the file:

- A node that only this dataset holds is deleted, with its relationships.
  That includes the dataset's stubs.
- A node that another dataset also holds is kept. Only its `IN_DATASET`
  edge to this dataset goes.
- The dataset's Dataset node is deleted, then written again by the load.

The same rule applies to `ddigraph.load(..., replace=True)`, to the HTTP
API's `/load` with `replace=true`, and to every flavor. `ddigraph load`
reads `DDIGRAPH_REPLACE` when you give no flag; `ddigraph.load()` reads
only its argument. A dry run purges nothing. The whole file is read
before the purge, so a file that ddigraph refuses while reading it purges
nothing. Then it is read again to write it. A write that Neo4j refuses,
such as a `name` over about 8 KB, comes after the purge, though. The
dataset is then purged, and only the chunks before that write are in it.

The default id comes from the file name, so a renamed file is a new
dataset. To replace what the old name loaded, pass its id with
`--dataset-id`, as it was stored: `--dataset-id Labour_Survey`, not
`"Labour Survey"`. The CLI follows symbolic links first, so a link is
named after the file it points to.

An edge between two nodes that another dataset keeps stays, even when only
this file had it.

A database that ddigraph 0.5 loaded holds nodes of the old shape, which no
0.6 dataset holds. See [Upgrading to 0.6](../project/upgrading.md) to move
them across.

## Example Queries

After loading, explore the graph:

```cypher
// Find all instruments
MATCH (i:Instrument)
RETURN i.urn, i.name, i.label;

// Trace questionnaire flow from each entry point
MATCH (:Dataset)-[:HAS_ENTRY_POINT]->(entry)
MATCH path = (entry)-[:HAS_CONSTRUCT*1..5]->(construct)
RETURN path;

// Find questions with their code lists
MATCH (qc:QuestionConstruct)-[:REFERENCES_QUESTION]->(q:QuestionItem)
OPTIONAL MATCH (q)-[:USES_CODELIST]->(cl:CodeList)
RETURN q.name, q.question_text, cl.label, cl.code_count;

// Count constructs by type in a sequence, in order
MATCH (s:Sequence)-[:HAS_CONSTRUCT]->(c)
RETURN s.name, [l IN labels(c) WHERE l <> 'DDINode'][0] AS construct_type, count(*) AS count
ORDER BY s.name, count DESC;

// Find conditional branches
MATCH (ite:IfThenElse)-[:THEN]->(then_branch)
OPTIONAL MATCH (ite)-[:ELSE]->(else_branch)
RETURN ite.condition, then_branch.urn, else_branch.urn;
```

## Worked Example: Ireland Labour Survey

The Ireland Labour Force Survey (`demo/Ireland_LabourSurvey.xml`, stored with
Git LFS) is a real-world DDI-L file with:

- 148,479 lines of XML
- 2,762 fragments
- 1 Instrument, 388 Sequences, 376 QuestionConstructs, 373 QuestionItems
- 357 IfThenElse branching constructs
- 196 CodeLists with 1,065 Categories

Loading this file:

```bash
ddigraph bootstrap
ddigraph load Ireland_LabourSurvey.xml --json
```

Output (the five `conflicts` entries left out):

```json
{
  "flavor": "lifecycle",
  "target": "bolt://localhost:7687",
  "dataset_id": "Ireland_LabourSurvey",
  "nodes_written": 8790,
  "relationships_written": 12275,
  "stubs": 2484,
  "references": 9096,
  "resolved": 5054,
  "unresolved": {
    "version_not_in_file": 3889,
    "not_in_file": 153
  },
  "duration_s": 5.53362280500005,
  "dry_run": false
}
```

The 8,790 nodes are the Dataset node, 6,305 real nodes and 2,484 stubs. Count
the real ones by type:

```cypher
MATCH (n:DDINode)-[:IN_DATASET]->(:Dataset {dataset_id: 'Ireland_LabourSurvey'})
WHERE NOT n:Unresolved
RETURN [l IN labels(n) WHERE l <> 'DDINode'][0] AS type, count(*) AS nodes
ORDER BY nodes DESC
```

Besides the fragments, the file holds 1,096 `Code`, 2,014 `OutParameter` and
433 `InParameter` elements with an identity of their own. Each one is a node,
which its parent `CONTAINS`.

## API Reference

### `ddigraph.load`

```python
def load(
    path: str | Path,
    *,
    target: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    dry_run: bool = False,
    replace: bool = False,
    resolve: Literal["exact", "latest-declared", "fail"] = "exact",
    settings: Settings | None = None,
    fresh: bool = False,
) -> LoadResult: ...
```

It loads every flavor, DDI-L included. `ddigraph.aload` takes the same
arguments.

### `ddigraph.ir.parse`

```python
def parse(
    path: str | Path,
    *,
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    recover: bool = True,
    huge_tree: bool = False,
    resolve: Literal["exact", "latest-declared", "fail"] = "exact",
    report: ParseReport | None = None,
    memory_limit: int = 256 * 2**20,
    engine: Literal["auto", "lxml", "rust"] = "auto",
) -> Iterator[GraphChunk]: ...
```

For a DDI-L file, it raises `ValueError` unless the root element is
`FragmentInstance`. A Codebook file needs `dataset_id`, since its IDs are
scoped to it. DDI-L and DDI-CDI default it to the file name.
`huge_tree=True` lifts the XML size limits for a file you trust. A load
passes the `xml_huge_tree` setting (`DDIGRAPH_XML_HUGE_TREE`). A
`ParseReport` you pass in is filled with the conflicts and the reference
counts.

### `detect_ddi_format`

```python
def detect_ddi_format(path: Path | str, *, huge_tree: bool = False) -> str:
    """Returns 'codebook', 'lifecycle' or 'cdi'; raises ValueError otherwise."""
```

A `DDIInstance` root returns `"lifecycle"`. An empty file, a file with no
root element, or any root it does not know raises `ValueError`.

## Limitations

Current limitations of the DDI-L frontend:

1. **No cross-file resolution**: A reference resolves only against the fragments of its own
   file. One to a fragment in another file ends at a stub, which a load of that file fills.
2. **Limited property extraction**: Not all DDI-L elements have specialized property extraction
3. **No `DDIInstance`**: Only a `FragmentInstance` loads

Future versions may address these limitations.
