---
description: >-
  Chaque paramètre de ddigraph, sa variable d'environnement et sa valeur par défaut.
---

# Référence de configuration

ddigraph gère sa configuration avec
[pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/). Chaque
paramètre peut venir d'une variable d'environnement, d'un fichier `.env`, d'une option CLI ou
directement du code Python.

## Ordre de précédence

Les paramètres sont résolus dans l'ordre suivant (priorité la plus élevée d'abord) :

1. **Options CLI** -- `--neo4j-uri`, `--chunk-size`, etc.
2. **`--tune KEY=VALUE`, puis `--config FILE`** -- n'importe quel champ de `Settings`, par son nom
3. **Variables d'environnement** -- `DDIGRAPH_NEO4J_URI`, `DDIGRAPH_CHUNK_SIZE`, etc.
4. **Fichier `.env`** -- chargé automatiquement depuis le répertoire de travail
5. **Valeurs par défaut** -- définies dans la classe `Settings`

!!! info "Noms `NEO4J_` sans préfixe"
    Les paramètres de connexion lisent aussi les noms sans préfixe des fichiers `.env` de
    Neo4j Aura : `NEO4J_URI`, `NEO4J_USER` ou `NEO4J_USERNAME`, `NEO4J_PASSWORD` et
    `NEO4J_DATABASE`. Si les deux formes sont définies, la forme `DDIGRAPH_` l'emporte.

    L'ancien préfixe `NEO4DDI_` a été supprimé dans la version 0.4.0 et il est ignoré. La CLI
    revient alors aux valeurs par défaut, sans avertissement visible : renommez donc ces
    variables en `DDIGRAPH_`.

---

## Paramètres de connexion

| Variable d'environnement | Option CLI | Type | Défaut | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_NEO4J_URI` | `--neo4j-uri` | `str` | `bolt://localhost:7687` | URI Bolt de Neo4j |
| `DDIGRAPH_NEO4J_USER` | `--neo4j-user` | `str` | `neo4j` | Nom d'utilisateur Neo4j |
| `DDIGRAPH_NEO4J_PASSWORD` | `--neo4j-password` | `SecretStr` | `password` | Mot de passe Neo4j |
| `DDIGRAPH_NEO4J_DATABASE` | `--neo4j-database` | `str` | `neo4j` | Nom de la base de données cible |

!!! warning "Gestion du mot de passe"
    `DDIGRAPH_NEO4J_PASSWORD` est stocké dans un `SecretStr` pydantic. Il n'apparaît jamais
    dans la sortie de `repr()` ni dans les journaux. Pour lire la valeur en clair dans le code,
    appelez `settings.neo4j_password.get_secret_value()`.

---

## Pool de connexions du pilote

Ces paramètres règlent le pool de connexions du pilote Neo4j. Tous sont facultatifs : s'ils
ne sont pas définis, le pilote Neo4j applique ses propres valeurs par défaut.

| Variable d'environnement | Option CLI | Type | Défaut | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_MAX_CONNECTION_POOL_SIZE` | `--max-connection-pool-size` | `int` | défaut du pilote | Nombre maximal de connexions dans le pool |
| `DDIGRAPH_CONNECTION_TIMEOUT` | `--connection-timeout` | `float` | défaut du pilote | Secondes d'attente pour ouvrir une connexion |
| `DDIGRAPH_MAX_CONNECTION_LIFETIME` | `--max-connection-lifetime` | `float` | défaut du pilote | Secondes avant de recycler une connexion du pool |
| `DDIGRAPH_SESSION_TIMEOUT` | `--session-timeout` | `float` | `None` | Obsolète, sans effet (utilisez `--transaction-timeout`) |
| `DDIGRAPH_TRANSACTION_TIMEOUT` | `--transaction-timeout` | `float` | défaut du serveur | Délai côté serveur, en secondes, pour chaque instruction de `ddigraph bootstrap`. Les transactions d'un chargement emploient le `db.transaction.timeout` du serveur |

---

## Options TLS

| Variable d'environnement | Option CLI | Type | Défaut | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_ENCRYPTED` | `--encrypted` / `--no-encrypted` | `bool` | `None` | Activer TLS pour une URI `bolt://` ou `neo4j://` |
| `DDIGRAPH_VERIFY_HOSTNAME` | `--verify-hostname` / `--no-verify-hostname` | `bool` | `None` | Vérifier le nom d'hôte du serveur dans son certificat (`false` saute cette vérification) |
| `DDIGRAPH_TRUSTED_CERTIFICATES` | `--trusted-certificates` | `str` | `None` | Politique de confiance : `TRUST_SYSTEM_CA_SIGNED_CERTIFICATES`, `TRUST_ALL_CERTIFICATES` ou `TRUST_CUSTOM_CA_SIGNED_CERTIFICATES` |
| `DDIGRAPH_TRUSTED_CERTIFICATES_FILE` | `--trusted-certificates-file` | `str` | `None` | Fichier PEM des certificats d'autorité (CA) à approuver |

`None` signifie la valeur par défaut du pilote : pas de TLS avec une URI `bolt://` ou
`neo4j://`. Les trois derniers paramètres demandent `DDIGRAPH_ENCRYPTED=true`. Sans lui,
ddigraph les ignore et émet un avertissement. Une valeur incorrecte arrête la commande avant
toute connexion, avec un message qui commence par `TLS settings:`. Depuis Python,
`driver_kwargs()` et `ddigraph.load()` lèvent plutôt une `ValueError`.

!!! tip "Neo4j Aura (cloud)"
    Pour Neo4j Aura, utilisez le schéma d'URI `neo4j+s://`. Il active TLS et fait confiance
    aux autorités de certification du système :

    ```bash
    export DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
    ```

    Ne passez ni `--encrypted` ni `--trusted-certificates` avec une URI `+s` ou `+ssc`. Le
    schéma règle déjà TLS, et le pilote Neo4j refuse ces options avec lui. ddigraph les
    écarte et émet un avertissement.

### Certificats auto-signés

Gardez une URI `bolt://` ou `neo4j://`, activez TLS et indiquez le fichier de la CA qui a
signé le certificat du serveur. Pour un certificat auto-signé, ce fichier est le certificat
lui-même :

```bash
DDIGRAPH_NEO4J_URI=bolt://neo4j.internal:7687 \
DDIGRAPH_ENCRYPTED=true \
DDIGRAPH_TRUSTED_CERTIFICATES_FILE=/etc/ssl/certs/private-ca.pem \
  ddigraph load /path/to/data.xml --dataset-id demo
```

Pour un test rapide, une URI `neo4j+ssc://` accepte n'importe quel certificat, sans autre
paramètre. Elle ne vérifie rien : évitez-la sur un réseau non fiable.

---

## Réglage de l'ingestion

| Variable d'environnement | Option CLI | Type | Défaut | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_CHUNK_SIZE` | `--chunk-size` | `int` | `200` | Nœuds par lot ; un chargement écrit chaque lot en une transaction |
| `DDIGRAPH_MEMORY_LIMIT_MB` | `--memory-limit` | `int` | `256` | Mémoire qu'un chargement, un export, un aperçu ou `store add` peut utiliser pour trier, en Mo ; au moins 16. Chaque tri en garde 16 Mo ou la moitié, selon le plus petit, et écrit le reste dans des fichiers temporaires. Voir [Gros fichiers](../advanced/bulk-import.md#gros-fichiers) |
| `DDIGRAPH_ENGINE` | `--engine` | `str` | `auto` | Le code qui lit un fichier DDI XML lors d'un chargement, d'un export, d'un aperçu ou de `store add` : `auto` (le moteur Rust de `ddigraph-core` là où il est installé et où le fichier tient dans la limite de mémoire, lxml sinon), `lxml` ou `rust`. Voir [Le moteur Rust](../advanced/rust-engine.md#quel-moteur-lit-un-fichier) |
| `DDIGRAPH_STORE_DIR` | `--store DIR` | `path` | `ddigraph-store` | Le dossier où le dépôt garde ses générations. Voir [Le dépôt](../user-guide/store.md) |
| `DDIGRAPH_USE_STORE` | `load --store` | `bool` | `false` | Charger à travers le dépôt : le fichier devient la génération suivante de son jeu de données, et Neo4j ne reçoit que le delta depuis la génération qu'il contient. Voir [Charger Neo4j à travers le dépôt](../user-guide/store.md#charger-neo4j-a-travers-le-depot) |
| `DDIGRAPH_STRICT_PARSING` | `--strict-parsing` / `--no-strict-parsing` | `bool` | `false` | Lever une erreur sur les fautes de syntaxe XML au lieu de récupérer, et refuser un fichier où deux éléments revendiquent une même clé, avant toute écriture. Voir [Identité des nœuds](../user-guide/identity.md#conflits-et-analyse-stricte) |
| `DDIGRAPH_XML_HUGE_TREE` | aucune (`--tune xml_huge_tree=true`) | `bool` | `false` | Relever les limites de taille de l'analyseur XML, pour des fichiers de confiance. Voir [Fichiers XML volumineux](#fichiers-xml-volumineux) |
| `DDIGRAPH_DRY_RUN` | `--dry-run` / `--validate-only` | `bool` | `false` | Analyser et compter sans écrire ; ne se connecte jamais à Neo4j |
| `DDIGRAPH_REPLACE` | `--replace` / `--no-replace` | `bool` | `false` | Purger d'abord le jeu de données, pour tous les formats. Un nœud qu'un autre jeu de données contient aussi est conservé. `ddigraph load` le lit ; `ddigraph.load()` ne lit que son argument `replace`. Voir [Remplacer un fichier](../user-guide/fragments.md#remplacer-un-fichier) |

`--resolve` (`resolve=` en Python) est une option de chargement, pas un
paramètre : il n'a pas de variable d'environnement. Voir
[Identité des nœuds](../user-guide/identity.md#references-et-versions).

!!! info "Retiré en 0.6.0"
    Les paramètres 0.5 de la file d'écriture, de la concurrence des écritures, des
    métriques par lot, des nouvelles tentatives d'écriture et du préfixe des métriques ont
    disparu, avec leurs variables `DDIGRAPH_*` et leurs options. Seuls les anciens
    écrivains les lisaient. `--tune` et `--config` les refusent comme inconnus, et les
    variables d'environnement sont ignorées. [Passer à la 0.6](../project/upgrading.md#parametres)
    les liste un par un.

!!! note "Variables d'environnement booléennes"
    Les paramètres booléens acceptent les chaînes vrai/faux : `true`/`false`, `1`/`0`,
    `yes`/`no`.

!!! warning "Mode dry-run"
    Avec `DDIGRAPH_DRY_RUN=true`, la purge demandée par `--replace` n'a pas lieu : aucune
    donnée n'est modifiée.

### Fichiers XML volumineux

ddigraph lit le XML avec lxml, qui s'appuie sur libxml2. libxml2 impose des limites de
sécurité. Avec la version de libxml2 que lxml fournit aujourd'hui, un document peut
imbriquer ses éléments sur 256 niveaux au plus, un nœud de texte peut contenir 10 Mo au
plus, et un nom peut compter 50 000 caractères au plus. Un fichier qui dépasse une limite
échoue avec une erreur comme `Excessive depth in document: 256`, `Text node too long` ou
`Name too long`.

`DDIGRAPH_XML_HUGE_TREE=true` relève ces limites. L'imbrication peut alors aller jusqu'à
2048 niveaux, et un nœud de texte peut contenir jusqu'à 1 Go environ. Sous Windows, le wheel
de lxml embarque une libxml2 plus ancienne (2.11), qui ne fixe aucune limite de profondeur
quand le paramètre est activé.

Ce paramètre est désactivé par défaut, car ces limites protègent la machine. Un petit
fichier, ou un petit envoi, peut décrire un arbre si profond ou si grand que son analyse
épuise la mémoire ou le temps de la machine. C'est le principe des entrées de type « bombe
de décompression », et ces limites les arrêtent tôt.

Activez-le seulement quand ces deux conditions sont réunies :

- Un fichier de confiance échoue avec l'une des erreurs ci-dessus.
- Personne d'autre ne peut envoyer de fichiers au processus qui le lit.

Le paramètre s'applique à chaque commande qui lit du XML DDI : `ddigraph load` (Codebook,
DDI-L et DDI-CDI), `ddigraph detect`, `ddigraph validate` (le contrôle XSD et `--shapes`),
`ddigraph preview` et `ddigraph export`. Définissez-le dans l'environnement, ou pour un seul
chargement avec `--tune xml_huge_tree=true`. En Python, passez plutôt `huge_tree=True` à ces
fonctions : `ddigraph.detect`, `ddigraph.preview`, `ddigraph.export`,
`ddigraph.iter_graph`, `validate` et `validate_shapes` dans `ddigraph.validation`, ainsi
que les convertisseurs de `ddigraph.backends` : `to_networkx`, `to_dataframes` et
`write_gremlin`. `ddigraph.load` lit le paramètre lui-même.

`ddigraph serve` le lit dans l'environnement comme les autres paramètres. Il s'y applique à
`/load`, `/detect`, `/validate`, `/preview` et `/export`. Laissez-le désactivé sur un serveur
qui reçoit des fichiers d'autres personnes.

Un fichier qui dépasse une limite échoue avec `XMLLimitError`, une `ValueError` dont le
message nomme le paramètre. Quand le paramètre est déjà activé, le message le dit, puisqu'il
n'y a plus rien à lever. Le paramètre n'autorise jamais un fichier dont les entités se
développent bien au-delà de sa propre taille. Un chargement qui échoue sur une limite
s'arrête en cours de fichier : ce qu'il a lu avant ce point peut donc déjà être écrit. Un
chargement `--replace` lit tout le fichier avant sa purge : il échoue donc avant de purger quoi
que ce soit.

C'est vrai aussi quand l'analyseur se remet d'erreurs de syntaxe, à une réserve près.
libxml2 ne signale que les 100 premières erreurs d'un fichier. Au-delà, il peut dépasser une
limite sans le signaler : il peut garder une valeur trop longue, ou en écarter une. Un
fichier qui contient 100 erreurs de syntaxe ou plus échoue donc lui aussi avec
`XMLLimitError`, même s'il n'a atteint aucune limite. ddigraph compte les erreurs au fil de
la lecture : ce qu'il a lu avant que le compte atteigne 100 peut donc déjà avoir été écrit.
Corrigez les erreurs, ou activez le paramètre si vous faites confiance au fichier. Avec le paramètre activé, un tel fichier est
lu, et ddigraph consigne un avertissement indiquant que des parties du fichier peuvent
manquer.

---

## Relances

Un chargement écrit chaque lot en une transaction d'écriture gérée. Le
pilote Neo4j la relance en cas d'erreur passagère, avec son propre délai
d'attente. Aucun paramètre de ddigraph ne la règle.

---

## Journalisation et observabilité

| Variable d'environnement | Option CLI | Type | Défaut | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_LOG_LEVEL` | `--log-level` | `str` | `INFO` | Niveau de journalisation Python (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |

Un chargement journalise un enregistrement de synthèse, `Loaded FILE into dataset X: N
nodes (S stubs), R relationships`, avec les champs `dataset_id`, `flavor`, `dry_run` et
`duration_s`. Les décomptes sont aussi dans le `LoadResult` que renvoie `ddigraph.load()`.

---

## API HTTP

`ddigraph serve` lit ces quatre paramètres. Ils n'ont pas d'option CLI :
définissez-les dans l'environnement ou dans un fichier `.env`. Voir
[API HTTP](../user-guide/http-api.md).

| Variable d'environnement | Option CLI | Type | Défaut | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_API_TOKEN` | aucune | `SecretStr` | `None` | Jeton Bearer. Une fois défini, chaque point d'accès sauf `/health` le demande. Non défini ou vide, il désactive `/load`, `/bootstrap` et `/jobs` (403) |
| `DDIGRAPH_API_PUBLIC_READS` | aucune | `bool` | `false` | Avec un jeton défini, laisser `/detect`, `/preview`, `/validate` et `/export` répondre sans lui, ainsi que les pages `/docs`, `/redoc` et `/openapi.json` |
| `DDIGRAPH_API_RATE_LIMIT` | aucune | `int` | `60` | Requêtes par minute que l'API accepte d'un même client, selon l'adresse IP d'où il se connecte (`ddigraph serve` ignore `X-Forwarded-For`). `/health` n'est pas compté. Au-delà, la réponse est 429. `0` désactive la limite |
| `DDIGRAPH_API_MAX_UPLOAD_MB` | aucune | `int` | `100` | Plus gros fichier accepté par l'API, en mégaoctets. Doit être supérieur à 0 |

Le jeton est un `SecretStr`, comme le mot de passe Neo4j : `repr()` ne
l'affiche donc pas.

---

## Fichier `.env`

pydantic-settings charge automatiquement un fichier `.env` situé dans le répertoire de travail
courant. Chaque ligne suit le format `CLÉ=valeur`. Les lignes vides et les commentaires
commençant par `#` sont ignorés. Un fichier `.env` évite d'exporter les variables dans chaque
session du shell :

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=mon-mot-de-passe-secret
DDIGRAPH_NEO4J_DATABASE=neo4j
DDIGRAPH_CHUNK_SIZE=500
DDIGRAPH_LOG_LEVEL=DEBUG
```

!!! danger "Sécurité"
    Ne versionnez jamais un fichier `.env` qui contient des mots de passe. Ajoutez `.env` à
    votre `.gitignore`.

---

## Utiliser la classe Settings en Python

La classe `Settings` s'utilise directement dans le code Python :

```python
from ddigraph.config import Settings

# Charger depuis l'environnement et le fichier .env (comportement par défaut)
settings = Settings()

# Surcharger certaines valeurs
settings = Settings(
    neo4j_uri="bolt://production:7687",
    neo4j_password="prod-password",
    chunk_size=1000,
    strict_parsing=True,
)

# Lire les valeurs
print(settings.neo4j_uri)  # "bolt://production:7687"
print(settings.neo4j_password.get_secret_value())  # "prod-password"
print(settings.chunk_size)  # 1000
```

### Passer les paramètres à un chargement

```python
from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings, driver_kwargs
from ddigraph.lens.neo4j import Neo4jLens

settings = Settings(chunk_size=500)

# Toutes les variantes : DDI Codebook, DDI-L FragmentInstance et DDI-CDI
result = ddigraph.load("survey.xml", dataset_id="my-survey", settings=settings)

# Ou construisez vous-même le pilote, pour la lentille Neo4j
driver = GraphDatabase.driver(
    settings.neo4j_uri,
    auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
    # Paramètres de pool, de délai et de TLS, sous la forme que le pilote accepte
    **driver_kwargs(settings),
)
lens = Neo4jLens(driver, database=settings.neo4j_database)
```

### Connaître la source des identifiants

```python
from ddigraph.config import resolve_credentials_source

# Déterminer d'où viennent les identifiants de connexion
source = resolve_credentials_source()
print(source)
# Sorties possibles :
#   "CLI arguments (--neo4j-*)"  (seulement avec cli_overrides=True)
#   "DDIGRAPH_* variables"
#   "legacy NEO4J_* variables"
#   "defaults (no DDIGRAPH_* or NEO4J_* overrides detected)"
```

---

## Exemples de configurations complètes

### Développement local

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=password
DDIGRAPH_LOG_LEVEL=DEBUG
```

### Production à haut débit

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://neo4j-cluster:7687
DDIGRAPH_NEO4J_USER=ingestion_user
DDIGRAPH_NEO4J_PASSWORD=strong-password
DDIGRAPH_CHUNK_SIZE=1000
DDIGRAPH_MAX_CONNECTION_POOL_SIZE=10
DDIGRAPH_TRANSACTION_TIMEOUT=60
DDIGRAPH_LOG_LEVEL=INFO
```

### Neo4j Aura (cloud)

```bash title=".env"
DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=aura-password
DDIGRAPH_CHUNK_SIZE=200
DDIGRAPH_CONNECTION_TIMEOUT=10
```

### Environnement à mémoire limitée

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=password
DDIGRAPH_CHUNK_SIZE=50
DDIGRAPH_MEMORY_LIMIT_MB=32
```

### Pipeline CI/CD

```bash
# Tout passer par des variables d'environnement (sans fichier .env)
DDIGRAPH_NEO4J_URI=bolt://ci-neo4j:7687 \
DDIGRAPH_NEO4J_PASSWORD="${NEO4J_CI_PASSWORD}" \
DDIGRAPH_DRY_RUN=true \
  ddigraph load /data/survey.xml --dataset-id ci-test --json
```

---

## Référence rapide

| Paramètre | Variable d'environnement | Option CLI | Défaut |
| --- | --- | --- | --- |
| URI Neo4j | `DDIGRAPH_NEO4J_URI` | `--neo4j-uri` | `bolt://localhost:7687` |
| Utilisateur Neo4j | `DDIGRAPH_NEO4J_USER` | `--neo4j-user` | `neo4j` |
| Mot de passe Neo4j | `DDIGRAPH_NEO4J_PASSWORD` | `--neo4j-password` | `password` |
| Base de données Neo4j | `DDIGRAPH_NEO4J_DATABASE` | `--neo4j-database` | `neo4j` |
| Taille du pool | `DDIGRAPH_MAX_CONNECTION_POOL_SIZE` | `--max-connection-pool-size` | défaut du pilote |
| Délai de connexion | `DDIGRAPH_CONNECTION_TIMEOUT` | `--connection-timeout` | défaut du pilote |
| Durée de vie des connexions | `DDIGRAPH_MAX_CONNECTION_LIFETIME` | `--max-connection-lifetime` | défaut du pilote |
| Délai de session (obsolète, sans effet) | `DDIGRAPH_SESSION_TIMEOUT` | `--session-timeout` | `None` |
| Délai de transaction (amorçage) | `DDIGRAPH_TRANSACTION_TIMEOUT` | `--transaction-timeout` | défaut du serveur |
| Chiffrement | `DDIGRAPH_ENCRYPTED` | `--encrypted` / `--no-encrypted` | `None` (défaut du pilote) |
| Vérification du nom d'hôte | `DDIGRAPH_VERIFY_HOSTNAME` | `--verify-hostname` / `--no-verify-hostname` | `None` (défaut du pilote) |
| Certificats de confiance | `DDIGRAPH_TRUSTED_CERTIFICATES` | `--trusted-certificates` | `None` |
| Fichier de certificats | `DDIGRAPH_TRUSTED_CERTIFICATES_FILE` | `--trusted-certificates-file` | `None` |
| Taille des lots | `DDIGRAPH_CHUNK_SIZE` | `--chunk-size` | `200` |
| Limite de mémoire (Mo) | `DDIGRAPH_MEMORY_LIMIT_MB` | `--memory-limit` | `256` |
| Moteur | `DDIGRAPH_ENGINE` | `--engine` | `auto` |
| Dossier du dépôt | `DDIGRAPH_STORE_DIR` | `--store DIR` | `ddigraph-store` |
| Charger à travers le dépôt | `DDIGRAPH_USE_STORE` | `load --store` | `false` |
| Analyse stricte | `DDIGRAPH_STRICT_PARSING` | `--strict-parsing` | `false` |
| Très gros arbres XML | `DDIGRAPH_XML_HUGE_TREE` | aucune | `false` |
| Dry-run | `DDIGRAPH_DRY_RUN` | `--dry-run` | `false` |
| Remplacement | `DDIGRAPH_REPLACE` | `--replace` | `false` |
| Niveau de journalisation | `DDIGRAPH_LOG_LEVEL` | `--log-level` | `INFO` |
| Jeton de l'API | `DDIGRAPH_API_TOKEN` | aucune | `None` |
| Lectures publiques de l'API | `DDIGRAPH_API_PUBLIC_READS` | aucune | `false` |
| Limite de débit de l'API (requêtes par minute) | `DDIGRAPH_API_RATE_LIMIT` | aucune | `60` |
| Taille maximale d'envoi de l'API (Mo) | `DDIGRAPH_API_MAX_UPLOAD_MB` | aucune | `100` |

---

Voir la [Référence CLI](cli.md) pour les options propres à chaque commande, et
[Optimisation des performances](../advanced/tuning.md) pour choisir les bonnes valeurs.
