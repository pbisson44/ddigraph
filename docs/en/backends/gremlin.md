---
description: >-
  Write DDI metadata to Gremlin databases such as JanusGraph, Amazon Neptune and Azure Cosmos DB.
---

# Gremlin Backend

ddigraph writes to any graph database that speaks Gremlin, the query
language of Apache TinkerPop.

!!! info "New in 0.5.1"
    This converter ships in `ddigraph.backends` from 0.5.1. Before that it
    was a demo script outside the package.

!!! info "Changed in 0.6.0"
    `write_gremlin` keys each vertex by its `key` property. Look one up
    with `g.V().has("key", key)`. Each node also gets an `IN_DATASET` edge
    to the Dataset vertex. Vertices that 0.5 wrote do not match the new
    keys, so reload into an empty graph. See
    [Upgrading to 0.6](../project/upgrading.md#python).

## Supported Databases

| Database | Connection | Use Case |
| -------- | ---------- | -------- |
| **Apache TinkerGraph** | In-memory, via Gremlin Server | Local testing, development |
| **JanusGraph** | WebSocket | Production, distributed |
| **Amazon Neptune** | WebSocket | AWS cloud, managed service |
| **Azure Cosmos DB** | WebSocket | Azure cloud, Gremlin API |

## Dependencies

gremlinpython is an optional extra:

```bash
pip install "ddigraph[gremlin]"
```

To try it locally, run the official server image:

```bash
docker run --rm -p 8182:8182 tinkerpop/gremlin-server:3.8.2
```

## Loading DDI

`write_gremlin` takes a traversal source and a file. It returns how many
vertices and edges it wrote.

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal

from ddigraph.backends.gremlin import write_gremlin

connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)

result = write_gremlin(g, "survey.xml")
print(result.nodes, "vertices,", result.relationships, "edges,", result.memberships, "memberships")

connection.close()
```

The file can be DDI XML of any flavor, or an RDF export such as
`survey.ttl`. You can also pass chunks you already have from
`ddigraph.iter_graph()`.

## What Gets Written

- **Every vertex has a `key`.** It is the node's key, 32 hex characters,
  the same in every backend. Find a vertex by it:
  `g.V().has("key", "e17630d934098041870a02c603a884e6")`. The vertex label
  is the node's type, such as `QuestionItem`, and `identity` holds its
  identity as text, such as `urn:ddi:test.org:q1:1.0`.
- **Each node joins its dataset.** The Dataset vertex stands for the file.
  Every other vertex has an `IN_DATASET` edge to it, with the `source`,
  `flavor` and `line` the node came from, as in Neo4j.
- **Loading is safe to repeat.** Each write is an upsert. A vertex is
  created only if no vertex has its key. An edge is created only if no edge
  of the same type, with the same `ordinal`, joins the same two vertices.
  Load a file twice and nothing changes.
- **Edges carry `ordinal` and `resolution`.** `ordinal` is the edge's place
  in an ordered list, and is set only on an ordered edge. `resolution` says
  how a reference found its end, such as `exact`.
- **A stub has an `unresolved_reason`.** A stub stands in for a reference
  the file does not resolve. When a later load brings the real node, it
  fills the stub in place and drops the reason. The vertex keeps the label
  it was created with, because a TinkerPop vertex cannot change its label.
- **`label` is renamed** to `ddi_label`. Some databases treat that name as
  the element's own label, and Cosmos DB rejects it outright.
- **A text property `p` is two properties:** `p`, the string, and `p_lang`,
  its language, when it has one. So `label` is `ddi_label` and
  `ddi_label_lang`.
- **Lists become strings**, joined with `|`. Databases differ too much in
  how they store lists to rely on them.

Vertices that ddigraph 0.5 wrote have no `key`, so they do not match.
Load into an empty graph.

## Options

| Option | Default | Description |
| -------- | --------- | ------------- |
| `batch_size` | `50` | Vertices or edges per request |
| `cardinality` | `"single"` | Replace a value on reload. Pass `None` if your database only supports list properties |
| `flavor` | detected | Force a DDI flavor |
| `dataset_id` | file stem | The dataset the nodes join, for every flavor |
| `dataset_name` | none | A readable name for the Dataset vertex |
| `huge_tree` | `False` | Lift the XML size limits, for files you trust. See [Very large XML files](../reference/configuration.md#very-large-xml-files) |

The result counts `nodes`, `relationships` and `memberships`, the
`IN_DATASET` edges. It also has a `skipped` count: edges that could not be
written because an end vertex was missing. It should be zero. If it is
not, the log names how many.

## Speed

Each request costs a round trip to the server, so writes go in batches. On
a large graph, index `key` first: every upsert looks a vertex up by it. How
to add an index depends on the database. JanusGraph uses its management
API. Neptune indexes every property already.

## Removing a Dataset

ddigraph has no function that removes a dataset from Gremlin, so you write
the traversal yourself. Take care: a vertex can belong to more than one
dataset. A DDI-L or DDI-CDI node with a URN has the same key in every file
that holds it. So two datasets that hold it share **one** vertex, with an
`IN_DATASET` edge to each Dataset vertex. A Codebook node's key includes
its dataset ID, so it is never shared.

So do not drop every member. Drop the members that have no `IN_DATASET`
edge to another dataset, then the Dataset vertex. A shared vertex loses
only its edge to the dropped dataset. With `g` from
[Loading DDI](#loading-ddi):

```python
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


drop_dataset(g, "survey")
```

A plain `in_("IN_DATASET").drop()` would also delete the vertices that
other datasets hold. Never clear a shared graph with `g.V().drop()`.
Section 6 of [Module 22](../curriculum/module-22-gremlin.md) in the
training curriculum runs this step by step.

## Gremlin Queries

### Basic Traversals

```groovy
// Count vertices by label
g.V().groupCount().by(label)

// Find all QuestionItems
g.V().hasLabel('QuestionItem').valueMap(true)

// Get one node by its key
g.V().has('key', 'e17630d934098041870a02c603a884e6').valueMap(true)

// Or by its DDI URN
g.V().has('QuestionItem', 'urn', 'urn:ddi:test.org:q1:1.0').valueMap(true)

// The nodes of one dataset, by type
g.V().has('Dataset', 'dataset_id', 'survey').in('IN_DATASET').groupCount().by(label)
```

### Relationship Traversals

```groovy
// From Instrument to all constructs
g.V().hasLabel('Instrument').out('HAS_CONSTRUCT').valueMap(true)

// Questions with their code lists
g.V().hasLabel('QuestionItem')
    .as('q')
    .out('USES_CODELIST')
    .as('cl')
    .select('q', 'cl')
    .by(valueMap('ddi_label', 'question_text'))
    .by(valueMap('ddi_label'))

// Categories in a code list, in code order. In DDI 3.2 and 3.3 the list
// CONTAINS codes, and each code HAS_CATEGORY its category.
g.V().has('CodeList', 'urn', 'urn:ddi:example.nso:cl-yesno:1')
    .outE('CONTAINS')
    .order().by('ordinal')
    .inV()
    .out('HAS_CATEGORY')
    .values('ddi_label')
```

### Path Queries

```groovy
// Full path from Instrument to Questions
g.V().hasLabel('Instrument')
    .repeat(out('HAS_CONSTRUCT'))
    .until(hasLabel('QuestionConstruct'))
    .out('REFERENCES_QUESTION')
    .path()
    .by('ddi_id')

// Conditional branches
g.V().hasLabel('IfThenElse')
    .project('then', 'else')
    .by(out('THEN').values('ddi_id').fold())
    .by(out('ELSE').values('ddi_id').fold())
```

## Database-Specific Configuration

### JanusGraph

```python
from gremlin_python.driver.serializer import GraphSONSerializersV3d0

connection = DriverRemoteConnection(
    "ws://localhost:8182/gremlin", "g", message_serializer=GraphSONSerializersV3d0()
)
```

### Amazon Neptune

```python
connection = DriverRemoteConnection(
    "wss://your-cluster.region.neptune.amazonaws.com:8182/gremlin", "g"
)
```

With IAM authentication on, sign the WebSocket request with SigV4. The
AWS documentation shows how.

### Azure Cosmos DB

```python
from gremlin_python.driver import serializer

connection = DriverRemoteConnection(
    "wss://your-account.gremlin.cosmos.azure.com:443/",
    "g",
    username="/dbs/your-database/colls/your-graph",
    password="your-primary-key",
    message_serializer=serializer.GraphSONSerializersV2d0(),
)
```

## See Also

- [NetworkX](networkx.md) - The same graph, in memory
- [pandas](pandas.md) - The same graph, as three tables
- [Relationship Model](../user-guide/relationships.md) - DDI relationship types
- [Apache TinkerPop Documentation](https://tinkerpop.apache.org/docs/current/)
