# ddigraph Demo

Scripts and five DDI data files from the Irish Labour Force Survey (CSO),
to try ddigraph with Neo4j, RDF and SDMX.

## Setup

1. Fetch the data files. They are stored in Git LFS, so a clone without
   Git LFS holds 3-line pointer files instead, and every script stops with
   "has no XML root element":

   ```bash
   git lfs install
   git lfs pull
   ```

2. Install ddigraph from this checkout, from the repository root. The
   `rdf` and `sdmx` extras are for the RDF and SDMX scripts:

   ```bash
   uv sync --extra rdf --extra sdmx
   ```

   With pip instead, install the engine's stand-in first, since
   ddigraph-core 0.6 comes from this checkout too:
   `pip install ./rust/fallback -e ".[rdf,sdmx]"`.

3. For the Neo4j scripts, start Neo4j 5:

   ```bash
   docker run --rm --name neo4j-demo \
     -p 7474:7474 -p 7687:7687 \
     -e NEO4J_AUTH=neo4j/password \
     neo4j:5
   ```

4. Point ddigraph at your database, with environment variables or a
   `.env` file beside the scripts or in the folder you run them from:

   ```bash
   export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
   export DDIGRAPH_NEO4J_USER=neo4j
   export DDIGRAPH_NEO4J_PASSWORD=password
   ```

   The `.env` file that Neo4j Aura gives you works as it is: ddigraph also
   reads its `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` and
   `NEO4J_DATABASE`. The largest file, `Ireland_LFS_Series.xml`, makes
   about 61,000 nodes and 196,000 relationships, so check them against
   your Aura tier's limits.

5. On a database that ddigraph 0.5 loaded, run
   `ddigraph bootstrap --drop-legacy --dry-run` first, then without
   `--dry-run`. The 0.5 constraints make a 0.6 load fail. Note that
   `--drop-legacy` drops every constraint and index whose name does not
   start with `ddigraph_`, your own included. See
   [Upgrading to 0.6](../docs/en/project/upgrading.md).

Run the scripts from the repository root with `uv run`, as below, or from
this folder. Each one finds its data files beside itself.

## Neo4j

```bash
# Load Ireland_LFS_Series.xml, the default (about 50 s)
uv run python demo/load_ddi.py

# Load another file
uv run python demo/load_ddi.py demo/Ireland_LabourSurvey.xml

# Audit the graph: counts, patterns, entry points and possible issues
uv run python demo/audit_graph.py
uv run python demo/audit_graph.py --json > audit.json

# The same audit with no ddigraph installed: it needs only the neo4j driver
python demo/audit_graph.py \
    --uri "neo4j+s://xxxx.databases.neo4j.io" --user neo4j --password "secret"

# Every label and label combination, as Neo4j Browser's "Other" hides them
uv run python demo/audit_other_nodes.py
uv run python demo/audit_other_nodes.py --urn "urn:ddi:ie.cso:...:1"
```

`make demo-load` and `make demo-audit` run the first and the third.

## NetworkX, pandas and Gremlin

These live in the package, in `ddigraph.backends`. One call each:

```python
from ddigraph.backends.networkx import to_networkx
from ddigraph.backends.pandas import to_dataframes

G = to_networkx("demo/Ireland_LabourSurvey.xml")
frames = to_dataframes("demo/Ireland_LabourSurvey.xml")
```

See the [NetworkX](../docs/en/backends/networkx.md),
[pandas](../docs/en/backends/pandas.md) and
[Gremlin](../docs/en/backends/gremlin.md) guides.

## Preview (no database)

See what is in a file before loading it. This needs no Neo4j and no
extra:

```bash
uv run ddigraph preview demo/Ireland_LabourSurvey.xml
uv run ddigraph preview demo/Ireland_LabourSurvey.xml --format html -o preview.html
```

The preview counts every node type and every `type -[EDGE]-> type`.
`--limit N` adds example identities per type, `--format mermaid` gives a
diagram, and `--format html` a page of its own.

## RDF and SPARQL

RDF is part of the package, so there is no script for it:

```bash
uv run ddigraph export demo/Ireland_LabourSurvey.xml --format turtle -o survey.ttl
uv run ddigraph shapes -o shapes.ttl --flavor lifecycle
uv run ddigraph load survey.ttl
```

The vocabulary, the SKOS mapping and the subject IRIs are handled for you.
See [the RDF backend guide](../docs/en/backends/rdf.md) for what comes out
and how to query it.

## One question in every backend

Six scripts, `backend_*.py`, ask the same question in each backend: which
codes and categories does the variable ILOSTAT have? They read the course's
sample Labour Force Survey in `tests/fixtures/`, one file per DDI flavor,
and print one query's answer per flavor. Each flavor keeps codes its own
way, so each script has one query per flavor. The
[Demos page](../docs/en/backends/demos.md) explains the three paths.

```bash
# No server
uv run --extra networkx python demo/backend_networkx.py
uv run --extra pandas python demo/backend_pandas.py
uv run --extra rdf python demo/backend_rdf.py
uv run --extra duckdb python demo/backend_postgresql.py --duckdb

# A server each (see Setup); never one you care about
uv run python demo/backend_neo4j.py
uv run --extra postgres python demo/backend_postgresql.py --postgres postgresql://postgres:postgres@localhost:5432/postgres
uv run --extra gremlin python demo/backend_gremlin.py
```

Add `--flavor codebook`, `lifecycle` or `cdi` for one file, and
`--variable SEX` for another variable. Open a backend to see its result in
each flavor:

<details>
<summary>NetworkX</summary>

DDI-Codebook:

![NetworkX: ILOSTAT and its categories, DDI-Codebook](../docs/en/backends/images/demo-networkx-codebook.png)

DDI-Lifecycle:

![NetworkX: ILOSTAT, its code list, codes and categories, DDI-Lifecycle](../docs/en/backends/images/demo-networkx-lifecycle.png)

DDI-CDI:

![NetworkX: ILOSTAT, its value domain, code list, codes, notations and categories, DDI-CDI](../docs/en/backends/images/demo-networkx-cdi.png)

</details>

<details>
<summary>pandas</summary>

DDI-Codebook:

![pandas: the code and its table, DDI-Codebook](../docs/en/backends/images/demo-pandas-codebook.png)

DDI-Lifecycle:

![pandas: the code and its table, DDI-Lifecycle](../docs/en/backends/images/demo-pandas-lifecycle.png)

DDI-CDI:

![pandas: the code and its table, DDI-CDI](../docs/en/backends/images/demo-pandas-cdi.png)

</details>

<details>
<summary>RDF and SPARQL</summary>

DDI-Codebook:

![SPARQL: the query and its result, DDI-Codebook](../docs/en/backends/images/demo-rdf-codebook.png)

DDI-Lifecycle:

![SPARQL: the query and its result, DDI-Lifecycle](../docs/en/backends/images/demo-rdf-lifecycle.png)

DDI-CDI:

![SPARQL: the query and its result, DDI-CDI](../docs/en/backends/images/demo-rdf-cdi.png)

</details>

<details>
<summary>PostgreSQL and DuckDB</summary>

DDI-Codebook:

![SQL: the query and its result in PostgreSQL, DDI-Codebook](../docs/en/backends/images/demo-postgresql-codebook.png)

DDI-Lifecycle:

![SQL: the query and its result in PostgreSQL, DDI-Lifecycle](../docs/en/backends/images/demo-postgresql-lifecycle.png)

DDI-CDI:

![SQL: the query and its result in PostgreSQL, DDI-CDI](../docs/en/backends/images/demo-postgresql-cdi.png)

</details>

<details>
<summary>Neo4j</summary>

DDI-Codebook:

![Neo4j Browser: ILOSTAT and its categories, DDI-Codebook](../docs/en/backends/images/demo-neo4j-codebook.png)

DDI-Lifecycle:

![Neo4j Browser: ILOSTAT, its code list, codes and categories, DDI-Lifecycle](../docs/en/backends/images/demo-neo4j-lifecycle.png)

DDI-CDI:

![Neo4j Browser: ILOSTAT, its value domain, code list, codes, notations and categories, DDI-CDI](../docs/en/backends/images/demo-neo4j-cdi.png)

</details>

<details>
<summary>Gremlin</summary>

DDI-Codebook:

![gremlin-visualizer: ILOSTAT and its categories, DDI-Codebook](../docs/en/backends/images/demo-gremlin-codebook.png)

DDI-Lifecycle:

![gremlin-visualizer: ILOSTAT, its code list, codes and categories, DDI-Lifecycle](../docs/en/backends/images/demo-gremlin-lifecycle.png)

DDI-CDI:

![gremlin-visualizer: ILOSTAT, its value domain, code list, codes, notations and categories, DDI-CDI](../docs/en/backends/images/demo-gremlin-cdi.png)

</details>

## SDMX (Ireland LFS)

Link the LFS survey to an SDMX 3.0 data structure. Run the scripts in this
order:

```bash
# Offline: derive the SDMX structure from the DDI files.
# Writes LFS_DSD.xml and LFS_provenance.ttl.
uv run python demo/sdmx_from_physical_instance.py

# Load the DDI files into Neo4j, add the SDMX nodes, map them, and print
# the lineage (about 30 s).
uv run python demo/load_sdmx_lfs.py

# Offline: search the DDI files (no Neo4j, no sdmx1).
uv run python demo/search_lfs_metadata.py "seeking work"
```

The loader takes the highest version a file declares for a reference to a
version it does not (`resolve="latest-declared"`), so all 1,609 variables
map to an SDMX component. The SDMX nodes are `SDMXDataStructure`,
`SDMXDimension`, `SDMXMeasure`, `SDMXAttribute` and `SDMXCodelist`. The
[interoperability guide](../docs/en/advanced/interoperability.md) explains
the pattern.

## Files

| File | Description |
| ------ | ------------- |
| `load_ddi.py` | Load a DDI file into Neo4j (detects the flavor) |
| `audit_graph.py` | Audit the graph in Neo4j; needs only the neo4j driver |
| `audit_other_nodes.py` | List every label and label combination, and inspect one node |
| `load_sdmx_lfs.py` | Load the LFS DDI files and the SDMX overlay into Neo4j |
| `sdmx_from_physical_instance.py` | Derive an SDMX DSD from a DDI PhysicalInstance, offline |
| `search_lfs_metadata.py` | Search the LFS DDI files offline (no Neo4j) |
| `backend_networkx.py` | A variable's codes and categories with NetworkX, in each DDI flavor |
| `backend_pandas.py` | The same with pandas |
| `backend_rdf.py` | The same with RDF and SPARQL |
| `backend_postgresql.py` | The same with SQL, in PostgreSQL or DuckDB |
| `backend_neo4j.py` | The same with Cypher in Neo4j |
| `backend_gremlin.py` | The same with a Gremlin traversal |
| `Ireland_LFS_Series.xml` | DDI-L file of the LFS series (63 MB); `load_ddi.py` loads it by default |
| `Ireland_LabourSurvey.xml` | DDI-L FragmentInstance of the survey (6.5 MB) |
| `LFS.xml` | LFS DDI-L file that the SDMX scripts read (14 MB) |
| `LFS_DSD.xml` | SDMX 3.0 DSD that `sdmx_from_physical_instance.py` writes |
| `LFS_provenance.ttl` | PROV-O provenance that the same script writes |

## Adapter Pattern

Every backend reads the same stream of `GraphChunk`s, the one
`ddigraph.iter_graph()` returns, so one parse can go to:

- **Neo4j**, **RDF/SPARQL** and **JSON/CSV**: `ddigraph load` and
  `ddigraph export`
- **NetworkX**, **pandas** and **Gremlin**: `ddigraph.backends`, shown above
- **PostgreSQL**, **DuckDB** and **Oxigraph**: the lenses in `ddigraph.lens`

To add your own backend, write a lens: a class whose `write()` takes that
stream of chunks (the `ddigraph.lens.Lens` protocol). The
[Custom Adapters](../docs/en/user-guide/adapter.md) guide shows a complete
one.
