---
description: >-
  Une visite de ddigraph en dix minutes : démarrer Neo4j, créer le schéma, charger un fichier DDI et lancer vos premières requêtes Cypher.
---

# 10 minutes avec ddigraph

Ce tutoriel vous présente l'essentiel de **ddigraph** en une dizaine de minutes. À l'issue de cette lecture, vous aurez chargé un fichier DDI XML dans une base de données graphe et exécuté vos premières requêtes.

## Qu'est-ce que DDI ?

La [Data Documentation Initiative (DDI)](https://ddialliance.org/) est un standard international destiné à décrire les données d'enquête, les questionnaires et les métadonnées statistiques. Les fichiers DDI sont des documents XML qui capturent les variables, les questions, les listes de codes, les concepts et les relations qui les unissent -- exactement le type de métadonnées richement connectées qui prennent toute leur valeur dans une base de données graphe.

ddigraph analyse le XML DDI et le transforme en graphe de connaissances. Il lit les trois variantes de DDI : Codebook, Lifecycle et CDI. Neo4j est la cible principale. Vous pouvez aussi exporter en RDF, ou construire un graphe NetworkX, des tables pandas ou un graphe Gremlin.

---

## Installer ddigraph

```bash
pip install ddigraph
```

!!! tip "Version de Python"
    ddigraph nécessite **Python 3.12-3.15**. Vérifiez votre version avec `python --version`.

L'installation de base est légère : lxml, le pilote Neo4j, msgspec, blake3, pydantic, pydantic-settings et orjson. Les autres backends sont des extras optionnels, par exemple `pip install "ddigraph[rdf]"`. La page [Installation](installation.md) en donne la liste complète.

---

## Démarrer Neo4j

La méthode la plus rapide pour obtenir une instance Neo4j locale est d'utiliser Docker :

```bash
docker run --rm --name neo4j-demo \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  neo4j:5
```

Après quelques secondes, la base de données est accessible sur `bolt://localhost:7687` et l'interface web est disponible à l'adresse <http://localhost:7474>.

!!! note "Neo4j Aura"
    Si vous préférez une instance gérée dans le cloud, créez gratuitement une
    base Neo4j Aura à l'adresse <https://neo4j.com/cloud/aura-free/> et
    utilisez l'URI `neo4j+s://` qui vous sera fournie.

!!! tip "Docker non installé ?"
    Si Docker n'est pas installé sur votre machine, vous pouvez également
    utiliser [Neo4j Desktop](https://neo4j.com/download/) qui fournit une
    interface graphique pour gérer vos bases de données locales.

---

## Variables d'environnement

Indiquez à ddigraph comment se connecter à Neo4j :

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=password
```

Vous pouvez aussi placer ces valeurs dans un fichier `.env` dans votre répertoire de travail -- ddigraph le détecte automatiquement.

```ini
# .env
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=password
```

!!! warning "Sécurité"
    Ne versionnez jamais le fichier `.env` dans votre dépôt Git. Ajoutez-le
    à votre `.gitignore`.

---

## Amorcer le schéma

Avant de charger des données, créez le schéma dont les chargements ont besoin :

```bash
ddigraph bootstrap
```

Elle crée une contrainte d'unicité sur la clé `key` des nœuds et une série
d'index de plage, tous nommés `ddigraph_*`. Le même schéma sert aux
fichiers Codebook, DDI-L et DDI-CDI. La commande est idempotente :
l'exécuter plusieurs fois est sans danger.

!!! warning "Une base chargée par ddigraph 0.5"
    Lancez d'abord `ddigraph bootstrap --drop-legacy --dry-run`, et lisez
    [Passer à la 0.6](../project/upgrading.md). Le schéma 0.5 fait échouer
    le chargement d'un deuxième jeu de données.

---

## Charger un fichier DDI

### Via la CLI

La CLI détecte si le fichier est au format DDI Codebook, DDI-L FragmentInstance ou DDI-CDI :

```bash
# DDI Codebook, avec un identifiant de jeu de données et un nom lisible (tous deux facultatifs)
ddigraph load codebook.xml --dataset-id my-survey --dataset-name "Mon enquête"

# DDI-L FragmentInstance : l'identifiant vaut par défaut le nom du fichier, survey
ddigraph load survey.xml

# DDI-CDI : l'identifiant est cdi
ddigraph load cdi.xml
```

Chaque nœud rejoint le jeu de données de son chargement. Un ID Codebook
n'est unique qu'à l'intérieur de son jeu de données : choisissez donc un
identifiant que vous garderez. Un rechargement avec le même identifiant
met à jour les mêmes nœuds. Un rechargement ne fait toutefois qu'ajouter et
mettre à jour. Pour retirer ce qu'un fichier modifié ne contient plus,
rechargez-le avec `--replace`. Chaque chargement affiche une ligne de
récapitulatif. Celle du fichier DDI-L est :

```text
Ingestion complete: dataset_id=survey, nodes_written=7, relationships_written=6, stubs=0, references=5, resolved=5, unresolved=0, conflicts=0
```

`references` compte les références que porte le fichier, et `unresolved`
celles qu'il n'a pas pu résoudre. `conflicts` compte les éléments écartés
parce qu'un élément antérieur avait la même clé. La page
[Identité des nœuds](../user-guide/identity.md) explique chaque décompte.

!!! tip "Exécution à blanc"
    Ajoutez `--dry-run` pour analyser le fichier sans rien écrire dans Neo4j :
    ```bash
    ddigraph load codebook.xml --dataset-id my-survey --dry-run
    ```

### Via l'API Python

Un seul appel fait la même chose depuis Python. Il détecte le format et
lit chacun des trois :

```python
import ddigraph

result = ddigraph.load(
    "survey.xml",
    target="bolt://localhost:7687",
    dataset_id="my-survey",
)
print(result.flavor, result.nodes_written, result.relationships_written)
```

Omettez `target` pour utiliser les paramètres `DDIGRAPH_NEO4J_*` de votre
environnement. Dans du code asynchrone, utilisez plutôt
`await ddigraph.aload(...)`. Le [Démarrage rapide](quickstart.md#plus-de-controle-avance)
montre comment piloter vous-même l'IR du graphe et la lentille Neo4j, si
vous avez besoin de plus de contrôle.

---

## Explorer le graphe avec Cypher

Ouvrez le navigateur Neo4j à l'adresse <http://localhost:7474> et essayez quelques requêtes.

**Compter les nœuds par type :**

```cypher
CALL db.labels() YIELD label
RETURN label, count { MATCH (n) WHERE label IN labels(n) RETURN n } AS count
ORDER BY count DESC
```

**Lister tous les jeux de données :**

```cypher
MATCH (d:Dataset) RETURN d.dataset_id, d.name, d.flavor
```

**Trouver la question derrière chaque variable (DDI Codebook) :**

```cypher
MATCH (v:Variable)-[:ASKED_AS]->(q:Question)
RETURN v.name AS variable, q.question_text AS texte_question
LIMIT 10
```

**Explorer le flux de contrôle d'un instrument DDI-L :**

```cypher
MATCH path = (i:Instrument)-[:HAS_CONSTRUCT*1..3]->(n)
RETURN path
LIMIT 50
```

**Trouver la liste de codes de chaque question (DDI-L) :**

```cypher
MATCH (q:QuestionItem)-[:USES_CODELIST]->(cl:CodeList)
RETURN q.name AS question, cl.label AS liste_de_codes,
       count { (cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->() } AS categories
ORDER BY categories DESC
LIMIT 10
```

---

## Auto-détection du format DDI

ddigraph peut vous indiquer le format d'un fichier sans le charger :

<!-- runnable -->

```bash
ddigraph detect survey.xml
ddigraph detect survey.xml --json
```

```text
Format: lifecycle
File: /home/you/survey.xml
{"path":"/home/you/survey.xml","format":"lifecycle"}
```

En Python :

<!-- runnable -->

```python
import ddigraph

print(ddigraph.detect("survey.xml"))  # "codebook", "lifecycle" ou "cdi"
```

La détection ne lit que l'élément racine du XML : elle est donc rapide même sur les fichiers volumineux.

---

## Utiliser des backends alternatifs

Neo4j est le backend principal, mais aucune base de données n'est
nécessaire pour commencer. Ceci construit un graphe NetworkX en mémoire.
Il faut l'extra : `pip install "ddigraph[networkx]"`.

<!-- runnable -->

```python
from ddigraph.backends.networkx import to_networkx

G = to_networkx("survey.xml")
print(f"Nœuds : {G.number_of_nodes()}, Relations : {G.number_of_edges()}")
```

L'identifiant de chaque nœud est sa clé, 32 caractères hexadécimaux. Son
type est dans l'attribut `node_labels`, une liste comme `["QuestionItem"]`.

!!! tip "Autres backends"
    Pour RDF, utilisez `ddigraph export` avec l'extra `rdf`. Voyez le
    [guide du backend RDF](../backends/rdf.md).

    NetworkX, pandas et Gremlin sont fournis aussi, dans `ddigraph.backends`.
    Voyez les guides [pandas](../backends/pandas.md) et
    [Gremlin](../backends/gremlin.md).

---

## Prochaines étapes

Vous maîtrisez désormais le flux de travail principal : installer, connecter, amorcer, charger, interroger. Voici quelques pistes pour aller plus loin :

- **[Référence de configuration](../reference/configuration.md)** -- toutes les variables d'environnement et options CLI en un seul endroit.
- **[Référence CLI](../reference/cli.md)** -- documentation complète des commandes, y compris les réglages d'ingestion et les options TLS.
- **[Comment ddigraph charge vos données](../user-guide/architecture.md)** -- comment l'IR du graphe, les lots et la lentille Neo4j s'articulent.
- **[Identité des nœuds](../user-guide/identity.md)** -- comment chaque nœud est nommé, et comment une référence trouve sa cible.
- **[Guide DDI-L FragmentInstance](../user-guide/fragments.md)** -- exploration approfondie de la prise en charge de DDI Lifecycle.
- **[Adaptateurs personnalisés](../user-guide/adapter.md)** -- écrire votre propre lentille sur l'IR du graphe.
- **[Programme de formation](../curriculum/index.md)** -- 24 modules, du premier coup d'œil à un fichier jusqu'à un parcours pour chaque moteur.
- **[Optimisation des performances](../advanced/tuning.md)** -- taille des lots et autres réglages.
- **[FAQ](../project/faq.md)** -- questions fréquentes et dépannage.

Bonne exploration !
