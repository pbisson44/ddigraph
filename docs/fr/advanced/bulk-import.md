---
description: >-
  Construire une base Neo4j à partir d'un gros fichier DDI avec neo4j-admin import, comme une
  bascule bleu/vert sur la Community Edition ; garder la mémoire stable avec --memory-limit ; et
  le mesurer avec ddigraph.bench.
---

# Import en masse et gros fichiers

Cette page sert aux gros travaux. Elle couvre deux choses :

- **L'import en masse.** `ddigraph export --format neo4j-import` écrit les
  fichiers que lit `neo4j-admin database import full`. L'import construit
  une nouvelle base directement à partir d'eux, sans transactions.
- **Les gros fichiers.** Un chargement, un export ou un aperçu lit un
  fichier de n'importe quelle taille dans une quantité bornée de mémoire.
  Cette partie dit ce que fait la limite de mémoire, ce qui va sur le
  disque, et ce que montrent les mesures.

## Import en masse avec neo4j-admin {#import-en-masse-avec-neo4j-admin}

`ddigraph load` écrit à travers Cypher, une transaction par morceau, et
fusionne chaque nœud sur sa clé. C'est ce qu'il faut pour mettre une base à
jour. Pour en construire une nouvelle à partir d'un gros fichier, utilisez
`neo4j-admin database import full`, que Neo4j appelle son import initial à
haute vitesse. Il écrit directement les fichiers de la base, sans
transactions ni recherches. Mais il ne peut que créer une base, ou en
écraser une qui est arrêtée.

### Exporter les fichiers

```console
$ ddigraph export survey.xml --format neo4j-import -o survey-import
Wrote survey-import
Format: neo4j-import
Nodes: 7  Relationships: 6
$ ls survey-import
import.sh
nodes.csv
relationships.csv
```

Les fichiers contiennent le même graphe que celui qu'écrit `ddigraph load`,
jusqu'au type de chaque propriété. Un test importe ainsi chaque fichier de
test, démarre la base, et vérifie qu'elle contient les mêmes nœuds,
étiquettes, propriétés et relations qu'un chargement des mêmes fichiers.

| Fichier | Ce qu'il contient |
| --- | --- |
| `nodes.csv` | Une ligne par nœud : `key:ID`, ses étiquettes dans `:LABEL` (`DDINode`, son étiquette de type, et `Unresolved` sur un nœud provisoire), `identity`, `content_hash` ou l'`unresolved_reason` d'un nœud provisoire, les `source`, `flavor` et `line` propres au nœud Dataset, et une colonne typée par propriété, comme `line:long` ou `fielded_languages:string[]` |
| `relationships.csv` | Une ligne par relation : `:START_ID`, `:END_ID`, `:TYPE`, `ordinal` et `resolution`. Il commence par une relation `IN_DATASET` de chaque nœud vers le nœud Dataset, avec les `source`, `flavor` et `line` du nœud. Viennent ensuite les relations du fichier, `HAS_ENTRY_POINT` compris |
| `import.sh` | La commande `neo4j-admin` qui importe les deux fichiers |

Une propriété texte `p` occupe deux colonnes, `p` et `p_lang`, comme dans
Neo4j. Une liste devient un tableau de chaînes. Les étiquettes et les
éléments des listes sont joints par le caractère U+001F. XML n'admet pas ce
caractère. Mais ddigraph passe outre les erreurs XML par défaut, et lit
donc `&#x1F;` comme U+001F. L'export refuse un élément de liste qui le
contient, puisque l'import couperait l'élément en deux. Un texte peut
contenir un saut de ligne, donc l'import demande `--multiline-fields`.

Contrairement aux formats `csv` et `json`, celui-ci écrit les lignes au fil
de la lecture du fichier. Ses colonnes viennent de la spécification de
correspondance, pas des données. L'export utilise donc aussi peu de mémoire
qu'un chargement, quelle que soit la taille du fichier.

```console
$ cat survey-import/import.sh
#!/bin/sh
# Import the graph in this folder into a new Neo4j 5 database with neo4j-admin.
# Written by ddigraph export --format neo4j-import.
# Usage: sh import.sh [DATABASE]    (default: neo4j)
start=$PWD
cd "$(dirname "$0")" || exit 1
exec neo4j-admin database import full \
  --nodes=nodes.csv \
  --relationships=relationships.csv \
  --report-file="$start/import.report" \
  --array-delimiter=U+001F --multiline-fields=true \
  "${1:-neo4j}"
```

Le script se place d'abord dans son propre dossier, car `neo4j-admin` lit
un `=` ou une `,` dans un chemin de `--nodes` comme une étiquette ou un
second fichier. Le rapport d'import va toujours dans le dossier d'où vous
lancez le script.

`neo4j-admin` se trouve dans le dossier `bin` de l'installation de Neo4j.
Sous Windows, lancez la même commande avec `bin\neo4j-admin.bat`, depuis le
dossier qui contient les fichiers :

```text
neo4j-admin.bat database import full --nodes=nodes.csv --relationships=relationships.csv --array-delimiter=U+001F --multiline-fields=true green
```

### Une bascule bleu/vert {#une-bascule-bleu-vert}

La Community Edition de Neo4j sert une seule base utilisateur à la fois.
Vous ne pouvez donc pas créer une seconde base et passer à elle pendant que
la première sert. Vous pouvez quand même basculer avec un simple
redémarrage. Appelez *bleue* la base qui sert maintenant (elle s'appelle
`neo4j` sur une nouvelle installation), et *verte* la nouvelle :

1. **Importer la verte pendant que la bleue sert.** Lancez l'import sous un
   nouveau nom de base. `neo4j-admin` peut le faire pendant que le serveur
   tourne. Lancez-le sous l'utilisateur qui fait tourner Neo4j, pour que
   cet utilisateur possède les nouveaux fichiers :

    ```console
    $ sh survey-import/import.sh green
    ...
    IMPORT DONE in 1s 471ms.
    Imported:
      7 nodes
      12 relationships
      86 properties
    Peak memory usage: 517.6MiB
    ```

    Les 12 relations sont les 6 du fichier, plus une relation `IN_DATASET`
    pour chaque nœud sauf le nœud Dataset.

2. **Basculer.** Dans `conf/neo4j.conf`, faites de la verte la base par
   défaut, puis redémarrez Neo4j :

    ```text
    initial.dbms.default_database=green
    ```

    La verte sert désormais. La bleue reste sur le disque, arrêtée :

    ```console
    $ cypher-shell -u neo4j -p password --format plain "SHOW DATABASES YIELD name, currentStatus, default"
    name, currentStatus, default
    "green", "online", TRUE
    "neo4j", "unknown", FALSE
    "system", "online", FALSE
    ```

3. **Diriger ddigraph vers la verte.** Chaque commande ddigraph nomme sa
   base, `neo4j` par défaut : donnez-lui le nouveau nom. Créez ensuite la
   contrainte de clé et les index, que `neo4j-admin` ne crée pas :

    ```console
    $ export DDIGRAPH_NEO4J_DATABASE=green
    $ ddigraph bootstrap
    Schema ensured for database 'green'
    ```

    Sans ce paramètre, une commande échoue avec `Database neo4j not found`.

4. **Revenir en arrière si besoin.** Remettez `neo4j` comme base par défaut
   et redémarrez. La bleue sert de nouveau, telle qu'elle était.

Pour la fois suivante, importez dans la base arrêtée, l'ancienne bleue, avec
`--overwrite-destination`. `neo4j-admin` refuse d'écraser la base qui
sert :

```text
The database is in use. Stop database 'neo4j' and try again.
```

Avec Docker, copiez le dossier dans le conteneur, lancez-y le script avec
`docker exec`, modifiez `/var/lib/neo4j/conf/neo4j.conf` de la même façon,
et lancez `docker restart`. L'Enterprise Edition peut servir les deux bases
à la fois : vous pouvez alors y créer la verte avec `CREATE DATABASE` et
basculer avec un alias, sans redémarrage.

### Bon à savoir

- **Un fichier par base.** Un import construit toute une base : elle
  contient donc le graphe des fichiers que vous lui donnez. Pour ajouter
  d'autres fichiers, chargez-les avec `ddigraph load` une fois la verte en
  service ; ils fusionnent comme d'habitude. Vous pouvez aussi importer
  plusieurs dossiers d'export en une commande, en donnant les `--nodes` et
  `--relationships` de chaque dossier, sans `=` ni `,` dans les chemins.
  Cela ne marche que si deux fichiers ne contiennent jamais le même nœud.
  Un nœud que partagent deux fichiers fait échouer l'import.
- **Pas de marqueur de chargement.** L'import n'écrit pas de marqueur
  `:DDILoad`. Le premier
  [chargement à travers le dépôt](../user-guide/store.md#charger-neo4j-a-travers-le-depot)
  de ce jeu de données l'écrit donc en entier, une fois.
- **Un premier chargement avec --fresh.** Pour un fichier trop petit pour
  justifier `neo4j-admin`, `ddigraph load FILE --store --fresh` écrit dans
  une base vide avec `CREATE`, ce qui saute la recherche qu'un chargement
  ordinaire fait pour chaque nœud.
- **Les listes contiennent des chaînes.** Une propriété liste devient un
  tableau de chaînes. Toute liste qu'un fichier DDI donne est une liste de
  chaînes : cela ne concerne donc qu'un flux que vous construisez
  vous-même. L'export refuse une liste de nombres plutôt que d'en changer
  le type.

## Gros fichiers

ddigraph 0.6 lit un fichier DDI de n'importe quelle taille dans une quantité
bornée de mémoire. Il lit tout le fichier avant de produire le premier
morceau. Pendant la lecture, il trie ce qu'il a vu, pour régler les clés et
les références. Un tri qui dépasse sa part de mémoire écrit le reste dans
des fichiers temporaires.

### La limite de mémoire

`--memory-limit MB` (`DDIGRAPH_MEMORY_LIMIT_MB`, `memory_limit_mb`) fixe la
mémoire qu'un chargement peut utiliser pour trier. Elle vaut 256 Mo par
défaut et au moins 16. `load`, `export`, `preview` et `store add`
l'acceptent.

```bash
ddigraph load big-survey.xml --memory-limit 64
DDIGRAPH_MEMORY_LIMIT_MB=64 ddigraph export big-survey.xml --format neo4j-import -o big-import
```

L'analyse fait au plus deux tris à la fois. Chacun reçoit 16 Mo ou la moitié
de la limite, selon la plus petite valeur. Une limite au-dessus de 32 Mo
laisse donc l'analyse telle quelle. La limite compte sur une petite
machine, et pour le dépôt : `store add` et `load --store` donnent la moitié
de la limite à l'analyse et l'autre moitié aux tris du dépôt lui-même.

La limite couvre les tris, pas tout le processus. Python, lxml et le reste
de ddigraph prennent aussi de la mémoire : les mesures ci-dessous culminent
vers 70 Mo avec la limite par défaut.

### Fichiers temporaires

Ce qui dépasse sa part de mémoire est écrit dans des dossiers
`ddigraph-parse-*` et `ddigraph-sort-*` du dossier temporaire du système :
`TMPDIR`, ou `TEMP` ou `TMP` sous Windows. Les dossiers grandissent avec le
nombre d'éléments, d'environ 1 Ko chacun à leur maximum. Pour les fichiers
de mesure de 200 000 éléments, les deux sortes ensemble ont culminé à :

| Fichier | Taille | Fichiers temporaires au maximum |
| --- | --- | --- |
| DDI-L | 50 Mo | 189 Mo, 3,8 fois le fichier |
| DDI-CDI | 105 Mo | 221 Mo, 2,1 fois le fichier |
| Codebook | 13 Mo | 249 Mo, 19 fois le fichier |

Un fichier Codebook aux éléments courts demande plusieurs fois sa propre
taille. Les dossiers sont supprimés quand l'analyse se termine, ou quand elle
s'arrête sur une erreur. Un processus tué les laisse derrière lui : supprimez
donc à la main les anciens dossiers `ddigraph-parse-*` et `ddigraph-sort-*`.
Vérifiez que le dossier temporaire a de la place, ou faites pointer `TMPDIR`
vers un disque qui en a. Les tris du
dépôt débordent plutôt dans le dossier de la nouvelle génération.

Une table grandit encore avec le fichier : environ 200 octets pour chaque
élément Codebook sans ID au premier niveau, comme une `<var>` sans ID. Un
million d'entre eux prennent environ 200 Mo. Les éléments qui ont un ID, et
tous les éléments DDI-L et DDI-CDI, n'y coûtent rien.

### Mesures

`ddigraph.bench` écrit des fichiers DDI synthétiques et mesure le temps que
ddigraph met à les lire :

```bash
python -m ddigraph.bench run --before 0.5.1
```

Pour chaque variante et chaque taille (par défaut Codebook, DDI-L et
DDI-CDI, de 50 000 à 400 000 éléments), il écrit un fichier valide. Il le
lit avec `ddigraph.ir.parse()` dans un nouveau processus, et note le temps
écoulé et le pic de mémoire. Il les vérifie ensuite contre
`benchmarks/budgets.toml`, et sort avec 1 si un budget échoue.
`--before 0.5.1` mesure aussi cette version depuis PyPI, dans un
environnement jetable ; il demande [uv](https://docs.astral.sh/uv/). L'outil
demande Unix : il ne tourne pas sous Windows. Lancez-le depuis un clone du dépôt de
code, ou passez `--budgets FILE`.

`--engine` nomme les moteurs qui lisent chaque fichier : `lxml`, par défaut,
`rust`, ou les deux, comme dans `--engine lxml rust`. Le moteur Rust demande
ddigraph-core (voir [Le moteur Rust](rust-engine.md)). Chaque moteur lit
chaque fichier dans un nouveau processus à lui, et lxml passe en premier.
Les budgets valent pour lxml, donc seules ses mesures sont vérifiées. Avec
les deux moteurs, chaque mesure du moteur Rust note aussi combien de fois il
a été plus rapide (`speedup`) et son pic rapporté au pic de lxml
(`peak_ratio`). Une ancienne version de ddigraph-core peut ne pas lire une
variante, comme Codebook. Cette variante est alors sautée avec une note, et
ne compte pas comme un échec.

Voici les chiffres d'une exécution, sur une machine Linux à 4 processeurs,
avec Python 3.13 et la limite par défaut de 256 Mo, pendant qu'un autre
travail tournait à côté. Entre deux exécutions ici, un temps a varié
jusqu'à la moitié ; la mémoire a bien moins varié.

| Variante | Éléments | Temps 0.6 | Pic 0.6 | Temps 0.5.1 | Pic 0.5.1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codebook | 50 000 | 8,8 s | 66 Mo | 8,8 s | 84 Mo |
| Codebook | 100 000 | 16,6 s | 69 Mo | 10,2 s | 88 Mo |
| Codebook | 200 000 | 30,1 s | 66 Mo | 20,2 s | 102 Mo |
| Codebook | 400 000 | 62,6 s | 69 Mo | 42,5 s | 132 Mo |
| DDI-L | 50 000 | 7,5 s | 75 Mo | 2,4 s | 113 Mo |
| DDI-L | 100 000 | 15,1 s | 74 Mo | 4,7 s | 153 Mo |
| DDI-L | 200 000 | 30,8 s | 73 Mo | 9,5 s | 231 Mo |
| DDI-L | 400 000 | 63,6 s | 70 Mo | 24,1 s | 393 Mo |
| DDI-CDI | 50 000 | 13,1 s | 70 Mo | | |
| DDI-CDI | 100 000 | 21,5 s | 74 Mo | | |
| DDI-CDI | 200 000 | 41,0 s | 73 Mo | | |
| DDI-CDI | 400 000 | 80,3 s | 73 Mo | | |

ddigraph 0.5.1 ne lit aucun des éléments de ces fichiers DDI-CDI : ils
suivent le schéma XML de DDI-CDI, que 0.5.1 ne lit pas. Il n'a donc pas de
temps à comparer ici. Pour Codebook et DDI-L, 0.5.1 est mesuré sur un
chargement à blanc. Les deux versions construisent aussi des graphes un peu
différents : comparez les tendances plus que les chiffres isolés.

Chaque budget de `benchmarks/budgets.toml` tient :

- le pic à 400 000 éléments est d'au plus 450 Mo (il est de 69 à 73 Mo) ;
- le pic à quatre fois plus d'éléments est d'au plus 1,10 fois le pic (il
  est de 0,95 à 1,04 fois) ;
- le temps pour deux fois plus d'éléments est d'au plus 2,4 fois le temps
  (il est de 1,6 à 2,1 fois).

La mémoire reste stable : le pic à 400 000 éléments est le même qu'à 50 000.
ddigraph 0.5.1 gardait chaque nœud en mémoire, donc son pic grandissait avec
le fichier, jusqu'à 393 Mo en DDI-L. Le prix est la vitesse. Trier sur
disque rend 0.6 plus lent que 0.5.1 à 400 000 éléments : 1,5 fois en
Codebook et 2,6 fois en DDI-L. Le moteur Rust, ci-dessous, lit bien plus
vite, au prix de la mémoire.

#### Le moteur Rust

`python -m ddigraph.bench run --engine lxml rust` a donné ces chiffres en une
exécution, sur le même genre de machine, avec Python 3.14 et une version
optimisée de ddigraph-core, pendant qu'un autre travail tournait à côté :

| Variante | Éléments | Temps lxml | Temps Rust | Fois plus rapide | Pic lxml | Pic Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codebook | 50 000 | 6,3 s | 1,1 s | 5,8 | 71 Mo | 183 Mo |
| Codebook | 100 000 | 12,6 s | 1,8 s | 7,1 | 74 Mo | 314 Mo |
| Codebook | 200 000 | 24,4 s | 3,4 s | 7,1 | 73 Mo | 581 Mo |
| Codebook | 400 000 | 49,1 s | 6,5 s | 7,5 | 79 Mo | 1 115 Mo |
| DDI-L | 50 000 | 6,1 s | 1,2 s | 5,2 | 80 Mo | 183 Mo |
| DDI-L | 100 000 | 11,8 s | 2,0 s | 5,8 | 80 Mo | 314 Mo |
| DDI-L | 200 000 | 25,1 s | 3,8 s | 6,6 | 76 Mo | 571 Mo |
| DDI-L | 400 000 | 47,4 s | 7,5 s | 6,4 | 77 Mo | 1 091 Mo |
| DDI-CDI | 50 000 | 7,9 s | 1,2 s | 6,5 | 77 Mo | 191 Mo |
| DDI-CDI | 100 000 | 15,4 s | 2,3 s | 6,6 | 80 Mo | 327 Mo |
| DDI-CDI | 200 000 | 32,0 s | 4,4 s | 7,2 | 81 Mo | 610 Mo |
| DDI-CDI | 400 000 | 63,1 s | 8,7 s | 7,3 | 83 Mo | 1 172 Mo |

Chaque temps compte le démarrage du processus, qui charge Python et
ddigraph. Les deux moteurs donnent le même nombre de nœuds pour chaque
fichier, et [`ddigraph.conform`](rust-engine.md#le-comparer-a-lxml) vérifie
qu'ils donnent le même graphe.

Le moteur Rust est ici de 5,2 à 7,5 fois plus rapide que lxml. Il le
paie en mémoire. lxml garde son pic près de 80 Mo à toutes les tailles. Le
moteur Rust garde toute l'analyse en mémoire, donc son pic grandit avec le
fichier : à 400 000 éléments, il est d'environ 1,1 Go. C'est environ 5,6
fois la taille du fichier en DDI-CDI, 11 fois en DDI-L, et 43 fois en
Codebook, dont les éléments sont courts. Vérifiez que la machine a assez de
mémoire libre pour le fichier que vous lisez. Pour un fichier qui n'y tient
pas, prenez le moteur lxml.
