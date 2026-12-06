---
description: >-
  Load a DDI file into Neo4j, export it as RDF, or build a NetworkX, pandas or Gremlin graph, in a few commands.
---

# Quick Start

This guide shows you the fastest way to load a DDI file into a graph database.
We'll start with **Neo4j** — the most common setup — then show the other options.

If you haven't installed ddigraph yet, start with [Installation](installation.md).

---

## Step 1 — Pick your database

Pick the database you want to use. If you're not sure, choose Neo4j — it's the most
fully featured option and the easiest to get started with.

=== "Neo4j"

    **What is this?** Neo4j is a graph database that stores data as nodes and relationships.
    It's the recommended choice for most users.

    ```bash
    # Start Neo4j with Docker (one-time setup)
    docker run -d --name neo4j \
        -p 7474:7474 -p 7687:7687 \
        -e NEO4J_AUTH=neo4j/password \
        neo4j:5

    # Tell ddigraph where Neo4j is
    export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
    export DDIGRAPH_NEO4J_USER=neo4j
    export DDIGRAPH_NEO4J_PASSWORD=password

    # Set up the database schema (run once before your first load)
    ddigraph bootstrap

    # Load your DDI file
    ddigraph load survey.xml --dataset-id my-survey
    ```

    After this runs, your DDI metadata is in Neo4j as a graph.
    Open `http://localhost:7474` in your browser to explore it visually.

    **What does `bootstrap` do?**
    It creates one uniqueness constraint on the node `key` and a set of range indexes.
    The same schema serves Codebook, DDI-L and DDI-CDI files.
    It's safe to run more than once — if the schema already exists, nothing changes.
    A database that ddigraph 0.5 loaded needs `--drop-legacy` first: see
    [Upgrading to 0.6](../project/upgrading.md).

=== "RDF/SPARQL"

    **What is this?** RDF (Resource Description Framework) is a format for representing
    data as linked triples. Use this if you work with semantic web tools or triplestores
    like Virtuoso, GraphDB, or Stardog.

    ```python
    import ddigraph

    # One call. The vocabulary, the SKOS mapping and the IRIs are all
    # handled for you; see the RDF backend guide for what comes out.
    result = ddigraph.export("survey.xml", "output.ttl", format="turtle")
    print(result.triples, "triples")
    ```

=== "NetworkX"

    **What is this?** NetworkX is a Python library for analyzing graphs in memory —
    no separate database required. Use this for quick local analysis or prototyping.

    ```python
    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("survey.xml")
    print(f"Loaded {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    ```

=== "pandas"

    **What is this?** pandas holds the graph as tables: one row per node, one per
    relationship, and one per node in each dataset that holds it. Use this when the next
    step is a spreadsheet or a report.

    ```python
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes("survey.xml")
    # node_labels is a list of type labels, so explode it before counting
    print(frames.nodes["node_labels"].explode().value_counts())
    ```

=== "Gremlin"

    **What is this?** Gremlin is a graph query language supported by databases like
    JanusGraph, Amazon Neptune, and Azure Cosmos DB.

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)

    result = write_gremlin(g, "survey.xml")  # safe to run twice
    print(result.nodes, "vertices,", result.relationships, "edges")

    connection.close()
    ```

---

## Step 2 — Check the format (optional)

ddigraph automatically detects whether your file is DDI Codebook, DDI Lifecycle, or DDI-CDI.
You can check manually with:

```python
from ddigraph import detect_ddi_format

format_type = detect_ddi_format("survey.xml")
print(format_type)  # "codebook", "lifecycle", or "cdi"
```

**What do these formats mean?**

| Format | Root XML element | Use when |
|---|---|---|
| `codebook` | `<codeBook>` or `<codebook>` | Traditional survey archives |
| `lifecycle` | `<FragmentInstance>` | Questionnaire design tools (DDI-L 3.1 / 3.2 / 3.3) |
| `cdi` | DDI-CDI namespace | Cross-domain integration projects |

If you're not sure which format you have, run `detect_ddi_format` and it will tell you.

The format is only the first question. To see what is actually inside,
preview it. This needs no database:

<!-- runnable -->

```bash
ddigraph preview survey.xml
```

It prints a count for each node type and each relationship, so you know
what a load would produce before you run one. `--format html -o
preview.html` writes the same summary as a page you can open in a
browser. See the [CLI reference](../reference/cli.md#previewing-a-file)
for the other formats.

---

## Step 3 — Load from Python

The Python API mirrors the CLI. One call loads a file. It detects the
format and writes to your target. Create the schema once first, with
`ddigraph bootstrap` or `ddigraph.bootstrap()`. One schema serves every
format:

```python
import ddigraph

result = ddigraph.load(
    "survey.xml",
    target="neo4j://localhost:7687",
    dataset_id="my-survey",
)
print(result.flavor, result.nodes_written, result.relationships_written)
```

`target` is a Neo4j URL (`bolt://...` or `neo4j://...`). Leave it out
to use the connection from your environment. `dataset_id` defaults to the
file name without its extension. `result` also counts the references the
file holds, how many it resolved, and the elements it dropped because an
earlier one had the same key: see [Node identity](../user-guide/identity.md). There is also an async
form, `ddigraph.aload(...)`, with the same arguments. For the other
backends (RDF, Gremlin, NetworkX, pandas), see the tabs in Step 1 and the
[Backends](../backends/neo4j.md) pages.

Check a file's format without loading it:

```python
import ddigraph

print(ddigraph.detect("survey.xml"))  # 'codebook', 'lifecycle', or 'cdi'
```

### More control (advanced)

To drive a load yourself, stream the file as the graph IR with
`ddigraph.ir.parse`. Then write it with the Neo4j lens,
`ddigraph.lens.neo4j.Neo4jLens`. That is what `ddigraph.load` does for
every format:

```python
from neo4j import GraphDatabase

from ddigraph import ir
from ddigraph.config import Settings
from ddigraph.graph.bootstrap import bootstrap_schema
from ddigraph.lens.neo4j import Neo4jLens

settings = Settings()
driver = GraphDatabase.driver(
    settings.neo4j_uri,
    auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
)

with driver:
    # Set up the schema (safe to run every time)
    bootstrap_schema(driver, database=settings.neo4j_database)

    # Stream the file as the graph IR; the format is detected
    chunks = ir.parse("survey.xml", dataset_id="my-survey", chunk_size=settings.chunk_size)

    # Write it through the Neo4j lens, as ddigraph.load does
    lens = Neo4jLens(driver, database=settings.neo4j_database)
    result = lens.write(chunks, dataset_id="my-survey")

print(f"Loaded: {result}")
```

---

## Step 4 — Explore your data

Now that your data is loaded, run some queries to see what's there.

### In Neo4j Browser (`http://localhost:7474`)

Run these one at a time. Each is a separate query.

Count all nodes by type:

```cypher
MATCH (n)
RETURN labels(n) AS type, count(n) AS count
ORDER BY count DESC
```

List the variables in a Codebook dataset:

```cypher
MATCH (d:Dataset {dataset_id: 'my-survey'})<-[:IN_DATASET]-(v:Variable)
RETURN v.ddi_id, v.name, v.label
```

Questions with their answer lists (DDI-L):

```cypher
MATCH (q:QuestionItem)-[:USES_CODELIST]->(cl:CodeList)
RETURN q.name, q.question_text, cl.label
```

### In Python (NetworkX)

This needs the extra: `pip install "ddigraph[networkx]"`.

The path walk needs a DDI-L file. Codebook and CDI graphs have no
`Instrument` node, so the script skips it for them. The GraphML export
works for every file.

<!-- runnable -->

```python
import networkx as nx

from ddigraph.backends import flatten
from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

# Node ids are keys, so look nodes up by their type labels
instrument = next((n for n, d in G.nodes(data=True) if "Instrument" in d["node_labels"]), None)
question = next((n for n, d in G.nodes(data=True) if "QuestionItem" in d["node_labels"]), None)

if instrument is not None and question is not None:
    # Every path from the instrument down to the question
    for path in nx.all_simple_paths(G, source=instrument, target=question, cutoff=5):
        print(" -> ".join(G.nodes[n]["node_labels"][0] for n in path))

# Export for visualization. GraphML stores only plain values,
# so join lists with "|" and leave out the provenance records.
H = nx.MultiDiGraph()
records = ("memberships", "provenance")
for node, data in G.nodes(data=True):
    H.add_node(node, **{k: flatten(v) for k, v in data.items() if k not in records})
for start, end, (rel_type, _ordinal), data in G.edges(keys=True, data=True):
    H.add_edge(start, end, type=rel_type, **data)
nx.write_graphml(H, "ddi_graph.graphml")
```

---

## What's next?

- **[Your First Queries](first-queries.md)** — step-by-step guide to exploring your data
- **[Relationship Model](../user-guide/relationships.md)** — all node and relationship types
- **[Performance Tuning](../advanced/tuning.md)** — optimize for large files
- **[CLI Reference](../reference/cli.md)** — all available commands
