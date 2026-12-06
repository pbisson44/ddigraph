---
description: >-
  Module 14 du cours ddigraph : construire un dossier d'ancrage à partir d'un
  graphe DDI, ne retrouver que la partie utile à une question, et la placer
  devant un modèle de langage pour qu'il réponde à partir de vos
  métadonnées.
---

# Module 14 : Ancrer un modèle de langage dans le graphe

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Expliquer pourquoi la réponse plausible d'un modèle sur une enquête est un risque, et ce que change un dossier d'ancrage.
    - **O2.** Construire un dossier d'ancrage à partir d'`iter_graph`, avec les valeurs `Text` déballées, `urn.text` comme nom de secours, et les relations incluses.
    - **O3.** Retrouver par mots-clés les seuls nœuds dont une question a besoin, et y ajouter leurs voisins à une relation de distance.
    - **O4.** Envoyer un dossier à un modèle : le placer dans l'invite système, dire quoi faire quand la réponse manque, et lire `response.content` selon le type de bloc.

**Prérequis :** [Module 13](module-13-big-broken-untrusted.md)

**Durée :** 40 min en autonomie / 55 min avec instructeur.

**Besoins :** Aucun serveur. Une clé d'API Anthropic pour l'unique appel au modèle, que vous pouvez sauter : tous les autres exemples s'exécutent sans elle.

**Nouveau dans ce module :** dossier d'ancrage, `urn.text`, recherche par mots-clés, le client `anthropic`, `response.content`

---

## 1. Ce qu'un modèle ne sait pas

Demandez à un modèle de langage quelles réponses proposait une question
d'enquête : il vous donne une liste plausible. Tout le problème est là. Le
modèle a lu beaucoup d'enquêtes, il sait donc à quoi ressemble d'habitude
une question sur les études : école secondaire, collège, baccalauréat, et
ainsi de suite. Il écrira une telle liste, et elle aura l'air juste. Ce ne
sera pas la vôtre.

Vos réponses sont dans vos métadonnées. Ce module utilise l'enquête
d'exemple du cours, une Enquête sur la population active en DDI-Lifecycle.
Voici ce qu'elle propose vraiment pour sa question sur les études. Le code
va de la liste de codes à chaque code (`CONTAINS`), puis à la catégorie du
code (`HAS_CATEGORY`) :

<!-- runnable -->

```python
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


education = next(
    key
    for key, node in nodes.items()
    if node.label == "CodeList" and plain(node.properties["label"]) == "Highest level of education"
)
for code in follow(education, "CONTAINS"):
    for category in follow(code, "HAS_CATEGORY"):
        print("Answer option:", plain(nodes[category].properties["label"]))
```

Résultat attendu :

<!-- output -->

```text
Answer option: Primary or less (ISCED 0-1)
Answer option: Lower secondary (ISCED 2)
Answer option: Upper secondary (ISCED 3)
Answer option: Post-secondary non-tertiary (ISCED 4)
Answer option: Tertiary (ISCED 5-8)
```

Cinq options, chacune nommée d'après ses niveaux CITE (ISCED en anglais),
la classification internationale de l'éducation. La dernière regroupe les
niveaux 5 à 8 : l'enquête ne demande donc jamais quel diplôme une personne
détient. Aucun modèle ne pourrait le deviner. Le travail n'est donc pas de
rendre le modèle plus intelligent. Il est de lui mettre les faits sous les
yeux, et de dire clairement que ce sont les faits. C'est ce qu'on appelle
**ancrer** le modèle.

## 2. Un dossier d'ancrage

Le moyen le plus simple est un **dossier d'ancrage** : une description
courte, en texte brut, du graphe, qui part dans la requête avec la question.
Les modules 4 et 12 vous ont donné tout le nécessaire. Trois détails
comptent :

- Une propriété textuelle comme `label` est un `Text`, qui garde sa langue.
  La fonction `plain` ci-dessous en tire la chaîne.
- Une variable a un nom court, comme `EDUC`, et un libellé, comme
  « Highest level of education ». Les utilisateurs posent des questions sur
  l'un comme sur l'autre : `name_of` écrit donc les deux.
- Le nœud Dataset représente le fichier, pas un élément du fichier : le
  dossier le laisse de côté, avec sa relation.

Quand un nœud n'a ni nom ni libellé, `urn.text` écrit son identité sous
forme d'URN : chaque ligne nomme ainsi quelque chose. Dans cette enquête,
c'est le cas de chaque code.

Le dossier complet fait environ 200 lignes : le bloc affiche donc sa
taille, puis seulement les lignes sur la question sur les études, `EDUC` :

<!-- runnable -->

```python
from ddigraph import iter_graph, urn
from ddigraph.ir.model import Text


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
        if node.label != "Dataset":  # le fichier lui-même, pas un de ses éléments
            nodes[node.key] = node
    for edge in chunk.relationships:
        if edge.start in nodes:  # laisse de côté la relation du Dataset
            edges.append((edge.start, edge.type, edge.end))

lines = ["The survey contains these items. Do not invent items that are not listed."]
for key, node in sorted(nodes.items(), key=lambda item: item[1].label):
    text = node.properties.get("question_text")
    lines.append(f"- {node.label}: {name_of(node)}" + (f' — asks "{plain(text)}"' if text else ""))

lines.append("")
lines.append("Links between them:")
for start, rel_type, end in edges:
    lines.append(
        f"- {nodes[start].label} {name_of(nodes[start])} --{rel_type}--> "
        f"{nodes[end].label} {name_of(nodes[end])}"
    )

pack = "\n".join(lines)
print(len(lines), "lines,", len(pack), "characters")
for line in lines:
    if "EDUC" in line:
        print(line)
```

Résultat attendu :

<!-- output -->

```text
196 lines, 12264 characters
- QuestionConstruct: EDUC
- QuestionItem: EDUC — asks "What is the highest level of education you have completed?"
- Variable: EDUC "Highest level of education"
- QuestionConstruct EDUC --REFERENCES_QUESTION--> QuestionItem EDUC
- Sequence Main sequence --HAS_CONSTRUCT--> QuestionConstruct EDUC
- QuestionItem EDUC --USES_CODELIST--> CodeList Highest level of education
- QuestionItem EDUC --USES_CONCEPT--> Concept Educational attainment
- Variable EDUC "Highest level of education" --IN_UNIVERSE--> Universe Persons aged 15 and over living in private households
- Variable EDUC "Highest level of education" --REFERENCES_QUESTION--> QuestionItem EDUC
- Variable EDUC "Highest level of education" --USES_CODELIST--> CodeList Highest level of education
- Variable EDUC "Highest level of education" --USES_CONCEPT--> Concept Educational attainment
```

Environ 12 000 caractères pour un questionnaire de 8 questions, et il
répond à des questions que le modèle devinerait sinon. Notez que le dossier
contient les liens, pas seulement les éléments. « Quelle liste de codes la
question sur les études utilise-t-elle ? » porte sur une relation, et seul
le lien
`QuestionItem EDUC --USES_CODELIST--> CodeList Highest level of education`
y répond.

La première ligne compte aussi. Elle dit au modèle que la liste est
complète : il ne doit pas y ajouter d'éléments de son cru.

## 3. Envoyer le dossier à un modèle

Placez le dossier dans l'**invite système**, la partie d'une requête qui
fixe les règles, et posez la question normalement. Ce bloc appelle l'API
d'Anthropic. Il lui faut le paquet `anthropic` et une clé d'API : la suite
de tests ne l'exécute donc pas, et vous pouvez le sauter.

```python
import anthropic

client = anthropic.Anthropic()

response = client.beta.messages.create(
    model="claude-opus-5-5",
    max_tokens=16000,
    betas=["server-side-fallback-2026-07-01"],
    fallbacks="default",
    system=(
        "Answer questions about this survey using only the structure below. "
        "If the answer is not there, say so rather than guessing.\n\n" + pack
    ),
    messages=[{"role": "user", "content": "Which questions use the Yes or no list?"}],
)

for block in response.content:
    if block.type == "text":
        print(block.text)
```

Les noms de modèles changent. La
[liste des modèles](https://docs.claude.com/en/docs/about-claude/models)
donne les noms actuels. `fallbacks="default"` permet à l'API de réessayer
sur un autre modèle si celui-ci décline la requête. C'est une fonction en
bêta : l'appel passe donc par `client.beta.messages`.

Deux détails sont faciles à rater.

**`response.content` est une liste de blocs, pas une chaîne.** Une réponse
peut commencer par un bloc `thinking`, ou contenir d'autres sortes de blocs.
Vérifiez `block.type` avant de lire `block.text`. Un code qui lit
`response.content[0].text` casse dès que le premier bloc n'est pas du texte.

**Dites quoi faire quand la réponse manque.** Sans la phrase « If the answer
is not there, say so », un modèle interrogé sur un point que le dossier ne
couvre pas répondra souvent quand même. Interrogez-le sur le revenu, que
cette enquête ne couvre pas, et il décrira peut-être une question type sur
le revenu. Avec la phrase, vous obtenez « les métadonnées ne le disent
pas », qui est la réponse que vous voulez.

La partie autour de l'appel n'a pas besoin de clé : vérifiez-la avant de
dépenser de l'argent. Ce bloc construit l'invite système à partir d'un
dossier plus court, les éléments seulement, et en affiche la taille. Un
jeton vaut environ 4 caractères d'anglais, et vous payez l'invite système à
chaque requête :

<!-- runnable -->

```python
from ddigraph import iter_graph, urn
from ddigraph.ir.model import Text


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


lines = ["The survey contains these items. Do not invent items that are not listed."]
for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml"):
    for node in chunk.nodes:
        if node.label != "Dataset":
            name = node.properties.get("name") or node.properties.get("label")
            lines.append(f"- {node.label}: {plain(name) if name else urn.text(node.identity)}")
pack = "\n".join(lines)

system = (
    "Answer questions about this survey using only the structure below. "
    "If the answer is not there, say so rather than guessing.\n\n" + pack
)
print(system.splitlines()[0])
print(len(system), "characters, about", len(system) // 4, "tokens")
```

Résultat attendu :

<!-- output -->

```text
Answer questions about this survey using only the structure below. If the answer is not there, say so rather than guessing.
2822 characters, about 705 tokens
```

## 4. Quand le graphe est trop gros, chercher d'abord

Quatre-vingt-dix nœuds tiennent dans une invite. Soixante mille, non, et
les envoyer tous gaspillerait de l'argent même s'ils tenaient : la plus
grande partie du graphe n'a rien à voir avec une question donnée.

Donc **cherchez** d'abord : choisissez les nœuds dont parle la question, et
n'envoyez que ceux-là. Pas besoin de base vectorielle pour commencer.
Comparer les mots de la question au texte déjà présent dans le graphe mène
loin. Voici une question qu'un utilisateur de données pose souvent sur une
enquête sur la population active :

<!-- runnable -->

```python
from ddigraph import iter_graph
from ddigraph.ir.model import Text


def plain(value):
    """Return a property as Python has it, and a Text as its string."""
    return value.value if isinstance(value, Text) else value


def relevant(path, question, limit=10):
    """Return nodes whose text overlaps the question."""
    words = {word.lower().strip("?.,") for word in question.split() if len(word) > 3}
    hits = []

    for chunk in iter_graph(path):
        for node in chunk.nodes:
            haystack = " ".join(
                plain(value) for value in node.properties.values() if isinstance(value, (str, Text))
            ).lower()
            score = sum(1 for word in words if word in haystack)
            if score:
                hits.append((score, node))

    hits.sort(key=lambda item: -item[0])
    return [node for _score, node in hits[:limit]]


question = "What does ILOSTAT mean and where does it come from?"
for node in relevant("tests/fixtures/lfs_lifecycle.xml", question):
    print(node.label, "-", plain(node.properties.get("name")))
```

Résultat attendu :

<!-- output -->

```text
QuestionItem - SEX
QuestionItem - AGE
QuestionItem - EDUC
Concept - Place of residence
Concept - Educational attainment
Variable - AGEGRP
Variable - ILOSTAT
```

Sept nœuds au lieu de quatre-vingt-dix. Sur un vrai fichier, c'est deux
cents au lieu de soixante mille, et c'est ce qui rend chaque requête
abordable.

Regardez pourtant les résultats. Les sept ont un score de 1. La variable
`ILOSTAT` correspond à « ilostat », qui est bien le sujet de la question.
Les trois questions correspondent à « what », tiré du texte de leur
question. Deux concepts et la variable `AGEGRP` correspondent à « where »
ou « from », tirés de leur description. Aucun de ces mots ne dit quoi que
ce soit du sujet. Le tri de Python est stable : une égalité garde l'ordre
du fichier, et le seul résultat utile arrive en dernier. Avec une limite
de 5, il n'aurait pas été envoyé du tout. C'est bien pour un premier jet,
et c'est aussi la première chose à améliorer : l'exercice 2 le fait.

## 5. Amener aussi les voisins

Un nœud seul n'est qu'une moitié de réponse. La variable `ILOSTAT` a un
libellé, « Labour force status (ILO) », mais son origine est dans ses
relations : les questions dont elle est dérivée, sa liste de codes et son
concept. Une fois vos résultats en main, suivez donc leurs relations d'un
pas, dans les deux sens, et envoyez ce que vous trouvez :

<!-- runnable -->

```python
from ddigraph import iter_graph, urn
from ddigraph.ir.model import Text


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
    """Return the keys of the nodes whose text shares a word with the question."""
    words = {word.lower().strip("?.,") for word in question.split() if len(word) > 3}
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


def pack_for(question):
    """Return the edges that touch a hit: the hits and their neighbours."""
    hits = relevant(question)
    return "\n".join(
        f"- {nodes[start].label} {name_of(nodes[start])} --{rel_type}--> "
        f"{nodes[end].label} {name_of(nodes[end])}"
        for start, rel_type, end in edges
        if start in hits or end in hits
    )


print(pack_for("What does ILOSTAT mean and where does it come from?"))
```

Résultat attendu :

<!-- output -->

```text
- QuestionConstruct EDUC --REFERENCES_QUESTION--> QuestionItem EDUC
- QuestionConstruct SEX --REFERENCES_QUESTION--> QuestionItem SEX
- Variable AGE "Age in completed years" --REFERENCES_QUESTION--> QuestionItem AGE
- Variable SEX "Sex of the person" --REFERENCES_QUESTION--> QuestionItem SEX
- QuestionItem AGE --USES_CONCEPT--> Concept Demographic characteristics
- QuestionItem EDUC --USES_CODELIST--> CodeList Highest level of education
- QuestionItem EDUC --USES_CONCEPT--> Concept Educational attainment
- QuestionItem SEX --USES_CODELIST--> CodeList Sex
- QuestionItem SEX --USES_CONCEPT--> Concept Demographic characteristics
- Variable ILOSTAT "Labour force status (ILO)" --IN_UNIVERSE--> Universe Persons aged 15 and over living in private households
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem LOOK
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem WORK
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem AVAIL
- Variable ILOSTAT "Labour force status (ILO)" --USES_CODELIST--> CodeList Labour force status (ILO)
- Variable ILOSTAT "Labour force status (ILO)" --USES_CONCEPT--> Concept Labour market status
- Variable EDUC "Highest level of education" --REFERENCES_QUESTION--> QuestionItem EDUC
- Variable EDUC "Highest level of education" --USES_CONCEPT--> Concept Educational attainment
- QuestionItem REGION --USES_CONCEPT--> Concept Place of residence
- QuestionConstruct AGE --REFERENCES_QUESTION--> QuestionItem AGE
- Variable AGEGRP "Age group" --IN_UNIVERSE--> Universe Persons aged 15 and over living in private households
- Variable AGEGRP "Age group" --REFERENCES_QUESTION--> QuestionItem AGE
- Variable AGEGRP "Age group" --USES_CODELIST--> CodeList Age group
- Variable AGEGRP "Age group" --USES_CONCEPT--> Concept Demographic characteristics
- Variable REGION "Region of residence" --USES_CONCEPT--> Concept Place of residence
```

La réponse est maintenant dans le dossier : `ILOSTAT` est dérivée des
questions `WORK`, `LOOK` et `AVAIL`, elle prend ses valeurs dans la liste
de codes « Labour force status (ILO) », et elle couvre les personnes de 15
ans et plus. La plupart des lignes sont du bruit, en revanche. Elles
viennent des six résultats qui correspondaient à « what », « where » ou
« from », et le modèle n'en a pas besoin. Les exercices 2 et 4 font le ménage.

Le dossier ne peut contenir que ce que contient le graphe. Le fichier dit
aussi, en toutes lettres, comment `ILOSTAT` est dérivée : en emploi si
`WORK` vaut Yes, et ainsi de suite. ddigraph garde cette phrase comme
`description` de la variable, mais ce dossier n'affiche que les noms et les
libellés : la phrase n'y est donc pas. Vérifiez ce que garde votre graphe,
et ce qu'envoie votre dossier, avant de promettre une réponse aux
utilisateurs.

La recherche décide quoi envoyer *avant* de savoir comment le modèle va
raisonner. Le [module 15](module-15-tools-over-the-graph.md) renverse la
logique : c'est le modèle qui demande au graphe ce dont il a besoin.
[Préparation à l'IA](../advanced/ai-readiness.md) reprend ces idées en
Cypher, pour un graphe chargé dans Neo4j, avec la recherche vectorielle.

---

## Exercices

!!! example "Mise en situation"
    Votre bureau de statistique veut un assistant de soutien qui réponde aux
    questions sur son Enquête sur la population active. Un premier essai a
    donné des niveaux d'études que l'enquête n'a jamais utilisés. Vous
    ancrez l'assistant dans les métadonnées DDI, et vous gardez chaque
    requête petite.

**Exercice 1 (O2).** Construisez un dossier d'ancrage à partir de
`tests/fixtures/lfs_codebook.xml`, la même enquête en DDI Codebook. Donnez
une ligne par variable, avec son nom et son libellé, le texte de sa question
si elle en a une, ses réponses avec leurs codes (`USES_CATEGORY`, et le
`code` de chaque catégorie) et son concept (`USES_CONCEPT`). Commencez par
une ligne qui dit que la liste est complète.

Résultat attendu :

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

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 2 (O3).** À la section 4, six nœuds n'étaient des résultats
que parce que leur texte contient le mot « what », « where » ou « from ».
Donnez à `relevant` un ensemble de **mots vides**, des mots courants qui ne
disent rien du sujet, comme `what`, `which`, `does`, `where` et `from`. Affichez ensuite à
nouveau le dossier pour « What does ILOSTAT mean and where does it come
from? ».

Résultat attendu :

```text
- Variable ILOSTAT "Labour force status (ILO)" --IN_UNIVERSE--> Universe Persons aged 15 and over living in private households
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem LOOK
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem WORK
- Variable ILOSTAT "Labour force status (ILO)" --REFERENCES_QUESTION--> QuestionItem AVAIL
- Variable ILOSTAT "Labour force status (ILO)" --USES_CODELIST--> CodeList Labour force status (ILO)
- Variable ILOSTAT "Labour force status (ILO)" --USES_CONCEPT--> Concept Labour market status
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 3 (O4).** Écrivez une fonction `ask(client, pack, question)` qui
envoie la requête de la section 3 et renvoie le texte de la réponse. Vous
n'avez pas de clé : testez-la donc avec un **client de substitution**, une
petite classe qui a la même forme `client.beta.messages.create`, qui note ce
qu'on lui envoie et renvoie une réponse dont le premier bloc est un bloc
`thinking`. Demandez « Which questions use the Yes or no list? », et
affichez le modèle qu'il a reçu, la dernière ligne de l'invite système et
la réponse.

Résultat attendu :

```text
Model: claude-opus-5-5
System ends with: - QuestionItem AVAIL --USES_CODELIST--> CodeList Yes or no
Answer: WORK, LOOK and AVAIL use the Yes or no list.
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

    ```text
    Model: claude-opus-5-5
    System ends with: - QuestionItem AVAIL --USES_CODELIST--> CodeList Yes or no
    Answer: WORK, LOOK and AVAIL use the Yes or no list.
    ```

    Ici, `response.content[0]` est le bloc `thinking`, qui n'a pas de
    `text`. La lecture selon `block.type` le saute. Avec une vraie clé,
    passez `anthropic.Anthropic()` comme `client`, et rien d'autre ne change.

**Exercice 4 (O2).** Dans le dossier de la section 2, les séquences, les
constructs de question et le `IfThenElse` sont du câblage : ils disent
comment le questionnaire se déroule, pas ce qu'il demande. Laissez de côté
les nœuds `Sequence`, `QuestionConstruct` et `IfThenElse`. À leur place,
suivez la chaîne de l'instrument jusqu'à ses questions (`HAS_CONSTRUCT`,
`THEN` et `ELSE`, puis `REFERENCES_QUESTION`) et écrivez une ligne `ASKS`
par question. Affichez les lignes `ASKS` et la taille du nouveau dossier.

Résultat attendu :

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

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi une réponse plausible mais non ancrée sur une enquête est-elle pire que pas de réponse du tout ?"
    **A.** Parce que les modèles se trompent toujours sur les enquêtes.

    **B.** Parce qu'elle a l'air juste, donc personne ne la vérifie, et ce n'est pas ce que votre enquête demandait.

    **C.** Parce qu'elle coûte plus de jetons qu'une réponse ancrée.

    **D.** Parce que le modèle refuse les questions qu'il ne peut pas ancrer.

    ??? success "Réponse"
        **B.** Un modèle qui a lu beaucoup d'enquêtes écrit des options de
        réponse qui ont l'air justes. C'est là le danger : une réponse
        fausse qui a l'air fausse se repère, une réponse plausible non. A
        est trop fort : le modèle tombe souvent près, et c'est justement
        pour cela que ses erreurs passent.

???+ question "Question 2 (O2) : Votre dossier liste tous les nœuds d'une enquête, mais aucune relation. À quelle question ne peut-il pas répondre ?"
    **A.** « Y a-t-il une question sur les études ? »

    **B.** « Quelle liste de codes la question sur les études utilise-t-elle ? »

    **C.** « Comment s'appelle le questionnaire ? »

    **D.** « Y a-t-il une catégorie appelée Unemployed ? »

    ??? success "Réponse"
        **B.** La liste de codes qu'utilise une question est un lien entre
        deux nœuds, `USES_CODELIST`. Une liste de nœuds montre que la
        question et la liste de codes existent, mais pas que l'une utilise
        l'autre. Les trois autres portent sur un seul nœud : la liste seule
        y répond.

???+ question "Question 3 (O3) : La recherche par mots-clés renvoie la variable ILOSTAT pour la question « Where does ILOSTAT come from? ». Pourquoi ajouter ses voisins avant de l'envoyer ?"
    **A.** Pour allonger le dossier, afin que le modèle le prenne au sérieux.

    **B.** Parce que les questions dont elle est dérivée sont à une relation, et qu'aucun mot de la question ne les nomme.

    **C.** Parce que l'API refuse un dossier d'un seul nœud.

    **D.** Parce que les voisins sont toujours plus pertinents que le résultat lui-même.

    ??? success "Réponse"
        **B.** La réponse, les questions `WORK`, `LOOK` et `AVAIL`, se
        trouve dans les nœuds à une relation de la variable, et aucun mot de
        la question n'y correspond. Un pas le long des relations les amène.
        D exagère : les voisins complètent un résultat, ils ne le remplacent
        pas.

???+ question "Question 4 (O4) : Votre code affiche response.content[0].text. Il marchait hier, et il échoue aujourd'hui avec une AttributeError. Quelle est la cause probable ?"
    **A.** La clé d'API a expiré.

    **B.** Le premier bloc de la réponse du jour n'est pas un bloc de texte, par exemple un bloc `thinking`.

    **C.** Le dossier était trop long.

    **D.** `content` est une chaîne, et les chaînes n'ont pas de `text`.

    ??? success "Réponse"
        **B.** `response.content` est une liste de blocs de plusieurs types,
        et le premier n'est pas toujours du texte. Parcourez les blocs et
        gardez ceux dont le `type` vaut `"text"`. D est l'image tentante,
        mais `content` est une liste, jamais une chaîne.

???+ question "Question 5 (O4) : Pourquoi l'invite système dit-elle « If the answer is not there, say so rather than guessing » ?"
    **A.** Sans elle, l'API renvoie une erreur pour les questions que le dossier ne couvre pas.

    **B.** Sans elle, un modèle répond souvent quand même à partir de ce qu'il sait, ce qui est la devinette que vous vouliez éviter.

    **C.** Elle raccourcit la réponse.

    **D.** Elle active le modèle de repli.

    ??? success "Réponse"
        **B.** Le dossier limite ce que le modèle doit utiliser, et cette
        phrase dit quoi faire à cette limite. A est faux : l'API ne vérifie
        jamais votre dossier. D confond avec `fallbacks="default"`, qui
        concerne un modèle qui décline une requête.

---

## Vérifiez vos acquis

- [ ] Je sais expliquer pourquoi la réponse plausible d'un modèle sur une enquête est un risque, et ce que change un dossier d'ancrage. (O1)
- [ ] Je sais construire un dossier d'ancrage à partir d'`iter_graph`, avec les valeurs `Text` déballées, `urn.text` comme nom de secours, et les relations incluses. (O2)
- [ ] Je sais retrouver par mots-clés les seuls nœuds dont une question a besoin, et y ajouter leurs voisins à une relation de distance. (O3)
- [ ] Je sais envoyer un dossier à un modèle dans l'invite système, dire quoi faire quand la réponse manque, et lire `response.content` selon le type de bloc. (O4)

---

Suivant : [Module 15 : Donner à un modèle des outils sur le graphe](module-15-tools-over-the-graph.md)
