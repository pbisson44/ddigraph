---
description: >-
  Module 3 du cours ddigraph : inspecter un fichier DDI inconnu avec
  ddigraph preview, lire sa forme à partir des décomptes, vérifier des
  identités d'exemple, et le dessiner en Mermaid ou en page HTML.
---

# Module 3 : Regarder avant de charger

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Lancer `ddigraph preview` sur un fichier inconnu, et lire ses décomptes de nœuds et de relations.
    - **O2.** Reconnaître la variante d'un fichier à la forme de son aperçu.
    - **O3.** Afficher des identités d'exemple avec `--limit`, et vérifier que les bonnes choses ont été lues.
    - **O4.** Dessiner la forme en diagramme Mermaid avec `--format mermaid`, et écrire une page à partager avec `--format html -o`.

**Prérequis :** [Module 2](module-02-setup.md)

**Durée :** 30 min en autonomie / 45 min avec instructeur.

**Besoins :** Aucun serveur.

**Nouveau dans ce module :** `ddigraph preview`, `--limit`, `--dataset-id`, `--format mermaid`, `--format html`, `ddigraph.preview()`

---

## 1. Un fichier jamais vu

Quelqu'un vous envoie un fichier DDI de 65 Mo. Que contient-il ?

L'ouvrir dans un éditeur vous en dit très peu : vous voyez le premier écran
de cent mille lignes. Le charger dans une base de données vous en dit
beaucoup, mais il faut d'abord installer la base. Et si ce n'était pas le
bon fichier, ce travail n'aura servi à rien.

`ddigraph preview` comble ce vide. La commande lit le fichier dans un
graphe en mémoire, puis vous dit ce qu'elle a trouvé. Elle ne demande ni
base de données ni extra.

---

## 2. Votre premier aperçu

Prenez l'aperçu du fichier Codebook de l'enquête d'exemple :

<!-- runnable -->

```bash
ddigraph preview tests/fixtures/lfs_codebook.xml
```

Résultat attendu (votre chemin sera différent) :

<!-- output -->

```text
Preview: .../tests/fixtures/lfs_codebook.xml
Nodes: 80   Relationships: 48

Node types
  DDIGenericIdentifiable  26
  Category                21
  Concept                 7
  Variable                7
  Question                5
  Citation                2
  DataCollectionEvent     2
  Organization            2
  Universe                2
  Contributor             1
  Coverage                1
  DataFile                1
  Dataset                 1
  DocumentDescription     1
  Study                   1

Relationships
  (Variable)-[:USES_CATEGORY]->(Category)  21
  (Variable)-[:IN_FILE]->(DataFile)  7
  (Variable)-[:USES_CONCEPT]->(Concept)  7
  (Variable)-[:ASKED_AS]->(Question)  5
  (Citation)-[:DESCRIBES]->(Dataset)  2
  (Organization)-[:ASSOCIATED_WITH]->(Dataset)  2
  (Contributor)-[:CONTRIBUTES_TO]->(Dataset)  1
  (Coverage)-[:COVERS]->(Dataset)  1
  (Study)-[:DESCRIBES]->(Dataset)  1
  (Variable)-[:IN_UNIVERSE]->(Universe)  1
```

Lisez-le en trois parties :

- **Les totaux.** Le fichier donne 80 nœuds et 48 relations.
- **Les types de nœuds.** Chaque nœud a un **type**, qu'on appelle aussi
  son **étiquette**, comme `Variable`. La liste compte les nœuds de chaque
  type, du plus nombreux au moins nombreux.
- **Les relations.** Chaque ligne est une **forme** de relation : le type
  de départ, le type de la relation et le type d'arrivée, puis le nombre
  de relations de cette forme. `(Variable)-[:IN_FILE]->(DataFile)  7`
  veut dire que sept variables désignent un fichier de données. Vous avez
  écrit ces sept relations à la main dans l'exercice 3 du module 1.

Lisez cela comme un résumé de la *forme*, pas du contenu. Remarquez ce que
l'aperçu ne fait pas : il ne dessine pas 80 boîtes. Une vraie enquête
compte des dizaines de milliers de nœuds, et une boîte pour chacun est une
image de rien. Le regroupement par type est ce qui fait tenir la réponse
sur un écran.

---

## 3. Ce que dit la forme

Trois choses ressortent de cette sortie.

**`DDIGenericIdentifiable` est le type le plus nombreux.** C'est le
fourre-tout des éléments DDI pour lesquels ddigraph n'a pas de type
particulier. Le voir en tête veut dire que le fichier emploie beaucoup de
ces éléments. Ce n'est pas une erreur, mais cela vous dit où le détail est
mince.

**Il y a un seul nœud `Dataset`.** Chaque fichier en donne exactement un.
Il représente le fichier lui-même, et l'étude et ses citations le décrivent
(`DESCRIBES`). Quand vous chargez le fichier dans une base de données,
chaque autre nœud reçoit en plus une relation `IN_DATASET` vers lui, qui
note d'où vient le nœud. Cette relation appartient au chargement, pas au
fichier : l'aperçu ne la compte donc pas. C'est pourquoi beaucoup des 80
nœuds n'ont aucune relation dans cette liste.

**Les relations partent des variables.** Une variable utilise des
catégories et un concept, provient d'une question et se trouve dans un
fichier de données. Les 21 catégories sont les réponses de cinq variables
codées, comme « Male » et « Female » pour `SEX`. Seules 5 des 7 variables
ont été posées comme question : `AGEGRP` et `ILOSTAT` sont calculées à
partir d'autres réponses. Seule `HOURS` nomme son propre univers, les
personnes occupées, parce qu'il est plus étroit que celui de l'étude. Les
variables sont le centre. C'est la marque d'un fichier Codebook. Comparez
avec la même enquête en fichier Lifecycle :

<!-- runnable -->

```bash
ddigraph preview tests/fixtures/lfs_lifecycle.xml
```

Résultat attendu :

<!-- output -->

```text
Preview: .../tests/fixtures/lfs_lifecycle.xml
Nodes: 87   Relationships: 108

Node types
  Category           23
  Code               23
  QuestionConstruct  8
  QuestionItem       8
  Variable           7
  CodeList           6
  Concept            5
  Sequence           2
  Universe           2
  Dataset            1
  IfThenElse         1
  Instrument         1

Relationships
  (Code)-[:HAS_CATEGORY]->(Category)  23
  (CodeList)-[:CONTAINS]->(Code)  23
  (Variable)-[:REFERENCES_QUESTION]->(QuestionItem)  9
  (QuestionConstruct)-[:REFERENCES_QUESTION]->(QuestionItem)  8
  (QuestionItem)-[:USES_CONCEPT]->(Concept)  8
  (Sequence)-[:HAS_CONSTRUCT]->(QuestionConstruct)  7
  (Variable)-[:IN_UNIVERSE]->(Universe)  7
  (Variable)-[:USES_CONCEPT]->(Concept)  7
  (QuestionItem)-[:USES_CODELIST]->(CodeList)  6
  (Variable)-[:USES_CODELIST]->(CodeList)  5
  (Dataset)-[:HAS_ENTRY_POINT]->(Instrument)  1
  (IfThenElse)-[:ELSE]->(Sequence)  1
  (IfThenElse)-[:THEN]->(QuestionConstruct)  1
  (Instrument)-[:HAS_CONSTRUCT]->(Sequence)  1
  (Sequence)-[:HAS_CONSTRUCT]->(IfThenElse)  1
```

Le nœud `Dataset` désigne l'instrument par `HAS_ENTRY_POINT` : c'est là que
commence la lecture du questionnaire. Ensuite, les relations forment une
chaîne :
`Instrument → Sequence → QuestionConstruct → QuestionItem → CodeList → Code → Category`.
Cette chaîne est le déroulé du questionnaire, écrit en relations. Le
`IfThenElse` est un choix dans ce déroulé : sa relation `THEN` mène à la
question `HOURS`, pour les personnes qui ont travaillé, et sa relation
`ELSE` à la séquence de recherche d'emploi, pour toutes les autres.

Deux autres choses diffèrent du fichier Codebook. Les variables renvoient
aux questions : 9 relations pour 7 variables, car `ILOSTAT` provient de
trois questions. Et il y a 5 nœuds `Concept`, pas 7. Le fichier Codebook
répète « Demographic characteristics » dans chacune de trois variables : il
donne donc trois nœuds. Le DDI-L écrit le concept une seule fois, et les
variables le désignent. C'est la variante « manifestement un graphe » du
module 1, en quinze lignes de sortie.

---

## 4. Les décomptes ne sont pas une preuve

Les décomptes donnent la forme. Ils ne disent pas que les bonnes choses ont
été lues. Pour cela, demandez des exemples avec `--limit` :

<!-- runnable -->

```bash
ddigraph preview tests/fixtures/lfs_lifecycle.xml --limit 1
```

Résultat attendu :

<!-- output -->

```text
Preview: .../tests/fixtures/lfs_lifecycle.xml
Nodes: 87   Relationships: 108
...
Sample Category
  urn:ddi:example.nso:cat-sex-1:1

Sample Code
  urn:ddi:example.nso:code-sex-1:1

Sample CodeList
  urn:ddi:example.nso:cl-sex:1

Sample Concept
  urn:ddi:example.nso:concept-demography:1

Sample Dataset
  urn:ddigraph:scoped:lfs_lifecycle:%3Adataset

Sample IfThenElse
  urn:ddi:example.nso:if-worked:1

Sample Instrument
  urn:ddi:example.nso:lfs-instrument:1

Sample QuestionConstruct
  urn:ddi:example.nso:qc-sex:1

Sample QuestionItem
  urn:ddi:example.nso:q-sex:1

Sample Sequence
  urn:ddi:example.nso:lfs-main:1

Sample Universe
  urn:ddi:example.nso:universe-persons15:1

Sample Variable
  urn:ddi:example.nso:var-sex:1
```

Les décomptes viennent d'abord, comme avant. Puis chaque type reçoit
jusqu'à un exemple (`--limit 2` en donnerait deux). Chaque exemple est
l'**identité** du nœud, écrite en texte : le nom qui distingue ce nœud de
tous les autres.

- `urn:ddi:example.nso:q-sex:1` est l'URN DDI de la question `SEX` :
  agence, ID et version, comme au module 1.
- `urn:ddigraph:scoped:lfs_lifecycle:%3Adataset` est le nœud `Dataset`.
  Il est **limité** (*scoped*) à un jeu de données, ici `lfs_lifecycle`,
  qui est par défaut le nom du fichier. `%3A` est la façon d'écrire un
  deux-points à l'intérieur d'une partie d'identité : l'ID propre du nœud
  est donc `:dataset`.

Les exemples semblent justes : la première liste de codes est « Sex », sa
première catégorie est « Male », et la première variable est `SEX`. Si les
exemples semblent faux (vides, répétés ou tronqués), vous avez trouvé un
problème avant d'avoir rien dépensé pour un chargement. Le
[module 4](module-04-nodes-edges-identity.md) explique les identités en
détail.

---

## 5. Le dessiner en diagramme

La sortie par défaut est du texte, parce que vous êtes dans un terminal.
Deux autres formats servent deux autres lecteurs. Le premier est
**Mermaid**, un format texte de diagrammes que GitHub, de nombreux wikis et
ce site savent dessiner :

<!-- runnable -->

```bash
ddigraph preview tests/fixtures/lfs_lifecycle.xml --format mermaid
```

La commande affiche la source du diagramme. Ce site le dessine :

<!-- output -->

```mermaid
graph LR
    Category["Category<br/>23"]
    Code["Code<br/>23"]
    QuestionConstruct["QuestionConstruct<br/>8"]
    QuestionItem["QuestionItem<br/>8"]
    Variable["Variable<br/>7"]
    CodeList["CodeList<br/>6"]
    Concept["Concept<br/>5"]
    Sequence["Sequence<br/>2"]
    Universe["Universe<br/>2"]
    Dataset["Dataset<br/>1"]
    IfThenElse["IfThenElse<br/>1"]
    Instrument["Instrument<br/>1"]
    Code -->|HAS_CATEGORY 23| Category
    CodeList -->|CONTAINS 23| Code
    Variable -->|REFERENCES_QUESTION 9| QuestionItem
    QuestionConstruct -->|REFERENCES_QUESTION 8| QuestionItem
    QuestionItem -->|USES_CONCEPT 8| Concept
    Sequence -->|HAS_CONSTRUCT 7| QuestionConstruct
    Variable -->|IN_UNIVERSE 7| Universe
    Variable -->|USES_CONCEPT 7| Concept
    QuestionItem -->|USES_CODELIST 6| CodeList
    Variable -->|USES_CODELIST 5| CodeList
    Dataset -->|HAS_ENTRY_POINT 1| Instrument
    IfThenElse -->|ELSE 1| Sequence
    IfThenElse -->|THEN 1| QuestionConstruct
    Instrument -->|HAS_CONSTRUCT 1| Sequence
    Sequence -->|HAS_CONSTRUCT 1| IfThenElse
```

Chaque boîte est un type de nœud avec son décompte, et chaque flèche une
forme de relation avec le sien. Collez le texte dans une demande de fusion
ou un ticket, et il s'y affiche aussi en image.

---

## 6. Écrire une page à partager

Le second format est une page HTML unique. Elle ne demande ni connexion
internet ni JavaScript : elle s'ouvre donc encore après un envoi par
courriel.

<!-- runnable -->

```bash
ddigraph preview tests/fixtures/lfs_lifecycle.xml --format html -o preview.html
```

Résultat attendu :

<!-- output -->

```text
Wrote preview.html
```

Ouvrez `preview.html` dans un navigateur web. La page montre les décomptes
en barres, les formes de relations et le même diagramme : les 12 types de
nœuds et les 15 formes de relations du questionnaire, avec `Category` et
`Code` comme barres les plus longues.

[![La page HTML de ddigraph preview pour lfs_lifecycle.xml, ouverte dans un navigateur web](images/preview-html-page.png){ loading=lazy }](images/preview-html-page.png)

`-o` fonctionne aussi avec les autres formats : `--format mermaid -o
shape.mmd` écrit le diagramme dans un fichier. Depuis Python,
`ddigraph.preview()` renvoie le même texte sous forme de chaîne. La
[référence de la CLI](../reference/cli.md#apercu-dun-fichier) décrit chaque
option.

---

## Exercices

!!! example "Mise en situation"
    Un organisme partenaire envoie deux fichiers et vous demande de les
    charger la semaine prochaine. Avant de planifier le chargement, vous
    prenez l'aperçu de chacun, vérifiez de quel genre de fichier il s'agit,
    et en partagez une image avec votre équipe.

**Exercice 1 (O1, O2).** Prenez l'aperçu de `tests/fixtures/lfs_cdi.xml`.
Combien de nœuds et de relations donne-t-il ? Tous les noms de types sauf
un partagent quelque chose que les noms Codebook et Lifecycle n'avaient
pas. Quoi, et pourquoi un outil ferait-il cela ?

Résultat attendu : l'aperçu, puis votre réponse en une ou deux phrases.

??? success "Réponse"
    <!-- runnable -->

    ```bash
    ddigraph preview tests/fixtures/lfs_cdi.xml
    ```

    <!-- output -->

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

**Exercice 2 (O3).** Un collègue chargera `lfs_lifecycle.xml` et
`lfs_codebook.xml` sous le jeu de données `labour`. Prenez l'aperçu de
chacun avec `--limit 1 --dataset-id labour`, et ne gardez que les lignes
d'identité. Quelles identités changent avec l'ID du jeu de données, et
lesquelles ne changent pas ?

Résultat attendu : les identités des deux fichiers.

??? success "Réponse"
    <!-- runnable -->

    ```bash
    ddigraph preview tests/fixtures/lfs_lifecycle.xml --limit 1 --dataset-id labour | grep "urn:"
    echo ---
    ddigraph preview tests/fixtures/lfs_codebook.xml --limit 1 --dataset-id labour | grep "urn:"
    ```

    <!-- output -->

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

**Exercice 3 (O4).** Écrivez la forme de
`tests/fixtures/lfs_correspondence.xml` dans un fichier Mermaid,
`correspondence.mmd`, puis affichez ses trois premières lignes.

Résultat attendu :

```text
Wrote correspondence.mmd
graph LR
    CDIGenericEntity["CDIGenericEntity<br/>19"]
    CDICategory["CDICategory<br/>17"]
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    ddigraph preview tests/fixtures/lfs_correspondence.xml --format mermaid -o correspondence.mmd
    head -n 3 correspondence.mmd
    ```

    <!-- output -->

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

**Exercice 4 (O1, O4).** Depuis Python, affichez le texte Mermaid de
`tests/fixtures/lfs_cdi.xml`, avec `ddigraph.preview()`.

Résultat attendu :

```text
graph LR
    CDICategory["CDICategory<br/>21"]
    ...
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import ddigraph

    print(ddigraph.preview("tests/fixtures/lfs_cdi.xml", format="mermaid"))
    ```

    <!-- output -->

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

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi `ddigraph preview` compte-t-il les nœuds par type au lieu de dessiner chaque nœud ?"
    **A.** Dessiner des nœuds demande une base de données.

    **B.** Un vrai fichier compte des milliers de nœuds, et une boîte pour chacun cacherait la forme.

    **C.** L'aperçu ne sait pas lire l'identité de chaque nœud.

    **D.** Compter est plus rapide que lire le fichier.

    ??? success "Réponse"
        **B.** Regrouper par type garde la réponse sur un écran, quelle
        que soit la taille du fichier. C est faux : `--limit` affiche des
        identités, l'aperçu les lit donc. Et l'aperçu lit tout le fichier
        de toute façon (D).

???+ question "Question 2 (O2) : Un aperçu montre `(Instrument)-[:HAS_CONSTRUCT]->(Sequence)` et `(QuestionItem)-[:USES_CODELIST]->(CodeList)`. De quelle variante est le fichier ?"
    **A.** Codebook

    **B.** Lifecycle

    **C.** CDI

    **D.** Un aperçu ne permet pas de le dire.

    ??? success "Réponse"
        **B.** Un instrument dont les constructions mènent à des questions
        et à des listes de codes, c'est le déroulé du questionnaire d'un
        fichier DDI-L. Les types d'un fichier CDI commenceraient par
        `CDI`, et dans un fichier Codebook les relations partent des
        variables.

???+ question "Question 3 (O1) : Vous chargez un fichier, et Neo4j contient une relation `IN_DATASET` pour chaque nœud. L'aperçu du même fichier n'en compte aucune. Pourquoi ?"
    **A.** L'aperçu a un bogue.

    **B.** `IN_DATASET` note de quel chargement vient un nœud : c'est le chargement qui l'écrit, pas le fichier.

    **C.** L'aperçu cache les relations qui pointent vers le nœud `Dataset`.

    **D.** Les relations `IN_DATASET` n'existent que pour les fichiers Codebook.

    ??? success "Réponse"
        **B.** La relation appartient au chargement. C est tentant, mais
        l'aperçu montre bien des relations vers le nœud `Dataset`, comme
        `(Study)-[:DESCRIBES]->(Dataset)`.

???+ question "Question 4 (O3) : `ddigraph preview tests/fixtures/lfs_codebook.xml --limit 2` affiche `urn:ddigraph:scoped:lfs_codebook:V1`. Qu'est-ce que `lfs_codebook` ?"
    **A.** L'agence qui gère la variable.

    **B.** L'ID du jeu de données, qui vaut par défaut le nom du fichier.

    **C.** Le libellé de la variable.

    **D.** La variante du fichier.

    ??? success "Réponse"
        **B.** Un ID Codebook comme `V1` n'est unique qu'à l'intérieur de
        son fichier : son identité est donc limitée à un jeu de données.
        `--dataset-id` en fixe un autre. Une agence (A) fait partie d'un
        URN DDI, qui commence par `urn:ddi:`.

???+ question "Question 5 (O4) : Vous voulez envoyer un aperçu par courriel à une gestionnaire qui travaille hors ligne et n'a pas ddigraph. Quelle commande convient le mieux ?"
    **A.** `ddigraph preview survey.xml`

    **B.** `ddigraph preview survey.xml --format mermaid`

    **C.** `ddigraph preview survey.xml --format html -o preview.html`

    **D.** `ddigraph preview survey.xml --limit 5`

    ??? success "Réponse"
        **C.** La page HTML est un seul fichier qui s'ouvre dans tout
        navigateur, sans internet ni JavaScript. Mermaid (B) demande un
        outil capable de le dessiner, comme GitHub.

---

## Vérifiez vos acquis

- [ ] Je sais lancer `ddigraph preview` sur un nouveau fichier et lire ses décomptes de nœuds et de relations. (O1)
- [ ] Je sais reconnaître la variante d'un fichier à la forme de son aperçu. (O2)
- [ ] Je sais afficher des identités d'exemple avec `--limit` et vérifier que les bonnes choses ont été lues. (O3)
- [ ] Je sais dessiner la forme en Mermaid et écrire une page HTML avec `--format html -o`. (O4)

---

Suivant : [Module 4 : Nœuds, relations et identité](module-04-nodes-edges-identity.md)
