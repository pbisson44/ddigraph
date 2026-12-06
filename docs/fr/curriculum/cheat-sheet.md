---
description: >-
  Les commandes et les appels Python de ddigraph qu'utilise le programme de
  formation, sur une page, tous testés.
---

# Aide-mémoire

Les commandes et les appels Python qu'enseigne le programme, sur une page.
Chaque bloc après l'installation est exécuté par les tests de la
documentation, depuis la racine d'un clone du dépôt, comme au
[module 2](module-02-setup.md). Un bloc qui demande un serveur le dit. La
[référence de la CLI](../reference/cli.md) et le
[guide de l'utilisateur](../user-guide/architecture.md) donnent toutes les
options.

## Installer

```bash
pip install "ddigraph[rdf,shacl,networkx,pandas,duckdb,oxigraph]"
git clone https://github.com/pbisson44/ddigraph.git
cd ddigraph
```

| Extra | Ce qu'il apporte |
| --- | --- |
| `rdf` | l'export RDF et sa relecture (rdflib) |
| `shacl` | les formes SHACL et la validation (pyshacl) |
| `networkx` | `to_networkx` et la lentille NetworkX |
| `pandas` | `to_dataframes`, CSV et Excel |
| `duckdb` | la lentille SQL sur DuckDB, et SQL/PGQ avec duckpgq |
| `postgres` | la lentille SQL sur PostgreSQL (psycopg) |
| `oxigraph` | la lentille Oxigraph |
| `gremlin` | `write_gremlin` (gremlinpython) |
| `api`, `arrow` | `ddigraph serve`, Arrow et Arrow Flight |

## Regarder un fichier

<!-- runnable -->

```bash
ddigraph detect tests/fixtures/lfs_codebook.xml
ddigraph preview tests/fixtures/lfs_codebook.xml --limit 2
ddigraph preview tests/fixtures/lfs_lifecycle.xml --format mermaid
ddigraph preview tests/fixtures/lfs_cdi.xml --format html -o preview.html
```

<!-- runnable -->

```python
import ddigraph

print(ddigraph.detect("tests/fixtures/lfs_lifecycle.xml"))
```

## Lire le graphe en Python

<!-- runnable -->

```python
from ddigraph import ir

for chunk in ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="survey"):
    for node in chunk.nodes:
        print(node.label, node.key)
    for edge in chunk.relationships:
        print(edge.type, edge.start, "->", edge.end)
```

## Une question sur chaque moteur

Choisissez votre moteur dans les onglets. Chaque onglet charge le codebook
de l'enquête, `lfs_codebook.xml`, et demande ses variables, chacune avec
son nom et son libellé : le début d'un dictionnaire de données. Les huit
affichent les sept mêmes lignes. Le site retient votre choix : chaque
boîte à onglets du programme s'ouvre ensuite sur ce moteur.

=== "Memory"

    S'exécute dans votre processus Python, sans rien à installer.

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph import query as q
    from ddigraph.lens.memory import MemoryLens

    variables = q.Query(
        match=[q.node("v", "Variable")],
        returns=[q.prop("v", "name"), q.prop("v", "label")],
        order_by=[q.asc(q.prop("v", "name"))],
        dataset_id="cheat-sheet",
    )

    lens = MemoryLens()
    chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="cheat-sheet")
    lens.write(chunks, dataset_id="cheat-sheet")
    for name, label in q.run(variables, lens):
        print(name, label.value)
    ```

    <!-- output -->

    ```text
    Text(value='AGE', lang=None) Age in completed years
    Text(value='AGEGRP', lang=None) Age group
    Text(value='EDUC', lang=None) Highest level of education
    Text(value='HOURS', lang=None) Usual weekly hours in the main job
    Text(value='ILOSTAT', lang=None) Labour force status (ILO)
    Text(value='REGION', lang=None) Region of residence
    Text(value='SEX', lang=None) Sex of the person
    ```

=== "Neo4j"

    Demande un serveur Neo4j et les variables du [module 2](module-02-setup.md).

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph import query as q
    from ddigraph.config import Settings

    variables = q.Query(
        match=[q.node("v", "Variable")],
        returns=[q.prop("v", "name"), q.prop("v", "label")],
        order_by=[q.asc(q.prop("v", "name"))],
        dataset_id="cheat-sheet",
    )

    ddigraph.bootstrap()
    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="cheat-sheet", replace=True)

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        for name, label in q.run(variables, driver):
            print(name, label.value)
    ```

    <!-- output -->

    ```text
    Text(value='AGE', lang=None) Age in completed years
    Text(value='AGEGRP', lang=None) Age group
    Text(value='EDUC', lang=None) Highest level of education
    Text(value='HOURS', lang=None) Usual weekly hours in the main job
    Text(value='ILOSTAT', lang=None) Labour force status (ILO)
    Text(value='REGION', lang=None) Region of residence
    Text(value='SEX', lang=None) Sex of the person
    ```

=== "Gremlin"

    Demande un serveur Gremlin. ddigraph ne fait qu'écrire dans Gremlin,
    donc vous interrogez par un parcours. L'étiquette du sommet est le type
    du nœud, et le `label` propre au nœud est la propriété `ddi_label`.

    <!-- runnable: gremlin -->

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)
    g.V().has("Dataset", "dataset_id", "cheat-sheet").in_("IN_DATASET").drop().iterate()
    write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="cheat-sheet")

    members = g.V().has("Dataset", "dataset_id", "cheat-sheet").in_("IN_DATASET")
    variables = members.has_label("Variable").order().by("name")
    for row in variables.project("name", "label").by("name").by("ddi_label").to_list():
        print(row["name"], row["label"])
    connection.close()
    ```

    <!-- output -->

    ```text
    AGE Age in completed years
    AGEGRP Age group
    EDUC Highest level of education
    HOURS Usual weekly hours in the main job
    ILOSTAT Labour force status (ILO)
    REGION Region of residence
    SEX Sex of the person
    ```

=== "PostgreSQL"

    Demande un serveur PostgreSQL. Mettez votre propre adresse dans
    `connect`. Le serveur garde ce qu'ont écrit les exécutions
    précédentes, donc `purge` vide d'abord le jeu de données.

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph import query as q
    from ddigraph.lens.sql import SQLLens

    variables = q.Query(
        match=[q.node("v", "Variable")],
        returns=[q.prop("v", "name"), q.prop("v", "label")],
        order_by=[q.asc(q.prop("v", "name"))],
        dataset_id="cheat-sheet",
    )

    with psycopg.connect("postgresql://postgres:postgres@localhost:5432/postgres") as connection:
        lens = SQLLens(connection)
        lens.ddl()
        lens.purge("cheat-sheet")
        chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="cheat-sheet")
        lens.write(chunks, dataset_id="cheat-sheet")
        for name, label in q.run(variables, lens):
            print(name, label.value)
    ```

    <!-- output -->

    ```text
    Text(value='AGE', lang=None) Age in completed years
    Text(value='AGEGRP', lang=None) Age group
    Text(value='EDUC', lang=None) Highest level of education
    Text(value='HOURS', lang=None) Usual weekly hours in the main job
    Text(value='ILOSTAT', lang=None) Labour force status (ILO)
    Text(value='REGION', lang=None) Region of residence
    Text(value='SEX', lang=None) Sex of the person
    ```

=== "DuckDB"

    S'exécute dans votre processus Python, avec l'extra `duckdb`.

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph import query as q
    from ddigraph.lens.sql import SQLLens

    variables = q.Query(
        match=[q.node("v", "Variable")],
        returns=[q.prop("v", "name"), q.prop("v", "label")],
        order_by=[q.asc(q.prop("v", "name"))],
        dataset_id="cheat-sheet",
    )

    lens = SQLLens(duckdb.connect())
    lens.ddl()
    chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="cheat-sheet")
    lens.write(chunks, dataset_id="cheat-sheet")
    for name, label in q.run(variables, lens):
        print(name, label.value)
    ```

    <!-- output -->

    ```text
    Text(value='AGE', lang=None) Age in completed years
    Text(value='AGEGRP', lang=None) Age group
    Text(value='EDUC', lang=None) Highest level of education
    Text(value='HOURS', lang=None) Usual weekly hours in the main job
    Text(value='ILOSTAT', lang=None) Labour force status (ILO)
    Text(value='REGION', lang=None) Region of residence
    Text(value='SEX', lang=None) Sex of the person
    ```

=== "Oxigraph"

    S'exécute dans votre processus Python, avec l'extra `oxigraph`. `q.run`
    envoie du SPARQL.

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph import query as q
    from ddigraph.lens.oxigraph import OxigraphLens

    variables = q.Query(
        match=[q.node("v", "Variable")],
        returns=[q.prop("v", "name"), q.prop("v", "label")],
        order_by=[q.asc(q.prop("v", "name"))],
        dataset_id="cheat-sheet",
    )

    lens = OxigraphLens()
    chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="cheat-sheet")
    lens.write(chunks, dataset_id="cheat-sheet")
    for name, label in q.run(variables, lens):
        print(name, label.value)
    ```

    <!-- output -->

    ```text
    Text(value='AGE', lang=None) Age in completed years
    Text(value='AGEGRP', lang=None) Age group
    Text(value='EDUC', lang=None) Highest level of education
    Text(value='HOURS', lang=None) Usual weekly hours in the main job
    Text(value='ILOSTAT', lang=None) Labour force status (ILO)
    Text(value='REGION', lang=None) Region of residence
    Text(value='SEX', lang=None) Sex of the person
    ```

=== "NetworkX"

    S'exécute dans votre processus Python. `ddigraph.query` ne s'exécute pas
    sur NetworkX, donc vous interrogez en Python.

    <!-- runnable -->

    ```python
    from ddigraph.backends.networkx import to_networkx

    graph = to_networkx("tests/fixtures/lfs_codebook.xml")
    variables = [data for _, data in graph.nodes(data=True) if "Variable" in data["node_labels"]]
    for data in sorted(variables, key=lambda data: data["name"]):
        print(data["name"], data["label"])
    ```

    <!-- output -->

    ```text
    AGE Age in completed years
    AGEGRP Age group
    EDUC Highest level of education
    HOURS Usual weekly hours in the main job
    ILOSTAT Labour force status (ILO)
    REGION Region of residence
    SEX Sex of the person
    ```

=== "pandas"

    S'exécute dans votre processus Python. `ddigraph.query` ne s'exécute pas
    sur pandas, donc vous interrogez en Python.

    <!-- runnable -->

    ```python
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
    variables = frames.of("Variable").sort_values("name")
    for name, label in zip(variables["name"], variables["label"]):
        print(name, label)
    ```

    <!-- output -->

    ```text
    AGE Age in completed years
    AGEGRP Age group
    EDUC Highest level of education
    HOURS Usual weekly hours in the main job
    ILOSTAT Labour force status (ILO)
    REGION Region of residence
    SEX Sex of the person
    ```

`q.run` accepte une `MemoryLens`, une `Neo4jLens` ou un pilote, une
`RDFLens`, une `OxigraphLens` ou une `SQLLens`. Il rend un libellé sous
forme de `Text`, qui garde aussi sa langue, donc le code affiche sa
`.value`. Liez chaque nœud avec `q.node` avant qu'un `q.edge` ne
l'utilise, et renvoyez `q.count()` seul. Pour voir le texte qu'exécute un
moteur, compilez la requête vous-même
([module 10](module-10-one-query-many-engines.md)) :

<!-- runnable -->

```python
from ddigraph import query as q

variables = q.Query(
    match=[q.node("v", "Variable")],
    returns=[q.prop("v", "name"), q.prop("v", "label")],
    order_by=[q.asc(q.prop("v", "name"))],
    dataset_id="cheat-sheet",
)
text, parameters = q.to_cypher(variables, "5")
print(text)
sql, parameters = q.to_sql(variables, "duckdb")
sparql = q.to_sparql(variables)
```

## Valider

<!-- runnable -->

```bash
ddigraph validate tests/fixtures/lfs_cdi.xml
ddigraph validate tests/fixtures/lfs_lifecycle.xml --shapes
ddigraph shapes -o shapes.ttl
ddigraph export tests/fixtures/lfs_lifecycle.xml -o survey.ttl --format turtle
ddigraph validate survey.ttl
```

`ddigraph validate` vérifie le XML avec le XSD officiel, et le RDF avec les
formes SHACL. Avec `--shapes`, il vérifie aussi le graphe d'un fichier XML
avec les formes, en une seule étape. Les fichiers de l'enquête passent les
deux contrôles. Le [module 6](module-06-validation.md) montre des fichiers
qui échouent, et pourquoi.

## Neo4j (demande un serveur)

Définissez d'abord `DDIGRAPH_NEO4J_URI`, `DDIGRAPH_NEO4J_USER` et
`DDIGRAPH_NEO4J_PASSWORD` ([module 2](module-02-setup.md)). Ceci charge
l'enquête deux fois : comme codebook, et en DDI-L.

<!-- runnable: neo4j -->

```bash
ddigraph bootstrap
ddigraph load tests/fixtures/lfs_codebook.xml --dataset-id cheat-codebook --replace
ddigraph load tests/fixtures/lfs_lifecycle.xml --dataset-id cheat-survey --replace
```

<!-- cypher: skip-explain -->

```cypher
MATCH (:Dataset {dataset_id: 'cheat-codebook'})<-[:IN_DATASET]-(v:Variable)
OPTIONAL MATCH (v)-[:ASKED_AS]->(question:Question)
RETURN v.name, v.label, question.question_text
ORDER BY v.name
```

La première requête liste les variables du codebook, chacune avec le
texte de sa question. AGEGRP et ILOSTAT sont dérivées, donc elles n'en ont
pas. En DDI-L, une liste de codes atteint ses catégories à travers ses
codes. Cette requête liste chaque liste de codes de l'enquête avec ses
catégories, dans l'ordre de leurs codes :

```cypher
MATCH (:Dataset {dataset_id: 'cheat-survey'})<-[:IN_DATASET]-(cl:CodeList)
MATCH (cl)-[step:CONTAINS]->(:Code)-[:HAS_CATEGORY]->(cat:Category)
WITH cl, cat ORDER BY step.ordinal
RETURN cl.label, collect(cat.label)
ORDER BY cl.label
```

## Exporter sans base de données

<!-- runnable -->

```bash
ddigraph export tests/fixtures/lfs_lifecycle.xml -o survey.ttl --format turtle
ddigraph export tests/fixtures/lfs_cdi.xml -o survey.jsonld --format jsonld
ddigraph export tests/fixtures/lfs_codebook.xml -o codebook-csv --format csv
```

## Historique

<!-- runnable -->

```bash
ddigraph store add tests/fixtures/lfs_codebook.xml --store history --dataset-id lfs
ddigraph store list --store history
ddigraph store show lfs --store history
```

## Apparier deux jeux de données

Demande l'extra `match`. Chaque candidat est une supposition : vérifiez-le
avant de lui faire confiance.

<!-- runnable -->

```bash
ddigraph store add tests/fixtures/lfs_codebook.xml --store pairs
ddigraph store add tests/fixtures/lfs_lifecycle.xml --store pairs
ddigraph match lfs_codebook lfs_lifecycle --store pairs --out candidates.jsonl
ddigraph match lfs_codebook lfs_lifecycle --store pairs --threshold 0 --out all.jsonl
```

## Où chaque sujet est enseigné

| Sujet | Module |
| --- | --- |
| Les variantes de DDI, et pourquoi un graphe | [1](module-01-metadata-as-a-graph.md) |
| `detect` et `preview` | [3](module-03-look-before-you-load.md) |
| Nœuds, clés, identité, nœuds provisoires | [4](module-04-nodes-edges-identity.md) |
| `ddigraph.query` | [5](module-05-query-in-memory.md), [10](module-10-one-query-many-engines.md) |
| XSD et SHACL | [6](module-06-validation.md) |
| Neo4j | [7](module-07-first-database.md), [17](module-17-neo4j-in-depth.md) |
| RDF, SKOS et XKOS | [8](module-08-linked-data.md), [9](module-09-code-lists-skos-xkos.md), [21](module-21-rdf-sparql.md) |
| Le dépôt, l'historique et les différences | [11](module-11-history-and-diffs.md) |
| Les lentilles et votre propre pipeline | [12](module-12-your-own-pipeline.md) |
| Les fichiers gros, cassés ou douteux | [13](module-13-big-broken-untrusted.md) |
| Les modèles de langage | [14](module-14-grounding-a-model.md), [15](module-15-tools-over-the-graph.md) |
| NetworkX, pandas, SQL, Gremlin | [18](module-18-networkx.md), [19](module-19-pandas.md), [20](module-20-sql.md), [22](module-22-gremlin.md) |
| L'API HTTP et Arrow Flight | [23](module-23-serve-the-graph.md) |
| L'appariement de deux jeux de données, les scores et les seuils | [24](module-24-match-scores.md) |
