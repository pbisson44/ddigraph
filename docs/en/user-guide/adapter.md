# Custom Adapters

!!! note "Who is this page for?"
    This page is for developers who want to send ddigraph data to a database or
    tool that is not built in. **If you use Neo4j, RDF/SPARQL, Gremlin, NetworkX or
    pandas, you can skip this page.** Those adapters already exist and work out
    of the box.

## How Adapters Work

ddigraph splits its work into two steps. First it **reads** DDI data from XML,
as a stream of chunks: the graph IR. Then it **writes** that stream to a
database. An **adapter** is the bridge between the two steps. In ddigraph it
is called a **lens**: it writes the stream to the storage you choose, and can
read it back.

So you can swap out the storage part (Neo4j, NetworkX, your own database) without
changing how the DDI data is read. Every flavor gives the same kind of stream.
The lens decides where it goes.

```mermaid
flowchart LR
    subgraph Parsing
        P[ddigraph.ir.parse]
    end
    subgraph Stream
        G[GraphChunk stream]
    end
    subgraph Lenses
        N[Neo4jLens]
        X[NetworkXLens]
        C[Your lens]
    end
    subgraph Backends
        Neo[(Neo4j)]
        NX[(NetworkX)]
        Other[(Other)]
    end
    P --> G
    G --> N --> Neo
    G --> X --> NX
    G --> C --> Other
```

## The Lens Interface

To write a custom adapter, write a **lens**: a class that writes the graph to
your storage and can read it back. A lens has four methods: `ddl()`,
`write()`, `purge()` and `read()`. Every DDI flavor reaches it the same way,
as a stream of `GraphChunk` values from `ddigraph.iter_graph()` or
`ddigraph.ir.parse()`.

In Python, this kind of interface is called a `Protocol`. Think of it as a job
description: a lens must have those four methods. Your class does not need to
inherit from anything. It just needs the methods with the right signatures.
The protocol is `ddigraph.lens.Lens`:

```python
from collections.abc import Iterable, Iterator
from typing import Protocol

from ddigraph.ir.model import GraphChunk
from ddigraph.lens import WriteResult


class Lens(Protocol):
    def ddl(self) -> list[str]:
        """Return the statements that prepare the backend, such as constraints."""
        ...

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Write a stream, adding each node to the dataset."""
        ...

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds."""
        ...

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read the stored graph back as an IR stream."""
        ...
```

## Default: Neo4j Adapter

ddigraph uses the built-in Neo4j lens, `ddigraph.lens.neo4j.Neo4jLens`,
automatically. `ddigraph.load()` and `ddigraph load` write through it. You
never set it up by hand:

```python
import ddigraph

# The Neo4j lens is created automatically
ddigraph.load("ddi.xml", target="bolt://localhost:7687", dataset_id="ds123")
```

## Writing Your Own Adapter

Do you want a database that is not built in? Write a class with the four lens
methods. Then pass it a stream:

```python
import ddigraph
from ddigraph.lens import WriteResult


class MyLens:
    def __init__(self, backend):
        self.backend = backend

    def ddl(self):
        return []  # statements that prepare the backend, if it needs any

    def write(self, chunks, *, dataset_id, dry_run=False):
        result = WriteResult(dry_run=dry_run)
        for chunk in chunks:
            for node in chunk.nodes:
                if not dry_run:
                    self.backend.create_node(node.key, node.label, node.properties, dataset_id)
                result.nodes += 1
            # Both ends of a relationship come before it in the stream
            for rel in chunk.relationships:
                if not dry_run:
                    self.backend.create_relationship(rel.type, rel.start, rel.end, rel.properties)
                result.relationships += 1
        return result

    def purge(self, dataset_id):
        return self.backend.delete_by_dataset(dataset_id)

    def read(self, *, dataset_id=None):
        raise NotImplementedError("needed only to read the graph back")


lens = MyLens(my_backend)
chunks = ddigraph.iter_graph("ddi.xml", dataset_id="ds123")
print(lens.write(chunks, dataset_id="ds123"))
```

Your lens receives `GraphChunk` values. Each holds a list of `nodes` and a
list of `relationships`. A node is a `Node`, so you read its fields as
attributes, not keys:

- `node.key` is its key: 32 hex characters, unique in the graph.
- `node.label` is the node label, such as `Variable`.
- `node.identity` is what the key comes from, such as
  `Scoped(dataset='ds123', local_id='v1')`. `ddigraph.urn.text(node.identity)`
  gives it as a URN.
- `node.properties` holds its fields. A text field is a `Text`, with a
  `value` and a `lang`.
- `node.provenance` says where it came from: `source`, `flavor` and `line`.
- `node.unresolved` is `None` for a real node. For a stub, it holds the
  reason the reference could not be resolved.

A relationship is a `Relationship` with `type`, `start`, `end`, `ordinal`,
`resolution` and `properties`. Its `start` and `end` are node keys, and both
ends come before it in the stream. You do not need any DDI-specific
knowledge. [Node identity](identity.md) explains keys and stubs.

A lens should follow the rules the shipped ones share. They are written in
`ddigraph.lens.memory`, the reference lens:

- **Merge on the key.** Writing a node whose key is stored updates it.
- **A stub never changes a stored node.** A real node fills a stub in place.
- **Keep what you do not own.** A reload sets the properties the spec owns
  for the label, and never touches a property a user added.
- **Record membership.** Each node joins the dataset written, and keeps its
  provenance there. `purge()` deletes only the nodes no other dataset holds.
- **Check first.** `ddigraph.lens.memory.check_node()` and
  `check_relationship()` refuse a label, type, property or value the spec
  does not have.

## Example: NetworkX Adapter

The NetworkX lens ships with ddigraph, as `ddigraph.lens.networkx.NetworkXLens`.
It writes the graph to a NetworkX `MultiDiGraph` for local analysis without a
database:

```python
import networkx as nx

from ddigraph import iter_graph, urn
from ddigraph.lens.networkx import NetworkXLens

lens = NetworkXLens()
lens.write(iter_graph("ddi.xml", dataset_id="ds123"), dataset_id="ds123")

# Analyze with NetworkX
print(f"Nodes: {lens.graph.number_of_nodes()}")
print(f"Edges: {lens.graph.number_of_edges()}")

# Find what a variable leads to. A node id is its key, which
# ddigraph.urn computes from the identity.
v1 = urn.key(urn.Scoped("ds123", "v1"))
print(sorted(lens.graph.nodes[n]["node_labels"][0] for n in nx.descendants(lens.graph, v1)))
```

## FragmentInstance Files

DDI-L FragmentInstance files take the same path as every other flavor.
`ddigraph.ir.parse()` reads them, and a lens writes them. There is no separate
loader or writer:

```python
import ddigraph

result = ddigraph.load("questionnaire.xml", target="bolt://localhost:7687")
```

The Neo4j lens handles:

- One write transaction per chunk, which the Neo4j driver retries on
  transient errors
- Nodes merged on their key, and relationships on their ends, type and ordinal
- Entry point marking, with a `HAS_ENTRY_POINT` edge from the Dataset node

### Extending FragmentInstance Writing

To change how DDI-L is stored, write your own lens, as in
[Writing Your Own Adapter](#writing-your-own-adapter). Or read the stream
yourself:

```python
from ddigraph import iter_graph

for chunk in iter_graph("questionnaire.xml"):
    for node in chunk.nodes:
        custom_backend.store(node.key, node.label, node.properties)
    for rel in chunk.relationships:
        custom_backend.link(rel.start, rel.type, rel.end)
```

## Other Adapter Targets

The adapter pattern supports various backends:

| Target | Use Case |
| -------- | ---------- |  
| **Gremlin** | JanusGraph, Amazon Neptune, Azure Cosmos DB |
| **RDF/SPARQL** | Semantic web triplestores |
| **Pandas** | DataFrame-based analysis |
| **JSON/CSV** | File-based export |
| **GraphQL** | API-based graph services |

### Gremlin Example Sketch

```python
from gremlin_python.process.graph_traversal import __

from ddigraph import iter_graph
from ddigraph.ir.model import Text


def write_sketch(g, path):
    for chunk in iter_graph(path):
        for node in chunk.nodes:
            vertex = g.addV(node.label).property("key", node.key)
            for name, value in node.properties.items():
                if isinstance(value, Text):
                    value = value.value  # this sketch drops the language
                vertex = vertex.property(name, value)
            vertex.iterate()
        for rel in chunk.relationships:
            start = g.V().has("key", rel.start)
            end = __.V().has("key", rel.end)
            start.addE(rel.type).to(end).iterate()
```

The shipped `ddigraph.backends.gremlin` does the same with batched, idempotent
upserts keyed on `key`. It also renames the `label` property, which some
providers reserve, to `ddi_label`, and writes an `IN_DATASET` edge from each
node to its Dataset vertex.

## Best Practices

1. **Batch operations**: Write each chunk in one batch or transaction
2. **Idempotent writes**: Merge nodes on `key`, and relationships on their ends, type and `ordinal`, so a reload changes nothing
3. **Error handling**: Check a chunk before you write it, and retry transient failures
4. **Stubs**: Never let a stub overwrite a node that is already stored
5. **Counts**: Return a `WriteResult` with the nodes, stubs and relationships you wrote

## Schema Integration

An adapter can read the mapping spec. It lists every label, with its
flavor and its properties, and every relationship type:

```python
from ddigraph.mm import load_spec

spec = load_spec()  # every label and relationship type the graph has
for label in spec.labels[:3]:
    print(label.name, label.flavor, [prop.name for prop in label.properties])
print(len(spec.relationships), "relationship types")
```

## Working Examples

ddigraph ships lenses for Neo4j, PostgreSQL and DuckDB, RDF, Oxigraph,
NetworkX, pandas and memory, and a writer for Gremlin. They are the best
reference for a new one, because they all follow
the pattern that
[Adding New Graph Backends](../project/contributing.md#adding-new-graph-backends)
recommends: read the `GraphChunk` stream. The backend modules call
`ddigraph.backends.graph_chunks()`. It wraps `ddigraph.iter_graph()` and the
RDF reader, so it reads DDI XML and RDF files alike, and
`ddigraph.backends.write(lens, chunks)` writes a stream to any lens.

- [`ddigraph/lens/memory.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/memory.py) - the reference lens: the shared rules, checks and write loop
- [`ddigraph/lens/networkx.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/networkx.py) - the shortest: the reference lens over a `MultiDiGraph`
- [`ddigraph/lens/pandas.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/pandas.py) - buffers everything, for a target that needs all rows at once
- [`ddigraph/lens/neo4j.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/neo4j.py) - a database: one transaction per chunk, statements generated from the spec
- [`ddigraph/lens/sql.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/sql.py) - plain tables in PostgreSQL or DuckDB: one transaction per chunk, a column per value type
- [`ddigraph/lens/rdf.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/rdf.py) - a target with its own vocabulary
- [`ddigraph/lens/oxigraph.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/oxigraph.py) - no mapping of its own: the RDF lens's graph, kept in an Oxigraph store
- [`ddigraph/backends/gremlin.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/backends/gremlin.py) - a remote store: batched, idempotent upserts, and no reader

See [Architecture](architecture.md) for end-to-end design, [Node identity](identity.md)
for keys and stubs, and [DDI-L FragmentInstance](fragments.md) for fragment-specific details.
