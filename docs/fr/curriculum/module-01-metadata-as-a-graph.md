---
description: >-
  Module 1 du cours ddigraph : ce que décrivent les métadonnées DDI, leurs
  trois variantes, pourquoi elles forment déjà un graphe, et comment ddigraph
  distingue les variantes.
---

# Module 1 : Ce que sont les métadonnées DDI, et pourquoi un graphe

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Dire ce que décrivent les métadonnées d'une enquête, et pourquoi les données sont difficiles à utiliser sans elles.
    - **O2.** Nommer les trois variantes du DDI, Codebook, Lifecycle et CDI, et l'élément racine de chacune.
    - **O3.** Réécrire les liens d'un extrait de métadonnées DDI sous forme de nœuds et de relations, et dire pourquoi une question sur des chemins convient à un graphe.
    - **O4.** Trouver la référence qui relie deux fragments DDI-L, et écrire l'URN qu'elle désigne.
    - **O5.** Reconnaître la variante d'un fichier avec `ddigraph.detect()` et `ddigraph detect`.

**Prérequis :** Aucun

**Durée :** 30 min en autonomie / 45 min avec instructeur.

**Besoins :** Aucun serveur. Vous pouvez lire ce module avant d'installer quoi que ce soit ; son code s'exécute une fois le [module 2](module-02-setup.md) terminé.

**Nouveau dans ce module :** DDI, Codebook, Lifecycle, CDI, nœud, relation, URN, `ddigraph.detect()`, `ddigraph detect`

---

## 1. Les données ont besoin de métadonnées

Une enquête produit deux choses. La première, ce sont les **données** : des
lignes de réponses, une ligne par personne. La seconde, c'est tout ce qu'il
faut pour donner un sens à ces lignes. Qu'a-t-on demandé, et à qui ? Dans
quel ordre ? Que veut dire chaque code ? Qui a mené l'enquête, et quand ?

Cette seconde partie, ce sont les **métadonnées** : des données sur les
données. Perdez-les, et les données ne sont plus qu'un tableau de chiffres
que personne ne sait lire. Une colonne nommée `EDUC` qui contient la valeur
`3` en dit peu à elle seule. `3`, est-ce un nombre d'années d'école, ou un
niveau ? Les métadonnées disent que `EDUC` demandait « Quel est le plus
haut niveau de scolarité que vous avez terminé ? », que `3` veut dire
« Deuxième cycle du secondaire (CITE 3) », et que la question s'adressait
aux personnes de 15 ans et plus vivant en ménage privé.

Ce cours suit une seule enquête d'exemple du début à la fin : une
**Enquête sur la population active** du troisième trimestre de 2025. Elle
est inventée, mais elle a la forme d'une vraie. Elle interroge les gens sur
leur sexe, leur âge, leur région, leur scolarité et leur travail, et les
classe en personnes occupées, en chômeurs ou en personnes hors de la
population active.

Le **DDI**, Data Documentation Initiative, est une façon normalisée
d'écrire ces métadonnées. Un fichier DDI est un fichier XML. Une alliance
internationale d'archives de données tient la norme à jour, et la plupart
des archives en sciences sociales l'utilisent.

ddigraph lit des fichiers DDI et en fait des graphes. Il n'écrit pas de
DDI. Un outil comme le catalogue d'une archive ou un logiciel de conception
de questionnaires produit le fichier, et ddigraph vous aide à explorer ce
qu'il contient.

---

## 2. Trois variantes du DDI

Le DDI existe sous trois formes, appelées **variantes**. Vous les
rencontrerez toutes les trois dans ce cours.

| Variante | Ce que c'est | Élément racine |
| -------- | ------------ | -------------- |
| **Codebook** (DDI-C 2.x) | La plus ancienne et la plus simple. Tout dépend d'une seule étude. | `<codeBook>` |
| **Lifecycle** (DDI-L 3.x) | Des métadonnées découpées en *fragments* réutilisables qui se référencent. | `<FragmentInstance>` |
| **CDI** (DDI-CDI 1.0) | La plus récente. Elle décrit des données de tous domaines, pas seulement des enquêtes. | Un élément de l'espace de noms CDI, comme `<Wrapper>` |

L'**élément racine** est la balise la plus extérieure d'un fichier XML : la
première qui s'ouvre et la dernière qui se ferme.

Il existe trois variantes parce qu'elles ont été conçues à des époques
différentes pour des usages différents. Les archives détiennent des
fichiers dans les trois, si bien qu'un outil qui n'en lit qu'une atteint
vite ses limites.

---

## 3. Les métadonnées forment déjà un graphe

Regardez ce que disent les métadonnées d'une enquête :

- Une **question** utilise une **liste de codes**.
- Une **liste de codes** contient des **catégories**, comme « Oui » et « Non ».
- Une **variable** porte sur un **concept**, comme « Situation sur le marché du travail ».
- Une **variable** couvre un **univers** : les personnes auxquelles elle
  s'applique, comme « Personnes occupées de 15 ans et plus ».
- Une **variable** provient d'une **question**, ou de plusieurs.
- Une **séquence** contient des **questions**, et les séquences s'imbriquent.

Chaque ligne relie deux choses. Un ensemble de choses et de liens entre
elles, c'est un **graphe**. Dans un graphe, chaque chose est un **nœud**,
et chaque lien une **relation** (on dit aussi une arête). Une relation a un
sens et un type, comme « utilise la liste de codes ».

On peut ranger tout cela dans des tables, et beaucoup le font. Mais les
questions que l'on veut poser portent souvent sur des **chemins** : des
suites de liens.

> Quelles variables remontent à des questions qui utilisent cette liste de codes ?

En SQL, c'est une chaîne de jointures, et sa longueur dépend de la
profondeur d'imbrication des séquences. Il faut connaître cette profondeur
avant d'écrire la requête. Une base de données graphe l'écrit en un seul
motif. En Cypher, le langage de requête de Neo4j, cela donne :

```cypher
MATCH (v:Variable)-[*1..5]->(c:CodeList {ddi_id: 'cl-yesno'})
RETURN v.name
```

`[*1..5]` veut dire « suivre d'une à cinq relations, de n'importe quel
type ». Dans l'enquête d'exemple, une seule variable répond :
`ILOSTAT`, la situation d'activité. Personne n'y répond directement. Elle
est calculée à partir de trois questions :

- `WORK` : « La semaine dernière, avez-vous fait un travail rémunéré ou à
  votre compte, même pendant une heure ? »
- `LOOK` : « Au cours des quatre dernières semaines, avez-vous cherché du
  travail ? »
- `AVAIL` : « Si vous trouviez un emploi, pourriez-vous commencer dans les
  deux prochaines semaines ? »

Une personne qui a travaillé est occupée. Une personne qui n'a pas
travaillé, mais qui a cherché du travail et pourrait commencer, est au
chômage. Toutes les autres sont hors de la population active. Les trois
questions utilisent la même liste de codes « Yes or no » (oui ou non) :

```mermaid
graph LR
    ILOSTAT["Variable<br/>ILOSTAT"] -->|REFERENCES_QUESTION| WORK["Question<br/>WORK"]
    ILOSTAT -->|REFERENCES_QUESTION| LOOK["Question<br/>LOOK"]
    ILOSTAT -->|REFERENCES_QUESTION| AVAIL["Question<br/>AVAIL"]
    WORK -->|USES_CODELIST| YESNO["Code list<br/>Yes or no"]
    LOOK -->|USES_CODELIST| YESNO
    AVAIL -->|USES_CODELIST| YESNO
    YESNO -->|code 1| YES["Category<br/>Yes"]
    YESNO -->|code 2| NO["Category<br/>No"]
```

Suivre un chemin de longueur quelconque : toute la différence est là.
Les graphes ne sont pas toujours plus rapides que les tables. L'intérêt, c'est que la question devient facile à
écrire. Vous écrirez vous-même du Cypher au [module 7](module-07-first-database.md).

!!! note "Quand une table est la bonne réponse"
    Si vous demandez seulement « donne-moi toutes les variables de cette
    étude », une table est plus simple, et c'est elle qu'il faut prendre.
    Un graphe gagne sa place quand les questions intéressantes portent sur
    les *liens*. Dans les métadonnées d'enquête, c'est presque toujours le
    cas.

---

## 4. Comment un fichier DDI-L écrit un lien

Lifecycle est la variante qui *est* le plus clairement un graphe. Chaque
fragment nomme les fragments qu'il désigne. Regardez la question `WORK` du
fichier d'exemple `tests/fixtures/lfs_lifecycle.xml`, l'enquête écrite en
DDI-L. Lancez ceci depuis le dossier que vous clonerez au module 2 :

<!-- runnable -->

```bash
grep -A 2 "did you do any work" tests/fixtures/lfs_lifecycle.xml
```

Résultat attendu :

<!-- output -->

```text
      <d:QuestionText><d:LiteralText><d:Text xml:lang="en">Last week, did you do any work for pay or profit, even for one hour?</d:Text></d:LiteralText></d:QuestionText>
      <d:CodeDomain>
        <r:CodeListReference><r:Agency>example.nso</r:Agency><r:ID>cl-yesno</r:ID><r:Version>1</r:Version><r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference>
```

La première ligne est le texte de la question. La dernière est une
**référence** : elle désigne la liste de codes qui contient les réponses.
Le fichier l'écrit sur une seule ligne. Répartie sur plusieurs lignes, elle
se lit ainsi :

```xml
<r:CodeListReference>
    <r:Agency>example.nso</r:Agency>
    <r:ID>cl-yesno</r:ID>
    <r:Version>1</r:Version>
    <r:TypeOfObject>CodeList</r:TypeOfObject>
</r:CodeListReference>
```

Elle donne trois informations :

- l'**agence**, l'organisme qui gère l'objet : `example.nso`, l'office
  national de la statistique qui mène l'enquête ;
- l'**ID** de l'objet au sein de cette agence : `cl-yesno` ;
- sa **version** : `1`.

La liste de codes déclare les trois mêmes valeurs :

<!-- runnable -->

```bash
grep -B 1 -A 1 "<r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>" tests/fixtures/lfs_lifecycle.xml
```

Résultat attendu :

<!-- output -->

```text
    <l:CodeList isUniversallyUnique="true">
      <r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN><r:Agency>example.nso</r:Agency><r:ID>cl-yesno</r:ID><r:Version>1</r:Version>
      <l:CodeListName><r:String xml:lang="en">Yes or no</r:String></l:CodeListName>
```

Agence, ID et version forment ensemble un **URN** (Uniform Resource Name) :
`urn:ddi:example.nso:cl-yesno:1`. La liste de codes l'écrit en entier,
dans `<r:URN>`. Sous ces lignes, elle contient deux codes : `1` pour
« Yes » (oui) et `2` pour « No » (non). Un URN est unique au monde : des
fragments DDI-L peuvent donc vivre dans des fichiers séparés et se relier
quand même. La quatrième partie de la référence, `TypeOfObject`, dit quel
genre d'objet elle attend.

Les questions `LOOK` et `AVAIL` contiennent la même référence. Le fichier
écrit la liste de codes une seule fois, et trois questions la désignent.
C'est la **réutilisation**, et c'est ce qui fait du DDI-L un graphe plutôt
qu'une liste.

Les deux autres variantes relient les choses à leur manière. Un fichier
Codebook emploie des ID uniques seulement à l'intérieur du fichier : le
`<location fileid="F1"/>` d'une variable désigne le fichier de données dont
l'`ID` est `F1`. Un fichier CDI nomme ses objets par des identifiants, et
les relie par des éléments d'association. ddigraph lit ces trois manières
dans un seul genre de graphe.

---

## 5. Demander à ddigraph la variante d'un fichier

L'élément racine d'un fichier suffit à reconnaître sa variante. ddigraph le
fait pour vous avec `ddigraph.detect()` :

<!-- runnable -->

```python
import ddigraph

for path in (
    "tests/fixtures/lfs_lifecycle.xml",
    "tests/fixtures/lfs_codebook.xml",
    "tests/fixtures/lfs_cdi.xml",
):
    print(path, ddigraph.detect(path))
```

Résultat attendu :

<!-- output -->

```text
tests/fixtures/lfs_lifecycle.xml lifecycle
tests/fixtures/lfs_codebook.xml codebook
tests/fixtures/lfs_cdi.xml cdi
```

Les trois fichiers décrivent la même enquête, chacun dans une variante. La
ligne de commande donne la même réponse, avec le chemin complet du
fichier :

<!-- runnable -->

```bash
ddigraph detect tests/fixtures/lfs_lifecycle.xml
```

Résultat attendu (votre chemin sera différent) :

<!-- output -->

```text
Format: lifecycle
File: .../tests/fixtures/lfs_lifecycle.xml
```

`detect` lit seulement l'élément racine et son espace de noms. Il ne charge
pas le fichier, et il ne regarde pas son nom. Aucune configuration n'est
nécessaire, et vous n'avez rien à deviner.

Un fichier qui n'est pas du XML DDI, comme un fichier Turtle, fait échouer
`detect` avec une erreur qui dit que le fichier n'a pas d'élément racine
XML.

---

## Exercices

!!! example "Mise en situation"
    Un collègue dépose trois fichiers DDI dans un dossier partagé, sans
    aucune note. Avant que quelqu'un ne les charge, on vous demande ce
    qu'est chacun d'eux et comment ses parties se relient.

**Exercice 1 (O2, O5).** Affichez la variante de `lfs_correspondence.xml`,
`reusable_fragments.xml` et `cdi_valid_minimal.xml`, tous dans
`tests/fixtures/`. Affichez le nom de chaque fichier, puis sa variante.

Résultat attendu :

```text
lfs_correspondence.xml cdi
reusable_fragments.xml codebook
cdi_valid_minimal.xml cdi
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    import ddigraph

    for name in ("lfs_correspondence.xml", "reusable_fragments.xml", "cdi_valid_minimal.xml"):
        path = Path("tests/fixtures") / name
        print(name, ddigraph.detect(path))
    ```

    <!-- output -->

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

**Exercice 2 (O4).** Dans `tests/fixtures/lfs_lifecycle.xml`,
l'`Instrument` (le questionnaire) désigne la première chose que rencontre
un répondant, par une `<d:ControlConstructReference>`. Trouvez cette
référence, et écrivez l'URN de l'objet qu'elle désigne.

Résultat attendu : un URN, de la forme `urn:ddi:agence:id:version`.

??? success "Réponse"
    <!-- runnable -->

    ```bash
    grep -n -A 4 "<d:Instrument " tests/fixtures/lfs_lifecycle.xml
    ```

    <!-- output -->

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

**Exercice 3 (O3).** Dans `tests/fixtures/lfs_codebook.xml`, l'enquête
écrite en DDI-Codebook, trouvez quelles variables se trouvent dans le
fichier de données `F1`. Écrivez chaque lien comme une relation, sous la
forme `(V1)-[:IN_FILE]->(F1)`.

Résultat attendu : une relation par variable qui désigne `F1`.

??? success "Réponse"
    <!-- runnable -->

    ```bash
    grep -n -e 'fileDscr ID' -e 'varQnty' -e '<var ID' -e 'fileid' tests/fixtures/lfs_codebook.xml
    ```

    <!-- output -->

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

---

## Quiz

???+ question "Question 1 (O1) : Un fichier de données a une colonne `EDUC` qui contient les valeurs 1 à 5. De quoi avez-vous besoin avant de pouvoir l'utiliser ?"
    **A.** De plus de lignes, pour que les chiffres aient un sens.

    **B.** Des métadonnées : la question posée, le sens de chaque code, et qui a répondu.

    **C.** D'une base de données plus rapide.

    **D.** Seulement du type de la colonne, par exemple « entier ».

    ??? success "Réponse"
        **B.** Les chiffres ne veulent rien dire tant que les métadonnées
        ne disent pas ce qui a été demandé et ce que représente chaque
        code. Le type de données (D) dit que les valeurs sont des nombres
        entiers, pas ce qu'elles signifient.

???+ question "Question 2 (O2) : L'élément racine d'un fichier est `<FragmentInstance>`. De quelle variante s'agit-il ?"
    **A.** Codebook

    **B.** CDI

    **C.** Lifecycle

    **D.** Impossible à dire sans charger le fichier.

    ??? success "Réponse"
        **C.** `<FragmentInstance>` est la racine d'un fichier DDI-L. Pas
        besoin de le charger : l'élément racine suffit, et c'est tout ce
        que lit `ddigraph detect`.

???+ question "Question 3 (O3) : Pourquoi une question comme « quelles variables remontent à cette liste de codes ? » convient-elle mieux à un graphe qu'à des tables ?"
    **A.** Les bases graphe sont toujours plus rapides que les bases SQL.

    **B.** Le nombre de liens entre une variable et une liste de codes varie, et un motif de graphe peut en suivre un nombre quelconque.

    **C.** Les tables ne peuvent pas stocker de liens entre les choses.

    **D.** Les fichiers DDI ne se lisent que sous forme de graphe.

    ??? success "Réponse"
        **B.** La longueur du chemin dépend de la profondeur d'imbrication,
        si bien qu'une chaîne fixe de jointures ne convient pas. Un motif
        comme `[*1..5]` suit autant de relations qu'il le faut. A est
        tentant, mais la vitesse n'est pas l'enjeu : la question devient
        facile à écrire.

???+ question "Question 4 (O4) : Une référence contient l'agence `example.nso`, l'ID `cl-sex` et la version `1`. Quel URN désigne-t-elle ?"
    **A.** `urn:ddi:cl-sex:example.nso:1`

    **B.** `urn:ddi:example.nso:1:cl-sex`

    **C.** `urn:ddi:example.nso:cl-sex:1`

    **D.** `urn:example.nso:cl-sex`

    ??? success "Réponse"
        **C.** Un URN DDI s'écrit `urn:ddi:` puis l'agence, l'ID et la
        version, dans cet ordre. D oublie la version, or deux versions d'un
        même objet sont deux objets différents.

???+ question "Question 5 (O5) : Vous renommez `lfs_lifecycle.xml` en `codebook.xml`, puis vous lancez `ddigraph detect codebook.xml`. Qu'affiche la commande ?"
    **A.** `Format: codebook`, à cause du nouveau nom.

    **B.** `Format: lifecycle`, car l'élément racine n'a pas changé.

    **C.** Une erreur, car le nom et le contenu ne concordent pas.

    **D.** `Format: unknown`.

    ??? success "Réponse"
        **B.** `detect` lit l'élément racine, `<FragmentInstance>`, et
        ignore le nom du fichier. Renommer un fichier ne change pas son
        contenu.

???+ question "Question 6 (O2, O3) : Quelle variante écrit ses liens sous forme d'éléments de référence explicites, chacun avec une agence, un ID et une version ?"
    **A.** Codebook

    **B.** Lifecycle

    **C.** CDI

    **D.** Aucune : le DDI n'a pas de liens.

    ??? success "Réponse"
        **B.** Une référence DDI-L, comme `<r:CodeListReference>`, nomme sa
        cible par agence, ID et version. Codebook relie les choses par des
        ID uniques seulement dans le fichier, et CDI emploie ses propres
        identifiants et des éléments d'association.

---

## Vérifiez vos acquis

- [ ] Je sais dire ce que décrivent les métadonnées d'une enquête, et pourquoi les données sont difficiles à utiliser sans elles. (O1)
- [ ] Je sais nommer les trois variantes du DDI et l'élément racine de chacune. (O2)
- [ ] Je sais réécrire les liens d'un extrait de métadonnées DDI en nœuds et en relations, et dire pourquoi les chemins conviennent à un graphe. (O3)
- [ ] Je sais trouver la référence qui relie deux fragments DDI-L et écrire son URN. (O4)
- [ ] Je sais reconnaître la variante d'un fichier avec `ddigraph.detect()` et `ddigraph detect`. (O5)

---

Suivant : [Module 2 : Préparer votre environnement](module-02-setup.md)
