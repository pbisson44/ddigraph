---
description: >-
  A ten-minute tour of ddigraph: start Neo4j, bootstrap the schema, load a DDI file and run your first Cypher queries.
---

# 10 Minutes to ddigraph

This tutorial covers the basics of **ddigraph** in about ten minutes. By the end, you will have loaded a DDI XML file into a graph database. You will also have run your first queries against it.

## What is DDI?

The [Data Documentation Initiative (DDI)](https://ddialliance.org/) is a global standard. It describes survey data, questionnaires, and statistical metadata (data about the data). DDI files are XML documents. They capture variables, questions, code lists, concepts, and the links among them. That kind of richly connected metadata works well in a graph database.

ddigraph reads DDI XML and turns it into a knowledge graph. It reads all three DDI flavors: Codebook, Lifecycle, and CDI. Neo4j is the main target. You can also export to RDF, or build a NetworkX graph, pandas tables, or a Gremlin graph.

---

## Install ddigraph

```bash
pip install ddigraph
```

!!! tip "Python version"
    ddigraph requires **Python 3.12-3.15**. Verify your version with `python --version`.

The base install is small. It brings lxml, the Neo4j driver, msgspec, blake3, pydantic, pydantic-settings, and orjson. The other backends are optional extras, such as `pip install "ddigraph[rdf]"`. See [Installation](installation.md) for the full list.

---

## Start Neo4j

The fastest way to get a local Neo4j instance is Docker:

```bash
docker run --rm --name neo4j-demo \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  neo4j:5
```

After a few seconds the database is reachable at `bolt://localhost:7687` and the browser UI is available at <http://localhost:7474>.

!!! note "Neo4j Aura"
    If you prefer a managed instance, create a free Neo4j Aura database at <https://neo4j.com/cloud/aura-free/> and use the `neo4j+s://` URI it provides.

!!! tip "Docker not installed?"
    Without Docker, you can use [Neo4j Desktop](https://neo4j.com/download/)
    instead. It gives you a window to manage your local databases.

---

## Set Environment Variables

Tell ddigraph how to reach Neo4j:

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=password
```

Alternatively, place these in a `.env` file in your working directory -- ddigraph picks it up automatically.

```ini
# .env
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=password
```

!!! warning "Security"
    Never commit the `.env` file to your Git repository. Add it to your
    `.gitignore`.

---

## Bootstrap the Schema

Before loading any data, create the schema that loads rely on:

```bash
ddigraph bootstrap
```

It creates one uniqueness constraint on the node `key` and a set of range
indexes, all named `ddigraph_*`. The same schema serves Codebook, DDI-L and
DDI-CDI files. The command is idempotent -- running it twice is harmless.

!!! warning "A database that ddigraph 0.5 loaded"
    Run `ddigraph bootstrap --drop-legacy --dry-run` first, and read
    [Upgrading to 0.6](../project/upgrading.md). The 0.5 schema makes a
    second dataset's load fail.

---

## Load a DDI File

### Via the CLI

The CLI detects whether the file is DDI Codebook, DDI-L FragmentInstance, or DDI-CDI:

```bash
# DDI Codebook, with a dataset ID and a readable name (both optional)
ddigraph load codebook.xml --dataset-id my-survey --dataset-name "My survey"

# DDI-L FragmentInstance: the dataset ID defaults to the file name, survey
ddigraph load survey.xml

# DDI-CDI: the dataset ID is cdi
ddigraph load cdi.xml
```

Every node joins the dataset of its load. A Codebook ID is unique only
inside its dataset, so pick a dataset ID you will keep: a reload with the
same ID updates the same nodes. A reload only adds and updates, though. To
drop what an edited file no longer holds, reload it with `--replace`. Each
load prints one summary line. The DDI-L one is:

```text
Ingestion complete: dataset_id=survey, nodes_written=7, relationships_written=6, stubs=0, references=5, resolved=5, unresolved=0, conflicts=0
```

`references` counts the references the file holds, and `unresolved` those
it could not resolve. `conflicts` counts elements dropped because an
earlier one had the same key. [Node identity](../user-guide/identity.md)
explains each count.

!!! tip "Dry run"
    Add `--dry-run` to parse the file without writing anything to Neo4j:
    ```bash
    ddigraph load codebook.xml --dataset-id my-survey --dry-run
    ```

### Via the Python API

One call does the same thing from Python. It detects the format and reads
any of the three:

```python
import ddigraph

result = ddigraph.load(
    "survey.xml",
    target="bolt://localhost:7687",
    dataset_id="my-survey",
)
print(result.flavor, result.nodes_written, result.relationships_written)
```

Leave out `target` to use the `DDIGRAPH_NEO4J_*` settings from your
environment. In async code, use `await ddigraph.aload(...)` instead. The
[Quick Start](quickstart.md#more-control-advanced) shows how to drive the
graph IR and the Neo4j lens yourself, if you need more control.

---

## Explore the Graph with Cypher

Open the Neo4j Browser at <http://localhost:7474> and try some queries.

**Count nodes by label:**

```cypher
CALL db.labels() YIELD label
RETURN label, count { MATCH (n) WHERE label IN labels(n) RETURN n } AS count
ORDER BY count DESC
```

**List all datasets:**

```cypher
MATCH (d:Dataset) RETURN d.dataset_id, d.name, d.flavor
```

**Find the question behind each variable (DDI Codebook):**

```cypher
MATCH (v:Variable)-[:ASKED_AS]->(q:Question)
RETURN v.name AS variable, q.question_text AS question_text
LIMIT 10
```

**Explore the control flow of a DDI-L instrument:**

```cypher
MATCH path = (i:Instrument)-[:HAS_CONSTRUCT*1..3]->(n)
RETURN path
LIMIT 50
```

**Find the code list each question uses (DDI-L):**

```cypher
MATCH (q:QuestionItem)-[:USES_CODELIST]->(cl:CodeList)
RETURN q.name AS question, cl.label AS codelist,
       count { (cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->() } AS categories
ORDER BY categories DESC
LIMIT 10
```

---

## Auto-detecting DDI Format

ddigraph can tell you which format a file uses without loading it:

<!-- runnable -->

```bash
ddigraph detect survey.xml
ddigraph detect survey.xml --json
```

```text
Format: lifecycle
File: /home/you/survey.xml
{"path":"/home/you/survey.xml","format":"lifecycle"}
```

In Python:

<!-- runnable -->

```python
import ddigraph

print(ddigraph.detect("survey.xml"))  # "codebook", "lifecycle", or "cdi"
```

The detection reads only the root XML element, so it is fast even on large files.

---

## Using Alternative Backends

Neo4j is the main backend, but you do not need a database to start. This
builds a NetworkX graph in memory. It needs the extra:
`pip install "ddigraph[networkx]"`.

<!-- runnable -->

```python
from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")
print(f"Nodes: {G.number_of_nodes()}, Edges: {G.number_of_edges()}")
```

Each node ID is the node's key, 32 hex characters. Its type is in the
`node_labels` attribute, a list such as `["QuestionItem"]`.

!!! tip "More backends"
    For RDF, use `ddigraph export` with the `rdf` extra. See the
    [RDF backend guide](../backends/rdf.md).

    NetworkX, pandas and Gremlin ship too, in `ddigraph.backends`. See the
    [pandas](../backends/pandas.md) and [Gremlin](../backends/gremlin.md)
    guides.

---

## Next Steps

You now know the core workflow: install, connect, bootstrap, load, query. Here are some directions to explore next:

- **[Configuration Reference](../reference/configuration.md)** -- every environment variable and CLI flag in one place.
- **[CLI Reference](../reference/cli.md)** -- full command documentation including ingestion tuning and TLS options.
- **[How It Loads Your Data](../user-guide/architecture.md)** -- how the graph IR, chunks and the Neo4j lens fit together.
- **[Node Identity](../user-guide/identity.md)** -- how each node is named, and how references find their end.
- **[DDI-L FragmentInstance Guide](../user-guide/fragments.md)** -- deep dive into DDI Lifecycle support.
- **[Custom Adapters](../user-guide/adapter.md)** -- writing your own lens over the graph IR.
- **[Training curriculum](../curriculum/index.md)** -- 24 modules, from a first look at a file to a track for each backend.
- **[Performance Tuning](../advanced/tuning.md)** -- chunk sizes and the other knobs.
- **[FAQ](../project/faq.md)** -- common questions and troubleshooting.

Happy graphing!
