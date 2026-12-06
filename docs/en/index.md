---
hide:
  - navigation
  - toc
description: >-
  ddigraph turns DDI Codebook, Lifecycle and CDI metadata into knowledge
  graphs: load it into Neo4j, export RDF, JSON or CSV with no database, and
  check it with XSD and SHACL.
---

<!-- pyml disable md033 -->
<div class="dg-hero" markdown>

<div class="dg-hero__mark" aria-hidden="true"></div>

# ddigraph

Transform DDI metadata into knowledge graphs
{ .dg-hero__tagline }

A Python toolkit that turns [DDI](https://ddialliance.org/) (Data
Documentation Initiative) XML into graphs you can query. It reads
Codebook, Lifecycle, and CDI files as a stream. Load them into Neo4j, or
export RDF, JSON, or CSV with no database at all. NetworkX, pandas, and
Gremlin are a few lines away.
{ .dg-hero__lead }

[Get Started](getting-started/quickstart.md){ .md-button .md-button--primary }
[Take the course](curriculum/index.md){ .md-button }
[View on GitHub](https://github.com/pbisson44/ddigraph){ .md-button }

[![PyPI](https://img.shields.io/pypi/v/ddigraph?logo=pypi&logoColor=white)](https://pypi.org/project/ddigraph/)
[![Python](https://img.shields.io/pypi/pyversions/ddigraph?logo=python&logoColor=white)](https://pypi.org/project/ddigraph/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/pbisson44/ddigraph/blob/main/LICENSE)
{ .dg-hero__badges }

</div>
<!-- pyml enable md033 -->

---

## Why ddigraph?

<!-- pyml disable md033 -->
<div class="grid cards" markdown>

- :lucide-file-output:{ .lg .middle } **Export with no database**

    ---

    `ddigraph export` writes Turtle, JSON-LD, N-Triples, RDF/XML, JSON,
    or CSV straight from the XML. You do not need Neo4j or any server.

- :lucide-link:{ .lg .middle } **A real RDF vocabulary**

    ---

    RDF output uses a documented, versioned
    [vocabulary](ns/1.0.md) at a namespace that resolves. It is aligned
    to DISCO, SKOS, and XKOS, so your data joins other DDI linked data.

- :lucide-shield-check:{ .lg .middle } **SHACL shapes from the same model**

    ---

    `ddigraph shapes` writes SHACL shapes built from the mapping spec
    that also builds the Neo4j constraints. The two cannot drift apart.

- :lucide-scan-search:{ .lg .middle } **Look before you load**

    ---

    `ddigraph preview` sums up a file as text, Mermaid, or one HTML page.
    `ddigraph validate` checks it against the official XSD, or checks an
    RDF graph against the shapes.

- :lucide-zap:{ .lg .middle } **One call to load**

    ---

    `ddigraph.load("survey.xml")` detects the format and writes to Neo4j.
    Codebook, Lifecycle, and CDI all work. The CLI does the same with
    `ddigraph load`.

- :lucide-waypoints:{ .lg .middle } **One graph for every flavor**

    ---

    Each node has one identity and a stable `key`, whatever file it came
    from. A reference to a node not in the file ends at a stub that says
    why. See [Node identity](user-guide/identity.md).

- :lucide-network:{ .lg .middle } **Nine backends**

    ---

    Neo4j is built in, and so is `MemoryLens`, which keeps the graph in
    memory. RDF, an Oxigraph store, and PostgreSQL or DuckDB each need an
    extra. So do the NetworkX graph, pandas tables, and Gremlin graph that
    `ddigraph.backends` makes from any file.

- :lucide-waves:{ .lg .middle } **Streaming parse**

    ---

    An `iterparse` reader keeps memory bounded on large files. Each chunk
    of nodes is one batched `UNWIND` transaction, which cuts database
    round trips.

- :lucide-workflow:{ .lg .middle } **Built for pipelines**

    ---

    The Neo4j driver retries a chunk's transaction on transient errors.
    Logs are structured, settings come from the environment, and
    `--dry-run` parses without writing. The package is in beta.

</div>
<!-- pyml enable md033 -->

---

## What is DDI?

The [Data Documentation Initiative (DDI)](https://ddialliance.org/) is an
international standard. It describes survey data, questionnaires, and
statistical metadata. Data archives, national statistical offices, and
research groups use it widely. DDI gives you a rich XML vocabulary for
variables, questions, code lists, concepts, and the links between them.

That kind of linked metadata fits a graph well. ddigraph turns DDI XML
into a knowledge graph that you can query, draw, and feed into your data
pipelines.

---

## Installation

=== "pip"

    ```bash
    pip install ddigraph
    ```

=== "Development"

    ```bash
    uv sync --locked --extra dev --extra docs
    # with pip: pip install ./rust/fallback -e ".[dev,docs]"
    ```

!!! tip "Backend extras"
    The base install includes the Neo4j driver, and JSON and CSV export.
    Other backends are optional extras. Quote them, so shells such as zsh
    do not read the brackets:

    ```bash
    pip install "ddigraph[rdf]"        # RDF read and write (rdflib)
    pip install "ddigraph[shacl]"      # RDF plus SHACL validation
    pip install "ddigraph[oxigraph]"   # Oxigraph RDF store
    pip install "ddigraph[gremlin]"    # Gremlin databases
    pip install "ddigraph[postgres]"   # PostgreSQL tables (psycopg)
    pip install "ddigraph[duckdb]"     # DuckDB tables and SQL/PGQ
    pip install "ddigraph[networkx]"   # NetworkX graphs
    pip install "ddigraph[pandas]"     # pandas tables and Excel
    pip install "ddigraph[arrow]"      # Arrow files (pyarrow)
    pip install "ddigraph[match]"      # links between datasets (Splink)
    pip install "ddigraph[sdmx]"       # sdmx1; the SDMX demos also need rdf
    pip install "ddigraph[api]"        # HTTP API (ddigraph serve)
    pip install "ddigraph[all]"        # all of the above
    ```

    DuckDB has no build for Python 3.15 yet, so there `all` leaves out
    `duckdb` and `match`. [Installation](getting-started/installation.md)
    says what each backend needs.

---

## Quick Example

```bash
# 1. Configure your Neo4j connection
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=secret

# 2. Create the key constraint and the indexes (once per database)
ddigraph bootstrap

# 3. Load any DDI file (format is auto-detected)
ddigraph load path/to/survey.xml --dataset-id my-survey

# 4. Verify what was loaded (use Cypher in the Neo4j Browser)
#    MATCH (n) RETURN labels(n) AS type, count(*) AS n ORDER BY n DESC
```

!!! note "Python API"
    The same workflow is one call from Python:

    ```python
    import ddigraph

    result = ddigraph.load("survey.xml", dataset_id="my-survey")
    print(result.flavor, result.nodes_written, result.relationships_written)
    ```

    The [Quick Start](getting-started/quickstart.md) shows the rest,
    including export with no database.

---

## Documentation

<!-- pyml disable md007,md033 -->
<div class="grid cards" markdown>

- :lucide-rocket:{ .lg .middle } **Getting Started**

    ---

    Install ddigraph, run your first load, and explore the graph in under
    ten minutes.

    - [Installation](getting-started/installation.md)
    - [Quick Start](getting-started/quickstart.md)
    - [10 Minutes to ddigraph](getting-started/ten-minutes.md)

- :lucide-graduation-cap:{ .lg .middle } **Training curriculum**

    ---

    24 modules in four tiers: the foundations, advanced work, a track for
    each backend, and topics such as matching two datasets. Each has objectives, exercises, a quiz and checked
    output, and CI runs its code.

    - [Course overview](curriculum/index.md)
    - [Module 1: What DDI metadata is](curriculum/module-01-metadata-as-a-graph.md)
    - [Backend tracks](curriculum/module-17-neo4j-in-depth.md)

- :lucide-book-open:{ .lg .middle } **User Guide**

    ---

    How ddigraph reads your files, how DDI elements map to the graph, and
    how to add your own backend.

    - [How It Loads Your Data](user-guide/architecture.md)
    - [Node Identity](user-guide/identity.md)
    - [Relationship Model](user-guide/relationships.md)
    - [DDI-L FragmentInstance](user-guide/fragments.md)
    - [Custom Adapters](user-guide/adapter.md)

- :lucide-database:{ .lg .middle } **Backends**

    ---

    Detailed guides for each supported backend, including connection
    setup, schema bootstrapping, and query examples.

    - [Neo4j](backends/neo4j.md)
    - [RDF / SPARQL](backends/rdf.md)
    - [Gremlin](backends/gremlin.md)
    - [NetworkX](backends/networkx.md)
    - [pandas](backends/pandas.md)

- :lucide-book-marked:{ .lg .middle } **Reference**

    ---

    Every CLI command, every setting, and the RDF vocabulary.

    - [CLI](reference/cli.md)
    - [Configuration](reference/configuration.md)
    - [RDF Vocabulary](ns/1.0.md)

- :lucide-sparkles:{ .lg .middle } **Advanced**

    ---

    Tune performance, integrate with AI/LLM pipelines, and understand how
    ddigraph fits into the broader DDI ecosystem.

    - [Performance Tuning](advanced/tuning.md)
    - [AI Readiness](advanced/ai-readiness.md)
    - [Standards Interoperability](advanced/interoperability.md)
    - [Graph vs Relational](advanced/graph-vs-relational.md)
    - [Case study: RDF](advanced/rdf-case-study.md)

- :lucide-git-fork:{ .lg .middle } **Project**

    ---

    Contribute to ddigraph, review the changelog, or find answers to
    common questions.

    - [Upgrading to 0.6](project/upgrading.md)
    - [Contributing](project/contributing.md)
    - [Changelog](project/changelog.md)
    - [FAQ](project/faq.md)

</div>
<!-- pyml enable md007,md033 -->

---

## Supported DDI Formats

| Format | Version | Root Element | Description |
| ------ | ------- | ------------ | ----------- |
| **DDI Codebook** | 2.5 / 2.6 | `<codeBook>` | Traditional flat structure with a central Dataset node linking to variables, questions, and study-level metadata. Widely used by survey archives and data catalogs. |
| **DDI Lifecycle** | 3.1 / 3.2 / 3.3 | `<FragmentInstance>` | Modular format built around reusable fragments. Supports questionnaire flows, CAPI/CAWI instruments, and complex study designs with fine-grained versioning. |
| **DDI-CDI** | 1.0 | `<Wrapper>` | Cross-Domain Integration model. Captures conceptual variables, represented variables, instance variables, and the relationships between them for cross-study harmonisation. |

!!! info "Format detection"
    You do not need to say which format a file uses. The `detect_ddi_format()`
    function reads the root element and namespace. It then picks the right
    parser for you.

---

## Supported Graph Backends

| Backend | Library | Best For | Protocol |
| ------- | ------- | -------- | -------- |
| **Neo4j** | `neo4j` (Bolt driver) | Production deployments, complex traversals, full-text search | Bolt |
| **PostgreSQL / DuckDB** | `psycopg` or `duckdb` | Joining DDI metadata with other tables, SQL queries | PostgreSQL protocol; DuckDB in-process |
| **RDF / SPARQL** | `rdflib` | Linked data publishing, ontology alignment, loading into a triplestore | Files (Turtle, JSON-LD, N-Triples, RDF/XML) |
| **Oxigraph** | `pyoxigraph` | An RDF store with SPARQL built in, in a folder or in memory | In-process |
| **Gremlin** | `gremlinpython` | JanusGraph, Amazon Neptune, Azure Cosmos DB | WebSocket |
| **NetworkX** | `networkx` | Local analysis, prototyping, unit testing | In-process |
| **pandas** | `pandas` | Tabular analysis, CSV/Excel export, data validation | In-process |
| **Memory** | None: in the base install | The reference lens, tests, queries with no extra | In-process |

Neo4j is written through `ddigraph load` and `ddigraph.load()`. RDF is
written by `ddigraph export`. NetworkX, pandas, and Gremlin come from
`ddigraph.backends`. The other three are written from Python, through
`SQLLens` (`ddigraph.lens.sql`), `OxigraphLens` (`ddigraph.lens.oxigraph`)
and `MemoryLens` (`ddigraph.lens.memory`). Every backend but Gremlin writes
through a lens (`ddigraph.lens`), which can also read the graph back.
Gremlin has a writer of its own, with no reader. All of them read the same
graph IR, `ddigraph.ir.parse()`, so they agree with each other.

---

<!-- pyml disable md033 -->
<div align="center" markdown>

**ddigraph** is released under the [MIT License](https://github.com/pbisson44/ddigraph/blob/main/LICENSE).

[GitHub](https://github.com/pbisson44/ddigraph) |
[PyPI](https://pypi.org/project/ddigraph/) |
[Issues](https://github.com/pbisson44/ddigraph/issues)

</div>
<!-- pyml enable md033 -->
