---
description: >-
  Module 18 du cours ddigraph : lire un fichier DDI dans un graphe NetworkX, le mesurer par le
  degré et la centralité, trouver chemins et composantes, fusionner des fichiers, et écrire du
  GraphML ou du JSON.
---

# Module 18 : NetworkX

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Construire un graphe NetworkX d'un fichier DDI avec `to_networkx`, et dire ce que
      contiennent ses identifiants de nœuds, ses attributs de nœuds et ses clés de relations.
    - **O2.** Trouver les nœuds les plus connectés d'un graphe avec le degré et la centralité.
    - **O3.** Trouver le plus court chemin entre une question et une catégorie, et dire quand
      le sens des relations compte.
    - **O4.** Découper un graphe en composantes connexes, et fusionner plusieurs fichiers en un
      seul graphe.
    - **O5.** Écrire un graphe en GraphML ou en JSON, avec des listes aplaties par
      `ddigraph.backends.flatten`, et le relire.

**Prérequis :** [Module 5](module-05-query-in-memory.md)

**Durée :** 40 min en autonomie / 55 min avec instructeur.

**Besoins :** Aucun serveur. L'extra `networkx` (`pip install "ddigraph[networkx]"`).

**Nouveau dans ce module :** `ddigraph.backends.networkx.to_networkx`, `MultiDiGraph`,
`node_labels`, `memberships`, `G.degree()`, `nx.betweenness_centrality`,
`nx.shortest_path`, `nx.weakly_connected_components`, `ddigraph.backends.flatten`,
`nx.write_graphml`, `nx.node_link_data`

---

## 1. Un fichier DDI comme graphe NetworkX

[NetworkX](https://networkx.org) est une bibliothèque Python pour les graphes. Elle garde
tout le graphe en mémoire et offre des centaines d'algorithmes. Elle se passe de serveur.
C'est donc un bon endroit pour interroger la *forme* de vos métadonnées : quels éléments sont
des carrefours, qu'est-ce qui est relié à quoi, et qu'est-ce qui reste isolé.

`to_networkx` lit un fichier DDI de n'importe quelle variante, ou un fichier RDF écrit par
ddigraph, et renvoie un graphe. Ce module utilise l'enquête d'exemple : une Enquête sur la
population active fictive, troisième trimestre 2025. Son fichier DDI-L contient le
questionnaire, 8 questions, 6 listes de codes et 7 variables. Ce bloc le lit, et affiche ses
listes de codes :

<!-- runnable -->

```python
from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")

print(type(G).__name__, G.number_of_nodes(), "nodes", G.number_of_edges(), "edges")
for key, data in G.nodes(data=True):
    if "CodeList" in data["node_labels"]:
        print(key, data["node_labels"], data.get("label"))
```

Résultat attendu :

<!-- output -->

```text
MultiDiGraph 87 nodes 108 edges
5f70c70dcb831d4a26fc857c4c7d42af ['CodeList'] Sex
c4988e70d6d3687387beaa1ab7d3c9f3 ['CodeList'] Age group
79d801998adc1f3de0eda1d626f575ca ['CodeList'] Yes or no
8e45f3f395a79ac85290e379a4a17279 ['CodeList'] Labour force status (ILO)
200467fe66fc08cd6fa31010255e680c ['CodeList'] Region
32e6091748601d687612b60f3a3cd989 ['CodeList'] Highest level of education
```

L'enquête a une liste de codes pour chaque ensemble de réponses qu'elle propose. Dans
NetworkX, l'identifiant de chaque nœud est sa **clé** : les 32 caractères hexadécimaux qui le
désignent dans tous les systèmes. Le graphe est un `MultiDiGraph` :

- **Di** pour *dirigé* : chaque relation va dans un sens, comme chaque référence DDI.
- **Multi** parce que deux nœuds peuvent être reliés par plusieurs relations, de types
  différents.

## 2. Ce que contiennent les nœuds et les relations

Chaque nœud porte des **attributs** : un dictionnaire de valeurs. Chaque relation a une
**clé**, qui la distingue des autres relations entre les deux mêmes nœuds, et ses propres
attributs. Ce bloc affiche les attributs de la question WORK, puis chaque relation qui touche
sa liste de codes, Yes or no :

<!-- runnable -->

```python
from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")


def name(node):
    # Un nom court et lisible pour un nœud : son type, puis son nom, son libellé ou sa valeur
    data = G.nodes[node]
    text = data.get("name") or data.get("label") or data.get("value") or ""
    return f"{data['node_labels'][0]} {text}".strip()


question = next(n for n in G if name(n) == "QuestionItem WORK")
for attribute, value in G.nodes[question].items():
    print(f"{attribute}: {value}")
print()
code_list = next(n for n in G if name(n) == "CodeList Yes or no")
edges = [
    *G.in_edges(code_list, keys=True, data=True),
    *G.out_edges(code_list, keys=True, data=True),
]
for start, end, (rel_type, ordinal), data in edges:
    print(f"{name(start)} -{rel_type}-> {name(end)}  ordinal={ordinal} {data}")
```

Résultat attendu :

<!-- output -->

```text
node_labels: ['QuestionItem']
identity: urn:ddi:example.nso:q-work:1
ddi_id: q-work
agency: example.nso
version: 1
urn: urn:ddi:example.nso:q-work:1
name: WORK
name_lang: en
question_text: Last week, did you do any work for pay or profit, even for one hour?
question_text_lang: en
response_type: code
memberships: {'lfs_lifecycle': Provenance(source='tests/fixtures/lfs_lifecycle.xml', flavor='lifecycle', line=147)}

QuestionItem LOOK -USES_CODELIST-> CodeList Yes or no  ordinal=None {'resolution': 'exact'}
QuestionItem WORK -USES_CODELIST-> CodeList Yes or no  ordinal=None {'resolution': 'exact'}
QuestionItem AVAIL -USES_CODELIST-> CodeList Yes or no  ordinal=None {'resolution': 'exact'}
CodeList Yes or no -CONTAINS-> Code 1  ordinal=0 {}
CodeList Yes or no -CONTAINS-> Code 2  ordinal=1 {}
```

Ce que signifie chaque partie :

- **`node_labels`** donne les types du nœud, en liste triée. La plupart des nœuds en ont un.
  L'attribut ne s'appelle pas `label`, car la plupart des éléments DDI ont leur propre
  `label` : le libellé lisible.
- **`identity`** est l'identité sous forme de texte, et les autres attributs sont les
  propriétés du nœud, les mêmes que dans Neo4j.
- **`memberships`** associe chaque jeu de données qui contient le nœud à sa provenance : le
  fichier, la variante et la ligne. L'identifiant du jeu de données est le nom du fichier
  sans son extension.
- **Une clé de relation** est la paire `(type, ordinal)`. L'**ordinal** est la place de la
  relation dans une liste ordonnée, à partir de 0, ou `None`. La liste de codes contient ses
  codes dans l'ordre : ses deux relations `CONTAINS` ont donc 0 et 1. Comme la clé est fixe,
  charger deux fois le même fichier ne double aucune relation.
- **`resolution`** dit comment une référence a trouvé sa cible, ici `exact`. Un code se
  trouve dans sa liste de codes, dans le fichier, sans référence : une relation `CONTAINS`
  n'en a donc pas.

Trois questions pointent vers une même liste de codes : WORK, LOOK et AVAIL partagent
Yes or no. Remarquez ce qui manque : il n'y a pas de relation `IN_DATASET`. Dans Neo4j,
chaque nœud pointe vers son nœud Dataset. Ici, les jeux de données d'un nœud sont dans son
attribut `memberships`. La page [NetworkX](../backends/networkx.md) liste tous les
attributs.

Mettez ces éléments au travail sur une question : quel concept chaque variable
utilise-t-elle ? Posez-la au fichier DDI-Codebook de la même enquête. Dans NetworkX,
parcourez les relations et gardez chaque relation `USES_CONCEPT` qui part d'une variable.
L'onglet pandas pose la même question aux trois tables du [module 19](module-19-pandas.md).
Choisissez un onglet : le site s'en souvient pour tous les blocs de code.

=== "NetworkX"

    <!-- runnable -->

    ```python
    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("tests/fixtures/lfs_codebook.xml")

    rows = [
        (G.nodes[start]["name"], G.nodes[end]["label"])
        for start, end, (rel_type, _ordinal) in G.edges(keys=True)
        if rel_type == "USES_CONCEPT" and "Variable" in G.nodes[start]["node_labels"]
    ]
    for variable, concept in sorted(rows):
        print(variable, "|", concept)
    ```

    <!-- output -->

    ```text
    AGE | Demographic characteristics
    AGEGRP | Demographic characteristics
    EDUC | Educational attainment
    HOURS | Working time
    ILOSTAT | Labour market status
    REGION | Place of residence
    SEX | Demographic characteristics
    ```

    La clé de la relation contient le type, et les attributs de chaque extrémité contiennent
    son nom ou son libellé. Pas besoin de jointure : une relation connaît déjà ses deux
    nœuds.

=== "pandas"

    <!-- runnable -->

    ```python
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
    variables = frames.of("Variable")[["key", "name"]].rename(columns={"name": "variable"})
    concepts = frames.of("Concept")[["key", "label"]].rename(columns={"label": "concept"})
    uses = frames.relationships[frames.relationships["type"] == "USES_CONCEPT"]

    table = (
        uses.merge(variables, left_on="start", right_on="key")
        .merge(concepts, left_on="end", right_on="key")
        .sort_values("variable")
    )
    for row in table.itertuples():
        print(row.variable, "|", row.concept)
    ```

    <!-- output -->

    ```text
    AGE | Demographic characteristics
    AGEGRP | Demographic characteristics
    EDUC | Educational attainment
    HOURS | Working time
    ILOSTAT | Labour market status
    REGION | Place of residence
    SEX | Demographic characteristics
    ```

    Une table contient des lignes, pas des liens. Chaque pas le long d'une relation est
    donc un `merge` : le `start` de la relation avec la `key` de la variable, et son `end`
    avec celle du concept.

Les deux onglets affichent les sept mêmes lignes, comme le ferait la recette Neo4j du
[module 17](module-17-neo4j-in-depth.md). C'est un seul graphe, quel que soit son support.

## 3. Les carrefours : degré et centralité

Le **degré** d'un nœud est le nombre de relations qui le touchent. Dans un graphe dirigé, il
se divise en **degré entrant** (les relations qui arrivent) et **degré sortant** (celles qui
partent). Un nœud de fort degré est un **carrefour** : beaucoup de choses s'y rattachent.

La **centralité d'intermédiarité** (*betweenness*) pose une autre question : combien de fois
un nœud se trouve-t-il sur le plus court chemin entre deux autres nœuds ? Un nœud qui a un
score élevé sert de pont. Retirez-le, et des parties du graphe s'éloignent. Le score va de 0
à 1.

Ce bloc nomme chaque nœud par son type et son nom ou son libellé, puis les classe de trois
façons :

<!-- runnable -->

```python
import networkx as nx

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")


def name(node):
    # Un nom court et lisible pour un nœud : son type, puis son nom ou son libellé
    data = G.nodes[node]
    return f"{data['node_labels'][0]} {data.get('name') or data.get('label') or ''}".strip()


print("Most links:")
for node, degree in sorted(G.degree(), key=lambda pair: (-pair[1], name(pair[0])))[:4]:
    print(f"  {degree}  {name(node)}  (in {G.in_degree(node)}, out {G.out_degree(node)})")

print("Most used code lists:")
code_lists = [n for n, data in G.nodes(data=True) if "CodeList" in data["node_labels"]]
for node in sorted(code_lists, key=lambda n: (-G.in_degree(n), name(n)))[:3]:
    users = sorted(name(start) for start, _ in G.in_edges(node))
    print(f"  {G.in_degree(node)}  {name(node)}: {', '.join(users)}")

print("Betweenness, ignoring direction:")
scores = nx.betweenness_centrality(G.to_undirected())
for node, score in sorted(scores.items(), key=lambda pair: (-pair[1], name(pair[0])))[:4]:
    print(f"  {score:.3f}  {name(node)}")
```

Résultat attendu :

<!-- output -->

```text
Most links:
  7  CodeList Age group  (in 1, out 6)
  7  CodeList Highest level of education  (in 2, out 5)
  7  CodeList Region  (in 2, out 5)
  7  Sequence Main sequence  (in 1, out 6)
Most used code lists:
  3  CodeList Yes or no: QuestionItem AVAIL, QuestionItem LOOK, QuestionItem WORK
  2  CodeList Highest level of education: QuestionItem EDUC, Variable EDUC
  2  CodeList Region: QuestionItem REGION, Variable REGION
Betweenness, ignoring direction:
  0.531  Universe Persons aged 15 and over living in private households
  0.317  Variable ILOSTAT
  0.272  Variable AGEGRP
  0.259  CodeList Age group
```

Le degré compte toutes les relations : les plus longues listes de codes viennent donc en
tête. Age group a six codes, Region et Highest level of education en ont cinq chacune. C'est
leur taille qui en fait des carrefours, pas leur usage. Le degré entrant parle de l'usage.
Seules les questions et les variables pointent vers une liste de codes : son degré entrant
compte donc ses utilisateurs. Yes or no vient en tête : WORK, LOOK et AVAIL la partagent.

L'intermédiarité trouve les ponts. L'univers des personnes de 15 ans et plus vient en tête :
six des sept variables pointent vers lui, et beaucoup de chemins entre elles passent donc
par lui. ILOSTAT suit : elle relie les trois questions dont elle vient à sa propre liste de
codes.

La clé de tri met le plus élevé en tête et départage les égalités par le nom : l'ordre est
le même à chaque exécution. L'intermédiarité est calculée sur `G.to_undirected()`, une copie
sans flèches. Sur le graphe dirigé, il existe très peu de chemins, car la plupart des
relations partent du questionnaire et des variables.

`nx.pagerank` donne une autre sorte de score, mais il demande SciPy, que l'extra `networkx`
n'installe pas.

## 4. Les chemins entre une question et une catégorie

Un **chemin** est une suite de relations qui mène d'un nœud à un autre. Le **plus court
chemin** en utilise le moins possible. Dans le fichier DDI-L, les flèches descendent du
questionnaire jusqu'aux catégories. Par où le questionnaire atteint-il la réponse Yes ?

<!-- runnable -->

```python
import networkx as nx

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")


def name(node):
    data = G.nodes[node]
    text = data.get("name") or data.get("label") or data.get("value") or ""
    return f"{data['node_labels'][0]} {text}".strip()


questionnaire = next(n for n in G if name(n) == "Instrument LFS questionnaire")
yes = next(n for n in G if name(n) == "Category Yes")
path = nx.shortest_path(G, questionnaire, yes)
for node in path:
    print(name(node))
print(len(path) - 1, "steps")
```

Résultat attendu :

<!-- output -->

```text
Instrument LFS questionnaire
Sequence Main sequence
QuestionConstruct WORK
QuestionItem WORK
CodeList Yes or no
Code 1
Category Yes
6 steps
```

C'est le déroulement du questionnaire, en un appel : la séquence principale, la question
WORK, sa liste de codes et son premier code. LOOK et AVAIL utilisent aussi Yes or no, mais
elles sont plus bas, dans la branche de recherche d'emploi : leurs chemins sont plus
longs.

Essayez maintenant une catégorie d'une variable dérivée. Unemployed est une catégorie
d'ILOSTAT, la situation d'activité. L'enquête ne la demande jamais : ILOSTAT est calculée à
partir de WORK, LOOK et AVAIL.

<!-- runnable -->

```python
import networkx as nx

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")


def name(node):
    data = G.nodes[node]
    text = data.get("name") or data.get("label") or data.get("value") or ""
    return f"{data['node_labels'][0]} {text}".strip()


questionnaire = next(n for n in G if name(n) == "Instrument LFS questionnaire")
unemployed = next(n for n in G if name(n) == "Category Unemployed")
print("directed:", nx.has_path(G, questionnaire, unemployed))
undirected = G.to_undirected(as_view=True)
for path in nx.all_shortest_paths(undirected, questionnaire, unemployed):
    print(" - ".join(name(n) for n in path))
```

Résultat attendu :

<!-- output -->

```text
directed: False
Instrument LFS questionnaire - Sequence Main sequence - QuestionConstruct WORK - QuestionItem WORK - Variable ILOSTAT - CodeList Labour force status (ILO) - Code 2 - Category Unemployed
```

Aucun chemin fléché ne les relie. Une variable pointe vers ses questions, pas l'inverse :
aucune flèche ne mène donc du questionnaire à ILOSTAT. Ignorez le sens, et un chemin
apparaît : par la question WORK, et la variable qui en est dérivée.

`to_undirected(as_view=True)` donne une vue sans flèches, sans copier le graphe.
`all_shortest_paths` liste tous les chemins de longueur minimale : ici un seul. Le sens
compte donc. Avec les flèches, un chemin suit les références telles que DDI les a écrites.
Sans elles, il dit comment deux éléments sont liés, même par une variable qui pointe dans
l'autre sens.

## 5. Les composantes : qu'est-ce qui est relié à quoi

Une **composante connexe** est un groupe de nœuds reliés par des chemins, sans chemin vers le
reste. Dans un graphe dirigé, une composante **faiblement** connexe ignore le sens des
relations. Les composantes montrent les îlots d'un fichier. Le fichier DDI-Codebook en a
quelques-uns :

<!-- runnable -->

```python
from collections import Counter

import networkx as nx

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_codebook.xml")

components = sorted(nx.weakly_connected_components(G), key=len, reverse=True)
print(len(components), "components")
for component in components:
    if len(component) > 1:
        types = sorted({G.nodes[n]["node_labels"][0] for n in component})
        print(len(component), "nodes:", ", ".join(types))
alone = Counter(G.nodes[n]["node_labels"][0] for c in components if len(c) == 1 for n in c)
print(sum(alone.values()), "nodes link to nothing:", dict(sorted(alone.items())))
```

Résultat attendu :

<!-- output -->

```text
32 components
42 nodes: Category, Concept, DataFile, Question, Universe, Variable
8 nodes: Citation, Contributor, Coverage, Dataset, Organization, Study
30 nodes link to nothing: {'DDIGenericIdentifiable': 26, 'DataCollectionEvent': 2, 'DocumentDescription': 1, 'Universe': 1}
```

Le grand îlot contient les sept variables et ce qu'elles utilisent. Elles sont toutes dans
un même fichier de données : des chemins les relient donc toutes. L'étude, ses citations et
son producteur forment un deuxième îlot, autour du nœud Dataset. Et 30 nœuds ne sont reliés
à rien. La plupart sont des éléments de structure, comme le `location` de chaque variable.
Ils appartiennent bien au jeu de données, par leurs `memberships`, mais aucune référence ne
les atteint.

L'un d'eux mérite un coup d'œil : un Universe. Le grand îlot contient l'univers de HOURS,
les personnes en emploi de 15 ans et plus, car HOURS pointe vers lui. L'univers isolé est
celui de l'étude, les personnes de 15 ans et plus vivant dans un ménage privé. Six variables
en relèvent, mais une variable Codebook ne nomme un univers que s'il restreint celui de
l'étude. Aucune relation n'y mène donc. Sur un vrai livre de codes, c'est un moyen rapide de
trouver les éléments que rien n'utilise.

## 6. Plusieurs fichiers dans un graphe

Passez `graph=` pour ajouter un fichier à un graphe existant. Les nœuds que deux fichiers
partagent, par leur clé, deviennent un seul nœud, avec une appartenance pour chaque jeu de
données. Quels nœuds sont partagés dépend de leur identité, comme l'a expliqué le module 4.

L'enquête a lieu chaque trimestre. Quand le questionnaire ne change pas, le trimestre suivant
reprend les mêmes métadonnées. Ce bloc charge chaque fichier deux fois, comme troisième et
quatrième trimestre :

<!-- runnable -->

```python
from collections import Counter

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml", dataset_id="lfs-2025q3")
G = to_networkx("tests/fixtures/lfs_lifecycle.xml", dataset_id="lfs-2025q4", graph=G)
print("DDI-L twice:", G.number_of_nodes(), "nodes,", G.number_of_edges(), "edges")
held_by = Counter(
    ", ".join(sorted(data.get("memberships", {})) or [data["dataset_id"]])
    for _, data in G.nodes(data=True)
)
for datasets, count in sorted(held_by.items()):
    print(f"  {count} held by {datasets}")

C = to_networkx("tests/fixtures/lfs_codebook.xml", dataset_id="lfs-2025q3")
C = to_networkx("tests/fixtures/lfs_codebook.xml", dataset_id="lfs-2025q4", graph=C)
print("Codebook twice:", C.number_of_nodes(), "nodes,", C.number_of_edges(), "edges")
```

Résultat attendu :

<!-- output -->

```text
DDI-L twice: 88 nodes, 109 edges
  1 held by lfs-2025q3
  86 held by lfs-2025q3, lfs-2025q4
  1 held by lfs-2025q4
Codebook twice: 160 nodes, 96 edges
```

Les objets DDI-L ont des URN : le deuxième chargement retrouve donc les 86 mêmes nœuds et
ajoute une appartenance à chacun. Seuls le deuxième nœud Dataset et sa relation
`HAS_ENTRY_POINT` sont nouveaux. Un nœud Dataset garde un `dataset_id` au lieu
d'appartenances. Les identifiants Codebook n'ont de sens que dans un fichier : ses nœuds sont
propres à leur jeu de données, et le deuxième chargement double le graphe. Quand deux
fichiers donnent des valeurs différentes à un nœud partagé, le second l'emporte.

## 7. Enregistrer le graphe : GraphML et JSON

**GraphML** est un format XML pour les graphes, qu'ouvrent des outils comme Gephi, yEd et
Cytoscape. Il ne stocke que des valeurs simples : texte, nombres et booléens. Or
`node_labels` est une liste, `memberships` contient des enregistrements, et une clé de
relation est une paire. Écrivez donc d'abord une copie :

- `ddigraph.backends.flatten` joint une liste en une seule chaîne avec `|`, et laisse passer
  toute autre valeur ;
- les enregistrements `memberships` et `provenance` restent dehors ;
- chaque clé de relation devient deux attributs, `type` et `ordinal`.

<!-- runnable -->

```python
from collections import Counter

import networkx as nx

from ddigraph.backends import flatten
from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")

flat = nx.MultiDiGraph()
for node, data in G.nodes(data=True):
    kept = {k: flatten(v) for k, v in data.items() if k not in ("memberships", "provenance")}
    flat.add_node(node, **kept)
for start, end, (rel_type, ordinal), data in G.edges(keys=True, data=True):
    order = {} if ordinal is None else {"ordinal": ordinal}
    flat.add_edge(start, end, type=rel_type, **order, **data)

nx.write_graphml(flat, "survey.graphml")

back = nx.read_graphml("survey.graphml", force_multigraph=True)
print(back.number_of_nodes(), "nodes,", back.number_of_edges(), "edges")
question = next(
    n
    for n, data in back.nodes(data=True)
    if data["node_labels"] == "QuestionItem" and data["name"] == "WORK"
)
print(back.nodes[question]["question_text"])
print(Counter(data["type"] for _, _, data in back.edges(data=True)).most_common(3))
```

Résultat attendu :

<!-- output -->

```text
87 nodes, 108 edges
Last week, did you do any work for pay or profit, even for one hour?
[('CONTAINS', 23), ('HAS_CATEGORY', 23), ('REFERENCES_QUESTION', 17)]
```

Après l'aller-retour, `node_labels` est la chaîne `QuestionItem`, et non une liste.
Découpez-la sur `|` si un nœud a plusieurs types.

Le **JSON node-link** garde les listes telles quelles. Une appartenance est un enregistrement
`Provenance`, que `json` ne sait pas écrire seul : passez `msgspec.to_builtins` en solution
de repli. Mais JSON n'a pas de tuples : chaque clé de relation revient sous forme de liste,
et NetworkX refuse une liste comme clé. Retransformez les clés en tuples avant de reconstruire
le graphe :

<!-- runnable -->

```python
import json

import msgspec
import networkx as nx

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")

with open("survey.json", "w", encoding="utf-8") as f:
    json.dump(nx.node_link_data(G, edges="edges"), f, indent=2, default=msgspec.to_builtins)

with open("survey.json", encoding="utf-8") as f:
    data = json.load(f)
print(data["edges"][1])
for edge in data["edges"]:
    edge["key"] = tuple(edge["key"])  # JSON a changé chaque clé (type, ordinal) en liste
back = nx.node_link_graph(data, edges="edges")
print(back.number_of_nodes(), "nodes,", back.number_of_edges(), "edges")
print(sorted(back.edges(keys=True))[0][2])
```

Résultat attendu :

<!-- output -->

```text
{'resolution': 'exact', 'source': '35d76b9592b9df076ff269bb05b02318', 'target': '2d6807716f4e860c96841165a2572976', 'key': ['HAS_CONSTRUCT', 0]}
87 nodes, 108 edges
('REFERENCES_QUESTION', None)
```

matplotlib sait aussi dessiner un graphe, mais ce cours ne l'installe pas. Pour une image du
graphe, ouvrez le fichier GraphML dans Gephi ou yEd, ou voyez les exemples de dessin de la
page [NetworkX](../backends/networkx.md#visualisation).

---

## Exercices

!!! example "Mise en situation"
    Votre institut fait passer son Enquête sur la population active à DDI-CDI. Avant que
    quiconque charge une base, votre gestionnaire veut savoir ce que contiennent les
    fichiers CDI et comment leurs parties se relient.

**Exercice 1 (O1).** Construisez le graphe de `tests/fixtures/lfs_cdi.xml`, l'enquête en
DDI-CDI. Affichez combien il a de nœuds de chaque type, puis combien de relations de chaque
type. Lisez les types de relations dans les clés des relations.

Résultat attendu :

```text
CDIAgent: 1
...
TAKES_SUBSTANTIVE_VALUES_FROM: 7
TAKES_VALUES_FROM: 5
USES: 21
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from collections import Counter

    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("tests/fixtures/lfs_cdi.xml")

    nodes = Counter(label for _, data in G.nodes(data=True) for label in data["node_labels"])
    edges = Counter(rel_type for _, _, (rel_type, _ordinal) in G.edges(keys=True))
    for label, count in sorted(nodes.items()):
        print(f"{label}: {count}")
    for rel_type, count in sorted(edges.items()):
        print(f"{rel_type}: {count}")
    ```

    <!-- output -->

    ```text
    CDIAgent: 1
    CDICategory: 21
    CDICode: 21
    CDICodeList: 5
    CDIConcept: 5
    CDIConceptSystem: 1
    CDIGenericEntity: 21
    CDIInstanceVariable: 7
    CDIUnitType: 1
    CDIValueDomain: 7
    Dataset: 1
    DENOTES: 21
    HAS_CODE: 21
    HAS_CONCEPT: 5
    IS_DEFINED_BY: 5
    MEASURES: 7
    TAKES_SUBSTANTIVE_VALUES_FROM: 7
    TAKES_VALUES_FROM: 5
    USES: 21
    ```

    Les types de chaque nœud sont dans `node_labels`, et le type de chaque relation est la
    première moitié de sa clé. Il y a 7 variables et 7 domaines de valeurs, mais seulement 5
    listes de codes : AGE et HOURS prennent un nombre, et leurs domaines de valeurs n'ont
    donc pas besoin de liste de codes. Voilà pourquoi `TAKES_VALUES_FROM` compte 5, et
    non 7.

**Exercice 2 (O2).** Dans `tests/fixtures/lfs_correspondence.xml`, quels nœuds ont un
degré de 5 ou plus ? Affichez le degré, le type et l'identité de chacun, du plus fort degré
au plus faible. Départagez les égalités par la clé, pour que l'ordre soit le même à chaque
exécution.

Résultat attendu :

```text
13 CDICorrespondenceTable urn:ddi:example.nso:isced1997-2011:1
11 CDIStatisticalClassification urn:ddi:example.nso:isced2011:1
...
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("tests/fixtures/lfs_correspondence.xml")

    for node, degree in sorted(G.degree(), key=lambda pair: (-pair[1], pair[0])):
        if degree >= 5:
            data = G.nodes[node]
            print(degree, data["node_labels"][0], data["identity"])
    ```

    <!-- output -->

    ```text
    13 CDICorrespondenceTable urn:ddi:example.nso:isced1997-2011:1
    11 CDIStatisticalClassification urn:ddi:example.nso:isced2011:1
    10 CDIStatisticalClassification urn:ddi:example.nso:isced1997:1
    10 CDIGenericEntity urn:ddi:example.nso:isced2011-levels:1
    9 CDIGenericEntity urn:ddi:example.nso:isced1997-levels:1
    8 CDIConceptSystemCorrespondence urn:ddi:example.nso:age-lfs-broad:1
    7 CDIConceptSystem urn:ddi:example.nso:age-lfs:1
    5 CDIConceptSystem urn:ddi:example.nso:age-broad:1
    ```

    Une table de correspondance est un carrefour par nature : elle relie deux
    classifications et contient les correspondances entre elles. Ici, elle en contient 9,
    de la CITE 1997 vers la CITE 2011 : une pour chaque niveau, et deux pour 5A, qui
    correspond à la fois à 6 et à 7. Chaque classification est aussi un carrefour, car elle
    contient tous ses niveaux.

**Exercice 3 (O3).** Dans le fichier DDI-L, existe-t-il un chemin dirigé de la catégorie
Yes jusqu'au questionnaire ? Affichez la réponse. Inversez ensuite toutes les relations avec
`G.reverse()`, et affichez le plus court chemin de la catégorie au questionnaire.

Résultat attendu :

```text
False
Category Yes <- Code 1 <- CodeList Yes or no <- QuestionItem WORK <- ... <- Instrument LFS questionnaire
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import networkx as nx

    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("tests/fixtures/lfs_lifecycle.xml")


    def name(node):
        data = G.nodes[node]
        text = data.get("name") or data.get("label") or data.get("value") or ""
        return f"{data['node_labels'][0]} {text}".strip()


    questionnaire = next(n for n in G if name(n) == "Instrument LFS questionnaire")
    yes = next(n for n in G if name(n) == "Category Yes")
    print(nx.has_path(G, yes, questionnaire))
    path = nx.shortest_path(G.reverse(), yes, questionnaire)
    print(" <- ".join(name(n) for n in path))
    ```

    <!-- output -->

    ```text
    False
    Category Yes <- Code 1 <- CodeList Yes or no <- QuestionItem WORK <- QuestionConstruct WORK <- Sequence Main sequence <- Instrument LFS questionnaire
    ```

    Les références DDI descendent, du questionnaire vers les catégories. Pour répondre à
    « quelles questions proposent la réponse Yes ? », parcourez les relations à rebours :
    `G.reverse()` donne un graphe où chaque flèche est retournée.

**Exercice 4 (O4).** Exportez `tests/fixtures/lfs_lifecycle.xml` en Turtle avec
`ddigraph.export`. Construisez un graphe à partir du fichier XML, puis ajoutez-y le fichier
Turtle. Affichez le nombre de nœuds et de relations, et le nombre de composantes faiblement
connexes.

Résultat attendu :

```text
87 nodes, 108 edges, weakly connected components: 1
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import networkx as nx

    from ddigraph import export
    from ddigraph.backends.networkx import to_networkx

    export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl")  # Turtle est le format par défaut

    G = to_networkx("tests/fixtures/lfs_lifecycle.xml")
    G = to_networkx("survey.ttl", graph=G)

    components = nx.number_weakly_connected_components(G)
    print(
        f"{G.number_of_nodes()} nodes, {G.number_of_edges()} edges, "
        f"weakly connected components: {components}"
    )
    ```

    <!-- output -->

    ```text
    87 nodes, 108 edges, weakly connected components: 1
    ```

    L'export RDF garde la clé de chaque nœud, et contient le même jeu de données : chaque
    nœud et chaque relation fusionnent donc avec leur jumeau. Toute l'enquête forme une
    seule composante : le questionnaire mène aux questions, et chaque variable, liste de
    codes, concept et univers se rattache à une question ou à une variable.

**Exercice 5 (O5).** Écrivez le graphe de `tests/fixtures/lfs_correspondence.xml` dans
`correspondence.graphml`, avec les listes aplaties. Relisez-le, et affichez combien il a de
relations de chaque type.

Résultat attendu :

```text
DENOTES 17
...
USES 17
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from collections import Counter

    import networkx as nx

    from ddigraph.backends import flatten
    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("tests/fixtures/lfs_correspondence.xml")

    flat = nx.MultiDiGraph()
    for node, data in G.nodes(data=True):
        kept = {k: flatten(v) for k, v in data.items() if k not in ("memberships", "provenance")}
        flat.add_node(node, **kept)
    for start, end, (rel_type, ordinal), data in G.edges(keys=True, data=True):
        order = {} if ordinal is None else {"ordinal": ordinal}
        flat.add_edge(start, end, type=rel_type, **order, **data)
    nx.write_graphml(flat, "correspondence.graphml")

    back = nx.read_graphml("correspondence.graphml", force_multigraph=True)
    for rel_type, count in sorted(Counter(d["type"] for _, _, d in back.edges(data=True)).items()):
        print(rel_type, count)
    ```

    <!-- output -->

    ```text
    DENOTES 17
    GROUPS 17
    HAS_CLASSIFICATION_ITEM 17
    HAS_CONCEPT 10
    HAS_CONCEPT_MAP 15
    HAS_SOURCE 16
    HAS_TARGET 16
    IS_SUCCESSOR_OF 1
    MAPS 2
    MAPS_TO 2
    USES 17
    ```

    L'attribut `type` est la première moitié de l'ancienne clé de relation. Sans la copie,
    `write_graphml` échouerait sur la première liste rencontrée.

---

## Quiz

???+ question "Question 1 (O1) : Dans le graphe que renvoie `to_networkx`, quel est l'identifiant d'un nœud ?"
    **A.** Son identifiant DDI, comme `q-work`.

    **B.** Son URN, comme `urn:ddi:example.nso:q-work:1`.

    **C.** Sa clé : 32 caractères hexadécimaux, les mêmes dans tous les systèmes.

    **D.** Un numéro que NetworkX donne à chaque nœud à tour de rôle.

    ??? success "Réponse"
        **C.** ddigraph utilise partout la clé du nœud : un identifiant NetworkX correspond
        donc à la `key` dans Neo4j ou pandas. B est tentant, mais beaucoup de nœuds n'ont pas
        d'URN, un nœud Codebook par exemple. L'URN se trouve dans l'attribut `urn` quand il
        y en a une.

???+ question "Question 2 (O1) : Pourquoi le jeu de données d'un nœud apparaît-il dans son attribut `memberships`, et non comme une relation `IN_DATASET` ?"
    **A.** NetworkX ne peut pas stocker de relation vers un nœud Dataset.

    **B.** La lentille NetworkX garde les jeux de données de chaque nœud, avec le fichier et
    la ligne, comme un attribut. Les relations sont seulement les références que fait le
    fichier.

    **C.** Le nœud n'appartient à aucun jeu de données dans NetworkX.

    **D.** `IN_DATASET` n'existe que dans les fichiers Codebook.

    ??? success "Réponse"
        **B.** L'appartenance est une information sur le nœud : elle se trouve donc sur le
        nœud. C'est aussi pourquoi beaucoup de nœuds Codebook forment des composantes d'un
        seul nœud : seul leur jeu de données les relie.

???+ question "Question 3 (O2) : Quel nœud a le plus de chances d'avoir la plus forte centralité d'intermédiarité dans le graphe d'une enquête ?"
    **A.** Un nœud qui se trouve sur beaucoup de plus courts chemins entre d'autres nœuds,
    comme un univers que la plupart des variables partagent.

    **B.** Le nœud au plus long libellé.

    **C.** Un nœud relié à rien.

    **D.** Toujours le nœud Dataset.

    ??? success "Réponse"
        **A.** L'intermédiarité compte combien de fois un nœud se trouve sur les plus courts
        chemins entre d'autres. Dans l'enquête d'exemple, l'univers des personnes de 15 ans et
        plus vient en tête. D est tentant, puisque chaque nœud appartient au jeu de données,
        mais l'appartenance n'est pas une relation ici. Dans le fichier DDI-L, le nœud Dataset
        n'est relié qu'au questionnaire.

???+ question "Question 4 (O3) : Dans le fichier DDI-L de l'enquête, `nx.has_path(G, questionnaire, unemployed)` vaut `False`, mais la vue non dirigée trouve un chemin. Pourquoi ?"
    **A.** Le fichier DDI-L est abîmé.

    **B.** Unemployed est une catégorie d'ILOSTAT, une variable dérivée. Une variable pointe
    vers ses questions : aucune flèche ne mène donc du questionnaire à elle. En ignorant les
    flèches, le chemin passe par la question WORK et la variable.

    **C.** `has_path` ne fonctionne que sur les fichiers DDI-Codebook.

    **D.** La catégorie est un nœud provisoire.

    ??? success "Réponse"
        **B.** Chaque relation va dans un sens. Un chemin qui suit les flèches doit suivre les
        références telles qu'elles sont écrites. La vue non dirigée répond à une question plus
        large : les deux sont-ils liés d'une façon ou d'une autre ?

???+ question "Question 5 (O4) : Vous chargez deux fois le même fichier dans un graphe, sous deux identifiants de jeu de données. Le fichier DDI-L de l'enquête donne 88 nœuds ; son fichier Codebook en donne 160. D'où vient la différence ?"
    **A.** Le fichier Codebook est lu deux fois, le fichier DDI-L une seule.

    **B.** Les objets DDI-L ont des URN, qui désignent le même nœud dans tous les jeux de
    données. Les identifiants Codebook n'ont de sens que dans un fichier : chaque jeu de
    données reçoit ses propres nœuds.

    **C.** NetworkX supprime les nœuds DDI-L en double, mais pas les nœuds Codebook.

    **D.** Le deuxième chargement Codebook a échoué à mi-chemin.

    ??? success "Réponse"
        **B.** Les nœuds fusionnent par leur clé, et la clé vient de l'identité. Le seul
        nouveau nœud DDI-L est le deuxième nœud Dataset.

???+ question "Question 6 (O5) : `nx.write_graphml(G, ...)` échoue sur le graphe que renvoie `to_networkx`. Que faites-vous ?"
    **A.** L'écrire en JSON avec `json.dump(G)`.

    **B.** Retirer tout nœud qui contient une liste.

    **C.** Installer matplotlib.

    **D.** Écrire une copie aux valeurs simples : aplatir chaque liste avec
    `ddigraph.backends.flatten`, laisser `memberships` dehors, et découper chaque clé de
    relation en `type` et `ordinal`.

    ??? success "Réponse"
        **D.** GraphML ne stocke que des valeurs simples. A a deux défauts : `json.dump` ne
        prend pas un graphe, et le JSON node-link demande encore `msgspec.to_builtins` pour
        les appartenances.

---

## Vérifiez vos acquis

- [ ] Je sais construire un graphe NetworkX d'un fichier DDI avec `to_networkx`, et dire ce que contiennent ses identifiants de nœuds, ses attributs de nœuds et ses clés de relations. (O1)
- [ ] Je sais trouver les nœuds les plus connectés d'un graphe avec le degré et la centralité. (O2)
- [ ] Je sais trouver le plus court chemin entre une question et une catégorie, et dire quand le sens des relations compte. (O3)
- [ ] Je sais découper un graphe en composantes connexes, et fusionner plusieurs fichiers en un seul graphe. (O4)
- [ ] Je sais écrire un graphe en GraphML ou en JSON, avec des listes aplaties, et le relire. (O5)

---

Suivant : [Module 19 : pandas](module-19-pandas.md)
