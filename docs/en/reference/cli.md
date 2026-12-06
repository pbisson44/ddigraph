---
description: >-
  Every ddigraph command: bootstrap, load, export, shapes, preview, validate, detect, store, repair, match, serve and version, with their options.
---

# Command Line Interface

The package installs a `ddigraph` command with twelve subcommands. They
load files into Neo4j, export them without a database, preview and
validate them, keep their generations in a store, repair Neo4j from it,
find candidate links between datasets, write SHACL shapes, and run an
HTTP API or an Arrow Flight server. The
CLI **auto-detects the DDI format** by default, and supports DDI
Codebook, DDI-L FragmentInstance, and DDI-CDI files.

## Commands Overview

| Command | Description |
| --------- | ------------- |
| `bootstrap` | Create the key constraint and the indexes every load needs; `--drop-legacy` first drops the 0.5 schema |
| `load` | Stream a DDI or RDF file into Neo4j (auto-detects format) |
| `export` | Write a DDI file as RDF, JSON, CSV, Arrow, or the files `neo4j-admin` imports. No database needed |
| `shapes` | Write SHACL shapes for the DDI vocabulary |
| `dcat-ap` | Write a DCAT-AP 3.0.1 catalogue record of the studies in DDI files (needs the `rdf` extra). No database needed |
| `preview` | Summarise what is in a DDI file. No database needed |
| `validate` | Check a DDI file against its official XSD, or an RDF file against the SHACL shapes |
| `detect` | Detect the DDI format of a file without loading it |
| `store` | Keep each dataset's graph as numbered generations: `add`, `list`, `show`, `diff`, `changes`, `stubs`, `gc`. No database needed |
| `repair` | Bring what Neo4j holds of a dataset back to the store's HEAD |
| `match` | Score the nodes of one type in two datasets as candidate links (needs the `match` extra) |
| `serve` | Run the HTTP API (needs the `api` extra), or with `--flight` serve the store over Arrow Flight (needs the `arrow` extra) |
| `version` | Print the installed ddigraph version |

## Schema Bootstrap

`bootstrap` creates the schema Neo4j needs before your first load: one
uniqueness constraint on the `key` of every `DDINode`, and range indexes,
all named `ddigraph_*`. The same schema serves every flavor. It is safe to
run more than once, since each statement is `IF NOT EXISTS`.

```bash
ddigraph bootstrap --neo4j-uri bolt://db:7687 --neo4j-user neo4j --neo4j-password password

# Print the statements, and run none
ddigraph bootstrap --dry-run

# Give each schema statement at most 60 seconds on the server
ddigraph bootstrap --transaction-timeout 60
```

A dry run prints each statement, then a count:

```text
CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS
FOR (n:DDINode) REQUIRE n.key IS UNIQUE;
CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS
FOR (n:DDINode) ON (n.urn);
...
Dry run: 55 statements (0 drops) would run on database 'neo4j'; none ran
```

A real run prints `Schema ensured for database 'neo4j'`.

`--transaction-timeout` (or `DDIGRAPH_TRANSACTION_TIMEOUT`) applies to
`bootstrap` only. Each schema statement runs in its own transaction, and
the server stops one that runs longer. A load's transactions use the
server's `db.transaction.timeout`.

### Dropping the 0.5 schema

A database that ddigraph 0.5 bootstrapped holds other constraints, such as
`Concept.name IS UNIQUE`, which make a second dataset's load fail.
`--drop-legacy` drops every constraint and index whose name does not start
with `ddigraph_`, except the `LOOKUP` indexes, then creates the 0.6 schema.
That includes indexes you made yourself, such as full-text or vector
indexes, so list them first:

```bash
# List the drops and the 0.6 statements, and run none
ddigraph bootstrap --drop-legacy --dry-run

# Drop them, then create the 0.6 schema
ddigraph bootstrap --drop-legacy
```

A real run prints each statement it dropped, then
`Schema ensured for database 'neo4j'; dropped N legacy constraints and indexes`.
See [Upgrading to 0.6](../project/upgrading.md) for the whole recipe.

| Option | Description |
| -------- | ------------- |
| `--drop-legacy` | First drop every constraint and index not named `ddigraph_*` (`LOOKUP` indexes are kept) |
| `--dry-run` | Print the statements that would run, and run none |
| `--transaction-timeout` | Server-side timeout in seconds for each statement |

It also takes the [connection options](#connection-options).

## Exporting Files

`export` writes a file instead of loading a database, so it needs no Neo4j
connection at all. It works on Codebook, Lifecycle and CDI input.

```bash
# RDF
ddigraph export survey.xml --format turtle -o survey.ttl
ddigraph export survey.xml --format jsonld -o survey.jsonld

# Plain data. These three need no optional extra.
ddigraph export survey.xml --format json -o survey.json
ddigraph export survey.xml --format csv -o out-dir/
ddigraph export survey.xml --format neo4j-import -o survey-import/

# Arrow IPC files. This one needs the arrow extra.
ddigraph export survey.xml --format arrow -o arrow-dir/
```

Formats are `turtle`, `ntriples`, `jsonld`, `rdfxml`, `json`, `csv`,
`neo4j-import` and `arrow`. The RDF formats need the `rdf` extra, and
`arrow` needs the `arrow` extra (`pip install "ddigraph[arrow]"`). Each
prints a summary:

```text
Wrote survey.ttl
Format: turtle
Nodes: 7  Relationships: 6
Triples: 140
```

Every format writes the same graph IR:

- **RDF**: each subject is the node's identity, such as
  `urn:ddi:test.org:q1:1.0`, or `urn:ddigraph:scoped:{dataset}:{id}` for a
  Codebook record. Each node carries `ddigraph:key`. See the
  [RDF backend](../backends/rdf.md).
- **JSON**: a `summary`, a list of `nodes` (`key`, `label`, `identity`,
  `provenance`, `unresolved`, `properties`) and a list of `relationships`
  (`start`, `type`, `end`, `ordinal`, `resolution`, `properties`).
- **CSV**: `nodes.csv` and `relationships.csv` in a directory, because a
  graph does not fit one table. `nodes.csv` starts with `key`,
  `node_label`, `identity`, `source`, `flavor`, `line` and `unresolved`,
  then one column per property. `relationships.csv` is `start`, `type`,
  `end`, `ordinal` and `resolution`; join `start` and `end` to
  `nodes.key`.
- **Arrow**: `nodes.arrow` and `relationships.arrow`, Arrow IPC files with
  the CSV columns and rows. A list stays a list and a number a number, so
  pandas, Polars or DuckDB read them with their types.
- **neo4j-import**: `nodes.csv`, `relationships.csv` and `import.sh`, the
  files that `neo4j-admin database import full` reads to build a new Neo4j
  database. They hold the graph `ddigraph load` writes, with the
  `IN_DATASET` edges and typed columns. See
  [Bulk import](../advanced/bulk-import.md).

| Option | Description |
| -------- | ------------- |
| `-o`, `--output` | Output file, or output directory for `csv`, `arrow` and `neo4j-import` |
| `--format` | Output format (default: `turtle`) |
| `--dataset-id` | Dataset identifier, for every flavor (default: the file stem) |
| `--dataset-name` | Human-readable dataset name |
| `--json` | Print the result summary as JSON |
| `--validate` | Check the file against its official XSD first, and refuse it if it is invalid. See [Validating Against the XSD](#validating-against-the-xsd) |
| `--memory-limit MB` | Memory the parse may use for sorting (default: 256). See [Large files](../advanced/bulk-import.md#large-files) |
| `--engine {auto,lxml,rust}` | Which code reads the file (default: `auto`). See [The Rust engine](../advanced/rust-engine.md#which-engine-reads-a-file) |

## SHACL Shapes

`shapes` writes SHACL shapes for the vocabulary. They are generated from the
mapping spec that also builds the Neo4j constraints, so they cannot drift
from the data. There is one shape per flavor and type label. It checks that
a node has one `ddigraph:key`, at most one value of the right datatype for
each property, and each required property, unless the node is a stub.

```bash
ddigraph shapes -o shapes.ttl
ddigraph shapes -o shapes.ttl --flavor lifecycle
```

Pass `--flavor` when validating real data. A file has exactly one flavor,
and 21 DDI type names appear in more than one flavor with different
properties. Without it, a node of such a type passes if it fits the shape
of either flavor.

| Option | Description |
| -------- | ------------- |
| `-o`, `--output` | Output file for the shapes |
| `--flavor` | Write the shapes of one flavor only: `codebook`, `lifecycle`, `cdi`, or an [experimental flavor](#experimental-flavors), `lifecycle4` or `cdi11` (default: the three stable flavors) |
| `--format` | `turtle`, `ntriples`, `jsonld` or `rdfxml` (default: `turtle`) |
| `--json` | Print the result summary as JSON |

## DCAT-AP Records

`dcat-ap` writes one DCAT-AP 3.0.1 catalogue for data portals. Each study
in the files becomes a `dcat:Dataset`, and each data file a
`dcat:Distribution`. What DDI does not hold, such as the publisher, the
licence and the themes, comes from a TOML settings file. See
[DCAT-AP Records](../user-guide/dcat-ap.md).

```bash
ddigraph dcat-ap survey.xml -c catalogue.toml -o record.ttl --validate
```

| Option | Description |
| -------- | ------------- |
| `xml_path` | One or more DDI files, of any flavor |
| `-c`, `--catalogue` | The TOML settings file (required) |
| `-o`, `--output` | Output file for the record (required) |
| `--format` | `turtle`, `ntriples`, `jsonld` or `rdfxml` (default: `turtle`) |
| `--validate` | Check the record against the bundled DCAT-AP 3.0.1 SHACL shapes (needs `[shacl]`), and exit 1 if it does not conform |
| `--json` | Print the result summary as JSON |
| `--memory-limit MB` | Memory the parse may use for sorting (default: 256) |
| `--engine {auto,lxml,rust}` | Which code reads the file (default: `auto`) |

## Previewing a File

`preview` answers "what is actually in this file?" before you commit to a
load. It parses the file and prints what it found. It never opens a
database, and it needs no optional extra.

<!-- runnable -->

```bash
ddigraph preview survey.xml
```

The first line names the file, as an absolute path:

```text
Preview: /path/to/survey.xml
Nodes: 7   Relationships: 6

Node types
  Category           1
  CodeList           1
  Dataset            1
  Instrument         1
  QuestionConstruct  1
  QuestionItem       1
  Sequence           1

Relationships
  (CodeList)-[:HAS_CATEGORY]->(Category)  1
  (Dataset)-[:HAS_ENTRY_POINT]->(Instrument)  1
  (Instrument)-[:HAS_CONSTRUCT]->(Sequence)  1
  (QuestionConstruct)-[:REFERENCES_QUESTION]->(QuestionItem)  1
  (QuestionItem)-[:USES_CODELIST]->(CodeList)  1
  (Sequence)-[:HAS_CONSTRUCT]->(QuestionConstruct)  1
```

The counts include the Dataset node and its edges, and any stubs.

This is the *shape* of the graph, not every node. A real survey runs to
tens of thousands of nodes, and a box per node is unreadable. Grouping
them into types and `type -[EDGE]-> type` counts gets it down to
something you can take in at a glance.

Two other formats write the same summary for a different reader:

<!-- runnable -->

```bash
# Paste into the docs, a GitHub comment, or any Mermaid viewer
ddigraph preview survey.xml --format mermaid

# One self-contained HTML page: no CDN, no JavaScript, works offline
ddigraph preview survey.xml --format html -o preview.html
```

The Mermaid output is a `graph LR` definition:

```mermaid
graph LR
    Category["Category<br/>1"]
    CodeList["CodeList<br/>1"]
    Dataset["Dataset<br/>1"]
    Instrument["Instrument<br/>1"]
    QuestionConstruct["QuestionConstruct<br/>1"]
    QuestionItem["QuestionItem<br/>1"]
    Sequence["Sequence<br/>1"]
    CodeList -->|HAS_CATEGORY 1| Category
    Dataset -->|HAS_ENTRY_POINT 1| Instrument
    Instrument -->|HAS_CONSTRUCT 1| Sequence
    QuestionConstruct -->|REFERENCES_QUESTION 1| QuestionItem
    QuestionItem -->|USES_CODELIST 1| CodeList
    Sequence -->|HAS_CONSTRUCT 1| QuestionConstruct
```

Counts tell you the shape but not whether the right thing was parsed.
`--limit` adds example identities per type, so you can check:

<!-- runnable -->

```bash
ddigraph preview codebook.xml --limit 2
```

```text
Sample Variable
  urn:ddigraph:scoped:codebook:v1
  urn:ddigraph:scoped:codebook:v2
```

Each sample is the node's identity. See [Node identity](../user-guide/identity.md).

| Option | Description |
| -------- | ------------- |
| `--format` | `text`, `mermaid` or `html` (default: `text`) |
| `-o`, `--output` | Write to a file instead of stdout |
| `--limit` | Show up to N example nodes per type (default: 0, counts only) |
| `--dataset-id` | Dataset identifier, for every flavor (default: the file stem) |
| `--memory-limit MB` | Memory the parse may use for sorting (default: 256) |
| `--engine {auto,lxml,rust}` | Which code reads the file (default: `auto`). See [The Rust engine](../advanced/rust-engine.md#which-engine-reads-a-file) |

## Validating Against the XSD

`validate` checks a file against the official DDI schema, which ships with
the package. It picks the schema from the flavor and, for DDI-L, from the
version the document declares in its own namespace. A `DDIInstance` is
DDI-L, so it is checked against the DDI-L schema.

The file is read as safely as a load reads it, with the same size limits.
See [Untrusted and large files](#untrusted-and-large-files).

<!-- runnable -->

```bash
ddigraph validate survey.xml --max-issues 3 || true
```

```text
File:   /path/to/survey.xml
Flavor: lifecycle 3.3
Schema: .../schemas/ddi/v3_3/instance_3_3.xsd
Result: invalid (22 issue(s), showing 3)
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'id': The attribute 'id' is not allowed.
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'agency': The attribute 'agency' is not allowed.
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'version': The attribute 'version' is not allowed.
```

It exits non-zero on a violation, so a CI step is one line:

```bash
ddigraph validate survey.xml || exit 1
```

`load` and `export` take `--validate` to run the same check first and
refuse a file that does not conform:

```bash
ddigraph load survey.xml --validate
ddigraph export survey.xml --validate -o out.ttl
```

| Option | Description |
| -------- | ------------- |
| `--flavor` | Force `codebook`, `lifecycle` or `cdi` instead of detecting, or name an [experimental flavor](#experimental-flavors) |
| `--shapes` | Also check the graph against the SHACL shapes (needs `[shacl]`) |
| `--max-issues` | Report at most N issues (default: 20, `0` reports all) |
| `--engine {lxml,rust}` | Which code checks the XSD (default: `lxml`, the reference). `rust` is experimental and stops at the first issue. See [Validating in the same pass](../advanced/rust-engine.md#validating-in-the-same-pass-experimental) |
| `--json` | Print the result as JSON |

### Checking the graph with SHACL

!!! info "New in 0.5.1"
    `validate` checks RDF graphs as well as DDI XML.

XSD checks the XML. SHACL checks the *graph* ddigraph makes of it. Give
`validate` an RDF file and it checks it against the shapes:

<!-- runnable -->

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
ddigraph validate survey.ttl --flavor lifecycle
```

```text
File:   /path/to/survey.ttl
Shapes: lifecycle (140 triples)
Shapes result: conforms
```

The triples are the data graph's. Pass `--flavor` with RDF input. An RDF
file does not say which flavor it came from. Without one, the shapes for
all three are used, and a type that two flavors share passes if it fits
either one. An RDF file that ddigraph 0.5 exported does not conform: export
it again with 0.6.

For a DDI XML file, `--shapes` runs both checks:

<!-- runnable -->

```bash
ddigraph validate survey.xml --shapes || true
```

The exit status tells a script what happened:

| Exit | Meaning |
| ------ | --------- |
| `0` | Every check passed |
| `1` | The file does not conform |
| `2` | The file could not be checked: no schema, a root element ddigraph does not read, a file past the XML size limits, or the `[shacl]` extra is missing |

**Validation is off by default, deliberately.** Published DDI is often
imperfect: it parses, it loads, it does not strictly validate. Every XML
fixture in this repository is in that position. Refusing files that work
would make the tool less useful, so strictness is something you opt into.

## Loading Data

The `load` command auto-detects the DDI format, reads the file as the graph
IR and writes it through the Neo4j lens:

```bash
# Auto-detect format (default behavior)
ddigraph load /path/to/survey.xml --dataset-id demo

# Explicitly specify format
ddigraph load /path/to/codebook.xml --format codebook --dataset-id demo
ddigraph load /path/to/questionnaire.xml --format lifecycle
ddigraph load /path/to/cdi.xml --format cdi

# Experimental flavors, which are never detected
ddigraph load /path/to/items.xml --format lifecycle4
ddigraph load /path/to/cdi11.xml --format cdi11

# --dataset-id is optional: it defaults to the file name, here "fragments"
ddigraph load /path/to/fragments.xml

# Load an RDF graph that ddigraph wrote. Recognised by file extension,
# or force it with --format rdf. It loads into the dataset it holds.
ddigraph load /path/to/survey.ttl
```

Every load writes one dataset. Its ID is `--dataset-id`, or the file name
without its extension, with spaces turned into underscores, so
`fragments.xml` is the dataset `fragments`. An RDF file loads into the
dataset it holds; a file that holds several needs `--dataset-id`.

Each load prints one summary line:

<!-- runnable -->

```bash
ddigraph load survey.xml --dry-run
```

```text
Pre-ingestion: connecting to Neo4j at bolt://localhost:7687 (database 'neo4j'); credentials from DDIGRAPH_* variables; dry-run/validate-only is ON; format: lifecycle
DDI ingestion running in dry-run/validate-only mode; no data will be written
Ingestion complete: dataset_id=survey, nodes_written=7, relationships_written=6, stubs=0, references=5, resolved=5, unresolved=0, conflicts=0
```

`--json` prints the whole result instead: the same counts, `unresolved`
by reason, each conflict with where its two elements are, and
`duration_s`. [Node identity](../user-guide/identity.md#what-a-load-counts)
explains each count.

`--replace` purges the dataset before the load, for every format. A node
that only this dataset holds is deleted, with its relationships. A node
that another dataset also holds is kept, and only leaves this dataset.
`--dry-run` skips the purge. The whole file is read before the purge, so
a file that ddigraph refuses while reading it purges nothing. A write that
Neo4j refuses comes after the purge, though. See
[Replacing a file](../user-guide/fragments.md#replacing-a-file).

### References, versions and conflicts

`--resolve` sets how a reference to a versioned DDI object finds its end:

| Value | What it does |
| ------- | ------------- |
| `exact` (default) | The end must have the version the reference names; otherwise the reference ends at a stub |
| `latest-declared` | The highest version of the same agency and ID that the file declares, ordered by value |
| `fail` | Refuse the file, writing and purging nothing, if a reference has no exact end |

When two elements of a file claim the same key, the first is kept and the
others are reported as conflicts. `--strict-parsing` refuses such a file,
before anything is written or purged. It also raises on XML syntax errors
instead of reading past them. `--resolve fail` and `--strict-parsing` read
the file once without writing, then again to write it. See
[Node identity](../user-guide/identity.md) for a worked example of each.

### DDI-L input

!!! info "Changed in 0.6.0"
    A `DDIInstance` used to be read as Codebook. It is now refused.

`load` reads a DDI-L file only when its root element is
`FragmentInstance`. A `DDIInstance` is DDI-L too, and `detect` and
`validate` say so. But its content is not split into `<Fragment>`
elements, so `load` refuses it before it writes or purges anything:

```text
survey.xml: only FragmentInstance documents can be loaded; this file's root element is <DDIInstance>. Save the DDI-L content as a FragmentInstance and load that file.
```

`export` and `preview` refuse it the same way. Save the content as a
FragmentInstance, then load that file. For DDI 3.3, ddi-l's
`ddi to-fragment` does it: see
[Use ddigraph with ddi-l and ddi2sdmx](../user-guide/sister-packages.md#load-a-ddiinstance).

### Untrusted and large files

Every command reads a DDI XML file as untrusted input. It never reads a
DTD, never reads an external entity, and never fetches anything over the
network. So a file cannot read your local files or call out to a server.
An entity used in element text is left as it is, not expanded. A file
that declares an entity with XML markup in its text is refused, since it
cannot be read without expanding that entity.

An entity in an attribute value is expanded, though. The XML parser
always expands an entity that the file declares itself when an attribute
value uses it. A file whose entities would expand far beyond its own size
is refused.

RDF input is read by rdflib, not by the XML parser that reads DDI. rdflib
would expand the entities that an RDF/XML file declares. It would also
fetch the `@context` that a JSON-LD file names, from the network or from
a local file. So ddigraph refuses an RDF/XML file with a `DOCTYPE`. It
also refuses a JSON-LD file that names a context by URL or file name, or
uses `@import`. The RDF files ddigraph writes have neither.

The XML parser also keeps its size limits. It stops at a text node over
10 MB, at a tree more than 256 levels deep, or at a name over 50,000
characters, and the command says so. These limits stop files built to
exhaust memory. The parser reports only the first 100 syntax errors of a
file, though. Past them it can go over a limit without a word. So a file
with 100 or more syntax errors fails too, and the command says why.

Such a load stops part-way through the file. What it read before that
point may already be written. With `--replace`, `--strict-parsing` or
`--resolve fail`, the file is read whole before anything is purged or
written, so it fails first. If you trust a file that goes past these
limits, lift them with `DDIGRAPH_XML_HUGE_TREE`:

```bash
DDIGRAPH_XML_HUGE_TREE=true ddigraph load big-survey.xml --dataset-id big
DDIGRAPH_XML_HUGE_TREE=true ddigraph validate big-survey.xml

# The same for one load, without the environment variable
ddigraph load big-survey.xml --dataset-id big --tune xml_huge_tree=true
```

The setting reaches every command that reads DDI XML: `load` (Codebook,
DDI-L and DDI-CDI), `detect`, `validate` (with `--shapes` too), `preview`
and `export`. Even with it on, the parser stops at a tree more than 2048
levels deep or a text node over about 1 GB. The error then says the
setting is already on. With it on, a file with 100 or more syntax errors
is read, and the command logs a warning that parts of the file may be
missing.

### Load Options

```bash
ddigraph load FILE [OPTIONS]
Options:
  --format {auto,codebook,lifecycle,cdi,lifecycle4,cdi11,rdf}  Input format (default: auto)
  --dataset-id ID                     Dataset identifier (default: the file name)
  --dataset-name NAME                 Human-readable dataset name
  --chunk-size N                      Nodes per chunk, one transaction each (default: 200)
  --memory-limit MB                   Memory the parse may use for sorting (default: 256)
  --engine {auto,lxml,rust}           Which code reads the XML file (default: auto)
  --resolve {exact,latest-declared,fail}  How a versioned reference finds its end (default: exact)
  --strict-parsing                    Refuse XML errors and key conflicts before writing
  --dry-run / --validate-only         Parse without writing to Neo4j
  --replace                           Purge the dataset first, for every format
  --validate                          Check the file against its XSD first
  --store [DIR]                       Write through the store, and send Neo4j the delta
  --fresh                             With --store: a first load with CREATE, into an empty database
  --json                              Output results as JSON
  --tune KEY=VALUE                    Set any Settings field (repeatable)
  --config FILE                       TOML file of Settings fields
```

Every dedicated flag above has a long form. You do not need to learn a
flag for each setting. `--tune KEY=VALUE` sets any `Settings` field by
name, and you can repeat it. `--config FILE` reads a flat TOML table of
the same fields. A dedicated flag wins over `--tune`, which wins over
`--config`, which wins over environment variables.

### Examples

```bash
# Stream a DDI Codebook with ingestion tuning
ddigraph load /path/to/codebook.xml --dataset-id demo --dataset-name "Demo Survey" \
  --chunk-size 500 --log-level DEBUG
# Parse and count what would be written, without connecting to Neo4j
ddigraph load /path/to/codebook.xml --dataset-id demo --dry-run

# Purge an existing dataset before reloading
ddigraph load /path/to/codebook.xml --dataset-id demo --replace

# Load DDI-L FragmentInstance with JSON output
ddigraph load /path/to/questionnaire.xml --json

# Reload one DDI-L file; the nodes other files also hold stay
ddigraph load /path/to/questionnaire.xml --replace

# Resolve each reference to the highest version the file declares
ddigraph load /path/to/questionnaire.xml --resolve latest-declared

# Set any setting without a dedicated flag
ddigraph load /path/to/codebook.xml --dataset-id demo \
  --tune chunk_size=500 --tune strict_parsing=true

# Or keep the same settings in a TOML file
ddigraph load /path/to/codebook.xml --dataset-id demo --config tuning.toml

# Write through the store: a reload sends Neo4j only what changed,
# and removes what the file no longer holds
ddigraph load /path/to/questionnaire.xml --store
```

`--store DIR` names the store's folder. Without a folder, put `--store`
after the file, so it does not take the file's name as its folder. See
[The Store](../user-guide/store.md#loading-neo4j-through-the-store).

## The Store

`store` keeps each dataset's graph on disk as numbered generations, so you
can see what changed between two versions of a file. It needs no database.
See [The Store](../user-guide/store.md) for the full guide.

```bash
ddigraph store add FILE [--dataset-id ID] [--dataset-name NAME] [--flavor F]
                        [--strict-parsing] [--resolve R] [--memory-limit MB]
                        [--engine E]
ddigraph store list
ddigraph store show DATASET [--generation N | --as-of ISO-TIME] [--json]
ddigraph store diff DATASET OLD NEW [--json]
ddigraph store changes DATASET --since N [--to M] [--json]
ddigraph store stubs DATASET [--json]
ddigraph store gc DATASET --keep N
```

| Command | What it does |
| --- | --- |
| `add` | Write a DDI file as its dataset's next generation |
| `list` | List the datasets, with their HEAD and number of generations |
| `show` | Print a generation's manifest (HEAD by default), or with `--json` its graph in the shape of `export --format json` |
| `diff` | Print how many nodes and relationships one generation adds, removes or changes; `--json` prints the rows |
| `changes` | Print the delta from generation N to M (HEAD by default), as `diff` does; `--json` prints one row per line, then the generation and its root. `--since 0` gives the whole generation |
| `stubs` | List the nodes the dataset's HEAD refers to but does not hold, and the other datasets that hold each |
| `gc` | Remove all but the newest N generations; HEAD always stays |

Each takes `--store DIR` (default: `ddigraph-store`, or
`DDIGRAPH_STORE_DIR`). Only `add` and `gc` write, and one process at a time
may write a dataset. `add` detects the file's flavor, unless `--flavor`
names one: `codebook`, `lifecycle`, `cdi`, or an
[experimental flavor](#experimental-flavors).

## Repair

`repair` brings what Neo4j holds of a dataset back to the store's HEAD. It
compares the two bucket by bucket, writes only what differs, and moves the
dataset's marker to HEAD. See
[Repairing Neo4j](../user-guide/store.md#repairing-neo4j).

```bash
ddigraph repair DATASET [--dry-run] [--json] [--store DIR] [connection options]
```

| Option | What it does |
| --- | --- |
| `--dry-run` | Find and count what differs, and write nothing |
| `--json` | Print the result as JSON: the buckets that differed and the rows of each kind |
| `--store DIR` | The store's folder (default: `ddigraph-store`, or `DDIGRAPH_STORE_DIR`) |

It takes the [connection options](#connection-options) of `load`, and
writes `chunk_size` rows per transaction. It fails if the store has no
generation of the dataset, or if a load of the dataset runs.

## Candidate Links

`match` compares the nodes of one type in the HEADs of two datasets of the
store. It writes the pairs that may describe the same thing, each with a
score from Splink. A candidate never merges two nodes. It needs the `match`
extra (`pip install "ddigraph[match]"`). See
[Candidate Links](../advanced/matching.md).

```bash
ddigraph match LEFT RIGHT --out FILE [--label LABEL] [--seed N] [--threshold T]
                          [--neo4j] [--store DIR] [connection options]
```

| Option | What it does |
| --- | --- |
| `--out FILE` | The file to write, one candidate per line, in JSON (needed) |
| `--label LABEL` | The type of the nodes to compare (default: `Variable`) |
| `--seed N` | The seed of Splink's random sampling (default: `42`) |
| `--threshold T` | The lowest score to keep, from 0 to less than 1 (default: `0.5`) |
| `--neo4j` | Also write them to Neo4j as `CANDIDATE_SAME_AS` edges, in place of those of an earlier run |
| `--store DIR` | The store's folder (default: `ddigraph-store`, or `DDIGRAPH_STORE_DIR`) |

With `--neo4j`, it takes the [connection options](#connection-options) of
`load`.

## Format Detection

Detect the DDI format of a file without loading it:

```bash
ddigraph detect /path/to/survey.xml

# Output:
# Format: lifecycle
# File: /path/to/survey.xml

ddigraph detect /path/to/survey.xml --json
# Output: {"path":"/path/to/survey.xml","format":"lifecycle"}

ddigraph detect /path/to/cdi-metadata.xml
# Output:
# Format: cdi
# File: /path/to/cdi-metadata.xml
```

Only the root element is read, and it decides the format:

| Root element | Format |
| -------------- | -------- |
| `codeBook` | `codebook` |
| `FragmentInstance` or `DDIInstance` | `lifecycle` |
| `Wrapper`, or any root in a DDI-CDI namespace | `cdi` |

A `DDIInstance` is `lifecycle` because it is DDI-L, even though only a
`FragmentInstance` can be loaded. See [DDI-L input](#ddi-l-input).

!!! info "Changed in 0.6.0"
    An unknown root used to be read as Codebook, and a `DDIInstance` too.

Any other root stops the command with a message that names the root and
the roots ddigraph reads. So does an empty file, or a file with no root
element. `load`, `validate`, `preview` and `export` detect the format the
same way, so they stop with the same message.

```text
Cannot tell which DDI flavor other.xml is: its root element is <StudyCatalogue>. ddigraph reads codeBook (DDI-Codebook), FragmentInstance or DDIInstance (DDI-Lifecycle), and DDI-CDI (a Wrapper root or one in a DDI-CDI namespace).
```

The `detect_ddi_format()` function returns one of three values: `"codebook"`, `"lifecycle"`, or
`"cdi"`. For any other file it raises `ValueError` with that message. To test for DDI-CDI,
compare `ddigraph.detect(path) == "cdi"`.

### Experimental flavors

!!! warning "Experimental"
    These two flavors follow standards that are not final. ddigraph never
    detects them, and they may change in any release.

| Flavor | Standard | Root element |
| --- | --- | --- |
| `lifecycle4` | DDI-Lifecycle 4.0, in public review | `ItemContainer` |
| `cdi11` | DDI-CDI 1.1, a beta | as DDI-CDI 1.0 |

You name one with `load --format`, `store add --flavor` or
`validate --flavor`:

```bash
ddigraph validate items.xml --flavor lifecycle4
ddigraph load items.xml --format lifecycle4
ddigraph store add items.xml --flavor lifecycle4
ddigraph load records.xml --format cdi11
```

`detect` returns neither. An `ItemContainer` root stops it, like any root
it does not read. A DDI-CDI 1.1 file keeps the 1.0 namespace, so `detect`
calls it `cdi`. Pass `--format cdi11` to read it as 1.1. See
[DDI-Lifecycle 4.0](../user-guide/lifecycle4.md) and
[DDI-CDI 1.1](../user-guide/cdi11.md) for what each one reads.

## HTTP API

`serve` runs the HTTP API until you stop it. It needs the `api` extra
(`pip install "ddigraph[api]"`). `/load` and `/bootstrap` also need
`DDIGRAPH_API_TOKEN`.

```bash
ddigraph serve
ddigraph serve --host 0.0.0.0 --port 9000
```

| Option | Description |
| -------- | ------------- |
| `--host` | Address to listen on (default: `127.0.0.1`) |
| `--port` | Port to listen on (default: `8000`, or `8815` with `--flight`) |
| `--flight` | Serve the store, read only, with Arrow Flight instead (needs the `arrow` extra) |
| `--allow-remote` | With `--flight`, allow a `--host` that other machines can reach |
| `--store DIR` | With `--flight`, the store's folder (default: `ddigraph-store`, or `DDIGRAPH_STORE_DIR`) |

`serve` has no connection flags: it reads the Neo4j settings from the
environment or a `.env` file. See [HTTP API](../user-guide/http-api.md)
for the endpoints.

`serve --flight` serves the store with Arrow Flight. It checks no client,
so it refuses an address other machines can reach unless you add
`--allow-remote`. See [Arrow Flight](../advanced/arrow-flight.md).

## Environment Variables

Export Neo4j connection details from your shell or a `.env` file:

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=secret
export DDIGRAPH_NEO4J_DATABASE=neo4j  # optional, defaults to "neo4j"
```

### Complete Flag and Environment Variable Mapping

Each flag in the tables below maps 1:1 to a `DDIGRAPH_` environment variable. A value in
the environment or a `.env` file counts the same as the flag, and a flag wins when both are
set. Booleans accept truthy/falsy strings (`true/false`, `1/0`). Command options such as
`--format`, `--dataset-id`, `--json`, `--tune` and `--config` have no environment variable.

#### Connection Options

| CLI Flag | Environment Variable | Description |
| ---------- | --------------------- | ------------- |
| `--neo4j-uri` | `DDIGRAPH_NEO4J_URI` | Neo4j bolt/s URI |
| `--neo4j-user` | `DDIGRAPH_NEO4J_USER` | Neo4j username |
| `--neo4j-password` | `DDIGRAPH_NEO4J_PASSWORD` | Neo4j password |
| `--neo4j-database` | `DDIGRAPH_NEO4J_DATABASE` | Target database (default: `neo4j`) |

#### Driver Pooling

| CLI Flag | Environment Variable | Description |
| ---------- | --------------------- | ------------- |
| `--max-connection-pool-size` | `DDIGRAPH_MAX_CONNECTION_POOL_SIZE` | Max pooled connections |
| `--connection-timeout` | `DDIGRAPH_CONNECTION_TIMEOUT` | Connection open timeout (seconds) |
| `--max-connection-lifetime` | `DDIGRAPH_MAX_CONNECTION_LIFETIME` | Pool lifetime (seconds) |
| `--session-timeout` | `DDIGRAPH_SESSION_TIMEOUT` | Deprecated, no effect (use `--transaction-timeout`) |
| `--transaction-timeout` | `DDIGRAPH_TRANSACTION_TIMEOUT` | Server-side timeout for each statement of a bootstrap; a load uses the server's `db.transaction.timeout` |

#### TLS Options

| CLI Flag | Environment Variable | Description |
| ---------- | --------------------- | ------------- |
| `--encrypted` | `DDIGRAPH_ENCRYPTED` | Turn TLS on for a `bolt://` or `neo4j://` URI |
| `--verify-hostname` | `DDIGRAPH_VERIFY_HOSTNAME` | Check the hostname in the server certificate (`--no-verify-hostname` skips it) |
| `--trusted-certificates` | `DDIGRAPH_TRUSTED_CERTIFICATES` | Trust policy: `TRUST_SYSTEM_CA_SIGNED_CERTIFICATES`, `TRUST_ALL_CERTIFICATES` or `TRUST_CUSTOM_CA_SIGNED_CERTIFICATES` |
| `--trusted-certificates-file` | `DDIGRAPH_TRUSTED_CERTIFICATES_FILE` | PEM file of CA certificates to trust |

The last three need `--encrypted`. With a `+s` or `+ssc` URI, ddigraph ignores all four and
logs a warning. See [TLS Configuration Examples](#tls-configuration-examples).

#### Ingestion Tuning

| CLI Flag | Environment Variable | Description |
| ---------- | --------------------- | ------------- |
| `--chunk-size` | `DDIGRAPH_CHUNK_SIZE` | Nodes per chunk; each chunk is one write transaction |
| `--memory-limit` | `DDIGRAPH_MEMORY_LIMIT_MB` | Memory the parse may use for sorting, in MB (default: 256, at least 16) |
| `--engine` | `DDIGRAPH_ENGINE` | Which code reads a DDI XML file: `auto` (default), `lxml` or `rust`, the engine of `ddigraph-core`. See [The Rust engine](../advanced/rust-engine.md#which-engine-reads-a-file) |
| `--store` | `DDIGRAPH_USE_STORE` | Load through the store, and send Neo4j the delta |
| `--store DIR` | `DDIGRAPH_STORE_DIR` | The store's folder (default: `ddigraph-store`) |
| `--strict-parsing` | `DDIGRAPH_STRICT_PARSING` | Refuse XML syntax errors, and a file in which two elements claim one key, before writing |
| `--tune xml_huge_tree=true` | `DDIGRAPH_XML_HUGE_TREE` | Lift the XML size limits, for files you trust. See [Untrusted and large files](#untrusted-and-large-files) |
| `--dry-run` / `--validate-only` | `DDIGRAPH_DRY_RUN` | Parse without writing |
| `--replace` | `DDIGRAPH_REPLACE` | Purge the dataset first, for every format |

`--resolve` has no environment variable.

#### Logging

| CLI Flag | Environment Variable | Description |
| ---------- | --------------------- | ------------- |
| `--log-level` | `DDIGRAPH_LOG_LEVEL` | Logging verbosity (`DEBUG`, `INFO`, etc.) |

## TLS Configuration Examples

There are two ways to turn TLS on. Pick one; they do not mix.

- **The URI scheme.** `neo4j+s://` and `bolt+s://` use TLS and trust the system CAs.
  `neo4j+ssc://` and `bolt+ssc://` use TLS and accept any certificate, self-signed ones
  included. The scheme sets everything, so ddigraph ignores the four TLS options with a
  `+s` or `+ssc` URI and logs a warning.
- **The TLS options.** Keep a `bolt://` or `neo4j://` URI and pass `--encrypted`. Then
  `--trusted-certificates-file` or `--trusted-certificates` says which certificates to
  trust. Without `--encrypted`, the other three are ignored with a warning.

```bash
# AuraDB: the +s scheme turns TLS on and trusts the system CAs
DDIGRAPH_NEO4J_URI=neo4j+s://<your-aura-host> \
  ddigraph bootstrap

# Private deployment whose certificate is signed by your own CA
DDIGRAPH_NEO4J_URI=bolt://neo4j.internal:7687 \
DDIGRAPH_ENCRYPTED=true \
DDIGRAPH_TRUSTED_CERTIFICATES_FILE=/etc/ssl/certs/private-ca.pem \
  ddigraph load /path/to/codebook.xml --dataset-id demo

# Quick test against a self-signed certificate. +ssc checks nothing,
# so keep it off untrusted networks.
DDIGRAPH_NEO4J_URI=neo4j+ssc://neo4j.internal:7687 \
  ddigraph bootstrap
```

A bad TLS setting stops the command before it connects, with a message that starts
`TLS settings:`. This happens for an unknown trust policy, a certificate file that
cannot be read, a policy that contradicts the file, or `--verify-hostname` with
`TRUST_ALL_CERTIFICATES`.

## Retries

Each chunk is one managed write transaction, which the Neo4j driver
retries on transient errors, such as a lost leader or a deadlock. There is
no setting for it. A chunk is checked before its transaction starts, so a
chunk the mapping spec refuses writes nothing; the chunks before it stay
written. Load the file again to finish: each node is merged on its key.

## Combined Examples

Copy/pasteable snippets for common operational setups:

```bash
# Strict parsing, larger chunks, and the highest declared versions
ddigraph load /path/to/codebook.xml --dataset-id demo \
  --strict-parsing --chunk-size 500 --resolve latest-declared

# Load DDI-L FragmentInstance after the schema bootstrap
ddigraph bootstrap
ddigraph load /path/to/questionnaire.xml --chunk-size 300

# Validate DDI-L file without writing
ddigraph load /path/to/questionnaire.xml --dry-run --json
```

## Behavior Notes

- **Format auto-detection**: When `--format auto` (the default), the CLI first looks at the
  file extension. `.ttl`, `.turtle`, `.nt`, `.n3`, `.jsonld`, `.json`, `.rdf` and `.owl` files
  are read as RDF. Any other file is read as XML, and its root element says whether it is
  Codebook, DDI-L or CDI. Any other root stops the command. See
  [Format Detection](#format-detection). To load RDF/XML saved as `.xml`, pass `--format rdf`.
- **Dataset ID validation**: `--dataset-id` is optional for every flavor. It defaults to the
  file name without its extension, with spaces turned into underscores, and it names the
  dataset that `--replace` purges. A blank one is refused.
- **Dry-run**: `--dry-run` parses the file and counts what it would write. It never connects
  to Neo4j, so it does not check the server, the credentials or the database.
- **Dry-run and replace**: `--dry-run` skips the purge that `--replace` asks for, so no data is
  modified.
- **Strict vs. forgiving parsing**: Default forgiving mode enables XML recovery to stream past
  malformed markup. Enable `--strict-parsing` to fail fast on syntax errors. A file with 100
  or more syntax errors fails in forgiving mode too, unless `DDIGRAPH_XML_HUGE_TREE` is on.
  See [Untrusted and large files](#untrusted-and-large-files).
- **Key conflicts**: When two elements of a file claim the same key, such as two Codebook
  elements with one ID, the first one is kept and the other is skipped. Everything under the
  skipped element is skipped with it. The load goes on, logs a warning, and counts the
  skipped elements in `conflicts`. With `--strict-parsing`, the file is refused before
  anything is written or purged.

See [Architecture](../user-guide/architecture.md) and [DDI-L FragmentInstance](../user-guide/fragments.md) for design context.
