# Adaptateurs personnalisés

!!! note "À qui s'adresse cette page ?"
    Cette page est destinée aux développeurs qui veulent envoyer les données de ddigraph vers
    une base de données ou un outil qui n'est pas intégré par défaut. **Si vous utilisez Neo4j,
    RDF/SPARQL, Gremlin, NetworkX ou pandas, vous n'avez pas besoin de cette page** — ces adaptateurs
    existent déjà et fonctionnent sans configuration supplémentaire.

## Comment fonctionnent les adaptateurs

ddigraph sépare deux étapes : **lire** les données DDI depuis le XML, sous forme d'un flux de
lots (l'IR du graphe), et **écrire** ce flux dans une base de données. Un **adaptateur** est le
pont entre ces deux étapes. Dans ddigraph, on l'appelle une **lentille** (lens) : elle écrit le
flux dans le stockage de votre choix, et sait le relire.

Cela signifie que vous pouvez remplacer la partie stockage (Neo4j, NetworkX, votre propre base
de données) sans rien changer à la façon dont les données DDI sont lues. Chaque variante donne
le même genre de flux ; la lentille décide où il va.

```mermaid
flowchart LR
    subgraph Analyse
        P[ddigraph.ir.parse]
    end
    subgraph Flux
        G[Flux de GraphChunk]
    end
    subgraph Lentilles
        N[Neo4jLens]
        X[NetworkXLens]
        C[Votre lentille]
    end
    subgraph Backends
        Neo[(Neo4j)]
        NX[(NetworkX)]
        Other[(Autre)]
    end
    P --> G
    G --> N --> Neo
    G --> X --> NX
    G --> C --> Other
```

## L'interface Lens

Pour écrire un adaptateur personnalisé, écrivez une **lentille** (lens) : une
classe qui écrit le graphe dans votre stockage et sait le relire. Une
lentille a quatre méthodes : `ddl()`, `write()`, `purge()` et `read()`.
Toutes les variantes de DDI lui parviennent de la même façon, sous forme de
flux de `GraphChunk` produit par `ddigraph.iter_graph()` ou
`ddigraph.ir.parse()`.

En Python, une **interface** (appelée `Protocol`) est comme une fiche de poste :
« Pour être une lentille, votre classe doit avoir ces quatre méthodes. » Votre
classe n'a pas besoin d'hériter de quoi que ce soit — elle a juste besoin
d'avoir ces méthodes avec les bonnes signatures. Le protocole est
`ddigraph.lens.Lens` :

```python
from collections.abc import Iterable, Iterator
from typing import Protocol

from ddigraph.ir.model import GraphChunk
from ddigraph.lens import WriteResult


class Lens(Protocol):
    def ddl(self) -> list[str]:
        """Renvoie les instructions qui préparent le backend, comme les contraintes."""
        ...

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Écrit un flux, en ajoutant chaque nœud au jeu de données."""
        ...

    def purge(self, dataset_id: str) -> int:
        """Supprime un jeu de données, en gardant les nœuds qu'un autre contient aussi."""
        ...

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Relit le graphe stocké sous forme de flux d'IR."""
        ...
```

## Par défaut : l'adaptateur Neo4j

La lentille Neo4j intégrée, `ddigraph.lens.neo4j.Neo4jLens`, est utilisée
automatiquement. `ddigraph.load()` et `ddigraph load` écrivent à travers elle.
Vous n'avez jamais besoin de la configurer manuellement :

```python
import ddigraph

# La lentille Neo4j est créée automatiquement
ddigraph.load("ddi.xml", target="bolt://localhost:7687", dataset_id="ds123")
```

## Écrire votre propre adaptateur {#ecrire-votre-propre-adaptateur}

Pour utiliser une base de données qui n'est pas intégrée, écrivez une classe avec
les quatre méthodes d'une lentille, puis transmettez-lui un flux :

```python
import ddigraph
from ddigraph.lens import WriteResult


class MyLens:
    def __init__(self, backend):
        self.backend = backend

    def ddl(self):
        return []  # les instructions qui préparent le backend, s'il en a besoin

    def write(self, chunks, *, dataset_id, dry_run=False):
        result = WriteResult(dry_run=dry_run)
        for chunk in chunks:
            for node in chunk.nodes:
                if not dry_run:
                    self.backend.create_node(node.key, node.label, node.properties, dataset_id)
                result.nodes += 1
            # Les deux extrémités d'une relation la précèdent dans le flux
            for rel in chunk.relationships:
                if not dry_run:
                    self.backend.create_relationship(rel.type, rel.start, rel.end, rel.properties)
                result.relationships += 1
        return result

    def purge(self, dataset_id):
        return self.backend.delete_by_dataset(dataset_id)

    def read(self, *, dataset_id=None):
        raise NotImplementedError("utile seulement pour relire le graphe")


lens = MyLens(my_backend)
chunks = ddigraph.iter_graph("ddi.xml", dataset_id="ds123")
print(lens.write(chunks, dataset_id="ds123"))
```

Votre lentille reçoit des `GraphChunk`. Chacun contient une liste `nodes` et une
liste `relationships`. Un nœud est un `Node` : on lit ses champs comme des
attributs, pas comme des clés.

- `node.key` est sa clé : 32 caractères hexadécimaux, unique dans le graphe.
- `node.label` est le label du nœud, par exemple `Variable`.
- `node.identity` est ce dont la clé est tirée, par exemple
  `Scoped(dataset='ds123', local_id='v1')`. `ddigraph.urn.text(node.identity)`
  la donne sous forme d'URN.
- `node.properties` contient ses champs. Un champ textuel est un `Text`, avec
  une `value` et une `lang`.
- `node.provenance` dit d'où il vient : `source`, `flavor` et `line`.
- `node.unresolved` vaut `None` pour un vrai nœud. Pour un nœud provisoire,
  il contient la raison pour laquelle la référence n'a pas été résolue.

Une relation est un `Relationship`, avec `type`, `start`, `end`, `ordinal`,
`resolution` et `properties`. Ses extrémités `start` et `end` sont des clés de
nœud, et les deux la précèdent dans le flux. Aucune connaissance propre à DDI
n'est nécessaire. [Identité des nœuds](identity.md) explique les clés et les
nœuds provisoires.

Une lentille devrait suivre les règles que partagent celles qui sont livrées.
Elles sont écrites dans `ddigraph.lens.memory`, la lentille de référence :

- **Fusionner sur la clé.** Écrire un nœud dont la clé est stockée le met à jour.
- **Un nœud provisoire ne change jamais un nœud stocké.** Un vrai nœud remplit
  un nœud provisoire sur place.
- **Garder ce qui ne vous appartient pas.** Un rechargement fixe les propriétés
  que la spécification attribue à l'étiquette, et ne touche jamais une
  propriété ajoutée par un utilisateur.
- **Noter l'appartenance.** Chaque nœud rejoint le jeu de données écrit, et y
  garde sa provenance. `purge()` ne supprime que les nœuds qu'aucun autre jeu
  de données ne contient.
- **Contrôler d'abord.** `ddigraph.lens.memory.check_node()` et
  `check_relationship()` refusent une étiquette, un type, une propriété ou
  une valeur que la spécification ne connaît pas.

## Exemple : adaptateur NetworkX

La lentille NetworkX est livrée avec ddigraph, sous le nom
`ddigraph.lens.networkx.NetworkXLens`. Elle écrit le graphe dans un
`MultiDiGraph` NetworkX pour une analyse locale sans base de données :

```python
import networkx as nx

from ddigraph import iter_graph, urn
from ddigraph.lens.networkx import NetworkXLens

lens = NetworkXLens()
lens.write(iter_graph("ddi.xml", dataset_id="ds123"), dataset_id="ds123")

# Analyser avec NetworkX
print(f"Nœuds : {lens.graph.number_of_nodes()}")
print(f"Relations : {lens.graph.number_of_edges()}")

# Trouver ce vers quoi mène une variable. Un identifiant de nœud est sa clé,
# que ddigraph.urn calcule à partir de l'identité.
v1 = urn.key(urn.Scoped("ds123", "v1"))
print(sorted(lens.graph.nodes[n]["node_labels"][0] for n in nx.descendants(lens.graph, v1)))
```

## Fichiers FragmentInstance

Les fichiers DDI-L FragmentInstance suivent le même chemin que toutes les autres
variantes. `ddigraph.ir.parse()` les lit, et une lentille les écrit. Il n'y a
plus de chargeur ni de module d'écriture à part :

```python
import ddigraph

result = ddigraph.load("questionnaire.xml", target="bolt://localhost:7687")
```

La lentille Neo4j gère :

- Une transaction d'écriture par morceau, que le pilote Neo4j réessaie en cas
  d'erreur transitoire
- La fusion des nœuds sur leur clé, et des relations sur leurs extrémités,
  leur type et leur ordinal
- Le marquage du point d'entrée, par une relation `HAS_ENTRY_POINT` depuis le
  nœud Dataset

### Extension de l'écriture FragmentInstance

Pour changer la façon dont DDI-L est stocké, écrivez votre propre lentille,
comme dans [Écrire votre propre adaptateur](#ecrire-votre-propre-adaptateur).
Ou lisez vous-même le flux :

```python
from ddigraph import iter_graph

for chunk in iter_graph("questionnaire.xml"):
    for node in chunk.nodes:
        custom_backend.store(node.key, node.label, node.properties)
    for rel in chunk.relationships:
        custom_backend.link(rel.start, rel.type, rel.end)
```

## Autres cibles d'adaptateurs

Le patron adaptateur prend en charge divers backends :

| Cible | Cas d'utilisation |
| ------- | ------------------- |
| **Gremlin** | JanusGraph, Amazon Neptune, Azure Cosmos DB |
| **RDF/SPARQL** | Triplestores du web sémantique |
| **Pandas** | Analyse basée sur les DataFrames |
| **JSON/CSV** | Export sous forme de fichiers |
| **GraphQL** | Services de graphe basés sur une API |

### Esquisse d'un adaptateur Gremlin

```python
from gremlin_python.process.graph_traversal import __

from ddigraph import iter_graph
from ddigraph.ir.model import Text


def write_sketch(g, path):
    for chunk in iter_graph(path):
        for node in chunk.nodes:
            vertex = g.addV(node.label).property("key", node.key)
            for name, value in node.properties.items():
                if isinstance(value, Text):
                    value = value.value  # cette esquisse laisse la langue de côté
                vertex = vertex.property(name, value)
            vertex.iterate()
        for rel in chunk.relationships:
            start = g.V().has("key", rel.start)
            end = __.V().has("key", rel.end)
            start.addE(rel.type).to(end).iterate()
```

Le module `ddigraph.backends.gremlin` livré fait de même, avec des upserts groupés et
idempotents sur `key`. Il renomme aussi la propriété `label`, que certains fournisseurs
réservent, en `ddi_label`, et écrit une relation `IN_DATASET` de chaque nœud vers le
sommet de son jeu de données.

## Bonnes pratiques

1. **Opérations par lots** : écrivez chaque lot en un seul envoi ou une seule transaction
2. **Écritures idempotentes** : fusionnez les nœuds sur `key`, et les relations sur leurs extrémités, leur type et leur `ordinal`, pour qu'un rechargement ne change rien
3. **Gestion des erreurs** : contrôlez un lot avant de l'écrire, et relancez en cas de défaillance passagère
4. **Nœuds provisoires** : ne laissez jamais un nœud provisoire écraser un nœud déjà stocké
5. **Décomptes** : renvoyez un `WriteResult` avec les nœuds, les nœuds provisoires et les relations écrits

## Intégration du schéma

Un adaptateur peut lire la spécification de correspondance. Elle donne
chaque étiquette, avec sa saveur et ses propriétés, et chaque type de
relation :

```python
from ddigraph.mm import load_spec

spec = load_spec()  # chaque étiquette et chaque type de relation du graphe
for label in spec.labels[:3]:
    print(label.name, label.flavor, [prop.name for prop in label.properties])
print(len(spec.relationships), "types de relation")
```

## Exemples fonctionnels

ddigraph fournit des lentilles pour Neo4j, PostgreSQL et DuckDB, RDF,
Oxigraph, NetworkX, pandas et la mémoire, et un module d'écriture pour
Gremlin. Ce sont les meilleures références pour en
écrire une nouvelle, car toutes suivent le patron que recommande
[Ajouter de nouveaux backends de graphe](../project/contributing.md#ajouter-de-nouveaux-backends-de-graphe) :
lire le flux de lots `GraphChunk`. Les modules de backend appellent
`ddigraph.backends.graph_chunks()`. Cette fonction enveloppe
`ddigraph.iter_graph()` et le lecteur RDF : elle lit donc aussi bien le XML
DDI que les fichiers RDF, et `ddigraph.backends.write(lens, chunks)` écrit un
flux dans n'importe quelle lentille.

- [`ddigraph/lens/memory.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/memory.py) - la lentille de référence : les règles, les contrôles et la boucle d'écriture communs
- [`ddigraph/lens/networkx.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/networkx.py) - la plus courte : la lentille de référence sur un `MultiDiGraph`
- [`ddigraph/lens/pandas.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/pandas.py) - garde tout en mémoire, pour une cible qui veut toutes les lignes d'un coup
- [`ddigraph/lens/neo4j.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/neo4j.py) - une base de données : une transaction par lot, des instructions générées à partir de la spécification
- [`ddigraph/lens/sql.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/sql.py) - de simples tables dans PostgreSQL ou DuckDB : une transaction par lot, une colonne par type de valeur
- [`ddigraph/lens/rdf.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/rdf.py) - une cible avec son propre vocabulaire
- [`ddigraph/lens/oxigraph.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/lens/oxigraph.py) - sans correspondance à elle : elle reprend la lentille RDF et garde son graphe dans un triplestore Oxigraph
- [`ddigraph/backends/gremlin.py`](https://github.com/pbisson44/ddigraph/blob/main/src/ddigraph/backends/gremlin.py) - un stockage distant : upserts groupés et idempotents, sans lecteur

Consultez [Architecture](architecture.md) pour la conception de bout en bout,
[Identité des nœuds](identity.md) pour les clés et les nœuds provisoires, et
[DDI-L FragmentInstance](fragments.md) pour les détails spécifiques aux fragments.
