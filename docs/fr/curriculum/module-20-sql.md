---
description: >-
  Module 20 du cours ddigraph : garder le graphe DDI dans des tables SQL avec la lentille SQL,
  sur DuckDB et PostgreSQL, l'interroger à la main et avec ddigraph.query, le joindre à vos
  propres tables, et l'apparier en SQL/PGQ avec duckpgq.
---

# Module 20 : SQL avec DuckDB et PostgreSQL

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Écrire un fichier DDI dans DuckDB, au sein de votre propre processus Python,
      avec `SQLLens(duckdb.connect())`, et dire ce que contient chacune des six tables
      `ddigraph_*`.
    - **O2.** Interroger les tables avec `lens.fetch` et des paramètres `$1`, et lancer une
      requête `ddigraph.query` avec `run`, en lisant avec `to_sql` le SQL qu'elle envoie.
    - **O3.** Joindre des métadonnées DDI à une table qui vous appartient.
    - **O4.** Faire de même sur PostgreSQL 18, sous votre propre identifiant de jeu de
      données, et purger ce que vous avez écrit.
    - **O5.** Apparier le graphe en SQL/PGQ avec duckpgq : installer et charger l'extension,
      créer le graphe de propriétés, et lire la requête qu'écrit `to_pgq`.

**Prérequis :** [Module 10](module-10-one-query-many-engines.md)

**Durée :** 50 min en autonomie / 65 min avec instructeur.

**Besoins :** Aucun serveur pour DuckDB. PostgreSQL 18 pour la section 5 (le [module 2](module-02-setup.md) le démarre dans Docker). La section 6 demande l'extension duckpgq de DuckDB, que DuckDB télécharge une fois. Les extras `duckdb` et `postgres`.

**Nouveau dans ce module :** `ddigraph.lens.sql.SQLLens`, `ddigraph.lens.sql.TABLES`,
`lens.fetch`, `lens.purge`, `lens.dialect`, `ddigraph.query.to_sql`,
`ddigraph.query.to_pgq`, `lens.property_graph`, `GRAPH_TABLE`

---

## 1. Le graphe en six tables SQL

La **lentille SQL** garde le graphe dans des tables ordinaires. Le même code fonctionne sur
deux bases :

- **DuckDB** tourne dans votre processus Python, comme une bibliothèque. Il se passe de
  serveur, et `duckdb.connect()` sans nom de fichier garde la base en mémoire.
- **PostgreSQL** est un serveur, la demeure habituelle des données d'un organisme.

Utilisez la lentille quand vos autres données sont déjà en SQL, ou quand vous voulez y
joindre des métadonnées DDI. Ce module utilise l'enquête d'exemple du cours, une Enquête sur
la population active du troisième trimestre de 2025. Donnez à la lentille une connexion ;
elle crée ses tables la première fois :

<!-- runnable -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import TABLES, SQLLens

connection = duckdb.connect()  # une base en mémoire
lens = SQLLens(connection)
result = lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
    dataset_id="m20-codebook",
)
print(result.nodes, "nodes,", result.relationships, "relationships")

for table in TABLES:
    (count,) = connection.execute(f"SELECT count(*) FROM {table}").fetchone()
    print(f"{table}: {count}")
```

Résultat attendu :

<!-- output -->

```text
80 nodes, 48 relationships
ddigraph_nodes: 80
ddigraph_labels: 158
ddigraph_properties: 257
ddigraph_relationships: 48
ddigraph_relationship_properties: 0
ddigraph_memberships: 79
```

`ir.parse` lit le fichier comme un flux de nœuds et de relations (module 4), et
`lens.write` le range sous l'identifiant de jeu de données que vous donnez. `TABLES` nomme
les six tables, dans l'ordre où la lentille les crée. Chaque nom commence par `ddigraph_` :

| Table | Une ligne par | Ce qu'elle contient |
| --- | --- | --- |
| `ddigraph_nodes` | nœud | `key`, `identity`, et `unresolved_reason` sur un nœud provisoire |
| `ddigraph_labels` | nœud, variante et type | `key`, `flavor`, `type_label` |
| `ddigraph_properties` | nœud et propriété | `key`, `name`, et la valeur dans la colonne de son type |
| `ddigraph_relationships` | relation | `start_key`, `type`, `end_key`, `ordinal`, `resolution` |
| `ddigraph_relationship_properties` | relation et propriété | l'identité de la relation, `name`, et la valeur |
| `ddigraph_memberships` | nœud et jeu de données | `dataset`, `key`, `source`, `flavor`, `line` |

Il y a 158 lignes d'étiquettes pour 80 nœuds. La section 2 montre pourquoi. La page
[PostgreSQL et DuckDB](../backends/postgresql.md#les-tables) détaille chaque colonne.

## 2. Interroger les tables : lens.fetch et les paramètres

`lens.fetch(sql, parameters)` exécute une instruction dans sa propre transaction, et renvoie
ses lignes sous forme de tuples. Écrivez chaque valeur transmise `$1`, `$2`, etc., et donnez
les valeurs dans une liste. Ne collez jamais vous-même une valeur dans le texte SQL : un
**paramètre** empêche une apostrophe de la valeur de casser l'instruction, et fonctionne de
la même façon sur les deux bases.

Ce bloc suit une variable, HOURS, à travers deux tables :

<!-- runnable -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import SQLLens

lens = SQLLens(duckdb.connect())
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
    dataset_id="m20-codebook",
)

VARIABLE = "(SELECT key FROM ddigraph_properties WHERE name = 'name' AND string_value = $1)"
for row in lens.fetch(
    f"SELECT name, string_value, language FROM ddigraph_properties WHERE key = {VARIABLE} ORDER BY name",
    ["HOURS"],
):
    print(*row)
for row in lens.fetch(
    f"SELECT flavor, type_label FROM ddigraph_labels WHERE key = {VARIABLE} ORDER BY flavor",
    ["HOURS"],
):
    print(*row)
```

Résultat attendu :

<!-- output -->

```text
dataset_id m20-codebook None
ddi_id V7 None
label Usual weekly hours in the main job None
name HOURS None
question_text How many hours a week do you usually work in your main job? None
codebook Variable
lifecycle Variable
lifecycle4 Variable
```

Deux choses à remarquer :

- **Une ligne par propriété.** Chaque valeur se trouve dans la colonne de son type :
  `string_value`, `integer_value`, `float_value`, `boolean_value`, ou `list_value` pour une
  liste, en texte JSON. Une propriété textuelle garde sa langue dans `language`.
- **Une ligne d'étiquette par variante.** L'étiquette `Variable` existe dans trois variantes
  de DDI : le nœud a donc une ligne pour chacune. D'où plus de lignes d'étiquettes que de
  nœuds. Pour joindre les étiquettes, passez par `ddigraph_memberships`, sur la clé *et* la
  variante. Chaque appartenance trouve alors la seule étiquette que lit son jeu de données.

Voici une requête complète dans ce style : chaque variable de l'enquête avec son concept.
Les onglets montrent la même question sur Neo4j, en Cypher, pour comparer. Choisissez un
onglet : le site s'en souvient pour tous les blocs de code.

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings
    from ddigraph.lens.neo4j import Neo4jLens

    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook", replace=True)

    CONCEPTS = """
    MATCH (v:Variable {dataset_id: 'm20-codebook'})-[:USES_CONCEPT]->(c:Concept)
    RETURN v.name AS variable, c.label AS concept
    ORDER BY variable
    """

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(CONCEPTS)
        Neo4jLens(driver).purge("m20-codebook")  # nettoyage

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

    Un seul motif fait le travail de quatre jointures : la relation `USES_CONCEPT` et ses
    deux extrémités, avec leur nom et leur libellé comme propriétés.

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
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
            dataset_id="m20-codebook",
        )
        rows = lens.fetch(CONCEPTS, ["m20-codebook"])
        lens.purge("m20-codebook")  # nettoyage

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

    Le même SQL que pour DuckDB. La section 5 explique la connexion.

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
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
        dataset_id="m20-codebook",
    )
    for row in lens.fetch(CONCEPTS, ["m20-codebook"]):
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

    Lisez-la jointure par jointure : l'appartenance choisit le jeu de données, l'étiquette
    garde les variables, la relation suit `USES_CONCEPT`, et chaque jointure de propriété
    apporte une valeur.

Trois variables partagent le concept « Demographic characteristics ». Dans un fichier
Codebook, chacune garde sa propre copie du concept : le graphe a donc trois nœuds de concept
avec ce libellé. La requête ne s'en soucie pas : elle compare le texte du libellé.

## 3. Écrire la requête une fois : ddigraph.query

Écrire ces jointures à la main demande du soin. Le [module 10](module-10-one-query-many-engines.md)
a présenté `ddigraph.query` : vous écrivez une fois, en Python, une petite requête de graphe,
et `run` la traduit en SQL, en Cypher ou en SPARQL selon le moteur que vous lui donnez. Sur
la lentille SQL, il écrit du SQL. `to_sql(query, dialect)` vous montre ce SQL, avec ses
paramètres.

Cette requête demande quelles variables décrivent la personne : celles dont le concept est
« Demographic characteristics ».

<!-- runnable -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import SQLLens
from ddigraph.query import Query, asc, compare, edge, node, prop, run, to_sql

lens = SQLLens(duckdb.connect())
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
    dataset_id="m20-codebook",
)

query = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    where=compare(prop("c", "label"), "==", "Demographic characteristics"),
    returns=[prop("v", "name"), prop("v", "label")],
    order_by=[asc(prop("v", "name"))],
    dataset_id="m20-codebook",
)
for row in run(query, lens):
    print(row)

sql, parameters = to_sql(query, "duckdb")
print(parameters)
print(sql)
```

Résultat attendu :

<!-- output -->

```text
(Text(value='AGE', lang=None), Text(value='Age in completed years', lang=None))
(Text(value='AGEGRP', lang=None), Text(value='Age group', lang=None))
(Text(value='SEX', lang=None), Text(value='Sex of the person', lang=None))
['2d577bd9243ecad89f7c9db5b4dadfeb', 'm20-codebook', 'Demographic characteristics']
WITH RECURSIVE v0 (key) AS MATERIALIZED (
  SELECT key FROM ddigraph_nodes
  WHERE key IN (SELECT key FROM ddigraph_labels WHERE type_label = 'Variable')
    AND key IN (SELECT key FROM ddigraph_memberships WHERE dataset = $2
      UNION ALL SELECT CAST($1 AS TEXT))
),
v1 (key) AS MATERIALIZED (
  SELECT key FROM ddigraph_nodes
  WHERE key IN (SELECT key FROM ddigraph_labels WHERE type_label = 'Concept')
    AND key IN (SELECT key FROM ddigraph_memberships WHERE dataset = $2
      UNION ALL SELECT CAST($1 AS TEXT))
)
SELECT c0, c1, c2, c3
FROM (
SELECT p0.string_value AS c0, p0.language AS c1, p1.string_value AS c2, p1.language AS c3
FROM (
  SELECT n0.key AS n0, n1.key AS n1
  FROM v0 AS n0, v1 AS n1, ddigraph_relationships AS e0
  WHERE e0.start_key = n0.key AND e0.type = 'USES_CONCEPT' AND e0.end_key = n1.key
) AS m
LEFT JOIN ddigraph_properties AS p0
  ON p0.key = m.n0 AND p0.name = 'name'
LEFT JOIN ddigraph_properties AS p1
  ON p1.key = m.n0 AND p1.name = 'label'
LEFT JOIN ddigraph_properties AS p2
  ON p2.key = m.n1 AND p2.name = 'label'
WHERE (p2.string_value = $3)
) AS r
ORDER BY c0 ASC NULLS LAST, coalesce(lower(c1), '') ASC, coalesce(c1, '') ASC
```

Lisez les parties :

- **Les lignes.** Un `name` et un `label` sont des propriétés *textuelles* : `run` donne
  chacun sous forme de `Text`, avec sa valeur et sa langue.
- **Les paramètres.** Chaque littéral est un paramètre. `$3` vaut `'Demographic
  characteristics'`. `$2` est l'identifiant du jeu de données, et `$1` la clé de son nœud
  Dataset, que `dataset_id=` laisse aussi passer.
- **Les CTE.** Chaque motif de nœud avec une étiquette est une petite requête à part, `v0`
  et `v1`, marquée `MATERIALIZED`. La base choisit donc d'abord les nœuds de chaque motif,
  puis les joint.
- **Les jointures.** La relation est une ligne de `ddigraph_relationships`, et chaque
  propriété est un `LEFT JOIN` : une valeur absente donne `NULL`, pas une ligne perdue.

`run(query, target)` donne les mêmes lignes sur Neo4j, PostgreSQL ou la lentille en
mémoire : `ddigraph.query` le vérifie sur chaque moteur. Sur PostgreSQL,
`to_sql(query, "postgres")` ajoute `COLLATE "C"` à chaque comparaison de chaînes, pour que
le texte se trie par point de code, comme en Python.

## 4. Joindre les métadonnées DDI à votre propre table

Les tables de la lentille sont des tables ordinaires. Vous pouvez donc les joindre aux
vôtres, dans la même base. Disons que vous tenez une table du nombre de répondants, sur les
10 412 de l'enquête, qui ont répondu à chaque question. Un rapport qui signale les variables
de moins de 10 000 réponses a besoin des deux, et l'univers de la variable dit pourquoi un
nombre est bas :

<!-- runnable -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import SQLLens

connection = duckdb.connect()
lens = SQLLens(connection)
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
    dataset_id="m20-codebook",
)

# Votre propre table : combien de répondants ont répondu à chaque question
connection.execute("CREATE TABLE answered (variable VARCHAR, responses INTEGER)")
connection.execute(
    "INSERT INTO answered VALUES ('SEX', 10412), ('AGE', 10412), ('REGION', 10412),"
    " ('EDUC', 9891), ('HOURS', 6024)"
)

REPORT = """
SELECT name.string_value, a.responses, coalesce(universe.string_value, 'all respondents')
FROM ddigraph_memberships AS m
JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
JOIN ddigraph_properties AS name ON name.key = m.key AND name.name = 'name'
JOIN answered AS a ON a.variable = name.string_value
LEFT JOIN ddigraph_relationships AS r ON r.start_key = m.key AND r.type = 'IN_UNIVERSE'
LEFT JOIN ddigraph_properties AS universe ON universe.key = r.end_key AND universe.name = 'label'
WHERE m.dataset = $1 AND l.type_label = 'Variable' AND a.responses < $2
ORDER BY a.responses
"""
for row in lens.fetch(REPORT, ["m20-codebook", 10000]):
    print(*row, sep=" | ")
```

Résultat attendu :

<!-- output -->

```text
HOURS | 6024 | Employed persons aged 15 and over
EDUC | 9891 | all respondents
```

La clé de jointure est le `name` de la variable, le nom que vos fichiers de données donnent
à la colonne. `$2` est un nombre, et le paramètre garde son type.

Le rapport se lit de deux façons. HOURS a peu de réponses, et c'est voulu : son univers est
celui des personnes en emploi, les seules à qui on pose la question. EDUC est posée à tout
le monde : ses 521 réponses manquantes sont donc une vraie non-réponse, à examiner. AGEGRP
et ILOSTAT ne sont pas dans votre table : elles sont dérivées, et personne n'y répond.

Une écriture ne touche jamais une table, une colonne ou une propriété que la lentille ne
gère pas. Votre propre table reste donc quand vous rechargez le fichier, tout comme une ligne
de propriété que vous ajoutez vous-même.

## 5. La même chose sur PostgreSQL

PostgreSQL accepte le même code, avec une connexion psycopg à la place de celle de DuckDB.
Le serveur que démarre le [module 2](module-02-setup.md) se trouve à
`postgresql://postgres:postgres@localhost:5432/postgres`. D'autres personnes peuvent
partager cette base avec leurs jeux de données. Ce bloc ne travaille donc que dans le sien,
`m20-codebook` : la requête s'y limite avec `dataset_id=`, et le bloc le purge à la fin :

<!-- runnable: postgres -->

```python
import psycopg

from ddigraph import ir
from ddigraph.lens.sql import SQLLens
from ddigraph.query import Query, asc, edge, node, prop, run

URI = "postgresql://postgres:postgres@localhost:5432/postgres"

query = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    returns=[prop("v", "name"), prop("c", "label")],
    order_by=[asc(prop("v", "name"))],
    dataset_id="m20-codebook",
)

with psycopg.connect(URI) as connection:
    lens = SQLLens(connection)
    print("dialect:", lens.dialect)
    result = lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
        dataset_id="m20-codebook",
    )
    print(result.nodes, "nodes,", result.relationships, "relationships")
    for name, concept in run(query, lens):
        print(name, "|", concept.value)
    print("purged:", lens.purge("m20-codebook"), "nodes")
    print(
        "left:",
        lens.fetch(
            "SELECT count(*) FROM ddigraph_memberships WHERE dataset = $1", ["m20-codebook"]
        ),
    )
```

Résultat attendu :

<!-- output -->

```text
dialect: postgres
80 nodes, 48 relationships
Text(value='AGE', lang=None) | Demographic characteristics
Text(value='AGEGRP', lang=None) | Demographic characteristics
Text(value='EDUC', lang=None) | Educational attainment
Text(value='HOURS', lang=None) | Working time
Text(value='ILOSTAT', lang=None) | Labour market status
Text(value='REGION', lang=None) | Place of residence
Text(value='SEX', lang=None) | Demographic characteristics
purged: 80 nodes
left: [(0,)]
```

À savoir :

- **Transactions.** La lentille exécute chaque écriture, lecture et purge dans sa propre
  transaction : la connexion peut être en mode autocommit ou non.
- **Purge.** `lens.purge(dataset)` retire un jeu de données, et renvoie le nombre de nœuds
  supprimés. Elle garde un nœud qu'un autre jeu de données contient aussi. Les nœuds d'un
  Codebook n'appartiennent qu'à lui : les 80 disparaissent.
- **Un seul rédacteur.** Lancez une seule écriture à la fois sur une base. Deux écritures
  simultanées peuvent échouer sur un nœud que les deux ajoutent.
- **Pas de caractère NUL.** Le texte PostgreSQL ne peut pas contenir le caractère U+0000 :
  psycopg refuse une valeur qui en contient un. DuckDB le garde.

La lentille SQL n'a ni commande `ddigraph load`, ni repère de dépôt, ni réparation. Ceux-ci
sont propres à Neo4j, pour l'instant ([module 17](module-17-neo4j-in-depth.md)).

## 6. SQL/PGQ avec duckpgq

**SQL/PGQ** est la partie graphe de la norme SQL. Elle ajoute une clause `GRAPH_TABLE` qui
apparie des motifs de nœuds et de relations, un peu comme Cypher, au sein d'une instruction
SQL. **duckpgq** est une extension de DuckDB qui l'apporte à DuckDB.

La lentille n'installe et ne charge jamais d'extension elle-même. Vous le faites une fois sur
la connexion : `INSTALL` télécharge l'extension la première fois, et `LOAD` l'active.
`lens.property_graph()` crée ensuite un **graphe de propriétés**, `ddigraph_graph`, sur les
tables de la lentille : chaque ligne de `ddigraph_nodes` est un sommet, et chaque ligne de
`ddigraph_relationships` une relation. Dès lors, `run` envoie du SQL/PGQ :

<!-- runnable: duckpgq -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import SQLLens
from ddigraph.query import Query, asc, edge, node, prop, run, to_pgq

connection = duckdb.connect()
connection.execute("INSTALL duckpgq FROM community")
connection.execute("LOAD duckpgq")

lens = SQLLens(connection)
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
    dataset_id="m20-codebook",
)
print("property graph:", lens.property_graph())

query = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    returns=[prop("v", "name"), prop("c", "label")],
    order_by=[asc(prop("v", "name"))],
)
for name, concept in run(query, lens):
    print(name, "|", concept.value)

text = to_pgq(query)
start = text.index("FROM GRAPH_TABLE")
print(text[start : text.index(") g", start) + 3])
```

Résultat attendu :

<!-- output -->

```text
property graph: True
Text(value='AGE', lang=None) | Demographic characteristics
Text(value='AGEGRP', lang=None) | Demographic characteristics
Text(value='EDUC', lang=None) | Educational attainment
Text(value='HOURS', lang=None) | Working time
Text(value='ILOSTAT', lang=None) | Labour market status
Text(value='REGION', lang=None) | Place of residence
Text(value='SEX', lang=None) | Demographic characteristics
FROM GRAPH_TABLE (ddigraph_graph
    MATCH (n0:ddigraph_node WHERE n0.key IN (SELECT key FROM v0))-[e0:ddigraph_relationship WHERE e0.type = 'USES_CONCEPT']->(n1:ddigraph_node WHERE n1.key IN (SELECT key FROM v1))
    COLUMNS (n0.key AS n0, n1.key AS n1)
  ) g
```

Les lignes sont les mêmes qu'en SQL ordinaire. Le bloc n'affiche que la partie
`GRAPH_TABLE` du texte : le motif `(n0)-[e0]->(n1)` se lit comme du Cypher. Trois parties
restent en SQL ordinaire :

- **Les étiquettes.** Une étiquette de type est une ligne de `ddigraph_labels`, pas une
  étiquette du graphe de propriétés. Chaque sommet est donc testé par un `WHERE`, sur les
  mêmes CTE que crée `to_sql`.
- **Les atteintes.** Les chemins de duckpgq ne savent pas limiter chaque pas à un type de
  relation : une atteinte (`hops=`) reste une requête SQL récursive.
- **Les littéraux.** duckpgq ignore les paramètres d'une instruction qui contient un
  `GRAPH_TABLE`. `to_pgq` écrit donc chaque littéral dans le texte, échappé, et ne renvoie
  aucun paramètre.

Vous pouvez aussi écrire votre propre `GRAPH_TABLE`. Celui-ci pose une question à la version
DDI-Lifecycle de l'enquête : combien de questions et de variables utilisent chaque liste de
codes ?

<!-- runnable: duckpgq -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import SQLLens

connection = duckdb.connect()
connection.execute("INSTALL duckpgq FROM community")
connection.execute("LOAD duckpgq")

lens = SQLLens(connection)
lens.write(
    ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m20-survey"),
    dataset_id="m20-survey",
)
lens.property_graph()

REUSE = """
SELECT label.string_value AS code_list, count(*) AS users
FROM GRAPH_TABLE (ddigraph_graph
  MATCH (a:ddigraph_node)-[e:ddigraph_relationship WHERE e.type = 'USES_CODELIST']->(l:ddigraph_node)
  COLUMNS (l.key AS l)
) g
JOIN ddigraph_properties AS label ON label.key = g.l AND label.name = 'label'
GROUP BY code_list
ORDER BY users DESC, code_list
"""
for row in connection.execute(REUSE).fetchall():
    print(*row)
```

Résultat attendu :

<!-- output -->

```text
Yes or no 3
Highest level of education 2
Region 2
Sex 2
Age group 1
Labour force status (ILO) 1
```

`COLUMNS` dit ce que renvoie chaque correspondance, et le reste est du SQL ordinaire : une
jointure pour le libellé de la liste de codes, puis `GROUP BY`. La réponse montre comment
DDI-Lifecycle réutilise une liste de codes. « Yes or no » sert trois questions, WORK, LOOK
et AVAIL. Les listes du sexe, de la région et du niveau d'études servent chacune leur question et
leur variable. Celles du groupe d'âge et de la situation d'activité ne servent qu'une
variable dérivée, qu'aucune question ne pose.

L'extra `duckdb` maintient DuckDB sous la version 2, car duckpgq n'a pas encore de version
pour DuckDB 2. Si `INSTALL` ne peut pas joindre Internet, il échoue ; le reste du module
fonctionne sans duckpgq.

---

## Exercices

!!! example "Mise en situation"
    Votre bureau de statistique garde les données de son Enquête sur la population active
    dans PostgreSQL, et ses analystes utilisent DuckDB sur leurs portables. Ils veulent les
    métadonnées DDI à côté des données, en SQL.

**Exercice 1 (O1).** Écrivez `tests/fixtures/lfs_cdi.xml`, l'enquête en DDI-CDI, dans
DuckDB en mémoire, sous le jeu de données `m20-cdi`. Affichez le nombre de lignes de chacune
des six tables.

Résultat attendu :

```text
ddigraph_nodes: 91
...
ddigraph_memberships: 90
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import TABLES, SQLLens

    connection = duckdb.connect()
    lens = SQLLens(connection)
    lens.write(ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="m20-cdi"), dataset_id="m20-cdi")
    for table in TABLES:
        (count,) = connection.execute(f"SELECT count(*) FROM {table}").fetchone()
        print(f"{table}: {count}")
    ```

    <!-- output -->

    ```text
    ddigraph_nodes: 91
    ddigraph_labels: 181
    ddigraph_properties: 493
    ddigraph_relationships: 92
    ddigraph_relationship_properties: 0
    ddigraph_memberships: 90
    ```

    91 nœuds, mais 90 appartenances : le nœud Dataset garde sa propre provenance et n'a pas
    d'appartenance. Plusieurs étiquettes CDI existent dans plus d'une variante : il y a donc
    plus de lignes d'étiquettes que de nœuds.

**Exercice 2 (O2).** Dans le fichier Codebook, listez dans l'ordre les catégories de la
variable dont vous passez le nom en `$1`, chacune avec son code. Lancez-la pour `AGEGRP`.

Résultat attendu :

```text
1 15-24
2 25-34
...
6 65 and over
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    lens = SQLLens(duckdb.connect())
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
        dataset_id="m20-codebook",
    )

    CATEGORIES = """
    SELECT code.string_value, category.string_value
    FROM ddigraph_properties AS variable
    JOIN ddigraph_relationships AS r ON r.start_key = variable.key AND r.type = 'USES_CATEGORY'
    JOIN ddigraph_properties AS code ON code.key = r.end_key AND code.name = 'code'
    JOIN ddigraph_properties AS category ON category.key = r.end_key AND category.name = 'label'
    WHERE variable.name = 'name' AND variable.string_value = $1
    ORDER BY r.ordinal
    """
    for code, label in lens.fetch(CATEGORIES, ["AGEGRP"]):
        print(code, label)
    ```

    <!-- output -->

    ```text
    1 15-24
    2 25-34
    3 35-44
    4 45-54
    5 55-64
    6 65 and over
    ```

    `USES_CATEGORY` est une relation ordonnée : son `ordinal` donne l'ordre des catégories.
    Une catégorie Codebook garde son code dans la propriété `code` : une jointure de plus
    l'apporte. Le nom est un paramètre : la même requête sert pour n'importe quelle
    variable. Essayez `ILOSTAT`.

**Exercice 3 (O3).** Créez votre propre table `stewards(concept, steward)`. L'équipe
Démographie s'occupe de « Demographic characteristics », l'équipe Éducation de
« Educational attainment », et l'équipe Travail de « Labour market status » et de « Working
time ». Affichez le nom de chaque variable, son concept, et le responsable du concept, ou
`nobody`.

Résultat attendu :

```text
AGE | Demographic characteristics | Demography team
...
REGION | Place of residence | nobody
...
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    connection = duckdb.connect()
    lens = SQLLens(connection)
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m20-codebook"),
        dataset_id="m20-codebook",
    )

    connection.execute("CREATE TABLE stewards (concept VARCHAR, steward VARCHAR)")
    connection.execute(
        "INSERT INTO stewards VALUES ('Demographic characteristics', 'Demography team'),"
        " ('Educational attainment', 'Education team'),"
        " ('Labour market status', 'Labour team'), ('Working time', 'Labour team')"
    )

    OWNERS = """
    SELECT variable.string_value, concept.string_value, coalesce(s.steward, 'nobody')
    FROM ddigraph_relationships AS r
    JOIN ddigraph_properties AS variable ON variable.key = r.start_key AND variable.name = 'name'
    JOIN ddigraph_properties AS concept ON concept.key = r.end_key AND concept.name = 'label'
    LEFT JOIN stewards AS s ON s.concept = concept.string_value
    WHERE r.type = 'USES_CONCEPT'
    ORDER BY 1
    """
    for row in lens.fetch(OWNERS):
        print(*row, sep=" | ")
    ```

    <!-- output -->

    ```text
    AGE | Demographic characteristics | Demography team
    AGEGRP | Demographic characteristics | Demography team
    EDUC | Educational attainment | Education team
    HOURS | Working time | Labour team
    ILOSTAT | Labour market status | Labour team
    REGION | Place of residence | nobody
    SEX | Demographic characteristics | Demography team
    ```

    Le `LEFT JOIN` garde REGION, dont le concept n'a pas encore de responsable, et
    `coalesce` comble le vide. La jointure s'exécute dans la base : aucune donnée n'en sort.

**Exercice 4 (O4).** Sur PostgreSQL, écrivez `tests/fixtures/lfs_lifecycle.xml` sous le jeu
de données `m20-survey`. Comptez ses nœuds avec une requête `ddigraph.query` qui ne renvoie
que `count()`, purgez le jeu de données, et comptez de nouveau.

Résultat attendu :

```text
before: [(87,)]
after: [(0,)]
```

??? success "Réponse"
    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens
    from ddigraph.query import Query, count, node, run

    query = Query(match=[node("n")], returns=[count()], dataset_id="m20-survey")

    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.write(
            ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m20-survey"),
            dataset_id="m20-survey",
        )
        print("before:", run(query, lens))
        lens.purge("m20-survey")
        print("after:", run(query, lens))
    ```

    <!-- output -->

    ```text
    before: [(87,)]
    after: [(0,)]
    ```

    Un motif de nœud sans étiquette correspond à n'importe quel nœud, et `dataset_id=`
    garde les membres du jeu de données et son nœud Dataset : 87 en tout. Après la purge,
    il ne reste rien de `m20-survey` dans la base partagée.

**Exercice 5 (O5).** Avec duckpgq chargé, écrivez un appariement `GRAPH_TABLE` sur le
fichier DDI-L : de la question EDUC, le long de `USES_CODELIST` jusqu'à sa liste de codes,
le long de `CONTAINS` jusqu'à chaque code, puis le long de `HAS_CATEGORY` jusqu'à la
catégorie du code. Limitez le premier sommet aux éléments de question. Joignez
`ddigraph_properties` pour afficher le libellé de la liste de codes, la valeur de chaque
code et le libellé de sa catégorie, dans l'ordre des valeurs.

Résultat attendu :

```text
Highest level of education | 1 | Primary or less (ISCED 0-1)
...
Highest level of education | 5 | Tertiary (ISCED 5-8)
```

??? success "Réponse"
    <!-- runnable: duckpgq -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    connection = duckdb.connect()
    connection.execute("INSTALL duckpgq FROM community")
    connection.execute("LOAD duckpgq")
    lens = SQLLens(connection)
    lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m20-survey"),
        dataset_id="m20-survey",
    )
    lens.property_graph()

    PATH = """
    SELECT code_list.string_value, code.string_value, category.string_value
    FROM GRAPH_TABLE (ddigraph_graph
      MATCH (q:ddigraph_node WHERE q.key IN (SELECT key FROM ddigraph_labels WHERE type_label = 'QuestionItem'))
            -[u:ddigraph_relationship WHERE u.type = 'USES_CODELIST']->(l:ddigraph_node)
            -[s:ddigraph_relationship WHERE s.type = 'CONTAINS']->(k:ddigraph_node)
            -[h:ddigraph_relationship WHERE h.type = 'HAS_CATEGORY']->(c:ddigraph_node)
      COLUMNS (q.key AS q, l.key AS l, k.key AS k, c.key AS c)
    ) g
    JOIN ddigraph_properties AS question ON question.key = g.q AND question.name = 'name'
    JOIN ddigraph_properties AS code_list ON code_list.key = g.l AND code_list.name = 'label'
    JOIN ddigraph_properties AS code ON code.key = g.k AND code.name = 'value'
    JOIN ddigraph_properties AS category ON category.key = g.c AND category.name = 'label'
    WHERE question.string_value = 'EDUC'
    ORDER BY code.string_value
    """
    for row in connection.execute(PATH).fetchall():
        print(*row, sep=" | ")
    ```

    <!-- output -->

    ```text
    Highest level of education | 1 | Primary or less (ISCED 0-1)
    Highest level of education | 2 | Lower secondary (ISCED 2)
    Highest level of education | 3 | Upper secondary (ISCED 3)
    Highest level of education | 4 | Post-secondary non-tertiary (ISCED 4)
    Highest level of education | 5 | Tertiary (ISCED 5-8)
    ```

    Les trois relations forment un seul motif dans `MATCH`, comme en Cypher. Le type de
    chaque relation est une colonne de la relation : un `WHERE` entre les crochets le
    choisit. La variable EDUC utilise la même liste de codes que la question : sans le test
    `QuestionItem`, chaque ligne viendrait deux fois. En DDI-Lifecycle, chaque code a son
    propre identifiant : le chemin a donc besoin du pas `CONTAINS` entre la liste et ses
    catégories.

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi la lentille garde-t-elle une ligne par propriété dans `ddigraph_properties`, avec une colonne par type, plutôt qu'une colonne JSON par nœud ?"
    **A.** DuckDB ne sait pas stocker de JSON.

    **B.** Une colonne typée garde le type de chaque valeur sans rien à décoder, et SQL la
    compare, la trie et l'indexe selon ce type.

    **C.** Le JSON prendrait plus de place sur disque.

    **D.** C'est la seule disposition que PostgreSQL permet.

    ??? success "Réponse"
        **B.** Le JSON ne garderait pas tous les types : le `jsonb` de PostgreSQL stocke un
        nombre comme un décimal, et un nombre à virgule pourrait revenir comme un entier. A
        et D sont faux : les deux bases gèrent bien le JSON.

???+ question "Question 2 (O1) : Le fichier Codebook de l'enquête a 80 nœuds mais 158 lignes dans `ddigraph_labels`. Pourquoi ?"
    **A.** Certains nœuds ont été écrits deux fois.

    **B.** La table contient aussi les types des relations.

    **C.** Une étiquette que plusieurs variantes partagent, comme `Variable`, donne une ligne
    par variante. Joignez-la par une appartenance, sur la clé et la variante.

    **D.** Chaque nœud provisoire a deux étiquettes.

    ??? success "Réponse"
        **C.** Une jointure sur la seule clé donnerait chaque variable trois fois. Joindre
        `ddigraph_memberships` à `ddigraph_labels` sur `key` et `flavor` donne à chaque
        appartenance la seule étiquette que lit son jeu de données.

???+ question "Question 3 (O2) : Pourquoi passer une valeur à `lens.fetch` comme `$1`, avec une liste, plutôt que de la coller dans le texte SQL ?"
    **A.** Un paramètre empêche une apostrophe ou un autre caractère de la valeur de casser,
    ou de modifier, l'instruction, et le même texte fonctionne sur DuckDB et PostgreSQL.

    **B.** Les valeurs collées sont plus longues à taper.

    **C.** `lens.fetch` refuse tout SQL sans paramètre.

    **D.** Les paramètres ne servent que sur PostgreSQL.

    ??? success "Réponse"
        **A.** Une valeur comme `O'Brien` fermerait trop tôt une chaîne collée. Avec un
        paramètre, la base ne lit jamais la valeur comme du SQL. C est faux : la requête de
        l'exercice 3 n'a aucun paramètre.

???+ question "Question 4 (O3) : Vous ajoutez votre propre table `answered` à la base, puis rechargez le fichier DDI avec `lens.write`. Que devient `answered` ?"
    **A.** La lentille supprime toute table qui n'est pas à elle.

    **B.** Elle reste. Une écriture ne touche jamais une table, une colonne ou une propriété
    que la lentille ne gère pas.

    **C.** La lentille ajoute ses lignes à `ddigraph_properties`.

    **D.** Le rechargement échoue tant que vous ne la supprimez pas.

    ??? success "Réponse"
        **B.** La lentille n'écrit que dans ses six tables, et dans celles-ci, que ce que la
        spécification de correspondance gère. Vos propres lignes de propriétés et vos
        colonnes restent aussi.

???+ question "Question 5 (O4) : Plusieurs personnes utilisent la même base PostgreSQL. Quelle habitude empêche votre travail de toucher le leur ?"
    **A.** Supprimer les tables `ddigraph_*` avant chaque écriture.

    **B.** Utiliser un identifiant de jeu de données à vous, limiter les requêtes avec
    `dataset_id=`, et le purger avec `lens.purge` quand vous avez fini.

    **C.** Lancer chaque écriture deux fois.

    **D.** Utiliser le SQL de DuckDB sur PostgreSQL.

    ??? success "Réponse"
        **B.** Les tables sont partagées, mais chaque ligne appartient à un jeu de données.
        Une purge ne retire que ce qu'aucun autre jeu de données ne contient. A effacerait les
        données de tout le monde.

???+ question "Question 6 (O5) : `lens.property_graph()` renvoie `False` sur une connexion DuckDB. Quelle est la cause probable ?"
    **A.** Le fichier n'a pas de relations.

    **B.** Le graphe de propriétés ne fonctionne que sur PostgreSQL.

    **C.** La lentille installe duckpgq elle-même, et le téléchargement a échoué.

    **D.** duckpgq n'est pas chargé sur cette connexion. La lentille n'installe ni ne charge
    jamais d'extension : lancez d'abord `INSTALL duckpgq FROM community` et `LOAD duckpgq`.

    ??? success "Réponse"
        **D.** Sans duckpgq, `property_graph()` renvoie `False` et `run` revient au SQL
        ordinaire, avec les mêmes lignes. B est à l'envers : PostgreSQL n'a pas duckpgq, et
        y renvoie donc toujours `False`.

---

## Vérifiez vos acquis

- [ ] Je sais écrire un fichier DDI dans DuckDB avec `SQLLens(duckdb.connect())`, et dire ce que contient chacune des six tables `ddigraph_*`. (O1)
- [ ] Je sais interroger les tables avec `lens.fetch` et des paramètres `$1`, et lancer une requête `ddigraph.query` avec `run`, en lisant son SQL avec `to_sql`. (O2)
- [ ] Je sais joindre des métadonnées DDI à une table qui m'appartient. (O3)
- [ ] Je sais faire de même sur PostgreSQL 18, sous mon propre identifiant de jeu de données, et purger ce que j'ai écrit. (O4)
- [ ] Je sais apparier le graphe en SQL/PGQ avec duckpgq, et lire la requête qu'écrit `to_pgq`. (O5)

---

Suivant : [Module 21 : RDF et SPARQL avec Oxigraph](module-21-rdf-sparql.md)
