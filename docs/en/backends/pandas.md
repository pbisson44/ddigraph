---
description: >-
  Turn any DDI file into pandas tables of nodes and relationships, and save them as CSV or Excel.
---

# pandas Backend

pandas puts the graph in three tables: one row per node, one row per node
and dataset, and one row per relationship. Use it when the next step is a
spreadsheet, a report or a join with other data.

!!! info "New in 0.5.1"
    This converter ships in `ddigraph.backends` from 0.5.1. Before that it
    was a demo script outside the package.

!!! info "Changed in 0.6.0"
    `to_dataframes` returns the pandas lens's frames. A new `memberships`
    frame has one row per node and dataset that holds it. Nodes have
    `key` and `node_labels`, and relationships `start` and `end`, in place
    of the 0.5 ID and label columns. `RELATIONSHIP_COLUMNS` moved to
    `ddigraph.lens.pandas`. See
    [Upgrading to 0.6](../project/upgrading.md#python).

## Dependencies

pandas is an optional extra:

```bash
pip install "ddigraph[pandas]"
```

## Basic Usage

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("survey.xml")

print(len(frames.nodes), "nodes,", len(frames.relationships), "relationships")
print(frames.nodes["node_labels"].explode().value_counts())
```

The source can be DDI XML of any flavor, or an RDF export such as
`survey.ttl`. You can also pass chunks you already have from
`ddigraph.iter_graph()`.

## The Tables

`frames.nodes` has one row per node:

- `key` is the node's key, 32 hex characters. It is unique in the graph.
- `node_labels` is the node's types, as a sorted list, such as
  `["Variable"]`. Most nodes have one. That is why the first example
  calls `explode()` before it counts.
- `identity` is the node's identity as text, such as
  `urn:ddi:test.org:q1:1.0`. `unresolved_reason` is set on a stub only: a
  node that stands in for a reference the file does not resolve.
- `source`, `flavor` and `line` are set on the Dataset node only, which
  stands for the file. The other nodes keep theirs in `frames.memberships`.
- Every other column is a property. Different types have different
  properties, so the table has the union of them all, and most cells in a
  row are empty. A text property `p` is two columns: `p`, the string, and
  `p_lang`, its language.

`frames.memberships` has one row per node and dataset that holds it:
`key`, `dataset_id`, and the `source`, `flavor` and `line` the node came
from.

`frames.relationships` has one row per relationship, with five columns:
`start`, `type`, `end`, `ordinal` and `resolution`. `start` and `end` are
node keys. `ordinal` is the edge's place in an ordered list, and
`resolution` says how a reference found its end, such as `exact`.

Every column holds Python objects, and `None` marks a missing value, so an
integer column with gaps stays integers.

`ddigraph export --format csv` writes similar tables. It writes each node's
type as one string, and puts each node's provenance in its own row.

## One Type at a Time

`frames.of(label)` returns the nodes of one type, with only the columns
that type uses:

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("survey.xml")

questions = frames.of("QuestionItem")
print(questions.columns.tolist())
```

```text
['key', 'node_labels', 'identity', 'agency', 'ddi_id', 'label', 'name', 'question_text', 'response_type', 'urn', 'version']
```

## Joining the Tables

A relationship names its two ends by key. Join each end to `key` to bring
in what you need about it:

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("survey.xml")
ends = frames.nodes[["key", "node_labels"]]

linked = frames.relationships.merge(
    ends,
    left_on="start",
    right_on="key",
).merge(
    ends,
    left_on="end",
    right_on="key",
    suffixes=("_start", "_end"),
)
print(linked[["node_labels_start", "type", "node_labels_end"]])
```

```text
     node_labels_start                 type      node_labels_end
0            [Dataset]      HAS_ENTRY_POINT         [Instrument]
1  [QuestionConstruct]  REFERENCES_QUESTION       [QuestionItem]
2         [Instrument]        HAS_CONSTRUCT           [Sequence]
3           [Sequence]        HAS_CONSTRUCT  [QuestionConstruct]
4       [QuestionItem]        USES_CODELIST           [CodeList]
5           [CodeList]         HAS_CATEGORY           [Category]
```

Join `frames.memberships` the same way, on `key`, to bring in the file and
line each node came from.

## Saving

A CSV cell holds one value, so join each list of type labels with `|`
before you write:

```python
import pandas as pd

nodes = frames.nodes.assign(node_labels=frames.nodes["node_labels"].str.join("|"))

nodes.to_csv("nodes.csv", index=False)
frames.memberships.to_csv("memberships.csv", index=False)
frames.relationships.to_csv("relationships.csv", index=False)

with pd.ExcelWriter("survey.xlsx") as writer:  # needs openpyxl, in the extra
    nodes.to_excel(writer, sheet_name="nodes", index=False)
    frames.memberships.to_excel(writer, sheet_name="memberships", index=False)
    frames.relationships.to_excel(writer, sheet_name="relationships", index=False)
```

## See Also

- [NetworkX](networkx.md) - The same graph, for graph algorithms
- [Gremlin](gremlin.md) - The same graph, in a database
- [CLI export](../reference/cli.md) - The same tables, as CSV files
