---
description: >-
  Turn any DDI file into an in-memory NetworkX graph for analysis, with no database.
---

# NetworkX Backend

NetworkX provides in-memory graph analysis without requiring an external database. Ideal for
prototyping, local analysis, and integration with Python data science tools.

!!! info "New in 0.5.1"
    This converter ships in `ddigraph.backends` from 0.5.1. Before that it
    was a demo script outside the package.

!!! info "Changed in 0.6.0"
    `to_networkx` returns the NetworkX lens's graph. A node's ID is now its
    `key`, and its type labels are `node_labels`, a sorted list.
    `ddigraph.backends.networkx.node_id` is gone. To write GraphML, copy
    the graph with plain values first. See
    [Upgrading to 0.6](../project/upgrading.md#python).

## Dependencies

NetworkX is an optional extra:

```bash
pip install "ddigraph[networkx]"
```

For visualization:

```bash
pip install matplotlib  # basic plots
pip install pyvis       # interactive HTML visualization
```

## Basic Usage

<!-- runnable -->

```python
from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

print(f"Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
```

The source can be DDI XML of any flavor, or an RDF export such as
`survey.ttl`. You can also pass chunks you already have from
`ddigraph.iter_graph()`.

## What Is in the Graph

`G` is a `MultiDiGraph`. It is directed, because DDI links are. It is
*multi*, because two nodes can be joined by more than one kind of link.

- **Node ids** are node keys: 32 hex characters, the same key that every
  backend uses for the node.
- **Node attributes** are `node_labels`, `identity`, `memberships` and every
  property that has a value. `node_labels` is the node's types, as a sorted
  list; most nodes have one. It is not called `label`, because most DDI
  records have a `label` of their own: the human-readable one. `identity`
  is the node's identity as text, such as `urn:ddi:test.org:q1:1.0`.
  `memberships` maps each dataset that holds the node to where the node
  came from: its file, flavor and line.
- **A text property** `p` is two attributes: `p`, the string, and
  `p_lang`, its language, when it has one.
- **The Dataset node** stands for the file. It has `node_labels`
  `["Dataset"]` and its own `provenance` instead of `memberships`.
- **A stub**, a node that stands in for a reference the file does not
  resolve, has an `unresolved_reason`.
- **Edge keys** are `(type, ordinal)`. The ordinal is the edge's place in an
  ordered list, or `None`. So loading the same file twice does not double
  any edge. An edge's `resolution` attribute says how a reference found its
  end, such as `exact`.

<!-- runnable -->

```python
from collections import Counter

from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

types = Counter(label for _, data in G.nodes(data=True) for label in data["node_labels"])
for label, count in types.most_common():
    print(f"{label}: {count}")
```

## Several Files, One Graph

Pass `graph=` to add to a graph you already have. Nodes the files share,
by key, merge into one, with a membership for each file:

```python
G = to_networkx("wave1.xml")
G = to_networkx("wave2.xml", graph=G)
```

When two files give a shared node different values, the second one wins.

## Graph Analysis

The blocks below find nodes of one type with this helper:

```python
def nodes_of(G, label):
    """Return the keys of the nodes that have this type label."""
    return [n for n, data in G.nodes(data=True) if label in data.get("node_labels", ())]
```

### Basic Statistics

```python
import networkx as nx

print(f"{G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

# Connected components (for undirected view)
undirected = G.to_undirected()
print(f"Connected components: {nx.number_connected_components(undirected)}")

# Density
print(f"Density: {nx.density(G):.4f}")
```

### Centrality Metrics

```python
# Degree centrality
degree_cent = nx.degree_centrality(G)

# Betweenness centrality
betweenness = nx.betweenness_centrality(G)

# PageRank (needs scipy)
pagerank = nx.pagerank(G)

# Find the most central nodes
important = sorted(betweenness.items(), key=lambda x: x[1], reverse=True)[:10]
for node_id, score in important:
    print(f"{G.nodes[node_id]['node_labels'][0]}: {score:.4f}")
```

### Path Analysis

```python
instrument = nodes_of(G, "Instrument")[0]
question = nodes_of(G, "QuestionItem")[0]

# Find all paths between two nodes
paths = list(nx.all_simple_paths(G, instrument, question, cutoff=10))
print(f"Found {len(paths)} paths")

# Shortest path, as node types
if nx.has_path(G, instrument, question):
    path = nx.shortest_path(G, instrument, question)
    print(" -> ".join(G.nodes[n]["node_labels"][0] for n in path))
```

On the DDI-L fixture this prints
`Instrument -> Sequence -> QuestionConstruct -> QuestionItem`.

### Subgraph Extraction

```python
# Extract subgraph by node type
keep = set(nodes_of(G, "QuestionItem") + nodes_of(G, "CodeList") + nodes_of(G, "Category"))
subgraph = G.subgraph(keep)
print(f"Subgraph: {subgraph.number_of_nodes()} nodes")

# Extract ego network (neighbors of a node)
ego = nx.ego_graph(G, instrument, radius=2)
print(f"Ego network: {ego.number_of_nodes()} nodes")
```

## Visualization

### Matplotlib

```python
import matplotlib.pyplot as plt

# Simple layout
pos = nx.spring_layout(G, k=2, iterations=50)

# Color by node type
color_map = {
    "Instrument": "red",
    "Sequence": "blue",
    "QuestionConstruct": "green",
    "QuestionItem": "orange",
    "CodeList": "purple",
    "Category": "yellow",
}
colors = [color_map.get(G.nodes[n]["node_labels"][0], "gray") for n in G.nodes()]

plt.figure(figsize=(16, 12))
nx.draw(G, pos, node_color=colors, node_size=50, with_labels=False, alpha=0.7)
plt.savefig("survey_graph.png", dpi=150)
plt.show()
```

### PyVis (Interactive HTML)

```python
from pyvis.network import Network

net = Network(height="800px", width="100%", directed=True)

# Add nodes with colors
for node_id, data in G.nodes(data=True):
    kind = data["node_labels"][0]
    label = str(data.get("label") or data.get("name") or data["identity"])[:30]
    color = color_map.get(kind, "gray")
    net.add_node(node_id, label=label, color=color, title=f"{kind}: {label}")

# Add edges, titled by their type
for source, target, (rel_type, _ordinal) in G.edges(keys=True):
    net.add_edge(source, target, title=rel_type)

net.show("ddi_interactive.html")
```

## Export Formats

GraphML and GEXF can only store plain values. `node_labels` and some DDI
properties are lists, `memberships` holds records, and an edge key is a
pair. So write a copy that joins each list with `|`, leaves the records
out, and turns each edge key into a `type` and an `ordinal`:

<!-- runnable -->

```python
import networkx as nx

from ddigraph.backends import flatten
from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

H = nx.MultiDiGraph()
for node, data in G.nodes(data=True):
    kept = {k: flatten(v) for k, v in data.items() if k not in ("memberships", "provenance")}
    H.add_node(node, **kept)
for start, end, (rel_type, ordinal), data in G.edges(keys=True, data=True):
    order = {} if ordinal is None else {"ordinal": ordinal}
    H.add_edge(start, end, type=rel_type, **order, **data)

nx.write_graphml(H, "survey.graphml")
nx.write_gexf(H, "survey.gexf")  # for Gephi
```

Node-link JSON keeps lists as they are. A membership is a `Provenance`
record, which `json` cannot write on its own, so pass
`msgspec.to_builtins` as the fallback. JSON has no tuples either, so it
writes each `(type, ordinal)` edge key as a list. To read the file back,
turn each key into a tuple again. With a list, `nx.node_link_graph` fails
with `TypeError: cannot use 'list' as a dict key`.

<!-- runnable -->

```python
import json

import msgspec
import networkx as nx

from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

with open("graph.json", "w", encoding="utf-8") as f:
    json.dump(nx.node_link_data(G, edges="edges"), f, indent=2, default=msgspec.to_builtins)

with open("graph.json", encoding="utf-8") as f:
    data = json.load(f)
for edge in data["edges"]:
    edge["key"] = tuple(edge["key"])  # JSON wrote each (type, ordinal) key as a list
back = nx.node_link_graph(data, edges="edges")
print(back.number_of_nodes(), "nodes,", back.number_of_edges(), "edges")
print("same edges:", set(back.edges(keys=True)) == set(G.edges(keys=True)))
```

Expected output:

<!-- output -->

```text
7 nodes, 6 edges
same edges: True
```

A membership comes back as a plain `dict`, not a `Provenance` record.

## As Tables Instead

For tables, use the [pandas backend](pandas.md). It reads the same file
into three DataFrames: nodes, memberships and relationships.

## Memory

The whole graph lives in memory, attributes included. If you only need the
structure, drop the attributes you will not use:

```python
for _, data in G.nodes(data=True):
    for key in [k for k in data if k not in ("node_labels", "identity")]:
        del data[key]
```

## See Also

- [pandas](pandas.md) - The same graph, as three tables
- [Gremlin](gremlin.md) - The same graph, in a database
- [NetworkX Documentation](https://networkx.org/documentation/stable/)
