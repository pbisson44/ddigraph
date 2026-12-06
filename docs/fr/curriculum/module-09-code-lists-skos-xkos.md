---
description: >-
  Module 9 du cours ddigraph : comment les listes de codes, les codes et les
  catégories forment un graphe, comment atteindre les catégories d'une liste
  dans tous les cas, et comment l'export RDF les écrit en SKOS, et les
  classifications en XKOS.
---

# Module 9 : Listes de codes et classifications : SKOS et XKOS

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Décrire comment une liste de codes, ses codes et ses catégories forment un graphe dans chaque variante DDI, et pourquoi un code DDI 3.2 ou 3.3 est un nœud à part entière.
    - **O2.** Trouver les catégories d'une liste de codes, que ses codes aient un identifiant ou non, avec le chemin `CONTAINS*0..1` puis `HAS_CATEGORY`, en Python et en Cypher.
    - **O3.** Interroger la forme SKOS d'une liste de codes (`skos:ConceptScheme`, `skos:Concept`, `skos:inScheme`, `skos:notation`), et relier ses catégories à une classification publiée.
    - **O4.** Lire la forme XKOS d'une classification dans `tests/fixtures/lfs_correspondence.xml` : ses correspondances, leurs paires de concepts et ses niveaux.

**Prérequis :** [Module 8](module-08-linked-data.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur. L'extra `rdf` ; les onglets DuckDB et Oxigraph de la section 4 demandent aussi les extras `duckdb` et `oxigraph`. L'onglet Neo4j de la section 4 utilise le serveur du module 7.

**Nouveau dans ce module :** `Code`, `Category`, `CONTAINS*0..1`, `skos:ConceptScheme`, `skos:Concept`, `skos:inScheme`, `skos:notation`, `skos:exactMatch`, `xkos:Correspondence`, `xkos:madeOf`, `xkos:sourceConcept`, `xkos:targetConcept`, `xkos:ClassificationLevel`, `build_graph`

---

## 1. Listes de codes, codes et catégories

Une question d'enquête a souvent un ensemble fixe de réponses. Le DDI les
décrit en trois parties :

- Une **catégorie** est le sens d'une réponse, comme « Employed » (en
  emploi).
- Un **code** est la valeur qu'un fichier de données enregistre pour elle,
  comme `1`. Un code renvoie à sa catégorie.
- Une **liste de codes** est l'ensemble ordonné des codes qu'emploie une
  question ou une variable. Elle contient toutes les réponses possibles :
  la liste Labour force status (ILO), la situation d'activité au sens du
  BIT, en a trois, Employed, Unemployed et Not in the labour force (en
  emploi, au chômage, hors de la population active).

La même catégorie, « Yes », peut donc avoir le code `1` dans une liste et
`Y` dans une autre. C'est pourquoi le DDI sépare codes et catégories.

Le DDI-Lifecycle écrit une liste de codes une seule fois et laisse
plusieurs questions l'employer. Dans l'enquête d'exemple,
`tests/fixtures/lfs_lifecycle.xml`, la liste Yes or no (oui ou non) sert à
trois questions : WORK, LOOK et AVAIL. Le DDI-Codebook n'a pas ce partage.
Chaque variable liste ses propres catégories : deux variables oui ou non
répéteraient chacune « Yes » et « No ».

Chaque variante DDI place ces parties dans le graphe à sa façon :

| Variante | Chemin de la liste à ses réponses |
| --- | --- |
| DDI-Lifecycle à la manière de 3.1, code sans identifiant | `CodeList -HAS_CATEGORY-> Category` |
| DDI-Lifecycle 3.2 et 3.3, code avec identifiant | `CodeList -CONTAINS-> Code -HAS_CATEGORY-> Category`, et la valeur du code est la propriété `value` du code |
| DDI-Codebook | Pas de liste : `Variable -USES_CATEGORY-> Category`, et la valeur du code est la propriété `code` de la catégorie |
| DDI-CDI | `CDICodeList -HAS_CODE-> CDICode -DENOTES-> CDICategory` ; la valeur est sur la notation que le code `USES` |

Au module 4, vous avez vu la règle derrière la deuxième ligne : un élément
qui a sa propre identité est un nœud. DDI 3.2 et 3.3 donnent un identifiant
à chaque `Code` : le code est donc un nœud. Sa liste de codes le
`CONTAINS`, dans l'ordre, et c'est le code qui porte l'arête
`HAS_CATEGORY`. Un code sans identifiant n'est qu'une partie de sa liste :
l'arête part alors de la `CodeList`.

Un nœud code garde aussi sa valeur, comme `1`, dans sa propriété `value`.
La valeur est sur le code, pas sur la catégorie, car une même catégorie
peut avoir un code différent dans chaque liste.

## 2. Voir les deux formes DDI-L

`tests/fixtures/lfs_lifecycle.xml` est écrit à la manière de DDI 3.3 :
chaque code a un identifiant. Les fichiers plus anciens sont différents.
Un centre d'archives de données garde souvent sa propre copie des
métadonnées d'une enquête, sous sa propre agence, et un outil plus ancien
peut l'écrire à la manière de DDI 3.1, avec des codes sans identifiant.

Cet exemple fait une telle copie. Il change l'agence, pour que les URN de
la copie diffèrent de celles de l'original. Puis `re.sub` retire les
quatre éléments qui donnent à chaque code son identité : son URN, son
agence, son identifiant et sa version. Enfin, il compte les arêtes de
liste de codes des deux fichiers :

<!-- runnable -->

```python
import re
from collections import Counter
from pathlib import Path

from ddigraph import iter_graph

text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
text = text.replace("example.nso", "example.archive")
text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
Path("archive.xml").write_text(text, encoding="utf-8")

for path in ("tests/fixtures/lfs_lifecycle.xml", "archive.xml"):
    labels, shapes = {}, Counter()
    for chunk in iter_graph(path):
        for node in chunk.nodes:
            labels[node.key] = node.label
        for edge in chunk.relationships:
            if edge.type in ("CONTAINS", "HAS_CATEGORY"):
                shapes[f"{labels[edge.start]} -{edge.type}-> {labels[edge.end]}"] += 1
    print(path)
    for shape, count in shapes.items():
        print(f"  {count} x {shape}")
```

Résultat attendu :

<!-- output -->

```text
tests/fixtures/lfs_lifecycle.xml
  23 x CodeList -CONTAINS-> Code
  23 x Code -HAS_CATEGORY-> Category
archive.xml
  23 x CodeList -HAS_CATEGORY-> Category
```

Les six listes de codes contiennent 23 codes en tout. Dans l'original,
chaque code est un nœud, entre sa liste et sa catégorie. Dans la copie,
les codes ont quitté le graphe, et chaque liste pointe droit vers ses
catégories. Une requête qui suit `CodeList -HAS_CATEGORY->` trouve les
23 catégories dans la copie, et aucune dans l'original. La plupart des
fichiers faits aujourd'hui ressemblent à l'original.

## 3. Un seul chemin pour les deux formes

La solution : accepter zéro ou une étape `CONTAINS` avant `HAS_CATEGORY`.
Zéro étape part de la liste de codes elle-même. Une étape part de chacun de
ses codes. Cette fonction fait cela sur le flux du graphe :

<!-- runnable -->

```python
import re
from pathlib import Path

from ddigraph import iter_graph

text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
text = text.replace("example.nso", "example.archive")
text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
Path("archive.xml").write_text(text, encoding="utf-8")


def categories(path):
    """Map each code list's label to the labels of its categories."""
    nodes, edges = {}, []
    for chunk in iter_graph(path):
        for node in chunk.nodes:
            nodes[node.key] = node
        edges.extend(chunk.relationships)

    def ends(start, kind):
        return [edge.end for edge in edges if edge.start == start and edge.type == kind]

    found = {}
    for key, node in nodes.items():
        if node.label == "CodeList":
            steps = [key, *ends(key, "CONTAINS")]  # zéro étape, puis une étape
            found[node.properties["label"].value] = [
                nodes[category].properties["label"].value
                for step in steps
                for category in ends(step, "HAS_CATEGORY")
            ]
    return found


survey = categories("tests/fixtures/lfs_lifecycle.xml")
for code_list, answers in survey.items():
    print(f"{code_list}: {', '.join(answers)}")
print("Same for archive.xml:", categories("archive.xml") == survey)
```

Résultat attendu :

<!-- output -->

```text
Sex: Male, Female
Age group: 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
Yes or no: Yes, No
Labour force status (ILO): Employed, Unemployed, Not in the labour force
Region: Capital region, North, South, East, West
Highest level of education: Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
Same for archive.xml: True
```

Les deux fichiers donnent la même réponse, et chaque liste de codes vient
entière, dans son ordre. Toute l'idée tient dans la liste `steps` : la
liste de codes, puis chaque code qu'elle contient.

## 4. Le même chemin sur chaque backend

L'idée est la même sur chaque backend : partir de la liste de codes ou de
l'un de ses codes, puis suivre `HAS_CATEGORY`. Chaque onglet ci-dessous
écrit les deux fichiers, comme jeux de données `m09-survey` et
`m09-archive`, et liste les catégories de chaque liste de codes. Chaque
onglet trie les libellés, pour que tous les onglets les affichent dans le
même ordre. Choisissez votre backend : chaque onglet affiche les mêmes
lignes, car c'est un seul graphe. L'onglet Neo4j demande le serveur et les
variables `DDIGRAPH_NEO4J_*` définies au module 2.

=== "Memory"

    Le parcours Python de la section 3, sur une lentille qui contient les deux fichiers :

    <!-- runnable -->

    ```python
    import re
    from pathlib import Path

    from ddigraph import ir
    from ddigraph.lens.memory import MemoryLens

    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    text = text.replace("example.nso", "example.archive")
    text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
    Path("archive.xml").write_text(text, encoding="utf-8")

    lens = MemoryLens()
    for path, dataset in (
        ("tests/fixtures/lfs_lifecycle.xml", "m09-survey"),
        ("archive.xml", "m09-archive"),
    ):
        lens.write(ir.parse(path, dataset_id=dataset), dataset_id=dataset)

    nodes, edges = {}, []
    for chunk in lens.read():
        for node in chunk.nodes:
            nodes[node.key] = node
        edges.extend(chunk.relationships)


    def ends(start, kind):
        return [edge.end for edge in edges if edge.start == start and edge.type == kind]


    found = {}
    for key, node in nodes.items():
        if node.label == "CodeList":
            steps = [key, *ends(key, "CONTAINS")]  # zéro étape, puis une étape
            found[node.properties["urn"]] = sorted(
                nodes[cat].properties["label"].value
                for step in steps
                for cat in ends(step, "HAS_CATEGORY")
            )
    for code_list in sorted(found):
        print(code_list, found[code_list])
    ```

    <!-- output -->

    ```text
    urn:ddi:example.archive:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.archive:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.archive:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.archive:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.archive:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.archive:cl-yesno:1 ['No', 'Yes']
    urn:ddi:example.nso:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.nso:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.nso:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.nso:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.nso:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.nso:cl-yesno:1 ['No', 'Yes']
    ```

=== "Neo4j"

    `[:CONTAINS*0..1]` veut dire zéro ou une arête `CONTAINS`. Le nœud vide `()` est la liste de codes elle-même, ou l'un de ses codes. L'onglet purge ses deux jeux de données à la fin :

    <!-- runnable: neo4j -->

    ```python
    import os
    import re
    from pathlib import Path

    from neo4j import GraphDatabase

    from ddigraph import ir
    from ddigraph.lens.neo4j import Neo4jLens

    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    text = text.replace("example.nso", "example.archive")
    text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
    Path("archive.xml").write_text(text, encoding="utf-8")

    QUERY = """
    MATCH (cl:CodeList)-[:IN_DATASET]->(d:Dataset)
    WHERE d.dataset_id IN ['m09-survey', 'm09-archive']
    MATCH (cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
    RETURN cl.urn AS code_list, collect(cat.label) AS categories
    ORDER BY code_list
    """
    auth = (os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"])
    with GraphDatabase.driver(os.environ["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
        lens = Neo4jLens(driver)
        for path, dataset in (
            ("tests/fixtures/lfs_lifecycle.xml", "m09-survey"),
            ("archive.xml", "m09-archive"),
        ):
            lens.purge(dataset)
            lens.write(ir.parse(path, dataset_id=dataset), dataset_id=dataset)
        records, _, _ = driver.execute_query(QUERY)
        for record in records:
            print(record["code_list"], sorted(record["categories"]))
        for dataset in ("m09-survey", "m09-archive"):
            lens.purge(dataset)
    ```

    <!-- output -->

    ```text
    urn:ddi:example.archive:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.archive:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.archive:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.archive:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.archive:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.archive:cl-yesno:1 ['No', 'Yes']
    urn:ddi:example.nso:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.nso:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.nso:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.nso:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.nso:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.nso:cl-yesno:1 ['No', 'Yes']
    ```

=== "DuckDB"

    Les tables de la lentille SQL contiennent le même graphe. Une clause `WITH` liste les étapes : chaque liste de codes elle-même, puis chaque code qu'elle `CONTAINS`. Une étiquette que plusieurs variantes partagent, comme `CodeList`, a une ligne par variante dans `ddigraph_labels` : prenez donc les clés `DISTINCT` :

    <!-- runnable -->

    ```python
    import re
    from pathlib import Path

    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    text = text.replace("example.nso", "example.archive")
    text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
    Path("archive.xml").write_text(text, encoding="utf-8")

    lens = SQLLens(duckdb.connect())
    for path, dataset in (
        ("tests/fixtures/lfs_lifecycle.xml", "m09-survey"),
        ("archive.xml", "m09-archive"),
    ):
        lens.write(ir.parse(path, dataset_id=dataset), dataset_id=dataset)

    SQL = """
    WITH lists (key) AS (
        SELECT DISTINCT key FROM ddigraph_labels WHERE type_label = 'CodeList'
    ),
    steps (list, step) AS (
        SELECT key, key FROM lists
        UNION ALL
        SELECT r.start_key, r.end_key
        FROM ddigraph_relationships AS r
        JOIN lists ON lists.key = r.start_key
        WHERE r.type = 'CONTAINS'
    )
    SELECT urn.string_value, list(label.string_value ORDER BY label.string_value)
    FROM steps
    JOIN ddigraph_relationships AS h ON h.start_key = steps.step AND h.type = 'HAS_CATEGORY'
    JOIN ddigraph_properties AS urn ON urn.key = steps.list AND urn.name = 'urn'
    JOIN ddigraph_properties AS label ON label.key = h.end_key AND label.name = 'label'
    GROUP BY urn.string_value
    ORDER BY urn.string_value
    """
    for code_list, labels in lens.fetch(SQL):
        print(code_list, labels)
    ```

    <!-- output -->

    ```text
    urn:ddi:example.archive:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.archive:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.archive:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.archive:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.archive:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.archive:cl-yesno:1 ['No', 'Yes']
    urn:ddi:example.nso:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.nso:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.nso:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.nso:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.nso:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.nso:cl-yesno:1 ['No', 'Yes']
    ```

=== "Oxigraph"

    En SPARQL, `?` après un prédicat veut dire zéro ou une fois : `ddigraph:contains?/ddigraph:hasCategory` est le même chemin :

    <!-- runnable -->

    ```python
    import re
    from pathlib import Path

    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    text = text.replace("example.nso", "example.archive")
    text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
    Path("archive.xml").write_text(text, encoding="utf-8")

    lens = OxigraphLens()
    for path, dataset in (
        ("tests/fixtures/lfs_lifecycle.xml", "m09-survey"),
        ("archive.xml", "m09-archive"),
    ):
        lens.write(ir.parse(path, dataset_id=dataset), dataset_id=dataset)

    SPARQL = """
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?list (GROUP_CONCAT(?label; separator="|") AS ?labels) WHERE {
      ?list a ddigraph:CodeList ;
            ddigraph:contains?/ddigraph:hasCategory/skos:prefLabel ?label .
    }
    GROUP BY ?list
    ORDER BY ?list
    """
    for row in lens.store.query(SPARQL):
        print(row["list"].value, sorted(row["labels"].value.split("|")))
    ```

    <!-- output -->

    ```text
    urn:ddi:example.archive:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.archive:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.archive:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.archive:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.archive:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.archive:cl-yesno:1 ['No', 'Yes']
    urn:ddi:example.nso:cl-agegroup:1 ['15-24', '25-34', '35-44', '45-54', '55-64', '65 and over']
    urn:ddi:example.nso:cl-education:1 ['Lower secondary (ISCED 2)', 'Post-secondary non-tertiary (ISCED 4)', 'Primary or less (ISCED 0-1)', 'Tertiary (ISCED 5-8)', 'Upper secondary (ISCED 3)']
    urn:ddi:example.nso:cl-ilo:1 ['Employed', 'Not in the labour force', 'Unemployed']
    urn:ddi:example.nso:cl-region:1 ['Capital region', 'East', 'North', 'South', 'West']
    urn:ddi:example.nso:cl-sex:1 ['Female', 'Male']
    urn:ddi:example.nso:cl-yesno:1 ['No', 'Yes']
    ```

En Cypher, écrivez toujours le chemin ainsi :

```cypher
MATCH (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
RETURN cl.label AS code_list, collect(cat.label) AS categories
```

`(cl:CodeList)-[:HAS_CATEGORY]->(cat)` a l'air juste et fonctionne sur
d'anciens fichiers, mais manque sans le dire toutes les catégories d'un
fichier DDI 3.3. Le [modèle des relations](../user-guide/relationships.md)
explique la règle.

Pour voir le chemin dans Neo4j Browser, chargez l'enquête d'exemple avec
`ddigraph load tests/fixtures/lfs_lifecycle.xml --dataset-id m09-survey`.
Lancez ensuite cette requête. Elle dessine la liste de codes Yes or no, ses
deux codes et ses deux catégories, et les trois questions qui emploient la
liste :

```cypher
MATCH p = (q:QuestionItem)-[:USES_CODELIST]->(cl:CodeList {urn: 'urn:ddi:example.nso:cl-yesno:1'})-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
RETURN p
```

Le même graphe dans trois visionneuses : choisissez un onglet. Chaque cercle
est un nœud, coloré selon son type, comme le dit la légende sous l'image.
Chaque flèche est une relation, nommée par son type. Trois questions,
WORK, LOOK et AVAIL, pointent vers une seule liste de codes : le DDI-L
écrit la liste une fois. Cliquez sur une image pour la voir en grand.

=== "Neo4j"

    [![Neo4j Browser montre la liste de codes Yes or no, ses deux codes, ses catégories Yes et No, et les questions WORK, LOOK et AVAIL qui l'emploient](images/neo4j-code-list-categories.png){ loading=lazy }](images/neo4j-code-list-categories.png)

=== "Gremlin"

    [![gremlin-visualizer montre la liste de codes Yes or no, ses deux codes, ses catégories Yes et No, et les questions WORK, LOOK et AVAIL qui l'emploient, depuis Gremlin Server](images/gremlin-code-list-categories.png){ loading=lazy }](images/gremlin-code-list-categories.png)

    Gremlin Server n'a pas de visionneuse. Cette image vient de l'outil libre
    [gremlin-visualizer](https://github.com/prabushitha/gremlin-visualizer),
    qui dessine ce que renvoie ce parcours, avec ses propres couleurs :

    ```groovy
    g.V().has('CodeList','urn','urn:ddi:example.nso:cl-yesno:1').union(identity(), out('CONTAINS'), out('HAS_CATEGORY'), out('CONTAINS').out('HAS_CATEGORY'), in('USES_CODELIST').hasLabel('QuestionItem')).dedup()
    ```

    Ici, la physique de l'outil est coupée et chaque nœud est placé comme dans
    l'onglet NetworkX. Vous pourriez faire de même en faisant glisser les nœuds.

=== "NetworkX"

    [![La liste de codes Yes or no, ses deux codes, ses catégories Yes et No, et les questions WORK, LOOK et AVAIL qui l'emploient, dessinés par NetworkX et matplotlib](images/networkx-code-list-categories.png){ loading=lazy }](images/networkx-code-list-categories.png)

    NetworkX n'a pas de visionneuse non plus. Cette image est dessinée avec
    `networkx.draw_networkx` et matplotlib, à partir du graphe que donne `to_networkx`.

## 5. Les listes de codes en SKOS

Le module 8 a montré que l'export RDF emploie des termes publiés. Pour les
listes de codes, ces termes viennent de **SKOS** :

- une liste de codes, un schéma de codes ou un schéma de catégories est un
  `skos:ConceptScheme` ;
- une catégorie est un `skos:Concept` ;
- la catégorie est `skos:inScheme` de sa liste de codes, même quand un code
  se trouve entre les deux ;
- un libellé est un `skos:prefLabel`, et le `code` d'une catégorie
  Codebook est son `skos:notation`.

Un `Code` DDI-L ne reçoit pas de classe SKOS. Sa catégorie est le concept :
c'est elle qui porte le libellé. La `value` du code reste
`ddigraph:value`. `build_graph`, de `ddigraph.rdf.writer`,
donne le graphe RDF d'un flux en mémoire, sans fichier. Cette requête
n'emploie que des termes SKOS. Elle compte les concepts de chaque schéma,
et donne la même réponse pour les deux formes :

<!-- runnable -->

```python
import re
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
text = text.replace("example.nso", "example.archive")
text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
Path("archive.xml").write_text(text, encoding="utf-8")

QUERY = """
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?list (COUNT(?concept) AS ?answers) WHERE {
  ?scheme a skos:ConceptScheme ; skos:prefLabel ?list .
  ?concept a skos:Concept ; skos:inScheme ?scheme .
}
GROUP BY ?list
ORDER BY ?list
"""
for path in ("tests/fixtures/lfs_lifecycle.xml", "archive.xml"):
    graph = build_graph(iter_graph(path))
    print(path)
    print("  " + ", ".join(f"{row.list} {row.answers}" for row in graph.query(QUERY)))
```

Résultat attendu :

<!-- output -->

```text
tests/fixtures/lfs_lifecycle.xml
  Age group 6, Highest level of education 5, Labour force status (ILO) 3, Region 5, Sex 2, Yes or no 2
archive.xml
  Age group 6, Highest level of education 5, Labour force status (ILO) 3, Region 5, Sex 2, Yes or no 2
```

SKOS masque le code. C'est ce que veut un outil SKOS : un schéma et ses
concepts. Les triplets `ddigraph:contains` et `ddigraph:hasCategory` sont
toujours là, dans le sens du graphe, pour qui a besoin des codes.

En DDI-CDI, le code est un nœud avec une valeur, et c'est le code qui est
`skos:inScheme` de sa liste de codes. La catégorie qu'il `DENOTES` est un
`skos:Concept`. Une requête SKOS sur une liste de codes CDI passe donc par
le code : `?code skos:inScheme ?scheme ; ddigraph:denotes ?category`.

## 6. Classifications et correspondances : XKOS

Une **classification statistique**, comme une classification des
industries, des professions ou des niveaux d'éducation, est une liste de
codes plus structurée. Elle a des **niveaux**, comme les sections et les
divisions. Une nouvelle version vient souvent avec une **correspondance** :
une table qui dit quel poste de l'ancienne version correspond à quel poste
de la nouvelle.

**XKOS** étend SKOS pour cela. ddigraph écrit :

- `xkos:Correspondence` pour une table de correspondance, et pour une
  correspondance de systèmes de concepts DDI-CDI ;
- `xkos:ConceptAssociation` pour chaque carte de concepts, la ligne qui
  associe un concept source à un concept cible ;
- `xkos:madeOf` de la correspondance vers chacune de ses cartes ;
- `xkos:sourceConcept` et `xkos:targetConcept` depuis chaque carte.

`tests/fixtures/lfs_correspondence.xml` contient une correspondance de
chaque sorte. La première relie les six groupes d'âge de l'enquête aux
quatre grands groupes d'âge qu'emploient souvent les tableaux du marché du
travail. La seconde relie les niveaux de la CITE 1997, l'ancienne
Classification internationale type de l'éducation (ISCED en anglais), à
ceux de la CITE 2011. Les enquêtes européennes sur les forces de travail
ont fait ce passage en 2014. Cette requête liste les paires, avec des
termes XKOS et SKOS seulement :

<!-- runnable -->

```python
from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

graph = build_graph(iter_graph("tests/fixtures/lfs_correspondence.xml"))
rows = graph.query("""
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
SELECT ?correspondence ?source ?target WHERE {
  ?correspondence a xkos:Correspondence ;
                  xkos:madeOf ?map .
  ?map xkos:sourceConcept/skos:prefLabel ?source ;
       xkos:targetConcept/skos:prefLabel ?target .
}
ORDER BY ?correspondence ?source
""")
for row in rows:
    print(f"{row.correspondence}: {row.source} -> {row.target}")
```

Résultat attendu :

<!-- output -->

```text
urn:ddi:example.nso:age-lfs-broad:1: 15-24 -> 15-24
urn:ddi:example.nso:age-lfs-broad:1: 25-34 -> 25-54
urn:ddi:example.nso:age-lfs-broad:1: 35-44 -> 25-54
urn:ddi:example.nso:age-lfs-broad:1: 45-54 -> 25-54
urn:ddi:example.nso:age-lfs-broad:1: 55-64 -> 55-64
urn:ddi:example.nso:age-lfs-broad:1: 65 and over -> 65 and over
urn:ddi:example.nso:isced1997-2011:1: 0 Pre-primary -> 0 Early childhood education
urn:ddi:example.nso:isced1997-2011:1: 1 Primary -> 1 Primary
urn:ddi:example.nso:isced1997-2011:1: 2 Lower secondary -> 2 Lower secondary
urn:ddi:example.nso:isced1997-2011:1: 3 Upper secondary -> 3 Upper secondary
urn:ddi:example.nso:isced1997-2011:1: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
urn:ddi:example.nso:isced1997-2011:1: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
urn:ddi:example.nso:isced1997-2011:1: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
urn:ddi:example.nso:isced1997-2011:1: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
urn:ddi:example.nso:isced1997-2011:1: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
```

En SPARQL, `a/b` est un **chemin de propriétés** : suivre `a`, puis `b`.
Ici, il va de la carte de concepts au concept, puis à son libellé.

Une correspondance n'est pas toujours un pour un. Trois groupes d'âge se
fondent en un seul grand groupe, 25-54. Et un niveau de la CITE 1997, 5A,
se divise en deux niveaux de la CITE 2011 : 6, licence, et 7, master. Une
requête doit donc s'attendre à une source avec plusieurs cibles, et à une
cible avec plusieurs sources.

## 7. Les niveaux

XKOS appelle un niveau de classification un `xkos:ClassificationLevel`.
ddigraph donne cette classe à un `ClassificationLevel` DDI-L, à un
`CategoryGroup` Codebook et à un `ConceptGroup`.

Le fichier Codebook d'exemple n'a pas de groupe de catégories : cet
exemple en ajoute un à une copie. Dans la variable AGEGRP, il regroupe
trois groupes d'âge en 25-54, l'âge de pleine activité qu'emploient les
tableaux du marché du travail. Un `<catgryGrp>` désigne ses catégories par
leurs identifiants : la copie donne donc d'abord un identifiant à ces
trois catégories :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
for code, label in (("2", "25-34"), ("3", "35-44"), ("4", "45-54")):
    text = text.replace(
        f"<catgry><catValu>{code}</catValu><labl>{label}</labl>",
        f'<catgry ID="AGEGRP-{code}"><catValu>{code}</catValu><labl>{label}</labl>',
    )
text = text.replace(
    "<labl>Age group</labl>",
    '<labl>Age group</labl><catgryGrp catgry="AGEGRP-2 AGEGRP-3 AGEGRP-4"><labl>25-54</labl></catgryGrp>',
)
Path("grouped.xml").write_text(text, encoding="utf-8")

graph = build_graph(iter_graph("grouped.xml"))
rows = graph.query("""
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
SELECT ?level ?member WHERE {
  ?group a xkos:ClassificationLevel ;
         rdfs:label ?level ;
         ddigraph:groups/skos:prefLabel ?member .
}
ORDER BY ?member
""")
for row in rows:
    print(row.level, "->", row.member)
```

Résultat attendu :

<!-- output -->

```text
25-54 -> 25-34
25-54 -> 35-44
25-54 -> 45-54
```

Le libellé du niveau est un `rdfs:label`, pas un `skos:prefLabel`, car un
niveau n'est pas un concept SKOS. On atteint ses membres par l'arête
`ddigraph:groups` : ddigraph n'écrit ni `xkos:levels`, ni `xkos:depth`, ni
`xkos:classifiedUnder`.

La table de correspondance de la CITE dans `lfs_correspondence.xml` nomme
aussi un niveau source et un niveau cible. DDI-CDI 1.0 a une classe
`Level`, mais ddigraph la lit comme un `CDIGenericEntity` dont
l'`entity_type` vaut `Level`. Elle ne garde donc que des termes
`ddigraph:`, et la table l'atteint par `ddigraph:hasSource` et
`ddigraph:hasTarget`, pas par des termes XKOS :

<!-- runnable -->

```python
from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

graph = build_graph(iter_graph("tests/fixtures/lfs_correspondence.xml"))
rows = graph.query("""
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?table ?source ?target WHERE {
  ?table a ddigraph:CDICorrespondenceTable ;
         ddigraph:hasSource/rdfs:label ?source ;
         ddigraph:hasTarget/rdfs:label ?target .
}
""")
for row in rows:
    print(f"{row.table}: {row.source} -> {row.target}")
```

Résultat attendu :

<!-- output -->

```text
urn:ddi:example.nso:isced1997-2011:1: ISCED 1997 levels -> ISCED 2011 levels
```

Voilà pourquoi le `HAS_SOURCE` d'une carte de concepts est un
`xkos:sourceConcept`, alors que celui d'une table de correspondance ne
l'est pas : la source de la table est un niveau, pas un concept. La page
[SKOS et XKOS](../advanced/skos-xkos.md) donne la correspondance complète,
et ce qu'elle laisse de côté.

---

## Exercices

!!! example "Mise en situation"
    Votre organisme tient les niveaux d'éducation de la CITE 2011 en SKOS.
    Un partenaire vous envoie les métadonnées de l'Enquête sur la
    population active en DDI-L et en DDI-CDI. Vous devez vérifier qu'on
    retrouve les réponses de chaque liste de codes, quel que soit le style
    du fichier, et les relier aux niveaux publiés.

**Exercice 1 (O1).** Dans `tests/fixtures/lfs_cdi.xml`, partez de la liste
de codes nommée « Labour force status (ILO) ». Suivez chaque arête
`HAS_CODE` vers un code. De chaque code, suivez `USES` vers sa notation,
qui porte la `value`, et `DENOTES` vers sa catégorie. Affichez le `name` de
la liste, la valeur du code et le `name` de la catégorie.

Résultat attendu :

```text

```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import iter_graph

    nodes, edges = {}, []
    for chunk in iter_graph("tests/fixtures/lfs_cdi.xml"):
        for node in chunk.nodes:
            nodes[node.key] = node
        edges.extend(chunk.relationships)


    def ends(start, kind):
        return [nodes[edge.end] for edge in edges if edge.start == start and edge.type == kind]


    for code_list in nodes.values():
        if code_list.properties.get("name") != "Labour force status (ILO)":
            continue
        for code in ends(code_list.key, "HAS_CODE"):
            (notation,) = ends(code.key, "USES")
            (category,) = ends(code.key, "DENOTES")
            print(
                code_list.properties["name"],
                "-HAS_CODE->",
                f"code {notation.properties['value']}",
                "-DENOTES->",
                category.properties["name"],
            )
    ```

    <!-- output -->

    ```text

    ```

    DDI-CDI fait toujours du code un nœud : il a un identifiant, et sa
    valeur se trouve sur la notation qu'il `USES`. Les noms des arêtes
    diffèrent de DDI-L, mais l'idée est la même : liste, code, catégorie.
    La liste a ses trois codes, dans leur ordre.

**Exercice 2 (O2).** Le script d'un collègue trouve les catégories par
une arête directe `CodeList -HAS_CATEGORY->` seulement. Il marchait sur la
copie du centre d'archives. Pour `tests/fixtures/lfs_lifecycle.xml` et la
copie `archive.xml` de la section 2, comptez les catégories que trouve
l'arête directe, et celles que trouve le chemin `CONTAINS*0..1`.

Résultat attendu :

```text
tests/fixtures/lfs_lifecycle.xml: direct 0, with CONTAINS*0..1 23
archive.xml: direct 23, with CONTAINS*0..1 23
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import re
    from pathlib import Path

    from ddigraph import iter_graph

    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    text = text.replace("example.nso", "example.archive")
    text = re.sub(r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text)
    Path("archive.xml").write_text(text, encoding="utf-8")

    for path in ("tests/fixtures/lfs_lifecycle.xml", "archive.xml"):
        labels, edges = {}, []
        for chunk in iter_graph(path):
            for node in chunk.nodes:
                labels[node.key] = node.label
            edges.extend(chunk.relationships)
        lists = {key for key, label in labels.items() if label == "CodeList"}
        steps = lists | {edge.end for edge in edges if edge.type == "CONTAINS" and edge.start in lists}
        direct = sum(edge.type == "HAS_CATEGORY" and edge.start in lists for edge in edges)
        found = sum(edge.type == "HAS_CATEGORY" and edge.start in steps for edge in edges)
        print(f"{path}: direct {direct}, with CONTAINS*0..1 {found}")
    ```

    <!-- output -->

    ```text
    tests/fixtures/lfs_lifecycle.xml: direct 0, with CONTAINS*0..1 23
    archive.xml: direct 23, with CONTAINS*0..1 23
    ```

    `steps` contient les listes de codes et les codes qu'elles contiennent :
    les départs à zéro étape et à une étape. L'arête directe manque les
    23 catégories du fichier DDI 3.3, et aucune erreur ne vous prévient. Un
    compte comme celui-ci est une vérification peu coûteuse à lancer sur
    chaque nouveau fichier.

**Exercice 3 (O3).** Construisez le graphe RDF de
`tests/fixtures/lfs_codebook.xml` avec `build_graph`. Pour la variable
ILOSTAT, listez chaque catégorie qu'elle emploie
(`ddigraph:usesCategory`), avec son `skos:notation` et son libellé, triées
par notation.

Résultat attendu :

```text
1 Employed
2 Unemployed
3 Not in the labour force
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import iter_graph
    from ddigraph.rdf.writer import build_graph

    graph = build_graph(iter_graph("tests/fixtures/lfs_codebook.xml"))
    rows = graph.query("""
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?code ?label WHERE {
      ?variable ddigraph:name "ILOSTAT" ;
                ddigraph:usesCategory ?category .
      ?category skos:prefLabel ?label ;
                skos:notation ?code .
    }
    ORDER BY ?code
    """)
    for row in rows:
        print(row.code, row.label)
    ```

    <!-- output -->

    ```text
    1 Employed
    2 Unemployed
    3 Not in the labour force
    ```

    Une catégorie Codebook garde la valeur de son code (`catValu`) dans sa
    propriété `code`, que SKOS écrit en `skos:notation`. `USES_CATEGORY`
    n'a pas de terme publié : elle reste `ddigraph:usesCategory`. Une
    catégorie DDI-L n'a pas de notation : en DDI-L, la valeur appartient au
    code, dans sa propriété `value`, pas à la catégorie.

**Exercice 4 (O3).** Les niveaux de la CITE 2011 de votre organisme sont
le graphe SKOS ci-dessous. Les adresses sont inventées pour ce cours :
l'UNESCO publie la CITE 2011, mais pas à ces adresses. Ajoutez le graphe au
graphe RDF de `tests/fixtures/lfs_lifecycle.xml`. Puis, avec un
`CONSTRUCT` SPARQL, ajoutez un `skos:exactMatch` de chaque catégorie dont
le libellé nomme un seul niveau, comme « (ISCED 2) », vers ce niveau.
Affichez chaque lien, trié.

```text
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix isced: <https://example.org/isced2011/> .
isced:levels a skos:ConceptScheme ; skos:prefLabel "ISCED 2011 levels of education"@en .
isced:0 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "0" ; skos:prefLabel "Early childhood education"@en .
isced:1 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "1" ; skos:prefLabel "Primary education"@en .
isced:2 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "2" ; skos:prefLabel "Lower secondary education"@en .
isced:3 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "3" ; skos:prefLabel "Upper secondary education"@en .
isced:4 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "4" ; skos:prefLabel "Post-secondary non-tertiary education"@en .
isced:5 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "5" ; skos:prefLabel "Short-cycle tertiary education"@en .
isced:6 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "6" ; skos:prefLabel "Bachelor's or equivalent level"@en .
isced:7 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "7" ; skos:prefLabel "Master's or equivalent level"@en .
isced:8 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "8" ; skos:prefLabel "Doctoral or equivalent level"@en .
```

Résultat attendu :

```text
urn:ddi:example.nso:cat-education-2:1 exactMatch https://example.org/isced2011/2
urn:ddi:example.nso:cat-education-3:1 exactMatch https://example.org/isced2011/3
urn:ddi:example.nso:cat-education-4:1 exactMatch https://example.org/isced2011/4
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import iter_graph
    from ddigraph.rdf.writer import build_graph

    PUBLISHED = """
    @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
    @prefix isced: <https://example.org/isced2011/> .
    isced:levels a skos:ConceptScheme ; skos:prefLabel "ISCED 2011 levels of education"@en .
    isced:0 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "0" ; skos:prefLabel "Early childhood education"@en .
    isced:1 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "1" ; skos:prefLabel "Primary education"@en .
    isced:2 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "2" ; skos:prefLabel "Lower secondary education"@en .
    isced:3 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "3" ; skos:prefLabel "Upper secondary education"@en .
    isced:4 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "4" ; skos:prefLabel "Post-secondary non-tertiary education"@en .
    isced:5 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "5" ; skos:prefLabel "Short-cycle tertiary education"@en .
    isced:6 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "6" ; skos:prefLabel "Bachelor's or equivalent level"@en .
    isced:7 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "7" ; skos:prefLabel "Master's or equivalent level"@en .
    isced:8 a skos:Concept ; skos:inScheme isced:levels ; skos:notation "8" ; skos:prefLabel "Doctoral or equivalent level"@en .
    """

    graph = build_graph(iter_graph("tests/fixtures/lfs_lifecycle.xml"))
    graph.parse(data=PUBLISHED, format="turtle")

    links = graph.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    CONSTRUCT { ?category skos:exactMatch ?level }
    WHERE {
      ?category a skos:Concept ; skos:prefLabel ?label .
      ?level skos:inScheme <https://example.org/isced2011/levels> ; skos:notation ?code .
      FILTER (CONTAINS(STR(?label), CONCAT("(ISCED ", ?code, ")")))
    }
    """)
    for category, match, level in sorted(links):
        graph.add((category, match, level))
        print(category, "exactMatch", level)
    ```

    <!-- output -->

    ```text
    urn:ddi:example.nso:cat-education-2:1 exactMatch https://example.org/isced2011/2
    urn:ddi:example.nso:cat-education-3:1 exactMatch https://example.org/isced2011/3
    urn:ddi:example.nso:cat-education-4:1 exactMatch https://example.org/isced2011/4
    ```

    ddigraph n'écrit aucun `skos:exactMatch` : relier, c'est votre
    décision, donc c'est à vous de le construire. Le premier cycle du
    secondaire, le deuxième cycle du secondaire et le post-secondaire non
    supérieur correspondent chacun à un niveau. « Primary or less
    (ISCED 0-1) » et « Tertiary (ISCED 5-8) » couvrent plusieurs niveaux :
    ce ne sont pas des correspondances exactes, et le filtre les saute.
    SKOS a `skos:narrowMatch` pour elles : « Tertiary » est plus large que
    le niveau 6. Ce lien est aussi un jugement : c'est à une personne de le
    faire.

**Exercice 5 (O4).** Dans le graphe RDF de
`tests/fixtures/lfs_correspondence.xml`, comptez les cartes de concepts de
chaque `xkos:Correspondence`. Employez `COUNT` et `GROUP BY`.

Résultat attendu :

```text
urn:ddi:example.nso:age-lfs-broad:1 6
urn:ddi:example.nso:isced1997-2011:1 9
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import iter_graph
    from ddigraph.rdf.writer import build_graph

    graph = build_graph(iter_graph("tests/fixtures/lfs_correspondence.xml"))
    rows = graph.query("""
    PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
    SELECT ?correspondence (COUNT(?map) AS ?maps) WHERE {
      ?correspondence a xkos:Correspondence ; xkos:madeOf ?map .
    }
    GROUP BY ?correspondence
    ORDER BY ?correspondence
    """)
    for row in rows:
        print(row.correspondence, row.maps)
    ```

    <!-- output -->

    ```text
    urn:ddi:example.nso:age-lfs-broad:1 6
    urn:ddi:example.nso:isced1997-2011:1 9
    ```

    La première est une correspondance de systèmes de concepts : une carte
    par groupe d'âge. La seconde est une table de correspondance avec neuf
    cartes pour huit niveaux de la CITE 1997, puisque 5A apparaît deux
    fois. Les deux sortes tiennent leurs cartes par `HAS_CONCEPT_MAP` : les
    deux sont donc `xkos:madeOf` de leurs cartes.

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi un code d'une liste DDI 3.3 est-il un nœud à part entière, alors qu'un code d'une liste DDI 3.1 ne l'est pas ?"
    **A.** ddigraph crée un nœud pour chaque élément XML.

    **B.** Un code DDI 3.3 a son propre identifiant, et un élément qui a sa propre identité est un nœud.

    **C.** Les codes DDI 3.3 ont toujours une valeur, et les valeurs demandent des nœuds.

    **D.** L'option `--flavor lifecycle` transforme les codes en nœuds.

    ??? success "Réponse"
        **B.** C'est l'identité qui décide, comme au module 4. C est
        tentant, puisqu'un code a bien une valeur, mais un code DDI 3.1 en
        a une aussi, et il reste une partie de sa liste. A est faux : un
        code sans identifiant n'est pas un nœud.

???+ question "Question 2 (O2) : `MATCH (cl:CodeList)-[:HAS_CATEGORY]->(cat) RETURN cat.label` ne renvoie aucune ligne sur un fichier DDI 3.3 qui a des listes de codes. Quelle est la raison la plus probable ?"
    **A.** Le fichier a été chargé sans `--replace`.

    **B.** Les catégories sont des nœuds provisoires.

    **C.** Chaque code a un identifiant : l'arête `HAS_CATEGORY` part donc du `Code`, une étape `CONTAINS` sous la liste de codes.

    **D.** Neo4j a besoin de `HAS_CATEGORY*`, avec une étoile.

    ??? success "Réponse"
        **C.** Employez `(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)`.
        B est tentant quand une requête ne renvoie rien, mais un nœud
        provisoire serait quand même trouvé. D suivrait des chaînes de
        catégories, qui n'existent pas.

???+ question "Question 3 (O3) : Dans la forme SKOS d'une liste de codes DDI 3.3, quel nœud est le `skos:Concept` du schéma ?"
    **A.** Le `Code`, avec la catégorie comme libellé.

    **B.** La `Category`, qui est `skos:inScheme` de la liste de codes.

    **C.** Le code et la catégorie, chacun dans le schéma.

    **D.** Aucun : SKOS ne sait pas décrire une liste de codes avec des codes.

    ??? success "Réponse"
        **B.** Un code DDI-L ne reçoit pas de classe SKOS. Sa catégorie est
        le concept, et c'est elle qui porte le libellé. A est tentant, car
        dans le graphe le code est le nœud voisin de la liste, mais SKOS le
        saute. Les triplets `ddigraph:contains` et `ddigraph:hasCategory`
        gardent le code pour qui en a besoin.

???+ question "Question 4 (O3) : Vous voulez dire à un partenaire que votre catégorie signifie la même chose qu'un poste de sa classification publiée. Que vous donne ddigraph ?"
    **A.** Un triplet `skos:exactMatch`, écrit par l'export quand les libellés concordent.

    **B.** Rien pour le lien lui-même : vous ajoutez `skos:exactMatch` vous-même, par exemple avec un `CONSTRUCT` SPARQL.

    **C.** Une relation `MATCHES` dans Neo4j.

    **D.** La propriété `external_references`, écrite en `skos:exactMatch`.

    ??? success "Réponse"
        **B.** Dire que deux choses ont le même sens est un jugement :
        ddigraph ne le devine pas. D est tentant, mais les références
        externes s'écrivent comme une seule `rdf:List` sous
        `ddigraph:externalReferences`, car une référence n'affirme pas
        l'identité.

???+ question "Question 5 (O4) : Dans `lfs_correspondence.xml`, la table de correspondance de la CITE a une arête `HAS_SOURCE`, et chaque carte de concepts aussi. Lesquelles deviennent `xkos:sourceConcept` ?"
    **A.** Toutes.

    **B.** Seulement celle de la table, puisque la table est la correspondance.

    **C.** Seulement celles des cartes, puisque seule leur source est un concept ; la source de la table est un niveau.

    **D.** Aucune : XKOS n'a pas de terme pour la source.

    ??? success "Réponse"
        **C.** `xkos:sourceConcept` doit pointer vers un concept. La source
        de la table est un niveau, « ISCED 1997 levels » : elle ne garde
        que `ddigraph:hasSource`. A est tentant, car le type d'arête est le
        même, mais le terme publié dépend du point de départ de l'arête.

???+ question "Question 6 (O4) : Un outil lit votre export et demande le `xkos:depth` de chaque niveau. Que lui répondez-vous ?"
    **A.** Lisez `xkos:depth` sur chaque `xkos:ClassificationLevel`.

    **B.** ddigraph n'écrit ni `xkos:depth`, ni `xkos:levels`, ni `xkos:classifiedUnder` ; on atteint les membres d'un niveau par `ddigraph:groups` ou d'autres arêtes `ddigraph:`.

    **C.** Comptez les étapes `skos:inScheme` depuis le sommet.

    **D.** La profondeur est le `ddigraph:ordinal` du niveau.

    ??? success "Réponse"
        **B.** ddigraph fait correspondre la classe du niveau, pas le reste
        du modèle de niveaux XKOS. A est ce qu'offrirait un export XKOS
        complet, d'où la tentation. La page
        [SKOS et XKOS](../advanced/skos-xkos.md) liste ce qui n'est pas
        couvert.

---

## Vérifiez vos acquis

- [ ] Je sais décrire comment une liste de codes, ses codes et ses catégories forment un graphe dans chaque variante DDI, et pourquoi un code DDI 3.2 ou 3.3 est un nœud à part entière. (O1)
- [ ] Je sais trouver les catégories d'une liste de codes, que ses codes aient un identifiant ou non, avec le chemin `CONTAINS*0..1` puis `HAS_CATEGORY`, en Python et en Cypher. (O2)
- [ ] Je sais interroger la forme SKOS d'une liste de codes, et relier ses catégories à une classification publiée. (O3)
- [ ] Je sais lire la forme XKOS d'une classification : ses correspondances, leurs paires de concepts et ses niveaux. (O4)

---

Suivant : [Module 10 : Une requête, plusieurs moteurs](module-10-one-query-many-engines.md)
