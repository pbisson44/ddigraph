---
description: >-
  Module 5 du cours ddigraph : charger un fichier DDI dans la lentille en
  mémoire et lui poser les questions d'un analyste d'enquête avec
  ddigraph.query : quelles questions alimentent une variable, combien de
  nœuds de chaque type, et quelles listes de codes ont le plus de
  catégories.
---

# Module 5 : Interroger le graphe en mémoire

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Charger un fichier DDI dans une `MemoryLens`, et dire ce qu'est une lentille.
    - **O2.** Écrire une `Query` à partir de motifs `node`, `edge` et `prop`, et lire ses lignes avec `evaluate` ou `run`.
    - **O3.** Filtrer et trier les lignes avec `compare`, `missing`, `asc`, `desc` et `limit`.
    - **O4.** Compter des nœuds ou des relations avec `count()`, un type à la fois.
    - **O5.** Trouver les catégories de chaque liste de codes, qu'elles dépendent des codes ou de la liste elle-même.

**Prérequis :** [Module 4](module-04-nodes-edges-identity.md)

**Durée :** 50 min en autonomie / 65 min avec instructeur.

**Besoins :** Aucun serveur.

**Nouveau dans ce module :** `ddigraph.lens.memory.MemoryLens`, `ddigraph.query` : `Query`, `node`, `edge`, `prop`, `key`, `compare`, `missing`, `exists`, `not_`, `asc`, `desc`, `count`, `evaluate`, `run`

---

## 1. Charger un fichier en mémoire

Au module 4, vous avez parcouru le flux à la main. Cela marche, mais chaque
question demande une nouvelle boucle. Une requête énonce la question et
laisse ddigraph parcourir le graphe.

D'abord, le graphe a besoin d'un lieu où vivre. Dans ddigraph, un lieu qui
stocke le graphe est une **lentille** (*lens*). Neo4j, un graphe RDF et une
base SQL ont chacun la leur. La plus simple est `MemoryLens`, qui garde le
graphe dans Python, sans serveur ni extra :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens

lens = MemoryLens()
chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook")
print(lens.write(chunks, dataset_id="codebook"))
```

Résultat attendu :

<!-- output -->

```text
WriteResult(nodes=80, relationships=48, stubs=0, dry_run=False)
```

C'est le dictionnaire de codes (*codebook*) de l'Enquête sur la population
active. `lens.write` prend le flux et le **jeu de données** sous lequel le
ranger. La méthode renvoie ce qu'elle a écrit : les 80 nœuds et 48
relations que comptait l'aperçu au module 3. Une lentille peut contenir
plusieurs jeux de données ; chaque nœud se souvient de ceux auxquels il
appartient.

`MemoryLens` est aussi la lentille de **référence**. La requête que vous
écrirez plus bas tourne telle quelle sur Neo4j, RDF et SQL, et chaque moteur
doit donner les mêmes lignes que celle-ci. Le
[module 10](module-10-one-query-many-engines.md) le montre.

---

## 2. Votre première requête

Listez les variables de l'enquête, avec leurs libellés :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, asc, evaluate, node, prop

lens = MemoryLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
)

query = Query(
    match=[node("v", "Variable")],
    returns=[prop("v", "name"), prop("v", "label")],
    order_by=[asc(prop("v", "name"))],
)
for name, label in evaluate(query, lens):
    print(name, label.value)
```

Résultat attendu :

<!-- output -->

```text
Text(value='AGE', lang=None) Age in completed years
Text(value='AGEGRP', lang=None) Age group
Text(value='EDUC', lang=None) Highest level of education
Text(value='HOURS', lang=None) Usual weekly hours in the main job
Text(value='ILOSTAT', lang=None) Labour force status (ILO)
Text(value='REGION', lang=None) Region of residence
Text(value='SEX', lang=None) Sex of the person
```

Une `Query` a trois parties principales :

- **`match`** liste les motifs à trouver. `node("v", "Variable")` lie le
  nom `v` à chaque nœud de type `Variable`.
- **`returns`** liste ce qu'il faut renvoyer pour chaque correspondance.
  `prop("v", "label")` est la propriété `label` du nœud lié à `v`.
- **`order_by`** trie les lignes. `asc` trie du plus petit au plus grand.

`evaluate(query, lens)` exécute la requête et renvoie une liste de
**lignes**. Chaque ligne est un tuple, avec une valeur par terme renvoyé.
Une propriété texte revient sous forme de `Text`, comme au module 4 : le
code affiche donc `label.value`. Un `name` est une simple chaîne : il
s'affiche tel quel.

---

## 3. Suivre les relations : quelles questions alimentent une variable ?

Un motif `edge` relie deux noms liés. Dans le fichier DDI-L de l'enquête,
une variable désigne chaque question dont elle vient par
`REFERENCES_QUESTION`. Demandez quelles questions alimentent chaque
variable :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, asc, edge, node, prop, run

lens = MemoryLens()
lens.write(ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="survey"), dataset_id="survey")

query = Query(
    match=[node("v", "Variable"), node("q", "QuestionItem"), edge("v", "REFERENCES_QUESTION", "q")],
    returns=[prop("v", "name"), prop("q", "name")],
    order_by=[asc(prop("v", "name")), asc(prop("q", "name"))],
)
for variable, question in run(query, lens):
    print(variable, "<-", question)
```

Résultat attendu :

<!-- output -->

```text
Text(value='AGE', lang='en') <- Text(value='AGE', lang='en')
Text(value='AGEGRP', lang='en') <- Text(value='AGE', lang='en')
Text(value='EDUC', lang='en') <- Text(value='EDUC', lang='en')
Text(value='HOURS', lang='en') <- Text(value='HOURS', lang='en')
Text(value='ILOSTAT', lang='en') <- Text(value='AVAIL', lang='en')
Text(value='ILOSTAT', lang='en') <- Text(value='LOOK', lang='en')
Text(value='ILOSTAT', lang='en') <- Text(value='WORK', lang='en')
Text(value='REGION', lang='en') <- Text(value='REGION', lang='en')
Text(value='SEX', lang='en') <- Text(value='SEX', lang='en')
```

- `edge("v", "REFERENCES_QUESTION", "q")` correspond à une relation
  `REFERENCES_QUESTION` de `v` vers `q`. Le sens compte : la relation part
  de la variable, comme le montrait
  `(Variable)-[:REFERENCES_QUESTION]->(QuestionItem)` dans l'aperçu.
  Inversez-la, et la requête ne trouve rien.
- Chaque nom doit être lié par un motif `node` avant qu'un `edge` ne s'en
  serve.
- `run(query, lens)` fait la même chose qu'`evaluate` sur une lentille en
  mémoire. Avec un pilote Neo4j à la place, il écrit la requête en Cypher
  et l'exécute là-bas.

La plupart des variables viennent de la question du même nom. Deux non,
car on ne les demande à personne. `AGEGRP` regroupe la réponse à `AGE`.
`ILOSTAT`, la situation d'activité, est dérivée de trois réponses : la
personne a-t-elle travaillé la semaine dernière (`WORK`), cherché du
travail (`LOOK`), et pourrait-elle commencer (`AVAIL`) ? Le graphe garde
cette trace.

Le fichier Codebook ne peut pas en dire autant. Là, une variable ne
désigne que la question sous laquelle elle a été posée, par `ASKED_AS` :
`AGEGRP` et `ILOSTAT` n'ont donc aucune question. Une requête répond à
partir du graphe : c'est donc ce que le fichier a mis dans le graphe qu'on
vérifie d'abord.

---

## 4. Le même graphe, d'autres outils

Le graphe est le même, quel que soit l'outil qui le tient. Voici une seule
question, « quel concept utilise chaque variable ? », posée de trois
façons. Choisissez un onglet : `Memory` est la requête de ce module.
`NetworkX` et `pandas` transforment le même flux en graphe NetworkX ou en
tables, puis les parcourent à la main. Ils demandent les extras `networkx`
et `pandas`, que contient `ddigraph[all]`.

=== "Memory"

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.memory import MemoryLens
    from ddigraph.query import Query, asc, edge, evaluate, node, prop

    lens = MemoryLens()
    chunks = ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m05-codebook")
    lens.write(chunks, dataset_id="m05-codebook")

    query = Query(
        match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[prop("v", "name"), prop("c", "label")],
        order_by=[asc(prop("v", "name")), asc(prop("c", "label"))],
    )
    for variable, concept in evaluate(query, lens):
        print(variable, "->", concept.value)
    ```

    <!-- output -->

    ```text
    Text(value='AGE', lang=None) -> Demographic characteristics
    Text(value='AGEGRP', lang=None) -> Demographic characteristics
    Text(value='EDUC', lang=None) -> Educational attainment
    Text(value='HOURS', lang=None) -> Working time
    Text(value='ILOSTAT', lang=None) -> Labour market status
    Text(value='REGION', lang=None) -> Place of residence
    Text(value='SEX', lang=None) -> Demographic characteristics
    ```

=== "NetworkX"

    <!-- runnable -->

    ```python
    from ddigraph.backends.networkx import to_networkx

    G = to_networkx("tests/fixtures/lfs_codebook.xml", dataset_id="m05-codebook")
    pairs = []
    for start, end, (edge_type, _ordinal) in G.edges(keys=True):
        if edge_type == "USES_CONCEPT" and "Variable" in G.nodes[start]["node_labels"]:
            pairs.append((G.nodes[start]["name"], G.nodes[end]["label"]))
    for variable, concept in sorted(pairs):
        print(variable, "->", concept)
    ```

    <!-- output -->

    ```text
    AGE -> Demographic characteristics
    AGEGRP -> Demographic characteristics
    EDUC -> Educational attainment
    HOURS -> Working time
    ILOSTAT -> Labour market status
    REGION -> Place of residence
    SEX -> Demographic characteristics
    ```

    Chaque nœud a pour identifiant sa `key`, et ses types sont dans
    `node_labels`. La clé d'une relation dans le graphe est son type et son
    ordinal. Une propriété texte est ici une simple chaîne, avec sa langue
    dans `label_lang`.

=== "pandas"

    <!-- runnable -->

    ```python
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes("tests/fixtures/lfs_codebook.xml", dataset_id="m05-codebook")
    variables = frames.of("Variable")[["key", "name"]]
    concepts = frames.of("Concept")[["key", "label"]]
    uses = frames.relationships[frames.relationships["type"] == "USES_CONCEPT"]
    pairs = uses.merge(variables, left_on="start", right_on="key").merge(
        concepts, left_on="end", right_on="key", suffixes=("_variable", "_concept")
    )
    for row in pairs.sort_values("name").itertuples():
        print(row.name, "->", row.label)
    ```

    <!-- output -->

    ```text
    AGE -> Demographic characteristics
    AGEGRP -> Demographic characteristics
    EDUC -> Educational attainment
    HOURS -> Working time
    ILOSTAT -> Labour market status
    REGION -> Place of residence
    SEX -> Demographic characteristics
    ```

    `frames.of(label)` donne une table par type. Une relation est une ligne
    de `frames.relationships`, et chaque jointure apporte l'une de ses
    extrémités par sa `key`.

Les trois affichent les mêmes lignes, parce que les trois lisent le même
flux. La requête dit *ce que* vous voulez ; les deux autres disent
*comment* y aller. Trois variables mesurent « Demographic
characteristics » (caractéristiques démographiques) : `SEX`, `AGE` et
`AGEGRP`. La section 6 compte combien de fois le fichier écrit ce concept.
Le [module 18](module-18-networkx.md) et le [module 19](module-19-pandas.md)
approfondissent ces outils.

---

## 5. Filtrer, trier et limiter

Un filtre `where` ne garde que les lignes qui le passent. Quelles variables
n'ont pas de texte de question ? Lesquelles mesurent des caractéristiques
démographiques ? Et quels sont les deux plus hauts niveaux d'études ?

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, asc, compare, desc, edge, evaluate, missing, node, prop

lens = MemoryLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
)

no_text = Query(
    match=[node("v", "Variable")],
    where=missing(prop("v", "question_text")),
    returns=[prop("v", "name")],
    order_by=[asc(prop("v", "name"))],
)
print("No question text:", evaluate(no_text, lens))

demographic = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    where=compare(prop("c", "label"), "==", "Demographic characteristics"),
    returns=[prop("v", "name")],
    order_by=[asc(prop("v", "name"))],
)
print("Demographic:", evaluate(demographic, lens))

top_two = Query(
    match=[node("v", "Variable"), node("c", "Category"), edge("v", "USES_CATEGORY", "c")],
    where=compare(prop("v", "name"), "==", "EDUC"),
    returns=[prop("c", "code"), prop("c", "name")],
    order_by=[desc(prop("c", "code")), asc(prop("c", "name"))],
    limit=2,
)
print("Top two:", evaluate(top_two, lens))
```

Résultat attendu :

<!-- output -->

```text
No question text: [(Text(value='AGEGRP', lang=None),), (Text(value='ILOSTAT', lang=None),)]
Demographic: [(Text(value='AGE', lang=None),), (Text(value='AGEGRP', lang=None),), (Text(value='SEX', lang=None),)]
Top two: [('5', Text(value='Tertiary (ISCED 5-8)', lang=None)), ('4', Text(value='Post-secondary non-tertiary (ISCED 4)', lang=None))]
```

- `missing(prop(...))` garde les nœuds qui n'ont pas la propriété.
  `AGEGRP` et `ILOSTAT` n'ont pas de texte de question, car elles sont
  dérivées, pas demandées. `exists` est le contraire de `missing`.
- `compare(terme, op, valeur)` compare une propriété à une valeur, avec
  `==`, `!=`, `<`, `<=`, `>` ou `>=`. Une propriété texte se compare par sa
  chaîne.
- `desc` trie du plus grand au plus petit. `limit=2` garde les deux
  premières lignes. Une limite demande un `order_by` sur chaque terme
  renvoyé, pour que chaque moteur garde les mêmes lignes.
- Une catégorie Codebook garde sa valeur dans `code`, sous forme de texte.
  Les codes se trient donc comme du texte : `"10"` viendrait avant `"9"`.
  Ici, chaque code a un seul chiffre.

Une règle surprend souvent : un filtre sur une valeur **absente** est
*inconnu*, comme en SQL, et une ligne inconnue est écartée. Ainsi,
`not_(compare(prop("v", "question_text"), "==", "What is your sex?"))` ne
trouve pas `AGEGRP` et `ILOSTAT`, qui n'ont aucun texte de question.
Employez `missing` pour elles. La page
[Requêtes sur plusieurs moteurs](../user-guide/queries.md) donne toutes
les règles.

---

## 6. Compter

`count()` renvoie le nombre de lignes que donne une correspondance. Il est
renvoyé seul : une requête n'a pas de « group by ». Pour compter par type,
lancez une requête par type :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, count, edge, evaluate, node, prop

lens = MemoryLens()
lens.write(
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="codebook"), dataset_id="codebook"
)

for label in ("Variable", "Question", "Category", "Concept", "Universe"):
    [(total,)] = evaluate(Query(match=[node("n", label)], returns=[count()]), lens)
    print(f"{label:8} {total}")

uses_concept = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    returns=[count()],
)
print("USES_CONCEPT edges:", evaluate(uses_concept, lens))

concepts = Query(match=[node("c", "Concept")], returns=[prop("c", "label")], distinct=True)
print("Different concepts:", len(evaluate(concepts, lens)))
```

Résultat attendu :

<!-- output -->

```text
Variable 7
Question 5
Category 21
Concept  7
Universe 2
USES_CONCEPT edges: [(7,)]
Different concepts: 5
```

Une requête de décompte donne une ligne d'une seule valeur :
`[(total,)] = ...` la déballe. Avec un motif de relation, chaque relation
trouvée est une ligne : le décompte est donc le nombre de relations. Les
lignes forment un **multiensemble** : deux relations entre les deux mêmes
nœuds donnent deux lignes. `distinct=True` sur la `Query` retire les
doublons.

Lisez les décomptes comme un analyste :

- **5 questions pour 7 variables.** `AGEGRP` et `ILOSTAT` sont dérivées :
  on ne les demande à personne.
- **21 catégories.** Ce sont les catégories des cinq variables codées : 2
  pour `SEX`, 6 pour `AGEGRP`, 5 pour `REGION`, 5 pour `EDUC` et 3 pour
  `ILOSTAT`. `AGE` et `HOURS` sont des nombres, sans catégories.
- **7 concepts, mais 5 différents.** Un fichier Codebook réécrit le
  concept dans chaque variable : « Demographic characteristics » y figure
  donc trois fois, pour `SEX`, `AGE` et `AGEGRP`. DDI-L, vous le verrez,
  définit un concept une fois et le désigne.
- **2 univers.** Celui de l'étude, « Persons aged 15 and over living in
  private households » (personnes de 15 ans et plus vivant en ménage
  privé), et celui, plus étroit, de `HOURS`, « Employed persons aged 15
  and over » (personnes en emploi de 15 ans et plus). Seules les personnes
  en emploi sont interrogées sur leurs heures.

---

## 7. Quelles listes de codes ont le plus de catégories ?

Les catégories d'une liste de codes en dépendent de l'une de deux façons,
comme le disait le module 4 :

- En DDI 3.1, un code n'a pas d'ID. Sa catégorie dépend de la liste de
  codes : `(CodeList)-[:HAS_CATEGORY]->(Category)`.
- En DDI 3.2 et 3.3, chaque code a un ID : c'est donc un nœud.
  `(CodeList)-[:CONTAINS]->(Code)-[:HAS_CATEGORY]->(Category)`.

Un outil qui ne pose la question que d'une façon rate les autres fichiers.
Le fichier de l'enquête `lfs_lifecycle.xml` est en DDI 3.3, du second
genre. Le code ci-dessous écrit un petit fichier du premier genre : la
liste de codes d'une question que l'enquête pourrait ajouter pour les
personnes en emploi, « Status in employment » (situation dans la
profession), enregistrée par un outil qui ne donne pas d'ID à ses codes.
Il charge les deux fichiers, pose la question des deux façons, et
additionne les lignes :

<!-- runnable -->

```python
from collections import Counter
from pathlib import Path

from ddigraph import ir
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, edge, evaluate, key, node, prop

# Une liste dont les codes n'ont pas d'ID, comme en DDI 3.1 : chaque catégorie dépend de la liste.
Path("status.xml").write_text("""<FragmentInstance xmlns="ddi:instance:3_3"
    xmlns:r="ddi:reusable:3_3" xmlns:l="ddi:logicalproduct:3_3">
  <Fragment><l:CodeList><r:URN>urn:ddi:example.nso:cl-status:1</r:URN>
    <r:Label><r:Content>Status in employment</r:Content></r:Label>
    <l:Code><r:CategoryReference><r:URN>urn:ddi:example.nso:cat-employee:1</r:URN>
      <r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference><r:Value>1</r:Value></l:Code>
    <l:Code><r:CategoryReference><r:URN>urn:ddi:example.nso:cat-employer:1</r:URN>
      <r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference><r:Value>2</r:Value></l:Code>
    <l:Code><r:CategoryReference><r:URN>urn:ddi:example.nso:cat-own-account:1</r:URN>
      <r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference><r:Value>3</r:Value></l:Code>
    <l:Code><r:CategoryReference><r:URN>urn:ddi:example.nso:cat-family-worker:1</r:URN>
      <r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference><r:Value>4</r:Value></l:Code>
  </l:CodeList></Fragment>
  <Fragment><l:Category><r:URN>urn:ddi:example.nso:cat-employee:1</r:URN>
    <r:Label><r:Content>Employee</r:Content></r:Label></l:Category></Fragment>
  <Fragment><l:Category><r:URN>urn:ddi:example.nso:cat-employer:1</r:URN>
    <r:Label><r:Content>Employer</r:Content></r:Label></l:Category></Fragment>
  <Fragment><l:Category><r:URN>urn:ddi:example.nso:cat-own-account:1</r:URN>
    <r:Label><r:Content>Own-account worker</r:Content></r:Label></l:Category></Fragment>
  <Fragment><l:Category><r:URN>urn:ddi:example.nso:cat-family-worker:1</r:URN>
    <r:Label><r:Content>Contributing family worker</r:Content></r:Label></l:Category></Fragment>
</FragmentInstance>""")

lens = MemoryLens()
for path, dataset in [("tests/fixtures/lfs_lifecycle.xml", "survey"), ("status.xml", "status")]:
    lens.write(ir.parse(path, dataset_id=dataset), dataset_id=dataset)

# DDI 3.1 : un code n'a pas d'ID, sa catégorie dépend donc de la liste de codes.
direct = Query(
    match=[node("l", "CodeList"), node("c", "Category"), edge("l", "HAS_CATEGORY", "c")],
    returns=[prop("l", "label"), key("c")],
)
# DDI 3.2 et 3.3 : la liste de codes contient des codes, et chaque code a une catégorie.
through_codes = Query(
    match=[
        node("l", "CodeList"),
        node("x", "Code"),
        node("c", "Category"),
        edge("l", "CONTAINS", "x"),
        edge("x", "HAS_CATEGORY", "c"),
    ],
    returns=[prop("l", "label"), key("c")],
)
rows = evaluate(direct, lens) + evaluate(through_codes, lens)
sizes = Counter(label.value for label, _category in rows)
for label, size in sorted(sizes.items(), key=lambda item: (-item[1], item[0])):
    print(f"{label}: {size}")
```

Résultat attendu :

<!-- output -->

```text
Age group: 6
Highest level of education: 5
Region: 5
Status in employment: 4
Labour force status (ILO): 3
Sex: 2
Yes or no: 2
```

Chaque requête renvoie une ligne par catégorie, avec le libellé de la liste
de codes et la `key` de la catégorie. `collections.Counter` compte ensuite
les lignes de chaque liste. Le tri place la plus grande en tête, et
départage les ex aequo par leur nom.

« Yes or no » compte 2, pas 6 : trois questions l'utilisent, mais c'est
une seule liste de deux catégories. Lancez seulement `direct`, et il ne
reste que « Status in employment » : les six listes de l'enquête font
dépendre leurs catégories de leurs codes. Lancez seulement
`through_codes`, et « Status in employment » disparaît. Cypher sait dire
« zéro ou une relation `CONTAINS` » en un seul motif,
`(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)`, comme vous le
verrez au module 7. `ddigraph.query` s'en tient à ce que chaque moteur sait
exécuter : il pose donc les deux formes l'une après l'autre.

---

## 8. Une requête est vérifiée dès sa construction

Une requête nomme des types, des types de relations et des propriétés.
ddigraph vérifie chaque nom dans son modèle dès que vous construisez la
`Query`, avant de lire la moindre donnée. Une faute de frappe échoue tout
de suite, avec une suggestion :

<!-- runnable -->

```python
from ddigraph.query import Query, count, key, node, prop

attempts = [
    lambda: Query(match=[node("q", "QuestionItm")], returns=[key("q")]),
    lambda: Query(match=[node("q", "QuestionItem")], returns=[prop("q", "questin_text")]),
    lambda: Query(match=[node("n", "Variable")], returns=[prop("n", "label"), count()]),
]
for attempt in attempts:
    try:
        attempt()
    except ValueError as error:
        print(error)
```

Résultat attendu :

<!-- output -->

```text
Unknown label 'QuestionItm'; did you mean 'QuestionItem'?
q:QuestionItem has no property 'questin_text'; did you mean 'question_text'?
count(*) is returned alone
```

Dans une boucle écrite à la main, la même faute ne renverrait rien, sans
aucune erreur. Ici, elle ne peut pas atteindre les données.

---

## Exercices

!!! example "Mise en situation"
    Une méthodologiste de l'Enquête sur la population active vous pose
    quatre questions sur ses fichiers DDI : quelle liste de codes utilise
    chaque question, quelles variables un filtre perd, combien de codes et
    de catégories contient le fichier DDI-CDI, et quelles listes de codes
    sont les plus grandes. Vous n'avez pas encore de base de données : vous
    répondez en mémoire.

**Exercice 1 (O1, O2).** Chargez `tests/fixtures/lfs_lifecycle.xml` dans
une `MemoryLens`, sous le jeu de données `survey`. Pour chaque élément de
question, affichez son nom, le texte de sa question et le libellé de la
liste de codes qu'il utilise (`USES_CODELIST`), triés par nom.

Résultat attendu :

```text
Text(value='AVAIL', lang='en') | If you found a job, could you start within the next two weeks? | Yes or no
Text(value='EDUC', lang='en') | What is the highest level of education you have completed? | Highest level of education
Text(value='LOOK', lang='en') | In the last four weeks, did you look for work? | Yes or no
Text(value='REGION', lang='en') | In which region do you live? | Region
Text(value='SEX', lang='en') | What is your sex? | Sex
Text(value='WORK', lang='en') | Last week, did you do any work for pay or profit, even for one hour? | Yes or no
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 2 (O3).** Dans `tests/fixtures/lfs_codebook.xml`, un collègue
liste toutes les variables sauf `SEX` avec le filtre « le texte de la
question n'est pas 'What is your sex?' ». Lancez ce filtre, avec les noms
triés. Listez ensuite les variables qui n'ont pas de texte de question.
Quelles variables le premier filtre a-t-il perdues, et pourquoi ?

Résultat attendu :

```text
not SEX: [Text(value='AGE', lang=None), Text(value='EDUC', lang=None), Text(value='HOURS', lang=None), Text(value='REGION', lang=None)]
no question text: [Text(value='AGEGRP', lang=None), Text(value='ILOSTAT', lang=None)]
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 3 (O4).** Chargez `tests/fixtures/lfs_cdi.xml`, l'enquête en
DDI-CDI. Comptez ses nœuds `CDICodeList`, `CDICode` et `CDICategory`, puis
ses relations `DENOTES` d'un code vers une catégorie.

Résultat attendu :

```text
CDICodeList 5
CDICode     21
CDICategory 21
DENOTES     21
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 4 (O5).** DDI-CDI relie une liste de codes à ses catégories à sa
façon : `(CDICodeList)-[:HAS_CODE]->(CDICode)-[:DENOTES]->(CDICategory)`.
Chargez `tests/fixtures/lfs_cdi.xml`, et affichez le `name` de chaque liste
de codes avec son nombre de catégories, de la plus grande à la plus petite.

Résultat attendu :

```text
Age group: 6
Highest level of education: 5
Region: 5
Labour force status (ILO): 3
Sex: 2
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

---

## Quiz

???+ question "Question 1 (O1) : Que renvoie `lens.write(chunks, dataset_id='codebook')` ?"
    **A.** Les lignes d'une requête.

    **B.** Un `WriteResult` qui compte les nœuds, les relations et les nœuds provisoires écrits.

    **C.** Rien : la méthode ne fait que stocker le graphe.

    **D.** Une copie du graphe sous forme de liste.

    ??? success "Réponse"
        **B.** Les décomptes permettent de vérifier un chargement tout de
        suite, comme à la section 1 : 80 nœuds et 48 relations, comme le
        disait l'aperçu. Les lignes (A) viennent d'`evaluate` ou de `run`.

???+ question "Question 2 (O2) : Une requête a `node('q', 'QuestionItem')`, `node('v', 'Variable')` et `edge('q', 'REFERENCES_QUESTION', 'v')`. Elle ne renvoie aucune ligne. Pourquoi ?"
    **A.** `REFERENCES_QUESTION` n'est pas un vrai type de relation.

    **B.** La relation est dans le mauvais sens : `REFERENCES_QUESTION` va de la variable vers la question.

    **C.** `MemoryLens` ne sait pas suivre les relations.

    **D.** Les noms `q` et `v` sont réservés.

    ??? success "Réponse"
        **B.** Un motif de relation suit le sens de l'IR. A est tentant,
        mais un type mal écrit lèverait une `ValueError` dès la
        construction de la requête, au lieu de renvoyer une liste vide.

???+ question "Question 3 (O3) : Pourquoi `not_(compare(prop('v', 'question_text'), '==', 'What is your sex?'))` écarte-t-il `AGEGRP` et `ILOSTAT` ?"
    **A.** `not_` ne marche que sur les propriétés texte.

    **B.** Une comparaison avec une valeur absente est inconnue, `not_` d'un inconnu est inconnu, et une ligne inconnue est écartée.

    **C.** `AGEGRP` et `ILOSTAT` sont des nœuds provisoires.

    **D.** `compare` tient compte de la casse.

    ??? success "Réponse"
        **B.** C'est la règle de SQL, et chaque moteur la suit. Les deux
        variables dérivées n'ont pas de texte de question. Pour les
        trouver, employez `missing(prop('v', 'question_text'))`, qui n'est
        jamais inconnu.

???+ question "Question 4 (O4) : `Query(match=[node('n', 'Variable')], returns=[prop('n', 'label'), count()])` lève une `ValueError`. Pourquoi ?"
    **A.** `count()` est renvoyé seul : une requête n'a pas de group by.

    **B.** `Variable` n'a pas de propriété `label`.

    **C.** `count()` demande un motif de relation.

    **D.** Une requête demande un `order_by` pour compter.

    ??? success "Réponse"
        **A.** Le message dit `count(*) is returned alone`. Pour compter
        selon une valeur, lancez une requête de décompte par valeur, ou
        renvoyez les lignes et comptez-les en Python avec
        `collections.Counter`.

???+ question "Question 5 (O5) : Vous demandez `(CodeList)-[:HAS_CATEGORY]->(Category)` à un fichier DDI 3.3 et n'obtenez aucune ligne, alors que ses listes de codes ont des catégories. Pourquoi ?"
    **A.** Le DDI 3.3 n'a pas de catégories.

    **B.** En DDI 3.3, chaque code a un ID : c'est un nœud, et les catégories dépendent des codes, par `CONTAINS` puis `HAS_CATEGORY`.

    **C.** Le fichier doit d'abord être chargé dans Neo4j.

    **D.** `HAS_CATEGORY` est un type de relation CDI.

    ??? success "Réponse"
        **B.** Posez aussi la question par les codes, comme à la
        section 7. Seul un code sans ID, comme en DDI 3.1, laisse la
        relation sur sa liste de codes.

???+ question "Question 6 (O2) : Quand ddigraph remarque-t-il que vous avez écrit `node('q', 'QuestionItm')` ?"
    **A.** Jamais : la requête ne renvoie aucune ligne.

    **B.** Quand `evaluate` lit le premier nœud.

    **C.** Dès que vous construisez la `Query`, avant de lire la moindre donnée.

    **D.** Seulement quand la requête tourne sur Neo4j.

    ??? success "Réponse"
        **C.** La `Query` vérifie chaque nom dans le modèle de ddigraph et
        lève une `ValueError` avec le nom valide le plus proche. A est ce
        qui arriverait dans une boucle écrite à la main, et c'est la raison
        d'être de cette vérification.

---

## Vérifiez vos acquis

- [ ] Je sais charger un fichier DDI dans une `MemoryLens` et dire ce qu'est une lentille. (O1)
- [ ] Je sais écrire une `Query` avec `node`, `edge` et `prop`, et lire ses lignes avec `evaluate` ou `run`. (O2)
- [ ] Je sais filtrer et trier les lignes avec `compare`, `missing`, `asc`, `desc` et `limit`. (O3)
- [ ] Je sais compter des nœuds ou des relations avec `count()`, un type à la fois. (O4)
- [ ] Je sais trouver les catégories de chaque liste de codes, qu'elles dépendent des codes ou de la liste elle-même. (O5)

---

Suivant : [Module 6 : Prouver que c'est juste : XSD et SHACL](module-06-validation.md)
