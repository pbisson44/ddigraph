---
description: >-
  Module 15 du cours ddigraph : donner à un modèle de langage un outil qui
  parcourt le graphe DDI, jouer un tour du modèle à la main pour éprouver
  l'outil, et choisir entre un dossier d'ancrage et un outil.
---

# Module 15 : Donner à un modèle des outils sur le graphe

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Écrire la définition d'un outil : un nom, une description qui dit quand appeler l'outil, et un schéma d'entrée.
    - **O2.** Programmer un outil comme un parcours du graphe, d'une question à sa liste de codes et à ses catégories, et renvoyer une erreur claire quand rien ne correspond.
    - **O3.** Jouer un tour du modèle à la main : diriger une demande `tool_use` vers votre fonction, et construire le `tool_result` qui repart, avec le `tool_use_id` correspondant.
    - **O4.** Choisir entre un dossier d'ancrage et un outil pour un besoin donné, ou combiner les deux.

**Prérequis :** [Module 14](module-14-grounding-a-model.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur. Une clé d'API Anthropic pour l'unique vraie boucle avec le modèle, que vous pouvez sauter : tous les autres exemples s'exécutent sans elle.

**Nouveau dans ce module :** définitions d'outils, `input_schema`, blocs `tool_use` et `tool_result`, `tool_use_id`, `is_error`, `stop_reason`

---

## 1. La limite d'un dossier

Le module 14 plaçait les faits dans l'invite. Cela marche, et cela cesse de
marcher toujours pour la même raison : il faut décider quoi envoyer *avant*
de savoir ce dont le modèle aura besoin.

Cherchez trop peu, et la réponse n'y est pas. Cherchez trop, et vous le
payez à chaque requête. Certaines questions demandent un parcours qu'on ne
peut pas prévoir. Voici une question simple que les utilisateurs d'une
enquête sur la population active posent tout le temps. La recherche par
mots-clés trouve les deux catégories dont le libellé contient « tertiary »,
et un pas le long des relations amène leurs codes. La réponse, la variable
`EDUC`, est à trois pas : catégorie, code, liste de codes, variable.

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
        if node.label != "Dataset":
            nodes[node.key] = node
    for edge in chunk.relationships:
        if edge.start in nodes:
            edges.append((edge.start, edge.end))


def text_of(node):
    """Return all the text of a node, in lower case."""
    return " ".join(
        plain(v) for v in node.properties.values() if isinstance(v, (str, Text))
    ).lower()


question = "Which variables tell me if someone has a tertiary degree?"
words = {word.lower().strip("?.,") for word in question.split() if len(word) > 3}
hits = {key for key, node in nodes.items() if any(word in text_of(node) for word in words)}
sent = (
    hits
    | {end for start, end in edges if start in hits}
    | {start for start, end in edges if end in hits}
)

print("Kinds of node sent:", sorted({nodes[key].label for key in sent}))
print(
    "Variables sent:",
    sorted(plain(nodes[key].properties["name"]) for key in sent if nodes[key].label == "Variable"),
)
```

Résultat attendu :

<!-- output -->

```text
Kinds of node sent: ['Category', 'Code', 'CodeList', 'Concept', 'QuestionConstruct', 'QuestionItem', 'Variable']
Variables sent: ['REGION']
```

Le dossier contient une variable, mais pas la bonne. `REGION` y est entrée
parce que sa question, « In which region do you live? », contient le mot
« which ». `EDUC`, la réponse, n'y est pas. Vous pourriez ajouter un
deuxième pas, puis un troisième, mais chaque pas grossit chaque requête,
pour chaque question. « Quelles variables viennent de questions à réponse
oui ou non ? » est à quatre pas des catégories `Yes` et `No`, et aucun
mot-clé ne la trouve.

L'autre voie est d'arrêter de deviner. Donnez au modèle un **outil**, et
laissez-le demander.

## 2. Un outil est une fonction plus une description

Un **outil** est une fonction que vous exécutez pour le compte du modèle. Le
modèle n'exécute jamais de code. Il demande un appel, vous exécutez la
fonction, et vous renvoyez le résultat. Pour demander, le modèle a besoin de
trois choses de votre part :

- un **nom** ;
- une **description** qui lui dit quand appeler l'outil ;
- un **schéma d'entrée**, un JSON Schema pour les arguments.

On néglige souvent la description. Le modèle la lit pour décider si l'outil
convient à une demande : elle doit donc dire *quand l'appeler*, pas
seulement ce qu'il fait :

<!-- runnable -->

```python
ANSWER_OPTIONS_TOOL = {
    "name": "get_answer_options",
    "description": (
        "Return the answer options a respondent could choose for a survey "
        "question. Call this whenever the user asks what someone could answer, "
        "what a variable's values mean, or which categories a question uses. "
        "Matches on question text, case-insensitively."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "The question text, or any distinctive part of it.",
            }
        },
        "required": ["question"],
    },
}

print(ANSWER_OPTIONS_TOOL["name"], "->", sorted(ANSWER_OPTIONS_TOOL["input_schema"]["properties"]))
```

Résultat attendu :

<!-- output -->

```text
get_answer_options -> ['question']
```

## 3. L'outil parcourt le graphe

Voici la fonction. C'est le chemin des listes de codes du module 9, emballé
pour prendre une question et renvoyer ses options :

1. Trouver le `QuestionItem` dont le texte correspond.
2. Suivre `USES_CODELIST` jusqu'à sa liste de codes.
3. Depuis la liste de codes, suivre `CONTAINS` jusqu'à chaque code, ou
   rester sur la liste, puis `HAS_CATEGORY` jusqu'à la catégorie. En Cypher,
   cela s'écrit `(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)`.

La troisième étape couvre les deux formes d'une liste de codes. Un code DDI
3.2 ou 3.3 a un ID, comme dans cette enquête : c'est donc un nœud entre la
liste de codes et sa catégorie. Un code sans ID, comme en DDI 3.1, laisse
la catégorie sur la liste de codes elle-même. L'exercice 3 montre les deux.

L'onglet Memory parcourt l'IR en Python, sans base de données. L'onglet
Neo4j charge le même fichier dans Neo4j, comme jeu de données `m15-survey`,
et le parcourt en Cypher. L'outil donne les mêmes réponses des deux côtés,
et le modèle ne peut pas faire la différence. Une base de données ne garde
pas l'ordre du fichier : le Cypher trie donc les réponses selon la `value`
de leur code, `1` en premier.

=== "Memory"

    <!-- runnable -->

    ```python
    import json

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
                # Un code doté d'un ID est un nœud que sa liste de codes CONTAINS, et
                # la catégorie dépend du code. Un code sans ID laisse la
                # catégorie sur la liste de codes elle-même.
                for owner in [code_list, *follow(code_list, "CONTAINS")]:
                    for category in follow(owner, "HAS_CATEGORY"):
                        found = nodes[category]
                        options.append(plain(found.properties.get("label")))
            return {"question": text, "options": options}

        return {"error": f"No question matching {question!r}"}


    print(json.dumps(get_answer_options("education"), indent=2))
    print(json.dumps(get_answer_options("income"), indent=2))
    ```

    Résultat attendu :

    <!-- output -->

    ```text
    {
      "question": "What is the highest level of education you have completed?",
      "options": [
        "Primary or less (ISCED 0-1)",
        "Lower secondary (ISCED 2)",
        "Upper secondary (ISCED 3)",
        "Post-secondary non-tertiary (ISCED 4)",
        "Tertiary (ISCED 5-8)"
      ]
    }
    {
      "error": "No question matching 'income'"
    }
    ```

=== "Neo4j"

    <!-- runnable: neo4j -->

    ```python
    import json
    import os

    from neo4j import GraphDatabase

    import ddigraph
    from ddigraph.lens.neo4j import Neo4jLens

    ddigraph.load("tests/fixtures/lfs_lifecycle.xml", dataset_id="m15-survey", replace=True)
    driver = GraphDatabase.driver(
        os.environ["DDIGRAPH_NEO4J_URI"],
        auth=(os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"]),
    )

    # Le même parcours en Cypher : question, liste de codes, code (ou aucun), catégorie,
    # avec les réponses dans l'ordre de leurs codes
    ANSWER_OPTIONS = """
    MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
    WHERE toLower(q.question_text) CONTAINS toLower($question)
    OPTIONAL MATCH (q)-[:USES_CODELIST]->(:CodeList)-[:CONTAINS*0..1]->(code)-[:HAS_CATEGORY]->(cat:Category)
    WITH q, cat ORDER BY code.value
    RETURN q.question_text AS question, collect(cat.label) AS options
    """


    def get_answer_options(question: str) -> dict:
        """The tool's implementation. Its return value goes back to the model."""
        records, _, _ = driver.execute_query(ANSWER_OPTIONS, question=question, dataset="m15-survey")
        if not records:
            return {"error": f"No question matching {question!r}"}
        return {"question": records[0]["question"], "options": records[0]["options"]}


    print(json.dumps(get_answer_options("education"), indent=2))
    print(json.dumps(get_answer_options("income"), indent=2))

    Neo4jLens(driver).purge("m15-survey")  # ménage : retire le jeu de données de ce module
    driver.close()
    ```

    Résultat attendu :

    <!-- output -->

    ```text
    {
      "question": "What is the highest level of education you have completed?",
      "options": [
        "Primary or less (ISCED 0-1)",
        "Lower secondary (ISCED 2)",
        "Upper secondary (ISCED 3)",
        "Post-secondary non-tertiary (ISCED 4)",
        "Tertiary (ISCED 5-8)"
      ]
    }
    {
      "error": "No question matching 'income'"
    }
    ```

Le second appel compte autant que le premier. Cette enquête n'a pas de
question sur le revenu, et l'outil le dit. **Renvoyez une erreur claire,
pas un résultat vide.** Pour un modèle, `{"options": []}` se lit « cette
question n'a pas d'options de réponse ». C'est faux, et le modèle le
rapporterait comme un fait. Une `error` lui dit que la recherche a échoué,
et il le dira.

## 4. Un tour du modèle, à la main

Comment l'outil rencontre-t-il le modèle ? L'échange a toujours la même
forme :

1. Vous envoyez la question, avec les définitions des outils.
2. Le modèle répond par un bloc **`tool_use`** : le nom de l'outil, son
   entrée et un `id`. Le `stop_reason` de la réponse vaut `"tool_use"`.
3. Vous exécutez la fonction, et renvoyez un bloc **`tool_result`**, dans un
   tour `user`. Son `tool_use_id` reprend l'`id`, pour que l'API puisse
   associer le résultat à l'appel.
4. Le modèle lit le résultat et écrit sa réponse.

Vous pouvez jouer vous-même le rôle du modèle à l'étape 2, avec un bloc
`tool_use` écrit à la main. Cela éprouve votre côté de l'échange sans clé.
`SimpleNamespace` construit un objet qui a les mêmes attributs qu'un bloc du
SDK d'Anthropic :

<!-- runnable -->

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


def tool_results(content):
    """Run each tool_use block of a reply; return the user turn that answers it."""
    results = []
    for block in content:
        if block.type != "tool_use":
            continue
        output = TOOLS[block.name](**block.input)
        result = {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(output)}
        if "error" in output:
            result["is_error"] = True
        results.append(result)
    return {"role": "user", "content": results}


# La réponse du modèle, écrite à la main : du texte, puis une demande d'outil
reply = [
    SimpleNamespace(type="text", text="I will look up the answer options."),
    SimpleNamespace(
        type="tool_use",
        id="toolu_01",
        name="get_answer_options",
        input={"question": "look for work"},
    ),
]
print(json.dumps(tool_results(reply), indent=2))
```

Résultat attendu :

<!-- output -->

```text
{
  "role": "user",
  "content": [
    {
      "type": "tool_result",
      "tool_use_id": "toolu_01",
      "content": "{\"question\": \"In the last four weeks, did you look for work?\", \"options\": [\"Yes\", \"No\"]}"
    }
  ]
}
```

Ce tour est exactement ce qui repart vers l'API. Le `content` d'un
`tool_result` est une chaîne : le dictionnaire voyage donc en JSON. Quand
l'outil renvoie une erreur, `tool_results` met aussi `is_error`, qui dit
clairement au modèle que l'appel a échoué.

## 5. La vraie boucle

Avec une clé, les mêmes pièces font tourner un vrai modèle. Ce bloc appelle
l'API d'Anthropic. Il lui faut le paquet `anthropic` et une clé d'API : la
suite de tests ne l'exécute donc pas. Il utilise `ANSWER_OPTIONS_TOOL` et
`get_answer_options` des sections 2 et 3 :

```python
import anthropic

client = anthropic.Anthropic()

messages = [
    {"role": "user", "content": "What can people answer when asked if they looked for work?"}
]

response = client.beta.messages.create(
    model="claude-opus-5-5",
    max_tokens=16000,
    betas=["server-side-fallback-2026-07-01"],
    fallbacks="default",
    tools=[ANSWER_OPTIONS_TOOL],
    messages=messages,
)

if response.stop_reason == "tool_use":
    tool_call = next(block for block in response.content if block.type == "tool_use")
    result = get_answer_options(**tool_call.input)

    messages.append({"role": "assistant", "content": response.content})
    messages.append(
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": tool_call.id,
                    "content": json.dumps(result),
                }
            ],
        }
    )

    response = client.beta.messages.create(
        model="claude-opus-5-5",
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        tools=[ANSWER_OPTIONS_TOOL],
        messages=messages,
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

Trois choses sont faciles à rater :

- **Ajoutez tout `response.content`**, pas seulement son texte. Il contient
  le bloc `tool_use`, et la requête suivante en a besoin pour associer votre
  résultat à l'appel.
- **Le `tool_use_id` doit correspondre** à l'`id` de l'appel. C'est ainsi
  que l'API associe un résultat à son appel, et il n'est pas facultatif.
- **Un tour n'est pas la boucle.** Un modèle peut appeler un outil, lire le
  résultat, puis en appeler un autre. Le vrai code boucle tant que
  `stop_reason` vaut `"tool_use"`, et exécute chaque bloc `tool_use` d'une
  réponse, comme le fait `tool_results` à la section 4. Le SDK d'Anthropic
  fournit aussi un *tool runner* qui boucle pour vous.

## 6. Un dossier ou un outil ?

| | Dossier d'ancrage (module 14) | Outils (ce module) |
| --- | --- | --- |
| Taille du graphe | Petit, ou réduit après recherche | Toute taille |
| Forme des questions | Connue d'avance | Ouverte |
| Allers-retours | Un | Deux ou plus |
| Échoue en | Omettant ce qu'il fallait | Appelant le mauvais outil |

Les deux se combinent bien. Un petit dossier dit au modèle ce qu'est
l'enquête et quelles sortes d'éléments elle contient. Les outils lui
permettent d'aller chercher les détails. Le dossier reste bon marché, car il
n'a plus besoin d'être complet :

<!-- runnable -->

```python
from collections import Counter

from ddigraph import iter_graph

counts = Counter(
    node.label
    for chunk in iter_graph("tests/fixtures/lfs_lifecycle.xml")
    for node in chunk.nodes
    if node.label != "Dataset"
)
kinds = ", ".join(f"{count} {label}" for label, count in sorted(counts.items()))
print(f"This survey holds {kinds}. Use the tools to look up details.")
```

Résultat attendu :

<!-- output -->

```text
This survey holds 23 Category, 23 Code, 6 CodeList, 5 Concept, 1 IfThenElse, 1 Instrument, 8 QuestionConstruct, 8 QuestionItem, 2 Sequence, 2 Universe, 7 Variable. Use the tools to look up details.
```

Cette seule ligne va dans l'invite système. Quelle que soit la taille de
l'enquête, elle reste une ligne.

---

## Exercices

!!! example "Mise en situation"
    Votre assistant du module 14 répond maintenant à des questions sur un
    catalogue de milliers de variables, issues de nombreuses enquêtes. Un
    dossier ne peut plus les contenir. Vous donnez des outils à
    l'assistant, et vous testez chacun avant qu'il ne rencontre un modèle.

**Exercice 1 (O1, O2).** Écrivez un second outil, `find_questions_about`, sur
`tests/fixtures/lfs_codebook.xml` : à partir d'un concept, il renvoie
chaque variable qui utilise ce concept (`USES_CONCEPT`), avec le nom et le
texte de question de la variable. Écrivez aussi sa définition, avec une
description qui dit quand l'appeler. Affichez le nom de l'outil, puis les
résultats pour `demographic characteristics` et pour `health`.

Résultat attendu :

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

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 2 (O3).** Un modèle peut demander plusieurs outils dans une même
réponse. Écrivez à la main une réponse avec deux blocs `tool_use` :
`get_answer_options` pour `education` (id `toolu_01`) et pour `income` (id
`toolu_02`). Renvoyez **un seul** tour `user` qui contient les deux
résultats, chacun avec son `tool_use_id`, et marquez celui qui échoue avec
`is_error`. Affichez le `tool_use_id` et le `is_error` de chaque résultat.

Résultat attendu :

```text
Turns to send: 1
toolu_01 is_error=False
toolu_02 is_error=True
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

    ```text
    Turns to send: 1
    toolu_01 is_error=False
    toolu_02 is_error=True
    ```

    Tous les résultats d'une réponse repartent dans un seul tour `user`. Les
    répartir sur plusieurs tours apprend au modèle à ne plus demander
    d'outils en parallèle. `is_error` empêche la recherche ratée de passer
    pour un fait.

**Exercice 3 (O2).** En DDI 3.2 et 3.3, un code a son propre ID, comme dans
cette enquête. En DDI 3.1, et dans bien des fichiers anciens d'archives, il
n'en a pas. Faites une copie de `tests/fixtures/lfs_lifecycle.xml` où
chaque `<l:Code>` perd son URN, son agence, son ID et sa version. Sur la
copie, comparez deux parcours de la liste de codes `Yes or no` à ses
catégories : l'un passe toujours par les codes (`CONTAINS`, puis
`HAS_CATEGORY`), l'autre suit `CONTAINS` zéro ou une fois, comme le fait
`get_answer_options`.

Résultat attendu :

```text
Through the codes: []
CONTAINS zero or one time: ['Yes', 'No']
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

**Exercice 4 (O4).** Vous devez choisir pour un catalogue de 3 000 variables
oui/non. Construisez un tel Codebook (comme au module 13), et mesurez deux
coûts : un dossier complet, avec une ligne par variable et ses réponses, et
le résultat d'un appel d'outil pour une variable. Affichez la taille de
chacun, et le nombre d'appels d'outil qui coûteraient autant qu'un dossier.

Résultat attendu :

```text
Full pack: 73971 characters, about 18492 tokens per request
One tool result: 55 characters
Tool calls for the cost of one pack: 1344
```

??? success "Réponse"
    <!-- runnable -->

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

    <!-- output -->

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

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi la description est-elle la partie la plus importante de la définition d'un outil ?"
    **A.** Parce que l'API refuse un outil qui n'en a pas.

    **B.** Parce que le modèle la lit pour décider s'il appelle l'outil : elle doit donc dire quand l'outil s'applique.

    **C.** Parce qu'elle est montrée à l'utilisateur.

    **D.** Parce qu'elle fixe les types des entrées.

    ??? success "Réponse"
        **B.** Le modèle choisit les outils d'après leurs descriptions. Une
        description qui dit seulement ce que fait la fonction laisse le
        modèle deviner quand s'en servir. D est le rôle du schéma d'entrée,
        pas de la description.

???+ question "Question 2 (O2) : Votre outil ne trouve aucune question qui corresponde aux mots de l'utilisateur. Pourquoi renvoyer une erreur plutôt que {\"options\": []} ?"
    **A.** Parce que JSON ne peut pas contenir de liste vide.

    **B.** Parce qu'une liste vide se lit « cette question n'a pas d'options de réponse », ce qui est faux, et le modèle le rapportera comme un fait.

    **C.** Parce que l'API relance un appel qui renvoie une erreur.

    **D.** Parce qu'une liste vide coûte plus de jetons.

    ??? success "Réponse"
        **B.** Un résultat vide affirme quelque chose sur l'enquête. Une
        erreur affirme quelque chose sur la recherche, et c'est ici la
        vérité. C est faux : l'API ne relance pas vos outils ; le modèle peut
        choisir de rappeler.

???+ question "Question 3 (O3) : Vous envoyez un tool_result dont le tool_use_id ne correspond pas à l'id de l'appel. Qu'est-ce qui ne va pas ?"
    **A.** Rien : l'API associe les résultats dans l'ordre.

    **B.** L'API ne peut pas associer le résultat à l'appel, et refuse la requête.

    **C.** Le modèle ignore le résultat et devine.

    **D.** L'outil s'exécute à nouveau.

    ??? success "Réponse"
        **B.** Le `tool_use_id` est ce qui relie un résultat à son appel, et
        chaque bloc `tool_use` a besoin de son résultat. A est le raccourci
        tentant : avec deux appels dans une même réponse, l'ordre seul
        pourrait intervertir deux réponses.

???+ question "Question 4 (O3) : Après la première réponse, vous n'ajoutez que son texte à messages, puis vous envoyez le tool_result. Pourquoi la requête suivante échoue-t-elle ?"
    **A.** Parce que le texte est trop long.

    **B.** Parce que le bloc `tool_use` manque dans l'historique : le `tool_result` renvoie à un appel que l'API n'a jamais vu.

    **C.** Parce qu'un tour `user` ne peut pas suivre un tour `assistant`.

    **D.** Parce qu'il faut définir l'outil à nouveau.

    ??? success "Réponse"
        **B.** Ajoutez tout `response.content`. Le bloc `tool_use` qu'il
        contient est ce à quoi répond le `tool_result`. D semble plausible,
        mais vous envoyez de toute façon `tools` à chaque requête ; la pièce
        manquante est l'appel.

???+ question "Question 5 (O4) : Une équipe d'enquête pose chaque jour les cinq mêmes questions sur un petit instrument. Dossier ou outil ?"
    **A.** Un outil, toujours : c'est la manière moderne.

    **B.** Un dossier : le graphe est petit et les questions sont connues, donc une seule requête avec les faits est moins chère et plus simple.

    **C.** Ni l'un ni l'autre : le modèle connaît déjà l'instrument.

    **D.** Les deux, avec un dossier qui liste chaque nœud et un outil par nœud.

    ??? success "Réponse"
        **B.** Un petit graphe et des questions connues sont le cas idéal
        d'un dossier : un seul aller-retour, rien à appeler. Un outil vaut
        son aller-retour de plus quand le graphe est grand ou que les
        questions sont ouvertes. C est l'erreur par laquelle a commencé le
        module 14.

---

## Vérifiez vos acquis

- [ ] Je sais écrire la définition d'un outil avec un nom, une description qui dit quand l'appeler, et un schéma d'entrée. (O1)
- [ ] Je sais programmer un outil comme un parcours du graphe, d'une question à ses catégories, et renvoyer une erreur claire quand rien ne correspond. (O2)
- [ ] Je sais diriger à la main une demande `tool_use` vers ma fonction, et construire le `tool_result` qui repart avec le `tool_use_id` correspondant. (O3)
- [ ] Je sais choisir entre un dossier d'ancrage et un outil pour un besoin donné, ou combiner les deux. (O4)

---

Suivant : [Module 16 : Projets de synthèse](module-16-capstone.md)
