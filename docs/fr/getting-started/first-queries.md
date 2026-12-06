---
description: >-
  Des requêtes Cypher pas à pas pour explorer les métadonnées DDI chargées dans Neo4j par ddigraph.
---

# Vos premières requêtes

Vous venez de charger un fichier DDI dans Neo4j. Et maintenant ?

Cette page vous montre comment explorer les données que vous venez de charger. Vous allez
exécuter vos premières requêtes Cypher, voir les résultats et comprendre ce que chaque
requête fait — étape par étape. Aucune expérience préalable en base de données n'est requise.

---

## Que s'est-il passé lors du chargement ?

Quand ddigraph a chargé votre fichier DDI XML, il l'a transformé en **graphe** — un ensemble
de **nœuds** (des choses) reliés par des **relations** (des liens entre les choses).

Imaginez ceci :

- Un **nœud** ressemble à une ligne dans un tableur. Il représente une chose précise,
  comme une question, une variable ou un concept.
- Une **relation** est une flèche qui relie deux nœuds. Elle indique comment ils sont liés
  (par exemple, « La variable AGE *est recueillie par* la question Q1 »).

Pour un fichier DDI Codebook, ddigraph crée des nœuds comme :

| Type de nœud | Ce qu'il représente |
|---|---|
| `Dataset` | Votre enquête ou étude |
| `Variable` | Une colonne dans vos données (ex. : âge, revenu) |
| `Question` | La question posée pour remplir une variable |
| `Concept` | Un sujet ou une idée précis |
| `Category` | Un choix de réponse |
| `CodeScheme` | Une liste partagée de choix de réponses |

Un fichier DDI Lifecycle (DDI-L) emploie d'autres noms. Ses questions sont
des nœuds `QuestionItem`. Ses listes de réponses sont des nœuds `CodeList`,
reliés à chaque `Category` par `HAS_CATEGORY`. Chaque `QuestionItem` est
relié à son `Concept` par `USES_CONCEPT`. Les deux types de fichiers
rangent le texte des questions dans `question_text`. Les requêtes
ci-dessous fonctionnent sur les deux types de fichiers, ou donnent les deux
formes.

Chaque nœud porte aussi l'étiquette `DDINode` et une clé `key`, qui le
nomme sans ambiguïté. Son `ddi_id` est l'ID que lui donne le fichier DDI.
Voir [Identité des nœuds](../user-guide/identity.md) pour le détail.

---

## Ouvrir Neo4j Browser

Neo4j Browser est une interface web où vous pouvez exécuter des requêtes Cypher et voir les
résultats sous forme de tableaux ou de graphes visuels.

1. Ouvrez votre navigateur et allez à : `http://localhost:7474`
2. Connectez-vous avec votre nom d'utilisateur et mot de passe Neo4j
   (par défaut : `neo4j` / `password`).
3. Vous verrez une zone de texte en haut. C'est là que vous tapez vos requêtes.
4. Appuyez sur **Ctrl+Entrée** (ou **Cmd+Entrée** sur Mac) pour exécuter une requête.

---

## Vos 8 premières requêtes

### 1. Combien de nœuds y a-t-il dans le graphe ?

```cypher
MATCH (n) RETURN count(n) AS total_noeuds
```

**Ce que ça fait :**

- `MATCH (n)` — trouve tous les nœuds dans la base de données. La lettre `n` est juste
  un nom de variable (vous pouvez utiliser n'importe quelle lettre).
- `RETURN count(n)` — les compte et retourne le nombre.
- `AS total_noeuds` — donne un nom lisible à la colonne de résultat.

**Ce que vous voyez :** Un seul nombre — le total de tous les nœuds.

---

### 2. Quels types de nœuds existent ?

```cypher
MATCH (n) RETURN labels(n) AS type, count(n) AS nombre
ORDER BY nombre DESC
```

**Ce que ça fait :**

- `labels(n)` — obtient les étiquettes de chaque nœud, par exemple
  `["Variable", "DDINode"]`. `DDINode` est sur chaque nœud ; l'autre étiquette est son type.
- `ORDER BY nombre DESC` — trie avec les groupes les plus grands en premier.

**Ce que vous voyez :** Un tableau listant chaque type de nœud et combien il en existe.

---

### 3. Lister vos variables

```cypher
MATCH (v:Variable)
RETURN v.name AS nom, v.label AS libelle
LIMIT 20
```

**Ce que ça fait :**

- `(v:Variable)` — trouve uniquement les nœuds de type `Variable`. La partie `:Variable`
  est le filtre.
- `v.name` et `v.label` — lit des propriétés spécifiques (comme des colonnes) de chaque nœud.
- `LIMIT 20` — retourne seulement les 20 premiers résultats.

**Ce que vous voyez :** Un tableau des noms de variables et leurs libellés.

---

### 4. Trouver une question par mot-clé

```cypher
MATCH (q)
WHERE (q:Question OR q:QuestionItem)
  AND toLower(q.question_text) CONTAINS 'age'
RETURN labels(q) AS type, q.question_text AS question
```

**Ce que ça fait :**

- `WHERE` — filtre les résultats, comme une condition de recherche.
- `q:Question OR q:QuestionItem` — garde les nœuds de l'un ou l'autre type. Un fichier
  Codebook crée les deux : la question propre à une `<var>` est une `Question`, et un
  `<qstnItem>` est un `QuestionItem`. Un fichier DDI-L crée des nœuds `QuestionItem`.
- `q.question_text` — le texte de la question, dans les deux types de fichiers.
- `toLower(...)` — convertit le texte en minuscules pour que la recherche fonctionne
  quelle que soit la casse.
- `CONTAINS 'age'` — garde uniquement les questions qui contiennent le mot « age ».

**Ce que vous voyez :** Toutes les questions dont le texte contient le mot « age ».

---

### 5. Voir ce à quoi une variable est connectée

```cypher
MATCH (v:Variable {name: 'AGE'})-[r]->(autre)
RETURN type(r) AS relation, labels(autre) AS connecte_a,
       coalesce(autre.name, autre.label) AS nom
```

**Ce que ça fait :**

- `{name: 'AGE'}` — trouve la variable spécifique nommée AGE. Remplacez par n'importe
  quel nom de variable de vos données. La requête 3 en donne la liste.
- `-[r]->` — suit toute relation sortante depuis cette variable. `r` capture la relation.
- `type(r)` — obtient le nom de la relation (ex. : `ASKED_AS`, `IN_DATASET`).
- `coalesce(autre.name, autre.label)` — affiche le nom, ou le libellé s'il n'y a pas de nom.

**Ce que vous voyez :** Tout ce à quoi la variable AGE est connectée, et comment.

---

### 6. Afficher le jeu de données et sa structure de premier niveau

```cypher
MATCH (d:Dataset)-[r]-(enfant)
RETURN d.dataset_id AS dataset, type(r) AS lien, labels(enfant) AS type_enfant,
       coalesce(enfant.name, enfant.label) AS nom
LIMIT 30
```

**Ce que ça fait :**

- Part du nœud `Dataset` (la racine de vos données).
- Suit une étape dans les deux sens, car `-[r]-` n'a pas de flèche. Chaque élément
  pointe vers le jeu de données par `IN_DATASET`. Dans un fichier Codebook, l'étude et
  ses citations utilisent aussi `DESCRIBES`, et quelques éléments d'autres types, comme
  `FUNDS` ou `COVERS`. Le jeu de données pointe vers sa politique d'accès par
  `GOVERNED_BY`. Dans un fichier DDI-L, le jeu de données pointe vers chaque élément de
  premier niveau, comme un `Instrument`, par `HAS_ENTRY_POINT`.

Chaque chargement crée un nœud `Dataset`, quelle que soit la variante du fichier. Son
`dataset_id` est le `--dataset-id` donné, ou le nom du fichier sans son extension. Un
fichier dont la racine est
`<DDIInstance>` est détecté comme DDI-L et se valide avec le schéma DDI-L, mais il ne se
charge pas : seul un `FragmentInstance` se charge. Un fichier avec toute autre racine arrête
le chargement avec une erreur.

**Ce que vous voyez :** Les éléments qui appartiennent à votre jeu de données, et la
relation qui relie chacun d'eux au jeu de données.

---

### 7. Compter les choix de réponses

Les deux types de fichiers rangent les choix de réponses différemment : choisissez
l'onglet qui correspond au vôtre.

=== "Codebook"

    ```cypher
    MATCH (v:Variable)-[:USES_CATEGORY]->(cat:Category)
    RETURN v.name AS variable, count(cat) AS nb_choix
    ORDER BY nb_choix DESC
    LIMIT 10
    ```

=== "DDI-L"

    ```cypher
    MATCH (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
    RETURN cl.label AS liste_codes, count(cat) AS nb_choix
    ORDER BY nb_choix DESC
    LIMIT 10
    ```

**Ce que ça fait :**

- `[:USES_CATEGORY]` — suit uniquement les relations de ce type. Dans un fichier
  Codebook, chaque variable est reliée ainsi à ses choix de réponses.
- Dans un fichier DDI-L, une liste de codes contient (`CONTAINS`) ses codes, et chaque
  code est relié à son choix par `HAS_CATEGORY`. `[:CONTAINS*0..1]` fait zéro ou une étape
  `CONTAINS`. La requête marche donc aussi quand un code n'a pas d'ID propre et que la
  liste de codes est reliée directement au choix.
- Regroupe les résultats par variable ou par liste de codes, et compte les catégories de
  chaque groupe.
- Un schéma de catégories Codebook relie aussi ses catégories à un `CodeScheme` par
  `IN_SCHEME`.

**Ce que vous voyez :** Les variables ou listes de codes qui ont le plus de choix de
réponses, en tête.

---

### 8. Trouver ce qui est lié à chaque concept

```cypher
MATCH (c:Concept)<-[:USES_CONCEPT]-(element)
WHERE element:Variable OR element:QuestionItem
RETURN c.label AS concept, labels(element) AS type,
       coalesce(element.question_text, element.label, element.name) AS texte
LIMIT 25
```

**Ce que ça fait :**

- Part de chaque nœud `Concept`.
- Suit les relations `USES_CONCEPT` *en sens inverse* (la flèche `<-` pointe à gauche).
  Dans un fichier Codebook, les liens partent des variables ; dans un fichier DDI-L, ils
  partent des questions.
- `coalesce(...)` — affiche le texte de la question s'il existe, sinon le libellé ou le nom.
- Pour examiner un seul concept, ajoutez un filtre : `(c:Concept {label: 'Age'})`.

**Ce que vous voyez :** Chaque concept, avec les variables ou les questions qui y sont
rattachées.

---

## Et ensuite ?

Maintenant que vous pouvez explorer vos données, voici quelques bonnes prochaines étapes :

- **[Modèle des relations](../user-guide/relationships.md)** — voir la liste complète des types
  de nœuds et de relations dans votre graphe.
- **[Backend Neo4j](../backends/neo4j.md)** — en savoir plus sur la connexion et les requêtes Neo4j.
- **[Référence CLI](../reference/cli.md)** — toutes les commandes disponibles pour charger,
  purger et gérer vos données.
- **[Glossaire](../reference/glossary.md)** — définitions en langage clair de tous les termes
  utilisés dans cette documentation.
