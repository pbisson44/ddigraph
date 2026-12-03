---
description: >-
  Module 23 du cours ddigraph : servir des fichiers DDI en HTTP avec ddigraph serve,
  et servir les graphes du dépôt sous forme de tables Arrow avec Arrow Flight.
---

# Module 23 : Servir le graphe : HTTP et Arrow Flight

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Démarrer l'API HTTP avec `ddigraph serve`, et envoyer un fichier à `/detect`, `/preview`, `/validate` et `/export`.
    - **O2.** Activer `/load` et `/jobs` avec `DDIGRAPH_API_TOKEN`, mettre un chargement en file d'attente, et suivre sa tâche jusqu'au bout.
    - **O3.** Régler les limites de requêtes et de taille d'envoi, et expliquer les réponses 401, 403, 413 et 429.
    - **O4.** Exporter un graphe en fichiers Arrow avec `ddigraph export --format arrow`, et les lire avec pyarrow.
    - **O5.** Servir le dépôt avec `ddigraph serve --flight`, et lire les nœuds et les relations d'un jeu de données avec un client `pyarrow.flight`.

**Prérequis :** [Module 11](module-11-history-and-diffs.md)

**Durée :** 50 min en autonomie / 65 min avec instructeur.

**Besoins :** Aucun serveur à installer : les deux serveurs tournent sur votre machine. Installez les extras `api` et `arrow`. Les exemples utilisent `curl`.

**Nouveau dans ce module :** `ddigraph serve`, `/health`, `/detect`, `/preview`, `/validate`, `/export`, `/load`, `/jobs/{job_id}`, `DDIGRAPH_API_TOKEN`, `DDIGRAPH_API_PUBLIC_READS`, `DDIGRAPH_API_RATE_LIMIT`, `DDIGRAPH_API_MAX_UPLOAD_MB`, `ddigraph export --format arrow`, `ddigraph serve --flight`, `ddigraph.flight.server`, `ddigraph.flight.ticket`, `pyarrow.flight`

---

## 1. Deux façons de servir le graphe

Jusqu'ici, vous lanciez ddigraph vous-même, en Python ou en ligne de
commande. Souvent, quelqu'un d'autre en a besoin : un formulaire web, un
programme écrit dans un autre langage, ou une collègue sans Python.
ddigraph leur offre deux serveurs :

- **L'API HTTP** reçoit un fichier DDI et répond à son sujet. Elle en
  détecte la saveur, prévisualise le graphe, vérifie le XSD et exporte du
  RDF ou du JSON. Avec un jeton, elle charge aussi le fichier dans Neo4j.
  Tout ce qui sait envoyer une requête web peut s'en servir.
- **Arrow Flight** sert les graphes que vous gardez dans le dépôt
  (module 11) sous forme de tables **Arrow**. Arrow est un format en
  colonnes que pandas, Polars, DuckDB, R et bien d'autres outils lisent
  sans conversion. Flight envoie ces tables sur le réseau, et vite.

L'API HTTP travaille sur les fichiers que vous lui envoyez. Flight
travaille sur le dépôt qu'il lit. Ils font des tâches différentes, et
vous pouvez lancer les deux.

Installez les deux extras. `api` ajoute FastAPI, uvicorn et
python-multipart. `arrow` ajoute pyarrow :

```bash
pip install "ddigraph[api,arrow]"
```

## 2. Démarrer l'API HTTP

Cette commande démarre le serveur. Il tourne jusqu'à ce que vous
l'arrêtiez avec Ctrl-C :

```bash
ddigraph serve
```

Il écoute sur `127.0.0.1:8000` : seuls les programmes de votre machine
peuvent l'atteindre. `--host` et `--port` changent cela. Pendant qu'il
tourne, `http://127.0.0.1:8000/docs` liste chaque point d'accès et permet
de l'essayer dans un navigateur. Un **point d'accès** (*endpoint*) est une
adresse à laquelle le serveur répond, comme `/health`.

Les scripts de ce module n'utilisent pas le port 8000. Chacun démarre son
propre serveur sur un port libre, attend qu'il réponde, s'en sert, puis
l'arrête à la fin. Ils tournent donc seuls, sans jamais gêner un serveur
que vous auriez laissé en marche. Les premières lignes de chaque script
s'en chargent :

<!-- runnable -->

```bash
# Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --port "$PORT" > server.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
URL="http://127.0.0.1:$PORT"
# Attendre que /health réponde, 10 secondes au plus
for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done

curl -s "$URL/health"
echo
```

Résultat attendu :

<!-- output -->

```text
{"status":"ok","version":"0.6.0","neo4j":"..."}
```

`/health` répond toujours, sans jeton. `neo4j` vaut `"ok"` quand le Neo4j
du module 7 répond en moins de 3 secondes, et `"unreachable"` sinon. Les
autres points d'accès de cette section n'ouvrent jamais la base : ils
marchent dans les deux cas. `server.log` garde ce qu'a affiché le serveur.

## 3. Envoyer un fichier

Tous les points d'accès sauf `/health` et `/jobs` prennent un fichier,
envoyé dans le champ de formulaire `file`. Avec curl, `-F file=@CHEMIN`
l'envoie. Les options vont dans la chaîne de requête, après `?`, comme
dans `/validate?max_issues=1` :

<!-- runnable -->

```bash
# Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --port "$PORT" > server.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
URL="http://127.0.0.1:$PORT"
# Attendre que /health réponde, 10 secondes au plus
for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done

curl -s -F file=@tests/fixtures/lfs_codebook.xml "$URL/detect"
echo
curl -s -F file=@tests/fixtures/lfs_cdi.xml "$URL/validate"
echo
# Un brouillon du questionnaire : ses textes de questions disent en_CA, là où XML veut en-CA
sed 's/<d:Text xml:lang="en">/<d:Text xml:lang="en_CA">/' tests/fixtures/lfs_lifecycle.xml > draft.xml
curl -s -F file=@draft.xml "$URL/validate?max_issues=1"
echo
curl -s -F file=@tests/fixtures/lfs_lifecycle.xml \
  "$URL/export?format=json&dataset_id=m23-survey" -o survey.json
python -c 'import json; print(json.load(open("survey.json"))["summary"]["nodes_by_label"])'
curl -s -X POST "$URL/load"
echo
```

Résultat attendu :

<!-- output -->

```text
{"format":"codebook"}
{"valid":true,"flavor":"cdi","version":null,"schema":"ddi-cdi.xsd","issues":[]}
{"valid":false,"flavor":"lifecycle","version":"3_3","schema":"instance_3_3.xsd","issues":[{"line":108,"column":0,"message":"Element '{ddi:datacollection:3_3}Text', attribute '{http://www.w3.org/XML/1998/namespace}lang': 'en_CA' is not a valid value of the atomic type 'xs:language'."}]}
{'Category': 23, 'Code': 23, 'CodeList': 6, 'Concept': 5, 'Dataset': 1, 'IfThenElse': 1, 'Instrument': 1, 'QuestionConstruct': 8, 'QuestionItem': 8, 'Sequence': 2, 'Universe': 2, 'Variable': 7}
{"detail":"Set DDIGRAPH_API_TOKEN to enable /load, /bootstrap and /jobs"}
```

Chaque réponse est du JSON, comme le diraient `ddigraph detect`,
`validate` et `export` :

- **`/detect`** nomme la saveur.
- **`/validate`** vérifie le fichier par rapport à son XSD officiel. Le
  fichier DDI-CDI de l'enquête est valide. Le brouillon est une copie de
  son questionnaire avec une erreur, faite dans chacune de ses 8
  questions : la langue du texte de question est `en_CA`, la forme
  qu'utilisent les paramètres régionaux d'un ordinateur, là où XML veut
  `en-CA`. `max_issues=1` ne garde que le premier problème. Un fichier
  invalide reçoit quand même le statut 200 : lisez `valid`, pas le
  statut. C'est le contrôle XSD seul, pas SHACL.
- **`/export`** renvoie le fichier exporté : du Turtle par défaut, ou
  `jsonld`, `ntriples`, `rdfxml` ou `json`. `-o` l'enregistre. Le résumé
  JSON compte les nœuds de l'enquête par étiquette : 8 questions, 6 listes
  de codes avec leurs 23 codes et catégories, 7 variables, etc. Les formats
  qui écrivent un dossier, `csv`, `arrow` et `neo4j-import`, reçoivent
  400 : utilisez `ddigraph export` pour eux.
- **`/load`** est désactivé, avec 403, tant qu'aucun jeton n'est défini.
  La section 4 l'active.

`/preview` résume le graphe que donne le fichier. `format=mermaid` rend un
diagramme Mermaid, qu'une page web sait dessiner :

<!-- runnable -->

```bash
# Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --port "$PORT" > server.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
URL="http://127.0.0.1:$PORT"
# Attendre que /health réponde, 10 secondes au plus
for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done

curl -s -F file=@tests/fixtures/lfs_lifecycle.xml "$URL/preview?format=mermaid&dataset_id=m23-survey"
```

La page dessine ce que le serveur a renvoyé :

<!-- output -->

```mermaid
graph LR
    Category["Category<br/>23"]
    Code["Code<br/>23"]
    QuestionConstruct["QuestionConstruct<br/>8"]
    QuestionItem["QuestionItem<br/>8"]
    Variable["Variable<br/>7"]
    CodeList["CodeList<br/>6"]
    Concept["Concept<br/>5"]
    Sequence["Sequence<br/>2"]
    Universe["Universe<br/>2"]
    Dataset["Dataset<br/>1"]
    IfThenElse["IfThenElse<br/>1"]
    Instrument["Instrument<br/>1"]
    Code -->|HAS_CATEGORY 23| Category
    CodeList -->|CONTAINS 23| Code
    Variable -->|REFERENCES_QUESTION 9| QuestionItem
    QuestionConstruct -->|REFERENCES_QUESTION 8| QuestionItem
    QuestionItem -->|USES_CONCEPT 8| Concept
    Sequence -->|HAS_CONSTRUCT 7| QuestionConstruct
    Variable -->|IN_UNIVERSE 7| Universe
    Variable -->|USES_CONCEPT 7| Concept
    QuestionItem -->|USES_CODELIST 6| CodeList
    Variable -->|USES_CODELIST 5| CodeList
    Dataset -->|HAS_ENTRY_POINT 1| Instrument
    IfThenElse -->|ELSE 1| Sequence
    IfThenElse -->|THEN 1| QuestionConstruct
    Instrument -->|HAS_CONSTRUCT 1| Sequence
    Sequence -->|HAS_CONSTRUCT 1| IfThenElse
```

Le diagramme est le questionnaire de l'enquête sous forme de graphe.
L'instrument lance une séquence de constructions de questions, et un
`IfThenElse` envoie les personnes qui ont travaillé la semaine dernière
vers HOURS, et les autres vers les questions de recherche d'emploi.
Chaque question utilise un concept et, pour la plupart, une liste de
codes.

Le serveur range chaque envoi dans un dossier temporaire, qu'il supprime
à la fin de la requête. La `source` d'un nœud est donc le chemin de cette
copie temporaire, comme `/tmp/ddigraph-api-.../upload.xml`, et non le nom
de votre fichier. La page [API HTTP](../user-guide/http-api.md) liste
tous les paramètres de chaque point d'accès.

## 4. Activer l'écriture : le jeton, `/load` et `/jobs`

`/load` écrit dans Neo4j : le serveur exige donc un **jeton**, une chaîne
secrète qu'un client envoie pour prouver qu'il a le droit d'écrire. Vous
le choisissez, et le placez dans `DDIGRAPH_API_TOKEN` avant de démarrer
le serveur. Un client l'envoie dans un en-tête `Authorization: Bearer`.

Dès qu'un jeton est défini, tous les points d'accès sauf `/health`
l'exigent, lectures comprises. Un jeton absent ou faux reçoit 401. Le
serveur vérifie le jeton avant de lire l'envoi : un fichier refusé
n'atteint jamais son disque.

Un chargement peut durer plusieurs minutes : `/load` n'attend donc pas. Il
répond 202 tout de suite, avec l'identifiant d'une **tâche** (*job*). Un
seul travailleur exécute les tâches dans leur ordre d'arrivée.
`GET /jobs/{job_id}` dit où en est une tâche : `queued`, `running`,
`succeeded` ou `failed`. Vous redemandez jusqu'à ce qu'elle soit finie :
c'est ce qu'on appelle **interroger** (*polling*).

Le script ci-dessous utilise `dry_run=true`, qui lit et compte le fichier
sans rien écrire : il n'a donc pas besoin de Neo4j. Sans cette option, la
tâche charge le fichier dans le Neo4j que nomme `DDIGRAPH_NEO4J_URI`,
comme le fait `ddigraph load` :

<!-- runnable -->

```bash
export DDIGRAPH_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --port "$PORT" > server.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
URL="http://127.0.0.1:$PORT"
# Attendre que /health réponde, 10 secondes au plus
for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done
AUTH="Authorization: Bearer $DDIGRAPH_API_TOKEN"

curl -s -F file=@tests/fixtures/lfs_lifecycle.xml "$URL/detect"
echo
curl -s -H "$AUTH" -F file=@tests/fixtures/lfs_lifecycle.xml "$URL/detect"
echo
curl -s -H "$AUTH" -F file=@tests/fixtures/lfs_lifecycle.xml \
  "$URL/load?dataset_id=m23-survey&dry_run=true" -o job.json
cat job.json
echo
JOB=$(python -c 'import json; print(json.load(open("job.json"))["job_id"])')
# Interroger la tâche jusqu'à sa fin, 10 secondes au plus
for _ in $(seq 50); do
  curl -s -H "$AUTH" "$URL/jobs/$JOB" -o status.json
  grep -qE '"status":"(succeeded|failed)"' status.json && break
  sleep 0.2
done
python -m json.tool status.json
```

Résultat attendu :

<!-- output -->

```text
{"detail":"Missing or wrong bearer token"}
{"format":"lifecycle"}
{"job_id":"...","status":"queued"}
{
    "job_id": "...",
    "kind": "load",
    "status": "succeeded",
    "created_at": "...",
    "started_at": "...",
    "finished_at": "...",
    "result": {
        "flavor": "lifecycle",
        "target": "...",
        "dataset_id": "m23-survey",
        "nodes_written": 87,
        "relationships_written": 108,
        "stubs": 0,
        "references": 85,
        "resolved": 85,
        "unresolved": {},
        "conflicts": [],
        "duration_s": ...,
        "dry_run": true,
        "nodes_removed": 0,
        "relationships_removed": 0,
        "generation": null,
        "delta_from": null
    },
    "error": null
}
```

Le `result` contient ce qu'affiche `ddigraph load --json` : les 87 nœuds
et 108 relations de l'enquête, et ses 85 références, toutes résolues. Une
tâche échouée a `"result": null` et une `error` qui dit pourquoi. Le
serveur garde les 100 dernières tâches finies, jusqu'à son redémarrage.

Deux autres réglages changent qui doit fournir le jeton :

- **`DDIGRAPH_API_PUBLIC_READS=true`** laisse `/detect`, `/preview`,
  `/validate` et `/export` répondre sans lui. `/load` et `/jobs`
  l'exigent toujours.
- **Un `DDIGRAPH_API_TOKEN` vide** compte comme pas de jeton : l'écriture
  reste désactivée.

Le serveur parle HTTP en clair. Toute personne sur le trajet réseau peut
lire un jeton qui lui est envoyé. Avant d'ouvrir le serveur à un réseau,
placez-le derrière un mandataire (*proxy*) qui ajoute TLS, le chiffrement
de `https://`.

## 5. Les limites : requêtes et taille des envois

Un serveur ouvert à d'autres a besoin de limites. ddigraph en a deux, que
l'on règle comme le jeton, avant de démarrer le serveur :

- **`DDIGRAPH_API_RATE_LIMIT`** est le nombre de requêtes qu'un client
  peut envoyer par minute (60 par défaut). Un client resté silencieux peut
  les envoyer toutes d'un coup. Ensuite, il en obtient une de plus toutes
  les `60 / limite` secondes. Une requête au-delà reçoit 429, et un
  en-tête `Retry-After` avec le nombre de secondes à attendre. `/health`
  ne compte pas. `0` supprime la limite.
- **`DDIGRAPH_API_MAX_UPLOAD_MB`** est la taille maximale d'un fichier, en
  mégaoctets (100 par défaut). Un fichier plus gros reçoit 413.

Le script ci-dessous fixe une limite de 3 requêtes par minute et de 1 Mo,
puis envoie un fichier de 2 Mo et trois petits :

<!-- runnable -->

```bash
export DDIGRAPH_API_RATE_LIMIT=3 DDIGRAPH_API_MAX_UPLOAD_MB=1
# Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --port "$PORT" > server.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
URL="http://127.0.0.1:$PORT"
# Attendre que /health réponde, 10 secondes au plus
for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done

python -c 'open("big.xml", "w").write("<a>" + "x" * 2_000_000 + "</a>")'
curl -s -w ' %{http_code}\n' -F file=@big.xml "$URL/detect"
for _ in 1 2 3; do
  curl -s -w ' %{http_code}\n' -F file=@tests/fixtures/lfs_lifecycle.xml "$URL/detect"
done
```

Résultat attendu :

<!-- output -->

```text
{"detail":"Upload is larger than 1 MB. Raise DDIGRAPH_API_MAX_UPLOAD_MB to accept it."} 413
{"format":"lifecycle"} 200
{"format":"lifecycle"} 200
{"detail":"Rate limit reached (3 requests a minute per client). Try again in ... s."} 429
```

`-w ' %{http_code}\n'` fait afficher par curl le code de statut après le
corps de la réponse. Le gros fichier compte aussi comme une requête : la
quatrième requête est donc celle qui dépasse la limite.

Les deux limites sont vérifiées sur les en-têtes de la requête, avant que
le serveur ne lise le corps. curl indique la taille de ce qu'il envoie :
le 413 arrive donc tout de suite, et les 2 Mo n'atteignent jamais le
disque du serveur.

Le serveur distingue les clients par leur adresse IP, et il ignore
l'en-tête `X-Forwarded-For`, que n'importe quel client peut écrire.
Derrière un mandataire, toutes les requêtes viennent alors de celui-ci :
tous les clients partagent une seule limite. La page
[API HTTP](../user-guide/http-api.md#limite-de-debit) montre comment lancer
uvicorn pour qu'il fasse confiance à votre mandataire.

## 6. Les fichiers Arrow

Les deux sections suivantes passent des fichiers qu'on envoie aux graphes
qu'on reçoit, sous forme de tables Arrow. Arrow garde le type de chaque
colonne : un nombre reste un nombre et une liste reste une liste, là où
le CSV change tout en texte.

`ddigraph export --format arrow` écrit un dossier de deux fichiers Arrow.
`nodes.arrow` a une ligne par nœud, et `relationships.arrow` une ligne par
relation. Les colonnes sont celles de l'export CSV : `key`, `node_label`,
`identity`, `source`, `flavor`, `line` et `unresolved`, puis une colonne
par propriété. Une relation désigne ses extrémités par leur clé, dans
`start` et `end`. pyarrow lit chaque fichier dans une **table** :

<!-- runnable -->

```bash
ddigraph export tests/fixtures/lfs_codebook.xml --format arrow -o m23-arrow \
  --dataset-id m23-codebook
python - <<'PY'
import pyarrow.ipc

nodes = pyarrow.ipc.open_file("m23-arrow/nodes.arrow").read_all()
relationships = pyarrow.ipc.open_file("m23-arrow/relationships.arrow").read_all()
print(nodes.num_rows, "nodes,", relationships.num_rows, "relationships")
print(nodes.column_names[:7])
print(relationships.column_names)

# Joindre à chaque extrémité l'étiquette de son nœud, puis compter les formes
labels = nodes.select(["key", "node_label"])
shapes = (
    relationships.join(labels.rename_columns(["start", "start_label"]), "start")
    .join(labels.rename_columns(["end", "end_label"]), "end")
    .group_by(["start_label", "type", "end_label"])
    .aggregate([("type", "count")])
    .sort_by([("type_count", "descending"), ("type", "ascending"), ("start_label", "ascending")])
)
for row in shapes.slice(0, 4).to_pylist():
    print(f"({row['start_label']})-[{row['type']}]->({row['end_label']}) {row['type_count']}")
PY
```

Résultat attendu :

<!-- output -->

```text
Wrote m23-arrow
Format: arrow
Nodes: 80  Relationships: 48
80 nodes, 48 relationships
['key', 'node_label', 'identity', 'source', 'flavor', 'line', 'unresolved']
['start', 'type', 'end', 'ordinal', 'resolution']
(Variable)-[USES_CATEGORY]->(Category) 21
(Variable)-[IN_FILE]->(DataFile) 7
(Variable)-[USES_CONCEPT]->(Concept) 7
(Variable)-[ASKED_AS]->(Question) 5
```

`join` apparie les lignes de deux tables sur une colonne, ici le `start`
ou le `end` d'une relation et la `key` d'un nœud. `group_by` et
`aggregate` comptent les lignes de chaque forme. Les quatre formes les
plus fréquentes décrivent le codebook de l'enquête : ses 7 variables
utilisent 21 catégories en tout, chacune se trouve dans le fichier de
données et a un concept, et 5 d'entre elles ont été posées sous forme de
question. La méthode `to_pandas()` d'une table donne un DataFrame, et
Polars comme DuckDB lisent la table telle quelle.

## 7. Arrow Flight sur le dépôt

Un fichier est une copie faite une fois. **Arrow Flight** sert le dépôt
en direct : un client demande un jeu de données, et reçoit ses nœuds et
ses relations en lots d'enregistrements Arrow. Un **lot
d'enregistrements** (*record batch*) est une tranche de table : un gros
jeu de données arrive donc morceau par morceau. Le serveur ne fait que
lire le dépôt. Il n'y écrit jamais.

Ajoutez des fichiers à un dépôt et démarrez le serveur avec ces
commandes. Il écoute sur `grpc://127.0.0.1:8815` jusqu'à ce que vous
l'arrêtiez :

```bash
ddigraph store add survey.xml
ddigraph serve --flight
```

Le serveur offre un **vol** (*flight*) par jeu de données. L'`app_metadata`
d'un vol dit quelle génération est HEAD, et combien de nœuds et de
relations elle contient. Un vol a deux **points d'accès**, l'un pour les
nœuds et l'autre pour les relations, et chacun porte un **ticket** : un
court texte JSON qui dit quoi lire. `do_get` prend un ticket et diffuse
la partie demandée.

Le script ci-dessous remplit un dépôt avec deux jeux de données, lance
`ddigraph serve --flight` sur un port libre, et le lit avec un client
`pyarrow.flight` :

<!-- runnable -->

```bash
ddigraph store add tests/fixtures/lfs_lifecycle.xml --dataset-id m23-survey --store m23-store
ddigraph store add tests/fixtures/lfs_codebook.xml --dataset-id m23-codebook --store m23-store
# Démarrer le serveur Flight sur un port libre, et l'arrêter à la fin du script
PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
ddigraph serve --flight --store m23-store --port "$PORT" > flight.log 2>&1 &
SERVER=$!
trap 'kill "$SERVER"' EXIT
# Attendre qu'il annonce servir, 10 secondes au plus
for _ in $(seq 50); do grep -q Serving flight.log && break; sleep 0.2; done

python - "$PORT" <<'PY'
import json
import sys

import pyarrow.flight as flight

client = flight.connect(f"grpc://127.0.0.1:{sys.argv[1]}")
for info in client.list_flights():
    print(json.loads(info.app_metadata))
    nodes = client.do_get(info.endpoints[0].ticket).read_all()
    relationships = client.do_get(info.endpoints[1].ticket).read_all()
    print("  read", nodes.num_rows, "nodes and", relationships.num_rows, "relationships")
PY
```

Résultat attendu :

<!-- output -->

```text
Generation 1 of dataset 'm23-survey': 87 nodes, 108 relationships
Generation 1 of dataset 'm23-codebook': 80 nodes, 48 relationships
{'dataset': 'm23-codebook', 'generation': 1, 'nodes': 80, 'relationships': 48}
  read 80 nodes and 48 relationships
{'dataset': 'm23-survey', 'generation': 1, 'nodes': 87, 'relationships': 108}
  read 87 nodes and 108 relationships
```

`list_flights` liste les jeux de données, triés par identifiant.
`read_all` rassemble les lots d'un flux en une seule table, avec les
colonnes de l'export Arrow.

Les tickets d'un vol nomment le numéro de HEAD, et non « la dernière ».
Les nœuds et les relations que vous lisez viennent donc d'une même
génération, même si quelqu'un en ajoute une nouvelle entre-temps. Pour
lire une génération plus ancienne, écrivez le ticket vous-même.
`ddigraph.flight.ticket(dataset, generation, part)` en écrit le JSON, et
`None` désigne HEAD.

Vous pouvez aussi lancer le serveur dans Python :
`ddigraph.flight.server(store, port=0)` en démarre un tout de suite sur un
port libre, et `shutdown()` l'arrête. Ce script range une seconde
génération du fichier Codebook de l'enquête. La variable `HOURS` en est
retirée, comme lorsqu'un contrôle de qualité trouve un problème dans une
variable avant la diffusion. Puis il lit les deux générations :

<!-- runnable -->

```python
from pathlib import Path

import pyarrow.flight as flight

from ddigraph import ir
from ddigraph.flight import server, ticket
from ddigraph.store import Store

store = Store("m23-store")
store.write(
    "m23-codebook",
    ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m23-codebook"),
    memory_limit=2**26,
)
# Génération 2 : le même fichier, sans la variable HOURS
xml = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
start = xml.index('<var ID="V7"')
end = xml.index("</var>", start) + len("</var>")
Path("smaller.xml").write_text(xml[:start] + xml[end:])
store.write("m23-codebook", ir.parse("smaller.xml", dataset_id="m23-codebook"), memory_limit=2**26)

running = server(store, port=0)  # port 0 : n'importe quel port libre
client = flight.connect(f"grpc://127.0.0.1:{running.port}")
print(ticket("m23-codebook", 1, "nodes"))
for generation in (1, None):
    nodes = client.do_get(flight.Ticket(ticket("m23-codebook", generation, "nodes"))).read_all()
    print("generation", generation, "->", nodes.num_rows, "nodes")
running.shutdown()
```

Résultat attendu :

<!-- output -->

```text
b'{"dataset":"m23-codebook","generation":1,"part":"nodes"}'
generation 1 -> 80 nodes
generation None -> 73 nodes
```

HEAD, la génération 2, a 7 nœuds de moins : la variable, sa question,
son concept et son univers, et trois nœuds de structure : sa place dans
le fichier de données, et deux pour son intervalle de 1 à 98 heures.

Un ticket qui nomme une génération absente du dépôt reçoit
une `FlightServerError` qui dit pourquoi.

## 8. Garder Flight privé

Flight ne vérifie aucun client. Il n'a ni mot de passe, ni jeton, ni TLS.
Quiconque atteint son port peut lire tous les jeux de données du dépôt.
Il écoute donc sur `127.0.0.1` par défaut, et refuse toute adresse que
d'autres machines peuvent atteindre :

<!-- runnable -->

```bash
ddigraph serve --flight --host 0.0.0.0 --store m23-store 2>&1 || echo "exit code: $?"
```

Résultat attendu :

<!-- output -->

```text
--host 0.0.0.0 lets other machines read the store, and Arrow Flight checks no client: put it behind TLS and authentication, then add --allow-remote
exit code: 1
```

Pour le partager, placez-le derrière un mandataire qui parle gRPC, le
protocole sous Flight, et qui ajoute TLS et une authentification. nginx et
Envoy savent faire les deux. Ajoutez ensuite `--allow-remote`. La page
[Arrow Flight](../advanced/arrow-flight.md) donne les détails.

---

## Exercices

!!! example "Mise en situation"
    Les concepteurs d'enquêtes de votre équipe envoient leurs fichiers DDI
    par un formulaire web, pour un contrôle avant diffusion. Une
    scientifique des données de la même équipe veut les graphes diffusés
    sous forme de tables, dans ses propres outils. Vous mettez en place
    les deux.

**Exercice 1 (O1).** Démarrez l'API HTTP. Envoyez-lui les trois
fichiers de l'enquête, `tests/fixtures/lfs_codebook.xml`,
`tests/fixtures/lfs_lifecycle.xml` et `tests/fixtures/lfs_cdi.xml`, et le
brouillon de la section 3, pour `/validate`, avec tous les problèmes. Pour
chacun, affichez le fichier, sa saveur, sa validité, et le nombre de
problèmes trouvés par le serveur.

Résultat attendu :

```text
tests/fixtures/lfs_codebook.xml codebook True 0
tests/fixtures/lfs_lifecycle.xml lifecycle True 0
tests/fixtures/lfs_cdi.xml cdi True 0
draft.xml lifecycle False 8
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    # Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
    PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
    ddigraph serve --port "$PORT" > server.log 2>&1 &
    SERVER=$!
    trap 'kill "$SERVER"' EXIT
    URL="http://127.0.0.1:$PORT"
    # Attendre que /health réponde, 10 secondes au plus
    for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done

    # Le brouillon de la section 3 : ses textes de questions disent en_CA, là où XML veut en-CA
    sed 's/<d:Text xml:lang="en">/<d:Text xml:lang="en_CA">/' tests/fixtures/lfs_lifecycle.xml > draft.xml
    for path in tests/fixtures/lfs_codebook.xml tests/fixtures/lfs_lifecycle.xml tests/fixtures/lfs_cdi.xml draft.xml; do
      curl -s -F "file=@$path" "$URL/validate?max_issues=0" -o result.json
      python -c 'import json, sys; r = json.load(open("result.json")); print(sys.argv[1], r["flavor"], r["valid"], len(r["issues"]))' "$path"
    done
    ```

    <!-- output -->

    ```text
    tests/fixtures/lfs_codebook.xml codebook True 0
    tests/fixtures/lfs_lifecycle.xml lifecycle True 0
    tests/fixtures/lfs_cdi.xml cdi True 0
    draft.xml lifecycle False 8
    ```

    `max_issues=0` demande tous les problèmes. Chaque réponse a le statut
    200, valide ou non : le script lit donc `valid`. Le serveur a choisi
    le bon schéma pour chaque saveur, comme le ferait `ddigraph validate`.
    Le brouillon a 8 problèmes, un par texte de question : une conceptrice
    les corrige tous en écrivant `en-CA`, ou `en`.

**Exercice 2 (O2, O3).** Démarrez le serveur avec un jeton et
`DDIGRAPH_API_PUBLIC_READS=true`. Affichez le code de statut de quatre
requêtes : `/detect` sans jeton, `/load` sans jeton, `/load` avec le jeton
et `dry_run=true`, et `/jobs/unknown` avec le jeton.

Résultat attendu :

```text
detect, no token: 200
load, no token: 401
load, token: 202
jobs/unknown, token: 404
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    export DDIGRAPH_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
    export DDIGRAPH_API_PUBLIC_READS=true
    # Démarrer le serveur sur un port libre, et l'arrêter à la fin du script
    PORT=$(python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
    ddigraph serve --port "$PORT" > server.log 2>&1 &
    SERVER=$!
    trap 'kill "$SERVER"' EXIT
    URL="http://127.0.0.1:$PORT"
    # Attendre que /health réponde, 10 secondes au plus
    for _ in $(seq 50); do curl -sf "$URL/health" > /dev/null && break; sleep 0.2; done
    AUTH="Authorization: Bearer $DDIGRAPH_API_TOKEN"
    FILE=file=@tests/fixtures/lfs_cdi.xml

    echo "detect, no token: $(curl -s -o /dev/null -w '%{http_code}' -F "$FILE" "$URL/detect")"
    echo "load, no token: $(curl -s -o /dev/null -w '%{http_code}' -F "$FILE" "$URL/load?dry_run=true")"
    echo "load, token: $(curl -s -o /dev/null -w '%{http_code}' -H "$AUTH" -F "$FILE" "$URL/load?dataset_id=m23-cdi&dry_run=true")"
    echo "jobs/unknown, token: $(curl -s -o /dev/null -w '%{http_code}' -H "$AUTH" "$URL/jobs/unknown")"
    ```

    <!-- output -->

    ```text
    detect, no token: 200
    load, no token: 401
    load, token: 202
    jobs/unknown, token: 404
    ```

    Les lectures publiques n'ouvrent que les points d'accès en lecture.
    `/load` exige toujours le jeton : la requête sans jeton reçoit donc
    401, et non 403. L'écriture est activée, mais ce client n'a pas prouvé
    qu'il pouvait s'en servir. Le serveur répond 404 pour une tâche qu'il
    ne connaît pas.

**Exercice 3 (O4).** Exportez l'enquête en DDI-CDI,
`tests/fixtures/lfs_cdi.xml`, en fichiers Arrow. Lisez `nodes.arrow` avec
pyarrow, puis comptez les nœuds de chaque étiquette avec du SQL DuckDB sur
la table pyarrow. Affichez les trois étiquettes qui viennent en premier
dans l'ordre alphabétique.

Résultat attendu :

```text
('CDIAgent', 1)
('CDICategory', 21)
('CDICode', 21)
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import duckdb
    import pyarrow.ipc

    import ddigraph

    ddigraph.export("tests/fixtures/lfs_cdi.xml", "m23-cdi-arrow", format="arrow", dataset_id="m23-cdi")
    nodes = pyarrow.ipc.open_file("m23-cdi-arrow/nodes.arrow").read_all()
    rows = duckdb.sql(
        "SELECT node_label, count(*) FROM nodes GROUP BY node_label ORDER BY node_label LIMIT 3"
    )
    for row in rows.fetchall():
        print(row)
    ```

    <!-- output -->

    ```text
    ('CDIAgent', 1)
    ('CDICategory', 21)
    ('CDICode', 21)
    ```

    L'agent est le National Statistics Office. Les 21 codes des 5 listes
    de codes de l'enquête désignent chacun une de ses 21 catégories.
    `ddigraph.export` est la forme Python de `ddigraph export`. DuckDB
    trouve la table par la variable Python `nodes`, et lit les colonnes
    Arrow sur place, sans copie ni conversion.

**Exercice 4 (O4, O5).** Rangez `tests/fixtures/lfs_codebook.xml`
comme jeu de données `m23-codebook`, servez le dépôt depuis Python, et
lisez les nœuds de HEAD par Flight. Exportez le même fichier en Arrow, et
vérifiez que les deux tables sont égales.

Résultat attendu :

```text
80 rows over Flight, 80 rows in the file
equal: True
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import pyarrow.flight as flight
    import pyarrow.ipc

    import ddigraph
    from ddigraph import ir
    from ddigraph.flight import server, ticket
    from ddigraph.store import Store

    path = "tests/fixtures/lfs_codebook.xml"
    store = Store("m23-store")
    store.write("m23-codebook", ir.parse(path, dataset_id="m23-codebook"), memory_limit=2**26)
    running = server(store, port=0)
    client = flight.connect(f"grpc://127.0.0.1:{running.port}")
    served = client.do_get(flight.Ticket(ticket("m23-codebook", None, "nodes"))).read_all()
    running.shutdown()

    ddigraph.export(path, "m23-arrow", format="arrow", dataset_id="m23-codebook")
    exported = pyarrow.ipc.open_file("m23-arrow/nodes.arrow").read_all()
    print(served.num_rows, "rows over Flight,", exported.num_rows, "rows in the file")
    print("equal:", served.equals(exported))
    ```

    <!-- output -->

    ```text
    80 rows over Flight, 80 rows in the file
    equal: True
    ```

    Une partie lue en entier est la table que l'export écrit pour le même
    graphe, ligne pour ligne et type pour type. Un client peut donc passer
    des fichiers à Flight, ou l'inverse, sans changer sa façon de lire les
    tables.

---

## Quiz

???+ question "Question 1 (O1) : vous envoyez un fichier DDI invalide à `/validate`. Que recevez-vous ?"
    **A.** Le statut 400, avec la première erreur dans `detail`.

    **B.** Le statut 422, parce que le fichier ne respecte pas le schéma.

    **C.** Le statut 200, avec `"valid": false` et les problèmes.

    **D.** Le statut 500, parce que le contrôle XSD a échoué.

    ??? success "Réponse"
        **C.** Le contrôle a fonctionné ; sa réponse est « invalide ». Le
        serveur répond donc 200, et le résultat dit `valid: false`. A est
        tentant, mais 400 signifie que la requête elle-même était fautive,
        par exemple un XML qui ne s'analyse même pas. Un script doit lire
        `valid`, pas le statut.

???+ question "Question 2 (O2) : aucun `DDIGRAPH_API_TOKEN` n'est défini. Un client envoie `POST /load` avec un fichier valide. Que se passe-t-il ?"
    **A.** Le fichier se charge, puisqu'aucun jeton n'est exigé.

    **B.** Le serveur répond 403 : l'écriture reste désactivée tant qu'aucun jeton n'est défini.

    **C.** Le serveur répond 401 et demande un jeton.

    **D.** Le serveur met la tâche en file d'attente, et la tâche échoue.

    ??? success "Réponse"
        **B.** Sans jeton, impossible de savoir qui a le droit d'écrire :
        le serveur désactive donc `/load`, `/bootstrap` et `/jobs`. 401 (C)
        est la réponse quand un jeton est défini et que le client n'en a
        envoyé aucun, ou un faux. A laisserait écrire dans votre base
        quiconque atteint le serveur.

???+ question "Question 3 (O3) : un client envoie un fichier de 500 Mo, et `DDIGRAPH_API_MAX_UPLOAD_MB` vaut 100. Quand reçoit-il son 413 ?"
    **A.** Une fois que le serveur a enregistré tout le fichier et l'a mesuré.

    **B.** Tout de suite, quand curl indique la taille dans ses en-têtes, avant la lecture du corps.

    **C.** Jamais : le serveur coupe le fichier à 100 Mo et lit ce morceau.

    **D.** Après l'échec de la tâche qui le charge.

    ??? success "Réponse"
        **B.** Le serveur lit d'abord l'en-tête `Content-Length`, et refuse
        un corps trop gros avant de le lire. Cela garde les gros fichiers
        hors de son disque. Un client qui n'indique aucune taille est coupé
        dès que le corps dépasse la limite. A laisserait un client remplir
        le disque avant d'être refusé.

???+ question "Question 4 (O3) : votre serveur est derrière un mandataire, et tous les clients reçoivent 429 bien trop tôt. Pourquoi ?"
    **A.** Le mandataire envoie chaque requête deux fois.

    **B.** Le serveur compte les requêtes par adresse IP, et toutes les requêtes viennent de l'adresse du mandataire.

    **C.** Les appels à `/health` comptent dans la limite.

    **D.** La limite compte des octets, pas des requêtes.

    ??? success "Réponse"
        **B.** `ddigraph serve` ignore `X-Forwarded-For`, que n'importe quel
        client peut écrire. Derrière un mandataire, tous les clients
        partagent sa limite unique. Lancez uvicorn vous-même avec
        `--proxy-headers` et l'adresse du mandataire dans
        `--forwarded-allow-ips` pour les compter séparément. C est faux :
        `/health` ne compte jamais.

???+ question "Question 5 (O4) : un client demande `/export?format=arrow`. Que se passe-t-il, et pourquoi ?"
    **A.** Il reçoit la table des nœuds dans un seul fichier Arrow.

    **B.** Il reçoit 400 : Arrow écrit un dossier de deux fichiers, qu'une seule réponse ne peut pas porter. Utilisez `ddigraph export`, ou Flight.

    **C.** Il reçoit une archive ZIP du dossier.

    **D.** Il reçoit du JSON, le format le plus proche que connaît le point d'accès.

    ??? success "Réponse"
        **B.** `arrow`, `csv` et `neo4j-import` écrivent chacun un dossier,
        et `/export` répond avec un seul fichier. Pour des tables sur le
        réseau, l'outil est Flight : il diffuse les deux parties, en Arrow.
        A perdrait les relations.

???+ question "Question 6 (O5) : pourquoi les tickets d'un vol nomment-ils le numéro de HEAD, comme la génération 1, plutôt que `null` ?"
    **A.** `null` n'est pas du JSON valide.

    **B.** Pour que les nœuds et les relations lus viennent de la même génération, même si une nouvelle s'ajoute entre les deux lectures.

    **C.** Parce que Flight ne sait pas lire HEAD.

    **D.** Pour allonger le ticket, et le rendre plus difficile à deviner.

    ??? success "Réponse"
        **B.** Vous lisez les deux parties avec deux appels à `do_get`. Si
        HEAD bougeait entre-temps, `null` vous donnerait les nœuds d'une
        génération et les relations d'une autre. A est faux : vous pouvez
        envoyer `null` vous-même, et il lit HEAD tel qu'il est à ce
        moment. Un ticket n'est pas non plus un secret : Flight ne vérifie
        aucun client, et c'est pour cela qu'il n'écoute que sur
        `127.0.0.1`.

---

## Vérifiez vos acquis

- [ ] Je sais démarrer l'API HTTP avec `ddigraph serve`, et envoyer un fichier à `/detect`, `/preview`, `/validate` et `/export`. (O1)
- [ ] Je sais activer `/load` et `/jobs` avec `DDIGRAPH_API_TOKEN`, mettre un chargement en file d'attente, et suivre sa tâche jusqu'au bout. (O2)
- [ ] Je sais régler les limites de requêtes et de taille d'envoi, et expliquer les réponses 401, 403, 413 et 429. (O3)
- [ ] Je sais exporter un graphe en fichiers Arrow avec `ddigraph export --format arrow`, et les lire avec pyarrow. (O4)
- [ ] Je sais servir le dépôt avec `ddigraph serve --flight`, et lire les nœuds et les relations d'un jeu de données avec un client `pyarrow.flight`. (O5)

---

Retour à la [vue d'ensemble du cours](index.md)
