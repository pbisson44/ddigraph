---
description: >-
  Toutes les réponses aux exercices et aux quiz du programme de formation
  ddigraph sur une page, pour les instructeurs.
---

# Corrigés

Toutes les réponses aux exercices et aux quiz du programme, sur une page, pour
les instructeurs. En suivant un module, l'apprenant peut plutôt ouvrir la
réponse sous chaque exercice et chaque question.

Cette page est construite à partir des modules par
`scripts/generate_answer_keys.py`, et un test vérifie qu'elle leur correspond.
Le code est le même que dans les modules, où les tests l'exécutent et
vérifient ce qu'il affiche.

<!-- answer-keys:start -->

## [Module 1 : Ce que sont les métadonnées DDI, et pourquoi un graphe](module-01-metadata-as-a-graph.md)

### Exercices

**Exercice 1 (O2, O5).**

```python
from pathlib import Path

import ddigraph

for name in ("lfs_correspondence.xml", "reusable_fragments.xml", "cdi_valid_minimal.xml"):
    path = Path("tests/fixtures") / name
    print(name, ddigraph.detect(path))
```

```text
lfs_correspondence.xml cdi
reusable_fragments.xml codebook
cdi_valid_minimal.xml cdi
```

`lfs_correspondence.xml` ne contient aucune question. Il fait
correspondre les groupes d'âge et les niveaux de scolarité de l'enquête
à d'autres regroupements. Sa racine est un `<Wrapper>` CDI : c'est donc
du CDI. Les deux autres sont de petits fichiers de test, chacun rendu
étrange exprès. `reusable_fragments.xml` sonne comme un fichier
Lifecycle, mais son élément racine est `<codeBook>`.
`cdi_valid_minimal.xml` ne contient que sa racine, `<DDICDIModels>`. Ce
n'est pas `<Wrapper>`, mais elle est dans l'espace de noms CDI, et cela
suffit. `detect` lit l'élément racine, jamais le nom.

**Exercice 2 (O4).**

```bash
grep -n -A 4 "<d:Instrument " tests/fixtures/lfs_lifecycle.xml
```

```text
9:    <d:Instrument isUniversallyUnique="true">
10-      <r:URN>urn:ddi:example.nso:lfs-instrument:1</r:URN><r:Agency>example.nso</r:Agency><r:ID>lfs-instrument</r:ID><r:Version>1</r:Version>
11-      <d:InstrumentName><r:String xml:lang="en">LFS questionnaire</r:String></d:InstrumentName>
12-      <r:Label><r:Content xml:lang="en">Labour Force Survey questionnaire, 2025</r:Content></r:Label>
13-      <d:ControlConstructReference><r:Agency>example.nso</r:Agency><r:ID>lfs-main</r:ID><r:Version>1</r:Version><r:TypeOfObject>Sequence</r:TypeOfObject></d:ControlConstructReference>
```

La référence de la ligne 13 se trouve dans l'`Instrument` : la réponse
est donc `urn:ddi:example.nso:lfs-main:1`, une `Sequence` : la séquence
principale. Elle contient six autres références. Les cinq premières
mènent aux questions `SEX`, `AGE`, `REGION`, `EDUC` et `WORK`. La
sixième mène à un choix, « Worked last week? » (a travaillé la semaine
dernière ?). On pose `HOURS` à une personne qui a travaillé, et à
toutes les autres les questions de recherche d'emploi, `LOOK` et
`AVAIL`. Suivre une référence après l'autre, c'est parcourir un chemin
du graphe.

**Exercice 3 (O3).**

```bash
grep -n -e 'fileDscr ID' -e 'varQnty' -e '<var ID' -e 'fileid' tests/fixtures/lfs_codebook.xml
```

```text
34:  <fileDscr ID="F1">
38:      <dimensns><varQnty>7</varQnty></dimensns>
43:    <var ID="V1" name="SEX" intrvl="discrete">
44:      <location fileid="F1"/>
52:    <var ID="V2" name="AGE" intrvl="contin">
53:      <location fileid="F1"/>
60:    <var ID="V3" name="AGEGRP" intrvl="discrete">
61:      <location fileid="F1"/>
73:    <var ID="V4" name="REGION" intrvl="discrete">
74:      <location fileid="F1"/>
85:    <var ID="V5" name="EDUC" intrvl="discrete">
86:      <location fileid="F1"/>
97:    <var ID="V6" name="ILOSTAT" intrvl="discrete">
98:      <location fileid="F1"/>
107:    <var ID="V7" name="HOURS" intrvl="contin">
108:      <location fileid="F1"/>
```

Sept relations, de `(V1)-[:IN_FILE]->(F1)` à `(V7)-[:IN_FILE]->(F1)`.
La description du fichier de données concorde : `<varQnty>7</varQnty>`
dit qu'il contient sept variables. Dans une table, vous garderiez une
colonne « fichier » et feriez une jointure dessus. Dans un graphe, le
lien est une relation que l'on suit, dans un sens comme dans l'autre.

### Quiz

**Question 1 (O1) : Un fichier de données a une colonne `EDUC` qui contient les valeurs 1 à 5. De quoi avez-vous besoin avant de pouvoir l'utiliser ?**

**B.** Les chiffres ne veulent rien dire tant que les métadonnées
ne disent pas ce qui a été demandé et ce que représente chaque
code. Le type de données (D) dit que les valeurs sont des nombres
entiers, pas ce qu'elles signifient.

**Question 2 (O2) : L'élément racine d'un fichier est `<FragmentInstance>`. De quelle variante s'agit-il ?**

**C.** `<FragmentInstance>` est la racine d'un fichier DDI-L. Pas
besoin de le charger : l'élément racine suffit, et c'est tout ce
que lit `ddigraph detect`.

**Question 3 (O3) : Pourquoi une question comme « quelles variables remontent à cette liste de codes ? » convient-elle mieux à un graphe qu'à des tables ?**

**B.** La longueur du chemin dépend de la profondeur d'imbrication,
si bien qu'une chaîne fixe de jointures ne convient pas. Un motif
comme `[*1..5]` suit autant de relations qu'il le faut. A est
tentant, mais la vitesse n'est pas l'enjeu : la question devient
facile à écrire.

**Question 4 (O4) : Une référence contient l'agence `example.nso`, l'ID `cl-sex` et la version `1`. Quel URN désigne-t-elle ?**

**C.** Un URN DDI s'écrit `urn:ddi:` puis l'agence, l'ID et la
version, dans cet ordre. D oublie la version, or deux versions d'un
même objet sont deux objets différents.

**Question 5 (O5) : Vous renommez `lfs_lifecycle.xml` en `codebook.xml`, puis vous lancez `ddigraph detect codebook.xml`. Qu'affiche la commande ?**

**B.** `detect` lit l'élément racine, `<FragmentInstance>`, et
ignore le nom du fichier. Renommer un fichier ne change pas son
contenu.

**Question 6 (O2, O3) : Quelle variante écrit ses liens sous forme d'éléments de référence explicites, chacun avec une agence, un ID et une version ?**

**B.** Une référence DDI-L, comme `<r:CodeListReference>`, nomme sa
cible par agence, ID et version. Codebook relie les choses par des
ID uniques seulement dans le fichier, et CDI emploie ses propres
identifiants et des éléments d'association.

## [Module 2 : Préparer votre environnement](module-02-setup.md)

### Exercices

**Exercice 1 (O1, O3).**

```python
import sys

import ddigraph

print(sys.version_info >= (3, 12))
print(ddigraph.__version__)
```

```text
True
0.6.1
```

`sys.version_info` se compare comme un tuple : `(3, 14, 0) >= (3, 12)`
vaut donc `True`. Le simple fait d'obtenir un numéro de version montre
que ce Python sait importer ddigraph.

**Exercice 2 (O2, O3).**

```bash
cd tests
ddigraph detect tests/fixtures/lfs_codebook.xml 2>&1 || echo "exit code $?"
cd ..
ddigraph detect tests/fixtures/lfs_codebook.xml
```

```text
usage: ddigraph detect [-h] [--json] xml_path
ddigraph detect: error: argument xml_path: DDI XML path must reference a readable file: tests/fixtures/lfs_codebook.xml
exit code 2
Format: codebook
File: .../tests/fixtures/lfs_codebook.xml
```

Un chemin relatif part du dossier courant. Depuis `tests`,
`tests/fixtures/...` désigne `tests/tests/fixtures/...`, qui n'existe
pas. Revenir à la racine règle le problème.

**Exercice 3 (O4, O5).**

Pour Docker, démarrez le serveur et définissez les variables (en Bash) :

```bash
docker run -d --name neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password neo4j:5
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=password
```

Laissez à Neo4j quelques secondes pour démarrer, puis lancez :

```python
from neo4j import GraphDatabase

from ddigraph.config import Settings

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    driver.verify_connectivity()
print("Connected as", settings.neo4j_user)
```

```text
Connected as neo4j
```

`Settings()` lit les mêmes variables, et le même fichier `.env`, que
chaque commande `ddigraph`. Si cette connexion fonctionne,
`ddigraph load` fonctionnera aussi. Avec Aura, le nom d'utilisateur est
celui de son fichier.

### Quiz

**Question 1 (O1) : Le module 6 vérifie des graphes avec SHACL. Quelle commande installe ce qu'il lui faut ?**

**B.** Un extra se place entre crochets après le nom du paquet, et
les guillemets empêchent le shell d'interpréter les crochets. C
installe un paquet sans rapport nommé `shacl`. A donne le paquet de
base, qui n'a pas de validateur SHACL.

**Question 2 (O2) : Vous lancez `ddigraph detect tests/fixtures/lfs_codebook.xml` depuis votre dossier personnel et obtenez « must reference a readable file ». Qu'est-ce qui ne va pas ?**

**C.** Un chemin relatif part du dossier courant. Faites d'abord
`cd` vers la racine du dépôt. A est tentant, mais le shell dirait
alors `command not found`, avant même que ddigraph puisse vérifier
le fichier.

**Question 3 (O3) : `ddigraph version` affiche `command not found`, alors que vous avez installé ddigraph il y a une heure. Quelle est la cause la plus probable ?**

**B.** Un nouveau terminal démarre hors de l'environnement virtuel,
et ne trouve donc pas la commande `ddigraph`. Relancez la ligne
`activate`, ou employez `uv run ddigraph version`. ddigraph n'a
besoin d'aucun serveur pour afficher sa version (C).

**Question 4 (O4) : Le shell contient `DDIGRAPH_NEO4J_URI=bolt://localhost:7687`, et le fichier `.env` contient `DDIGRAPH_NEO4J_URI=neo4j+s://abc.databases.neo4j.io`. Quel serveur `ddigraph load` emploie-t-il ?**

**A.** Une variable d'environnement l'emporte sur le fichier
`.env`. Pour employer Aura, retirez la variable dans ce terminal,
ou fermez-le et ouvrez-en un nouveau.

**Question 5 (O5) : Neo4j tourne dans Docker avec `-p 7474:7474 -p 7687:7687`. Quelle adresse ouvrez-vous dans un navigateur web pour taper du Cypher ?**

**C.** Le port 7474 sert Neo4j Browser en HTTP. Le port 7687 parle
Bolt, le protocole qu'utilisent ddigraph et le pilote : A est la
valeur de `DDIGRAPH_NEO4J_URI`, pas une page web. Le port 5432 est
celui de PostgreSQL.

## [Module 3 : Regarder avant de charger](module-03-look-before-you-load.md)

### Exercices

**Exercice 1 (O1, O2).**

```bash
ddigraph preview tests/fixtures/lfs_cdi.xml
```

```text
Preview: .../tests/fixtures/lfs_cdi.xml
Nodes: 91   Relationships: 92

Node types
  CDICategory          21
  CDICode              21
  CDIGenericEntity     21
  CDIInstanceVariable  7
  CDIValueDomain       7
  CDICodeList          5
  CDIConcept           5
  CDIAgent             1
  CDIConceptSystem     1
  CDIUnitType          1
  Dataset              1

Relationships
  (CDICode)-[:DENOTES]->(CDICategory)  21
  (CDICode)-[:USES]->(CDIGenericEntity)  21
  (CDICodeList)-[:HAS_CODE]->(CDICode)  21
  (CDIInstanceVariable)-[:MEASURES]->(CDIUnitType)  7
  (CDIInstanceVariable)-[:TAKES_SUBSTANTIVE_VALUES_FROM]->(CDIValueDomain)  7
  (CDICodeList)-[:IS_DEFINED_BY]->(CDIConcept)  5
  (CDIConceptSystem)-[:HAS_CONCEPT]->(CDIConcept)  5
  (CDIValueDomain)-[:TAKES_VALUES_FROM]->(CDICodeList)  5
```

Quatre-vingt-onze nœuds et 92 relations. Tous les types sauf `Dataset`
commencent par `CDI`. Des noms comme `Category` et `CodeList` existent
dans les trois variantes, avec des propriétés différentes. Le préfixe
tient les types CDI à part quand des fichiers de plusieurs variantes
partagent une même base. `Dataset` est le seul type commun à toutes
les variantes.

**Exercice 2 (O3).**

```bash
ddigraph preview tests/fixtures/lfs_lifecycle.xml --limit 1 --dataset-id labour | grep "urn:"
echo ---
ddigraph preview tests/fixtures/lfs_codebook.xml --limit 1 --dataset-id labour | grep "urn:"
```

```text
  urn:ddi:example.nso:cat-sex-1:1
  urn:ddi:example.nso:code-sex-1:1
  urn:ddi:example.nso:cl-sex:1
  urn:ddi:example.nso:concept-demography:1
  urn:ddigraph:scoped:labour:%3Adataset
  urn:ddi:example.nso:if-worked:1
  urn:ddi:example.nso:lfs-instrument:1
  urn:ddi:example.nso:qc-sex:1
  urn:ddi:example.nso:q-sex:1
  urn:ddi:example.nso:lfs-main:1
  urn:ddi:example.nso:universe-persons15:1
  urn:ddi:example.nso:var-sex:1
---
  urn:ddigraph:derived:cfd6b2969cc9f54d953e837240eeec3d:category:c04b7030b05ced156755d5f7e375b022:0
  urn:ddigraph:derived:0aa2a9376f4048929fe16e931eaa2f04:citation:9949242b7f8e236a740cdd4b36ae63b9:0
  urn:ddigraph:derived:cfd6b2969cc9f54d953e837240eeec3d:concept:1972aebb3b80351bec83fc6df89fbb8a:0
  urn:ddigraph:derived:f000f1dbd579a3510e520b5dd8d6bbcb:contributor:a1258669715688a503cf56c4274deeda:0
  urn:ddigraph:derived:ac5d626b8d530c78737d23e437d01867:coverage:b007c5636b03dee51f45ac605a92494b:0
  urn:ddigraph:derived:510c526a246f6f31ecdc069865e430ba:generic_identifiable:8a4ce13234bd7a06b8ea56c369c7d090:0
  urn:ddigraph:derived:ac5d626b8d530c78737d23e437d01867:data_collection_event:48d30e45f186bb9d98c5dce67e73a195:0
  urn:ddigraph:scoped:labour:F1
  urn:ddigraph:scoped:labour:%3Adataset
  urn:ddigraph:derived:6851a35bb4a06b58440f4f458741fc01:document_description:963cb4fdd0eca98bfc997d4dd858ca62:0
  urn:ddigraph:derived:510c526a246f6f31ecdc069865e430ba:organization:02eb7cc011d19a938711c5fd105ec8c5:0
  urn:ddigraph:scoped:labour:Q-SEX
  urn:ddigraph:derived:6851a35bb4a06b58440f4f458741fc01:study:b895ca2be27fdbf6f1c5180e3dbccb81:0
  urn:ddigraph:scoped:labour:UNIV-PERSONS15
  urn:ddigraph:scoped:labour:V1
```

Les nœuds DDI-L gardent leurs URN DDI, qui sont les mêmes dans chaque
jeu de données. Seul leur nœud `Dataset` prend le nouvel ID. Le
fichier Codebook n'a pas d'URN DDI. Un élément qui a un ID, comme la
variable `V1` ou le fichier de données `F1`, reçoit une identité
limitée au jeu de données, qui prend `labour`. Un élément sans ID,
comme une catégorie, reçoit une identité **dérivée**, construite à
partir de la clé du nœud qui le contient. Cette clé prend aussi l'ID
du jeu de données : toutes les identités du fichier Codebook changent
donc.

**Exercice 3 (O4).**

```bash
ddigraph preview tests/fixtures/lfs_correspondence.xml --format mermaid -o correspondence.mmd
head -n 3 correspondence.mmd
```

```text
Wrote correspondence.mmd
graph LR
    CDIGenericEntity["CDIGenericEntity<br/>19"]
    CDICategory["CDICategory<br/>17"]
```

`-o` envoie n'importe quel format dans un fichier. Les boîtes viennent
de la plus nombreuse à la moins nombreuse, comme dans l'aperçu texte :
ce fichier compte 19 entités génériques. Dix-sept contiennent le code
d'un niveau de scolarité, comme `5A` dans la CITE 1997 ou `6` dans la
CITE 2011. Les deux autres sont les deux ensembles de niveaux
eux-mêmes.

**Exercice 4 (O1, O4).**

```python
import ddigraph

print(ddigraph.preview("tests/fixtures/lfs_cdi.xml", format="mermaid"))
```

```text
graph LR
    CDICategory["CDICategory<br/>21"]
    CDICode["CDICode<br/>21"]
    CDIGenericEntity["CDIGenericEntity<br/>21"]
    CDIInstanceVariable["CDIInstanceVariable<br/>7"]
    CDIValueDomain["CDIValueDomain<br/>7"]
    CDICodeList["CDICodeList<br/>5"]
    CDIConcept["CDIConcept<br/>5"]
    CDIAgent["CDIAgent<br/>1"]
    CDIConceptSystem["CDIConceptSystem<br/>1"]
    CDIUnitType["CDIUnitType<br/>1"]
    Dataset["Dataset<br/>1"]
    CDICode -->|DENOTES 21| CDICategory
    CDICode -->|USES 21| CDIGenericEntity
    CDICodeList -->|HAS_CODE 21| CDICode
    CDIInstanceVariable -->|MEASURES 7| CDIUnitType
    CDIInstanceVariable -->|TAKES_SUBSTANTIVE_VALUES_FROM 7| CDIValueDomain
    CDICodeList -->|IS_DEFINED_BY 5| CDIConcept
    CDIConceptSystem -->|HAS_CONCEPT 5| CDIConcept
    CDIValueDomain -->|TAKES_VALUES_FROM 5| CDICodeList
```

`ddigraph.preview()` prend les mêmes `format` et `limit` que la
commande, et renvoie le texte au lieu de l'afficher : un script peut
donc l'enregistrer ou l'insérer dans un rapport.

### Quiz

**Question 1 (O1) : Pourquoi `ddigraph preview` compte-t-il les nœuds par type au lieu de dessiner chaque nœud ?**

**B.** Regrouper par type garde la réponse sur un écran, quelle
que soit la taille du fichier. C est faux : `--limit` affiche des
identités, l'aperçu les lit donc. Et l'aperçu lit tout le fichier
de toute façon (D).

**Question 2 (O2) : Un aperçu montre `(Instrument)-[:HAS_CONSTRUCT]->(Sequence)` et `(QuestionItem)-[:USES_CODELIST]->(CodeList)`. De quelle variante est le fichier ?**

**B.** Un instrument dont les constructions mènent à des questions
et à des listes de codes, c'est le déroulé du questionnaire d'un
fichier DDI-L. Les types d'un fichier CDI commenceraient par
`CDI`, et dans un fichier Codebook les relations partent des
variables.

**Question 3 (O1) : Vous chargez un fichier, et Neo4j contient une relation `IN_DATASET` pour chaque nœud. L'aperçu du même fichier n'en compte aucune. Pourquoi ?**

**B.** La relation appartient au chargement. C est tentant, mais
l'aperçu montre bien des relations vers le nœud `Dataset`, comme
`(Study)-[:DESCRIBES]->(Dataset)`.

**Question 4 (O3) : `ddigraph preview tests/fixtures/lfs_codebook.xml --limit 2` affiche `urn:ddigraph:scoped:lfs_codebook:V1`. Qu'est-ce que `lfs_codebook` ?**

**B.** Un ID Codebook comme `V1` n'est unique qu'à l'intérieur de
son fichier : son identité est donc limitée à un jeu de données.
`--dataset-id` en fixe un autre. Une agence (A) fait partie d'un
URN DDI, qui commence par `urn:ddi:`.

**Question 5 (O4) : Vous voulez envoyer un aperçu par courriel à une gestionnaire qui travaille hors ligne et n'a pas ddigraph. Quelle commande convient le mieux ?**

**C.** La page HTML est un seul fichier qui s'ouvre dans tout
navigateur, sans internet ni JavaScript. Mermaid (B) demande un
outil capable de le dessiner, comme GitHub.

## [Module 4 : Nœuds, relations et identité](module-04-nodes-edges-identity.md)

### Exercices

**Exercice 1 (O1, O2).**

```python
import collections

from ddigraph import iter_graph

nodes = collections.Counter()
edges = collections.Counter()
for chunk in iter_graph("tests/fixtures/lfs_codebook.xml"):
    nodes.update(node.label for node in chunk.nodes)
    edges.update(edge.type for edge in chunk.relationships)

print(sum(nodes.values()), "nodes,", sum(edges.values()), "relationships")
for label, count in nodes.most_common(5):
    print(f"  {label:24} {count}")
```

```text
80 nodes, 48 relationships
  DDIGenericIdentifiable   26
  Category                 21
  Variable                 7
  Concept                  7
  Question                 5
```

Ce sont les décomptes que donnait `ddigraph preview` au module 3.
L'aperçu compte le même flux ; votre code y a le même accès. Les types
de même décompte viennent dans l'ordre où le fichier les rencontre
pour la première fois : ici, la variable `SEX` vient avant son
concept.

**Exercice 2 (O3).**

```python
import collections

from ddigraph import ir, urn

kinds = collections.Counter()
consistent = True
for chunk in ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="lfs_2025q3"):
    for node in chunk.nodes:
        kinds[type(node.identity).__name__] += 1
        text = urn.text(node.identity)
        consistent = consistent and urn.key(node.identity) == node.key
        consistent = consistent and urn.parse(text) == node.identity
print(sorted(kinds.items()))
print(consistent)
```

```text
[('Derived', 65), ('Scoped', 15)]
True
```

Un fichier Codebook n'a pas d'URN DDI : un élément qui a un `ID` est
limité au jeu de données, et un élément sans ID est dérivé de son
parent. Quatorze nœuds viennent d'un élément qui a un `ID` : les 7
variables, les 5 questions, le fichier de données `F1` et l'univers de
l'étude. La quinzième identité limitée est celle du nœud `Dataset`.
Les 65 autres, comme les 21 catégories, viennent d'éléments sans ID.
La clé est toujours l'empreinte de la forme texte, et la forme texte
se relit toujours.

**Exercice 3 (O4).**

```python
from ddigraph import iter_graph, urn

names = {}
for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        names[node.key] = urn.text(node.identity)
    for edge in chunk.relationships:
        if edge.type == "CONTAINS" and names[edge.start] == "urn:ddi:example.nso:cl-ilo:1":
            print(edge.ordinal, names[edge.start], "->", names[edge.end], edge.resolution)
```

```text
0 urn:ddi:example.nso:cl-ilo:1 -> urn:ddi:example.nso:code-ilo-1:1 None
1 urn:ddi:example.nso:cl-ilo:1 -> urn:ddi:example.nso:code-ilo-2:1 None
2 urn:ddi:example.nso:cl-ilo:1 -> urn:ddi:example.nso:code-ilo-3:1 None
```

L'`ordinal` garde l'ordre de la liste, de 0 à 2 : en emploi, au
chômage, hors de la population active. Il le garde quel que soit
l'ordre d'arrivée des relations. La `resolution` vaut `None`, parce que
les codes sont écrits à l'intérieur de la liste de codes : aucune
référence n'a eu à les trouver. La relation de chaque code vers sa
catégorie vient d'une référence, et vaut `exact`. Le dictionnaire se
remplit avec les nœuds de chaque bloc avant que ses relations ne soient
lues : chaque extrémité y est donc déjà.

**Exercice 4 (O4, O5).**

```python
from ddigraph import iter_graph, urn

names = {}
for chunk in iter_graph("tests/fixtures/ir_cdi_valid.xml", resolve="latest-declared"):
    for node in chunk.nodes:
        names[node.key] = urn.text(node.identity)
        if node.unresolved is not None:
            print("stub", names[node.key], node.unresolved)
    for edge in chunk.relationships:
        if edge.type == "DENOTES":
            print(names[edge.start], "->", names[edge.end], edge.resolution)
```

```text
stub urn:ddi:example.org:code-3:1 not_in_file
urn:ddi:example.org:code-1:1 -> urn:ddi:example.org:cat-employed:1 exact
urn:ddi:example.org:code-2:1 -> urn:ddi:example.org:cat-unemployed:1.10 latest-declared
```

Le nœud provisoire de `cat-unemployed:2.0` a disparu. Avec
`latest-declared`, une référence vers une version absente du fichier
prend la plus haute version de la même agence et du même ID que le
fichier contient, ici `1.10`, et la relation l'indique dans sa
`resolution`. `code-3` n'est dans le fichier à aucune version : il
reste un nœud provisoire.

### Quiz

**Question 1 (O2) : Quel champ d'un nœud indique le fichier et la ligne d'où il vient ?**

**C.** `provenance` contient le fichier source, la variante et la
ligne. L'identité (A) dit quel objet est le nœud, pas où il a été
lu.

**Question 2 (O3) : Deux fichiers Codebook, pour deux trimestres de l'Enquête sur la population active, ont chacun une variable d'ID `V1`. Vous les lisez sous les jeux de données `lfs_2025q2` et `lfs_2025q3`. Combien de nœuds `V1` obtenez-vous ?**

**B.** Leurs identités sont `urn:ddigraph:scoped:lfs_2025q2:V1`
et `urn:ddigraph:scoped:lfs_2025q3:V1` : leurs clés diffèrent. Les
fichiers Codebook réemploient souvent des ID comme `V1`, pour la
même variable ou pour une autre, et rien dans le fichier ne dit
laquelle. A serait juste pour un URN DDI, qui est le même dans tous
les jeux de données.

**Question 3 (O3) : Un collègue indexe les nœuds sur le seul `ddi_id`, pour gagner du temps. Qu'est-ce qui tourne mal ?**

**C.** Une partie d'identité n'est pas unique : des versions, des
agences et des jeux de données peuvent partager un ID. La fusion
est silencieuse, et c'est ce qui la rend dangereuse. `node.key`
vient de l'identité entière.

**Question 4 (O4) : Votre code lit d'abord les relations d'un bloc, puis ses nœuds. Que peut-il se passer ?**

**B.** Le flux promet qu'une relation vient après ses deux
extrémités, dans son propre bloc ou dans un bloc précédent. Si vous
lisez les relations d'abord, les extrémités du même bloc ne sont
pas encore dans votre dictionnaire. Traitez les nœuds d'abord.

**Question 5 (O5) : Une question fait référence à une liste de codes rangée dans un autre fichier. Que fait ddigraph ?**

**C.** Le nœud provisoire garde le lien et l'identité que donnait la
référence. A est tentant, mais supprimer la relation ferait perdre
le fait même que la question utilise une liste de codes.

**Question 6 (O1) : Pourquoi `iter_graph` peut-il lire un fichier de 65 Mo sans tenir tout le graphe en mémoire ?**

**B.** Le flux est un générateur de blocs. Votre code ne garde que
ce dont il a besoin, comme une étiquette par clé. A est faux :
ddigraph lit tout le fichier, parce qu'une relation peut désigner
un objet qui vient plus loin dans le fichier.

## [Module 5 : Interroger le graphe en mémoire](module-05-query-in-memory.md)

### Exercices

**Exercice 1 (O1, O2).**

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, asc, edge, node, prop, run

lens = MemoryLens()
lens.write(ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="survey"), dataset_id="survey")

query = Query(
    match=[node("q", "QuestionItem"), node("l", "CodeList"), edge("q", "USES_CODELIST", "l")],
    returns=[prop("q", "name"), prop("q", "question_text"), prop("l", "label")],
    order_by=[asc(prop("q", "name"))],
)
for name, text, code_list in run(query, lens):
    print(name, "|", text.value, "|", code_list.value)
```

```text
Text(value='AVAIL', lang='en') | If you found a job, could you start within the next two weeks? | Yes or no
Text(value='EDUC', lang='en') | What is the highest level of education you have completed? | Highest level of education
Text(value='LOOK', lang='en') | In the last four weeks, did you look for work? | Yes or no
Text(value='REGION', lang='en') | In which region do you live? | Region
Text(value='SEX', lang='en') | What is your sex? | Sex
Text(value='WORK', lang='en') | Last week, did you do any work for pay or profit, even for one hour? | Yes or no
```

`name` est une simple chaîne : elle s'affiche telle quelle.
`question_text` et `label` sont des textes : le code affiche donc leur
`.value`. `AGE` et `HOURS` manquent : leur réponse est un nombre, pas
un code. Trois questions partagent la liste « Yes or no ». DDI-L la
définit une fois, et chaque question la désigne.

**Exercice 2 (O3).**

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, asc, compare, evaluate, missing, node, not_, prop

lens = MemoryLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
)

not_sex = Query(
    match=[node("v", "Variable")],
    where=not_(compare(prop("v", "question_text"), "==", "What is your sex?")),
    returns=[prop("v", "name")],
    order_by=[asc(prop("v", "name"))],
)
print("not SEX:", [name for (name,) in evaluate(not_sex, lens)])

no_text = Query(
    match=[node("v", "Variable")],
    where=missing(prop("v", "question_text")),
    returns=[prop("v", "name")],
    order_by=[asc(prop("v", "name"))],
)
print("no question text:", [name for (name,) in evaluate(no_text, lens)])
```

```text
not SEX: [Text(value='AGE', lang=None), Text(value='EDUC', lang=None), Text(value='HOURS', lang=None), Text(value='REGION', lang=None)]
no question text: [Text(value='AGEGRP', lang=None), Text(value='ILOSTAT', lang=None)]
```

Le premier filtre perd `AGEGRP` et `ILOSTAT`, les deux variables
dérivées. Elles n'ont pas de texte de question : « texte de la question
== 'What is your sex?' » est donc inconnu pour elles. `not_` d'un
inconnu reste inconnu, et une ligne inconnue est écartée. `missing`
n'est jamais inconnu. Pour lister toutes les variables sauf `SEX`,
filtrez sur une propriété que toute variable possède :
`compare(prop("v", "name"), "!=", "SEX")`.

**Exercice 3 (O4).**

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, count, edge, evaluate, node

lens = MemoryLens()
lens.write(ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="cdi"), dataset_id="cdi")

for label in ("CDICodeList", "CDICode", "CDICategory"):
    [(total,)] = evaluate(Query(match=[node("n", label)], returns=[count()]), lens)
    print(f"{label:11} {total}")

denotes = Query(
    match=[node("x", "CDICode"), node("c", "CDICategory"), edge("x", "DENOTES", "c")],
    returns=[count()],
)
[(total,)] = evaluate(denotes, lens)
print(f"{'DENOTES':11} {total}")
```

```text
CDICodeList 5
CDICode     21
CDICategory 21
DENOTES     21
```

Chaque code désigne une catégorie : les trois derniers décomptes
concordent donc. Un décompte discordant signalerait un code sans
catégorie, ou un nœud provisoire, comme au module 4. Il y a 5 listes de
codes pour 7 variables, car `AGE` et `HOURS` sont des nombres.

**Exercice 4 (O5).**

```python
from collections import Counter

from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, edge, evaluate, key, node, prop

lens = MemoryLens()
lens.write(ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="cdi"), dataset_id="cdi")

query = Query(
    match=[
        node("l", "CDICodeList"),
        node("x", "CDICode"),
        node("c", "CDICategory"),
        edge("l", "HAS_CODE", "x"),
        edge("x", "DENOTES", "c"),
    ],
    returns=[prop("l", "name"), key("c")],
)
sizes = Counter(name.value for name, _category in evaluate(query, lens))
for name, size in sorted(sizes.items(), key=lambda item: (-item[1], item[0])):
    print(f"{name}: {size}")
```

```text
Age group: 6
Highest level of education: 5
Region: 5
Labour force status (ILO): 3
Sex: 2
```

Le motif est la forme DDI 3.3 avec les noms CDI : les codes se placent
entre la liste et ses catégories. Un `name` CDI est une simple chaîne :
pas besoin de `.value`. Le fichier DDI-L a une liste de plus, « Yes or
no ». Elle sert les questions `WORK`, `LOOK` et `AVAIL`, et DDI-CDI 1.0
ne contient pas de questions.

### Quiz

**Question 1 (O1) : Que renvoie `lens.write(chunks, dataset_id='codebook')` ?**

**B.** Les décomptes permettent de vérifier un chargement tout de
suite, comme à la section 1 : 80 nœuds et 48 relations, comme le
disait l'aperçu. Les lignes (A) viennent d'`evaluate` ou de `run`.

**Question 2 (O2) : Une requête a `node('q', 'QuestionItem')`, `node('v', 'Variable')` et `edge('q', 'REFERENCES_QUESTION', 'v')`. Elle ne renvoie aucune ligne. Pourquoi ?**

**B.** Un motif de relation suit le sens de l'IR. A est tentant,
mais un type mal écrit lèverait une `ValueError` dès la
construction de la requête, au lieu de renvoyer une liste vide.

**Question 3 (O3) : Pourquoi `not_(compare(prop('v', 'question_text'), '==', 'What is your sex?'))` écarte-t-il `AGEGRP` et `ILOSTAT` ?**

**B.** C'est la règle de SQL, et chaque moteur la suit. Les deux
variables dérivées n'ont pas de texte de question. Pour les
trouver, employez `missing(prop('v', 'question_text'))`, qui n'est
jamais inconnu.

**Question 4 (O4) : `Query(match=[node('n', 'Variable')], returns=[prop('n', 'label'), count()])` lève une `ValueError`. Pourquoi ?**

**A.** Le message dit `count(*) is returned alone`. Pour compter
selon une valeur, lancez une requête de décompte par valeur, ou
renvoyez les lignes et comptez-les en Python avec
`collections.Counter`.

**Question 5 (O5) : Vous demandez `(CodeList)-[:HAS_CATEGORY]->(Category)` à un fichier DDI 3.3 et n'obtenez aucune ligne, alors que ses listes de codes ont des catégories. Pourquoi ?**

**B.** Posez aussi la question par les codes, comme à la
section 7. Seul un code sans ID, comme en DDI 3.1, laisse la
relation sur sa liste de codes.

**Question 6 (O2) : Quand ddigraph remarque-t-il que vous avez écrit `node('q', 'QuestionItm')` ?**

**C.** La `Query` vérifie chaque nom dans le modèle de ddigraph et
lève une `ValueError` avec le nom valide le plus proche. A est ce
qui arriverait dans une boucle écrite à la main, et c'est la raison
d'être de cette vérification.

## [Module 6 : Prouver que c'est juste : XSD et SHACL](module-06-validation.md)

### Exercices

**Exercice 1 (O1, O5).**

```bash
ddigraph validate tests/fixtures/cdi_sample.xml || echo "exit code $?"
ddigraph export tests/fixtures/cdi_sample.xml --format turtle -o cdi.ttl
ddigraph validate cdi.ttl --flavor cdi
```

```text
File:   .../tests/fixtures/cdi_sample.xml
Flavor: cdi
Schema: .../schemas/ddi-cdi/xml-schema/ddi-cdi.xsd
Result: invalid (1 issue(s))
  line 10: Element '{http://ddi-cdi/1.0}Wrapper': No matching global declaration available for the validation root.
exit code 1
Wrote cdi.ttl
Format: turtle
Nodes: 9  Relationships: 3
Triples: 149
File:   .../cdi.ttl
Shapes: cdi (149 triples)
Shapes result: conforms
```

Elles ne concordent pas : le XSD dit non, SHACL dit oui. Le fichier
déclare l'espace de noms `http://ddi-cdi/1.0`, qui n'est pas celui du
schéma publié : le schéma n'a donc rien à associer à son élément
racine. Le lecteur ne s'en soucie pas, et bâtit un graphe correct. Un
désaccord de ce genre désigne le *fichier d'entrée*, pas ce que vous
en avez tiré.

**Exercice 2 (O2).**

```python
from pathlib import Path

from ddigraph.validation import validate

for path in sorted(Path("tests/fixtures").glob("*.xml")):
    result = validate(path, max_issues=1)
    print(path.name, "valid" if result.valid else "invalid")
```

```text
cdi_correspondence.xml invalid
cdi_inherited_endpoints.xml invalid
cdi_sample.xml invalid
cdi_valid_minimal.xml valid
codebook_sample.xml invalid
fragment_instance.xml invalid
ir_cdi_valid.xml valid
lfs_cdi.xml valid
lfs_codebook.xml valid
lfs_correspondence.xml valid
lfs_lifecycle.xml valid
reusable_fragments.xml invalid
```

`max_issues=1` arrête le décompte après le premier problème : pour
trier les fichiers en valides et invalides, un seul suffit. Les quatre
fichiers de l'enquête passent, ainsi que deux fichiers de test CDI. Les
autres fichiers de test échouent exprès, comme le disait la section 2.

**Exercice 3 (O3).**

```python
import rdflib

import ddigraph
from ddigraph.validation import validate_shapes

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")
data = rdflib.Graph().parse("survey.ttl", format="turtle")
code_list = rdflib.URIRef("urn:ddi:example.nso:cl-education:1")
data.remove((code_list, rdflib.OWL.versionInfo, None))
data.serialize("broken.ttl", format="turtle")

result = validate_shapes("broken.ttl", flavor="lifecycle")
print("conforms:", result.valid, "results:", result.total)
for issue in result.issues:
    print(issue.focus_node, issue.constraint)
```

```text
conforms: False results: 1
urn:ddi:example.nso:cl-education:1 OrConstraintComponent
```

Une propriété obligatoire s'écrit comme un « ou » : le nœud doit avoir
la version, *ou* être un nœud provisoire avec une `unresolvedReason`. Ce
nœud n'est ni l'un ni l'autre : le « ou » échoue donc. Le message
complet énumère les deux choix.

**Exercice 4 (O4).**

```python
import ddigraph
from ddigraph.validation import validate_shapes

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")

for flavor in ("codebook", "lifecycle"):
    result = validate_shapes("survey.ttl", flavor=flavor)
    print(f"{flavor:10} conforms={result.valid} results={result.total}")
```

```text
codebook   conforms=False results=51
lifecycle  conforms=True results=0
```

Fiez-vous au résultat Lifecycle : il emploie la variante du fichier.
Les formes Codebook attendent un `dataset_id` sur chaque `Category`,
`CodeList`, `Concept`, `QuestionItem`, `Universe` et `Variable`, parce
que les ID Codebook sont limités à un jeu de données. Un nœud DDI-L a
un URN à la place. La mauvaise variante déclenche donc 51 fausses
alertes, une pour chaque nœud de ces six types : 23 catégories, 6
listes de codes, 5 concepts, 8 questions, 2 univers et 7 variables.

### Quiz

**Question 1 (O1) : Dans un script de construction, `ddigraph validate survey.xml` trouve deux problèmes. Que se passe-t-il ensuite ?**

**B.** Le code de sortie vaut 1 pour un fichier invalide et 0 pour
un fichier valide : c'est tout ce qu'il faut à une étape de
construction. La commande ne modifie jamais le fichier (C).

**Question 2 (O5) : Le fichier d'un partenaire contient une faute dans un nom d'élément, `<r:Agnecy>`. Quelle vérification la détecte ?**

**A.** Un élément erroné est une question sur le XML : c'est le
schéma qui y répond. B est tentant, mais SHACL ne voit que le
graphe, jamais le XML : il ne peut pas désigner l'élément mal
écrit.

**Question 3 (O5) : Un bogue dans un convertisseur écrit un nœud sans `ddigraph:key`. Quelle vérification le détecte ?**

**B.** Le fichier source peut être parfait alors que le graphe est
faux. Seule une vérification du graphe voit ce qu'a produit le
convertisseur.

**Question 4 (O1) : Pourquoi `ddigraph load` ne vérifie-t-il pas le XSD, sauf avec `--validate` ?**

**B.** C'est vous qui choisissez quand être strict. Les schémas
sont bien fournis avec ddigraph (C) : `ddigraph validate` les
emploie.

**Question 5 (O4) : Un export Codebook passe sans `--flavor`, et échoue avec `--flavor lifecycle`. Que faut-il en conclure ?**

**B.** Les formes Lifecycle attendent une agence, un ID et une
version que les nœuds Codebook n'ont pas à avoir. Sans variante,
un type partagé passe s'il correspond à la forme de l'une
quelconque des variantes, ce qui est plus lâche (D). La variante
du fichier donne la bonne vérification.

**Question 6 (O3) : Qu'écrit `ddigraph shapes -o shapes.ttl --flavor lifecycle` ?**

**B.** Les formes sont elles-mêmes un graphe. Passez-les à
pyshacl, ou à un autre outil SHACL, pour vérifier un export. C est
ce qu'écrit `ddigraph export`.

**Question 7 (O2) : `validate(path, max_issues=1)` renvoie un seul problème. Le fichier n'a-t-il qu'un seul défaut ?**

**B.** `max_issues` plafonne la liste. Employez `max_issues=0` pour
les garder tous. Un fichier qui a un problème est invalide (D) :
`result.valid` vaut `False`.

## [Module 7 : Votre première base de données graphe : Neo4j](module-07-first-database.md)

### Exercices

**Exercice 1 (O1, O2).**

```bash
ddigraph bootstrap
ddigraph bootstrap
ddigraph load tests/fixtures/lfs_lifecycle.xml --dataset-id m07-survey --replace
ddigraph load tests/fixtures/lfs_lifecycle.xml --dataset-id m07-survey --replace
```

```text
Schema ensured for database 'neo4j'
Schema ensured for database 'neo4j'
Pre-ingestion: connecting to Neo4j at ... (database 'neo4j'); credentials from ...; dry-run/validate-only is OFF; format: lifecycle
Ingestion complete: dataset_id=m07-survey, nodes_written=87, relationships_written=108, stubs=0, references=85, resolved=85, unresolved=0, conflicts=0
Pre-ingestion: connecting to Neo4j at ... (database 'neo4j'); credentials from ...; dry-run/validate-only is OFF; format: lifecycle
Ingestion complete: dataset_id=m07-survey, nodes_written=87, relationships_written=108, stubs=0, references=85, resolved=85, unresolved=0, conflicts=0
```

Rien ne change. Les instructions du schéma disent `IF NOT EXISTS`, et
`--replace` vide le jeu de données avant chaque chargement : le second
chargement réécrit donc le même graphe. Les deux commandes peuvent se
répéter sans dommage.

**Exercice 2 (O3, O5).**

Dans Browser :

```cypher
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-survey'})
MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
RETURN q.name AS question, cl.label AS code_list, cat.label AS category
ORDER BY question, coalesce(c[0].ordinal, h.ordinal)
```

Depuis Python :

```python
from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

ddigraph.load("tests/fixtures/lfs_lifecycle.xml", dataset_id="m07-survey", replace=True)

query = """
MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
MATCH (q)-[:USES_CODELIST]->(cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
RETURN q.name AS question, cl.label AS code_list, cat.label AS category
ORDER BY question, coalesce(c[0].ordinal, h.ordinal)
"""
settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    records, _summary, _keys = driver.execute_query(
        query, dataset="m07-survey", database_=settings.neo4j_database
    )
for record in records:
    print(record["question"], "|", record["code_list"], "|", record["category"])
```

```text
AVAIL | Yes or no | Yes
AVAIL | Yes or no | No
EDUC | Highest level of education | Primary or less (ISCED 0-1)
EDUC | Highest level of education | Lower secondary (ISCED 2)
EDUC | Highest level of education | Upper secondary (ISCED 3)
EDUC | Highest level of education | Post-secondary non-tertiary (ISCED 4)
EDUC | Highest level of education | Tertiary (ISCED 5-8)
LOOK | Yes or no | Yes
LOOK | Yes or no | No
REGION | Region | Capital region
REGION | Region | North
REGION | Region | South
REGION | Region | East
REGION | Region | West
SEX | Sex | Male
SEX | Sex | Female
WORK | Yes or no | Yes
WORK | Yes or no | No
```

Le premier `MATCH` limite la requête à `m07-survey`. Le `*0..1` lit les
catégories qu'elles dépendent des codes ou de la liste de codes, et le
`coalesce` des deux ordinaux garde leur ordre, comme l'expliquait la
section 4. Triez par `h.ordinal` seul, et les catégories de chaque
liste viennent dans un ordre quelconque, puisque la relation
`HAS_CATEGORY` de chaque code a l'ordinal 0. `AGE` et `HOURS` ne
figurent pas : leur réponse est un nombre.

**Exercice 3 (O4).**

```python
from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m07-codebook", replace=True)

query = """
MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
OPTIONAL MATCH (v)-[:IN_UNIVERSE]->(u:Universe)
RETURN v.name AS variable, u.label AS universe
ORDER BY v.ddi_id
"""
settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    records, _summary, _keys = driver.execute_query(
        query, dataset="m07-codebook", database_=settings.neo4j_database
    )
for record in records:
    print(record["variable"], record["universe"])
```

```text
SEX None
AGE None
AGEGRP None
REGION None
EDUC None
ILOSTAT None
HOURS Employed persons aged 15 and over
```

Une variable Codebook n'indique un univers que là où il restreint
celui de l'étude, « Persons aged 15 and over living in private
households ». Seule `HOURS` le fait : seules les personnes en emploi
sont interrogées sur leurs heures. `OPTIONAL MATCH` garde les six
autres et donne `None` pour elles. Un simple `MATCH` écarterait ces
lignes. L'`ORDER BY` emploie `ddi_id`, de `V1` à `V7`, qui suit le
fichier.

**Exercice 4 (O5).**

```python
from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings
from ddigraph.lens.neo4j import Neo4jLens

waves = ("m07-wave1", "m07-wave2")
for wave in waves:
    ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id=wave, replace=True)

query = """
MATCH (v:Variable {name: 'SEX'})-[:IN_DATASET]->(d:Dataset)
WHERE d.dataset_id IN $waves
RETURN d.dataset_id AS dataset, v.identity AS identity
ORDER BY dataset
"""
settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    records, _summary, _keys = driver.execute_query(
        query, waves=list(waves), database_=settings.neo4j_database
    )
    for record in records:
        print(record["dataset"], record["identity"])
    lens = Neo4jLens(driver, database=settings.neo4j_database)
    for wave in waves:
        print(wave, "removed:", lens.purge(wave), "nodes")
    for dataset in ("m07-codebook", "m07-survey"):
        lens.purge(dataset)
    records, _summary, _keys = driver.execute_query(
        "MATCH (d:Dataset) WHERE d.dataset_id STARTS WITH 'm07-' RETURN count(d) AS left",
        database_=settings.neo4j_database,
    )
print("m07 datasets left:", records[0]["left"])
```

```text
m07-wave1 urn:ddigraph:scoped:m07-wave1:V1
m07-wave2 urn:ddigraph:scoped:m07-wave2:V1
m07-wave1 removed: 80 nodes
m07-wave2 removed: 80 nodes
m07 datasets left: 0
```

Un ID Codebook, ici `V1`, est limité à son jeu de données : le même
fichier chargé deux fois donne deux graphes séparés. Sans l'ancrage
`IN_DATASET`, une requête sur `SEX` mélangerait les deux vagues, et la
variable `SEX` de tout autre jeu de données. Chaque purge retire les 79
membres de sa vague et son nœud `Dataset`. Les dernières purges
retirent les jeux de données des exercices précédents.

### Quiz

**Question 1 (O1) : Que crée `ddigraph bootstrap` ?**

**B.** Un seul schéma sert toutes les variantes, et le relancer ne
change rien. Il n'écrit aucune donnée (D) : c'est le rôle de
`ddigraph load`.

**Question 2 (O2) : Vous supprimez une variable d'un fichier, puis le rechargez avec `ddigraph load` et le même `--dataset-id`, sans `--replace`. Que devient la variable supprimée dans Neo4j ?**

**B.** Un chargement écrit ce que contient le fichier ; il ne
cherche pas ce qui a disparu. `--replace` vide d'abord le jeu de
données : la base correspond alors de nouveau au fichier.

**Question 3 (O5) : `MATCH (v:Variable) RETURN count(v)` renvoie 42, mais votre fichier a 7 variables. Pourquoi ?**

**B.** Partez du jeu de données :
`MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'})`.
A est tentant, mais la contrainte sur `key` rend impossible une
seconde copie d'un nœud.

**Question 4 (O3) : Pourquoi la requête sur les listes de codes emploie-t-elle `-[:CONTAINS*0..1]->()` avant `-[:HAS_CATEGORY]->` ?**

**B.** Zéro relation `CONTAINS` couvre la forme DDI 3.1, et une
seule couvre la forme avec codes. C est faux : dans un fichier
DDI 3.1, la relation part de la liste de codes.

**Question 5 (O4) : Pourquoi passer `dataset='m07-codebook'` à `execute_query`, plutôt que coller le nom dans le texte de la requête ?**

**B.** Les valeurs venues d'utilisateurs ou de fichiers vont dans
des paramètres. A est faux : les requêtes Browser ci-dessus
contiennent des chaînes. La base est une option du pilote,
`database_` (D).

**Question 6 (O2) : Un chargement indique `conflicts=3`. Qu'est-ce que cela veut dire ?**

**B.** Les fichiers de l'enquête se chargent avec `conflicts=0`,
comme il se doit pour un fichier propre. Un fichier où deux
éléments partagent un ID les signale. Les nœuds provisoires (D)
sont comptés par `stubs`, et les autres jeux de données ne causent
jamais de conflit (A).

## [Module 8 : Données liées : le RDF à l'aller et au retour](module-08-linked-data.md)

### Exercices

**Exercice 1 (O1).**

```python
import json

import ddigraph

result = ddigraph.export("tests/fixtures/lfs_cdi.xml", "cdi.jsonld", format="jsonld")
print(result.nodes, "nodes,", result.relationships, "relationships,", result.triples, "triples")

with open("cdi.jsonld", encoding="utf-8") as handle:
    objects = json.load(handle)
print(len(objects), "JSON-LD objects")
```

```text
91 nodes, 92 relationships, 1995 triples
273 JSON-LD objects
```

Chaque sujet est un objet : les 91 nœuds, les 90 appartenances (le
nœud Dataset n'en a pas) et les 92 énoncés, un par relation.

**Exercice 2 (O2).**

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

**Exercice 3 (O3).**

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

**Exercice 4 (O4).**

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

```text
same graph: True
['CDIAgent', 'CDICategory', 'CDICode', 'CDICodeList', 'CDIConcept', 'CDIConceptSystem', 'CDIGenericEntity', 'CDIInstanceVariable', 'CDIUnitType', 'CDIValueDomain', 'Dataset']
```

Le fichier JSON-LD contient les mêmes nœuds, avec les mêmes clés,
propriétés et provenances, et les mêmes relations, dans le même ordre.
`read_graph` reconnaît le format à l'extension `.jsonld`.

### Quiz

**Question 1 (O1) : L'export de l'enquête d'exemple annonce 87 nœuds et plus de 2 000 triplets. Pourquoi y a-t-il tellement plus de triplets que de nœuds ?**

**B.** Un nœud avec dix propriétés et deux types fait déjà douze
triplets. Chaque appartenance et chaque énoncé en ajoutent
quelques-uns. A est tentant, mais un nœud n'est écrit qu'une fois :
ses arêtes sont des triplets à son sujet, pas des copies de lui.
Les vocabulaires eux-mêmes ne sont pas recopiés.

**Question 2 (O2) : Un collègue veut des fichiers plus petits et propose de n'écrire que le `rdf:type` publié. Qu'est-ce qui casse ?**

**C.** La correspondance vers les classes publiées va de plusieurs
vers une : le type publié seul perd le type DDI. A est vrai pour
les autres outils, d'où la tentation, mais l'aller-retour de la
section 8 a besoin de la classe `ddigraph:`. Les requêtes sur
`disco:Question` marcheraient encore.

**Question 3 (O3) : Vous voulez les catégories d'une liste de codes dans leur ordre. Quelle partie de l'export porte cet ordre ?**

**B.** Un ensemble de triplets n'a pas d'ordre : l'ordre des lignes
d'un fichier ne veut rien dire (A). L'énoncé de chaque arête porte
son ordinal. D est tentant, car une ligne plus loin signifie souvent
une catégorie plus loin, mais une catégorie peut être définie
n'importe où dans le fichier, loin de sa liste de codes. C mettrait
« Female » avant « Male », quoi que dise la liste.

**Question 4 (O3) : Quel motif SPARQL trouve les catégories de la liste de codes `?scheme` dans un outil SKOS ?**

**C.** SKOS place le lien sur le membre. B suit le sens du graphe,
ce qui est tentant, mais dirait que le schéma est dans la
catégorie. `skos:member` appartient à `skos:Collection`, pas à un
schéma de concepts. D marche avec les termes de ddigraph, mais un
outil SKOS ne les connaît pas.

**Question 5 (O4) : Vous lancez `read_graph` sur un fichier Turtle de concepts SKOS publié par un autre outil. Que se passe-t-il ?**

**B.** `read_graph` ne lit que ce que ddigraph a écrit, et ne devine
jamais une identité. D semble accommodant, mais un graphe lu à
moitié serait pire qu'une erreur. Pour employer le RDF d'un autre,
interrogez-le avec `rdflib` à côté de votre export.

**Question 6 (O4) : Vous lancez `ddigraph load out.ttl`. Quel jeu de données les nœuds rejoignent-ils ?**

**B.** L'export écrit le nœud Dataset et une appartenance par nœud :
le fichier connaît donc son jeu de données. A est la façon dont un
fichier XML DDI reçoit son identifiant par défaut, d'où la
tentation. C'est pourquoi la section 9 nomme le jeu de données lors
de l'export.

## [Module 9 : Listes de codes et classifications : SKOS et XKOS](module-09-code-lists-skos-xkos.md)

### Exercices

**Exercice 1 (O1).**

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

```text

```

DDI-CDI fait toujours du code un nœud : il a un identifiant, et sa
valeur se trouve sur la notation qu'il `USES`. Les noms des arêtes
diffèrent de DDI-L, mais l'idée est la même : liste, code, catégorie.
La liste a ses trois codes, dans leur ordre.

**Exercice 2 (O2).**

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

```text
tests/fixtures/lfs_lifecycle.xml: direct 0, with CONTAINS*0..1 23
archive.xml: direct 23, with CONTAINS*0..1 23
```

`steps` contient les listes de codes et les codes qu'elles contiennent :
les départs à zéro étape et à une étape. L'arête directe manque les
23 catégories du fichier DDI 3.3, et aucune erreur ne vous prévient. Un
compte comme celui-ci est une vérification peu coûteuse à lancer sur
chaque nouveau fichier.

**Exercice 3 (O3).**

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

**Exercice 4 (O3).**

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

**Exercice 5 (O4).**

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

```text
urn:ddi:example.nso:age-lfs-broad:1 6
urn:ddi:example.nso:isced1997-2011:1 9
```

La première est une correspondance de systèmes de concepts : une carte
par groupe d'âge. La seconde est une table de correspondance avec neuf
cartes pour huit niveaux de la CITE 1997, puisque 5A apparaît deux
fois. Les deux sortes tiennent leurs cartes par `HAS_CONCEPT_MAP` : les
deux sont donc `xkos:madeOf` de leurs cartes.

### Quiz

**Question 1 (O1) : Pourquoi un code d'une liste DDI 3.3 est-il un nœud à part entière, alors qu'un code d'une liste DDI 3.1 ne l'est pas ?**

**B.** C'est l'identité qui décide, comme au module 4. C est
tentant, puisqu'un code a bien une valeur, mais un code DDI 3.1 en
a une aussi, et il reste une partie de sa liste. A est faux : un
code sans identifiant n'est pas un nœud.

**Question 2 (O2) : `MATCH (cl:CodeList)-[:HAS_CATEGORY]->(cat) RETURN cat.label` ne renvoie aucune ligne sur un fichier DDI 3.3 qui a des listes de codes. Quelle est la raison la plus probable ?**

**C.** Employez `(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)`.
B est tentant quand une requête ne renvoie rien, mais un nœud
provisoire serait quand même trouvé. D suivrait des chaînes de
catégories, qui n'existent pas.

**Question 3 (O3) : Dans la forme SKOS d'une liste de codes DDI 3.3, quel nœud est le `skos:Concept` du schéma ?**

**B.** Un code DDI-L ne reçoit pas de classe SKOS. Sa catégorie est
le concept, et c'est elle qui porte le libellé. A est tentant, car
dans le graphe le code est le nœud voisin de la liste, mais SKOS le
saute. Les triplets `ddigraph:contains` et `ddigraph:hasCategory`
gardent le code pour qui en a besoin.

**Question 4 (O3) : Vous voulez dire à un partenaire que votre catégorie signifie la même chose qu'un poste de sa classification publiée. Que vous donne ddigraph ?**

**B.** Dire que deux choses ont le même sens est un jugement :
ddigraph ne le devine pas. D est tentant, mais les références
externes s'écrivent comme une seule `rdf:List` sous
`ddigraph:externalReferences`, car une référence n'affirme pas
l'identité.

**Question 5 (O4) : Dans `lfs_correspondence.xml`, la table de correspondance de la CITE a une arête `HAS_SOURCE`, et chaque carte de concepts aussi. Lesquelles deviennent `xkos:sourceConcept` ?**

**C.** `xkos:sourceConcept` doit pointer vers un concept. La source
de la table est un niveau, « ISCED 1997 levels » : elle ne garde
que `ddigraph:hasSource`. A est tentant, car le type d'arête est le
même, mais le terme publié dépend du point de départ de l'arête.

**Question 6 (O4) : Un outil lit votre export et demande le `xkos:depth` de chaque niveau. Que lui répondez-vous ?**

**B.** ddigraph fait correspondre la classe du niveau, pas le reste
du modèle de niveaux XKOS. A est ce qu'offrirait un export XKOS
complet, d'où la tentation. La page
[SKOS et XKOS](../advanced/skos-xkos.md) liste ce qui n'est pas
couvert.

## [Module 10 : Une requête, plusieurs moteurs](module-10-one-query-many-engines.md)

### Exercices

**Exercice 1 (O1, O2).**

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

**Exercice 2 (O3).**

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

**Exercice 3 (O4).**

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

```text
[(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
[(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
[(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='EDUC', lang=None),), (Text(value='ILOSTAT', lang=None),), (Text(value='REGION', lang=None),), (Text(value='SEX', lang=None),)]
```

`compare(text, "!=", ...)` seul retirerait AGEGRP et ILOSTAT, dont le
texte de question manque : le filtre y est inconnu. `missing(text)`
n'est jamais inconnu, donc `or_` les garde.

**Exercice 4 (O4).**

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

```text
TypeError: Cannot run a query on a NetworkXLens
[(7,)]
```

NetworkX et pandas sont des dépôts pour l'analyse, pas des moteurs
de requête. Chaque lentille relit le même flux : passer un jeu de
données d'une lentille à une autre tient donc en un `write` du `read`
de l'autre. Le compte donne les sept variables de l'enquête.

### Quiz

**Question 1 (O1) : Vous faites une faute de frappe dans une propriété, `prop('v', 'lable')`. Quand vous en apercevez-vous ?**

**C.** Une requête est vérifiée contre le modèle à sa construction.
B est ce que ferait une faute en Cypher dans Neo4j, d'où la
tentation : une propriété inconnue y vaut tranquillement `null`.
C'est l'erreur que la requête typée empêche.

**Question 2 (O2) : Quel appel exécute une requête sur une base DuckDB en mémoire ?**

**B.** `run` a besoin d'une lentille, qui connaît ses tables. A est
tentant, mais une connexion nue n'a pas de tables `ddigraph_` tant
qu'une lentille ne les a pas créées, et `run` ne l'accepte pas.
`evaluate` ne marche que sur une `MemoryLens`. `to_sql` donne le
texte et n'exécute rien.

**Question 3 (O3) : `to_cypher(query)` renvoie une paire. Quel est le second élément ?**

**B.** Chaque littéral est un paramètre : une valeur ne peut donc
jamais changer le texte de la requête. A est tentant, car le texte
commence par `CYPHER 5`, mais la version est le second argument de
la fonction, pas une partie de ce qu'elle renvoie.

**Question 4 (O4) : Une requête filtre avec `not_(compare(prop('v', 'question_text'), '==', 'What is your sex?'))`. La variable dérivée ILOSTAT n'a pas de `question_text`. Est-elle dans le résultat ?**

**B.** Une valeur manquante est inconnue, comme en SQL. A est la
lecture de tous les jours, d'où la tentation. C serait vrai sans
`ddigraph.query` : c'est la règle commune qui met tous les moteurs
d'accord. Ajoutez `missing(...)` avec `or_` pour garder ces lignes.

**Question 5 (O4) : Pourquoi `Query(..., limit=10)` demande-t-elle un `order_by` sur chaque terme renvoyé ?**

**B.** Chaque moteur peut renvoyer les lignes dans n'importe quel
ordre avant la limite. Seul un ordre complet fait que « les 10
premières » désignent les mêmes lignes partout. A est faux : SQL
accepte un `LIMIT` nu, et c'est justement le problème.

**Question 6 (O4) : Vous gardez un graphe dans une `PandasLens` et voulez y lancer une requête `ddigraph.query`. Que faites-vous ?**

**C.** pandas, comme NetworkX, n'est pas une cible de requête : `run`
lève `TypeError`. Mais chaque lentille relit le même flux, donc une
copie tient en un `write`. B est tentant, mais le SQL lit les tables
de la lentille SQL, pas vos DataFrames.

## [Module 11 : Rechargement, historique et différences](module-11-history-and-diffs.md)

### Exercices

**Exercice 1 (O1).**

```bash
ddigraph store add tests/fixtures/lfs_lifecycle.xml --dataset-id lfs-lifecycle --store agency-store
ddigraph store add tests/fixtures/lfs_cdi.xml --dataset-id lfs-cdi --store agency-store
ddigraph store list --store agency-store
```

```text
Generation 1 of dataset 'lfs-lifecycle': 87 nodes, 108 relationships
Generation 1 of dataset 'lfs-cdi': 91 nodes, 92 relationships
lfs-cdi: HEAD 1, 1 generations
lfs-lifecycle: HEAD 1, 1 generations
```

Chaque jeu de données a son dossier et son HEAD : un même dépôt
contient donc de nombreux fichiers, de toute variante, ici la même
enquête dans deux d'entre elles. `store list` trie les jeux de données
par identifiant.

**Exercice 2 (O2).**

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml > /dev/null
first=$(ddigraph store show lfs | python -c "import json, sys; print(json.load(sys.stdin)['created'])")
python - <<'EOF'
from pathlib import Path

path = Path("lfs.xml")
text = path.read_text(encoding="utf-8")
text = text.replace("<labl>West</labl></catgry>", "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>")
text = text.replace("usually work in your main job?", "usually work in your main job, including overtime?")
path.write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs.xml > /dev/null
cat > label.py <<'EOF'
import json
import sys

graph = json.load(sys.stdin)
for node in graph["nodes"]:
    if node["properties"].get("ddi_id") == "Q-HOURS":
        print(sys.argv[1], node["properties"]["label"]["value"])
EOF
ddigraph store show lfs --as-of "$first" --json | python label.py then:
ddigraph store show lfs --json | python label.py now:
```

```text
then: How many hours a week do you usually work in your main job?
now: How many hours a week do you usually work in your main job, including overtime?
```

La génération 1 ne change jamais : `--as-of` relit donc le graphe
exactement tel qu'il était à son écriture. Dans le JSON, une propriété
texte est un objet avec sa `value` et sa `lang`.

**Exercice 3 (O3).**

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml > /dev/null
cp lfs.xml renamed.xml
ddigraph store add renamed.xml --dataset-id lfs
ddigraph store diff lfs 1 2
```

```text
Generation 2 of dataset 'lfs': 80 nodes, 48 relationships
Nodes: 0 added, 0 removed, 80 changed
Relationships: 0 added, 0 removed
```

Chaque nœud est modifié, alors qu'aucune valeur ne l'est. La provenance
de chaque nœud contient le chemin du fichier, et ce chemin a changé.
Gardez donc le fichier d'un jeu de données à un seul chemin, ou
attendez-vous à une différence qui liste chaque nœud.

**Exercice 4 (O4).**

```python
import shutil
from pathlib import Path

from ddigraph import ir
from ddigraph.store import Store

shutil.copyfile("tests/fixtures/lfs_codebook.xml", "lfs.xml")
store = Store("ddigraph-store")
store.write("lfs", ir.parse("lfs.xml", dataset_id="lfs"), memory_limit=64 * 2**20)

path = Path("lfs.xml")
text = path.read_text(encoding="utf-8")
text = text.replace(
    "<labl>West</labl></catgry>",
    "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>",
)
text = text.replace(
    "usually work in your main job?", "usually work in your main job, including overtime?"
)
path.write_text(text, encoding="utf-8")
store.write("lfs", ir.parse("lfs.xml", dataset_id="lfs"), memory_limit=64 * 2**20)

print("HEAD", store.head("lfs"))
for generation in store.generations("lfs"):
    print(f"generation {generation.number}: {generation.nodes.rows} nodes")

delta = store.diff("lfs", 1, 2)
print("added:", [node.properties["label"].value for node in delta.added])
print("changed:", [node.label for node in delta.changed])

for change, row in store.changes("lfs", since=1):
    print(change, type(row).__name__)
```

```text
HEAD 2
generation 1: 80 nodes
generation 2: 81 nodes
added: ['Central']
changed: ['Variable', 'Question']
added Node
changed Node
changed Node
added_relationship Relationship
```

`Store.write` prend n'importe quel flux de graphe, ici celui
d'`ir.parse`, et une limite de mémoire pour son tri. `diff` donne tout
le delta d'un coup ; `changes` le diffuse en paires
`(change, row)`, chaque ligne étant un `Node` ou une `Relationship` de
l'IR, dans l'ordre où une base de données les applique.

### Quiz

**Question 1 (O1) : Vous ajoutez une nouvelle version d'un fichier au dépôt. Qu'advient-il de la génération précédente ?**

**B.** Une génération ne change plus une fois écrite, et les
anciennes restent jusqu'à ce que `store gc` les retire. C est
tentant, car c'est ce que fait un simple chargement dans Neo4j,
mais le dépôt garde chaque version entière.

**Question 2 (O2) : Le `created` d'un manifeste vaut `2026-03-02T09:15:00Z`, mais l'enquête décrit 2025. Qu'enregistre `created` ?**

**C.** C'est le temps de transaction. A et B sont tentants, car ce
sont des dates qui concernent les métadonnées, mais le dépôt ne
les lit jamais : le DDI les garde dans ses propres versions et
dates.

**Question 3 (O2) : Vous lancez `store show lfs --as-of 2026-03-01T12:00:00`. La génération 1 a été créée à 9 h UTC ce jour-là, et la génération 2 à 15 h UTC. Laquelle obtenez-vous ?**

**A.** `--as-of` donne la génération qui était HEAD à ce moment-là.
D est tentant, mais une heure sans décalage est toujours lue en
UTC, quel que soit le fuseau horaire de votre ordinateur.

**Question 4 (O3) : Vous ajoutez une ligne vide en haut d'un fichier DDI et l'ajoutez de nouveau au dépôt. Que rapporte `store diff` ?**

**B.** La clé ne change pas : rien n'est retiré ni ajouté (C). Mais
la provenance contient la ligne : les nœuds qui ont bougé sont
modifiés. A est ce qu'on pourrait attendre, et c'est pourquoi la
section 4 modifie le fichier sans ajouter de lignes.

**Question 5 (O3) : Une référence passe de la deuxième à la première place d'une liste ordonnée. Comment la différence la montre-t-elle ?**

**B.** Une relation se reconnaît à son départ, son type, son arrivée
et son ordinal : un nouvel ordinal fait donc une nouvelle relation.
A est tentant, mais une relation n'est jamais « modifiée », seulement
retirée et ajoutée.

**Question 6 (O4) : Un programme a appliqué les lignes de `store changes lfs --since 3 --json`. Quel `--since` doit-il passer la prochaine fois ?**

**C.** La dernière ligne nomme la génération à laquelle mènent les
lignes, qui peut être plus d'une étape après 3. B suppose une
nouvelle génération par exécution, ce qui est souvent faux. D
fonctionne, mais envoie le graphe entier à chaque fois.

## [Module 12 : Construire votre propre chaîne et votre lentille](module-12-your-own-pipeline.md)

### Exercices

**Exercice 1 (O1).**

```python
import collections

from ddigraph import iter_graph

for path in (
    "tests/fixtures/lfs_lifecycle.xml",
    "tests/fixtures/lfs_codebook.xml",
    "tests/fixtures/lfs_cdi.xml",
):
    labels = {}
    shapes = collections.defaultdict(set)
    for chunk in iter_graph(path):
        for node in chunk.nodes:
            labels[node.key] = node.label
        for edge in chunk.relationships:
            shapes[labels[edge.start]].add(f"-{edge.type}->")
            shapes[labels[edge.end]].add(f"<-{edge.type}-")

    print(f"--- {path}")
    for label in sorted(shapes)[:4]:
        print(f"  {label}: {', '.join(sorted(shapes[label]))}")
```

```text
--- tests/fixtures/lfs_lifecycle.xml
  Category: <-HAS_CATEGORY-
  Code: -HAS_CATEGORY->, <-CONTAINS-
  CodeList: -CONTAINS->, <-USES_CODELIST-
  Concept: <-USES_CONCEPT-
--- tests/fixtures/lfs_codebook.xml
  Category: <-USES_CATEGORY-
  Citation: -DESCRIBES->
  Concept: <-USES_CONCEPT-
  Contributor: -CONTRIBUTES_TO->
--- tests/fixtures/lfs_cdi.xml
  CDICategory: <-DENOTES-
  CDICode: -DENOTES->, -USES->, <-HAS_CODE-
  CDICodeList: -HAS_CODE->, -IS_DEFINED_BY->, <-TAKES_VALUES_FROM-
  CDIConcept: <-HAS_CONCEPT-, <-IS_DEFINED_BY-
```

Une boucle, trois variantes, aucun aiguillage selon la variante.
L'étiquette de l'extrémité d'une arête est toujours connue quand
l'arête arrive, grâce à la règle 2. `iter_graph` donne au fichier
Codebook son identifiant de jeu de données par défaut.

**Exercice 2 (O2).**

```python
from ddigraph import ir
from ddigraph.lens.networkx import NetworkXLens

lens = NetworkXLens()
for quarter in ("lfs-2025q3", "lfs-2025q4"):
    result = lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id=quarter), dataset_id=quarter
    )
    print(quarter, result.nodes, "nodes written;", lens.graph.number_of_nodes(), "in the graph")

question = lens.graph.nodes["bf1edd4946eed1c2ce250123ecb48b53"]
print("question in:", sorted(question["memberships"]))
print("purged:", lens.purge("lfs-2025q4"), "node")
print(lens.graph.number_of_nodes(), "nodes;", "question in:", sorted(question["memberships"]))
```

```text
lfs-2025q3 87 nodes written; 87 in the graph
lfs-2025q4 87 nodes written; 88 in the graph
question in: ['lfs-2025q3', 'lfs-2025q4']
purged: 1 node
87 nodes; question in: ['lfs-2025q3']
```

Les 86 objets DDI ont les mêmes clés dans les deux trimestres : la
lentille en garde un de chaque, que les deux jeux de données
contiennent. Seul le nœud Dataset est nouveau. Une purge ne supprime
que ce qu'aucun autre jeu de données ne contient : ici, le nœud Dataset
de `lfs-2025q4`. C'est la règle des lentilles appelée **isolation**.

**Exercice 3 (O3).**

```python
from pathlib import Path

import msgspec

from ddigraph import ir
from ddigraph.conform import canonical
from ddigraph.ir.model import Node, Relationship
from ddigraph.lens import Lens, WriteResult
from ddigraph.lens.memory import chunked


class JsonLinesLens:
    """Each dataset in a file of its own, with one JSON line per node or relationship."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(exist_ok=True)

    def ddl(self):
        return []

    def write(self, chunks, *, dataset_id, dry_run=False):
        result = WriteResult(dry_run=dry_run)
        lines = []
        for chunk in chunks:
            for node in chunk.nodes:
                lines.append(b"N" + msgspec.json.encode(node))
                result.nodes += 1
            for edge in chunk.relationships:
                lines.append(b"R" + msgspec.json.encode(edge))
                result.relationships += 1
        if not dry_run:
            (self.folder / f"{dataset_id}.jsonl").write_bytes(b"\n".join(lines) + b"\n")
        return result

    def purge(self, dataset_id):
        path = self.folder / f"{dataset_id}.jsonl"
        if not path.exists():
            return 0
        count = sum(line.startswith(b"N") for line in path.read_bytes().splitlines())
        path.unlink()
        return count

    def read(self, *, dataset_id=None):
        names = (
            [dataset_id]
            if dataset_id
            else sorted(path.stem for path in self.folder.glob("*.jsonl"))
        )
        for name in names:
            nodes, edges = [], []
            for line in (self.folder / f"{name}.jsonl").read_bytes().splitlines():
                if line.startswith(b"N"):
                    nodes.append(msgspec.json.decode(line[1:], type=Node))
                else:
                    edges.append(msgspec.json.decode(line[1:], type=Relationship))
            yield from chunked(nodes, edges)


lens = JsonLinesLens("graphs")
print("a Lens:", isinstance(lens, Lens))
print(
    lens.write(ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="lfs-cdi"), dataset_id="lfs-cdi")
)
print(sorted(path.name for path in Path("graphs").iterdir()))
same = canonical(lens.read(dataset_id="lfs-cdi")) == canonical(
    ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="lfs-cdi")
)
print("same graph:", same)
print("purged:", lens.purge("lfs-cdi"), "nodes")
```

```text
a Lens: True
WriteResult(nodes=91, relationships=92, stubs=0, dry_run=False)
['lfs-cdi.jsonl']
same graph: True
purged: 91 nodes
```

Les types de l'IR sont des structures `msgspec` : ils s'encodent et se
décodent sans code de votre part, et l'identité, la provenance et
chaque `Text` survivent. Chaque ligne commence par `N` ou `R` : `read`
sait donc quel type décoder. Un fichier par jeu de données fait de
`purge` un simple `unlink`.

**Exercice 4 (O4).**

```python
from pathlib import Path

import ddigraph
from ddigraph import iter_graph
from ddigraph.rdf.reader import read_graph

RDF = {".ttl", ".jsonld", ".nt", ".rdf"}


def graph(path):
    """Read a DDI file, or an RDF file that ddigraph wrote, as the graph stream."""
    return read_graph(path) if Path(path).suffix in RDF else iter_graph(path)


ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "lfs.jsonld", format="jsonld")
ddigraph.export("tests/fixtures/lfs_cdi.xml", "lfs_cdi.ttl", format="turtle")
for path in ("tests/fixtures/lfs_lifecycle.xml", "lfs.jsonld", "lfs_cdi.ttl"):
    nodes = relationships = 0
    for chunk in graph(path):
        nodes += len(chunk.nodes)
        relationships += len(chunk.relationships)
    print(f"{path}: {nodes} nodes, {relationships} relationships")
```

```text
tests/fixtures/lfs_lifecycle.xml: 87 nodes, 108 relationships
lfs.jsonld: 87 nodes, 108 relationships
lfs_cdi.ttl: 91 nodes, 92 relationships
```

Les deux lecteurs donnent le même genre de flux : le reste de la chaîne
ne sait jamais d'où vient le graphe. Le fichier JSON-LD redonne le
graphe du XML dont il vient. `read_graph` accepte les deux fichiers RDF
parce que ddigraph les a écrits.

### Quiz

**Question 1 (O1) : Pourquoi une cible peut-elle écrire les arêtes de chaque bloc juste après ses nœuds, sans seconde passe ?**

**B.** C'est la règle 2 du flux. D est le comportement de certaines
bases, ce qui le rend tentant, mais cela créerait des nœuds vides et
cacherait de vraies erreurs. C est faux : un bloc contient un
certain nombre de nœuds, pas un fragment.

**Question 2 (O1) : Une chaîne indexe les nœuds sur `node.properties['ddi_id']`. Elle charge les fichiers de deux agences et trouve moins de nœuds que prévu, sans erreur. Pourquoi ?**

**B.** Un identifiant n'est unique qu'avec son agence et sa version.
A est vrai du nœud Dataset, d'où la tentation, mais cela lèverait
une `KeyError` au lieu de perdre des nœuds en silence. Indexez
toujours sur `node.key`.

**Question 3 (O2) : Vous écrivez deux fois le même fichier à travers une lentille, sous le même identifiant de jeu de données. Qu'est-ce qui change la seconde fois ?**

**B.** Une lentille écrit les nœuds par clé : un rechargement ne
change rien. D est ce que fait exprès `ddigraph load --replace`,
d'où la tentation, mais le `write` d'une lentille ne purge jamais.

**Question 4 (O3) : Qu'est-ce qui fait d'une classe une `ddigraph.lens.Lens` ?**

**B.** `Lens` est un protocole : une classe qui a ces quatre méthodes
en est une, et `isinstance` vérifie les méthodes. A est la façon de
faire de nombreuses bibliothèques, d'où la tentation, mais aucune
classe de base n'est nécessaire. Il n'existe pas de fonction
`register`.

**Question 5 (O3) : Votre lentille passe `isinstance(lens, Lens)`. Quel est le test le plus important qui reste à faire ?**

**B.** `isinstance` vérifie seulement que les méthodes existent, pas
ce qu'elles font. Une lentille qui perd une propriété ou une arête
le passe quand même. Le test PutGet attrape cela, quel que soit
l'ordre dans lequel la lentille relit.

**Question 6 (O4) : Vous donnez à `read_graph` un export Turtle qui contient deux jeux de données. Que devez-vous ajouter ?**

**B.** `read_graph` lit un jeu de données à la fois.
`ddigraph.rdf.reader.datasets(graph)` liste ceux que contient un
graphe `rdflib`. A n'est pas nécessaire : le format vient de
l'extension. C est tentant, mais un flux contient un seul jeu de
données.

## [Module 13 : Fichiers volumineux, mal formés ou douteux](module-13-big-broken-untrusted.md)

### Exercices

**Exercice 1 (O1).**

```python
from pathlib import Path

from lxml import etree

from ddigraph import iter_graph
from ddigraph.ir.model import Text


def question(path, **options):
    """Return the text of the HOURS question that ddigraph reads from a DDI-L file."""
    for chunk in iter_graph(path, **options):
        for node in chunk.nodes:
            if node.properties.get("ddi_id") == "q-hours":
                text = node.properties["question_text"]
                return text.value if isinstance(text, Text) else text


text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
old = "How many hours a week"
Path("hand-edited.xml").write_text(
    text.replace(old, "How many paid & unpaid hours a week"), encoding="utf-8"
)
print("Recovered:", repr(question("hand-edited.xml")))
try:
    question("hand-edited.xml", recover=False)
except etree.XMLSyntaxError as error:
    print("Strict:", error.msg)

Path("fixed.xml").write_text(
    text.replace(old, "How many paid &amp; unpaid hours a week"), encoding="utf-8"
)
print("Fixed:", repr(question("fixed.xml", recover=False)))
```

```text
Recovered: 'How many paid  unpaid hours a week do you usually work in your main job?'
Strict: xmlParseEntityRef: no name, line 161, column 75
Fixed: 'How many paid & unpaid hours a week do you usually work in your main job?'
```

La lecture tolérante perd le `&` sans s'arrêter. La lecture stricte
donne la ligne : vous pouvez corriger le fichier à la source, là où la
correction doit se faire.

**Exercice 2 (O2).**

```python
from pathlib import Path

from ddigraph import iter_graph

text = Path("tests/fixtures/lfs_cdi.xml").read_text(encoding="utf-8")
root = '<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">'
deep = "<extra>" * 260 + "</extra>" * 260
Path("deep-cdi.xml").write_text(text.replace(root, root + deep), encoding="utf-8")

try:
    list(iter_graph("deep-cdi.xml"))
except ValueError as error:
    print("Refused:", type(error).__name__)
nodes = sum(len(chunk.nodes) for chunk in iter_graph("deep-cdi.xml", huge_tree=True))
print("With huge_tree:", nodes, "nodes")
```

```text
Refused: XMLLimitError
With huge_tree: 91 nodes
```

Non. Sur un service qui reçoit des téléversements, le prochain fichier
profond peut venir d'un attaquant. Levez la limite pour un seul fichier
de confiance, dans une seule commande, avec `DDIGRAPH_XML_HUGE_TREE=true`
ou `--tune xml_huge_tree=true`, et laissez-la partout ailleurs.

**Exercice 3 (O3).**

```python
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.utils.parsing import XMLLimitError

text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
body = text.split("\n", 1)[1]  # le fichier sans sa déclaration XML

leak = '<!DOCTYPE FragmentInstance [<!ENTITY secret SYSTEM "file:///etc/passwd">]>\n'
leak += body.replace("What is your sex?", "&secret;")
Path("leak.xml").write_text(leak, encoding="utf-8")
for chunk in iter_graph("leak.xml"):
    for node in chunk.nodes:
        if node.properties.get("ddi_id") == "q-sex":
            print("Question text:", node.properties.get("question_text"))

entities = ['<!ENTITY e0 "ha">']
for n in range(1, 10):
    ten_copies = f"&e{n - 1};" * 10
    entities.append(f'<!ENTITY e{n} "{ten_copies}">')
bomb = "<!DOCTYPE FragmentInstance [" + "".join(entities) + "]>\n"
bomb += body.replace('"en">What is your sex?', '"&e9;">What is your sex?')
Path("bomb.xml").write_text(bomb, encoding="utf-8")
try:
    list(iter_graph("bomb.xml", huge_tree=True))
except XMLLimitError:
    print("Bomb refused, even with huge_tree: True")
```

```text
Question text: None
Bomb refused, even with huge_tree: True
```

L'entité externe n'est jamais lue : la question n'a donc aucun texte. La
bombe est refusée quel que soit le réglage, car aucun fichier de
confiance n'en a besoin.

**Exercice 4 (O4, O5).**

```python
from pathlib import Path

from ddigraph import iter_graph

text = Path("tests/fixtures/lfs_cdi.xml").read_text(encoding="utf-8")
start, end = text.index("<Organization>"), text.index("</Wrapper>")
version_1 = "<versionIdentifier>1</versionIdentifier>"
versions = "".join(
    text[start:end].replace(version_1, f"<versionIdentifier>{n}</versionIdentifier>")
    for n in range(1, 41)
)
# newline="\n" écrit les mêmes octets sous Windows : la taille est la même
Path("all-versions.xml").write_text(
    text[:start] + versions + text[end:], encoding="utf-8", newline="\n"
)

size = Path("all-versions.xml").stat().st_size
print(f"Size: {size / 2**20:.1f} MB")
chunks = nodes = 0
for chunk in iter_graph("all-versions.xml", chunk_size=300):
    chunks += 1
    nodes += len(chunk.nodes)
print("Chunks:", chunks, "- nodes:", nodes)

# Un fichier DDI-CDI compte pour 8 fois sa taille face à la limite de mémoire
for name, limit_mb in (("Default limit", 256), ("--memory-limit 16", 16)):
    print(f"{name}:", "rust" if size * 8 <= limit_mb * 2**20 else "lxml")
```

```text
Size: 2.7 MB
Chunks: 25 - nodes: 3601
Default limit: rust
--memory-limit 16: lxml
```

Chaque version est un nouvel objet pour ddigraph, car la version fait
partie de son identité : 40 copies de 90 objets, plus le nœud Dataset.
Pour le moteur rust, le fichier compte pour environ 22 Mo. Cela tient
largement dans 256 Mo, mais pas dans 16 Mo : là, `auto` le lirait avec
lxml. Dans les deux cas, vous obtenez le même graphe : seuls la vitesse
et la mémoire changent.

### Quiz

**Question 1 (O1) : Un chargement tolérant d'un fichier modifié à la main se termine sans erreur. Que savez-vous de son graphe ?**

**B.** Le mode tolérant passe une erreur en devinant, comme l'a
montré le `&` perdu dans `Highest level of education  training`.
A est tentante : le chargement aboutit, il a donc l'air corrigé,
mais libxml2 ne peut pas savoir ce que voulait l'auteur. Lisez les avertissements
`Recovered DDI XML parse error`, ou chargez avec `--strict-parsing`.

**Question 2 (O2) : Un fichier de votre propre équipe d'enquête échoue avec une XMLLimitError de profondeur. Que faites-vous ?**

**C.** La limite protège contre les fichiers hostiles, et celui-ci
est le vôtre. A fonctionne, mais expose chaque téléversement
suivant à une bombe de profondeur. B est faux : le moteur rust a les
mêmes limites et lève la même `XMLLimitError`. D jette du vrai
contenu.

**Question 3 (O3) : Pourquoi huge_tree ne laisse-t-il pas passer une bombe d'entités ?**

**B.** Une bombe est du XML bien formé : A est donc faux. Son danger
est le développement lui-même. `huge_tree` existe pour les gros
fichiers honnêtes, et un fichier honnête n'a jamais besoin de ce
développement : la limite reste donc en place.

**Question 4 (O4) : Le moteur compilé est installé. Quel moteur choisit auto pour un Codebook de 10 Mo, avec la limite de mémoire par défaut ?**

**B.** `auto` compare le pic de mémoire du moteur, la taille du
fichier fois 64 pour Codebook, à la limite. A est tentante :
installé et plus rapide sont vrais tous les deux, mais le pic ne
tient pas. Avec `--memory-limit 1024`, `auto` choisirait rust.

**Question 5 (O5) : Vous lisez un fichier de 2 Go avec chunk_size=500. Quand votre code reçoit-il le premier bloc ?**

**B.** ddigraph doit voir chaque élément avant de pouvoir fixer
chaque clé et chaque référence : il lit donc d'abord tout le
fichier, en triant dans la limite de mémoire. A est l'image tentante
de la lecture en flux, mais elle donnerait des relations vers des
nœuds encore inconnus. D est faux : au-delà de la limite, le tri
utilise des fichiers temporaires.

**Question 6 (O1, O4) : Vous chargez un fichier qui contient un & nu, avec --engine rust. Que se passe-t-il ?**

**B.** Le moteur rust n'est jamais tolérant, quoi que dise
`recover`. C est ce que fait `auto`, pas `rust` : seul `auto` se
rabat sur lxml pour un fichier que le moteur refuse.

## [Module 14 : Ancrer un modèle de langage dans le graphe](module-14-grounding-a-model.md)

### Exercices

**Exercice 1 (O2).**

```python
from ddigraph import iter_graph
from ddigraph.ir.model import Text


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


nodes, edges = {}, []
for chunk in iter_graph("tests/fixtures/lfs_codebook.xml"):
    for node in chunk.nodes:
        nodes[node.key] = node
    for edge in chunk.relationships:
        edges.append((edge.start, edge.type, edge.end))


def linked(key, rel_type):
    """Return the nodes that `key` reaches by one `rel_type` edge."""
    return [nodes[end] for start, kind, end in edges if start == key and kind == rel_type]


lines = ["The codebook has these variables. Do not invent variables that are not listed."]
for key, node in nodes.items():
    if node.label != "Variable":
        continue
    line = f"- {plain(node.properties['name'])}: {plain(node.properties['label'])}"
    if "question_text" in node.properties:
        line += f'; asks "{plain(node.properties["question_text"])}"'
    if answers := linked(key, "USES_CATEGORY"):
        codes = [f"{c.properties['code']} = {plain(c.properties['label'])}" for c in answers]
        line += f"; answers: {', '.join(codes)}"
    if concepts := linked(key, "USES_CONCEPT"):
        line += f"; concept: {', '.join(plain(c.properties['label']) for c in concepts)}"
    lines.append(line)
print("\n".join(lines))
```

```text
The codebook has these variables. Do not invent variables that are not listed.
- SEX: Sex of the person; asks "What is your sex?"; answers: 1 = Male, 2 = Female; concept: Demographic characteristics
- AGE: Age in completed years; asks "What was your age on your last birthday?"; concept: Demographic characteristics
- AGEGRP: Age group; answers: 1 = 15-24, 2 = 25-34, 3 = 35-44, 4 = 45-54, 5 = 55-64, 6 = 65 and over; concept: Demographic characteristics
- REGION: Region of residence; asks "In which region do you live?"; answers: 1 = Capital region, 2 = North, 3 = South, 4 = East, 5 = West; concept: Place of residence
- EDUC: Highest level of education; asks "What is the highest level of education you have completed?"; answers: 1 = Primary or less (ISCED 0-1), 2 = Lower secondary (ISCED 2), 3 = Upper secondary (ISCED 3), 4 = Post-secondary non-tertiary (ISCED 4), 5 = Tertiary (ISCED 5-8); concept: Educational attainment
- ILOSTAT: Labour force status (ILO); answers: 1 = Employed, 2 = Unemployed, 3 = Not in the labour force; concept: Labour market status
- HOURS: Usual weekly hours in the main job; asks "How many hours a week do you usually work in your main job?"; concept: Working time
```

Une ligne par variable, construite à partir de ses relations, en dit
plus qu'une liste de tous les nœuds. Chaque ligne contient aussi ce
qu'il faut à un utilisateur pour lire le fichier de données : le code
derrière chaque réponse. `AGE` et `HOURS` n'ont pas de ligne de
réponses, car ce sont des nombres, pas des codes. `AGEGRP` et `ILOSTAT`
n'ont pas de question, car elles sont dérivées d'autres variables. Le
dossier le dit en omettant la ligne, pas en inventant.

**Exercice 2 (O3).**

```python
from ddigraph import iter_graph, urn
from ddigraph.ir.model import Text

STOP_WORDS = {"what", "which", "does", "mean", "where", "from", "have", "this", "that", "with"}


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


def name_of(node):
    """Name a node by its name and label, or by its URN when it has neither."""
    name = plain(node.properties.get("name"))
    label = plain(node.properties.get("label"))
    if name and label and name != label:
        return f'{name} "{label}"'
    return name or label or urn.text(node.identity)


nodes, edges = {}, []
for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        if node.label != "Dataset":
            nodes[node.key] = node
    for edge in chunk.relationships:
        if edge.start in nodes:
            edges.append((edge.start, edge.type, edge.end))


def relevant(question, limit=10):
    """Return the keys of the nodes whose text shares a topic word with the question."""
    words = {word.lower().strip("?.,") for word in question.split() if len(word) > 3}
    words -= STOP_WORDS
    hits = []
    for key, node in nodes.items():
        haystack = " ".join(
            plain(value) for value in node.properties.values() if isinstance(value, (str, Text))
        ).lower()
        score = sum(1 for word in words if word in haystack)
        if score:
            hits.append((score, key))
    hits.sort(key=lambda item: -item[0])
    return [key for _score, key in hits[:limit]]


hits = relevant("What does ILOSTAT mean and where does it come from?")
for start, rel_type, end in edges:
    if start in hits or end in hits:
        print(
            f"- {nodes[start].label} {name_of(nodes[start])} --{rel_type}--> "
            f"{nodes[end].label} {name_of(nodes[end])}"
        )
```

```text
- Variable ILOSTAT "Labour force status (ILO)" --IN_UNIVERSE--> Universe Persons aged 15 and over living in private households
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem LOOK
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem WORK
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem AVAIL
- Variable ILOSTAT "Labour force status (ILO)" --USES_CODELIST--> CodeList Labour force status (ILO)
- Variable ILOSTAT "Labour force status (ILO)" --USES_CONCEPT--> Concept Labour market status
```

Le seul résultat est maintenant `ILOSTAT`, et ses voisins amènent ce
que l'utilisateur demandait : les trois questions dont elle vient, sa
liste de codes, son concept et son univers. Les lignes sur les autres
questions ont disparu, car aucun résultat ne les touche. Un meilleur
score a donné un dossier plus petit et plus utile.

**Exercice 3 (O4).**

```python
from types import SimpleNamespace


def ask(client, pack, question):
    """Ask a question about the survey; return the text blocks of the reply."""
    response = client.beta.messages.create(
        model="claude-opus-5-5",
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=(
            "Answer questions about this survey using only the structure below. "
            "If the answer is not there, say so rather than guessing.\n\n" + pack
        ),
        messages=[{"role": "user", "content": question}],
    )
    return "".join(block.text for block in response.content if block.type == "text")


class StandInMessages:
    """Records the request, and replies as the API can: thinking first, then text."""

    def create(self, **request):
        self.request = request
        return SimpleNamespace(
            content=[
                SimpleNamespace(type="thinking", thinking=""),
                SimpleNamespace(type="text", text="WORK, LOOK and AVAIL use the Yes or no list."),
            ]
        )


client = SimpleNamespace(beta=SimpleNamespace(messages=StandInMessages()))
pack = "\n".join(
    [
        "- QuestionItem WORK --USES_CODELIST--> CodeList Yes or no",
        "- QuestionItem LOOK --USES_CODELIST--> CodeList Yes or no",
        "- QuestionItem AVAIL --USES_CODELIST--> CodeList Yes or no",
    ]
)
answer = ask(client, pack, "Which questions use the Yes or no list?")

sent = client.beta.messages.request
print("Model:", sent["model"])
print("System ends with:", sent["system"].splitlines()[-1])
print("Answer:", answer)
```

```text
Model: claude-opus-5-5
System ends with: - QuestionItem AVAIL --USES_CODELIST--> CodeList Yes or no
Answer: WORK, LOOK and AVAIL use the Yes or no list.
```

Ici, `response.content[0]` est le bloc `thinking`, qui n'a pas de
`text`. La lecture selon `block.type` le saute. Avec une vraie clé,
passez `anthropic.Anthropic()` comme `client`, et rien d'autre ne change.

**Exercice 4 (O2).**

```python
from ddigraph import iter_graph, urn
from ddigraph.ir.model import Text

WIRING = {"Sequence", "QuestionConstruct", "IfThenElse"}
FLOW = {"HAS_CONSTRUCT", "THEN", "ELSE"}


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


def name_of(node):
    """Name a node by its name and label, or by its URN when it has neither."""
    name = plain(node.properties.get("name"))
    label = plain(node.properties.get("label"))
    if name and label and name != label:
        return f'{name} "{label}"'
    return name or label or urn.text(node.identity)


nodes, edges = {}, []
for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        if node.label != "Dataset":
            nodes[node.key] = node
    for edge in chunk.relationships:
        if edge.start in nodes:
            edges.append((edge.start, edge.type, edge.end))


def questions_under(key):
    """Follow the flow (HAS_CONSTRUCT, THEN, ELSE) down to the questions."""
    found = []
    for start, rel_type, end in edges:
        if start == key and rel_type in FLOW:
            found += questions_under(end)
        elif start == key and rel_type == "REFERENCES_QUESTION":
            found.append(end)
    return found


items = {key: node for key, node in nodes.items() if node.label not in WIRING}
lines = ["The survey contains these items. Do not invent items that are not listed."]
for key, node in sorted(items.items(), key=lambda item: item[1].label):
    text = node.properties.get("question_text")
    lines.append(f"- {node.label}: {name_of(node)}" + (f' — asks "{plain(text)}"' if text else ""))

lines.append("")
lines.append("Links between them:")
for start, rel_type, end in edges:
    if start in items and end in items:
        lines.append(
            f"- {nodes[start].label} {name_of(nodes[start])} --{rel_type}--> "
            f"{nodes[end].label} {name_of(nodes[end])}"
        )
for key, node in items.items():
    if node.label == "Instrument":
        for question in questions_under(key):
            lines.append(
                f"- Instrument {name_of(node)} --ASKS--> QuestionItem {name_of(nodes[question])}"
            )

pack = "\n".join(lines)
for line in lines:
    if "--ASKS-->" in line:
        print(line)
print(len(pack), "characters")
```

```text
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem SEX
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem AGE
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem REGION
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem EDUC
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem WORK
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem LOOK
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem AVAIL
- Instrument LFS questionnaire "Labour Force Survey questionnaire, 2025" --ASKS--> QuestionItem HOURS
11225 characters
```

Le dossier garde chaque fait qu'un lecteur demande, et il est plus
petit : 11 225 caractères au lieu de 12 264. Chaque ligne coûte de
l'argent à chaque requête : une ligne que personne ne demande ne
rapporte jamais ce qu'elle coûte. `ASKS` est un nom inventé pour le
dossier, pas un type de relation du graphe : le modèle a besoin d'un
mot clair, pas du schéma.

Un fait se perd, pourtant : l'acheminement. `HOURS` n'est posée qu'aux
personnes qui ont travaillé la semaine dernière, et `LOOK` et `AVAIL`
qu'à celles qui n'ont pas travaillé. L'univers de la variable `HOURS`,
« Employed persons aged 15 and over », en dit encore une partie. Si vos
utilisateurs demandent qui répond à quelle question, gardez le
`IfThenElse` et son libellé dans le dossier.

### Quiz

**Question 1 (O1) : Pourquoi une réponse plausible mais non ancrée sur une enquête est-elle pire que pas de réponse du tout ?**

**B.** Un modèle qui a lu beaucoup d'enquêtes écrit des options de
réponse qui ont l'air justes. C'est là le danger : une réponse
fausse qui a l'air fausse se repère, une réponse plausible non. A
est trop fort : le modèle tombe souvent près, et c'est justement
pour cela que ses erreurs passent.

**Question 2 (O2) : Votre dossier liste tous les nœuds d'une enquête, mais aucune relation. À quelle question ne peut-il pas répondre ?**

**B.** La liste de codes qu'utilise une question est un lien entre
deux nœuds, `USES_CODELIST`. Une liste de nœuds montre que la
question et la liste de codes existent, mais pas que l'une utilise
l'autre. Les trois autres portent sur un seul nœud : la liste seule
y répond.

**Question 3 (O3) : La recherche par mots-clés renvoie la variable ILOSTAT pour la question « Where does ILOSTAT come from? ». Pourquoi ajouter ses voisins avant de l'envoyer ?**

**B.** La réponse, les questions `WORK`, `LOOK` et `AVAIL`, se
trouve dans les nœuds à une relation de la variable, et aucun mot de
la question n'y correspond. Un pas le long des relations les amène.
D exagère : les voisins complètent un résultat, ils ne le remplacent
pas.

**Question 4 (O4) : Votre code affiche response.content[0].text. Il marchait hier, et il échoue aujourd'hui avec une AttributeError. Quelle est la cause probable ?**

**B.** `response.content` est une liste de blocs de plusieurs types,
et le premier n'est pas toujours du texte. Parcourez les blocs et
gardez ceux dont le `type` vaut `"text"`. D est l'image tentante,
mais `content` est une liste, jamais une chaîne.

**Question 5 (O4) : Pourquoi l'invite système dit-elle « If the answer is not there, say so rather than guessing » ?**

**B.** Le dossier limite ce que le modèle doit utiliser, et cette
phrase dit quoi faire à cette limite. A est faux : l'API ne vérifie
jamais votre dossier. D confond avec `fallbacks="default"`, qui
concerne un modèle qui décline une requête.

## [Module 15 : Donner à un modèle des outils sur le graphe](module-15-tools-over-the-graph.md)

### Exercices

**Exercice 1 (O1, O2).**

```python
import json

from ddigraph import iter_graph
from ddigraph.ir.model import Text

CONCEPT_TOOL = {
    "name": "find_questions_about",
    "description": (
        "Find the variables, and the questions behind them, that measure a "
        "concept. Call this when the user asks which questions or variables "
        "cover a topic or concept."
    ),
    "input_schema": {
        "type": "object",
        "properties": {"concept": {"type": "string", "description": "The concept name."}},
        "required": ["concept"],
    },
}


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


nodes, edges = {}, []
for chunk in iter_graph("tests/fixtures/lfs_codebook.xml"):
    for node in chunk.nodes:
        nodes[node.key] = node
    for edge in chunk.relationships:
        edges.append((edge.start, edge.type, edge.end))


def find_questions_about(concept: str) -> dict:
    """The tool's implementation: the variables that use a concept."""
    found = []
    matched = False
    for start, rel_type, end in edges:
        if rel_type != "USES_CONCEPT":
            continue
        if concept.lower() != plain(nodes[end].properties.get("label", "")).lower():
            continue
        matched = True
        variable = nodes[start]
        found.append(
            {
                "variable": plain(variable.properties.get("name")),
                "question": plain(variable.properties.get("question_text")),
            }
        )
    if not matched:
        return {"error": f"No concept matching {concept!r}"}
    return {"concept": concept, "variables": found}


print(CONCEPT_TOOL["name"])
print(json.dumps(find_questions_about("demographic characteristics"), indent=2))
print(json.dumps(find_questions_about("health")))
```

```text
find_questions_about
{
  "concept": "demographic characteristics",
  "variables": [
    {
      "variable": "AGEGRP",
      "question": null
    },
    {
      "variable": "AGE",
      "question": "What was your age on your last birthday?"
    },
    {
      "variable": "SEX",
      "question": "What is your sex?"
    }
  ]
}
{"error": "No concept matching 'health'"}
```

`AGEGRP` n'a pas de question : elle est dérivée de `AGE`. L'outil
renvoie `null`, et le modèle peut le dire, plutôt que d'inventer une
question. L'enquête n'a pas de question sur la santé : le second appel
renvoie donc une erreur.

L'outil parcourt chaque relation `USES_CONCEPT`, et il ne s'arrête pas
au premier concept qui correspond. Cela compte ici. DDI-Codebook répète
le texte du concept dans chaque variable : ce graphe contient donc trois
nœuds « Demographic characteristics », un pour chacune de `SEX`, `AGE`
et `AGEGRP`. Un outil qui s'arrêterait au premier ne trouverait que
`SEX`.

Gardez un outil distinct plutôt qu'un mode de `get_answer_options`. Le
modèle choisit en lisant les descriptions, et « renvoie des options de
réponse *ou* des questions, selon l'argument passé » ne décrit rien
clairement. Deux outils aux limites nettes valent mieux qu'un outil à
drapeau de mode.

**Exercice 2 (O3).**

```python
import json
from types import SimpleNamespace

from ddigraph import iter_graph
from ddigraph.ir.model import Text


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


nodes, edges = {}, []
for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        nodes[node.key] = node
    for edge in chunk.relationships:
        edges.append((edge.start, edge.type, edge.end))


def follow(start, rel_type):
    """Every node reachable from `start` by one `rel_type` edge."""
    return [end for s, t, end in edges if s == start and t == rel_type]


def get_answer_options(question: str) -> dict:
    """The tool's implementation. Its return value goes back to the model."""
    for key, node in nodes.items():
        if node.label != "QuestionItem":
            continue
        text = plain(node.properties.get("question_text", ""))
        if question.lower() not in text.lower():
            continue
        options = []
        for code_list in follow(key, "USES_CODELIST"):
            for owner in [code_list, *follow(code_list, "CONTAINS")]:
                for category in follow(owner, "HAS_CATEGORY"):
                    options.append(plain(nodes[category].properties.get("label")))
        return {"question": text, "options": options}
    return {"error": f"No question matching {question!r}"}


TOOLS = {"get_answer_options": get_answer_options}
reply = [
    SimpleNamespace(
        type="tool_use", id="toolu_01", name="get_answer_options", input={"question": "education"}
    ),
    SimpleNamespace(
        type="tool_use", id="toolu_02", name="get_answer_options", input={"question": "income"}
    ),
]

results = []
for block in reply:
    if block.type == "tool_use":
        output = TOOLS[block.name](**block.input)
        results.append(
            {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps(output),
                "is_error": "error" in output,
            }
        )
turns = [{"role": "user", "content": results}]

print("Turns to send:", len(turns))
for result in turns[0]["content"]:
    print(result["tool_use_id"], f"is_error={result['is_error']}")
```

```text
Turns to send: 1
toolu_01 is_error=False
toolu_02 is_error=True
```

Tous les résultats d'une réponse repartent dans un seul tour `user`. Les
répartir sur plusieurs tours apprend au modèle à ne plus demander
d'outils en parallèle. `is_error` empêche la recherche ratée de passer
pour un fait.

**Exercice 3 (O2).**

```python
import re
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.ir.model import Text


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


# Un code à la manière de DDI 3.1 : sans URN, agence, ID ni version propres
text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
old_style = re.sub(
    r'<l:Code isUniversallyUnique="true">\s*<r:URN>.*?</r:Version>', "<l:Code>", text
)
Path("old-codes.xml").write_text(old_style, encoding="utf-8")

nodes, edges = {}, []
for chunk in iter_graph("old-codes.xml"):
    for node in chunk.nodes:
        nodes[node.key] = node
    for edge in chunk.relationships:
        edges.append((edge.start, edge.type, edge.end))


def follow(start, rel_type):
    """Every node reachable from `start` by one `rel_type` edge."""
    return [end for s, t, end in edges if s == start and t == rel_type]


code_list = next(
    key
    for key, node in nodes.items()
    if node.label == "CodeList" and plain(node.properties["label"]) == "Yes or no"
)
through_codes = [
    plain(nodes[c].properties["label"])
    for code in follow(code_list, "CONTAINS")
    for c in follow(code, "HAS_CATEGORY")
]
zero_or_one = [
    plain(nodes[c].properties["label"])
    for owner in [code_list, *follow(code_list, "CONTAINS")]
    for c in follow(owner, "HAS_CATEGORY")
]
print("Through the codes:", through_codes)
print("CONTAINS zero or one time:", zero_or_one)
```

```text
Through the codes: []
CONTAINS zero or one time: ['Yes', 'No']
```

Sans ID, un code n'est pas un nœud à part entière : la catégorie dépend
donc de la liste de codes, et le parcours par les codes ne trouve rien.
Pire, un outil bâti dessus renverrait `{"options": []}`, que le modèle
lit comme « aucune réponse ». Suivre `CONTAINS` zéro ou une fois couvre
les deux formes. La copie échoue aussi au XSD de DDI 3.3, qui exige un
ID sur chaque code : elle tient lieu de fichier ancien, pas de fichier
3.3 valide.

**Exercice 4 (O4).**

```python
import json
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.ir.model import Text

variables = "".join(
    f'<var ID="v{n}" name="Q{n}"><labl>Question {n}</labl>'
    "<catgry><catValu>1</catValu><labl>Yes</labl></catgry>"
    "<catgry><catValu>2</catValu><labl>No</labl></catgry></var>"
    for n in range(1, 3001)
)
Path("big.xml").write_text(
    f"<codeBook><dataDscr>{variables}</dataDscr></codeBook>", encoding="utf-8"
)


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


nodes, answers = {}, {}
for chunk in iter_graph("big.xml"):
    for node in chunk.nodes:
        nodes[node.key] = node
    for edge in chunk.relationships:
        if edge.type == "USES_CATEGORY":
            answers.setdefault(edge.start, []).append(plain(nodes[edge.end].properties["label"]))

lines = ["The codebook has these variables. Do not invent variables that are not listed."]
for key, options in answers.items():
    lines.append(f"- {plain(nodes[key].properties['label'])}: {', '.join(options)}")
pack = "\n".join(lines)

first = next(iter(answers))
result = json.dumps(
    {"variable": plain(nodes[first].properties["label"]), "options": answers[first]}
)

print("Full pack:", len(pack), "characters, about", len(pack) // 4, "tokens per request")
print("One tool result:", len(result), "characters")
print("Tool calls for the cost of one pack:", len(pack) // len(result))
```

```text
Full pack: 73971 characters, about 18492 tokens per request
One tool result: 55 characters
Tool calls for the cost of one pack: 1344
```

Pour ce catalogue, l'outil l'emporte de loin : un dossier complet coûte
autant que plus de mille recherches, et vous le payez à chaque requête.
Pour l'unique questionnaire du module 14, un dossier reste un choix
raisonnable : environ 3 000 jetons, en une requête, sans aller-retour.
Mesurez avant de choisir, et gardez un dossier d'une ligne qui dit au
modèle ce que les outils savent trouver.

### Quiz

**Question 1 (O1) : Pourquoi la description est-elle la partie la plus importante de la définition d'un outil ?**

**B.** Le modèle choisit les outils d'après leurs descriptions. Une
description qui dit seulement ce que fait la fonction laisse le
modèle deviner quand s'en servir. D est le rôle du schéma d'entrée,
pas de la description.

**Question 2 (O2) : Votre outil ne trouve aucune question qui corresponde aux mots de l'utilisateur. Pourquoi renvoyer une erreur plutôt que {\"options\": []} ?**

**B.** Un résultat vide affirme quelque chose sur l'enquête. Une
erreur affirme quelque chose sur la recherche, et c'est ici la
vérité. C est faux : l'API ne relance pas vos outils ; le modèle peut
choisir de rappeler.

**Question 3 (O3) : Vous envoyez un tool_result dont le tool_use_id ne correspond pas à l'id de l'appel. Qu'est-ce qui ne va pas ?**

**B.** Le `tool_use_id` est ce qui relie un résultat à son appel, et
chaque bloc `tool_use` a besoin de son résultat. A est le raccourci
tentant : avec deux appels dans une même réponse, l'ordre seul
pourrait intervertir deux réponses.

**Question 4 (O3) : Après la première réponse, vous n'ajoutez que son texte à messages, puis vous envoyez le tool_result. Pourquoi la requête suivante échoue-t-elle ?**

**B.** Ajoutez tout `response.content`. Le bloc `tool_use` qu'il
contient est ce à quoi répond le `tool_result`. D semble plausible,
mais vous envoyez de toute façon `tools` à chaque requête ; la pièce
manquante est l'appel.

**Question 5 (O4) : Une équipe d'enquête pose chaque jour les cinq mêmes questions sur un petit instrument. Dossier ou outil ?**

**B.** Un petit graphe et des questions connues sont le cas idéal
d'un dossier : un seul aller-retour, rien à appeler. Un outil vaut
son aller-retour de plus quand le graphe est grand ou que les
questions sont ouvertes. C est l'erreur par laquelle a commencé le
module 14.

## [Module 16 : Projets de synthèse](module-16-capstone.md)

### Exercices

**Exercice 1 (O1, O2).**

| Étape | Commande | Ce qu'elle prouve |
| --- | --- | --- |
| Regarder | `ddigraph detect`, `ddigraph preview` | C'est un Codebook, et la taille de son graphe |
| Vérifier | `ddigraph validate --shapes`, `ddigraph load --dry-run` | Il passe le XSD et les formes, et ce qu'un chargement écrirait |

```bash
ddigraph detect tests/fixtures/lfs_codebook.xml | sed -n 1p
ddigraph preview tests/fixtures/lfs_codebook.xml 2> /dev/null | sed -n 2p
ddigraph validate tests/fixtures/lfs_codebook.xml --shapes > checks.txt 2> /dev/null || echo "Check failed: exit $?"
grep "Result\|result" checks.txt
ddigraph load tests/fixtures/lfs_codebook.xml --dataset-id m16-codebook --dry-run 2> /dev/null | tail -n 1
```

```text
Format: codebook
Nodes: 80   Relationships: 48
Result: valid
Shapes result: conforms
Ingestion complete: dataset_id=m16-codebook, nodes_written=80, relationships_written=48, stubs=0, references=41, resolved=41, unresolved=0, conflicts=0
```

Le fichier passe le XSD et les formes de ddigraph, et l'essai à blanc
ne trouve aucun conflit ni aucune référence non résolue : les 41
références trouvent toutes leur cible. Un fichier valide peut pourtant
manquer de contenu dont ses utilisateurs ont besoin : les deux exercices
suivants regardent à l'intérieur.

**Exercice 2 (O3).**

=== "Neo4j"

    Du Cypher, avec le pilote `neo4j`. Les dernières lignes purgent le jeu
    de données : l'exemple laisse votre base comme il l'a trouvée.
    Retirez-les pour garder les données.

    ```python
    import os

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.lens.neo4j import Neo4jLens

    result = ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook", replace=True)
    print("Loaded:", result.nodes_written, "nodes,", result.relationships_written, "relationships")

    VARIABLES = """
    MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    RETURN v.ddi_id AS id, v.name AS name, v.question_text IS NOT NULL AS asked,
           COUNT { (v)-[:USES_CATEGORY]->() } AS categories,
           COUNT { (v)-[:USES_CONCEPT]->() } AS concepts
    ORDER BY id
    """
    driver = GraphDatabase.driver(
        os.environ["DDIGRAPH_NEO4J_URI"],
        auth=(os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"]),
    )
    records, _, _ = driver.execute_query(VARIABLES, dataset="m16-codebook")
    for row in records:
        print(
            f"{row['id']} {row['name']}: asked={row['asked']}, categories={row['categories']}, concepts={row['concepts']}"
        )

    Neo4jLens(driver).purge("m16-codebook")  # ménage : retire le jeu de données du projet
    driver.close()
    ```

    ```text
    Loaded: 80 nodes, 48 relationships
    V1 SEX: asked=True, categories=2, concepts=1
    V2 AGE: asked=True, categories=0, concepts=1
    V3 AGEGRP: asked=False, categories=6, concepts=1
    V4 REGION: asked=True, categories=5, concepts=1
    V5 EDUC: asked=True, categories=5, concepts=1
    V6 ILOSTAT: asked=False, categories=3, concepts=1
    V7 HOURS: asked=True, categories=0, concepts=1
    ```

=== "Gremlin"

    Un parcours Gremlin. Gremlin stocke la propriété `label` sous le nom
    `ddi_label`, car certains serveurs réservent `label` pour eux-mêmes.
    Les dernières lignes suppriment les sommets que seul ce jeu de
    données détient.

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)

    result = write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook")
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    rows = (
        g.V()
        .has("Dataset", "dataset_id", "m16-codebook")
        .in_("IN_DATASET")
        .hasLabel("Variable")
        .order()
        .by("ddi_id")
        .project("id", "name", "asked", "categories", "concepts")
        .by("ddi_id")
        .by("name")
        .by(__.properties("question_text").count())
        .by(__.out("USES_CATEGORY").count())
        .by(__.out("USES_CONCEPT").count())
        .to_list()
    )
    for row in rows:
        print(
            f"{row['id']} {row['name']}: asked={row['asked'] > 0}, categories={row['categories']}, concepts={row['concepts']}"
        )

    # Ménage : supprime les sommets que seul ce jeu de données détient, puis son sommet Dataset
    dataset = g.V().has("Dataset", "dataset_id", "m16-codebook")
    dataset.in_("IN_DATASET").where(__.out("IN_DATASET").count().is_(1)).drop().iterate()
    g.V().has("Dataset", "dataset_id", "m16-codebook").drop().iterate()
    connection.close()
    ```

    ```text
    Loaded: 80 nodes, 48 relationships
    V1 SEX: asked=True, categories=2, concepts=1
    V2 AGE: asked=True, categories=0, concepts=1
    V3 AGEGRP: asked=False, categories=6, concepts=1
    V4 REGION: asked=True, categories=5, concepts=1
    V5 EDUC: asked=True, categories=5, concepts=1
    V6 ILOSTAT: asked=False, categories=3, concepts=1
    V7 HOURS: asked=True, categories=0, concepts=1
    ```

=== "DuckDB"

    Du SQL sur les tables de la lentille SQL, dans une base DuckDB en
    mémoire.

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    connection = duckdb.connect()  # une base en mémoire
    lens = SQLLens(connection)
    result = lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook"),
        dataset_id="m16-codebook",
    )
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    VARIABLES = """
    SELECT ddi_id.string_value AS id, name.string_value AS name, asked.key IS NOT NULL AS asked,
           (SELECT count(*) FROM ddigraph_relationships AS r
            WHERE r.start_key = m.key AND r.type = 'USES_CATEGORY') AS categories,
           (SELECT count(*) FROM ddigraph_relationships AS r
            WHERE r.start_key = m.key AND r.type = 'USES_CONCEPT') AS concepts
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor AND l.type_label = 'Variable'
    LEFT JOIN ddigraph_properties AS ddi_id ON ddi_id.key = m.key AND ddi_id.name = 'ddi_id'
    LEFT JOIN ddigraph_properties AS name ON name.key = m.key AND name.name = 'name'
    LEFT JOIN ddigraph_properties AS asked ON asked.key = m.key AND asked.name = 'question_text'
    WHERE m.dataset = ?
    ORDER BY id
    """
    for id_, name, asked, categories, concepts in connection.execute(
        VARIABLES, ["m16-codebook"]
    ).fetchall():
        print(f"{id_} {name}: asked={asked}, categories={categories}, concepts={concepts}")
    ```

    ```text
    Loaded: 80 nodes, 48 relationships
    V1 SEX: asked=True, categories=2, concepts=1
    V2 AGE: asked=True, categories=0, concepts=1
    V3 AGEGRP: asked=False, categories=6, concepts=1
    V4 REGION: asked=True, categories=5, concepts=1
    V5 EDUC: asked=True, categories=5, concepts=1
    V6 ILOSTAT: asked=False, categories=3, concepts=1
    V7 HOURS: asked=True, categories=0, concepts=1
    ```

=== "Oxigraph"

    Du SPARQL sur le graphe de la lentille RDF, dans un dépôt Oxigraph en
    mémoire.

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()  # un dépôt en mémoire
    result = lens.write(
        ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook"),
        dataset_id="m16-codebook",
    )
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    VARIABLES = """
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
    SELECT ?id ?name ?asked (COUNT(DISTINCT ?category) AS ?categories) (COUNT(DISTINCT ?concept) AS ?concepts)
    WHERE {
      ?membership a ddigraph:Membership ; ddigraph:dataset "m16-codebook" ; ddigraph:member ?v .
      ?v a ddigraph:Variable ; ddigraph:ddiId ?id ; ddigraph:name ?name .
      BIND(EXISTS { ?v disco:questionText ?text } AS ?asked)
      OPTIONAL { ?v ddigraph:usesCategory ?category }
      OPTIONAL { ?v ddigraph:usesConcept ?concept }
    }
    GROUP BY ?id ?name ?asked
    ORDER BY ?id
    """
    for row in lens.store.query(VARIABLES):
        asked = row["asked"].value == "true"
        print(
            f"{row['id'].value} {row['name'].value}: asked={asked}, categories={row['categories'].value}, concepts={row['concepts'].value}"
        )
    ```

    ```text
    Loaded: 80 nodes, 48 relationships
    V1 SEX: asked=True, categories=2, concepts=1
    V2 AGE: asked=True, categories=0, concepts=1
    V3 AGEGRP: asked=False, categories=6, concepts=1
    V4 REGION: asked=True, categories=5, concepts=1
    V5 EDUC: asked=True, categories=5, concepts=1
    V6 ILOSTAT: asked=False, categories=3, concepts=1
    V7 HOURS: asked=True, categories=0, concepts=1
    ```

Quatre langages de requête, une seule réponse : chaque système contient
le même graphe. La requête lit les variables par leur appartenance à
`m16-codebook` : les données d'autres jeux de données n'y entrent jamais.

**Exercice 3 (O5).**

```python
import ddigraph
from ddigraph import iter_graph
from ddigraph.validation import validate

path = "tests/fixtures/lfs_codebook.xml"
xsd = validate(path)
load = ddigraph.load(path, dataset_id="m16-codebook", dry_run=True)

variables, edges = {}, []
for chunk in iter_graph(path):
    for node in chunk.nodes:
        if node.label == "Variable":
            variables[node.key] = node
    for edge in chunk.relationships:
        edges.append((edge.start, edge.type))


def count(key, rel_type):
    """How many `rel_type` edges start at the node `key`."""
    return edges.count((key, rel_type))


def names(test):
    """The name of each variable that passes a test, or 'none'."""
    found = [str(node.properties["name"]) for key, node in variables.items() if test(key)]
    return ", ".join(found) or "none"


report = [
    "# Quality report: lfs_codebook.xml",
    "",
    f"- XSD: {'valid' if xsd.valid else 'invalid'}, {len(xsd.issues)} issue(s)",
    f"- Graph: {load.nodes_written} nodes, {load.relationships_written} relationships",
    f"- References: {load.references}, resolved {load.resolved}, unresolved {dict(load.unresolved)}",
    f"- Conflicts: {len(load.conflicts)}",
    f"- Variables: {len(variables)}",
    f"- Variables with no question: {names(lambda key: 'question_text' not in variables[key].properties)}",
    f"- Variables with no categories: {names(lambda key: count(key, 'USES_CATEGORY') == 0)}",
    f"- Variables with no concept: {names(lambda key: count(key, 'USES_CONCEPT') == 0)}",
    f"- Coded variables with fewer than 2 categories: {names(lambda key: count(key, 'USES_CATEGORY') == 1)}",
]
print("\n".join(report))
```

```text
# Quality report: lfs_codebook.xml

- XSD: valid, 0 issue(s)
- Graph: 80 nodes, 48 relationships
- References: 41, resolved 41, unresolved {}
- Conflicts: 0
- Variables: 7
- Variables with no question: Text(value='AGEGRP', lang=None), Text(value='ILOSTAT', lang=None)
- Variables with no categories: Text(value='AGE', lang=None), Text(value='HOURS', lang=None)
- Variables with no concept: none
- Coded variables with fewer than 2 categories: none
```

Un essai à blanc n'a besoin d'aucune base : le rapport s'exécute
partout. Chaque ligne est un fait sur lequel la personne responsable
peut agir. `AGEGRP` et `ILOSTAT` n'ont pas de question parce qu'elles
sont dérivées : le codebook dit comment, dans le `<derivation>` de
chaque variable. ddigraph ne lit pas ce texte dans le graphe : la
personne responsable le vérifie donc dans le fichier. `AGE` et `HOURS`
n'ont pas de catégories parce que ce sont des nombres, des âges et des
heures. Le rapport pose la question, il ne tranche pas.

La dernière ligne protège les listes de codes. Une variable codée qui
n'a qu'une catégorie n'apprend rien à l'utilisateur des données, car
chaque personne recevrait le même code. Une variable qui n'en a aucune
peut être un nombre, comme ici, ou avoir perdu sa liste de codes.

**Exercice 4 (O1, O2).**

| Étape | Commande | Ce qu'elle prouve |
| --- | --- | --- |
| Construire | un court script Python | La variable est un fragment avec quatre références |
| Regarder | `ddigraph preview` | L'enquête a maintenant 8 variables, avec leurs relations |
| Vérifier | `ddigraph validate`, `ddigraph load --dry-run --resolve fail` | Elle passe le XSD, et chaque référence aboutit à un nœud |

```bash
python - <<'PY'
from pathlib import Path

# La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
<r:URN>urn:ddi:example.nso:var-work:1</r:URN>
<r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
<l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
<r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
<r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
<r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
<r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
<l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
<r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
</l:Variable></Fragment>"""
text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
Path("survey-plus.xml").write_text(text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8")
PY
ddigraph preview survey-plus.xml 2> /dev/null | grep "Variable"
ddigraph validate survey-plus.xml > xsd.txt 2> /dev/null || echo "XSD check: exit $?"
grep "^Result" xsd.txt
ddigraph load survey-plus.xml --dataset-id m16-survey --dry-run --resolve fail 2> /dev/null | tail -n 1
```

```text
  Variable           8
  (Variable)-[:REFERENCES_QUESTION]->(QuestionItem)  10
  (Variable)-[:IN_UNIVERSE]->(Universe)  8
  (Variable)-[:USES_CONCEPT]->(Concept)  8
  (Variable)-[:USES_CODELIST]->(CodeList)  6
Result: valid
Ingestion complete: dataset_id=m16-survey, nodes_written=88, relationships_written=112, stubs=0, references=89, resolved=89, unresolved=0, conflicts=0
```

Chaque référence nomme sa cible par son URN et par `TypeOfObject`. DDI
3.3 exige `TypeOfObject`, et ddigraph en a besoin pour voir une
référence : sans lui, la relation manque sans un mot. Les éléments de
la variable viennent aussi dans l'ordre que fixe le XSD : nom, libellé,
univers, concept, question, puis représentation. Le fichier reste
valide, et `--resolve fail` passe : les 89 références trouvent toutes
leur cible.

**Exercice 5 (O3).**

=== "Neo4j"

    Du Cypher, avec le pilote `neo4j`. Les dernières lignes purgent le jeu
    de données : l'exemple laisse votre base comme il l'a trouvée.
    Retirez-les pour garder les données.

    ```python
    import os
    from pathlib import Path

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.lens.neo4j import Neo4jLens

    # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
    VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
    <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
    <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
    <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
    <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
    <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
    <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
    <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
    <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
    <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
    </l:Variable></Fragment>"""
    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    Path("survey-plus.xml").write_text(
        text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
    )

    result = ddigraph.load("survey-plus.xml", dataset_id="m16-survey", replace=True)
    print("Loaded:", result.nodes_written, "nodes,", result.relationships_written, "relationships")

    TRACE = """
    MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    MATCH (v)-[:USES_CODELIST]->(cl:CodeList)-[:CONTAINS*0..1]->(code)-[:HAS_CATEGORY]->(cat:Category)
    WITH v, cl, cat ORDER BY code.value
    WITH v, cl, collect(cat.label) AS answers
    MATCH (v)-[:REFERENCES_QUESTION]->(q:QuestionItem)
    WITH v, cl, answers, q ORDER BY q.name
    RETURN v.name AS variable, collect(q.name) AS questions, cl.label AS code_list, answers
    ORDER BY variable
    """
    driver = GraphDatabase.driver(
        os.environ["DDIGRAPH_NEO4J_URI"],
        auth=(os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"]),
    )
    records, _, _ = driver.execute_query(TRACE, dataset="m16-survey")
    for row in records:
        print(
            f"{row['variable']}: {', '.join(row['questions'])} -> {row['code_list']} -> {', '.join(row['answers'])}"
        )

    Neo4jLens(driver).purge("m16-survey")  # ménage : retire le jeu de données du projet
    driver.close()
    ```

    ```text
    Loaded: 88 nodes, 112 relationships
    AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
    EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
    REGION: REGION -> Region -> Capital region, North, South, East, West
    SEX: SEX -> Sex -> Male, Female
    WORK: WORK -> Yes or no -> Yes, No
    ```

=== "Gremlin"

    Un parcours Gremlin. Gremlin stocke la propriété `label` sous le nom
    `ddi_label`, car certains serveurs réservent `label` pour eux-mêmes.
    Les dernières lignes suppriment les sommets que seul ce jeu de
    données détient.

    ```python
    from pathlib import Path

    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __

    from ddigraph.backends.gremlin import write_gremlin

    # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
    VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
    <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
    <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
    <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
    <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
    <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
    <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
    <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
    <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
    <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
    </l:Variable></Fragment>"""
    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    Path("survey-plus.xml").write_text(
        text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
    )

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)

    result = write_gremlin(g, "survey-plus.xml", dataset_id="m16-survey")
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    rows = (
        g.V()
        .has("Dataset", "dataset_id", "m16-survey")
        .in_("IN_DATASET")
        .hasLabel("Variable")
        .where(__.out("USES_CODELIST"))
        .order()
        .by("name")
        .project("variable", "questions", "code_list", "answers")
        .by("name")
        .by(__.out("REFERENCES_QUESTION").values("name").order().fold())
        .by(__.out("USES_CODELIST").values("ddi_label"))
        .by(
            __.out("USES_CODELIST")
            .union(__.identity(), __.out("CONTAINS"))
            .order()
            .by(__.coalesce(__.values("value"), __.constant("")))
            .out("HAS_CATEGORY")
            .values("ddi_label")
            .fold()
        )
        .to_list()
    )
    for row in rows:
        print(
            f"{row['variable']}: {', '.join(row['questions'])} -> {row['code_list']} -> {', '.join(row['answers'])}"
        )

    # Ménage : supprime les sommets que seul ce jeu de données détient, puis son sommet Dataset
    dataset = g.V().has("Dataset", "dataset_id", "m16-survey")
    dataset.in_("IN_DATASET").where(__.out("IN_DATASET").count().is_(1)).drop().iterate()
    g.V().has("Dataset", "dataset_id", "m16-survey").drop().iterate()
    connection.close()
    ```

    ```text
    Loaded: 88 nodes, 112 relationships
    AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
    EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
    REGION: REGION -> Region -> Capital region, North, South, East, West
    SEX: SEX -> Sex -> Male, Female
    WORK: WORK -> Yes or no -> Yes, No
    ```

=== "DuckDB"

    Du SQL sur les tables de la lentille SQL, dans une base DuckDB en
    mémoire.

    ```python
    from pathlib import Path

    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
    VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
    <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
    <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
    <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
    <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
    <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
    <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
    <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
    <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
    <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
    </l:Variable></Fragment>"""
    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    Path("survey-plus.xml").write_text(
        text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
    )

    connection = duckdb.connect()  # une base en mémoire
    lens = SQLLens(connection)
    result = lens.write(ir.parse("survey-plus.xml", dataset_id="m16-survey"), dataset_id="m16-survey")
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    TRACE = """
    SELECT vn.string_value AS variable,
           (SELECT string_agg(qn.string_value, ', ' ORDER BY qn.string_value)
            FROM ddigraph_relationships AS rq
            JOIN ddigraph_properties AS qn ON qn.key = rq.end_key AND qn.name = 'name'
            WHERE rq.start_key = m.key AND rq.type = 'REFERENCES_QUESTION') AS questions,
           cl.string_value AS code_list,
           string_agg(cat.string_value, ', ' ORDER BY cv.string_value) AS answers
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor AND l.type_label = 'Variable'
    JOIN ddigraph_properties AS vn ON vn.key = m.key AND vn.name = 'name'
    JOIN ddigraph_relationships AS rl ON rl.start_key = m.key AND rl.type = 'USES_CODELIST'
    JOIN ddigraph_properties AS cl ON cl.key = rl.end_key AND cl.name = 'label'
    JOIN ddigraph_relationships AS hc ON hc.type = 'HAS_CATEGORY' AND (
        hc.start_key = rl.end_key
        OR hc.start_key IN (SELECT end_key FROM ddigraph_relationships
                            WHERE start_key = rl.end_key AND type = 'CONTAINS'))
    LEFT JOIN ddigraph_properties AS cv ON cv.key = hc.start_key AND cv.name = 'value'
    JOIN ddigraph_properties AS cat ON cat.key = hc.end_key AND cat.name = 'label'
    WHERE m.dataset = ?
    GROUP BY m.key, vn.string_value, cl.string_value
    ORDER BY variable
    """
    for variable, questions, code_list, answers in connection.execute(TRACE, ["m16-survey"]).fetchall():
        print(f"{variable}: {questions} -> {code_list} -> {answers}")
    ```

    ```text
    Loaded: 88 nodes, 112 relationships
    AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
    EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
    REGION: REGION -> Region -> Capital region, North, South, East, West
    SEX: SEX -> Sex -> Male, Female
    WORK: WORK -> Yes or no -> Yes, No
    ```

=== "Oxigraph"

    Du SPARQL sur le graphe de la lentille RDF, dans un dépôt Oxigraph en
    mémoire. La requête renvoie une ligne par question et par réponse ;
    Python les regroupe.

    ```python
    from pathlib import Path

    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
    VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
    <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
    <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
    <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
    <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
    <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
    <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
    <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
    <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
    <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
    </l:Variable></Fragment>"""
    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    Path("survey-plus.xml").write_text(
        text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
    )

    lens = OxigraphLens()  # un dépôt en mémoire
    result = lens.write(ir.parse("survey-plus.xml", dataset_id="m16-survey"), dataset_id="m16-survey")
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    TRACE = """
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?variable ?question ?codeList ?answer
    WHERE {
      ?membership a ddigraph:Membership ; ddigraph:dataset "m16-survey" ; ddigraph:member ?v .
      ?v a ddigraph:Variable ; ddigraph:name ?variable ;
         ddigraph:referencesQuestion/ddigraph:name ?question ;
         ddigraph:usesCodelist ?list .
      ?list skos:prefLabel ?codeList ;
            ddigraph:contains? ?code .
      ?code ddigraph:hasCategory/skos:prefLabel ?answer .
      OPTIONAL { ?code ddigraph:value ?value }
    }
    ORDER BY ?variable ?question ?value
    """
    trace = {}
    for row in lens.store.query(TRACE):
        entry = trace.setdefault(row["variable"].value, ([], row["codeList"].value, []))
        questions, _code_list, answers = entry
        for found, value in ((questions, row["question"].value), (answers, row["answer"].value)):
            if value not in found:
                found.append(value)
    for variable, (questions, code_list, answers) in sorted(trace.items()):
        print(f"{variable}: {', '.join(questions)} -> {code_list} -> {', '.join(answers)}")
    ```

    ```text
    Loaded: 88 nodes, 112 relationships
    AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
    EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
    ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
    REGION: REGION -> Region -> Capital region, North, South, East, West
    SEX: SEX -> Sex -> Male, Female
    WORK: WORK -> Yes or no -> Yes, No
    ```

Chaque onglet suit les mêmes relations : `REFERENCES_QUESTION` vers les
questions, puis `USES_CODELIST`, `CONTAINS` zéro ou une fois et
`HAS_CATEGORY` vers les réponses. Cypher écrit l'étape facultative
`[:CONTAINS*0..1]`, Gremlin une `union` avec `identity()`, SQL un `OR`,
et SPARQL le chemin `ddigraph:contains?`. Un dépôt ne garde aucun ordre
propre : chaque onglet trie donc les réponses selon la `value` de leur
code.

Le parcours répond à la question que les utilisateurs posent le plus
souvent sur cette enquête : d'où vient `ILOSTAT` ? De trois questions,
`AVAIL`, `LOOK` et `WORK`, dont les réponses sont `Yes` ou `No`. La
nouvelle variable `WORK` partage leur liste de codes.

**Exercice 6 (O4).**

L'export et sa vérification, en ligne de commande :

```bash
python - <<'PY'
from pathlib import Path

# La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
<r:URN>urn:ddi:example.nso:var-work:1</r:URN>
<r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
<l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
<r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
<r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
<r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
<r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
<l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
<r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
</l:Variable></Fragment>"""
text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
Path("survey-plus.xml").write_text(text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8")
PY
ddigraph export survey-plus.xml --format turtle -o survey.ttl --dataset-id m16-survey 2> /dev/null | tail -n 1
ddigraph validate survey.ttl --flavor lifecycle 2> /dev/null | tail -n 2
```

```text
Triples: 2150
Shapes: lifecycle (2150 triples)
Shapes result: conforms
```

La requête sur des termes publiés, en Python avec `rdflib` :

```python
from pathlib import Path

from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

# La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
<r:URN>urn:ddi:example.nso:var-work:1</r:URN>
<r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
<l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
<r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
<r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
<r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
<r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
<l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
<r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
</l:Variable></Fragment>"""
text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
Path("survey-plus.xml").write_text(
    text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
)

graph = build_graph(iter_graph("survey-plus.xml", dataset_id="m16-survey"))
query = """
PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?variable ?list (COUNT(?answer) AS ?answers) WHERE {
  ?v a disco:Variable ; rdfs:label ?variable ; disco:responseDomain ?scheme .
  ?scheme a skos:ConceptScheme ; skos:prefLabel ?list .
  ?concept skos:inScheme ?scheme ; skos:prefLabel ?answer .
}
GROUP BY ?variable ?list
ORDER BY ?variable
"""
short = []
for row in graph.query(query):
    print(f"{row.variable}: {row.list}, {row.answers} answers")
    if int(row.answers) < 2:
        short.append(str(row.list))
print("Code lists with fewer than 2 answers:", ", ".join(short) or "none")
```

```text
Age group: Age group, 6 answers
Highest level of education: Highest level of education, 5 answers
Labour force status (ILO): Labour force status (ILO), 3 answers
Region of residence: Region, 5 answers
Sex of the person: Sex, 2 answers
Worked last week: Yes or no, 2 answers
Code lists with fewer than 2 answers: none
```

SHACL vérifie que le graphe a la forme que ddigraph promet. La requête
montre que l'outil d'un inconnu peut le lire : `disco:responseDomain`
relie la variable à sa liste de codes, un `skos:ConceptScheme`, et
chaque réponse est un `skos:Concept` de ce schéma. La dernière ligne
est la vérification d'une liste de codes complète, faite sur des termes
publiés : aucune liste de codes n'a moins de deux réponses. Une liste
de codes à une seule réponse ne permet pas de distinguer les personnes.

**Exercice 7 (O1, O2).**

| Étape | Commande | Ce qu'elle prouve |
| --- | --- | --- |
| Vérifier | `ddigraph validate --shapes` | Il passe le XSD et les formes de CDI |
| Regarder | `ddigraph preview` | La taille du graphe, et combien de liens de concepts porte chaque correspondance |
| Essai à blanc | `ddigraph load --dry-run --resolve fail` | Les 130 références trouvent toutes leur cible |

```bash
ddigraph validate tests/fixtures/lfs_correspondence.xml --shapes > checks.txt 2> /dev/null || echo "Check failed: exit $?"
grep "Result\|result" checks.txt
ddigraph preview tests/fixtures/lfs_correspondence.xml 2> /dev/null | grep "^Nodes\|HAS_CONCEPT_MAP"
ddigraph load tests/fixtures/lfs_correspondence.xml --dataset-id m16-cdi --dry-run --resolve fail 2> /dev/null | tail -n 1
```

```text
Result: valid
Shapes result: conforms
Nodes: 85   Relationships: 130
  (CDICorrespondenceTable)-[:HAS_CONCEPT_MAP]->(CDIConceptMap)  9
  (CDIConceptSystemCorrespondence)-[:HAS_CONCEPT_MAP]->(CDIConceptMap)  6
Ingestion complete: dataset_id=m16-cdi, nodes_written=85, relationships_written=130, stubs=0, references=130, resolved=130, unresolved=0, conflicts=0
```

Le fichier passe les deux vérifications, et chaque référence est
résolue. L'aperçu montre les deux sortes de correspondance : une table
de correspondance avec 9 liens de concepts, pour la CITE, et une
correspondance de systèmes de concepts avec 6, pour les groupes d'âge.

**Exercice 8 (O3).**

=== "Neo4j"

    Du Cypher, avec le pilote `neo4j`. Les dernières lignes purgent le jeu
    de données : l'exemple laisse votre base comme il l'a trouvée.
    Retirez-les pour garder les données.

    ```python
    import os

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.lens.neo4j import Neo4jLens

    result = ddigraph.load("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi", replace=True)
    print("Loaded:", result.nodes_written, "nodes,", result.relationships_written, "relationships")

    PAIRS = """
    MATCH (c)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    WHERE c:CDICorrespondenceTable OR c:CDIConceptSystemCorrespondence
    MATCH (c)-[:HAS_CONCEPT_MAP]->(map:CDIConceptMap)
    MATCH (map)-[:HAS_SOURCE]->(source)
    MATCH (map)-[:HAS_TARGET]->(target)
    RETURN coalesce(c.label, c.ddi_id) AS correspondence, source.label AS source, target.label AS target
    ORDER BY correspondence, source, target
    """
    driver = GraphDatabase.driver(
        os.environ["DDIGRAPH_NEO4J_URI"],
        auth=(os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"]),
    )
    records, _, _ = driver.execute_query(PAIRS, dataset="m16-cdi")
    for row in records:
        print(f"{row['correspondence']}: {row['source']} -> {row['target']}")

    Neo4jLens(driver).purge("m16-cdi")  # ménage : retire le jeu de données du projet
    driver.close()
    ```

    ```text
    Loaded: 85 nodes, 130 relationships
    LFS age groups to broad age groups: 15-24 -> 15-24
    LFS age groups to broad age groups: 25-34 -> 25-54
    LFS age groups to broad age groups: 35-44 -> 25-54
    LFS age groups to broad age groups: 45-54 -> 25-54
    LFS age groups to broad age groups: 55-64 -> 55-64
    LFS age groups to broad age groups: 65 and over -> 65 and over
    isced1997-2011: 0 Pre-primary -> 0 Early childhood education
    isced1997-2011: 1 Primary -> 1 Primary
    isced1997-2011: 2 Lower secondary -> 2 Lower secondary
    isced1997-2011: 3 Upper secondary -> 3 Upper secondary
    isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
    isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
    isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
    ```

=== "Gremlin"

    Un parcours Gremlin. Gremlin stocke la propriété `label` sous le nom
    `ddi_label`, car certains serveurs réservent `label` pour eux-mêmes.
    Les dernières lignes suppriment les sommets que seul ce jeu de
    données détient.

    ```python
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal
    from gremlin_python.process.graph_traversal import __

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
    g = traversal().with_(connection)

    result = write_gremlin(g, "tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi")
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    rows = (
        g.V()
        .has("Dataset", "dataset_id", "m16-cdi")
        .in_("IN_DATASET")
        .hasLabel("CDICorrespondenceTable", "CDIConceptSystemCorrespondence")
        .as_("c")
        .out("HAS_CONCEPT_MAP")
        .project("correspondence", "source", "target")
        .by(__.select("c").coalesce(__.values("ddi_label"), __.values("ddi_id")))
        .by(__.out("HAS_SOURCE").values("ddi_label"))
        .by(__.out("HAS_TARGET").values("ddi_label"))
        .to_list()
    )
    for row in sorted(rows, key=lambda row: (row["correspondence"], row["source"], row["target"])):
        print(f"{row['correspondence']}: {row['source']} -> {row['target']}")

    # Ménage : supprime les sommets que seul ce jeu de données détient, puis son sommet Dataset
    dataset = g.V().has("Dataset", "dataset_id", "m16-cdi")
    dataset.in_("IN_DATASET").where(__.out("IN_DATASET").count().is_(1)).drop().iterate()
    g.V().has("Dataset", "dataset_id", "m16-cdi").drop().iterate()
    connection.close()
    ```

    ```text
    Loaded: 85 nodes, 130 relationships
    LFS age groups to broad age groups: 15-24 -> 15-24
    LFS age groups to broad age groups: 25-34 -> 25-54
    LFS age groups to broad age groups: 35-44 -> 25-54
    LFS age groups to broad age groups: 45-54 -> 25-54
    LFS age groups to broad age groups: 55-64 -> 55-64
    LFS age groups to broad age groups: 65 and over -> 65 and over
    isced1997-2011: 0 Pre-primary -> 0 Early childhood education
    isced1997-2011: 1 Primary -> 1 Primary
    isced1997-2011: 2 Lower secondary -> 2 Lower secondary
    isced1997-2011: 3 Upper secondary -> 3 Upper secondary
    isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
    isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
    isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
    ```

=== "DuckDB"

    Du SQL sur les tables de la lentille SQL, dans une base DuckDB en
    mémoire.

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    connection = duckdb.connect()  # une base en mémoire
    lens = SQLLens(connection)
    result = lens.write(
        ir.parse("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi"), dataset_id="m16-cdi"
    )
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    PAIRS = """
    SELECT coalesce(cl.string_value, ci.string_value) AS correspondence,
           sl.string_value AS source, tl.string_value AS target
    FROM ddigraph_memberships AS m
    JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
         AND l.type_label IN ('CDICorrespondenceTable', 'CDIConceptSystemCorrespondence')
    LEFT JOIN ddigraph_properties AS cl ON cl.key = m.key AND cl.name = 'label'
    LEFT JOIN ddigraph_properties AS ci ON ci.key = m.key AND ci.name = 'ddi_id'
    JOIN ddigraph_relationships AS hm ON hm.start_key = m.key AND hm.type = 'HAS_CONCEPT_MAP'
    JOIN ddigraph_relationships AS hs ON hs.start_key = hm.end_key AND hs.type = 'HAS_SOURCE'
    JOIN ddigraph_relationships AS ht ON ht.start_key = hm.end_key AND ht.type = 'HAS_TARGET'
    JOIN ddigraph_properties AS sl ON sl.key = hs.end_key AND sl.name = 'label'
    JOIN ddigraph_properties AS tl ON tl.key = ht.end_key AND tl.name = 'label'
    WHERE m.dataset = ?
    ORDER BY correspondence, source, target
    """
    for correspondence, source, target in connection.execute(PAIRS, ["m16-cdi"]).fetchall():
        print(f"{correspondence}: {source} -> {target}")
    ```

    ```text
    Loaded: 85 nodes, 130 relationships
    LFS age groups to broad age groups: 15-24 -> 15-24
    LFS age groups to broad age groups: 25-34 -> 25-54
    LFS age groups to broad age groups: 35-44 -> 25-54
    LFS age groups to broad age groups: 45-54 -> 25-54
    LFS age groups to broad age groups: 55-64 -> 55-64
    LFS age groups to broad age groups: 65 and over -> 65 and over
    isced1997-2011: 0 Pre-primary -> 0 Early childhood education
    isced1997-2011: 1 Primary -> 1 Primary
    isced1997-2011: 2 Lower secondary -> 2 Lower secondary
    isced1997-2011: 3 Upper secondary -> 3 Upper secondary
    isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
    isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
    isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
    ```

=== "Oxigraph"

    Du SPARQL sur le graphe de la lentille RDF, dans un dépôt Oxigraph en
    mémoire.

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()  # un dépôt en mémoire
    result = lens.write(
        ir.parse("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi"), dataset_id="m16-cdi"
    )
    print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

    PAIRS = """
    PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?correspondence ?source ?target
    WHERE {
      ?membership a ddigraph:Membership ; ddigraph:dataset "m16-cdi" ; ddigraph:member ?c .
      { ?c a ddigraph:CDICorrespondenceTable } UNION { ?c a ddigraph:CDIConceptSystemCorrespondence }
      ?c ddigraph:ddiId ?id ; ddigraph:hasConceptMap ?map .
      OPTIONAL { ?c rdfs:label ?label }
      ?map ddigraph:hasSource/skos:prefLabel ?source ; ddigraph:hasTarget/skos:prefLabel ?target .
      BIND(STR(COALESCE(?label, ?id)) AS ?correspondence)
    }
    ORDER BY ?correspondence ?source ?target
    """
    for row in lens.store.query(PAIRS):
        print(f"{row['correspondence'].value}: {row['source'].value} -> {row['target'].value}")
    ```

    ```text
    Loaded: 85 nodes, 130 relationships
    LFS age groups to broad age groups: 15-24 -> 15-24
    LFS age groups to broad age groups: 25-34 -> 25-54
    LFS age groups to broad age groups: 35-44 -> 25-54
    LFS age groups to broad age groups: 45-54 -> 25-54
    LFS age groups to broad age groups: 55-64 -> 55-64
    LFS age groups to broad age groups: 65 and over -> 65 and over
    isced1997-2011: 0 Pre-primary -> 0 Early childhood education
    isced1997-2011: 1 Primary -> 1 Primary
    isced1997-2011: 2 Lower secondary -> 2 Lower secondary
    isced1997-2011: 3 Upper secondary -> 3 Upper secondary
    isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
    isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
    isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
    isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
    ```

DDI-CDI a deux sortes de correspondance, une table de correspondance et
une correspondance de systèmes de concepts. Les deux portent leurs liens
de concepts par `HAS_CONCEPT_MAP` : une seule requête couvre donc les
deux. Les liens d'âge relient des concepts, et les liens de la CITE
relient les catégories que désignent les niveaux : la requête ne nomme
donc pas le type des extrémités. La table de correspondance n'a pas de
libellé : la requête se rabat sur son ID.

Les paires montrent les deux formes que peut prendre un changement.
Trois groupes d'âge fusionnent en `25-54`, et le niveau `5A` se divise
en Bachelor's et Master's. Un utilisateur qui compare des données en
CITE 1997 et en CITE 2011 doit connaître cette division : un ancien
niveau ne peut pas être ramené à un seul nouveau niveau.

**Exercice 9 (O4, O5).**

L'export et sa vérification :

```bash
ddigraph export tests/fixtures/lfs_correspondence.xml --format turtle -o cdi.ttl --dataset-id m16-cdi 2> /dev/null | tail -n 1
ddigraph validate cdi.ttl --flavor cdi 2> /dev/null | tail -n 2
```

```text
Triples: 2215
Shapes: cdi (2215 triples)
Shapes result: conforms
```

Les requêtes XKOS :

```python
from ddigraph import iter_graph
from ddigraph.rdf.writer import build_graph

graph = build_graph(iter_graph("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi"))

# Termes XKOS et SKOS seulement : tout outil qui lit XKOS peut les exécuter
PAIRS = """
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
SELECT (COUNT(DISTINCT ?correspondence) AS ?correspondences) (COUNT(?map) AS ?pairs) WHERE {
  ?correspondence a xkos:Correspondence ; xkos:madeOf ?map .
  ?map xkos:sourceConcept/skos:prefLabel ?source ; xkos:targetConcept/skos:prefLabel ?target .
}
"""
INCOMPLETE = """
PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
SELECT (COUNT(?map) AS ?missing) WHERE {
  ?map a xkos:ConceptAssociation .
  FILTER NOT EXISTS { ?map xkos:sourceConcept ?source ; xkos:targetConcept ?target }
}
"""
for row in graph.query(PAIRS):
    print(f"Correspondences: {row.correspondences}, concept pairs: {row.pairs}")
for row in graph.query(INCOMPLETE):
    print(f"Concept maps missing an end: {row.missing}")
```

```text
Correspondences: 2, concept pairs: 15
Concept maps missing an end: 0
```

Un rapport tiré de ces résultats :

1. Le fichier passe le XSD et les formes de CDI, et les 130 références
   sont résolues.
2. L'export XKOS passe les formes de CDI, et contient 2
   correspondances avec 15 paires de concepts.
3. Aucun lien de concepts ne manque de source ou de cible : chaque
   ancien groupe d'âge et chaque niveau de la CITE 1997 peut être suivi
   jusqu'à son nouveau groupe ou niveau. Le niveau `5A` correspond à
   deux niveaux, ce que les utilisateurs doivent savoir.

### Quiz

**Question 1 (O1) : Pourquoi le plan place-t-il les vérifications avant le chargement ?**

**B.** Un essai à blanc et une validation ne changent rien. Un
chargement écrit, et avec `--replace` il purge d'abord l'ancien jeu
de données. A est tentante, mais fausse : `ddigraph load` ne vérifie
le XSD que si vous passez `--validate`, comme l'explique le
[module 6](module-06-validation.md). C'est pourquoi le rapport doit
dire si le fichier est valide.

**Question 2 (O2) : Le fichier d'un partenaire échoue au XSD, et pourtant ddigraph le charge. Que doit faire le rapport ?**

**C.** La validité et le contenu sont deux faits distincts, et un
lecteur a besoin des deux. A cache un vrai problème. B jette un
graphe utilisable : un fichier peut échouer au XSD à cause de son
style, par exemple des ID écrits en attributs, sans qu'aucune donnée
ne manque.

**Question 3 (O3) : Votre parcours Gremlin n'affiche aucun libellé, alors que la requête Neo4j le fait. Quelle est la cause probable ?**

**B.** Certains serveurs Gremlin réservent `label` au libellé propre
du sommet : ddigraph écrit donc le libellé DDI sous `ddi_label`. A
et D ne donneraient aucune ligne, pas des lignes aux libellés vides.

**Question 4 (O4) : Pourquoi interroger l'export avec des termes DISCO, SKOS et XKOS, et pas seulement ceux de ddigraph ?**

**B.** L'export porte les deux : la classe ou la propriété publiée
pour n'importe quel outil, et celle de ddigraph pour que ddigraph
puisse la relire. A est faux : les termes `ddigraph:` y sont aussi.
Une requête sur les termes publiés est celle qu'écrirait un
partenaire.

**Question 5 (O5) : Un collègue dit que votre rapport devrait simplement dire « le fichier est correct ». Qu'est-ce qui ne va pas ?**

**B.** Un bon rapport énonce des faits avec leur source : le
résultat XSD, les comptes, les conflits, et les éléments à qui il
manque quelque chose. Le lecteur peut alors s'y fier, ou le
vérifier. C porte sur le ton ; le vrai problème est qu'il n'y a rien
à vérifier.

## [Module 17 : Neo4j en profondeur](module-17-neo4j-in-depth.md)

### Exercices

**Exercice 1 (O1, O2).**

```python
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m17-codebook", replace=True)
survey = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
survey = survey.replace("example.nso", "m17.example.nso")
Path("m17-survey.xml").write_text(survey, encoding="utf-8")
ddigraph.load("m17-survey.xml", dataset_id="m17-survey", replace=True)

CODEBOOK = """
MATCH (v:Variable {dataset_id: 'm17-codebook'})
OPTIONAL MATCH (v)-[:IN_UNIVERSE]->(u:Universe)
RETURN v.name AS variable, u.label AS universe
ORDER BY variable
"""
LIFECYCLE = """
MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'})
OPTIONAL MATCH (v)-[:IN_UNIVERSE]->(u:Universe)
RETURN v.name AS variable, u.label AS universe
ORDER BY variable
"""

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    for title, query in [("Codebook:", CODEBOOK), ("DDI-L:", LIFECYCLE)]:
        print(title)
        for record in driver.execute_query(query).records:
            print(" | ".join(str(value) for value in record.values()))
```

```text
Codebook:
AGE | None
AGEGRP | None
EDUC | None
HOURS | Employed persons aged 15 and over
ILOSTAT | None
REGION | None
SEX | None
DDI-L:
AGE | Persons aged 15 and over living in private households
AGEGRP | Persons aged 15 and over living in private households
EDUC | Persons aged 15 and over living in private households
HOURS | Employed persons aged 15 and over
ILOSTAT | Persons aged 15 and over living in private households
REGION | Persons aged 15 and over living in private households
SEX | Persons aged 15 and over living in private households
```

Dans le fichier Codebook, seule HOURS a une relation `IN_UNIVERSE`. Une variable
Codebook ne déclare un univers que s'il restreint celui de l'étude. Les six autres
prennent l'univers de l'étude, les personnes de 15 ans et plus vivant dans un ménage
privé. Cet univers est lui aussi un nœud, mais aucune relation n'y mène : une requête ne
peut donc pas en suivre une. En DDI-L, chaque variable renvoie à son univers : la
requête trouve donc les sept. L'index sur `dataset_id` fait du premier `MATCH` une seule
recherche. L'`OPTIONAL MATCH` garde une variable qui n'a pas d'univers.

**Exercice 2 (O3).**

```bash
cp tests/fixtures/lfs_codebook.xml m17-edit-store.xml
ddigraph load m17-edit-store.xml --store my-store | tail -n 1
sed 's|<labl>Tertiary (ISCED 5-8)</labl></catgry>|&<catgry missing="Y"><catValu>9</catValu><labl>Not stated</labl></catgry>|' \
    tests/fixtures/lfs_codebook.xml > m17-edit-store.xml
ddigraph load m17-edit-store.xml --store my-store | tail -n 1
ddigraph repair m17-edit-store --store my-store --dry-run
```

```text
Store: generation=1, delta_from=None, nodes_removed=0, relationships_removed=0
Store: generation=2, delta_from=1, nodes_removed=0, relationships_removed=0
Dataset 'm17-edit-store' against generation 2: 0 buckets differed; would write nodes: 0 added, 0 removed, 0 changed; relationships: 0 added, 0 removed
```

Dans `sed`, `&` désigne le texte trouvé : la nouvelle catégorie se place juste après
Tertiary, sur la même ligne. Aucun autre nœud ne bouge. `missing="Y"` marque un code de
réponse manquante. Le deuxième chargement est un delta depuis la génération 1 : il n'a
écrit que la nouvelle catégorie et sa relation depuis EDUC. Neo4j contient alors le
HEAD : la simulation ne trouve aucun seau à corriger.

**Exercice 3 (O4).**

```python
import csv
from collections import Counter

from ddigraph import export

export("tests/fixtures/lfs_codebook.xml", "codebook-import", format="neo4j-import")

with open("codebook-import/relationships.csv", newline="", encoding="utf-8") as f:
    types = Counter(row[":TYPE"] for row in csv.DictReader(f))
for name, count in sorted(types.items(), key=lambda item: (-item[1], item[0])):
    print(name, count)
print("total", sum(types.values()))
```

```text
IN_DATASET 79
USES_CATEGORY 21
IN_FILE 7
USES_CONCEPT 7
ASKED_AS 5
DESCRIBES 3
ASSOCIATED_WITH 2
CONTRIBUTES_TO 1
COVERS 1
IN_UNIVERSE 1
total 127
```

Chacun des 80 nœuds, sauf le nœud Dataset, a une ligne `IN_DATASET` : cela fait 79.
Les 48 autres sont les relations propres au fichier, les 48 que l'export annonçait :
21 des variables vers leurs catégories, 7 vers le fichier de données, et ainsi de
suite. `neo4j-admin` importe exactement ces lignes.

**Exercice 4 (O5).**

```bash
mkdir -p aura-test && cd aura-test
printf 'NEO4J_URI=neo4j+s://abcd1234.databases.neo4j.io\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=change-me\n' > .env
unset DDIGRAPH_NEO4J_URI
python -c "from ddigraph.config import Settings; print(Settings().neo4j_uri)"
DDIGRAPH_NEO4J_URI=bolt://localhost:7687 python -c "from ddigraph.config import Settings; print(Settings().neo4j_uri)"
```

```text
neo4j+s://abcd1234.databases.neo4j.io
bolt://localhost:7687
```

Une variable `DDIGRAPH_` l'emporte sur les noms `NEO4J_` du fichier `.env`. Une vieille
variable restée dans votre terminal peut donc diriger ddigraph vers le mauvais serveur.

### Quiz

**Question 1 (O1) : Pourquoi `ddigraph bootstrap` pose-t-il une contrainte d'unicité sur `key` ?**

**B.** Un chargement lance un `MERGE` sur `key` pour chaque nœud. La contrainte
empêche les doublons, et l'index qui l'appuie rend chaque recherche rapide. A est
tentant, mais deux jeux de données peuvent partager un nœud : il a alors une relation
`IN_DATASET` vers chacun.

**Question 2 (O1) : Une recherche avec `WHERE q.question_text CONTAINS 'work'` est lente sur un gros catalogue. Pourquoi ?**

**C.** ddigraph indexe les clés, les identifiants, les URN et les propriétés typées
courtes, pas le texte libre. Pour chercher dans le texte, créez vous-même un index
plein texte. Rappelez-vous ensuite que `bootstrap --drop-legacy` le supprimerait.

**Question 3 (O2) : Sur un fichier DDI 3.3, `MATCH (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)` trouve les catégories. Pourquoi ne pas écrire `(cl:CodeList)-[:HAS_CATEGORY]->(cat)` ?**

**B.** Le raccourci ne trouve rien quand les codes ont un identifiant. `*0..1` couvre
aussi un code sans identifiant, comme en DDI 3.1, où la relation part de la liste.
C est donc faux : le motif court rate la plupart des fichiers.

**Question 4 (O2) : Vous chargez `questions.xml`. Ses questions utilisent la liste de codes Yes or no, qui se trouve dans `common-codes.xml`. Que contient Neo4j pour cette liste avant que vous chargiez `common-codes.xml` ?**

**D.** La relation est gardée et aboutit à un nœud provisoire. Charger `common-codes.xml`
plus tard le remplit sur place : la relation n'a pas à être réécrite. A est ce
qu'on attendrait d'un lecteur strict, mais ddigraph garde la référence.

**Question 5 (O3) : Vous avez supprimé une variable d'un fichier et l'avez rechargé avec un `ddigraph load` simple (sans `--store` ni `--replace`). Que devient la variable dans Neo4j ?**

**A.** Seuls `--replace`, qui purge d'abord, et un chargement par le dépôt, qui
envoie le delta, retirent ce que le fichier a perdu. Le delta du dépôt la retire
aussi en une petite écriture, sans tout recharger.

**Question 6 (O3) : `ddigraph repair DATASET --dry-run` annonce `3 buckets differed`. Que compare-t-il ?**

**B.** La réparation lit le dépôt, pas le fichier. Elle calcule les empreintes des
mêmes seaux des deux côtés, et ne lit donc que les quelques-uns qui
diffèrent. D décrit `store diff`, qui ne regarde jamais Neo4j.

**Question 7 (O4) : Pourquoi un import en masse sur Community Edition passe-t-il par une bascule bleu/vert ?**

**B.** On importe la verte pendant que la bleue sert, on fait de la verte la base par
défaut, puis on redémarre. La bleue reste sur disque pour un retour en arrière. D est
à l'envers : Aura ne donne pas du tout accès à `neo4j-admin`.

**Question 8 (O5) : Votre dossier contient le fichier `.env` d'Aura, mais `ddigraph load` se connecte toujours à `bolt://localhost:7687`. Quelle est la cause probable ?**

**C.** ddigraph lit `NEO4J_URI` et les autres noms sans préfixe, mais une variable
`DDIGRAPH_` l'emporte. Retirez-la. B est faux : le schéma `neo4j+s://` active déjà
TLS.

## [Module 18 : NetworkX](module-18-networkx.md)

### Exercices

**Exercice 1 (O1).**

```python
from collections import Counter

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_cdi.xml")

nodes = Counter(label for _, data in G.nodes(data=True) for label in data["node_labels"])
edges = Counter(rel_type for _, _, (rel_type, _ordinal) in G.edges(keys=True))
for label, count in sorted(nodes.items()):
    print(f"{label}: {count}")
for rel_type, count in sorted(edges.items()):
    print(f"{rel_type}: {count}")
```

```text
CDIAgent: 1
CDICategory: 21
CDICode: 21
CDICodeList: 5
CDIConcept: 5
CDIConceptSystem: 1
CDIGenericEntity: 21
CDIInstanceVariable: 7
CDIUnitType: 1
CDIValueDomain: 7
Dataset: 1
DENOTES: 21
HAS_CODE: 21
HAS_CONCEPT: 5
IS_DEFINED_BY: 5
MEASURES: 7
TAKES_SUBSTANTIVE_VALUES_FROM: 7
TAKES_VALUES_FROM: 5
USES: 21
```

Les types de chaque nœud sont dans `node_labels`, et le type de chaque relation est la
première moitié de sa clé. Il y a 7 variables et 7 domaines de valeurs, mais seulement 5
listes de codes : AGE et HOURS prennent un nombre, et leurs domaines de valeurs n'ont
donc pas besoin de liste de codes. Voilà pourquoi `TAKES_VALUES_FROM` compte 5, et
non 7.

**Exercice 2 (O2).**

```python
from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_correspondence.xml")

for node, degree in sorted(G.degree(), key=lambda pair: (-pair[1], pair[0])):
    if degree >= 5:
        data = G.nodes[node]
        print(degree, data["node_labels"][0], data["identity"])
```

```text
13 CDICorrespondenceTable urn:ddi:example.nso:isced1997-2011:1
11 CDIStatisticalClassification urn:ddi:example.nso:isced2011:1
10 CDIStatisticalClassification urn:ddi:example.nso:isced1997:1
10 CDIGenericEntity urn:ddi:example.nso:isced2011-levels:1
9 CDIGenericEntity urn:ddi:example.nso:isced1997-levels:1
8 CDIConceptSystemCorrespondence urn:ddi:example.nso:age-lfs-broad:1
7 CDIConceptSystem urn:ddi:example.nso:age-lfs:1
5 CDIConceptSystem urn:ddi:example.nso:age-broad:1
```

Une table de correspondance est un carrefour par nature : elle relie deux
classifications et contient les correspondances entre elles. Ici, elle en contient 9,
de la CITE 1997 vers la CITE 2011 : une pour chaque niveau, et deux pour 5A, qui
correspond à la fois à 6 et à 7. Chaque classification est aussi un carrefour, car elle
contient tous ses niveaux.

**Exercice 3 (O3).**

```python
import networkx as nx

from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")


def name(node):
    data = G.nodes[node]
    text = data.get("name") or data.get("label") or data.get("value") or ""
    return f"{data['node_labels'][0]} {text}".strip()


questionnaire = next(n for n in G if name(n) == "Instrument LFS questionnaire")
yes = next(n for n in G if name(n) == "Category Yes")
print(nx.has_path(G, yes, questionnaire))
path = nx.shortest_path(G.reverse(), yes, questionnaire)
print(" <- ".join(name(n) for n in path))
```

```text
False
Category Yes <- Code 1 <- CodeList Yes or no <- QuestionItem WORK <- QuestionConstruct WORK <- Sequence Main sequence <- Instrument LFS questionnaire
```

Les références DDI descendent, du questionnaire vers les catégories. Pour répondre à
« quelles questions proposent la réponse Yes ? », parcourez les relations à rebours :
`G.reverse()` donne un graphe où chaque flèche est retournée.

**Exercice 4 (O4).**

```python
import networkx as nx

from ddigraph import export
from ddigraph.backends.networkx import to_networkx

export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl")  # Turtle est le format par défaut

G = to_networkx("tests/fixtures/lfs_lifecycle.xml")
G = to_networkx("survey.ttl", graph=G)

components = nx.number_weakly_connected_components(G)
print(
    f"{G.number_of_nodes()} nodes, {G.number_of_edges()} edges, "
    f"weakly connected components: {components}"
)
```

```text
87 nodes, 108 edges, weakly connected components: 1
```

L'export RDF garde la clé de chaque nœud, et contient le même jeu de données : chaque
nœud et chaque relation fusionnent donc avec leur jumeau. Toute l'enquête forme une
seule composante : le questionnaire mène aux questions, et chaque variable, liste de
codes, concept et univers se rattache à une question ou à une variable.

**Exercice 5 (O5).**

```python
from collections import Counter

import networkx as nx

from ddigraph.backends import flatten
from ddigraph.backends.networkx import to_networkx

G = to_networkx("tests/fixtures/lfs_correspondence.xml")

flat = nx.MultiDiGraph()
for node, data in G.nodes(data=True):
    kept = {k: flatten(v) for k, v in data.items() if k not in ("memberships", "provenance")}
    flat.add_node(node, **kept)
for start, end, (rel_type, ordinal), data in G.edges(keys=True, data=True):
    order = {} if ordinal is None else {"ordinal": ordinal}
    flat.add_edge(start, end, type=rel_type, **order, **data)
nx.write_graphml(flat, "correspondence.graphml")

back = nx.read_graphml("correspondence.graphml", force_multigraph=True)
for rel_type, count in sorted(Counter(d["type"] for _, _, d in back.edges(data=True)).items()):
    print(rel_type, count)
```

```text
DENOTES 17
GROUPS 17
HAS_CLASSIFICATION_ITEM 17
HAS_CONCEPT 10
HAS_CONCEPT_MAP 15
HAS_SOURCE 16
HAS_TARGET 16
IS_SUCCESSOR_OF 1
MAPS 2
MAPS_TO 2
USES 17
```

L'attribut `type` est la première moitié de l'ancienne clé de relation. Sans la copie,
`write_graphml` échouerait sur la première liste rencontrée.

### Quiz

**Question 1 (O1) : Dans le graphe que renvoie `to_networkx`, quel est l'identifiant d'un nœud ?**

**C.** ddigraph utilise partout la clé du nœud : un identifiant NetworkX correspond
donc à la `key` dans Neo4j ou pandas. B est tentant, mais beaucoup de nœuds n'ont pas
d'URN, un nœud Codebook par exemple. L'URN se trouve dans l'attribut `urn` quand il
y en a une.

**Question 2 (O1) : Pourquoi le jeu de données d'un nœud apparaît-il dans son attribut `memberships`, et non comme une relation `IN_DATASET` ?**

**B.** L'appartenance est une information sur le nœud : elle se trouve donc sur le
nœud. C'est aussi pourquoi beaucoup de nœuds Codebook forment des composantes d'un
seul nœud : seul leur jeu de données les relie.

**Question 3 (O2) : Quel nœud a le plus de chances d'avoir la plus forte centralité d'intermédiarité dans le graphe d'une enquête ?**

**A.** L'intermédiarité compte combien de fois un nœud se trouve sur les plus courts
chemins entre d'autres. Dans l'enquête d'exemple, l'univers des personnes de 15 ans et
plus vient en tête. D est tentant, puisque chaque nœud appartient au jeu de données,
mais l'appartenance n'est pas une relation ici. Dans le fichier DDI-L, le nœud Dataset
n'est relié qu'au questionnaire.

**Question 4 (O3) : Dans le fichier DDI-L de l'enquête, `nx.has_path(G, questionnaire, unemployed)` vaut `False`, mais la vue non dirigée trouve un chemin. Pourquoi ?**

**B.** Chaque relation va dans un sens. Un chemin qui suit les flèches doit suivre les
références telles qu'elles sont écrites. La vue non dirigée répond à une question plus
large : les deux sont-ils liés d'une façon ou d'une autre ?

**Question 5 (O4) : Vous chargez deux fois le même fichier dans un graphe, sous deux identifiants de jeu de données. Le fichier DDI-L de l'enquête donne 88 nœuds ; son fichier Codebook en donne 160. D'où vient la différence ?**

**B.** Les nœuds fusionnent par leur clé, et la clé vient de l'identité. Le seul
nouveau nœud DDI-L est le deuxième nœud Dataset.

**Question 6 (O5) : `nx.write_graphml(G, ...)` échoue sur le graphe que renvoie `to_networkx`. Que faites-vous ?**

**D.** GraphML ne stocke que des valeurs simples. A a deux défauts : `json.dump` ne
prend pas un graphe, et le JSON node-link demande encore `msgspec.to_builtins` pour
les appartenances.

## [Module 19 : pandas](module-19-pandas.md)

### Exercices

**Exercice 1 (O1, O2).**

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
variables = frames.of("Variable")[["key", "name"]]

placed = variables.merge(frames.memberships, on="key").sort_values("line")
print(placed[["name", "dataset_id", "flavor", "line"]].to_string(index=False))
```

```text
   name   dataset_id   flavor line
    SEX lfs_codebook codebook   43
    AGE lfs_codebook codebook   52
 AGEGRP lfs_codebook codebook   60
 REGION lfs_codebook codebook   73
   EDUC lfs_codebook codebook   85
ILOSTAT lfs_codebook codebook   97
  HOURS lfs_codebook codebook  107
```

Les deux tables ont une colonne `key` : `on="key"` les joint donc. La provenance d'un
nœud se trouve dans `memberships`, pas dans `nodes`, car un nœud peut venir de plusieurs
fichiers. La ligne est celle où la variable commence dans le fichier : trier sur elle
donne l'ordre du fichier.

**Exercice 2 (O3).**

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_cdi.xml")
rels = frames.relationships
nodes = frames.nodes[["key", "name", "value"]]


def edges(rel_type, start, end):
    # Les relations d'un type, avec leurs extrémités nommées
    found = rels[rels["type"] == rel_type]
    return found[["start", "end"]].rename(columns={"start": start, "end": end})


lists = frames.of("CDICodeList")
ilo = lists.loc[lists["name"] == "Labour force status (ILO)", ["key"]]
table = (
    ilo.merge(edges("HAS_CODE", "key", "code"), on="key")
    .merge(edges("USES", "code", "notation"), on="code")
    .merge(edges("DENOTES", "code", "category"), on="code")
    .merge(nodes[["key", "value"]], left_on="notation", right_on="key")
    .merge(nodes[["key", "name"]], left_on="category", right_on="key")
    .sort_values("value")
)
print(table[["value", "name"]].to_string(index=False))
```

```text
value                    name
    1                Employed
    2              Unemployed
    3 Not in the labour force
```

Quatre jointures suivent le chemin : de la liste à ses codes, de chaque code à sa
notation et à sa catégorie, puis des deux extrémités aux nœuds qui portent la valeur et
le nom. La table part d'une seule ligne, la liste de codes : elle ne garde donc que les
codes de cette liste. Les trois catégories couvrent toutes les personnes de 15 ans et
plus : chacune est dans une seule d'entre elles.

**Exercice 3 (O3, O4).**

```python
from pathlib import Path

from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_lifecycle.xml")
variables = frames.of("Variable")[["key", "name", "label"]]
concepts = frames.of("Concept")[["key", "label"]]
uses = frames.relationships[frames.relationships["type"] == "USES_CONCEPT"]

table = (
    uses.merge(variables, left_on="start", right_on="key")
    .merge(concepts, left_on="end", right_on="key", suffixes=("", "_concept"))
    .sort_values("name")
)
table[["name", "label", "label_concept"]].to_csv("variables.csv", index=False)
print(Path("variables.csv").read_text(encoding="utf-8"), end="")
```

```text
name,label,label_concept
AGE,Age in completed years,Demographic characteristics
AGEGRP,Age group,Demographic characteristics
EDUC,Highest level of education,Educational attainment
HOURS,Usual weekly hours in the main job,Working time
ILOSTAT,Labour force status (ILO),Labour market status
REGION,Region of residence,Place of residence
SEX,Sex of the person,Demographic characteristics
```

En DDI-Lifecycle, les questions utilisent aussi des concepts. La jointure avec
`variables` ne garde que les relations qui partent d'une variable. Trois variables
partagent le même nœud de concept « Demographic characteristics ». Ne garder que les
colonnes utiles au lecteur donne une table qu'on peut vérifier à l'œil. Les clés restent
dehors : elles servent à joindre les tables, mais ne disent rien à une personne.

### Quiz

**Question 1 (O1) : Pourquoi `to_dataframes` donne-t-il trois tables au lieu d'une ?**

**B.** Un graphe ne tient pas dans un seul rectangle. Les trois tables se joignent sur
`key`, `start` et `end` : vous reconstruisez ainsi toute vue utile avec `merge`.

**Question 2 (O1) : Pourquoi le décompte par type appelle-t-il `explode()` avant `value_counts()` ?**

**A.** Sans lui, pandas compterait chaque liste entière comme une seule valeur : un
nœud à deux types compterait comme un type à part. La plupart des nœuds n'ont qu'un
type, ce qui rend l'erreur facile à manquer.

**Question 3 (O2) : `frames.of("Variable")` garde la colonne `question_text`, alors qu'AGEGRP et ILOSTAT n'ont pas de question. Pourquoi ?**

**C.** `of()` ne retire une colonne que si elle est vide pour toutes les lignes du
type. `frames.of("Variable")` a donc 8 colonnes, et non 20, et garde `question_text`.
Les deux variables dérivées y montrent `None`.

**Question 4 (O3) : Vous joignez les variables aux relations `ASKED_AS`, et AGEGRP et ILOSTAT disparaissent du résultat. Que s'est-il passé ?**

**B.** Par défaut, `merge` fait une jointure interne. Une jointure à gauche garde
toutes les lignes de la table de gauche, et remplit de `NaN` les cellules qu'elle ne
peut pas faire correspondre.

**Question 5 (O4) : Vous écrivez `frames.nodes` tel quel en CSV, et la colonne `node_labels` contient du texte comme `['Variable']`. Que faire ?**

**D.** Une cellule CSV contient une seule valeur. pandas écrit une liste sous la forme
de son texte Python, qu'un autre outil ne sait pas découper à coup sûr. Jointe avec
`|`, elle se relit comme une simple chaîne, et se redécoupe avec `.str.split("|")`.

**Question 6 (O4) : `to_excel` échoue avec « Missing optional dependency 'openpyxl' ». Quelle est la solution ?**

**B.** pandas écrit les fichiers `.xlsx` grâce à openpyxl. Un fichier CSV renommé
n'est pas un classeur : Excel afficherait un avertissement, et les feuilles seraient
perdues.

## [Module 20 : SQL avec DuckDB et PostgreSQL](module-20-sql.md)

### Exercices

**Exercice 1 (O1).**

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

**Exercice 2 (O2).**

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

**Exercice 3 (O3).**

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

**Exercice 4 (O4).**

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

```text
before: [(87,)]
after: [(0,)]
```

Un motif de nœud sans étiquette correspond à n'importe quel nœud, et `dataset_id=`
garde les membres du jeu de données et son nœud Dataset : 87 en tout. Après la purge,
il ne reste rien de `m20-survey` dans la base partagée.

**Exercice 5 (O5).**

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

### Quiz

**Question 1 (O1) : Pourquoi la lentille garde-t-elle une ligne par propriété dans `ddigraph_properties`, avec une colonne par type, plutôt qu'une colonne JSON par nœud ?**

**B.** Le JSON ne garderait pas tous les types : le `jsonb` de PostgreSQL stocke un
nombre comme un décimal, et un nombre à virgule pourrait revenir comme un entier. A
et D sont faux : les deux bases gèrent bien le JSON.

**Question 2 (O1) : Le fichier Codebook de l'enquête a 80 nœuds mais 158 lignes dans `ddigraph_labels`. Pourquoi ?**

**C.** Une jointure sur la seule clé donnerait chaque variable trois fois. Joindre
`ddigraph_memberships` à `ddigraph_labels` sur `key` et `flavor` donne à chaque
appartenance la seule étiquette que lit son jeu de données.

**Question 3 (O2) : Pourquoi passer une valeur à `lens.fetch` comme `$1`, avec une liste, plutôt que de la coller dans le texte SQL ?**

**A.** Une valeur comme `O'Brien` fermerait trop tôt une chaîne collée. Avec un
paramètre, la base ne lit jamais la valeur comme du SQL. C est faux : la requête de
l'exercice 3 n'a aucun paramètre.

**Question 4 (O3) : Vous ajoutez votre propre table `answered` à la base, puis rechargez le fichier DDI avec `lens.write`. Que devient `answered` ?**

**B.** La lentille n'écrit que dans ses six tables, et dans celles-ci, que ce que la
spécification de correspondance gère. Vos propres lignes de propriétés et vos
colonnes restent aussi.

**Question 5 (O4) : Plusieurs personnes utilisent la même base PostgreSQL. Quelle habitude empêche votre travail de toucher le leur ?**

**B.** Les tables sont partagées, mais chaque ligne appartient à un jeu de données.
Une purge ne retire que ce qu'aucun autre jeu de données ne contient. A effacerait les
données de tout le monde.

**Question 6 (O5) : `lens.property_graph()` renvoie `False` sur une connexion DuckDB. Quelle est la cause probable ?**

**D.** Sans duckpgq, `property_graph()` renvoie `False` et `run` revient au SQL
ordinaire, avec les mêmes lignes. B est à l'envers : PostgreSQL n'a pas duckpgq, et
y renvoie donc toujours `False`.

## [Module 21 : RDF et SPARQL avec Oxigraph](module-21-rdf-sparql.md)

### Exercices

**Exercice 1 (O1, O2).**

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

**Exercice 2 (O2).**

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

**Exercice 3 (O3).**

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

**Exercice 4 (O5).**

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

**Exercice 5 (O3, O4).**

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

```text
m21-codebook 80 True
m21-survey 87 True
```

Un fichier peut mêler les saveurs, mais chaque jeu de données n'en a
qu'une. Séparer les jeux de données permet de vérifier chacun avec
toutes les formes de sa saveur, ce qui est plus strict que les formes
toutes saveurs qu'exigerait un fichier mixte.

### Quiz

**Question 1 (O1) : un notebook garde le dépôt `m21-store` ouvert dans une lentille. Vous lancez un script qui ouvre le même dossier. Que se passe-t-il ?**

**B.** Un dépôt sur disque ne s'ouvre qu'à un endroit à la fois.
Le verrou protège les fichiers contre deux écrivains. A paraît
plausible, car une base de données donne souvent un instantané à
chaque lecteur, mais Oxigraph refuse net la seconde ouverture.
Fermez la lentille du notebook, ou arrêtez son noyau, avant de
lancer le script.

**Question 2 (O2) : pourquoi le SPARQL de `to_sparql` trouve-t-il une relation par son `rdf:Statement`, et non par le triplet simple `ddigraph:usesConcept` ?**

**C.** Un triplet simple est un fait : il n'apparaît qu'une fois,
quel que soit le nombre de relations qui l'énoncent. Deux relations
`USES_CONCEPT` entre les deux mêmes nœuds feraient un seul triplet
mais deux fiches, et deux lignes dans Neo4j. A est tentant, mais
l'export écrit les deux : le triplet simple pour les autres outils,
et la fiche pour que ddigraph puisse compter et ordonner les
relations.

**Question 3 (O3) : un fichier Turtle contient un jeu de données Codebook et un jeu DDI-L. `ddigraph validate both.ttl --flavor lifecycle` signale plus de 100 résultats, alors que chaque jeu est conforme seul. Pourquoi ?**

**B.** Une forme vise une classe ddigraph, comme
`ddigraph:Concept`, quel que soit le jeu de données du nœud. Avec
`--flavor lifecycle`, les concepts Codebook doivent suivre les
règles DDI-L, ce qui n'est pas le cas. Vérifiez chaque jeu de
données à part, comme dans l'exercice 5, ou omettez `--flavor`,
qui accepte la forme de l'une ou l'autre saveur mais vérifie moins.
D est faux : le même fichier est conforme sans `--flavor`.

**Question 4 (O4) : lire `both.ttl` avec `read_graph` lève `ValueError` et nomme deux jeux de données. Que faire ?**

**B.** `read_graph` rend le flux d'un jeu de données, comme
`ir.parse` rend celui d'un fichier. Quand un fichier en contient
plusieurs, vous en nommez un. A ne change rien ici : le format
vient de l'extension `.ttl`. D casserait le fichier, puisque ces
fiches disent quel jeu de données contient chaque nœud.

**Question 5 (O5) : vous écrivez un libellé étiqueté `EN-gb` dans un dépôt Oxigraph. Que donne `LANG()` en SPARQL dans le dépôt, et que donne `lens.read` ?**

**C.** Oxigraph garde chaque étiquette en minuscules, et SPARQL voit
ce qui est rangé. La lentille réécrit l'étiquette dans la casse
recommandée par BCP 47 quand elle lit. D est faux : la casse ne
rend pas une étiquette invalide. Une lentille rdflib donnerait A.

**Question 6 (O1) : votre dépôt Oxigraph contient deux millions de triplets, et chaque `lens.write` prend désormais plusieurs minutes. Quelle est la meilleure façon d'ajouter un gros fichier ?**

**B.** Chaque appel de la lentille copie tout le graphe par défaut
en mémoire : sa durée suit la taille du dépôt, pas celle du
fichier. Le chargeur d'Oxigraph ajoute les triplets sans cette
copie. A change la lecture du fichier, pas la copie. C échoue, car
le dossier est verrouillé tant qu'une lentille le garde ouvert.

## [Module 22 : Gremlin](module-22-gremlin.md)

### Exercices

**Exercice 1 (O1, O3).**

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P

from ddigraph.backends.gremlin import write_gremlin


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
drop_dataset(g, "m22-cdi")
print(write_gremlin(g, "tests/fixtures/lfs_cdi.xml", dataset_id="m22-cdi"))

members = g.V().has("Dataset", "dataset_id", "m22-cdi").in_("IN_DATASET")
print("with ddi_label:", members.has_label("CDICategory").has("ddi_label").count().next())
members = g.V().has("Dataset", "dataset_id", "m22-cdi").in_("IN_DATASET")
print("with label:", members.has_label("CDICategory").has("label").count().next())
connection.close()
```

```text
GremlinResult(nodes=91, relationships=92, memberships=90, skipped=0)
with ddi_label: 21
with label: 0
```

Quatre-vingt-onze sommets, dont celui du Dataset, et 90
appartenances, une pour chacun des autres sommets. `has` suivi d'un
seul nom garde les sommets qui ont cette propriété. Les 21 catégories,
de Male à Not in the labour force, ont toutes un `ddi_label`, et
aucune n'a de `label` : l'écriture l'a renommé. Un parcours ne
s'exécute qu'une fois, si bien que le script le reconstruit pour la
seconde question.

**Exercice 2 (O4).**

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P

from ddigraph.backends.gremlin import write_gremlin


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
drop_dataset(g, "m22-cdi")
write_gremlin(g, "tests/fixtures/lfs_cdi.xml", dataset_id="m22-cdi")

codes = (
    g.V()
    .has("Dataset", "dataset_id", "m22-cdi")
    .in_("IN_DATASET")
    .has("CDICodeList", "name", "Labour force status (ILO)")
    .as_("list")
    .out("HAS_CODE")
    .as_("code")
    .out("DENOTES")
    .as_("category")
    .select("list", "code", "category")
    .by("name")
    .by(__.out("USES").values("value"))
    .by("name")
)
for row in sorted(codes.to_list(), key=lambda row: row["code"]):
    print(f"{row['list']}: {row['code']} -> {row['category']}")
connection.close()
```

```text
Labour force status (ILO): 1 -> Employed
Labour force status (ILO): 2 -> Unemployed
Labour force status (ILO): 3 -> Not in the labour force
```

`as_` nomme une étape, et `select` rassemble les étapes nommées en un
seul résultat. Chaque `by` dit quoi afficher pour chaque nom, dans
l'ordre : une propriété, ou un parcours, comme le pas vers la notation
pour la valeur du code. Ces arêtes `HAS_CODE` ne portent pas
d'`ordinal` : Python trie donc les lignes par code. En DDI-CDI, les
codes sont toujours des sommets : il n'y a qu'un chemin.

**Exercice 3 (O4).**

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P

from ddigraph.backends.gremlin import write_gremlin


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
drop_dataset(g, "m22-codebook")
write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m22-codebook")

categories = (
    g.V()
    .has("Variable", "name", "AGEGRP")
    .has("dataset_id", "m22-codebook")
    .out_e("USES_CATEGORY")
    .order()
    .by("ordinal")
    .project("ordinal", "category")
    .by("ordinal")
    .by(__.in_v().values("ddi_label"))
)
for row in categories.to_list():
    print(row["ordinal"], row["category"])
connection.close()
```

```text
0 15-24
1 25-34
2 35-44
3 45-54
4 55-64
5 65 and over
```

Comme à la section 5, `out_e` s'arrête sur les arêtes au lieu de les
franchir : vous pouvez donc trier selon une propriété d'arête. `in_v`
passe ensuite au sommet visé par chaque arête. Ici, `project` lit une
valeur sur l'arête et une sur la catégorie qu'elle vise.

**Exercice 4 (O2, O4).**

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P

from ddigraph import ir
from ddigraph.backends.gremlin import write_gremlin
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, count, node, run


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


path = "tests/fixtures/lfs_codebook.xml"
lens = MemoryLens()
lens.write(ir.parse(path, dataset_id="m22-codebook"), dataset_id="m22-codebook")
[(variables,)] = run(Query(match=[node("v", "Variable")], returns=[count()]), lens)
print("file, ddigraph.query:", variables)

connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
drop_dataset(g, "m22-codebook")
write_gremlin(g, path, dataset_id="m22-codebook")
members = g.V().has("Dataset", "dataset_id", "m22-codebook").in_("IN_DATASET")
print("Gremlin, traversal:", members.has_label("Variable").count().next())
connection.close()
```

```text
file, ddigraph.query: 7
Gremlin, traversal: 7
```

`ddigraph.query` ne peut pas tourner sur Gremlin : elle tourne donc sur
le fichier, qui reste la source. Le parcours pose la même question à
Gremlin, dans sa propre langue. Quand les deux s'accordent, l'écriture
est complète.

**Exercice 5 (O5).**

```python
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P

from ddigraph.backends.gremlin import write_gremlin


def drop_dataset(g, dataset_id):
    """Drop a dataset's vertices, but keep those another dataset also holds."""
    shared = __.out("IN_DATASET").has("dataset_id", P.neq(dataset_id))
    g.V().has("Dataset", "dataset_id", dataset_id).in_("IN_DATASET").not_(shared).drop().iterate()
    g.V().has("Dataset", "dataset_id", dataset_id).drop().iterate()


connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
g = traversal().with_(connection)
for dataset_id in ("m22-cdi-a", "m22-cdi-b"):
    drop_dataset(g, dataset_id)
    write_gremlin(g, "tests/fixtures/lfs_cdi.xml", dataset_id=dataset_id)

members = g.V().has("Dataset", "dataset_id", "m22-cdi-a").in_("IN_DATASET")
print("members of m22-cdi-a:", members.count().next())
members = g.V().has("Dataset", "dataset_id", "m22-cdi-a").in_("IN_DATASET")
shared = members.where(__.out("IN_DATASET").has("dataset_id", "m22-cdi-b")).count().next()
print("shared by both:", shared)

drop_dataset(g, "m22-cdi-b")
members = g.V().has("Dataset", "dataset_id", "m22-cdi-a").in_("IN_DATASET")
print("members of m22-cdi-a after the drop:", members.count().next())
connection.close()
```

```text
members of m22-cdi-a: 90
shared by both: 90
members of m22-cdi-a after the drop: 90
```

Chaque nœud de ce fichier a un URN, formé de son agence, de son
identifiant et de sa version. Chacun est donc un seul sommet que les
deux jeux de données contiennent. Retirer `m22-cdi-b` ne supprime que
son sommet Dataset, avec ses arêtes, et laisse `m22-cdi-a` intact. Le
fichier Codebook de l'enquête ne partagerait rien, car un identifiant
Codebook est propre à son jeu de données.

### Quiz

**Question 1 (O2) : vous passez une source de parcours Gremlin à `ddigraph.query.run`. Que se passe-t-il ?**

**B.** ddigraph ne fait qu'écrire dans Gremlin. A est tentant,
puisque `run` écrit du Cypher, du SPARQL et du SQL, mais Gremlin
n'en fait pas partie. C supposerait un lecteur, qui n'existe pas.
Exécutez la requête sur le fichier en mémoire, ou sur une autre
lentille, et écrivez votre propre parcours pour Gremlin.

**Question 2 (O3) : vous chargez deux fois le même fichier DDI-L dans le même jeu de données. Que contient le graphe après le second chargement ?**

**B.** Chaque sommet est retrouvé par sa `key`, et chaque arête par
ses deux extrémités, son type et son `ordinal`. L'écriture ne crée
un élément que s'il manque. C est le piège classique d'une écriture
qui met à jour les sommets mais ajoute toujours les arêtes ;
`write_gremlin` traite les deux de la même façon.

**Question 3 (O3) : pourquoi la propriété `label` d'un nœud DDI arrive-t-elle dans Gremlin sous le nom `ddi_label` ?**

**A.** Dans TinkerPop, chaque sommet a déjà une étiquette : son
type, comme `Variable`. Une propriété du même nom trouble certaines
bases. C est faux : seul `label` est renommé, tandis que `name` et
`question_text` gardent leur nom. La langue va dans
`ddi_label_lang`, donc D est faux aussi.

**Question 4 (O3) : la propriété `external_references` d'une variable Codebook contient deux URN. Que contient son sommet ?**

**C.** Les bases Gremlin rangent les listes, ou plusieurs valeurs
dans une même propriété, de façons différentes. Certaines ne les
acceptent pas du tout. Une seule chaîne marche partout. A est ce
que donnerait une multi-propriété, et c'est justement ce que
ddigraph évite.

**Question 5 (O4) : pourquoi le parcours des listes de codes utilise-t-il `union`, avec un chemin par `HAS_CATEGORY` seul et un autre par `CONTAINS`, puis `HAS_CATEGORY` ?**

**B.** DDI 3.2 et 3.3 donnent un identifiant à chaque code : le
chemin passe donc par la liste, le code, puis la catégorie. Les
codes DDI 3.1 n'en ont pas : l'arête part alors de la liste. Une
liste prend l'un ou l'autre chemin, donc A ne se produit pas. C
inverse le sens de l'arête.

**Question 6 (O5) : vous supprimez tous les sommets qui ont une arête `IN_DATASET` vers votre sommet Dataset, sans le filtre `not_`. Une autre équipe a chargé le même fichier DDI-L comme son propre jeu de données. Qu'est-ce qui casse ?**

**B.** Un URN donne la même clé dans tous les jeux de données : les
deux jeux contiennent donc un seul sommet partagé. A est l'erreur
tentante : ce serait vrai pour des identifiants Codebook, propres à
leur jeu de données, mais pas pour des URN. Gremlin supprime un
sommet avec toutes ses arêtes, donc D ne se produit pas non plus.

## [Module 23 : Servir le graphe : HTTP et Arrow Flight](module-23-serve-the-graph.md)

### Exercices

**Exercice 1 (O1).**

```bash
# Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --port "$PORT" > server.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
URL="http://127.0.0.1:$PORT"
# Attendre que /health réponde, 10 secondes au plus
for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done

# Le brouillon de la section 3 : ses textes de questions disent en_CA, là où XML veut en-CA
sed 's/<d:Text xml:lang="en">/<d:Text xml:lang="en_CA">/' tests/fixtures/lfs_lifecycle.xml > draft.xml
for path in tests/fixtures/lfs_codebook.xml tests/fixtures/lfs_lifecycle.xml tests/fixtures/lfs_cdi.xml draft.xml; do
  curl -s -F "file=@$path" "$URL/validate?max_issues=0" -o result.json
  python -c 'import json, sys; r = json.load(open("result.json")); print(sys.argv[1], r["flavor"], r["valid"], len(r["issues"]))' "$path"
done
```

```text
tests/fixtures/lfs_codebook.xml codebook True 0
tests/fixtures/lfs_lifecycle.xml lifecycle True 0
tests/fixtures/lfs_cdi.xml cdi True 0
draft.xml lifecycle False 8
```

`max_issues=0` demande tous les problèmes. Chaque réponse a le statut
200, valide ou non : le script lit donc `valid`. Le serveur a choisi
le bon schéma pour chaque saveur, comme le ferait `ddigraph validate`.
Le brouillon a 8 problèmes, un par texte de question : une conceptrice
les corrige tous en écrivant `en-CA`, ou `en`.

**Exercice 2 (O2, O3).**

```bash
export DDIGRAPH_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export DDIGRAPH_API_PUBLIC_READS=true
# Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --port "$PORT" > server.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
URL="http://127.0.0.1:$PORT"
# Attendre que /health réponde, 10 secondes au plus
for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done
AUTH="Authorization: Bearer $DDIGRAPH_API_TOKEN"
FILE=file=@tests/fixtures/lfs_cdi.xml

echo "detect, no token: $(curl -s -o /dev/null -w '%{http_code}' -F "$FILE" "$URL/detect")"
echo "load, no token: $(curl -s -o /dev/null -w '%{http_code}' -F "$FILE" "$URL/load?dry_run=true")"
echo "load, token: $(curl -s -o /dev/null -w '%{http_code}' -H "$AUTH" -F "$FILE" "$URL/load?dataset_id=m23-cdi&dry_run=true")"
echo "jobs/unknown, token: $(curl -s -o /dev/null -w '%{http_code}' -H "$AUTH" "$URL/jobs/unknown")"
```

```text
detect, no token: 200
load, no token: 401
load, token: 202
jobs/unknown, token: 404
```

Les lectures publiques n'ouvrent que les points d'accès en lecture.
`/load` exige toujours le jeton : la requête sans jeton reçoit donc
401, et non 403. L'écriture est activée, mais ce client n'a pas prouvé
qu'il pouvait s'en servir. Le serveur répond 404 pour une tâche qu'il
ne connaît pas.

**Exercice 3 (O4).**

```python
import duckdb
import pyarrow.ipc

import ddigraph

ddigraph.export("tests/fixtures/lfs_cdi.xml", "m23-cdi-arrow", format="arrow", dataset_id="m23-cdi")
nodes = pyarrow.ipc.open_file("m23-cdi-arrow/nodes.arrow").read_all()
rows = duckdb.sql(
    "SELECT node_label, count(*) FROM nodes GROUP BY node_label ORDER BY node_label LIMIT 3"
)
for row in rows.fetchall():
    print(row)
```

```text
('CDIAgent', 1)
('CDICategory', 21)
('CDICode', 21)
```

L'agent est le National Statistics Office. Les 21 codes des 5 listes
de codes de l'enquête désignent chacun une de ses 21 catégories.
`ddigraph.export` est la forme Python de `ddigraph export`. DuckDB
trouve la table par la variable Python `nodes`, et lit les colonnes
Arrow sur place, sans copie ni conversion.

**Exercice 4 (O4, O5).**

```python
import pyarrow.flight as flight
import pyarrow.ipc

import ddigraph
from ddigraph import ir
from ddigraph.flight import server, ticket
from ddigraph.store import Store

path = "tests/fixtures/lfs_codebook.xml"
store = Store("m23-store")
store.write("m23-codebook", ir.parse(path, dataset_id="m23-codebook"), memory_limit=2**26)
running = server(store, port=0)
client = flight.connect(f"grpc://127.0.0.1:{running.port}")
served = client.do_get(flight.Ticket(ticket("m23-codebook", None, "nodes"))).read_all()
running.shutdown()

ddigraph.export(path, "m23-arrow", format="arrow", dataset_id="m23-codebook")
exported = pyarrow.ipc.open_file("m23-arrow/nodes.arrow").read_all()
print(served.num_rows, "rows over Flight,", exported.num_rows, "rows in the file")
print("equal:", served.equals(exported))
```

```text
80 rows over Flight, 80 rows in the file
equal: True
```

Une partie lue en entier est la table que l'export écrit pour le même
graphe, ligne pour ligne et type pour type. Un client peut donc passer
des fichiers à Flight, ou l'inverse, sans changer sa façon de lire les
tables.

### Quiz

**Question 1 (O1) : vous envoyez un fichier DDI invalide à `/validate`. Que recevez-vous ?**

**C.** Le contrôle a fonctionné ; sa réponse est « invalide ». Le
serveur répond donc 200, et le résultat dit `valid: false`. A est
tentant, mais 400 signifie que la requête elle-même était fautive,
par exemple un XML qui ne s'analyse même pas. Un script doit lire
`valid`, pas le statut.

**Question 2 (O2) : aucun `DDIGRAPH_API_TOKEN` n'est défini. Un client envoie `POST /load` avec un fichier valide. Que se passe-t-il ?**

**B.** Sans jeton, impossible de savoir qui a le droit d'écrire :
le serveur désactive donc `/load`, `/bootstrap` et `/jobs`. 401 (C)
est la réponse quand un jeton est défini et que le client n'en a
envoyé aucun, ou un faux. A laisserait écrire dans votre base
quiconque atteint le serveur.

**Question 3 (O3) : un client envoie un fichier de 500 Mo, et `DDIGRAPH_API_MAX_UPLOAD_MB` vaut 100. Quand reçoit-il son 413 ?**

**B.** Le serveur lit d'abord l'en-tête `Content-Length`, et refuse
un corps trop gros avant de le lire. Cela garde les gros fichiers
hors de son disque. Un client qui n'indique aucune taille est coupé
dès que le corps dépasse la limite. A laisserait un client remplir
le disque avant d'être refusé.

**Question 4 (O3) : votre serveur est derrière un mandataire, et tous les clients reçoivent 429 bien trop tôt. Pourquoi ?**

**B.** `ddigraph serve` ignore `X-Forwarded-For`, que n'importe quel
client peut écrire. Derrière un mandataire, tous les clients
partagent sa limite unique. Lancez uvicorn vous-même avec
`--proxy-headers` et l'adresse du mandataire dans
`--forwarded-allow-ips` pour les compter séparément. C est faux :
`/health` ne compte jamais.

**Question 5 (O4) : un client demande `/export?format=arrow`. Que se passe-t-il, et pourquoi ?**

**B.** `arrow`, `csv` et `neo4j-import` écrivent chacun un dossier,
et `/export` répond avec un seul fichier. Pour des tables sur le
réseau, l'outil est Flight : il diffuse les deux parties, en Arrow.
A perdrait les relations.

**Question 6 (O5) : pourquoi les tickets d'un vol nomment-ils le numéro de HEAD, comme la génération 1, plutôt que `null` ?**

**B.** Vous lisez les deux parties avec deux appels à `do_get`. Si
HEAD bougeait entre-temps, `null` vous donnerait les nœuds d'une
génération et les relations d'une autre. A est faux : vous pouvez
envoyer `null` vous-même, et il lit HEAD tel qu'il est à ce
moment. Un ticket n'est pas non plus un secret : Flight ne vérifie
aucun client, et c'est pour cela qu'il n'écoute que sur
`127.0.0.1`.

## [Module 24 : Trouver la même variable dans deux jeux de données](module-24-match-scores.md)

### Exercices

**Exercice 1 (O1, O2).**

```bash
ddigraph store add tests/fixtures/lfs_codebook.xml
ddigraph store add tests/fixtures/lfs_lifecycle.xml
ddigraph match lfs_codebook lfs_lifecycle --out first.jsonl
ddigraph match lfs_codebook lfs_lifecycle --out second.jsonl
cmp first.jsonl second.jsonl && echo "same file"
```

```text
Generation 1 of dataset 'lfs_codebook': 80 nodes, 48 relationships
Generation 1 of dataset 'lfs_lifecycle': 87 nodes, 108 relationships
7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in first.jsonl
7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in second.jsonl
same file
```

Les deux fichiers décrivent la même enquête, mais leurs nœuds ont des
identités différentes : un ID Codebook est rattaché à son jeu de
données, et un élément DDI-L a un URN. Le graphe contient donc deux
nœuds pour chaque variable, et `match` trouve les sept paires. La même
graine, sur les mêmes générations, donne le même fichier : `cmp`
n'affiche rien quand deux fichiers sont égaux.

**Exercice 2 (O3).**

```python
from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

store = Store("ddigraph-store")
for dataset in ("lfs_codebook", "lfs_lifecycle"):
    path = f"tests/fixtures/{dataset}.xml"
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for dataset in ("lfs_codebook", "lfs_lifecycle"):
    for chunk in store.read(dataset):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

found = candidates(store, "lfs_codebook", "lfs_lifecycle")
for candidate in sorted(found, key=lambda c: (-c.score, names[c.start])):
    print(f"{candidate.score:.2f}  {names[candidate.start]:8} {names[candidate.end]}")
```

```text
0.77  AGE      AGE
0.77  AGEGRP   AGEGRP
0.77  EDUC     EDUC
0.77  HOURS    HOURS
0.77  ILOSTAT  ILOSTAT
0.77  REGION   REGION
0.77  SEX      SEX
```

Splink apprend des données elles-mêmes combien de fois les autres
paires concordent. Ici, chaque variable a une jumelle exacte, donc
plus de paires tirées au hasard concordent. L'accord semble moins
rare, il compte donc moins, et le même genre de paire obtient un score
plus bas. C'est pourquoi on compare les scores d'un appariement entre
eux, et pas avec ceux d'un autre.

**Exercice 3 (O4).**

Tout seuil au-dessus de 0,02 et jusqu'à 0,07 convient, par exemple
0,05 :

```bash
cp tests/fixtures/lfs_codebook.xml lfs_q3.xml
python - <<'EOF'
from pathlib import Path

text = Path("lfs_q3.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs_q3.xml > /dev/null
ddigraph store add lfs_q4.xml > /dev/null
ddigraph match lfs_q3 lfs_q4 --threshold 0.05 --out candidates.jsonl
```

```text
6 candidates between 'lfs_q3' and 'lfs_q4' in candidates.jsonl
```

Il garde les cinq paires de la section 4 et HOURS avec HRSMAIN : six
paires justes, aucune fausse. Seule SEX avec GENDER est manquée.
Rappelez-vous que vous n'avez pu choisir 0,05 que parce que vous
connaissiez la bonne réponse.

**Exercice 4 (O5).**

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
text = text.replace('name="REGION"', 'name="PROV"')
text = text.replace("Region of residence", "Province of residence")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")

store = Store("ddigraph-store")
for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for chunk in store.read("lfs_q3"):
    for node in chunk.nodes:
        if node.label == "Variable":
            names[node.key] = node.properties["name"].value

found = candidates(store, "lfs_q3", "lfs_q4", threshold=0)
print(sorted({names[c.start] for c in found}))
```

```text
['AGE', 'AGEGRP', 'EDUC', 'HOURS', 'ILOSTAT']
```

REGION et SEX n'ont aucun candidat, même à 0. Le blocage ne les a
jamais comparées : `REGION` et `PROV` n'ont pas les mêmes trois
premières lettres, ni « Region of residence » et « Province of
residence » les mêmes cinq premières. Aucun seuil ne fait revenir une
telle paire. Seule une personne qui connaît l'enquête, ou un regard sur
les questions et les catégories, la trouve.

### Quiz

**Question 1 (O1) : Deux fichiers Codebook ont chacun une variable d'ID `V2`. Vous chargez les deux. Combien de nœuds font les deux variables ?**

**B.** Un ID Codebook n'a de sens que dans son fichier, alors
ddigraph le rattache au jeu de données :
`urn:ddigraph:scoped:lfs_q3:V2` et `urn:ddigraph:scoped:lfs_q4:V2`.
A et C sont tentantes, mais un ID ou un nom seul ne dit pas que deux
choses sont les mêmes. C'est pour cela que `ddigraph match` existe.

**Question 2 (O1) : `ddigraph match` trouve un candidat avec un score de 0,95. Que fait ddigraph des deux nœuds ?**

**C.** Un candidat est une supposition, jamais un fait, même à 0,95.
Une personne, ou une règle de confiance, décide. Vous enregistrez
ensuite la décision dans DDI, comme le dit B, mais à la main, dans
le prochain fichier que vous chargez.

**Question 3 (O2) : Quel champ d'une ligne du fichier des candidats dit de quelles versions des jeux de données il vient ?**

**B.** `generation` contient les HEAD des deux jeux de données. A
est tentante, mais `model` nomme la version de Splink et ses
réglages, pas les données. Après une nouvelle génération, relancez
`match`.

**Question 4 (O3) : Une paire a 0,89 dans un appariement, et une autre paire 0,77 dans un appariement sur d'autres données. Que pouvez-vous dire ?**

**B.** Splink apprend des données de chaque appariement combien de
fois les autres paires concordent. Le même genre de paire peut donc
avoir 0,89 dans l'un et 0,77 dans l'autre, comme l'a montré
l'exercice 2. Comparez les scores au sein d'un même appariement. C
est tentante, mais une paire parfaite obtient rarement 1.

**Question 5 (O4) : Vous baissez le seuil de 0,5 à 0. Que se passe-t-il ?**

**B.** À la section 7, passer de 0,5 à 0 a gardé trois paires de
plus : une juste, deux fausses. D est tentante, mais le seuil ne
fait que filtrer les paires que Splink a déjà comparées. C'est le
blocage qui décide quelles paires il compare.

**Question 6 (O5) : Les variables `SEX` et `GENDER`, libellées Sex of the person et Gender of the person, n'ont aucun candidat, même avec un seuil de 0. Pourquoi ?**

**B.** C'est le blocage. Une paire qu'il ne compare jamais n'est
jamais un candidat, quel que soit le seuil. A est tentante, mais un
seuil de 0 garde toutes les paires comparées, même celles dont le
score vaut 0.

<!-- answer-keys:end -->
