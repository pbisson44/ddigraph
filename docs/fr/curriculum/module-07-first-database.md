---
description: >-
  Module 7 du cours ddigraph : créer le schéma de ddigraph dans Neo4j,
  charger des fichiers DDI chacun dans son jeu de données, les explorer en
  Cypher dans Neo4j Browser et depuis Python, et voir les mêmes étapes sur
  Gremlin, PostgreSQL, DuckDB et Oxigraph.
---

# Module 7 : Votre première base de données graphe : Neo4j

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Créer le schéma de ddigraph dans Neo4j avec `ddigraph bootstrap`, et dire ce qu'il crée.
    - **O2.** Charger un fichier DDI dans son propre jeu de données avec `ddigraph load --dataset-id`, le recharger avec `--replace`, et lire le compte rendu du chargement.
    - **O3.** Explorer un jeu de données dans Neo4j Browser en Cypher : compter les nœuds par type, lister les variables, et suivre une liste de codes jusqu'à ses catégories.
    - **O4.** Lancer du Cypher depuis Python avec le pilote `neo4j`, avec des paramètres, et lire les enregistrements.
    - **O5.** Limiter chaque requête à un jeu de données par ses relations `IN_DATASET`, et retirer un jeu de données quand vous avez fini.

**Prérequis :** [Module 6](module-06-validation.md)

**Durée :** 50 min en autonomie / 70 min avec instructeur.

**Besoins :** Neo4j 5, dans Docker ou sur Aura Free (le [module 2](module-02-setup.md) le met en place). Les onglets des autres moteurs sont facultatifs : Gremlin Server et PostgreSQL du module 2, et les extras `duckdb` et `oxigraph`.

**Nouveau dans ce module :** `ddigraph bootstrap`, `ddigraph load`, `--dataset-id`, `--replace`, Neo4j Browser, `MATCH` et `RETURN` en Cypher, `IN_DATASET`, le pilote `neo4j`, `execute_query`, `Neo4jLens.purge`

---

## 1. Pourquoi une base de données

Jusqu'ici, le graphe vivait en mémoire et disparaissait à la fin du
script. Une **base de données graphe** le conserve. Plusieurs personnes et
programmes peuvent alors l'interroger, et il peut grandir bien au-delà d'un
seul fichier. Neo4j est la base graphe que ddigraph connaît le mieux. Elle
a son propre langage de requête, **Cypher**, et une page web, **Neo4j
Browser**, qui dessine ce que renvoie une requête.

Démarrez votre serveur, et vérifiez que ddigraph l'atteint, comme au
[module 2](module-02-setup.md). Chaque commande ci-dessous lit les mêmes
variables `DDIGRAPH_NEO4J_` ou le même fichier `.env`.

---

## 2. Créer le schéma

Une base demande un peu de préparation avant le premier chargement : une
**contrainte** qui garde la `key` de chaque nœud unique, et des **index**
qui accélèrent les recherches. `--dry-run` affiche les instructions sans les
exécuter : il n'a donc pas besoin de serveur.

<!-- runnable -->

```bash
ddigraph bootstrap --dry-run > schema.txt
head -n 4 schema.txt
tail -n 1 schema.txt
```

Résultat attendu :

<!-- output -->

```text
CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS
FOR (n:DDINode) REQUIRE n.key IS UNIQUE;
CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS
FOR (n:DDINode) ON (n.urn);
Dry run: 55 statements (0 drops) would run on database 'neo4j'; none ran
```

Chaque nœud qu'écrit ddigraph porte l'étiquette `DDINode`, à côté de son
étiquette de type. La contrainte rend sa `key` unique, et les index de plage
couvrent les propriétés que les requêtes cherchent souvent, comme `urn` et
`ddi_id`. Un seul schéma sert les trois variantes. Exécutez-le pour de
vrai :

<!-- runnable: neo4j -->

```bash
ddigraph bootstrap
```

Résultat attendu :

<!-- output -->

```text
Schema ensured for database 'neo4j'
```

Chaque instruction dit `IF NOT EXISTS` : la relancer ne change donc rien.
Lancez-la une fois par base, avant le premier chargement.

---

## 3. Charger un fichier

`ddigraph load` lit un fichier, détecte sa variante et écrit le graphe.
Chargez deux fois l'Enquête sur la population active : son dictionnaire
de codes et son fichier DDI-L, chacun dans son propre jeu de données :

<!-- runnable: neo4j -->

```bash
ddigraph load tests/fixtures/lfs_codebook.xml --dataset-id m07-codebook --replace
ddigraph load tests/fixtures/lfs_lifecycle.xml --dataset-id m07-survey --replace
```

Résultat attendu :

<!-- output -->

```text
Pre-ingestion: connecting to Neo4j at ... (database 'neo4j'); credentials from ...; dry-run/validate-only is OFF; format: codebook
Ingestion complete: dataset_id=m07-codebook, nodes_written=80, relationships_written=48, stubs=0, references=41, resolved=41, unresolved=0, conflicts=0
Pre-ingestion: connecting to Neo4j at ... (database 'neo4j'); credentials from ...; dry-run/validate-only is OFF; format: lifecycle
Ingestion complete: dataset_id=m07-survey, nodes_written=87, relationships_written=108, stubs=0, references=85, resolved=85, unresolved=0, conflicts=0
```

- **`--dataset-id`** nomme le **jeu de données** : la place du fichier dans
  la base. Il vaut par défaut le nom du fichier. Une base peut contenir
  beaucoup de jeux de données : choisissez un nom que vous reconnaîtrez.
- **`--replace`** retire d'abord le jeu de données, puis recharge le
  fichier. Un simple rechargement ne fait qu'ajouter et mettre à jour : un
  élément supprimé du fichier resterait donc. Un nœud qu'un autre jeu de
  données contient aussi est gardé pour lui.
- **Le compte rendu.** `nodes_written` et `relationships_written`
  correspondent à l'aperçu du module 3. `references` compte les liens que
  fait le fichier, comme le lien d'une variable vers sa question, et
  `resolved` ceux dont l'extrémité a été trouvée : tous ici. `unresolved`
  compte les liens dont l'extrémité n'est pas dans le fichier, et
  `conflicts` les éléments écartés parce qu'un élément précédent avait la
  même clé. Les deux valent 0, comme il se doit pour un fichier propre. Un
  fichier qui réemploie un ID, ou qui désigne un objet gardé ailleurs, les
  montre ici.

La même étape fonctionne sur d'autres moteurs, depuis Python. Choisissez un
onglet. Chacun charge le dictionnaire de codes de l'enquête dans son propre
jeu de données et affiche ce qu'il a écrit. Les onglets autres que Neo4j
retirent leurs données à la fin.

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    import ddigraph

    ddigraph.bootstrap()
    result = ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook", replace=True)
    print(result.nodes_written, "nodes,", result.relationships_written, "relationships")
    ```

    <!-- output -->

    ```text
    80 nodes, 48 relationships
    ```

    `ddigraph.load` est le jumeau Python de la commande. Il lit l'adresse
    du serveur dans les mêmes réglages.

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    result = write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook")
    print(result.nodes, "nodes,", result.relationships, "relationships")

    # Nettoyage : les sommets du jeu de données, puis son sommet Dataset
    g.V().has("Dataset", "dataset_id", "m07-codebook").in_("IN_DATASET").drop().iterate()
    g.V().has("Dataset", "dataset_id", "m07-codebook").drop().iterate()
    connection.close()
    ```

    <!-- output -->

    ```text
    80 nodes, 48 relationships
    ```

    ddigraph écrit dans Gremlin mais n'a pas de lecteur pour lui : on
    l'interroge donc avec gremlinpython. `write_gremlin` peut tourner deux
    fois sans dommage : il met à jour ce qui existe.

=== "PostgreSQL"

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.purge("m07-codebook")
        chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook")
        result = lens.write(chunks, dataset_id="m07-codebook")
        print(result.nodes, "nodes,", result.relationships, "relationships")
        lens.purge("m07-codebook")
    ```

    <!-- output -->

    ```text
    80 nodes, 48 relationships
    ```

    La lentille SQL garde le graphe dans des tables ordinaires dont le nom
    commence par `ddigraph_`. `purge` retire un jeu de données.

=== "DuckDB"

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    lens = SQLLens(duckdb.connect())
    chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook")
    result = lens.write(chunks, dataset_id="m07-codebook")
    print(result.nodes, "nodes,", result.relationships, "relationships")
    ```

    <!-- output -->

    ```text
    80 nodes, 48 relationships
    ```

    DuckDB tourne dans Python, avec les mêmes tables que PostgreSQL. Cette
    base vit en mémoire : il n'y a rien à nettoyer.

=== "Oxigraph"

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()
    chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook")
    result = lens.write(chunks, dataset_id="m07-codebook")
    print(result.nodes, "nodes,", result.relationships, "relationships")
    ```

    <!-- output -->

    ```text
    80 nodes, 48 relationships
    ```

    Oxigraph stocke le graphe en RDF, que présente le
    [module 8](module-08-linked-data.md). `OxigraphLens()` le garde en
    mémoire ; donnez-lui un dossier pour le garder sur disque.

Chaque moteur a écrit les mêmes 80 nœuds et 48 relations : un seul graphe,
cinq demeures.

---

## 4. Explorer dans Neo4j Browser

Ouvrez <http://localhost:7474> (ou la page de votre instance Aura), et
connectez-vous. Tapez une requête dans la zone du haut, puis cliquez sur le
bouton d'exécution ou faites Ctrl+Entrée.

Cypher dessine des motifs avec des parenthèses et des flèches.
`(v:Variable)` est un nœud d'étiquette `Variable`, lié au nom `v`.
`-[:USES_CONCEPT]->` est une relation de ce type.
`{dataset_id: 'm07-codebook'}` demande une valeur de propriété. `MATCH`
trouve le motif, et `RETURN` dit quoi montrer.

D'abord, une image. Les sept variables du dictionnaire de codes, avec tout
ce qu'elles désignent, font environ 40 nœuds : trop pour être lisible.
Cette requête prend trois variables de `m07-codebook` et les nœuds qu'elles
désignent : `SEX`, une question à deux catégories, `ILOSTAT`, une variable
dérivée, et `HOURS`, un nombre demandé aux seules personnes en emploi :

```cypher
MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'})
WHERE v.name IN ['SEX', 'ILOSTAT', 'HOURS']
MATCH p = (v)-[r]->(x)
WHERE type(r) <> 'IN_DATASET'
RETURN p
```

Le même graphe dans trois visionneuses : choisissez un onglet. Chaque cercle
est un nœud, coloré selon son type, comme le dit la légende sous l'image.
Chaque flèche est une relation, nommée par son type. Cliquez sur une image
pour la voir en grand.

=== "Neo4j"

    [![Neo4j Browser montre le graphe du Codebook : les variables SEX, ILOSTAT et HOURS de m07-codebook, et les questions, concepts, catégories, univers et fichier de données qu'elles désignent](images/neo4j-codebook-graph.png){ loading=lazy }](images/neo4j-codebook-graph.png)

=== "Gremlin"

    [![gremlin-visualizer montre le même graphe du Codebook depuis Gremlin Server : les variables SEX, ILOSTAT et HOURS et les nœuds qu'elles désignent](images/gremlin-codebook-graph.png){ loading=lazy }](images/gremlin-codebook-graph.png)

    Gremlin Server n'a pas de visionneuse. Cette image vient de l'outil libre
    [gremlin-visualizer](https://github.com/prabushitha/gremlin-visualizer),
    qui dessine ce que renvoie ce parcours, avec ses propres couleurs :

    ```groovy
    g.V().has('Dataset','dataset_id','m07-codebook').in('IN_DATASET').hasLabel('Variable').has('name', within('SEX','ILOSTAT','HOURS')).union(identity(), out().not(hasLabel('Dataset'))).dedup()
    ```

    Ici, la physique de l'outil est coupée et chaque nœud est placé comme dans
    l'onglet NetworkX. Vous pourriez faire de même en faisant glisser les nœuds.

=== "NetworkX"

    [![Le même graphe du Codebook dessiné par NetworkX et matplotlib : les variables SEX, ILOSTAT et HOURS et les nœuds qu'elles désignent](images/networkx-codebook-graph.png){ loading=lazy }](images/networkx-codebook-graph.png)

    NetworkX n'a pas de visionneuse non plus. Cette image est dessinée avec
    `networkx.draw_networkx` et matplotlib, à partir du graphe que donne `to_networkx`.

Chaque variable se trouve au centre de ses liens : le pivot vu dans
l'aperçu du module 3. Les trois partagent le fichier de données,
`lfs_2025q3.csv`. `SEX` et `HOURS` ont chacune une question ; `ILOSTAT`
n'en a pas, car elle est dérivée. Seule `HOURS` a un univers à elle,
« Employed persons aged 15 and over » (personnes en emploi de 15 ans et
plus). Faites glisser les nœuds, et double-cliquez sur l'un d'eux pour
voir ses voisins.

!!! note "Partez toujours du jeu de données"
    Une base contient beaucoup de jeux de données : les deux que vous avez
    chargés, et tous les autres. `(v:Variable)` seul trouverait les
    variables de tous les jeux de données. Chaque membre d'un jeu de
    données a une relation `IN_DATASET` vers son nœud `Dataset` :
    `-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'})` limite donc
    la requête à un seul fichier. Toutes les requêtes de ce module partent
    de là.

Comptez les nœuds par type. `labels(n)` liste les étiquettes d'un nœud ;
`UNWIND` transforme la liste en lignes, et le `WHERE` écarte `DDINode`, que
porte chaque nœud :

```cypher
MATCH (n)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'})
UNWIND labels(n) AS label
WITH label WHERE label <> 'DDINode'
RETURN label, count(*) AS nodes
ORDER BY nodes DESC, label
LIMIT 5
```

[![Le tableau de résultats de Neo4j Browser pour le compte des nœuds par type dans m07-codebook](images/neo4j-label-counts.png){ loading=lazy }](images/neo4j-label-counts.png)

Le résultat est une table, comme l'aperçu du module 3 : 26 nœuds
`DDIGenericIdentifiable`, 21 `Category`, 7 `Concept`, 7 `Variable` et 5
`Question`. La première ligne, `DDIGenericIdentifiable`, est le type
fourre-tout que vous y avez vu. Un élément Codebook pour lequel ddigraph
n'a pas de type propre devient un nœud `DDIGenericIdentifiable`, et garde
sa balise XML dans `element_tag`. Listez ces balises :

```cypher
MATCH (n:DDIGenericIdentifiable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'})
RETURN n.element_tag AS tag, count(*) AS nodes
ORDER BY nodes DESC, tag
```

Ce sont ici des parties de la description de l'étude, des fichiers et des
variables, comme sept éléments `location`, un par variable, et les deux
éléments `derivation` d'`AGEGRP` et d'`ILOSTAT`. Listez les variables avec
leurs questions. `OPTIONAL MATCH` garde une variable même quand elle n'a
pas de question :

```cypher
MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'})
OPTIONAL MATCH (v)-[:ASKED_AS]->(q:Question)
RETURN v.name AS variable, v.label AS label, q.question_text AS question
ORDER BY v.ddi_id
```

`AGEGRP` et `ILOSTAT` reviennent avec une question vide : elles sont
dérivées. Un simple `MATCH` les écarterait.

Suivez une question jusqu'à sa liste de codes et ses catégories, dans le
jeu de données Lifecycle. `[:CONTAINS*0..1]` veut dire « zéro ou une
relation `CONTAINS` » : la même requête marche que les catégories dépendent
des codes (DDI 3.2 et 3.3) ou de la liste de codes (DDI 3.1), comme
l'expliquait le module 5.

```cypher
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-survey'})
MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
RETURN q.name AS question, cl.label AS code_list, cat.label AS category
ORDER BY question, coalesce(c[0].ordinal, h.ordinal)
```

L'ordre des catégories est gardé sur l'`ordinal` d'une relation. Avec des
codes, il est sur la relation `CONTAINS` qui va de la liste à chaque code.
Chaque code a une seule catégorie : sa relation `HAS_CATEGORY` a donc
toujours l'ordinal 0. Sans codes, l'ordre est sur `HAS_CATEGORY`. `c` est
la liste des relations `CONTAINS` que le motif a prises, aucune ou une, et
`coalesce` prend le premier ordinal présent. Les trois questions `WORK`,
`LOOK` et `AVAIL` mènent toutes à la même liste, « Yes or no ».

Parcourez le questionnaire depuis son point d'entrée.
`[:HAS_CONSTRUCT|THEN|ELSE*1..4]` suit d'une à quatre relations de ces
trois types :

```cypher
MATCH (:Dataset {dataset_id: 'm07-survey'})-[:HAS_ENTRY_POINT]->(i:Instrument)
MATCH path = (i)-[:HAS_CONSTRUCT|THEN|ELSE*1..4]->(c)
RETURN i.name AS instrument, length(path) AS depth, labels(c) AS construct, c.name AS name
```

La séquence principale demande `SEX`, `AGE`, `REGION`, `EDUC` et `WORK`,
puis se divise à « Worked last week? » (a travaillé la semaine dernière ?).
`THEN` mène à `HOURS`, pour les personnes qui ont travaillé. `ELSE` mène à
la séquence « Job search » (recherche d'emploi), `LOOK` et `AVAIL`.

La page du [moteur Neo4j](../backends/neo4j.md) donne d'autres requêtes, et
[Relations du graphe](../user-guide/relationships.md) liste chaque type de
relation.

---

## 5. Compter les nœuds par type, depuis Python

Browser sert à regarder. Un programme pose les mêmes questions par un
**pilote** (*driver*) : la bibliothèque qui parle au serveur. Voici le
décompte par type depuis Python, puis le même décompte sur les autres
moteurs. Choisissez un onglet.

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook", replace=True)

    query = """
    MATCH (n)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    UNWIND labels(n) AS label
    WITH label WHERE label <> 'DDINode'
    RETURN label, count(*) AS nodes
    ORDER BY nodes DESC, label
    LIMIT 5
    """
    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _summary, _keys = driver.execute_query(
            query, dataset="m07-codebook", database_=settings.neo4j_database
        )
    for record in records:
        print(record["label"], record["nodes"])
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.traversal import T

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook")

    members = g.V().has("Dataset", "dataset_id", "m07-codebook").in_("IN_DATASET")
    counts = members.groupCount().by(T.label).next()
    for label, total in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:5]:
        print(label, total)

    # Nettoyage : les sommets du jeu de données, puis son sommet Dataset
    g.V().has("Dataset", "dataset_id", "m07-codebook").in_("IN_DATASET").drop().iterate()
    g.V().has("Dataset", "dataset_id", "m07-codebook").drop().iterate()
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

    Un sommet Gremlin a une seule étiquette, son type : il n'y a donc pas
    de `DDINode` à écarter. `groupCount` renvoie un dictionnaire, que
    Python trie.

=== "PostgreSQL"

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    query = """
    SELECT l.type_label, count(*) AS nodes
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    WHERE m.dataset = %s
    GROUP BY l.type_label
    ORDER BY nodes DESC, l.type_label
    LIMIT 5
    """
    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.purge("m07-codebook")
        lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook"),
            dataset_id="m07-codebook",
        )
        for label, total in connection.execute(query, ["m07-codebook"]).fetchall():
            print(label, total)
        lens.purge("m07-codebook")
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    `ddigraph_memberships` joue le rôle d'`IN_DATASET` : une ligne par
    nœud et par jeu de données. Sa `flavor` choisit l'étiquette de type du
    nœud dans `ddigraph_labels`.

=== "DuckDB"

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    query = """
    SELECT l.type_label, count(*) AS nodes
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    WHERE m.dataset = ?
    GROUP BY l.type_label
    ORDER BY nodes DESC, l.type_label
    LIMIT 5
    """
    connection = duckdb.connect()
    lens = SQLLens(connection)
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook"),
        dataset_id="m07-codebook",
    )
    for label, total in connection.execute(query, ["m07-codebook"]).fetchall():
        print(label, total)
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    Le SQL est celui de l'onglet PostgreSQL, avec le `?` de DuckDB pour le
    paramètre là où psycopg écrit `%s`.

=== "Oxigraph"

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    query = """
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    SELECT ?type (COUNT(?node) AS ?nodes)
    WHERE {
      ?membership ddigraph:dataset "m07-codebook" ;
                  ddigraph:member ?node .
      ?node a ?class .
      FILTER(STRSTARTS(STR(?class), STR(ddigraph:)))
      BIND(STRAFTER(STR(?class), STR(ddigraph:)) AS ?type)
    }
    GROUP BY ?type
    ORDER BY DESC(?nodes) ?type
    LIMIT 5
    """
    lens = OxigraphLens()
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook"),
        dataset_id="m07-codebook",
    )
    for row in lens.store.query(query):
        print(row["type"].value, row["nodes"].value)
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    C'est du SPARQL, le langage de requête du RDF. Chaque nœud a deux
    classes, une classe publiée et celle de ddigraph : le `FILTER` garde
    celle de ddigraph. Une appartenance est une ressource à part, qui joue
    le rôle d'`IN_DATASET`.

Lisez l'onglet Neo4j ligne par ligne :

- **`Settings()`** lit l'adresse, l'utilisateur et le mot de passe du
  serveur, comme le fait chaque commande `ddigraph`.
- **`GraphDatabase.driver(uri, auth=...)`** ouvre une connexion au
  serveur. Le bloc `with` la ferme à la fin.
- **`execute_query(query, dataset=..., database_=...)`** exécute une
  requête. Chaque argument nommé est un **paramètre** : `$dataset` dans la
  requête prend la valeur `"m07-codebook"`. Les arguments qui finissent
  par `_`, comme `database_`, sont des options du pilote, pas des
  paramètres.
- **Les enregistrements.** `execute_query` renvoie les enregistrements,
  un résumé et les noms des colonnes. Un enregistrement se lit comme un
  dictionnaire : `record["label"]`.

Passez les valeurs en paramètres, jamais en les collant dans le texte de la
requête. Le serveur vérifie leurs types, une valeur ne peut pas changer la
requête, et le serveur peut réutiliser le plan de la requête.

---

## 6. Le concept et les catégories d'une variable

Suivez maintenant les relations d'une variable, `REGION`, jusqu'à son concept
et ses catégories. Les catégories viennent dans l'ordre, selon l'`ordinal`
de la relation. Choisissez un onglet :

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook", replace=True)

    query = """
    MATCH (v:Variable {name: $variable})-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    MATCH (v)-[r:USES_CONCEPT|USES_CATEGORY]->(target)
    RETURN CASE type(r) WHEN 'USES_CONCEPT' THEN 'concept' ELSE 'category' END AS kind,
           target.label AS label
    ORDER BY type(r) DESC, r.ordinal
    """
    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _summary, _keys = driver.execute_query(
            query, variable="REGION", dataset="m07-codebook", database_=settings.neo4j_database
        )
    for record in records:
        print(record["kind"], record["label"])
    ```

    <!-- output -->

    ```text
    concept Place of residence
    category Capital region
    category North
    category South
    category East
    category West
    ```

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook")


    def variable():
        """The variable REGION of the dataset m07-codebook."""
        return (
            g.V()
            .has("Variable", "name", "REGION")
            .where(__.out("IN_DATASET").has("dataset_id", "m07-codebook"))
        )


    for label in variable().out("USES_CONCEPT").values("ddi_label").toList():
        print("concept", label)
    for label in (
        variable().outE("USES_CATEGORY").order().by("ordinal").inV().values("ddi_label").toList()
    ):
        print("category", label)

    # Nettoyage : les sommets du jeu de données, puis son sommet Dataset
    g.V().has("Dataset", "dataset_id", "m07-codebook").in_("IN_DATASET").drop().iterate()
    g.V().has("Dataset", "dataset_id", "m07-codebook").drop().iterate()
    connection.close()
    ```

    <!-- output -->

    ```text
    concept Place of residence
    category Capital region
    category North
    category South
    category East
    category West
    ```

    Gremlin écrit la propriété `label` d'un nœud sous le nom `ddi_label`,
    puisque `label` y désigne le type du sommet. Un parcours est consommé
    une fois exécuté : `variable()` en bâtit donc un neuf à chaque fois.

=== "PostgreSQL"

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    query = """
    SELECT CASE r.type WHEN 'USES_CONCEPT' THEN 'concept' ELSE 'category' END AS kind,
           p.string_value AS label
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    JOIN ddigraph_properties AS i ON i.key = m.key AND i.name = 'name'
    JOIN ddigraph_relationships AS r ON r.start_key = m.key
    JOIN ddigraph_properties AS p ON p.key = r.end_key AND p.name = 'label'
    WHERE m.dataset = %s AND l.type_label = 'Variable' AND i.string_value = %s
      AND r.type IN ('USES_CONCEPT', 'USES_CATEGORY')
    ORDER BY r.type DESC, r.ordinal
    """
    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.purge("m07-codebook")
        lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook"),
            dataset_id="m07-codebook",
        )
        for kind, label in connection.execute(query, ["m07-codebook", "REGION"]).fetchall():
            print(kind, label)
        lens.purge("m07-codebook")
    ```

    <!-- output -->

    ```text
    concept Place of residence
    category Capital region
    category North
    category South
    category East
    category West
    ```

    Chaque propriété est une ligne de `ddigraph_properties` : la requête la
    joint donc une fois pour le `name` de la variable, et une fois pour
    le `label` de chaque extrémité.

=== "DuckDB"

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    query = """
    SELECT CASE r.type WHEN 'USES_CONCEPT' THEN 'concept' ELSE 'category' END AS kind,
           p.string_value AS label
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    JOIN ddigraph_properties AS i ON i.key = m.key AND i.name = 'name'
    JOIN ddigraph_relationships AS r ON r.start_key = m.key
    JOIN ddigraph_properties AS p ON p.key = r.end_key AND p.name = 'label'
    WHERE m.dataset = ? AND l.type_label = 'Variable' AND i.string_value = ?
      AND r.type IN ('USES_CONCEPT', 'USES_CATEGORY')
    ORDER BY r.type DESC, r.ordinal
    """
    connection = duckdb.connect()
    lens = SQLLens(connection)
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook"),
        dataset_id="m07-codebook",
    )
    for kind, label in connection.execute(query, ["m07-codebook", "REGION"]).fetchall():
        print(kind, label)
    ```

    <!-- output -->

    ```text
    concept Place of residence
    category Capital region
    category North
    category South
    category East
    category West
    ```

=== "Oxigraph"

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    query = """
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?kind ?label
    WHERE {
      ?membership ddigraph:dataset "m07-codebook" ;
                  ddigraph:member ?variable .
      ?variable a ddigraph:Variable ;
                ddigraph:name "REGION" .
      ?edge rdf:subject ?variable ;
            rdf:predicate ?type ;
            rdf:object ?target .
      FILTER(?type IN (ddigraph:usesConcept, ddigraph:usesCategory))
      OPTIONAL { ?edge ddigraph:ordinal ?ordinal }
      ?target rdfs:label|skos:prefLabel ?label .
      BIND(IF(?type = ddigraph:usesConcept, "concept", "category") AS ?kind)
    }
    ORDER BY DESC(?type) ?ordinal
    """
    lens = OxigraphLens()
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook"),
        dataset_id="m07-codebook",
    )
    for row in lens.store.query(query):
        print(row["kind"].value, row["label"].value)
    ```

    <!-- output -->

    ```text
    concept Place of residence
    category Capital region
    category North
    category South
    category East
    category West
    ```

    Un simple triplet RDF n'a pas d'ordre : la requête lit donc l'énoncé
    de chaque relation (`rdf:subject`, `rdf:predicate`, `rdf:object`), qui
    porte son `ordinal`. En RDF, le libellé d'un concept ou d'une catégorie
    est `skos:prefLabel`.

En Cypher, `[r:USES_CONCEPT|USES_CATEGORY]` correspond à une relation de
l'un ou l'autre type, et la lie à `r`. `type(r)` donne son type, et
`r.ordinal` sa place dans la liste. La relation vers le concept n'a pas
d'ordinal : elle se trie par son seul type.

---

## 7. Faire le ménage

Quand vous n'avez plus besoin d'un jeu de données, retirez-le.
`Neo4jLens.purge` supprime les membres du jeu de données qu'aucun autre jeu
ne contient, avec leurs relations, puis son nœud `Dataset` :

<!-- runnable: neo4j -->

```python
from neo4j import GraphDatabase

from ddigraph.config import Settings
from ddigraph.lens.neo4j import Neo4jLens

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    lens = Neo4jLens(driver, database=settings.neo4j_database)
    for dataset in ("m07-codebook", "m07-survey"):
        lens.purge(dataset)
    records, _summary, _keys = driver.execute_query(
        "MATCH (d:Dataset) WHERE d.dataset_id STARTS WITH 'm07-' RETURN count(d) AS left",
        database_=settings.neo4j_database,
    )
print("m07 datasets left:", records[0]["left"])
```

Résultat attendu :

<!-- output -->

```text
m07 datasets left: 0
```

Un nœud DDI-L, nommé par son URN, peut appartenir à plusieurs jeux de
données. Purger un jeu de données garde un tel nœud pour les autres. Un
nœud Codebook est limité à son jeu de données : il part donc toujours. Pour
repartir de zéro sur un jeu de données, `ddigraph load --replace` fait la
même purge avant de charger.

---

## Exercices

!!! example "Mise en situation"
    Votre équipe garde l'Enquête sur la population active dans une même
    base Neo4j, un jeu de données par vague. Vous chargez les fichiers de
    l'enquête, répondez à quelques questions à leur sujet, et laissez la
    base comme vous l'avez trouvée.

**Exercice 1 (O1, O2).** Lancez `ddigraph bootstrap` deux fois, puis
chargez `tests/fixtures/lfs_lifecycle.xml` deux fois sous le jeu de
données `m07-survey`, avec `--replace`. Qu'est-ce qui change la seconde
fois ?

Résultat attendu :

```text
Schema ensured for database 'neo4j'
Schema ensured for database 'neo4j'
Pre-ingestion: ...
Ingestion complete: dataset_id=m07-survey, nodes_written=87, ...
Pre-ingestion: ...
Ingestion complete: dataset_id=m07-survey, nodes_written=87, ...
```

??? success "Réponse"
    <!-- runnable: neo4j -->

    ```bash
    ddigraph bootstrap
    ddigraph bootstrap
    ddigraph load tests/fixtures/lfs_lifecycle.xml --dataset-id m07-survey --replace
    ddigraph load tests/fixtures/lfs_lifecycle.xml --dataset-id m07-survey --replace
    ```

    <!-- output -->

    ```text
    Schema ensured for database 'neo4j'
    Schema ensured for database 'neo4j'
    Pre-ingestion: connecting to Neo4j at ... (database 'neo4j'); credentials from ...; dry-run/validate-only is OFF; format: lifecycle
    Ingestion complete: dataset_id=m07-survey, nodes_written=87, relationships_written=108, stubs=0, references=85, resolved=85, unresolved=0, conflicts=0
    Pre-ingestion: connecting to Neo4j at ... (database 'neo4j'); credentials from ...; dry-run/validate-only is OFF; format: lifecycle
    Ingestion complete: dataset_id=m07-survey, nodes_written=87, relationships_written=108, stubs=0, references=85, resolved=85, unresolved=0, conflicts=0
    ```

    Rien ne change. Les instructions du schéma disent `IF NOT EXISTS`, et
    `--replace` vide le jeu de données avant chaque chargement : le second
    chargement réécrit donc le même graphe. Les deux commandes peuvent se
    répéter sans dommage.

**Exercice 2 (O3, O5).** Dans Neo4j Browser, listez chaque question de
`m07-survey` avec sa liste de codes et ses catégories, dans l'ordre. Puis
lancez la même requête depuis Python, pour vérifier les lignes.

Résultat attendu :

```text
AVAIL | Yes or no | Yes
AVAIL | Yes or no | No
EDUC | Highest level of education | Primary or less (ISCED 0-1)
EDUC | Highest level of education | Lower secondary (ISCED 2)
EDUC | Highest level of education | Upper secondary (ISCED 3)
EDUC | Highest level of education | Post-secondary non-tertiary (ISCED 4)
EDUC | Highest level of education | Tertiary (ISCED 5-8)
LOOK | Yes or no | Yes
LOOK | Yes or no | No
REGION | Region | Capital region
REGION | Region | North
REGION | Region | South
REGION | Region | East
REGION | Region | West
SEX | Sex | Male
SEX | Sex | Female
WORK | Yes or no | Yes
WORK | Yes or no | No
```

??? success "Réponse"
    Dans Browser :

    ```cypher
    MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-survey'})
    MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
    RETURN q.name AS question, cl.label AS code_list, cat.label AS category
    ORDER BY question, coalesce(c[0].ordinal, h.ordinal)
    ```

    Depuis Python :

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.load("tests/fixtures/lfs_lifecycle.xml", dataset_id="m07-survey", replace=True)

    query = """
    MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
    RETURN q.name AS question, cl.label AS code_list, cat.label AS category
    ORDER BY question, coalesce(c[0].ordinal, h.ordinal)
    """
    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _summary, _keys = driver.execute_query(
            query, dataset="m07-survey", database_=settings.neo4j_database
        )
    for record in records:
        print(record["question"], "|", record["code_list"], "|", record["category"])
    ```

    <!-- output -->

    ```text
    AVAIL | Yes or no | Yes
    AVAIL | Yes or no | No
    EDUC | Highest level of education | Primary or less (ISCED 0-1)
    EDUC | Highest level of education | Lower secondary (ISCED 2)
    EDUC | Highest level of education | Upper secondary (ISCED 3)
    EDUC | Highest level of education | Post-secondary non-tertiary (ISCED 4)
    EDUC | Highest level of education | Tertiary (ISCED 5-8)
    LOOK | Yes or no | Yes
    LOOK | Yes or no | No
    REGION | Region | Capital region
    REGION | Region | North
    REGION | Region | South
    REGION | Region | East
    REGION | Region | West
    SEX | Sex | Male
    SEX | Sex | Female
    WORK | Yes or no | Yes
    WORK | Yes or no | No
    ```

    Le premier `MATCH` limite la requête à `m07-survey`. Le `*0..1` lit les
    catégories qu'elles dépendent des codes ou de la liste de codes, et le
    `coalesce` des deux ordinaux garde leur ordre, comme l'expliquait la
    section 4. Triez par `h.ordinal` seul, et les catégories de chaque
    liste viennent dans un ordre quelconque, puisque la relation
    `HAS_CATEGORY` de chaque code a l'ordinal 0. `AGE` et `HOURS` ne
    figurent pas : leur réponse est un nombre.

**Exercice 3 (O4).** Depuis Python, listez les variables de `m07-codebook`
avec le libellé de leur univers (`IN_UNIVERSE`), dans l'ordre du fichier.
Passez le jeu de données en paramètre. Gardez les variables qui n'ont pas
d'univers.

Résultat attendu :

```text
SEX None
AGE None
AGEGRP None
REGION None
EDUC None
ILOSTAT None
HOURS Employed persons aged 15 and over
```

??? success "Réponse"
    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook", replace=True)

    query = """
    MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    OPTIONAL MATCH (v)-[:IN_UNIVERSE]->(u:Universe)
    RETURN v.name AS variable, u.label AS universe
    ORDER BY v.ddi_id
    """
    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _summary, _keys = driver.execute_query(
            query, dataset="m07-codebook", database_=settings.neo4j_database
        )
    for record in records:
        print(record["variable"], record["universe"])
    ```

    <!-- output -->

    ```text
    SEX None
    AGE None
    AGEGRP None
    REGION None
    EDUC None
    ILOSTAT None
    HOURS Employed persons aged 15 and over
    ```

    Une variable Codebook n'indique un univers que là où il restreint
    celui de l'étude, « Persons aged 15 and over living in private
    households ». Seule `HOURS` le fait : seules les personnes en emploi
    sont interrogées sur leurs heures. `OPTIONAL MATCH` garde les six
    autres et donne `None` pour elles. Un simple `MATCH` écarterait ces
    lignes. L'`ORDER BY` emploie `ddi_id`, de `V1` à `V7`, qui suit le
    fichier.

**Exercice 4 (O5).** La vague suivante de l'enquête a le même
dictionnaire de codes. Chargez `tests/fixtures/lfs_codebook.xml` deux
fois, sous `m07-wave1` et `m07-wave2`. Montrez que chaque vague a sa
propre variable `SEX`, puis retirez les deux vagues. Terminez en retirant
chaque jeu de données `m07-`, pour laisser la base comme vous l'avez
trouvée.

Résultat attendu :

```text
m07-wave1 urn:ddigraph:scoped:m07-wave1:V1
m07-wave2 urn:ddigraph:scoped:m07-wave2:V1
m07-wave1 removed: 80 nodes
m07-wave2 removed: 80 nodes
m07 datasets left: 0
```

??? success "Réponse"
    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings
    from ddigraph.lens.neo4j import Neo4jLens

    waves = ("m07-wave1", "m07-wave2")
    for wave in waves:
        ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id=wave, replace=True)

    query = """
    MATCH (v:Variable {name: 'SEX'})-[:IN_DATASET]->(d:Dataset)
    WHERE d.dataset_id IN $waves
    RETURN d.dataset_id AS dataset, v.identity AS identity
    ORDER BY dataset
    """
    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _summary, _keys = driver.execute_query(
            query, waves=list(waves), database_=settings.neo4j_database
        )
        for record in records:
            print(record["dataset"], record["identity"])
        lens = Neo4jLens(driver, database=settings.neo4j_database)
        for wave in waves:
            print(wave, "removed:", lens.purge(wave), "nodes")
        for dataset in ("m07-codebook", "m07-survey"):
            lens.purge(dataset)
        records, _summary, _keys = driver.execute_query(
            "MATCH (d:Dataset) WHERE d.dataset_id STARTS WITH 'm07-' RETURN count(d) AS left",
            database_=settings.neo4j_database,
        )
    print("m07 datasets left:", records[0]["left"])
    ```

    <!-- output -->

    ```text
    m07-wave1 urn:ddigraph:scoped:m07-wave1:V1
    m07-wave2 urn:ddigraph:scoped:m07-wave2:V1
    m07-wave1 removed: 80 nodes
    m07-wave2 removed: 80 nodes
    m07 datasets left: 0
    ```

    Un ID Codebook, ici `V1`, est limité à son jeu de données : le même
    fichier chargé deux fois donne deux graphes séparés. Sans l'ancrage
    `IN_DATASET`, une requête sur `SEX` mélangerait les deux vagues, et la
    variable `SEX` de tout autre jeu de données. Chaque purge retire les 79
    membres de sa vague et son nœud `Dataset`. Les dernières purges
    retirent les jeux de données des exercices précédents.

---

## Quiz

???+ question "Question 1 (O1) : Que crée `ddigraph bootstrap` ?"
    **A.** Une nouvelle base nommée `ddigraph`.

    **B.** Une contrainte d'unicité sur la `key` de chaque nœud, et des index de plage, chacun avec `IF NOT EXISTS`.

    **C.** Une contrainte par variante DDI.

    **D.** Les nœuds des fichiers d'exemple.

    ??? success "Réponse"
        **B.** Un seul schéma sert toutes les variantes, et le relancer ne
        change rien. Il n'écrit aucune donnée (D) : c'est le rôle de
        `ddigraph load`.

???+ question "Question 2 (O2) : Vous supprimez une variable d'un fichier, puis le rechargez avec `ddigraph load` et le même `--dataset-id`, sans `--replace`. Que devient la variable supprimée dans Neo4j ?"
    **A.** Elle disparaît, puisque le fichier ne l'a plus.

    **B.** Elle reste, car un simple rechargement ne fait qu'ajouter et mettre à jour.

    **C.** Le chargement échoue.

    **D.** Elle passe dans un nouveau jeu de données.

    ??? success "Réponse"
        **B.** Un chargement écrit ce que contient le fichier ; il ne
        cherche pas ce qui a disparu. `--replace` vide d'abord le jeu de
        données : la base correspond alors de nouveau au fichier.

???+ question "Question 3 (O5) : `MATCH (v:Variable) RETURN count(v)` renvoie 42, mais votre fichier a 7 variables. Pourquoi ?"
    **A.** Le chargement a écrit chaque variable plusieurs fois.

    **B.** La base contient aussi d'autres jeux de données, et la requête ne part pas du vôtre.

    **C.** Neo4j compte les relations, pas les nœuds.

    **D.** `count` inclut les index.

    ??? success "Réponse"
        **B.** Partez du jeu de données :
        `MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'})`.
        A est tentant, mais la contrainte sur `key` rend impossible une
        seconde copie d'un nœud.

???+ question "Question 4 (O3) : Pourquoi la requête sur les listes de codes emploie-t-elle `-[:CONTAINS*0..1]->()` avant `-[:HAS_CATEGORY]->` ?"
    **A.** Pour suivre toutes les relations du graphe.

    **B.** Pour trouver les catégories, qu'elles dépendent des codes (DDI 3.2 et 3.3) ou de la liste de codes (DDI 3.1).

    **C.** Parce que les relations `HAS_CATEGORY` partent toujours d'un `Code`.

    **D.** Pour accélérer la requête.

    ??? success "Réponse"
        **B.** Zéro relation `CONTAINS` couvre la forme DDI 3.1, et une
        seule couvre la forme avec codes. C est faux : dans un fichier
        DDI 3.1, la relation part de la liste de codes.

???+ question "Question 5 (O4) : Pourquoi passer `dataset='m07-codebook'` à `execute_query`, plutôt que coller le nom dans le texte de la requête ?"
    **A.** Le pilote refuse un texte de requête qui contient une chaîne.

    **B.** Un paramètre ne peut pas changer la requête, le serveur vérifie son type, et le serveur peut réutiliser le plan de la requête.

    **C.** Les paramètres trient le résultat.

    **D.** C'est la seule façon de choisir la base.

    ??? success "Réponse"
        **B.** Les valeurs venues d'utilisateurs ou de fichiers vont dans
        des paramètres. A est faux : les requêtes Browser ci-dessus
        contiennent des chaînes. La base est une option du pilote,
        `database_` (D).

???+ question "Question 6 (O2) : Un chargement indique `conflicts=3`. Qu'est-ce que cela veut dire ?"
    **A.** Trois nœuds entrent en conflit avec un autre jeu de données.

    **B.** Trois éléments du fichier réclamaient une clé qu'un élément précédent avait déjà : ddigraph a gardé le premier et les a écartés.

    **C.** Le chargement a échoué trois fois et a été relancé.

    **D.** Trois références pointent vers des nœuds provisoires.

    ??? success "Réponse"
        **B.** Les fichiers de l'enquête se chargent avec `conflicts=0`,
        comme il se doit pour un fichier propre. Un fichier où deux
        éléments partagent un ID les signale. Les nœuds provisoires (D)
        sont comptés par `stubs`, et les autres jeux de données ne causent
        jamais de conflit (A).

---

## Vérifiez vos acquis

- [ ] Je sais créer le schéma de ddigraph avec `ddigraph bootstrap` et dire ce qu'il crée. (O1)
- [ ] Je sais charger un fichier dans son propre jeu de données, le recharger avec `--replace`, et lire le compte rendu du chargement. (O2)
- [ ] Je sais explorer un jeu de données dans Neo4j Browser : compter les nœuds par type, lister les variables, et suivre une liste de codes jusqu'à ses catégories. (O3)
- [ ] Je sais lancer du Cypher depuis Python avec le pilote `neo4j`, avec des paramètres, et lire les enregistrements. (O4)
- [ ] Je sais limiter une requête à un jeu de données par `IN_DATASET`, et retirer un jeu de données quand j'ai fini. (O5)

---

Suivant : [Module 8 : Données liées : le RDF à l'aller et au retour](module-08-linked-data.md)
