---
description: >-
  ddigraph.query : une petite requête de graphe typée, écrite une fois en Python, à laquelle Neo4j,
  RDF, Oxigraph, PostgreSQL, DuckDB et la lentille en mémoire répondent avec les mêmes lignes, et
  conform query, qui le vérifie.
---

# Requêtes sur tous les moteurs

ddigraph écrit un même graphe dans plusieurs backends : Neo4j, RDF, Oxigraph,
PostgreSQL, DuckDB et une lentille en mémoire. Chaque backend a son propre langage de requête.
Cypher et SPARQL se ressemblent, mais ils ne comptent pas les lignes de la
même façon, et ne traitent pas non plus une valeur absente de la même
façon. Deux requêtes qui se ressemblent peuvent donc donner des réponses
différentes.

`ddigraph.query` règle ce problème. Vous écrivez une requête une seule fois,
en Python. ddigraph la traduit en Cypher pour Neo4j, en SPARQL pour RDF et
Oxigraph, et en SQL pour PostgreSQL et DuckDB. Un évaluateur de référence l'exécute en Python, sur la lentille en
mémoire. Chaque moteur donne les mêmes lignes. `python -m ddigraph.conform
query` le vérifie, sur des centaines de requêtes générées.

La requête est petite à dessein. C'est un noyau du filtrage par motifs de
GQL : motifs de nœuds et de relations, filtres, retours, tri et limite.
Elle ne demande aucun extra optionnel, sauf celui du backend où vous
l'exécutez.

## Une première requête

L'exemple ci-dessous lit `survey.xml`, un fichier DDI-L, dans la lentille en
mémoire. Il demande ensuite quelles catégories contient la liste de codes
de chaque question.

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.ir.model import Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, asc, edge, evaluate, node, prop

lens = MemoryLens()
lens.write(ir.parse("survey.xml", dataset_id="survey"), dataset_id="survey")

query = Query(
    match=[
        node("q", "QuestionItem"),
        node("l", "CodeList"),
        node("c", "Category"),
        edge("q", "USES_CODELIST", "l"),
        edge("l", "HAS_CATEGORY", "c"),
    ],
    returns=[prop("q", "name"), prop("c", "label")],
    order_by=[asc(prop("q", "name")), asc(prop("c", "label"))],
)
rows = evaluate(query, lens)
print(rows)
assert rows == [(Text("Q1"), Text("Under 18"))]
```

```text
[(Text(value='Q1', lang=None), Text(value='Under 18', lang=None))]
```

Chaque ligne est un tuple de valeurs simples : une clé, une chaîne, un
entier, ou un `Text` pour une propriété textuelle, qui garde sa langue. Une
valeur absente est `None`.

## La même requête en Cypher et en SPARQL

`to_cypher(query)` donne le texte Cypher et ses paramètres. Chaque littéral
est un paramètre. Cette requête n'en a aucun :

```cypher
CYPHER 5
MATCH (q:DDINode:QuestionItem)
MATCH (l:DDINode:CodeList)
MATCH (c:DDINode:Category)
MATCH (q)-[:USES_CODELIST]->(l)
MATCH (l)-[:HAS_CATEGORY]->(c)
RETURN q.name AS `q.name`, c.label AS `c.label`, c.label_lang AS `c.label lang`
ORDER BY `q.name`, `c.label`, coalesce(toLower(`c.label lang`), ''), coalesce(`c.label lang`, '')
```

Chaque motif est une clause `MATCH` à lui seul. Une propriété textuelle
revient en deux colonnes : sa valeur et sa langue.

`to_sparql(query)` donne le texte SPARQL, pour le graphe qu'écrivent les
lentilles RDF et Oxigraph :

```sparql
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?_p0 (STR(?_p1) AS ?_t1) (LANG(?_p1) AS ?_l1) (1 AS ?_row)
WHERE {
  ?q ddigraph:key ?_k_q .
  ?q a ddigraph:QuestionItem .
  ?l ddigraph:key ?_k_l .
  ?l a ddigraph:CodeList .
  ?c ddigraph:key ?_k_c .
  ?c a ddigraph:Category .
  ?_e0 rdf:subject ?q ; rdf:predicate ddigraph:usesCodelist ; rdf:object ?l .
  FILTER(STRSTARTS(STR(?_e0), "urn:ddigraph:relationship:"))
  ?_e1 rdf:subject ?l ; rdf:predicate ddigraph:hasCategory ; rdf:object ?c .
  FILTER(STRSTARTS(STR(?_e1), "urn:ddigraph:relationship:"))
  OPTIONAL { ?q ddigraph:name ?_p0 }
  OPTIONAL { ?c rdfs:label|skos:prefLabel ?_p1 }
}
ORDER BY ASC(!BOUND(?_p0)) ASC(?_p0) ASC(!BOUND(?_t1)) ASC(?_t1) ASC(LCASE(COALESCE(?_l1, ""))) ASC(COALESCE(?_l1, ""))
```

Une relation du motif correspond à l'énoncé que la lentille écrit pour
chaque relation, et non au triplet simple. Deux relations entre les mêmes
nœuds donnent donc deux lignes, comme dans Neo4j. La dernière colonne,
`(1 AS ?_row)`, est là parce que `rdflib` abandonne une ligne dont toutes
les colonnes sont vides.

`to_sql(query, dialect)` et `to_pgq(query)` donnent le texte SQL, pour les
tables qu'écrit la lentille SQL. Voir
[PostgreSQL et DuckDB](../backends/postgresql.md#interroger-avec-ddigraphquery).

`run(query, target)` exécute la requête là où se trouve votre graphe, et
donne les mêmes lignes :

```python
from ddigraph.query import run

run(query, memory_lens)  # the reference evaluator
run(query, neo4j_lens)  # Cypher 25 on Neo4j 2025 or later, Cypher 5 before
run(query, rdf_lens)  # SPARQL, with rdflib
run(query, oxigraph_lens)  # SPARQL, with Oxigraph
run(query, sql_lens)  # SQL; SQL/PGQ on DuckDB with duckpgq loaded
```

`run` accepte aussi un pilote `neo4j`. Passez `cypher="5"` ou `cypher="25"`
pour choisir vous-même la version de Cypher.

## Ce qu'une requête peut dire

| Partie | Fonctions | Sens |
| --- | --- | --- |
| Nœud | `node("v", "Variable")` | Un nœud qui porte cette étiquette de type ; sans étiquette, tout `:DDINode` |
| Relation | `edge("v", "USES_CONCEPT", "c")` | Une relation de `v` vers `c`, dans le sens de l'IR |
| Atteinte | `edge("a", "BASED_ON", "b", hops=(1, 3))` | `b` est atteint depuis `a` en 1 à 3 pas |
| Filtre | `compare`, `is_in`, `exists`, `missing` | Une propriété comparée à un littéral, ou testée |
| Logique | `and_`, `or_`, `not_` | Des filtres combinés |
| Retour | `key("v")`, `prop("v", "name")`, `count()` | Des clés et des propriétés, ou `count(*)` seul |
| Tri | `asc(term)`, `desc(term)` | Trier selon des termes retournés |
| Langue | `lang("v", "label")` | La langue d'une propriété textuelle, dans un filtre |

Une `Query` accepte aussi `distinct=True`, `limit=n` et `dataset_id="..."`.
Un identifiant de jeu de données ne garde que les membres de ce jeu, et son
nœud Dataset, pour chaque variable. Les pas d'une atteinte peuvent passer par
n'importe quel nœud.

Un filtre compare avec `==`, `!=`, `<`, `<=`, `>` ou `>=` :

```python
from ddigraph.query import and_, compare, exists, lang, not_, prop

where = and_(
    compare(prop("v", "name"), "==", "age"),
    not_(compare(lang("v", "label"), "==", "fr")),
    exists(prop("v", "label")),
)
```

## Les règles que suit chaque moteur

### Les lignes forment un multiensemble

Un motif de relation donne une ligne pour chaque relation qu'il trouve.
Deux relations entre les deux mêmes nœuds donnent deux lignes.
`distinct=True` retire les répétitions.

La correspondance est un homomorphisme, comme pour les jointures SQL et
SPARQL. Deux motifs de relation peuvent trouver la même relation, et deux
variables le même nœud. Cypher interdirait une relation deux fois dans un
même motif ; ddigraph écrit donc chaque motif de relation dans son propre
`MATCH`.

### Une valeur absente est inconnue

Un filtre sur une propriété absente est inconnu, comme en SQL. Une ligne
n'est gardée que si son filtre est vrai.

| Filtre, pour un nœud sans `name` | Résultat | Ligne gardée ? |
| --- | --- | --- |
| `name == "age"` | inconnu | non |
| `not (name == "age")` | inconnu | non |
| `name == "age" or label exists` (il existe) | vrai | oui |
| `name == "age" and label missing` (il existe) | faux | non |
| `name missing` | vrai | oui |

`exists` et `missing` ne sont jamais inconnus.

### Textes et langues

Une propriété textuelle se compare par sa chaîne. Sa langue est un terme à
part, `lang(var, name)`, qui se compare sans tenir compte de la casse :
`"EN"` correspond à `en`. Les étiquettes de langue ignorent la casse en BCP
47, et Oxigraph les garde en minuscules. Un texte sans langue a une langue
inconnue.

Un texte DDI-L peut avoir plusieurs langues. Une requête lit la langue
principale, celle de `name` ou de `label`. Les autres sont dans
`name_translations` et `name_translation_langs`, qui sont des listes.

Une propriété liste, comme `external_references`, n'accepte que `exists` et
`missing`.

### Tri et limite

`order_by` trie selon des termes retournés. Les valeurs absentes viennent en
dernier, en ordre croissant comme décroissant. Un texte se trie selon sa
chaîne, puis selon sa langue en minuscules, puis selon sa langue telle
qu'elle est écrite. En ordre croissant, un texte sans langue vient donc en
premier, et `EN` passe avant `en`. `desc` inverse les deux.

`limit` demande un tri sur tous les termes retournés. Sinon, deux moteurs
pourraient garder des lignes différentes.

### Une atteinte doit être DISTINCT

Une atteinte demande si une marche de `min` à `max` relations d'un type
relie deux nœuds (1 <= `min` <= `max` <= 8). Une marche peut prendre une
même relation plus d'une fois, comme le permettent SQL et SPARQL. Les
moteurs comptent différemment les chemins d'une atteinte ; une requête avec
une atteinte doit donc fixer `distinct=True`, et ne peut pas retourner
`count()`.

Cette requête trouve chaque construction qu'un instrument atteint en un à
trois pas. En Cypher 5, une atteinte qui commence à un pas est un motif de
longueur variable :

```cypher
CYPHER 5
MATCH (i:DDINode:Instrument)
MATCH (x:DDINode)
MATCH (i)-[:HAS_CONSTRUCT*1..3]->(x)
RETURN DISTINCT x.ddi_id AS `x.ddi_id`
ORDER BY `x.ddi_id`
```

Un motif de longueur variable de Cypher 5 ne prend jamais une relation deux
fois. Une atteinte qui commence à deux pas ou plus s'écrit donc comme un
test par longueur, chaque pas dans son propre `MATCH`. Cypher 25 peut
prendre une relation deux fois avec `REPEATABLE ELEMENTS` ; il écrit donc
chaque atteinte comme un chemin quantifié. Un serveur Neo4j 5 ne peut pas
planifier celle-ci :

<!-- cypher: skip-explain -->

```cypher
CYPHER 25
MATCH (i:DDINode:Instrument)
MATCH (x:DDINode)
MATCH REPEATABLE ELEMENTS (i)-[:HAS_CONSTRUCT]->{1,3}(x)
RETURN DISTINCT x.ddi_id AS `x.ddi_id`
ORDER BY `x.ddi_id`
```

SPARQL écrit une atteinte comme une union de longueurs fixes : `p`, `p/p`,
`p/p/p`.

SPARQL (rdflib et Oxigraph), et Cypher 5 quand `min` vaut 2 ou plus,
énumèrent chaque marche d'une atteinte. Sur des données avec des cycles, le
temps croît vite avec `max` : chaque pas de plus peut le multiplier. Gardez
donc les atteintes courtes, et n'en lancez pas de longues sur des fichiers
dont vous n'êtes pas sûr.

### Les étiquettes après une purge {#les-etiquettes-apres-une-purge}

Une purge garde un nœud qu'un autre jeu de données contient aussi, avec
toutes ses étiquettes de type et ses propriétés. Par exemple, un fichier
DDI-L et un fichier CDI contiennent la même catégorie, et vous purgez le jeu
de données CDI. Une requête sur `CDICategory` trouve encore le nœud, avec
ses propriétés CDI, sur chaque moteur.

### Où les moteurs diffèrent

Deux cas donnent d'autres lignes sur un moteur :

- **Oxigraph et la casse des langues.** Oxigraph garde une langue en
  minuscules. `"x"@EN` et `"x"@en` y sont donc une seule valeur. Chacune
  revient dans la casse que recommande BCP 47, comme `en` ou `en-GB`.
- **Neo4j et les caractères au-delà de U+FFFF.** Neo4j compare deux chaînes
  par leurs unités de code UTF-16 dans `<`, `<=`, `>` et `>=`. Un caractère
  au-delà de U+FFFF, comme un caractère CJK rare, passe donc avant un
  caractère de U+E000 à U+FFFF, comme une lettre pleine chasse. Les autres
  moteurs le placent après. Cela vaut pour les propriétés str et text, en
  Cypher 5 comme en Cypher 25. `order_by` n'est pas touché.

## Erreurs de typage

Une requête est vérifiée quand vous la construisez. Une étiquette doit être
l'une de celles du modèle, et un type de relation l'un de ses types. Une
propriété doit appartenir à l'étiquette de la variable ; sans étiquette, une
étiquette doit la posséder. Un littéral doit avoir le type de la propriété.
Un nom erroné lève `ValueError`, qui le nomme avec le nom valide le plus
proche :

```text
Unknown label 'QuestionItm'; did you mean 'QuestionItem'?
q:QuestionItem has no property 'questin_text'; did you mean 'question_text'?
l.code_count is an int property: compare it with an int, not '3'
```

Une variable doit être liée par un motif de nœud avant qu'une relation, un
filtre ou un retour ne l'utilise. `IN_DATASET` est refusé : utilisez plutôt
`dataset_id`.

## Vérifier chaque moteur : conform query

`conform query` écrit chaque fichier d'un corpus dans chaque moteur. Il tire
ensuite des requêtes sur le graphe du fichier et exécute chacune sur chaque
moteur. Il compare les lignes de chaque moteur avec celles de l'évaluateur
de référence :

```bash
python -m ddigraph.conform query --corpus tests/fixtures --generated 200 \
    --lens memory neo4j rdf oxigraph
```

```text
codebook_sample.xml -> memory: 0 differences in 200 queries
codebook_sample.xml -> neo4j (Cypher 5): 0 differences in 200 queries
codebook_sample.xml -> rdf: 0 differences in 200 queries
codebook_sample.xml -> oxigraph: 0 differences in 200 queries
...
Total: 0 differences in 8800 queries over 44 checks
```

Cette sortie vient d'un serveur Neo4j 5. Sur Neo4j 2025 ou plus récent,
chaque fichier a aussi une ligne `neo4j (Cypher 25)`.

| Option | Défaut | Ce qu'elle règle |
| --- | --- | --- |
| `--corpus DIR` | (obligatoire) | Le dossier de fichiers DDI, lu comme le lit `conform run` |
| `--generated N` | `100` | Le nombre de requêtes tirées sur le graphe de chaque fichier |
| `--documents N` | `0` | Des documents DDI générés à ajouter, comme `conform run --generated` |
| `--lens NAME ...` | chaque moteur installé sauf `neo4j` et `postgres` | Les moteurs : `memory`, `neo4j`, `rdf`, `oxigraph`, `postgres`, `duckdb` |
| `--neo4j-uri URI` | `DDIGRAPH_NEO4J_URI` | Le serveur Neo4j |
| `--postgres-uri URI` | `DDIGRAPH_POSTGRES_URI` | Le serveur PostgreSQL |
| `--duckdb-extension-directory DIR` | celui de DuckDB | Où DuckDB trouve duckpgq, pour exécuter aussi chaque requête en SQL/PGQ |
| `--json` | désactivé | Afficher les décomptes en JSON |

Les requêtes couvrent toutes les formes : une à trois relations, des
atteintes, des filtres aux littéraux tirés du graphe, chaque retour, le tri
et la limite. Le même fichier donne les mêmes requêtes à chaque exécution.
Pour chaque différence, la commande affiche la requête en Cypher et les deux
résultats. Elle se termine avec 1 dès qu'il y a une différence.

!!! warning "Le moteur neo4j vide sa base"
    Comme `conform run --lens neo4j`, il supprime chaque nœud de la base
    avant d'écrire chaque fichier. Ne le pointez que vers un serveur que vous
    pouvez vider. Sur Neo4j 2025 ou plus récent, il exécute chaque requête en
    Cypher 5 et en Cypher 25.
