# FAQ

Frequently asked questions about ddigraph.

---

## What DDI formats are supported?

ddigraph supports three DDI formats:

| Format | DDI Version | Root Element | Use Case |
| --- | --- | --- | --- |
| **DDI Codebook** | 2.5 / 2.6 | `<codeBook>` | Survey archives, data catalogs, variable-level metadata |
| **DDI Lifecycle** | 3.1 / 3.2 / 3.3 | `<FragmentInstance>` | Questionnaire flows, CAPI/CAWI instruments, complex study designs |
| **DDI-CDI** | 1.0 | `<Wrapper>` | Cross-domain integration, variable harmonisation, concept mapping |

The CLI auto-detects the format by inspecting the XML root element and namespace. You can also
force a specific format with `--format codebook`, `--format lifecycle` or `--format cdi`.

```bash
# Auto-detect (default)
ddigraph load survey.xml --dataset-id demo

# Explicit format
ddigraph load survey.xml --format codebook --dataset-id demo
ddigraph load questionnaire.xml --format lifecycle
```

---

## Do I need Neo4j to use ddigraph?

No. Neo4j is the default and most fully supported backend, but every backend reads the
same graph IR. Every backend but Gremlin writes it through a lens; Gremlin has a
writer. You can load DDI data into:

- **Neo4j** -- full support with Bolt driver, schema bootstrap, UNWIND batching
- **PostgreSQL / DuckDB** -- plain SQL tables, via `ddigraph.lens.sql.SQLLens` and the `postgres` or `duckdb` extra
- **RDF / SPARQL** -- via rdflib, with export to Turtle, N-Triples, RDF/XML, JSON-LD
- **Oxigraph** -- an RDF store with SPARQL built in, via `ddigraph.lens.oxigraph` and the `oxigraph` extra
- **Gremlin** -- compatible with JanusGraph, Amazon Neptune, Azure Cosmos DB
- **NetworkX** -- in-memory graph for local analysis, no external services needed
- **pandas** -- DataFrames for tabular analysis and Excel/CSV export
- **Memory** -- `ddigraph.lens.memory.MemoryLens`, the reference lens, with no extra

!!! tip "Quick start without a database"
    For exploration and prototyping, the NetworkX backend requires no external services:

    <!-- runnable -->

    ```python
    import networkx as nx
    from ddigraph import iter_graph

    G = nx.MultiDiGraph()
    for chunk in iter_graph("survey.xml"):
        for node in chunk.nodes:
            G.add_node(node.key, label=node.label)
        for rel in chunk.relationships:
            G.add_edge(rel.start, rel.end, type=rel.type)
    print(f"Loaded {G.number_of_nodes()} nodes")
    ```

    `ddigraph.backends.networkx.to_networkx("survey.xml")` does the same, with every
    property and the dataset memberships.

See [Backends](../backends/neo4j.md) for detailed setup guides for each backend.

---

## How do I handle large files?

ddigraph is designed for large files. The streaming `iterparse`-based parser processes XML
incrementally, so memory use stays far below the size of the file.

Key strategies for large files:

1. **Tune batch size**: Increase `--chunk-size` to reduce transaction overhead for large files.
   Start with 500-1000 for files with 10,000+ elements.

    ```bash
    ddigraph load large_survey.xml --dataset-id demo --chunk-size 1000
    ```

2. **Preview first**: `ddigraph preview` and `ddigraph load --dry-run` read the whole file
   and count what a load would write, with no database writes.

    ```bash
    ddigraph load large_survey.xml --dataset-id demo --dry-run
    ```

3. **Mind the server's timeout**: Each chunk is one transaction, and a load uses the server's
   `db.transaction.timeout`. If a large chunk times out, lower `--chunk-size` or raise the
   server setting. `DDIGRAPH_TRANSACTION_TIMEOUT` applies to `ddigraph bootstrap` only.

See [Performance Tuning](../advanced/tuning.md) for detailed recommendations.

---

## Why is ingestion slow?

Common causes of slow ingestion and their solutions:

**1. Missing indexes or constraints**

Always run schema bootstrap before loading data:

```bash
ddigraph bootstrap
```

Without indexes, Neo4j performs full scans for every MERGE operation.

**2. Batch size too small**

The default `chunk_size` of 200 is conservative. For large files, increase it:

```bash
ddigraph load file.xml --dataset-id demo --chunk-size 1000
```

**3. Network latency to Neo4j**

For cloud instances (Neo4j Aura, remote clusters), network round-trips dominate. Use larger
chunks. The Neo4j driver retries a chunk's transaction on transient errors by itself:

```bash
ddigraph load file.xml --dataset-id demo --chunk-size 500
```

**4. Neo4j server resources**

Check that the Neo4j instance has sufficient memory and CPU. The Neo4j browser
(`http://localhost:7474`) shows active queries and resource usage.

!!! note "Many stubs"
    A DDI-L file whose references name versions it does not declare gets a stub for each one.
    `--resolve latest-declared` reaches the highest declared version instead, which can
    remove most of them. See [Node identity](../user-guide/identity.md#references-and-versions).

---

## How do I connect to Neo4j Aura (cloud)?

Neo4j Aura uses encrypted connections. Use the `neo4j+s://` URI scheme, which enables TLS
automatically:

```bash
export DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=your-aura-password
```

Then run commands as usual:

```bash
ddigraph bootstrap
ddigraph load survey.xml --dataset-id demo
```

!!! tip "Aura tuning"
    Cloud instances have higher network latency. Consider these settings:

    ```bash
    export DDIGRAPH_CONNECTION_TIMEOUT=10
    export DDIGRAPH_CHUNK_SIZE=200
    ```

Do **not** pass `--encrypted` or `--trusted-certificates` with the `neo4j+s://` scheme. The
scheme already sets TLS, and the Neo4j driver refuses those options with it, so ddigraph drops
them and logs a warning. See [TLS Configuration Examples](../reference/cli.md#tls-configuration-examples).

---

## Can I use ddigraph without async?

Yes. `ddigraph.load` and `ddigraph.bootstrap` are synchronous, so you need no event loop.
`ddigraph.aload` and `ddigraph.abootstrap` run the same calls in a worker thread, for code
that is already async:

```python
import ddigraph

result = ddigraph.load("survey.xml", target="bolt://localhost:7687", dataset_id="demo")
print(result.nodes_written, "nodes,", result.relationships_written, "relationships")
```

The CLI runs the same synchronous load, so a command needs no event loop either.

---

## How do I add a custom graph backend?

Write a function that reads the chunk stream from `ddigraph.backends.graph_chunks()`.
The shipped Gremlin, NetworkX and pandas backends work this way. The stream works for
every DDI flavor and for RDF input:

<!-- runnable -->

```python
from ddigraph.backends import graph_chunks


def write_mybackend(backend, source):
    for chunk in graph_chunks(source):
        for node in chunk.nodes:
            backend.create(node.label, node.key, node.properties)
        # An edge comes after both of its ends, so it can be written at once.
        for rel in chunk.relationships:
            backend.link(rel.type, rel.start, rel.end, rel.properties)


class CountingBackend:
    """Stands in for your database client: it only counts the calls."""

    nodes = edges = 0

    def create(self, label, key, properties):
        self.nodes += 1

    def link(self, rel_type, start, end, properties):
        self.edges += 1


backend = CountingBackend()
write_mybackend(backend, "survey.xml")
print(backend.nodes, "nodes,", backend.edges, "edges")
```

Each node is a `Node` and each edge a `Relationship`, from `ddigraph.ir.model`, so read
their fields as attributes, not keys. `node.key` names the node, and an edge's `start` and
`end` are node keys. [Adding New Graph Backends](contributing.md#adding-new-graph-backends)
shows the full pattern, with the optional extra and the docs page a new backend needs.

A lens is the fuller hook: a class that can also purge a dataset and read the graph back,
as the shipped Neo4j, SQL, RDF, Oxigraph, NetworkX, pandas and memory lenses do.
[Writing Your Own Adapter](../user-guide/adapter.md#writing-your-own-adapter)
shows how to write one.

---

## What Python versions are supported?

ddigraph supports **Python 3.12-3.15**. This is specified
in `pyproject.toml`:

```toml
requires-python = ">=3.12,<3.16"
```

Python 3.12 or later is required for:

- Modern `type` statement syntax and `type` aliases
- `collections.abc` improvements used in protocol definitions
- Performance improvements in `asyncio`

---

## How do I migrate from neo4ddi to ddigraph?

The package was renamed from `neo4ddi` to `ddigraph` to reflect multi-backend support.

### Step 1: Update the package

```bash
pip uninstall neo4ddi
pip install ddigraph
```

### Step 2: Update imports

```python
# Before
from neo4ddi.config import Settings

# After
from ddigraph.config import Settings
```

To load a file from Python, call `ddigraph.load()`. It reads every flavor. If you
also move from ddigraph 0.5 to 0.6, see [Upgrading to 0.6](upgrading.md).

### Step 3: Update environment variables

The `NEO4DDI_` prefix was removed in 0.4.0 and is ignored; rename every variable:

```bash
# Before
export NEO4DDI_NEO4J_URI=bolt://localhost:7687

# After
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
```

### Step 4: Update CLI usage

The CLI command changed from `neo4ddi` to `ddigraph`:

```bash
# Before
neo4ddi load survey.xml --dataset-id demo

# After
ddigraph load survey.xml --dataset-id demo
```

!!! info "Bare `NEO4J_` names"
    The bare `NEO4J_URI`, `NEO4J_USER` (or `NEO4J_USERNAME`), `NEO4J_PASSWORD` and
    `NEO4J_DATABASE` variables still work. The `DDIGRAPH_` name wins when both are set. A
    leftover `NEO4DDI_` variable is ignored. The CLI and `ddigraph.load()` fall back to the
    defaults with no visible warning. A `Settings()` you build in your own script does warn:
    it emits a `DeprecationWarning`.

---

## Troubleshooting: Connection Errors

### "ServiceUnavailable: Unable to retrieve routing information"

This usually means ddigraph cannot reach the Neo4j server.

1. **Check that Neo4j is running**:

    ```bash
    # Docker
    docker ps | grep neo4j

    # Or try connecting directly
    curl -s http://localhost:7474
    ```

2. **Verify the URI**: Make sure `DDIGRAPH_NEO4J_URI` uses the correct protocol and port:
   `bolt://localhost:7687` for a local server, or `neo4j+s://xxxx.databases.neo4j.io` for
   Aura.

3. **Check credentials**: Verify username and password are correct.

4. **Firewall/network**: Ensure port 7687 (Bolt) is open and accessible.

### "AuthError: The client is unauthorized"

The username or password is incorrect. Double-check:

```bash
echo $DDIGRAPH_NEO4J_USER
echo $DDIGRAPH_NEO4J_PASSWORD
```

### "ClientError: database not found"

The specified database does not exist. Check `DDIGRAPH_NEO4J_DATABASE` (default: `neo4j`).
Neo4j Community Edition serves one user database: `neo4j`, unless
`initial.dbms.default_database` names another, as after a
[blue/green switch](../advanced/bulk-import.md#a-bluegreen-switch).

---

## Troubleshooting: Memory Errors

### "MemoryError" or process killed during parsing

ddigraph uses streaming XML parsing (`iterparse`), which should keep memory usage bounded. If
you still hit memory limits:

1. **Reduce batch size**:

    ```bash
    ddigraph load file.xml --dataset-id demo --chunk-size 50
    ```

2. **Check for non-streaming parsing**: If you are using a custom lens, make sure you are not
   accumulating all nodes in memory. Process and discard chunks one at a time.

3. **Know what the frontends keep**: They need a small record per node, such as its key,
   and every reference, to find conflicts and resolve references once the whole file is
   read. Each sort keeps 16 MB or half of `--memory-limit` (default 256 MB) in memory,
   whichever is less, and writes the rest to disk. The limit covers the sorts, not the
   whole process.
   A large file needs temporary disk space instead: about 1 KB per element. See
   [Large files](../advanced/bulk-import.md#large-files).

---

## How is ddigraph different from other DDI tools?

ddigraph is specifically designed for **graph-based** representations of DDI metadata. Here is
how it compares to other approaches:

| Aspect | ddigraph | Colectica | NESSTAR | Custom scripts |
| --- | --- | --- | --- | --- |
| **Output** | Knowledge graph (Neo4j, RDF, etc.) | Relational database | Proprietary format | Varies |
| **DDI formats** | Codebook + Lifecycle + CDI | Lifecycle | Codebook | Usually one |
| **Graph backends** | 5 (Neo4j, RDF, Gremlin, NetworkX, pandas) | N/A | N/A | Usually one |
| **Streaming** | Yes (bounded memory) | Yes | Varies | Usually no |
| **Open source** | Yes (MIT) | No (commercial) | No (discontinued) | Varies |
| **Extensible** | Chunk stream and lens protocol | Plugin API | No | By definition |

Key differentiators:

- **Graph-native**: ddigraph preserves the inherent graph structure of DDI metadata (variables
  linked to questions linked to concepts linked to code lists), making traversals and path
  queries natural.
- **Multi-backend**: Every backend reads the same graph IR from `ddigraph.ir.parse()`, so
  Neo4j, RDF, NetworkX, pandas and Gremlin get the same graph. All but Gremlin write it
  through a lens, which can also read it back.
- **One identity per node**: A node is its DDI URN, or an ID scoped to its dataset, so the
  same file always gives the same keys. See [Node identity](../user-guide/identity.md).
- **Streaming architecture**: The parser streams the XML, so it suits large national survey
  archives.
- **Production-ready**: Driver retries, structured logging, dry runs and strict parsing
  support automated pipelines and CI/CD workflows.

---

## My queries return nothing after upgrading to 0.6

ddigraph 0.6 changed the graph. Nodes are keyed by `key` and named by `identity`, and the
0.5 identity properties are gone. A database that 0.5 loaded keeps the old shape, and its
schema makes a second dataset's load fail with `ConstraintError`. Follow
[Upgrading to 0.6](upgrading.md): it migrates the database, keeps the properties you added,
and lists each renamed name with the one to use instead.

---

Still have questions? Open an issue on [GitHub](https://github.com/pbisson44/ddigraph/issues).
