---
hide:
  - navigation
  - toc
description: >-
  ddigraph transforme les métadonnées DDI Codebook, Lifecycle et CDI en
  graphes de connaissances : chargement dans Neo4j, export RDF, JSON ou CSV
  sans base de données, et contrôle par XSD et SHACL.
---

<!-- pyml disable md033 -->
<div class="dg-hero" markdown>

<div class="dg-hero__mark" aria-hidden="true"></div>

# ddigraph

Transformez vos métadonnées DDI en graphes de connaissances
{ .dg-hero__tagline }

Une boîte à outils Python qui transforme le XML
[DDI](https://ddialliance.org/) (Data Documentation Initiative) en graphes
interrogeables. Elle lit les fichiers Codebook, Lifecycle et CDI en flux
continu. Chargez-les dans Neo4j, ou exportez-les en RDF, JSON ou CSV sans
aucune base de données. NetworkX, pandas et Gremlin sont à quelques lignes.
{ .dg-hero__lead }

[Pour commencer](getting-started/quickstart.md){ .md-button .md-button--primary }
[Suivre le cours](curriculum/index.md){ .md-button }
[Voir sur GitHub](https://github.com/pbisson44/ddigraph){ .md-button }

[![PyPI](https://img.shields.io/pypi/v/ddigraph?logo=pypi&logoColor=white)](https://pypi.org/project/ddigraph/)
[![Python](https://img.shields.io/pypi/pyversions/ddigraph?logo=python&logoColor=white)](https://pypi.org/project/ddigraph/)
[![Licence](https://img.shields.io/badge/licence-MIT-blue.svg)](https://github.com/pbisson44/ddigraph/blob/main/LICENSE)
{ .dg-hero__badges }

</div>
<!-- pyml enable md033 -->

---

## Pourquoi ddigraph ?

<!-- pyml disable md033 -->
<div class="grid cards" markdown>

- :lucide-file-output:{ .lg .middle } **Export sans base de données**

    ---

    `ddigraph export` écrit du Turtle, JSON-LD, N-Triples, RDF/XML, JSON
    ou CSV directement depuis le XML. Ni Neo4j ni serveur ne sont requis.

- :lucide-link:{ .lg .middle } **Un vrai vocabulaire RDF**

    ---

    La sortie RDF utilise un [vocabulaire](ns/1.0.md) documenté et
    versionné, publié à un espace de noms résolvable. Il est aligné sur
    DISCO, SKOS et XKOS : vos données se joignent aux autres données
    liées DDI.

- :lucide-shield-check:{ .lg .middle } **Des formes SHACL issues du même modèle**

    ---

    `ddigraph shapes` écrit des formes SHACL construites à partir de la
    spécification de correspondance qui produit aussi les contraintes
    Neo4j. Les deux ne peuvent pas diverger.

- :lucide-scan-search:{ .lg .middle } **Regarder avant de charger**

    ---

    `ddigraph preview` résume un fichier en texte, en Mermaid ou en une
    page HTML. `ddigraph validate` le contrôle contre le XSD officiel, ou
    contrôle un graphe RDF contre les formes.

- :lucide-zap:{ .lg .middle } **Un seul appel pour charger**

    ---

    `ddigraph.load("survey.xml")` détecte le format et écrit dans Neo4j.
    Codebook, Lifecycle et CDI fonctionnent tous. La CLI fait de même avec
    `ddigraph load`.

- :lucide-waypoints:{ .lg .middle } **Un seul graphe pour toutes les variantes**

    ---

    Chaque nœud a une seule identité et une clé `key` stable, quel que soit
    le fichier d'où il vient. Une référence vers un nœud absent du fichier
    aboutit à un nœud provisoire qui dit pourquoi. Voir
    [Identité des nœuds](user-guide/identity.md).

- :lucide-network:{ .lg .middle } **Neuf backends**

    ---

    Neo4j est intégré, tout comme `MemoryLens`, qui garde le graphe en
    mémoire. RDF, un triplestore Oxigraph, et PostgreSQL ou DuckDB demandent
    chacun un extra. De même pour le graphe NetworkX, les tables pandas et
    le graphe Gremlin que `ddigraph.backends` tire de n'importe quel fichier.

- :lucide-waves:{ .lg .middle } **Analyse en flux continu**

    ---

    Un lecteur `iterparse` garde la mémoire bornée sur les gros fichiers.
    Chaque lot de nœuds est une transaction `UNWIND`, ce qui réduit les
    allers-retours avec la base.

- :lucide-workflow:{ .lg .middle } **Conçu pour les pipelines**

    ---

    Le pilote Neo4j relance la transaction d'un lot en cas d'erreur
    passagère. Les journaux sont structurés, les paramètres viennent de
    l'environnement, et `--dry-run` analyse sans écrire. Le paquet est en
    version bêta.

</div>
<!-- pyml enable md033 -->

---

## Qu'est-ce que DDI ?

La [Data Documentation Initiative (DDI)](https://ddialliance.org/) est un
standard international pour la description des données d'enquête, des
questionnaires et des métadonnées statistiques. Largement adopté par les
archives de données, les instituts nationaux de statistique et les
organismes de recherche, DDI fournit un vocabulaire XML riche pour décrire
les variables, les questions, les listes de codes, les concepts et les liens
qui les unissent.

Ces métadonnées richement connectées se prêtent naturellement à la
représentation sous forme de graphe. C'est exactement ce que fait ddigraph :
il transforme le XML DDI en un graphe de connaissances exploitable, que vous
pouvez interroger, visualiser et intégrer dans vos pipelines de données.

---

## Installation

=== "pip"

    ```bash
    pip install ddigraph
    ```

=== "Développement"

    ```bash
    uv sync --locked --extra dev --extra docs
    # avec pip : pip install ./rust/fallback -e ".[dev,docs]"
    ```

!!! tip "Extras pour les backends"
    L'installation de base inclut le pilote Neo4j ainsi que l'export JSON et
    CSV. Les autres backends sont des extras optionnels. Mettez-les entre
    guillemets, pour que des shells comme zsh n'interprètent pas les
    crochets :

    ```bash
    pip install "ddigraph[rdf]"        # lecture et écriture RDF (rdflib)
    pip install "ddigraph[shacl]"      # RDF et validation SHACL
    pip install "ddigraph[oxigraph]"   # triplestore RDF Oxigraph
    pip install "ddigraph[gremlin]"    # bases Gremlin
    pip install "ddigraph[postgres]"   # tables PostgreSQL (psycopg)
    pip install "ddigraph[duckdb]"     # tables DuckDB et SQL/PGQ
    pip install "ddigraph[networkx]"   # graphes NetworkX
    pip install "ddigraph[pandas]"     # tables pandas et Excel
    pip install "ddigraph[arrow]"      # fichiers Arrow (pyarrow)
    pip install "ddigraph[match]"      # liens entre jeux de données (Splink)
    pip install "ddigraph[sdmx]"       # sdmx1 ; les démos SDMX demandent aussi rdf
    pip install "ddigraph[api]"        # API HTTP (ddigraph serve)
    pip install "ddigraph[all]"        # tout ce qui précède
    ```

    DuckDB n'a pas encore de version pour Python 3.15 : sous 3.15, `all`
    laisse donc `duckdb` et `match` de côté.
    L'[installation](getting-started/installation.md) dit ce dont chaque
    backend a besoin.

---

## Exemple rapide

```bash
# 1. Configurez votre connexion Neo4j
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=secret

# 2. Créez la contrainte de clé et les index (une fois par base)
ddigraph bootstrap

# 3. Chargez n'importe quel fichier DDI (le format est auto-détecté)
ddigraph load path/to/survey.xml --dataset-id my-survey

# 4. Vérifiez ce qui a été chargé (utilisez Cypher dans le navigateur Neo4j)
#    MATCH (n) RETURN labels(n) AS type, count(*) AS n ORDER BY n DESC
```

!!! note "API Python"
    Le même flux de travail tient en un appel depuis Python :

    ```python
    import ddigraph

    result = ddigraph.load("survey.xml", dataset_id="my-survey")
    print(result.flavor, result.nodes_written, result.relationships_written)
    ```

    Le [démarrage rapide](getting-started/quickstart.md) montre le reste,
    y compris l'export sans base de données.

---

## Documentation

<!-- pyml disable md007,md033 -->
<div class="grid cards" markdown>

- :lucide-rocket:{ .lg .middle } **Pour commencer**

    ---

    Installez ddigraph, effectuez votre premier chargement et explorez le
    graphe en moins de dix minutes.

    - [Installation](getting-started/installation.md)
    - [Démarrage rapide](getting-started/quickstart.md)
    - [10 minutes avec ddigraph](getting-started/ten-minutes.md)

- :lucide-graduation-cap:{ .lg .middle } **Programme de formation**

    ---

    24 modules en quatre niveaux : les bases, le travail avancé, un
    parcours pour chaque moteur, et des sujets comme l'appariement de deux
    jeux de données. Chacun a ses objectifs, ses exercices, un
    quiz et des résultats vérifiés, et la CI exécute son code.

    - [Vue d'ensemble du cours](curriculum/index.md)
    - [Module 1 : ce que sont les métadonnées DDI](curriculum/module-01-metadata-as-a-graph.md)
    - [Parcours par moteur](curriculum/module-17-neo4j-in-depth.md)

- :lucide-book-open:{ .lg .middle } **Guide de l'utilisateur**

    ---

    Comment ddigraph lit vos fichiers, comment les éléments DDI deviennent
    un graphe, et comment ajouter votre propre backend.

    - [Comment ddigraph charge vos données](user-guide/architecture.md)
    - [Identité des nœuds](user-guide/identity.md)
    - [Modèle des relations](user-guide/relationships.md)
    - [DDI-L FragmentInstance](user-guide/fragments.md)
    - [Adaptateurs personnalisés](user-guide/adapter.md)

- :lucide-database:{ .lg .middle } **Backends**

    ---

    Guides détaillés pour chaque backend pris en charge : configuration de la
    connexion, amorçage du schéma et exemples de requêtes.

    - [Neo4j](backends/neo4j.md)
    - [RDF / SPARQL](backends/rdf.md)
    - [Gremlin](backends/gremlin.md)
    - [NetworkX](backends/networkx.md)
    - [pandas](backends/pandas.md)

- :lucide-book-marked:{ .lg .middle } **Référence**

    ---

    Chaque commande CLI, chaque paramètre et le vocabulaire RDF.

    - [CLI](reference/cli.md)
    - [Configuration](reference/configuration.md)
    - [Vocabulaire RDF](ns/1.0.md)

- :lucide-sparkles:{ .lg .middle } **Avancé**

    ---

    Optimisez les performances, intégrez ddigraph aux pipelines IA/LLM et
    comprenez sa place dans l'écosystème DDI.

    - [Optimisation des performances](advanced/tuning.md)
    - [Préparation pour l'IA](advanced/ai-readiness.md)
    - [Interopérabilité des standards](advanced/interoperability.md)
    - [Graphe vs Relationnel](advanced/graph-vs-relational.md)
    - [Étude de cas : RDF](advanced/rdf-case-study.md)

- :lucide-git-fork:{ .lg .middle } **Projet**

    ---

    Contribuez à ddigraph, consultez le journal des modifications ou trouvez
    des réponses aux questions fréquentes.

    - [Passer à la 0.6](project/upgrading.md)
    - [Contribuer](project/contributing.md)
    - [Journal des modifications](project/changelog.md)
    - [FAQ](project/faq.md)

</div>
<!-- pyml enable md007,md033 -->

---

## Formats DDI pris en charge

| Format | Version | Élément racine | Description |
| ------ | ------- | -------------- | ----------- |
| **DDI Codebook** | 2.5 / 2.6 | `<codeBook>` | Structure traditionnelle à plat avec un nœud Dataset central reliant les variables, les questions et les métadonnées de niveau étude. Largement utilisé par les archives d'enquêtes et les catalogues de données. |
| **DDI Lifecycle** | 3.1 / 3.2 / 3.3 | `<FragmentInstance>` | Format modulaire construit autour de fragments réutilisables. Prend en charge les flux de questionnaires, les instruments CAPI/CAWI et les plans d'étude complexes avec versionnage fin. |
| **DDI-CDI** | 1.0 | `<Wrapper>` | Modèle d'intégration interdomaines. Capture les variables conceptuelles, représentées et d'instance ainsi que leurs relations pour l'harmonisation inter-études. |

!!! info "Détection du format"
    Il n'est pas nécessaire de spécifier le format d'un fichier. La fonction
    `detect_ddi_format()` inspecte l'élément racine et l'espace de noms pour
    sélectionner automatiquement l'analyseur correct.

---

## Backends de graphe pris en charge

| Backend | Bibliothèque | Cas d'usage | Protocole |
| ------- | ------------ | ----------- | --------- |
| **Neo4j** | `neo4j` (pilote Bolt) | Déploiements en production, traversées complexes, recherche plein texte | Bolt |
| **PostgreSQL / DuckDB** | `psycopg` ou `duckdb` | Jointure des métadonnées DDI avec d'autres tables, requêtes SQL | Protocole PostgreSQL ; DuckDB dans le processus |
| **RDF / SPARQL** | `rdflib` | Publication de données liées, alignement d'ontologies, chargement dans un triplestore | Fichiers (Turtle, JSON-LD, N-Triples, RDF/XML) |
| **Oxigraph** | `pyoxigraph` | Un triplestore RDF avec SPARQL intégré, dans un dossier ou en mémoire | Dans le processus |
| **Gremlin** | `gremlinpython` | JanusGraph, Amazon Neptune, Azure Cosmos DB | WebSocket |
| **NetworkX** | `networkx` | Analyse locale, prototypage, tests unitaires | En mémoire |
| **pandas** | `pandas` | Analyse tabulaire, export CSV/Excel, validation de données | En mémoire |
| **Mémoire** | Aucune : dans l'installation de base | La lentille de référence, les tests, les requêtes sans extra | En mémoire |

Neo4j est alimenté par `ddigraph load` et `ddigraph.load()`. RDF est
écrit par `ddigraph export`. NetworkX, pandas et Gremlin viennent de
`ddigraph.backends`. Les trois autres s'écrivent depuis Python, par
`SQLLens` (`ddigraph.lens.sql`), `OxigraphLens` (`ddigraph.lens.oxigraph`)
et `MemoryLens` (`ddigraph.lens.memory`). Chaque backend sauf Gremlin écrit
par une lentille (`ddigraph.lens`), qui peut aussi relire le graphe.
Gremlin a son propre module d'écriture, sans lecteur. Tous lisent la même
IR du graphe, `ddigraph.ir.parse()` : ils concordent donc entre eux.

---

<!-- pyml disable md033 -->
<div align="center" markdown>

**ddigraph** est distribué sous la [licence MIT](https://github.com/pbisson44/ddigraph/blob/main/LICENSE).

[GitHub](https://github.com/pbisson44/ddigraph) |
[PyPI](https://pypi.org/project/ddigraph/) |
[Signaler un problème](https://github.com/pbisson44/ddigraph/issues)

</div>
<!-- pyml enable md033 -->
