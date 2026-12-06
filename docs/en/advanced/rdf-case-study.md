# Case study: publishing a code list as linked data

A statistical agency has a labour force survey documented in DDI. Someone
outside the agency wants to know whether the survey's employment-status
categories mean the same thing as theirs.

Nothing in the DDI file answers that. This page walks through making it
answerable, using only the `ddigraph` command line and a small DDI file.

The test suite runs every code block below except the final load into
Neo4j. It runs them against `tests/fixtures/fragment_instance.xml`, a small
DDI-L file that ships with the repository. To follow along from a clone,
copy it first: `cp tests/fixtures/fragment_instance.xml survey.xml`.

## The starting point

The survey is a DDI-L file. Ask what is in it:

<!-- runnable -->

```bash
ddigraph detect survey.xml
```

## Step 1: turn it into RDF

<!-- runnable -->

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
sed -n '/^<urn:ddi:test.org:cat1:1.0>/,/ \.$/p' survey.ttl
```

After the export's summary, `sed` prints the one category:

```turtle
<urn:ddi:test.org:cat1:1.0> a skos:Concept,
        ddigraph:Category ;
    dcterms:identifier "urn:ddi:test.org:cat1:1.0" ;
    dcterms:isPartOf <urn:ddigraph:scoped:survey:%3Adataset> ;
    dcterms:publisher "test.org" ;
    owl:versionInfo "1.0" ;
    skos:inScheme <urn:ddi:test.org:cl1:1.0> ;
    skos:prefLabel "Under 18" ;
    ddigraph:categoryLabel "Under 18" ;
    ddigraph:ddiId "cat1" ;
    ddigraph:key "4fc41f4fb59acbab4031c11f34883242" .
```

Two things in that output matter.

The subject is the DDI URN. `urn:ddi:test.org:cat1:1.0` is the identifier
the agency already assigned. ddigraph does not invent a new one, so the
same object keeps the same name wherever it travels.

The category is a `skos:Concept`, and it points at its code list with
`skos:inScheme`. Any SKOS tool understands that, with no knowledge of DDI.

The rest is ddigraph's own record. `ddigraph:key` is the node's key in
every backend. `dcterms:isPartOf` names the Dataset node, which stands for
the file. The file also holds a `ddigraph:Membership` for each node and an
`rdf:Statement` for each edge, which keep where the node was read and the
order of the edges. [Module 8](../curriculum/module-08-linked-data.md) of the course shows them.

## Step 2: check it is what you think

The shapes come from the mapping spec, the same spec that gives the Neo4j
schema. They check each node's key, the type and number of each value, and
that every required property is there:

<!-- runnable -->

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
ddigraph shapes -o shapes.ttl --flavor lifecycle
python - <<'PY'
import pyshacl
import rdflib

data = rdflib.Graph().parse("survey.ttl", format="turtle")
shapes = rdflib.Graph().parse("shapes.ttl", format="turtle")
conforms, _graph, report = pyshacl.validate(data, shacl_graph=shapes)
print("conforms:", conforms)
assert conforms, report
PY
```

Send `shapes.ttl` along with the data and the recipient can run the same
check before trusting it.

## Step 3: answer the actual question

The original question was whether two code lists agree. That is a SPARQL
query now:

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")
graph = rdflib.Graph().parse("survey.ttl", format="turtle")

rows = graph.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?scheme ?label
    WHERE {
        ?concept skos:inScheme ?scheme ;
                 skos:prefLabel ?label .
    }
    ORDER BY ?label
""")

for scheme, label in rows:
    print(f"{label} -> {scheme}")
```

```text
Under 18 -> urn:ddi:test.org:cl1:1.0
```

Run the same query on the other agency's code list, and the labels can be
compared side by side. To record that two categories mean the same thing,
add a `skos:exactMatch` triple from one to the other. That is the link that
says "this category is the same as EuroVoc's", and it is what makes the
answer machine-checkable rather than a matter of reading two PDFs.

A Codebook file's external references are not such links. They come out as
one `rdf:List` of the reference strings, under `ddigraph:externalReferences`.

## Step 4: keep the graph

The RDF is not a dead end. It reads back:

<!-- runnable -->

```python
import ddigraph
from ddigraph.rdf.reader import read_graph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

labels = sorted({node.label for chunk in read_graph("survey.ttl") for node in chunk.nodes})
print("recovered types:", labels)
```

So a colleague can send you Turtle, and you can load it into Neo4j exactly
as if it had been the original XML. It goes into the dataset the file holds,
here `survey`:

```bash
ddigraph load survey.ttl
```

## Why the details matter

Two things in the output above are easy to get wrong, and both decide
whether the result is worth sending to anyone.

The predicate is a published term, not a relationship name. Where ddigraph
needs its own, such as `ddigraph:hasCategory`, it sits beside the published
one, in a namespace that resolves. Emitting `ddi:USES_CODELIST` would carry
a database convention into a format meant for exchange, and no consumer
would recognise it.

The subject keeps its URN intact. Flattening
`urn:ddi:test.org:cat1:1.0` into something like
`urn_ddi_test.org_cat1_1.0` destroys the one identifier the DDI world
already agrees on.

Get either wrong and the file still parses — it simply joins to nothing.
