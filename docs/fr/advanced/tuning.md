# Optimisation des performances

Un chargement a peu de paramètres à régler, car toutes les variantes
suivent un seul chemin. ddigraph lit le fichier comme un flux de morceaux,
et la lentille Neo4j écrit chaque morceau dans une transaction. Cette page
couvre les paramètres qui changent ce déroulement.

## Référence rapide

| Paramètre | Défaut | Ce qu'il fixe |
| ----------- | --------- | -------------- |
| `chunk_size` | 200 | Nœuds par morceau ; chaque morceau est une transaction d'écriture |
| `memory_limit_mb` | 256 | Mémoire que l'analyse peut utiliser pour trier ; voir [Gros fichiers](bulk-import.md#gros-fichiers) |
| `max_connection_pool_size` | défaut du pilote | Connexions que le pilote garde ouvertes |
| `connection_timeout` | défaut du pilote | Secondes d'attente pour une nouvelle connexion |
| `max_connection_lifetime` | défaut du pilote | Secondes avant le recyclage d'une connexion du pool |
| `transaction_timeout` | défaut du serveur | Secondes que peut durer chaque instruction de `ddigraph bootstrap` |
| `xml_huge_tree` | `false` | Lève les limites de taille de libxml2, pour les fichiers de confiance |

Chacun est une variable `DDIGRAPH_*`, une paire `--tune clé=valeur`, ou une
clé d'un fichier `--config`. La plupart ont aussi leur propre option, comme
`--chunk-size`.

!!! note "Paramètres retirés en 0.6.0"
    La version 0.6.0 a retiré les paramètres de file d'attente, de
    concurrence, de réessai et de métriques de lots des anciens
    écrivains, avec leurs variables et leurs options. `--tune` et
    `--config` les refusent désormais comme inconnus : retirez-les de vos
    scripts et de vos fichiers `.env`. Le
    [journal des modifications](../project/changelog.md) les énumère, sous
    « Upgrading to 0.6.0 ».

## Taille des morceaux (`DDIGRAPH_CHUNK_SIZE`)

La taille des morceaux est le nombre de nœuds qu'un chargement lit avant
d'écrire. Dans toutes les variantes de DDI XML, un morceau se termine
aussi quand il contient autant de relations. Chaque morceau est une
transaction d'écriture gérée, avec ses nœuds, leurs relations de jeu de
données et ses relations. Un chargement RDF n'utilise pas la taille des
morceaux : il lit tout le fichier, puis écrit 200 nœuds par transaction.

```bash
# Morceaux plus grands : moins de transactions, plus de mémoire par transaction
export DDIGRAPH_CHUNK_SIZE=1000

# Morceaux plus petits : moins de mémoire, plus d'allers-retours
ddigraph load questionnaire.xml --chunk-size 100
```

La taille des morceaux ne change pas le graphe. Chaque relation vient après
ses deux extrémités : un morceau n'a donc jamais besoin d'un nœud d'un
morceau suivant. Un chargement avec des morceaux de 5 écrit le même graphe
qu'avec des morceaux de 5 000.

**Recommandation** : gardez la valeur par défaut de 200, sauf si un
chargement est lent ou manque de mémoire. Essayez 500 à 1 000 pour les gros
fichiers sur un serveur local, et 100 ou moins quand la mémoire est juste.

## Réessais

Le pilote Neo4j relance la transaction d'un morceau en cas d'erreur
transitoire, comme la perte d'un leader dans une grappe ou un interblocage.
Un morceau qui échoue encore arrête le chargement. Les morceaux qui le
précèdent restent écrits : relancez donc le chargement avec `--replace`
pour repartir de zéro sur ce jeu de données.

## Pool de connexions du pilote

### Taille du pool de connexions

Un chargement écrit ses morceaux l'un après l'autre, par une seule session :
il n'a donc besoin que de quelques connexions. Augmentez la taille du pool
quand votre propre code partage le pilote :

```bash
export DDIGRAPH_MAX_CONNECTION_POOL_SIZE=10
```

### Délais d'expiration

| Paramètre | Rôle | Recommandation |
| --------- | --------- | ---------------- |
| `connection_timeout` | Temps pour établir la connexion | 5-30s |
| `max_connection_lifetime` | Recycler les connexions inactives | 300-3600s |
| `transaction_timeout` | Limite côté serveur par instruction de bootstrap | 30-120s |

```bash
# Échec rapide en cas de problème de connexion
export DDIGRAPH_CONNECTION_TIMEOUT=5

# Laisser le temps de construire un index pendant le bootstrap
export DDIGRAPH_TRANSACTION_TIMEOUT=60
```

`--transaction-timeout` ne s'applique qu'à `ddigraph bootstrap`, où chaque
instruction de schéma est une transaction. Les transactions d'un chargement
suivent le `db.transaction.timeout` du serveur. Si un morceau l'atteint,
réduisez la taille des morceaux ou augmentez ce réglage sur le serveur.

## Dry Run et Replace

### Mode validation

Lire et vérifier le fichier, et compter ce qu'un chargement écrirait, sans
rien écrire :

```bash
# Valider avant l'ingestion en production
ddigraph load file.xml --dataset-id demo --dry-run

# Ou via variable d'environnement
DDIGRAPH_DRY_RUN=true ddigraph load file.xml --dataset-id demo
```

Le dry run d'un fichier seul n'a besoin d'aucune base : chaque relation
aboutit à un nœud du même fichier.

### Mode remplacement

`--replace` supprime le jeu de données `--dataset-id` avant le chargement,
pour tous les formats : Codebook, DDI-L, DDI-CDI et RDF. L'ID du jeu de
données vaut par défaut le nom du fichier sans son extension. Un nœud
qu'un autre jeu de données contient aussi est conservé pour celui-ci. La
purge se fait par lots : un gros jeu de données n'exige pas une
transaction énorme.

Le chargement lit tout le fichier une fois avant de purger quoi que ce
soit. Un fichier que ddigraph refuse, comme un `<DDIInstance>` ou un
fichier qui dépasse une limite de taille, arrête donc la commande avant la
purge, et laisse la base telle qu'elle était. `--strict-parsing` et
`--resolve fail` lisent d'abord le fichier de la même façon, avec ou sans
`--replace`.

```bash
# Réingérer un jeu de données depuis zéro
ddigraph load file.xml --dataset-id demo --replace

# Replace est ignoré pendant le dry-run
ddigraph load file.xml --dataset-id demo --dry-run --replace  # Aucune purge
```

## Surveillance

`ddigraph load --json` affiche tout le résultat, y compris `duration_s`. Le
journal a un enregistrement par chargement :

```text
Loaded FILE into dataset X: N nodes (S stubs), R relationships
```

Il porte `dataset_id`, `flavor`, `dry_run` et `duration_s` comme champs,
qu'un gestionnaire de journal JSON peut transmettre à votre système
d'observabilité. Lancez avec `--log-level DEBUG` pour en voir davantage.

## Exemples pratiques

### Gros fichier sur un serveur local

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_CHUNK_SIZE=1000
ddigraph bootstrap
ddigraph load large_codebook.xml --dataset-id survey2024 --json
```

### Instance cloud AuraDB

```bash
# Le schéma +s active TLS ; ne définissez pas DDIGRAPH_ENCRYPTED avec lui
export DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
export DDIGRAPH_CONNECTION_TIMEOUT=10
export DDIGRAPH_CHUNK_SIZE=200  # Morceaux plus petits pour la latence du cloud
ddigraph bootstrap
ddigraph load file.xml --dataset-id demo
```

### Environnement à mémoire limitée

```bash
export DDIGRAPH_CHUNK_SIZE=50
ddigraph load file.xml --dataset-id demo
```

## Dépannage

### Ingestion lente

1. Lancez d'abord `ddigraph bootstrap`. Sans la contrainte de clé, chaque
   écriture parcourt toute la base.
2. Augmentez `chunk_size` pour réduire le coût des transactions.
3. Vérifiez les ressources du serveur Neo4j.

### Problèmes de mémoire

1. Réduisez `chunk_size` pour limiter les données en cours de traitement.
2. Un fichier DDI-L ou DDI-CDI garde ses références jusqu'à ce qu'il ait
   été lu en entier : sa mémoire croît donc avec le nombre d'objets et de
   références, pas avec la taille des morceaux.

### Erreurs de connexion

1. Augmentez `connection_timeout` pour les réseaux lents.
2. Vérifiez les paramètres TLS des instances cloud.

### Délais de transaction dépassés

1. Réduisez `chunk_size` pour alléger chaque transaction.
2. Augmentez `db.transaction.timeout` sur le serveur.

Voir [Architecture](../user-guide/architecture.md) pour le contexte de conception et la [Référence CLI](../reference/cli.md) pour toutes les options.
