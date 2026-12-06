---
description: >-
  Transformer n'importe quel fichier DDI en graphe NetworkX en mémoire pour l'analyse, sans base de données.
---

# NetworkX

NetworkX fournit une analyse de graphes en mémoire sans nécessiter de base de données externe. Idéal
pour le prototypage, l'analyse locale et l'intégration avec les outils de science des données Python.

!!! info "Nouveau en 0.5.1"
    Ce convertisseur est fourni dans `ddigraph.backends` depuis 0.5.1.
    Auparavant, c'était un script de démo hors du paquet.

!!! info "Modifié en 0.6.0"
    `to_networkx` renvoie le graphe de la lentille NetworkX. L'identifiant
    d'un nœud est désormais sa `key`, et ses étiquettes de type sont
    `node_labels`, une liste triée. `ddigraph.backends.networkx.node_id` a
    disparu. Pour écrire du GraphML, copiez d'abord le graphe avec des
    valeurs simples. Voir [Passer à la 0.6](../project/upgrading.md#python).

## Dépendances

NetworkX est un extra optionnel :

```bash
pip install "ddigraph[networkx]"
```

Pour la visualisation :

```bash
pip install matplotlib  # graphiques de base
pip install pyvis       # visualisation HTML interactive
```

## Utilisation de base

<!-- runnable -->

```python
from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

print(f"Graphe : {G.number_of_nodes()} nœuds, {G.number_of_edges()} relations")
```

La source peut être du DDI XML de n'importe quelle variante, ou un export
RDF comme `survey.ttl`. Vous pouvez aussi passer des blocs déjà obtenus avec
`ddigraph.iter_graph()`.

## Contenu du graphe

`G` est un `MultiDiGraph`. Il est orienté, car les liens DDI le sont. Il est
*multiple*, car deux nœuds peuvent être reliés par plusieurs sortes de liens.

- **Les identifiants de nœud** sont les clés des nœuds : 32 caractères
  hexadécimaux, la même clé que chaque backend utilise pour le nœud.
- **Les attributs de nœud** sont `node_labels`, `identity`, `memberships` et
  chaque propriété qui a une valeur. `node_labels` donne les types du nœud,
  en liste triée ; la plupart des nœuds en ont un. Il ne s'appelle pas
  `label`, car la plupart des enregistrements DDI ont leur propre `label` :
  le libellé lisible. `identity` est l'identité du nœud en texte, comme
  `urn:ddi:test.org:q1:1.0`. `memberships` associe à chaque jeu de données
  qui contient le nœud l'origine du nœud : son fichier, sa variante et sa
  ligne.
- **Une propriété de texte** `p` fait deux attributs : `p`, la chaîne, et
  `p_lang`, sa langue, quand elle en a une.
- **Le nœud Dataset** représente le fichier. Ses `node_labels` valent
  `["Dataset"]`, et il a sa propre `provenance` au lieu de `memberships`.
- **Un nœud de remplacement**, qui tient lieu d'une référence que le
  fichier ne résout pas, a une `unresolved_reason`.
- **Les clés d'arête** sont `(type, ordinal)`. L'ordinal est la place de
  l'arête dans une liste ordonnée, ou `None`. Charger deux fois le même
  fichier ne double donc aucune arête. L'attribut `resolution` d'une arête
  dit comment une référence a trouvé son extrémité, comme `exact`.

<!-- runnable -->

```python
from collections import Counter

from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

types = Counter(label for _, data in G.nodes(data=True) for label in data["node_labels"])
for label, count in types.most_common():
    print(f"{label}: {count}")
```

## Plusieurs fichiers, un graphe

Passez `graph=` pour compléter un graphe existant. Les nœuds communs aux
fichiers, par leur clé, fusionnent en un seul, avec une appartenance pour
chaque fichier :

```python
G = to_networkx("wave1.xml")
G = to_networkx("wave2.xml", graph=G)
```

Quand deux fichiers donnent des valeurs différentes à un nœud commun, le
second l'emporte.

## Analyse de graphes

Les blocs ci-dessous trouvent les nœuds d'un type avec cette fonction :

```python
def nodes_of(G, label):
    """Renvoyer les clés des nœuds qui ont ce label de type."""
    return [n for n, data in G.nodes(data=True) if label in data.get("node_labels", ())]
```

### Statistiques de base

```python
import networkx as nx

print(f"{G.number_of_nodes()} nœuds, {G.number_of_edges()} relations")

# Composantes connexes (pour la vue non orientée)
undirected = G.to_undirected()
print(f"Composantes connexes : {nx.number_connected_components(undirected)}")

# Densité
print(f"Densité : {nx.density(G):.4f}")
```

### Métriques de centralité

```python
# Centralité de degré
degree_cent = nx.degree_centrality(G)

# Centralité d'intermédiation
betweenness = nx.betweenness_centrality(G)

# PageRank (demande scipy)
pagerank = nx.pagerank(G)

# Trouver les nœuds les plus centraux
important = sorted(betweenness.items(), key=lambda x: x[1], reverse=True)[:10]
for node_id, score in important:
    print(f"{G.nodes[node_id]['node_labels'][0]}: {score:.4f}")
```

### Analyse de chemins

```python
instrument = nodes_of(G, "Instrument")[0]
question = nodes_of(G, "QuestionItem")[0]

# Trouver tous les chemins entre deux nœuds
paths = list(nx.all_simple_paths(G, instrument, question, cutoff=10))
print(f"{len(paths)} chemins trouvés")

# Plus court chemin, en types de nœuds
if nx.has_path(G, instrument, question):
    path = nx.shortest_path(G, instrument, question)
    print(" -> ".join(G.nodes[n]["node_labels"][0] for n in path))
```

Sur le fichier DDI-L de test, cela affiche
`Instrument -> Sequence -> QuestionConstruct -> QuestionItem`.

### Extraction de sous-graphes

```python
# Extraire un sous-graphe par type de nœud
keep = set(nodes_of(G, "QuestionItem") + nodes_of(G, "CodeList") + nodes_of(G, "Category"))
subgraph = G.subgraph(keep)
print(f"Sous-graphe : {subgraph.number_of_nodes()} nœuds")

# Extraire le réseau ego (voisins d'un nœud)
ego = nx.ego_graph(G, instrument, radius=2)
print(f"Réseau ego : {ego.number_of_nodes()} nœuds")
```

## Visualisation

### Matplotlib

```python
import matplotlib.pyplot as plt

# Disposition simple
pos = nx.spring_layout(G, k=2, iterations=50)

# Couleur par type de nœud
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

### PyVis (HTML interactif)

```python
from pyvis.network import Network

net = Network(height="800px", width="100%", directed=True)

# Ajouter les nœuds avec des couleurs
for node_id, data in G.nodes(data=True):
    kind = data["node_labels"][0]
    label = str(data.get("label") or data.get("name") or data["identity"])[:30]
    color = color_map.get(kind, "gray")
    net.add_node(node_id, label=label, color=color, title=f"{kind}: {label}")

# Ajouter les arêtes, avec leur type pour titre
for source, target, (rel_type, _ordinal) in G.edges(keys=True):
    net.add_edge(source, target, title=rel_type)

net.show("ddi_interactive.html")
```

## Formats d'export

GraphML et GEXF ne stockent que des valeurs simples. `node_labels` et
certaines propriétés DDI sont des listes, `memberships` contient des
enregistrements, et une clé d'arête est une paire. Écrivez donc une copie
qui joint chaque liste avec `|`, laisse de côté les enregistrements, et
transforme chaque clé d'arête en un `type` et un `ordinal` :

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
nx.write_gexf(H, "survey.gexf")  # pour Gephi
```

Le JSON node-link conserve les listes telles quelles. Une appartenance est
un enregistrement `Provenance`, que `json` ne sait pas écrire seul :
passez donc `msgspec.to_builtins` en solution de repli. JSON n'a pas non
plus de tuples : il écrit chaque clé d'arête `(type, ordinal)` sous forme
de liste. Pour relire le fichier, refaites de chaque clé un tuple. Avec
une liste, `nx.node_link_graph` échoue avec
`TypeError: cannot use 'list' as a dict key`.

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

Résultat attendu :

<!-- output -->

```text
7 nodes, 6 edges
same edges: True
```

Une appartenance revient sous forme de `dict` simple, et non
d'enregistrement `Provenance`.

## Sous forme de tableaux

Pour des tableaux, utilisez le [backend pandas](pandas.md). Il lit le même
fichier dans trois DataFrames : nœuds, appartenances et relations.

## Mémoire

Tout le graphe tient en mémoire, attributs compris. Si seule la structure
vous intéresse, retirez les attributs inutiles :

```python
for _, data in G.nodes(data=True):
    for key in [k for k in data if k not in ("node_labels", "identity")]:
        del data[key]
```

## Voir aussi

- [pandas](pandas.md) - Le même graphe, en trois tableaux
- [Gremlin](gremlin.md) - Le même graphe, dans une base de données
- [Documentation NetworkX](https://networkx.org/documentation/stable/)
