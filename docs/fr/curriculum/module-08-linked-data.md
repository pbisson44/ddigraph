---
description: >-
  Module 8 du cours ddigraph : exporter un fichier DDI en RDF, lire ses deux
  types et son vocabulaire, l'interroger en SPARQL, puis le relire dans le
  même graphe ou dans Neo4j.
---

# Module 8 : Données liées : le RDF à l'aller et au retour

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Exporter un fichier DDI en Turtle ou en JSON-LD, avec `ddigraph export` et avec `ddigraph.export()`, et lire les comptes qu'il annonce.
    - **O2.** Expliquer pourquoi chaque nœud porte deux `rdf:type`, et distinguer un terme publié (DISCO, SKOS, Dublin Core) d'un terme `ddigraph:`.
    - **O3.** Interroger un export en SPARQL avec `rdflib`, à l'aide des termes publiés, et lire l'ordre d'une arête dans son `rdf:Statement`.
    - **O4.** Relire un export dans le flux du graphe avec `read_graph`, et le charger dans Neo4j avec `ddigraph load out.ttl`.

**Prérequis :** [Module 7](module-07-first-database.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur. L'extra `rdf` (`pip install "ddigraph[rdf]"`) ; l'onglet Oxigraph de la section 7 demande aussi l'extra `oxigraph`. L'onglet Neo4j de la section 7 et la section 9 sont facultatifs et utilisent le serveur Neo4j du module 7.

**Nouveau dans ce module :** `ddigraph export --format turtle|jsonld`, `ddigraph.export()`, `ExportResult`, `rdflib`, SPARQL, `class_iris`, `rdf:Statement`, `ddigraph:Membership`, `read_graph`, `ddigraph load out.ttl`

---

## 1. Pourquoi RDF ?

Au module 7, vous avez mis un fichier DDI dans Neo4j. Ce graphe vous est
utile. Mais les étiquettes et les noms de relations de Neo4j sont vos
propres mots. Un autre système ne peut pas deviner ce que veut dire
`USES_CODELIST`.

**RDF** (Resource Description Framework) est une norme du W3C pour partager
des graphes. Un graphe RDF est un ensemble de **triplets**. Un triplet est
un fait en trois parties : un sujet, un prédicat et un objet, comme « la
question SEX a pour texte *What is your sex?* ». Chaque partie est un
**IRI**, un nom mondial qui ressemble à une adresse web, ou une simple
valeur.

Tout l'enjeu est d'employer des mots que d'autres emploient déjà. La DDI
Alliance publie des mots RDF pour le DDI : **DISCO** pour les études, les
variables et les questions, et **XKOS** pour les classifications. Les
listes de codes trouvent leur place dans **SKOS**, la norme du W3C pour les
listes de codes et les thésaurus. Quand ddigraph écrit du RDF, il prend ces
termes publiés partout où il en existe un. Un outil qui n'a jamais entendu
parler de ddigraph peut alors lire vos questions et vos listes de codes.

Ce module demande l'extra `rdf` :

```bash
pip install "ddigraph[rdf]"
```

## 2. Exporter en ligne de commande

`ddigraph export` lit un fichier DDI et l'écrit sur disque. Aucune base de
données n'est nécessaire. `--format turtle` écrit du **Turtle**, une forme
texte compacte du RDF, lisible par un humain. `--format jsonld` écrit du
**JSON-LD**, les mêmes triplets en JSON, que les outils du web apprécient.

Ce module emploie `tests/fixtures/lfs_lifecycle.xml`, l'enquête d'exemple
du cours en DDI-Lifecycle 3.3. C'est une Enquête sur la population active
fictive : un questionnaire de 8 questions, 6 listes de codes et
7 variables.

<!-- runnable -->

```bash
ddigraph export tests/fixtures/lfs_lifecycle.xml --format turtle -o survey.ttl
ddigraph export tests/fixtures/lfs_lifecycle.xml --format jsonld -o survey.jsonld
```

Résultat attendu :

<!-- output -->

```text
Wrote survey.ttl
Format: turtle
Nodes: 87  Relationships: 108
Triples: 2106
Wrote survey.jsonld
Format: jsonld
Nodes: 87  Relationships: 108
Triples: 2106
```

Les deux fichiers contiennent les mêmes triplets. Le graphe compte
87 nœuds et 108 relations : c'est le graphe que `ddigraph load` met dans
Neo4j. Il y a bien plus de triplets que de nœuds : chaque propriété est
aussi un triplet, et l'export ajoute quelques ressources à lui
(section 6). `ntriples` et `rdfxml` sont les autres formats RDF. La
[référence CLI](../reference/cli.md) liste toutes les options.

## 3. Exporter depuis Python

`ddigraph.export()` fait la même chose depuis Python. Elle renvoie un
`ExportResult`, qui contient les comptes :

<!-- runnable -->

```python
import ddigraph

result = ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")
print(result.format, result.path)
print(result.nodes, "nodes,", result.relationships, "relationships,", result.triples, "triples")
```

Résultat attendu :

<!-- output -->

```text
turtle survey.ttl
87 nodes, 108 relationships, 2106 triples
```

`result.triples` vaut `None` pour les formats qui ne sont pas du RDF, comme
`json` et `csv`.

## 4. Lire un nœud en Turtle

Voici la question WORK, telle que l'export l'a écrite :

<!-- runnable -->

```bash
ddigraph export tests/fixtures/lfs_lifecycle.xml --format turtle -o survey.ttl > /dev/null
grep -A 14 '^<urn:ddi:example.nso:q-work:1>' survey.ttl
```

Résultat attendu :

<!-- output -->

```text
<urn:ddi:example.nso:q-work:1> a disco:Question,
        ddigraph:QuestionItem ;
    dcterms:identifier "urn:ddi:example.nso:q-work:1" ;
    dcterms:isPartOf <urn:ddigraph:scoped:lfs_lifecycle:%3Adataset> ;
    dcterms:publisher "example.nso" ;
    disco:concept <urn:ddi:example.nso:concept-labour:1> ;
    disco:questionText "Last week, did you do any work for pay or profit, even for one hour?"@en ;
    disco:responseDomain <urn:ddi:example.nso:cl-yesno:1> ;
    owl:versionInfo "1" ;
    ddigraph:ddiId "q-work" ;
    ddigraph:key "5aa45158348ca4b8ceba45a593fe3657" ;
    ddigraph:name "WORK"@en ;
    ddigraph:responseType "code" ;
    ddigraph:usesCodelist <urn:ddi:example.nso:cl-yesno:1> ;
    ddigraph:usesConcept <urn:ddi:example.nso:concept-labour:1> .
```

Lisez-le comme une liste de faits sur un seul sujet. Chaque ligne après la
première donne un prédicat et un objet. `a` est l'abréviation de
`rdf:type`. Quatre choses à remarquer :

- **Le sujet est l'identité du nœud.** C'est l'URN DDI,
  `urn:ddi:example.nso:q-work:1`, comme au module 4. Une URN est déjà
  unique au monde, donc ddigraph n'invente aucune adresse web. Un
  enregistrement Codebook n'a pas d'URN : son sujet est son identité
  limitée au jeu de données, comme `urn:ddigraph:scoped:lfs_codebook:V1`
  pour la variable SEX.
- **`ddigraph:key` est la clé du nœud**, les mêmes 32 caractères que dans
  tous les autres backends.
- **Les termes publiés passent d'abord.** `disco:questionText`,
  `disco:concept` et `dcterms:publisher` (Dublin Core) sont des termes que
  d'autres outils connaissent. Le `@en` après le texte est sa langue,
  telle que le fichier DDI la donne.
- **Chaque arête y figure deux fois.** L'arête vers la liste de codes est
  `disco:responseDomain`, le terme publié, et `ddigraph:usesCodelist`, le
  terme de ddigraph. L'arête vers le concept est `disco:concept` et
  `ddigraph:usesConcept`. `USES_CODELIST` n'apparaît nulle part.

La liste de codes est `cl-yesno`, la liste Yes or no (oui ou non). Les
questions LOOK et AVAIL pointent vers la même liste : le DDI-L écrit une
liste de codes une seule fois, et toute question peut l'employer.

## 5. Deux types pour chaque nœud

La question a deux types : `disco:Question` et `ddigraph:QuestionItem`.
Ce code compte les nœuds qui ont une URN DDI, selon leurs types :

<!-- runnable -->

```python
from collections import Counter

import rdflib

import ddigraph

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")

graph = rdflib.Graph().parse("survey.ttl")
names = graph.namespace_manager
kinds = Counter()
for subject in set(graph.subjects(rdflib.RDF.type, None)):
    if str(subject).startswith("urn:ddi:"):
        types = sorted(kind.n3(names) for kind in graph.objects(subject, rdflib.RDF.type))
        kinds[tuple(types)] += 1
for types, count in sorted(kinds.items()):
    print(count, list(types))
```

Résultat attendu :

<!-- output -->

```text
23 ['ddigraph:Category', 'skos:Concept']
23 ['ddigraph:Code']
6 ['ddigraph:CodeList', 'skos:ConceptScheme']
5 ['ddigraph:Concept', 'skos:Concept']
1 ['ddigraph:IfThenElse']
1 ['ddigraph:Instrument', 'disco:Instrument']
8 ['ddigraph:QuestionConstruct']
8 ['ddigraph:QuestionItem', 'disco:Question']
2 ['ddigraph:Sequence']
2 ['ddigraph:Universe', 'disco:Universe']
7 ['ddigraph:Variable', 'disco:Variable']
```

Pourquoi deux ? La correspondance entre types DDI et classes publiées va
de **plusieurs vers une**. `class_iris` donne les classes que ddigraph
écrit pour une étiquette :

<!-- runnable -->

```python
from ddigraph.rdf.vocabulary import class_iris

for label in ("Question", "QuestionItem", "CodeList", "CodeScheme", "Sequence"):
    print(label, class_iris(label))
```

Résultat attendu :

<!-- output -->

```text
Question ('http://rdf-vocabulary.ddialliance.org/discovery#Question', 'https://pbisson44.github.io/ddigraph/ns/1.0/Question')
QuestionItem ('http://rdf-vocabulary.ddialliance.org/discovery#Question', 'https://pbisson44.github.io/ddigraph/ns/1.0/QuestionItem')
CodeList ('http://www.w3.org/2004/02/skos/core#ConceptScheme', 'https://pbisson44.github.io/ddigraph/ns/1.0/CodeList')
CodeScheme ('http://www.w3.org/2004/02/skos/core#ConceptScheme', 'https://pbisson44.github.io/ddigraph/ns/1.0/CodeScheme')
Sequence ('https://pbisson44.github.io/ddigraph/ns/1.0/Sequence',)
```

`Question` et `QuestionItem` deviennent tous deux `disco:Question`.
`CodeList` et `CodeScheme` deviennent tous deux `skos:ConceptScheme`. Avec
la seule classe publiée, personne ne peut savoir quel type DDI le nœud
avait. Chaque nœud porte donc les deux :

- la **classe publiée**, pour tout autre outil, qui la lit et ignore
  l'autre ;
- la **classe `ddigraph:`**, qui garde le type DDI exact, pour que ddigraph
  puisse reconstruire le graphe de départ (section 8).

Un `Code`, une `Sequence` ou un `IfThenElse` n'a pas de classe publiée : il
n'a que sa classe `ddigraph:`. Un nœud DDI-CDI a trois types : sa classe
publiée, sa classe dans l'ontologie DDI-CDI, comme `cdi:Category`, et sa
classe `ddigraph:`.

## 6. Le vocabulaire ddigraph

DISCO définit 16 classes. ddigraph compte environ 250 types de nœuds. Chaque
type, prédicat et propriété sans terme publié en reçoit un dans un seul
espace de noms :

```text
https://pbisson44.github.io/ddigraph/ns/1.0/
```

Cette adresse existe vraiment : ouvrez-la et vous trouverez la
[référence du vocabulaire](../ns/1.0.md). Le `1.0` est la version du
vocabulaire, pas celle du paquet. Il ne change que lorsqu'un terme change
de sens, donc une requête écrite aujourd'hui continue de fonctionner.

Une relation devient un prédicat en `lowerCamelCase` : `HAS_CONSTRUCT`
devient `ddigraph:hasConstruct`. Une propriété aussi : `response_type`
devient `ddigraph:responseType`.

Deux faits sur le graphe ne tiennent pas dans un simple triplet. L'export
les écrit donc comme des ressources à part :

- **L'ordre d'une arête et la façon dont elle a été trouvée.** Les
  constructions d'une séquence viennent dans un ordre, et une référence a
  été résolue d'une façon ou d'une autre. Chaque relation est donc aussi un
  `rdf:Statement`. Il nomme son sujet, son prédicat et son objet, et porte
  `ddigraph:ordinal` et `ddigraph:resolution`.
- **Le fichier d'où vient un nœud.** Chaque nœud a un
  `ddigraph:Membership`. Il dit quel jeu de données contient le nœud, et
  de quel fichier, quelle variante et quelle ligne il a été lu.

Ce code liste les énoncés qui partent de la séquence principale du
questionnaire ou de son étape d'aiguillage, « Worked last week? » (a
travaillé la semaine dernière ?), avec leur ordre :

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")

graph = rdflib.Graph().parse("survey.ttl")
rows = graph.query("""
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
SELECT ?subject ?predicate ?object ?ordinal WHERE {
  ?edge a rdf:Statement ;
        rdf:subject ?subject ;
        rdf:predicate ?predicate ;
        rdf:object ?object .
  FILTER(?subject IN (<urn:ddi:example.nso:lfs-main:1>, <urn:ddi:example.nso:if-worked:1>))
  OPTIONAL { ?edge ddigraph:ordinal ?ordinal }
}
ORDER BY ?predicate ?ordinal
""")
names = graph.namespace_manager
for subject, predicate, obj, ordinal in rows:
    print(subject, predicate.n3(names), obj, ordinal)
```

Résultat attendu :

<!-- output -->

```text
urn:ddi:example.nso:if-worked:1 ddigraph:elseConstruct urn:ddi:example.nso:job-search:1 None
urn:ddi:example.nso:lfs-main:1 ddigraph:hasConstruct urn:ddi:example.nso:qc-sex:1 0
urn:ddi:example.nso:lfs-main:1 ddigraph:hasConstruct urn:ddi:example.nso:qc-age:1 1
urn:ddi:example.nso:lfs-main:1 ddigraph:hasConstruct urn:ddi:example.nso:qc-region:1 2
urn:ddi:example.nso:lfs-main:1 ddigraph:hasConstruct urn:ddi:example.nso:qc-education:1 3
urn:ddi:example.nso:lfs-main:1 ddigraph:hasConstruct urn:ddi:example.nso:qc-work:1 4
urn:ddi:example.nso:lfs-main:1 ddigraph:hasConstruct urn:ddi:example.nso:if-worked:1 5
urn:ddi:example.nso:if-worked:1 ddigraph:thenConstruct urn:ddi:example.nso:qc-hours:1 None
```

La séquence principale pose SEX, AGE, REGION, EDUC et WORK, puis arrive à
l'étape d'aiguillage : ses arêtes `hasConstruct` portent les ordinaux 0 à 5.
L'étape d'aiguillage n'a pas d'ordre. C'est un choix : si WORK vaut Yes,
l'arête `thenConstruct` mène à HOURS ; sinon, l'arête `elseConstruct` mène
aux questions de recherche d'emploi. Les triplets simples servent à vos
requêtes. Les énoncés et les appartenances servent au lecteur de ddigraph.
La [page du backend RDF](../backends/rdf.md) décrit chaque ressource.

## 7. Poser des questions en SPARQL

**SPARQL** est le langage de requête du RDF. Une requête est un motif de
triplets avec des variables, qui commencent par `?`. `rdflib`, que l'extra
`rdf` installe, exécute du SPARQL sur un graphe en mémoire.

Cette requête n'emploie que des termes publiés. Elle demande, pour chaque
question, son texte, sa liste de codes et le nombre de réponses de cette
liste. `COUNT` et `GROUP BY` marchent comme en SQL : ils donnent une ligne
par question et par liste, avec les réponses comptées.

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")

graph = rdflib.Graph().parse("survey.ttl")
rows = graph.query("""
PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?text ?list (COUNT(?category) AS ?answers) WHERE {
  ?question a disco:Question ;
            disco:questionText ?text ;
            disco:responseDomain ?scheme .
  ?scheme skos:prefLabel ?list .
  ?category skos:inScheme ?scheme .
}
GROUP BY ?text ?list
ORDER BY ?text
""")
for text, code_list, answers in rows:
    print(f"{text} | {code_list} | {answers} answers")
```

Résultat attendu :

<!-- output -->

```text
If you found a job, could you start within the next two weeks? | Yes or no | 2 answers
In the last four weeks, did you look for work? | Yes or no | 2 answers
In which region do you live? | Region | 5 answers
Last week, did you do any work for pay or profit, even for one hour? | Yes or no | 2 answers
What is the highest level of education you have completed? | Highest level of education | 5 answers
What is your sex? | Sex | 2 answers
```

Six des huit questions ont une liste de codes. AGE et HOURS attendent un
nombre : elles n'en ont pas. Trois questions partagent la liste Yes or no.
Un outil qui connaît DISCO et SKOS pourrait lancer cette requête sur votre
export sans savoir que ddigraph l'a produit. C'est tout l'intérêt des
termes publiés.

La même recherche fonctionne dans une base de données. Choisissez un
backend ci-dessous. Dans l'onglet Oxigraph, le fichier Turtle entre dans un
dépôt Oxigraph, une base RDF, et la même requête SPARQL y tourne. Dans
l'onglet Neo4j, `ddigraph.load` met le même fichier dans Neo4j, et Cypher
pose la question. L'onglet Neo4j demande le serveur ; il utilise le jeu de
données `m08-lookup` et le purge à la fin.

=== "Neo4j"

    Neo4j a ses propres mots, pas ceux de DISCO ni de SKOS. La question est un `QuestionItem`, et on atteint ses réponses par le chemin de liste de codes du module 9. Les deux onglets affichent les mêmes lignes :

    <!-- runnable: neo4j -->

    ```python
    import os

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.lens.neo4j import Neo4jLens

    ddigraph.export(
        "tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle", dataset_id="m08-lookup"
    )
    ddigraph.load("survey.ttl", replace=True)

    QUERY = """
    MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm08-lookup'})
    MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
    RETURN q.question_text AS text, cl.label AS list, count(cat) AS answers
    ORDER BY text
    """
    auth = (os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"])
    with GraphDatabase.driver(os.environ["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
        records, _, _ = driver.execute_query(QUERY)
        for record in records:
            print(f"{record['text']} | {record['list']} | {record['answers']} answers")
        Neo4jLens(driver).purge("m08-lookup")
    ```

    <!-- output -->

    ```text
    If you found a job, could you start within the next two weeks? | Yes or no | 2 answers
    In the last four weeks, did you look for work? | Yes or no | 2 answers
    In which region do you live? | Region | 5 answers
    Last week, did you do any work for pay or profit, even for one hour? | Yes or no | 2 answers
    What is the highest level of education you have completed? | Highest level of education | 5 answers
    What is your sex? | Sex | 2 answers
    ```

=== "Oxigraph"

    `pyoxigraph` vient avec l'extra `oxigraph`. Le dépôt lit l'export comme le ferait n'importe quel dépôt de triplets :

    <!-- runnable -->

    ```python
    from pyoxigraph import RdfFormat, Store

    import ddigraph

    ddigraph.export(
        "tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle", dataset_id="m08-lookup"
    )

    store = Store()
    store.load(path="survey.ttl", format=RdfFormat.TURTLE)
    rows = store.query("""
    PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?text ?list (COUNT(?category) AS ?answers) WHERE {
      ?question a disco:Question ;
                disco:questionText ?text ;
                disco:responseDomain ?scheme .
      ?scheme skos:prefLabel ?list .
      ?category skos:inScheme ?scheme .
    }
    GROUP BY ?text ?list
    ORDER BY ?text
    """)
    for row in rows:
        print(f"{row['text'].value} | {row['list'].value} | {row['answers'].value} answers")
    ```

    <!-- output -->

    ```text
    If you found a job, could you start within the next two weeks? | Yes or no | 2 answers
    In the last four weeks, did you look for work? | Yes or no | 2 answers
    In which region do you live? | Region | 5 answers
    Last week, did you do any work for pay or profit, even for one hour? | Yes or no | 2 answers
    What is the highest level of education you have completed? | Highest level of education | 5 answers
    What is your sex? | Sex | 2 answers
    ```

Notez le sens de `skos:inScheme`. Le graphe dit
`CodeList -CONTAINS-> Code -HAS_CATEGORY-> Category`, parce que c'est ainsi
que le XML s'imbrique. SKOS place le lien sur le membre : la catégorie est
`skos:inScheme` de sa liste de codes. L'export écrit donc le lien dans les
deux sens : vers le bas depuis la liste de codes, avec `ddigraph:contains`
puis `ddigraph:hasCategory`, et vers le haut depuis la catégorie, avec
`skos:inScheme`. Le [module 9](module-09-code-lists-skos-xkos.md)
approfondit les listes de codes.

## 8. Relire le RDF

Le RDF est aussi une entrée. `read_graph`, dans `ddigraph.rdf.reader`, lit
un fichier Turtle, JSON-LD, N-Triples ou RDF/XML que ddigraph a écrit. Il
renvoie le même flux de blocs que les lecteurs DDI du module 4 :

<!-- runnable -->

```python
import rdflib
from rdflib.compare import isomorphic

import ddigraph
from ddigraph.rdf.reader import read_graph
from ddigraph.rdf.writer import build_graph

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")

nodes = [node for chunk in read_graph("survey.ttl") for node in chunk.nodes]
print(len(nodes), "nodes read back")
print(sorted({node.label for node in nodes}))

again = build_graph(read_graph("survey.ttl"))
print("same triples:", isomorphic(again, rdflib.Graph().parse("survey.ttl")))
```

Résultat attendu :

<!-- output -->

```text
87 nodes read back
['Category', 'Code', 'CodeList', 'Concept', 'Dataset', 'IfThenElse', 'Instrument', 'QuestionConstruct', 'QuestionItem', 'Sequence', 'Universe', 'Variable']
same triples: True
```

Les étiquettes sont les types DDI, comme `QuestionItem`, et non
`Question`. C'est l'astuce des deux types à l'œuvre : `read_graph` lit la
classe `ddigraph:`. `build_graph` réécrit le flux en RDF, et `isomorphic`
vérifie que les deux graphes contiennent les mêmes triplets. L'aller-retour
ne perd rien.

`read_graph` suit quelques règles :

- Il lit **un seul jeu de données**. Un fichier qui en contient plusieurs
  demande `dataset_id=`.
- Il ne lit **que le RDF écrit par ddigraph**. Le RDF d'un autre outil, ou
  un export de ddigraph 0.5, lève `ValueError`.
- Il lit chaque arête dans son `rdf:Statement`, pas dans les triplets
  simples. Un triplet que vous ajoutez vous-même reste hors du flux.

## 9. Facultatif : charger l'export dans Neo4j

`ddigraph load` accepte un fichier RDF autant qu'un fichier DDI. Il
reconnaît le RDF à l'extension du fichier. Les nœuds rejoignent le jeu de
données que le fichier contient : donnez donc son identifiant au jeu de
données lors de l'export. Cette étape demande le serveur Neo4j et les
variables `DDIGRAPH_NEO4J_*` définies au module 2. Elle utilise
l'identifiant `m08-survey`, et `--replace` permet de la relancer sans
risque. Un court bout de Python compte ensuite ce que contient Neo4j.
`UNWIND` transforme la liste des étiquettes de chaque nœud en une ligne
par étiquette :

<!-- runnable: neo4j -->

```bash
ddigraph export tests/fixtures/lfs_lifecycle.xml --format turtle --dataset-id m08-survey -o out.ttl > /dev/null
ddigraph load out.ttl --replace
python - <<'EOF'
import os

from neo4j import GraphDatabase

from ddigraph.lens.neo4j import Neo4jLens

QUERY = """
MATCH (n:DDINode)-[:IN_DATASET]->(:Dataset {dataset_id: 'm08-survey'})
UNWIND labels(n) AS label
RETURN label, count(*) AS nodes
ORDER BY label
"""
auth = (os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"])
with GraphDatabase.driver(os.environ["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
    records, _, _ = driver.execute_query(QUERY)
    for record in records:
        print(record["label"], record["nodes"])
    Neo4jLens(driver).purge("m08-survey")  # ménage ; retirez cette ligne pour garder le jeu de données
EOF
```

Résultat attendu :

<!-- output -->

```text
Pre-ingestion: connecting to Neo4j at ... format: rdf
Ingestion complete: dataset_id=m08-survey, nodes_written=87, relationships_written=108, stubs=0, references=0, resolved=0, unresolved=0, conflicts=0
Category 23
Code 23
CodeList 6
Concept 5
DDINode 86
IfThenElse 1
Instrument 1
QuestionConstruct 8
QuestionItem 8
Sequence 2
Universe 2
Variable 7
```

La première ligne se termine par `format: rdf`. Le chargement a écrit les
mêmes 87 nœuds et 108 relations qu'un chargement du fichier XML.
`references=0`, car les références ont été résolues à la lecture du XML.
Un fichier RDF contient des arêtes, pas des références. Les comptes
correspondent aux types de la section 5, et chacun des 86 nœuds porte
aussi l'étiquette `DDINode`, comme pour un jeu chargé depuis le XML. Le
bout de Python finit par une purge : l'étape ne laisse rien derrière elle.
Retirez-la pour regarder le jeu de données dans Neo4j Browser, avec cette
requête :

```cypher
MATCH (n:DDINode)-[:IN_DATASET]->(:Dataset {dataset_id: 'm08-survey'})
RETURN labels(n) AS labels, n.ddi_id AS id
ORDER BY id
```

---

## Exercices

!!! example "Mise en situation"
    Un organisme partenaire tient un catalogue de données liées. Il accepte
    le JSON-LD et ne comprend que les termes publiés. Vous lui envoyez
    l'Enquête sur la population active en DDI-CDI, et vous voulez être sûr
    que rien ne se perd à l'aller ni au retour.

**Exercice 1 (O1).** Exportez `tests/fixtures/lfs_cdi.xml` en JSON-LD
depuis Python. Affichez les nœuds, les relations et les triplets que le
résultat annonce. Chargez ensuite le fichier avec le module `json` et
affichez combien d'objets contient la liste de premier niveau.

Résultat attendu :

```text
91 nodes, 92 relationships, 1995 triples
273 JSON-LD objects
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import json

    import ddigraph

    result = ddigraph.export("tests/fixtures/lfs_cdi.xml", "cdi.jsonld", format="jsonld")
    print(result.nodes, "nodes,", result.relationships, "relationships,", result.triples, "triples")

    with open("cdi.jsonld", encoding="utf-8") as handle:
        objects = json.load(handle)
    print(len(objects), "JSON-LD objects")
    ```

    <!-- output -->

    ```text
    91 nodes, 92 relationships, 1995 triples
    273 JSON-LD objects
    ```

    Chaque sujet est un objet : les 91 nœuds, les 90 appartenances (le
    nœud Dataset n'en a pas) et les 92 énoncés, un par relation.

**Exercice 2 (O2).** Exportez en Turtle `tests/fixtures/lfs_codebook.xml`,
la même enquête en DDI-Codebook. Comptez combien de `rdf:type` différents
il emploie, et combien d'entre eux sont dans l'espace de noms `ddigraph:`.
Importez l'espace de noms sous le nom `DDIGRAPH` depuis
`ddigraph.rdf.vocabulary`.

Résultat attendu :

```text
26 types, 16 of them ddigraph types
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import rdflib

    import ddigraph
    from ddigraph.rdf.vocabulary import DDIGRAPH

    ddigraph.export("tests/fixtures/lfs_codebook.xml", "codebook.ttl", format="turtle")
    graph = rdflib.Graph().parse("codebook.ttl")

    types = {str(kind) for kind in graph.objects(None, rdflib.RDF.type)}
    project = {kind for kind in types if kind.startswith(DDIGRAPH)}
    print(len(types), "types,", len(project), "of them ddigraph types")
    ```

    <!-- output -->

    ```text
    26 types, 16 of them ddigraph types
    ```

    La plupart des types sont des types `ddigraph:`, car DISCO n'a que
    16 classes. Deux d'entre eux, `ddigraph:Membership` et
    `ddigraph:Dataset`, appartiennent à l'export lui-même. Les 10 types
    publiés couvrent ce que les autres cherchent : l'étude, ses variables,
    questions, univers et fichier de données, et les catégories et
    concepts sous `skos:Concept`. L'un d'eux est `rdf:Statement`, pour les
    arêtes.

**Exercice 3 (O3).** Écrivez une requête SPARQL sur l'export Codebook qui
liste chaque `disco:Variable` avec son libellé et le libellé de son
concept. N'employez que des termes publiés (`rdfs:label`, `disco:concept`,
`skos:prefLabel`). Triez par libellé de variable.

Résultat attendu :

```text
Age group -> Demographic characteristics
Age in completed years -> Demographic characteristics
Highest level of education -> Educational attainment
Labour force status (ILO) -> Labour market status
Region of residence -> Place of residence
Sex of the person -> Demographic characteristics
Usual weekly hours in the main job -> Working time
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import rdflib

    import ddigraph

    ddigraph.export("tests/fixtures/lfs_codebook.xml", "codebook.ttl", format="turtle")
    graph = rdflib.Graph().parse("codebook.ttl")

    rows = graph.query("""
    PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?variable ?concept WHERE {
      ?v a disco:Variable ;
         rdfs:label ?variable ;
         disco:concept ?c .
      ?c skos:prefLabel ?concept .
    }
    ORDER BY ?variable
    """)
    for variable, concept in rows:
        print(variable, "->", concept)
    ```

    <!-- output -->

    ```text
    Age group -> Demographic characteristics
    Age in completed years -> Demographic characteristics
    Highest level of education -> Educational attainment
    Labour force status (ILO) -> Labour market status
    Region of residence -> Place of residence
    Sex of the person -> Demographic characteristics
    Usual weekly hours in the main job -> Working time
    ```

    Un concept Codebook est un `skos:Concept` : son libellé est donc
    `skos:prefLabel`. Une variable n'a pas de classe SKOS : son libellé est
    `rdfs:label`. L'arête `USES_CONCEPT` s'écrit `disco:concept`.
    « Demographic characteristics » revient trois fois, et ce sont trois
    concepts, pas un : le DDI-Codebook écrit le concept dans chaque
    variable. En DDI-L, les trois variables pointent vers un seul concept.

**Exercice 4 (O4).** Relisez `cdi.jsonld`, le fichier de l'exercice 1, avec
`read_graph`, et vérifiez qu'il contient le même graphe que le fichier XML.
Employez `canonical`, de `ddigraph.conform` : il donne la même valeur pour
deux flux qui décrivent le même graphe. Affichez ensuite les étiquettes
relues, triées.

Résultat attendu :

```text
same graph: True
['CDIAgent', 'CDICategory', 'CDICode', 'CDICodeList', 'CDIConcept', 'CDIConceptSystem', 'CDIGenericEntity', 'CDIInstanceVariable', 'CDIUnitType', 'CDIValueDomain', 'Dataset']
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import ddigraph
    from ddigraph import iter_graph
    from ddigraph.conform import canonical
    from ddigraph.rdf.reader import read_graph

    ddigraph.export("tests/fixtures/lfs_cdi.xml", "cdi.jsonld", format="jsonld")

    back = canonical(read_graph("cdi.jsonld"))
    original = canonical(iter_graph("tests/fixtures/lfs_cdi.xml"))
    print("same graph:", back == original)

    labels = sorted({node.label for chunk in read_graph("cdi.jsonld") for node in chunk.nodes})
    print(labels)
    ```

    <!-- output -->

    ```text
    same graph: True
    ['CDIAgent', 'CDICategory', 'CDICode', 'CDICodeList', 'CDIConcept', 'CDIConceptSystem', 'CDIGenericEntity', 'CDIInstanceVariable', 'CDIUnitType', 'CDIValueDomain', 'Dataset']
    ```

    Le fichier JSON-LD contient les mêmes nœuds, avec les mêmes clés,
    propriétés et provenances, et les mêmes relations, dans le même ordre.
    `read_graph` reconnaît le format à l'extension `.jsonld`.

---

## Quiz

???+ question "Question 1 (O1) : L'export de l'enquête d'exemple annonce 87 nœuds et plus de 2 000 triplets. Pourquoi y a-t-il tellement plus de triplets que de nœuds ?"
    **A.** L'export répète chaque nœud une fois par relation à laquelle il participe.

    **B.** Chaque propriété, chaque type et chaque arête est un triplet, et l'export ajoute une appartenance par nœud et un énoncé par arête.

    **C.** Turtle écrit chaque triplet deux fois, une fois par préfixe.

    **D.** Le compte inclut les triplets des vocabulaires DISCO et SKOS.

    ??? success "Réponse"
        **B.** Un nœud avec dix propriétés et deux types fait déjà douze
        triplets. Chaque appartenance et chaque énoncé en ajoutent
        quelques-uns. A est tentant, mais un nœud n'est écrit qu'une fois :
        ses arêtes sont des triplets à son sujet, pas des copies de lui.
        Les vocabulaires eux-mêmes ne sont pas recopiés.

???+ question "Question 2 (O2) : Un collègue veut des fichiers plus petits et propose de n'écrire que le `rdf:type` publié. Qu'est-ce qui casse ?"
    **A.** Rien : les autres outils ne lisent de toute façon que le type publié.

    **B.** Les requêtes SPARQL qui emploient `disco:Question` cessent de fonctionner.

    **C.** ddigraph ne peut plus distinguer un `QuestionItem` d'une `Question`, ni une `CodeList` d'un `CodeScheme`, et ne peut donc plus reconstruire le graphe d'origine.

    **D.** Le fichier n'est plus du Turtle valide.

    ??? success "Réponse"
        **C.** La correspondance vers les classes publiées va de plusieurs
        vers une : le type publié seul perd le type DDI. A est vrai pour
        les autres outils, d'où la tentation, mais l'aller-retour de la
        section 8 a besoin de la classe `ddigraph:`. Les requêtes sur
        `disco:Question` marcheraient encore.

???+ question "Question 3 (O3) : Vous voulez les catégories d'une liste de codes dans leur ordre. Quelle partie de l'export porte cet ordre ?"
    **A.** L'ordre des triplets `skos:inScheme` dans le fichier Turtle.

    **B.** Le `ddigraph:ordinal` du `rdf:Statement` de chaque arête `contains`, de la liste de codes vers ses codes.

    **C.** Le `skos:prefLabel` de chaque catégorie, trié.

    **D.** Le `ddigraph:line` de l'appartenance de chaque catégorie.

    ??? success "Réponse"
        **B.** Un ensemble de triplets n'a pas d'ordre : l'ordre des lignes
        d'un fichier ne veut rien dire (A). L'énoncé de chaque arête porte
        son ordinal. D est tentant, car une ligne plus loin signifie souvent
        une catégorie plus loin, mais une catégorie peut être définie
        n'importe où dans le fichier, loin de sa liste de codes. C mettrait
        « Female » avant « Male », quoi que dise la liste.

???+ question "Question 4 (O3) : Quel motif SPARQL trouve les catégories de la liste de codes `?scheme` dans un outil SKOS ?"
    **A.** `?scheme skos:member ?category`

    **B.** `?scheme skos:inScheme ?category`

    **C.** `?category skos:inScheme ?scheme`

    **D.** `?scheme ddigraph:hasCategory ?category`, puisque SKOS n'a pas de tel lien

    ??? success "Réponse"
        **C.** SKOS place le lien sur le membre. B suit le sens du graphe,
        ce qui est tentant, mais dirait que le schéma est dans la
        catégorie. `skos:member` appartient à `skos:Collection`, pas à un
        schéma de concepts. D marche avec les termes de ddigraph, mais un
        outil SKOS ne les connaît pas.

???+ question "Question 5 (O4) : Vous lancez `read_graph` sur un fichier Turtle de concepts SKOS publié par un autre outil. Que se passe-t-il ?"
    **A.** Il lit les concepts comme des nœuds `Concept`.

    **B.** Il lève `ValueError`, car le fichier ne contient aucun jeu de données et des IRI qui ne sont pas des identités ddigraph.

    **C.** Il renvoie un flux vide.

    **D.** Il lit les triplets qu'il connaît et saute le reste.

    ??? success "Réponse"
        **B.** `read_graph` ne lit que ce que ddigraph a écrit, et ne devine
        jamais une identité. D semble accommodant, mais un graphe lu à
        moitié serait pire qu'une erreur. Pour employer le RDF d'un autre,
        interrogez-le avec `rdflib` à côté de votre export.

???+ question "Question 6 (O4) : Vous lancez `ddigraph load out.ttl`. Quel jeu de données les nœuds rejoignent-ils ?"
    **A.** Un jeu nommé `out`, d'après le nom du fichier.

    **B.** Le jeu de données que contient le fichier RDF, nommé par `--dataset-id` lors de l'export.

    **C.** Aucun : le RDF n'a pas de jeux de données.

    **D.** Le jeu de données `rdf`.

    ??? success "Réponse"
        **B.** L'export écrit le nœud Dataset et une appartenance par nœud :
        le fichier connaît donc son jeu de données. A est la façon dont un
        fichier XML DDI reçoit son identifiant par défaut, d'où la
        tentation. C'est pourquoi la section 9 nomme le jeu de données lors
        de l'export.

---

## Vérifiez vos acquis

- [ ] Je sais exporter un fichier DDI en Turtle ou en JSON-LD, avec `ddigraph export` et avec `ddigraph.export()`, et lire les comptes qu'il annonce. (O1)
- [ ] Je sais expliquer pourquoi chaque nœud porte deux `rdf:type`, et distinguer un terme publié d'un terme `ddigraph:`. (O2)
- [ ] Je sais interroger un export en SPARQL avec `rdflib`, à l'aide des termes publiés, et lire l'ordre d'une arête dans son `rdf:Statement`. (O3)
- [ ] Je sais relire un export avec `read_graph`, et le charger dans Neo4j avec `ddigraph load out.ttl`. (O4)

---

Suivant : [Module 9 : Listes de codes et classifications : SKOS et XKOS](module-09-code-lists-skos-xkos.md)
