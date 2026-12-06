---
description: >-
  Module 12 du cours ddigraph : écrire le flux du graphe dans une cible à
  vous en une seule passe, écrire à travers une lentille comme
  NetworkXLens, construire votre propre lentille avec les quatre méthodes
  du protocole Lens, et relire le RDF dans le même flux.
---

# Module 12 : Construire votre propre chaîne et votre lentille

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Écrire le flux du graphe dans une cible à vous en une seule passe, indexée par `node.key`, grâce aux deux règles du flux.
    - **O2.** Écrire un flux à travers une lentille comme `NetworkXLens`, le relire, et dire ce qu'une lentille ajoute à une boucle écrite à la main.
    - **O3.** Écrire votre propre lentille avec les quatre méthodes du protocole `Lens` (`ddl`, `write`, `purge`, `read`), et vérifier qu'elle rend le graphe qu'on lui a donné.
    - **O4.** Relire le RDF écrit par ddigraph dans le même flux avec `read_graph`, pour qu'une chaîne accepte le Turtle et le JSON-LD autant que le XML DDI.

**Prérequis :** [Module 11](module-11-history-and-diffs.md)

**Durée :** 50 min en autonomie / 65 min avec instructeur.

**Besoins :** Aucun serveur. Les extras `networkx` et `rdf` (`pip install "ddigraph[networkx,rdf]"`). Les onglets de la section 5 demandent l'extra de chaque backend, et les onglets Neo4j et PostgreSQL utilisent les serveurs démarrés au module 2.

**Nouveau dans ce module :** `ir.parse`, `iter_graph`, `GraphChunk`, `NetworkXLens`, `PandasLens`, le protocole `Lens`, `WriteResult`, `chunked`, `canonical`, `read_graph`

---

## 1. Ce qui est fourni, et ce que vous écrivez

Avant d'écrire du code, voyez ce que ddigraph fait déjà :

| Cible | Ce qui est fourni |
| --- | --- |
| Neo4j | `ddigraph load`, `Neo4jLens` |
| Fichiers RDF, SPARQL | `ddigraph export`, `RDFLens`, `OxigraphLens`, `ddigraph load out.ttl` |
| PostgreSQL, DuckDB | `SQLLens` |
| NetworkX, pandas | `NetworkXLens`, `PandasLens` |
| Fichiers JSON, CSV, Arrow | `ddigraph export` |
| Gremlin | `ddigraph.backends` |

Une **lentille** (*lens*) est une classe qui écrit le graphe dans un
dépôt et le relit. ddigraph en fournit sept : `MemoryLens`, `Neo4jLens`,
`RDFLens`, `OxigraphLens`, `SQLLens`, `NetworkXLens` et `PandasLens`.

Toute autre cible, vous l'écrivez vous-même : un index de recherche, une
base documentaire, un tableur, votre propre catalogue. Il ne vous faut
qu'une chose, rencontrée au module 4 : le **flux du graphe**.
`ddigraph.ir.parse` et `ddigraph.iter_graph` lisent n'importe quelle
variante DDI et donnent un flux de `GraphChunk`, chacun une liste de nœuds
et une liste de relations.

## 2. Une seule passe, grâce à deux règles

Deux règles du flux rendent une cible simple à écrire :

1. **Chaque nœud vient une seule fois**, et `node.key` le nomme.
2. **Une relation vient après ses deux extrémités**, dans son propre bloc
   ou dans un bloc antérieur.

Vous pouvez donc écrire au fil du flux : les nœuds de chaque bloc, puis
ses arêtes. Quand une arête arrive, ses deux extrémités sont déjà écrites.
Aucune seconde passe n'est nécessaire. Ce module lit l'Enquête sur la
population active d'exemple en DDI-L, `tests/fixtures/lfs_lifecycle.xml`,
avec son questionnaire, ses questions, ses listes de codes et ses
variables :

<!-- runnable -->

```python
from ddigraph import ir

nodes, edges = {}, []

for chunk in ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="lfs"):
    for node in chunk.nodes:
        nodes[node.key] = node
    for edge in chunk.relationships:
        assert edge.start in nodes and edge.end in nodes  # les deux extrémités sont venues avant
        edges.append((edge.start, edge.type, edge.end))

print(len(nodes), "nodes,", len(edges), "edges")
```

Résultat attendu :

<!-- output -->

```text
87 nodes, 108 edges
```

`ir.parse` prend le `dataset_id` auquel appartiennent les nœuds. Il est
facultatif pour DDI-L et DDI-CDI, qui prennent par défaut le nom du
fichier. Un fichier Codebook en a besoin, car ses identifiants n'ont de
sens qu'à l'intérieur d'un jeu de données. `ddigraph.iter_graph(path)` fait
la même chose avec l'identifiant par défaut.

## 3. Indexez sur node.key, jamais sur l'identifiant

Indexez tout sur `node.key`, et notez que le `start` et le `end` d'une
arête sont aussi des clés. Une clé que vous bâtissez avec une partie de
l'identité, comme l'identifiant DDI seul, a l'air équivalente et ne l'est
pas. Deux objets DDI-L peuvent partager un identifiant d'une agence ou
d'une version à l'autre.

Imaginez qu'un bureau régional de statistique, d'identifiant d'agence
`example.rso`, emploie le même questionnaire. Il publie une copie de
`tests/fixtures/lfs_lifecycle.xml` sous sa propre agence, avec les mêmes
identifiants. Cet exemple lit les deux fichiers, et garde les nœuds une
fois par clé et une fois par identifiant DDI :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import iter_graph

text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
Path("other_agency.xml").write_text(text.replace("example.nso", "example.rso"), encoding="utf-8")

by_key, by_id = {}, {}
for path in ("tests/fixtures/lfs_lifecycle.xml", "other_agency.xml"):
    for chunk in iter_graph(path):
        for node in chunk.nodes:
            by_key[node.key] = node
            by_id[node.properties.get("ddi_id", node.key)] = node

print(len(by_key), "nodes by key,", len(by_id), "by DDI ID")
```

Résultat attendu :

<!-- output -->

```text
174 nodes by key, 88 by DDI ID
```

Chaque fichier a 87 nœuds : son nœud Dataset et 86 objets DDI. Indexés
par identifiant DDI, les 86 objets du bureau national sont devenus sans
bruit ceux du bureau régional. Seuls les deux nœuds Dataset, qui n'ont pas
d'identifiant DDI, sont restés distincts. Aucune erreur n'a été levée. Vous
verriez seulement moins de nœuds que prévu, et la mauvaise agence sur
beaucoup d'entre eux.

## 4. Une vraie cible, à la main

Voici un graphe NetworkX construit à partir du flux, en quelques lignes :

<!-- runnable -->

```python
import networkx as nx

from ddigraph import ir

graph = nx.DiGraph()

for chunk in ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="lfs"):
    for node in chunk.nodes:
        graph.add_node(node.key, kind=node.label, **node.properties)
    for edge in chunk.relationships:
        graph.add_edge(edge.start, edge.end, type=edge.type)

print(graph.number_of_nodes(), "nodes,", graph.number_of_edges(), "edges")
print("acyclic:", nx.is_directed_acyclic_graph(graph))
```

Résultat attendu :

<!-- output -->

```text
87 nodes, 108 edges
acyclic: True
```

Notez `kind=`, et non `label=`. Les enregistrements DDI portent leur propre
propriété `label` : `**node.properties` en fournit donc déjà une. Passer en
plus `label=node.label` lève
`TypeError: got multiple values for keyword argument 'label'`. Et une
propriété texte, comme `label`, arrive sous forme de `Text`, avec sa
langue. Gardez-la, ou stockez son `.value`.

## 5. Écrire à travers une lentille

Cette boucle suffit pour un coup d'œil, mais elle saute les règles dont un
vrai dépôt a besoin. De quel fichier vient chaque nœud ? Qu'advient-il
d'une propriété que vous avez ajoutée quand vous rechargez le fichier ?
Chaque valeur a-t-elle le type que dit le modèle ?

Une lentille tient ces règles pour vous. `NetworkXLens` écrit le flux dans
un `networkx.MultiDiGraph` :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.lens.networkx import NetworkXLens

lens = NetworkXLens()
chunks = ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="lfs")
result = lens.write(chunks, dataset_id="lfs")
print(result.nodes, "nodes,", result.relationships, "relationships")

question = lens.graph.nodes["bf1edd4946eed1c2ce250123ecb48b53"]  # la question HOURS
print(question["node_labels"], question["identity"], list(question["memberships"]))

labels = [node.label for chunk in lens.read(dataset_id="lfs") for node in chunk.nodes]
print(len(labels), "nodes read back, first:", labels[:5])
```

Résultat attendu :

<!-- output -->

```text
87 nodes, 108 relationships
['QuestionItem'] urn:ddi:example.nso:q-hours:1 ['lfs']
87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
```

Trois choses sont venues gratuitement :

- **L'appartenance.** Le nœud note chaque jeu de données qui le contient,
  dans `memberships`, avec l'endroit où il y a été lu.
- **Les rechargements.** Écrire de nouveau le même fichier ne change rien.
  Une propriété que vous ajoutez vous-même n'est jamais touchée.
- **Les lectures.** `read()` rend le flux, trié par clé, avec le nœud
  Dataset en premier.

Chaque lentille suit les mêmes règles, que liste `ddigraph.lens.memory` :
chaque lentille rend donc le même flux. Choisissez un backend : chaque
onglet écrit le même fichier, comme jeu de données `m12-lfs`, et le
relit. Les onglets Neo4j et PostgreSQL purgent le jeu de données avant et
après :

=== "Memory"

    `MemoryLens` ne demande aucun extra. C'est la lentille de référence à laquelle on compare les autres :

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.memory import MemoryLens

    lens = MemoryLens()
    result = lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m12-lfs"),
        dataset_id="m12-lfs",
    )
    print(result.nodes, "nodes,", result.relationships, "relationships written")
    labels = [node.label for chunk in lens.read(dataset_id="m12-lfs") for node in chunk.nodes]
    print(len(labels), "nodes read back, first:", labels[:5])
    ```

    <!-- output -->

    ```text
    87 nodes, 108 relationships written
    87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
    ```

=== "Neo4j"

    Demande le serveur Neo4j et les variables `DDIGRAPH_NEO4J_*` définies au module 2. Un nœud qu'un autre jeu de données contient reste quand celui-ci est purgé :

    <!-- runnable: neo4j -->

    ```python
    import os

    from neo4j import GraphDatabase

    from ddigraph import ir
    from ddigraph.lens.neo4j import Neo4jLens

    auth = (os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"])
    with GraphDatabase.driver(os.environ["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
        lens = Neo4jLens(driver)
        lens.purge("m12-lfs")
        result = lens.write(
            ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m12-lfs"),
            dataset_id="m12-lfs",
        )
        print(result.nodes, "nodes,", result.relationships, "relationships written")
        labels = [node.label for chunk in lens.read(dataset_id="m12-lfs") for node in chunk.nodes]
        print(len(labels), "nodes read back, first:", labels[:5])
        lens.purge("m12-lfs")
    ```

    <!-- output -->

    ```text
    87 nodes, 108 relationships written
    87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
    ```

=== "PostgreSQL"

    Demande le serveur PostgreSQL du module 2 et l'extra `postgres` :

    <!-- runnable: postgres -->

    ```python
    import psycopg

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    with psycopg.connect(
        "postgresql://postgres:postgres@localhost:5432/postgres", autocommit=True
    ) as connection:
        lens = SQLLens(connection)
        lens.purge("m12-lfs")
        result = lens.write(
            ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m12-lfs"),
            dataset_id="m12-lfs",
        )
        print(result.nodes, "nodes,", result.relationships, "relationships written")
        labels = [node.label for chunk in lens.read(dataset_id="m12-lfs") for node in chunk.nodes]
        print(len(labels), "nodes read back, first:", labels[:5])
        lens.purge("m12-lfs")
    ```

    <!-- output -->

    ```text
    87 nodes, 108 relationships written
    87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
    ```

=== "DuckDB"

    Demande l'extra `duckdb`. `duckdb.connect()` sans nom de fichier garde la base en mémoire :

    <!-- runnable -->

    ```python
    import duckdb

    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    lens = SQLLens(duckdb.connect())
    result = lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m12-lfs"),
        dataset_id="m12-lfs",
    )
    print(result.nodes, "nodes,", result.relationships, "relationships written")
    labels = [node.label for chunk in lens.read(dataset_id="m12-lfs") for node in chunk.nodes]
    print(len(labels), "nodes read back, first:", labels[:5])
    ```

    <!-- output -->

    ```text
    87 nodes, 108 relationships written
    87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
    ```

=== "Oxigraph"

    Demande l'extra `oxigraph`. `OxigraphLens()` sans dossier garde le dépôt en mémoire :

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()
    result = lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m12-lfs"),
        dataset_id="m12-lfs",
    )
    print(result.nodes, "nodes,", result.relationships, "relationships written")
    labels = [node.label for chunk in lens.read(dataset_id="m12-lfs") for node in chunk.nodes]
    print(len(labels), "nodes read back, first:", labels[:5])
    ```

    <!-- output -->

    ```text
    87 nodes, 108 relationships written
    87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
    ```

=== "NetworkX"

    Demande l'extra `networkx`. Le graphe est dans `lens.graph` :

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.networkx import NetworkXLens

    lens = NetworkXLens()
    result = lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m12-lfs"),
        dataset_id="m12-lfs",
    )
    print(result.nodes, "nodes,", result.relationships, "relationships written")
    labels = [node.label for chunk in lens.read(dataset_id="m12-lfs") for node in chunk.nodes]
    print(len(labels), "nodes read back, first:", labels[:5])
    ```

    <!-- output -->

    ```text
    87 nodes, 108 relationships written
    87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
    ```

=== "pandas"

    Demande l'extra `pandas`. Les tables sont dans `lens.nodes`, `lens.memberships` et `lens.relationships` :

    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.pandas import PandasLens

    lens = PandasLens()
    result = lens.write(
        ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="m12-lfs"),
        dataset_id="m12-lfs",
    )
    print(result.nodes, "nodes,", result.relationships, "relationships written")
    labels = [node.label for chunk in lens.read(dataset_id="m12-lfs") for node in chunk.nodes]
    print(len(labels), "nodes read back, first:", labels[:5])
    ```

    <!-- output -->

    ```text
    87 nodes, 108 relationships written
    87 nodes read back, first: ['Dataset', 'Category', 'QuestionConstruct', 'Category', 'QuestionConstruct']
    ```

Les nœuds reviennent dans le même ordre de chaque dépôt : par clé, avec
le nœud Dataset en premier. Le code qui lit une lentille n'a donc jamais
besoin de savoir de quelle lentille il s'agit.

## 6. Votre propre lentille

Une lentille est n'importe quelle classe qui a les quatre méthodes du
**protocole** `ddigraph.lens.Lens`. Un protocole est une liste de
méthodes : une classe qui les a est une `Lens`, sans classe de base dont
hériter.

- `ddl()` renvoie les instructions qui préparent le dépôt, comme des
  contraintes. Un dépôt en mémoire n'en a pas besoin.
- `write(chunks, *, dataset_id, dry_run=False)` écrit un flux dans un jeu
  de données, et renvoie un `WriteResult` avec les comptes.
- `purge(dataset_id)` retire un jeu de données, et renvoie le nombre de
  nœuds supprimés.
- `read(*, dataset_id=None)` rend le graphe stocké sous forme de flux.

Voici une petite lentille qui garde chaque jeu de données dans deux
dictionnaires. `chunked`, de `ddigraph.lens.memory`, remet les nœuds et les
relations en blocs, dans l'ordre où chaque lentille les relit.
`canonical`, de `ddigraph.conform`, donne la même valeur pour deux flux qui
décrivent le même graphe, quel que soit leur ordre :

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.conform import canonical
from ddigraph.lens import Lens, WriteResult
from ddigraph.lens.memory import chunked


class DictLens:
    """A lens that keeps each dataset's nodes and relationships in two dicts."""

    def __init__(self):
        self.datasets = {}

    def ddl(self):
        return []  # rien à préparer en mémoire

    def write(self, chunks, *, dataset_id, dry_run=False):
        nodes, edges = {}, {}
        for chunk in chunks:
            for node in chunk.nodes:
                nodes[node.key] = node
            for edge in chunk.relationships:
                if edge.start not in nodes or edge.end not in nodes:
                    raise ValueError(f"{edge.type}: an end came after its relationship")
                edges[(edge.start, edge.type, edge.end, edge.ordinal)] = edge
        if not dry_run:
            self.datasets[dataset_id] = (nodes, edges)
        return WriteResult(nodes=len(nodes), relationships=len(edges), dry_run=dry_run)

    def purge(self, dataset_id):
        nodes, _edges = self.datasets.pop(dataset_id, ({}, {}))
        return len(nodes)

    def read(self, *, dataset_id=None):
        for name in [dataset_id] if dataset_id else sorted(self.datasets):
            nodes, edges = self.datasets[name]
            yield from chunked(nodes.values(), edges.values())


lens = DictLens()
print("a Lens:", isinstance(lens, Lens))
print(lens.write(ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="lfs"), dataset_id="lfs"))

back = canonical(lens.read(dataset_id="lfs"))
print(
    "same graph:", back == canonical(ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id="lfs"))
)
print("purged:", lens.purge("lfs"), "nodes; datasets left:", list(lens.datasets))
```

Résultat attendu :

<!-- output -->

```text
a Lens: True
WriteResult(nodes=87, relationships=108, stubs=0, dry_run=False)
same graph: True
purged: 87 nodes; datasets left: []
```

`isinstance(lens, Lens)` est vrai parce que la classe a les quatre
méthodes. La ligne `same graph` est le test le plus important de toute
lentille : ce que vous relisez doit être ce que vous avez écrit. ddigraph
l'appelle **PutGet**, et le vérifie pour chaque lentille qu'il fournit.

!!! note "PutGet est prouvé pour la lentille en mémoire"
    Les tests vérifient PutGet sur beaucoup de graphes. Pour la lentille
    en mémoire, il y a aussi une preuve, écrite en Lean, un langage pour
    vérifier des preuves par ordinateur. Elle couvre chaque bloc de nœuds
    aux clés distinctes, écrit dans une lentille vide. Elle prouve aussi
    une seconde loi, **GetPut** : réécrivez ce qu'une lecture donne, et
    rien ne change. La preuve porte sur un modèle de la lentille, pas sur
    son code Python.
    [Preuves](../advanced/proofs.md) dit ce que le modèle laisse de côté.

Cette lentille garde chaque jeu de données à part. Une lentille complète
en fait plus : elle partage un nœud que deux jeux de données contiennent,
garde une propriété qui ne lui appartient pas, et vérifie le type de
chaque valeur. Ce sont les sept règles de `ddigraph.lens.memory`. Une
lentille qui garde ses données en mémoire peut les réutiliser : `LensBase`,
dans le même module, contient les vérifications et la boucle d'écriture,
et vous fournissez le stockage. La page des
[adaptateurs personnalisés](../user-guide/adapter.md) approfondit le cas
d'un backend à vous.

## 7. Le flux continu, si vous en avez besoin

Les exemples ci-dessus gardent tout le graphe en mémoire. Pour un fichier
de 65 Mo avec des dizaines de milliers de nœuds, cela peut aller, ou non.

Sinon, écrivez chaque bloc dans votre dépôt dès qu'il arrive, et ne
gardez rien. Les extrémités d'une arête sont toujours dans son bloc ou
dans un bloc antérieur : elles sont donc déjà dans le dépôt quand
l'arête arrive. C'est ce que fait `Neo4jLens` : une transaction par bloc.
Le module 13 traite des gros fichiers.

## 8. Le retour du RDF

`read_graph` relit le RDF écrit par ddigraph dans le même flux, comme au
module 8. Tout ce que vous construisez sur le flux lit donc aussi les
fichiers Turtle, JSON-LD, N-Triples et RDF/XML :

<!-- runnable -->

```python
import ddigraph
from ddigraph.rdf.reader import read_graph

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "lfs.ttl", format="turtle")

labels = sorted({node.label for chunk in read_graph("lfs.ttl") for node in chunk.nodes})
print(labels)
```

Résultat attendu :

<!-- output -->

```text
['Category', 'Code', 'CodeList', 'Concept', 'Dataset', 'IfThenElse', 'Instrument', 'QuestionConstruct', 'QuestionItem', 'Sequence', 'Universe', 'Variable']
```

Les mêmes étiquettes que le XML, ressorties du RDF. C'est l'astuce des
deux types du module 8 à l'œuvre : sans le type `ddigraph:`, on
obtiendrait `Question` là où le fichier disait `QuestionItem`.

`read_graph` lit un jeu de données à la fois. Un fichier qui en contient
plusieurs demande `dataset_id=`. Le RDF que ddigraph n'a pas écrit lève
`ValueError`, plutôt que de donner un graphe lu à moitié.

---

## Exercices

!!! example "Mise en situation"
    Votre équipe veut un petit catalogue de ce que contient chaque fichier
    DDI, et garde une copie de chaque graphe sur disque. Les fichiers
    arrivent en XML DDI de certains partenaires, et en exports Turtle ou
    JSON-LD d'autres.

**Exercice 1 (O1).** Écrivez une chaîne en une passe qui indique, pour
chaque type de nœud, à quels types de relations il participe, en sortie
(`-TYPE->`) ou en entrée (`<-TYPE-`). Lancez-la sur les trois fichiers de
l'enquête, `tests/fixtures/lfs_lifecycle.xml`,
`tests/fixtures/lfs_codebook.xml` et `tests/fixtures/lfs_cdi.xml`, et
affichez les quatre premiers types de chaque fichier, triés.

Résultat attendu :

```text
--- tests/fixtures/lfs_lifecycle.xml
  Category: <-HAS_CATEGORY-
  Code: -HAS_CATEGORY->, <-CONTAINS-
  CodeList: -CONTAINS->, <-USES_CODELIST-
  Concept: <-USES_CONCEPT-
--- tests/fixtures/lfs_codebook.xml
  Category: <-USES_CATEGORY-
  Citation: -DESCRIBES->
  Concept: <-USES_CONCEPT-
  Contributor: -CONTRIBUTES_TO->
--- tests/fixtures/lfs_cdi.xml
  CDICategory: <-DENOTES-
  CDICode: -DENOTES->, -USES->, <-HAS_CODE-
  CDICodeList: -HAS_CODE->, -IS_DEFINED_BY->, <-TAKES_VALUES_FROM-
  CDIConcept: <-HAS_CONCEPT-, <-IS_DEFINED_BY-
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import collections

    from ddigraph import iter_graph

    for path in (
        "tests/fixtures/lfs_lifecycle.xml",
        "tests/fixtures/lfs_codebook.xml",
        "tests/fixtures/lfs_cdi.xml",
    ):
        labels = {}
        shapes = collections.defaultdict(set)
        for chunk in iter_graph(path):
            for node in chunk.nodes:
                labels[node.key] = node.label
            for edge in chunk.relationships:
                shapes[labels[edge.start]].add(f"-{edge.type}->")
                shapes[labels[edge.end]].add(f"<-{edge.type}-")

        print(f"--- {path}")
        for label in sorted(shapes)[:4]:
            print(f"  {label}: {', '.join(sorted(shapes[label]))}")
    ```

    <!-- output -->

    ```text
    --- tests/fixtures/lfs_lifecycle.xml
      Category: <-HAS_CATEGORY-
      Code: -HAS_CATEGORY->, <-CONTAINS-
      CodeList: -CONTAINS->, <-USES_CODELIST-
      Concept: <-USES_CONCEPT-
    --- tests/fixtures/lfs_codebook.xml
      Category: <-USES_CATEGORY-
      Citation: -DESCRIBES->
      Concept: <-USES_CONCEPT-
      Contributor: -CONTRIBUTES_TO->
    --- tests/fixtures/lfs_cdi.xml
      CDICategory: <-DENOTES-
      CDICode: -DENOTES->, -USES->, <-HAS_CODE-
      CDICodeList: -HAS_CODE->, -IS_DEFINED_BY->, <-TAKES_VALUES_FROM-
      CDIConcept: <-HAS_CONCEPT-, <-IS_DEFINED_BY-
    ```

    Une boucle, trois variantes, aucun aiguillage selon la variante.
    L'étiquette de l'extrémité d'une arête est toujours connue quand
    l'arête arrive, grâce à la règle 2. `iter_graph` donne au fichier
    Codebook son identifiant de jeu de données par défaut.

**Exercice 2 (O2).** L'enquête a employé le même questionnaire au
troisième et au quatrième trimestre de 2025. Écrivez
`tests/fixtures/lfs_lifecycle.xml` deux fois dans une même `NetworkXLens`,
comme jeux de données `lfs-2025q3` et `lfs-2025q4`. Après chaque écriture,
affichez combien de nœuds ont été écrits et combien en contient le graphe.
Affichez ensuite les jeux de données qui contiennent la question HOURS
(clé `bf1edd4946eed1c2ce250123ecb48b53`), purgez `lfs-2025q4`, et affichez
de nouveau les comptes et les jeux de données de la question.

Résultat attendu :

```text
lfs-2025q3 87 nodes written; 87 in the graph
lfs-2025q4 87 nodes written; 88 in the graph
question in: ['lfs-2025q3', 'lfs-2025q4']
purged: 1 node
87 nodes; question in: ['lfs-2025q3']
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.lens.networkx import NetworkXLens

    lens = NetworkXLens()
    for quarter in ("lfs-2025q3", "lfs-2025q4"):
        result = lens.write(
            ir.parse("tests/fixtures/lfs_lifecycle.xml", dataset_id=quarter), dataset_id=quarter
        )
        print(quarter, result.nodes, "nodes written;", lens.graph.number_of_nodes(), "in the graph")

    question = lens.graph.nodes["bf1edd4946eed1c2ce250123ecb48b53"]
    print("question in:", sorted(question["memberships"]))
    print("purged:", lens.purge("lfs-2025q4"), "node")
    print(lens.graph.number_of_nodes(), "nodes;", "question in:", sorted(question["memberships"]))
    ```

    <!-- output -->

    ```text
    lfs-2025q3 87 nodes written; 87 in the graph
    lfs-2025q4 87 nodes written; 88 in the graph
    question in: ['lfs-2025q3', 'lfs-2025q4']
    purged: 1 node
    87 nodes; question in: ['lfs-2025q3']
    ```

    Les 86 objets DDI ont les mêmes clés dans les deux trimestres : la
    lentille en garde un de chaque, que les deux jeux de données
    contiennent. Seul le nœud Dataset est nouveau. Une purge ne supprime
    que ce qu'aucun autre jeu de données ne contient : ici, le nœud Dataset
    de `lfs-2025q4`. C'est la règle des lentilles appelée **isolation**.

**Exercice 3 (O3).** Écrivez une lentille, `JsonLinesLens(folder)`, qui
garde chaque jeu de données dans un fichier `<folder>/<dataset>.jsonl`,
une ligne JSON par nœud ou par relation. Employez `msgspec.json.encode`
pour écrire un `Node` ou une `Relationship` de l'IR, et
`msgspec.json.decode(line, type=Node)` pour en relire un. Vérifiez que
c'est une `Lens`, écrivez le fichier DDI-CDI de l'enquête,
`tests/fixtures/lfs_cdi.xml`, comme jeu de données `lfs-cdi`, listez le
dossier, vérifiez PutGet avec `canonical`, et purgez.

Résultat attendu :

```text
a Lens: True
WriteResult(nodes=91, relationships=92, stubs=0, dry_run=False)
['lfs-cdi.jsonl']
same graph: True
purged: 91 nodes
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    import msgspec

    from ddigraph import ir
    from ddigraph.conform import canonical
    from ddigraph.ir.model import Node, Relationship
    from ddigraph.lens import Lens, WriteResult
    from ddigraph.lens.memory import chunked


    class JsonLinesLens:
        """Each dataset in a file of its own, with one JSON line per node or relationship."""

        def __init__(self, folder):
            self.folder = Path(folder)
            self.folder.mkdir(exist_ok=True)

        def ddl(self):
            return []

        def write(self, chunks, *, dataset_id, dry_run=False):
            result = WriteResult(dry_run=dry_run)
            lines = []
            for chunk in chunks:
                for node in chunk.nodes:
                    lines.append(b"N" + msgspec.json.encode(node))
                    result.nodes += 1
                for edge in chunk.relationships:
                    lines.append(b"R" + msgspec.json.encode(edge))
                    result.relationships += 1
            if not dry_run:
                (self.folder / f"{dataset_id}.jsonl").write_bytes(b"\n".join(lines) + b"\n")
            return result

        def purge(self, dataset_id):
            path = self.folder / f"{dataset_id}.jsonl"
            if not path.exists():
                return 0
            count = sum(line.startswith(b"N") for line in path.read_bytes().splitlines())
            path.unlink()
            return count

        def read(self, *, dataset_id=None):
            names = (
                [dataset_id]
                if dataset_id
                else sorted(path.stem for path in self.folder.glob("*.jsonl"))
            )
            for name in names:
                nodes, edges = [], []
                for line in (self.folder / f"{name}.jsonl").read_bytes().splitlines():
                    if line.startswith(b"N"):
                        nodes.append(msgspec.json.decode(line[1:], type=Node))
                    else:
                        edges.append(msgspec.json.decode(line[1:], type=Relationship))
                yield from chunked(nodes, edges)


    lens = JsonLinesLens("graphs")
    print("a Lens:", isinstance(lens, Lens))
    print(
        lens.write(ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="lfs-cdi"), dataset_id="lfs-cdi")
    )
    print(sorted(path.name for path in Path("graphs").iterdir()))
    same = canonical(lens.read(dataset_id="lfs-cdi")) == canonical(
        ir.parse("tests/fixtures/lfs_cdi.xml", dataset_id="lfs-cdi")
    )
    print("same graph:", same)
    print("purged:", lens.purge("lfs-cdi"), "nodes")
    ```

    <!-- output -->

    ```text
    a Lens: True
    WriteResult(nodes=91, relationships=92, stubs=0, dry_run=False)
    ['lfs-cdi.jsonl']
    same graph: True
    purged: 91 nodes
    ```

    Les types de l'IR sont des structures `msgspec` : ils s'encodent et se
    décodent sans code de votre part, et l'identité, la provenance et
    chaque `Text` survivent. Chaque ligne commence par `N` ou `R` : `read`
    sait donc quel type décoder. Un fichier par jeu de données fait de
    `purge` un simple `unlink`.

**Exercice 4 (O4).** Écrivez une fonction `graph(path)` qui lit un fichier
avec `read_graph` quand son extension est `.ttl`, `.jsonld`, `.nt` ou
`.rdf`, et avec `iter_graph` sinon. Exportez le fichier DDI-L de
l'enquête, `tests/fixtures/lfs_lifecycle.xml`, sous le nom `lfs.jsonld`, et
son fichier DDI-CDI, `tests/fixtures/lfs_cdi.xml`, sous le nom
`lfs_cdi.ttl`. Comptez ensuite les nœuds et les relations du fichier DDI-L,
de `lfs.jsonld` et de `lfs_cdi.ttl`.

Résultat attendu :

```text
tests/fixtures/lfs_lifecycle.xml: 87 nodes, 108 relationships
lfs.jsonld: 87 nodes, 108 relationships
lfs_cdi.ttl: 91 nodes, 92 relationships
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    import ddigraph
    from ddigraph import iter_graph
    from ddigraph.rdf.reader import read_graph

    RDF = {".ttl", ".jsonld", ".nt", ".rdf"}


    def graph(path):
        """Read a DDI file, or an RDF file that ddigraph wrote, as the graph stream."""
        return read_graph(path) if Path(path).suffix in RDF else iter_graph(path)


    ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "lfs.jsonld", format="jsonld")
    ddigraph.export("tests/fixtures/lfs_cdi.xml", "lfs_cdi.ttl", format="turtle")
    for path in ("tests/fixtures/lfs_lifecycle.xml", "lfs.jsonld", "lfs_cdi.ttl"):
        nodes = relationships = 0
        for chunk in graph(path):
            nodes += len(chunk.nodes)
            relationships += len(chunk.relationships)
        print(f"{path}: {nodes} nodes, {relationships} relationships")
    ```

    <!-- output -->

    ```text
    tests/fixtures/lfs_lifecycle.xml: 87 nodes, 108 relationships
    lfs.jsonld: 87 nodes, 108 relationships
    lfs_cdi.ttl: 91 nodes, 92 relationships
    ```

    Les deux lecteurs donnent le même genre de flux : le reste de la chaîne
    ne sait jamais d'où vient le graphe. Le fichier JSON-LD redonne le
    graphe du XML dont il vient. `read_graph` accepte les deux fichiers RDF
    parce que ddigraph les a écrits.

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi une cible peut-elle écrire les arêtes de chaque bloc juste après ses nœuds, sans seconde passe ?"
    **A.** Parce que le flux trie les arêtes par type.

    **B.** Parce qu'une relation vient toujours après ses deux extrémités, dans son propre bloc ou un bloc antérieur.

    **C.** Parce que chaque bloc contient un fragment DDI entier.

    **D.** Parce qu'une cible peut créer à la volée une extrémité manquante.

    ??? success "Réponse"
        **B.** C'est la règle 2 du flux. D est le comportement de certaines
        bases, ce qui le rend tentant, mais cela créerait des nœuds vides et
        cacherait de vraies erreurs. C est faux : un bloc contient un
        certain nombre de nœuds, pas un fragment.

???+ question "Question 2 (O1) : Une chaîne indexe les nœuds sur `node.properties['ddi_id']`. Elle charge les fichiers de deux agences et trouve moins de nœuds que prévu, sans erreur. Pourquoi ?"
    **A.** Certains nœuds n'ont pas de `ddi_id`.

    **B.** Les objets de deux agences peuvent partager un identifiant : l'un a remplacé l'autre sans bruit ; `node.key` est propre à l'identité entière.

    **C.** Les fichiers ont été lus avec la mauvaise variante.

    **D.** Le flux retire les nœuds en double d'un fichier à l'autre.

    ??? success "Réponse"
        **B.** Un identifiant n'est unique qu'avec son agence et sa version.
        A est vrai du nœud Dataset, d'où la tentation, mais cela lèverait
        une `KeyError` au lieu de perdre des nœuds en silence. Indexez
        toujours sur `node.key`.

???+ question "Question 3 (O2) : Vous écrivez deux fois le même fichier à travers une lentille, sous le même identifiant de jeu de données. Qu'est-ce qui change la seconde fois ?"
    **A.** Chaque nœud est dupliqué.

    **B.** Rien : la lentille écrit chaque nœud par sa clé, et une propriété que vous avez ajoutée est gardée.

    **C.** La lentille lève une erreur, puisque les nœuds existent.

    **D.** L'ancien jeu de données est d'abord purgé.

    ??? success "Réponse"
        **B.** Une lentille écrit les nœuds par clé : un rechargement ne
        change rien. D est ce que fait exprès `ddigraph load --replace`,
        d'où la tentation, mais le `write` d'une lentille ne purge jamais.

???+ question "Question 4 (O3) : Qu'est-ce qui fait d'une classe une `ddigraph.lens.Lens` ?"
    **A.** Hériter de `ddigraph.lens.Lens`.

    **B.** Avoir les méthodes `ddl`, `write`, `purge` et `read`.

    **C.** Enregistrer la classe avec `ddigraph.lens.register`.

    **D.** Avoir un attribut `graph`.

    ??? success "Réponse"
        **B.** `Lens` est un protocole : une classe qui a ces quatre méthodes
        en est une, et `isinstance` vérifie les méthodes. A est la façon de
        faire de nombreuses bibliothèques, d'où la tentation, mais aucune
        classe de base n'est nécessaire. Il n'existe pas de fonction
        `register`.

???+ question "Question 5 (O3) : Votre lentille passe `isinstance(lens, Lens)`. Quel est le test le plus important qui reste à faire ?"
    **A.** Que `ddl()` renvoie une liste.

    **B.** PutGet : `canonical(lens.read(dataset_id=...))` égale `canonical` du flux que vous avez écrit.

    **C.** Que `write` est rapide.

    **D.** Que `purge` renvoie 0 pour un jeu de données inconnu.

    ??? success "Réponse"
        **B.** `isinstance` vérifie seulement que les méthodes existent, pas
        ce qu'elles font. Une lentille qui perd une propriété ou une arête
        le passe quand même. Le test PutGet attrape cela, quel que soit
        l'ordre dans lequel la lentille relit.

???+ question "Question 6 (O4) : Vous donnez à `read_graph` un export Turtle qui contient deux jeux de données. Que devez-vous ajouter ?"
    **A.** `format="turtle"`.

    **B.** `dataset_id=`, pour dire quel jeu de données lire.

    **C.** Rien : il les lit tous les deux, l'un après l'autre.

    **D.** Une requête SPARQL pour les séparer.

    ??? success "Réponse"
        **B.** `read_graph` lit un jeu de données à la fois.
        `ddigraph.rdf.reader.datasets(graph)` liste ceux que contient un
        graphe `rdflib`. A n'est pas nécessaire : le format vient de
        l'extension. C est tentant, mais un flux contient un seul jeu de
        données.

---

## Vérifiez vos acquis

- [ ] Je sais écrire le flux du graphe dans une cible à moi en une seule passe, indexée par `node.key`. (O1)
- [ ] Je sais écrire un flux à travers une lentille comme `NetworkXLens`, le relire, et dire ce qu'une lentille ajoute à une boucle écrite à la main. (O2)
- [ ] Je sais écrire ma propre lentille avec les quatre méthodes du protocole `Lens`, et vérifier qu'elle rend le graphe qu'on lui a donné. (O3)
- [ ] Je sais relire le RDF écrit par ddigraph dans le même flux avec `read_graph`. (O4)

---

Suivant : [Module 13 : Fichiers volumineux, mal formés ou douteux](module-13-big-broken-untrusted.md)
