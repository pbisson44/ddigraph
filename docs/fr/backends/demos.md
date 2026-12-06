---
description: >-
  Une question, quels codes et catégories a une variable, posée à l'enquête d'exemple dans chaque backend et chaque variante de DDI.
---

# Démos : une question, chaque backend

Le dossier `demo/` contient un script par backend. Chaque script pose la
même question à l'enquête sur la population active qui sert d'exemple au
cours : quels codes et quelles catégories la variable ILOSTAT (situation
d'activité) a-t-elle ?

L'enquête existe en trois fichiers, un par variante de DDI, dans
`tests/fixtures/`. Chaque variante range les codes d'une variable à sa
façon, donc chaque script a une requête par variante. La réponse est la
même dans les 18 cas :

```text
  1  Employed
  2  Unemployed
  3  Not in the labour force
```

| Variante | Fichier | Chemin de la variable à ses codes |
| --- | --- | --- |
| DDI-Codebook | `lfs_codebook.xml` | `Variable -USES_CATEGORY-> Category`. Le code est sur la catégorie. |
| DDI-Lifecycle | `lfs_lifecycle.xml` | `Variable -USES_CODELIST-> CodeList -CONTAINS-> Code -HAS_CATEGORY-> Category`. La valeur est sur le code. |
| DDI-CDI | `lfs_cdi.xml` | `InstanceVariable -TAKES_SUBSTANTIVE_VALUES_FROM-> ValueDomain -TAKES_VALUES_FROM-> CodeList -HAS_CODE-> Code`. Le code `DENOTES` sa catégorie et `USES` une notation, qui porte la valeur. |

Lancez chaque script depuis la racine d'un clone, car il lit les fichiers
de `tests/fixtures/`. Ajoutez `--flavor codebook`, `lifecycle` ou `cdi`
pour un seul fichier, et `--variable SEX` pour une autre variable. Cliquez
sur une image pour l'ouvrir en grand.

## NetworkX

Aucun serveur n'est requis. Le script suit les arêtes du graphe en mémoire.

```bash
uv run --extra networkx python demo/backend_networkx.py
```

Les images dessinent le même chemin en arbre : la variable en haut, ses
codes et ses catégories en dessous.

=== "DDI-Codebook"

    [![Dessin NetworkX du chemin DDI-Codebook : la variable ILOSTAT pointe vers les catégories Employed, Unemployed et Not in the labour force](images/demo-networkx-codebook.png){ loading=lazy }](images/demo-networkx-codebook.png)

=== "DDI-Lifecycle"

    [![Dessin NetworkX du chemin DDI-Lifecycle : ILOSTAT utilise une liste de codes, qui contient trois codes, chacun avec sa catégorie](images/demo-networkx-lifecycle.png){ loading=lazy }](images/demo-networkx-lifecycle.png)

=== "DDI-CDI"

    [![Dessin NetworkX du chemin DDI-CDI : ILOSTAT, son domaine de valeurs et sa liste de codes, puis trois codes, chacun avec sa notation et sa catégorie](images/demo-networkx-cdi.png){ loading=lazy }](images/demo-networkx-cdi.png)

## pandas

Aucun serveur n'est requis. Chaque arête du chemin est une fusion
(`merge`) sur la table des relations.

```bash
uv run --extra pandas python demo/backend_pandas.py
```

=== "DDI-Codebook"

    [![Le code pandas pour DDI-Codebook et la table qu'il affiche : les codes 1 à 3 et leurs libellés](images/demo-pandas-codebook.png){ loading=lazy }](images/demo-pandas-codebook.png)

=== "DDI-Lifecycle"

    [![Le code pandas pour DDI-Lifecycle et la même table de codes et de libellés](images/demo-pandas-lifecycle.png){ loading=lazy }](images/demo-pandas-lifecycle.png)

=== "DDI-CDI"

    [![Le code pandas pour DDI-CDI et la même table de codes et de libellés](images/demo-pandas-cdi.png){ loading=lazy }](images/demo-pandas-cdi.png)

## RDF et SPARQL

Aucun serveur n'est requis : le graphe est un graphe rdflib en mémoire. Une
catégorie est un `skos:Concept` avec un `skos:prefLabel` dans les trois
variantes.

```bash
uv run --extra rdf python demo/backend_rdf.py
```

=== "DDI-Codebook"

    [![La requête SPARQL pour DDI-Codebook et son résultat : les codes 1 à 3 et leurs libellés](images/demo-rdf-codebook.png){ loading=lazy }](images/demo-rdf-codebook.png)

=== "DDI-Lifecycle"

    [![La requête SPARQL pour DDI-Lifecycle et le même résultat](images/demo-rdf-lifecycle.png){ loading=lazy }](images/demo-rdf-lifecycle.png)

=== "DDI-CDI"

    [![La requête SPARQL pour DDI-CDI et le même résultat](images/demo-rdf-cdi.png){ loading=lazy }](images/demo-rdf-cdi.png)

## PostgreSQL et DuckDB

Dans les tables de ddigraph, chaque arête est une jointure sur
`ddigraph_relationships` et chaque propriété une jointure sur
`ddigraph_properties`. `--duckdb` n'exige aucun serveur. PostgreSQL en
exige un ; ne pointez jamais le script vers une base qui compte pour vous,
car il remplace ses trois jeux de données de démo.

```bash
uv run --extra duckdb python demo/backend_postgresql.py --duckdb
uv run --extra postgres python demo/backend_postgresql.py --postgres postgresql://postgres:postgres@localhost:5432/postgres
```

=== "DDI-Codebook"

    [![La requête SQL pour DDI-Codebook et son résultat dans PostgreSQL : les codes 1 à 3 et leurs libellés](images/demo-postgresql-codebook.png){ loading=lazy }](images/demo-postgresql-codebook.png)

=== "DDI-Lifecycle"

    [![La requête SQL pour DDI-Lifecycle et le même résultat](images/demo-postgresql-lifecycle.png){ loading=lazy }](images/demo-postgresql-lifecycle.png)

=== "DDI-CDI"

    [![La requête SQL pour DDI-CDI et le même résultat](images/demo-postgresql-cdi.png){ loading=lazy }](images/demo-postgresql-cdi.png)

## Neo4j

Le script charge chaque fichier comme son propre jeu de données
(`demo-lfs-codebook`, `demo-lfs-lifecycle`, `demo-lfs-cdi`), puis lance une
requête Cypher par variante. Il exige Neo4j 5 et les réglages de
`demo/demo.md`. Ne le pointez jamais vers une base qui compte pour vous.

```bash
uv run python demo/backend_neo4j.py
```

Les images viennent de Neo4j Browser. Elles montrent le chemin que suit
chaque requête, et les pastilles à droite servent de légende.

=== "DDI-Codebook"

    [![Neo4j Browser montrant ILOSTAT et ses trois catégories dans le jeu de données DDI-Codebook](images/demo-neo4j-codebook.png){ loading=lazy }](images/demo-neo4j-codebook.png)

=== "DDI-Lifecycle"

    [![Neo4j Browser montrant ILOSTAT, sa liste de codes, trois codes et leurs catégories dans le jeu de données DDI-Lifecycle](images/demo-neo4j-lifecycle.png){ loading=lazy }](images/demo-neo4j-lifecycle.png)

=== "DDI-CDI"

    [![Neo4j Browser montrant ILOSTAT, son domaine de valeurs, sa liste de codes, ses codes, notations et catégories dans le jeu de données DDI-CDI](images/demo-neo4j-cdi.png){ loading=lazy }](images/demo-neo4j-cdi.png)

## Gremlin

Le script écrit chaque fichier sur un serveur Gremlin comme son propre jeu
de données, puis lance un parcours par variante. Dans Gremlin, la propriété
`label` d'un nœud s'appelle `ddi_label`, car certains serveurs gardent le
nom `label` pour eux.

```bash
uv run --extra gremlin python demo/backend_gremlin.py
```

Gremlin Server n'a pas de visualiseur. Ces images viennent du projet libre
[gremlin-visualizer](https://github.com/prabushitha/gremlin-visualizer),
qui dessine le même chemin avec ses propres couleurs. Sa physique est coupée
et chaque nœud est placé comme dans les images NetworkX. Vous pourriez faire de
même en faisant glisser les nœuds.

=== "DDI-Codebook"

    [![gremlin-visualizer montrant ILOSTAT et ses trois catégories](images/demo-gremlin-codebook.png){ loading=lazy }](images/demo-gremlin-codebook.png)

=== "DDI-Lifecycle"

    [![gremlin-visualizer montrant ILOSTAT, sa liste de codes, ses codes et ses catégories](images/demo-gremlin-lifecycle.png){ loading=lazy }](images/demo-gremlin-lifecycle.png)

=== "DDI-CDI"

    [![gremlin-visualizer montrant ILOSTAT, son domaine de valeurs, sa liste de codes, ses codes, notations et catégories](images/demo-gremlin-cdi.png){ loading=lazy }](images/demo-gremlin-cdi.png)

## Refaire les images

`scripts/docs_images.py --set demos` reprend les 18 images depuis les
serveurs en marche. Les images du cours viennent du même script.
