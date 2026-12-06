---
description: >-
  Module 10 du cours ddigraph : écrire une requête typée avec
  ddigraph.query, l'exécuter en mémoire, dans Neo4j, PostgreSQL, DuckDB et
  Oxigraph avec les mêmes lignes, lire le SQL, le SPARQL et le Cypher
  qu'elle devient, et apprendre les règles que suit chaque moteur.
---

# Module 10 : Une requête, plusieurs moteurs

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Écrire une requête typée avec `ddigraph.query` (`Query`, `node`, `edge`, `prop`, `compare`, `asc`), et lire l'erreur que donne un mauvais nom.
    - **O2.** Exécuter la même requête sur `MemoryLens` (`evaluate` ou `run`), sur DuckDB via `SQLLens(duckdb.connect())` et sur `OxigraphLens`, et vérifier que les lignes sont identiques.
    - **O3.** Afficher le texte que chaque moteur exécute avec `to_sql`, `to_sparql` et `to_cypher`, et trouver les paramètres de la requête.
    - **O4.** Appliquer les règles que partagent tous les moteurs : les lignes forment un multiensemble, une valeur manquante est inconnue, une limite demande un ordre ; et dire quelles lentilles ne sont pas des cibles de requête.

**Prérequis :** [Module 9](module-09-code-lists-skos-xkos.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur pour les onglets Memory, DuckDB et Oxigraph, qui demandent les extras `duckdb` et `oxigraph` (`pip install "ddigraph[duckdb,oxigraph]"`). Les onglets Neo4j et PostgreSQL de la section 4 utilisent les serveurs démarrés au module 2.

**Nouveau dans ce module :** `ddigraph.query`, `Query`, `node`, `edge`, `prop`, `compare`, `asc`, `count`, `missing`, `not_`, `or_`, `evaluate`, `run`, `to_sql`, `to_sparql`, `to_cypher`, `SQLLens`, `OxigraphLens`, `Neo4jLens`

---

## 1. Pourquoi une seule requête ?

Vous connaissez maintenant trois façons de poser une question à un
graphe : Python sur le flux (module 5), Cypher dans Neo4j (module 7), et
SPARQL sur le RDF (modules 8 et 9). Chaque moteur a son propre langage.
Pire, deux requêtes qui se ressemblent peuvent donner des réponses
différentes. Cypher et SPARQL ne comptent pas les lignes de la même façon,
et ne traitent pas une valeur manquante de la même façon.

`ddigraph.query` règle ce problème. Vous écrivez une requête **une seule
fois**, en Python, sous forme de simple structure de données. ddigraph la
traduit dans le langage de chaque moteur :

| Moteur | Lentille | Langage |
| --- | --- | --- |
| En mémoire | `MemoryLens` | Python, l'évaluateur de référence |
| DuckDB, PostgreSQL | `SQLLens` | SQL |
| Oxigraph, rdflib | `OxigraphLens`, `RDFLens` | SPARQL |
| Neo4j | `Neo4jLens`, ou un pilote `neo4j` | Cypher |

Une **lentille** est un backend qui stocke le graphe et le relit. Le
module 12 étudie les lentilles en détail. Chaque moteur du tableau donne
les mêmes lignes pour la même requête. ddigraph le vérifie sur des
centaines de requêtes générées avec `python -m ddigraph.conform query`.

La requête est petite à dessein. C'est une partie centrale de GQL, la
norme ISO des requêtes de graphe : motifs de nœuds et d'arêtes, filtres,
retours, ordre et limite. La [page des requêtes](../user-guide/queries.md)
en est la référence complète.

## 2. Une première requête

Une requête a trois parties principales :

- `match` : les motifs. `node("v", "Variable")` lie la variable `v` à
  chaque nœud de type `Variable`. `edge("v", "USES_CONCEPT", "c")` joint
  deux variables liées par une relation, dans le sens qu'a le graphe.
- `returns` : ce que contient chaque ligne. `prop("v", "name")` est une
  propriété.
- `order_by` : comment trier les lignes. `asc(...)` trie dans l'ordre
  croissant, `desc(...)` dans l'ordre décroissant.

Cette requête demande quel concept emploie chaque variable de l'enquête
d'exemple. Elle lit le fichier Codebook de l'enquête,
`tests/fixtures/lfs_codebook.xml`, et tourne sur une `MemoryLens`, la
lentille en mémoire qui ne demande aucun extra :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, asc, edge, evaluate, node, prop

lens = MemoryLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
)

query = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    returns=[prop("v", "name"), prop("c", "label")],
    order_by=[asc(prop("v", "name"))],
)
for row in evaluate(query, lens):
    print(row)
```

Résultat attendu :

<!-- output -->

```text
(Text(value='AGE', lang=None), Text(value='Demographic characteristics', lang=None))
(Text(value='AGEGRP', lang=None), Text(value='Demographic characteristics', lang=None))
(Text(value='EDUC', lang=None), Text(value='Educational attainment', lang=None))
(Text(value='HOURS', lang=None), Text(value='Working time', lang=None))
(Text(value='ILOSTAT', lang=None), Text(value='Labour market status', lang=None))
(Text(value='REGION', lang=None), Text(value='Place of residence', lang=None))
(Text(value='SEX', lang=None), Text(value='Demographic characteristics', lang=None))
```

Chaque ligne est un tuple de valeurs simples. `name` et `label` sont des
propriétés **texte** : chacune revient sous forme de `Text`, qui garde sa
langue (ici, aucune : le fichier Codebook ne nomme pas de langue). Lisez la
chaîne elle-même avec `.value`. Une valeur manquante revient sous forme de `None`.

Trois variables ont un concept dont le libellé est « Demographic
characteristics » (caractéristiques démographiques). Le DDI-Codebook n'a
pas de réutilisation : chaque variable énonce son propre concept. Ce sont
donc trois nœuds `Concept` de même libellé, un pour chaque ligne.

`evaluate` est l'évaluateur de référence. Il exécute la requête en Python,
et ne marche que sur une `MemoryLens`. `run(query, target)` accepte
n'importe quel moteur du tableau, comme le montrent les sections
suivantes.

## 3. Typée : les erreurs échouent tôt

Une requête est vérifiée **au moment où vous la construisez**, avant
qu'aucun moteur ne la voie. Une étiquette doit être un type du modèle, une
propriété doit appartenir à l'étiquette, et un littéral doit avoir le type
de la propriété. Un mauvais nom lève `ValueError`, avec le nom valide le
plus proche :

<!-- runnable -->

```python
from ddigraph.query import Query, compare, count, edge, node, prop

attempts = [
    lambda: Query(match=[node("v", "Variabel")], returns=[prop("v", "name")]),
    lambda: Query(match=[node("v", "Variable")], returns=[prop("v", "nmae")]),
    lambda: Query(
        match=[node("v", "Variable"), edge("v", "USES_CONCEPT", "c")], returns=[prop("v", "name")]
    ),
    lambda: Query(match=[node("v", "Variable")], returns=[prop("v", "name"), count()]),
    lambda: Query(
        match=[node("s", "Sequence")],
        returns=[prop("s", "label")],
        where=compare(prop("s", "construct_count"), ">", "1"),
    ),
]
for attempt in attempts:
    try:
        attempt()
    except ValueError as error:
        print(error)
```

Résultat attendu :

<!-- output -->

```text
Unknown label 'Variabel'; did you mean 'Variable'?
v:Variable has no property 'nmae'; did you mean 'name'?
Variable 'c' is not bound: bind it with a node pattern first
count(*) is returned alone
s.construct_count is an int property: compare it with an int, not '1'
```

Lisez attentivement la troisième et la quatrième erreur. Chaque variable
doit être liée par un motif `node(...)` avant qu'un `edge(...)` ne
l'emploie. Et `count()` doit être le seul terme renvoyé. Une faute de
frappe en Cypher ou en SPARQL donnerait plutôt un résultat vide, qui a
l'air d'une vraie réponse.

## 4. Les mêmes lignes sur chaque moteur

Lancez maintenant la même requête sur chaque moteur. Choisissez un backend
dans la boîte ci-dessous. Chaque onglet est un programme complet : il écrit
le fichier Codebook dans sa lentille, puis lance la requête avec
`run(query, lens)`. Chaque onglet affiche les sept mêmes lignes, car c'est
un seul graphe.

La requête fixe `dataset_id="m10-codebook"`, et chaque lentille écrit le
fichier sous cet identifiant. Un serveur comme Neo4j ou PostgreSQL peut
contenir d'autres jeux de données : `dataset_id` ne garde que les nœuds de
celui-ci. Les moteurs en mémoire n'en contiennent qu'un ici, mais la même
requête y tourne sans changement.

=== "Memory"

    L'évaluateur de référence, en Python. Sur une `MemoryLens`, `run` appelle `evaluate` :

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.memory import MemoryLens
    from ddigraph.query import Query, asc, edge, node, prop, run

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    lens = MemoryLens()
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m10-codebook"),
        dataset_id="m10-codebook",
    )
    for row in run(query, lens):
        print(row)
    ```

    <!-- output -->

    ```text
    (Text(value='AGE', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='AGEGRP', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='EDUC', lang=None), Text(value='Educational attainment', lang=None))
    (Text(value='HOURS', lang=None), Text(value='Working time', lang=None))
    (Text(value='ILOSTAT', lang=None), Text(value='Labour market status', lang=None))
    (Text(value='REGION', lang=None), Text(value='Place of residence', lang=None))
    (Text(value='SEX', lang=None), Text(value='Demographic characteristics', lang=None))
    ```

=== "Neo4j"

    Demande le serveur Neo4j et les variables `DDIGRAPH_NEO4J_*` définies au module 2. `run` écrit du Cypher 25 sur Neo4j 2025 ou plus récent, et du Cypher 5 avant. La lentille purge le jeu de données avant d'écrire, pour que l'onglet puisse tourner deux fois, et après, pour faire le ménage :

    <!-- runnable: neo4j -->

    ```python
    import os

    from neo4j import GraphDatabase

    from ddigraph import ir
    from ddigraph.lens.neo4j import Neo4jLens
    from ddigraph.query import Query, asc, edge, node, prop, run

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    auth = (os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"])
    with GraphDatabase.driver(os.environ["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
        lens = Neo4jLens(driver)
        lens.purge("m10-codebook")
        lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m10-codebook"),
            dataset_id="m10-codebook",
        )
        for row in run(query, lens):
            print(row)
        lens.purge("m10-codebook")
    ```

    <!-- output -->

    ```text
    (Text(value='AGE', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='AGEGRP', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='EDUC', lang=None), Text(value='Educational attainment', lang=None))
    (Text(value='HOURS', lang=None), Text(value='Working time', lang=None))
    (Text(value='ILOSTAT', lang=None), Text(value='Labour market status', lang=None))
    (Text(value='REGION', lang=None), Text(value='Place of residence', lang=None))
    (Text(value='SEX', lang=None), Text(value='Demographic characteristics', lang=None))
    ```

=== "PostgreSQL"

    Demande le serveur PostgreSQL du module 2 et l'extra `postgres`. La lentille SQL crée ses tables `ddigraph_` si elles n'existent pas, et purge le jeu de données avant et après :

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens
    from ddigraph.query import Query, asc, edge, node, prop, run

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    with psycopg.connect(
        "postgresql://postgres:postgres@localhost:5432/postgres", autocommit=True
    ) as connection:
        lens = SQLLens(connection)
        lens.purge("m10-codebook")
        lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m10-codebook"),
            dataset_id="m10-codebook",
        )
        for row in run(query, lens):
            print(row)
        lens.purge("m10-codebook")
    ```

    <!-- output -->

    ```text
    (Text(value='AGE', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='AGEGRP', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='EDUC', lang=None), Text(value='Educational attainment', lang=None))
    (Text(value='HOURS', lang=None), Text(value='Working time', lang=None))
    (Text(value='ILOSTAT', lang=None), Text(value='Labour market status', lang=None))
    (Text(value='REGION', lang=None), Text(value='Place of residence', lang=None))
    (Text(value='SEX', lang=None), Text(value='Demographic characteristics', lang=None))
    ```

=== "DuckDB"

    `SQLLens(duckdb.connect())` crée une base DuckDB en mémoire et ses tables :

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens
    from ddigraph.query import Query, asc, edge, node, prop, run

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    lens = SQLLens(duckdb.connect())
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m10-codebook"),
        dataset_id="m10-codebook",
    )
    for row in run(query, lens):
        print(row)
    ```

    <!-- output -->

    ```text
    (Text(value='AGE', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='AGEGRP', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='EDUC', lang=None), Text(value='Educational attainment', lang=None))
    (Text(value='HOURS', lang=None), Text(value='Working time', lang=None))
    (Text(value='ILOSTAT', lang=None), Text(value='Labour market status', lang=None))
    (Text(value='REGION', lang=None), Text(value='Place of residence', lang=None))
    (Text(value='SEX', lang=None), Text(value='Demographic characteristics', lang=None))
    ```

=== "Oxigraph"

    `OxigraphLens()` crée un dépôt Oxigraph en mémoire, une base RDF :

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.query import Query, asc, edge, node, prop, run

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    lens = OxigraphLens()
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m10-codebook"),
        dataset_id="m10-codebook",
    )
    for row in run(query, lens):
        print(row)
    ```

    <!-- output -->

    ```text
    (Text(value='AGE', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='AGEGRP', lang=None), Text(value='Demographic characteristics', lang=None))
    (Text(value='EDUC', lang=None), Text(value='Educational attainment', lang=None))
    (Text(value='HOURS', lang=None), Text(value='Working time', lang=None))
    (Text(value='ILOSTAT', lang=None), Text(value='Labour market status', lang=None))
    (Text(value='REGION', lang=None), Text(value='Place of residence', lang=None))
    (Text(value='SEX', lang=None), Text(value='Demographic characteristics', lang=None))
    ```

Cinq dépôts, quatre langages, une seule réponse. `run` voit quelle
lentille il reçoit et choisit le langage. Le constructeur de la lentille
est la seule ligne qui change d'un onglet à l'autre.

## 5. Ce que chaque moteur exécute

Vous voudrez peut-être voir, ou réutiliser, le texte qu'un moteur exécute.
Trois fonctions le donnent, sans serveur : `to_cypher`, `to_sql` et
`to_sparql`. Voici la requête de la section 4, telle que chaque moteur la
reçoit :

=== "Neo4j"

    `to_cypher` donne le texte et ses paramètres. Passez `"25"` pour du Cypher 25 :

    <!-- runnable -->

    ```python
    from ddigraph.query import Query, asc, edge, node, prop, to_cypher

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    text, parameters = to_cypher(query, "5")
    print(text)
    print(parameters)
    ```

    <!-- output -->

    ```text
    CYPHER 5
    MATCH (v:DDINode:Variable)
    WHERE (v.key = $dataset OR EXISTS { (v)-[:IN_DATASET]->(:DDINode {key: $dataset}) })
    MATCH (c:DDINode:Concept)
    WHERE (c.key = $dataset OR EXISTS { (c)-[:IN_DATASET]->(:DDINode {key: $dataset}) })
    MATCH (v)-[:USES_CONCEPT]->(c)
    RETURN v.name AS `v.name`, v.name_lang AS `v.name lang`, c.label AS `c.label`, c.label_lang AS `c.label lang`
    ORDER BY `v.name`, coalesce(toLower(`v.name lang`), ''), coalesce(`v.name lang`, '')
    {'dataset': '28abecfcd0f23d302bc97f27c1f9f01a'}
    ```

=== "PostgreSQL"

    `to_sql(query, "postgres")` donne le texte et ses paramètres, `$1` en premier :

    <!-- runnable -->

    ```python
    from ddigraph.query import Query, asc, edge, node, prop, to_sql

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    sql, parameters = to_sql(query, "postgres")
    print(sql)
    print(parameters)
    ```

    <!-- output -->

    ```text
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
      ON p1.key = m.n1 AND p1.name = 'label'
    ) AS r
    ORDER BY c0 COLLATE "C" ASC NULLS LAST, coalesce(lower(c1), '') COLLATE "C" ASC, coalesce(c1, '') COLLATE "C" ASC
    ['28abecfcd0f23d302bc97f27c1f9f01a', 'm10-codebook']
    ```

=== "DuckDB"

    Le même SQL pour DuckDB. Seules les comparaisons de chaînes diffèrent : DuckDB compare des octets, il n'a donc pas besoin de `COLLATE "C"` :

    <!-- runnable -->

    ```python
    from ddigraph.query import Query, asc, edge, node, prop, to_sql

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    sql, parameters = to_sql(query, "duckdb")
    print(sql)
    print(parameters)
    ```

    <!-- output -->

    ```text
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
      ON p1.key = m.n1 AND p1.name = 'label'
    ) AS r
    ORDER BY c0 ASC NULLS LAST, coalesce(lower(c1), '') ASC, coalesce(c1, '') ASC
    ['28abecfcd0f23d302bc97f27c1f9f01a', 'm10-codebook']
    ```

=== "Oxigraph"

    `to_sparql` ne donne que le texte. Les valeurs y sont écrites, échappées :

    <!-- runnable -->

    ```python
    from ddigraph.query import Query, asc, edge, node, prop, to_sparql

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name"))],
        dataset_id="m10-codebook",
    )

    print(to_sparql(query))
    ```

    <!-- output -->

    ```text
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT (STR(?_p0) AS ?_t0) (LANG(?_p0) AS ?_l0) (STR(?_p1) AS ?_t1) (LANG(?_p1) AS ?_l1) (1 AS ?_row)
    WHERE {
      ?v ddigraph:key ?_k_v .
      ?v a ddigraph:Variable .
      FILTER(?_k_v = "28abecfcd0f23d302bc97f27c1f9f01a" || EXISTS { ?_m_v ddigraph:member ?v ; ddigraph:dataset "m10-codebook" })
      ?c ddigraph:key ?_k_c .
      ?c a ddigraph:Concept .
      FILTER(?_k_c = "28abecfcd0f23d302bc97f27c1f9f01a" || EXISTS { ?_m_c ddigraph:member ?c ; ddigraph:dataset "m10-codebook" })
      ?_e0 rdf:subject ?v ; rdf:predicate ddigraph:usesConcept ; rdf:object ?c .
      FILTER(STRSTARTS(STR(?_e0), "urn:ddigraph:relationship:"))
      OPTIONAL { ?v ddigraph:name ?_p0 . FILTER NOT EXISTS { ?v ddigraph:name ?_o0 . FILTER(LANG(?_p0) != "" && (LANG(?_o0) = "" || LCASE(LANG(?_o0)) < LCASE(LANG(?_p0)))) } }
      OPTIONAL { ?c rdfs:label|skos:prefLabel ?_p1 . FILTER NOT EXISTS { ?c rdfs:label|skos:prefLabel ?_o1 . FILTER(LANG(?_p1) != "" && (LANG(?_o1) = "" || LCASE(LANG(?_o1)) < LCASE(LANG(?_p1)))) } }
    }
    ORDER BY ASC(!BOUND(?_t0)) ASC(?_t0) ASC(LCASE(COALESCE(?_l0, ""))) ASC(COALESCE(?_l0, ""))
    ```

À remarquer :

- **Les paramètres.** Cypher et SQL gardent les valeurs hors du texte. Le
  jeu de données est le paramètre `$dataset` en Cypher, et `$1` et `$2` en
  SQL. Le littéral d'un filtre serait lui aussi un paramètre. SPARQL écrit
  les valeurs dans le texte, échappées.
- **Le jeu de données.** Chaque langage atteint le jeu de données comme
  son dépôt le garde : les arêtes `IN_DATASET` dans Neo4j (module 7), la
  table `ddigraph_memberships` en SQL, et les ressources
  `ddigraph:Membership` en RDF (module 8).
- **Les motifs.** Cypher écrit chaque motif dans son propre `MATCH`. SQL
  joint `ddigraph_relationships` aux deux nœuds. SPARQL fait correspondre
  le `rdf:Statement` de chaque arête : deux relations entre les mêmes
  nœuds donnent donc deux lignes, comme dans Neo4j.
- **Le texte et les valeurs manquantes.** Une propriété texte revient en
  deux colonnes, sa valeur et sa langue. Une propriété est un `LEFT JOIN`
  en SQL et un `OPTIONAL` en SPARQL : une propriété manquante est donc
  `NULL` ou non liée, jamais une ligne perdue.

La page [PostgreSQL et DuckDB](../backends/postgresql.md) décrit les tables
de la lentille SQL.

## 6. Les règles que suit chaque moteur

Les moteurs sont d'accord parce que ddigraph fixe les règles, et écrit
chaque langage pour les suivre. Trois règles comptent le plus.

**Les lignes forment un multiensemble.** Un motif d'arête donne une ligne
pour chaque relation qu'il trouve. La même ligne peut donc revenir deux
fois. `distinct=True` retire les répétitions. `count()` compte les lignes.

**Une valeur manquante est inconnue.** Un filtre sur une propriété qu'un
nœud n'a pas n'est ni vrai ni faux, comme en SQL. `not_` d'un inconnu
reste inconnu, et une ligne n'est gardée que si son filtre est vrai.
`missing(...)` et `exists(...)` ne sont jamais inconnus.

**Une limite demande un ordre.** `limit=n` demande un `order_by` sur
chaque terme renvoyé. Sinon, deux moteurs pourraient garder des lignes
différentes.

Cet exemple montre les deux premières sur les trois moteurs. Dans le
fichier Codebook, la variable SEX emploie deux catégories, Male et Female.
Cinq variables ont un texte de question. Les deux variables dérivées,
AGEGRP et ILOSTAT, n'en ont pas : elles sont calculées à partir d'autres
réponses, pas posées.

<!-- runnable -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.lens.oxigraph import OxigraphLens
from ddigraph.lens.sql import SQLLens
from ddigraph.query import Query, asc, compare, count, edge, missing, node, not_, or_, prop, run

lenses = [MemoryLens(), SQLLens(duckdb.connect()), OxigraphLens()]
for lens in lenses:
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
    )

uses = [node("v", "Variable"), node("c", "Category"), edge("v", "USES_CATEGORY", "c")]
name = prop("v", "name")
text = prop("v", "question_text")
is_sex = compare(name, "==", "SEX")
sex_question = compare(text, "==", "What is your sex?")
queries = {
    "rows": Query(match=uses, returns=[name], where=is_sex),
    "distinct": Query(match=uses, returns=[name], where=is_sex, distinct=True),
    "count": Query(match=uses, returns=[count()], where=is_sex),
    "not sex": Query(
        match=[node("v", "Variable")],
        returns=[name],
        where=not_(sex_question),
        order_by=[asc(name)],
    ),
    "missing or not sex": Query(
        match=[node("v", "Variable")],
        returns=[name],
        where=or_(missing(text), not_(sex_question)),
        order_by=[asc(name)],
    ),
}
for title, query in queries.items():
    answers = [run(query, lens) for lens in lenses]
    print(f"{title}: {answers[0]}  same on every engine: {answers[0] == answers[1] == answers[2]}")
```

Résultat attendu :

<!-- output -->

```text
rows: [(Text(value='SEX', lang=None),), (Text(value='SEX', lang=None),)]  same on every engine: True
distinct: [(Text(value='SEX', lang=None),)]  same on every engine: True
count: [(2,)]  same on every engine: True
not sex: [(Text(value='AGE', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='HOURS', lang=None),), (Text(value='REGION', lang=None),)]  same on every engine: True
missing or not sex: [(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='HOURS', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),)]  same on every engine: True
```

Regardez `not sex`. Elle renvoie quatre variables, pas six. AGEGRP et
ILOSTAT n'ont pas de texte de question : « le texte de la question est
What is your sex? » est donc inconnu pour elles, et « non inconnu » est
inconnu aussi. Pour les garder, dites-le avec `missing(text)`. Sans règles
communes, un moteur les garderait et un autre les retirerait.

## 7. Ce qui n'est pas une cible de requête

`run` accepte une `MemoryLens`, une `SQLLens`, une `OxigraphLens`, une
`RDFLens`, une `Neo4jLens` ou un pilote `neo4j`. **NetworkX et pandas ne
sont pas des cibles de requête.** Leurs lentilles stockent le graphe pour
l'analyser dans ces bibliothèques, et `run` les refuse avec `TypeError`.
Pour interroger un tel graphe, copiez-le d'abord dans une `MemoryLens` :
chaque lentille relit le même flux.

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.lens.networkx import NetworkXLens
from ddigraph.query import Query, asc, edge, node, prop, run

query = Query(
    match=[node("q", "QuestionItem"), node("l", "CodeList"), edge("q", "USES_CODELIST", "l")],
    returns=[prop("q", "name"), prop("l", "label")],
    order_by=[asc(prop("q", "name"))],
)

nx_lens = NetworkXLens()
nx_lens.write(
    ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="survey"), dataset_id="survey"
)
try:
    run(query, nx_lens)
except TypeError as error:
    print("TypeError:", error)

memory = MemoryLens()
memory.write(nx_lens.read(dataset_id="survey"), dataset_id="survey")
for row in run(query, memory):
    print(row)
```

Résultat attendu :

<!-- output -->

```text
TypeError: Cannot run a query on a NetworkXLens
(Text(value='AVAIL', lang='en'), Text(value='Yes or no', lang='en'))
(Text(value='EDUC', lang='en'), Text(value='Highest level of education', lang='en'))
(Text(value='LOOK', lang='en'), Text(value='Yes or no', lang='en'))
(Text(value='REGION', lang='en'), Text(value='Region', lang='en'))
(Text(value='SEX', lang='en'), Text(value='Sex', lang='en'))
(Text(value='WORK', lang='en'), Text(value='Yes or no', lang='en'))
```

La copie contient toute l'enquête DDI-L, `tests/fixtures/lfs_lifecycle.xml`.
Six de ses huit questions emploient une liste de codes. AGE et HOURS
demandent un nombre : elles n'en ont pas. Trois questions partagent la
liste Yes or no (oui ou non), comme au module 9.

Dans NetworkX, on interroge avec NetworkX lui-même : chemins, voisins,
algorithmes de graphes. La [page NetworkX](../backends/networkx.md) montre
comment.

---

## Exercices

!!! example "Mise en situation"
    Votre équipe garde des métadonnées d'enquête dans DuckDB pour les
    rapports, et dans Oxigraph pour le site de données liées. Une collègue
    demande si un vérificateur de questions peut s'écrire une seule fois et
    rester fiable sur les deux.

**Exercice 1 (O1, O2).** Écrivez une requête qui renvoie le `name` de
chaque `QuestionItem` qui emploie (`USES_CODELIST`) la `CodeList` dont le
`label` vaut `"Yes or no"`, trié par nom. Écrivez
`tests/fixtures/lfs_lifecycle.xml` dans une `MemoryLens`, une `SQLLens`
sur DuckDB et une `OxigraphLens`. Affichez le nom de classe et les lignes
de chaque lentille, puis si les trois sont d'accord.

Résultat attendu :

```text
MemoryLens [(Text(value='AVAIL', lang='en'),), (Text(value='LOOK', lang='en'),), (Text(value='WORK', lang='en'),)]
SQLLens [(Text(value='AVAIL', lang='en'),), (Text(value='LOOK', lang='en'),), (Text(value='WORK', lang='en'),)]
OxigraphLens [(Text(value='AVAIL', lang='en'),), (Text(value='LOOK', lang='en'),), (Text(value='WORK', lang='en'),)]
same: True
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.memory import MemoryLens
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.sql import SQLLens
    from ddigraph.query import Query, asc, compare, edge, node, prop, run

    query = Query(
        match=[node("q", "QuestionItem"), node("l", "CodeList"), edge("q", "USES_CODELIST", "l")],
        returns=[prop("q", "name")],
        where=compare(prop("l", "label"), "==", "Yes or no"),
        order_by=[asc(prop("q", "name"))],
    )

    results = []
    for lens in (MemoryLens(), SQLLens(duckdb.connect()), OxigraphLens()):
        lens.write(
            ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="survey"), dataset_id="survey"
        )
        rows = run(query, lens)
        print(type(lens).__name__, rows)
        results.append(rows)
    print("same:", all(rows == results[0] for rows in results))
    ```

    <!-- output -->

    ```text
    MemoryLens [(Text(value='AVAIL', lang='en'),), (Text(value='LOOK', lang='en'),), (Text(value='WORK', lang='en'),)]
    SQLLens [(Text(value='AVAIL', lang='en'),), (Text(value='LOOK', lang='en'),), (Text(value='WORK', lang='en'),)]
    OxigraphLens [(Text(value='AVAIL', lang='en'),), (Text(value='LOOK', lang='en'),), (Text(value='WORK', lang='en'),)]
    same: True
    ```

    Le code qui écrit et interroge ne change pas d'une lentille à
    l'autre. Seul le constructeur de la lentille change. Une propriété
    texte comme `label` se compare à une simple chaîne : le filtre lit sa
    valeur, pas sa langue. Les trois questions partagent une seule liste
    de codes : un changement de cette liste les atteint donc toutes les
    trois.

**Exercice 2 (O3).** Construisez une requête sur chaque `QuestionItem` dont
le `name` vaut `"WORK"`, qui renvoie son nom. Affichez les paramètres de son
SQL PostgreSQL, les paramètres de son Cypher, et si `"WORK"` (avec ses
guillemets) apparaît dans son texte SPARQL. Affichez ensuite le SQL
PostgreSQL lui-même.

Résultat attendu :

```text
['WORK'] {'p0': 'WORK'} True
WITH RECURSIVE v0 (key) AS MATERIALIZED (
  SELECT key FROM ddigraph_nodes
  WHERE key IN (SELECT key FROM ddigraph_labels WHERE type_label = 'QuestionItem')
)
SELECT p0.string_value AS c0, p0.language AS c1
FROM (
  SELECT n0.key AS n0
  FROM v0 AS n0
) AS m
LEFT JOIN ddigraph_properties AS p0
  ON p0.key = m.n0 AND p0.name = 'name'
WHERE (p0.string_value COLLATE "C" = $1)
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph.query import Query, compare, node, prop, to_cypher, to_sparql, to_sql

    query = Query(
        match=[node("q", "QuestionItem")],
        returns=[prop("q", "name")],
        where=compare(prop("q", "name"), "==", "WORK"),
    )
    sql, sql_parameters = to_sql(query, "postgres")
    _cypher, cypher_parameters = to_cypher(query)
    print(sql_parameters, cypher_parameters, '"WORK"' in to_sparql(query))
    print(sql)
    ```

    <!-- output -->

    ```text
    ['WORK'] {'p0': 'WORK'} True
    WITH RECURSIVE v0 (key) AS MATERIALIZED (
      SELECT key FROM ddigraph_nodes
      WHERE key IN (SELECT key FROM ddigraph_labels WHERE type_label = 'QuestionItem')
    )
    SELECT p0.string_value AS c0, p0.language AS c1
    FROM (
      SELECT n0.key AS n0
      FROM v0 AS n0
    ) AS m
    LEFT JOIN ddigraph_properties AS p0
      ON p0.key = m.n0 AND p0.name = 'name'
    WHERE (p0.string_value COLLATE "C" = $1)
    ```

    SQL et Cypher gardent chaque littéral hors du texte, sous forme de
    paramètre. Une valeur venue d'un utilisateur ne peut donc jamais
    changer la requête elle-même. SPARQL écrit le littéral dans le texte,
    échappé. Sur PostgreSQL, `COLLATE "C"` fait comparer par point de code,
    comme sur les autres moteurs.

**Exercice 3 (O4).** Dans l'enquête, HOURS est la seule variable dont
l'univers est plus étroit : on la pose aux personnes en emploi seulement.
Dans le fichier Codebook, listez chaque `Variable` dont le `question_text`
n'est pas la question de HOURS, « How many hours a week do you usually
work in your main job? ». **Incluez** les variables dérivées, qui n'ont
pas de texte de question du tout. Renvoyez le nom, trié. Lancez-la sur les
trois moteurs et affichez les lignes de chacun.

Résultat attendu :

```text
[(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
[(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
[(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.memory import MemoryLens
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.sql import SQLLens
    from ddigraph.query import Query, asc, compare, missing, node, or_, prop, run

    text = prop("v", "question_text")
    hours_question = "How many hours a week do you usually work in your main job?"
    query = Query(
        match=[node("v", "Variable")],
        returns=[prop("v", "name")],
        where=or_(missing(text), compare(text, "!=", hours_question)),
        order_by=[asc(prop("v", "name"))],
    )
    for lens in (MemoryLens(), SQLLens(duckdb.connect()), OxigraphLens()):
        lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
        )
        print(run(query, lens))
    ```

    <!-- output -->

    ```text
    [(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
    [(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
    [(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
    ```

    `compare(text, "!=", ...)` seul retirerait AGEGRP et ILOSTAT, dont le
    texte de question manque : le filtre y est inconnu. `missing(text)`
    n'est jamais inconnu, donc `or_` les garde.

**Exercice 4 (O4).** Écrivez `tests/fixtures/lfs_codebook.xml` dans une
`NetworkXLens`, comme jeu de données `codebook`. Comptez ses nœuds
`Variable` avec une requête `count()` : essayez d'abord `run` sur la
lentille NetworkX et affichez l'erreur, puis copiez le jeu de données dans
une `MemoryLens` et lancez la requête là.

Résultat attendu :

```text
TypeError: Cannot run a query on a NetworkXLens
[(7,)]
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.memory import MemoryLens
    from ddigraph.lens.networkx import NetworkXLens
    from ddigraph.query import Query, count, node, run

    query = Query(match=[node("v", "Variable")], returns=[count()])

    nx_lens = NetworkXLens()
    nx_lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
    )
    try:
        run(query, nx_lens)
    except TypeError as error:
        print("TypeError:", error)

    memory = MemoryLens()
    memory.write(nx_lens.read(dataset_id="codebook"), dataset_id="codebook")
    print(run(query, memory))
    ```

    <!-- output -->

    ```text
    TypeError: Cannot run a query on a NetworkXLens
    [(7,)]
    ```

    NetworkX et pandas sont des dépôts pour l'analyse, pas des moteurs
    de requête. Chaque lentille relit le même flux : passer un jeu de
    données d'une lentille à une autre tient donc en un `write` du `read`
    de l'autre. Le compte donne les sept variables de l'enquête.

---

## Quiz

???+ question "Question 1 (O1) : Vous faites une faute de frappe dans une propriété, `prop('v', 'lable')`. Quand vous en apercevez-vous ?"
    **A.** Quand `run` envoie la requête à DuckDB, qui signale une colonne inconnue.

    **B.** Jamais : la requête renvoie `None` dans cette colonne.

    **C.** Quand vous construisez la `Query` : elle lève `ValueError` et propose `label`.

    **D.** Seulement sur Neo4j, qui avertit pour les propriétés inconnues.

    ??? success "Réponse"
        **C.** Une requête est vérifiée contre le modèle à sa construction.
        B est ce que ferait une faute en Cypher dans Neo4j, d'où la
        tentation : une propriété inconnue y vaut tranquillement `null`.
        C'est l'erreur que la requête typée empêche.

???+ question "Question 2 (O2) : Quel appel exécute une requête sur une base DuckDB en mémoire ?"
    **A.** `run(query, duckdb.connect())`

    **B.** `run(query, SQLLens(duckdb.connect()))`, une fois que la lentille a écrit le graphe.

    **C.** `evaluate(query, SQLLens(duckdb.connect()))`

    **D.** `to_sql(query, "duckdb")` seul.

    ??? success "Réponse"
        **B.** `run` a besoin d'une lentille, qui connaît ses tables. A est
        tentant, mais une connexion nue n'a pas de tables `ddigraph_` tant
        qu'une lentille ne les a pas créées, et `run` ne l'accepte pas.
        `evaluate` ne marche que sur une `MemoryLens`. `to_sql` donne le
        texte et n'exécute rien.

???+ question "Question 3 (O3) : `to_cypher(query)` renvoie une paire. Quel est le second élément ?"
    **A.** La version de Cypher, `"5"` ou `"25"`.

    **B.** Les paramètres : chaque valeur de la requête, comme `{'p0': 'SEX'}`.

    **C.** Les noms des colonnes du résultat.

    **D.** Les lignes de la requête, exécutée sur le serveur par défaut.

    ??? success "Réponse"
        **B.** Chaque littéral est un paramètre : une valeur ne peut donc
        jamais changer le texte de la requête. A est tentant, car le texte
        commence par `CYPHER 5`, mais la version est le second argument de
        la fonction, pas une partie de ce qu'elle renvoie.

???+ question "Question 4 (O4) : Une requête filtre avec `not_(compare(prop('v', 'question_text'), '==', 'What is your sex?'))`. La variable dérivée ILOSTAT n'a pas de `question_text`. Est-elle dans le résultat ?"
    **A.** Oui : son texte de question n'est pas « What is your sex? ».

    **B.** Non : la comparaison est inconnue, `not` d'un inconnu est inconnu, et seules les lignes vraies sont gardées.

    **C.** Cela dépend du moteur.

    **D.** La requête lève `ValueError`, parce que `question_text` peut manquer.

    ??? success "Réponse"
        **B.** Une valeur manquante est inconnue, comme en SQL. A est la
        lecture de tous les jours, d'où la tentation. C serait vrai sans
        `ddigraph.query` : c'est la règle commune qui met tous les moteurs
        d'accord. Ajoutez `missing(...)` avec `or_` pour garder ces lignes.

???+ question "Question 5 (O4) : Pourquoi `Query(..., limit=10)` demande-t-elle un `order_by` sur chaque terme renvoyé ?"
    **A.** Parce que SQL ne peut pas exécuter `LIMIT` sans `ORDER BY`.

    **B.** Sans ordre complet, deux moteurs pourraient garder deux ensembles différents de 10 lignes.

    **C.** Pour rendre la requête plus rapide.

    **D.** Parce que les lignes sont renvoyées sous forme de tuples.

    ??? success "Réponse"
        **B.** Chaque moteur peut renvoyer les lignes dans n'importe quel
        ordre avant la limite. Seul un ordre complet fait que « les 10
        premières » désignent les mêmes lignes partout. A est faux : SQL
        accepte un `LIMIT` nu, et c'est justement le problème.

???+ question "Question 6 (O4) : Vous gardez un graphe dans une `PandasLens` et voulez y lancer une requête `ddigraph.query`. Que faites-vous ?"
    **A.** Appeler `run(query, pandas_lens)`.

    **B.** Employer `to_sql` et exécuter le SQL sur les DataFrames.

    **C.** Écrire `pandas_lens.read()` dans une `MemoryLens`, ou une autre cible de requête, et lancer la requête là.

    **D.** C'est impossible : les graphes pandas ont un autre modèle.

    ??? success "Réponse"
        **C.** pandas, comme NetworkX, n'est pas une cible de requête : `run`
        lève `TypeError`. Mais chaque lentille relit le même flux, donc une
        copie tient en un `write`. B est tentant, mais le SQL lit les tables
        de la lentille SQL, pas vos DataFrames.

---

## Vérifiez vos acquis

- [ ] Je sais écrire une requête typée avec `ddigraph.query`, et lire l'erreur que donne un mauvais nom. (O1)
- [ ] Je sais exécuter la même requête sur `MemoryLens`, sur DuckDB via `SQLLens` et sur `OxigraphLens`, et vérifier que les lignes sont identiques. (O2)
- [ ] Je sais afficher le texte que chaque moteur exécute avec `to_sql`, `to_sparql` et `to_cypher`, et trouver les paramètres de la requête. (O3)
- [ ] Je sais appliquer les règles que partagent tous les moteurs, et dire quelles lentilles ne sont pas des cibles de requête. (O4)

---

Suivant : [Module 11 : Rechargement, historique et différences](module-11-history-and-diffs.md)
