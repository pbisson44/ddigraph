---
description: >-
  Écrire des métadonnées DDI dans des bases Gremlin comme JanusGraph, Amazon Neptune et Azure Cosmos DB.
---

# Backend Gremlin

ddigraph écrit dans toute base de données graphe qui parle Gremlin, le
langage de requête d'Apache TinkerPop.

!!! info "Nouveau en 0.5.1"
    Ce convertisseur est fourni dans `ddigraph.backends` depuis 0.5.1.
    Auparavant, c'était un script de démo hors du paquet.

!!! info "Modifié en 0.6.0"
    `write_gremlin` identifie chaque sommet par sa propriété `key`.
    Cherchez-en un avec `g.V().has("key", key)`. Chaque nœud reçoit aussi
    une relation `IN_DATASET` vers le sommet Dataset. Les sommets écrits
    par la 0.5 ne correspondent pas aux nouvelles clés : rechargez dans un
    graphe vide. Voir [Passer à la 0.6](../project/upgrading.md#python).

## Bases de données prises en charge

| Base de données | Connexion | Usage |
| --------------- | --------- | ----- |
| **Apache TinkerGraph** | En mémoire, via Gremlin Server | Tests locaux, développement |
| **JanusGraph** | WebSocket | Production, distribué |
| **Amazon Neptune** | WebSocket | Cloud AWS, service géré |
| **Azure Cosmos DB** | WebSocket | Cloud Azure, API Gremlin |

## Dépendances

gremlinpython est un extra optionnel :

```bash
pip install "ddigraph[gremlin]"
```

Pour essayer en local, lancez l'image officielle du serveur :

```bash
docker run --rm -p 8182:8182 tinkerpop/gremlin-server:3.8.2
```

## Charger du DDI

`write_gremlin` prend une source de traversée et un fichier. Elle renvoie le
nombre de sommets et d'arêtes écrits.

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal

from ddigraph.backends.gremlin import write_gremlin

connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)

result = write_gremlin(g, "survey.xml")
print(
    result.nodes, "sommets,", result.relationships, "arêtes,", result.memberships, "appartenances"
)

connection.close()
```

Le fichier peut être du DDI XML de n'importe quelle variante, ou un export
RDF comme `survey.ttl`. Vous pouvez aussi passer des blocs déjà obtenus avec
`ddigraph.iter_graph()`.

## Ce qui est écrit

- **Chaque sommet a une `key`.** C'est la clé du nœud, 32 caractères
  hexadécimaux, la même dans tous les backends. Trouvez un sommet par elle :
  `g.V().has("key", "e17630d934098041870a02c603a884e6")`. Le label du sommet
  est le type du nœud, comme `QuestionItem`, et `identity` contient son
  identité en texte, comme `urn:ddi:test.org:q1:1.0`.
- **Chaque nœud rejoint son jeu de données.** Le sommet Dataset représente
  le fichier. Chaque autre sommet a une arête `IN_DATASET` vers lui, avec la
  `source`, la `flavor` et la `line` d'où vient le nœud, comme dans Neo4j.
- **Le chargement peut être répété.** Chaque écriture est un upsert. Un
  sommet n'est créé que si aucun sommet n'a sa clé. Une arête n'est créée
  que si aucune arête du même type, avec le même `ordinal`, ne relie déjà
  les deux mêmes sommets. Chargez un fichier deux fois : rien ne change.
- **Les arêtes portent `ordinal` et `resolution`.** `ordinal` est la place
  de l'arête dans une liste ordonnée, et n'est rempli que sur une arête
  ordonnée. `resolution` dit comment une référence a trouvé son extrémité,
  comme `exact`.
- **Un nœud de remplacement a une `unresolved_reason`.** Il tient lieu
  d'une référence que le fichier ne résout pas. Quand un chargement
  ultérieur apporte le vrai nœud, celui-ci le remplit sur place et retire la
  raison. Le sommet garde le label avec lequel il a été créé, car un sommet
  TinkerPop ne peut pas changer de label.
- **`label` est renommé** en `ddi_label`. Certaines bases traitent ce nom
  comme le label propre de l'élément, et Cosmos DB le rejette d'emblée.
- **Une propriété de texte `p` fait deux propriétés :** `p`, la chaîne, et
  `p_lang`, sa langue, quand elle en a une. `label` devient donc `ddi_label`
  et `ddi_label_lang`.
- **Les listes deviennent des chaînes**, jointes avec `|`. Les bases
  diffèrent trop dans leur façon de stocker les listes pour s'y fier.

Les sommets écrits par ddigraph 0.5 n'ont pas de `key` : ils ne
correspondent donc pas. Chargez dans un graphe vide.

## Options

| Option | Défaut | Description |
| -------- | --------- | ------------- |
| `batch_size` | `50` | Sommets ou arêtes par requête |
| `cardinality` | `"single"` | Remplace une valeur au rechargement. Passez `None` si votre base n'accepte que les propriétés de liste |
| `flavor` | détectée | Force une variante DDI |
| `dataset_id` | nom du fichier | Le jeu de données que rejoignent les nœuds, pour toutes les variantes |
| `dataset_name` | aucun | Un nom lisible pour le sommet Dataset |
| `huge_tree` | `False` | Lever les limites de taille XML, pour des fichiers de confiance. Voir [Fichiers XML volumineux](../reference/configuration.md#fichiers-xml-volumineux) |

Le résultat compte `nodes`, `relationships` et `memberships`, les arêtes
`IN_DATASET`. Il a aussi un compteur `skipped` : les arêtes qui n'ont pas pu
être écrites parce qu'un sommet d'extrémité manquait. Il devrait valoir
zéro. Sinon, le journal indique combien.

## Vitesse

Chaque requête coûte un aller-retour vers le serveur : les écritures
partent donc par lots. Sur un gros graphe, indexez d'abord `key` : chaque
upsert cherche un sommet par elle. La façon d'ajouter un index dépend de la
base. JanusGraph passe par son API de gestion. Neptune indexe déjà chaque
propriété.

## Retirer un jeu de données

ddigraph n'a pas de fonction qui retire un jeu de données de Gremlin :
vous écrivez donc la traversée vous-même. Attention : un sommet peut
appartenir à plus d'un jeu de données. Un nœud DDI-L ou DDI-CDI qui a un
URN a la même clé dans tous les fichiers qui le contiennent. Deux jeux de
données qui le contiennent partagent donc **un seul** sommet, avec une
arête `IN_DATASET` vers chaque sommet Dataset. La clé d'un nœud Codebook
inclut l'identifiant de son jeu de données : il n'est jamais partagé.

Ne supprimez donc pas tous les membres. Supprimez les membres qui n'ont
aucune arête `IN_DATASET` vers un autre jeu de données, puis le sommet
Dataset. Un sommet partagé ne perd que son arête vers le jeu de données
retiré. Avec `g` de [Charger du DDI](#charger-du-ddi) :

```python
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


drop_dataset(g, "survey")
```

Un simple `in_("IN_DATASET").drop()` supprimerait aussi les sommets que
d'autres jeux de données contiennent. Ne videz jamais un graphe partagé
avec `g.V().drop()`. La section 6 du
[module 22](../curriculum/module-22-gremlin.md) du programme de formation
le montre pas à pas.

## Requêtes Gremlin

### Traversées de base

```groovy
// Compter les sommets par label
g.V().groupCount().by(label)

// Trouver tous les QuestionItem
g.V().hasLabel('QuestionItem').valueMap(true)

// Obtenir un nœud par sa clé
g.V().has('key', 'e17630d934098041870a02c603a884e6').valueMap(true)

// Ou par son URN DDI
g.V().has('QuestionItem', 'urn', 'urn:ddi:test.org:q1:1.0').valueMap(true)

// Les nœuds d'un jeu de données, par type
g.V().has('Dataset', 'dataset_id', 'survey').in('IN_DATASET').groupCount().by(label)
```

### Traversées de relations

```groovy
// De l'instrument vers toutes les constructions
g.V().hasLabel('Instrument').out('HAS_CONSTRUCT').valueMap(true)

// Les questions avec leurs listes de codes
g.V().hasLabel('QuestionItem')
    .as('q')
    .out('USES_CODELIST')
    .as('cl')
    .select('q', 'cl')
    .by(valueMap('ddi_label', 'question_text'))
    .by(valueMap('ddi_label'))

// Les catégories d'une liste de codes, dans l'ordre des codes. En DDI 3.2
// et 3.3, la liste CONTAINS des codes, et chaque code HAS_CATEGORY sa catégorie.
g.V().has('CodeList', 'urn', 'urn:ddi:example.nso:cl-yesno:1')
    .outE('CONTAINS')
    .order().by('ordinal')
    .inV()
    .out('HAS_CATEGORY')
    .values('ddi_label')
```

### Requêtes de chemins

```groovy
// Chemin complet de l'instrument aux questions
g.V().hasLabel('Instrument')
    .repeat(out('HAS_CONSTRUCT'))
    .until(hasLabel('QuestionConstruct'))
    .out('REFERENCES_QUESTION')
    .path()
    .by('ddi_id')

// Branches conditionnelles
g.V().hasLabel('IfThenElse')
    .project('then', 'else')
    .by(out('THEN').values('ddi_id').fold())
    .by(out('ELSE').values('ddi_id').fold())
```

## Configuration propre à chaque base

### JanusGraph

```python
from gremlin_python.driver.serializer import GraphSONSerializersV3d0

connection = DriverRemoteConnection(
    "ws://localhost:8182/gremlin", "g", message_serializer=GraphSONSerializersV3d0()
)
```

### Amazon Neptune

```python
connection = DriverRemoteConnection(
    "wss://your-cluster.region.neptune.amazonaws.com:8182/gremlin", "g"
)
```

Avec l'authentification IAM, signez la requête WebSocket avec SigV4. La
documentation AWS explique comment.

### Azure Cosmos DB

```python
from gremlin_python.driver import serializer

connection = DriverRemoteConnection(
    "wss://your-account.gremlin.cosmos.azure.com:443/",
    "g",
    username="/dbs/your-database/colls/your-graph",
    password="your-primary-key",
    message_serializer=serializer.GraphSONSerializersV2d0(),
)
```

## Voir aussi

- [NetworkX](networkx.md) - Le même graphe, en mémoire
- [pandas](pandas.md) - Le même graphe, en trois tableaux
- [Modèle de relations](../user-guide/relationships.md) - Types de relations DDI
- [Documentation Apache TinkerPop](https://tinkerpop.apache.org/docs/current/)
