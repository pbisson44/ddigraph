# How It Loads Your Data

!!! note "Optional deep-dive"
    You don't need to read this page to use ddigraph. It explains the internal design —
    useful when you want to tune performance or understand why something behaves a certain way.
    If you're just getting started, go to [Your First Queries](../getting-started/first-queries.md).

---

ddigraph converts DDI XML files into a graph. It is built around three goals:

- **One graph** — every DDI flavor, and every backend, gives the same graph
- **Scalability** — works on files of any size without running out of memory
- **Observability** — you can see what a load did, and what it could not do

---

## How a Load Works

Every load, export, preview and backend takes the same path. A **frontend**
reads the file as a stream of **chunks**: the graph IR (intermediate
representation). A **lens** writes the stream to one backend, and can read
it back.

```mermaid
flowchart LR
    XML[DDI XML file] --> D{detect}
    D -->|codeBook| CB[Codebook frontend]
    D -->|FragmentInstance| LC[DDI-L frontend]
    D -->|DDI-CDI namespace| CDI[DDI-CDI frontend]
    CB --> IR[GraphChunk stream]
    LC --> IR
    CDI --> IR
    IR --> N[Neo4jLens] --> Neo[(Neo4j)]
    IR --> R[RDFLens] --> TTL[(RDF)]
    IR --> O[OxigraphLens] --> Oxi[(Oxigraph)]
    IR --> S[SQLLens] --> SQL[(PostgreSQL or DuckDB)]
    IR --> X[NetworkX, pandas and memory lenses] --> Mem[(In memory)]
    IR --> G[Gremlin writer] --> Grem[(Gremlin server)]
```

1. `ddigraph.ir.parse()` detects the flavor and picks its frontend:
   `ddigraph.ir.codebook`, `ddigraph.ir.lifecycle` or `ddigraph.ir.cdi`.
2. The frontend reads the whole file, then yields `GraphChunk` values. The
   first chunk starts with the one Dataset node. Then come the nodes in
   document order, then the stubs, then the relationships. Each node comes
   once, named by its [identity](identity.md) and keyed by `key`. Each
   relationship comes after both of its ends.
3. Each reference becomes an edge. One the file cannot resolve ends at a
   stub node, which records why.
4. A lens writes the chunks. `ddigraph.load()` uses
   `ddigraph.lens.neo4j.Neo4jLens`, which writes each chunk in one
   transaction.

The [mapping spec](#how-the-schema-works) decides which labels, properties
and relationship types exist. Every frontend and every lens reads the same
tables, so they agree.

Read a stream yourself, with no database:

<!-- runnable -->

```python
from ddigraph import ir, urn

for chunk in ir.parse("survey.xml"):
    for node in chunk.nodes[:3]:
        print(node.label, urn.text(node.identity))
    for rel in chunk.relationships[:3]:
        print(rel.type, rel.ordinal, rel.resolution)
```

```text
Dataset urn:ddigraph:scoped:survey:%3Adataset
Instrument urn:ddi:test.org:inst1:1.0
Sequence urn:ddi:test.org:seq1:1.0
HAS_CONSTRUCT 0 exact
HAS_CONSTRUCT 0 exact
REFERENCES_QUESTION None exact
```

---

## Supported DDI Formats

ddigraph reads three DDI format families. Each has its own frontend, and
all three yield the same kind of stream.

### DDI Codebook

The older, simpler format. Every node joins a central `Dataset` node.
`ddigraph.ir.codebook` reads it.

- An element with an `ID` is scoped to the dataset, so the same ID in two
  datasets gives two nodes.
- An element without an `ID` gets an identity derived from its parent, its
  role and its content.
- The Dataset node is written once, in the first chunk, and edges that
  cross chunks are kept.

### DDI-L FragmentInstance

The newer DDI Lifecycle 3.x format. Each `<Fragment>` is a reusable piece of
metadata that can reference other fragments, so the file is already a
graph. `ddigraph.ir.lifecycle` reads it.

- Each fragment is a DDI URN: its agency, ID and version.
- An element nested in a fragment, such as a `Code` in a `CodeList`, is a
  node of its own when it has an identity. Its parent `CONTAINS` it.
- References are resolved once every fragment is read, by the `--resolve`
  rule.
- The Dataset node points at the file's top level with `HAS_ENTRY_POINT`,
  and at every `Instrument` and `StudyUnit`.

### DDI-CDI 1.0

DDI Cross-Domain Integration — the newest DDI standard. It describes a wider range of data
types: concepts, variables, classifications, data structures, and processes.
`ddigraph.ir.cdi` reads it.

- An object with a `ddiIdentifier` is a DDI URN. One with another
  identifier is scoped to the dataset. One with no identifier has no node.
- Each association, such as `Code_denotes_Category`, is a reference.

### Format Auto-Detection

ddigraph detects which format your file uses. It reads the root XML element:

- `FragmentInstance` → the DDI-L frontend
- `codeBook`, `codebook` → the Codebook frontend
- a `Wrapper` root, or the DDI-CDI namespace → the DDI-CDI frontend
- `DDIInstance` → detected as DDI-L (`lifecycle`), and `ddigraph validate` checks it
  against the DDI-L schema. It does not load: only a `FragmentInstance` does.
- Any other root → an error that names the root

You can also call `detect_ddi_format("your_file.xml")` in Python, or let the CLI choose
automatically with `ddigraph load`.

---

## What Gets Loaded

### DDI Codebook

The Codebook frontend extracts these categories of metadata into graph nodes:

- **Datasets & studies** — the overall study and its data collection events
- **Files & structures** — data files, logical records, and physical data structures
- **Variables & questions** — survey questions, question grids, question flows, and
  variables (including links to universes, categories, and source questions)
- **Codes & concepts** — code lists, categories, concepts, universes, and representations
- **Groups & organizations** — organizations, series, groups, and category groups
- **Methodology & processing** — sampling procedures, weights, methodology notes, and
  processing events
- **Extended coverage** — citations, geographic/temporal coverage, funding, collection
  instruments, and access policies

ddigraph lists some Codebook elements that have no node type of their
own, such as `<stdyInfo>`, `<location>` and `<dataDscr>`. Each of them
becomes a `DDIGenericIdentifiable` node, whether it has an ID or not. So
does any other element that has an ID but no type of its own. The node
keeps the element's tag in `element_tag`. The root `<codeBook>` is the one
exception: the Dataset node stands for it.

### DDI-L FragmentInstance

The DDI-L frontend keeps the graph structure of DDI-L 3.x files. Some of
its node types:

| Node Type | What it represents |
| ----------- | ----------------- |
| `Instrument` | The survey instrument (entry point) |
| `Sequence` | An ordered list of questions |
| `IfThenElse` | A conditional branch (show question only if...) |
| `Loop` | A repeated section |
| `QuestionConstruct` | A question reference within the flow |
| `QuestionItem` | A single question |
| `QuestionGrid` | A grid/matrix of questions |
| `CodeList` | A list of answer choices |
| `Category` | One answer choice |
| `StatementItem` | Display text (not a question) |
| `ComputationItem` | A derived or calculated variable |
| `Universe` | The population this question applies to |
| `Concept` | A conceptual definition |
| `Variable` | A data variable |
| `StudyUnit` | Overall study metadata |
| `DataCollection` | Data collection metadata |

See [DDI-L FragmentInstance](fragments.md) for detailed coverage.

### DDI-CDI 1.0

The DDI-CDI frontend covers all 210 concrete top-level entity elements declared in `ddi-cdi.xsd`.
52 of them map to 32 curated labels. Every CDI label starts with `CDI`, and some tags share
one: `WideDataSet`, `LongDataSet` and `DimensionalDataSet` are all `CDIDataSet`, with the
kind in `dataset_type`. A sample of the curated labels by domain:

| Label | Domain |
| ------- | -------- |
| `CDIConcept`, `CDIConceptSystem`, `CDIUnitType`, `CDIUniverse`, `CDIPopulation` | Concepts |
| `CDIInstanceVariable`, `CDIRepresentedVariable`, `CDIConceptualVariable`, `CDIValueDomain` | Variables |
| `CDICategory`, `CDICode`, `CDICodeList`, `CDIClassificationItem`, `CDIStatisticalClassification` | Classifications |
| `CDIDataSet` (incl. `WideDataSet`), `CDIDataStructure`, `CDIDataStore`, `CDILogicalRecord` | Data structures |
| `CDIAgent` (`Individual`, `Organization`, `Machine`), `CDIActivity`, `CDICorrespondenceTable` | Agents and process |

Entities without a curated label are stored as `CDIGenericEntity`, with the XSD tag in
`entity_type`.

---

## Configuration

ddigraph reads its settings from environment variables (or a `.env` file). The main settings are:

- **Neo4j connection** — URI, username, password, database name
- **Chunks** — `chunk_size`, the nodes per chunk; each chunk is one write transaction
- **Parsing** — `strict_parsing` (refuse XML errors and key conflicts), `xml_huge_tree`,
  `dry_run`, `replace`
- **Bootstrap** — `transaction_timeout`, the time limit of each schema statement

See [Configuration](../reference/configuration.md) for all available settings.

---

## How the Schema Works

All node types, properties and relationships are defined in one place: the
mapping spec, `ddigraph.mm`, whose files are in `src/ddigraph/mm/overlay/`.
The frontends, the lenses, the schema bootstrap and the SHACL shapes all
read the tables generated from it.

<!-- runnable -->

```python
from ddigraph.ir.lifecycle import REFERENCE_TYPES
from ddigraph.mm import load_spec

spec = load_spec()  # every label and relationship type the graph has
print(len(spec.labels), "labels,", len(spec.relationships), "relationship types")

# The relationship type for a DDI-L reference element
print(REFERENCE_TYPES["ControlConstructReference"])  # HAS_CONSTRUCT
```

### Schema Bootstrap

Run `ddigraph bootstrap` once before your first load. It creates, all named
`ddigraph_*`:

- **One uniqueness constraint** on the `key` of every `DDINode`. A load
  merges each node on its key, so the constraint stops duplicate nodes and
  makes the merge fast.
- **Range indexes** on `urn`, `ddi_id` and `dataset_id` for every node, and
  on properties such as `name` for some types. Free text, such as `label`,
  `description` or `question_text`, has no index: a range index refuses a
  value over about 8 KB. A Category or QuestionItem `name` has no index
  either, since a Codebook file fills it from a label or a question. Any
  other `name` over about 8 KB makes the Neo4j write fail.

The same schema serves every flavor, and it needs Community Edition only.
It is safe to run more than once: each statement is `IF NOT EXISTS`.

```bash
ddigraph bootstrap                          # create the schema
ddigraph bootstrap --dry-run                # print the statements, run none
ddigraph bootstrap --drop-legacy --dry-run  # also list the 0.5 schema it would drop
```

A database that ddigraph 0.5 loaded needs `--drop-legacy` once. See
[Upgrading to 0.6](../project/upgrading.md).

---

## How Large Files Stay Fast

### Streaming Parsing

ddigraph uses `iterparse` — a streaming XML parser that reads one element at a time.
After each element is processed, it is deleted from memory. This keeps memory usage
low no matter how large the file is.

```python
# Each element is processed then immediately cleared from memory
for _, elem in etree.iterparse(xml_file, events=("end",)):
    process(elem)
    elem.clear()
    while elem.getprevious() is not None:
        del elem.getparent()[0]
```

Without streaming, a 5 GB file would require 5 GB of RAM. The frontends
still need a small record per node, such as its key, and every reference,
to settle conflicts and resolve references once the whole file is read.
They sort these records. Each sort keeps 16 MB or half of the memory limit
(`--memory-limit`) in memory, whichever is less, and writes the rest to
temporary files. So the sorts keep only a buffer in memory, whatever the
size of the file. One table is the
exception: a Codebook file keeps about 200 bytes for each top-level element
with no ID. See [Large files](../advanced/bulk-import.md#large-files).

### Batched Writes

Instead of writing one node to Neo4j at a time, the Neo4j lens sends each
chunk in a few queries, with Cypher's `UNWIND` clause. Each query merges
one label's nodes on their key:

```cypher
UNWIND $rows AS row
MERGE (n:DDINode {key: row.key})
SET n:Sequence, n.identity = row.identity, n.name = row.name
```

This cuts database round trips. Instead of 1,000 queries (one per node),
there might be a few dozen. `chunk_size` sets the nodes per chunk.

---

## Fault Tolerance

| Feature | What it means |
|---|---|
| Schema bootstrap is safe to repeat | Uses `IF NOT EXISTS` — running it twice won't break anything |
| One transaction per chunk | A chunk is written whole, or not at all |
| Checked before writing | A chunk that breaks the mapping spec is refused before its transaction starts; the chunks before it stay written |
| `MERGE` on the key | Loading a file again updates its nodes; it never makes duplicates |
| Driver retries | The Neo4j driver retries a chunk's transaction on transient errors |
| Refusals before the first write | `--replace`, `--strict-parsing` and `--resolve fail` read the whole file first, so a file that ddigraph refuses while reading it leaves the database as it was. A write that Neo4j refuses comes after a `--replace` purge, so the dataset is then purged and only partly written |
| Input validation | Bad configuration values are caught at startup, not mid-load |

---

## Adding a Custom Backend

Every backend reads the same stream of chunks. Neo4j, SQL (PostgreSQL and
DuckDB), RDF, Oxigraph, NetworkX, pandas and memory are lenses; Gremlin has a
writer, with no reader. To plug in another database,
write a class with the four lens methods. See
[Custom Adapters](adapter.md) for examples.

### Adding Custom Node Types

To add your own node types or relationships:

1. Add the label, its properties or the relationship type to the mapping
   spec in `src/ddigraph/mm/overlay/` (one TOML file per flavor).
2. Run `make schemas` to regenerate `src/ddigraph/schema/_generated/`.
3. Teach the frontend to read the new XML elements, if it does not already.

See [Contributing](../project/contributing.md#adding-new-ddi-entity-types).

---

## CI/CD

GitHub Actions runs Ruff (code style), mypy (type checking), and pytest (tests) on every
push and pull request. This prevents regressions and keeps code quality consistent.
