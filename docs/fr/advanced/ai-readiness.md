---
description: >-
  Utiliser les métadonnées DDI avec des modèles de langage : par où
  commencer dans le cours Apprendre, et des recettes Neo4j testées pour la
  recherche, la recherche vectorielle et les contrôles de qualité.
---

# Préparation pour l'IA

Un modèle de langage sait à quoi ressemblent les enquêtes en général. Il ne
sait pas ce que *votre* enquête a demandé : cela se trouve dans vos
métadonnées DDI. Le travail consiste à placer ces faits devant le modèle, et
un graphe facilite la tâche, car les liens entre questions, listes de codes
et flux y sont explicites.

## Commencer par le cours

Deux modules du [programme de formation](../curriculum/index.md) couvrent ce sujet de bout
en bout. Leurs exercices ne demandent ni base de données ni clé d'API. Chaque
exemple est exécuté en CI, sauf les deux qui appellent un modèle.

- [Module 14 : Ancrer un modèle](../curriculum/module-14-grounding-a-model.md) construit un
  « dossier d'ancrage » compact et factuel à partir d'un fichier DDI, puis ne
  récupère que la partie du graphe utile à une question.
- [Module 15 : Des outils sur le graphe](../curriculum/module-15-tools-over-the-graph.md)
  donne au modèle un outil à appeler plutôt qu'un mur de contexte, et
  explique quand chaque approche convient.

Les deux leçons s'appuient sur `ddigraph.iter_graph()`, le flux à partir
duquel s'écrit chaque backend : elles valent donc pour tous les backends. La
suite de cette page reprend les mêmes idées en Cypher, pour des données
déjà chargées dans Neo4j.

## Recettes Neo4j

Elles s'exécutent sur un graphe chargé par `ddigraph load` à partir d'un
fichier DDI-L. Les valeurs comme `$urn` sont des paramètres de requête ;
dans Neo4j Browser, définissez-les avec `:param urn => 'urn:ddi:...'`. La
propriété `urn` d'un nœud DDI-L contient son URN DDI. `ddigraph bootstrap`
l'indexe sur le label `DDINode`, que porte chaque nœud : les recettes
cherchent donc `:QuestionItem:DDINode` pour utiliser cet index.

### Retrouver une question et ses réponses

Première étape habituelle de la recherche : trouver des questions par leur
texte et ramener leurs options de réponse, pour que le modèle les cite au
lieu de les deviner. Un code qui a un ID propre est un nœud entre la liste
de codes et sa catégorie, et `[:CONTAINS*0..1]` couvre ce cas comme l'autre
([modèle des relations](../user-guide/relationships.md)).

```cypher
MATCH (q:QuestionItem)
WHERE toLower(q.question_text) CONTAINS toLower($search_term)
OPTIONAL MATCH (q)-[:USES_CODELIST]->(:CodeList)
               -[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
RETURN q.name, q.question_text, collect(cat.label) AS answer_options
```

### La place d'une question dans le flux

La séquence qui contient une question indique au modèle ce qui la précède
et ce qui la suit. Chaque relation `HAS_CONSTRUCT` a un `ordinal` : la liste
vient donc dans l'ordre du questionnaire.

```cypher
MATCH (seq:Sequence)-[:HAS_CONSTRUCT]->(qc:QuestionConstruct)
      -[:REFERENCES_QUESTION]->(q:QuestionItem:DDINode {urn: $urn})
MATCH (seq)-[h:HAS_CONSTRUCT]->(sibling)
WITH seq, sibling ORDER BY h.ordinal
RETURN seq.urn AS section, collect(sibling.urn) AS constructs_in_section
```

### Comparer les deux branches d'une condition

`COUNT { }` compte les occurrences d'un motif. (L'ancienne forme
`size((a)-->())` a été retirée dans Neo4j 5.)

```cypher
MATCH (ite:IfThenElse)-[:THEN]->(then_branch)
OPTIONAL MATCH (ite)-[:ELSE]->(else_branch)
RETURN ite.condition,
       COUNT { (then_branch)-[:HAS_CONSTRUCT]->() } AS then_length,
       COUNT { (else_branch)-[:HAS_CONSTRUCT]->() } AS else_length
```

### Un voisinage comme contexte

Sérialisez ce sous-graphe dans l'invite pour donner au modèle la structure
autour d'une question. Les relations `IN_DATASET` disent seulement de quel
fichier vient un nœud : le motif les laisse donc de côté.

```cypher
MATCH path = (q:QuestionItem:DDINode {urn: $urn})-[*1..2]-()
WHERE NONE(r IN relationships(path) WHERE type(r) = 'IN_DATASET')
RETURN path
LIMIT 50
```

### Contrôles de qualité

Questions dont la réponse est un code mais qui ne nomment aucune liste de
codes. Un nœud provisoire (`:Unresolved`) représente une question que le
fichier ne fait que citer : les nœuds provisoires sont donc exclus.

```cypher
MATCH (q:QuestionItem)
WHERE q.response_type = 'code' AND NOT q:Unresolved
  AND NOT (q)-[:USES_CODELIST]->()
RETURN q.name, q.question_text
```

Séquences et construits de question qu'aucun chemin n'atteint. Un nœud
Dataset pointe vers les points de départ du fichier par `HAS_ENTRY_POINT` :
ceux-là sont donc exclus. Un schéma de construits de contrôle liste aussi
ses construits par `HAS_CONSTRUCT` : ses relations ne comptent donc pas. Les
parenthèses comptent : `AND` est prioritaire sur `OR`.

```cypher
MATCH (c)
WHERE (c:Sequence OR c:QuestionConstruct)
  AND NOT EXISTS {
    MATCH (parent)-[:HAS_CONSTRUCT|THEN|ELSE|ELSE_IF|WHILE|UNTIL]->(c)
    WHERE NOT parent:ControlConstructScheme
  }
  AND NOT (:Dataset)-[:HAS_ENTRY_POINT]->(c)
RETURN CASE WHEN c:Sequence THEN 'Sequence' ELSE 'QuestionConstruct' END AS type,
       c.urn AS unreachable
```

## Recherche vectorielle dans Neo4j

ddigraph ne calcule pas de plongements. Calculez-les avec le modèle de votre
choix et stockez-les sur les nœuds dans une propriété de type liste, par
exemple `q.embedding`. Un simple rechargement les conserve : il ne fixe que
les propriétés qui appartiennent à ddigraph. Deux cas diffèrent :

- Un chargement avec `--replace`, ou un `load --store` qui réécrit tout le
  jeu de données, supprime d'abord les nœuds du jeu. Recalculez les
  plongements ensuite.
- `ddigraph bootstrap --drop-legacy` supprime tout index dont le nom ne
  commence pas par `ddigraph_`, celui-ci compris. Recréez l'index ensuite.

Créez ensuite un index vectoriel ; il faut Neo4j 5.13 ou plus récent :

```cypher
CREATE VECTOR INDEX question_embeddings IF NOT EXISTS
FOR (q:QuestionItem) ON q.embedding
OPTIONS {indexConfig: {
  `vector.dimensions`: 384,
  `vector.similarity_function`: 'cosine'
}}
```

Interrogez l'index, puis servez-vous du graphe pour ne garder que les
questions de la même section que celle de départ :

```cypher
MATCH (target:QuestionItem:DDINode {urn: $urn})
CALL db.index.vector.queryNodes('question_embeddings', 20, target.embedding)
YIELD node AS similar, score
WHERE similar <> target
  AND EXISTS {
    MATCH (target)<-[:REFERENCES_QUESTION]-(:QuestionConstruct)
          <-[:HAS_CONSTRUCT]-(seq:Sequence)
          -[:HAS_CONSTRUCT]->(:QuestionConstruct)-[:REFERENCES_QUESTION]->(similar)
  }
RETURN similar.name, similar.question_text, score
ORDER BY score DESC
LIMIT 5
```

Pour comparer deux nœuds directement, sans index, utilisez la fonction
intégrée `vector.similarity.cosine(a.embedding, b.embedding)`. Elle demande
Neo4j 5.18 ou plus récent, et aucun plugin.

## Pour aller plus loin

- [Le programme, modules 14 et 15](../curriculum/module-14-grounding-a-model.md) : la version
  indépendante du backend de cette page, testée en CI
- [Index vectoriels Neo4j](https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/vector-indexes/)
- [DDI Lifecycle 3.3](https://ddialliance.org/Specification/DDI-Lifecycle/3.3/)
- [Modèle des relations](../user-guide/relationships.md) : tous les types de
  nœuds et de relations
