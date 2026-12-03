---
description: >-
  Transformer n'importe quel fichier DDI en tables pandas de nœuds et de relations, et les enregistrer en CSV ou Excel.
---

# Backend pandas

pandas range le graphe dans trois tableaux : une ligne par nœud, une ligne
par nœud et jeu de données, et une ligne par relation. Utilisez-le quand
l'étape suivante est un tableur, un rapport ou une jointure avec d'autres
données.

!!! info "Nouveau en 0.5.1"
    Ce convertisseur est fourni dans `ddigraph.backends` depuis 0.5.1.
    Auparavant, c'était un script de démo hors du paquet.

!!! info "Modifié en 0.6.0"
    `to_dataframes` renvoie les tableaux de la lentille pandas. Un nouveau
    tableau, `memberships`, a une ligne par nœud et par jeu de données qui
    le contient. Les nœuds ont `key` et `node_labels`, et les relations
    `start` et `end`, à la place des colonnes d'identifiant et d'étiquette
    de la 0.5. `RELATIONSHIP_COLUMNS` a déménagé dans `ddigraph.lens.pandas`.
    Voir [Passer à la 0.6](../project/upgrading.md#python).

## Dépendances

pandas est un extra optionnel :

```bash
pip install "ddigraph[pandas]"
```

## Utilisation de base

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("survey.xml")

print(len(frames.nodes), "nœuds,", len(frames.relationships), "relations")
print(frames.nodes["node_labels"].explode().value_counts())
```

La source peut être du DDI XML de n'importe quelle variante, ou un export
RDF comme `survey.ttl`. Vous pouvez aussi passer des blocs déjà obtenus avec
`ddigraph.iter_graph()`.

## Les tableaux

`frames.nodes` a une ligne par nœud :

- `key` est la clé du nœud, 32 caractères hexadécimaux. Elle est unique
  dans le graphe.
- `node_labels` donne les types du nœud, en liste triée, comme
  `["Variable"]`. La plupart des nœuds en ont un. C'est pourquoi le premier
  exemple appelle `explode()` avant de compter.
- `identity` est l'identité du nœud en texte, comme
  `urn:ddi:test.org:q1:1.0`. `unresolved_reason` n'est rempli que sur un
  nœud de remplacement : un nœud qui tient lieu d'une référence que le
  fichier ne résout pas.
- `source`, `flavor` et `line` ne sont remplis que sur le nœud Dataset, qui
  représente le fichier. Les autres nœuds gardent les leurs dans
  `frames.memberships`.
- Chaque autre colonne est une propriété. Des types différents ont des
  propriétés différentes : le tableau en a donc l'union, et la plupart des
  cellules d'une ligne sont vides. Une propriété de texte `p` fait deux
  colonnes : `p`, la chaîne, et `p_lang`, sa langue.

`frames.memberships` a une ligne par nœud et par jeu de données qui le
contient : `key`, `dataset_id`, et la `source`, la `flavor` et la `line`
d'où vient le nœud.

`frames.relationships` a une ligne par relation, avec cinq colonnes :
`start`, `type`, `end`, `ordinal` et `resolution`. `start` et `end` sont des
clés de nœuds. `ordinal` est la place de la relation dans une liste
ordonnée, et `resolution` dit comment une référence a trouvé son
extrémité, comme `exact`.

Chaque colonne contient des objets Python, et `None` marque une valeur
manquante : une colonne d'entiers avec des trous reste donc en entiers.

`ddigraph export --format csv` écrit des tableaux voisins. Il écrit le type
de chaque nœud en une seule chaîne, et met l'origine de chaque nœud dans sa
propre ligne.

## Un type à la fois

`frames.of(label)` renvoie les nœuds d'un type, avec seulement les colonnes
que ce type utilise :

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

## Joindre les tableaux

Une relation nomme ses deux extrémités par leur clé. Joignez chaque
extrémité à `key` pour y ajouter ce dont vous avez besoin :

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

Joignez `frames.memberships` de la même façon, sur `key`, pour y ajouter le
fichier et la ligne d'où vient chaque nœud.

## Enregistrer

Une cellule CSV ne contient qu'une valeur : joignez donc chaque liste de
labels de type avec `|` avant d'écrire.

```python
import pandas as pd

nodes = frames.nodes.assign(node_labels=frames.nodes["node_labels"].str.join("|"))

nodes.to_csv("nodes.csv", index=False)
frames.memberships.to_csv("memberships.csv", index=False)
frames.relationships.to_csv("relationships.csv", index=False)

with pd.ExcelWriter("survey.xlsx") as writer:  # demande openpyxl, inclus dans l'extra
    nodes.to_excel(writer, sheet_name="nodes", index=False)
    frames.memberships.to_excel(writer, sheet_name="memberships", index=False)
    frames.relationships.to_excel(writer, sheet_name="relationships", index=False)
```

## Voir aussi

- [NetworkX](networkx.md) - Le même graphe, pour les algorithmes de graphes
- [Gremlin](gremlin.md) - Le même graphe, dans une base de données
- [Export en ligne de commande](../reference/cli.md) - Les mêmes tableaux, en fichiers CSV
