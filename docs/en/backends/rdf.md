---
description: >-
  Export DDI as Turtle, JSON-LD, N-Triples or RDF/XML using a vocabulary aligned to DISCO, SKOS and XKOS, and read it back.
---

# RDF and SPARQL

ddigraph reads and writes RDF. You can turn a DDI file into Turtle,
JSON-LD, N-Triples or RDF/XML, check it against SHACL shapes, and read it
back again.

To describe your studies for a data portal instead, write a DCAT-AP
record. See [DCAT-AP Records](../user-guide/dcat-ap.md).

## Install

RDF support is an optional extra:

```bash
pip install "ddigraph[rdf]"
```

Add SHACL validation with:

```bash
pip install "ddigraph[shacl]"
```

## Export a file

No database is needed. The `export` command reads DDI and writes a file:

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
```

It works on all three DDI flavors: Codebook, Lifecycle, and CDI. Other
formats are `ntriples`, `jsonld`, `rdfxml`, `json` and `csv`. The `json`
and `csv` formats need no extra at all.

From Python:

<!-- runnable -->

```python
import ddigraph

result = ddigraph.export("survey.xml", "survey.ttl", format="turtle")
print(result.nodes, "nodes,", result.triples, "triples")
```

## The vocabulary

Every graph uses one namespace, and that namespace has its own version:

```text
https://pbisson44.github.io/ddigraph/ns/1.0/
```

The version belongs to the vocabulary, not to the package. It changes only
when a term changes meaning, so a query you write today keeps working.

That IRI resolves. Open it and you get the
[vocabulary reference](../ns/1.0.md), with
[vocabulary.ttl](../ns/vocabulary.ttl) beside it — every class and
predicate, generated from the mapping spec that also drives the exporter.

### Published terms come first

Where the DDI Alliance or the wider linked-data world already has a term,
ddigraph uses it. That is what lets your data join to other people's data.

| DDI concept | RDF class |
| --- | --- |
| Study, StudyUnit | `disco:Study` |
| Variable | `disco:Variable` |
| Question, QuestionItem | `disco:Question` |
| Universe | `disco:Universe` |
| DataFile | `disco:DataFile` |
| CodeList, CodeScheme | `skos:ConceptScheme` |
| Category, Concept | `skos:Concept` |
| StatisticalClassification | `skos:ConceptScheme` |
| ClassificationItem | `skos:Concept` |
| ClassificationLevel, CategoryGroup | `xkos:ClassificationLevel` |
| Correspondence tables | `xkos:Correspondence` |
| Dataset, DataSet | `dcat:Dataset` |
| Organization | `foaf:Organization` |

[DISCO][disco] is the DDI Alliance's own RDF vocabulary, built from DDI
Codebook and DDI Lifecycle. [XKOS][xkos] extends SKOS for statistical
classifications. The same rules apply to the DDI-CDI types: a
`CDIStatisticalClassification` is a `skos:ConceptScheme` too.

ddigraph has about 250 node types and DISCO defines 16 classes. Everything
with no published equivalent gets a term in the ddigraph namespace.

### Every node carries two types

A node gets the published class *and* a ddigraph class:

```turtle
<urn:ddi:ie.cso:q-4711:1.0.0>
    a disco:Question , ddigraph:QuestionItem ;
    rdfs:label "Main activity status"@en-IE ;
    ddigraph:key "..." .
```

The published class is what other tools read. The ddigraph class says which
DDI type it really was. Both `Question` and `QuestionItem` map to
`disco:Question`, so without the second type you could not tell them apart
again. `ddigraph:key` is the node's key, the same in every backend.

A DDI-CDI node also carries its class from the DDI-CDI 1.0 ontology. So a
`CDICategory` is a `cdi:Category` too:

```turtle
<urn:ddi:example.org:cat-1:1> a cdi:Category , skos:Concept , ddigraph:CDICategory .
```

The `cdi:` prefix stands for
`http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/`. Every CDI type has
its class, except `CDIGenericEntity`. It holds elements of many classes, and
its `entity_type` names each one.

### Predicates

Each relationship is written as the triple `start ddigraph:{type} end`. Its
name is `lowerCamelCase`, so a `HAS_CONSTRUCT` edge becomes
`ddigraph:hasConstruct`. Where a published predicate exists, the export
writes that triple too, beside the ddigraph one:

| Graph relationship | Published predicate |
| --- | --- |
| `USES_CONCEPT` | `disco:concept` |
| `ASKED_AS`, `ASKS_QUESTION`, `USES_QUESTION_ITEM` | `disco:question` |
| `USES_CODELIST` | `disco:responseDomain` |
| `IN_UNIVERSE` | `disco:universe` |
| `IN_FILE` | `disco:dataFile` |
| `INSTRUMENT_FOR` | `disco:instrument` |
| `REPRESENTS` | `disco:representation` |
| `BASED_ON` | `disco:basedOn` |
| `IN_SCHEME` | `skos:inScheme` |
| `HAS_CATEGORY` | `skos:inScheme`, from the category to its code list |
| `HAS_CODE`, `HAS_CONCEPT`, `HAS_CLASSIFICATION_ITEM` | `skos:inScheme`, from the member |
| `IS_SUCCESSOR_OF` | `xkos:follows` |
| `IS_PREDECESSOR_OF` | `xkos:follows`, from the end |
| `HAS_CONCEPT_MAP` | `xkos:madeOf` |
| `HAS_SOURCE` | `xkos:sourceConcept`, from a concept map |
| `HAS_TARGET` | `xkos:targetConcept`, from a concept map |
| `PART_OF` | `dcterms:isPartOf` |

"From the member" means the published triple runs the other way: the
member is `skos:inScheme` its scheme. A category is `skos:inScheme` its
code list even when its code has an ID, and so sits between the two as a
node. Many DDI-CDI classes have a `HAS_SOURCE` and a `HAS_TARGET`. Only a
concept map's are XKOS terms, since a correspondence table's source is a
level, not a concept. Each node is also `dcterms:isPartOf` the Dataset
node of its file.
[SKOS and XKOS](../advanced/skos-xkos.md) has the whole mapping.

A DDI-L text keeps each of its languages as a literal of its own, under
the text's one predicate: `skos:prefLabel "Yes"@en, "Oui"@fr`. A text
with no language is a plain literal. [The vocabulary](../ns/1.0.md#texts-in-several-languages)
gives the rules.

A DDI-L item's own `r:UserID` elements are `ddigraph:UserID` resources,
which it links with `ddigraph:userId`. Each has a `ddigraph:userIdValue`
and, when it has a type, a `ddigraph:userIdType`. See
[User IDs](../ns/1.0.md#user-ids).

### Subject IRIs

A node's IRI is its identity, written as text. A DDI URN is used as-is:

```text
urn:ddi:ie.cso:q-4711:1.0.0
```

A URN is already unique worldwide, so nothing is gained by minting a new
IRI. A Codebook record has no URN, so its IRI is its ID scoped to its
dataset, `urn:ddigraph:scoped:{dataset}:{id}`. An element with no ID at
all gets a `urn:ddigraph:derived:...` IRI. Each part is percent-encoded,
so two nodes never share an IRI. [Node Identity](../user-guide/identity.md)
has the details.

### What the export adds

A few resources describe the graph itself, so that `read_graph` can rebuild
it exactly:

- **The Dataset node** stands for the file, as a `dcat:Dataset`.
- **A `ddigraph:Membership`** per node says which dataset holds it, and
  where in the file it was read: `ddigraph:member`, `ddigraph:dataset`,
  `ddigraph:source`, `ddigraph:flavor` and `ddigraph:line`.
- **An `rdf:Statement`** per relationship names its subject, predicate and
  object, and carries `ddigraph:ordinal` (its place in an ordered list) and
  `ddigraph:resolution` (how the reference found its end).
- **A stub**, a node that stands in for a reference the file could not
  resolve, carries `ddigraph:unresolvedReason`. The reference keeps its
  triple, and no other node has that predicate. See
  [References to items not in the file](../ns/1.0.md#references-to-items-not-in-the-file).
- **A list property**, such as `external_references`, is one `rdf:List`, in
  order.

[Module 8](../curriculum/module-08-linked-data.md) of the course shows each of them in an export.

## Code lists are SKOS

Code lists and categories are the part of DDI most likely to be useful
outside DDI. They come out as proper SKOS. From the DDI-L fixture, with
some triples left out:

```turtle
<urn:ddi:test.org:cl1:1.0> a skos:ConceptScheme,
        ddigraph:CodeList ;
    skos:prefLabel "Age Groups" ;
    ddigraph:hasCategory <urn:ddi:test.org:cat1:1.0> ;
    ddigraph:key "ed724a635f0c9de06038268d82ca19eb" .

<urn:ddi:test.org:cat1:1.0> a skos:Concept,
        ddigraph:Category ;
    skos:inScheme <urn:ddi:test.org:cl1:1.0> ;
    skos:prefLabel "Under 18" ;
    ddigraph:categoryLabel "Under 18" ;
    ddigraph:key "4fc41f4fb59acbab4031c11f34883242" .
```

Note the direction. The DDI file nests categories inside a code list, and
`ddigraph:hasCategory` keeps that direction. SKOS puts the link on the
member, as `skos:inScheme`, so that triple runs the other way.
`skos:member` belongs to `skos:Collection`, not to `skos:ConceptScheme`.

External references are one `rdf:List` of their values, in order, under
`ddigraph:externalReferences`. They are not `skos:exactMatch`, which would
say the node is the same thing as each reference.

## Query with SPARQL

Once a file is loaded into rdflib you can query it:

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

graph = rdflib.Graph().parse("survey.ttl", format="turtle")
rows = graph.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?category ?label ?scheme
    WHERE {
        ?category a skos:Concept ;
                  skos:prefLabel ?label ;
                  skos:inScheme ?scheme .
    }
""")

for category, label, scheme in rows:
    print(label, "in", scheme)
```

```text
Under 18 in urn:ddi:test.org:cl1:1.0
```

A plain triple has no order. To list a code list's categories in order,
read the `rdf:Statement` of each edge, which carries its ordinal:

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

graph = rdflib.Graph().parse("survey.ttl", format="turtle")
rows = graph.query("""
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?ordinal ?label
    WHERE {
        ?edge rdf:subject <urn:ddi:test.org:cl1:1.0> ;
              rdf:predicate ddigraph:hasCategory ;
              rdf:object ?category ;
              ddigraph:ordinal ?ordinal .
        ?category skos:prefLabel ?label .
    }
    ORDER BY ?ordinal
""")

for ordinal, label in rows:
    print(ordinal, label)
```

```text
0 Under 18
```

The same file loads into any triple store: Jena, GraphDB, Virtuoso,
Stardog, Blazegraph.

## Keep it in Oxigraph

[Oxigraph][oxigraph] is an RDF store with SPARQL built in. ddigraph can
write to one directly, with no file in between. Install the extra:

```bash
pip install "ddigraph[oxigraph]"
```

Open a store, write a file to it, and query it:

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens

lens = OxigraphLens("store")  # a folder; OxigraphLens() keeps the store in memory
lens.write(ir.parse("survey.xml", dataset_id="survey"), dataset_id="survey")

rows = lens.store.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?label
    WHERE {
        ?category a skos:Concept ;
                  skos:prefLabel ?label .
    }
""")
for row in rows:
    print(row["label"].value)
```

```text
Under 18
```

The store holds the same triples as a Turtle export, in its default graph.
The lens never reads or changes a named graph. Like every lens, it reads a
dataset back with `lens.read(dataset_id="survey")` and removes one with
`lens.purge("survey")`.

Each write, read and purge copies the store's default graph into memory.
So a call slows down as the store grows, to a few seconds at 100,000
triples. To fill a bigger store, export Turtle with `ddigraph export` and
load the file with Oxigraph's `Store.load`.

Oxigraph keeps a language tag in lower case. The lens gives it back in the
usual case, such as `en-US`, so a tag written as `EN` comes back as `en`.
Oxigraph also refuses a tag that is not valid BCP 47, such as `en-a`.

## Validate with SHACL

`ddigraph shapes` writes SHACL shapes for what the export writes. They are
generated from the mapping spec, so they cannot drift:

```bash
ddigraph shapes -o shapes.ttl --flavor lifecycle
```

There is one shape for each type of each flavor. It checks that a node has
exactly one `ddigraph:key`, that each property has at most one value of the
right datatype, and that each required property is there, unless the node
is a stub. A text may have one literal per language (`sh:uniqueLang`),
and at most one with no language. Each `ddigraph:userId` must be a
`ddigraph:UserID` with one value and at most one type. The shapes do not
check what an edge points at.

Pass `--flavor` when you validate real data. A file has exactly one flavor,
and 21 type names, such as `Category`, belong to both Codebook and
Lifecycle, with different properties. Without `--flavor`, a node of such a
type passes if it matches either flavor's shape.

<!-- runnable -->

```python
import pyshacl
import rdflib

import ddigraph
from ddigraph.rdf.shacl import shapes_graph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

data = rdflib.Graph().parse("survey.ttl", format="turtle")
conforms, _report_graph, report = pyshacl.validate(
    data, shacl_graph=shapes_graph(flavor="lifecycle")
)

print("conforms:", conforms)
assert conforms, report
```

RDF that ddigraph 0.5 exported does not conform. Export the DDI file again.

### Incremental validation (experimental)

!!! warning "Experimental"
    Incremental validation is new in 0.6.0, and it may change in any
    release. A full `pyshacl` run stays the reference.

A full SHACL run over a large graph takes seconds. But when you keep a
dataset in a [store](../user-guide/store.md), each new generation often
changes only a few nodes. `IncrementalReport`, in `ddigraph.rdf.shacl_inc`,
runs `pyshacl` once over the whole graph. Then `apply` takes a store delta
and the graph after it. It checks again only the nodes the delta touches:

- each node the delta adds, changes or removes;
- both ends of each relationship it adds or removes;
- the Dataset node.

It drops the old results of those nodes, and keeps the others.

**Why the results equal a full run.** Each shape checks one node, which it
finds by its type. It reads only that node's own triples: its types, key
and properties, and the cells of its lists. So the results of a node change
only when its own triples change, and the RDF lens changes them only for a
node that the delta names. A test checks this on 500 random deltas over the
test files and generated files. Some deltas break nodes, and later ones fix
them. After each delta, the results equal those of a full run.

A result is a `ShapeResult`: the focus node, the result path, the
constraint component, the severity and the source shape. These five name a
result in every run with the same shapes graph. A property shape is a blank
node, so compare with `shape_results(graph, report.shapes)`. The message and the value are left out. The message
changes between `pyshacl` versions. The value is often a blank node, such
as the head of a list, whose ID changes each time the graph is written.

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.rdf import RDFLens
from ddigraph.rdf.shacl_inc import IncrementalReport, shape_results
from ddigraph.store import Store


def graph_of(store, generation):
    lens = RDFLens()
    lens.write(store.read("survey", generation), dataset_id="survey")
    return lens.graph


store = Store("store")
chunks = list(ir.parse("survey.xml", dataset_id="survey"))
store.write("survey", chunks, memory_limit=2**26)
report = IncrementalReport(graph_of(store, 1), flavor="lifecycle")
print("results:", len(report.results))

# The next version of the file loses a required property.
for chunk in chunks:
    for node in chunk.nodes:
        if node.label == "QuestionItem":
            del node.properties["version"]
store.write("survey", chunks, memory_limit=2**26)

after = graph_of(store, 2)
results = report.apply(store.diff_rows("survey", 1, 2), after)
print("results:", len(results))
assert results == shape_results(after, report.shapes)
```

```text
results: 0
results: 1
```

The API has three parts:

- `IncrementalReport(graph, flavor=None)` runs `pyshacl` once. `flavor`
  scopes the shapes, as `ddigraph shapes --flavor` does. `report.results`
  holds the results, and `report.shapes` the shapes graph.
- `report.apply(rows, graph)` takes the rows of `Store.diff_rows` or
  `Store.changes`, and the graph after them, as the RDF lens writes it. It
  returns the new results and keeps them.
- `shape_results(graph, shapes)` is one full run, to compare with.

`apply` trusts the delta. If you change the graph some other way, make a
new report. When the graph holds several datasets that share nodes, write
them in the same order each time. A shared node takes its properties from
the dataset written last, so a new order can change a node that no delta
names. `apply` does not use the `focus_nodes` option of `pyshacl`: in
`pyshacl` 0.40, that option misses some results, such as a number in a text
property.

These times come from files that `ddigraph.bench.generate` writes, on a
Linux machine with 4 CPUs (Python 3.14, `pyshacl` 0.40.2). Each is the
median of 5 deltas, and each delta changes the name of some nodes:

| File | Triples | Full run | 1 node | 10 nodes | 100 nodes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codebook, 5,020 nodes | 105,212 | 3.4 s | 0.03 s | 0.03 s | 0.10 s |
| DDI-Lifecycle, 5,196 nodes | 105,963 | 3.8 s | 0.09 s | 0.10 s | 0.15 s |
| DDI-CDI, 5,151 nodes | 107,317 | 3.0 s | 0.02 s | 0.02 s | 0.07 s |

`pyshacl` reads the shapes again on each run, and the DDI-Lifecycle shapes
are the largest. So even one node costs more there.

## Read RDF back

RDF is an input format too. `read_graph` reads Turtle, JSON-LD, N-Triples
and RDF/XML that ddigraph wrote into the same stream the DDI parsers give:

<!-- runnable -->

```python
import ddigraph
from ddigraph.rdf.reader import read_graph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

nodes = [node for chunk in read_graph("survey.ttl") for node in chunk.nodes]
print(len(nodes), "nodes read back")
print(sorted({node.label for node in nodes}))
```

```text
7 nodes read back
['Category', 'CodeList', 'Dataset', 'Instrument', 'QuestionConstruct', 'QuestionItem', 'Sequence']
```

The round trip loses nothing. Export a file, read it back, export it again,
and you get the same triples.

`read_graph` follows a few rules:

- It reads **one dataset**. A file that holds several needs
  `dataset_id=`. `ddigraph.rdf.reader.datasets(graph)` lists the datasets
  an `rdflib` graph holds.
- It reads **only what ddigraph wrote**. It takes each node's identity from
  its IRI and never guesses. A file with no dataset, an IRI that is not an
  identity, a key that does not match its IRI, or two values where the
  export writes one, raises `ValueError`. So does RDF that ddigraph 0.5
  exported.
- It reads each edge from its `rdf:Statement`, not from the plain triples,
  and keeps any other triple you added out of the stream.

You can also load RDF straight into Neo4j. It goes into the dataset the
file holds:

```bash
ddigraph export survey.xml --format turtle -o out.ttl
ddigraph load out.ttl
```

## Build your own graph

`iter_graph` gives you the nodes and relationships directly, for any DDI
flavor. Use it when you want to drive a store ddigraph does not support.
A relationship names its ends by key, and each end comes before its
relationship. So keep each node's type as the nodes go past:

<!-- runnable -->

```python
from ddigraph import iter_graph
from ddigraph.urn import text

labels = {}
for chunk in iter_graph("cdi.xml"):
    for node in chunk.nodes:
        labels[node.key] = node.label
        print(node.label, text(node.identity))
    for edge in chunk.relationships:
        print(labels[edge.start], "-", edge.type, "->", labels[edge.end])
```

[disco]: https://rdf-vocabulary.ddialliance.org/discovery.html
[oxigraph]: https://github.com/oxigraph/oxigraph
[xkos]: https://rdf-vocabulary.ddialliance.org/xkos.html
