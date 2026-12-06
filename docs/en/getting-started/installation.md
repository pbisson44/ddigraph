---
description: >-
  Install ddigraph with pip, choose the optional backend extras, or install from source.
---

# Installation

## Requirements

- Python 3.12 to 3.15
- pip, uv, pipx, or another Python package manager

## Basic Installation

Install ddigraph from PyPI:

```bash
pip install ddigraph
```

With [uv](https://docs.astral.sh/uv/):

```bash
uv pip install ddigraph
```

The base install is small. It pulls in eight runtime packages: lxml,
blake3, msgspec, neo4j, orjson, pydantic, pydantic-settings and
ddigraph-core. blake3 computes node keys and msgspec holds the graph IR.
ddigraph-core is the [Rust engine](../advanced/rust-engine.md): a compiled
wheel where one fits your platform, and a pure-Python stand-in elsewhere,
so nothing is compiled when you install. The Neo4j driver is included, so
the Neo4j backend works out of the box. Other backends are opt-in extras
(see below).

JSON and CSV export also work with no extra at all.

## Backend Extras

Each non-Neo4j backend ships as an optional extra. Install only the
ones your target needs:

```bash
pip install "ddigraph[rdf]"        # RDF / SPARQL read and write (rdflib)
pip install "ddigraph[shacl]"      # RDF plus SHACL validation (pyshacl)
pip install "ddigraph[gremlin]"    # Gremlin databases (gremlinpython)
pip install "ddigraph[networkx]"   # In-memory NetworkX graphs
pip install "ddigraph[pandas]"     # pandas / Excel export
pip install "ddigraph[oxigraph]"   # Oxigraph RDF store (pyoxigraph, rdflib)
pip install "ddigraph[postgres]"   # SQL lens on PostgreSQL (psycopg 3)
pip install "ddigraph[duckdb]"     # SQL lens on DuckDB, with SQL/PGQ (duckpgq)
pip install "ddigraph[arrow]"      # Arrow IPC export (pyarrow)
pip install "ddigraph[match]"      # links between datasets (Splink, DuckDB)
pip install "ddigraph[sdmx]"       # sdmx1; the SDMX demos also need rdf
pip install "ddigraph[api]"        # HTTP API for ddigraph serve (FastAPI, uvicorn)
pip install "ddigraph[sandbox]"    # the Rust engine in a WebAssembly sandbox (wasmtime)
pip install "ddigraph[testing]"    # Hypothesis strategies (ddigraph.testing)
pip install "ddigraph[all]"        # every extra above but sandbox and testing
```

DuckDB has no build for Python 3.15 yet. So on Python 3.15, `all` leaves
out `duckdb` and `match`, and installing either one builds DuckDB from
source, which takes a long time.

The `api` extra is not a backend. It runs ddigraph as a web service: see
[HTTP API](../user-guide/http-api.md).

If an extra is missing, the matching backend raises a clear error that
names the package to install. Nothing else breaks.

## Development and Documentation Extras

For tests, linting, type-checking, and packaging audits:

```bash
pip install "ddigraph[dev]"
```

For building the documentation site:

```bash
pip install "ddigraph[docs]"
```

Combine them:

```bash
pip install "ddigraph[dev,docs]"
```

## From Source

Clone the repository, then install it in editable mode:

```bash
git clone https://github.com/pbisson44/ddigraph.git
cd ddigraph
uv sync --locked --extra dev --extra docs
```

uv takes ddigraph-core, the Rust engine's package, from this checkout (its
pure-Python stand-in in `rust/fallback/`). With pip, name it too:
`pip install ./rust/fallback -e ".[dev,docs]"`.

## Verifying Installation

```python
import ddigraph

print(ddigraph.__version__)
```

Or from the command line:

```bash
ddigraph version
```

## Backend Services

Some backends need a running service. Others run in memory. Each service
has a free version, so you can try every backend at no cost:

| Backend | Extra | What it needs |
| --- | --- | --- |
| Neo4j | none: in the base install | A Neo4j 5 or 2025 server: Docker, Neo4j Desktop, or the free tier of Neo4j Aura |
| PostgreSQL | `postgres` | A PostgreSQL server, such as the Docker image below |
| Gremlin | `gremlin` | A Gremlin server, such as TinkerPop's Docker image below |
| DuckDB, candidate links | `duckdb`, `match` | Nothing: DuckDB runs inside Python |
| RDF, SHACL, Oxigraph | `rdf`, `shacl`, `oxigraph` | Nothing: they run inside Python |
| NetworkX, pandas, Arrow | `networkx`, `pandas`, `arrow` | Nothing: they run inside Python |
| SDMX | `sdmx` | Nothing |
| HTTP API | `api` | Nothing: `ddigraph serve` runs on your machine |

### Neo4j (included)

The Neo4j driver is in the base install. You still need a Neo4j
server:

- [Neo4j Desktop](https://neo4j.com/download/) (easiest for development)
- [Neo4j Docker](https://hub.docker.com/_/neo4j) image: the
  [Quickstart](quickstart.md) shows the command
- Neo4j Aura (managed cloud). Its free tier is enough to try ddigraph.
  Put the `.env` file Aura gives you in the folder you run ddigraph from:
  see [Neo4j Aura](../reference/configuration.md).

### PostgreSQL and DuckDB

Install `ddigraph[postgres]` or `ddigraph[duckdb]`. The
[SQL lens](../backends/postgresql.md) writes the same tables to either
one. DuckDB runs inside Python and needs no server. For PostgreSQL, you
can run a local server with Docker:

```bash
docker run -d --name ddigraph-postgres -p 5432:5432 \
    -e POSTGRES_PASSWORD=postgres postgres:18
```

Then connect to `postgresql://postgres:postgres@localhost:5432/postgres`.

### RDF / SPARQL

Install `ddigraph[rdf]`. rdflib builds the graph on your machine. A
triplestore is an RDF database for live systems. Common ones:

- Virtuoso
- GraphDB
- Stardog
- Apache Jena Fuseki

### Gremlin

Install `ddigraph[gremlin]`. It works with these databases:

- Apache TinkerPop (local testing)
- JanusGraph
- Amazon Neptune
- Azure Cosmos DB (Gremlin API)

For local testing, run TinkerPop's Gremlin Server with Docker:

```bash
docker run -d --name ddigraph-gremlin -p 8182:8182 tinkerpop/gremlin-server:3.8.2
```

Then connect to `ws://localhost:8182/gremlin`. The server keeps the graph
in memory, so it starts empty each time. See [Gremlin](../backends/gremlin.md).

### NetworkX

Install `ddigraph[networkx]`. It studies graphs in memory. You need no
outside service.

## Environment Configuration

ddigraph reads its settings from environment variables. Create a
`.env` file:

```bash
# Neo4j connection (for the Neo4j backend)
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=your-password

# Ingestion settings
DDIGRAPH_CHUNK_SIZE=200
DDIGRAPH_LOG_LEVEL=INFO
```

You can also set any of these without a flag using `--tune` or a
`--config` TOML file. See the [CLI Reference](../reference/cli.md) for
the full list.
