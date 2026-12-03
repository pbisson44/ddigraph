---
description: >-
  Comment ddigraph vérifie sa qualité : les contrôles qu'un changement
  passe, leurs seuils, les sortes de tests, les tests par mutation, la règle
  de nommage, les mesures, et la liste de contrôle d'une version.
---

# Assurance qualité

Cette page dit comment ddigraph vérifie chaque changement. Elle énumère les
contrôles, ce que chacun exige, et comment les lancer vous-même. Elle finit
par les mesures et la liste de contrôle d'une version.

---

## Les contrôles

Un changement passe les mêmes vérifications à quatre étapes. Chaque étape
lance ce que lançait la précédente, et davantage.

| Étape | Où | Ce qui tourne |
| --- | --- | --- |
| Commit | pre-commit (`pre-commit install`) | ruff, la vérification du Markdown, et les vérifications des fichiers générés |
| Pull request | `ci.yml`, Linux, Python 3.12 et 3.15 | Toutes les vérifications ci-dessous, la suite de tests avec la couverture, et les tests sur serveur réel avec Neo4j 5, PostgreSQL 18 et Gremlin |
| `main` | `ci.yml` | La même chose sous Python 3.12, 3.13, 3.14 et 3.15, et sous Windows |
| Version | `publish.yml` | La suite sous chaque Python, puis les vérifications des paquets : twine, pyroma et check-manifest |

`bash scripts/ci_local.sh` (ou `make check`, qui ajoute `--fast`) lance sur
votre machine les vérifications d'une pull request, dans l'ordre de la CI.
Voir [Contribuer](contributing.md) pour l'installation.

---

## Seuils

| Vérification | Seuil | Outil |
| --- | --- | --- |
| Style | Aucun signalement | ruff : `E`, `F`, `I`, `B`, `UP`, `RUF`, `D`, `N`, `C90`, `BLE` et `PLC2701` |
| Formatage | Aucun changement | `ruff format` |
| Types | Aucune erreur, en mode strict, pour Linux, Windows et macOS | mypy |
| Couverture des tests | Au moins 95 %, lignes et branches ensemble | pytest-cov |
| Complexité | Au plus 15 par fonction, hors la dette connue plus bas | ruff `C901` |
| Couverture des XSD | Chaque élément du périmètre de chaque variante | `scripts/xsd_coverage.py` |
| Documentation anglaise | Niveau 10 ou moins | `scripts/check_readability.py` |
| Markdown | Aucun signalement | pymarkdownlnt, avec `.pymarkdown.json` |
| Exemples de la documentation | Chaque exemple exécutable s'exécute et affiche la sortie que montre sa page ; ceux du programme de formation s'exécutent une fois, dans le job docs-cypher (`-m curriculum`) | `tests/test_docs_examples.py` |
| Cypher de la documentation et de la démo | Chaque instruction se planifie sur Neo4j 5 | `tests/test_docs_lint.py`, `tests/test_demo_cypher.py` |
| Fichiers générés | Égaux à ce qu'écrit leur script | le `--check` de chaque générateur |
| Distribution source | Contient ce dont une construction a besoin | `scripts/check_sdist.py` |

---

## Tests

ddigraph a trois sortes de tests.

- **Les tests unitaires** (`tests/test_*.py`) vérifient un module ou un
  comportement à la fois, sur de vrais fichiers DDI de `tests/fixtures/`.
  Là où les données ont une structure, Hypothesis les tire ;
  `pytest -m slow` lance ses longues séries.
- **Les scénarios Gherkin** (`tests/bdd/features/*.feature`) décrivent ce
  que voit un utilisateur, en anglais simple : détecter et prévisualiser un
  fichier, l'exporter, l'interroger en mémoire, l'historique de l'entrepôt,
  les réglages de connexion, et le XML dangereux. pytest-bdd les lance dans
  la suite normale. Un nouveau comportement visible de l'utilisateur reçoit
  un scénario.
- **Les tests sur serveur réel** tournent contre des serveurs Neo4j,
  PostgreSQL et Gremlin. Ils sont sautés tant que vous ne nommez pas de
  serveur, et ils le vident. [Contribuer](contributing.md#tests-sur-serveur-reel)
  donne les commandes.

Aucun test unitaire n'emploie le réseau. Les tests ignorent aussi votre
propre fichier `.env` et vos variables `DDIGRAPH_*` et `NEO4J_*`.

---

## Tests par mutation

La couverture dit qu'une ligne a tourné. Les tests par mutation disent si
un test remarquerait que la ligne est fausse. mutmut modifie le code d'une
petite façon à la fois, comme un `<` en `<=`, et lance les tests qui
l'atteignent. Un changement qu'aucun test ne remarque est un mutant qui a
survécu.

Ils couvrent les modules où les tests sont le seul garde-fou : le
vocabulaire, l'écriture et la lecture RDF, la vue du graphe, l'identité des
nœuds (`urn`), la lentille en mémoire, et le modèle de requête et son
évaluateur. Les instantanés et le seuil de couverture des XSD gardent
plutôt les analyseurs. `[tool.mutmut]` dans `pyproject.toml` fixe le
périmètre.

Lancez `make mutation` sous Linux, macOS ou WSL, et `make mutation-results`
pour lister les mutants qui ont survécu. Sur GitHub, lancez à la main le
workflow « Mutation testing » ; il écrit le score de chaque module dans le
résumé de l'exécution. Ce n'est pas un contrôle bloquant, car une
exécution complète prend longtemps.

Scores du 22 novembre 2026, sur 1 710 mutants :

| Module | Score | Survivants |
| --- | --- | --- |
| Tous | 88,9 % | 190 |
| `ddigraph.lens.memory` | 95,7 % | 24 sur 563 |
| `ddigraph.query.evaluate` | 95,1 % | 16 sur 328 |
| `ddigraph.query.model` | 91,6 % | 32 sur 382 |
| `ddigraph.urn` | 87,4 % | 18 sur 143 |
| `ddigraph.rdf.vocabulary` | 77,2 % | 21 sur 92 |
| `ddigraph.graph.view` | 67,3 % | 17 sur 52 |
| `ddigraph.rdf.reader` | 63,1 % | 45 sur 122 |
| `ddigraph.rdf.writer` | 39,3 % | 17 sur 28 |

La plupart des mutants qui survivent ne changent que le texte d'un
message, qu'aucun test ne devrait figer, ou ne changent rien, comme
`quote(x, safe="XXXX")`, qui encode pareil. L'exécution qui a donné ces
scores a trouvé deux vrais trous, que des tests couvrent maintenant : un
élément de liste JSON-LD qui nomme un contexte à récupérer, et un
`dataset_id` que l'écriture RDF ignorait.

---

## Nommage

- Un module dont aucune partie du chemin ne commence par `_` est public.
  Son `__all__` énumère ses noms publics, et chaque classe ou fonction qu'il
  définit sans `_` initial en fait partie. `tests/test_naming.py` le
  vérifie.
- Un `_` initial veut dire interne au paquet ddigraph. Les modules du
  paquet peuvent partager un tel nom, mais rien hors du paquet ne peut
  l'importer. La règle `PLC2701` de ruff le vérifie. Les tests le peuvent,
  et aussi les scripts qui construisent les tables générées.
- Un module dont le nom commence par `_`, comme `ir/_rust.py`, est interne
  en entier, donc ses noms n'ont pas besoin de `_`.
- Les constantes sont en `MAJUSCULES`, les classes en `CapWords`, et le
  reste en `snake_case`. Les règles `N` de ruff le vérifient.

---

## Mesures

`make quality` (`scripts/quality_report.py`) affiche les mesures dans un
tableau : la couverture, la complexité, l'API publique, la couverture des
XSD et les scores de mutation. Avec `--tests`, il compte aussi les tests.
Le job Linux 3.12 de la CI ajoute ce tableau au résumé de chaque exécution.

Mesuré le 22 novembre 2026, avant la version 0.6.0 :

| Mesure | Valeur |
| --- | --- |
| Tests collectés | 6 765, dont 14 scénarios Gherkin |
| Couverture des lignes | 98,42 % |
| Couverture des branches | 96,75 % |
| Fonctions de complexité supérieure à 10 | 21 |
| Fonctions de complexité supérieure à 15 | 8, la dette connue plus bas |
| Modules publics | 65, avec 493 noms publics |
| Couverture des XSD | 100 % : 189 éléments DDI-L, 73 DDI-C et 210 DDI-CDI |

---

## Dette connue

Ces fonctions dépassent une complexité de 15. Chacune est marquée
`noqa: C901`, pour qu'aucune nouvelle fonction ne la dépasse.

| Fonction | Complexité |
| --- | --- |
| `ddigraph.query.sql._compile` | 27 |
| `ddigraph.server.create_app` | 25 |
| `ddigraph.lens.neo4j` (`_repairs`) | 24 |
| `ddigraph.query.model._check` | 22 |
| `ddigraph.api._load` | 19 |
| `ddigraph.cli._validate_command` | 18 |
| `ddigraph.query.cypher.to_cypher` | 17 |
| `ddigraph.bench` (`_run`) | 16 |

C'est aussi le cas de trois fonctions de la démo et d'une de
`scripts/generate_rust_tables.py`.

Quelques clauses `except Exception` restent, chacune marquée
`noqa: BLE001` avec sa raison. Chacune fait d'un échec un résultat qu'elle
signale : une constatation de l'outil de conformité, un élément que l'audit
de couverture des XSD marque comme manquant, un état non disponible, ou une
erreur que le flux lève plus tard.

---

## Liste de contrôle d'une version

1. Chaque contrôle est vert sur `main`, Windows compris.
2. `CHANGELOG.md` a la section de la version. Tout ce qu'un utilisateur
   doit changer est dans sa partie Upgrading, et le
   [guide de passage](upgrading.md) le couvre dans les deux langues.
3. Changez le numéro de version dans `pyproject.toml`, `rust/Cargo.toml` et
   `rust/fallback/pyproject.toml`, et l'épinglage `ddigraph-core==` ;
   `tests/test_versions.py` vérifie qu'ils concordent. Lancez `uv lock`.
4. Lancez `make check-metamodel`, qui a besoin du réseau, et une exécution
   des tests par mutation, et mettez à jour les scores de cette page.
5. Fusionnez sur `main` dans `pbisson44/ddigraph`. `publish.yml` étiquette
   alors la version, publie les deux paquets sur PyPI par Trusted
   Publishing, écrit les notes de version à partir du journal des
   modifications, et déploie la documentation.
6. Vérifiez la version sur PyPI et sur le site de la documentation.
