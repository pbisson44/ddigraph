---
description: >-
  Module 17 du cours ddigraph : le schéma que crée bootstrap, des recettes Cypher sur une
  enquête d'exemple, les chargements différentiels par le dépôt et la réparation, l'import en
  masse, et Aura Free.
---

# Module 17 : Neo4j en profondeur

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Lancer `ddigraph bootstrap`, lister la contrainte et les index qu'il crée, et
      dire à quoi sert chacun.
    - **O2.** Écrire des recettes Cypher sur le graphe DDI : d'une question à ses variables et
      à ses concepts, du point d'entrée d'un jeu de données jusqu'aux catégories d'une liste de
      codes, et vers les nœuds provisoires qu'un jeu de données laisse.
    - **O3.** Charger par le dépôt avec `ddigraph load --store DIR`, pour qu'un rechargement
      n'envoie à Neo4j que ce qui a changé, et ramener Neo4j au HEAD du dépôt avec
      `ddigraph repair`.
    - **O4.** Exporter un fichier avec `ddigraph export --format neo4j-import`, et expliquer
      les étapes bleu/vert d'un import en masse.
    - **O5.** Pointer ddigraph vers Aura Free avec le fichier `.env` que fournit Aura, et
      nommer les limites qui comptent.

**Prérequis :** [Module 7](module-07-first-database.md)

**Durée :** 60 min en autonomie / 80 min avec instructeur.

**Besoins :** Neo4j 5, dans Docker ou sur Aura Free (le [module 2](module-02-setup.md) le met en place). Les onglets Gremlin et PostgreSQL, là pour comparer, demandent ces serveurs. Les sections 9 et 10 se passent de serveur.

**Nouveau dans ce module :** `ddigraph bootstrap --dry-run`, `HAS_ENTRY_POINT`,
`:Unresolved`, `Neo4jLens.purge`, `ddigraph load --store`, `ddigraph store diff`,
`ddigraph repair`, `ddigraph export --format neo4j-import`,
`neo4j-admin database import full`

---

## 1. Ce que crée bootstrap

Au module 7, vous avez lancé `ddigraph bootstrap` une fois, avant le premier chargement.
Regardons maintenant ce qu'il a créé. Il crée deux sortes d'objets :

- Une **contrainte** est une règle que la base fait respecter. ddigraph en crée une : deux
  nœuds `DDINode` ne peuvent pas partager la même `key`.
- Un **index** est une table de recherche. Il permet à Neo4j de trouver les nœuds qui ont
  une valeur donnée sans lire tous les nœuds.

Relancez-le. Chaque instruction porte `IF NOT EXISTS` : une deuxième exécution ne change
rien. `--dry-run` affiche les instructions sans en exécuter aucune :

<!-- runnable: neo4j -->

```bash
ddigraph bootstrap
ddigraph bootstrap --dry-run | sed -n '1,2p'
ddigraph bootstrap --dry-run | tail -n 1
```

Résultat attendu :

<!-- output -->

```text
Schema ensured for database 'neo4j'
CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS
FOR (n:DDINode) REQUIRE n.key IS UNIQUE;
Dry run: 55 statements (0 drops) would run on database 'neo4j'; none ran
```

La base sait lister ce qu'elle contient. Ce script le lui demande, avec le pilote `neo4j`.
`Settings()` lit les mêmes variables et le même fichier `.env` que la ligne de commande : le
script trouve donc votre serveur comme `ddigraph` le trouve.

<!-- runnable: neo4j -->

```python
from neo4j import GraphDatabase

from ddigraph.config import Settings

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    constraints, _, _ = driver.execute_query(
        "SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties "
        "WHERE name STARTS WITH 'ddigraph_' "
        "RETURN name, type, labelsOrTypes, properties"
    )
    indexes, _, _ = driver.execute_query(
        "SHOW INDEXES YIELD name, type, labelsOrTypes, properties "
        "WHERE name STARTS WITH 'ddigraph_' "
        "RETURN type, labelsOrTypes[0] AS label, properties[0] AS property "
        "ORDER BY label, property"
    )

for row in constraints:
    print(*row.values())
print(len(indexes), "indexes")
for row in indexes:
    if row["label"] == "DDINode":
        print(*row.values())
```

Résultat attendu :

<!-- output -->

```text
ddigraph_DDINode_key UNIQUENESS ['DDINode'] ['key']
55 indexes
RANGE DDINode dataset_id
RANGE DDINode ddi_id
RANGE DDINode key
RANGE DDINode urn
```

À quoi sert chacun :

- **La contrainte sur la clé.** Un chargement écrit chaque nœud avec un `MERGE` sur sa
  `key`. La contrainte garde les clés uniques, et Neo4j l'appuie sur un index à elle, celui
  sur `key` ci-dessus. Sans elle, chaque écriture parcourrait toute la base.
- **`urn`, `ddi_id` et `dataset_id`.** Ce sont les recherches que font vos propres requêtes :
  un objet DDI-L par son URN, tout objet par son identifiant DDI, et tous les nœuds d'un jeu
  de données Codebook.
- **Les 51 autres.** Chacun indexe une propriété d'un type, comme `Software.name`.

Le texte libre, comme `label` ou `question_text`, n'a pas d'index. Un index de plage refuse
une valeur de plus de 8 Ko environ, et le texte d'une longue question peut dépasser cette
taille. Une recherche avec `CONTAINS` lit donc tous les nœuds du type. Pour un gros catalogue,
créez vous-même un index plein texte. Attention : `ddigraph bootstrap --drop-legacy` supprime
tout index dont le nom ne commence pas par `ddigraph_`, y compris le vôtre. La page
[Neo4j](../backends/neo4j.md#schema) donne le schéma complet.

## 2. Charger les jeux de données du module

Tous les identifiants de jeu de données de ce module commencent par `m17-`. Un bloc qui en
charge un utilise `--replace` : il peut tourner deux fois, et ne touche jamais aux données
des autres.

Les exemples utilisent une enquête d'exemple : une Enquête sur la population active
fictive, troisième trimestre 2025. Deux fichiers la décrivent. `lfs_lifecycle.xml` en est la
version DDI-L 3.3 : le questionnaire et son cheminement, 8 questions, 6 listes de codes et
7 variables. `lfs_codebook.xml` décrit la même enquête en DDI-Codebook 2.6.

Le fichier DDI-L donne à ses objets des URN sous l'agence `example.nso`. Une URN désigne le
même nœud dans tous les jeux de données, comme l'a montré le module 4. D'autres modules
chargent le même fichier : une modification de ces nœuds apparaîtrait aussi dans leurs jeux
de données. Ce module donne donc d'abord au fichier une agence à lui :

<!-- runnable: neo4j -->

```bash
sed 's/example\.nso/m17.example.nso/g' tests/fixtures/lfs_lifecycle.xml > m17-survey.xml
ddigraph load m17-survey.xml --dataset-id m17-survey --replace
ddigraph load tests/fixtures/lfs_codebook.xml --dataset-id m17-codebook --replace
```

Résultat attendu :

<!-- output -->

```text
Pre-ingestion: connecting to Neo4j at ...
Ingestion complete: dataset_id=m17-survey, nodes_written=87, relationships_written=108, stubs=0, references=85, resolved=85, unresolved=0, conflicts=0
Pre-ingestion: connecting to Neo4j at ...
Ingestion complete: dataset_id=m17-codebook, nodes_written=80, relationships_written=48, stubs=0, references=41, resolved=41, unresolved=0, conflicts=0
```

Un fichier Codebook n'a pas besoin de cette étape. Ses identifiants n'ont de sens que dans
un seul fichier : chacun de ses nœuds est donc propre à son jeu de données, et porte une
propriété `dataset_id`.

## 3. Compter les nœuds d'un jeu de données par type

Une **recette**, ici, est une courte requête Cypher qui répond à une question fréquente. La
première compte ce que contient un jeu de données. Chaque nœud pointe vers son nœud Dataset
avec `IN_DATASET`, et porte l'étiquette `DDINode` en plus de son étiquette de type :

```cypher
MATCH (n)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-codebook'})
UNWIND [label IN labels(n) WHERE label <> 'DDINode'] AS type
RETURN type, count(*) AS nodes
ORDER BY nodes DESC, type
LIMIT 5
```

`UNWIND` transforme la liste des étiquettes de type en une ligne par étiquette.
`ORDER BY nodes DESC, type` met les plus grands nombres en tête et départage les égalités par
le nom : l'ordre ne change donc jamais.

Pour vérifier ce qu'une requête renvoie, lancez-la depuis Python. ddigraph écrit aussi le
même graphe dans d'autres systèmes : le bloc de code ci-dessous a donc un onglet pour chacun.
Ce module porte sur Neo4j. Les autres onglets montrent la même étape ailleurs, pour comparer,
et le [module 20](module-20-sql.md) et le [module 22](module-22-gremlin.md) les enseignent.
Chaque onglet charge ce dont il a besoin, tourne seul et nettoie derrière lui. Choisissez un
onglet : le site s'en souvient pour tous les blocs de code.

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook", replace=True)

    COUNT = """
    MATCH (n)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-codebook'})
    UNWIND [label IN labels(n) WHERE label <> 'DDINode'] AS type
    RETURN type, count(*) AS nodes
    ORDER BY nodes DESC, type
    LIMIT 5
    """

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(COUNT)

    for record in records:
        print(*record.values())
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    Les données restent chargées dans Neo4j, pour les recettes suivantes et pour Browser.

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.traversal import T

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook")

    counts = (
        g.V()
        .has("Dataset", "dataset_id", "m17-codebook")
        .in_("IN_DATASET")
        .groupCount()
        .by(T.label)
        .next()
    )
    for label, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]:
        print(label, count)

    # Nettoyage : les sommets du jeu de données, puis son sommet Dataset
    g.V().has("Dataset", "dataset_id", "m17-codebook").in_("IN_DATASET").drop().iterate()
    g.V().has("Dataset", "dataset_id", "m17-codebook").drop().iterate()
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

    Un sommet Gremlin a une seule étiquette, son type : il n'y a donc pas de `DDINode` à
    écarter. `groupCount()` donne un dictionnaire, que Python trie.

=== "PostgreSQL"

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    COUNT = """
    SELECT l.type_label AS type, count(*) AS nodes
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    WHERE m.dataset = $1
    GROUP BY l.type_label
    ORDER BY nodes DESC, type
    LIMIT 5
    """

    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook"),
            dataset_id="m17-codebook",
        )
        rows = lens.fetch(COUNT, ["m17-codebook"])
        lens.purge("m17-codebook")  # nettoyage

    for row in rows:
        print(*row)
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    Une ligne d'appartenance tient lieu d'`IN_DATASET`. L'étiquette de type est jointe sur
    la clé *et* sur la variante, car une étiquette que plusieurs variantes partagent donne
    une ligne pour chacune.

=== "DuckDB"

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    COUNT = """
    SELECT l.type_label AS type, count(*) AS nodes
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    WHERE m.dataset = $1
    GROUP BY l.type_label
    ORDER BY nodes DESC, type
    LIMIT 5
    """

    lens = SQLLens(duckdb.connect())
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook"),
        dataset_id="m17-codebook",
    )
    for row in lens.fetch(COUNT, ["m17-codebook"]):
        print(*row)
    ```

    <!-- output -->

    ```text
    DDIGenericIdentifiable 26
    Category 21
    Concept 7
    Variable 7
    Question 5
    ```

    Le même SQL que pour PostgreSQL, sur une base qui vit en mémoire et se passe de
    serveur.

Tous les onglets affichent les mêmes cinq lignes : c'est un seul graphe.
`DDIGenericIdentifiable` est ce que devient un élément Codebook quand le modèle de
ddigraph n'a pas de type propre pour lui, comme `stdyInfo` ou `location`, avec ou sans
identifiant. Ici, 7 des 26 sont des éléments `location`, un dans chaque variable.

## 4. Les concepts d'une variable, et les variables d'une question

Dans un fichier Codebook, une variable pointe vers son concept avec `USES_CONCEPT` :

```cypher
MATCH (v:Variable {dataset_id: 'm17-codebook'})-[:USES_CONCEPT]->(c:Concept)
RETURN v.name AS variable, c.label AS concept
ORDER BY variable
```

Un nœud Codebook porte une propriété `dataset_id`, que `bootstrap` indexe.
`{dataset_id: 'm17-codebook'}` trouve donc les variables de ce module en une seule recherche
dans l'index.

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook", replace=True)

    CONCEPTS = """
    MATCH (v:Variable {dataset_id: 'm17-codebook'})-[:USES_CONCEPT]->(c:Concept)
    RETURN v.name AS variable, c.label AS concept
    ORDER BY variable
    """

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(CONCEPTS)

    for record in records:
        print(" | ".join(record.values()))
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

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook")

    rows = (
        g.V()
        .has("Variable", "dataset_id", "m17-codebook")
        .as_("v")
        .out("USES_CONCEPT")
        .as_("c")
        .select("v", "c")
        .by("name")
        .by("ddi_label")
        .toList()
    )
    for row in sorted(rows, key=lambda row: row["v"]):
        print(row["v"], "|", row["c"])

    # Nettoyage : les sommets du jeu de données, puis son sommet Dataset
    g.V().has("Dataset", "dataset_id", "m17-codebook").in_("IN_DATASET").drop().iterate()
    g.V().has("Dataset", "dataset_id", "m17-codebook").drop().iterate()
    connection.close()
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

    En Gremlin, `label` désigne l'étiquette propre du sommet, son type. ddigraph écrit donc
    le libellé DDI sous le nom `ddi_label`.

=== "PostgreSQL"

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    CONCEPTS = """
    SELECT variable.string_value, concept.string_value
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    JOIN ddigraph_relationships AS r ON r.start_key = m.key AND r.type = 'USES_CONCEPT'
    LEFT JOIN ddigraph_properties AS variable ON variable.key = r.start_key AND variable.name = 'name'
    LEFT JOIN ddigraph_properties AS concept ON concept.key = r.end_key AND concept.name = 'label'
    WHERE m.dataset = $1 AND l.type_label = 'Variable'
    ORDER BY 1
    """

    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook"),
            dataset_id="m17-codebook",
        )
        rows = lens.fetch(CONCEPTS, ["m17-codebook"])
        lens.purge("m17-codebook")  # nettoyage

    for row in rows:
        print(" | ".join(row))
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

    Chaque propriété est une ligne de `ddigraph_properties` : chaque valeur voulue coûte
    donc une jointure de plus.

=== "DuckDB"

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    CONCEPTS = """
    SELECT variable.string_value, concept.string_value
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    JOIN ddigraph_relationships AS r ON r.start_key = m.key AND r.type = 'USES_CONCEPT'
    LEFT JOIN ddigraph_properties AS variable ON variable.key = r.start_key AND variable.name = 'name'
    LEFT JOIN ddigraph_properties AS concept ON concept.key = r.end_key AND concept.name = 'label'
    WHERE m.dataset = $1 AND l.type_label = 'Variable'
    ORDER BY 1
    """

    lens = SQLLens(duckdb.connect())
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook"),
        dataset_id="m17-codebook",
    )
    for row in lens.fetch(CONCEPTS, ["m17-codebook"]):
        print(" | ".join(row))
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

Regardez Demographic characteristics : trois variables l'utilisent. Et la section 3 a
compté 7 concepts, pas 5. Un fichier Codebook écrit en entier le concept de chaque variable,
dans son `<var>`. Chacun devient donc un nœud à part : ici, trois nœuds au même texte.
DDI-Codebook n'a aucun moyen de partager un concept entre des variables.

Allez maintenant dans l'autre sens : partez d'une question et trouvez ses variables. Dans
le fichier Codebook, un `<qstn>` se trouve dans son `<var>` : chaque question a donc une
seule variable. Les variables dérivées, AGEGRP et ILOSTAT, n'ont aucune question. Le fichier
DDI-L en dit plus. Une variable renvoie à chaque question dont elle vient, avec
`REFERENCES_QUESTION`, et à un concept qu'elle partage avec d'autres variables :

```cypher
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
MATCH (q)<-[:REFERENCES_QUESTION]-(v:Variable)
OPTIONAL MATCH (v)-[:USES_CONCEPT]->(c:Concept)
RETURN q.name AS question, v.name AS variable, c.label AS concept
ORDER BY question, variable
```

Un nœud DDI-L peut appartenir à plusieurs jeux de données : il n'a donc pas de propriété
`dataset_id`, et la requête part plutôt du nœud Dataset. `(v:Variable)` compte ici, car une
construction de question pointe aussi vers sa question avec `REFERENCES_QUESTION`.
`OPTIONAL MATCH` garde une variable sans concept, avec `null` à cet endroit.

<!-- runnable: neo4j -->

```python
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
survey = survey.replace("example.nso", "m17.example.nso")
Path("m17-survey.xml").write_text(survey, encoding="utf-8")
ddigraph.load("m17-survey.xml", dataset_id="m17-survey", replace=True)

QUESTIONS = """
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
MATCH (q)<-[:REFERENCES_QUESTION]-(v:Variable)
OPTIONAL MATCH (v)-[:USES_CONCEPT]->(c:Concept)
RETURN q.name AS question, v.name AS variable, c.label AS concept
ORDER BY question, variable
"""

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    records, _, _ = driver.execute_query(QUESTIONS)

for record in records:
    print(" | ".join(str(value) for value in record.values()))
```

Résultat attendu :

<!-- output -->

```text
AGE | AGE | Demographic characteristics
AGE | AGEGRP | Demographic characteristics
AVAIL | ILOSTAT | Labour market status
EDUC | EDUC | Educational attainment
HOURS | HOURS | Working time
LOOK | ILOSTAT | Labour market status
REGION | REGION | Place of residence
SEX | SEX | Demographic characteristics
WORK | ILOSTAT | Labour market status
```

Deux lignes répondent à des questions que le fichier Codebook ne peut pas trancher. La
question AGE alimente deux variables : AGE, telle quelle, et AGEGRP, regroupée à partir
d'elle. La variable ILOSTAT vient de trois questions : WORK, LOOK et AVAIL. Et SEX, AGE et
AGEGRP partagent ici un seul nœud de concept : ce jeu de données a 5 concepts, pas 7.

Pour en voir une partie en image, lancez ceci dans Neo4j Browser et passez à la vue
graphe. La requête garde les deux concepts que plusieurs variables partagent, et le lien de
chaque question vers son concept :

```cypher
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
MATCH path = (q)<-[:REFERENCES_QUESTION]-(v:Variable)-[:USES_CONCEPT]->(c:Concept)
WHERE c.label IN ['Demographic characteristics', 'Labour market status']
OPTIONAL MATCH asked = (q)-[:USES_CONCEPT]->(c)
RETURN path, asked
```

Le même graphe dans trois visionneuses : choisissez un onglet. Chaque cercle
est un nœud, coloré selon son type, comme le dit la légende sous l'image.
Chaque flèche est une relation, nommée par son type. Cliquez sur une image
pour la voir en grand.

=== "Neo4j"

    [![Neo4j Browser montre les questions SEX, AGE, WORK, LOOK et AVAIL, les variables SEX, AGE, AGEGRP et ILOSTAT qui y renvoient, et leurs concepts Demographic characteristics et Labour market status](images/neo4j-question-variables-concepts.png){ loading=lazy }](images/neo4j-question-variables-concepts.png)

=== "Gremlin"

    [![gremlin-visualizer montre les variables SEX, AGE, AGEGRP et ILOSTAT avec leurs questions et leurs deux concepts, depuis Gremlin Server](images/gremlin-question-variables-concepts.png){ loading=lazy }](images/gremlin-question-variables-concepts.png)

    Gremlin Server n'a pas de visionneuse. Cette image vient de l'outil libre
    [gremlin-visualizer](https://github.com/prabushitha/gremlin-visualizer),
    qui dessine ce que renvoie ce parcours, avec ses propres couleurs :

    ```groovy
    g.V().has('Dataset','dataset_id','m17-survey').in('IN_DATASET').hasLabel('Variable').where(out('USES_CONCEPT').has('ddi_label',within('Demographic characteristics','Labour market status'))).union(identity(),out('REFERENCES_QUESTION','USES_CONCEPT')).dedup()
    ```

    Ici, la physique de l'outil est coupée et chaque nœud est placé comme dans
    l'onglet NetworkX. Vous pourriez faire de même en faisant glisser les nœuds.

=== "NetworkX"

    [![Les variables SEX, AGE, AGEGRP et ILOSTAT avec leurs questions et leurs deux concepts, dessinées par NetworkX et matplotlib](images/networkx-question-variables-concepts.png){ loading=lazy }](images/networkx-question-variables-concepts.png)

    NetworkX n'a pas de visionneuse non plus. Cette image est dessinée avec
    `networkx.draw_networkx` et matplotlib, à partir du graphe que donne `to_networkx`.

## 5. D'un point d'entrée jusqu'aux catégories

Un fichier DDI-L n'a pas de racine unique. Chaque chargement donne donc à son nœud `Dataset`
une relation `HAS_ENTRY_POINT` vers chaque endroit d'où un lecteur part : l'objet que nomme
sa `TopLevelReference`, et chaque `Instrument` et chaque `StudyUnit`. Ici, c'est le
questionnaire. Depuis l'instrument, `HAS_CONSTRUCT` parcourt le déroulement du
questionnaire. Un `IfThenElse` ajoute un embranchement : `THEN` mène à ce qu'on demande quand
sa condition est vraie, et `ELSE` à ce qu'on demande quand elle ne l'est pas :

```cypher
MATCH (:Dataset {dataset_id: 'm17-survey'})-[:HAS_ENTRY_POINT]->(i:Instrument)
MATCH path = (i)-[:HAS_CONSTRUCT|THEN|ELSE*1..10]->(c)
RETURN length(path) AS depth, type(last(relationships(path))) AS edge,
       [label IN labels(c) WHERE label <> 'DDINode'][0] AS construct, c.name AS name
ORDER BY [r IN relationships(path) | coalesce(r.ordinal, 0)], edge DESC
```

`*1..10` suit d'une à dix relations, de l'un des trois types. `length(path)` les compte.
`relationships(path)` les liste. Chaque relation `HAS_CONSTRUCT` a un `ordinal` : sa place
dans sa séquence, à partir de 0. Trier sur la liste des ordinaux range donc les
constructions dans l'ordre de l'entrevue. `THEN` et `ELSE` n'ont pas d'ordinal, et
`edge DESC` met `THEN` en premier.

<!-- runnable: neo4j -->

```python
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
survey = survey.replace("example.nso", "m17.example.nso")
Path("m17-survey.xml").write_text(survey, encoding="utf-8")
ddigraph.load("m17-survey.xml", dataset_id="m17-survey", replace=True)

FLOW = """
MATCH (:Dataset {dataset_id: 'm17-survey'})-[:HAS_ENTRY_POINT]->(i:Instrument)
MATCH path = (i)-[:HAS_CONSTRUCT|THEN|ELSE*1..10]->(c)
RETURN length(path) AS depth, type(last(relationships(path))) AS edge,
       [label IN labels(c) WHERE label <> 'DDINode'][0] AS construct, c.name AS name
ORDER BY [r IN relationships(path) | coalesce(r.ordinal, 0)], edge DESC
"""

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    records, _, _ = driver.execute_query(FLOW)

for depth, edge, construct, name in records:
    branch = "" if edge == "HAS_CONSTRUCT" else f"{edge}: "
    print("  " * (depth - 1) + branch + construct, name)
```

Résultat attendu :

<!-- output -->

```text
Sequence Main sequence
  QuestionConstruct SEX
  QuestionConstruct AGE
  QuestionConstruct REGION
  QuestionConstruct EDUC
  QuestionConstruct WORK
  IfThenElse Worked last week?
    THEN: QuestionConstruct HOURS
    ELSE: Sequence Job search
      QuestionConstruct LOOK
      QuestionConstruct AVAIL
```

Le code Python ajoute deux espaces à chaque pas vers le bas. Le cheminement saute aux
yeux : une personne qui a travaillé la semaine dernière reçoit HOURS, et toute autre
personne reçoit LOOK et AVAIL.

Voici une question qu'un responsable d'enquête pourrait poser : quelles parties du
questionnaire alimentent la variable ILOSTAT ? Suivez le déroulement jusqu'à une
construction de question, puis jusqu'à sa question, puis remontez une relation
`REFERENCES_QUESTION` depuis la variable :

```cypher
MATCH (:Dataset {dataset_id: 'm17-survey'})-[:HAS_ENTRY_POINT]->(i:Instrument)
MATCH path = (i)-[:HAS_CONSTRUCT|THEN|ELSE*1..10]->(qc:QuestionConstruct)
MATCH (qc)-[:REFERENCES_QUESTION]->(:QuestionItem)<-[:REFERENCES_QUESTION]-(:Variable {name: 'ILOSTAT'})
RETURN [n IN nodes(path) | n.name] AS route
ORDER BY [r IN relationships(path) | coalesce(r.ordinal, 0)]
```

<!-- runnable: neo4j -->

```python
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
survey = survey.replace("example.nso", "m17.example.nso")
Path("m17-survey.xml").write_text(survey, encoding="utf-8")
ddigraph.load("m17-survey.xml", dataset_id="m17-survey", replace=True)

ROUTES = """
MATCH (:Dataset {dataset_id: 'm17-survey'})-[:HAS_ENTRY_POINT]->(i:Instrument)
MATCH path = (i)-[:HAS_CONSTRUCT|THEN|ELSE*1..10]->(qc:QuestionConstruct)
MATCH (qc)-[:REFERENCES_QUESTION]->(:QuestionItem)<-[:REFERENCES_QUESTION]-(:Variable {name: 'ILOSTAT'})
RETURN [n IN nodes(path) | n.name] AS route
ORDER BY [r IN relationships(path) | coalesce(r.ordinal, 0)]
"""

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    records, _, _ = driver.execute_query(ROUTES)

for record in records:
    print(" > ".join(record["route"]))
```

Résultat attendu :

<!-- output -->

```text
LFS questionnaire > Main sequence > WORK
LFS questionnaire > Main sequence > Worked last week? > Job search > LOOK
LFS questionnaire > Main sequence > Worked last week? > Job search > AVAIL
```

Tout le monde reçoit WORK. LOOK et AVAIL sont dans la branche `ELSE` : seules les personnes
qui n'ont pas travaillé y répondent. Cela suit la règle d'ILOSTAT : une personne qui a
travaillé la semaine dernière est en emploi, quoi qu'elle dise par ailleurs.

La recette suivante descend une liste de codes. En DDI 3.2 et 3.3, chaque `Code` a son
propre identifiant : c'est donc un nœud. La liste de codes `CONTAINS` ses codes, dans
l'ordre, et chaque code porte la relation `HAS_CATEGORY`. En DDI 3.1, ou pour un code sans
identifiant, la relation part de la liste elle-même. `[:CONTAINS*0..1]` fait zéro ou un pas
`CONTAINS` : un seul motif couvre donc les deux cas.

```cypher
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
WITH q, cl, cat
ORDER BY coalesce(head(c).ordinal, h.ordinal)
RETURN q.name AS question, cl.label AS code_list, collect(cat.label) AS categories
ORDER BY question
```

Le premier `ORDER BY` range les catégories dans l'ordre des codes, ou dans celui des
relations quand il n'y a pas de nœuds de code. `collect` garde cet ordre quand il réunit les
catégories de chaque question dans une liste.

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from pathlib import Path

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    survey = survey.replace("example.nso", "m17.example.nso")
    Path("m17-survey.xml").write_text(survey, encoding="utf-8")
    ddigraph.load("m17-survey.xml", dataset_id="m17-survey", replace=True)

    CODES = """
    MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
    MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
    WITH q, cl, cat
    ORDER BY coalesce(head(c).ordinal, h.ordinal)
    RETURN q.name AS question, cl.label AS code_list, collect(cat.label) AS categories
    ORDER BY question
    """

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(CODES)

    for question, code_list, categories in records:
        print(question, "|", code_list, "|", ", ".join(categories))
    ```

    <!-- output -->

    ```text
    AVAIL | Yes or no | Yes, No
    EDUC | Highest level of education | Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    LOOK | Yes or no | Yes, No
    REGION | Region | Capital region, North, South, East, West
    SEX | Sex | Male, Female
    WORK | Yes or no | Yes, No
    ```

=== "Gremlin"

    <!-- runnable: gremlin -->

    ```python
    from pathlib import Path

    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __

    from ddigraph.backends.gremlin import write_gremlin

    survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    survey = survey.replace("example.nso", "m17.example.nso")
    Path("m17-survey.xml").write_text(survey, encoding="utf-8")

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    write_gremlin(g, "m17-survey.xml", dataset_id="m17-survey")

    rows = (
        g.V()
        .has("Dataset", "dataset_id", "m17-survey")
        .in_("IN_DATASET")
        .hasLabel("QuestionItem")
        .where(__.out("USES_CODELIST"))
        .order()
        .by("name")
        .project("question", "code_list", "categories")
        .by("name")
        .by(__.out("USES_CODELIST").values("ddi_label"))
        .by(
            __.out("USES_CODELIST")
            .union(__.identity(), __.outE("CONTAINS").order().by("ordinal").inV())
            .out("HAS_CATEGORY")
            .values("ddi_label")
            .fold()
        )
        .toList()
    )
    for row in rows:
        print(row["question"], "|", row["code_list"], "|", ", ".join(row["categories"]))

    # Nettoyage : les sommets du jeu de données, puis son sommet Dataset
    g.V().has("Dataset", "dataset_id", "m17-survey").in_("IN_DATASET").drop().iterate()
    g.V().has("Dataset", "dataset_id", "m17-survey").drop().iterate()
    connection.close()
    ```

    <!-- output -->

    ```text
    AVAIL | Yes or no | Yes, No
    EDUC | Highest level of education | Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    LOOK | Yes or no | Yes, No
    REGION | Region | Capital region, North, South, East, West
    SEX | Sex | Male, Female
    WORK | Yes or no | Yes, No
    ```

    `union(__.identity(), ...)` est le `[:CONTAINS*0..1]` de Gremlin : il garde la liste
    de codes elle-même, et y ajoute ses codes, triés selon l'`ordinal` de leurs relations
    `CONTAINS`. `fold()` réunit les catégories de chaque question dans une liste, comme
    `collect`.

=== "PostgreSQL"

    <!-- runnable: postgres -->

    ```python
    from pathlib import Path

    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    CODES = """
    WITH holder AS (
        SELECT key AS code_list, key AS holder, NULL AS ordinal FROM ddigraph_nodes
        UNION ALL
        SELECT start_key, end_key, ordinal FROM ddigraph_relationships WHERE type = 'CONTAINS'
    )
    SELECT question.string_value, code_list.string_value,
           string_agg(category.string_value, ', ' ORDER BY coalesce(h.ordinal, has.ordinal))
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    JOIN ddigraph_relationships AS uses ON uses.start_key = m.key AND uses.type = 'USES_CODELIST'
    JOIN holder AS h ON h.code_list = uses.end_key
    JOIN ddigraph_relationships AS has ON has.start_key = h.holder AND has.type = 'HAS_CATEGORY'
    LEFT JOIN ddigraph_properties AS question ON question.key = m.key AND question.name = 'name'
    LEFT JOIN ddigraph_properties AS code_list ON code_list.key = uses.end_key AND code_list.name = 'label'
    LEFT JOIN ddigraph_properties AS category ON category.key = has.end_key AND category.name = 'label'
    WHERE m.dataset = $1 AND l.type_label = 'QuestionItem'
    GROUP BY 1, 2
    ORDER BY 1
    """

    survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    survey = survey.replace("example.nso", "m17.example.nso")
    Path("m17-survey.xml").write_text(survey, encoding="utf-8")

    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.write(ir.parse("m17-survey.xml", dataset_id="m17-survey"), dataset_id="m17-survey")
        rows = lens.fetch(CODES, ["m17-survey"])
        lens.purge("m17-survey")  # nettoyage

    for row in rows:
        print(" | ".join(row))
    ```

    <!-- output -->

    ```text
    AVAIL | Yes or no | Yes, No
    EDUC | Highest level of education | Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    LOOK | Yes or no | Yes, No
    REGION | Region | Capital region, North, South, East, West
    SEX | Sex | Male, Female
    WORK | Yes or no | Yes, No
    ```

    SQL n'a pas de `*0..1`. La table `holder` associe chaque nœud à lui-même, et chaque
    liste de codes à chacun de ses codes, avec la place du code : une seule jointure couvre
    ainsi les deux cas. Les variables utilisent aussi des listes de codes : l'étiquette de
    type ne garde donc que les questions. `string_agg` réunit les catégories de chaque
    question, comme `collect`.

=== "DuckDB"

    <!-- runnable -->

    ```python
    from pathlib import Path

    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    CODES = """
    WITH holder AS (
        SELECT key AS code_list, key AS holder, NULL AS ordinal FROM ddigraph_nodes
        UNION ALL
        SELECT start_key, end_key, ordinal FROM ddigraph_relationships WHERE type = 'CONTAINS'
    )
    SELECT question.string_value, code_list.string_value,
           string_agg(category.string_value, ', ' ORDER BY coalesce(h.ordinal, has.ordinal))
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
    JOIN ddigraph_relationships AS uses ON uses.start_key = m.key AND uses.type = 'USES_CODELIST'
    JOIN holder AS h ON h.code_list = uses.end_key
    JOIN ddigraph_relationships AS has ON has.start_key = h.holder AND has.type = 'HAS_CATEGORY'
    LEFT JOIN ddigraph_properties AS question ON question.key = m.key AND question.name = 'name'
    LEFT JOIN ddigraph_properties AS code_list ON code_list.key = uses.end_key AND code_list.name = 'label'
    LEFT JOIN ddigraph_properties AS category ON category.key = has.end_key AND category.name = 'label'
    WHERE m.dataset = $1 AND l.type_label = 'QuestionItem'
    GROUP BY 1, 2
    ORDER BY 1
    """

    survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    survey = survey.replace("example.nso", "m17.example.nso")
    Path("m17-survey.xml").write_text(survey, encoding="utf-8")

    lens = SQLLens(duckdb.connect())
    lens.write(ir.parse("m17-survey.xml", dataset_id="m17-survey"), dataset_id="m17-survey")
    for row in lens.fetch(CODES, ["m17-survey"]):
        print(" | ".join(row))
    ```

    <!-- output -->

    ```text
    AVAIL | Yes or no | Yes, No
    EDUC | Highest level of education | Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    LOOK | Yes or no | Yes, No
    REGION | Region | Capital region, North, South, East, West
    SEX | Sex | Male, Female
    WORK | Yes or no | Yes, No
    ```

Comparez les onglets. Cypher et Gremlin suivent les relations en quelques lignes ; SQL a
besoin d'une jointure par pas et par valeur. Voilà, en une image, ce qui plaide pour une
base orientée graphe.

AGE et HOURS prennent un nombre : elles n'ont ni liste de codes ni ligne. Regardez
maintenant WORK, LOOK et AVAIL : toutes trois utilisent Yes or no. C'est une seule liste de
codes, écrite une fois, à laquelle trois questions renvoient. Pour ne lister que les listes
de codes que plusieurs questions partagent, regroupez par liste de codes :

```cypher
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
MATCH (q)-[:USES_CODELIST]->(cl:CodeList)
WITH cl, q
ORDER BY q.name
WITH cl, collect(q.name) AS questions
WHERE size(questions) > 1
RETURN cl.label AS code_list, questions
```

<!-- runnable: neo4j -->

```python
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
survey = survey.replace("example.nso", "m17.example.nso")
Path("m17-survey.xml").write_text(survey, encoding="utf-8")
ddigraph.load("m17-survey.xml", dataset_id="m17-survey", replace=True)

SHARED = """
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
MATCH (q)-[:USES_CODELIST]->(cl:CodeList)
WITH cl, q
ORDER BY q.name
WITH cl, collect(q.name) AS questions
WHERE size(questions) > 1
RETURN cl.label AS code_list, questions
"""

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    records, _, _ = driver.execute_query(SHARED)

for record in records:
    print(record["code_list"], "|", record["questions"])
```

Résultat attendu :

<!-- output -->

```text
Yes or no | ['AVAIL', 'LOOK', 'WORK']
```

Voilà comment trouver ce qu'une modification toucherait. Changez la liste Yes or no, et
trois questions changent avec elle. Un fichier Codebook n'a pas de listes partagées : chaque
`<var>` écrit ses propres catégories.

## 6. Les nœuds provisoires : ce qu'un fichier cite sans le contenir

Les fichiers DDI-L se partagent souvent leurs éléments. Un fichier peut contenir les
questions, et un autre les listes de codes qu'elles utilisent. Quand un fichier renvoie à
quelque chose qu'il ne contient pas, le chargement écrit quand même la relation. Elle aboutit
à un **nœud provisoire** (*stub*) : un nœud qui porte l'étiquette supplémentaire `Unresolved` et une
`unresolved_reason`, comme `not_in_file`. Quand un chargement ultérieur apporte le vrai nœud,
il remplit le nœud provisoire sur place. L'étiquette et la raison disparaissent, les relations
restent.

Une liste comme Yes or no se trouve souvent dans un fichier de listes de codes communes,
auquel chaque questionnaire renvoie. Ce bloc joue ce cas. Il retire du fichier d'enquête la
liste de codes Yes or no et ses deux catégories, et charge le reste sous `m17-questions`. Il
charge ensuite le fichier complet sous `m17-survey`. Il commence par purger les deux jeux de
données avec `Neo4jLens.purge` : le nœud provisoire est ainsi là, quoi qu'il ait tourné
avant.

<!-- runnable: neo4j -->

```python
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings
from ddigraph.lens.neo4j import Neo4jLens

survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
survey = survey.replace("example.nso", "m17.example.nso")
# La liste de codes Yes or no et ses deux catégories : trois fragments à la suite
start = survey.rindex("<Fragment>", 0, survey.index("cl-yesno:1</r:URN>"))
end = survey.index("</Fragment>", survey.index("cat-yesno-2:1</r:URN>")) + len("</Fragment>")
Path("m17-survey.xml").write_text(survey, encoding="utf-8")
Path("m17-questions.xml").write_text(survey[:start] + survey[end:], encoding="utf-8")

STUBS = """
MATCH (s:Unresolved)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-questions'})
MATCH (n)-[r]->(s)
RETURN n.name AS start, type(r) AS edge, s.identity AS stub, s.unresolved_reason AS reason
ORDER BY start
"""

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    lens = Neo4jLens(driver)
    lens.purge("m17-questions")
    lens.purge("m17-survey")

    result = ddigraph.load("m17-questions.xml", dataset_id="m17-questions")
    print("stubs:", result.stubs, result.unresolved)
    for record in driver.execute_query(STUBS).records:
        print(" | ".join(str(value) for value in record.values()))

    ddigraph.load("m17-survey.xml", dataset_id="m17-survey")
    print("stubs left:", len(driver.execute_query(STUBS).records))
```

Résultat attendu :

<!-- output -->

```text
stubs: 1 {'not_in_file': 3}
AVAIL | USES_CODELIST | urn:ddi:m17.example.nso:cl-yesno:1 | not_in_file
LOOK | USES_CODELIST | urn:ddi:m17.example.nso:cl-yesno:1 | not_in_file
WORK | USES_CODELIST | urn:ddi:m17.example.nso:cl-yesno:1 | not_in_file
stubs left: 0
```

Un seul nœud provisoire, et trois relations y aboutissent : WORK, LOOK et AVAIL renvoient
toutes à la liste manquante. `result.unresolved` compte ces renvois par raison : il indique
donc 3. Le deuxième chargement a apporté la liste, et rempli le nœud provisoire sur place.

Voici la recette seule, pour Browser :

```cypher
MATCH (s:Unresolved)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-questions'})
MATCH (n)-[r]->(s)
RETURN n.name AS start, type(r) AS edge, s.identity AS stub, s.unresolved_reason AS reason
ORDER BY start
```

Un nœud provisoire ne porte que `key`, `identity` et `unresolved_reason`. Cherchez-le donc par son
`identity`, pas par `urn`. `ddigraph store stubs DATASET` donne la même liste depuis
le dépôt, sans base de données, et nomme les jeux de données qui contiennent chaque vrai
nœud. Voir [Nœuds de remplacement](../backends/neo4j.md#nuds-de-remplacement).

## 7. Ne recharger que ce qui a changé : le dépôt

Un `ddigraph load` simple ajoute et met à jour, mais il ne retire jamais rien. Si vous
supprimez une variable du fichier puis le rechargez, la variable reste dans Neo4j.
`--replace` règle ce problème en purgeant d'abord le jeu de données, puis en réécrivant
tout.

Le **dépôt** (*store*, voir le module 11) offre une troisième voie. Il garde chaque
version d'un fichier sur disque, sous forme de **générations** numérotées. Son `HEAD` désigne
la plus récente. Avec `--store DIR`, un chargement écrit d'abord le fichier dans le dépôt
comme génération suivante. Il n'envoie ensuite à Neo4j que le **delta** : ce qui a été
ajouté, modifié ou retiré depuis la génération que Neo4j contient. Neo4j garde, pour chaque
jeu de données, un petit nœud repère qui désigne cette génération.

Ce bloc charge le fichier Codebook par un dépôt situé dans `my-store`. Il fait ensuite une
modification dont les fichiers publics ont souvent besoin : il fusionne les deux groupes
d'âge les plus âgés, 55-64 et 65 and over, en un seul, 55 and over. On fusionne les petits
groupes pour que personne ne puisse y être reconnu. Puis il charge le fichier modifié :

<!-- runnable: neo4j -->

```bash
cp tests/fixtures/lfs_codebook.xml m17-store.xml
ddigraph load m17-store.xml --store my-store | tail -n 2

# La modification : fusionner les groupes d'âge 55-64 et 65 and over en 55 and over
sed -e 's/<labl>55-64</<labl>55 and over</' \
    -e 's|<catgry><catValu>6</catValu><labl>65 and over</labl></catgry>||' \
    tests/fixtures/lfs_codebook.xml > m17-store.xml
ddigraph load m17-store.xml --store my-store | tail -n 2
ddigraph store diff m17-store 1 2 --store my-store
```

Résultat attendu :

<!-- output -->

```text
Ingestion complete: dataset_id=m17-store, nodes_written=80, relationships_written=48, stubs=0, references=41, resolved=41, unresolved=0, conflicts=0
Store: generation=1, delta_from=None, nodes_removed=0, relationships_removed=0
Ingestion complete: dataset_id=m17-store, nodes_written=1, relationships_written=1, stubs=0, references=40, resolved=40, unresolved=0, conflicts=0
Store: generation=2, delta_from=1, nodes_removed=2, relationships_removed=2
Nodes: 1 added, 2 removed, 0 changed
Relationships: 1 added, 2 removed
```

Lisez les deux lignes `Store:` :

- Le premier chargement a écrit tout le fichier, comme l'indique `delta_from=None`. (Avec un
  nouveau dossier de dépôt, ddigraph purge d'abord le jeu de données, car il ne peut pas se
  fier à ce que Neo4j contient.)
- Le deuxième chargement a écrit un nœud et une relation : la nouvelle catégorie 55 and over,
  et la relation d'AGEGRP vers elle. Il a retiré deux nœuds, les anciennes catégories 55-64
  et 65 and over, et les deux relations d'AGEGRP vers elles. Une catégorie Codebook n'a pas
  d'identifiant : ddigraph la nomme d'après son contenu. Un nouveau libellé donne un nouveau
  nœud.

La deuxième expression `sed` vide la ligne de 65 and over, mais garde la ligne. Cela
compte : chaque nœud note la ligne où il commence. Supprimez la ligne entière, et chaque
nœud placé dessous remonte d'une ligne : le dépôt le compte alors comme modifié, et le
réécrit.

L'identifiant du jeu de données vient du nom du fichier, `m17-store`. Un chargement simple
aurait laissé les deux anciens groupes d'âge dans Neo4j, et `--replace` aurait réécrit les
80 nœuds. Le
[guide du dépôt](../user-guide/store.md#charger-neo4j-a-travers-le-depot) détaille chaque
étape, et ce qui se passe après une panne.

## 8. Remettre Neo4j en état : repair

Quelqu'un peut modifier le graphe à la main dans Neo4j, ou un script peut supprimer un nœud.
Le dépôt sait toujours ce que le jeu de données devrait être. `ddigraph repair DATASET`
compare les deux et ne réécrit que ce qui diffère.

Il ne compare pas nœud par nœud. Il répartit les clés en 4 096 **seaux** (*buckets*)
selon leurs trois premiers chiffres hexadécimaux, et calcule l'empreinte de chaque
seau des deux côtés. Seuls les seaux dont les empreintes diffèrent sont lus
et corrigés. `--dry-run` compte ce qui diffère sans rien écrire.

Ici, un court script Python joue la personne qui modifie le graphe à la main. Il supprime la
catégorie North, et donne une nouvelle étiquette à la variable REGION :

<!-- runnable: neo4j -->

```bash
cp tests/fixtures/lfs_codebook.xml m17-store.xml
ddigraph load m17-store.xml --store my-store > /dev/null

python - <<'EOF'
from neo4j import GraphDatabase

from ddigraph.config import Settings

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    driver.execute_query("MATCH (c:Category {dataset_id: 'm17-store', label: 'North'}) DETACH DELETE c")
    driver.execute_query("MATCH (v:Variable {dataset_id: 'm17-store', name: 'REGION'}) SET v.label = 'Region'")
EOF

ddigraph repair m17-store --store my-store --dry-run
ddigraph repair m17-store --store my-store
ddigraph repair m17-store --store my-store --dry-run
```

Résultat attendu :

<!-- output -->

```text
Dataset 'm17-store' against generation 1: 2 buckets differed; would write nodes: 1 added, 0 removed, 1 changed; relationships: 1 added, 0 removed
Dataset 'm17-store' against generation 1: 2 buckets differed; wrote nodes: 1 added, 0 removed, 1 changed; relationships: 1 added, 0 removed
Dataset 'm17-store' against generation 1: 0 buckets differed; would write nodes: 0 added, 0 removed, 0 changed; relationships: 0 added, 0 removed
```

La réparation a remis la catégorie North et sa relation depuis la variable REGION, ainsi
que l'étiquette Region of residence. La dernière simulation ne trouve plus rien à corriger.
Comme une simulation ne fait que lire, c'est un contrôle peu coûteux à planifier.

Une réparation ne touche jamais une propriété que la spécification ne gère pas, comme une
propriété que vous avez ajoutée, ni les nœuds d'un autre jeu de données. Voir
[Réparer Neo4j](../user-guide/store.md#reparer-neo4j).

## 9. Import en masse avec neo4j-admin

`ddigraph load` écrit en Cypher, une transaction par lot, et fusionne chaque nœud sur sa
clé. C'est ce qu'il faut pour tenir une base à jour. Pour construire une nouvelle base à
partir d'un très gros fichier, Neo4j a un outil plus rapide :
`neo4j-admin database import full`. Il écrit directement les fichiers de la base, sans
transaction ni recherche. Mais il ne sait que construire une nouvelle base, ou en écraser une
qui est arrêtée.

`ddigraph export --format neo4j-import` écrit les fichiers qu'il lit. L'export se passe de
serveur :

<!-- runnable -->

```bash
ddigraph export tests/fixtures/lfs_codebook.xml --format neo4j-import -o codebook-import
ls codebook-import
```

Résultat attendu :

<!-- output -->

```text
Wrote codebook-import
Format: neo4j-import
Nodes: 80  Relationships: 48
import.sh
nodes.csv
relationships.csv
```

`nodes.csv` a une ligne par nœud, avec une colonne typée par propriété.
`relationships.csv` a une ligne par relation. Il commence par une relation `IN_DATASET` de
chaque nœud vers le nœud Dataset, puis contient les relations du fichier lui-même.
`import.sh` lance `neo4j-admin` sur les deux fichiers. Ces fichiers contiennent le même graphe
que celui qu'écrit `ddigraph load` : `tests/test_neo4j_import_live.py` importe ainsi chaque
fichier d'exemple et le vérifie.

L'import lui-même demande un Neo4j que vous gérez vous-même, avec un terminal sur sa machine.
Les tests de ce cours n'exécutent donc pas les étapes ci-dessous. En Community Edition, Neo4j
sert une seule base utilisateur à la fois. On construit donc la nouvelle base à côté de
l'ancienne, puis on bascule. Appelons **bleue** la base qui sert maintenant (`neo4j` sur une
nouvelle installation), et **verte** la nouvelle :

```bash
# 1. Importer la verte pendant que la bleue sert. Lancez-le avec l'utilisateur de Neo4j.
sh codebook-import/import.sh green

# 2. Basculer : dans conf/neo4j.conf, réglez
#      initial.dbms.default_database=green
#    puis redémarrez Neo4j. La bleue reste sur disque, arrêtée.

# 3. Pointer ddigraph vers la verte, et créer le schéma que neo4j-admin n'a pas créé
export DDIGRAPH_NEO4J_DATABASE=green
ddigraph bootstrap

# 4. Pour revenir en arrière, remettez neo4j comme base par défaut et redémarrez.
```

Trois choses à savoir :

- **Pas de repère.** L'import n'écrit pas de repère de dépôt. Le premier `load --store` de
  ce jeu de données l'écrit donc en entier, une fois.
- **Un graphe par import.** Pour ajouter d'autres fichiers ensuite, chargez-les avec
  `ddigraph load` une fois que la verte sert.
- **Docker.** Copiez le dossier dans le conteneur, lancez le script avec `docker exec`,
  modifiez `/var/lib/neo4j/conf/neo4j.conf`, puis lancez `docker restart`.

[Import en masse et gros fichiers](../advanced/bulk-import.md) montre chaque étape avec son
résultat.

## 10. Aura Free

Aura est le service hébergé de Neo4j, et Aura Free son offre gratuite. Quand vous créez une
instance, Aura vous propose de télécharger un fichier texte de réglages. Renommez-le `.env`
et placez-le dans le dossier d'où vous lancez ddigraph. Il utilise les noms propres à Neo4j,
sans le préfixe `DDIGRAPH_`, et ddigraph les lit tels quels.

Un piège : une variable `DDIGRAPH_` l'emporte sur le fichier `.env`. Si vous avez défini
`DDIGRAPH_NEO4J_URI` au module 2, retirez-la d'abord. Faites l'essai dans un dossier à part,
pour que le fichier d'exemple ne vous suive pas :

<!-- runnable -->

```bash
mkdir -p aura-test && cd aura-test
cat > .env <<'EOF'
NEO4J_URI=neo4j+s://abcd1234.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=change-me
AURA_INSTANCEID=abcd1234
AURA_INSTANCENAME=Instance01
EOF
unset DDIGRAPH_NEO4J_URI DDIGRAPH_NEO4J_USER DDIGRAPH_NEO4J_PASSWORD
python -c "from ddigraph.config import Settings; s = Settings(); print(s.neo4j_uri, s.neo4j_user)"
```

Résultat attendu :

<!-- output -->

```text
neo4j+s://abcd1234.databases.neo4j.io neo4j
```

Le schéma `neo4j+s://` active TLS et fait confiance aux certificats du système. N'y ajoutez
pas `--encrypted`. ddigraph ignore les lignes `AURA_`. Ensuite, `ddigraph bootstrap` et
`ddigraph load` fonctionnent comme avec Docker.

Les limites qui comptent pour ddigraph, au moment où ces lignes sont écrites (vérifiez les
limites actuelles sur le site d'Aura) :

- **Taille.** Une instance gratuite contient au plus 200 000 nœuds et 400 000 relations.
  Chaque fichier d'exemple ici est minuscule, mais un gros catalogue peut ne pas tenir.
- **Une seule base.** Vous ne pouvez pas en créer une deuxième : pas de bascule bleu/vert.
- **Pas de `neo4j-admin`.** Vous n'avez pas de terminal sur le serveur : l'import de la
  section 9 ne s'applique pas. Chargez avec `ddigraph load`, et utilisez `--store` pour que
  les rechargements restent petits.
- **Mises en pause.** Une instance gratuite qui reste inactive 72 heures est mise en
  pause. Relancez-la depuis la console Aura avant de vous connecter. Neo4j supprime une
  instance gratuite, et ses données, après 30 jours de pause : gardez vos fichiers et votre
  dépôt, qui la reconstruisent.
- **Distance.** Chaque transaction traverse Internet. Gardez une taille de lot modeste, comme
  le conseille la [page de réglage](../advanced/tuning.md#instance-cloud-auradb).

---

## Exercices

!!! example "Mise en situation"
    Votre équipe tient un catalogue de métadonnées dans Neo4j. Vous devez montrer à un
    collègue comment y trouver des choses, le garder en phase avec les fichiers, et préparer
    le passage à un nouveau serveur.

**Exercice 1 (O1, O2).** Un univers est le groupe de personnes que décrit une variable.
Quelles variables déclarent un univers à elles ? Chargez `tests/fixtures/lfs_codebook.xml`
sous `m17-codebook`. Écrivez une seule requête qui liste chacune de ses variables avec son
univers, ou `None`. Utilisez l'index sur `dataset_id` pour rester dans ce jeu de données.
Posez ensuite la même question au jeu de données DDI-L `m17-survey`, en partant de son nœud
Dataset. Affichez chaque ligne, et comparez.

Résultat attendu :

```text
Codebook:
AGE | None
...
HOURS | Employed persons aged 15 and over
...
DDI-L:
AGE | Persons aged 15 and over living in private households
...
```

??? success "Réponse"
    <!-- runnable: neo4j -->

    ```python
    from pathlib import Path

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook", replace=True)
    survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    survey = survey.replace("example.nso", "m17.example.nso")
    Path("m17-survey.xml").write_text(survey, encoding="utf-8")
    ddigraph.load("m17-survey.xml", dataset_id="m17-survey", replace=True)

    CODEBOOK = """
    MATCH (v:Variable {dataset_id: 'm17-codebook'})
    OPTIONAL MATCH (v)-[:IN_UNIVERSE]->(u:Universe)
    RETURN v.name AS variable, u.label AS universe
    ORDER BY variable
    """
    LIFECYCLE = """
    MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
    OPTIONAL MATCH (v)-[:IN_UNIVERSE]->(u:Universe)
    RETURN v.name AS variable, u.label AS universe
    ORDER BY variable
    """

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        for title, query in [("Codebook:", CODEBOOK), ("DDI-L:", LIFECYCLE)]:
            print(title)
            for record in driver.execute_query(query).records:
                print(" | ".join(str(value) for value in record.values()))
    ```

    <!-- output -->

    ```text
    Codebook:
    AGE | None
    AGEGRP | None
    EDUC | None
    HOURS | Employed persons aged 15 and over
    ILOSTAT | None
    REGION | None
    SEX | None
    DDI-L:
    AGE | Persons aged 15 and over living in private households
    AGEGRP | Persons aged 15 and over living in private households
    EDUC | Persons aged 15 and over living in private households
    HOURS | Employed persons aged 15 and over
    ILOSTAT | Persons aged 15 and over living in private households
    REGION | Persons aged 15 and over living in private households
    SEX | Persons aged 15 and over living in private households
    ```

    Dans le fichier Codebook, seule HOURS a une relation `IN_UNIVERSE`. Une variable
    Codebook ne déclare un univers que s'il restreint celui de l'étude. Les six autres
    prennent l'univers de l'étude, les personnes de 15 ans et plus vivant dans un ménage
    privé. Cet univers est lui aussi un nœud, mais aucune relation n'y mène : une requête ne
    peut donc pas en suivre une. En DDI-L, chaque variable renvoie à son univers : la
    requête trouve donc les sept. L'index sur `dataset_id` fait du premier `MATCH` une seule
    recherche. L'`OPTIONAL MATCH` garde une variable qui n'a pas d'univers.

**Exercice 2 (O3).** Chargez `tests/fixtures/lfs_codebook.xml` par un dépôt, sous le jeu
de données `m17-edit-store`. Ajoutez ensuite une catégorie à la variable EDUC, pour les
personnes qui n'ont pas répondu : le code 9, `Not stated`. Rechargez. Affichez la dernière
ligne de chaque chargement, puis le résultat d'une simulation de réparation.

Résultat attendu :

```text
Store: generation=1, delta_from=None, nodes_removed=0, relationships_removed=0
Store: generation=2, delta_from=1, nodes_removed=0, relationships_removed=0
Dataset 'm17-edit-store' against generation 2: 0 buckets differed; would write nodes: 0 added, 0 removed, 0 changed; relationships: 0 added, 0 removed
```

??? success "Réponse"
    <!-- runnable: neo4j -->

    ```bash
    cp tests/fixtures/lfs_codebook.xml m17-edit-store.xml
    ddigraph load m17-edit-store.xml --store my-store | tail -n 1
    sed 's|<labl>Tertiary (ISCED 5-8)</labl></catgry>|&<catgry missing="Y"><catValu>9</catValu><labl>Not stated</labl></catgry>|' \
        tests/fixtures/lfs_codebook.xml > m17-edit-store.xml
    ddigraph load m17-edit-store.xml --store my-store | tail -n 1
    ddigraph repair m17-edit-store --store my-store --dry-run
    ```

    <!-- output -->

    ```text
    Store: generation=1, delta_from=None, nodes_removed=0, relationships_removed=0
    Store: generation=2, delta_from=1, nodes_removed=0, relationships_removed=0
    Dataset 'm17-edit-store' against generation 2: 0 buckets differed; would write nodes: 0 added, 0 removed, 0 changed; relationships: 0 added, 0 removed
    ```

    Dans `sed`, `&` désigne le texte trouvé : la nouvelle catégorie se place juste après
    Tertiary, sur la même ligne. Aucun autre nœud ne bouge. `missing="Y"` marque un code de
    réponse manquante. Le deuxième chargement est un delta depuis la génération 1 : il n'a
    écrit que la nouvelle catégorie et sa relation depuis EDUC. Neo4j contient alors le
    HEAD : la simulation ne trouve aucun seau à corriger.

**Exercice 3 (O4).** Exportez `tests/fixtures/lfs_codebook.xml` avec
`--format neo4j-import`. Lisez `relationships.csv` avec le module `csv` de Python, et
affichez combien il y a de lignes de chaque type, du plus fréquent au moins fréquent.

Résultat attendu :

```text
IN_DATASET 79
...
total 127
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import csv
    from collections import Counter

    from ddigraph import export

    export("tests/fixtures/lfs_codebook.xml", "codebook-import", format="neo4j-import")

    with open("codebook-import/relationships.csv", newline="", encoding="utf-8") as f:
        types = Counter(row[":TYPE"] for row in csv.DictReader(f))
    for name, count in sorted(types.items(), key=lambda item: (-item[1], item[0])):
        print(name, count)
    print("total", sum(types.values()))
    ```

    <!-- output -->

    ```text
    IN_DATASET 79
    USES_CATEGORY 21
    IN_FILE 7
    USES_CONCEPT 7
    ASKED_AS 5
    DESCRIBES 3
    ASSOCIATED_WITH 2
    CONTRIBUTES_TO 1
    COVERS 1
    IN_UNIVERSE 1
    total 127
    ```

    Chacun des 80 nœuds, sauf le nœud Dataset, a une ligne `IN_DATASET` : cela fait 79.
    Les 48 autres sont les relations propres au fichier, les 48 que l'export annonçait :
    21 des variables vers leurs catégories, 7 vers le fichier de données, et ainsi de
    suite. `neo4j-admin` importe exactement ces lignes.

**Exercice 4 (O5).** Dans un nouveau dossier, écrivez un fichier `.env` dans le style
d'Aura. Affichez l'URI que ddigraph lit avec le seul fichier `.env`. Affichez-la de nouveau
avec `DDIGRAPH_NEO4J_URI` défini pour une seule commande.

Résultat attendu :

```text
neo4j+s://abcd1234.databases.neo4j.io
bolt://localhost:7687
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    mkdir -p aura-test && cd aura-test
    printf 'NEO4J_URI=neo4j+s://abcd1234.databases.neo4j.io\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=change-me\n' > .env
    unset DDIGRAPH_NEO4J_URI
    python -c "from ddigraph.config import Settings; print(Settings().neo4j_uri)"
    DDIGRAPH_NEO4J_URI=bolt://localhost:7687 python -c "from ddigraph.config import Settings; print(Settings().neo4j_uri)"
    ```

    <!-- output -->

    ```text
    neo4j+s://abcd1234.databases.neo4j.io
    bolt://localhost:7687
    ```

    Une variable `DDIGRAPH_` l'emporte sur les noms `NEO4J_` du fichier `.env`. Une vieille
    variable restée dans votre terminal peut donc diriger ddigraph vers le mauvais serveur.

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi `ddigraph bootstrap` pose-t-il une contrainte d'unicité sur `key` ?"
    **A.** Pour empêcher deux jeux de données de contenir le même nœud.

    **B.** Chaque écriture fusionne un nœud sur sa clé. La contrainte garde les clés uniques,
    et son index fait de chaque fusion une recherche, pas un parcours.

    **C.** Neo4j exige une contrainte avant d'accepter le moindre nœud.

    **D.** Elle accélère les recherches `CONTAINS` sur `question_text`.

    ??? success "Réponse"
        **B.** Un chargement lance un `MERGE` sur `key` pour chaque nœud. La contrainte
        empêche les doublons, et l'index qui l'appuie rend chaque recherche rapide. A est
        tentant, mais deux jeux de données peuvent partager un nœud : il a alors une relation
        `IN_DATASET` vers chacun.

???+ question "Question 2 (O1) : Une recherche avec `WHERE q.question_text CONTAINS 'work'` est lente sur un gros catalogue. Pourquoi ?"
    **A.** `bootstrap` n'a pas été lancé.

    **B.** `CONTAINS` ne peut utiliser aucune sorte d'index.

    **C.** Le texte libre comme `question_text` n'a pas d'index, car un index de plage refuse
    les valeurs longues. La requête lit toutes les questions.

    **D.** Le texte des questions est stocké sur le nœud Dataset.

    ??? success "Réponse"
        **C.** ddigraph indexe les clés, les identifiants, les URN et les propriétés typées
        courtes, pas le texte libre. Pour chercher dans le texte, créez vous-même un index
        plein texte. Rappelez-vous ensuite que `bootstrap --drop-legacy` le supprimerait.

???+ question "Question 3 (O2) : Sur un fichier DDI 3.3, `MATCH (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)` trouve les catégories. Pourquoi ne pas écrire `(cl:CodeList)-[:HAS_CATEGORY]->(cat)` ?"
    **A.** `HAS_CATEGORY` n'existe que dans les fichiers Codebook.

    **B.** En DDI 3.2 et 3.3, chaque code a un identifiant : c'est donc un nœud. La relation
    `HAS_CATEGORY` part du code, un pas sous la liste de codes.

    **C.** Le motif court suffit ; le long ne fait que trier le résultat.

    **D.** Neo4j ne sait pas apparier deux relations dans un même motif.

    ??? success "Réponse"
        **B.** Le raccourci ne trouve rien quand les codes ont un identifiant. `*0..1` couvre
        aussi un code sans identifiant, comme en DDI 3.1, où la relation part de la liste.
        C est donc faux : le motif court rate la plupart des fichiers.

???+ question "Question 4 (O2) : Vous chargez `questions.xml`. Ses questions utilisent la liste de codes Yes or no, qui se trouve dans `common-codes.xml`. Que contient Neo4j pour cette liste avant que vous chargiez `common-codes.xml` ?"
    **A.** Rien : le chargement abandonne la référence.

    **B.** Le chargement échoue tant que `common-codes.xml` n'est pas chargé.

    **C.** Une copie de la liste de codes, sans catégories.

    **D.** Un nœud provisoire : un nœud étiqueté `Unresolved` avec `unresolved_reason` à
    `not_in_file`, au bout de la relation `USES_CODELIST`.

    ??? success "Réponse"
        **D.** La relation est gardée et aboutit à un nœud provisoire. Charger `common-codes.xml`
        plus tard le remplit sur place : la relation n'a pas à être réécrite. A est ce
        qu'on attendrait d'un lecteur strict, mais ddigraph garde la référence.

???+ question "Question 5 (O3) : Vous avez supprimé une variable d'un fichier et l'avez rechargé avec un `ddigraph load` simple (sans `--store` ni `--replace`). Que devient la variable dans Neo4j ?"
    **A.** Elle reste. Un chargement simple ajoute et met à jour, mais ne retire jamais rien.

    **B.** Elle disparaît, puisque le fichier ne la contient plus.

    **C.** Elle devient un nœud provisoire.

    **D.** Le chargement refuse le fichier.

    ??? success "Réponse"
        **A.** Seuls `--replace`, qui purge d'abord, et un chargement par le dépôt, qui
        envoie le delta, retirent ce que le fichier a perdu. Le delta du dépôt la retire
        aussi en une petite écriture, sans tout recharger.

???+ question "Question 6 (O3) : `ddigraph repair DATASET --dry-run` annonce `3 buckets differed`. Que compare-t-il ?"
    **A.** Le fichier sur disque avec Neo4j, élément par élément.

    **B.** Les empreintes de 4 096 seaux de clés, dans Neo4j et dans le HEAD du
    dépôt. Seuls les seaux qui diffèrent sont lus.

    **C.** Le nombre de nœuds du jeu de données avec celui du dépôt.

    **D.** Deux générations du dépôt, comme le fait `store diff`.

    ??? success "Réponse"
        **B.** La réparation lit le dépôt, pas le fichier. Elle calcule les empreintes des
        mêmes seaux des deux côtés, et ne lit donc que les quelques-uns qui
        diffèrent. D décrit `store diff`, qui ne regarde jamais Neo4j.

???+ question "Question 7 (O4) : Pourquoi un import en masse sur Community Edition passe-t-il par une bascule bleu/vert ?"
    **A.** `neo4j-admin` n'écrit que des fichiers CSV.

    **B.** Community Edition sert une seule base utilisateur à la fois, et l'import ne peut
    pas écrire dans la base qui sert. On importe donc une nouvelle base à côté, puis on
    bascule avec un redémarrage.

    **C.** L'import a besoin de deux copies qui se vérifient l'une l'autre.

    **D.** Le bleu/vert ne sert que sur Aura.

    ??? success "Réponse"
        **B.** On importe la verte pendant que la bleue sert, on fait de la verte la base par
        défaut, puis on redémarre. La bleue reste sur disque pour un retour en arrière. D est
        à l'envers : Aura ne donne pas du tout accès à `neo4j-admin`.

???+ question "Question 8 (O5) : Votre dossier contient le fichier `.env` d'Aura, mais `ddigraph load` se connecte toujours à `bolt://localhost:7687`. Quelle est la cause probable ?"
    **A.** ddigraph ne sait pas lire les noms de variables d'Aura.

    **B.** Aura exige `--encrypted`.

    **C.** `DDIGRAPH_NEO4J_URI` est toujours définie dans votre terminal, et l'emporte sur le
    fichier `.env`.

    **D.** Le fichier `.env` doit se trouver dans votre dossier personnel.

    ??? success "Réponse"
        **C.** ddigraph lit `NEO4J_URI` et les autres noms sans préfixe, mais une variable
        `DDIGRAPH_` l'emporte. Retirez-la. B est faux : le schéma `neo4j+s://` active déjà
        TLS.

---

## Vérifiez vos acquis

- [ ] Je sais lancer `ddigraph bootstrap`, lister la contrainte et les index qu'il crée, et dire à quoi sert chacun. (O1)
- [ ] Je sais écrire des recettes Cypher d'une question à ses variables et à ses concepts, d'un point d'entrée jusqu'aux catégories d'une liste de codes, et vers les nœuds provisoires d'un jeu de données. (O2)
- [ ] Je sais charger par le dépôt pour qu'un rechargement n'envoie que le delta, et ramener Neo4j au HEAD avec `ddigraph repair`. (O3)
- [ ] Je sais exporter un fichier pour `neo4j-admin` et expliquer les étapes bleu/vert d'un import en masse. (O4)
- [ ] Je sais pointer ddigraph vers Aura Free avec son fichier `.env`, et nommer les limites qui comptent. (O5)

---

Suivant : [Module 18 : NetworkX](module-18-networkx.md)
