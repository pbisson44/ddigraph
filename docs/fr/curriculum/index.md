---
description: >-
  Un cours de 24 modules pour lire des métadonnées DDI en graphes avec
  ddigraph : les fondements, le travail avancé, un parcours par moteur, et
  des sujets comme l'appariement de deux jeux de données.
---

# Programme de formation

Bienvenue dans le programme de formation de ddigraph. Ce cours vous apprend
à transformer des fichiers de métadonnées DDI en graphes, et à utiliser ces
graphes : les interroger, les vérifier, les publier en données liées, et les
charger dans la base de données que vous utilisez. Il vous faut un peu de
Python et une ligne de commande. Aucune expérience de DDI, des graphes ou de
Neo4j n'est demandée.

C'est ici qu'on apprend ddigraph pas à pas. Le
[guide de l'utilisateur](../user-guide/architecture.md) explique son
fonctionnement, les [pages des moteurs](../backends/neo4j.md) couvrent
chacune une base de données, et la [référence de la CLI](../reference/cli.md)
liste toutes les options.

!!! info "Ce que couvre ce cours"
    Vous lirez des fichiers DDI-Codebook, DDI-Lifecycle et DDI-CDI, vous
    regarderez leurs graphes avant de les charger, et vous les interrogerez
    en mémoire. Vous les vérifierez avec les schémas DDI et les formes SHACL,
    et vous les chargerez dans Neo4j. Ensuite, vous les exporterez en RDF,
    vous garderez leur historique, vous construirez votre propre pipeline, et
    vous y ancrerez un modèle de langage. Enfin, vous porterez le même graphe
    dans NetworkX, pandas, SQL, un entrepôt RDF, Gremlin, et un service HTTP
    ou Arrow Flight. Un dernier module trouve les variables que deux jeux de
    données partagent, et vous apprend à lire ses scores.

!!! tip "Chaque exemple est testé"
    Chaque bloc de code des modules s'exécute dans les tests du projet, et la
    sortie qu'affiche chaque module est comparée à ce que le code affiche
    vraiment. Les blocs qui demandent un serveur s'exécutent sur Neo4j,
    PostgreSQL et Gremlin dans la CI. Seuls les deux appels à un modèle de
    langage ne sont pas exécutés, car ils demandent une clé d'API.

## L'organisation du cours

Le programme compte **24 modules** en quatre niveaux. Chaque module donne ses
prérequis en haut de page, et le tableau ci-dessous les reprend.

- **Niveau 1 : Fondements** (modules 1 à 7). Vous installez ddigraph, lisez
  vos premiers fichiers, et apprenez le modèle de graphe. Aucune base de
  données n'est nécessaire avant le module 7, qui charge un fichier dans
  Neo4j.
- **Niveau 2 : Avancé** (modules 8 à 16). Les données liées, les listes de
  codes et les classifications, une requête sur plusieurs moteurs,
  l'historique, votre propre pipeline, les fichiers difficiles, et les
  modèles de langage. Il se termine par les projets de synthèse.
- **Niveau 3 : Parcours par moteur** (modules 17 à 23). Un module par
  moteur. Ils sont facultatifs : suivez ceux que vous utilisez. Chacun dit
  s'il demande un serveur, et quatre d'entre eux s'exécutent dans votre
  processus Python sans aucun serveur : NetworkX, pandas, la partie DuckDB
  de SQL, et RDF avec Oxigraph.
- **Niveau 4 : Sujets** (module 24). Une tâche chacun, facultatifs eux
  aussi. Le module 24 trouve les variables que deux jeux de données
  partagent, et montre comment lire un score d'appariement et choisir un
  seuil.

Les durées sont celles que donne chaque module : seul (en autonomie), ou en
classe avec un instructeur (avec instructeur).

| # | Module | En autonomie | Avec instructeur | Prérequis | Serveur |
| --- | --- | --- | --- | --- | --- |
| | **Niveau 1 : Fondements** | | | | |
| 1 | [Ce que sont les métadonnées DDI, et pourquoi un graphe](module-01-metadata-as-a-graph.md) | 30 min | 45 min | Aucun | Aucun |
| 2 | [Préparer votre environnement](module-02-setup.md) | 30 min | 45 min | 1 | Aucun |
| 3 | [Regarder avant de charger](module-03-look-before-you-load.md) | 30 min | 45 min | 2 | Aucun |
| 4 | [Nœuds, relations et identité](module-04-nodes-edges-identity.md) | 45 min | 60 min | 3 | Aucun |
| 5 | [Interroger le graphe en mémoire](module-05-query-in-memory.md) | 50 min | 65 min | 4 | Aucun |
| 6 | [Prouver que c'est juste : XSD et SHACL](module-06-validation.md) | 45 min | 60 min | 5 | Aucun |
| 7 | [Votre première base de données graphe : Neo4j](module-07-first-database.md) | 50 min | 70 min | 6 | Neo4j |
| | **Niveau 2 : Avancé** | | | | |
| 8 | [Données liées : le RDF à l'aller et au retour](module-08-linked-data.md) | 45 min | 60 min | 7 | Aucun |
| 9 | [Listes de codes et classifications : SKOS et XKOS](module-09-code-lists-skos-xkos.md) | 45 min | 60 min | 8 | Aucun |
| 10 | [Une requête, plusieurs moteurs](module-10-one-query-many-engines.md) | 45 min | 60 min | 9 | Aucun |
| 11 | [Rechargement, historique et différences](module-11-history-and-diffs.md) | 40 min | 55 min | 10 | Aucun |
| 12 | [Construire votre propre chaîne et votre lentille](module-12-your-own-pipeline.md) | 50 min | 65 min | 11 | Aucun |
| 13 | [Fichiers volumineux, mal formés ou douteux](module-13-big-broken-untrusted.md) | 50 min | 65 min | 12 | Aucun |
| 14 | [Ancrer un modèle de langage dans le graphe](module-14-grounding-a-model.md) | 40 min | 55 min | 13 | Aucun |
| 15 | [Donner à un modèle des outils sur le graphe](module-15-tools-over-the-graph.md) | 45 min | 60 min | 14 | Aucun |
| 16 | [Projets de synthèse](module-16-capstone.md) | 60 min | 80 min | 1–15 | Aucun |
| | **Niveau 3 : Parcours par moteur** (facultatifs) | | | | |
| 17 | [Neo4j en profondeur](module-17-neo4j-in-depth.md) | 60 min | 80 min | 7 | Neo4j |
| 18 | [NetworkX](module-18-networkx.md) | 40 min | 55 min | 5 | Aucun |
| 19 | [pandas](module-19-pandas.md) | 35 min | 50 min | 5 | Aucun |
| 20 | [SQL avec DuckDB et PostgreSQL](module-20-sql.md) | 50 min | 65 min | 10 | PostgreSQL, pour une partie |
| 21 | [RDF et SPARQL avec Oxigraph](module-21-rdf-sparql.md) | 45 min | 60 min | 8 | Aucun |
| 22 | [Gremlin](module-22-gremlin.md) | 40 min | 55 min | 7 | Gremlin |
| 23 | [Servir le graphe : HTTP et Arrow Flight](module-23-serve-the-graph.md) | 50 min | 65 min | 11 | Aucun |
| | **Niveau 4 : Sujets** (facultatifs) | | | | |
| 24 | [Trouver la même variable dans deux jeux de données](module-24-match-scores.md) | 45 min | 60 min | 11 | Aucun |

Chaque module commence par des **objectifs d'apprentissage** numérotés (O1,
O2, ...) : ce que vous saurez faire à la fin. Chaque exercice et chaque
question du quiz porte les objectifs qu'il travaille, par exemple
**Exercice 2 (O3)**. Chaque module se termine par une liste **Vérifiez vos
acquis**, une ligne par objectif. Cochez chaque ligne avant de passer à la
suite. Pour une ligne que vous ne pouvez pas cocher, refaites les exercices
qui portent cet objectif.

## Par où commencer ?

Choisissez la ligne qui vous ressemble le plus.

| Je suis... | Je commence au | Je peux survoler | Je passe plus de temps sur |
| --- | --- | --- | --- |
| Archiviste de données (connaît DDI, découvre les graphes) | Module 1 | Module 1 | Modules 3, 4 et 6, puis le module 8 pour les données liées |
| Méthodologiste d'enquête | Module 1 | Module 2 | Modules 4, 5 et 9 : questions, variables et listes de codes |
| Ingénieur de données | Module 2 | Modules 1 et 3 | Modules 7, 11 et 12, puis le parcours de votre moteur |
| Développeur qui construit sur ddigraph | Module 2 | Modules 1 et 3 | Modules 4, 10 et 12, puis les modules 13 et 23 |
| Analyste qui veut des tableaux ou des réseaux | Module 1 | Module 6 | Modules 4 et 5, puis les modules 18, 19 et 20 |

## Vue d'ensemble

Voici le processus que vous allez apprendre :

```mermaid
flowchart LR
    file["Fichier DDI<br>Codebook, Lifecycle ou CDI"] --> look["detect et preview"]
    look --> parse["ddigraph.ir.parse<br>le graphe en flux"]
    parse --> memory["lentille en mémoire<br>et ddigraph.query"]
    parse --> check["XSD et SHACL"]
    parse --> neo4j["Neo4j"]
    parse --> rdf["RDF et SPARQL"]
    parse --> others["NetworkX, pandas,<br>SQL, Gremlin"]
    parse --> store["le dépôt :<br>historique et différences"]
```

## Calendriers suggérés

Chaque total additionne les durées des modules, sans les pauses ni
l'installation.

| Format | Modules | Avec instructeur | En autonomie | Contenu |
| --- | --- | --- | --- | --- |
| Atelier d'une demi-journée | 1–4 | 3 h 15 | 2 h 15 | Ce qu'est DDI, l'installation, un premier regard sur un fichier, et le modèle de graphe |
| Atelier d'une journée | 1–7 | 6 h 30 | 4 h 40 | Tout le niveau 1, jusqu'à un premier chargement dans Neo4j |
| Formation intensive de trois jours | 1–16 | 15 h 50, environ 5 h 20 par jour | 11 h 40 | Les niveaux 1 et 2, avec le projet de synthèse |
| Journée des moteurs | au choix parmi 17–23 | jusqu'à 7 h 10 | jusqu'à 5 h 20 | Les parcours des moteurs que vous utilisez |
| En autonomie | 1–24, un module par séance | | 17 h 45 min | 24 séances de 30 à 60 min, environ 4 à 6 semaines |

## Installation

Le [module 2](module-02-setup.md) vous guide. En bref : installez ddigraph
avec les extras qu'utilise le cours, clonez le dépôt pour ses fichiers
d'exemple, et travaillez depuis la racine du clone. Docker exécute les
serveurs dont ont besoin le module 7 et certains parcours par moteur. Neo4j
Aura Free convient aussi.

## Ressources complémentaires

- [Guide de l'instructeur](instructor-guide.md) : calendriers, installation,
  et conseils pour chaque module
- [Aide-mémoire](cheat-sheet.md) : les commandes et les appels Python sur
  une page
- [Corrigés](answer-keys.md) : toutes les réponses sur une page, pour les
  instructeurs. Les apprenants peuvent plutôt ouvrir la réponse sous chaque
  exercice.
- [Guide de l'utilisateur](../user-guide/architecture.md) : le
  fonctionnement d'un chargement
- [Référence de la CLI](../reference/cli.md) : chaque commande et chaque
  option
- [Glossaire](../reference/glossary.md) : les termes qu'utilise le cours
