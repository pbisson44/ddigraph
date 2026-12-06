---
description: >-
  Using DDI metadata with language models: where to start in the Learn
  course, and tested Neo4j recipes for retrieval, vector search and quality
  checks.
---

# AI Readiness

A language model knows what surveys usually look like. It does not know
what *your* survey asked. That lives in your DDI metadata. The job is to
put those facts in front of the model, and a graph makes that easier,
because the links between questions, code lists and the flow are explicit.

## Start with the course

Two modules of the [training curriculum](../curriculum/index.md) cover this from end to
end. Their exercises need no database and no API key. Every example runs in
CI except the two that call a model.

- [Module 14: Ground a model](../curriculum/module-14-grounding-a-model.md) builds a
  compact, factual "grounding pack" from a DDI file. It then retrieves only
  the part of the graph a question needs.
- [Module 15: Tools over the graph](../curriculum/module-15-tools-over-the-graph.md)
  gives the model a tool to call instead of a wall of context. It also
  explains when each approach fits.

Both lessons work on `ddigraph.iter_graph()`, the stream every backend is
written from, so they apply to any backend. The rest of this page shows the
same ideas as Cypher, for data you have already loaded into Neo4j.

## Neo4j recipes

These run against a graph loaded by `ddigraph load` from a DDI-L file.
Values such as `$urn` are query parameters; in Neo4j Browser, set them with
`:param urn => 'urn:ddi:...'`. A DDI-L node's `urn` property holds its DDI
URN. `ddigraph bootstrap` indexes it on the `DDINode` label, which every node
has, so the recipes match `:QuestionItem:DDINode` to use that index.

### Retrieve a question with its answers

The usual first step of retrieval: find questions by their text, and bring
back their answer options, so the model quotes them instead of guessing.
A code with an ID of its own is a node between the code list and its
category, and `[:CONTAINS*0..1]` covers that case and the one without
([relationship model](../user-guide/relationships.md)).

```cypher
MATCH (q:QuestionItem)
WHERE toLower(q.question_text) CONTAINS toLower($search_term)
OPTIONAL MATCH (q)-[:USES_CODELIST]->(:CodeList)
               -[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
RETURN q.name, q.question_text, collect(cat.label) AS answer_options
```

### Where a question sits in the flow

The sequence that holds a question tells the model what comes before and
after it. Each `HAS_CONSTRUCT` edge has an `ordinal`, so the list comes in
questionnaire order.

```cypher
MATCH (seq:Sequence)-[:HAS_CONSTRUCT]->(qc:QuestionConstruct)
      -[:REFERENCES_QUESTION]->(q:QuestionItem:DDINode {urn: $urn})
MATCH (seq)-[h:HAS_CONSTRUCT]->(sibling)
WITH seq, sibling ORDER BY h.ordinal
RETURN seq.urn AS section, collect(sibling.urn) AS constructs_in_section
```

### Compare the two branches of a condition

`COUNT { }` counts a pattern. (The older `size((a)-->())` form was removed
in Neo4j 5.)

```cypher
MATCH (ite:IfThenElse)-[:THEN]->(then_branch)
OPTIONAL MATCH (ite)-[:ELSE]->(else_branch)
RETURN ite.condition,
       COUNT { (then_branch)-[:HAS_CONSTRUCT]->() } AS then_length,
       COUNT { (else_branch)-[:HAS_CONSTRUCT]->() } AS else_length
```

### A neighbourhood as context

Serialize this subgraph into the prompt to give the model the structure
around one question. The `IN_DATASET` edges only say which file a node came
from, so the pattern leaves them out.

```cypher
MATCH path = (q:QuestionItem:DDINode {urn: $urn})-[*1..2]-()
WHERE NONE(r IN relationships(path) WHERE type(r) = 'IN_DATASET')
RETURN path
LIMIT 50
```

### Quality checks

Questions that take a code as the answer but name no code list. A stub
(`:Unresolved`) stands for a question the file only refers to, so stubs are
left out:

```cypher
MATCH (q:QuestionItem)
WHERE q.response_type = 'code' AND NOT q:Unresolved
  AND NOT (q)-[:USES_CODELIST]->()
RETURN q.name, q.question_text
```

Sequences and question constructs that nothing reaches. A Dataset node
points at the file's starting points with `HAS_ENTRY_POINT`, so those are
left out. A control construct scheme lists its constructs with
`HAS_CONSTRUCT` too, so its edges do not count. The parentheses matter:
`AND` binds tighter than `OR`.

```cypher
MATCH (c)
WHERE (c:Sequence OR c:QuestionConstruct)
  AND NOT EXISTS {
    MATCH (parent)-[:HAS_CONSTRUCT|THEN|ELSE|ELSE_IF|WHILE|UNTIL]->(c)
    WHERE NOT parent:ControlConstructScheme
  }
  AND NOT (:Dataset)-[:HAS_ENTRY_POINT]->(c)
RETURN CASE WHEN c:Sequence THEN 'Sequence' ELSE 'QuestionConstruct' END AS type,
       c.urn AS unreachable
```

## Vector search in Neo4j

ddigraph does not compute embeddings. Compute them with any model, and
store them on the nodes as a list property, for example `q.embedding`.
A plain reload keeps them: it sets only the properties ddigraph owns. Two
cases are different:

- A load with `--replace`, or a `load --store` that rewrites the whole
  dataset, deletes the dataset's nodes first. Compute the embeddings again
  after it.
- `ddigraph bootstrap --drop-legacy` drops every index whose name does not
  start with `ddigraph_`, this one too. Create the index again after it.

Then create a vector index. This needs Neo4j 5.13 or later:

```cypher
CREATE VECTOR INDEX question_embeddings IF NOT EXISTS
FOR (q:QuestionItem) ON q.embedding
OPTIONS {indexConfig: {
  `vector.dimensions`: 384,
  `vector.similarity_function`: 'cosine'
}}
```

Search the index, then use the graph to keep only questions in the same
section as the one you started from:

```cypher
MATCH (target:QuestionItem:DDINode {urn: $urn})
CALL db.index.vector.queryNodes('question_embeddings', 20, target.embedding)
YIELD node AS similar, score
WHERE similar <> target
  AND EXISTS {
    MATCH (target)<-[:REFERENCES_QUESTION]-(:QuestionConstruct)
          <-[:HAS_CONSTRUCT]-(seq:Sequence)
          -[:HAS_CONSTRUCT]->(:QuestionConstruct)-[:REFERENCES_QUESTION]->(similar)
  }
RETURN similar.name, similar.question_text, score
ORDER BY score DESC
LIMIT 5
```

To compare two nodes directly, without an index, use the built-in
`vector.similarity.cosine(a.embedding, b.embedding)`. It needs Neo4j 5.18
or later, and no plugin.

## Further reading

- [The curriculum, Modules 14 and 15](../curriculum/module-14-grounding-a-model.md): the
  backend-neutral version of this page, tested in CI
- [Neo4j vector indexes](https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/vector-indexes/)
- [DDI Lifecycle 3.3](https://ddialliance.org/Specification/DDI-Lifecycle/3.3/)
- [Relationship Model](../user-guide/relationships.md): every node and
  relationship type
