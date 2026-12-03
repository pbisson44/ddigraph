# Étude de cas : publier une liste de codes en données liées

Un institut statistique documente une enquête sur la population active en
DDI. Une personne extérieure veut savoir si les catégories de statut
d'emploi de cette enquête signifient la même chose que les siennes.

Rien dans le fichier DDI ne répond à cette question. Cette page montre
comment y répondre, avec la seule ligne de commande `ddigraph` et un petit
fichier DDI.

La suite de tests exécute chaque bloc de code ci-dessous, sauf le chargement
final dans Neo4j. Elle les exécute sur `tests/fixtures/fragment_instance.xml`,
un petit fichier DDI-L livré avec le dépôt. Pour suivre depuis un clone,
copiez-le d'abord : `cp tests/fixtures/fragment_instance.xml survey.xml`.

## Le point de départ

L'enquête est un fichier DDI-L. Demandez ce qu'il contient :

<!-- runnable -->

```bash
ddigraph detect survey.xml
```

## Étape 1 : convertir en RDF

<!-- runnable -->

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
sed -n '/^<urn:ddi:test.org:cat1:1.0>/,/ \.$/p' survey.ttl
```

Après le résumé de l'export, `sed` affiche l'unique catégorie :

```turtle
<urn:ddi:test.org:cat1:1.0> a skos:Concept,
        ddigraph:Category ;
    dcterms:identifier "urn:ddi:test.org:cat1:1.0" ;
    dcterms:isPartOf <urn:ddigraph:scoped:survey:%3Adataset> ;
    dcterms:publisher "test.org" ;
    owl:versionInfo "1.0" ;
    skos:inScheme <urn:ddi:test.org:cl1:1.0> ;
    skos:prefLabel "Under 18" ;
    ddigraph:categoryLabel "Under 18" ;
    ddigraph:ddiId "cat1" ;
    ddigraph:key "4fc41f4fb59acbab4031c11f34883242" .
```

Deux éléments comptent dans cette sortie.

Le sujet est l'URN DDI. `urn:ddi:test.org:cat1:1.0` est l'identifiant déjà
attribué par l'institut. ddigraph n'en invente pas un nouveau : le même
objet garde donc le même nom partout où il circule.

La catégorie est un `skos:Concept` et pointe vers sa liste de codes avec
`skos:inScheme`. Tout outil SKOS comprend cela, sans rien savoir de DDI.

Le reste est la trace propre à ddigraph. `ddigraph:key` est la clé du nœud
dans tous les backends. `dcterms:isPartOf` nomme le nœud Dataset, qui
représente le fichier. Le fichier contient aussi une `ddigraph:Membership`
pour chaque nœud et un `rdf:Statement` pour chaque relation, qui gardent
l'endroit où le nœud a été lu et l'ordre des relations. Le
[module 8](../curriculum/module-08-linked-data.md) du cours les montre.

## Étape 2 : vérifier le contenu

Les formes viennent de la spécification de correspondance, celle qui donne
aussi le schéma Neo4j. Elles vérifient la clé de chaque nœud, le type et le
nombre de chaque valeur, et la présence de chaque propriété requise :

<!-- runnable -->

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
ddigraph shapes -o shapes.ttl --flavor lifecycle
python - <<'PY'
import pyshacl
import rdflib

data = rdflib.Graph().parse("survey.ttl", format="turtle")
shapes = rdflib.Graph().parse("shapes.ttl", format="turtle")
conforms, _graph, report = pyshacl.validate(data, shacl_graph=shapes)
print("conforms:", conforms)
assert conforms, report
PY
```

Envoyez `shapes.ttl` avec les données : le destinataire peut lancer la même
vérification avant de leur faire confiance.

## Étape 3 : répondre à la question

La question initiale était de savoir si deux listes de codes concordent.
C'est désormais une requête SPARQL :

<!-- runnable -->

```python
import rdflib

import ddigraph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")
graph = rdflib.Graph().parse("survey.ttl", format="turtle")

rows = graph.query("""
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

    SELECT ?scheme ?label
    WHERE {
        ?concept skos:inScheme ?scheme ;
                 skos:prefLabel ?label .
    }
    ORDER BY ?label
""")

for scheme, label in rows:
    print(f"{label} -> {scheme}")
```

```text
Under 18 -> urn:ddi:test.org:cl1:1.0
```

Lancez la même requête sur la liste de codes de l'autre institut, et les
libellés se comparent côte à côte. Pour noter que deux catégories veulent
dire la même chose, ajoutez un triplet `skos:exactMatch` de l'une vers
l'autre. C'est le lien qui dit « cette catégorie est la même que celle
d'EuroVoc », et c'est ce qui rend la réponse vérifiable par une machine
plutôt que par la lecture de deux PDF.

Les références externes d'un fichier Codebook ne sont pas de tels liens :
elles sortent sous la forme d'une seule `rdf:List` des chaînes de
référence, sous `ddigraph:externalReferences`.

## Étape 4 : conserver le graphe

Le RDF n'est pas une impasse. Il se relit :

<!-- runnable -->

```python
import ddigraph
from ddigraph.rdf.reader import read_graph

ddigraph.export("survey.xml", "survey.ttl", format="turtle")

labels = sorted({node.label for chunk in read_graph("survey.ttl") for node in chunk.nodes})
print("recovered types:", labels)
```

Un collègue peut donc vous envoyer du Turtle, que vous chargez dans Neo4j
exactement comme s'il s'agissait du XML d'origine. Il va dans le jeu de
données que contient le fichier, ici `survey` :

```bash
ddigraph load survey.ttl
```

## Pourquoi ces détails comptent

Deux choses dans la sortie ci-dessus sont faciles à rater, et toutes deux
décident si le résultat vaut la peine d'être envoyé à quelqu'un.

Le prédicat est un terme publié, pas un nom de relation. Quand ddigraph a
besoin du sien, comme `ddigraph:hasCategory`, il se place à côté du terme
publié, dans un espace de noms qui se résout. Émettre `ddi:USES_CODELIST`
transporterait une convention de base de données dans un format destiné à
l'échange, et aucun consommateur ne la reconnaîtrait.

Le sujet conserve son URN intact. Aplatir `urn:ddi:test.org:cat1:1.0` en
quelque chose comme `urn_ddi_test.org_cat1_1.0` détruit le seul
identifiant sur lequel le monde DDI s'accorde déjà.

Ratez l'un des deux et le fichier s'analyse toujours — simplement, il ne se
joint à rien.
