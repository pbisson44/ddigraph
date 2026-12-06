# ddigraph

[![CI](https://img.shields.io/github/actions/workflow/status/pbisson44/ddigraph/ci.yml?label=CI&logo=github)](https://github.com/pbisson44/ddigraph/actions)
[![codecov](https://codecov.io/gh/pbisson44/ddigraph/branch/main/graph/badge.svg)](https://codecov.io/gh/pbisson44/ddigraph)
[![PyPI](https://img.shields.io/pypi/v/ddigraph?logo=pypi&logoColor=white)](https://pypi.org/project/ddigraph/)
[![Downloads](https://img.shields.io/pypi/dm/ddigraph?logo=pypi&logoColor=white)](https://pypi.org/project/ddigraph/)
[![Docs](https://img.shields.io/badge/docs-EN%20%7C%20FR-blue)](https://pbisson44.github.io/ddigraph/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/pbisson44/ddigraph/blob/main/LICENSE)
[![Python](https://img.shields.io/pypi/pyversions/ddigraph?logo=python&logoColor=white)](https://github.com/pbisson44/ddigraph/blob/main/pyproject.toml)
[![Neo4j](https://img.shields.io/badge/Neo4j-5.x-green?logo=neo4j)](https://neo4j.com/docs/)
[![DDI](https://img.shields.io/badge/DDI-Codebook%20%7C%20Lifecycle%20%7C%20CDI-6a4c93)](https://ddialliance.org/)
[![Code style](https://img.shields.io/badge/code%20style-ruff-000000?logo=ruff&logoColor=white)](https://docs.astral.sh/ruff/)
[![Type checking](https://img.shields.io/badge/type%20checking-mypy-1678be?logo=mypy&logoColor=white)](https://mypy-lang.org/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white)](https://github.com/pbisson44/ddigraph/blob/main/.pre-commit-config.yaml)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/pbisson44)

A modern Python toolkit that transforms [DDI](https://ddialliance.org/) (Data Documentation
Initiative) XML metadata into knowledge graphs. Supports **DDI Codebook**, **DDI-L
FragmentInstance** and **DDI-CDI** with streaming parsing and batched writes. Every flavor
becomes one graph model, written to Neo4j, RDF, Gremlin, NetworkX and pandas.

**Sister packages:** [ddi-l](https://github.com/pbisson44/ddi-l) writes, edits, validates and
lints DDI Lifecycle XML, and converts a `DDIInstance` into the `FragmentInstance` ddigraph
loads. [ddi2sdmx](https://github.com/pbisson44/ddi2sdmx) turns DDI into SDMX structures, with
provenance that names each DDI item by the URN ddigraph uses. See
[Use ddigraph with ddi-l and ddi2sdmx](https://pbisson44.github.io/ddigraph/user-guide/sister-packages/).

[Documentation](https://pbisson44.github.io/ddigraph/) |
[Getting Started](https://pbisson44.github.io/ddigraph/getting-started/installation/) |
[Training curriculum](https://pbisson44.github.io/ddigraph/curriculum/) |
[PyPI](https://pypi.org/project/ddigraph/) |
[Source Code](https://github.com/pbisson44/ddigraph)

---

## Features

- **Neo4j and RDF** -- load into Neo4j, or read and write RDF with a
  documented, versioned vocabulary aligned to DISCO, SKOS and XKOS
- **File export** -- `ddigraph export` writes Turtle, JSON-LD, N-Triples,
  RDF/XML, JSON, CSV, Arrow or neo4j-admin import files with no database involved
- **SHACL shapes** -- generated from the same mapping spec that builds the Neo4j
  constraints, so they cannot drift
- **Preview before you load** -- `ddigraph preview` summarises a file as
  text, Mermaid, or one self-contained HTML page
- **HTTP API** -- `ddigraph serve` detects, previews, validates, exports
  and loads uploaded files over HTTP (`pip install "ddigraph[api]"`)
- **Fast, safe XML reading** -- a Rust engine where it fits, hardened lxml everywhere: no
  network access, no external entities, and libxml2's size limits on
- **Batched writes** -- one UNWIND-based transaction per chunk of nodes, for fewer database round trips
- **Format auto-detection** -- identifies DDI Codebook, DDI-L and DDI-CDI input
- **One identity per node** -- a DDI URN, or an ID scoped to its dataset, hashed to a stable `key`;
  a reference the file cannot resolve ends at a stub that says why
- **One graph model** -- the mapping spec (`ddigraph.mm`) defines every label, property and
  relationship; the Neo4j schema, the SHACL shapes and the RDF vocabulary are generated from it
- **Lenses** -- Neo4j, RDF, Oxigraph, SQL (PostgreSQL and DuckDB), NetworkX, pandas and an
  in-memory lens write the same graph IR (`ddigraph.ir.parse()`) and read it back; Gremlin
  has a writer; write your own lens for another store
- **Built for pipelines** -- the Neo4j driver retries transient errors, structured logs,
  pydantic-based configuration

## Quick Start

### Install

```bash
pip install ddigraph
```

### Load DDI metadata (CLI)

```bash
# Set Neo4j connection
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=secret

# Bootstrap schema and load data (format is auto-detected)
ddigraph bootstrap
ddigraph load survey.xml --dataset-id my-survey
```

### Load DDI metadata (Python)

```python
import ddigraph

ddigraph.bootstrap(target="bolt://localhost:7687")
result = ddigraph.load("survey.xml", target="bolt://localhost:7687")
print(result.nodes_written, "nodes,", result.relationships_written, "relationships")
```

### Export without a database

```python
import ddigraph

result = ddigraph.export("survey.xml", "survey.ttl", format="turtle")
print(result.triples, "triples")
```

## Supported Formats

| Format | Description | Use Case |
| ------ | ----------- | -------- |
| **DDI Codebook** | Traditional flat format with central Dataset node | Survey archives, data catalogs |
| **DDI-L FragmentInstance** | Lifecycle 3.1 to 3.3, with reusable fragments | Questionnaire design, CAPI/CAWI instruments |
| **DDI-CDI 1.0** | Cross-Domain Integration metadata | Data integration, statistical production |
| **DDI-L 4.0, DDI-CDI 1.1** | Experimental: choose them with `--format lifecycle4` or `cdi11` | Trying the next versions |

### XSD Coverage

`ddigraph` ships with 100 % coverage of every concrete identifiable element
declared in the bundled XSD schemas (`schemas/`).  Coverage is enforced by the
audit script and a pytest guardrail so new schema releases surface any gaps:

| Flavor      | Scope                                                                 | Target | Covered |
| ----------- | --------------------------------------------------------------------- | -----: | ------: |
| DDI-L 3.x   | Concrete Maintainable + Versionable + Identifiable elements           |    189 |  100 %  |
| DDI-C 2.x   | Codebook elements with the `GLOBALS` attribute group (no layout tags) |     73 |  100 %  |
| DDI-CDI 1.0 | Concrete top-level entity elements (associations excluded)            |    210 |  100 %  |

Run `python scripts/xsd_coverage.py` to regenerate the audit or
`python scripts/xsd_coverage.py --json` for machine-readable output.

## Supported Backends

| Backend | Status | Install |
| ------- | ------ | ------- |
| **Neo4j** | Shipped. Loads all three DDI flavors, and RDF files | base install |
| **RDF/SPARQL** | Shipped. Read and write, SHACL shapes | `ddigraph[rdf]` |
| **JSON / CSV** | Shipped. Export only | base install |
| **Gremlin** | Shipped. Write, idempotent upserts | `ddigraph[gremlin]` |
| **NetworkX** | Shipped. In-memory graph | `ddigraph[networkx]` |
| **pandas** | Shipped. Node and relationship DataFrames | `ddigraph[pandas]` |
| **PostgreSQL** | Shipped. Plain SQL tables, read and write | `ddigraph[postgres]` |
| **DuckDB** | Shipped. The same tables, and SQL/PGQ with duckpgq | `ddigraph[duckdb]` |
| **Oxigraph** | Shipped. An RDF store, read and write | `ddigraph[oxigraph]` |
| **Arrow** | Shipped. Export only | `ddigraph[arrow]` |

Other extras: `shacl` (SHACL validation), `sdmx` (the SDMX demos), `match` (candidate links
between datasets), `api` (the HTTP API), `sandbox` (the Rust engine in a WebAssembly
sandbox), `testing` (Hypothesis strategies) and `all`. The
[Installation](https://pbisson44.github.io/ddigraph/getting-started/installation/) page says
what each backend needs.

The NetworkX, pandas and Gremlin converters read DDI XML of all three
flavors, or an RDF export such as `survey.ttl` (reading RDF needs the `rdf`
extra). `ddigraph load` and `ddigraph.load()` also take an RDF file that
ddigraph wrote; `ddigraph export` takes DDI XML only:

```python
from ddigraph.backends.networkx import to_networkx
from ddigraph.backends.pandas import to_dataframes

G = to_networkx("survey.xml")
frames = to_dataframes("survey.ttl")  # needs ddigraph[pandas,rdf]
```

To feed a store ddigraph does not cover, use `ddigraph.ir.parse()` (or
`ddigraph.iter_graph()`), which streams the graph IR of any DDI flavor: nodes
keyed by `key`, and relationships that name their ends by key.

## Docker Quick Start

```bash
docker run -d --rm --name neo4j-demo \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  neo4j:5
# wait ~15 s for Neo4j to start; stop it later with docker stop neo4j-demo

export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=password

ddigraph bootstrap
ddigraph load your-file.xml --dataset-id demo
```

## Documentation

Full documentation is available at **[pbisson44.github.io/ddigraph](https://pbisson44.github.io/ddigraph/)** in English and French.

- [Getting Started](https://pbisson44.github.io/ddigraph/getting-started/installation/) -- Installation, quick start, 10-minute tutorial
- [Training curriculum](https://pbisson44.github.io/ddigraph/curriculum/) -- 24 modules: the foundations, advanced work, a track for each backend, and topics such as matching two datasets
- [User Guide](https://pbisson44.github.io/ddigraph/user-guide/architecture/) -- Architecture, node identity, DDI formats, relationships, adapters, HTTP API
- [Backends](https://pbisson44.github.io/ddigraph/backends/neo4j/) -- Neo4j, RDF/SPARQL,
  PostgreSQL and DuckDB, Gremlin, NetworkX, pandas
- [Reference](https://pbisson44.github.io/ddigraph/reference/cli/) -- CLI commands, configuration
- [Advanced](https://pbisson44.github.io/ddigraph/advanced/tuning/) -- Performance tuning, AI readiness, standards interoperability
- [Upgrading to 0.6](https://pbisson44.github.io/ddigraph/project/upgrading/) -- Move a 0.5 database and code to the 0.6 graph
- [Contributing](https://pbisson44.github.io/ddigraph/project/contributing/) -- How to contribute

## Development

```bash
git clone https://github.com/pbisson44/ddigraph.git
cd ddigraph
uv sync --locked --extra dev --extra docs   # with pip: pip install ./rust/fallback -e ".[dev,docs]"

ruff check . && ruff format .
mypy .
pytest
zensical serve -f zensical.toml
```

## License

MIT -- see [LICENSE](https://github.com/pbisson44/ddigraph/blob/main/LICENSE) for details.
