---
description: >-
  Module 4 du cours ddigraph : parcourir un fichier DDI sous forme de nœuds
  et de relations depuis Python, lire ce que contient chaque nœud,
  distinguer les trois genres d'identité, suivre les relations par clé et
  trouver les nœuds provisoires.
---

# Module 4 : Nœuds, relations et identité

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Parcourir un fichier DDI en blocs de nœuds et de relations avec `ddigraph.iter_graph` ou `ddigraph.ir.parse`.
    - **O2.** Nommer les six champs d'un nœud, et dire ce que contient chacun.
    - **O3.** Distinguer les trois genres d'identité, et passer d'une identité à sa forme texte et à sa clé avec `ddigraph.urn`.
    - **O4.** Suivre les relations par leurs clés de départ et d'arrivée, et lire leur `ordinal` et leur `resolution`.
    - **O5.** Trouver les nœuds provisoires, ces nœuds qui remplacent une référence que le fichier ne peut pas résoudre, et dire pourquoi ddigraph les garde.

**Prérequis :** [Module 3](module-03-look-before-you-load.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur.

**Nouveau dans ce module :** `ddigraph.iter_graph`, `ddigraph.ir.parse`, `GraphChunk`, `Node`, `Relationship`, `Text`, `ddigraph.urn`, `Urn`, `Scoped`, `Derived`, nœuds provisoires (*stubs*)

---

## 1. Un seul flux pour trois variantes

Au module 3, une seule commande a pris l'aperçu de trois fichiers très
différents. Cela marche grâce à une fonction sous-jacente :
`ddigraph.ir.parse`. Elle prend un chemin, reconnaît la variante, et donne
la même chose pour les trois : un **flux** de nœuds et de relations. Ce flux
s'appelle l'**IR**, la représentation intermédiaire.

Chaque partie de ddigraph lit ce flux : l'aperçu, les exports, les
validateurs, les écritures en base de données et votre propre code. Aucune
n'a besoin de savoir de quelle variante venait le fichier.

```mermaid
graph LR
    C[Codebook XML] --> P[ir.parse]
    L[Lifecycle XML] --> P
    D[CDI XML] --> P
    P --> V[preview]
    P --> E[export]
    P --> N[Neo4j et autres bases]
    P --> Y[votre code]
```

Ce module porte sur cette dernière flèche.

---

## 2. Parcourir un fichier

`ddigraph.iter_graph`, c'est `ir.parse` avec une valeur par défaut : l'ID
du jeu de données est le nom du fichier. Affichez l'étiquette de type et
l'identité de chaque nœud, pour le questionnaire de l'enquête d'exemple :

<!-- runnable -->

```python
from ddigraph import iter_graph

for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        print(node.label, node.identity)
```

Résultat attendu (87 lignes ; celles du milieu sont coupées ici) :

<!-- output -->

```text
Dataset Scoped(dataset='lfs_lifecycle', local_id=':dataset')
Instrument Urn(agency='example.nso', id='lfs-instrument', version='1')
Sequence Urn(agency='example.nso', id='lfs-main', version='1')
IfThenElse Urn(agency='example.nso', id='if-worked', version='1')
Sequence Urn(agency='example.nso', id='job-search', version='1')
QuestionConstruct Urn(agency='example.nso', id='qc-sex', version='1')
...
Variable Urn(agency='example.nso', id='var-ilostat', version='1')
Variable Urn(agency='example.nso', id='var-hours', version='1')
```

Le premier nœud est le nœud `Dataset`. Chaque flux commence par un tel
nœud. Les autres suivent dans l'ordre du fichier : d'abord le
questionnaire, puis les questions, les listes de codes avec leurs codes et
leurs catégories, les concepts, les univers et, en dernier, les sept
variables.

Le flux arrive en **blocs** (*chunks*). Un bloc est un `GraphChunk` : une
liste de nœuds, `nodes`, et une liste de relations, `relationships`.
Prenez de petits blocs pour les voir :

<!-- runnable -->

```python
from ddigraph import iter_graph

for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml", chunk_size=30):
    print(len(chunk.nodes), "nodes,", len(chunk.relationships), "relationships")
```

Résultat attendu :

<!-- output -->

```text
30 nodes, 0 relationships
30 nodes, 0 relationships
27 nodes, 30 relationships
0 nodes, 30 relationships
0 nodes, 30 relationships
0 nodes, 18 relationships
```

Chaque bloc contient au plus `chunk_size` nœuds et au plus `chunk_size`
relations. Les 87 nœuds viennent d'abord, puis les 108 relations. Les
blocs gardent la mémoire stable : ddigraph lit d'abord tout le fichier, en
triant sur disque au-delà d'une limite de mémoire, puis donne le graphe un
bloc à la fois. Il ne tient jamais le graphe entier, que le fichier pèse
50 Ko, comme celui-ci, ou 65 Mo. Une écriture en base envoie chaque bloc
en une transaction.

`ir.parse` demande un `dataset_id` pour un fichier Codebook, parce qu'un ID
Codebook n'a de sens qu'à l'intérieur de son jeu de données. Sans lui, il
s'arrête avec
`ValueError: ... a Codebook file needs a dataset_id, to scope its IDs`.
`iter_graph` le remplit avec le nom du fichier.

---

## 3. Ce que contient un nœud

Chaque nœud a les six mêmes champs :

| Champ | Ce qu'il contient |
| ----- | ----------------- |
| `key` | 32 caractères hexadécimaux, uniques dans le graphe. Les relations s'en servent pour nommer leurs extrémités. |
| `label` | Le type du nœud, comme `QuestionItem`. Il devient l'étiquette Neo4j. |
| `identity` | *Quel* objet il est. La clé est calculée à partir d'elle. |
| `properties` | Tout le reste : noms, libellés, textes, agence, version. |
| `provenance` | D'où il vient : le fichier, la variante et la ligne. |
| `unresolved` | Vide sur un vrai nœud. Contient une raison sur un nœud provisoire (section 6). |

Affichez-les pour la question `WORK`, « La semaine dernière, avez-vous
fait un travail rémunéré ou à votre compte, même pendant une heure ? » :

<!-- runnable -->

```python
from ddigraph import iter_graph

for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        if node.label == "QuestionItem" and node.properties["name"] == "WORK":
            print("key       ", node.key)
            print("label     ", node.label)
            print("identity  ", node.identity)
            print("properties", sorted(node.properties))
            print("provenance", node.provenance)
            print("unresolved", node.unresolved)
            print("text      ", node.properties["question_text"])
```

Résultat attendu :

<!-- output -->

```text

```

Une propriété texte, comme `label` ou `question_text`, est un `Text` : la
chaîne dans `value`, et sa langue dans `lang`, que donne l'attribut
`xml:lang` du fichier. Ce fichier écrit `xml:lang="en"` : `lang` vaut donc
`'en'`. Un fichier qui ne nomme aucune langue donne `None`. Prenez
`.value` pour obtenir la chaîne seule. Le `response_type` vaut `code` : la
réponse est un code d'une liste de codes, ici « Yes or no » (oui ou non).

---

## 4. L'identité

Une identité est un **objet**, pas une chaîne, parce qu'il en existe trois
genres, et que chacun a plusieurs parties :

| Genre | Employé pour | Forme texte |
| ----- | ------------ | ----------- |
| `Urn` | Un objet DDI-L, ou un objet CDI qui a un URN DDI | `urn:ddi:example.nso:q-work:1` |
| `Scoped` | Un élément Codebook qui a un ID, un autre identifiant CDI, et chaque nœud `Dataset` | `urn:ddigraph:scoped:lfs_codebook:V1` |
| `Derived` | Un élément sans ID propre | `urn:ddigraph:derived:...` |

- Un **URN DDI** est mondial : la même agence, le même ID et la même
  version nomment le même objet dans tous les fichiers.
- Un ID **limité** (*scoped*) n'est unique qu'à l'intérieur d'un jeu de
  données : le jeu de données fait donc partie de l'identité.
- Une identité **dérivée** nomme un élément qui n'a pas d'ID. Elle est
  faite de la clé du nœud qui le contient, de son rôle dans ce nœud (comme
  `concept`), d'une empreinte de son contenu, et d'un compteur des
  éléments identiques qui le précèdent. Ajouter un élément à un fichier ne
  change donc la clé d'aucun autre nœud.

`ddigraph.urn` passe d'une identité à sa forme texte avec `text`, revient
avec `parse`, et en tire une clé avec `key` :

<!-- runnable -->

```python
from ddigraph import urn

question = urn.Urn("example.nso", "q-work", "1")
print(urn.text(question))
print(urn.key(question))
print(urn.parse("urn:ddi:example.nso:q-work:1") == question)

variable = urn.Scoped("LFS 2025:Q3", "V1")
print(urn.text(variable))
```

Résultat attendu :

<!-- output -->

```text
urn:ddi:example.nso:q-work:1
5aa45158348ca4b8ceba45a593fe3657
True
urn:ddigraph:scoped:LFS%202025%3AQ3:V1
```

La clé est la même que la `key` de la question à la section 3, sans lire
aucun fichier : c'est une empreinte (BLAKE3) de la forme texte. Chaque
partie de la forme texte est **encodée en pourcentage** : une espace
devient `%20` et un deux-points `%3A`. Deux identités différentes n'ont
donc jamais la même forme texte.

!!! note "Cette règle est prouvée"
    « Jamais » est un mot fort, alors cette règle a une preuve, pas
    seulement des tests. Les tests essaient beaucoup d'identités. Une
    preuve les couvre toutes. La preuve est écrite en Lean, un langage
    pour vérifier des preuves par ordinateur. Elle montre que si deux
    identités ont la même forme texte, c'est la même identité.
    [Preuves](../advanced/proofs.md) dit ce qui est prouvé, et ce que la
    preuve laisse de côté.

Une identité dérivée montre ses parties. Dans le fichier Codebook de
l'enquête, le concept « Demographic characteristics » n'a pas d'ID : il
est donc nommé par la variable qui le contient.

<!-- runnable -->

```python
from ddigraph import iter_graph, urn

for chunk in iter_graph("tests/fixtures/lfs_codebook.xml"):
    for node in chunk.nodes:
        if node.label == "Concept" and node.properties["name"] == "Demographic characteristics":
            print(node.identity)
print(urn.key(urn.Scoped("lfs_codebook", "V1")))
```

Résultat attendu :

<!-- output -->

```text
ca3caae6b7f152c4f2ce6ad8640cc234
```

Il y en a trois. Le DDI-Codebook ne permet pas de réutiliser un concept :
le fichier réécrit donc « Demographic characteristics » dans chacune des
variables `SEX`, `AGE` et `AGEGRP`. Les trois partagent un
`content_hash`, parce que leur texte est le même, mais chacune a sa propre
`parent_key` : ce sont donc trois nœuds. La première `parent_key` est la
clé de la variable `V1`, `SEX`, comme le montre la dernière ligne. Le
fichier DDI-L écrit le concept une seule fois, avec un URN, et donne un
seul nœud. La page [Identité des nœuds](../user-guide/identity.md) donne
toutes les règles.

!!! warning "Employez la clé"
    Il est tentant de bâtir sa propre clé à partir d'une *partie* de
    l'identité, comme le seul `ddi_id`. Cela échoue sans bruit : tous les
    nœuds qui partagent cette partie tombent sur une même clé, et leurs
    propriétés se fondent. Vous obtenez moins de nœuds qu'au départ, sans
    aucune erreur. `node.key` vient de l'identité entière : employez-la.

---

## 5. Les relations

Une relation a un type et deux extrémités. Chaque extrémité est la clé d'un
nœud : le code garde donc le nom de chaque nœud au fil du flux. Un nœud
sans nom, comme le nœud `Dataset`, garde son étiquette. Le fichier compte
108 relations : le code n'affiche donc que celles du déroulé du
questionnaire.

<!-- runnable -->

```python
from ddigraph import iter_graph

names = {}
for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        names[node.key] = node.properties.get("name", node.label)
    for edge in chunk.relationships:
        if edge.type in ("HAS_ENTRY_POINT", "HAS_CONSTRUCT", "THEN", "ELSE"):
            start, end = names[edge.start], names[edge.end]
            print(f"({start})-[:{edge.type}]->({end})", edge.ordinal, edge.resolution)
```

Résultat attendu :

<!-- output -->

```text
(Text(value='Main sequence', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='SEX', lang='en')) 0 exact
(Text(value='Main sequence', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='AGE', lang='en')) 1 exact
(Text(value='Main sequence', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='REGION', lang='en')) 2 exact
(Text(value='Main sequence', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='EDUC', lang='en')) 3 exact
(Text(value='Main sequence', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='WORK', lang='en')) 4 exact
(Text(value='Main sequence', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='Worked last week?', lang='en')) 5 exact
(Text(value='LFS questionnaire', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='Main sequence', lang='en')) 0 exact
(Text(value='Job search', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='LOOK', lang='en')) 0 exact
(Text(value='Job search', lang='en'))-[:HAS_CONSTRUCT]->(Text(value='AVAIL', lang='en')) 1 exact
(Dataset)-[:HAS_ENTRY_POINT]->(Text(value='LFS questionnaire', lang='en')) None exact
(Text(value='Worked last week?', lang='en'))-[:ELSE]->(Text(value='Job search', lang='en')) None exact
(Text(value='Worked last week?', lang='en'))-[:THEN]->(Text(value='HOURS', lang='en')) None exact
```

C'est le questionnaire du module 3, devenu des objets que l'on peut
manipuler. La séquence principale pose `SEX`, `AGE`, `REGION`, `EDUC` et
`WORK`. Puis le choix « Worked last week? » (a travaillé la semaine
dernière ?) envoie une personne qui a travaillé vers `HOURS`, et toutes
les autres vers les questions de recherche d'emploi, `LOOK` et `AVAIL`.
Une relation a deux champs de plus :

- **`ordinal`** est la place de la relation dans une liste ordonnée, à
  partir de 0 : les constructions d'une séquence, les codes d'une liste de
  codes. Il vaut `None` sur une relation dont l'ordre n'a pas de sens,
  comme `THEN` et `ELSE`.
- **`resolution`** dit comment une référence a trouvé son extrémité.
  `exact` veut dire qu'elle a trouvé la version qu'elle nommait. La
  relation du `Dataset` vient du `<TopLevelReference>` du fichier, qui
  nomme le questionnaire : elle est donc `exact` elle aussi. Une relation
  qui ne vient d'aucune référence vaut `None`, comme le montre
  l'exercice 3.

Les relations n'arrivent pas dans l'ordre du fichier. Elles viennent après
les nœuds, dans un ordre trié fixe : le même fichier donne donc toujours le
même flux. Ici, les relations de la séquence principale viennent avant
celle du questionnaire lui-même.

Ce fichier est en DDI 3.3, qui donne un ID à chaque code. Un code est donc
un nœud lui aussi, et le chemin d'une liste de codes à une catégorie
compte deux étapes :
`(CodeList)-[:CONTAINS]->(Code)-[:HAS_CATEGORY]->(Category)`. En DDI 3.1,
un code n'a pas d'ID propre : sa catégorie dépend donc de la liste de
codes, `(CodeList)-[:HAS_CATEGORY]->(Category)`.
Le [module 5](module-05-query-in-memory.md) interroge les deux formes.

---

## 6. Les nœuds provisoires

Une référence peut nommer un objet que le fichier ne contient pas, comme
une liste de codes rangée dans un autre fichier. ddigraph garde quand même
la relation. Elle aboutit à un **nœud provisoire** (*stub*) : un nœud dont le
champ `unresolved` contient la raison. Les fichiers de l'enquête
d'exemple n'en ont aucun : chaque référence y trouve son objet. Cette
section emploie donc `ir_cdi_valid.xml`, un petit fichier de test DDI-CDI
fait pour avoir deux références cassées. Ce n'est pas une enquête. Il
contient quelques catégories d'activité, dont certaines déclarées à des
versions étranges, que l'analyseur doit résoudre :

<!-- runnable -->

```python
from ddigraph import iter_graph, urn

labels = {}
stubs = set()
for chunk in iter_graph("tests/fixtures/ir_cdi_valid.xml"):
    for node in chunk.nodes:
        labels[node.key] = node.label
        if node.unresolved is not None:
            stubs.add(node.key)
            print(node.label, urn.text(node.identity), node.unresolved)
    for edge in chunk.relationships:
        if edge.end in stubs:
            print(f"({labels[edge.start]})-[:{edge.type}]->(stub {labels[edge.end]})")
```

Résultat attendu :

<!-- output -->

```text
CDICategory urn:ddi:example.org:cat-unemployed:2.0 version_not_in_file
CDICode urn:ddi:example.org:code-3:1 not_in_file
(CDICodeList)-[:HAS_CODE]->(stub CDICode)
(CDICode)-[:DENOTES]->(stub CDICategory)
```

Les deux dernières lignes sont les relations qui aboutissent aux
nœuds provisoires. La liste de codes nomme toujours son troisième code, et le
deuxième code désigne toujours sa catégorie. Les raisons disent pourquoi
chaque extrémité manque :

- `not_in_file` : aucun objet de cette agence et de cet ID n'est dans le
  fichier.
- `version_not_in_file` : le fichier contient `cat-unemployed`, mais pas
  la version `2.0` que demande la référence.

Un nœud provisoire porte l'identité que donnait la référence. Quand un
chargement ultérieur apporte le vrai objet, il complète donc le nœud provisoire
sur place, et la relation est déjà là. Supprimer la relation ferait perdre
le fait même que le lien existe. Dans Neo4j, un nœud provisoire porte aussi
l'étiquette `Unresolved` : on peut donc les lister.
La page [Identité des nœuds](../user-guide/identity.md#les-noeuds-provisoires) donne les
détails.

---

## 7. Pourquoi l'ordre compte

Le flux respecte une règle : **une relation vient après ses deux
extrémités**, dans son propre bloc ou dans un bloc précédent. Chaque nœud
vient une seule fois.

Pour votre code, la règle veut dire : **traitez les nœuds d'un bloc avant
ses relations, et gardez ce dont vous avez besoin sur chaque nœud.** Vous
ne rencontrerez jamais une relation dont vous n'avez pas vu l'extrémité.
C'est pourquoi le dictionnaire `names` de la section 5 contient toujours la
clé qu'il cherche.

---

## Exercices

!!! example "Mise en situation"
    Votre équipe veut un petit rapport sur le contenu d'un fichier DDI,
    sans installer de base de données. Vous l'écrivez en Python simple, à
    partir du flux.

**Exercice 1 (O1, O2).** Comptez les nœuds et les relations de
`tests/fixtures/lfs_codebook.xml`, sans `ddigraph preview`. Affichez les
totaux, puis les cinq types de nœuds les plus fréquents.

Résultat attendu :

```text
80 nodes, 48 relationships
  DDIGenericIdentifiable   26
  Category                 21
  Variable                 7
  Concept                  7
  Question                 5
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 2 (O3).** Lisez `tests/fixtures/lfs_codebook.xml` avec
`ir.parse`, sous le jeu de données `lfs_2025q3`. Comptez ses identités par
genre. Puis vérifiez, pour chaque nœud, que `urn.key` de son identité égale
sa `key`, et que `urn.parse` relit sa forme texte.

Résultat attendu :

```text
[('Derived', 65), ('Scoped', 15)]
True
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 3 (O4).** Dans `tests/fixtures/lfs_lifecycle.xml`, la liste
de codes « Labour force status (ILO) » (situation d'activité, BIT),
`cl-ilo`, contient ses trois codes dans l'ordre, par des relations
`CONTAINS`. Affichez l'`ordinal` de chacune, l'URN de son départ, l'URN de
son arrivée, et sa `resolution`.

Résultat attendu :

```text
0 urn:ddi:example.nso:cl-ilo:1 -> urn:ddi:example.nso:code-ilo-1:1 None
1 urn:ddi:example.nso:cl-ilo:1 -> urn:ddi:example.nso:code-ilo-2:1 None
2 urn:ddi:example.nso:cl-ilo:1 -> urn:ddi:example.nso:code-ilo-3:1 None
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 4 (O4, O5).** Relisez le fichier de test
`tests/fixtures/ir_cdi_valid.xml` de la section 6, avec
`resolve="latest-declared"`. Affichez les nœuds provisoires, puis chaque relation
`DENOTES` avec sa `resolution`. Quel nœud provisoire a disparu, et pourquoi ?

Résultat attendu :

```text
stub urn:ddi:example.org:code-3:1 not_in_file
urn:ddi:example.org:code-1:1 -> urn:ddi:example.org:cat-employed:1 exact
urn:ddi:example.org:code-2:1 -> urn:ddi:example.org:cat-unemployed:1.10 latest-declared
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

---

## Quiz

???+ question "Question 1 (O2) : Quel champ d'un nœud indique le fichier et la ligne d'où il vient ?"
    **A.** `identity`

    **B.** `properties`

    **C.** `provenance`

    **D.** `key`

    ??? success "Réponse"
        **C.** `provenance` contient le fichier source, la variante et la
        ligne. L'identité (A) dit quel objet est le nœud, pas où il a été
        lu.

???+ question "Question 2 (O3) : Deux fichiers Codebook, pour deux trimestres de l'Enquête sur la population active, ont chacun une variable d'ID `V1`. Vous les lisez sous les jeux de données `lfs_2025q2` et `lfs_2025q3`. Combien de nœuds `V1` obtenez-vous ?"
    **A.** Un, parce que les ID sont égaux.

    **B.** Deux, parce qu'un ID Codebook est limité à son jeu de données.

    **C.** Aucun : ddigraph refuse le second fichier.

    **D.** Un, avec les propriétés du second fichier.

    ??? success "Réponse"
        **B.** Leurs identités sont `urn:ddigraph:scoped:lfs_2025q2:V1`
        et `urn:ddigraph:scoped:lfs_2025q3:V1` : leurs clés diffèrent. Les
        fichiers Codebook réemploient souvent des ID comme `V1`, pour la
        même variable ou pour une autre, et rien dans le fichier ne dit
        laquelle. A serait juste pour un URN DDI, qui est le même dans tous
        les jeux de données.

???+ question "Question 3 (O3) : Un collègue indexe les nœuds sur le seul `ddi_id`, pour gagner du temps. Qu'est-ce qui tourne mal ?"
    **A.** Rien : `ddi_id` est unique dans tous les fichiers.

    **B.** Le code est plus lent.

    **C.** Les nœuds qui partagent un ID, comme deux versions d'une même question, tombent sur une même clé et se fondent, sans erreur.

    **D.** Python lève une `KeyError`.

    ??? success "Réponse"
        **C.** Une partie d'identité n'est pas unique : des versions, des
        agences et des jeux de données peuvent partager un ID. La fusion
        est silencieuse, et c'est ce qui la rend dangereuse. `node.key`
        vient de l'identité entière.

???+ question "Question 4 (O4) : Votre code lit d'abord les relations d'un bloc, puis ses nœuds. Que peut-il se passer ?"
    **A.** Rien : l'ordre à l'intérieur d'un bloc ne compte pas.

    **B.** Une relation peut nommer une extrémité dont le nœud vient plus loin dans le même bloc : la recherche par clé échoue alors.

    **C.** ddigraph lève une erreur.

    **D.** Les relations arrivent vides.

    ??? success "Réponse"
        **B.** Le flux promet qu'une relation vient après ses deux
        extrémités, dans son propre bloc ou dans un bloc précédent. Si vous
        lisez les relations d'abord, les extrémités du même bloc ne sont
        pas encore dans votre dictionnaire. Traitez les nœuds d'abord.

???+ question "Question 5 (O5) : Une question fait référence à une liste de codes rangée dans un autre fichier. Que fait ddigraph ?"
    **A.** Il supprime la référence, puisque la liste de codes manque.

    **B.** Il s'arrête sur une erreur.

    **C.** Il garde la relation, qui aboutit à un nœud provisoire de raison `not_in_file`. Un chargement ultérieur de l'autre fichier complète le nœud provisoire.

    **D.** Il télécharge l'autre fichier.

    ??? success "Réponse"
        **C.** Le nœud provisoire garde le lien et l'identité que donnait la
        référence. A est tentant, mais supprimer la relation ferait perdre
        le fait même que la question utilise une liste de codes.

???+ question "Question 6 (O1) : Pourquoi `iter_graph` peut-il lire un fichier de 65 Mo sans tenir tout le graphe en mémoire ?"
    **A.** Il ne lit que le début du fichier.

    **B.** Il trie sur disque au-delà d'une limite de mémoire, puis donne le graphe un bloc à la fois.

    **C.** Il compresse le graphe.

    **D.** Il écrit le graphe dans Neo4j au fil de la lecture.

    ??? success "Réponse"
        **B.** Le flux est un générateur de blocs. Votre code ne garde que
        ce dont il a besoin, comme une étiquette par clé. A est faux :
        ddigraph lit tout le fichier, parce qu'une relation peut désigner
        un objet qui vient plus loin dans le fichier.

---

## Vérifiez vos acquis

- [ ] Je sais parcourir un fichier DDI en blocs de nœuds et de relations avec `iter_graph` ou `ir.parse`. (O1)
- [ ] Je sais nommer les six champs d'un nœud et dire ce que contient chacun. (O2)
- [ ] Je sais distinguer les trois genres d'identité, et obtenir une forme texte et une clé avec `ddigraph.urn`. (O3)
- [ ] Je sais suivre les relations par leurs clés de départ et d'arrivée, et lire leur `ordinal` et leur `resolution`. (O4)
- [ ] Je sais trouver les nœuds provisoires et dire pourquoi ddigraph les garde. (O5)

---

Suivant : [Module 5 : Interroger le graphe en mémoire](module-05-query-in-memory.md)
