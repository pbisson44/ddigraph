# Standards Interoperability with Graph Databases

!!! note "Who is this page for?"
    This page is for teams that use **both DDI metadata and SDMX data structures** and want
    to link them together in the same graph. If you're not working with SDMX, you can skip
    this page. For SKOS and XKOS, which ddigraph maps itself, see
    [SKOS and XKOS](skos-xkos.md).

    **SDMX** (Statistical Data and Metadata eXchange) is an international standard for sharing
    statistics between organizations like central banks, government agencies, and Eurostat.
    It describes *data structures* — what columns exist in a dataset, what values are allowed,
    and how they relate to each other.

    **DDI** describes survey *metadata* — what questions were asked, what variables were
    collected, and what the answers mean. These two standards describe the same data from
    different angles, and a graph makes it easy to link them.

!!! warning "A pattern, not a feature"
    ddigraph loads the DDI side only. It has no SDMX loader. Everything SDMX
    on this page is a pattern you build yourself, with your own Cypher, once
    both sides are in Neo4j. That covers the `SDMXDataStructure`,
    `SDMXDimension`, `SDMXMeasure`, `SDMXAttribute`, `SDMXCodelist`,
    `SDMXCode` and `SDMXDataType` nodes. It also covers the `MAPS_TO_*`,
    `ALIGNED_WITH`, `HAS_LOCAL_REPRESENTATION`, `HAS_DIMENSION`, `HAS_ATTRIBUTE`,
    `HAS_SDMX_CODE` and `CORRESPONDS_TO_SDMX` relationships. The DDI side is
    what `ddigraph load` writes for a DDI-L file. The `demo/load_sdmx_lfs.py`
    script in the source repository is one worked example.

    The SDMX names start with `SDMX`, as in the demo, because ddigraph has
    names of its own that would clash. It writes `Code` and `Attribute`
    nodes for DDI-L, and `HAS_CODE` and `CORRESPONDS_TO` edges for DDI-CDI.

    The SDMX nodes on this page keep their SDMX ID in `sdmx_id`, as the demo
    does, so it is never confused with a DDI node's `ddi_id` or `key`. They
    are not `DDINode`s, so `--replace` leaves them alone. Their edges to a
    DDI node go when a purge deletes that node.

    ddigraph's sister package [ddi2sdmx](https://pbisson44.github.io/ddi2sdmx/)
    writes the SDMX side from the same DDI file. Its provenance says which
    DDI variable each SDMX component came from, so you can
    [match by URN](#match-by-urn-with-ddi2sdmx) instead of by name.

---

## Why Graphs for Interoperability?

Traditional approaches to standards mapping rely on transformation scripts, XSLT stylesheets, or rigid relational schemas. These approaches struggle with:

- **Schema evolution**: Adding new mappings requires code changes
- **Many-to-many relationships**: A single DDI concept may map to multiple SDMX components
- **Contextual mappings**: The same element may map differently depending on context
- **Traceability**: Difficult to audit why a mapping was made

Graph databases address these challenges through their flexible schema and explicit relationship modeling.

### Graph Advantages

| Challenge | Relational Approach | Graph Approach |
| ----------- | -------------------- | -------------------- |
| Schema changes | ALTER TABLE, migrations | Add new node/relationship types dynamically |
| Many-to-many | Junction tables | Direct relationships with properties |
| Context | Complex JOINs | Traverse specific paths |
| Traceability | Audit tables | Relationship properties capture provenance |

## DDI-SDMX Integration Pattern

The main task is linking DDI variables to SDMX data structure components.

In SDMX, every variable in a dataset plays one of three roles:

- **Dimension** — a column that *identifies* a data point (e.g., country, year, age group).
  Dimensions tell you *what* a value refers to.
- **Measure** — the actual number being reported (e.g., unemployment rate, population count).
- **Attribute** — extra facts about a value or a series, such as its unit or a status flag.

A DDI variable maps to whichever role it plays in the SDMX structure.

Each variable also has a **value domain** — the set of allowed values (e.g., a list of country
codes, or a numeric range). In SDMX this is represented by a **codelist** (for categorical
values) or a **data type** (for numbers/text). In ddigraph, a DDI-L variable with coded values
links straight to its `CodeList` with `USES_CODELIST`.

### ID Matching

The simplest way to link DDI and SDMX is **ID matching**. When a DDI variable's name and an
SDMX component's ID are the same, we can link them automatically. This works for most
structured datasets where names and IDs were assigned consistently.

```uml
DDI Variable ──────────────────────> SDMX Component
     │                                      │
     ├── name         ◄──── matches ────► sdmx_id or concept
     ├── ddi_id       ◄──── matches ────► sdmx_id (fallback)
     │                                      │
     └── CodeList     ─────────────────> Dimension Codelist
         (USES_CODELIST)
```

In Neo4j, this link becomes an explicit relationship:

<!-- cypher: illustrative, skip-explain -->

```cypher
// Variable as Dimension
(v:Variable)-[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
(v)-[:USES_CODELIST]->(:CodeList)-[:ALIGNED_WITH]->(cl:SDMXCodelist)

// Variable as Measure: a numeric variable has no CodeList, and its
// representation_type ('numeric') stands in for the data type
(v:Variable)-[:MAPS_TO_MEASURE]->(m:SDMXMeasure)
```

### Graph Schema for Integration

<!-- cypher: illustrative, skip-explain -->

```cypher
// DDI nodes (from ddigraph, for a DDI-L file)
(:Variable {key, urn, ddi_id, name, label})
  -[:USES_CODELIST]->(:CodeList {key, urn, ddi_id, label, code_count})
  -[:CONTAINS {ordinal}]->(:Code {key, urn, ddi_id})
  -[:HAS_CATEGORY]->(:Category {key, urn, ddi_id, label, category_label})
// A code with no ID of its own (DDI 3.1) is part of its code list,
// and the HAS_CATEGORY edge then starts at the CodeList.
(:Variable)-[:REFERENCES_QUESTION]->(:QuestionItem {key, urn, ddi_id, name, question_text})

// SDMX nodes (you create these)
(:SDMXDataStructure {sdmx_id, agency, version})
(:SDMXDimension {sdmx_id, position, concept_identity})
(:SDMXMeasure {sdmx_id, concept_identity})
(:SDMXAttribute {sdmx_id, concept_identity})
(:SDMXCodelist {sdmx_id, agency, version})  // SDMX codelist
(:SDMXCode {sdmx_id, value, name})

// Integration relationships (you create these)
(:Variable)-[:MAPS_TO_DIMENSION {match_type, confidence}]->(:SDMXDimension)
(:Variable)-[:MAPS_TO_MEASURE {match_type, confidence}]->(:SDMXMeasure)
(:Variable)-[:MAPS_TO_ATTRIBUTE {match_type, confidence}]->(:SDMXAttribute)
(:CodeList)-[:ALIGNED_WITH {alignment_date, method}]->(:SDMXCodelist)
(:Category)-[:CORRESPONDS_TO_SDMX]->(:SDMXCode)
```

### Creating Mappings

Run these Cypher queries to create the links. The first query matches the variable's
`name` with the dimension's ID or concept. The second falls back to the variable's bare
identifier, `ddi_id`, which a Codebook and a DDI-L variable both have:

<!-- cypher: illustrative -->

```cypher
// Match DDI variables to SDMX dimensions by name
MATCH (v:Variable)
WHERE v.name IS NOT NULL
MATCH (d:SDMXDimension)
WHERE d.sdmx_id = v.name OR d.concept_identity = v.name
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'name',
    m.matched_on = datetime(),
    m.confidence = 1.0
RETURN v.name, d.sdmx_id, m.match_type
```

<!-- cypher: illustrative -->

```cypher
// Fall back to the bare identifier for variables still unmatched
MATCH (v:Variable)
WHERE NOT (v)-[:MAPS_TO_DIMENSION]->()
MATCH (d:SDMXDimension)
WHERE d.sdmx_id = v.ddi_id
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'id',
    m.matched_on = datetime(),
    m.confidence = 0.9
RETURN v.name, d.sdmx_id, m.match_type
```

### Match by URN with ddi2sdmx

A match by name or ID is a guess. When
[ddi2sdmx](https://pbisson44.github.io/ddi2sdmx/) wrote the SDMX structure,
you need not guess. Its provenance file says which DDI variable each SDMX
component came from, by the variable's DDI URN. `ddigraph load` keeps the
same URN in each DDI-L node's `urn` property.

This reads the pairs from the provenance with rdflib. The file comes from
`ddi2sdmx convert --output-prov pets_prov.ttl`, as on
[Use ddigraph with ddi-l and ddi2sdmx](../user-guide/sister-packages.md#turn-the-study-into-sdmx):

```python
import re

from rdflib import Graph

# An SDMX component URN ends with =AGENCY:DSD(VERSION).ID
COMPONENT = re.compile(r"=(?P<agency>[^:]+):(?P<dsd>[^(]+)\((?P<version>[^)]+)\)\.(?P<id>.+)$")

prov = Graph().parse("pets_prov.ttl")
pairs = [
    {**COMPONENT.search(str(component)).groupdict(), "urn": str(variable)}
    for component, variable in prov.query(
        """
        PREFIX prov: <http://www.w3.org/ns/prov#>
        PREFIX ddi2sdmx: <https://ddi2sdmx.example.org/prov#>
        SELECT ?component ?variable WHERE {
          ?component prov:wasDerivedFrom ?variable ;
                     ddi2sdmx:sdmxType "Dimension" .
        }
        """
    )
]
```

Each pair holds the dimension's ID, such as `REGION`, and the URN of its
variable. It also holds the agency, ID and version of the dimension's DSD,
such as `EXAMPLE`, `PETS` and `1.0.0`. Two DSDs can both have a `REGION`
dimension, so the match goes through the right DSD. Pass the list to
Cypher as the `pairs` parameter:

<!-- cypher: illustrative -->

```cypher
// Link each variable to the dimension ddi2sdmx made from it, in its own DSD
UNWIND $pairs AS pair
MATCH (v:Variable {urn: pair.urn})
MATCH (:SDMXDataStructure {sdmx_id: pair.dsd, agency: pair.agency, version: pair.version})
      -[:HAS_DIMENSION]->(d:SDMXDimension {sdmx_id: pair.id})
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'provenance',
    m.matched_on = datetime(),
    m.confidence = 1.0
RETURN v.name, d.sdmx_id, m.match_type
```

A time dimension has the type `"TimeDimension"`. For attributes, ask for
`"DataAttribute"`, reach the `SDMXAttribute` from its DSD with
`HAS_ATTRIBUTE`, and link it with `MAPS_TO_ATTRIBUTE`.

### Aligning Value Domains

Once variables are mapped to dimensions, their value domains should align with SDMX codelists:

<!-- cypher: illustrative -->

```cypher
// Find DDI CodeLists that should align with SDMX Codelists
MATCH (v:Variable)-[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
MATCH (v)-[:USES_CODELIST]->(ddi_cl:CodeList)
MATCH (d)-[:HAS_LOCAL_REPRESENTATION]->(sdmx_cl:SDMXCodelist)
MERGE (ddi_cl)-[a:ALIGNED_WITH]->(sdmx_cl)
SET a.alignment_date = datetime()
RETURN ddi_cl.label, sdmx_cl.sdmx_id
```

The next query matches each category's label with the SDMX code's name. When both
lists use the same codes, match the DDI `Code` node's `value` with the SDMX code's ID
instead:

<!-- cypher: illustrative -->

```cypher
// Map individual categories to codes
MATCH (ddi_cl:CodeList)-[:ALIGNED_WITH]->(sdmx_cl:SDMXCodelist)
MATCH (ddi_cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
MATCH (sdmx_cl)-[:HAS_SDMX_CODE]->(code:SDMXCode)
WHERE cat.label = code.name
MERGE (cat)-[:CORRESPONDS_TO_SDMX]->(code)
RETURN cat.label, code.name
```

## Querying Integrated Data

### Find All Mapped Variables

<!-- cypher: illustrative -->

```cypher
MATCH (v:Variable)-[m:MAPS_TO_DIMENSION|MAPS_TO_MEASURE]->(component)
RETURN v.name AS variable,
       type(m) AS mapping_type,
       labels(component)[0] AS component_type,
       component.sdmx_id AS component_id,
       m.confidence AS confidence
ORDER BY m.confidence DESC
```

### Trace Full Lineage

<!-- cypher: illustrative -->

```cypher
// From DDI question to SDMX dimension
MATCH (q:QuestionItem)<-[:REFERENCES_QUESTION]-(v:Variable)
      -[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
RETURN q.name AS question,
       q.question_text AS question_text,
       v.name AS variable,
       d.sdmx_id AS sdmx_dimension
```

### Find Unmapped Variables

<!-- cypher: illustrative -->

```cypher
MATCH (v:Variable)
WHERE NOT (v)-[:MAPS_TO_DIMENSION|MAPS_TO_MEASURE]->()
RETURN v.urn, v.name
ORDER BY v.name
```

### Codelist Alignment Report

<!-- cypher: illustrative -->

```cypher
MATCH (ddi_cl:CodeList)-[:ALIGNED_WITH]->(sdmx_cl:SDMXCodelist)
OPTIONAL MATCH (ddi_cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
OPTIONAL MATCH (cat)-[:CORRESPONDS_TO_SDMX]->(code:SDMXCode)
WITH ddi_cl, sdmx_cl,
     count(DISTINCT cat) AS ddi_categories,
     count(DISTINCT code) AS mapped_codes
RETURN ddi_cl.label AS ddi_codelist,
       sdmx_cl.sdmx_id AS sdmx_codelist,
       ddi_categories,
       mapped_codes,
       round(100.0 * mapped_codes / ddi_categories) AS pct_mapped
```

## Benefits of the Graph Approach

### 1. Flexible Mapping Cardinality

A single DDI variable can map to multiple SDMX components (or vice versa) without schema changes:

<!-- cypher: illustrative, skip-explain -->

```cypher
// Variable maps to both dimension and attribute
(v:Variable)-[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
(v:Variable)-[:MAPS_TO_ATTRIBUTE]->(a:SDMXAttribute)
```

### 2. Rich Mapping Metadata

Relationships carry properties that document the mapping:

<!-- cypher: illustrative, skip-explain -->

```cypher
[:MAPS_TO_DIMENSION {
  match_type: 'name',         // How the match was made
  confidence: 0.95,           // Confidence score
  matched_on: datetime(),     // When
  matched_by: 'auto',         // Who/what
  notes: 'Verified by SME'    // Documentation
}]
```

### 3. Incremental Enhancement

Add new mapping types without changing existing data:

<!-- cypher: illustrative -->

```cypher
// Later: add semantic similarity mappings
MATCH (v:Variable), (d:SDMXDimension)
WHERE vector.similarity.cosine(v.embedding, d.embedding) > 0.8
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'semantic',
    m.confidence = vector.similarity.cosine(v.embedding, d.embedding)
```

### 4. Bidirectional Navigation

Query from either standard's perspective:

<!-- cypher: illustrative -->

```cypher
// DDI-first: What SDMX components does this variable map to?
MATCH (v:Variable {name: 'AGE'})-[:MAPS_TO_DIMENSION|MAPS_TO_MEASURE]->(c)
RETURN c;

// SDMX-first: What DDI variables feed this dimension?
MATCH (d:SDMXDimension {sdmx_id: 'AGE'})<-[:MAPS_TO_DIMENSION]-(v:Variable)
RETURN v;
```

### 5. Impact Analysis

Understand downstream effects of changes:

<!-- cypher: illustrative -->

```cypher
// If we change this CodeList, what SDMX structures are affected?
MATCH (cl:CodeList {ddi_id: 'CL_SEX'})-[:ALIGNED_WITH]->(sdmx_cl:SDMXCodelist)
      <-[:HAS_LOCAL_REPRESENTATION]-(d:SDMXDimension)
      <-[:HAS_DIMENSION]-(dsd:SDMXDataStructure)
RETURN dsd.sdmx_id AS affected_structure, d.sdmx_id AS via_dimension
```

## Implementation with ddigraph

### Step 1: Load DDI Data

```bash
ddigraph load survey.xml --format lifecycle
```

### Step 2: Load SDMX Structure

Create SDMX nodes (example using Cypher):

<!-- cypher: illustrative -->

```cypher
// Load DSD
CREATE (dsd:SDMXDataStructure {
  sdmx_id: 'DSD_LFS',
  agency: 'EUROSTAT',
  version: '1.0'
})

// Load Dimensions
CREATE (:SDMXDimension {sdmx_id: 'FREQ', position: 1, concept_identity: 'FREQ'})
CREATE (:SDMXDimension {sdmx_id: 'GEO', position: 2, concept_identity: 'GEO'})
// ... etc
```

### Step 3: Execute Mapping Queries

Run the handshake queries to create integration relationships.

### Step 4: Validate and Report

<!-- cypher: illustrative -->

```cypher
// Summary statistics
MATCH (v:Variable)
OPTIONAL MATCH (v)-[m:MAPS_TO_DIMENSION]->(d)
OPTIONAL MATCH (v)-[m2:MAPS_TO_MEASURE]->(measure)
RETURN count(v) AS total_variables,
       count(d) AS mapped_to_dimension,
       count(measure) AS mapped_to_measure,
       count(v) - count(d) - count(measure) AS unmapped
```

## Conclusion

Graph databases transform standards interoperability from a brittle, code-heavy process into a flexible, queryable data model. The explicit representation of mappings as relationships enables:

- Self-documenting integration logic
- Easy extension to new mapping types
- Powerful lineage and impact queries
- Incremental refinement of mappings over time

For DDI-SDMX integration specifically, the graph model naturally represents the "handshake" between variable names and component IDs, while preserving the full context needed to understand and maintain the mappings.
