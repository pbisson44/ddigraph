---
description: >-
  ddigraph serve --flight : lire chaque jeu de données du dépôt comme des tables Arrow sur le
  réseau, avec Arrow Flight. Les vols, les tickets, les lignes et un client Python.
---

# Arrow Flight

[Arrow Flight](https://arrow.apache.org/docs/format/Flight.html) envoie des
tables Arrow sur le réseau. `ddigraph serve --flight` s'en sert pour servir
le [dépôt](../user-guide/store.md). Un programme demande un jeu de données,
et reçoit ses nœuds et ses relations comme des lots d'enregistrements
(*record batches*) Arrow. Il n'a besoin ni de fichier ni de base de données.
Des clients existent pour Python, Java, Go, Rust, C++, R et d'autres.

Le serveur ne fait que lire le dépôt. Il n'y écrit jamais.

## Démarrer le serveur

Flight vient avec l'extra `arrow` :

```bash
pip install "ddigraph[arrow]"
```

Ajoutez un fichier au dépôt, puis démarrez le serveur :

```console
$ ddigraph store add survey.xml
Generation 1 of dataset 'survey': 7 nodes, 6 relationships
$ ddigraph serve --flight
Serving the store in ddigraph-store with Arrow Flight on grpc://127.0.0.1:8815; stop it with Ctrl-C
```

| Option | Ce qu'elle fait |
| --- | --- |
| `--store DIR` | Le dossier du dépôt (par défaut : `ddigraph-store`, ou `DDIGRAPH_STORE_DIR`) |
| `--host HOST` | L'adresse d'écoute (par défaut : `127.0.0.1`) |
| `--port PORT` | Le port d'écoute (par défaut : `8815`) ; `0` en choisit un libre |
| `--allow-remote` | Permet un `--host` que d'autres machines peuvent joindre |

Sans l'extra, la commande s'arrête avec
`Arrow Flight needs the arrow extra: pip install 'ddigraph[arrow]'`.

## Le garder privé

Le serveur ne vérifie aucun client. Il n'a ni mot de passe, ni jeton, ni
TLS. Quiconque peut joindre son port peut donc lire chaque jeu de données du
dépôt.

Par défaut, il écoute sur `127.0.0.1` : seuls les programmes de la même
machine peuvent le joindre. Toute autre adresse est refusée, sauf si vous
ajoutez `--allow-remote` :

```console
$ ddigraph serve --flight --host 0.0.0.0
--host 0.0.0.0 lets other machines read the store, and Arrow Flight checks no client: put it behind TLS and authentication, then add --allow-remote
```

Avant de l'ouvrir à un réseau, placez-le derrière un mandataire (*proxy*)
qui ajoute TLS et vérifie qui se connecte, comme pour
l'[API HTTP](../user-guide/http-api.md). Un mandataire qui parle gRPC, tel
que nginx ou Envoy, peut faire les deux.

## Les vols

Le serveur donne un **vol** (*flight*) par jeu de données du dépôt. Un vol
a :

- un **descripteur** : un chemin d'un seul élément, l'identifiant du jeu de
  données ;
- **`app_metadata`** : du JSON qui donne le jeu de données, le numéro de
  HEAD, et le nombre de nœuds et de relations que contient HEAD, comme
  `{"dataset":"survey","generation":1,"nodes":7,"relationships":6}` ;
- **`total_records`** : les nœuds et les relations, additionnés ;
- deux **points d'accès** (*endpoints*), dans l'ordre : un pour les nœuds de
  HEAD et un pour ses relations. Chacun a un ticket qui nomme le numéro de
  HEAD.

`list_flights` les liste tous, triés par identifiant de jeu de données.
`get_flight_info` en donne un, pour le descripteur de son jeu de données.

## Les tickets

Un ticket dit quoi lire. C'est du JSON à trois champs :

| Champ | Ce qu'il contient |
| --- | --- |
| `dataset` | L'identifiant du jeu de données |
| `generation` | Le numéro de la génération, ou `null` pour HEAD |
| `part` | `nodes` ou `relationships` |

Les tickets d'un vol nomment le numéro de HEAD. Les nœuds et les relations
que vous lisez viennent donc d'une même génération, même si une nouvelle est
ajoutée entre-temps. Pour lire une génération plus ancienne, écrivez le
ticket vous-même :

```json
{"dataset": "survey", "generation": 1, "part": "relationships"}
```

Un ticket qui n'est pas du JSON valide, ou qui nomme une génération que le
dépôt ne contient pas, reçoit une `FlightServerError` qui dit pourquoi.

## Lignes et lots

Chaque ligne a les colonnes de
[`export --format arrow`](../reference/cli.md#exporter-des-fichiers), avec
les mêmes types. Un nœud est sa `key`, son `node_label`, son `identity`, sa
`source`, son `flavor`, sa `line` et son `unresolved`, puis une colonne par
propriété, triées. Une relation est son `start`, son `type`, son `end`, son
`ordinal` et sa `resolution`, puis ses propriétés. Une propriété texte `p`
fait deux colonnes, `p` et `p_lang`. Une liste reste une liste, et un nombre
un nombre.

Une partie, lue en entier, est donc la table que l'export écrirait pour le
même graphe. Les lignes viennent dans l'ordre de `Store.read`. Les nœuds
viennent triés par clé, le nœud Dataset en premier, dans un lot à lui seul.
Les relations viennent triées par début, type, fin et ordinal. Chaque lot
suivant est un bloc du dépôt, d'au plus 1 000 lignes.

Pour trouver les colonnes et leurs types, le serveur lit la partie une
première fois avant d'envoyer le premier lot. Puis il la relit en l'envoyant.
La mémoire reste donc d'environ un bloc, quelle que soit la taille du jeu de
données.

## Un client en Python

L'exemple ci-dessous démarre un serveur dans son propre processus, pour
pouvoir s'exécuter seul. Avec `ddigraph serve --flight` en marche, vous vous
connecteriez seulement à `grpc://127.0.0.1:8815`.

<!-- runnable -->

```python
import json

import pyarrow.flight as flight

from ddigraph import ir
from ddigraph.flight import server
from ddigraph.store import Store

store = Store("ddigraph-store")
store.write("survey", ir.parse("survey.xml", dataset_id="survey"), memory_limit=2**26)
running = server(store, port=0)  # port 0: any free port

client = flight.connect(f"grpc://127.0.0.1:{running.port}")
for info in client.list_flights():
    print(json.loads(info.app_metadata))
    nodes = client.do_get(info.endpoints[0].ticket).read_all()
    print(nodes.num_rows, nodes.column_names[:3])

ticket = {"dataset": "survey", "generation": None, "part": "relationships"}
relationships = client.do_get(flight.Ticket(json.dumps(ticket))).read_all()
print(relationships.column("type").to_pylist())
running.shutdown()
```

```text
{'dataset': 'survey', 'generation': 1, 'nodes': 7, 'relationships': 6}
7 ['key', 'node_label', 'identity']
['HAS_ENTRY_POINT', 'REFERENCES_QUESTION', 'HAS_CONSTRUCT', 'HAS_CONSTRUCT', 'USES_CODELIST', 'HAS_CATEGORY']
```

`read_all` donne une `pyarrow.Table`. Sa méthode `to_pandas()` en fait un
DataFrame, et Polars et DuckDB la lisent telle quelle. Pour traiter un lot à
la fois, parcourez plutôt le lecteur : le `data` de chaque élément est un
lot d'enregistrements.

`ddigraph.flight.ticket(dataset, generation, part)` écrit pour vous le JSON
d'un ticket, et `ddigraph.flight.server(store, host=..., port=...)` crée un
serveur, comme ci-dessus. Appelez sa méthode `serve()` pour attendre qu'il
s'arrête.
