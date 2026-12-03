---
description: >-
  Garder le graphe DDI dans de simples tables SQL, dans PostgreSQL ou DuckDB, le relire, et
  l'interroger avec ddigraph.query, en SQL ou en SQL/PGQ avec duckpgq.
---

# Backend PostgreSQL et DuckDB

La lentille SQL garde le graphe dans de simples tables. Le même code
fonctionne avec PostgreSQL et avec DuckDB. Utilisez-la quand vos données
vivent dans une base SQL, ou quand vous voulez joindre les métadonnées DDI à
d'autres tables.

La lentille écrit et relit le graphe exactement comme les autres lentilles.
Elle relit le graphe qu'on lui a donné, chaque valeur avec son type.
`python -m ddigraph.conform` le vérifie sur chaque fichier de test.

!!! info "Nouveau dans la 0.6.0"
    `ddigraph.lens.sql` est nouveau dans la 0.6.0.

## Dépendances

Chaque base est un extra optionnel :

```bash
pip install "ddigraph[postgres]"   # psycopg 3
pip install "ddigraph[duckdb]"     # DuckDB
```

L'extra `duckdb` demande DuckDB 1.5 ou plus, mais moins de 2, car
l'extension duckpgq ne fonctionne pas encore avec DuckDB 2. DuckDB 1.x n'a
pas de wheel pour Python 3.15 : pip le compile donc à partir des sources.
L'extra `all` laisse DuckDB de côté sous Python 3.15.

DuckDB tourne dans Python : il n'a besoin d'aucun serveur. PostgreSQL, si.
Pour essayer la lentille, lancez-en un avec Docker :

```bash
docker run -d --name ddigraph-postgres -p 5432:5432 \
    -e POSTGRES_PASSWORD=postgres postgres:18
```

Son adresse est alors `postgresql://postgres:postgres@localhost:5432/postgres`.

## Charger un fichier

Donnez à la lentille une connexion DuckDB, ou une connexion psycopg. La
lentille crée ses tables quand vous la créez, sauf si elles existent déjà.

<!-- runnable -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import SQLLens

connection = duckdb.connect()  # a database in memory
lens = SQLLens(connection)
result = lens.write(ir.parse("survey.xml", dataset_id="survey"), dataset_id="survey")

print(result.nodes, "nodes,", result.relationships, "relationships")
print(connection.execute("SELECT count(*) FROM ddigraph_nodes").fetchone())
```

Avec PostgreSQL, passez plutôt une connexion psycopg :

```python
import psycopg

from ddigraph import ir
from ddigraph.lens.sql import SQLLens

with psycopg.connect("postgresql://user:password@localhost/ddi") as connection:
    lens = SQLLens(connection)
    lens.write(ir.parse("survey.xml", dataset_id="survey"), dataset_id="survey")
```

Chaque bloc du fichier est écrit dans sa propre transaction. Si un bloc
enfreint une règle, comme un lien vers un nœud qui n'existe pas, l'écriture
lève `ValueError`. Ce bloc n'écrit rien, et les blocs d'avant restent
écrits. `dry_run=True` vérifie et compte le fichier, et n'écrit rien.

## Les tables

Chaque nom commence par `ddigraph_`. Aucun nom n'est un mot que duckpgq
garde pour lui, comme `node`, `edge` ou `label`.

| Table | Une ligne par | Colonnes |
| --- | --- | --- |
| `ddigraph_nodes` | nœud | `key` (la clé primaire), `identity`, `unresolved_reason`, et `source`, `flavor`, `line` pour le nœud Dataset |
| `ddigraph_labels` | nœud, variante et étiquette de type | `key`, `flavor`, `type_label` |
| `ddigraph_properties` | nœud et propriété | `key`, `name`, et les colonnes de valeur |
| `ddigraph_relationships` | relation | `start_key`, `type`, `end_key`, `ordinal`, `resolution` |
| `ddigraph_relationship_properties` | relation et propriété | les quatre colonnes d'identité de la relation, `name`, et les colonnes de valeur |
| `ddigraph_memberships` | nœud et jeu de données | `dataset`, `key`, `source`, `flavor`, `line` |

Quelques détails comptent quand vous écrivez votre propre SQL :

- **Clés.** `key` est la clé du nœud, 32 caractères hexadécimaux, la même
  dans chaque backend. Une relation se reconnaît à son début, son type, sa
  fin et son ordinal.
- **Étiquettes.** Un nœud a une étiquette de type par variante. Une
  étiquette que deux variantes partagent, comme `Category` en Codebook et en
  DDI-L, est une ligne par variante. Joindre une appartenance à
  `ddigraph_labels` sur `key` et `flavor` donne donc l'étiquette que lit ce
  jeu de données.
- **Valeurs.** Chaque propriété est une ligne, avec sa valeur dans la
  colonne de son type : `string_value`, `integer_value`, `float_value`,
  `boolean_value` ou `list_value`. Une propriété texte garde sa chaîne dans
  `string_value` et sa langue dans `language`. Une liste est du texte JSON.
- **Chaînes.** Le texte se compare et se trie par point de code, comme en
  Python. Avec PostgreSQL, les colonnes utilisent pour cela la collation
  `"C"`.
- **Vos propres données.** Une écriture ne touche jamais une propriété que
  la spécification ne possède pas. Vous pouvez donc ajouter vos propres
  lignes à `ddigraph_properties`, ou vos propres colonnes à
  `ddigraph_nodes`, et un rechargement les garde.

Pourquoi une colonne par type, et pas du JSON ? Une colonne typée garde le
type sans rien à décoder, et SQL la compare, la trie et l'indexe selon ce
type. Le JSON perdrait certains types : le `jsonb` de PostgreSQL stocke un
nombre en décimal, donc le flottant `1e+20` reviendrait en entier.

Voici une requête que vous pourriez écrire vous-même. Elle liste le nom de
chaque variable et le jeu de données qui la contient :

```sql
SELECT m.dataset, p.string_value AS name
FROM ddigraph_memberships AS m
JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
LEFT JOIN ddigraph_properties AS p ON p.key = m.key AND p.name = 'name'
WHERE l.type_label = 'Variable'
ORDER BY m.dataset, name;
```

## Relire, purger et appliquer des deltas

`lens.read(dataset_id="survey")` rend le jeu de données en blocs de l'IR, et
`lens.read()` rend tout. `lens.purge("survey")` retire un jeu de données. Il
garde les nœuds qu'un autre jeu de données contient aussi.

Un nœud gardé garde aussi toutes ses étiquettes de type, comme dans chaque
lentille. Par exemple, un fichier DDI-L et un fichier CDI contiennent la
même catégorie. Après la purge du jeu de données CDI, une requête sur
`CDICategory` trouve encore le nœud, sur chaque moteur. Voir
[Les étiquettes après une purge](../user-guide/queries.md#les-etiquettes-apres-une-purge).

`lens.apply(rows, dataset_id=...)` écrit un delta du dépôt, comme la
lentille Neo4j. Donnez-lui `Store.diff_rows`, ou `Store.changes` depuis 0
pour une génération entière :

```python
from ddigraph.store import Store

store = Store("~/.ddigraph/store")
lens.apply(store.changes("survey", 3), dataset_id="survey")
```

## Interroger avec ddigraph.query

`ddigraph.query.run` exécute une requête sur la lentille, et rend les mêmes
lignes que tous les autres moteurs. Voir
[Requêtes sur tous les moteurs](../user-guide/queries.md).

<!-- runnable -->

```python
import duckdb

from ddigraph import ir
from ddigraph.lens.sql import SQLLens
from ddigraph.query import Query, asc, edge, node, prop, run

lens = SQLLens(duckdb.connect())
lens.write(ir.parse("survey.xml", dataset_id="survey"), dataset_id="survey")

query = Query(
    match=[node("l", "CodeList"), node("c", "Category"), edge("l", "HAS_CATEGORY", "c")],
    returns=[prop("l", "label"), prop("c", "label")],
    order_by=[asc(prop("l", "label")), asc(prop("c", "label"))],
)
print(run(query, lens))
```

`to_sql(query, "postgres")` ou `to_sql(query, "duckdb")` donne le texte SQL
et ses paramètres. Chaque littéral est un paramètre, écrit `$1`, `$2`, et
ainsi de suite. Chaque relation est une jointure, et un filtre suit les
règles de SQL pour NULL, qui sont celles de `ddigraph.query`. Une atteinte
est une requête récursive qui s'arrête à son nombre maximal de pas. Avec
PostgreSQL, chaque comparaison et chaque tri de chaînes dit `COLLATE "C"`.

Un nœud qui a une étiquette ou un jeu de données est une petite requête à
part, exécutée une fois : une CTE `MATERIALIZED` nommée `v0`, `v1`, et ainsi
de suite. La base choisit donc d'abord les lignes de chaque nœud, et les
joint ensuite. Elle ne joint jamais quatre fois tous les nœuds du graphe.

## SQL/PGQ avec duckpgq

duckpgq est une extension DuckDB pour SQL/PGQ, la partie graphe de la norme
SQL. Installez-la une fois, et chargez-la sur la connexion. La lentille
n'installe ni ne charge jamais d'extension elle-même.

```python
connection = duckdb.connect()
connection.execute("INSTALL duckpgq FROM community")
connection.execute("LOAD duckpgq")
lens = SQLLens(connection)
```

Quand duckpgq est chargé, `run` utilise `to_pgq(query)`. La lentille crée
d'abord, une fois, un graphe de propriétés, `ddigraph_graph`, sur ses
tables. Les nœuds et les relations de la requête forment alors un seul
`GRAPH_TABLE` :

```sql
FROM GRAPH_TABLE (ddigraph_graph
  MATCH (n0:ddigraph_node WHERE n0.key IN (SELECT key FROM v0))
    -[e0:ddigraph_relationship WHERE e0.type = 'HAS_CATEGORY']->
    (n1:ddigraph_node WHERE n1.key IN (SELECT key FROM v1))
  COLUMNS (n0.key AS n0, n1.key AS n1)
) g
```

Certaines parties d'une requête restent du SQL simple, dans la même
instruction :

- **Étiquettes et jeux de données.** Une étiquette de type est une ligne de
  `ddigraph_labels`, pas une étiquette du graphe de propriétés. Un nœud qui
  a une étiquette ou un jeu de données est donc testé par un `WHERE` dans
  le motif, sur sa CTE, comme dans `to_sql`.
- **Atteintes.** Les chemins de duckpgq ne peuvent pas limiter chaque pas à un
  type de relation, et ils cherchent les plus courts chemins, pas les
  marches de chaque longueur.
- **Littéraux.** duckpgq perd les paramètres d'une instruction qui contient
  un `GRAPH_TABLE`. `to_pgq` écrit donc chaque littéral dans le texte,
  échappé.

## Le vérifier

`conform run` écrit chaque fichier dans la lentille et compare ce qu'elle
relit. `conform query` compare les lignes de chaque moteur avec la
référence :

```bash
python -m ddigraph.conform run --corpus tests/fixtures --lens duckdb postgres \
    --postgres-uri postgresql://user:password@localhost/scratch
python -m ddigraph.conform query --corpus tests/fixtures --lens duckdb postgres \
    --postgres-uri postgresql://user:password@localhost/scratch
```

La lentille `postgres` supprime d'abord les tables de la lentille dans sa
base, elle ne tourne donc que si vous la nommez. `DDIGRAPH_POSTGRES_URI`
peut nommer le serveur à la place de `--postgres-uri`. Avec DuckDB,
`conform query` exécute chaque requête en SQL, et aussi en SQL/PGQ quand
duckpgq se charge. `--duckdb-extension-directory` indique où trouver
duckpgq.

## Ce qu'elle ne fait pas

- Elle n'a pas de commande `ddigraph load`, pas de marqueur du dépôt et pas
  de réparation. Ce sont, pour l'instant, ceux de Neo4j.
- Une lecture garde tout le jeu de données en mémoire, comme les lentilles
  en mémoire.
- Lancez une seule écriture à la fois. La lentille lit ce qui est stocké,
  puis écrit, donc deux écritures en même temps peuvent échouer sur un nœud
  que les deux ajoutent.
- Le texte de PostgreSQL ne peut pas contenir le caractère U+0000, donc
  psycopg refuse une valeur qui en contient un. DuckDB le garde.
- Une atteinte visite chaque marche de son type de relation, jusqu'à son
  nombre maximal de pas. Sur un grand graphe, gardez les atteintes courtes.
- duckpgq n'a pas encore de version signée pour DuckDB 2, donc l'extra
  `duckdb` reste sur DuckDB 1.
