---
description: >-
  Lancer ddigraph comme un petit service web : envoyez-lui un fichier DDI pour le détecter, le prévisualiser, le valider, l'exporter ou le charger dans Neo4j.
---

# API HTTP

`ddigraph serve` lance un petit service web qui expose les mêmes
fonctions que la CLI. Envoyez-lui un fichier DDI XML : il en donne le
format, prévisualise le graphe, vérifie le fichier contre son XSD,
l'exporte ou le charge dans Neo4j. Utilisez-le quand un autre programme,
ou une personne sans Python, a besoin de ddigraph.

## Installer et démarrer

L'API est un extra optionnel. Elle ajoute FastAPI, uvicorn et
python-multipart :

```bash
pip install "ddigraph[api]"
```

Démarrez ensuite le serveur :

```bash
ddigraph serve
```

Il écoute sur `127.0.0.1:8000` : seuls les programmes de la même machine
peuvent l'atteindre. `--host` et `--port` changent cela :

```bash
ddigraph serve --host 0.0.0.0 --port 9000
```

`serve` n'a pas d'options `--neo4j-*`. Il lit les paramètres de connexion
dans l'environnement ou dans un fichier `.env`, comme le décrit la page
[Configuration](../reference/configuration.md). Sans l'extra, il s'arrête
avec `The HTTP API needs the api extra: pip install 'ddigraph[api]'`.

Pendant que le serveur tourne, `http://127.0.0.1:8000/docs` liste chaque
point d'accès et permet de l'essayer dans un navigateur. `/redoc` montre
la même liste sous une autre présentation, et `/openapi.json` la donne en
JSON. Ces pages, ainsi que `/docs/oauth2-redirect` dont `/docs` se sert,
suivent les règles des points d'accès de lecture. Dès qu'un jeton est
défini, elles le demandent aussi, comme l'explique la section suivante.
Un navigateur ne peut pas leur envoyer le jeton : pour les consulter dans
ce cas, définissez aussi `DDIGRAPH_API_PUBLIC_READS=true`.

Le serveur parle en HTTP simple : un jeton qu'on lui envoie peut être lu
en chemin. Avant de l'ouvrir à un réseau, placez-le derrière un proxy qui
ajoute TLS.

## Le jeton

`/load` et `/bootstrap` écrivent dans Neo4j : ils demandent donc un
jeton. Définissez `DDIGRAPH_API_TOKEN` avant de démarrer le serveur :

```bash
export DDIGRAPH_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
ddigraph serve
```

Une requête envoie le jeton dans un en-tête `Authorization: Bearer`. Un
jeton absent ou faux reçoit 401.

Dès qu'un jeton est défini, chaque point d'accès sauf `/health` le
demande. Les points d'accès de lecture sont `/detect`, `/preview`,
`/validate` et `/export`, et les pages `/docs`, `/redoc` et
`/openapi.json` comptent aussi comme points d'accès de lecture. Pour
qu'ils répondent sans le jeton, définissez aussi
`DDIGRAPH_API_PUBLIC_READS=true`. Ils n'ouvrent jamais la base de
données.

Le serveur vérifie le jeton avant de lire le fichier envoyé. Une requête
refusée reçoit donc son 401 ou son 403 tout de suite, et son fichier
n'atteint jamais le disque.

| Configuration | `/health` | Points d'accès de lecture | `/load`, `/bootstrap`, `/jobs` |
| --- | --- | --- | --- |
| Aucun jeton défini | ouvert | ouvert | désactivé (403) |
| Jeton défini | ouvert | jeton | jeton |
| Jeton défini, `DDIGRAPH_API_PUBLIC_READS=true` | ouvert | ouvert | jeton |

Un `DDIGRAPH_API_TOKEN` vide compte comme une absence de jeton.

## Limite de débit

Chaque client peut envoyer `DDIGRAPH_API_RATE_LIMIT` requêtes par minute
(60 par défaut). Le serveur distingue les clients par leur adresse IP. Un
client resté inactif peut toutes les envoyer d'un coup. Ensuite, il
obtient une requête de plus toutes les `60 / DDIGRAPH_API_RATE_LIMIT`
secondes.

Une requête au-delà de la limite reçoit 429. Son en-tête `Retry-After`
indique combien de secondes attendre. `/health` n'est pas compté.
Définissez `DDIGRAPH_API_RATE_LIMIT=0` pour désactiver la limite.

Le serveur compte une requête avant de lire le fichier envoyé : un
client au-delà de la limite ne peut donc pas non plus remplir le disque.
Les compteurs sont gardés en mémoire : ils repartent de zéro au
redémarrage du serveur.

`ddigraph serve` ignore l'en-tête `X-Forwarded-For`, car n'importe quel
client peut l'écrire. Derrière un proxy, chaque requête vient de
l'adresse du proxy : tous les clients partagent alors une seule limite.
Pour compter chaque client à part, lancez uvicorn vous-même et
indiquez-lui le proxy auquel se fier :

```bash
uvicorn --factory ddigraph.server:create_app \
  --proxy-headers --forwarded-allow-ips 10.0.0.5
```

Remplacez `10.0.0.5` par l'adresse du proxy. L'application lit ses
paramètres dans l'environnement, comme `ddigraph serve`.

## Tâches

Un chargement peut prendre plusieurs minutes : `/load` et `/bootstrap`
ne l'attendent donc pas. Chacun répond 202 tout de suite, avec un
identifiant de tâche :

```json
{"job_id": "8caeca126f2a434183c618a99cd65639", "status": "queued"}
```

L'en-tête `Location` contient l'adresse de la tâche. Demandez à
`GET /jobs/{job_id}` où en est la tâche, avec le même jeton. Un seul
exécuteur traite les tâches dans leur ordre d'arrivée, dans un fil
d'exécution à part : les autres points d'accès continuent de répondre
pendant un chargement.

Le `status` d'une tâche vaut `queued`, `running`, `succeeded` ou
`failed`. Interrogez-la jusqu'à ce qu'il vaille `succeeded` ou `failed`.
Chaque interrogation compte dans la limite de débit : attendez quelques
secondes entre deux interrogations.

Au plus 10 tâches attendent ou tournent à la fois, car chaque chargement
en attente garde son fichier sur le disque. Au-delà, `/load` et
`/bootstrap` répondent 503 avec un en-tête `Retry-After`. Le serveur garde
les 100 dernières tâches terminées. Il les oublie toutes à son
redémarrage. Si le serveur s'arrête pendant une tâche, cette tâche
échoue, comme chaque tâche encore en file d'attente.

## Fichiers envoyés

Chaque point d'accès sauf `/health`, `/bootstrap` et `/jobs` prend un
fichier, envoyé dans le champ de formulaire `file`. Les options vont dans
la chaîne de requête, comme dans `/export?format=jsonld`, pas dans le
formulaire.

Un fichier de plus de `DDIGRAPH_API_MAX_UPLOAD_MB` mégaoctets (100 par
défaut) reçoit 413. Quand la requête annonce sa taille, comme le fait
curl, et que cette taille dépasse la limite de plus de 64 Ko, le 413
arrive avant que le serveur lise le fichier. Ces 64 Ko laissent de la
place au formulaire autour du fichier. Sinon, le serveur arrête de lire
dès que le fichier dépasse la limite. Le serveur
enregistre chaque fichier dans un dossier temporaire. Il supprime ce dossier à la fin de la requête, ou pour
`/load` à la fin de la tâche.

Un nœud garde le chemin du fichier d'où il a été lu, comme provenance
`source`. Pour un fichier envoyé, c'est le chemin de la copie temporaire du
serveur, comme `/tmp/ddigraph-api-1q3r9x2d/upload.xml`, et non le nom de
votre fichier. `/load` l'écrit sur chaque relation `IN_DATASET` et sur le
nœud Dataset, et `/export` dans la provenance de chaque nœud. Il change à
chaque envoi : il ne dit donc pas d'où vient le fichier.

Sans `dataset_id`, le jeu de données prend le nom du fichier envoyé,
comme avec `ddigraph load` et `ddigraph.load()` : le nom sans son
extension, avec des traits de soulignement à la place des espaces.
`Labour Force.xml` devient `Labour_Force`. Cela vaut pour toutes les
variantes. Un fichier RDF se charge dans le jeu de données qu'il contient.
Le serveur ne va rien chercher pour lui : un fichier JSON-LD qui nomme un
contexte par une URL ou un nom de fichier, ou un fichier RDF/XML avec un
`DOCTYPE`, est refusé.

## Points d'accès

| Point d'accès | Jeton | Rôle |
| --- | --- | --- |
| `GET /health` | non | Donne la version et indique si Neo4j répond |
| `POST /detect` | s'il est défini | Nomme le format DDI du fichier |
| `POST /preview` | s'il est défini | Résume le graphe que produit le fichier |
| `POST /validate` | s'il est défini | Vérifie le fichier contre son XSD officiel |
| `POST /export` | s'il est défini | Renvoie le graphe en RDF ou en JSON |
| `POST /load` | oui | Lance une tâche qui charge le fichier dans Neo4j |
| `POST /bootstrap` | oui | Lance une tâche qui crée la contrainte de clé et les index Neo4j |
| `GET /jobs/{job_id}` | oui | Indique où en est une tâche |

« S'il est défini » signifie que le point d'accès demande le jeton dès
que `DDIGRAPH_API_TOKEN` est défini, sauf si `DDIGRAPH_API_PUBLIC_READS`
vaut `true`.

Les exemples ci-dessous utilisent le fichier `survey.xml` des autres
pages. Quand un jeton est défini, ajoutez aussi
`-H "Authorization: Bearer $DDIGRAPH_API_TOKEN"` aux exemples de lecture.

### GET /health

```bash
curl http://127.0.0.1:8000/health
```

```json
{"status": "ok", "version": "0.6.0", "neo4j": "ok"}
```

Il répond toujours 200. `neo4j` vaut `"unreachable"` quand Neo4j ne
répond pas dans les 3 secondes, refuse la connexion ou rejette les
identifiants.

### POST /detect

```bash
curl -F file=@survey.xml http://127.0.0.1:8000/detect
```

```json
{"format": "lifecycle"}
```

`format` vaut `codebook`, `lifecycle` ou `cdi`. Comme avec
`ddigraph detect`, une racine XML inconnue reçoit 400, avec un `detail`
qui nomme la racine.

### POST /preview

| Paramètre | Défaut | Sens |
| --- | --- | --- |
| `format` | `text` | `text`, `mermaid` ou `html` |
| `limit` | `0` | Nœuds d'exemple à montrer par type |
| `flavor` | détectée | `codebook`, `lifecycle` ou `cdi` |
| `dataset_id` | nom du fichier | Le jeu de données dans lequel lire le graphe, pour toutes les variantes |

```bash
curl -F file=@survey.xml 'http://127.0.0.1:8000/preview?format=text'
```

```text
Preview: /tmp/ddigraph-api-umjyys_m/upload.xml
Nodes: 7   Relationships: 6

Node types
  Category           1
  CodeList           1
  Dataset            1
  Instrument         1
  QuestionConstruct  1
  QuestionItem       1
  Sequence           1

Relationships
  (CodeList)-[:HAS_CATEGORY]->(Category)  1
  (Dataset)-[:HAS_ENTRY_POINT]->(Instrument)  1
...
```

La première ligne nomme la copie temporaire du serveur, pas votre
fichier. Le texte et Mermaid arrivent en `text/plain`, le HTML en
`text/html`.

### POST /validate

| Paramètre | Défaut | Sens |
| --- | --- | --- |
| `flavor` | détectée | `codebook`, `lifecycle` ou `cdi` |
| `max_issues` | `20` | Nombre maximal de problèmes signalés ; `0` les signale tous |

```bash
curl -F file=@survey.xml 'http://127.0.0.1:8000/validate?max_issues=1'
```

```json
{
  "valid": false,
  "flavor": "lifecycle",
  "version": "3_3",
  "schema": "instance_3_3.xsd",
  "issues": [
    {
      "line": 8,
      "column": 0,
      "message": "Element '{ddi:datacollection:3_3}Instrument', attribute 'id': The attribute 'id' is not allowed."
    }
  ]
}
```

Un fichier non valide reçoit aussi 200 : lisez `valid`. C'est la
vérification XSD seule. Pour SHACL, utilisez
[`ddigraph validate`](../reference/cli.md#verifier-le-graphe-avec-shacl).

### POST /export

| Paramètre | Défaut | Sens |
| --- | --- | --- |
| `format` | `turtle` | `turtle`, `ntriples`, `jsonld`, `rdfxml` ou `json` |
| `flavor` | détectée | `codebook`, `lifecycle` ou `cdi` |
| `dataset_id` | nom du fichier | Le jeu de données dans lequel lire le graphe, pour toutes les variantes |

```bash
curl -F file=@survey.xml 'http://127.0.0.1:8000/export?format=turtle' -o survey.ttl
```

Le corps de la réponse est le fichier exporté :

```text
@prefix dcat: <http://www.w3.org/ns/dcat#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/> .
...
<urn:ddi:test.org:inst1:1.0> a disco:Instrument,
        ddigraph:Instrument ;
    rdfs:label "Test Instrument" ;
    dcterms:identifier "urn:ddi:test.org:inst1:1.0" ;
    dcterms:isPartOf <urn:ddigraph:scoped:survey:%3Adataset> ;
    dcterms:publisher "test.org" ;
    owl:versionInfo "1.0" ;
    ddigraph:ddiId "inst1" ;
    ddigraph:hasConstruct <urn:ddi:test.org:seq1:1.0> ;
    ddigraph:key "b9b08bc64ac37197ea2b4ca9db3b6b96" ;
    ddigraph:name "TestInstrument" .
```

Chaque sujet est l'identité du nœud. L'export contient aussi le nœud
Dataset, une `ddigraph:Membership` pour chaque nœud, et un `rdf:Statement`
pour chaque relation, avec son `ordinal` et sa `resolution`. Voir le
[backend RDF](../backends/rdf.md).

Les types de média sont `text/turtle`, `application/n-triples`,
`application/ld+json`, `application/rdf+xml` et `application/json`. Les
formats RDF demandent l'extra `rdf` sur le serveur. `format=csv`,
`format=arrow` et `format=neo4j-import` reçoivent 400, car chacun écrit un
dossier de fichiers : utilisez `ddigraph export` pour eux.

### POST /load

| Paramètre | Défaut | Sens |
| --- | --- | --- |
| `dataset_id` | nom du fichier | Le jeu de données sous lequel charger ce fichier |
| `replace` | `false` | Purger d'abord le jeu de données `dataset_id` |
| `dry_run` | `false` | Analyser et compter, sans rien écrire |
| `resolve` | `exact` | Comment une référence versionnée trouve sa cible : `exact`, `latest-declared` ou `fail` |

```bash
curl -H "Authorization: Bearer $DDIGRAPH_API_TOKEN" \
  -F file=@survey.xml 'http://127.0.0.1:8000/load?replace=true'
```

```json
{"job_id": "8caeca126f2a434183c618a99cd65639", "status": "queued"}
```

Quand la tâche réussit, son `result` décrit ce qu'a fait le chargement,
comme le montre [`GET /jobs/{job_id}`](#get-jobsjob_id).

`replace=true` suit les mêmes règles que `--replace`, pour tous les
formats : il ne purge que le jeu de données `dataset_id`, comme l'explique
[Remplacer un fichier](fragments.md#remplacer-un-fichier). Le serveur ne
lit pas `DDIGRAPH_REPLACE` : passez `replace=true`. Si le serveur tourne
avec `DDIGRAPH_DRY_RUN=true`, chaque chargement est un dry-run. Avec
`DDIGRAPH_STRICT_PARSING=true`, un fichier qui a des conflits de clés
échoue avant toute écriture. `resolve=fail` fait de même pour un fichier
dont une référence ne peut pas être résolue. Voir
[Identité des nœuds](identity.md).

### POST /bootstrap

| Paramètre | Défaut | Sens |
| --- | --- | --- |
| `drop_legacy` | `false` | Supprimer d'abord chaque contrainte et index non nommé `ddigraph_*` (le schéma 0.5, et les vôtres) |
| `dry_run` | `false` | Ne rien exécuter, et renvoyer les instructions qui seraient exécutées |

```bash
curl -X POST -H "Authorization: Bearer $DDIGRAPH_API_TOKEN" \
  'http://127.0.0.1:8000/bootstrap?drop_legacy=true&dry_run=true'
```

```json
{"job_id": "745000fd3b06484fbcdf49ac89f616d7", "status": "queued"}
```

Quand la tâche réussit, son `result` vaut `{drop_legacy, dry_run, statements}`,
avec les instructions dans l'ordre où elles ont été, ou seraient,
exécutées :

```json
{
  "drop_legacy": true,
  "dry_run": true,
  "statements": [
    "CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS\nFOR (n:DDINode) REQUIRE n.key IS UNIQUE",
    "CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS\nFOR (n:DDINode) ON (n.urn)",
    "..."
  ]
}
```

Comme `ddigraph bootstrap`, elle applique `DDIGRAPH_TRANSACTION_TIMEOUT` à
chaque instruction de schéma. Lisez [Passer à la 0.6](../project/upgrading.md)
avant d'employer `drop_legacy=true`.

### GET /jobs/{job_id}

```bash
curl -H "Authorization: Bearer $DDIGRAPH_API_TOKEN" \
  http://127.0.0.1:8000/jobs/8caeca126f2a434183c618a99cd65639
```

```json
{
  "job_id": "8caeca126f2a434183c618a99cd65639",
  "kind": "load",
  "status": "succeeded",
  "created_at": "2026-11-04T01:34:38.350223+00:00",
  "started_at": "2026-11-04T01:34:38.350647+00:00",
  "finished_at": "2026-11-04T01:34:38.611943+00:00",
  "result": {
    "flavor": "lifecycle",
    "target": "bolt://localhost:7687",
    "dataset_id": "survey",
    "nodes_written": 7,
    "relationships_written": 6,
    "stubs": 0,
    "references": 5,
    "resolved": 5,
    "unresolved": {},
    "conflicts": [],
    "duration_s": 0.26024599199990917,
    "dry_run": false
  },
  "error": null
}
```

Le `result` a les champs de `LoadResult`, tels que les affiche
`ddigraph load --json`.

`kind` vaut `load` ou `bootstrap`. Les heures sont en UTC. `started_at` et
`finished_at` valent `null` tant que la tâche n'a pas commencé ou fini.

Une tâche échouée a `"result": null` et un `error`. Pour une entrée
incorrecte, comme un XML qui ne s'analyse pas ou une référence que
`resolve=fail` ne peut pas résoudre, `error` est le même message que
porterait un 400 :

```json
{
  "job_id": "ca1297b0be494121867823a524294e72",
  "kind": "load",
  "status": "failed",
  "created_at": "2026-11-04T01:34:38.973729+00:00",
  "started_at": "2026-11-04T01:34:38.974073+00:00",
  "finished_at": "2026-11-04T01:34:38.978911+00:00",
  "result": null,
  "error": "/tmp/ddigraph-api-evtavqge/upload.xml:140: <Code_denotes_Category> refers to urn:ddi:example.org:cat-unemployed:2.0, which is not in the file (version_not_in_file)"
}
```

Pour tout le reste, comme une panne de Neo4j pendant un chargement,
`error` indique seulement que le journal du serveur donne les détails.
Ainsi, la réponse ne montre aucun détail interne. Un identifiant de tâche
inconnu, ou que le serveur a oublié, reçoit 404.

## Codes de statut

Une erreur arrive en JSON, avec un champ `detail`.

| Code | Quand |
| --- | --- |
| 200 | La requête a réussi. `/validate` répond aussi 200 pour un fichier non valide |
| 202 | `/load` ou `/bootstrap` a mis une tâche en file d'attente |
| 400 | Entrée incorrecte : XML qui ne s'analyse pas, format inconnu, format qui écrit un dossier (`csv`, `arrow`, `neo4j-import`), ou extra absent sur le serveur |
| 401 | Le jeton est demandé, et la requête n'en a envoyé aucun, ou un faux |
| 403 | `/load`, `/bootstrap` ou `/jobs` alors que `DDIGRAPH_API_TOKEN` n'est pas défini |
| 404 | `/jobs/{job_id}` pour une tâche que le serveur ne connaît pas |
| 413 | Le fichier dépasse `DDIGRAPH_API_MAX_UPLOAD_MB` |
| 422 | Le champ `file` manque, ou un paramètre n'a pas le bon type |
| 429 | Le client a dépassé `DDIGRAPH_API_RATE_LIMIT` ; voir `Retry-After` |
| 500 | Tout le reste |
| 503 | `/load` ou `/bootstrap` alors que 10 tâches attendent ou tournent ; voir `Retry-After` |

Une tâche échouée répond quand même 200 sur `/jobs/{job_id}` : lisez son
`status`.

## Paramètres

`serve` lit ces paramètres dans l'environnement ou dans un fichier `.env`.
La page [Configuration](../reference/configuration.md#api-http) les liste
avec leurs types.

| Variable | Défaut | Sens |
| --- | --- | --- |
| `DDIGRAPH_API_TOKEN` | aucun | Le jeton Bearer. Non défini, il désactive `/load`, `/bootstrap` et `/jobs` |
| `DDIGRAPH_API_PUBLIC_READS` | `false` | Laisser les points d'accès de lecture répondre sans le jeton |
| `DDIGRAPH_API_RATE_LIMIT` | `60` | Requêtes par minute et par client ; `0` désactive la limite |
| `DDIGRAPH_API_MAX_UPLOAD_MB` | `100` | Plus gros fichier accepté, en mégaoctets |
| `DDIGRAPH_XML_HUGE_TREE` | `false` | Relever les limites de l'analyseur XML pour `/load`, `/detect`, `/validate`, `/preview` et `/export` |

Laissez `DDIGRAPH_XML_HUGE_TREE` désactivé sur un serveur qui reçoit des
fichiers d'autres personnes. [Fichiers XML volumineux](../reference/configuration.md#fichiers-xml-volumineux)
explique pourquoi.

## Depuis Python

`ddigraph.server.create_app(settings)` renvoie l'application FastAPI,
pour votre propre uvicorn ou pour des tests. Sans argument, elle lit
`Settings()`. L'exécuteur des tâches démarre et s'arrête avec le cycle de
vie (lifespan) de l'application. uvicorn s'en charge pour vous. Avec
`fastapi.testclient`, utilisez le client dans un bloc `with`, sinon
`/load` et `/bootstrap` ne peuvent pas lancer de tâches.

Le client de test a besoin du paquet `httpx2`, que l'extra `api`
n'installe pas. Sans lui, l'import de `fastapi.testclient` échoue avec
`RuntimeError: The starlette.testclient module requires the httpx2 package to be installed.`
(Starlette accepte encore l'ancien `httpx`, avec un avertissement.)
Installez les deux :

```bash
pip install "ddigraph[api]" httpx2
```
