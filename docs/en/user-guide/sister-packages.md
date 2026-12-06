---
description: >-
  ddigraph's sister packages: ddi-l writes, edits, checks and lints DDI
  Lifecycle XML, and ddi2sdmx turns DDI into SDMX. Which package does what,
  how to make a FragmentInstance that ddigraph loads, and how to find the
  DDI question behind an SDMX component.
---

# Use ddigraph with ddi-l and ddi2sdmx

ddigraph has two sister packages, by the same author. Each one works on a
different step:

- **[ddi-l](https://pbisson44.github.io/ddi-l/latest/) works on the DDI
  file.** It writes DDI Lifecycle 3.3 and edits it. It checks the file
  against the DDI schemas, and its lint finds problems the schemas miss.
- **ddigraph works on the graph.** It reads DDI Codebook, DDI-L and DDI-CDI
  files. It writes them to Neo4j, RDF, SQL tables, NetworkX or pandas, where
  you query across files and studies.
- **[ddi2sdmx](https://pbisson44.github.io/ddi2sdmx/) turns the DDI file
  into SDMX.** It writes the codelists, concepts, data structure and
  dataflow that an SDMX registry loads. It also writes down where each one
  came from.

None of them needs the others. They meet at the DDI file, and at the URN
that names each DDI item, `urn:ddi:agency:id:version`. ddigraph names its
nodes by it, and ddi2sdmx names its sources by it.

## Which package to use

| You want to | Use |
| ----------- | --- |
| Write a new DDI-L study, from Python or from spreadsheets | ddi-l |
| Fix or edit a DDI-L file | ddi-l |
| Check a file against the DDI schemas | any of the three: `ddi validate`, `ddigraph validate` or `ddi2sdmx convert --validate-input` |
| Find what the schemas miss | ddi-l: `ddi lint` |
| Turn a `DDIInstance` into a `FragmentInstance` | ddi-l: `ddi to-fragment` |
| Load DDI Codebook, DDI-L or DDI-CDI into a graph | ddigraph |
| Query across files and studies | ddigraph |
| Export the graph as RDF, JSON, CSV or Arrow | ddigraph |
| Turn a study into SDMX structures | ddi2sdmx |
| Find the DDI question behind an SDMX component | ddi2sdmx's provenance, with ddigraph's RDF |

```mermaid
flowchart LR
    A["Spreadsheets, scripts,<br>other tools"] --> B["ddi-l<br>write and edit"]
    B --> C["ddi-l<br>validate and lint"]
    C --> D["ddi-l<br>to-fragment"]
    D --> E["ddigraph<br>load or export"]
    E --> F[("Neo4j, RDF, SQL,<br>NetworkX, pandas")]
    C --> G["ddi2sdmx<br>convert"]
    G --> H[("SDMX structures<br>and provenance")]
    H -.-|"same DDI URNs"| F
```

## Load a DDIInstance

ddigraph loads a DDI-L file only when its root is `<FragmentInstance>`. See
[Only FragmentInstance loads](fragments.md#only-fragmentinstance-loads).
Many tools write a `<DDIInstance>` instead, where a study holds its items
inline. ddi-l does too, when it saves a study.

ddi-l converts such a file. Each item moves to a `<Fragment>` of its own,
and a reference takes its place. Every agency, ID and version is kept, so
each reference still finds its item. From the command line:

```bash
pip install "ddi-l>=0.2.2"
ddi validate study.xml
ddi to-fragment study.xml -o study-fragment.xml
ddigraph load study-fragment.xml --dataset-id study
```

From Python, with both packages installed:

```python
import ddi_l as ddi
import ddigraph

ddi.read_ddi("study.xml").to_fragment().save("study-fragment.xml")
result = ddigraph.export("study-fragment.xml", "study.json", format="json")
print(result.nodes, "nodes,", result.relationships, "relationships")
```

The conversion works on DDI 3.3. ddi-l checks and lints DDI 3.1 and 3.2
files too, but it does not convert them. ddi-l's page
[Convert a study into fragments](https://pbisson44.github.io/ddi-l/latest/colectica/#convert-a-study-into-fragments)
has the details.

## Build a study, then load it

ddi-l can also write the study in the first place. This builds a small
survey, checks it and saves it as a `FragmentInstance`:

```python
import ddi_l as ddi

survey = ddi.new_study(title="Pet survey", agency="example.org")
question = survey.add_question(text="How many pets live in your home?", label="Pet count question")
survey.add_variable(name="PetCount", question=question, label="Number of pets")

print(survey.validate(), survey.lint())  # [] []: no problems
survey.to_fragment().save("pets-fragment.xml")
```

`ddigraph preview pets-fragment.xml` then shows the graph it becomes:

```text
Nodes: 8   Relationships: 8

Node types
  DataCollection  1
  Dataset         1
  LogicalProduct  1
  QuestionItem    1
  QuestionScheme  1
  StudyUnit       1
  Variable        1
  VariableScheme  1

Relationships
  (DataCollection)-[:IN_QUESTION_SCHEME]->(QuestionScheme)  1
  (Dataset)-[:HAS_ENTRY_POINT]->(StudyUnit)  1
  (LogicalProduct)-[:IN_VARIABLE_SCHEME]->(VariableScheme)  1
  (QuestionScheme)-[:ASKS_QUESTION]->(QuestionItem)  1
  (StudyUnit)-[:HAS_DATA_COLLECTION]->(DataCollection)  1
  (StudyUnit)-[:LOGICALPRODUCT]->(LogicalProduct)  1
  (Variable)-[:REFERENCES_QUESTION]->(QuestionItem)  1
  (VariableScheme)-[:REFERENCES_VARIABLE]->(Variable)  1
```

## Check a file before you load it

`ddigraph validate` checks a file against the DDI schema. A file can pass and
still be wrong. ddi-l's lint looks further. For example:

- `ddi.reference.integrity` reports a reference to an item the file does not
  hold. In the graph, that reference would end at a stub.
- `text.placeholder-unresolved` reports template text left in place, such as
  `[insert date]`.
- `colectica.flow.unreachable` reports a question that no respondent
  reaches.

```bash
ddi lint study.xml
```

ddi-l's [lint rule reference](https://pbisson44.github.io/ddi-l/latest/lint-rules/)
lists every rule.

## Turn the study into SDMX

ddi2sdmx converts the variables of a data file. So the DDI-L file must
describe one in a `PhysicalInstance`, or ddi2sdmx stops with
`No PhysicalInstance elements found`. ddi-l adds one with `add_item()`.

This adds a coded question and the data file to the survey above. Then it
saves the study twice: as a `DDIInstance` and as a `FragmentInstance`.

```python
from ddi_l.models.logicalproduct import Category
from ddi_l.models.physical import PhysicalInstance

regions = survey.add_code_list(name="Region codes", label="Region codes")
for value, name in [("1", "North"), ("2", "South")]:
    regions.add_code(value, survey.add_item(Category, name=name, label=name))
where = survey.add_question(text="Where do you live?", label="Region question")
survey.add_variable(name="Region", question=where, label="Region").set_coded(regions)

# ddi2sdmx converts the variables of a data file: describe the file.
data_file = survey.add_item(PhysicalInstance, name="Pet survey 2026")
data_file.set_data_file("https://example.org/pets-2026.csv")

print(survey.validate(), survey.lint())  # [] []: no problems
survey.save("pets.xml")
survey.to_fragment().save("pets-fragment.xml")
```

Then convert it:

```bash
ddi2sdmx convert --physical pets.xml --agency EXAMPLE \
    --output-sdmx pets_DSD.xml --output-prov pets_prov.ttl
```

```text
--- Conversion summary ---
Input          : DDI-L 3.3
Variables      : 2
Codelists      : 1
Dimensions     : 1
Attributes     : 1
Questions linked: 2
```

The coded `Region` becomes the dimension `REGION`, with the codelist
`CL_REGION_CODES`. `PetCount` becomes the attribute `PETCOUNT`. ddi2sdmx's
[mapping page](https://pbisson44.github.io/ddi2sdmx/concepts/mapping/)
says why. `pets_prov.ttl` is the provenance. It says which DDI item each
SDMX item came from, by its DDI URN.

## Find the question behind an SDMX component

ddigraph's RDF names each node by its DDI URN, the same URN the provenance
uses. Put both files in one RDF graph, and a query goes from each SDMX
component to the DDI variable it came from. Then it goes on to that
variable's question.

ddigraph loads DDI-L only as a `FragmentInstance`, so export the fragment
file. ddi-l kept every agency, ID and version when it wrote it, so its URNs
are the ones in `pets.xml`:

```bash
ddigraph export pets-fragment.xml -o pets.ttl --format turtle
```

Save this query as `trace.rq`:

```sparql
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX ddi2sdmx: <https://ddi2sdmx.example.org/prov#>
SELECT ?type ?component ?question WHERE {
  ?component prov:wasDerivedFrom ?variable ;
             ddi2sdmx:sdmxType ?type .
  ?variable ddigraph:referencesQuestion/disco:questionText ?question .
  FILTER (?type IN ("Dimension", "DataAttribute"))
}
ORDER BY ?type
```

Then run it with rdflib, which `ddigraph[rdf]` installs:

```python
from pathlib import Path

from rdflib import Graph

graph = Graph()
graph.parse("pets.ttl")  # ddigraph's graph of the study
graph.parse("pets_prov.ttl")  # where each SDMX item came from
for row in graph.query(Path("trace.rq").read_text()):
    print(*row, sep="  ")
```

```text
DataAttribute  urn:sdmx:org.sdmx.infomodel.datastructure.DataAttribute=EXAMPLE:PETS(1.0.0).PETCOUNT  How many pets live in your home?
Dimension  urn:sdmx:org.sdmx.infomodel.datastructure.Dimension=EXAMPLE:PETS(1.0.0).REGION  Where do you live?
```

For many conversions, `ddi2sdmx prov load` keeps them all in one store, and
`ddi2sdmx prov query` runs the same query. ddi2sdmx's page
[Use ddi2sdmx with ddi-l and ddigraph](https://pbisson44.github.io/ddi2sdmx/guide/sister-packages/)
shows how.

In Neo4j, `ddigraph load` keeps each DDI-L node's URN in its `urn`
property, which `ddigraph bootstrap` indexes. So the provenance can link the
SDMX nodes you load to their DDI variables by URN, not by name. See
[Match by URN with ddi2sdmx](../advanced/interoperability.md#match-by-urn-with-ddi2sdmx).

## Keep identities stable

ddigraph names a DDI-L node by its URN, made of the item's agency, ID and
version. See [Node Identity](identity.md). The same item loaded from two
files is one node. Keep this in mind when ddi-l writes your files:

- **Build once, then edit.** `ddi.new_study()` gives new IDs on every run. A
  script that builds the study again each time gives ddigraph new items each
  time. Save the study once. Then open it with `ddi.read_ddi()` and change it.
- **Change the version, not the ID.** A new version of an item is a new
  node, next to the old one. Both keep the item's ID, so a query finds every
  version.
- **Reload with `--replace`.** It deletes the dataset, then loads the file
  again. A node that another dataset also holds stays.

The same goes for ddi2sdmx. Its provenance names the version of each item it
read. When you change the study, convert it again, and load the new file in
ddigraph too.

## Other files

- **Colectica exports** are already `FragmentInstance` files, so ddigraph
  and ddi2sdmx read them as they are. ddi-l can lint them first, and edit
  them without changing their layout.
- **DDI Codebook** files load in ddigraph directly, and ddi2sdmx converts
  them too. To reuse their questions and variables across studies, rewrite
  them as DDI-L with ddi-l, as
  [Module 20 of its course](https://pbisson44.github.io/ddi-l/latest/curriculum/module-20-codebook-to-lifecycle/)
  shows.

## RDF from each package

- **`ddi to-jsonld`** (ddi-l) writes a short summary of one study in the
  DDI-RDF Discovery vocabulary (DISCO), for a data catalogue.
- **`ddigraph export --format turtle`** writes the whole graph, every node
  and relationship, in [ddigraph's vocabulary](../ns/1.0.md). That vocabulary
  is aligned with DISCO, SKOS and XKOS, and ddigraph can load it back.
- **`ddi2sdmx convert --output-prov`** writes its provenance in PROV-O. It
  names each DDI item by the same URN as ddigraph's RDF.

## Install all three

```bash
pip install "ddigraph[rdf]" "ddi-l>=0.2.2" ddi2sdmx
```

Use Python 3.12 or later, which ddigraph needs. ddi-l and ddi2sdmx run on
3.11 and later. Each package brings its own copy of the DDI schemas, so they
install side by side. `to_fragment()` came in ddi-l 0.2.2. Asking for 0.2.2
or later also upgrades an older ddi-l you already have. The examples on this
page were checked with ddi-l 0.2.2 and ddi2sdmx 0.0.1.
