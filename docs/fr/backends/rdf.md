---
description: >-
  Exporter du DDI en Turtle, JSON-LD, N-Triples ou RDF/XML avec un vocabulaire aligné sur DISCO, SKOS et XKOS, et le relire.
---

# RDF et SPARQL

ddigraph lit et écrit du RDF. Vous pouvez transformer un fichier DDI en
Turtle, JSON-LD, N-Triples ou RDF/XML, le vérifier avec des formes SHACL, et
le relire ensuite.

Pour décrire plutôt vos études pour un portail de données, écrivez une
notice DCAT-AP. Voir [Notices DCAT-AP](../user-guide/dcat-ap.md).

## Installation

Le support RDF est un extra optionnel :

```bash
pip install "ddigraph[rdf]"
```

Ajoutez la validation SHACL avec :

```bash
pip install "ddigraph[shacl]"
```

## Exporter un fichier

Aucune base de données n'est nécessaire. La commande `export` lit du DDI et
écrit un fichier :

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
```

Elle fonctionne pour les trois variantes DDI : Codebook, Lifecycle et CDI.
Les autres formats sont `ntriples`, `jsonld`, `rdfxml`, `json` et `csv`. Les
formats `json` et `csv` ne demandent aucun extra.

Depuis Python :

<!-- runnable -->

```python
import ddigraph

result = ddigraph.export("survey.xml", "survey.ttl", format="turtle")
print(result.nodes, "nodes,", result.triples, "triples")
```

## Le vocabulaire

Chaque graphe utilise un seul espace de noms, qui possède sa propre
version :

```text
https://pbisson44.github.io/ddigraph/ns/1.0/
```

La version appartient au vocabulaire, pas au paquet. Elle change uniquement
quand un terme change de sens : une requête écrite aujourd'hui continue donc
de fonctionner.

Cet IRI se résout. Ouvrez-le et vous obtenez la
[référence du vocabulaire](../ns/1.0.md), avec
[vocabulary.ttl](../ns/vocabulary.ttl) à côté : chaque classe et chaque
prédicat, générés à partir de la spécification de correspondance qui pilote
aussi l'exportateur.

### Les termes publiés d'abord

Quand l'Alliance DDI ou le monde du web sémantique propose déjà un terme,
ddigraph l'utilise. C'est ce qui permet de relier vos données à celles des
autres.

| Concept DDI | Classe RDF |
| --- | --- |
| Study, StudyUnit | `disco:Study` |
| Variable | `disco:Variable` |
| Question, QuestionItem | `disco:Question` |
| Universe | `disco:Universe` |
| DataFile | `disco:DataFile` |
| CodeList, CodeScheme | `skos:ConceptScheme` |
| Category, Concept | `skos:Concept` |
| StatisticalClassification | `skos:ConceptScheme` |
| ClassificationItem | `skos:Concept` |
| ClassificationLevel, CategoryGroup | `xkos:ClassificationLevel` |
| Tables de correspondance | `xkos:Correspondence` |
| Dataset, DataSet | `dcat:Dataset` |
| Organization | `foaf:Organization` |

[DISCO][disco] est le vocabulaire RDF de l'Alliance DDI, construit à partir
de DDI Codebook et DDI Lifecycle. [XKOS][xkos] étend SKOS pour les
classifications statistiques. Les mêmes règles valent pour les types
DDI-CDI : une `CDIStatisticalClassification` est aussi un
`skos:ConceptScheme`.

ddigraph compte environ 250 types de nœuds et DISCO définit 16 classes.
Tout ce qui n'a pas d'équivalent publié reçoit un terme dans l'espace de
noms ddigraph.

### Chaque nœud porte deux types

Un nœud reçoit la classe publiée *et* une classe ddigraph :

```turtle
<urn:ddi:ie.cso:q-4711:1.0.0>
    a disco:Question , ddigraph:QuestionItem ;
    rdfs:label "Main activity status"@en-IE ;
    ddigraph:key "..." .
```

La classe publiée est celle que lisent les autres outils. La classe ddigraph
indique le type DDI réel. `Question` et `QuestionItem` deviennent tous deux
`disco:Question` : sans le second type, impossible de les distinguer à
nouveau. `ddigraph:key` est la clé du nœud, la même dans tous les backends.

Un nœud DDI-CDI porte aussi sa classe de l'ontologie DDI-CDI 1.0. Ainsi, une
`CDICategory` est aussi une `cdi:Category` :

```turtle
<urn:ddi:example.org:cat-1:1> a cdi:Category , skos:Concept , ddigraph:CDICategory .
```

Le préfixe `cdi:` désigne
`http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/`. Chaque type CDI a
sa classe, sauf `CDIGenericEntity`. Il contient des éléments de nombreuses
classes, et son `entity_type` nomme chacune.

### Les prédicats

Chaque relation s'écrit sous la forme du triplet `début ddigraph:{type}
fin`. Son nom est en `lowerCamelCase` : une relation `HAS_CONSTRUCT` devient
`ddigraph:hasConstruct`. Quand un prédicat publié existe, l'export écrit
aussi ce triplet, à côté de celui de ddigraph :

| Relation du graphe | Prédicat publié |
| --- | --- |
| `USES_CONCEPT` | `disco:concept` |
| `ASKED_AS`, `ASKS_QUESTION`, `USES_QUESTION_ITEM` | `disco:question` |
| `USES_CODELIST` | `disco:responseDomain` |
| `IN_UNIVERSE` | `disco:universe` |
| `IN_FILE` | `disco:dataFile` |
| `INSTRUMENT_FOR` | `disco:instrument` |
| `REPRESENTS` | `disco:representation` |
| `BASED_ON` | `disco:basedOn` |
| `IN_SCHEME` | `skos:inScheme` |
| `HAS_CATEGORY` | `skos:inScheme`, de la catégorie vers sa liste de codes |
| `HAS_CODE`, `HAS_CONCEPT`, `HAS_CLASSIFICATION_ITEM` | `skos:inScheme`, depuis le membre |
| `IS_SUCCESSOR_OF` | `xkos:follows` |
| `IS_PREDECESSOR_OF` | `xkos:follows`, depuis la fin |
| `HAS_CONCEPT_MAP` | `xkos:madeOf` |
| `HAS_SOURCE` | `xkos:sourceConcept`, depuis une mise en correspondance de concepts |
| `HAS_TARGET` | `xkos:targetConcept`, depuis une mise en correspondance de concepts |
| `PART_OF` | `dcterms:isPartOf` |

« Depuis le membre » veut dire que le triplet publié va dans l'autre sens :
le membre est `skos:inScheme` de son schéma. Une catégorie est
`skos:inScheme` de sa liste de codes même quand son code a un ID, et se
place donc entre les deux comme un nœud. Bien des classes DDI-CDI ont un
`HAS_SOURCE` et un `HAS_TARGET`. Seuls ceux d'une mise en correspondance de
concepts sont des termes XKOS, car la source d'une table de correspondance
est un niveau, pas un concept. Chaque nœud fait aussi partie
(`dcterms:isPartOf`) du nœud Dataset de son fichier.
[SKOS et XKOS](../advanced/skos-xkos.md) donne toute la correspondance.

Un texte DDI-L garde chacune de ses langues comme un littéral à part, sous
le seul prédicat du texte : `skos:prefLabel "Yes"@en, "Oui"@fr`. Un texte
sans langue est un littéral simple. [Le vocabulaire](../ns/1.0.md#les-textes-en-plusieurs-langues)
en donne les règles.

Les éléments `r:UserID` propres à un élément DDI-L sont des ressources
`ddigraph:UserID`, qu'il relie avec `ddigraph:userId`. Chacune a une
`ddigraph:userIdValue` et, quand elle a un type, un `ddigraph:userIdType`.
Voir [Les identifiants d'utilisateur](../ns/1.0.md#les-identifiants-dutilisateur).

### Les IRI des sujets

L'IRI d'un nœud est son identité, écrite en texte. Un URN DDI est repris
tel quel :

```text
urn:ddi:ie.cso:q-4711:1.0.0
```

Un URN est déjà unique au niveau mondial : créer un nouvel IRI
n'apporterait rien. Un enregistrement Codebook n'a pas d'URN : son IRI est
donc son ID délimité par son jeu de données,
`urn:ddigraph:scoped:{dataset}:{id}`. Un élément sans aucun ID reçoit un
IRI `urn:ddigraph:derived:...`. Chaque partie est encodée en pourcentage :
deux nœuds ne partagent jamais un IRI. [Identité des
nœuds](../user-guide/identity.md) donne le détail.

### Ce que l'export ajoute

Quelques ressources décrivent le graphe lui-même, pour que `read_graph`
puisse le reconstruire à l'identique :

- **Le nœud Dataset** représente le fichier, en tant que `dcat:Dataset`.
- **Une `ddigraph:Membership`** par nœud dit quel jeu de données le
  contient, et où il a été lu dans le fichier : `ddigraph:member`,
  `ddigraph:dataset`, `ddigraph:source`, `ddigraph:flavor` et
  `ddigraph:line`.
- **Un `rdf:Statement`** par relation nomme son sujet, son prédicat et son
  objet, et porte `ddigraph:ordinal` (sa place dans une liste ordonnée) et
  `ddigraph:resolution` (la façon dont la référence a trouvé son extrémité).
- **Un nœud de remplacement**, qui tient lieu d'une référence que le
  fichier n'a pas pu résoudre, porte `ddigraph:unresolvedReason`. La
  référence garde son triplet, et aucun autre nœud n'a ce prédicat. Voir
  [Les références à des éléments absents du fichier](../ns/1.0.md#les-references-a-des-elements-absents-du-fichier).
- **Une propriété de liste**, comme `external_references`, est une seule
  `rdf:List`, dans l'ordre.

Le [module 8](../curriculum/module-08-linked-data.md) du cours les montre dans un export.

## Les listes de codes sont du SKOS

Les listes de codes et les catégories sont la partie de DDI la plus utile
hors de DDI. Elles sortent en SKOS correct. Voici le fichier DDI-L de test,
avec quelques triplets omis :

```turtle
<urn:ddi:test.org:cl1:1.0> a skos:ConceptScheme,
        ddigraph:CodeList ;
    skos:prefLabel "Age Groups" ;
    ddigraph:hasCategory <urn:ddi:test.org:cat1:1.0> ;
    ddigraph:key "ed724a635f0c9de06038268d82ca19eb" .

<urn:ddi:test.org:cat1:1.0> a skos:Concept,
        ddigraph:Category ;
    skos:inScheme <urn:ddi:test.org:cl1:1.0> ;
    skos:prefLabel "Under 18" ;
    ddigraph:categoryLabel "Under 18" ;
    ddigraph:key "4fc41f4fb59acbab4031c11f34883242" .
```

Notez le sens. Le fichier DDI imbrique les catégories dans une liste de
codes, et `ddigraph:hasCategory` garde ce sens. SKOS met le lien sur le
membre, avec `skos:inScheme` : ce triplet va donc dans l'autre sens.
`skos:member` appartient à `skos:Collection`, pas à `skos:ConceptScheme`.

Les références externes forment une seule `rdf:List` de leurs valeurs, dans
l'ordre, sous `ddigraph:externalReferences`. Ce n'est pas `skos:exactMatch`,
qui dirait que le nœud est la même chose que chaque référence.

## Interroger avec SPARQL

Une fois le fichier chargé dans rdflib, vous pouvez l'interroger :

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

graph = rdflib.Graph().parse("survey.ttl", format="turtle")
rows = graph.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?category ?label ?scheme
    WHERE {
        ?category a skos:Concept ;
                  skos:prefLabel ?label ;
                  skos:inScheme ?scheme .
    }
""")

for category, label, scheme in rows:
    print(label, "in", scheme)
```

```text
Under 18 in urn:ddi:test.org:cl1:1.0
```

Un simple triplet n'a pas d'ordre. Pour lister les catégories d'une liste
de codes dans l'ordre, lisez le `rdf:Statement` de chaque relation, qui
porte son ordinal :

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

graph = rdflib.Graph().parse("survey.ttl", format="turtle")
rows = graph.query("""
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?ordinal ?label
    WHERE {
        ?edge rdf:subject <urn:ddi:test.org:cl1:1.0> ;
              rdf:predicate ddigraph:hasCategory ;
              rdf:object ?category ;
              ddigraph:ordinal ?ordinal .
        ?category skos:prefLabel ?label .
    }
    ORDER BY ?ordinal
""")

for ordinal, label in rows:
    print(ordinal, label)
```

```text
0 Under 18
```

Le même fichier se charge dans n'importe quel triplestore : Jena, GraphDB,
Virtuoso, Stardog, Blazegraph.

## Le garder dans Oxigraph

[Oxigraph][oxigraph] est un triplestore RDF avec SPARQL intégré. ddigraph
peut y écrire directement, sans fichier intermédiaire. Installez l'extra :

```bash
pip install "ddigraph[oxigraph]"
```

Ouvrez un magasin, écrivez-y un fichier, puis interrogez-le :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.oxigraph import OxigraphLens

lens = OxigraphLens("store")  # a folder; OxigraphLens() keeps the store in memory
lens.write(ir.parse("survey.xml", dataset_id="survey"), dataset_id="survey")

rows = lens.store.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?label
    WHERE {
        ?category a skos:Concept ;
                  skos:prefLabel ?label .
    }
""")
for row in rows:
    print(row["label"].value)
```

```text
Under 18
```

Le magasin contient les mêmes triplets qu'un export Turtle, dans son graphe par
défaut. La lentille ne lit ni ne modifie jamais un graphe nommé. Comme toute
lentille, elle relit un jeu de données avec `lens.read(dataset_id="survey")`
et en retire un avec `lens.purge("survey")`.

Chaque écriture, lecture et purge copie le graphe par défaut du magasin en
mémoire. Un appel ralentit donc à mesure que le magasin grossit, jusqu'à
quelques secondes à 100 000 triplets. Pour remplir un plus gros magasin,
exportez du Turtle avec `ddigraph export` et chargez le fichier avec
`Store.load` d'Oxigraph.

Oxigraph garde une étiquette de langue en minuscules. La lentille la rend
dans la casse usuelle, comme `en-US` : une étiquette écrite `EN` revient donc
sous la forme `en`. Oxigraph refuse aussi une étiquette qui n'est pas du
BCP 47 valide, comme `en-a`.

## Valider avec SHACL

`ddigraph shapes` écrit des formes SHACL pour ce que l'export écrit. Elles
sont générées à partir de la spécification de correspondance : elles ne
peuvent donc pas diverger.

```bash
ddigraph shapes -o shapes.ttl --flavor lifecycle
```

Il y a une forme par type de chaque variante. Elle vérifie qu'un nœud a
exactement une `ddigraph:key`, que chaque propriété a au plus une valeur du
bon type de données, et que chaque propriété requise est là, sauf sur un
nœud de remplacement. Un texte peut avoir un littéral par langue
(`sh:uniqueLang`), et au plus un sans langue. Chaque `ddigraph:userId`
doit être un `ddigraph:UserID` avec une valeur et au plus un type. Les
formes ne vérifient pas vers quoi pointe une
relation.

Passez `--flavor` quand vous validez des données réelles. Un fichier a
exactement une variante, et 21 noms de types, comme `Category`,
appartiennent à la fois à Codebook et à Lifecycle, avec des propriétés
différentes. Sans `--flavor`, un nœud de l'un de ces types passe s'il
correspond à la forme de l'une ou l'autre variante.

<!-- runnable -->

```python
import pyshacl
import rdflib

import ddigraph
from ddigraph.rdf.shacl import shapes_graph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

data = rdflib.Graph().parse("survey.ttl", format="turtle")
conforms, _report_graph, report = pyshacl.validate(
    data, shacl_graph=shapes_graph(flavor="lifecycle")
)

print("conforms:", conforms)
assert conforms, report
```

Un RDF exporté par ddigraph 0.5 n'est pas conforme. Exportez à nouveau le
fichier DDI.

### Validation incrémentale (expérimental)

!!! warning "Expérimental"
    La validation incrémentale est nouvelle dans 0.6.0, et elle peut changer
    dans n'importe quelle version. Une exécution complète de `pyshacl` reste
    la référence.

Une exécution SHACL complète sur un grand graphe prend des secondes. Mais
quand vous gardez un jeu de données dans le [dépôt](../user-guide/store.md),
chaque nouvelle génération ne change souvent que quelques nœuds.
`IncrementalReport`, dans `ddigraph.rdf.shacl_inc`, exécute `pyshacl` une
fois sur tout le graphe. Ensuite, `apply` prend un delta du dépôt et le
graphe qui le suit. Elle ne vérifie à nouveau que les nœuds que le delta
touche :

- chaque nœud que le delta ajoute, change ou retire ;
- les deux bouts de chaque relation qu'il ajoute ou retire ;
- le nœud Dataset.

Elle abandonne les anciens résultats de ces nœuds, et garde les autres.

**Pourquoi les résultats égalent une exécution complète.** Chaque forme
vérifie un nœud, qu'elle trouve par son type. Elle ne lit que les triplets
propres à ce nœud : ses types, sa clé et ses propriétés, et les cellules de
ses listes. Les résultats d'un nœud ne changent donc que quand ses propres
triplets changent, et la lentille RDF ne les change que pour un nœud que le
delta nomme. Un test le vérifie sur 500 deltas aléatoires, sur les fichiers
de test et des fichiers générés. Certains deltas cassent des nœuds, et des
deltas suivants les réparent. Après chaque delta, les résultats égalent
ceux d'une exécution complète.

Un résultat est un `ShapeResult` : le nœud focal, le chemin du résultat, le
composant de contrainte, la sévérité et la forme source. Ces cinq champs
nomment un résultat dans toute exécution avec le même graphe des formes.
Une forme de propriété est un nœud anonyme, donc comparez avec
`shape_results(graph, report.shapes)`. Le message et la valeur sont
laissés de côté. Le message change d'une version de `pyshacl` à l'autre. La
valeur est souvent un nœud anonyme, comme la tête d'une liste, dont
l'identifiant change chaque fois que le graphe est écrit.

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.rdf import RDFLens
from ddigraph.rdf.shacl_inc import IncrementalReport, shape_results
from ddigraph.store import Store


def graph_of(store, generation):
    lens = RDFLens()
    lens.write(store.read("survey", generation), dataset_id="survey")
    return lens.graph


store = Store("store")
chunks = list(ir.parse("survey.xml", dataset_id="survey"))
store.write("survey", chunks, memory_limit=2**26)
report = IncrementalReport(graph_of(store, 1), flavor="lifecycle")
print("results:", len(report.results))

# La version suivante du fichier perd une propriété requise.
for chunk in chunks:
    for node in chunk.nodes:
        if node.label == "QuestionItem":
            del node.properties["version"]
store.write("survey", chunks, memory_limit=2**26)

after = graph_of(store, 2)
results = report.apply(store.diff_rows("survey", 1, 2), after)
print("results:", len(results))
assert results == shape_results(after, report.shapes)
```

```text
results: 0
results: 1
```

L'API a trois parties :

- `IncrementalReport(graph, flavor=None)` exécute `pyshacl` une fois.
  `flavor` limite les formes, comme le fait `ddigraph shapes --flavor`.
  `report.results` contient les résultats, et `report.shapes` le graphe des
  formes.
- `report.apply(rows, graph)` prend les lignes de `Store.diff_rows` ou de
  `Store.changes`, et le graphe qui les suit, tel que la lentille RDF
  l'écrit. Elle renvoie les nouveaux résultats et les garde.
- `shape_results(graph, shapes)` est une exécution complète, pour comparer.

`apply` fait confiance au delta. Si vous changez le graphe d'une autre
façon, créez un nouveau rapport. Quand le graphe contient plusieurs jeux de
données qui partagent des nœuds, écrivez-les chaque fois dans le même
ordre. Un nœud partagé prend ses propriétés du jeu de données écrit en
dernier, donc un nouvel ordre peut changer un nœud qu'aucun delta ne nomme.
`apply` n'utilise pas l'option `focus_nodes` de `pyshacl` : dans `pyshacl`
0.40, cette option manque des résultats, comme un nombre dans une propriété
de texte.

Ces temps viennent de fichiers que `ddigraph.bench.generate` écrit, sur une
machine Linux à 4 processeurs (Python 3.14, `pyshacl` 0.40.2). Chacun est
la médiane de 5 deltas, et chaque delta change le nom de quelques nœuds :

| Fichier | Triplets | Exécution complète | 1 nœud | 10 nœuds | 100 nœuds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codebook, 5 020 nœuds | 105 212 | 3,4 s | 0,03 s | 0,03 s | 0,10 s |
| DDI-Lifecycle, 5 196 nœuds | 105 963 | 3,8 s | 0,09 s | 0,10 s | 0,15 s |
| DDI-CDI, 5 151 nœuds | 107 317 | 3,0 s | 0,02 s | 0,02 s | 0,07 s |

`pyshacl` relit les formes à chaque exécution, et les formes de
DDI-Lifecycle sont les plus grandes. Même un seul nœud y coûte donc plus.

## Relire du RDF

Le RDF est aussi un format d'entrée. `read_graph` lit le Turtle, le JSON-LD,
le N-Triples et le RDF/XML écrits par ddigraph dans le même flux que celui
des analyseurs DDI :

<!-- runnable -->

```python
import ddigraph
from ddigraph.rdf.reader import read_graph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

nodes = [node for chunk in read_graph("survey.ttl") for node in chunk.nodes]
print(len(nodes), "nodes read back")
print(sorted({node.label for node in nodes}))
```

```text
7 nodes read back
['Category', 'CodeList', 'Dataset', 'Instrument', 'QuestionConstruct', 'QuestionItem', 'Sequence']
```

L'aller-retour ne perd rien. Exportez un fichier, relisez-le, exportez-le à
nouveau : vous obtenez les mêmes triplets.

`read_graph` suit quelques règles :

- Il lit **un seul jeu de données**. Un fichier qui en contient plusieurs
  demande `dataset_id=`. `ddigraph.rdf.reader.datasets(graph)` liste les
  jeux de données que contient un graphe `rdflib`.
- Il lit **seulement ce que ddigraph a écrit**. Il tire l'identité de
  chaque nœud de son IRI et ne devine jamais. Un fichier sans jeu de
  données, un IRI qui n'est pas une identité, une clé qui ne correspond pas
  à son IRI, ou deux valeurs là où l'export n'en écrit qu'une, lèvent
  `ValueError`. Un RDF exporté par ddigraph 0.5 aussi.
- Il lit chaque relation dans son `rdf:Statement`, pas dans les simples
  triplets, et laisse hors du flux tout autre triplet que vous avez ajouté.

Vous pouvez aussi charger du RDF directement dans Neo4j. Il va dans le jeu
de données que contient le fichier :

```bash
ddigraph export survey.xml --format turtle -o out.ttl
ddigraph load out.ttl
```

## Construire votre propre graphe

`iter_graph` vous donne directement les nœuds et les relations, pour toute
variante DDI. Utilisez-le pour alimenter un magasin que ddigraph ne prend
pas en charge. Une relation nomme ses extrémités par leur clé, et chaque
extrémité arrive avant sa relation. Gardez donc le type de chaque nœud au
passage :

<!-- runnable -->

```python
from ddigraph import iter_graph
from ddigraph.urn import text

labels = {}
for chunk in iter_graph("cdi.xml"):
    for node in chunk.nodes:
        labels[node.key] = node.label
        print(node.label, text(node.identity))
    for edge in chunk.relationships:
        print(labels[edge.start], "-", edge.type, "->", labels[edge.end])
```

[disco]: https://rdf-vocabulary.ddialliance.org/discovery.html
[oxigraph]: https://github.com/oxigraph/oxigraph
[xkos]: https://rdf-vocabulary.ddialliance.org/xkos.html
