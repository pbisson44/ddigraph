---
description: >-
  Module 21 du cours ddigraph : garder le graphe DDI dans un triplestore
  Oxigraph, l'interroger en SPARQL, le vérifier avec des formes SHACL et le relire.
---

# Module 21 : RDF et SPARQL avec Oxigraph

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Ouvrir une `OxigraphLens` en mémoire ou dans un dossier, y écrire un fichier DDI, puis relire ou purger un jeu de données.
    - **O2.** Interroger le dépôt en SPARQL avec `lens.store.query`, et y exécuter une requête `ddigraph.query` avec `run`, en lisant le SPARQL qu'écrit `to_sparql`.
    - **O3.** Produire des formes SHACL avec `ddigraph shapes` ou `shapes_graph(flavor=)`, et vérifier un export avec pyshacl ou `ddigraph validate`.
    - **O4.** Relire un fichier RDF dans le graphe de ddigraph avec `read_graph`.
    - **O5.** Prévoir ce qu'Oxigraph fait d'une étiquette de langue, et quelles étiquettes il refuse.

**Prérequis :** [Module 8](module-08-linked-data.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur. Oxigraph tourne dans Python. Installez les extras `oxigraph` et `shacl`. Les onglets Neo4j, facultatifs, demandent Neo4j 5 comme au module 7.

**Nouveau dans ce module :** `OxigraphLens`, `lens.store.query`, `lens.store.update`, `lens.store.dump`, `ddigraph.query.run`, `to_sparql`, `ddigraph shapes`, `shapes_graph`, `ddigraph validate FICHIER.ttl`, `read_graph`, `bcp47_case`

---

## 1. Un dépôt RDF qui parle SPARQL

Au module 8, vous avez exporté un fichier DDI en Turtle et vous l'avez
interrogé avec rdflib. rdflib relit tout le fichier en mémoire à chaque
démarrage. Pour un petit fichier, c'est très bien. Pour de nombreux
fichiers, ou pour un graphe que l'on conserve, il faut un **triplestore** :
une base de données pour le RDF. Il garde les triplets, les indexe et
répond aux requêtes SPARQL.

[Oxigraph](https://github.com/oxigraph/oxigraph) est un triplestore petit
et rapide. Il tourne dans votre processus Python, en mémoire ou dans un
dossier : pas besoin de serveur. Installez-le avec les extras de ce
module :

```bash
pip install "ddigraph[oxigraph,shacl]"
```

ddigraph parle à Oxigraph par une **lentille**. Dans ddigraph, une
lentille est un moteur qui sait écrire le graphe et le relire. La lentille
Oxigraph écrit les mêmes triplets qu'un export Turtle. Elle les range dans
le **graphe par défaut** du dépôt, le seul graphe sans nom. Un dépôt
peut aussi contenir des graphes nommés, mais la lentille ne les lit ni ne
les modifie jamais.

Ce module utilise l'enquête d'exemple du cours, une Enquête sur la
population active du troisième trimestre de 2025. Écrivez son fichier
Codebook dans un dépôt en mémoire :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens

lens = OxigraphLens()  # pas de dossier : le dépôt vit en mémoire
stream = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m21-codebook")
result = lens.write(stream, dataset_id="m21-codebook")
print(result.nodes, "nodes,", result.relationships, "relationships")
print(len(lens.store), "triples in the store")
```

Résultat attendu :

<!-- output -->

```text
80 nodes, 48 relationships
1343 triples in the store
```

`ir.parse` lit le fichier dans le flux de graphe de ddigraph, le même flux
que tous les moteurs écrivent. Un fichier Codebook exige un `dataset_id`,
car ses identifiants n'ont de sens qu'à l'intérieur d'un fichier.
`lens.store` est le `Store` d'Oxigraph lui-même. Les 80 nœuds deviennent
1343 triplets : les types, les propriétés, et les fiches qui permettent à
ddigraph de reconstruire le graphe à l'identique.

## 2. Un dépôt dans un dossier

Donnez un dossier à `OxigraphLens` et le dépôt vit sur le disque. Il
est toujours là quand votre programme se termine. Le script ci-dessous
lance Python deux fois. La première exécution écrit l'enquête deux fois :
en Codebook et en DDI-Lifecycle, deux jeux de données. La seconde rouvre
le même dossier, y retrouve les triplets, purge un jeu de données et relit
l'autre :

<!-- runnable -->

```bash
python - <<'PY'
from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens

lens = OxigraphLens("m21-store")  # créé s'il n'existe pas
for path, dataset_id in [
    ("tests/fixtures/lfs_codebook.xml", "m21-codebook"),
    ("tests/fixtures/lfs_lifecycle.xml", "m21-survey"),
]:
    lens.write(ir.parse(path, dataset_id=dataset_id), dataset_id=dataset_id)
print("first run:", len(lens.store), "triples")
PY
python - <<'PY'
from ddigraph.lens.oxigraph import OxigraphLens

lens = OxigraphLens("m21-store")
print("second run:", len(lens.store), "triples")
print(lens.purge("m21-survey"), "nodes purged")
nodes = [node for chunk in lens.read(dataset_id="m21-codebook") for node in chunk.nodes]
print(len(nodes), "nodes read from m21-codebook")
print(len(lens.store), "triples left")
PY
```

Résultat attendu :

<!-- output -->

```text
first run: 3449 triples
second run: 3449 triples
87 nodes purged
80 nodes read from m21-codebook
1343 triples left
```

`purge` retire un jeu de données et garde tout nœud qu'un autre jeu de
données contient aussi. `read` rend le jeu de données sous la forme du
flux qu'avait produit `ir.parse`. Ce sont les mêmes appels pour toutes les
lentilles de ddigraph.

Deux choses à savoir sur un dépôt dans un dossier :

- **Un seul utilisateur à la fois.** Tant qu'une lentille garde le dossier
  ouvert, elle tient un verrou. Une deuxième
  `OxigraphLens("m21-store")`, dans le même programme ou dans un autre,
  lève `OSError`. Fermez le premier programme avant de rouvrir le dossier.
- **Chaque appel copie le graphe.** Une écriture, une lecture ou une purge
  copie le graphe par défaut en mémoire, y fait le changement et ne
  réécrit que ce qui a changé. Un appel ralentit donc à mesure que le
  dépôt grossit : quelques secondes à 100 000 triplets. Pour remplir un
  gros dépôt, exportez du Turtle avec `ddigraph export` et chargez le
  fichier avec `Store.load`, le chargeur d'Oxigraph. La page
  [RDF](../backends/rdf.md#le-garder-dans-oxigraph) en dit plus.

## 3. Interroger le dépôt en SPARQL

SPARQL est le langage de requête du RDF. Une requête décrit un motif de
triplets, avec des `?variables` aux places à remplir. `lens.store.query`
l'exécute et rend une solution par correspondance. Chaque valeur d'une
solution est un terme Oxigraph, et `.value` en donne le texte.

La première requête liste chaque variable du fichier Codebook avec son
concept. Elle emploie les termes de DISCO, le vocabulaire RDF de la DDI
Alliance, et ceux de SKOS. L'onglet Neo4j pose la même question à Neo4j
en Cypher, après y avoir chargé le fichier comme au module 7. Il est
facultatif et suppose un Neo4j en marche :

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.bootstrap()
    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m21-codebook", replace=True)

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(
            """
            MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
            MATCH (v)-[:USES_CONCEPT]->(c:Concept)
            RETURN v.name AS name, c.label AS concept
            ORDER BY name
            """,
            dataset="m21-codebook",
        )
    for record in records:
        print(record["name"], "->", record["concept"])
    ```

    <!-- output -->

    ```text
    AGE -> Demographic characteristics
    AGEGRP -> Demographic characteristics
    EDUC -> Educational attainment
    HOURS -> Working time
    ILOSTAT -> Labour market status
    REGION -> Place of residence
    SEX -> Demographic characteristics
    ```

    Cypher suit l'arête `USES_CONCEPT` du graphe, et lit la propriété
    `label` du concept.

=== "Oxigraph"

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()
    lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m21-codebook"),
        dataset_id="m21-codebook",
    )

    rows = lens.store.query("""
        PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
        PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

        SELECT ?name ?concept
        WHERE {
            ?variable a disco:Variable ;
                      ddigraph:name ?name ;
                      disco:concept ?c .
            ?c skos:prefLabel ?concept .
        }
        ORDER BY ?name
    """)
    for row in rows:
        print(row["name"].value, "->", row["concept"].value)
    ```

    <!-- output -->

    ```text
    AGE -> Demographic characteristics
    AGEGRP -> Demographic characteristics
    EDUC -> Educational attainment
    HOURS -> Working time
    ILOSTAT -> Labour market status
    REGION -> Place of residence
    SEX -> Demographic characteristics
    ```

    SPARQL suit le triplet publié `disco:concept`, et lit le
    `skos:prefLabel` du concept. L'export écrit à la fois le terme publié
    et celui de ddigraph : `ddigraph:usesConcept` marcherait donc aussi.

Les réponses sont les mêmes : c'est un seul graphe, dans deux bases. Dans
le SPARQL, `a` est le raccourci de `rdf:type`. Chaque ligne `PREFIX` donne
un nom court à un espace de noms. `ddigraph.rdf.PREFIXES` contient tous
les préfixes qu'utilise l'export, si vous préférez construire ces lignes
en code.

La seconde requête compte les catégories de chaque liste de codes du
fichier DDI-Lifecycle. Un décompte est un contrôle rapide d'une liste de
codes : une liste d'une seule catégorie serait une erreur. Dans le graphe,
une liste de codes atteint ses catégories en passant par ses codes, quand
ceux-ci ont un identifiant. SKOS est plus simple : chaque catégorie dit à
quelle liste de codes, ou **schéma de concepts**, elle appartient, avec
`skos:inScheme`. Le SPARQL n'a donc besoin que d'un motif, là où Cypher
doit suivre deux chemins :

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.config import Settings

    ddigraph.bootstrap()
    ddigraph.load("tests/fixtures/lfs_lifecycle.xml", dataset_id="m21-survey", replace=True)

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(
            """
            MATCH (cl:CodeList)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
            MATCH (cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
            RETURN cl.label AS code_list, count(cat) AS categories
            ORDER BY code_list
            """,
            dataset="m21-survey",
        )
    for record in records:
        print(record["code_list"], "->", record["categories"])
    ```

    <!-- output -->

    ```text
    Age group -> 6
    Highest level of education -> 5
    Labour force status (ILO) -> 3
    Region -> 5
    Sex -> 2
    Yes or no -> 2
    ```

    `[:CONTAINS*0..1]` fait zéro ou une étape `CONTAINS` : en passant par
    un code qui a un identifiant, comme dans ce fichier, ou directement
    depuis la liste quand le code n'en a pas, comme dans certains
    fichiers DDI 3.1.

=== "Oxigraph"

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()
    lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m21-survey"),
        dataset_id="m21-survey",
    )

    rows = lens.store.query("""
        PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

        SELECT ?list (COUNT(?member) AS ?categories)
        WHERE {
            ?scheme a ddigraph:CodeList ;
                    skos:prefLabel ?list .
            ?member a ddigraph:Category ;
                    skos:inScheme ?scheme .
        }
        GROUP BY ?list
        ORDER BY ?list
    """)
    for row in rows:
        print(row["list"].value, "->", row["categories"].value)
    ```

    <!-- output -->

    ```text
    Age group -> 6
    Highest level of education -> 5
    Labour force status (ILO) -> 3
    Region -> 5
    Sex -> 2
    Yes or no -> 2
    ```

    L'export écrit `skos:inScheme` de chaque catégorie vers sa liste de
    codes, même quand un code avec identifiant se trouve entre les deux.
    Un seul motif couvre donc les deux sortes de codes. `GROUP BY` et
    `COUNT` fonctionnent comme en SQL.

Chaque liste a au moins deux catégories. « Yes or no » en a deux, et trois
questions la partagent : WORK, LOOK et AVAIL.

Une catégorie Codebook garde son code, comme `1` pour Employed, et l'export
l'écrit en `skos:notation`, le terme SKOS d'un code. Cette requête lit les
codes et les catégories de la variable ILOSTAT :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens

lens = OxigraphLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m21-codebook"),
    dataset_id="m21-codebook",
)

rows = lens.store.query("""
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?code ?category
    WHERE {
        ?variable ddigraph:name "ILOSTAT" ;
                  ddigraph:usesCategory ?member .
        ?member skos:notation ?code ;
                skos:prefLabel ?category .
    }
    ORDER BY ?code
""")
for row in rows:
    print(row["code"].value, row["category"].value)
```

Résultat attendu :

<!-- output -->

```text
1 Employed
2 Unemployed
3 Not in the labour force
```

Les trois codes sont la situation d'activité au sens de l'OIT,
l'Organisation internationale du Travail : chaque personne de 15 ans et
plus est dans une seule d'entre elles.

SPARQL sait aussi modifier le dépôt. `lens.store.update` exécute une
mise à jour, comme `DELETE` ou `INSERT`. La section 5 s'en sert pour
casser le graphe exprès.

## 4. Une requête, plusieurs moteurs

Écrire du SPARQL à la main suppose de connaître la façon dont l'export
range le graphe. `ddigraph.query` vous en dispense. Vous écrivez une fois,
en Python, une petite requête typée. `run` la traduit dans le langage du
moteur et rend des lignes simples. La même requête tourne en mémoire, sur
Neo4j, en SQL et sur Oxigraph. Le
[module 10](module-10-one-query-many-engines.md) les montre toutes.

Voici la première question de la section 3, posée par `ddigraph.query` :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens
from ddigraph.query import Query, asc, edge, node, prop, run, to_sparql

lens = OxigraphLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m21-codebook"),
    dataset_id="m21-codebook",
)

query = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    returns=[prop("v", "name"), prop("c", "name")],
    order_by=[asc(prop("v", "name"))],
)
print(to_sparql(query))
for row in run(query, lens):
    print(row)
```

Résultat attendu :

<!-- output -->

```text
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
SELECT (STR(?_p0) AS ?_t0) (LANG(?_p0) AS ?_l0) (STR(?_p1) AS ?_t1) (LANG(?_p1) AS ?_l1) (1 AS ?_row)
WHERE {
  ?v ddigraph:key ?_k_v .
  ?v a ddigraph:Variable .
  ?c ddigraph:key ?_k_c .
  ?c a ddigraph:Concept .
  ?_e0 rdf:subject ?v ; rdf:predicate ddigraph:usesConcept ; rdf:object ?c .
  FILTER(STRSTARTS(STR(?_e0), "urn:ddigraph:relationship:"))
  OPTIONAL { ?v ddigraph:name ?_p0 . FILTER NOT EXISTS { ?v ddigraph:name ?_o0 . FILTER(LANG(?_p0) != "" && (LANG(?_o0) = "" || LCASE(LANG(?_o0)) < LCASE(LANG(?_p0)))) } }
  OPTIONAL { ?c ddigraph:name ?_p1 . FILTER NOT EXISTS { ?c ddigraph:name ?_o1 . FILTER(LANG(?_p1) != "" && (LANG(?_o1) = "" || LCASE(LANG(?_o1)) < LCASE(LANG(?_p1)))) } }
}
ORDER BY ASC(!BOUND(?_t0)) ASC(?_t0) ASC(LCASE(COALESCE(?_l0, ""))) ASC(COALESCE(?_l0, ""))
(Text(value='AGE', lang=None), Text(value='Demographic characteristics', lang=None))
(Text(value='AGEGRP', lang=None), Text(value='Demographic characteristics', lang=None))
(Text(value='EDUC', lang=None), Text(value='Educational attainment', lang=None))
(Text(value='HOURS', lang=None), Text(value='Working time', lang=None))
(Text(value='ILOSTAT', lang=None), Text(value='Labour market status', lang=None))
(Text(value='REGION', lang=None), Text(value='Place of residence', lang=None))
(Text(value='SEX', lang=None), Text(value='Demographic characteristics', lang=None))
```

On retrouve les lignes de la section 3. Lisez maintenant le SPARQL qu'a
écrit `to_sparql`. Il reconnaît chaque nœud à sa classe ddigraph, comme
`ddigraph:Variable`. Il trouve l'arête par son `rdf:Statement`, la fiche
que l'export écrit pour chaque relation, et non par le triplet simple
`ddigraph:usesConcept`. Un triplet simple n'apparaît qu'une fois, même
quand deux relations relient les deux mêmes nœuds. Une fiche apparaît une
fois par relation : tous les moteurs rendent donc le même nombre de
lignes. Les propriétés sont dans des `OPTIONAL`, si bien qu'un nœud sans
`name` donne quand même une ligne. Un texte peut avoir un littéral par
langue : le `FILTER NOT EXISTS` en garde donc un, celui sans langue, ou
sinon celui dont l'étiquette vient en premier dans l'ordre.

La requête est vérifiée pendant sa construction. Une étiquette, un type de
relation ou une propriété qui n'existe pas lève `ValueError`, avec le nom
valide le plus proche.

## 5. Vérifier le graphe avec SHACL

**SHACL** est un langage du W3C pour décrire la forme attendue d'un graphe
RDF. Un jeu de règles est un **graphe de formes**. Un moteur SHACL, comme
pyshacl, confronte un graphe de données à ces formes et signale chaque
nœud qui enfreint une règle.

ddigraph écrit ses propres formes, générées à partir de la même
correspondance que l'export. Chaque forme vérifie un type de nœud : une
seule `ddigraph:key`, au plus une valeur du bon type par propriété (pour
un texte, une par langue), et chaque propriété obligatoire, sauf pour un nœud provisoire. En ligne de
commande :

<!-- runnable -->

```bash
ddigraph export tests/fixtures/lfs_codebook.xml --format turtle -o codebook.ttl \
  --dataset-id m21-codebook
ddigraph shapes -o shapes.ttl --flavor codebook
ddigraph validate codebook.ttl --flavor codebook
```

Résultat attendu :

<!-- output -->

```text
Wrote codebook.ttl
Format: turtle
Nodes: 80  Relationships: 48
Triples: 1343
Wrote shapes.ttl
Flavor: codebook
Triples: 5022
File:   .../codebook.ttl
Shapes: codebook (1343 triples)
Shapes result: conforms
```

`ddigraph validate` voit le fichier `.ttl` et lance SHACL au lieu du
contrôle XSD. Les 1343 triplets sont ceux des données. Passez `--flavor` :
un fichier RDF ne dit pas de quelle saveur DDI il vient, et 21 noms de
types, comme `Category`, existent à la fois en Codebook et en
DDI-Lifecycle, avec d'autres propriétés. Sans `--flavor`, un tel nœud
passe s'il respecte l'une ou l'autre forme.

En Python, `shapes_graph(flavor=)` donne les mêmes formes sous forme de
graphe rdflib, prêt pour pyshacl. Le dépôt contient les mêmes triplets
qu'un export, vous pouvez donc le vérifier lui aussi. Videz son graphe
par défaut dans un fichier Turtle, puis validez. Ce script casse d'abord
le graphe avec une mise à jour SPARQL, pour qu'il y ait quelque chose à
trouver :

<!-- runnable -->

```python
import pyshacl
import rdflib
from pyoxigraph import DefaultGraph, RdfFormat

from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens
from ddigraph.rdf.shacl import shapes_graph

lens = OxigraphLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m21-codebook"),
    dataset_id="m21-codebook",
)
# Retirer la clé de la variable HOURS : chaque nœud doit en avoir exactement une
lens.store.update("""
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    DELETE WHERE { <urn:ddigraph:scoped:m21-codebook:V7> ddigraph:key ?key }
""")
lens.store.dump("m21.ttl", RdfFormat.TURTLE, from_graph=DefaultGraph())

data = rdflib.Graph().parse("m21.ttl", format="turtle")
conforms, results, _text = pyshacl.validate(data, shacl_graph=shapes_graph(flavor="codebook"))
print("conforms:", conforms)
for focus, path in results.query("""
    PREFIX sh: <http://www.w3.org/ns/shacl#>
    SELECT ?focus ?path WHERE { ?r a sh:ValidationResult ; sh:focusNode ?focus ; sh:resultPath ?path }
"""):
    print(focus, path)
```

Résultat attendu :

<!-- output -->

```text
conforms: False
urn:ddigraph:scoped:m21-codebook:V7 https://pbisson44.github.io/ddigraph/ns/1.0/key
```

`pyshacl.validate` rend trois choses : la conformité du graphe, les
résultats sous forme de graphe RDF, et un rapport texte. Le graphe des
résultats est du RDF : vous le lisez donc aussi en SPARQL. Chaque résultat
nomme le **nœud focal** qui enfreint une règle et le **chemin**, le
prédicat visé par la règle. Ici, le nœud focal est HOURS, la variable
d'identifiant `V7` dans le fichier.

Les formes vérifient chaque nœud isolément. Elles ne vérifient pas vers
quoi pointe une arête. Le [module 6](module-06-validation.md) présente
les autres contrôles.

## 6. Relire le RDF

Le RDF peut aussi revenir. `read_graph` lit le Turtle, le JSON-LD, le
N-Triples ou le RDF/XML écrit par ddigraph, et rend le même flux
qu'`ir.parse`. Un graphe peut donc voyager en Turtle et revenir sous forme
de nœuds et d'arêtes.

Un fichier peut contenir plusieurs jeux de données, comme le ferait un
vidage du dépôt de la section 2. `read_graph` doit alors savoir lequel
vous voulez :

<!-- runnable -->

```python
from pyoxigraph import DefaultGraph, RdfFormat

from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens
from ddigraph.rdf.reader import read_graph

lens = OxigraphLens()
for path, dataset_id in [
    ("tests/fixtures/lfs_codebook.xml", "m21-codebook"),
    ("tests/fixtures/lfs_lifecycle.xml", "m21-survey"),
]:
    lens.write(ir.parse(path, dataset_id=dataset_id), dataset_id=dataset_id)
lens.store.dump("both.ttl", RdfFormat.TURTLE, from_graph=DefaultGraph())

try:
    list(read_graph("both.ttl"))
except ValueError as error:
    print("ValueError:", error)

nodes = [node for chunk in read_graph("both.ttl", dataset_id="m21-survey") for node in chunk.nodes]
print(len(nodes), "nodes:", sorted({node.label for node in nodes}))
```

Résultat attendu :

<!-- output -->

```text
ValueError: both.ttl holds 2 datasets ['m21-codebook', 'm21-survey']; name the one to read with dataset_id
87 nodes: ['Category', 'Code', 'CodeList', 'Concept', 'Dataset', 'IfThenElse', 'Instrument', 'QuestionConstruct', 'QuestionItem', 'Sequence', 'Universe', 'Variable']
```

`read_graph` ne lit que ce que ddigraph a écrit. Il tire l'identité de
chaque nœud de son IRI et chaque arête de son `rdf:Statement`. Il ne
devine jamais. Un fichier sans jeu de données, ou une clé qui ne
correspond pas à son IRI, lève `ValueError`. Vous pouvez aussi charger un
tel fichier directement dans Neo4j avec `ddigraph load survey.ttl`, comme
au module 8.

## 7. Les étiquettes de langue dans Oxigraph

Un texte RDF peut porter une **étiquette de langue**, comme
`"Employed"@en-CA`. La casse n'y compte pas : `EN-ca` et `en-CA` sont la
même étiquette. Oxigraph range toutes les étiquettes en minuscules. Quand
la lentille relit un texte, elle écrit l'étiquette dans la casse que
recommande BCP 47, la norme des étiquettes de langue : `en-CA`, `zh-Hant`.
rdflib, lui, garde l'étiquette telle qu'elle a été écrite.

Le script ci-dessous donne à la catégorie Employed du fichier DDI-L un
libellé étiqueté `EN-ca`, à la place de `en`. Il écrit le fichier dans une
lentille rdflib et dans la lentille Oxigraph, relit les deux, puis demande
l'étiquette à SPARQL :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens, bcp47_case
from ddigraph.lens.rdf import RDFLens

xml = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
english = '<r:Content xml:lang="en">Employed</r:Content>'
labelled = '<r:Content xml:lang="EN-ca">Employed</r:Content>'
Path("tagged.xml").write_text(xml.replace(english, labelled))

for lens in (RDFLens(), OxigraphLens()):
    lens.write(ir.parse("tagged.xml", dataset_id="m21-tags"), dataset_id="m21-tags")
    for chunk in lens.read(dataset_id="m21-tags"):
        for node in chunk.nodes:
            if node.label == "Category" and node.properties["label"].value == "Employed":
                print(type(lens).__name__, "reads", node.properties["label"])

rows = lens.store.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT (LANG(?label) AS ?tag)
    WHERE { ?category a skos:Concept ; skos:prefLabel ?label . FILTER(STR(?label) = "Employed") }
""")
print("SPARQL LANG():", [row["tag"].value for row in rows])
print("bcp47_case:", bcp47_case("EN-ca"))
```

Résultat attendu :

<!-- output -->

```text
RDFLens reads Text(value='Employed', lang='EN-ca')
OxigraphLens reads Text(value='Employed', lang='en-CA')
SPARQL LANG(): ['en-ca']
bcp47_case: en-CA
```

Une étiquette déjà dans la casse recommandée, comme `en-CA` ou `fr`, se
relit donc telle que vous l'avez écrite. Une étiquette dans une autre
casse revient dans la casse recommandée. Dans le dépôt, SPARQL voit la
forme en minuscules. C'est pour cela que `ddigraph.query` compare les
étiquettes de langue en minuscules.

Oxigraph est aussi plus strict que DDI. Le type `xs:language` de DDI
admet des étiquettes qui ne sont pas du BCP 47 valide, comme `en-a`.
Oxigraph les refuse : l'écriture lève `ValueError`, et le dépôt ne
change pas. L'exercice 4 en essaie une.

---

## Exercices

!!! example "Mise en situation"
    Votre équipe tient les métadonnées DDI-CDI de l'Enquête sur la
    population active. Un groupe de données liées les veut dans un
    triplestore qu'il pourra interroger en SPARQL, et vérifiées avant de
    s'y fier.

**Exercice 1 (O1, O2).** Écrivez `tests/fixtures/lfs_cdi.xml`, l'enquête
en DDI-CDI, dans un dépôt sur disque `m21-cdi-store`, comme jeu de données
`m21-cdi`. Puis, dans une seconde exécution de Python, rouvrez le dossier
et comptez les nœuds de chaque classe ddigraph en une seule requête
SPARQL, les plus nombreux d'abord. Laissez de côté les fiches
`Membership`.

Résultat attendu :

```text
CDICategory 21
CDICode 21
CDIGenericEntity 21
...
Dataset 1
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    python - <<'PY'
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens("m21-cdi-store")
    lens.write(ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="m21-cdi"), dataset_id="m21-cdi")
    PY
    python - <<'PY'
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens("m21-cdi-store")
    rows = lens.store.query("""
        PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
        SELECT ?class (COUNT(?node) AS ?n)
        WHERE {
            ?node a ?class .
            FILTER(STRSTARTS(STR(?class), STR(ddigraph:)))
            FILTER(?class != ddigraph:Membership)
        }
        GROUP BY ?class
        ORDER BY DESC(?n) ?class
    """)
    for row in rows:
        print(row["class"].value.removeprefix("https://pbisson44.github.io/ddigraph/ns/1.0/"), row["n"].value)
    PY
    ```

    <!-- output -->

    ```text
    CDICategory 21
    CDICode 21
    CDIGenericEntity 21
    CDIInstanceVariable 7
    CDIValueDomain 7
    CDICodeList 5
    CDIConcept 5
    CDIAgent 1
    CDIConceptSystem 1
    CDIUnitType 1
    Dataset 1
    ```

    La seconde exécution retrouve les triplets parce que le dépôt vit
    dans le dossier. Chaque nœud porte sa classe ddigraph : un seul
    `GROUP BY` suffit pour les compter. Le filtre écarte les fiches
    `ddigraph:Membership`, qui disent quel jeu de données contient chaque
    nœud mais ne sont pas des nœuds. Les nombres se lisent comme
    l'enquête : 21 codes, chacun avec sa catégorie et sa notation, l'entité
    générique qui porte la valeur du code ; 7 variables, chacune avec son
    domaine de valeurs ; 5 listes de codes.

**Exercice 2 (O2).** `tests/fixtures/lfs_correspondence.xml` contient une
table de correspondance DDI-CDI. Elle fait passer les niveaux de la CITE
1997, la classification de l'éducation (ISCED en anglais), à ceux de la
CITE 2011. Chaque lien de la table, un `CDIConceptMap`, a une catégorie
source (`HAS_SOURCE`) et une catégorie cible (`HAS_TARGET`). Écrivez une
requête `ddigraph.query` qui rend le nom de la catégorie source et de la
catégorie cible de chaque lien, triés, et exécutez-la sur un dépôt
Oxigraph.

Résultat attendu :

```text
('0 Pre-primary', '0 Early childhood education')
...
('6 Advanced research (second stage of tertiary)', '8 Doctoral or equivalent')
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.query import Query, asc, edge, node, prop, run

    lens = OxigraphLens()
    lens.write(
        ir.parse("tests/fixtures/lfs_correspondence.xml", dataset_id="m21-isced"),
        dataset_id="m21-isced",
    )

    query = Query(
        match=[
            node("map", "CDIConceptMap"),
            node("source", "CDICategory"),
            node("target", "CDICategory"),
            edge("map", "HAS_SOURCE", "source"),
            edge("map", "HAS_TARGET", "target"),
        ],
        returns=[prop("source", "name"), prop("target", "name")],
        order_by=[asc(prop("source", "name")), asc(prop("target", "name"))],
    )
    for row in run(query, lens):
        print(row)
    ```

    <!-- output -->

    ```text
    (Text(value='0 Pre-primary', lang=None), Text(value='0 Early childhood education', lang=None))
    (Text(value='1 Primary', lang=None), Text(value='1 Primary', lang=None))
    (Text(value='2 Lower secondary', lang=None), Text(value='2 Lower secondary', lang=None))
    (Text(value='3 Upper secondary', lang=None), Text(value='3 Upper secondary', lang=None))
    (Text(value='4 Post-secondary non-tertiary', lang=None), Text(value='4 Post-secondary non-tertiary', lang=None))
    (Text(value='5A Tertiary, theory-based (first stage)', lang=None), Text(value="6 Bachelor's or equivalent", lang=None))
    (Text(value='5A Tertiary, theory-based (first stage)', lang=None), Text(value="7 Master's or equivalent", lang=None))
    (Text(value='5B Tertiary, practical (first stage)', lang=None), Text(value='5 Short-cycle tertiary', lang=None))
    (Text(value='6 Advanced research (second stage of tertiary)', lang=None), Text(value='8 Doctoral or equivalent', lang=None))
    ```

    Deux motifs d'arête partent du même lien : l'un vers sa source, l'autre
    vers sa cible. `run` écrit le SPARQL à votre place, avec un motif
    `rdf:Statement` par arête. Le niveau 5A donne deux lignes : la CITE
    2011 l'a scindé en licence et en master. L'autre correspondance du
    fichier relie des groupes d'âge, qui sont des concepts et non des
    catégories : les étiquettes de `node()` la laissent de côté. L'export
    écrit aussi chaque lien avec les termes XKOS, `xkos:sourceConcept` et
    `xkos:targetConcept`, pour les outils qui lisent XKOS.

**Exercice 3 (O3).** Exportez `tests/fixtures/lfs_lifecycle.xml` en
Turtle. Avec rdflib, donnez à la question HOURS un second `ddigraph:name`
anglais, `USUAL_HOURS` avec l'étiquette `en`. Enregistrez le fichier sous
`broken.ttl`, et vérifiez-le avec `ddigraph validate`. Affichez aussi le
code de sortie.

Résultat attendu :

```text
File:   .../broken.ttl
Shapes: lifecycle (2107 triples)
Shapes result: does not conform (1 result(s))
  urn:ddi:example.nso:q-hours:1 https://pbisson44.github.io/ddigraph/ns/1.0/name: More than one String shares the same Language
exit code: 1
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    ddigraph export tests/fixtures/lfs_lifecycle.xml --format turtle -o survey.ttl > /dev/null
    python - <<'PY'
    import rdflib

    name = rdflib.URIRef("https://pbisson44.github.io/ddigraph/ns/1.0/name")
    graph = rdflib.Graph().parse("survey.ttl", format="turtle")
    graph.add((rdflib.URIRef("urn:ddi:example.nso:q-hours:1"), name, rdflib.Literal("USUAL_HOURS", lang="en")))
    graph.serialize("broken.ttl", format="turtle")
    PY
    ddigraph validate broken.ttl --flavor lifecycle || echo "exit code: $?"
    ```

    <!-- output -->

    ```text
    File:   .../broken.ttl
    Shapes: lifecycle (2107 triples)
    Shapes result: does not conform (1 result(s))
      urn:ddi:example.nso:q-hours:1 https://pbisson44.github.io/ddigraph/ns/1.0/name: More than one String shares the same Language
    exit code: 1
    ```

    Une forme admet une valeur par langue pour un texte, et la question a
    maintenant deux noms anglais. `ddigraph validate` sort avec le code 1
    quand le fichier n'est pas conforme : un script ou une tâche d'intégration
    continue peut donc s'arrêter là-dessus.

**Exercice 4 (O5).** Prévoyez, puis vérifiez : écrivez le libellé de la
catégorie Employed de `tests/fixtures/lfs_lifecycle.xml` avec chacune des
étiquettes `fr`, `FR-ca`, `zh-hant-tw` et `en-a` dans un nouveau dépôt
Oxigraph. Affichez l'étiquette relue pour chacune, ou l'erreur.

Résultat attendu :

```text
fr -> fr
FR-ca -> fr-CA
zh-hant-tw -> zh-Hant-TW
en-a -> ValueError
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    xml = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    english = '<r:Content xml:lang="en">Employed</r:Content>'
    for tag in ["fr", "FR-ca", "zh-hant-tw", "en-a"]:
        labelled = f'<r:Content xml:lang="{tag}">Employed</r:Content>'
        Path("tagged.xml").write_text(xml.replace(english, labelled))
        lens = OxigraphLens()
        try:
            lens.write(ir.parse("tagged.xml", dataset_id="m21-tags"), dataset_id="m21-tags")
        except ValueError:
            print(tag, "-> ValueError")
            continue
        for chunk in lens.read(dataset_id="m21-tags"):
            for node in chunk.nodes:
                if node.label == "Category" and node.properties["label"].value == "Employed":
                    print(tag, "->", node.properties["label"].lang)
    ```

    <!-- output -->

    ```text
    fr -> fr
    FR-ca -> fr-CA
    zh-hant-tw -> zh-Hant-TW
    en-a -> ValueError
    ```

    Oxigraph garde chaque étiquette en minuscules, et la lentille la rend
    dans la casse recommandée : une région de deux lettres en majuscules,
    une écriture de quatre lettres avec une majuscule initiale. DDI admet
    `en-a`, mais ce n'est pas du BCP 47 valide : Oxigraph le refuse et
    l'écriture ne change rien.

**Exercice 5 (O3, O4).** Écrivez les fichiers Codebook et DDI-L de
l'enquête dans un même dépôt, comme `m21-codebook` et `m21-survey`, puis
videz-le dans un fichier Turtle. Relisez chaque jeu de données avec
`read_graph`, écrivez-le dans une lentille rdflib, et vérifiez ce graphe
avec les formes de sa propre saveur. Affichez le jeu de données, son
nombre de nœuds et sa conformité.

Résultat attendu :

```text
m21-codebook 80 True
m21-survey 87 True
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import pyshacl
    from pyoxigraph import DefaultGraph, RdfFormat

    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.rdf import RDFLens
    from ddigraph.rdf.reader import read_graph
    from ddigraph.rdf.shacl import shapes_graph

    datasets = {
        "m21-codebook": ("tests/fixtures/lfs_codebook.xml", "codebook"),
        "m21-survey": ("tests/fixtures/lfs_lifecycle.xml", "lifecycle"),
    }
    lens = OxigraphLens()
    for dataset_id, (path, _flavor) in datasets.items():
        lens.write(ir.parse(path, dataset_id=dataset_id), dataset_id=dataset_id)
    lens.store.dump("both.ttl", RdfFormat.TURTLE, from_graph=DefaultGraph())

    for dataset_id, (_path, flavor) in datasets.items():
        chunks = list(read_graph("both.ttl", dataset_id=dataset_id))
        one = RDFLens()
        one.write(chunks, dataset_id=dataset_id)
        conforms, _results, _text = pyshacl.validate(one.graph, shacl_graph=shapes_graph(flavor=flavor))
        print(dataset_id, sum(len(chunk.nodes) for chunk in chunks), conforms)
    ```

    <!-- output -->

    ```text
    m21-codebook 80 True
    m21-survey 87 True
    ```

    Un fichier peut mêler les saveurs, mais chaque jeu de données n'en a
    qu'une. Séparer les jeux de données permet de vérifier chacun avec
    toutes les formes de sa saveur, ce qui est plus strict que les formes
    toutes saveurs qu'exigerait un fichier mixte.

---

## Quiz

???+ question "Question 1 (O1) : un notebook garde le dépôt `m21-store` ouvert dans une lentille. Vous lancez un script qui ouvre le même dossier. Que se passe-t-il ?"
    **A.** Le script voit le dépôt tel qu'il était à l'ouverture par le notebook.

    **B.** Le script lève `OSError`, car le notebook tient le verrou du dossier.

    **C.** Le script ouvre un second dépôt, vide, à côté du premier.

    **D.** Les deux fonctionnent, et le dernier à écrire l'emporte.

    ??? success "Réponse"
        **B.** Un dépôt sur disque ne s'ouvre qu'à un endroit à la fois.
        Le verrou protège les fichiers contre deux écrivains. A paraît
        plausible, car une base de données donne souvent un instantané à
        chaque lecteur, mais Oxigraph refuse net la seconde ouverture.
        Fermez la lentille du notebook, ou arrêtez son noyau, avant de
        lancer le script.

???+ question "Question 2 (O2) : pourquoi le SPARQL de `to_sparql` trouve-t-il une relation par son `rdf:Statement`, et non par le triplet simple `ddigraph:usesConcept` ?"
    **A.** Le triplet simple n'est pas dans le dépôt ; seules les fiches y sont.

    **B.** Oxigraph ne sait pas chercher un triplet dont le prédicat est dans l'espace de noms ddigraph.

    **C.** Une fiche existe une fois par relation : la requête rend donc une ligne par relation, comme les autres moteurs.

    **D.** Les fiches se trouvent plus vite que les triplets simples.

    ??? success "Réponse"
        **C.** Un triplet simple est un fait : il n'apparaît qu'une fois,
        quel que soit le nombre de relations qui l'énoncent. Deux relations
        `USES_CONCEPT` entre les deux mêmes nœuds feraient un seul triplet
        mais deux fiches, et deux lignes dans Neo4j. A est tentant, mais
        l'export écrit les deux : le triplet simple pour les autres outils,
        et la fiche pour que ddigraph puisse compter et ordonner les
        relations.

???+ question "Question 3 (O3) : un fichier Turtle contient un jeu de données Codebook et un jeu DDI-L. `ddigraph validate both.ttl --flavor lifecycle` signale plus de 100 résultats, alors que chaque jeu est conforme seul. Pourquoi ?"
    **A.** Le fichier est abîmé : vider un dépôt perd des triplets.

    **B.** Les formes Lifecycle vérifient aussi les nœuds Codebook, et des types Codebook comme `Concept` y ont d'autres propriétés.

    **C.** `--flavor` ne marche que sur des fichiers XML DDI.

    **D.** Deux jeux de données dans un même fichier échouent toujours à SHACL.

    ??? success "Réponse"
        **B.** Une forme vise une classe ddigraph, comme
        `ddigraph:Concept`, quel que soit le jeu de données du nœud. Avec
        `--flavor lifecycle`, les concepts Codebook doivent suivre les
        règles DDI-L, ce qui n'est pas le cas. Vérifiez chaque jeu de
        données à part, comme dans l'exercice 5, ou omettez `--flavor`,
        qui accepte la forme de l'une ou l'autre saveur mais vérifie moins.
        D est faux : le même fichier est conforme sans `--flavor`.

???+ question "Question 4 (O4) : lire `both.ttl` avec `read_graph` lève `ValueError` et nomme deux jeux de données. Que faire ?"
    **A.** Passer `format="turtle"`.

    **B.** Passer `dataset_id=` avec le jeu de données à lire.

    **C.** Charger d'abord le fichier dans Oxigraph, puis appeler `read_graph`.

    **D.** Retirer du fichier les fiches `ddigraph:Membership`.

    ??? success "Réponse"
        **B.** `read_graph` rend le flux d'un jeu de données, comme
        `ir.parse` rend celui d'un fichier. Quand un fichier en contient
        plusieurs, vous en nommez un. A ne change rien ici : le format
        vient de l'extension `.ttl`. D casserait le fichier, puisque ces
        fiches disent quel jeu de données contient chaque nœud.

???+ question "Question 5 (O5) : vous écrivez un libellé étiqueté `EN-gb` dans un dépôt Oxigraph. Que donne `LANG()` en SPARQL dans le dépôt, et que donne `lens.read` ?"
    **A.** `EN-gb` et `EN-gb`.

    **B.** `en-gb` et `en-gb`.

    **C.** `en-gb` et `en-GB`.

    **D.** L'écriture échoue : `EN-gb` n'est pas une étiquette valide.

    ??? success "Réponse"
        **C.** Oxigraph garde chaque étiquette en minuscules, et SPARQL voit
        ce qui est rangé. La lentille réécrit l'étiquette dans la casse
        recommandée par BCP 47 quand elle lit. D est faux : la casse ne
        rend pas une étiquette invalide. Une lentille rdflib donnerait A.

???+ question "Question 6 (O1) : votre dépôt Oxigraph contient deux millions de triplets, et chaque `lens.write` prend désormais plusieurs minutes. Quelle est la meilleure façon d'ajouter un gros fichier ?"
    **A.** Utiliser un `chunk_size` plus petit dans `ir.parse`.

    **B.** Exporter le fichier en Turtle avec `ddigraph export`, puis le charger avec `Store.load` d'Oxigraph.

    **C.** Ouvrir une nouvelle `OxigraphLens` pour chaque fichier.

    **D.** Purger d'abord tous les jeux de données.

    ??? success "Réponse"
        **B.** Chaque appel de la lentille copie tout le graphe par défaut
        en mémoire : sa durée suit la taille du dépôt, pas celle du
        fichier. Le chargeur d'Oxigraph ajoute les triplets sans cette
        copie. A change la lecture du fichier, pas la copie. C échoue, car
        le dossier est verrouillé tant qu'une lentille le garde ouvert.

---

## Vérifiez vos acquis

- [ ] Je sais ouvrir une `OxigraphLens` en mémoire ou dans un dossier, y écrire un fichier DDI, puis relire ou purger un jeu de données. (O1)
- [ ] Je sais interroger le dépôt en SPARQL avec `lens.store.query`, et y exécuter une requête `ddigraph.query` avec `run`, en lisant le SPARQL qu'écrit `to_sparql`. (O2)
- [ ] Je sais produire des formes SHACL avec `ddigraph shapes` ou `shapes_graph(flavor=)`, et vérifier un export avec pyshacl ou `ddigraph validate`. (O3)
- [ ] Je sais relire un fichier RDF dans le graphe de ddigraph avec `read_graph`. (O4)
- [ ] Je sais prévoir ce qu'Oxigraph fait d'une étiquette de langue, et quelles étiquettes il refuse. (O5)

---

Suivant : [Module 22 : Gremlin](module-22-gremlin.md)
