---
description: >-
  Load DDI Codebook, Lifecycle and CDI metadata into Neo4j with ddigraph, and query it with Cypher.
---

# Neo4j Backend

Neo4j is the default and most fully-featured backend for ddigraph. It provides native graph storage
with powerful Cypher query capabilities. Every flavor loads into the same graph, with the same
schema.

## Setup

### Docker (Recommended for Development)

```bash
docker run -d --name neo4j \
    -p 7474:7474 -p 7687:7687 \
    -e NEO4J_AUTH=neo4j/password \
    -e NEO4J_PLUGINS='["apoc"]' \
    neo4j:5
```

ddigraph needs Neo4j 5 and runs on Community Edition. It does not need APOC; the image above
adds it for your own queries.

### Neo4j Desktop

Download from [neo4j.com/download](https://neo4j.com/download/) and create a local database.

### Neo4j Aura (Cloud)

Create a free instance at [neo4j.com/cloud/aura](https://neo4j.com/cloud/aura/).

## Configuration

Set environment variables:

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=your-password
export DDIGRAPH_NEO4J_DATABASE=neo4j  # optional, defaults to 'neo4j'
```

Or use a `.env` file:

```ini
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=your-password
```

## Loading Data

### CLI

```bash
# Create the key constraint and the indexes, once per database
ddigraph bootstrap

# Load a file of any flavor. The dataset ID defaults to the file name.
ddigraph load survey.xml --dataset-id my-survey
ddigraph load questionnaire.xml
ddigraph load cdi.xml

# Load an RDF file that ddigraph exported
ddigraph load survey.ttl

# Replace one dataset
ddigraph load survey.xml --dataset-id my-survey --replace
```

A load prints what it wrote:

```text
Ingestion complete: dataset_id=codebook_sample, nodes_written=52, relationships_written=20, stubs=0, references=17, resolved=16, unresolved=1, conflicts=3
```

Add `--json` to get the whole result as JSON. `references` counts the references the file holds:
`resolved` found their end, and `unresolved` did not. `conflicts` counts elements that were
dropped because an earlier element had the same key.

`--replace` deletes the `--dataset-id` dataset first, for every format. A node that another
dataset also holds is kept for that dataset. `--dry-run` reads and checks the file, counts what it
would write, and writes nothing. It does not read the database, so it does not see a node that the
load would refuse for its labels. The [DDI-Lifecycle 4.0](../user-guide/lifecycle4.md) and
[DDI-CDI 1.1](../user-guide/cdi11.md) pages say when a load does that.

### References and conflicts

Two options decide what a load does with a file that is not quite clean.

- **`--resolve`** sets how a reference to a versioned DDI object finds its end. `exact`, the
  default, needs the version the reference names. `latest-declared` takes the highest version of
  the same agency and ID that the file declares. It never crosses agencies. `fail` refuses the
  file, before anything is purged or written, if a reference does not resolve exactly.
- **`--strict-parsing`** refuses a file in which two elements claim the same key. The file is read
  once without writing, so nothing is purged or written. Without it, the first element with each
  key is kept, and the result lists the others under `conflicts`.

The Codebook fixture has three such conflicts, so a strict load refuses it:

```text
/path/to/tests/fixtures/codebook_sample.xml: 3 elements claim the key of an earlier element: QuestionItem 3ceb64b2a4956e2b5e832b4efecacf2d at line 64 (the one at line 35 is kept); Universe 6d356be5751af50cf3cad09fedff5079 at line 65 (the one at line 15 is kept); Category 0453e0f29fd4ba2eae79deb8c022f390 at line 67 (the one at line 28 is kept). Strict parsing refuses the file before anything is written; without it, the first element with each key is kept and the others are skipped.
```

[Node Identity](../user-guide/identity.md) explains keys, versions, stubs and conflicts in full.

### Python API

```python
import ddigraph

# Create the schema once.
ddigraph.bootstrap()

# Load a file. The format (Codebook, Lifecycle, CDI or RDF) is detected.
result = ddigraph.load("survey.xml", dataset_id="demo")
print(result.flavor, result.nodes_written, result.relationships_written, result.stubs)
```

Both calls read the connection from your environment. Pass `target="bolt://..."` to pick another
server. `dataset_id` names the dataset for every flavor, and defaults to the file name. `load`
also takes `replace=`, `dry_run=` and `resolve=`. In async code, use
`await ddigraph.abootstrap(...)` and `await ddigraph.aload(...)`. They take the same arguments.

`load` returns a `LoadResult`. Its counts are `nodes_written`, `relationships_written`, `stubs`,
`references`, `resolved`, `unresolved` (a count for each reason) and `conflicts` (each one with
its key and the lines of both elements). It also has `flavor`, `dataset_id`, `target`,
`duration_s` and `dry_run`.

## The Graph in Neo4j

### Nodes

Every node has the label `DDINode` and one type label, such as `Variable`. A node that datasets
of two flavors hold has a type label for each. A DDI-L `Category` that a DDI-CDI file names by its
URN is `:DDINode:Category:CDICategory`.

Each node, except a stub (see below), has these properties:

| Property | What it holds |
| --- | --- |
| `key` | 32 hex characters, a hash of the identity. One constraint keeps it unique. |
| `identity` | The identity as text, such as `urn:ddi:test.org:q1:1.0` |
| `content_hash` | A hash of the node's properties |
| `ddi_id`, `agency`, `version`, `urn` | The DDI ID and the parts of the URN, where the file gives them |
| `dataset_id` | The dataset the node's ID belongs to, where that ID only has meaning in one dataset: each Codebook node, and a DDI-CDI node whose ID is not a URN. The Dataset node has it too. |

Then come the properties the mapping spec gives its type, such as `name`, `label` or
`question_text`. A text property `p` with a language is two properties: `p` and `p_lang`.

When you load a file again, the load sets every property the spec gives the type, and removes one
the file no longer has. It never touches a property you added yourself, such as an embedding.
When two datasets give one node different values, the last load wins.

A reload only adds and updates, though: a node or an edge the file no longer has stays. An
edited element with no ID has a new key, so it becomes a new node beside the old one. A reordered
reference is a new edge, since its `ordinal` is part of its identity. Reload an edited file with
`--replace` to drop what it no longer holds.

### Stubs

A reference to something the file does not hold still gets its edge. The edge ends at a **stub**:
a node with the extra label `Unresolved` and an `unresolved_reason`, such as `not_in_file`. When a
later load brings the real node, it fills the stub in place: the label and the reason go, and the
edges stay. A stub holds only `key`, `identity` and `unresolved_reason`, so find it by `identity`,
not by `urn`.

### Datasets

Each dataset has one `Dataset` node, with its `dataset_id`, the `key_scheme` of its keys, and
the `source` and `flavor` of the file. Each node it holds points at it:

<!-- cypher: skip-explain -->

```cypher
(n)-[:IN_DATASET {source, flavor, line}]->(:Dataset)
```

The edge records where the node came from in that dataset. A node that several datasets hold has
one edge to each. For DDI-L, the Dataset node also points at the file's starting points: each
`Instrument` and `StudyUnit`, and each top-level reference.

<!-- cypher: skip-explain -->

```cypher
(:Dataset)-[:HAS_ENTRY_POINT]->(:Instrument)
```

`--replace` (or `Neo4jLens.purge()`) removes a dataset: its nodes that no other dataset holds,
with their edges, then its Dataset node. It deletes in batches, so a large dataset does not need
one huge transaction.

### Relationships

A reference edge has a `resolution`: `exact`, or `latest-declared` when `--resolve` took a later
version. An edge of an ordered type has an `ordinal`, its place in the list from 0, such as the
constructs of a sequence. A Codebook `QuestionItem` is `IN_GRID` of its `QuestionGrid` and
`IN_FLOW` of its `QuestionFlow`, in order. A dataset is `GOVERNED_BY` its `AccessPolicy`.

## Schema

`ddigraph bootstrap` creates one schema for every flavor: one uniqueness constraint on `key`, and
range indexes. Every name starts with `ddigraph_`, and each statement is `IF NOT EXISTS`, so a
second run changes nothing.

```cypher
CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS
FOR (n:DDINode) REQUIRE n.key IS UNIQUE;

CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS
FOR (n:DDINode) ON (n.urn);

CREATE RANGE INDEX ddigraph_DDINode_ddi_id IF NOT EXISTS
FOR (n:DDINode) ON (n.ddi_id);

CREATE RANGE INDEX ddigraph_DDINode_dataset_id IF NOT EXISTS
FOR (n:DDINode) ON (n.dataset_id);
```

The other 51 statements index a property of one type, such as `Software.name`. Free text, such
as `label`, `description` or `question_text`, has no index, since a range index refuses a value
over about 8 KB. Run `ddigraph bootstrap --dry-run` to print all 55 without running them.

### Upgrading a 0.5 Database

ddigraph 0.5 made a different schema, and one of its constraints, `Concept.name IS UNIQUE`, makes
a second dataset's load fail. Drop that schema before the first 0.6 load:

```bash
ddigraph bootstrap --drop-legacy --dry-run   # review what would be dropped
ddigraph bootstrap --drop-legacy
ddigraph bootstrap
```

`--drop-legacy` drops every constraint and index whose name does not start with `ddigraph_`,
except the `LOOKUP` indexes. That includes an index you made yourself, such as a full-text or
vector index, so check the list and make yours again afterwards. The old nodes stay. Reload each
file with its old `--dataset-id`, then follow the rest of the recipe in the
[changelog](../project/changelog.md) under "Upgrading to 0.6.0".

## Query Examples

These run on the test fixtures, loaded from a clone of the repository with
`ddigraph load tests/fixtures/codebook_sample.xml` and the same for `fragment_instance.xml` and
`cdi_sample.xml`.

### DDI Codebook Queries

```cypher
// All variables in a dataset
MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'codebook_sample'})
RETURN v.name, v.label, v.question_text;

// Variables with their concepts
MATCH (v:Variable)-[:USES_CONCEPT]->(c:Concept)
RETURN v.name, c.label;

// Questions and their variables
MATCH (v:Variable)-[:ASKED_AS]->(q:Question)
RETURN v.name, q.question_text;

// Variable groups
MATCH (vg:VarGroup)-[:GROUPS]->(v:Variable)
RETURN vg.label, collect(v.name) AS variables;

// The items of a question grid, in order
MATCH (qi:QuestionItem)-[r:IN_GRID]->(g:QuestionGrid)
RETURN g.label, qi.question_text, r.ordinal
ORDER BY r.ordinal;
```

### DDI-L FragmentInstance Queries

```cypher
// Where a dataset starts
MATCH (:Dataset {dataset_id: 'fragment_instance'})-[:HAS_ENTRY_POINT]->(i:Instrument)
RETURN i.urn, i.label;

// Questionnaire flow from instrument
MATCH path = (i:Instrument)-[:HAS_CONSTRUCT*1..10]->(c)
RETURN path;

// Conditional branching
MATCH (ite:IfThenElse)-[:THEN]->(then_seq)
OPTIONAL MATCH (ite)-[:ELSE]->(else_seq)
RETURN ite.condition, then_seq.label, else_seq.label;

// Questions with code lists, the categories in order. A code with an ID
// is a node of its own, so the categories hang off the codes; CONTAINS*0..1
// also covers a code with no ID.
MATCH (q:QuestionItem)-[:USES_CODELIST]->(cl:CodeList)
      -[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
WITH q, cl, cat ORDER BY coalesce(head(c).ordinal, h.ordinal)
RETURN q.name, q.question_text, cl.label, collect(cat.category_label) AS options;

// Find all questions in a sequence
MATCH (s:Sequence)-[:HAS_CONSTRUCT*]->(qc:QuestionConstruct)-[:REFERENCES_QUESTION]->(q)
RETURN s.label, q.name, q.question_text;

// One node, by its DDI URN
MATCH (n:DDINode {urn: 'urn:ddi:test.org:q1:1.0'})
RETURN n.key, n.identity, n.label;
```

### Cross-Format Queries

```cypher
// Relationship statistics, without the dataset edges
MATCH ()-[r]->()
WHERE type(r) <> 'IN_DATASET'
RETURN type(r) AS relationship_type, count(*) AS count
ORDER BY count DESC;

// Node type counts
MATCH (n:DDINode)
UNWIND labels(n) AS label
WITH label WHERE NOT label IN ['DDINode', 'Unresolved']
RETURN label, count(*) AS count
ORDER BY count DESC;

// Nodes per dataset
MATCH (n:DDINode)-[:IN_DATASET]->(d:Dataset)
RETURN d.dataset_id AS dataset, count(n) AS nodes
ORDER BY dataset;

// Where a node came from
MATCH (n:DDINode {urn: 'urn:ddi:test.org:q1:1.0'})-[m:IN_DATASET]->(d:Dataset)
RETURN d.dataset_id, m.source, m.flavor, m.line;

// Stubs, and why
MATCH (s:Unresolved)
RETURN s.identity, s.unresolved_reason;
```

## Performance Tuning

### Chunk Size

A load writes one chunk of nodes per transaction. An RDF load does not use the chunk size:
it reads the whole file, then writes 200 nodes per transaction. Adjust the chunk size for
large XML files:

```bash
export DDIGRAPH_CHUNK_SIZE=500  # default: 200
```

Each chunk is one managed transaction, which the Neo4j driver retries on a transient error. A
load's transactions use the server's `db.transaction.timeout`.

### Connection Pool

For high-throughput scenarios:

```python
from ddigraph.config import Settings

settings = Settings(
    max_connection_pool_size=50,
    connection_timeout=30.0,
)
```

## Neo4jLens

`ddigraph.load` writes through the `Neo4jLens` class. Use it to drive a load yourself. It takes a
sync `neo4j.Driver`:

```python
from neo4j import GraphDatabase

from ddigraph import ir
from ddigraph.lens.neo4j import Neo4jLens

driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "password"))
lens = Neo4jLens(driver)

# Write a stream
result = lens.write(ir.parse("survey.xml", dataset_id="my-dataset"), dataset_id="my-dataset")
print(result.nodes, result.relationships, result.stubs)

# Read a dataset back as a stream
nodes = sum(len(chunk.nodes) for chunk in lens.read(dataset_id="my-dataset"))

# Purge a dataset
lens.purge("my-dataset")
```

`lens.ddl()` returns the schema statements that `ddigraph bootstrap` runs.

## Repair

When you load through the [store](../user-guide/store.md), the store keeps
what each dataset should be. `ddigraph repair DATASET` compares what Neo4j
holds of the dataset with the store's HEAD, bucket by bucket, and writes
back only what differs. It puts back a deleted node or edge, a changed
value, a lost type label or membership, and removes a stray edge or the
extra copy of one. It never touches a property you added, a label or
relationship type the spec does not have, or another dataset's nodes. See
[Repairing Neo4j](../user-guide/store.md#repairing-neo4j).

```bash
ddigraph repair survey --dry-run   # count what differs, and write nothing
ddigraph repair survey             # write it back, and move the marker to HEAD
```

In Python, `Neo4jLens.repair` does the same, and `Neo4jLens.bucket_hashes`
gives the hashes it compares with the store's. It raises `ValueError` if a
node's key falls in no bucket, since no store holds such a key; a repair
removes that node.

```python
from ddigraph.store import Store

result = lens.repair(Store("ddigraph-store"), "survey", dry_run=True)
print(result.buckets, result.added, result.changed, result.removed)
print(lens.bucket_hashes("survey") == Store("ddigraph-store").buckets("survey"))
```

## Troubleshooting

### Connection Issues

```python
# Test connection
from neo4j import GraphDatabase

driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "password"))
driver.verify_connectivity()
```

### Memory Issues

For very large files, reduce the chunk size:

```bash
export DDIGRAPH_CHUNK_SIZE=100
```

### A Second Dataset Fails With `ConstraintError`

The database still has the 0.5 schema. See
[Upgrading a 0.5 Database](#upgrading-a-05-database).

### Transaction Timeouts

A chunk that takes too long hits the server's `db.transaction.timeout`. Lower the chunk size, or
raise the timeout in the server's configuration. `--transaction-timeout`
(`DDIGRAPH_TRANSACTION_TIMEOUT`) sets the timeout of each `ddigraph bootstrap` statement only.

## See Also

- [Node Identity](../user-guide/identity.md) - Keys, versions, stubs and conflicts
- [Adapter Architecture](../user-guide/adapter.md) - How adapters work
- [Performance Tuning](../advanced/tuning.md) - Optimization strategies
- [CLI Reference](../reference/cli.md) - Command-line options
