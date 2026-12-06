---
description: >-
  Module 22 du cours ddigraph : écrire un graphe DDI dans un serveur Gremlin,
  voir ce que fait l'écriture, et interroger le graphe avec vos propres parcours.
---

# Module 22 : Gremlin

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Vous connecter à Gremlin Server avec gremlinpython, écrire un fichier DDI avec `write_gremlin`, et lire son `GremlinResult`.
    - **O2.** Expliquer pourquoi ddigraph ne fait qu'écrire dans Gremlin, et ce que cela implique pour `ddigraph.query` et pour relire le graphe.
    - **O3.** Prévoir ce qu'une écriture met dans le graphe : des sommets insérés ou mis à jour selon leur `key`, des arêtes `IN_DATASET`, `ddi_label` à la place de `label`, et des listes jointes par `|`.
    - **O4.** Écrire vos propres parcours : compter par étiquette les sommets d'un jeu de données, trouver les variables d'une question, et lister les catégories d'une liste de codes en passant par ses codes.
    - **O5.** Retirer un jeu de données du graphe sans toucher aux sommets qu'un autre jeu de données partage.

**Prérequis :** [Module 7](module-07-first-database.md)

**Durée :** 40 min en autonomie / 55 min avec instructeur.

**Besoins :** Gremlin Server 3.8, dans Docker (`tinkerpop/gremlin-server:3.8.2` ; le [module 2](module-02-setup.md) le démarre), et l'extra `gremlin`. Les onglets Neo4j, facultatifs, demandent Neo4j 5 comme au module 7.

**Nouveau dans ce module :** `ddigraph.backends.gremlin.write_gremlin`, `GremlinResult`, `DriverRemoteConnection`, `traversal().with_()`, les étapes `V`, `has`, `in_`, `out`, `out_e`, `in_v`, `where`, `order`, `group_count`, `project`, `union`, `not_` et `drop`

---

## 1. Gremlin et la famille TinkerPop

[Apache TinkerPop](https://tinkerpop.apache.org/) est une couche commune à
de nombreuses bases de données de graphes. Son langage de requête
s'appelle **Gremlin**. Une requête Gremlin est un **parcours** (*traversal*) :
une chaîne d'étapes qui se promène dans le graphe. `g.V()` part de tous
les sommets, `.has(...)` en garde certains, `.out(...)` suit les arêtes
vers l'avant, et ainsi de suite.

Le graphe est un **graphe de propriétés**, comme dans Neo4j (module 7).
Un **sommet** est un nœud, une **arête** relie deux sommets, et chacun a
une **étiquette** et des **propriétés**. Beaucoup de bases parlent
Gremlin :

- **TinkerGraph**, un graphe en mémoire dans Gremlin Server, pour les
  tests et pour ce module ;
- **JanusGraph**, un graphe libre pour de grands volumes répartis ;
- **Amazon Neptune**, un graphe géré sur AWS ;
- **Azure Cosmos DB**, par son API Gremlin.

ddigraph écrit dans chacune de la même façon. Seuls les détails de
connexion changent : la page du
[moteur Gremlin](../backends/gremlin.md#configuration-propre-a-chaque-base)
les donne pour JanusGraph, Neptune et Cosmos DB.

Démarrez Gremlin Server, si le module 2 ne l'a pas déjà fait, et
installez l'extra. Le serveur écoute à `ws://localhost:8182/gremlin` :

```bash
docker run -d --name ddigraph-gremlin -p 8182:8182 tinkerpop/gremlin-server:3.8.2
pip install "ddigraph[gremlin]"
```

## 2. Se connecter et écrire un fichier

gremlinpython est le client Python de Gremlin. `DriverRemoteConnection`
ouvre un WebSocket vers le serveur, et `traversal().with_(connection)`
vous donne `g`, le point de départ de tout parcours. `write_gremlin(g, path)`
lit ensuite un fichier DDI et l'écrit. Le fichier est ici l'enquête
d'exemple du cours, une Enquête sur la population active en
DDI-Lifecycle 3.3 : son questionnaire, ses questions, ses listes de codes
et ses variables.

Chaque script de ce module commence par retirer ce qu'une exécution
précédente a écrit, pour que vous puissiez le relancer. C'est le rôle de
la fonction `drop_dataset`. La section 6 explique pourquoi elle est écrite
ainsi.

<!-- runnable: gremlin -->

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P

from ddigraph.backends.gremlin import write_gremlin


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
drop_dataset(g, "m22-survey")

for attempt in ("first", "second"):
    result = write_gremlin(g, "tests/fixtures/lfs_lifecycle.xml", dataset_id="m22-survey")
    members = g.V().has("Dataset", "dataset_id", "m22-survey").in_("IN_DATASET").count().next()
    print(attempt, "write:", result, "->", members, "members")
connection.close()
```

Résultat attendu :

<!-- output -->

```text
first write: GremlinResult(nodes=87, relationships=108, memberships=86, skipped=0) -> 86 members
second write: GremlinResult(nodes=87, relationships=108, memberships=86, skipped=0) -> 86 members
```

Le `GremlinResult` compte ce que l'écriture a envoyé :

- `nodes` : les sommets, celui du Dataset compris ;
- `relationships` : les arêtes du fichier ;
- `memberships` : les arêtes `IN_DATASET`, une de chaque nœud vers le
  sommet Dataset ;
- `skipped` : les arêtes non écrites parce qu'un de leurs sommets
  manquait. Ce nombre devrait valoir 0.

Les 87 sommets sont les 86 nœuds de l'enquête et le sommet Dataset. La
seconde écriture donne les mêmes nombres, et le jeu de données a
toujours 86 membres. Chaque écriture est un **upsert** : elle cherche
d'abord le sommet ou l'arête, et ne le crée que s'il manque. Charger deux
fois un fichier ne change donc rien.

Lisez de gauche à droite le parcours qui compte les membres : partir des
sommets d'étiquette `Dataset` dont le `dataset_id` vaut `m22-survey`,
remonter les arêtes `IN_DATASET` entrantes, compter. Python écrit l'étape
`in_`, car `in` est un mot réservé de Python. `.next()` exécute le parcours
et rend son unique résultat. `.to_list()` les rend tous, et `.iterate()`
exécute un parcours pour son seul effet, comme le fait `drop`.

Chaque étape ajoutée modifie l'objet parcours lui-même, et un parcours ne
s'exécute qu'une fois. Repartez donc de `g` pour chaque question, comme le
fait la boucle ci-dessus, au lieu de réutiliser une variable déjà
exécutée.

## 3. Un sens unique

ddigraph **écrit** dans Gremlin. Il n'a pas de lecteur pour Gremlin. Le
module `ddigraph.backends.gremlin` contient `write_gremlin` et
`GremlinResult`, et rien qui relise un sommet dans le graphe de ddigraph.

Gremlin n'est donc pas une cible de `ddigraph.query`. Ce module traduit
une requête en Cypher, en SPARQL ou en SQL
([module 10](module-10-one-query-many-engines.md)), mais pas en Gremlin.
Donnez une source de parcours à `run`, et il le dit :

<!-- runnable: gremlin -->

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal

from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, count, node, run

query = Query(match=[node("v", "Variable")], returns=[count()])

connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
try:
    run(query, g)
except TypeError as error:
    print("TypeError:", error)
connection.close()

lens = MemoryLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m22-codebook"),
    dataset_id="m22-codebook",
)
print("in memory:", run(query, lens))
```

Résultat attendu :

<!-- output -->

```text
TypeError: Cannot run a query on a GraphTraversalSource
in memory: [(7,)]
```

La même requête, exécutée en mémoire sur le fichier Codebook de
l'enquête, compte ses 7 variables.

Cela décide de la façon de travailler avec Gremlin :

- **Le fichier DDI reste la source.** Pour reconstruire le graphe,
  réécrivez le fichier. Pour vérifier ce que ddigraph a écrit, lisez le
  fichier avec `ir.parse` ou une lentille qui a un lecteur.
- **Les questions au graphe Gremlin sont vos propres parcours.** Les
  sections 5 et 6 en écrivent.
- **`ddigraph.query` tourne ailleurs.** Exécutez-la sur le même fichier
  en mémoire, comme ci-dessus, ou sur Neo4j, en SQL ou dans un dépôt
  RDF.

## 4. Ce que l'écriture met dans le graphe

L'écriture suit quelques règles, pour que le graphe se comporte de la même
façon dans toutes les bases Gremlin :

- **Chaque sommet a une `key`.** C'est la clé du nœud : 32 caractères
  hexadécimaux, la même que dans Neo4j et dans tous les autres moteurs.
  L'écriture retrouve un sommet par elle, avec `g.V().has("key", ...)`.
  L'étiquette du sommet est le type du nœud, et `identity` contient son
  identité sous forme de texte.
- **Chaque nœud rejoint son jeu de données.** Une arête `IN_DATASET` va
  de chaque nœud au sommet Dataset. Elle porte le fichier `source`, sa
  `flavor` et la `line` d'où vient le nœud.
- **`label` devient `ddi_label`.** Certaines bases lisent une propriété
  nommée `label` comme l'étiquette du sommet lui-même, et Cosmos DB la
  refuse. Une propriété texte `p` reçoit aussi `p_lang` quand elle a une
  langue.
- **Une liste devient une seule chaîne**, ses éléments joints par `|`.
  Les bases rangent les listes de trop de façons différentes pour qu'on
  s'y fie.

Les scripts ci-dessous écrivent le fichier Codebook de l'enquête. Ils
donnent d'abord à la variable `REGION` deux références externes, que
ddigraph lit comme une liste : les URN de son concept et de son univers
dans le fichier DDI-L de l'enquête. Puis ils affichent ce nœud et son
arête `IN_DATASET`. L'onglet
Neo4j charge le même fichier dans Neo4j, comme au module 7, pour que vous
puissiez comparer :

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from pathlib import Path

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    # Donner deux références à la variable REGION : une propriété liste
    xml = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
    label = "<labl>Region of residence</labl>"
    references = (
        "<ConceptReference><URN>urn:ddi:example.nso:concept-geography:1</URN></ConceptReference>"
        "<UniverseReference><URN>urn:ddi:example.nso:universe-persons15:1</URN></UniverseReference>"
    )
    Path("codebook.xml").write_text(xml.replace(label, label + references))

    ddigraph.bootstrap()
    ddigraph.load("codebook.xml", dataset_id="m22-codebook", replace=True)

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(
            """
            MATCH (v:Variable {name: 'REGION'})-[m:IN_DATASET]->(:Dataset {dataset_id: $dataset})
            RETURN v.key AS key, v.identity AS identity, v.label AS label,
                   v.external_references AS external_references, properties(m) AS membership
            """,
            dataset="m22-codebook",
        )
    node = records[0]
    for name in ("key", "identity", "label", "external_references"):
        print(name, "=", node[name])
    print("IN_DATASET:", sorted(node["membership"].items()))
    ```

    <!-- output -->

    ```text
    key = c44d23708f187318f27abda064fa0aa2
    identity = urn:ddigraph:scoped:m22-codebook:V4
    label = Region of residence
    external_references = ['urn:ddi:example.nso:concept-geography:1', 'urn:ddi:example.nso:universe-persons15:1']
    IN_DATASET: [('flavor', 'codebook'), ('line', 73), ('source', 'codebook.xml')]
    ```

    Neo4j garde le nom de propriété `label`, et range les références dans
    une vraie liste.

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from pathlib import Path

    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    # Donner deux références à la variable REGION : une propriété liste
    xml = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
    label = "<labl>Region of residence</labl>"
    references = (
        "<ConceptReference><URN>urn:ddi:example.nso:concept-geography:1</URN></ConceptReference>"
        "<UniverseReference><URN>urn:ddi:example.nso:universe-persons15:1</URN></UniverseReference>"
    )
    Path("codebook.xml").write_text(xml.replace(label, label + references))

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-codebook")
    write_gremlin(g, "codebook.xml", dataset_id="m22-codebook")

    region = g.V().has("Variable", "name", "REGION").has("dataset_id", "m22-codebook")
    vertex = region.value_map().by(__.unfold()).next()
    for name in ("key", "identity", "ddi_label", "external_references"):
        print(name, "=", vertex[name])
    membership = (
        g.V().has("Variable", "name", "REGION").has("dataset_id", "m22-codebook").out_e("IN_DATASET")
    )
    print("IN_DATASET:", sorted(membership.value_map().next().items()))
    connection.close()
    ```

    <!-- output -->

    ```text
    key = c44d23708f187318f27abda064fa0aa2
    identity = urn:ddigraph:scoped:m22-codebook:V4
    ddi_label = Region of residence
    external_references = urn:ddi:example.nso:concept-geography:1|urn:ddi:example.nso:universe-persons15:1
    IN_DATASET: [('flavor', 'codebook'), ('line', 73), ('source', 'codebook.xml')]
    ```

    Deux différences avec Neo4j : le libellé est dans `ddi_label`, et les
    deux références forment une seule chaîne, jointe par `|`. Pour
    retrouver la liste, découpez-la : `value.split("|")`.

La clé, l'identité et l'appartenance sont les mêmes des deux côtés : c'est
un seul graphe. Dans l'onglet Gremlin, `value_map()` rend chaque propriété
sous forme de liste, car une propriété Gremlin peut contenir plusieurs
valeurs. `.by(__.unfold())` sort chaque valeur de sa liste. `__` commence
un parcours anonyme : un morceau de parcours utilisé à l'intérieur d'une
étape, ici dans `by`. La clé dépend de l'identifiant du jeu de données,
car un identifiant Codebook n'est unique qu'à l'intérieur de son fichier.

## 5. Vos propres parcours

Voici trois questions que vous poserez souvent. Chacune part des membres
d'un seul jeu de données, si bien qu'elle ne mélange jamais les données
d'un autre module. Chaque onglet pose la même question à un autre moteur,
et affiche la même réponse.

**Compter les sommets par étiquette.** En Gremlin,
`group_count().by(T.label)` regroupe les sommets par étiquette et compte
chaque groupe :

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.bootstrap()
    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m22-codebook", replace=True)

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(
            """
            MATCH (n)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
            UNWIND [label IN labels(n) WHERE label <> 'DDINode'] AS label
            RETURN label, count(*) AS n
            ORDER BY n DESC, label
            LIMIT 5
            """,
            dataset="m22-codebook",
        )
    for record in records:
        print(record["label"], record["n"])
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    Dans Neo4j, chaque nœud porte aussi l'étiquette `DDINode` : la requête
    l'écarte.

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P, T

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-codebook")
    write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m22-codebook")

    members = g.V().has("Dataset", "dataset_id", "m22-codebook").in_("IN_DATASET")
    counts = members.group_count().by(T.label).next()
    for label, n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:5]:
        print(label, n)
    connection.close()
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    Un sommet n'a qu'une étiquette, son type : il n'y a rien à écarter. Le
    tri se fait en Python, sur le dictionnaire que renvoie Gremlin.

=== "DuckDB"

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    lens = SQLLens(duckdb.connect())  # une base DuckDB en mémoire
    stream = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m22-codebook")
    lens.write(stream, dataset_id="m22-codebook")
    rows = lens.fetch("""
        SELECT l.type_label, count(*) AS n
        FROM ddigraph_memberships AS m
        JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
        WHERE m.dataset = 'm22-codebook' AND l.type_label <> 'Dataset'
        GROUP BY l.type_label
        ORDER BY n DESC, l.type_label
        LIMIT 5
    """)
    for label, n in rows:
        print(label, n)
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    La lentille SQL range le graphe dans des tables ordinaires : une ligne
    par appartenance et une par étiquette de type. Le
    [module 20](module-20-sql.md) les présente toutes.

Les nombres montrent comment fonctionne DDI-Codebook. Chacune des 7
variables a son propre concept : il y a donc 7 sommets `Concept` pour 5
concepts. « Demographic characteristics » apparaît trois fois, pour SEX,
AGE et AGEGRP. Un Codebook répète le texte, là où DDI-L range un concept
une seule fois et pointe vers lui. Seules 5 variables ont une `Question` :
AGEGRP et ILOSTAT sont dérivées d'autres réponses, et ne sont donc
posées à personne.

**Trouver les variables d'une question.** En DDI-L, une variable
`REFERENCES_QUESTION` chaque question dont elle vient : les variables sont
donc au départ de l'arête. En Gremlin, `in_("REFERENCES_QUESTION")`
remonte jusqu'à elles. Une construction de question, la place de la
question dans le questionnaire, utilise le même type d'arête :
`has_label("Variable")` ne garde donc que les variables. Le sommet d'une
question peut aussi être partagé avec un autre jeu de données
(section 6), qui peut y ajouter ses propres variables. `where` ne garde
donc que les variables de ce jeu de données. `project` construit un
résultat par question, avec une valeur pour chaque nom donné, dans
l'ordre :

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.bootstrap()
    ddigraph.load("tests/fixtures/lfs_lifecycle.xml", dataset_id="m22-survey", replace=True)

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(
            """
            MATCH (q:QuestionItem)-[:IN_DATASET]->(survey:Dataset {dataset_id: $dataset})
            RETURN q.name AS question,
                   [(v:Variable)-[:REFERENCES_QUESTION]->(q)
                    WHERE (v)-[:IN_DATASET]->(survey) | v.name] AS variables
            ORDER BY question
            """,
            dataset="m22-survey",
        )
    for record in records:
        print(record["question"], "->", sorted(record["variables"]))
    ```

    <!-- output -->

    ```text
    AGE -> ['AGE', 'AGEGRP']
    AVAIL -> ['ILOSTAT']
    EDUC -> ['EDUC']
    HOURS -> ['HOURS']
    LOOK -> ['ILOSTAT']
    REGION -> ['REGION']
    SEX -> ['SEX']
    WORK -> ['ILOSTAT']
    ```

    Le motif entre crochets rassemble les variables dans une liste, une
    ligne par question. Son `WHERE` garde les variables de ce jeu de
    données. Cypher rend la liste sans ordre fixe : Python la trie donc.

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-survey")
    write_gremlin(g, "tests/fixtures/lfs_lifecycle.xml", dataset_id="m22-survey")

    questions = (
        g.V()
        .has("Dataset", "dataset_id", "m22-survey")
        .in_("IN_DATASET")
        .has_label("QuestionItem")
        .order()
        .by("name")
        .project("question", "variables")
        .by("name")
        .by(
            __.in_("REFERENCES_QUESTION")
            .has_label("Variable")
            .where(__.out("IN_DATASET").has("dataset_id", "m22-survey"))
            .values("name")
            .order()
            .fold()
        )
    )
    for row in questions.to_list():
        print(row["question"], "->", row["variables"])
    connection.close()
    ```

    <!-- output -->

    ```text
    AGE -> ['AGE', 'AGEGRP']
    AVAIL -> ['ILOSTAT']
    EDUC -> ['EDUC']
    HOURS -> ['HOURS']
    LOOK -> ['ILOSTAT']
    REGION -> ['REGION']
    SEX -> ['SEX']
    WORK -> ['ILOSTAT']
    ```

    `where` ne garde un sommet que si le parcours qu'il contient trouve
    quelque chose : ici, une arête `IN_DATASET` vers ce jeu de données.
    `order()` trie ce qui lui arrive, et `.by("name")` dit selon quelle
    propriété. `fold()` rassemble les noms dans une seule liste : une
    question à deux variables donne toujours une seule ligne.

La réponse montre comment l'enquête dérive ses variables. La question AGE
alimente deux variables : AGE elle-même, et AGEGRP, le groupe d'âge tiré
d'elle. Trois questions, WORK, LOOK et AVAIL, alimentent une seule
variable : ILOSTAT, la situation d'activité.

**Lister les catégories d'une liste de codes en passant par ses codes.**
En DDI 3.2 et 3.3, chaque code a son propre identifiant : c'est donc un
nœud. La liste de codes `CONTAINS` le code, et le code porte l'arête
`HAS_CATEGORY`. En DDI 3.1, un code n'a pas d'identifiant. Il fait partie
de sa liste, et l'arête `HAS_CATEGORY` part de la liste elle-même.
L'enquête est en DDI 3.3 : seul le premier chemin trouve donc des
catégories ici, mais une requête valable pour tout fichier DDI-L suit les
deux.

L'ordre compte aussi. Une liste de codes range ses catégories dans un
ordre fixe, comme les groupes d'âge du plus jeune au plus âgé. Chacune de
ces arêtes garde sa place dans cet ordre dans son `ordinal` :

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.bootstrap()
    ddigraph.load("tests/fixtures/lfs_lifecycle.xml", dataset_id="m22-survey", replace=True)

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(
            """
            MATCH (cl:CodeList)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
            MATCH (cl)-[step:CONTAINS|HAS_CATEGORY]->()-[:HAS_CATEGORY*0..1]->(cat:Category)
            WITH cl, cat
            ORDER BY step.ordinal
            RETURN cl.label AS code_list, collect(cat.label) AS categories
            ORDER BY code_list
            """,
            dataset="m22-survey",
        )
    for record in records:
        print(record["code_list"], "->", record["categories"])
    ```

    <!-- output -->

    ```text
    Age group -> ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    Highest level of education -> ['Primary or less (ISCED 0-1)', 'Lower secondary (ISCED 2)', 'Upper secondary (ISCED 3)', 'Post-secondary non-tertiary (ISCED 4)', 'Tertiary (ISCED 5-8)']
    Labour force status (ILO) -> ['Employed', 'Unemployed', 'Not in the labour force']
    Region -> ['Capital region', 'North', 'South', 'East', 'West']
    Sex -> ['Male', 'Female']
    Yes or no -> ['Yes', 'No']
    ```

    La première étape, `step`, est soit `CONTAINS`, vers un code, soit
    `HAS_CATEGORY`, droit vers une catégorie. `[:HAS_CATEGORY*0..1]` fait
    ensuite une étape de plus depuis un code, ou aucune depuis une
    catégorie. Trier les lignes selon `step.ordinal` avant `collect` garde
    chaque liste dans son ordre.

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-survey")
    write_gremlin(g, "tests/fixtures/lfs_lifecycle.xml", dataset_id="m22-survey")

    code_lists = (
        g.V()
        .has("Dataset", "dataset_id", "m22-survey")
        .in_("IN_DATASET")
        .has_label("CodeList")
        .order()
        .by("ddi_label")
        .project("code_list", "categories")
        .by("ddi_label")
        .by(
            __.union(
                __.out_e("HAS_CATEGORY").order().by("ordinal").in_v(),
                __.out_e("CONTAINS").order().by("ordinal").in_v().out("HAS_CATEGORY"),
            )
            .values("ddi_label")
            .fold()
        )
    )
    for row in code_lists.to_list():
        print(row["code_list"], "->", row["categories"])
    connection.close()
    ```

    <!-- output -->

    ```text
    Age group -> ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    Highest level of education -> ['Primary or less (ISCED 0-1)', 'Lower secondary (ISCED 2)', 'Upper secondary (ISCED 3)', 'Post-secondary non-tertiary (ISCED 4)', 'Tertiary (ISCED 5-8)']
    Labour force status (ILO) -> ['Employed', 'Unemployed', 'Not in the labour force']
    Region -> ['Capital region', 'North', 'South', 'East', 'West']
    Sex -> ['Male', 'Female']
    Yes or no -> ['Yes', 'No']
    ```

    `union` suit les deux chemins : les catégories à une étape
    `HAS_CATEGORY`, plus celles à une étape `CONTAINS` puis une étape
    `HAS_CATEGORY`. Dans chaque chemin, `out_e` s'arrête sur les arêtes au
    lieu de les franchir : `order().by("ordinal")` peut donc les trier.
    `in_v` passe ensuite au sommet visé par chaque arête. Sans ce tri,
    Gremlin rend les arêtes sans ordre fixe, et Region pourrait sortir dans
    l'ordre South, East, West, Capital region, North. Les libellés sont ici
    dans `ddi_label`, là où Neo4j a `label`.

La liste de codes `Yes or no` n'apparaît qu'une fois, bien que trois
questions l'utilisent : WORK, LOOK et AVAIL. DDI-L la range une seule
fois, et chaque question pointe vers elle. La page du moteur Gremlin
propose d'autres parcours, comme le chemin d'un questionnaire à ses
questions.

## 6. Retirer un jeu de données, garder ce que d'autres partagent

La clé d'un sommet vient de son identité. Un objet DDI-L ou DDI-CDI a un
URN, le même dans tous les fichiers qui le contiennent. Quand deux jeux de
données contiennent le même objet, ils partagent donc **un seul** sommet,
avec une arête `IN_DATASET` vers chaque sommet Dataset. Un identifiant
Codebook n'a pas d'URN : sa clé inclut l'identifiant du jeu de données,
et deux jeux de données ne la partagent jamais.

Voilà pourquoi `drop_dataset` ne supprime pas tous les membres. Elle
supprime les membres qui n'ont aucune arête `IN_DATASET` vers un autre
jeu de données, puis le sommet Dataset. Un sommet partagé ne perd que son
arête vers le jeu de données retiré. Voyez-le en action :

<!-- runnable: gremlin -->

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P

from ddigraph.backends.gremlin import write_gremlin


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
for dataset_id in ("m22-survey", "m22-copy"):
    drop_dataset(g, dataset_id)
    write_gremlin(g, "tests/fixtures/lfs_lifecycle.xml", dataset_id=dataset_id)

question = "urn:ddi:example.nso:q-work:1"
print("question vertices:", g.V().has("QuestionItem", "urn", question).count().next())
holders = g.V().has("QuestionItem", "urn", question).out("IN_DATASET").values("dataset_id")
# Garder les jeux de ce module : d'autres peuvent charger le même fichier
print("its datasets:", sorted(d for d in holders.to_list() if d.startswith("m22-")))

drop_dataset(g, "m22-copy")
holders = g.V().has("QuestionItem", "urn", question).out("IN_DATASET").values("dataset_id")
print("after the drop:", sorted(d for d in holders.to_list() if d.startswith("m22-")))
members = g.V().has("Dataset", "dataset_id", "m22-survey").in_("IN_DATASET").count().next()
print("m22-survey members:", members)
connection.close()
```

Résultat attendu :

<!-- output -->

```text
question vertices: 1
its datasets: ['m22-copy', 'm22-survey']
after the drop: ['m22-survey']
m22-survey members: 86
```

Le script suit la question WORK par son URN. Un simple
`in_("IN_DATASET").drop()` l'aurait supprimée, et `m22-survey` l'aurait
perdue aussi. La même prudence vaut pour tout graphe
où d'autres personnes écrivent. Ne videz jamais tout le graphe avec
`g.V().drop()` sur un serveur partagé.

---

## Exercices

!!! example "Mise en situation"
    Votre organisme utilise JanusGraph pour ses autres métadonnées. Vous
    essayez d'abord le volet DDI sur un Gremlin Server local, avec
    l'Enquête sur la population active, avant de demander de la place sur
    le vrai serveur.

**Exercice 1 (O1, O3).** Écrivez l'enquête en DDI-CDI,
`tests/fixtures/lfs_cdi.xml`, comme jeu de données `m22-cdi`. Affichez le
`GremlinResult`. Comptez ensuite les sommets `CDICategory` qui ont une
propriété `ddi_label`, et ceux qui ont une propriété `label`.

Résultat attendu :

```text
GremlinResult(nodes=91, relationships=92, memberships=90, skipped=0)
with ddi_label: 21
with label: 0
```

??? success "Réponse"
    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-cdi")
    print(write_gremlin(g, "tests/fixtures/lfs_cdi.xml", dataset_id="m22-cdi"))

    members = g.V().has("Dataset", "dataset_id", "m22-cdi").in_("IN_DATASET")
    print("with ddi_label:", members.has_label("CDICategory").has("ddi_label").count().next())
    members = g.V().has("Dataset", "dataset_id", "m22-cdi").in_("IN_DATASET")
    print("with label:", members.has_label("CDICategory").has("label").count().next())
    connection.close()
    ```

    <!-- output -->

    ```text
    GremlinResult(nodes=91, relationships=92, memberships=90, skipped=0)
    with ddi_label: 21
    with label: 0
    ```

    Quatre-vingt-onze sommets, dont celui du Dataset, et 90
    appartenances, une pour chacun des autres sommets. `has` suivi d'un
    seul nom garde les sommets qui ont cette propriété. Les 21 catégories,
    de Male à Not in the labour force, ont toutes un `ddi_label`, et
    aucune n'a de `label` : l'écriture l'a renommé. Un parcours ne
    s'exécute qu'une fois, si bien que le script le reconstruit pour la
    seconde question.

**Exercice 2 (O4).** Dans le même fichier, une liste de codes DDI-CDI
`HAS_CODE` des codes. Chaque code `USES` une notation, qui porte sa
valeur, et `DENOTES` une catégorie. Listez les codes de la liste
`Labour force status (ILO)`, dans l'ordre, chacun avec sa valeur et le nom
de sa catégorie.

Résultat attendu :

```text
Labour force status (ILO): 1 -> Employed
Labour force status (ILO): 2 -> Unemployed
Labour force status (ILO): 3 -> Not in the labour force
```

??? success "Réponse"
    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-cdi")
    write_gremlin(g, "tests/fixtures/lfs_cdi.xml", dataset_id="m22-cdi")

    codes = (
        g.V()
        .has("Dataset", "dataset_id", "m22-cdi")
        .in_("IN_DATASET")
        .has("CDICodeList", "name", "Labour force status (ILO)")
        .as_("list")
        .out("HAS_CODE")
        .as_("code")
        .out("DENOTES")
        .as_("category")
        .select("list", "code", "category")
        .by("name")
        .by(__.out("USES").values("value"))
        .by("name")
    )
    for row in sorted(codes.to_list(), key=lambda row: row["code"]):
        print(f"{row['list']}: {row['code']} -> {row['category']}")
    connection.close()
    ```

    <!-- output -->

    ```text
    Labour force status (ILO): 1 -> Employed
    Labour force status (ILO): 2 -> Unemployed
    Labour force status (ILO): 3 -> Not in the labour force
    ```

    `as_` nomme une étape, et `select` rassemble les étapes nommées en un
    seul résultat. Chaque `by` dit quoi afficher pour chaque nom, dans
    l'ordre : une propriété, ou un parcours, comme le pas vers la notation
    pour la valeur du code. Ces arêtes `HAS_CODE` ne portent pas
    d'`ordinal` : Python trie donc les lignes par code. En DDI-CDI, les
    codes sont toujours des sommets : il n'y a qu'un chemin.

**Exercice 3 (O4).** La variable Codebook `AGEGRP` utilise six
catégories, les groupes d'âge du plus jeune au plus âgé. Ses arêtes
`USES_CATEGORY` portent un `ordinal`. Listez les catégories dans cet
ordre, avec leur ordinal.

Résultat attendu :

```text
0 15-24
1 25-34
2 35-44
3 45-54
4 55-64
5 65 and over
```

??? success "Réponse"
    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-codebook")
    write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m22-codebook")

    categories = (
        g.V()
        .has("Variable", "name", "AGEGRP")
        .has("dataset_id", "m22-codebook")
        .out_e("USES_CATEGORY")
        .order()
        .by("ordinal")
        .project("ordinal", "category")
        .by("ordinal")
        .by(__.in_v().values("ddi_label"))
    )
    for row in categories.to_list():
        print(row["ordinal"], row["category"])
    connection.close()
    ```

    <!-- output -->

    ```text
    0 15-24
    1 25-34
    2 35-44
    3 45-54
    4 55-64
    5 65 and over
    ```

    Comme à la section 5, `out_e` s'arrête sur les arêtes au lieu de les
    franchir : vous pouvez donc trier selon une propriété d'arête. `in_v`
    passe ensuite au sommet visé par chaque arête. Ici, `project` lit une
    valeur sur l'arête et une sur la catégorie qu'elle vise.

**Exercice 4 (O2, O4).** Une collègue vous demande de prouver que Gremlin
contient les mêmes variables Codebook que le fichier. Comptez deux fois
les nœuds `Variable` : avec `ddigraph.query` sur le fichier en mémoire, et
avec un parcours sur Gremlin.

Résultat attendu :

```text
file, ddigraph.query: 7
Gremlin, traversal: 7
```

??? success "Réponse"
    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph import ir
    from ddigraph.backends.gremlin import write_gremlin
    from ddigraph.lens.memory import MemoryLens
    from ddigraph.query import Query, count, node, run


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    path = "tests/fixtures/lfs_codebook.xml"
    lens = MemoryLens()
    lens.write(ir.parse(path, dataset_id="m22-codebook"), dataset_id="m22-codebook")
    [(variables,)] = run(Query(match=[node("v", "Variable")], returns=[count()]), lens)
    print("file, ddigraph.query:", variables)

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    drop_dataset(g, "m22-codebook")
    write_gremlin(g, path, dataset_id="m22-codebook")
    members = g.V().has("Dataset", "dataset_id", "m22-codebook").in_("IN_DATASET")
    print("Gremlin, traversal:", members.has_label("Variable").count().next())
    connection.close()
    ```

    <!-- output -->

    ```text
    file, ddigraph.query: 7
    Gremlin, traversal: 7
    ```

    `ddigraph.query` ne peut pas tourner sur Gremlin : elle tourne donc sur
    le fichier, qui reste la source. Le parcours pose la même question à
    Gremlin, dans sa propre langue. Quand les deux s'accordent, l'écriture
    est complète.

**Exercice 5 (O5).** Écrivez deux fois `tests/fixtures/lfs_cdi.xml`,
comme `m22-cdi-a` et `m22-cdi-b`. Comptez les sommets que les deux jeux de
données partagent. Retirez ensuite `m22-cdi-b` avec `drop_dataset`, et
comptez les membres de `m22-cdi-a` avant et après.

Résultat attendu :

```text
members of m22-cdi-a: 90
shared by both: 90
members of m22-cdi-a after the drop: 90
```

??? success "Réponse"
    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __
    from gremlin_python.process.traversal import P

    from ddigraph.backends.gremlin import write_gremlin


    def drop_dataset(g, dataset_id):
        """Drop a dataset's vertices, but keep those another dataset also holds."""
        shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
        g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
        g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    for dataset_id in ("m22-cdi-a", "m22-cdi-b"):
        drop_dataset(g, dataset_id)
        write_gremlin(g, "tests/fixtures/lfs_cdi.xml", dataset_id=dataset_id)

    members = g.V().has("Dataset", "dataset_id", "m22-cdi-a").in_("IN_DATASET")
    print("members of m22-cdi-a:", members.count().next())
    members = g.V().has("Dataset", "dataset_id", "m22-cdi-a").in_("IN_DATASET")
    shared = members.where(__.out("IN_DATASET").has("dataset_id", "m22-cdi-b")).count().next()
    print("shared by both:", shared)

    drop_dataset(g, "m22-cdi-b")
    members = g.V().has("Dataset", "dataset_id", "m22-cdi-a").in_("IN_DATASET")
    print("members of m22-cdi-a after the drop:", members.count().next())
    connection.close()
    ```

    <!-- output -->

    ```text
    members of m22-cdi-a: 90
    shared by both: 90
    members of m22-cdi-a after the drop: 90
    ```

    Chaque nœud de ce fichier a un URN, formé de son agence, de son
    identifiant et de sa version. Chacun est donc un seul sommet que les
    deux jeux de données contiennent. Retirer `m22-cdi-b` ne supprime que
    son sommet Dataset, avec ses arêtes, et laisse `m22-cdi-a` intact. Le
    fichier Codebook de l'enquête ne partagerait rien, car un identifiant
    Codebook est propre à son jeu de données.

---

## Quiz

???+ question "Question 1 (O2) : vous passez une source de parcours Gremlin à `ddigraph.query.run`. Que se passe-t-il ?"
    **A.** ddigraph écrit la requête en Gremlin et l'exécute.

    **B.** `run` lève `TypeError` : ddigraph n'a ni traduction ni lecteur pour Gremlin.

    **C.** `run` relit tout le graphe en mémoire, puis y exécute la requête.

    **D.** Cela ne marche que sur JanusGraph, pas sur TinkerGraph.

    ??? success "Réponse"
        **B.** ddigraph ne fait qu'écrire dans Gremlin. A est tentant,
        puisque `run` écrit du Cypher, du SPARQL et du SQL, mais Gremlin
        n'en fait pas partie. C supposerait un lecteur, qui n'existe pas.
        Exécutez la requête sur le fichier en mémoire, ou sur une autre
        lentille, et écrivez votre propre parcours pour Gremlin.

???+ question "Question 2 (O3) : vous chargez deux fois le même fichier DDI-L dans le même jeu de données. Que contient le graphe après le second chargement ?"
    **A.** Chaque sommet en double, un par chargement.

    **B.** Les mêmes sommets et arêtes qu'après le premier chargement.

    **C.** Les sommets une fois, et chaque arête en double.

    **D.** Seulement les sommets du second chargement : les premiers sont remplacés.

    ??? success "Réponse"
        **B.** Chaque sommet est retrouvé par sa `key`, et chaque arête par
        ses deux extrémités, son type et son `ordinal`. L'écriture ne crée
        un élément que s'il manque. C est le piège classique d'une écriture
        qui met à jour les sommets mais ajoute toujours les arêtes ;
        `write_gremlin` traite les deux de la même façon.

???+ question "Question 3 (O3) : pourquoi la propriété `label` d'un nœud DDI arrive-t-elle dans Gremlin sous le nom `ddi_label` ?"
    **A.** Pour la distinguer de l'étiquette du sommet, que certaines bases lisent aussi dans une propriété `label`, et que Cosmos DB refuse comme nom de propriété.

    **B.** Parce que les propriétés Gremlin ne peuvent pas contenir de texte.

    **C.** Pour la marquer comme propriété DDI, puisque chaque propriété reçoit le préfixe `ddi_`.

    **D.** Parce que le libellé porte une langue, et que Gremlin exige un préfixe pour cela.

    ??? success "Réponse"
        **A.** Dans TinkerPop, chaque sommet a déjà une étiquette : son
        type, comme `Variable`. Une propriété du même nom trouble certaines
        bases. C est faux : seul `label` est renommé, tandis que `name` et
        `question_text` gardent leur nom. La langue va dans
        `ddi_label_lang`, donc D est faux aussi.

???+ question "Question 4 (O3) : la propriété `external_references` d'une variable Codebook contient deux URN. Que contient son sommet ?"
    **A.** Deux valeurs de la propriété, une par URN.

    **B.** Rien : les listes sont écartées.

    **C.** Une seule chaîne, les deux URN joints par `|`.

    **D.** Deux sommets, un par URN, reliés par des arêtes.

    ??? success "Réponse"
        **C.** Les bases Gremlin rangent les listes, ou plusieurs valeurs
        dans une même propriété, de façons différentes. Certaines ne les
        acceptent pas du tout. Une seule chaîne marche partout. A est ce
        que donnerait une multi-propriété, et c'est justement ce que
        ddigraph évite.

???+ question "Question 5 (O4) : pourquoi le parcours des listes de codes utilise-t-il `union`, avec un chemin par `HAS_CATEGORY` seul et un autre par `CONTAINS`, puis `HAS_CATEGORY` ?"
    **A.** Pour lister chaque catégorie deux fois, une par chemin.

    **B.** Parce qu'un code avec identifiant est un sommet entre la liste et sa catégorie, et qu'un code sans identifiant ne l'est pas.

    **C.** Parce que les arêtes `HAS_CATEGORY` vont de la catégorie vers la liste de codes.

    **D.** Pour inclure les catégories d'autres listes de codes.

    ??? success "Réponse"
        **B.** DDI 3.2 et 3.3 donnent un identifiant à chaque code : le
        chemin passe donc par la liste, le code, puis la catégorie. Les
        codes DDI 3.1 n'en ont pas : l'arête part alors de la liste. Une
        liste prend l'un ou l'autre chemin, donc A ne se produit pas. C
        inverse le sens de l'arête.

???+ question "Question 6 (O5) : vous supprimez tous les sommets qui ont une arête `IN_DATASET` vers votre sommet Dataset, sans le filtre `not_`. Une autre équipe a chargé le même fichier DDI-L comme son propre jeu de données. Qu'est-ce qui casse ?"
    **A.** Rien : ses sommets sont des copies des vôtres.

    **B.** Son jeu de données perd tous les sommets qui ont un URN, car ces sommets étaient partagés avec le vôtre.

    **C.** Seul son sommet Dataset disparaît.

    **D.** La suppression échoue, car les sommets ont d'autres arêtes.

    ??? success "Réponse"
        **B.** Un URN donne la même clé dans tous les jeux de données : les
        deux jeux contiennent donc un seul sommet partagé. A est l'erreur
        tentante : ce serait vrai pour des identifiants Codebook, propres à
        leur jeu de données, mais pas pour des URN. Gremlin supprime un
        sommet avec toutes ses arêtes, donc D ne se produit pas non plus.

---

## Vérifiez vos acquis

- [ ] Je sais me connecter à Gremlin Server avec gremlinpython, écrire un fichier DDI avec `write_gremlin`, et lire son `GremlinResult`. (O1)
- [ ] Je sais expliquer pourquoi ddigraph ne fait qu'écrire dans Gremlin, et ce que cela implique pour `ddigraph.query` et pour relire le graphe. (O2)
- [ ] Je sais prévoir ce qu'une écriture met dans le graphe : des sommets insérés ou mis à jour selon leur `key`, des arêtes `IN_DATASET`, `ddi_label` à la place de `label`, et des listes jointes par `|`. (O3)
- [ ] Je sais écrire mes propres parcours : compter par étiquette les sommets d'un jeu de données, trouver les variables d'une question, et lister les catégories d'une liste de codes en passant par ses codes. (O4)
- [ ] Je sais retirer un jeu de données du graphe sans toucher aux sommets qu'un autre jeu de données partage. (O5)

---

Suivant : [Module 23 : Servir le graphe : HTTP et Arrow Flight](module-23-serve-the-graph.md)
