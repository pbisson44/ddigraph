---
description: >-
  Charger un fichier DDI dans Neo4j, l'exporter en RDF, ou construire un graphe NetworkX, pandas ou Gremlin, en quelques commandes.
---

# Démarrage rapide

Ce guide vous montre la façon la plus rapide de charger un fichier DDI dans une base de données
graphe. Nous commençons avec **Neo4j** — la configuration la plus courante — puis montrons les
autres options.

Si vous n'avez pas encore installé ddigraph, commencez par [Installation](installation.md).

---

## Étape 1 — Choisissez votre base de données

Choisissez la base de données que vous voulez utiliser. Si vous n'êtes pas sûr, choisissez
Neo4j — c'est l'option la plus complète et la plus facile pour débuter.

=== "Neo4j"

    **Qu'est-ce que c'est ?** Neo4j est une base de données graphe qui stocke les données
    sous forme de nœuds et de relations. C'est le choix recommandé pour la plupart des utilisateurs.

    ```bash
    # Démarrer Neo4j avec Docker (une seule fois)
    docker run -d --name neo4j \
        -p 7474:7474 -p 7687:7687 \
        -e NEO4J_AUTH=neo4j/password \
        neo4j:5

    # Indiquer à ddigraph où se trouve Neo4j
    export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
    export DDIGRAPH_NEO4J_USER=neo4j
    export DDIGRAPH_NEO4J_PASSWORD=password

    # Initialiser le schéma de la base (une seule fois avant le premier chargement)
    ddigraph bootstrap

    # Charger votre fichier DDI
    ddigraph load survey.xml --dataset-id my-survey
    ```

    Après l'exécution, vos métadonnées DDI se trouvent dans Neo4j sous forme de graphe.
    Ouvrez `http://localhost:7474` dans votre navigateur pour l'explorer visuellement.

    **Que fait `bootstrap` ?**
    Il crée une contrainte d'unicité sur la clé `key` des nœuds et une série d'index de
    plage. Le même schéma sert aux fichiers Codebook, DDI-L et DDI-CDI. C'est sûr de
    l'exécuter plusieurs fois — si le schéma existe déjà, rien ne change. Une base chargée
    par ddigraph 0.5 demande d'abord `--drop-legacy` : voir
    [Passer à la 0.6](../project/upgrading.md).

=== "RDF/SPARQL"

    **Qu'est-ce que c'est ?** RDF (Resource Description Framework) est un format pour
    représenter les données sous forme de triplets liés. Utilisez ceci si vous travaillez
    avec des outils du web sémantique ou des triplestores comme Virtuoso, GraphDB ou Stardog.

    ```python
    import ddigraph

    # Un seul appel. Le vocabulaire, la conversion SKOS et les IRI sont
    # gérés pour vous ; voyez le guide RDF pour le détail de la sortie.
    result = ddigraph.export("survey.xml", "output.ttl", format="turtle")
    print(result.triples, "triples")
    ```

=== "NetworkX"

    **Qu'est-ce que c'est ?** NetworkX est une bibliothèque Python pour analyser des graphes
    en mémoire — aucune base de données séparée requise. Utilisez ceci pour des analyses
    locales rapides ou du prototypage.

    ```python
    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("survey.xml")
    print(f"Chargé : {G.number_of_nodes()} nœuds, {G.number_of_edges()} relations")
    ```

=== "pandas"

    **Qu'est-ce que c'est ?** pandas range le graphe dans des tableaux : une ligne par nœud,
    une par relation, et une par nœud dans chaque jeu de données qui le contient. Utilisez
    ceci quand l'étape suivante est un tableur ou un rapport.

    ```python
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes("survey.xml")
    # node_labels est une liste d'étiquettes de type : on l'éclate avant de compter
    print(frames.nodes["node_labels"].explode().value_counts())
    ```

=== "Gremlin"

    **Qu'est-ce que c'est ?** Gremlin est un langage de requête graphe pris en charge par
    des bases de données comme JanusGraph, Amazon Neptune et Azure Cosmos DB.

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)

    result = write_gremlin(g, "survey.xml")  # sans risque si on le relance
    print(result.nodes, "sommets,", result.relationships, "arêtes")

    connection.close()
    ```

---

## Étape 2 — Vérifier le format (optionnel)

ddigraph détecte automatiquement si votre fichier est DDI Codebook, DDI Lifecycle ou DDI-CDI.
Vous pouvez vérifier manuellement avec :

```python
from ddigraph import detect_ddi_format

format_type = detect_ddi_format("survey.xml")
print(format_type)  # "codebook", "lifecycle" ou "cdi"
```

**Que signifient ces formats ?**

| Format | Élément XML racine | À utiliser quand |
|---|---|---|
| `codebook` | `<codeBook>` ou `<codebook>` | Archives d'enquêtes traditionnelles |
| `lifecycle` | `<FragmentInstance>` | Outils de conception de questionnaires (DDI-L 3.1 / 3.2 / 3.3) |
| `cdi` | Espace de noms DDI-CDI | Projets d'intégration inter-domaines |

Si vous n'êtes pas sûr du format de votre fichier, exécutez `detect_ddi_format` et il vous
le dira.

Le format n'est que la première question. Pour voir ce que contient
vraiment le fichier, affichez-en un aperçu. Aucune base n'est requise :

<!-- runnable -->

```bash
ddigraph preview survey.xml
```

La commande affiche un décompte par type de nœud et par relation : vous
savez donc ce qu'un chargement produirait avant de le lancer.
`--format html -o preview.html` écrit le même résumé sous forme de page
à ouvrir dans un navigateur. Voyez la
[référence CLI](../reference/cli.md#apercu-dun-fichier) pour les autres
formats.

---

## Étape 3 — Charger depuis Python

L'API Python reflète la CLI. Un seul appel charge un fichier. Il
détecte le format et écrit vers votre cible. Créez d'abord le schéma, une
seule fois, avec `ddigraph bootstrap` ou `ddigraph.bootstrap()`. Un seul
schéma sert à tous les formats :

```python
import ddigraph

result = ddigraph.load(
    "survey.xml",
    target="neo4j://localhost:7687",
    dataset_id="my-survey",
)
print(result.flavor, result.nodes_written, result.relationships_written)
```

`target` est une URL Neo4j (`bolt://...` ou `neo4j://...`). Omettez-la
pour utiliser la connexion de votre environnement. `dataset_id` vaut par
défaut le nom du fichier sans son extension. `result` compte aussi les
références que porte le fichier, celles qu'il a résolues, et les éléments
écartés parce qu'un élément antérieur avait la même clé : voir
[Identité des nœuds](../user-guide/identity.md). Il existe aussi une
forme asynchrone, `ddigraph.aload(...)`, avec les mêmes arguments.
Pour les autres backends (RDF, Gremlin, NetworkX, pandas), voyez les
onglets de l'étape 1 et les pages [Backends](../backends/neo4j.md).

Détecter le format d'un fichier sans le charger :

```python
import ddigraph

print(ddigraph.detect("survey.xml"))  # 'codebook', 'lifecycle' ou 'cdi'
```

### Plus de contrôle (avancé)

Pour piloter vous-même un chargement, lisez le fichier en flux d'IR de
graphe avec `ddigraph.ir.parse`. Écrivez-le ensuite avec la lentille (lens)
Neo4j, `ddigraph.lens.neo4j.Neo4jLens`. C'est ce que fait `ddigraph.load`
pour tous les formats :

```python
from neo4j import GraphDatabase

from ddigraph import ir
from ddigraph.config import Settings
from ddigraph.graph.bootstrap import bootstrap_schema
from ddigraph.lens.neo4j import Neo4jLens

settings = Settings()
driver = GraphDatabase.driver(
    settings.neo4j_uri,
    auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
)

with driver:
    # Initialiser le schéma (sûr à exécuter à chaque fois)
    bootstrap_schema(driver, database=settings.neo4j_database)

    # Lire le fichier en flux d'IR ; le format est détecté
    chunks = ir.parse("survey.xml", dataset_id="my-survey", chunk_size=settings.chunk_size)

    # L'écrire avec la lentille Neo4j, comme le fait ddigraph.load
    lens = Neo4jLens(driver, database=settings.neo4j_database)
    result = lens.write(chunks, dataset_id="my-survey")

print(f"Chargé : {result}")
```

---

## Étape 4 — Explorer vos données

Maintenant que vos données sont chargées, exécutez quelques requêtes pour voir ce qu'il y a.

### Dans Neo4j Browser (`http://localhost:7474`)

Exécutez-les une à la fois. Chacune est une requête distincte.

Compter tous les nœuds par type :

```cypher
MATCH (n)
RETURN labels(n) AS type, count(n) AS nombre
ORDER BY nombre DESC
```

Lister les variables d'un jeu de données Codebook :

```cypher
MATCH (d:Dataset {dataset_id: 'my-survey'})<-[:IN_DATASET]-(v:Variable)
RETURN v.ddi_id, v.name, v.label
```

Questions avec leurs listes de réponses (DDI-L) :

```cypher
MATCH (q:QuestionItem)-[:USES_CODELIST]->(cl:CodeList)
RETURN q.name, q.question_text, cl.label
```

### En Python (NetworkX)

Il faut l'extra : `pip install "ddigraph[networkx]"`.

Le parcours des chemins demande un fichier DDI-L. Les graphes Codebook et
CDI n'ont pas de nœud `Instrument` : le script saute donc cette étape pour
eux. L'export GraphML fonctionne pour tous les fichiers.

<!-- runnable -->

```python
import networkx as nx

from ddigraph.backends import flatten
from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")

# Les identifiants de nœuds sont des clés : on cherche les nœuds par leurs types
instrument = next((n for n, d in G.nodes(data=True) if "Instrument" in d["node_labels"]), None)
question = next((n for n, d in G.nodes(data=True) if "QuestionItem" in d["node_labels"]), None)

if instrument is not None and question is not None:
    # Tous les chemins de l'instrument jusqu'à la question
    for path in nx.all_simple_paths(G, source=instrument, target=question, cutoff=5):
        print(" -> ".join(G.nodes[n]["node_labels"][0] for n in path))

# Exporter pour la visualisation. GraphML ne stocke que des valeurs simples :
# on joint les listes avec "|" et on laisse de côté la provenance.
H = nx.MultiDiGraph()
records = ("memberships", "provenance")
for node, data in G.nodes(data=True):
    H.add_node(node, **{k: flatten(v) for k, v in data.items() if k not in records})
for start, end, (rel_type, _ordinal), data in G.edges(keys=True, data=True):
    H.add_edge(start, end, type=rel_type, **data)
nx.write_graphml(H, "ddi_graph.graphml")
```

---

## Et ensuite ?

- **[Vos premières requêtes](first-queries.md)** — guide étape par étape pour explorer vos données
- **[Modèle des relations](../user-guide/relationships.md)** — tous les types de nœuds et relations
- **[Optimisation des performances](../advanced/tuning.md)** — optimiser pour les grands fichiers
- **[Référence CLI](../reference/cli.md)** — toutes les commandes disponibles
