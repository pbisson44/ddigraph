---
description: >-
  Charger les métadonnées DDI Codebook, Lifecycle et CDI dans Neo4j avec ddigraph, et les interroger en Cypher.
---

# Neo4j

Neo4j est le backend par défaut et le plus complet pour ddigraph. Il offre un stockage graphe natif
avec de puissantes capacités de requête Cypher. Toutes les variantes se chargent dans le même
graphe, avec le même schéma.

## Installation

### Docker (Recommandé pour le développement)

```bash
docker run -d --name neo4j \
    -p 7474:7474 -p 7687:7687 \
    -e NEO4J_AUTH=neo4j/password \
    -e NEO4J_PLUGINS='["apoc"]' \
    neo4j:5
```

ddigraph demande Neo4j 5 et fonctionne avec la Community Edition. Il n'a pas besoin d'APOC ;
l'image ci-dessus l'ajoute pour vos propres requêtes.

### Neo4j Desktop

Téléchargez depuis [neo4j.com/download](https://neo4j.com/download/) et créez une base de données locale.

### Neo4j Aura (Cloud)

Créez une instance gratuite sur [neo4j.com/cloud/aura](https://neo4j.com/cloud/aura/).

## Configuration

Définissez les variables d'environnement :

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=your-password
export DDIGRAPH_NEO4J_DATABASE=neo4j  # optionnel, 'neo4j' par défaut
```

Ou utilisez un fichier `.env` :

```ini
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=your-password
```

## Chargement des données

### CLI

```bash
# Créer la contrainte de clé et les index, une fois par base
ddigraph bootstrap

# Charger un fichier de n'importe quelle variante.
# L'ID du jeu de données vaut par défaut le nom du fichier.
ddigraph load survey.xml --dataset-id my-survey
ddigraph load questionnaire.xml
ddigraph load cdi.xml

# Charger un fichier RDF exporté par ddigraph
ddigraph load survey.ttl

# Remplacer un jeu de données
ddigraph load survey.xml --dataset-id my-survey --replace
```

Un chargement affiche ce qu'il a écrit :

```text
Ingestion complete: dataset_id=codebook_sample, nodes_written=52, relationships_written=20, stubs=0, references=17, resolved=16, unresolved=1, conflicts=3
```

Ajoutez `--json` pour obtenir tout le résultat en JSON. `references` compte les références que
contient le fichier : `resolved` celles qui ont trouvé leur extrémité, `unresolved` les autres.
`conflicts` compte les éléments écartés parce qu'un élément antérieur avait la même clé.

`--replace` supprime d'abord le jeu de données `--dataset-id`, pour tous les formats. Un nœud
qu'un autre jeu de données contient aussi est conservé pour celui-ci. `--dry-run` lit et vérifie
le fichier, compte ce qu'il écrirait, et n'écrit rien. Il ne lit pas la base de données : il ne
voit donc pas un nœud que le chargement refuserait pour ses étiquettes. Les pages
[DDI-Lifecycle 4.0](../user-guide/lifecycle4.md) et [DDI-CDI 1.1](../user-guide/cdi11.md) disent
quand un chargement le fait.

### Références et conflits

Deux options décident de ce qu'un chargement fait d'un fichier pas tout à fait propre.

- **`--resolve`** fixe la façon dont une référence à un objet DDI versionné trouve son
  extrémité. `exact`, la valeur par défaut, exige la version que nomme la référence.
  `latest-declared` prend la plus haute version de la même agence et du même ID que déclare le
  fichier. Elle ne franchit jamais les agences. `fail` refuse le fichier, avant toute purge ou
  écriture, si une référence ne se résout pas exactement.
- **`--strict-parsing`** refuse un fichier dans lequel deux éléments revendiquent la même clé.
  Le fichier est lu une fois sans écriture : rien n'est donc purgé ni écrit. Sans cette option,
  le premier élément de chaque clé est gardé, et le résultat liste les autres dans `conflicts`.

Le fichier Codebook de test a trois de ces conflits ; un chargement strict le refuse donc :

```text
/path/to/tests/fixtures/codebook_sample.xml: 3 elements claim the key of an earlier element: QuestionItem 3ceb64b2a4956e2b5e832b4efecacf2d at line 64 (the one at line 35 is kept); Universe 6d356be5751af50cf3cad09fedff5079 at line 65 (the one at line 15 is kept); Category 0453e0f29fd4ba2eae79deb8c022f390 at line 67 (the one at line 28 is kept). Strict parsing refuses the file before anything is written; without it, the first element with each key is kept and the others are skipped.
```

[Identité des nœuds](../user-guide/identity.md) explique en détail les clés, les versions, les
nœuds de remplacement et les conflits.

### API Python

```python
import ddigraph

# Créer le schéma une fois.
ddigraph.bootstrap()

# Charger un fichier. Le format (Codebook, Lifecycle, CDI ou RDF) est détecté.
result = ddigraph.load("survey.xml", dataset_id="demo")
print(result.flavor, result.nodes_written, result.relationships_written, result.stubs)
```

Les deux appels lisent la connexion dans votre environnement. Passez `target="bolt://..."` pour
choisir un autre serveur. `dataset_id` nomme le jeu de données pour toutes les variantes, et vaut
par défaut le nom du fichier. `load` prend aussi `replace=`, `dry_run=` et `resolve=`. Dans du
code asynchrone, utilisez `await ddigraph.abootstrap(...)` et `await ddigraph.aload(...)`. Ils
prennent les mêmes arguments.

`load` renvoie un `LoadResult`. Ses décomptes sont `nodes_written`, `relationships_written`,
`stubs`, `references`, `resolved`, `unresolved` (un décompte par raison) et `conflicts` (chacun
avec sa clé et les lignes des deux éléments). Il a aussi `flavor`, `dataset_id`, `target`,
`duration_s` et `dry_run`.

## Le graphe dans Neo4j

### Nœuds

Chaque nœud a le label `DDINode` et un label de type, comme `Variable`. Un nœud que contiennent
des jeux de données de deux variantes a un label de type pour chacune. Une `Category` DDI-L
qu'un fichier DDI-CDI nomme par son URN est `:DDINode:Category:CDICategory`.

Chaque nœud, sauf un nœud de remplacement (voir plus bas), a ces propriétés :

| Propriété | Ce qu'elle contient |
| --- | --- |
| `key` | 32 caractères hexadécimaux, une empreinte de l'identité. Une contrainte la garde unique. |
| `identity` | L'identité en texte, comme `urn:ddi:test.org:q1:1.0` |
| `content_hash` | Une empreinte des propriétés du nœud |
| `ddi_id`, `agency`, `version`, `urn` | L'ID DDI et les parties de l'URN, quand le fichier les donne |
| `dataset_id` | Le jeu de données auquel appartient l'ID du nœud, quand cet ID n'a de sens que dans un seul jeu de données : chaque nœud Codebook, et un nœud DDI-CDI dont l'ID n'est pas une URN. Le nœud `Dataset` l'a aussi. |

Viennent ensuite les propriétés que la spécification de correspondance donne à son type, comme
`name`, `label` ou `question_text`. Une propriété de texte `p` qui a une langue fait deux
propriétés : `p` et `p_lang`.

Quand vous rechargez un fichier, le chargement fixe chaque propriété que la spécification donne
au type, et retire celle que le fichier n'a plus. Il ne touche jamais une propriété que vous
avez ajoutée vous-même, comme un plongement (*embedding*). Quand deux jeux de données donnent
des valeurs différentes à un même nœud, le dernier chargement l'emporte.

Un rechargement ne fait toutefois qu'ajouter et mettre à jour : un nœud ou une relation que le
fichier n'a plus reste en place. Un élément modifié sans ID a une nouvelle clé : il devient donc
un nouveau nœud à côté de l'ancien. Une référence déplacée est une nouvelle relation, car son
`ordinal` fait partie de son identité. Rechargez un fichier modifié avec `--replace` pour retirer
ce qu'il ne contient plus.

### Nœuds de remplacement

Une référence vers quelque chose que le fichier ne contient pas garde sa relation. La relation
aboutit à un **nœud de remplacement** (*stub*) : un nœud qui porte en plus le label `Unresolved`
et une `unresolved_reason`, comme `not_in_file`. Quand un chargement ultérieur apporte le vrai
nœud, il remplit le nœud de remplacement sur place : le label et la raison disparaissent, et les
relations restent. Un nœud de remplacement ne porte que `key`, `identity` et `unresolved_reason` :
cherchez-le donc par `identity`, et non par `urn`.

### Jeux de données

Chaque jeu de données a un nœud `Dataset`, avec son `dataset_id`, le `key_scheme` de ses clés,
et la `source` et la `flavor` du fichier. Chaque nœud qu'il contient pointe vers lui :

<!-- cypher: skip-explain -->

```cypher
(n)-[:IN_DATASET {source, flavor, line}]->(:Dataset)
```

La relation note d'où vient le nœud dans ce jeu de données. Un nœud que contiennent plusieurs
jeux de données a une relation vers chacun. Pour DDI-L, le nœud Dataset pointe aussi vers les
points de départ du fichier : chaque `Instrument` et chaque `StudyUnit`, et chaque référence de
premier niveau.

<!-- cypher: skip-explain -->

```cypher
(:Dataset)-[:HAS_ENTRY_POINT]->(:Instrument)
```

`--replace` (ou `Neo4jLens.purge()`) retire un jeu de données : ses nœuds qu'aucun autre jeu de
données ne contient, avec leurs relations, puis son nœud Dataset. La suppression se fait par
lots : un gros jeu de données n'exige pas une transaction énorme.

### Relations

Une relation de référence a une `resolution` : `exact`, ou `latest-declared` quand `--resolve` a
pris une version plus récente. Une relation d'un type ordonné a un `ordinal`, sa place dans la
liste à partir de 0, comme les constructions d'une séquence. Un `QuestionItem` Codebook est
`IN_GRID` de sa `QuestionGrid` et `IN_FLOW` de son `QuestionFlow`, dans l'ordre. Un jeu de
données est `GOVERNED_BY` sa `AccessPolicy`.

## Schéma

`ddigraph bootstrap` crée un seul schéma pour toutes les variantes : une contrainte d'unicité sur
`key`, et des index de plage. Chaque nom commence par `ddigraph_`, et chaque instruction est
`IF NOT EXISTS` : une seconde exécution ne change rien.

```cypher
CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS
FOR (n:DDINode) REQUIRE n.key IS UNIQUE;

CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS
FOR (n:DDINode) ON (n.urn);

CREATE RANGE INDEX ddigraph_DDINode_ddi_id IF NOT EXISTS
FOR (n:DDINode) ON (n.ddi_id);

CREATE RANGE INDEX ddigraph_DDINode_dataset_id IF NOT EXISTS
FOR (n:DDINode) ON (n.dataset_id);
```

Les 51 autres instructions indexent une propriété d'un type, comme `Software.name`. Le texte
libre, comme `label`, `description` ou `question_text`, n'a pas d'index, car un index de plage
refuse une valeur de plus de 8 Ko environ. Lancez `ddigraph bootstrap --dry-run` pour afficher les
55 sans les exécuter.

### Migrer une base 0.5

ddigraph 0.5 créait un autre schéma, et l'une de ses contraintes, `Concept.name IS UNIQUE`, fait
échouer le chargement d'un second jeu de données. Retirez ce schéma avant le premier chargement
0.6 :

```bash
ddigraph bootstrap --drop-legacy --dry-run   # passer en revue ce qui serait supprimé
ddigraph bootstrap --drop-legacy
ddigraph bootstrap
```

`--drop-legacy` supprime chaque contrainte et chaque index dont le nom ne commence pas par
`ddigraph_`, sauf les index `LOOKUP`. Cela comprend un index que vous avez créé vous-même, comme
un index plein texte ou vectoriel : vérifiez donc la liste, et recréez les vôtres ensuite. Les
anciens nœuds restent. Rechargez chaque fichier avec son ancien `--dataset-id`, puis suivez le
reste de la procédure dans le [journal des modifications](../project/changelog.md), sous
« Upgrading to 0.6.0 ».

## Exemples de requêtes

Elles s'exécutent sur les fichiers de test, chargés depuis un clone du dépôt avec
`ddigraph load tests/fixtures/codebook_sample.xml`, puis de même pour `fragment_instance.xml` et
`cdi_sample.xml`.

### Requêtes DDI Codebook

```cypher
// Toutes les variables d'un jeu de données
MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'codebook_sample'})
RETURN v.name, v.label, v.question_text;

// Variables avec leurs concepts
MATCH (v:Variable)-[:USES_CONCEPT]->(c:Concept)
RETURN v.name, c.label;

// Questions et leurs variables
MATCH (v:Variable)-[:ASKED_AS]->(q:Question)
RETURN v.name, q.question_text;

// Groupes de variables
MATCH (vg:VarGroup)-[:GROUPS]->(v:Variable)
RETURN vg.label, collect(v.name) AS variables;

// Les éléments d'une grille de questions, dans l'ordre
MATCH (qi:QuestionItem)-[r:IN_GRID]->(g:QuestionGrid)
RETURN g.label, qi.question_text, r.ordinal
ORDER BY r.ordinal;
```

### Requêtes DDI-L FragmentInstance

```cypher
// Où commence un jeu de données
MATCH (:Dataset {dataset_id: 'fragment_instance'})-[:HAS_ENTRY_POINT]->(i:Instrument)
RETURN i.urn, i.label;

// Flux du questionnaire depuis l'instrument
MATCH path = (i:Instrument)-[:HAS_CONSTRUCT*1..10]->(c)
RETURN path;

// Branchement conditionnel
MATCH (ite:IfThenElse)-[:THEN]->(then_seq)
OPTIONAL MATCH (ite)-[:ELSE]->(else_seq)
RETURN ite.condition, then_seq.label, else_seq.label;

// Questions avec listes de codes, les catégories dans l'ordre. Un code qui
// a un ID est un nœud à part entière : les catégories partent des codes, et
// CONTAINS*0..1 couvre aussi un code sans ID.
MATCH (q:QuestionItem)-[:USES_CODELIST]->(cl:CodeList)
      -[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
WITH q, cl, cat ORDER BY coalesce(head(c).ordinal, h.ordinal)
RETURN q.name, q.question_text, cl.label, collect(cat.category_label) AS options;

// Trouver toutes les questions dans une séquence
MATCH (s:Sequence)-[:HAS_CONSTRUCT*]->(qc:QuestionConstruct)-[:REFERENCES_QUESTION]->(q)
RETURN s.label, q.name, q.question_text;

// Un nœud, par son URN DDI
MATCH (n:DDINode {urn: 'urn:ddi:test.org:q1:1.0'})
RETURN n.key, n.identity, n.label;
```

### Requêtes inter-formats

```cypher
// Statistiques des relations, sans les relations de jeu de données
MATCH ()-[r]->()
WHERE type(r) <> 'IN_DATASET'
RETURN type(r) AS relationship_type, count(*) AS count
ORDER BY count DESC;

// Nombre de nœuds par type
MATCH (n:DDINode)
UNWIND labels(n) AS label
WITH label WHERE NOT label IN ['DDINode', 'Unresolved']
RETURN label, count(*) AS count
ORDER BY count DESC;

// Nœuds par jeu de données
MATCH (n:DDINode)-[:IN_DATASET]->(d:Dataset)
RETURN d.dataset_id AS dataset, count(n) AS nodes
ORDER BY dataset;

// D'où vient un nœud
MATCH (n:DDINode {urn: 'urn:ddi:test.org:q1:1.0'})-[m:IN_DATASET]->(d:Dataset)
RETURN d.dataset_id, m.source, m.flavor, m.line;

// Les nœuds de remplacement, et pourquoi
MATCH (s:Unresolved)
RETURN s.identity, s.unresolved_reason;
```

## Optimisation des performances

### Taille des morceaux

Un chargement écrit un morceau de nœuds par transaction. Un chargement RDF n'utilise pas la
taille des morceaux : il lit tout le fichier, puis écrit 200 nœuds par transaction. Ajustez la
taille des morceaux pour les gros fichiers XML :

```bash
export DDIGRAPH_CHUNK_SIZE=500  # par défaut : 200
```

Chaque morceau est une transaction gérée, que le pilote Neo4j relance en cas d'erreur
transitoire. Les transactions d'un chargement suivent le `db.transaction.timeout` du serveur.

### Pool de connexions

Pour les scénarios à haut débit :

```python
from ddigraph.config import Settings

settings = Settings(
    max_connection_pool_size=50,
    connection_timeout=30.0,
)
```

## Neo4jLens

`ddigraph.load` écrit à travers la classe `Neo4jLens`. Servez-vous-en pour piloter un chargement
vous-même. Elle prend un `neo4j.Driver` synchrone :

```python
from neo4j import GraphDatabase

from ddigraph import ir
from ddigraph.lens.neo4j import Neo4jLens

driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "password"))
lens = Neo4jLens(driver)

# Écrire un flux
result = lens.write(ir.parse("survey.xml", dataset_id="my-dataset"), dataset_id="my-dataset")
print(result.nodes, result.relationships, result.stubs)

# Relire un jeu de données sous forme de flux
nodes = sum(len(chunk.nodes) for chunk in lens.read(dataset_id="my-dataset"))

# Purger un jeu de données
lens.purge("my-dataset")
```

`lens.ddl()` renvoie les instructions de schéma qu'exécute `ddigraph bootstrap`.

## Réparation {#reparation}

Quand vous chargez à travers le [dépôt](../user-guide/store.md), le dépôt
garde ce que chaque jeu de données devrait être. `ddigraph repair DATASET`
compare ce que Neo4j contient du jeu de données au HEAD du dépôt, seau par
seau, et ne réécrit que ce qui diffère. Elle rétablit un nœud ou une
relation supprimés, une valeur changée, une étiquette de type ou une
appartenance perdues, et retire une relation en trop ou la copie en trop
d'une relation. Elle ne touche jamais une propriété que vous avez ajoutée,
une étiquette ou un type de relation que la spécification n'a pas, ni les
nœuds d'un autre jeu de données. Voir [Réparer Neo4j](../user-guide/store.md#reparer-neo4j).

```bash
ddigraph repair survey --dry-run   # compter ce qui diffère, sans rien écrire
ddigraph repair survey             # le réécrire, et déplacer le marqueur sur le HEAD
```

En Python, `Neo4jLens.repair` fait de même, et `Neo4jLens.bucket_hashes`
donne les empreintes qu'elle compare à celles du dépôt. Elle lève
`ValueError` si la clé d'un nœud ne tombe dans aucun seau, car aucun dépôt
ne contient une telle clé ; une réparation retire ce nœud.

```python
from ddigraph.store import Store

result = lens.repair(Store("ddigraph-store"), "survey", dry_run=True)
print(result.buckets, result.added, result.changed, result.removed)
print(lens.bucket_hashes("survey") == Store("ddigraph-store").buckets("survey"))
```

## Dépannage

### Problèmes de connexion

```python
# Tester la connexion
from neo4j import GraphDatabase

driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "password"))
driver.verify_connectivity()
```

### Problèmes de mémoire

Pour les très gros fichiers, réduisez la taille des morceaux :

```bash
export DDIGRAPH_CHUNK_SIZE=100
```

### Un second jeu de données échoue avec `ConstraintError`

La base a encore le schéma 0.5. Voir
[Migrer une base 0.5](#migrer-une-base-05).

### Délais d'expiration des transactions

Un morceau trop long atteint le `db.transaction.timeout` du serveur. Réduisez la taille des
morceaux, ou augmentez ce délai dans la configuration du serveur. `--transaction-timeout`
(`DDIGRAPH_TRANSACTION_TIMEOUT`) fixe le délai de chaque instruction de `ddigraph bootstrap`
seulement.

## Voir aussi

- [Identité des nœuds](../user-guide/identity.md) - Clés, versions, nœuds de remplacement et conflits
- [Architecture des adaptateurs](../user-guide/adapter.md) - Fonctionnement des adaptateurs
- [Optimisation des performances](../advanced/tuning.md) - Stratégies d'optimisation
- [Référence CLI](../reference/cli.md) - Options de la ligne de commande
