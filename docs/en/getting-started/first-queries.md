---
description: >-
  Step-by-step Cypher queries for exploring DDI metadata loaded into Neo4j by ddigraph.
---

# Your First Queries

You just loaded a DDI file into Neo4j. Now what?

This page shows you how to explore the data you just loaded. You will run your first Cypher
queries, see the results, and understand what each query does — step by step. No prior database
experience required.

---

## What Happened When You Loaded the Data?

When ddigraph loaded your DDI XML file, it turned it into a **graph** — a set of
**nodes** (things) connected by **relationships** (links between things).

Think of it like this:

- A **node** is like a row in a spreadsheet. It represents one thing, such as a question, a
  variable, or a concept.
- A **relationship** is an arrow connecting two nodes. It tells you how they are related
  (e.g., "Variable AGE *is asked as* Question Q1").

For a DDI Codebook file, ddigraph creates nodes like:

| Node type | What it represents |
|---|---|
| `Dataset` | Your overall survey or study |
| `Variable` | A column in your data (e.g., age, income) |
| `Question` | The question asked to fill a variable |
| `Concept` | A single topic or idea |
| `Category` | One answer choice |
| `CodeScheme` | A shared list of answer choices |

A DDI Lifecycle (DDI-L) file uses some other names. Its questions are
`QuestionItem` nodes. Its answer lists are `CodeList` nodes, linked to
each `Category` by `HAS_CATEGORY`. Each `QuestionItem` links to its
`Concept` by `USES_CONCEPT`. Both kinds of file keep question text in
`question_text`. The queries below work on both kinds of file, or show
both forms.

Every node also has the label `DDINode` and a `key`, which names it
uniquely. Its `ddi_id` is the ID the DDI file gave it. See
[Node identity](../user-guide/identity.md) for the details.

---

## Open Neo4j Browser

Neo4j Browser is a web interface where you can run Cypher queries and see the results as
tables or visual graphs.

1. Open your browser and go to: `http://localhost:7474`
2. Log in with your Neo4j username and password (default: `neo4j` / `password`).
3. You will see a text box at the top. This is where you type your queries.
4. Press **Ctrl+Enter** (or **Cmd+Enter** on Mac) to run a query.

---

## Your First 8 Queries

### 1. How many nodes are in the graph?

```cypher
MATCH (n) RETURN count(n) AS total_nodes
```

**What this does:**

- `MATCH (n)` — find every node in the database. The letter `n` is just a variable name
  (you can use any letter).
- `RETURN count(n)` — count them and return the number.
- `AS total_nodes` — give the result column a friendly name.

**What you see:** A single number — the total count of all nodes.

---

### 2. What types of nodes exist?

```cypher
MATCH (n) RETURN labels(n) AS type, count(n) AS count
ORDER BY count DESC
```

**What this does:**

- `labels(n)` — get the labels of each node, such as `["Variable", "DDINode"]`.
  `DDINode` is on every node; the other label is its type.
- `ORDER BY count DESC` — sort with the largest groups first.

**What you see:** A table listing each node type and how many of each exist.

---

### 3. List your variables

```cypher
MATCH (v:Variable)
RETURN v.name AS name, v.label AS label
LIMIT 20
```

**What this does:**

- `(v:Variable)` — find only nodes that are of type `Variable`. The `:Variable` part
  is the filter.
- `v.name` and `v.label` — read specific properties (like columns) from each node.
- `LIMIT 20` — only return the first 20 results (useful for large datasets).

**What you see:** A table of variable names and their labels.

---

### 4. Find a question by keyword

```cypher
MATCH (q)
WHERE (q:Question OR q:QuestionItem)
  AND toLower(q.question_text) CONTAINS 'age'
RETURN labels(q) AS type, q.question_text AS question
```

**What this does:**

- `WHERE` — filters results, like a search condition.
- `q:Question OR q:QuestionItem` — keep nodes of either type. A Codebook file makes
  both: a `<var>`'s own question is a `Question`, and a `<qstnItem>` is a
  `QuestionItem`. A DDI-L file makes `QuestionItem` nodes.
- `q.question_text` — the text of the question, in both kinds of file.
- `toLower(...)` — converts the text to lowercase so the search works regardless of
  capitalization.
- `CONTAINS 'age'` — only keep questions that include the word "age".

**What you see:** All questions whose text includes the word "age".

---

### 5. See what a variable connects to

```cypher
MATCH (v:Variable {name: 'AGE'})-[r]->(other)
RETURN type(r) AS relationship, labels(other) AS connected_to,
       coalesce(other.name, other.label) AS name
```

**What this does:**

- `{name: 'AGE'}` — find the specific variable named AGE. Change this to any variable name
  from your data. Query 3 lists them.
- `-[r]->` — follow any outgoing relationship from that variable. `r` captures the
  relationship.
- `type(r)` — get the name of the relationship (e.g., `ASKED_AS`, `IN_DATASET`).
- `coalesce(other.name, other.label)` — show the name, or the label if there is no name.

**What you see:** Everything that the AGE variable is connected to, and how it's connected.

---

### 6. Show the dataset and its top-level structure

```cypher
MATCH (d:Dataset)-[r]-(child)
RETURN d.dataset_id AS dataset, type(r) AS link, labels(child) AS child_type,
       coalesce(child.name, child.label) AS child_name
LIMIT 30
```

**What this does:**

- Starts from the `Dataset` node (the root of your data).
- Follows one step either way, since `-[r]-` has no arrow. Every item points at the
  dataset with `IN_DATASET`. In a Codebook file, the study and its citations also use
  `DESCRIBES`, and a few items use other types, such as `FUNDS` or `COVERS`. The
  dataset points at its access policy with `GOVERNED_BY`. In a DDI-L file, the
  dataset points at each top-level item, such as an `Instrument`, with `HAS_ENTRY_POINT`.

Every load creates one `Dataset` node, whatever the file's flavor. Its `dataset_id` is
the `--dataset-id` you gave, or the file name without its extension. A file whose root is
`<DDIInstance>` is detected as DDI-L and validates against the DDI-L schema, but it does not
load: only a `FragmentInstance` does. A file with any other root stops the load with an
error.

**What you see:** The items that belong to your dataset, and the relationship that links
each one to it.

---

### 7. Count answer choices

The two kinds of file store answer choices in different ways, so pick the tab for yours.

=== "Codebook"

    ```cypher
    MATCH (v:Variable)-[:USES_CATEGORY]->(cat:Category)
    RETURN v.name AS variable, count(cat) AS num_choices
    ORDER BY num_choices DESC
    LIMIT 10
    ```

=== "DDI-L"

    ```cypher
    MATCH (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
    RETURN cl.label AS code_list, count(cat) AS num_choices
    ORDER BY num_choices DESC
    LIMIT 10
    ```

**What this does:**

- `[:USES_CATEGORY]` — follow only relationships of that type (not all relationships). In a
  Codebook file, each variable links to its answer choices this way.
- In a DDI-L file, a code list `CONTAINS` its codes, and each code links to its choice with
  `HAS_CATEGORY`. `[:CONTAINS*0..1]` takes zero or one `CONTAINS` step. So the query also
  works when a code has no ID of its own, and the code list links to the choice itself.
- Groups the results by variable or code list, and counts the categories in each group.
- A Codebook category scheme also links its categories to a `CodeScheme` with `IN_SCHEME`.

**What you see:** The variables or code lists with the most answer choices at the top.

---

### 8. Find what is linked to each concept

```cypher
MATCH (c:Concept)<-[:USES_CONCEPT]-(item)
WHERE item:Variable OR item:QuestionItem
RETURN c.label AS concept, labels(item) AS type,
       coalesce(item.question_text, item.label, item.name) AS text
LIMIT 25
```

**What this does:**

- Starts from each `Concept` node.
- Follows `USES_CONCEPT` relationships *backwards* (the arrow `<-` points left). In a
  Codebook file, the links come from variables. In a DDI-L file, they come from questions.
- `coalesce(...)` — show the question text if there is one, or else the label or the name.
- To look at one concept, add a filter: `(c:Concept {label: 'Age'})`.

**What you see:** Each concept, with the variables or questions tagged with it.

---

## What's Next?

Now that you can explore your data, here are some good next steps:

- **[Relationship Model](../user-guide/relationships.md)** — see the full list of node types
  and relationship types in your graph.
- **[Neo4j Backend](../backends/neo4j.md)** — learn more about connecting and querying Neo4j.
- **[CLI Reference](../reference/cli.md)** — all available commands for loading, purging, and
  managing your data.
- **[Glossary](../reference/glossary.md)** — plain-language definitions of every term used
  in these docs.
