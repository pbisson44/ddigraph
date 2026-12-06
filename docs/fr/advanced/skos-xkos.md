---
description: >-
  Comment ddigraph fait correspondre les listes de codes, les catégories et
  les classifications statistiques DDI à SKOS et XKOS, et comment les relier
  à une classification publiée par un tiers.
---

# SKOS et XKOS

!!! note "À qui s'adresse cette page ?"
    Cette page s'adresse aux équipes qui publient des listes de codes ou des
    classifications statistiques en données liées. Elle s'adresse aussi aux
    équipes qui veulent relier leurs listes de codes à une classification
    publiée par un tiers.

    **SKOS** (Simple Knowledge Organization System) est la norme du W3C pour
    les listes de codes, les thésaurus et les taxonomies. Une liste de codes
    est un schéma de concepts, et chacune de ses entrées est un concept.

    **XKOS** s'appuie sur SKOS pour les classifications statistiques, comme
    la NACE ou la CITP. Il ajoute les niveaux, les correspondances entre deux
    classifications et l'ordre des versions. La DDI Alliance le publie.

!!! tip "Intégré, contrairement à SDMX"
    Pour [SDMX](interoperability.md), vous construisez toute la
    correspondance vous-même. Pour SKOS et XKOS, ddigraph en fait l'essentiel :
    un export RDF donne à chaque liste de codes, catégorie et classification
    son type SKOS ou XKOS. Vous n'écrivez aucun Cypher pour cette partie.
    Relier vos listes de codes à une classification publiée par un tiers est
    la partie que vous construisez, comme le montre la
    [dernière section](#relier-a-une-classification-publiee).

## Exporter en SKOS et XKOS

Installez l'extra `rdf`, puis exportez n'importe quel fichier DDI :

```bash
pip install "ddigraph[rdf]"
ddigraph export survey.xml --format turtle -o survey.ttl
```

Chaque nœud reçoit deux types. L'un est sa classe publiée, de SKOS, XKOS ou
DISCO, que tout outil peut lire. L'autre est sa classe `ddigraph:`, qui
garde le label DDI, pour que ddigraph puisse relire l'export. La page du
[backend RDF](../backends/rdf.md) couvre le reste de l'export.

## Ce que ddigraph fait correspondre

### Classes

| Label DDI | Classe publiée |
| --- | --- |
| `CodeList`, `CodeScheme`, `CategoryScheme`, `ConceptScheme`, `StatisticalClassification` | `skos:ConceptScheme` |
| `CDICodeList`, `CDICategorySet`, `CDIConceptSystem`, `CDIStatisticalClassification` | `skos:ConceptScheme` |
| `Category`, `Concept`, `ClassificationItem` | `skos:Concept` |
| `CDICategory`, `CDIConcept`, `CDIClassificationItem` | `skos:Concept` |
| `ClassificationLevel`, `CategoryGroup`, `ConceptGroup` | `xkos:ClassificationLevel` |
| `ClassificationCorrespondenceTable`, `CDICorrespondenceTable`, `CDIConceptSystemCorrespondence` | `xkos:Correspondence` |
| `CDIConceptMap` | `xkos:ConceptAssociation` |

Un `Code` DDI-L n'a pas de classe SKOS. Sa catégorie est le concept : c'est
la catégorie qui porte le libellé, et elle appartient au schéma de la liste
de codes.

### Propriétés

| Propriété du graphe | Propriété publiée |
| --- | --- |
| `label` | `skos:prefLabel`, sur un nœud qui a une classe SKOS |
| `description` | `skos:definition`, sur un nœud qui a une classe SKOS |
| `code` | `skos:notation` |
| `rationale` | `skos:scopeNote` |

Sur tout autre nœud, `label` est `rdfs:label` et `description` est
`dcterms:description`.

### Relations

| Relation | Propriété publiée |
| --- | --- |
| `HAS_CATEGORY` | `skos:inScheme`, de la catégorie vers sa liste de codes |
| `HAS_CODE`, `HAS_CONCEPT`, `HAS_CLASSIFICATION_ITEM` | `skos:inScheme`, du membre vers son schéma |
| `IN_SCHEME` | `skos:inScheme` |
| `HAS_CONCEPT_MAP` | `xkos:madeOf` |
| `HAS_SOURCE` | `xkos:sourceConcept`, depuis une mise en correspondance de concepts |
| `HAS_TARGET` | `xkos:targetConcept`, depuis une mise en correspondance de concepts |
| `IS_SUCCESSOR_OF` | `xkos:follows` |
| `IS_PREDECESSOR_OF` | `xkos:follows`, depuis l'autre extrémité |

Le graphe va d'un conteneur vers ses membres, car c'est ainsi que le XML
s'imbrique. SKOS place le lien sur le membre : `skos:inScheme` va donc dans
l'autre sens.

DDI 3.2 et 3.3 donnent à chaque code un ID propre : un code DDI-L est donc
un nœud entre la liste de codes et la catégorie :
`CodeList -CONTAINS-> Code -HAS_CATEGORY-> Category`. La catégorie reste
`skos:inScheme` de la liste de codes.

DDI-CDI a deux sortes de correspondance : la table de correspondance et la
correspondance entre systèmes de concepts. Les deux tiennent leurs mises en
correspondance de concepts par `HAS_CONCEPT_MAP` : les deux en sont donc
`xkos:madeOf`. Bien des classes DDI-CDI ont un `HAS_SOURCE` et un
`HAS_TARGET`, mais seuls ceux d'une mise en correspondance de concepts sont
des termes XKOS. La source et la cible d'une table de correspondance sont
des niveaux, pas des concepts.

Chaque relation garde aussi son propre prédicat `ddigraph:`, dans le sens du
graphe. Une relation absente du tableau n'a que celui-là.

### Ce qui n'a pas de correspondance

XKOS a plus de termes que ddigraph n'en écrit. Les niveaux d'une
classification ne gardent que leurs prédicats `ddigraph:` : ddigraph n'écrit
ni `xkos:levels`, ni `xkos:depth`, ni `xkos:classifiedUnder`.

## Interroger l'export en SPARQL

Tout outil SKOS peut lire l'export. Cet exemple liste chaque liste de codes
et ses réponses, avec des termes SKOS seulement :

<!-- runnable -->

```python
from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

graph = build_graph(iter_graph("tests/fixtures/fragment_instance.xml"))

query = """
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?list ?answer WHERE {
  ?scheme a skos:ConceptScheme ; skos:prefLabel ?list .
  ?concept skos:inScheme ?scheme ; skos:prefLabel ?answer .
}
ORDER BY ?list ?answer
"""
for row in graph.query(query):
    print(f"{row.list}: {row.answer}")
```

```text
Age Groups: Under 18
```

Pour XKOS, cette requête liste les paires de concepts que relie chaque
correspondance, avec des termes XKOS et SKOS seulement. Le fichier contient
une correspondance de chaque sorte :

<!-- runnable -->

```python
from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

graph = build_graph(iter_graph("tests/fixtures/cdi_correspondence.xml"))

query = """
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
SELECT ?source ?target WHERE {
  ?correspondence a xkos:Correspondence ; xkos:madeOf ?map .
  ?map xkos:sourceConcept/skos:prefLabel ?source ;
       xkos:targetConcept/skos:prefLabel ?target .
}
ORDER BY ?source
"""
for row in graph.query(query):
    print(f"{row.source} -> {row.target}")
```

```text
18 to 64 -> 18 to 64 years
Farming -> Agriculture
Under 18 -> 0 to 17
```

## Relier à une classification publiée {#relier-a-une-classification-publiee}

Les instituts de statistique publient des classifications comme la CITP et
la NACE en SKOS ou en XKOS. Reliez vos catégories à leurs postes, et un
outil verra que votre réponse veut dire la même chose que leur poste. SKOS a
des propriétés de correspondance pour cela :

- `skos:exactMatch` : les deux veulent dire la même chose.
- `skos:closeMatch` : ils sont assez proches pour la plupart des usages.
- `skos:broadMatch` et `skos:narrowMatch` : l'un est plus large que l'autre.

ddigraph n'en écrit aucune. Comme pour SDMX, vous les construisez vous-même,
en RDF ou dans Neo4j.

### En RDF

Chargez l'export et la classification publiée dans un même graphe. Ajoutez
ensuite un `skos:exactMatch` de chaque catégorie vers le poste qui a le même
libellé :

```sparql
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
CONSTRUCT { ?category skos:exactMatch ?item }
WHERE {
  ?category a skos:Concept ; skos:inScheme ?list ; skos:prefLabel ?label .
  ?item skos:inScheme <http://example.org/classification/occupations> ;
        skos:prefLabel ?itemLabel .
  FILTER (lcase(str(?label)) = lcase(str(?itemLabel)))
}
```

Avec `rdflib`, ajoutez le résultat au graphe et enregistrez-le :

```python
from rdflib import Graph

graph = Graph().parse("survey.ttl").parse("occupations.ttl")
for triple in graph.query(MATCH):  # MATCH est la requête CONSTRUCT ci-dessus
    graph.add(triple)
graph.serialize("survey-linked.ttl")
```

Faites plutôt correspondre `skos:notation` quand les deux côtés ont des
codes. Le `code` d'une catégorie Codebook est sa `skos:notation`. Une
catégorie DDI-L n'a pas de `skos:notation` : la valeur est sur son `Code`,
en `ddigraph:value`, et le code pointe vers la catégorie par
`ddigraph:hasCategory`.

### Dans Neo4j

!!! warning "Un modèle, pas une fonctionnalité"
    Tout ce qui suit est un modèle que vous construisez vous-même, avec votre
    propre Cypher. Cela comprend les nœuds `SKOSConceptScheme` et
    `SKOSConcept`, et les relations `IN_SKOS_SCHEME`, `EXACT_MATCH` et
    `CLOSE_MATCH`. Les labels commencent par `SKOS` : ils ne se mélangent
    donc jamais aux nœuds `Concept` et `ConceptScheme` qu'écrit ddigraph, et
    ddigraph n'écrit aucun de ces types de relation. Ces nœuds ne sont pas
    des `DDINode` : `--replace` les laisse donc en place. Leurs relations
    vers un nœud DDI disparaissent quand une purge supprime ce nœud.

Chargez les postes de la classification publiée :

<!-- cypher: illustrative -->

```cypher
// Une classification publiée (créée par vous)
MERGE (s:SKOSConceptScheme {uri: $scheme_uri})
SET s.pref_label = $scheme_label
WITH s
UNWIND $items AS item
MERGE (c:SKOSConcept {uri: item.uri})
SET c.notation = item.notation, c.pref_label = item.label
MERGE (c)-[:IN_SKOS_SCHEME]->(s)
```

Reliez chaque catégorie d'une liste de codes au poste qui a le même
libellé :

<!-- cypher: illustrative -->

```cypher
MATCH (:CodeList {urn: $code_list})-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
MATCH (item:SKOSConcept)-[:IN_SKOS_SCHEME]->(:SKOSConceptScheme {uri: $scheme_uri})
WHERE toLower(cat.label) = toLower(item.pref_label)
MERGE (cat)-[m:EXACT_MATCH]->(item)
SET m.method = 'label', m.matched_on = datetime()
RETURN cat.label, item.notation
```

Listez ensuite les catégories qui n'ont encore aucune correspondance :

<!-- cypher: illustrative -->

```cypher
MATCH (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
WHERE NOT (cat)-[:EXACT_MATCH|CLOSE_MATCH]->(:SKOSConcept)
RETURN cl.label AS code_list, cat.label AS unmatched
```

L'étape `[:CONTAINS*0..1]` atteint les catégories, que chaque code ait un ID
propre ou non ([modèle des relations](../user-guide/relationships.md)).
