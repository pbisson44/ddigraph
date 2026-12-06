---
description: >-
  Le dépôt de ddigraph garde le graphe de chaque jeu de données sur disque, en générations
  numérotées : add, list, show, diff, changes, stubs et gc, le voyage dans le temps avec
  --as-of, des chargements qui n'envoient à Neo4j que ce qui a changé, et la réparation.
---

# Le dépôt

Le dépôt (*store*) garde le graphe de chaque jeu de données sur disque, comme
une suite de **générations** numérotées. Chaque fois que vous ajoutez un
fichier, son graphe devient la génération suivante du jeu de données. Les
anciennes générations restent jusqu'à ce que vous les retiriez. Vous pouvez
donc voir ce qui a changé entre deux versions d'un fichier, lire le graphe
tel qu'il était à un moment donné, et ne charger dans Neo4j que les
changements.

Le dépôt ne demande ni base de données ni extra optionnel. Il vit dans un
dossier, `ddigraph-store` par défaut.

## Premier aperçu

Ajoutez un fichier, puis listez le dépôt :

```console
$ ddigraph store add questionnaire.xml
Generation 1 of dataset 'questionnaire': 7 nodes, 6 relationships
$ ddigraph store list
questionnaire: HEAD 1, 1 generations
```

L'identifiant du jeu de données est le nom du fichier sans son extension,
comme pour `load`. Passez `--dataset-id` pour en choisir un autre.

Modifiez maintenant le fichier. Ici, une catégorie reçoit un nouveau
libellé, et une seconde catégorie rejoint la liste de codes. Ajoutez le
fichier à nouveau :

```console
$ ddigraph store add questionnaire.xml
Generation 2 of dataset 'questionnaire': 8 nodes, 7 relationships
$ ddigraph store diff questionnaire 1 2
Nodes: 1 added, 0 removed, 1 changed
Relationships: 1 added, 0 removed
```

## Générations et HEAD

Une génération est le graphe complet d'un fichier à un moment donné. Elle
reçoit le numéro suivant, à partir de 1. Une fois écrite, elle ne change
plus. Chaque jeu de données a un `HEAD`, qui nomme sa génération courante :
la dernière écrite.

Le moment où une génération a été écrite est son heure `created`, en UTC.
C'est le *temps de transaction* : le moment où le dépôt a appris le
graphe. Ce n'est pas le temps que décrivent les métadonnées. DDI garde ce
temps lui-même, dans ses versions et ses dates.

## L'organisation des fichiers

Le dépôt est un simple dossier :

```text
ddigraph-store/
  questionnaire/          un dossier par jeu de données
    000001/               un dossier par génération
      MANIFEST.json
      nodes.seg
      relationships.seg
    000002/
      MANIFEST.json
      nodes.seg
      relationships.seg
    HEAD                  le numéro de la génération courante
    LOCK                  le fichier qu'un écrivain verrouille
```

Le nom du dossier d'un jeu de données est son identifiant, où chaque
caractère autre que `a` à `z`, `0` à `9`, `-` et `_` est encodé en
pourcentage. Les majuscules sont encodées aussi, donc deux identifiants ne
partagent jamais un dossier, même sur un système de fichiers qui ignore la
casse. Un identifiant dont l'encodage dépasse 100 caractères reçoit un nom
plus court : ses 67 premiers caractères, puis `~` et 32 chiffres
hexadécimaux d'un hachage de l'identifiant. Chaque manifeste contient
l'identifiant complet.

Sous Windows sans les chemins longs, un chemin entier doit tenir en 260
caractères. Gardez-y un dossier de dépôt court, comme `C:\ddi-store`.

## Paramètres

| Paramètre | Variable | Option | Défaut | Ce qu'il fixe |
| --- | --- | --- | --- | --- |
| `store_dir` | `DDIGRAPH_STORE_DIR` | `--store DIR` | `ddigraph-store` | Le dossier du dépôt |
| `memory_limit_mb` | `DDIGRAPH_MEMORY_LIMIT_MB` | `--memory-limit MB` | `256` | La mémoire qu'un chargement peut utiliser pour trier, au moins 16 |
| `use_store` | `DDIGRAPH_USE_STORE` | `load --store` | `false` | Charger Neo4j à travers le dépôt ; voir [plus bas](#charger-neo4j-a-travers-le-depot) |

Chaque commande `ddigraph store` accepte `--store DIR`. Un dossier relatif
se lit depuis l'endroit où vous lancez la commande.

`store add` lit le fichier et écrit la génération en même temps. Il donne
donc la moitié de la limite de mémoire à l'analyse, et l'autre moitié au
dépôt. Le dépôt trie les nœuds et les relations. Quand un tri dépasse sa
part, il déborde dans des fichiers à l'intérieur du dossier de la nouvelle
génération, sur le disque du dépôt lui-même. Ces fichiers disparaissent une
fois la génération écrite.

## Les commandes

| Commande | Ce qu'elle fait | Écrit ? |
| --- | --- | --- |
| `store add FILE` | Écrire un fichier DDI comme génération suivante de son jeu de données | oui |
| `store list` | Lister les jeux de données, avec leur HEAD | non |
| `store show DATASET` | Afficher le manifeste d'une génération, ou avec `--json` son graphe | non |
| `store diff DATASET OLD NEW` | Afficher ce qui distingue une génération d'une autre | non |
| `store changes DATASET --since N` | Afficher le delta de la génération N au HEAD, ou une ligne JSON par rangée | non |
| `store stubs DATASET` | Lister les nœuds qu'un jeu de données référence sans les contenir | non |
| `store gc DATASET --keep N` | Retirer toutes les générations sauf les N plus récentes | oui |

### store add

```bash
ddigraph store add FILE [--dataset-id ID] [--dataset-name NAME]
                        [--flavor auto|codebook|lifecycle|cdi]
                        [--strict-parsing] [--resolve exact|latest-declared|fail]
                        [--memory-limit MB] [--store DIR]
```

`add` lit les fichiers Codebook, DDI-L FragmentInstance et DDI-CDI, avec les
mêmes options que `load`. Un fichier que l'analyse refuse, par exemple un
fichier dont `--resolve fail` ne peut pas résoudre une référence, laisse le
dépôt tel qu'il était.

### store list

```console
$ ddigraph store list
questionnaire: HEAD 2, 2 generations
```

Chaque ligne donne l'identifiant d'un jeu de données, son HEAD et son
nombre de générations.
Elle saute un dossier sans dossier de génération numéroté, comme `.git`
dans un dépôt suivi par git. Un jeu de données dont le `HEAD` ou le
manifeste est endommagé l'arrête avec une erreur, comme plus bas.

### store show

`show` affiche le manifeste du HEAD du jeu de données :

```console
$ ddigraph store show questionnaire
{
  "number": 2,
  "created": "2026-11-07T13:01:12.470176Z",
  "key_scheme": "b3-128/1",
  "dataset_id": "questionnaire",
  "dataset_key": "62cce68da898c7f09e5ca0271326e15e",
  "nodes": {
    "rows": 8,
    "sha256": "b5d0f366fde5117268931e474c3a05d386ade1da328077f697573e8e52620500",
    "blocks": [
      {
        "first": "4426a3305dac3d8be13fb0f42dbcd4f5",
        "offset": 0
      }
    ]
  },
  "relationships": {
    "rows": 7,
    "sha256": "fad94ffdd4228dd75ba9cc1f4a2f5278ac2bf0028e46b67a8afba96516ee3237",
    "blocks": [
      {
        "first": [
          "4426a3305dac3d8be13fb0f42dbcd4f5",
          "REFERENCES_QUESTION",
          "e17630d934098041870a02c603a884e6",
          null
        ],
        "offset": 0
      }
    ]
  },
  "model_hash": "02228f6d9f0e803657a76883368dd813fb7da5320436fa8b59d0638a13c9bd2f",
  "root": "b01ddc85d9dfef21243b61355afc9d38b524fdad9548e77f024a6881f6e50c0a"
}
```

Le fichier du manifeste contient aussi les empreintes des 4 096
[seaux](#les-seaux) de la génération. `show` les omet, car elles
rempliraient 4 096 lignes, et garde leur racine, `root`.

`--generation N` montre une autre génération :

```console
$ ddigraph store show questionnaire --generation 1 | head -n 3
{
  "number": 1,
  "created": "2026-11-07T13:01:07.744001Z",
```

`--json` affiche le graphe lui-même, sous la forme de
[`export --format json`](../reference/cli.md#exporter-des-fichiers) : les
`nodes`, puis les `relationships`, puis le `summary`. Le résumé vient en
dernier, donc la commande ne garde jamais tout le graphe en mémoire.
Enregistrez-le dans un fichier :

```console
$ ddigraph store show questionnaire --json > graph.json
$ python -c "import json; print(list(json.load(open('graph.json'))))"
['nodes', 'relationships', 'summary']
```

### Voyager dans le temps avec --as-of {#voyager-dans-le-temps-avec-as-of}

`--as-of TIME` montre la génération qui était le HEAD à ce moment. Ici,
l'heure tombe entre les deux écritures, et donne donc la génération 1 :

```console
$ ddigraph store show questionnaire --as-of 2026-11-07T13:01:10 | head -n 3
{
  "number": 1,
  "created": "2026-11-07T13:01:07.744001Z",
```

L'heure est une date et heure ISO 8601. Une heure sans décalage est en UTC,
quel que soit le fuseau horaire de votre ordinateur. Une heure antérieure à
la première génération est refusée :

```console
$ ddigraph store show questionnaire --as-of 2026-11-07T08:00:00-05:00
The store has no generation of dataset 'questionnaire' created at or before 2026-11-07T08:00:00-05:00
```

`--as-of` marche aussi avec `--json`, pour lire le graphe tel qu'il était
alors.

### store diff {#store-diff}

```console
$ ddigraph store diff questionnaire 1 2
Nodes: 1 added, 0 removed, 1 changed
Relationships: 1 added, 0 removed
```

Avec `--json`, `diff` affiche les lignes elles-mêmes, sous la forme de
l'export JSON :

```console
$ ddigraph store diff questionnaire 1 2 --json > delta.json
$ python -c "import json; print(sorted(json.load(open('delta.json'))))"
['added', 'added_relationships', 'changed', 'removed', 'removed_relationships']
```

Chaque liste suit l'ordre des clés. `changed` contient chaque nœud tel
qu'il est dans la génération la plus récente.

Ce qui compte comme un changement :

- Un **nœud** est le même dans les deux générations quand il a la même
  clé. Il est *modifié* quand ses propriétés, son étiquette de type, sa
  raison de nœud provisoire ou sa provenance diffèrent. La provenance
  inclut la ligne où le nœud commence, donc un nœud qui n'a fait que se
  déplacer dans le fichier compte comme modifié. Dans l'exemple ci-dessus,
  la catégorie au nouveau libellé est modifiée. Tout nœud situé sous les
  nouvelles lignes le serait aussi, s'il y en avait un.
- Une **relation** se reconnaît à son début, son type, sa fin et son
  ordinal. Elle n'est jamais qu'*ajoutée* ou *retirée*. Quand sa résolution
  ou ses propriétés changent, l'ancienne est retirée et la nouvelle
  ajoutée. Une référence ordonnée qui change de place a un autre ordinal :
  elle est donc retirée puis ajoutée, elle aussi.

### store changes

`changes` affiche le delta d'une génération à une autre, pour qu'un
programme puisse suivre un jeu de données. `--since N` nomme la génération
que le programme détient, et `--to M` celle qu'il veut, le HEAD par
défaut. Sans `--json`, la commande affiche les décomptes, comme `diff` :

```console
$ ddigraph store changes questionnaire --since 1
Nodes: 1 added, 0 removed, 1 changed
Relationships: 1 added, 0 removed
```

Avec `--json`, elle affiche un objet JSON par ligne. Chaque rangée du delta
vient d'abord, puis une dernière ligne avec la génération atteinte et sa
[racine](#les-seaux) :

```console
$ ddigraph store changes questionnaire --since 1 --json
{"change":"changed","row":{"key":"4fc41f4fb59acbab4031c11f34883242","label":"Category",...}}
{"change":"added","row":{"key":"9d2e71c4a0f35b8e6c1d7f0a2b4e8c63","label":"Category",...}}
{"change":"added_relationship","row":{"type":"HAS_CATEGORY","start":"ed724a635f0c9de06038268d82ca19eb",...}}
{"generation":2,"root":"b01ddc85d9dfef21243b61355afc9d38b524fdad9548e77f024a6881f6e50c0a"}
```

Chaque `row` est un nœud ou une relation de l'IR, tel que `msgspec`
l'écrit en JSON. Les rangées viennent dans l'ordre où une base les
applique : relations retirées, nœuds retirés, nœuds ajoutés et changés,
puis relations ajoutées. Un programme applique donc les lignes dans
l'ordre, puis garde la génération comme son prochain `--since`.

`--since 0` donne toute la génération, comme si le programme ne détenait
rien : chaque rangée est `added` ou `added_relationship`, et le nœud
Dataset vient en premier.

### store stubs

Un nœud de remplacement (*stub*) est un nœud qu'un jeu de données
référence sans le contenir, comme une liste de codes qu'un autre fichier
définit (voir
[Nœuds de remplacement](../backends/neo4j.md#nuds-de-remplacement)).
`stubs` liste les nœuds de remplacement ouverts du HEAD d'un jeu de
données. Pour chacun, la commande nomme les autres jeux de données dont le
HEAD contient le vrai nœud :

```console
$ ddigraph store stubs survey
CodeList urn:ddi:example.org:codes-1:1 (not_in_file): held by codes
```

`--json` affiche une liste d'objets avec la `key`, le `label`,
l'`identity`, la `reason` et les `held_by` de chacun. Pour trouver les
nœuds des autres jeux de données, `stubs` ne lit que les blocs qui
peuvent en contenir un, pas leurs graphes entiers.

Quand vous chargez les deux jeux de données dans Neo4j, le vrai nœud
remplit le nœud de remplacement sur place, quel que soit l'ordre. Ses
relations restent. Si vous purgez ensuite le jeu de données qui contient
le vrai nœud, la purge garde le nœud pour le jeu de données qui le
référence encore. Le nœud reste réel, avec les valeurs que lui avait
données le jeu de données purgé. Une réparation ou un `--replace` de
l'autre jeu de données en refait un nœud de remplacement.

### store gc

```console
$ ddigraph store gc questionnaire --keep 1
Removed generation folders 1 of dataset 'questionnaire'
$ ddigraph store list
questionnaire: HEAD 2, 1 generations
```

`gc` garde les N générations les plus récentes, et ne retire jamais le
HEAD. Si vous chargez Neo4j à travers le dépôt, gardez aussi la génération
que nomme son marqueur, sinon le chargement suivant réécrit tout le jeu de
données (voir plus bas).

## Des écritures sûres

Une écriture est **atomique**. Le dépôt écrit le dossier de la nouvelle
génération, et vide chaque fichier et le dossier sur le disque. Ensuite
seulement, il écrit le nouveau numéro dans `HEAD.tmp` et le renomme par-dessus
`HEAD`. Une panne, à n'importe quel moment, laisse `HEAD` sur la dernière
génération complète. Le dépôt ne lit jamais un dossier que `HEAD` n'a pas
encore nommé.

Une panne peut laisser un dossier derrière elle. Un dossier au-dessus du
HEAD, laissé par une écriture tuée, disparaît à l'écriture ou au gc
suivant. Un dossier au niveau du HEAD ou en dessous, sans manifeste, laissé
par un gc interrompu, disparaît au gc suivant. Le dépôt ne retire que les
dossiers qu'il a créés : un dossier numéroté qui contient d'autres
fichiers, ou qui est un lien, arrête l'écriture ou le gc avec une erreur
avant qu'il ne retire le moindre dossier. Les fichiers que laisse un
explorateur de fichiers, comme `.DS_Store`, `Thumbs.db` et `desktop.ini`,
ne comptent pas.

Sous Windows, le dépôt ne vide pas les dossiers sur le disque, car Windows
ne sait pas le faire. Il vide quand même chaque fichier avant que `HEAD`
change.

**Un écrivain à la fois.** Une écriture ou un gc tient le fichier `LOCK` du
jeu de données, verrouillé par le système d'exploitation. Un second
processus qui tente d'écrire ou de nettoyer le même jeu de données échoue
aussitôt :

```text
Another process is writing dataset 'questionnaire' of the store in ddigraph-store: it holds ddigraph-store/questionnaire/LOCK. Try again once it ends.
```

Le système d'exploitation libère le verrou quand le processus se termine,
même s'il est tué. Une panne ne laisse donc jamais un jeu de données
verrouillé. Les lectures ne prennent aucun verrou. Des jeux de données
différents peuvent être écrits en même temps.

## Charger Neo4j à travers le dépôt {#charger-neo4j-a-travers-le-depot}

Un `ddigraph load` ordinaire fusionne le fichier dans Neo4j. Il ajoute et met
à jour, mais il ne retire jamais ce que le fichier ne contient plus ; seul
`--replace` le fait, en purgeant d'abord le jeu de données. Un chargement à
travers le dépôt envoie plutôt à Neo4j le **delta** : ce qui a été ajouté,
modifié ou retiré depuis le dernier chargement.

```bash
ddigraph load questionnaire.xml --store            # le dépôt dans ddigraph-store
ddigraph load questionnaire.xml --store my-store   # ou dans my-store
```

Placez `--store` après le fichier quand vous ne lui donnez pas de dossier.
`DDIGRAPH_USE_STORE=true` fait de même pour chaque chargement.

Le premier chargement écrit toute la génération. Ses deux dernières lignes
disent ce qu'il a écrit :

```console
$ ddigraph load questionnaire.xml --store | tail -n 2
Ingestion complete: dataset_id=questionnaire, nodes_written=7, relationships_written=6, stubs=0, references=5, resolved=5, unresolved=0, conflicts=0
Store: generation=1, delta_from=None, nodes_removed=0, relationships_removed=0
```

Après la modification, le chargement suivant n'écrit que les deux nœuds et
la relation qui ont changé :

```console
$ ddigraph load questionnaire.xml --store | tail -n 2
Ingestion complete: dataset_id=questionnaire, nodes_written=2, relationships_written=1, stubs=0, references=6, resolved=6, unresolved=0, conflicts=0
Store: generation=2, delta_from=1, nodes_removed=0, relationships_removed=0
```

`delta_from` nomme la génération d'où le delta est parti ; `None` veut dire
que le chargement a écrit toute la génération. `--json` ajoute
`generation`, `delta_from`, `nodes_removed` et `relationships_removed` au
résultat.

### Comment cela marche

1. Le chargement prend le verrou du jeu de données dans le dépôt, donc deux
   chargements d'un même jeu de données ne tournent jamais en même temps.
2. Il lit le fichier et l'écrit comme génération suivante du jeu de
   données. L'analyse et le dépôt reçoivent chacun la moitié de la limite
   de mémoire. Un fichier refusé, par `--strict-parsing` ou
   `--resolve fail` par exemple, est refusé ici, avant que rien n'atteigne
   Neo4j.
3. Il lit le marqueur du jeu de données dans Neo4j, un nœud
   `(:DDILoad {dataset_id, generation, key_scheme, updated})`. Il y en a un
   par jeu de données. Il nomme la génération que contient la base.
4. Il retire le marqueur. Puis, si le dépôt contient encore la génération
   que nommait le marqueur, le chargement applique le delta entre elle et la
   nouvelle. Sinon (pas encore de marqueur, une génération retirée par gc,
   ou `--replace`), il purge le jeu de données et écrit toute la nouvelle
   génération.
5. Une fois chaque lot validé, il écrit de nouveau le marqueur, qui nomme la
   nouvelle génération, dans une transaction à part.

Le delta s'applique en quatre étapes, dans cet ordre, chacune par lots de
`chunk_size` lignes :

1. Les **relations retirées** disparaissent, sauf si un autre jeu de données
   contient leurs deux extrémités.
2. Les **nœuds retirés** quittent le jeu de données. Un nœud qu'aucun autre
   jeu de données ne contient est supprimé, avec ses relations.
3. Les **nœuds ajoutés et modifiés** s'écrivent comme les écrit un
   chargement ordinaire.
4. Les **relations ajoutées** sont fusionnées.

Les retraits viennent en premier, car une relation modifiée est un retrait
plus un ajout (voir [ce que signifie diff](#store-diff)).

**Une panne converge.** Chaque lot donne le même graphe quand il tourne deux
fois. Pendant un chargement, le jeu de données n'a pas de marqueur. Après
une panne, ou un Ctrl-C, le chargement suivant du jeu de données, du même
fichier ou d'un fichier modifié, ne trouve donc pas de marqueur. Il purge le
jeu de données et écrit toute sa nouvelle génération : le graphe finit
comme le laisserait `--replace`. Le dépôt contient une génération de plus,
ce qui ne gêne pas.

### Un premier chargement avec --fresh

`--fresh` écrit toute la génération avec `CREATE` au lieu de `MERGE` : il
saute donc la recherche que `MERGE` fait pour chaque nœud et chaque
relation. Il sert au premier chargement dans une base vide, et il refuse
toute autre base :

```console
$ ddigraph load questionnaire.xml --store --fresh | tail -n 1
A fresh load writes with CREATE, so the database must hold no :DDINode, and it holds some; load without --fresh
```

`--fresh` demande `--store`. Si un chargement `--fresh` s'arrête en route,
la base contient déjà des nœuds : relancez donc le chargement sans
`--fresh`. Pour un premier chargement très volumineux, voir aussi
l'[import en masse](../advanced/bulk-import.md).

### Bon à savoir

- `--dry-run` lit et vérifie le fichier comme un chargement ordinaire. Il
  n'écrit rien dans le dépôt, ni dans Neo4j. Il ne lit rien non plus dans
  Neo4j : il ne voit donc pas un nœud que le chargement refuserait pour ses
  étiquettes.
- Le dépôt enregistre la provenance de chaque nœud avec le chemin absolu du
  fichier. Le même fichier atteint par un autre chemin donne donc le même
  graphe.
- Gardez la génération que nomme le marqueur quand vous lancez `gc`. Si
  elle a disparu, le chargement suivant purge le jeu de données et l'écrit
  en entier. Le résultat est le même graphe, en plus lent.
- Un chargement sans `--store` retire le marqueur du jeu de données, car le
  graphe ne correspond plus alors à une génération du dépôt. Une base qu'un
  chargement ordinaire a remplie n'a pas de marqueur non plus. Dans les deux
  cas, le chargement suivant à travers le dépôt purge le jeu de données et
  l'écrit en entier.
- Un nœud que partagent deux jeux de données garde les valeurs du dernier
  chargement qui l'a écrit. Un delta n'écrit que les nœuds que son propre
  fichier a changés. Après un chargement de l'autre jeu de données,
  utilisez donc `--replace` pour réécrire les valeurs de celui-ci.
- Une relation entre deux nœuds que contient aussi un autre jeu de données
  reste quand le fichier de ce jeu-ci l'abandonne, comme une purge la
  garderait. Elle reste même quand l'autre jeu de données ne contient plus
  ces nœuds, puisque aucun delta ne la mentionne plus. `--replace` la retire.

## Réparer Neo4j {#reparer-neo4j}

Quelqu'un peut modifier le graphe dans Neo4j à la main, ou un script peut
supprimer un nœud. Le dépôt contient toujours ce que le jeu de données
devrait être. `ddigraph repair` trouve ce qui diffère et le rétablit :

```console
$ ddigraph repair questionnaire
Dataset 'questionnaire' against generation 2: 3 buckets differed; wrote nodes: 1 added, 0 removed, 1 changed; relationships: 1 added, 1 removed
```

La commande procède en quatre étapes :

1. Elle calcule l'empreinte de ce que Neo4j contient du jeu de données,
   dans les mêmes 4 096 [seaux](#les-seaux) que le dépôt. Elle lit quelques
   seaux par requête, par l'index de la clé.
2. Elle compare ces empreintes à celles du HEAD, et saute les seaux égaux.
3. Dans chaque seau qui diffère, elle lit les rangées des deux côtés et
   écrit la différence, comme le fait un chargement par delta.
4. Elle déplace le marqueur du jeu de données sur le HEAD.

Elle rétablit donc un nœud ou une relation supprimés, une valeur changée,
même une valeur du mauvais type comme une date, une étiquette de type
perdue, une étiquette `:Unresolved` perdue ou ajoutée, ou une appartenance
au jeu de données perdue. Elle retire une relation que le HEAD n'a pas,
même une dont l'ordinal ne convient pas à son type ou n'est pas un nombre.
Elle retire la copie en trop d'une relation ou d'une appartenance,
même d'une relation que contient un autre jeu de données. Elle retire aussi
un nœud dont la clé ne tombe dans aucun seau, car aucun dépôt ne contient
une telle clé. Et elle amène au HEAD une base qui contient une génération
plus ancienne du jeu de données.

`--dry-run` trouve et compte ce qui diffère, et n'écrit rien. `--json`
affiche le résultat en JSON. `repair` prend les options Neo4j de `load`, et
`--store DIR`.

`repair` lit chaque seau qui diffère avant d'écrire quoi que ce soit : un
essai à blanc compte donc ce que la réparation écrit. Elle garde ces
rangées en mémoire : quelques rangées après quelques modifications, mais
tout le jeu de données si Neo4j l'a perdu en entier.

Lancez-la après qu'on a modifié le graphe à la main, ou après qu'un outil
autre que ddigraph y a écrit. Avec `--dry-run`, qui ne fait que lire,
c'est aussi un contrôle peu coûteux à lancer à intervalles réguliers.

Ce qu'elle ne touche jamais :

- Une propriété que la spécification ne possède pas, comme une que vous
  avez ajoutée. Elle reste.
- Une étiquette ou un type de relation que la spécification n'a pas.
- Les nœuds des autres jeux de données. Un nœud que ce jeu de données
  partage avec un autre reçoit les valeurs de celui-ci, comme un
  chargement les lui donnerait.
- Un nœud de remplacement qu'a rempli le nœud d'un autre jeu de données
  reste rempli, et une relation entre deux nœuds que contient un autre jeu
  de données reste. Un chargement les laisse tels quels tous les deux.
  Neo4j contient la génération de chaque jeu de données que nomme son
  marqueur. Le nœud de remplacement compte donc comme rempli quand un autre
  jeu de données qui contient le nœud l'a comme nœud réel dans cette
  génération. Il compte aussi comme rempli quand ce jeu de données n'est
  pas dans le dépôt, ou n'a pas de marqueur qui nomme une de ses
  générations du dépôt. Si chaque jeu de données qui contient le nœud l'a
  comme nœud de remplacement, la réparation en refait un nœud de
  remplacement. Une dérive sur le nœud qui remplit un nœud de remplacement,
  comme une valeur changée, revient à la réparation du jeu de données qui a
  ce nœud comme nœud réel.

Pendant qu'elle écrit, `repair` tient le verrou du jeu de données dans le
dépôt : elle ne tourne donc jamais pendant un chargement du même jeu de
données.

## Le format des fichiers

Un segment, `nodes.seg` ou `relationships.seg`, est une suite de blocs.
Chaque bloc est une longueur de 8 octets petit-boutiste, puis un tableau
[MessagePack](https://msgpack.org) d'au plus 1 000 lignes. Une ligne est un
nœud ou une relation de l'IR, tel que `msgspec` l'encode, avec ses noms de
propriétés triés. Les nœuds sont triés par clé. Les relations sont triées
par début, type, fin et ordinal, une relation non ordonnée avant ses
relations ordonnées. Le même graphe donne donc toujours les mêmes octets.

`MANIFEST.json` décrit la génération :

| Champ | Ce qu'il contient |
| --- | --- |
| `number` | Le numéro de la génération |
| `created` | Quand elle a été écrite, en UTC |
| `key_scheme` | Le schéma de clés, `b3-128/1` (voir [Identité des nœuds](identity.md)) |
| `dataset_id` | L'identifiant du jeu de données |
| `dataset_key` | La clé du nœud Dataset du jeu de données |
| `nodes`, `relationships` | Pour chaque segment, ses `rows`, son `sha256` et ses `blocks` : la clé `first` et l'`offset` en octets de chaque bloc |
| `model_hash` | Le métamodèle dont est issu le ddigraph qui l'a écrite : le SHA-256 de ses fichiers de modèle (voir [Contribuer](../project/contributing.md#le-metamodele)). Un manifeste plus ancien n'en a pas, et il se lit comme vide |
| `buckets` | L'empreinte de chacun des 4 096 seaux, dans l'ordre (voir plus bas). Un manifeste plus ancien n'en a pas |
| `root` | Le SHA-256 des empreintes des seaux |

La liste des blocs permet à un lecteur de sauter à une clé sans lire tout le
fichier.

### Les seaux {#les-seaux}

Les rangées d'une génération se répartissent en 4 096 **seaux** (*buckets*)
selon les trois premiers chiffres hexadécimaux d'une clé, de `000` à
`fff`. Un nœud va dans le seau de sa clé, et une relation dans le seau de
son début. Les deux segments sont triés par clé : chaque seau est donc une
seule suite de rangées dans chacun, que la liste des blocs permet de
trouver.

L'empreinte d'un seau est le SHA-256 de ses rangées telles que les
segments les contiennent : les nœuds, puis les relations, les octets de
chaque rangée après sa longueur sur 8 octets. L'empreinte d'un seau vide
est le SHA-256 de rien. La racine, `root`, est le SHA-256 des 4 096
empreintes, de 32 octets chacune, dans l'ordre. Le dépôt les calcule en
écrivant les segments.

Deux générations qui ont la même empreinte pour un seau y contiennent les
mêmes rangées. `diff`, `changes` et un chargement à travers le dépôt ne
lisent donc que les seaux dont les empreintes diffèrent. Ils vérifient
chaque seau par son empreinte avant de s'en servir. Sur un jeu de 100 000
nœuds dont 10 changent, le diff prend un dixième du temps d'un diff qui lit
les segments entiers. Un manifeste qu'a écrit un ddigraph plus ancien n'a
pas de seaux. Le dépôt les calcule alors à partir des segments quand il en
a besoin, et n'écrit jamais dans cette génération. Un diff avec une telle
génération lit les segments entiers.

Un segment endommagé arrête la lecture avec une erreur qui nomme le fichier
et dit que le dépôt est endommagé. Un fichier tronqué donne :

```text
ddigraph-store/questionnaire/000002/nodes.seg is cut short: the store is damaged
```

Un bloc qui ne se décode pas, ou un fichier dont les lignes ou le SHA-256
diffèrent du manifeste, dit plutôt que le fichier `does not match its
manifest`. Un seau qui ne correspond pas à son empreinte le dit aussi, et
nomme le seau. Un `HEAD` qui ne contient pas de numéro de génération, ou un
`MANIFEST.json` qui ne se décode pas, donne le même genre d'erreur.

## En Python

```python
from ddigraph.store import Store

store = Store("ddigraph-store")
print(store.datasets())  # ['questionnaire']
print(store.head("questionnaire"))  # 2
for generation in store.generations("questionnaire"):
    print(generation.number, generation.created)
delta = store.diff("questionnaire", 1, 2)
print(len(delta.added), len(delta.changed))  # 1 1
for change, row in store.changes("questionnaire", since=1):
    print(change, type(row).__name__)  # e.g. changed Node
print(store.manifest("questionnaire").root)
print(store.stubs("questionnaire"))  # []
```

`Store.write(dataset_id, chunks, memory_limit=...)` écrit un flux IR comme
une génération, et `Store.read(dataset_id, n)` en relit une, le nœud
Dataset en premier. `Store.as_of(dataset_id, time)` et `Store.gc(dataset_id,
keep=n)` correspondent aux commandes ci-dessus, tout comme
`Store.changes(dataset_id, since, to)` et `Store.stubs(dataset_id)`.
`Store.diff_rows(dataset_id, old, new)` diffuse un delta, et
`Store.buckets(dataset_id, n)` donne les empreintes des seaux d'une
génération, que décrit `ddigraph.store.merkle`. Pour chercher dans d'autres
générations que les HEAD des autres jeux de données, donnez à
`Store.stubs` un dict d'identifiants de jeux de données et de numéros de
génération, comme le fait une réparation avec les générations que contient
Neo4j.
