# Contribuer à ddigraph

Merci de votre intérêt pour ddigraph. Ce guide couvre tout ce qu'il faut pour commencer,
de la mise en place d'un environnement de développement jusqu'à la soumission d'une pull
request.

## Configuration du développement

### Prérequis

- Python 3.12 à 3.15
- Git, avec [Git LFS](https://git-lfs.com/) pour les fichiers de données de la démo
- [uv](https://docs.astral.sh/uv/)
- Docker, pour les tests sur serveur réel (facultatif)

### Cloner et installer

```bash
git clone https://github.com/pbisson44/ddigraph.git
cd ddigraph
uv sync --locked --extra dev --extra docs
```

uv prend ddigraph-core, le paquet du moteur Rust, dans ce dépôt (son
substitut en pur Python, dans `rust/fallback/`). Avec pip, nommez-le aussi :
`pip install ./rust/fallback -e ".[dev,docs]"`.

Cela installe ddigraph en mode éditable, avec deux extras que `pyproject.toml` énumère :

- **dev** : les outils (pytest, pytest-bdd, hypothesis, mypy, ruff, mutmut, pymarkdownlnt et
  les vérifications d'empaquetage) et la bibliothèque de chaque backend, pour que leurs
  tests tournent au lieu d'être sautés
- **docs** : Zensical et ses extensions Markdown, et textstat pour le seuil de lisibilité

### Vérifier l'installation

```bash
# Vérifier que la CLI fonctionne
ddigraph --help

# Vérifier que le paquet s'importe correctement
python -c "import ddigraph; print(ddigraph.__version__)"
```

---

## Exécuter les tests

La suite de tests emploie [pytest](https://docs.pytest.org/), avec la prise en charge de
l'asynchrone par [pytest-asyncio](https://github.com/pytest-dev/pytest-asyncio) :

```bash
# Lancer toute la suite de tests
pytest

# Avec une sortie détaillée
pytest -v

# Lancer un seul fichier de tests
pytest tests/test_config.py

# Lancer les tests dont le nom correspond à un motif
pytest -k "test_fragment"
```

Les tests sont configurés avec `asyncio_mode = "auto"` dans `pyproject.toml` : les
fonctions de test asynchrones sont détectées sans le décorateur `@pytest.mark.asyncio`.

### Tests sur serveur réel

Certains tests ne tournent que sur un serveur réel. Ils sont sautés tant
que vous n'en nommez pas un. Ils **vident aussi le serveur** : ne nommez
donc qu'un serveur jetable, jamais un serveur qui contient des données
utiles, comme votre instance Aura. Lancez des serveurs locaux avec
Docker :

```bash
docker run -d --name neo4j-test \
    -p 7474:7474 -p 7687:7687 \
    -e NEO4J_AUTH=neo4j/password \
    neo4j:5
docker run -d --name ddigraph-postgres -p 5432:5432 \
    -e POSTGRES_PASSWORD=postgres postgres:18
docker run -d --name ddigraph-gremlin -p 8182:8182 tinkerpop/gremlin-server:3.8.2
```

Nommez-les ensuite, puis lancez les tests :

=== "Bash"

    ```bash
    export DOCS_NEO4J_URI=bolt://localhost:7687
    export DOCS_POSTGRES_URI=postgresql://postgres:postgres@localhost:5432/postgres
    export GREMLIN_URL=ws://localhost:8182/gremlin
    pytest
    ```

=== "PowerShell"

    ```powershell
    $env:DOCS_NEO4J_URI = "bolt://localhost:7687"
    $env:DOCS_POSTGRES_URI = "postgresql://postgres:postgres@localhost:5432/postgres"
    $env:GREMLIN_URL = "ws://localhost:8182/gremlin"
    pytest
    ```

Les tests Neo4j se connectent en tant que `neo4j`, avec le mot de passe
`password`. `DOCS_NEO4J_AUTH=user/password` change cela.

Les tests ignorent vos propres réglages. Un fichier `.env` dans le dépôt,
ou des variables `DDIGRAPH_*` ou `NEO4J_*` dans votre shell, ne les
changent pas.

`DDIGRAPH_TEST_DUCKPGQ` peut nommer un fichier `duckpgq.duckdb_extension` local pour les
tests SQL/PGQ, qui sont sautés quand duckpgq ne se charge pas. `bash
scripts/live_smoke.sh` lance les vérifications de chargement réel du job docs-cypher de
la CI.

Un simple `pytest` laisse aussi de côté trois sortes de tests.
`pytest -m slow` lance les longues séries de tests par propriétés, et
`pytest -m bench` lance les mesures de performance.
`pytest tests/test_docs_examples.py -m curriculum` lance les exemples du
programme de formation, qui prennent quelques minutes ; le job docs-cypher
de la CI les lance, avec les serveurs dont certains ont besoin.

---

## Vérification et formatage du code

ddigraph emploie [ruff](https://docs.astral.sh/ruff/) pour la vérification et le formatage :

```bash
# Chercher les erreurs de style, docstrings comprises
ruff check .

# Corriger automatiquement ce qui peut l'être
ruff check . --fix

# Formater le code
ruff format .

# Vérifier le formatage sans modifier les fichiers
ruff format . --check
```

### Configuration de ruff

Le projet est configuré dans `pyproject.toml` :

- **Longueur de ligne** : 100 caractères
- **Version cible** : Python 3.12
- **Style des guillemets** : guillemets doubles
- **Indentation** : espaces
- **Fin de ligne** : LF
- **Règles** : E, F, I, B, UP, RUF, D (docstrings), N (noms), C90 (complexité d'au plus 15)
  et BLE (pas de `except Exception` aveugle)
- **Convention des docstrings** : Google (par les règles pydocstyle de ruff)

Les fichiers Markdown sont vérifiés en Python eux aussi, avec
[pymarkdownlnt](https://github.com/jackdewinter/pymarkdown) et les règles de
`.pymarkdown.json` :

```bash
pymarkdown --config .pymarkdown.json scan $(git ls-files '*.md')   # ou : make lint-md
```

---

## Vérification des types

ddigraph emploie la vérification de types stricte de [mypy](https://mypy-lang.org/), pour
chaque plateforme qu'il prend en charge :

```bash
mypy .
mypy . --platform win32
mypy . --platform darwin
```

La configuration mypy de `pyproject.toml` active :

- `strict = true` -- tous les indicateurs de rigueur optionnels
- `warn_unreachable = true` -- signale le code mort
- `plugins = ["pydantic.mypy"]` -- validation des modèles pydantic
- `namespace_packages = true` -- prise en charge de la disposition `src/`

Tout nouveau code doit passer mypy en mode strict. Employez les imports `TYPE_CHECKING` et
`from __future__ import annotations` pour les références anticipées.

---

## Documentation

Le site de documentation est construit avec [Zensical](https://zensical.org/), en anglais
et en français. Chaque langue a sa propre construction :

- `zensical.toml` construit `docs/en` dans `site/` ;
- `zensical.fr.toml` construit `docs/fr` dans `site/fr`.

Les deux fichiers ne diffèrent que par leurs textes français et leurs chemins : modifiez-les
ensemble. `tests/test_docs_config.py` vérifie qu'ils concordent, et que les deux langues ont
les mêmes pages.

### Aperçu local

```bash
zensical serve -f zensical.toml
```

Cela lance un serveur local sur `http://localhost:8000/ddigraph/`, avec rechargement
automatique, pour les pages anglaises. Passez `-f zensical.fr.toml` pour les pages françaises.

Pour construire les deux langues comme la CI, lancez `bash scripts/build_docs.sh`. La
construction est stricte : un lien cassé la fait échouer.

### Structure de la documentation

```text
docs/
  en/                     # documentation anglaise
    index.md
    getting-started/
    user-guide/
    backends/
    reference/
    advanced/
    project/
  fr/                     # documentation française
    ...
```

### Consignes de rédaction

- Employez les [blocs d'avertissement](https://zensical.org/docs/authoring/admonitions/)
  (`!!! tip`, `!!! warning`, etc.) pour les encadrés
- Employez les [onglets](https://zensical.org/docs/authoring/content-tabs/)
  (`=== "Nom de l'onglet"`) pour les exemples à plusieurs variantes
- Employez les [diagrammes Mermaid](https://zensical.org/docs/authoring/diagrams/)
  pour illustrer l'architecture et les flux
- Gardez les exemples de code prêts à copier et testés
- Reliez les pages voisines par des liens Markdown relatifs

---

## Versions

Une version part quand un changement de numéro de version arrive sur `main` dans
`pbisson44/ddigraph`. `publish.yml` l'étiquette alors, publie ddigraph et ddigraph-core sur
PyPI par Trusted Publishing, et écrit les notes de version GitHub à partir de
`CHANGELOG.md`. La page [Assurance qualité](quality.md) donne la liste de contrôle d'une
version.

La CI vérifie la distribution source de chaque pull request : `python -m build --sdist`,
puis `python scripts/check_sdist.py dist/`, qui échoue s'il manque un fichier dont une
construction a besoin.

---

## Processus de pull request

### Avant de commencer

1. Consultez le [suivi des tickets](https://github.com/pbisson44/ddigraph/issues) pour les
   tickets ou discussions qui touchent votre changement.
2. Pour un grand changement ou une nouvelle fonctionnalité, ouvrez d'abord un ticket pour
   discuter de l'approche.

### Créer une pull request

1. **Forkez et créez une branche** : partez de `main` :

    ```bash
    git checkout -b feature/my-improvement
    ```

2. **Faites vos modifications** : code, tests et documentation.

3. **Lancez les vérifications de la CI**, dans son ordre (`--fast` saute la vérification
   du Markdown et la construction de la documentation) :

    ```bash
    bash scripts/ci_local.sh --fast   # ou : make check
    ```

4. **Rédigez des messages de commit clairs** : expliquez le *pourquoi*, pas seulement le
   *quoi*.

5. **Poussez et ouvrez une PR** contre `main`. Dites ce que fait le changement et
   pourquoi, comment vous l'avez testé, et ce qu'il casse ou demande de migrer.

### Liste de contrôle de la revue

Chaque pull request doit satisfaire :

- [ ] `bash scripts/ci_local.sh` passe
- [ ] Les nouvelles fonctionnalités ont des tests : des tests unitaires, et un scénario
      Gherkin pour un comportement visible de l'utilisateur
- [ ] La documentation suit les changements de comportement, en anglais et en français
- [ ] `CHANGELOG.md` a une entrée pour un changement visible de l'utilisateur
- [ ] Aucun secret ni identifiant dans les fichiers commités

---

## Conventions de code

### Style

- **Formateur** : ruff, avec guillemets doubles, lignes de 100 caractères et indentation par
  espaces
- **Imports** : triés par ruff (compatible isort), avec `ddigraph` comme paquet interne
- **Annotations de types** : obligatoires sur toutes les fonctions et méthodes publiques
  (mypy strict)
- **Docstrings** : style Google pour les API publiques

### Le synchrone d'abord

Les chargements, les lentilles et l'amorçage sont synchrones, et prennent un
`neo4j.Driver` synchrone. Les points d'entrée asynchrones, `ddigraph.aload()` et
`ddigraph.abootstrap()`, lancent le code synchrone dans un fil de travail. Suivez le même
modèle pour du nouveau code :

```python
import asyncio

from neo4j import Driver


def count_nodes(driver: Driver) -> int:
    records, _, _ = driver.execute_query("MATCH (n:DDINode) RETURN count(n) AS nodes")
    return int(records[0]["nodes"])


async def acount_nodes(driver: Driver) -> int:
    return await asyncio.to_thread(count_nodes, driver)
```

### Gestion des erreurs

- Levez `ValueError` pour une entrée utilisateur invalide (chemins de fichiers, identifiants
  de jeux de données, configuration)
- Levez `ValueError` pour un flux que refuse la spécification de correspondance, avant que
  quoi que ce soit de son lot soit écrit
- Employez la journalisation structurée (`get_logger(__name__)`) pour les messages
  d'exploitation
- N'avalez jamais une exception en silence

---

## Le moteur Rust

ddigraph dépend de `ddigraph-core`, son moteur Rust, à sa propre version. Dans ce dépôt,
`[tool.uv.sources]` le fait pointer vers le substitut en pur Python de `rust/fallback/` :
`uv sync` n'a donc pas besoin de Rust, chaque fichier est lu avec lxml, et les tests qui
demandent le moteur compilé sont sautés. Pour les lancer, construisez le moteur par-dessus
le substitut, puis lancez avec `--no-sync`, car `uv run` remettrait le substitut :

```bash
uv pip install --reinstall-package ddigraph-core ./rust
uv run --no-sync pytest
```

`rust/README.md` couvre les vérifications propres au moteur (cargo fmt, clippy, test) et le
bac à sable WebAssembly. Voir aussi la page [Moteur Rust](../advanced/rust-engine.md).

---

## Le métamodèle

Le métamodèle dit ce que contiennent les modèles DDI officiels : un fichier YAML par
variante, dans `src/ddigraph/mm/model/`. `scripts/build_metamodel.py` le construit à partir
des XSD fournis et, pour DDI-CDI, de l'ontologie OWL. Aucun autre code ne lit les XSD : le
générateur de code et `scripts/xsd_coverage.py` lisent le modèle.

Les fichiers sont un sous-ensemble de [LinkML](https://linkml.io/) 1.x : des classes avec
`is_a`, `abstract` et `attributes`, et des énumérations. `src/ddigraph/mm/model.py` décrit
ce sous-ensemble et les faits que ddigraph ajoute en annotations. La construction écrit les
fichiers ; ne les modifiez pas à la main.

Après un changement des XSD fournis (`python scripts/update_schemas.py`), reconstruisez le
modèle, puis les tables :

```bash
make schemas
# ou, dans cet ordre :
python scripts/build_metamodel.py
python scripts/generate_schema_definitions.py
python scripts/generate_rust_tables.py
python scripts/generate_metamodel_docs.py
```

`python scripts/build_metamodel.py --check` échoue quand un fichier du modèle n'est pas à
jour. Le `--check` du générateur échoue quand les tables viennent d'autres fichiers du
modèle, car les tables gardent l'empreinte du modèle. Les modèles `lifecycle4` et `cdi11`
(DDI-Lifecycle 4.0 et DDI-CDI 1.1) sont expérimentaux. `generate_rust_tables.py` écrit
les tables du moteur Rust, et `generate_metamodel_docs.py` le tableau de la
[page du métamodèle](../reference/metamodel.md). Le `--check` de chaque script tourne dans
la CI et dans pre-commit.

`make check-metamodel` (`python scripts/check_metamodel.py`) demande à LinkML si les
fichiers sont du LinkML valide. Il lance `linkml-lint`, `gen-yaml`, `gen-shacl` et
`gen-owl` sur chaque fichier, avec `uvx` et LinkML 1.12.1, et échoue si l'un d'eux
signale une erreur. Il faut [uv](https://docs.astral.sh/uv/) et le réseau, et il prend
quelques minutes : la CI ne le lance donc pas. Lancez-le après un changement de
`scripts/build_metamodel.py` ou de `src/ddigraph/mm/model.py`, après avoir reconstruit le
modèle à partir de nouveaux XSD, et avant une version.

## Ajouter de nouveaux types d'entités DDI

La spécification de correspondance est le seul endroit où le modèle du graphe est écrit.
Pour prendre en charge un nouveau type d'élément DDI :

1. **Ajoutez l'étiquette** à la spécification, dans le fichier TOML de sa variante, sous
   `src/ddigraph/mm/overlay/` (`codebook.toml`, `lifecycle.toml` ou `cdi.toml`).
   `system.toml` explique le format :

    ```toml
    [flavors.codebook.labels.MyNewEntity]
    role = "my_new_entity"      # son rôle sous son parent, pour un élément sans ID
    indexes = ["name"]
    properties.description = "text"
    ```

2. **Ajoutez ses relations** : si la nouvelle étiquette se relie à des types existants,
   ajoutez une entrée `[[relationships]]` avec ses `types`, `start` et `end`, et
   `ordered = true` quand l'ordre des références compte.

3. **Régénérez** : lancez `make schemas` pour régénérer
   `src/ddigraph/schema/_generated/model.py` et les tables du moteur Rust, et
   `make vocabulary` pour le vocabulaire RDF. Ne modifiez jamais `_generated/` à la main.
   `tests/test_metamodel.py` vérifie que la nouvelle étiquette est une classe du
   [métamodèle](#le-metamodele) et que ses relations y correspondent.

4. **Apprenez-le au frontal** : le frontal DDI-L lit tout élément dont la balise a une
   étiquette dans la spécification ; un nouvel élément `*Reference` demande une entrée dans
   `REFERENCE_TYPES`, dans `src/ddigraph/ir/lifecycle.py`. Le frontal Codebook associe les
   balises aux étiquettes dans `_LABELS`, dans `src/ddigraph/ir/codebook.py`.

5. **Écrivez des tests** : couvrez l'analyse et un aller-retour par une lentille. Régénérez
   les instantanés de l'IR avec `REGEN=1 python -m pytest tests/test_conform.py -k snapshot`,
   et vérifiez que `python scripts/xsd_coverage.py --structural --structural-threshold 100`
   passe toujours.

6. **Mettez à jour la documentation** : décrivez la nouvelle entité dans le modèle des
   relations et les pages de référence, en anglais et en français.

---

## Ajouter de nouveaux backends de graphe

Les backends livrés (`write_gremlin`, `to_networkx` et `to_dataframes`) sont de simples
fonctions placées dans `src/ddigraph/backends/`. Chacune lit l'IR du graphe que produit
`graph_chunks()`. Ce flux accepte toutes les variantes de DDI ainsi que le RDF. Suivez le
même modèle pour un nouveau backend :

```python
"""Écrire le graphe dans MyBackend."""

from __future__ import annotations

from typing import Any

from ddigraph import urn
from ddigraph.backends import GraphSource, graph_chunks


def write_mybackend(client: Any, source: GraphSource, *, chunk_size: int = 200) -> int:
    """Insérer ou mettre à jour une source DDI ou RDF dans MyBackend.

    Args:
        client: Un client MyBackend connecté.
        source: Un chemin XML DDI, un chemin RDF, ou un itérable de lots.
        chunk_size: Nœuds par lot lu en flux.

    Returns:
        Le nombre de nœuds écrits.

    Raises:
        ImportError: Si ``mybackend`` n'est pas installé.
    """
    try:
        import mybackend  # noqa: F401  (l'extra optionnel)
    except ImportError as exc:
        raise ImportError('MyBackend demande : pip install "ddigraph[mybackend]"') from exc

    nodes = 0
    for chunk in graph_chunks(source, chunk_size=chunk_size):
        for node in chunk.nodes:
            identity = urn.text(node.identity)
            client.upsert_node(node.label, node.key, {"identity": identity, **node.properties})
            nodes += 1
        # Une relation arrive après ses deux extrémités : on peut l'écrire tout de suite.
        for rel in chunk.relationships:
            client.upsert_edge(rel.type, rel.start, rel.end, rel.properties)
    return nodes
```

Un nœud est un `Node`, de `ddigraph.ir.model`, avec `key`, `label`, `identity` et
`properties`. Une relation est un `Relationship`, avec `type`, `start`, `end`, `ordinal`,
`resolution` et `properties` ; `start` et `end` sont des clés de nœud. On les lit comme des
attributs, pas comme des clés.

Une lentille (lens) est le point d'extension plus complet : une classe qui sait aussi
purger un jeu de données et relire le graphe. La page
[Adaptateurs personnalisés](../user-guide/adapter.md) montre comment en écrire une.

### Consignes d'implémentation

1. **Opérations par lots** : écrivez chaque lot en un seul envoi.
2. **Écritures idempotentes** : fusionnez chaque nœud sur sa `key`, et chaque relation sur
   ses extrémités, son type et son `ordinal`, pour qu'un rechargement ou une relance ne
   change rien.
3. **Nœuds provisoires** : un nœud dont `unresolved` est rempli est un nœud provisoire. Ne
   le laissez jamais écraser un nœud stocké.
4. **Livrez-le comme module** : placez le convertisseur dans `src/ddigraph/backends/`,
   importez sa dépendance à la demande, et déclarez-la comme extra (voir
   `tests/test_extras_lazy_imports.py`).
5. **Ajoutez une page de documentation** : créez `docs/en/backends/mybackend.md` et sa
   jumelle française, avec un exemple `<!-- runnable -->` pour que les tests de la
   documentation l'exécutent.

Consultez [Adaptateurs personnalisés](../user-guide/adapter.md) pour des exemples de
lentilles, et les modules livrés dans `src/ddigraph/backends/` et `src/ddigraph/lens/` pour
du code qui fonctionne.

---

## Signaler des problèmes

Quand vous ouvrez un ticket, indiquez :

- **Version de ddigraph** : la sortie de `ddigraph version` ou de
  `python -c "import ddigraph; print(ddigraph.__version__)"`
- **Version de Python** : la sortie de `python --version`
- **Système d'exploitation** : par exemple Ubuntu 22.04, macOS 14, Windows 11
- **Version de Neo4j** (si applicable) : par exemple Neo4j 5.x Community/Enterprise
- **Étapes de reproduction** : les commandes ou le code minimaux qui déclenchent le
  problème
- **Comportement attendu et observé** : ce que vous attendiez et ce qui s'est passé
- **Trace d'erreur complète** : toute la pile d'appels, pas seulement la dernière ligne
- **Détails du fichier DDI** (si applicable) : format (Codebook/Lifecycle/CDI), taille
  approximative, et si vous pouvez partager le fichier ou un extrait réduit

!!! tip "Exemple minimal reproductible"
    Si votre problème touche un fichier DDI précis, réduisez-le au plus petit extrait XML
    qui déclenche encore le problème. Cela accélère beaucoup le diagnostic.

---

## Licence

ddigraph est publié sous la [licence MIT](https://github.com/pbisson44/ddigraph/blob/main/LICENSE).
En contribuant, vous acceptez que vos contributions soient publiées sous les mêmes
conditions.

---

Consultez la [FAQ](faq.md) pour les questions fréquentes et le
[journal des modifications](changelog.md) pour l'historique des versions.
