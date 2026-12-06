---
description: >-
  Module 19 du cours ddigraph : lire un fichier DDI dans trois tables pandas, isoler un type,
  joindre les tables en une table des variables et une table de liste de codes, et écrire du
  CSV et de l'Excel.
---

# Module 19 : pandas

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Lire un fichier DDI dans pandas avec `to_dataframes`, et dire ce que contiennent
      les tables `nodes`, `memberships` et `relationships`.
    - **O2.** Isoler les nœuds d'un type, avec les seules colonnes que ce type utilise, grâce
      à `frames.of(label)`.
    - **O3.** Joindre les tables avec `merge` pour construire une table des variables avec
      leurs questions, et une table des catégories d'une liste de codes.
    - **O4.** Écrire les tables dans des fichiers CSV et dans un classeur Excel, en joignant
      chaque liste en une seule chaîne.

**Prérequis :** [Module 5](module-05-query-in-memory.md)

**Durée :** 35 min en autonomie / 50 min avec instructeur.

**Besoins :** Aucun serveur. L'extra `pandas`, qui installe aussi openpyxl pour Excel (`pip install "ddigraph[pandas]"`).

**Nouveau dans ce module :** `ddigraph.backends.pandas.to_dataframes`, `GraphFrames`,
`frames.nodes`, `frames.memberships`, `frames.relationships`, `frames.of()`,
`DataFrame.merge`, `DataFrame.explode`, `DataFrame.to_csv`, `pd.ExcelWriter`

---

## 1. Un graphe en trois tables

[pandas](https://pandas.pydata.org) est la bibliothèque Python des tableaux de données. Une
table pandas est un **DataFrame** : des lignes et des colonnes nommées, comme dans un
tableur. Utilisez-la quand l'étape suivante est un rapport, un tableur, ou une jointure avec
d'autres données.

Ce module travaille sur l'enquête d'exemple du cours, une Enquête sur la population active
du troisième trimestre de 2025. `tests/fixtures/lfs_codebook.xml` la décrit en DDI-Codebook,
et `tests/fixtures/lfs_lifecycle.xml` en DDI-Lifecycle 3.3.

Un graphe ne tient pas dans une seule table. Un nœud et une relation n'ont pas les mêmes
colonnes, et un nœud peut appartenir à plusieurs jeux de données. `to_dataframes` donne donc
trois tables, dans un objet `GraphFrames` :

- **`nodes`** : une ligne par nœud ;
- **`memberships`** : une ligne par nœud et par jeu de données qui le contient ;
- **`relationships`** : une ligne par relation.

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_codebook.xml")

print("nodes:", frames.nodes.shape)
print("memberships:", frames.memberships.shape)
print("relationships:", frames.relationships.shape)
print()
print(frames.memberships.head(3).to_string(index=False))
print()
print(frames.relationships.head(3).to_string(index=False))
```

Résultat attendu :

<!-- output -->

```text
nodes: (80, 20)
memberships: (79, 5)
relationships: (48, 5)

                             key   dataset_id                          source   flavor line
0159ff8be20b8108129e4e5860656501 lfs_codebook tests/fixtures/lfs_codebook.xml codebook   25
056ea6bea0ae25b08799f86c26c0bb6e lfs_codebook tests/fixtures/lfs_codebook.xml codebook   53
06e55574fc8a2939e1ba7778f7ffbce1 lfs_codebook tests/fixtures/lfs_codebook.xml codebook    6

                           start            type                              end ordinal resolution
06e55574fc8a2939e1ba7778f7ffbce1       DESCRIBES e305dcb613c48db3d612b97dd8a24801    None       None
1b42f30df5c45cd690244c8f530dd342          COVERS e305dcb613c48db3d612b97dd8a24801    None       None
25b8ca1d91e1b13c4124216d9ad56d0d ASSOCIATED_WITH e305dcb613c48db3d612b97dd8a24801    None       None
```

`.shape` donne (lignes, colonnes). Lisez les tables :

- **`nodes`** a 80 lignes, une par nœud, et 20 colonnes. `key` désigne le nœud : 32
  caractères hexadécimaux, les mêmes dans tous les systèmes. `node_labels` donne ses types,
  sous forme de liste. `identity` est son identité sous forme de texte. Les autres colonnes
  sont des propriétés. Chaque type a ses propriétés : la plupart des cellules d'une ligne
  sont donc vides.
- **`memberships`** a 79 lignes : tous les nœuds sauf le nœud Dataset, qui représente le
  fichier. Chaque ligne dit quel jeu de données contient le nœud, et de quels fichier,
  variante et ligne il vient. Elle joue le rôle des relations `IN_DATASET` de Neo4j.
- **`relationships`** a une ligne par relation. `start` et `end` sont des clés de nœuds.
  `ordinal` est la place de la relation dans une liste ordonnée, et `resolution` dit comment
  une référence a trouvé sa cible.

Chaque colonne contient des objets Python, et `None` marque une valeur absente. La page
[pandas](../backends/pandas.md) liste toutes les colonnes.

`node_labels` contient une liste par ligne. Pour compter les nœuds par type, appelez d'abord
`explode()` : il donne une ligne par élément de chaque liste. `value_counts()` les compte
ensuite :

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_codebook.xml")

types = frames.nodes["node_labels"].explode().value_counts().reset_index()
top = types.sort_values(["count", "node_labels"], ascending=[False, True]).head(5)
print(top.to_string(index=False))
```

Résultat attendu :

<!-- output -->

```text
           node_labels  count
DDIGenericIdentifiable     26
              Category     21
               Concept      7
              Variable      7
              Question      5
```

Le tri met les plus grands nombres en tête et départage les égalités par le nom : l'ordre ne
change donc jamais. La recette Neo4j du [module 17](module-17-neo4j-in-depth.md) donne les
mêmes nombres pour ce fichier.

Lisez ces nombres comme une enquête. Les 21 catégories sont les réponses des cinq variables
codées. Il y a 7 concepts, alors que l'enquête n'en a que 5 : DDI-Codebook écrit le concept
à l'intérieur de chaque variable, et « Demographic characteristics » devient donc un nœud
pour chacune de SEX, AGE et AGEGRP. DDI-Lifecycle donnerait un seul nœud de concept,
réutilisé trois fois.

## 2. Un type à la fois

`frames.nodes` contient toutes les colonnes qu'utilise au moins un type. `frames.of(label)`
garde les lignes d'un type, et retire chaque colonne vide pour toutes ces lignes :

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_codebook.xml")

variables = frames.of("Variable").sort_values("ddi_id")
print(variables.columns.tolist())
print(variables[["ddi_id", "name", "label", "question_text"]].to_string(index=False))
```

Résultat attendu :

<!-- output -->

```text
['key', 'node_labels', 'identity', 'dataset_id', 'ddi_id', 'label', 'name', 'question_text']
ddi_id    name                              label                                               question_text
    V1     SEX                  Sex of the person                                           What is your sex?
    V2     AGE             Age in completed years                    What was your age on your last birthday?
    V3  AGEGRP                          Age group                                                        None
    V4  REGION                Region of residence                                In which region do you live?
    V5    EDUC         Highest level of education  What is the highest level of education you have completed?
    V6 ILOSTAT          Labour force status (ILO)                                                        None
    V7   HOURS Usual weekly hours in the main job How many hours a week do you usually work in your main job?
```

Huit colonnes, et non 20. C'est le début d'un dictionnaire de données : le nom de chaque
variable, son libellé, et la question qui la recueille. `sort_values("ddi_id")` range les
variables dans l'ordre du fichier.

Une colonne reste dès qu'une variable au moins a une valeur. `question_text` est donc
gardée, alors qu'AGEGRP et ILOSTAT n'en ont pas. Ce sont des variables **dérivées** : AGEGRP
regroupe AGE, et ILOSTAT se calcule à partir de trois questions. Personne ne se les voit
poser.

## 3. Joindre les tables : les variables avec leurs questions

Les tables se relient par des clés. Une relation nomme ses deux extrémités dans `start` et
`end`, et chaque extrémité est la `key` d'une ligne de `nodes`. Pour suivre une relation,
faites un **merge** : une jointure de deux tables sur des colonnes qui contiennent les mêmes
valeurs.

Dans un fichier Codebook, une variable pointe vers sa question avec `ASKED_AS`. Ce bloc
construit une table de chaque variable avec son nœud de question :

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
variables = frames.of("Variable")[["key", "name"]]
questions = frames.of("Question")[["key", "ddi_id", "question_text"]]
asked = frames.relationships[frames.relationships["type"] == "ASKED_AS"]

table = variables.merge(asked, left_on="key", right_on="start", how="left").merge(
    questions, left_on="end", right_on="key", how="left", suffixes=("", "_question")
)
print(table[["name", "ddi_id", "question_text"]].sort_values("name").to_string(index=False))
```

Résultat attendu :

<!-- output -->

```text
   name   ddi_id                                               question_text
    AGE    Q-AGE                    What was your age on your last birthday?
 AGEGRP      NaN                                                         NaN
   EDUC   Q-EDUC  What is the highest level of education you have completed?
  HOURS  Q-HOURS How many hours a week do you usually work in your main job?
ILOSTAT      NaN                                                         NaN
 REGION Q-REGION                                In which region do you live?
    SEX    Q-SEX                                           What is your sex?
```

Lisez-le pas à pas :

1. `asked` garde les relations d'un seul type.
2. Le premier `merge` joint la `key` de chaque variable au `start` d'une relation.
   `how="left"` garde toutes les variables, même celles sans relation. Sans lui, AGEGRP et
   ILOSTAT disparaîtraient.
3. Le second `merge` joint le `end` de chaque relation à la `key` d'une question, pour
   apporter la question. `suffixes` renomme la seconde colonne `key`, pour que les deux ne
   se gênent pas.

`NaN` marque une cellule que la jointure à gauche n'avait rien pour remplir. Ici, il marque
les deux variables dérivées, qui n'ont pas de question.

Une jointure donne une ligne par correspondance. Dans ce fichier, chaque variable posée a une
seule question. Dans le fichier DDI-Lifecycle, ILOSTAT renvoie aux trois questions dont elle
vient, WORK, LOOK et AVAIL : la même jointure lui donnerait trois lignes.

La même idée répond à une autre question : quel concept chaque variable utilise-t-elle ? La
voici dans pandas et dans NetworkX, qu'enseigne le [module 18](module-18-networkx.md).
Choisissez un onglet : le site s'en souvient pour tous les blocs de code.

=== "NetworkX"

    <!-- runnable -->

    ```python
    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("tests/fixtures/lfs_codebook.xml")

    rows = [
        (G.nodes[start]["name"], G.nodes[end]["label"])
        for start, end, (rel_type, _ordinal) in G.edges(keys=True)
        if rel_type == "USES_CONCEPT" and "Variable" in G.nodes[start]["node_labels"]
    ]
    for variable, concept in sorted(rows):
        print(variable, "|", concept)
    ```

    <!-- output -->

    ```text
    AGE | Demographic characteristics
    AGEGRP | Demographic characteristics
    EDUC | Educational attainment
    HOURS | Working time
    ILOSTAT | Labour market status
    REGION | Place of residence
    SEX | Demographic characteristics
    ```

    Le [module 18](module-18-networkx.md) construit ce graphe. Une relation connaît déjà ses
    deux nœuds : il n'y a pas de jointure.

=== "pandas"

    <!-- runnable -->

    ```python
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
    variables = frames.of("Variable")[["key", "name"]]
    concepts = frames.of("Concept")[["key", "label"]]
    uses = frames.relationships[frames.relationships["type"] == "USES_CONCEPT"]

    table = (
        uses.merge(variables, left_on="start", right_on="key")
        .merge(concepts, left_on="end", right_on="key")
        .sort_values("name")
    )
    for row in table.itertuples():
        print(row.name, "|", row.label)
    ```

    <!-- output -->

    ```text
    AGE | Demographic characteristics
    AGEGRP | Demographic characteristics
    EDUC | Educational attainment
    HOURS | Working time
    ILOSTAT | Labour market status
    REGION | Place of residence
    SEX | Demographic characteristics
    ```

    Deux `merge` : le `start` de la relation avec la `key` de la variable, et son `end`
    avec celle du concept.

Les sept mêmes lignes. Prenez NetworkX pour parcourir un graphe, et pandas quand l'étape
suivante est une table : un rapport, un tableur, ou une jointure avec vos propres données.

## 4. Une table de liste de codes

DDI-Lifecycle garde les listes de codes à part des questions qui les utilisent. Une question
pointe vers sa liste de codes avec `USES_CODELIST`. La liste `CONTAINS` ses codes, et chaque
code pointe vers sa catégorie avec `HAS_CATEGORY`. Une table de liste de codes demande donc
trois relations.

`edges()` ci-dessous est une petite fonction d'aide. Elle garde les relations d'un type, et
renomme `start` et `end` d'après ce qu'ils désignent, pour que chaque jointure se lise comme
le chemin qu'elle suit :

<!-- runnable -->

```python
from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_lifecycle.xml")
rels = frames.relationships
questions = frames.of("QuestionItem")[["key", "name"]]
nodes = frames.nodes[["key", "label", "value"]]


def edges(rel_type, start, end):
    # Les relations d'un type, avec leurs extrémités nommées
    found = rels[rels["type"] == rel_type]
    return found[["start", "end", "ordinal"]].rename(columns={"start": start, "end": end})


uses = edges("USES_CODELIST", "question", "code_list")[["question", "code_list"]]
contains = edges("CONTAINS", "code_list", "code")
has = edges("HAS_CATEGORY", "code", "category")[["code", "category"]]

table = (
    uses.merge(contains, on="code_list")
    .merge(has, on="code")
    .merge(questions, left_on="question", right_on="key")
    .merge(nodes[["key", "label"]], left_on="code_list", right_on="key")
    .merge(nodes[["key", "value"]], left_on="code", right_on="key")
    .merge(nodes[["key", "label"]], left_on="category", right_on="key", suffixes=("_list", ""))
    .sort_values(["name", "ordinal"])
)
columns = ["name", "label_list", "value", "label"]
print(table[table["name"].isin(["EDUC", "LOOK", "WORK"])][columns].to_string(index=False))
```

Résultat attendu :

<!-- output -->

```text
name                 label_list value                                 label
EDUC Highest level of education     1           Primary or less (ISCED 0-1)
EDUC Highest level of education     2             Lower secondary (ISCED 2)
EDUC Highest level of education     3             Upper secondary (ISCED 3)
EDUC Highest level of education     4 Post-secondary non-tertiary (ISCED 4)
EDUC Highest level of education     5                  Tertiary (ISCED 5-8)
LOOK                  Yes or no     1                                   Yes
LOOK                  Yes or no     2                                    No
WORK                  Yes or no     1                                   Yes
WORK                  Yes or no     2                                    No
```

C'est la partie « listes de codes » d'un dictionnaire de données : chaque question, sa liste
de codes, et chaque code avec sa catégorie. L'`ordinal` de `CONTAINS` est la place du code
dans la liste, à partir de 0 : trier sur lui garde l'ordre propre de la liste. Les
variables pointent elles aussi vers des listes de codes : la jointure avec `questions` ne
garde donc que les lignes qui partent d'une question. Le bloc affiche trois des six
questions codées, pour garder un résultat court.

WORK et LOOK utilisent la même liste, « Yes or no », tout comme AVAIL. DDI-Lifecycle écrit
la liste une fois et la réutilise. Un fichier Codebook répéterait les deux catégories sous
chaque variable.

Un fichier DDI 3.1 peut contenir des codes sans identifiant. Un tel code n'est pas un nœud,
et sa catégorie dépend de la liste de codes elle-même. En Cypher, `[:CONTAINS*0..1]` couvre
les deux cas. Dans pandas, vous ajouteriez chaque liste de codes comme son propre « code »,
avec `pd.concat`, avant la jointure.

## 5. Écrire du CSV et de l'Excel

Une cellule CSV contient une seule valeur, tout comme une cellule de tableur. Joignez donc
d'abord chaque liste d'étiquettes de type en une seule chaîne avec `|`. `.str.join("|")` le
fait pour toute une colonne :

<!-- runnable -->

```python
import pandas as pd

from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
nodes = frames.nodes.assign(node_labels=frames.nodes["node_labels"].str.join("|"))

nodes.to_csv("nodes.csv", index=False)
frames.memberships.to_csv("memberships.csv", index=False)
frames.relationships.to_csv("relationships.csv", index=False)

back = pd.read_csv("nodes.csv")
print(back.shape)
variables = back.loc[back["node_labels"] == "Variable", ["ddi_id", "name", "label"]]
print(variables.sort_values("ddi_id").to_string(index=False))
```

Résultat attendu :

<!-- output -->

```text
(80, 20)
ddi_id    name                              label
    V1     SEX                  Sex of the person
    V2     AGE             Age in completed years
    V3  AGEGRP                          Age group
    V4  REGION                Region of residence
    V5    EDUC         Highest level of education
    V6 ILOSTAT          Labour force status (ILO)
    V7   HOURS Usual weekly hours in the main job
```

`index=False` laisse de côté les numéros de ligne de pandas. Relire le fichier redonne les
mêmes 80 lignes et 20 colonnes. Comme `node_labels` est maintenant une simple chaîne,
`== "Variable"` trouve les variables.

Un classeur Excel peut contenir les trois tables, une par feuille. pandas écrit les fichiers
`.xlsx` grâce à openpyxl, qu'installe l'extra `pandas`. Ce bloc écrit le classeur, puis
l'ouvre avec openpyxl pour lister ses feuilles :

<!-- runnable -->

```python
import openpyxl
import pandas as pd

from ddigraph.backends.pandas import to_dataframes

frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
nodes = frames.nodes.assign(node_labels=frames.nodes["node_labels"].str.join("|"))

with pd.ExcelWriter("codebook.xlsx") as writer:
    nodes.to_excel(writer, sheet_name="nodes", index=False)
    frames.memberships.to_excel(writer, sheet_name="memberships", index=False)
    frames.relationships.to_excel(writer, sheet_name="relationships", index=False)

workbook = openpyxl.load_workbook("codebook.xlsx")
for sheet in workbook.worksheets:
    print(sheet.title, sheet.max_row - 1, "rows,", sheet.max_column, "columns")
```

Résultat attendu :

<!-- output -->

```text
nodes 80 rows, 20 columns
memberships 79 rows, 5 columns
relationships 48 rows, 5 columns
```

`max_row` compte aussi la ligne d'en-tête, d'où le `- 1`. `ddigraph export --format csv`
écrit des tables semblables depuis la ligne de commande, avec le type de chaque nœud en une
seule chaîne. Voir la [référence de la CLI](../reference/cli.md#exporter-des-fichiers).

---

## Exercices

!!! example "Mise en situation"
    Une méthodologiste veut les métadonnées de l'Enquête sur la population active dans un
    tableur, pour les vérifier à l'œil. Elle demande quelques tables qu'elle puisse ouvrir
    dans Excel.

**Exercice 1 (O1, O2).** Pour `tests/fixtures/lfs_codebook.xml`, affichez le nom de chaque
variable avec le jeu de données, la variante et la ligne d'où elle vient, dans l'ordre du
fichier. Prenez les variables avec `of()`, et le reste dans `memberships`.

Résultat attendu :

```text
   name   dataset_id   flavor line
    SEX lfs_codebook codebook   43
...
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes("tests/fixtures/lfs_codebook.xml")
    variables = frames.of("Variable")[["key", "name"]]

    placed = variables.merge(frames.memberships, on="key").sort_values("line")
    print(placed[["name", "dataset_id", "flavor", "line"]].to_string(index=False))
    ```

    <!-- output -->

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

**Exercice 2 (O3).** `tests/fixtures/lfs_cdi.xml` est la même enquête en DDI-CDI. Une liste
de codes y `HAS_CODE` des codes. Chaque code `USES` une notation, qui contient la `value` du
code, et `DENOTES` une catégorie. Construisez une table de la liste de codes « Labour force
status (ILO) » : la valeur de chaque code avec le nom de sa catégorie, dans l'ordre des
valeurs.

Résultat attendu :

```text
value                    name
    1                Employed
...
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 3 (O3, O4).** Pour `tests/fixtures/lfs_lifecycle.xml`, construisez une table du
nom et du libellé de chaque variable avec le libellé de son concept. Écrivez-la dans
`variables.csv`, et affichez le fichier.

Résultat attendu :

```text
name,label,label_concept
AGE,Age in completed years,Demographic characteristics
...
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi `to_dataframes` donne-t-il trois tables au lieu d'une ?"
    **A.** pandas ne peut pas tenir plus de 20 colonnes dans une table.

    **B.** Un nœud, une appartenance et une relation n'ont pas les mêmes colonnes, et un nœud
    peut appartenir à plusieurs jeux de données. Une seule table demanderait une ligne pour
    chaque combinaison.

    **C.** Chaque table vient d'un fichier différent.

    **D.** Les trois tables contiennent trois graphes différents.

    ??? success "Réponse"
        **B.** Un graphe ne tient pas dans un seul rectangle. Les trois tables se joignent sur
        `key`, `start` et `end` : vous reconstruisez ainsi toute vue utile avec `merge`.

???+ question "Question 2 (O1) : Pourquoi le décompte par type appelle-t-il `explode()` avant `value_counts()` ?"
    **A.** `node_labels` contient une liste par ligne. `explode()` donne une ligne par
    élément, pour que chaque type soit compté à part.

    **B.** `explode()` retire les lignes vides.

    **C.** `value_counts()` ne fonctionne que sur des nombres.

    **D.** `explode()` trie les types.

    ??? success "Réponse"
        **A.** Sans lui, pandas compterait chaque liste entière comme une seule valeur : un
        nœud à deux types compterait comme un type à part. La plupart des nœuds n'ont qu'un
        type, ce qui rend l'erreur facile à manquer.

???+ question "Question 3 (O2) : `frames.of("Variable")` garde la colonne `question_text`, alors qu'AGEGRP et ILOSTAT n'ont pas de question. Pourquoi ?"
    **A.** `of()` garde toutes les colonnes de `frames.nodes`.

    **B.** `question_text` est toujours gardée.

    **C.** `of()` ne retire une colonne que si elle est vide pour toutes les lignes du type.
    Les cinq variables posées ont une valeur, et une seule suffit à la garder.

    **D.** C'est un bogue.

    ??? success "Réponse"
        **C.** `of()` ne retire une colonne que si elle est vide pour toutes les lignes du
        type. `frames.of("Variable")` a donc 8 colonnes, et non 20, et garde `question_text`.
        Les deux variables dérivées y montrent `None`.

???+ question "Question 4 (O3) : Vous joignez les variables aux relations `ASKED_AS`, et AGEGRP et ILOSTAT disparaissent du résultat. Que s'est-il passé ?"
    **A.** Le fichier ne contient pas ces variables.

    **B.** Un `merge` simple ne garde que les lignes qui se correspondent des deux côtés.
    AGEGRP et ILOSTAT sont dérivées : elles n'ont pas de relation `ASKED_AS`, et
    disparaissent. `how="left"` les garde.

    **C.** `merge` supprime les libellés en double.

    **D.** Les relations vont dans l'autre sens.

    ??? success "Réponse"
        **B.** Par défaut, `merge` fait une jointure interne. Une jointure à gauche garde
        toutes les lignes de la table de gauche, et remplit de `NaN` les cellules qu'elle ne
        peut pas faire correspondre.

???+ question "Question 5 (O4) : Vous écrivez `frames.nodes` tel quel en CSV, et la colonne `node_labels` contient du texte comme `['Variable']`. Que faire ?"
    **A.** Rien : le CSV garde les listes.

    **B.** Supprimer la colonne.

    **C.** Écrire en JSON : le CSV ne sait pas garder les types.

    **D.** Joindre d'abord chaque liste en une seule chaîne, avec
    `frames.nodes["node_labels"].str.join("|")`.

    ??? success "Réponse"
        **D.** Une cellule CSV contient une seule valeur. pandas écrit une liste sous la forme
        de son texte Python, qu'un autre outil ne sait pas découper à coup sûr. Jointe avec
        `|`, elle se relit comme une simple chaîne, et se redécoupe avec `.str.split("|")`.

???+ question "Question 6 (O4) : `to_excel` échoue avec « Missing optional dependency 'openpyxl' ». Quelle est la solution ?"
    **A.** Enregistrer en CSV et renommer le fichier en `.xlsx`.

    **B.** Installer l'extra `pandas`, `pip install "ddigraph[pandas]"`, qui apporte
    openpyxl.

    **C.** Installer matplotlib.

    **D.** Écrire chaque table dans son propre classeur.

    ??? success "Réponse"
        **B.** pandas écrit les fichiers `.xlsx` grâce à openpyxl. Un fichier CSV renommé
        n'est pas un classeur : Excel afficherait un avertissement, et les feuilles seraient
        perdues.

---

## Vérifiez vos acquis

- [ ] Je sais lire un fichier DDI dans pandas avec `to_dataframes`, et dire ce que contiennent les tables `nodes`, `memberships` et `relationships`. (O1)
- [ ] Je sais isoler les nœuds d'un type, avec les seules colonnes que ce type utilise, grâce à `frames.of(label)`. (O2)
- [ ] Je sais joindre les tables avec `merge` pour construire une table des variables avec leurs questions, et une table des catégories d'une liste de codes. (O3)
- [ ] Je sais écrire les tables dans des fichiers CSV et dans un classeur Excel, en joignant chaque liste en une seule chaîne. (O4)

---

Suivant : [Module 20 : SQL avec DuckDB et PostgreSQL](module-20-sql.md)
