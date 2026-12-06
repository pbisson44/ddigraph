---
description: >-
  Les paquets frères de ddigraph : ddi-l écrit, modifie, vérifie et analyse
  (lint) le XML DDI Lifecycle, et ddi2sdmx fait du DDI du SDMX. Quel paquet
  fait quoi, comment faire une FragmentInstance que ddigraph charge, et
  comment trouver la question DDI derrière un composant SDMX.
---

# Utiliser ddigraph avec ddi-l et ddi2sdmx

ddigraph a deux paquets frères, du même auteur. Chacun travaille à une
étape différente :

- **[ddi-l](https://pbisson44.github.io/ddi-l/latest/fr/) travaille sur le
  fichier DDI.** Il écrit du DDI Lifecycle 3.3 et le modifie. Il vérifie le
  fichier selon les schémas DDI, et son analyse (lint) trouve les problèmes
  que les schémas ne voient pas.
- **ddigraph travaille sur le graphe.** Il lit des fichiers DDI Codebook,
  DDI-L et DDI-CDI. Il les écrit dans Neo4j, en RDF, dans des tables SQL,
  avec NetworkX ou pandas, où vous interrogez plusieurs fichiers et plusieurs
  études à la fois.
- **[ddi2sdmx](https://pbisson44.github.io/ddi2sdmx/fr/) fait du fichier
  DDI du SDMX.** Il écrit les listes de codes, les concepts, la structure de
  données et le flux de données qu'un registre SDMX charge. Il note aussi
  d'où vient chacun.

Aucun n'a besoin des autres. Ils se rejoignent au fichier DDI, et à l'URN
qui nomme chaque élément DDI, `urn:ddi:agence:id:version`. ddigraph nomme
ses nœuds par elle, et ddi2sdmx nomme ses sources par elle.

## Quel paquet utiliser

| Vous voulez | Utilisez |
| ----------- | -------- |
| Écrire une nouvelle étude DDI-L, en Python ou depuis des tableurs | ddi-l |
| Corriger ou modifier un fichier DDI-L | ddi-l |
| Vérifier un fichier selon les schémas DDI | l'un des trois : `ddi validate`, `ddigraph validate` ou `ddi2sdmx convert --validate-input` |
| Trouver ce que les schémas ne voient pas | ddi-l : `ddi lint` |
| Faire d'une `DDIInstance` une `FragmentInstance` | ddi-l : `ddi to-fragment` |
| Charger du DDI Codebook, DDI-L ou DDI-CDI dans un graphe | ddigraph |
| Interroger plusieurs fichiers et études à la fois | ddigraph |
| Exporter le graphe en RDF, JSON, CSV ou Arrow | ddigraph |
| Faire d'une étude des structures SDMX | ddi2sdmx |
| Trouver la question DDI derrière un composant SDMX | la provenance de ddi2sdmx, avec le RDF de ddigraph |

```mermaid
flowchart LR
    A["Tableurs, scripts,<br>autres outils"] --> B["ddi-l<br>écrire et modifier"]
    B --> C["ddi-l<br>valider et analyser"]
    C --> D["ddi-l<br>to-fragment"]
    D --> E["ddigraph<br>charger ou exporter"]
    E --> F[("Neo4j, RDF, SQL,<br>NetworkX, pandas")]
    C --> G["ddi2sdmx<br>convertir"]
    G --> H[("Structures SDMX<br>et provenance")]
    H -.-|"mêmes URN DDI"| F
```

## Charger une DDIInstance

ddigraph ne charge un fichier DDI-L que si sa racine est
`<FragmentInstance>`. Voir
[Seul FragmentInstance se charge](fragments.md#seul-fragmentinstance-se-charge).
Beaucoup d'outils écrivent plutôt une `<DDIInstance>`, où une étude contient
ses éléments en ligne. ddi-l aussi, quand il enregistre une étude.

ddi-l convertit un tel fichier. Chaque élément passe dans un `<Fragment>` à
lui, et une référence prend sa place. L'agence, l'identifiant et la version
de chaque élément sont gardés : chaque référence trouve donc toujours son
élément. En ligne de commande :

```bash
pip install "ddi-l>=0.2.2"
ddi validate study.xml
ddi to-fragment study.xml -o study-fragment.xml
ddigraph load study-fragment.xml --dataset-id study
```

En Python, avec les deux paquets installés :

```python
import ddi_l as ddi
import ddigraph

ddi.read_ddi("study.xml").to_fragment().save("study-fragment.xml")
result = ddigraph.export("study-fragment.xml", "study.json", format="json")
print(result.nodes, "nodes,", result.relationships, "relationships")
```

La conversion porte sur le DDI 3.3. ddi-l vérifie et analyse aussi les
fichiers DDI 3.1 et 3.2, mais ne les convertit pas. La page de ddi-l
[Convertir une étude en fragments](https://pbisson44.github.io/ddi-l/latest/fr/colectica/#convertir-une-etude-en-fragments)
donne les détails.

## Construire une étude, puis la charger

ddi-l peut aussi écrire l'étude au départ. Ceci construit une petite
enquête, la vérifie et l'enregistre en `FragmentInstance` :

```python
import ddi_l as ddi

survey = ddi.new_study(title="Pet survey", agency="example.org")
question = survey.add_question(text="How many pets live in your home?", label="Pet count question")
survey.add_variable(name="PetCount", question=question, label="Number of pets")

print(survey.validate(), survey.lint())  # [] []: no problems
survey.to_fragment().save("pets-fragment.xml")
```

`ddigraph preview pets-fragment.xml` montre ensuite le graphe qu'il devient :

```text
Nodes: 8   Relationships: 8

Node types
  DataCollection  1
  Dataset         1
  LogicalProduct  1
  QuestionItem    1
  QuestionScheme  1
  StudyUnit       1
  Variable        1
  VariableScheme  1

Relationships
  (DataCollection)-[:IN_QUESTION_SCHEME]->(QuestionScheme)  1
  (Dataset)-[:HAS_ENTRY_POINT]->(StudyUnit)  1
  (LogicalProduct)-[:IN_VARIABLE_SCHEME]->(VariableScheme)  1
  (QuestionScheme)-[:ASKS_QUESTION]->(QuestionItem)  1
  (StudyUnit)-[:HAS_DATA_COLLECTION]->(DataCollection)  1
  (StudyUnit)-[:LOGICALPRODUCT]->(LogicalProduct)  1
  (Variable)-[:REFERENCES_QUESTION]->(QuestionItem)  1
  (VariableScheme)-[:REFERENCES_VARIABLE]->(Variable)  1
```

## Vérifier un fichier avant de le charger

`ddigraph validate` vérifie un fichier selon le schéma DDI. Un fichier peut
passer et rester faux. L'analyse (lint) de ddi-l va plus loin. Par exemple :

- `ddi.reference.integrity` signale une référence vers un élément que le
  fichier ne contient pas. Dans le graphe, cette référence aboutirait à un
  nœud provisoire.
- `text.placeholder-unresolved` signale un texte de gabarit resté en place,
  comme `[insert date]`.
- `colectica.flow.unreachable` signale une question qu'aucun répondant
  n'atteint.

```bash
ddi lint study.xml
```

La [référence des règles lint](https://pbisson44.github.io/ddi-l/latest/fr/lint-rules/)
de ddi-l les décrit toutes.

## Faire de l'étude du SDMX

ddi2sdmx convertit les variables d'un fichier de données. Le fichier DDI-L
doit donc en décrire un dans une `PhysicalInstance`. Sinon, ddi2sdmx
s'arrête avec `No PhysicalInstance elements found`. ddi-l en ajoute une avec
`add_item()`.

Ceci ajoute une question codée et le fichier de données à l'enquête
ci-dessus. Puis il enregistre l'étude deux fois : en `DDIInstance` et en
`FragmentInstance`.

```python
from ddi_l.models.logicalproduct import Category
from ddi_l.models.physical import PhysicalInstance

regions = survey.add_code_list(name="Region codes", label="Region codes")
for value, name in [("1", "North"), ("2", "South")]:
    regions.add_code(value, survey.add_item(Category, name=name, label=name))
where = survey.add_question(text="Where do you live?", label="Region question")
survey.add_variable(name="Region", question=where, label="Region").set_coded(regions)

# ddi2sdmx convertit les variables d'un fichier de données : décrivez-le.
data_file = survey.add_item(PhysicalInstance, name="Pet survey 2026")
data_file.set_data_file("https://example.org/pets-2026.csv")

print(survey.validate(), survey.lint())  # [] []: aucun problème
survey.save("pets.xml")
survey.to_fragment().save("pets-fragment.xml")
```

Puis convertissez-la :

```bash
ddi2sdmx convert --physical pets.xml --agency EXAMPLE \
    --output-sdmx pets_DSD.xml --output-prov pets_prov.ttl
```

```text
--- Conversion summary ---
Input          : DDI-L 3.3
Variables      : 2
Codelists      : 1
Dimensions     : 1
Attributes     : 1
Questions linked: 2
```

La variable codée `Region` devient la dimension `REGION`, avec la liste de
codes `CL_REGION_CODES`. `PetCount` devient l'attribut `PETCOUNT`. La
[page sur la correspondance](https://pbisson44.github.io/ddi2sdmx/fr/concepts/mapping/)
de ddi2sdmx dit pourquoi. `pets_prov.ttl` est la provenance. Elle dit de
quel élément DDI vient chaque élément SDMX, par son URN DDI.

## Trouver la question derrière un composant SDMX

Le RDF de ddigraph nomme chaque nœud par son URN DDI, la même URN que celle
de la provenance. Mettez les deux fichiers dans un même graphe RDF, et une
requête va de chaque composant SDMX à la variable DDI d'où il vient. Puis
elle va jusqu'à la question de cette variable.

ddigraph ne charge le DDI-L qu'en `FragmentInstance` : exportez donc le
fichier de fragments. ddi-l a gardé chaque agence, identifiant et version en
l'écrivant : ses URN sont donc celles de `pets.xml`.

```bash
ddigraph export pets-fragment.xml -o pets.ttl --format turtle
```

Enregistrez cette requête dans `trace.rq` :

```sparql
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX ddi2sdmx: <https://ddi2sdmx.example.org/prov#>
SELECT ?type ?component ?question WHERE {
  ?component prov:wasDerivedFrom ?variable ;
             ddi2sdmx:sdmxType ?type .
  ?variable ddigraph:referencesQuestion/disco:questionText ?question .
  FILTER (?type IN ("Dimension", "DataAttribute"))
}
ORDER BY ?type
```

Puis lancez-la avec rdflib, que `ddigraph[rdf]` installe :

```python
from pathlib import Path

from rdflib import Graph

graph = Graph()
graph.parse("pets.ttl")  # le graphe de l'étude, par ddigraph
graph.parse("pets_prov.ttl")  # d'où vient chaque élément SDMX
for row in graph.query(Path("trace.rq").read_text()):
    print(*row, sep="  ")
```

```text
DataAttribute  urn:sdmx:org.sdmx.infomodel.datastructure.DataAttribute=EXAMPLE:PETS(1.0.0).PETCOUNT  How many pets live in your home?
Dimension  urn:sdmx:org.sdmx.infomodel.datastructure.Dimension=EXAMPLE:PETS(1.0.0).REGION  Where do you live?
```

Pour plusieurs conversions, `ddi2sdmx prov load` les garde toutes dans un
même magasin, et `ddi2sdmx prov query` lance la même requête. La page de
ddi2sdmx
[Utiliser ddi2sdmx avec ddi-l et ddigraph](https://pbisson44.github.io/ddi2sdmx/fr/guide/sister-packages/)
montre comment.

Dans Neo4j, `ddigraph load` garde l'URN de chaque nœud DDI-L dans sa
propriété `urn`, que `ddigraph bootstrap` indexe. La provenance peut donc
relier les nœuds SDMX que vous chargez à leurs variables DDI par URN, et non
par nom. Voir
[Relier par URN avec ddi2sdmx](../advanced/interoperability.md#relier-par-urn-avec-ddi2sdmx).

## Garder des identités stables

ddigraph nomme un nœud DDI-L par son URN, faite de l'agence, de
l'identifiant et de la version de l'élément. Voir
[Identité des nœuds](identity.md). Le même élément chargé depuis deux
fichiers est un seul nœud. Gardez-le en tête quand ddi-l écrit vos
fichiers :

- **Construisez une fois, puis modifiez.** `ddi.new_study()` donne de
  nouveaux identifiants à chaque exécution. Un script qui reconstruit l'étude
  à chaque fois donne à ddigraph de nouveaux éléments à chaque fois.
  Enregistrez l'étude une fois. Puis ouvrez-la avec `ddi.read_ddi()` pour la
  modifier.
- **Changez la version, pas l'identifiant.** Une nouvelle version d'un
  élément est un nouveau nœud, à côté de l'ancien. Les deux gardent
  l'identifiant de l'élément : une requête retrouve donc toutes ses versions.
- **Rechargez avec `--replace`.** L'option supprime le jeu de données, puis
  charge de nouveau le fichier. Un nœud qu'un autre jeu de données contient
  aussi reste en place.

Il en va de même pour ddi2sdmx. Sa provenance nomme la version de chaque
élément qu'il a lu. Quand vous modifiez l'étude, convertissez-la de nouveau,
et chargez aussi le nouveau fichier dans ddigraph.

## Autres fichiers

- **Les exports Colectica** sont déjà des fichiers `FragmentInstance` :
  ddigraph et ddi2sdmx les lisent tels quels. ddi-l peut les analyser avant,
  et les modifier sans changer leur mise en forme.
- **Les fichiers DDI Codebook** se chargent directement dans ddigraph, et
  ddi2sdmx les convertit aussi. Pour réutiliser leurs questions et leurs
  variables d'une étude à l'autre, réécrivez-les en DDI-L avec ddi-l, comme
  le montre
  [le module 20 de son cours](https://pbisson44.github.io/ddi-l/latest/fr/curriculum/module-20-codebook-to-lifecycle/).

## Du RDF avec chaque paquet

- **`ddi to-jsonld`** (ddi-l) écrit un court résumé d'une étude dans le
  vocabulaire DDI-RDF Discovery (DISCO), pour un catalogue de données.
- **`ddigraph export --format turtle`** écrit tout le graphe, chaque nœud et
  chaque relation, dans [le vocabulaire de ddigraph](../ns/1.0.md). Ce
  vocabulaire est aligné sur DISCO, SKOS et XKOS, et ddigraph peut le
  recharger.
- **`ddi2sdmx convert --output-prov`** écrit sa provenance en PROV-O. Elle
  nomme chaque élément DDI par la même URN que le RDF de ddigraph.

## Installer les trois

```bash
pip install "ddigraph[rdf]" "ddi-l>=0.2.2" ddi2sdmx
```

Utilisez Python 3.12 ou plus récent, que demande ddigraph. ddi-l et ddi2sdmx
fonctionnent à partir de 3.11. Chaque paquet apporte sa propre copie des
schémas DDI : ils s'installent côte à côte. `to_fragment()` est arrivé dans
ddi-l 0.2.2. Demander 0.2.2 ou plus récent met aussi à jour un ddi-l plus
ancien déjà installé. Les exemples de cette page ont été vérifiés avec ddi-l
0.2.2 et ddi2sdmx 0.0.1.
