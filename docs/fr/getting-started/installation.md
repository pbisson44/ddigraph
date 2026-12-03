---
description: >-
  Installer ddigraph avec pip, choisir les extras optionnels des backends, ou installer depuis les sources.
---

# Installation

## Prérequis

- Python 3.12 à 3.15
- pip, uv, pipx ou un autre gestionnaire de paquets Python

## Installation de base

Installez ddigraph depuis PyPI :

```bash
pip install ddigraph
```

Avec [uv](https://docs.astral.sh/uv/) :

```bash
uv pip install ddigraph
```

L'installation de base est légère. Elle ne tire que huit paquets
d'exécution : lxml, blake3, msgspec, neo4j, orjson, pydantic,
pydantic-settings et ddigraph-core. blake3 calcule les clés des nœuds et
msgspec porte l'IR du graphe. ddigraph-core est le
[moteur Rust](../advanced/rust-engine.md) : une wheel compilée là où une
wheel convient à votre plateforme, et un substitut en pur Python
ailleurs, de sorte que rien n'est compilé à l'installation. Le pilote
Neo4j est inclus, donc le backend Neo4j fonctionne d'emblée. Les autres
backends sont des extras optionnels (voir ci-dessous).

L'export JSON et CSV fonctionne aussi sans aucun extra.

## Extras de backend

Chaque backend autre que Neo4j est livré comme extra optionnel.
N'installez que ceux dont votre cible a besoin :

```bash
pip install "ddigraph[rdf]"        # Lecture et écriture RDF / SPARQL (rdflib)
pip install "ddigraph[shacl]"      # RDF plus validation SHACL (pyshacl)
pip install "ddigraph[gremlin]"    # bases Gremlin (gremlinpython)
pip install "ddigraph[networkx]"   # graphes NetworkX en mémoire
pip install "ddigraph[pandas]"     # export pandas / Excel
pip install "ddigraph[oxigraph]"   # triplestore RDF Oxigraph (pyoxigraph, rdflib)
pip install "ddigraph[postgres]"   # lentille SQL sur PostgreSQL (psycopg 3)
pip install "ddigraph[duckdb]"     # lentille SQL sur DuckDB, avec SQL/PGQ (duckpgq)
pip install "ddigraph[arrow]"      # export Arrow IPC (pyarrow)
pip install "ddigraph[match]"      # liens entre jeux de données (Splink, DuckDB)
pip install "ddigraph[sdmx]"       # sdmx1 ; les démos SDMX demandent aussi rdf
pip install "ddigraph[api]"        # API HTTP de ddigraph serve (FastAPI, uvicorn)
pip install "ddigraph[sandbox]"    # le moteur Rust dans un bac à sable WebAssembly (wasmtime)
pip install "ddigraph[testing]"    # stratégies Hypothesis (ddigraph.testing)
pip install "ddigraph[all]"        # tous les extras ci-dessus, sauf sandbox et testing
```

DuckDB n'a pas encore de version pour Python 3.15. Sous Python 3.15,
`all` laisse donc `duckdb` et `match` de côté, et installer l'un des deux
compile DuckDB à partir des sources, ce qui prend longtemps.

L'extra `api` n'est pas un backend. Il fait de ddigraph un service web :
voir [API HTTP](../user-guide/http-api.md).

Si un extra manque, le backend correspondant lève une erreur claire
qui nomme le paquet à installer. Rien d'autre ne casse.

## Extras de développement et de documentation

Pour les tests, le linting, la vérification de types et les audits
d'empaquetage :

```bash
pip install "ddigraph[dev]"
```

Pour construire le site de documentation :

```bash
pip install "ddigraph[docs]"
```

Combinez-les :

```bash
pip install "ddigraph[dev,docs]"
```

## Depuis les sources

Clonez le dépôt, puis installez-le en mode éditable :

```bash
git clone https://github.com/pbisson44/ddigraph.git
cd ddigraph
uv sync --locked --extra dev --extra docs
```

uv prend ddigraph-core, le paquet du moteur Rust, dans ce dépôt (son
substitut en pur Python, dans `rust/fallback/`). Avec pip, nommez-le aussi :
`pip install ./rust/fallback -e ".[dev,docs]"`.

## Vérifier l'installation

```python
import ddigraph

print(ddigraph.__version__)
```

Ou depuis la ligne de commande :

```bash
ddigraph version
```

## Services de backend

Certains backends ont besoin d'un service en cours d'exécution.
D'autres tournent en mémoire. Chaque service a une version gratuite :
vous pouvez donc essayer tous les backends sans frais.

| Backend | Extra | Ce qu'il demande |
| --- | --- | --- |
| Neo4j | aucun : dans l'installation de base | Un serveur Neo4j 5 ou 2025 : Docker, Neo4j Desktop, ou l'offre gratuite de Neo4j Aura |
| PostgreSQL | `postgres` | Un serveur PostgreSQL, comme l'image Docker ci-dessous |
| Gremlin | `gremlin` | Un serveur Gremlin, comme l'image Docker de TinkerPop ci-dessous |
| DuckDB, liens candidats | `duckdb`, `match` | Rien : DuckDB tourne dans Python |
| RDF, SHACL, Oxigraph | `rdf`, `shacl`, `oxigraph` | Rien : ils tournent dans Python |
| NetworkX, pandas, Arrow | `networkx`, `pandas`, `arrow` | Rien : ils tournent dans Python |
| SDMX | `sdmx` | Rien |
| API HTTP | `api` | Rien : `ddigraph serve` tourne sur votre machine |

### Neo4j (inclus)

Le pilote Neo4j est dans l'installation de base. Il vous faut tout de
même un serveur Neo4j :

- [Neo4j Desktop](https://neo4j.com/download/) (le plus simple pour le développement)
- l'image [Neo4j Docker](https://hub.docker.com/_/neo4j) : le
  [démarrage rapide](quickstart.md) donne la commande
- Neo4j Aura (cloud géré). Son offre gratuite suffit pour essayer
  ddigraph. Placez le fichier `.env` que donne Aura dans le dossier d'où
  vous lancez ddigraph : voir [Neo4j Aura](../reference/configuration.md).

### PostgreSQL et DuckDB

Installez `ddigraph[postgres]` ou `ddigraph[duckdb]`. La
[lentille SQL](../backends/postgresql.md) écrit les mêmes tables dans
l'une ou l'autre. DuckDB tourne dans Python et n'a besoin d'aucun
serveur. Pour PostgreSQL, vous pouvez lancer un serveur local avec
Docker :

```bash
docker run -d --name ddigraph-postgres -p 5432:5432 \
    -e POSTGRES_PASSWORD=postgres postgres:18
```

Connectez-vous ensuite à `postgresql://postgres:postgres@localhost:5432/postgres`.

### RDF / SPARQL

Installez `ddigraph[rdf]`. rdflib construit le graphe sur votre
machine. Un triplestore est une base de données RDF pour les systèmes
en production. Les plus courants :

- Virtuoso
- GraphDB
- Stardog
- Apache Jena Fuseki

### Gremlin

Installez `ddigraph[gremlin]`. Il fonctionne avec ces bases :

- Apache TinkerPop (tests locaux)
- JanusGraph
- Amazon Neptune
- Azure Cosmos DB (API Gremlin)

Pour des tests locaux, lancez le Gremlin Server de TinkerPop avec Docker :

```bash
docker run -d --name ddigraph-gremlin -p 8182:8182 tinkerpop/gremlin-server:3.8.2
```

Connectez-vous ensuite à `ws://localhost:8182/gremlin`. Le serveur garde
le graphe en mémoire : il repart donc vide à chaque démarrage. Voir
[Gremlin](../backends/gremlin.md).

### NetworkX

Installez `ddigraph[networkx]`. Il étudie les graphes en mémoire. Vous
n'avez besoin d'aucun service externe.

## Configuration d'environnement

ddigraph lit ses paramètres depuis des variables d'environnement.
Créez un fichier `.env` :

```bash
# Connexion Neo4j (pour le backend Neo4j)
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=votre-mot-de-passe

# Paramètres d'ingestion
DDIGRAPH_CHUNK_SIZE=200
DDIGRAPH_LOG_LEVEL=INFO
```

Vous pouvez aussi définir n'importe lequel de ces paramètres sans
option avec `--tune` ou un fichier TOML `--config`. Voir la
[référence CLI](../reference/cli.md) pour la liste complète.
