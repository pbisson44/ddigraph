# Glossary

Plain-language definitions of every technical term used in the ddigraph documentation.
If you see a word in these docs that you don't understand, look it up here.

---

## A

### Adapter / Adapter Pattern

An **adapter** is a piece of code that connects two things that don't speak the same language.
In ddigraph, an adapter takes the graph that the DDI parser produces and writes it to a
specific database. ddigraph calls its adapters **lenses** (see **Lens**). For example,
`Neo4jLens` writes the graph to Neo4j, while `NetworkXLens` writes it to a NetworkX graph in
memory.

The **adapter pattern** is the design approach that makes this work: the parser doesn't care
which database you use — it just produces data, and the adapter handles the rest.

### Asynchronous (async)

**Asynchronous** code can wait for one thing, such as a network reply, while it does
another. Python's `async`/`await` keywords control this behavior.

ddigraph's loads are synchronous. `ddigraph.aload()` and `ddigraph.abootstrap()` are for
async programs: they run the same code in a worker thread, so the program does not block
while a load runs.

---

## B

### Batch writing

**Batch writing** means sending many records to the database in a single trip instead of
one record at a time.

Imagine mailing 100 letters: you could make 100 trips to the post office, or put them all
in one box and make 1 trip. Batch writing is the second approach. ddigraph uses Cypher's
`UNWIND` clause to batch writes, which can be 10–100 times faster than writing one record
at a time. See also **Chunk**.

---

## C

### Chunk

A **chunk** is a batch of nodes and relationships from one file. ddigraph reads a file as
a stream of chunks, and writes each chunk to Neo4j in one transaction. `--chunk-size`
sets the number of nodes per chunk (200 by default).

### Codebook (DDI Codebook)

**DDI Codebook** is one of the three main DDI XML formats ddigraph reads, with DDI-L and
DDI-CDI. ddigraph also reads two experimental ones (see **Frontend**). Codebook is the
oldest and simplest of them. It describes a survey dataset with a central `Dataset` node
connected to variables, questions, and code lists.

Use DDI Codebook if your XML file has a root element like `<codeBook>` or `<codebook>`.

### Conflict

A **conflict** is an element dropped because an earlier element of the same file had the
same key, such as two Codebook elements with one `ID`. The first one is kept. A load
counts conflicts, and `--strict-parsing` refuses a file that has any. See
[Node identity](../user-guide/identity.md#conflicts-and-strict-parsing).

### Cypher

**Cypher** is the query language used by Neo4j — similar to SQL, but designed for graphs
instead of tables.

In SQL you write `SELECT * FROM users WHERE name = 'Ada'`. In Cypher you write
`MATCH (u:User {name: 'Ada'}) RETURN u`. Cypher uses visual patterns like `(node)-[:RELATIONSHIP]->(other)`
to express how data is connected. You don't need to know Cypher to use ddigraph's CLI,
but it helps when you want to explore your data in Neo4j Browser.

---

## D

### Dataset

A **dataset** is what one load writes. Each one has a `Dataset` node, named by its
`dataset_id`: the `--dataset-id` you give, or the file name. Every node of the load
joins it with an `IN_DATASET` relationship. A node that two loads share is in both
datasets.

### DDI

**DDI** stands for *Data Documentation Initiative*. It is an international standard for
describing social science survey data — things like questionnaires, variables, and code lists.
DDI files are XML files that contain the metadata (descriptions) for a dataset, not the data
itself.

### DDI-CDI

**DDI-CDI** (DDI Cross-Domain Integration) is the newest version of the DDI standard.
It can describe a wider range of data types, including administrative data and linked data.
ddigraph reads DDI-CDI with `ddigraph.ir.parse()`, and loads it into Neo4j like any other
flavor.

### DDI-L (DDI Lifecycle)

**DDI-L** (DDI Lifecycle, version 3.x) is a more complex DDI format that supports reusable
components called *fragments*. Each fragment is an independent piece of metadata that can
be referenced by other fragments.

ddigraph loads a DDI-L file whose root element is `<FragmentInstance>`, which holds
`<Fragment>` elements. A `<DDIInstance>` root is DDI-L too: ddigraph detects it as
`lifecycle`, and `ddigraph validate` checks it against the DDI-L schema. But it does not
load, since only a `FragmentInstance` does. A root ddigraph does not know raises an error.

---

## F

### Fragment / FragmentInstance

A **fragment** in DDI-L is a single reusable unit of metadata — for example, one question,
one variable, or one concept. Fragments can reference other fragments by their agency, ID
and version.

A **FragmentInstance** is a DDI-L XML file that packages many fragments together.
ddigraph loads these with `ddigraph load` or `ddigraph.load()`, like every other flavor.

### Frontend

A **frontend** reads one DDI flavor and turns it into the graph IR. ddigraph has three for
the stable flavors: `ddigraph.ir.codebook`, `ddigraph.ir.lifecycle` and `ddigraph.ir.cdi`.
`ddigraph.ir.parse()` detects these flavors and picks the right one.

It also has two experimental ones, for standards that are not final:
`ddigraph.ir.lifecycle4` (DDI-Lifecycle 4.0) and `ddigraph.ir.cdi11` (DDI-CDI 1.1). They are
never detected, so you must name the flavor, such as `flavor="lifecycle4"`. See
[Experimental flavors](cli.md#experimental-flavors).

---

## G

### Graph database

A **graph database** stores data as nodes (things) and relationships (connections between
things), instead of tables and rows.

A relational database says: "A survey has many variables" using a foreign key.
A graph database says: "The `Survey` node is connected to a `Variable` node via a
`HAS_VARIABLE` arrow." Graph databases make complex queries — like "find all questions
linked to this concept through three hops" — much faster and simpler.

ddigraph supports Neo4j (a graph database), but also PostgreSQL and DuckDB, RDF, Oxigraph,
Gremlin, NetworkX, pandas and an in-memory lens.

### Graph IR

The **graph IR** (intermediate representation) is the graph ddigraph reads from a file,
before any database sees it: a stream of chunks of `Node` and `Relationship` values,
defined in `ddigraph.ir.model`. Every load, export, preview and backend reads the same IR,
so they agree.

---

## I

### Identity

A node's **identity** says which DDI object it stands for. It is a DDI URN, an ID scoped to
its dataset, or, for an element without an ID, an identity derived from its parent and its
content. Each node stores its text form in `identity`. See
[Node identity](../user-guide/identity.md).

### iterparse

**iterparse** is a streaming XML parser. Instead of loading an entire XML file into
memory at once, iterparse reads one element at a time, processes it, and throws it away.

This matters for large files. A program that loads a 5 GB DDI file all at once can run
out of memory. When ddigraph reads with lxml, it uses lxml's `iterparse`. It sorts what it
reads within a memory limit, `memory_limit` (256 MB by default), and writes the rest to
temporary files. It reads the whole file before the first chunk comes out. See
[Large files](../advanced/bulk-import.md#large-files).

libxml2, the parser under lxml, also has size limits, such as how deep elements may nest.
A file past a limit raises `XMLLimitError`. `DDIGRAPH_XML_HUGE_TREE=true` lifts the
limits, for files you trust. See [Very large XML files](configuration.md#very-large-xml-files).

---

## K

### Key

A node's **key** is a hash of its identity: 32 hex characters, unique in the graph. A load
merges each node on its key, and `ddigraph bootstrap` makes it unique with one constraint.

### Knowledge graph

A **knowledge graph** is a graph database that represents facts about a domain — who is
connected to what, and why. In ddigraph, your DDI metadata becomes a knowledge graph:
you can ask questions like "what concepts are covered by this instrument?" or "which
variables share the same code list?" by traversing the graph.

---

## L

### Lens

A **lens** writes the graph IR to one backend and can read it back. ddigraph ships lenses
for Neo4j, PostgreSQL and DuckDB (`SQLLens`), RDF, Oxigraph, NetworkX and pandas, in
`ddigraph.lens`. It also ships `MemoryLens`, which keeps the graph in memory and needs no
extra. A lens has four methods: `ddl()`, `write()`, `purge()` and `read()`. See
[Custom Adapters](../user-guide/adapter.md).

---

## M

### Mapping spec

The **mapping spec** (`ddigraph.mm`) is the one place the graph model is written down:
every label, the properties it owns, and every relationship type. The Neo4j schema, the
SHACL shapes and the RDF vocabulary are generated from it.

### MERGE (Neo4j)

**MERGE** is a Cypher operation that means "find this node/relationship if it exists,
or create it if it doesn't." It is like an *upsert* in SQL.

ddigraph uses MERGE on each node's key, so running `ddigraph load` twice on the same file
doesn't create duplicate nodes. The second run finds the existing nodes and updates them
instead of creating new ones.

---

## N

### Node

In a graph, a **node** is a single item or entity — like a row in a table.
In ddigraph, examples of nodes include `Variable`, `QuestionItem`, `Concept`, and `Dataset`.
Each node has the label `DDINode` and a type label, and properties (like `key`, `ddi_id`,
`name` and `label`) that describe it.

### Relationship

In a graph, a **relationship** is a named, directed connection between two nodes —
like a foreign key, but with a direction and a name.
For example: `(Question)-[:BELONGS_TO]->(Instrument)` means "this question belongs to
this instrument."

---

## P

### Protocol (Python)

In Python, a **Protocol** is a way to define what methods a class must have, without
making that class inherit from anything.

Think of it as a job description: "To be a lens, your class must have `ddl()`,
`write()`, `purge()` and `read()` methods." Any class that has these methods qualifies — it
doesn't need to be a subclass of anything. This is sometimes called *structural subtyping*
or *duck typing*.

In ddigraph, `ddigraph.lens.Lens` is a Protocol that defines the interface every lens must
implement.

---

## S

### Schema / Schema bootstrap

A **schema** in Neo4j is the set of indexes and constraints that make queries fast and
data consistent. For example, ddigraph's constraint says "every `DDINode` must have a
unique `key`."

**Schema bootstrap** is the process of creating these indexes and constraints before
you start loading data. In ddigraph, you run `ddigraph bootstrap` to do this.
It is safe to run multiple times — if the schema already exists, nothing changes.

### Streaming parser

A **streaming parser** processes a file piece by piece, rather than loading the whole
file into memory at once. See also: **iterparse**.

### Stub

A **stub** is a node that stands in for the end of a reference the file could not
resolve, such as a version the file does not declare. It has the label `Unresolved` and an
`unresolved_reason`. A later load of the real node fills it in place. See
[Node identity](../user-guide/identity.md#stubs).

---

## U

### UNWIND (Cypher)

**UNWIND** is a Cypher clause that takes a list of items and processes each one as a
separate row. ddigraph uses UNWIND to send many records to Neo4j in a single query
("here are 500 variables, create all of them at once") instead of sending one query
per record.

This is the main reason ddigraph's batch writing is fast. Instead of 500 round trips
to the database, there is 1.

### URN

A **URN** (Uniform Resource Name) is a name that identifies something without saying where
it is. A DDI URN has the form `urn:ddi:{agency}:{id}:{version}`. Every DDI-L fragment has
one, and ddigraph uses it as the node's identity.
