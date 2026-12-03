---
description: >-
  Module 2 du cours ddigraph : installer ddigraph avec pip ou uv, cloner le
  dépôt pour ses fichiers d'exemple, vérifier l'installation, et indiquer à
  ddigraph où se trouve Neo4j.
---

# Module 2 : Préparer votre environnement

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Installer ddigraph avec pip, avec les extras qu'emploie ce cours, ou depuis un clone avec uv.
    - **O2.** Cloner le dépôt et travailler depuis sa racine, pour que les chemins `tests/fixtures/...` fonctionnent.
    - **O3.** Vérifier l'installation avec `ddigraph version` et `ddigraph detect`.
    - **O4.** Indiquer à ddigraph où se trouve Neo4j avec `DDIGRAPH_NEO4J_URI`, `DDIGRAPH_NEO4J_USER` et `DDIGRAPH_NEO4J_PASSWORD`, en Bash, en PowerShell ou dans un fichier `.env`.
    - **O5.** Démarrer les serveurs qu'emploient les modules suivants : Neo4j 5 dans Docker ou sur Aura Free, PostgreSQL 18 et Gremlin Server 3.8.2.

**Prérequis :** [Module 1](module-01-metadata-as-a-graph.md)

**Durée :** 30 min en autonomie / 45 min avec instructeur.

**Besoins :** Aucun serveur. Docker ou un compte gratuit Neo4j Aura est facultatif ici, et nécessaire à partir du [module 7](module-07-first-database.md).

**Nouveau dans ce module :** `pip install "ddigraph[...]"`, `uv sync`, `ddigraph version`, `DDIGRAPH_NEO4J_URI`, `.env`, `docker run`

---

## 1. Ce qu'il vous faut

Il vous faut trois choses sur votre ordinateur :

- **Python 3.12 à 3.15.** ddigraph s'exécute dans Python.
- **Git**, pour copier les fichiers d'exemple du cours.
- **Un terminal** : Terminal sous macOS, un shell sous Linux, ou
  PowerShell sous Windows.

Vérifiez que votre Python est assez récent :

<!-- runnable -->

```bash
python -c "import sys; print(sys.version_info >= (3, 12))"
```

Résultat attendu :

<!-- output -->

```text
True
```

`False` veut dire que votre Python est trop ancien. Installez-en un plus
récent depuis <https://www.python.org/downloads/>. Sur certains systèmes,
la commande s'appelle `python3` et non `python`.

**Docker** est facultatif. Les modules suivants s'en servent pour faire
tourner des serveurs de bases de données sur votre ordinateur. Vous n'en
aurez pas besoin avant le [module 7](module-07-first-database.md).

---

## 2. Cloner le dépôt

Le cours lit de petits fichiers DDI d'exemple qui se trouvent dans le dépôt
de ddigraph, dans `tests/fixtures/`. **Cloner**, c'est copier le dépôt sur
votre ordinateur avec Git :

```bash
git clone https://github.com/pbisson44/ddigraph.git
cd ddigraph
```

Toutes les commandes du cours se lancent depuis ce dossier, la **racine**
du dépôt. Un chemin comme `tests/fixtures/lfs_codebook.xml` est
**relatif** : il part du dossier où vous vous trouvez. Listez les fichiers
d'exemple pour vérifier que vous êtes au bon endroit :

<!-- runnable -->

```bash
ls tests/fixtures/*.xml
```

Résultat attendu :

<!-- output -->

```text
tests/fixtures/cdi_correspondence.xml
tests/fixtures/cdi_inherited_endpoints.xml
tests/fixtures/cdi_sample.xml
tests/fixtures/cdi_valid_minimal.xml
tests/fixtures/codebook_sample.xml
tests/fixtures/fragment_instance.xml
tests/fixtures/ir_cdi_valid.xml
tests/fixtures/lfs_cdi.xml
tests/fixtures/lfs_codebook.xml
tests/fixtures/lfs_correspondence.xml
tests/fixtures/lfs_lifecycle.xml
tests/fixtures/reusable_fragments.xml
```

Si `ls` dit que le fichier n'existe pas, vous êtes dans un autre dossier.
Faites `cd` vers le dossier que `git clone` a créé.

Les quatre fichiers dont le nom commence par `lfs_` contiennent l'enquête
d'exemple du cours, l'Enquête sur la population active du
[module 1](module-01-metadata-as-a-graph.md) :

| Fichier | Ce qu'il contient |
| ------- | ----------------- |
| `lfs_codebook.xml` | L'enquête en DDI-Codebook : son fichier de données, 7 variables, leurs questions et leurs catégories. |
| `lfs_lifecycle.xml` | L'enquête en DDI-Lifecycle : le questionnaire et ses branchements, 8 questions, 6 listes de codes et 7 variables. |
| `lfs_cdi.xml` | Les 7 variables et les 5 listes de codes de l'enquête en DDI-CDI. |
| `lfs_correspondence.xml` | Deux correspondances en DDI-CDI : des groupes d'âge de l'enquête vers des groupes plus larges, et des niveaux de scolarité de la CITE 1997 vers ceux de la CITE 2011, sa version plus récente. |

La plupart des exemples utilisent ces quatre fichiers. Les autres sont de
petits fichiers de test. Chacun est fait pour montrer un cas étrange, comme
une référence cassée, et les modules qui les utilisent le disent.

---

## 3. Installer ddigraph

Choisissez l'une des deux méthodes. Les deux donnent la même commande
`ddigraph` et le même paquet Python.

### Avec pip, dans un environnement virtuel

Un **environnement virtuel** est une copie privée de Python pour un projet,
pour que ses paquets n'entrent pas en conflit avec ceux des autres. Créez-en
un à la racine du dépôt, puis activez-le :

=== "Bash"

    ```bash
    python -m venv .venv
    source .venv/bin/activate
    ```

=== "PowerShell"

    ```powershell
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    ```

Votre invite commence maintenant par `(.venv)`. Installez ddigraph avec les
extras qu'emploie le cours. Un **extra** est une partie facultative d'un
paquet, nommée entre crochets. Gardez les guillemets : certains shells
lisent les crochets comme un motif.

```bash
# Modules 1 à 7 : le paquet de base et la validation SHACL
pip install "ddigraph[shacl]"

# Tout le cours : chaque moteur (NetworkX, pandas, Oxigraph, SQL, Gremlin, Arrow, l'API)
pip install "ddigraph[all]"
```

L'installation de base contient déjà le pilote Neo4j. L'extra `shacl`
ajoute rdflib et pyshacl, qu'utilise le [module 6](module-06-validation.md).
`all` ajoute tous les autres moteurs, pour les modules suivants. Sous
Python 3.15, `all` laisse de côté DuckDB, qui n'a pas encore de version
pour lui. La page [Installation](../getting-started/installation.md) décrit
chaque extra.

### Depuis le clone, avec uv

[uv](https://docs.astral.sh/uv/) est un gestionnaire de paquets Python
rapide. Il peut installer ddigraph à partir des fichiers clonés, avec les
versions exactes que le projet teste :

```bash
uv sync --locked --extra all
source .venv/bin/activate
```

Sous Windows, activez l'environnement avec `.venv\Scripts\Activate.ps1`.
Vous pouvez aussi sauter cette étape et placer `uv run` devant chaque
commande, comme dans `uv run ddigraph version`.

---

## 4. Vérifier l'installation

Demandez sa version à ddigraph :

<!-- runnable -->

```bash
ddigraph version
```

Résultat attendu (une version plus récente affiche un numéro plus élevé) :

<!-- output -->

```text
0.6.0
```

Puis lisez un fichier d'exemple, comme au [module 1](module-01-metadata-as-a-graph.md) :

<!-- runnable -->

```bash
ddigraph detect tests/fixtures/lfs_codebook.xml
```

Résultat attendu (votre chemin sera différent) :

<!-- output -->

```text
Format: codebook
File: .../tests/fixtures/lfs_codebook.xml
```

La même vérification depuis Python :

<!-- runnable -->

```python
import ddigraph

print(ddigraph.__version__)
print(ddigraph.detect("tests/fixtures/lfs_codebook.xml"))
```

Résultat attendu :

<!-- output -->

```text
0.6.0
codebook
```

Si vous voyez `command not found` ou `No module named 'ddigraph'`,
l'environnement virtuel n'est pas activé dans ce terminal. Relancez la
ligne `activate`.

---

## 5. Indiquer à ddigraph où se trouve Neo4j

À partir du module 7, ddigraph écrit dans **Neo4j**, une base de données
graphe. Il trouve le serveur grâce à trois **variables d'environnement** :
des valeurs nommées que votre shell transmet à chaque programme qu'il
lance.

| Variable | Ce qu'elle contient | Pour un Neo4j local dans Docker |
| -------- | ------------------- | ------------------------------- |
| `DDIGRAPH_NEO4J_URI` | L'adresse du serveur | `bolt://localhost:7687` |
| `DDIGRAPH_NEO4J_USER` | Le nom d'utilisateur | `neo4j` |
| `DDIGRAPH_NEO4J_PASSWORD` | Le mot de passe | `password` |

Définissez-les dans le terminal où vous travaillez :

=== "Bash"

    ```bash
    export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
    export DDIGRAPH_NEO4J_USER=neo4j
    export DDIGRAPH_NEO4J_PASSWORD=password
    ```

=== "PowerShell"

    ```powershell
    $env:DDIGRAPH_NEO4J_URI = "bolt://localhost:7687"
    $env:DDIGRAPH_NEO4J_USER = "neo4j"
    $env:DDIGRAPH_NEO4J_PASSWORD = "password"
    ```

Elles durent jusqu'à la fermeture du terminal. Pour les garder, écrivez-les
plutôt dans un fichier nommé `.env` à la racine du dépôt. ddigraph lit ce
fichier dans le dossier d'où vous le lancez :

```text
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=password
```

Quand une valeur est définie aux deux endroits, la variable du shell
l'emporte sur le fichier `.env`. Ne versionnez jamais un fichier `.env` qui
contient un vrai mot de passe. La page [Configuration](../reference/configuration.md)
décrit chaque réglage.

Une fois un serveur démarré (section suivante), vérifiez que ddigraph peut
l'atteindre. La classe `Settings` lit les variables et le fichier `.env`,
de la même façon que la commande `ddigraph` :

<!-- runnable: neo4j -->

```python
from neo4j import GraphDatabase

from ddigraph.config import Settings

settings = Settings()
auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
    driver.verify_connectivity()
print("Connected as", settings.neo4j_user)
```

Résultat attendu :

<!-- output -->

```text
Connected as neo4j
```

Une erreur comme `Couldn't connect to localhost:7687` veut dire qu'aucun
serveur ne répond à cette adresse. `Unauthorized` veut dire que le nom
d'utilisateur ou le mot de passe est faux.

---

## 6. Démarrer les serveurs des modules suivants

Aucun n'est nécessaire avant le module 7. Démarrez-les quand un module les
demande. Chaque commande lance un serveur dans **Docker**, qui le garde
dans un **conteneur** : un petit système à part, que l'on peut arrêter et
redémarrer.

### Neo4j 5, dans Docker

```bash
docker run -d --name neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password neo4j:5
```

- `-p 7687:7687` ouvre le port qu'utilisent ddigraph et le pilote Python.
- `-p 7474:7474` ouvre Neo4j Browser, une page web où l'on tape du Cypher.
  Ouvrez <http://localhost:7474> et connectez-vous en tant que `neo4j`
  avec le mot de passe `password`.
- `neo4j:5` demande la version la plus récente de Neo4j 5. Nommez
  toujours la version : une étiquette qui n'en porte pas peut passer à une
  nouvelle version majeure.

Arrêtez le serveur avec `docker stop neo4j`, et relancez-le avec
`docker start neo4j`. Vos données restent jusqu'à ce que vous supprimiez le
conteneur avec `docker rm neo4j`.

### Neo4j sur Aura Free, sans Docker

Neo4j Aura fait tourner Neo4j pour vous dans le nuage, et son offre
gratuite suffit pour ce cours. Créez une instance gratuite sur
<https://console.neo4j.io>. Aura n'affiche son mot de passe qu'une fois, et
le propose dans un fichier à télécharger. Enregistrez ce fichier sous le
nom `.env` à la racine du dépôt. Il contient des lignes comme celles-ci :

```text
NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your-generated-password
```

ddigraph lit aussi ces noms `NEO4J_` sans préfixe : il ne vous faut rien
d'autre. Le schéma `neo4j+s://` active le chiffrement. Si vous définissez
aussi les variables `DDIGRAPH_`, elles l'emportent : retirez-les dans ce
terminal.

### PostgreSQL 18 et Gremlin Server 3.8.2

Le [module 20](module-20-sql.md) emploie PostgreSQL, et le
[module 22](module-22-gremlin.md) un serveur Gremlin :

```bash
docker run -d --name ddigraph-postgres -p 5432:5432 \
    -e POSTGRES_PASSWORD=postgres postgres:18

docker run -d --name ddigraph-gremlin -p 8182:8182 tinkerpop/gremlin-server:3.8.2
```

Leurs modules se connectent à
`postgresql://postgres:postgres@localhost:5432/postgres` et à
`ws://localhost:8182/gremlin`. Le serveur Gremlin garde son graphe en
mémoire : il redémarre donc vide à chaque fois.

---

## Exercices

!!! example "Mise en situation"
    Vous préparez un portable pour un atelier ddigraph. Avant le jour J,
    vous vérifiez que Python, ddigraph et les fichiers d'exemple sont
    prêts, et que le portable peut joindre un serveur Neo4j.

**Exercice 1 (O1, O3).** Dans un seul script Python, affichez si votre
Python est en version 3.12 ou plus, puis la version installée de ddigraph.

Résultat attendu :

```text
True
0.6.0
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import sys

    import ddigraph

    print(sys.version_info >= (3, 12))
    print(ddigraph.__version__)
    ```

    <!-- output -->

    ```text
    True
    0.6.0
    ```

    `sys.version_info` se compare comme un tuple : `(3, 14, 0) >= (3, 12)`
    vaut donc `True`. Le simple fait d'obtenir un numéro de version montre
    que ce Python sait importer ddigraph.

**Exercice 2 (O2, O3).** Un coéquipier tape `cd tests` par erreur, puis
lance `ddigraph detect tests/fixtures/lfs_codebook.xml`. Montrez ce
qu'il voit, et la correction.

Résultat attendu : une erreur qui dit que le fichier n'est pas lisible,
puis la variante une fois revenu à la racine.

??? success "Réponse"
    <!-- runnable -->

    ```bash
    cd tests
    ddigraph detect tests/fixtures/lfs_codebook.xml 2>&1 || echo "exit code $?"
    cd ..
    ddigraph detect tests/fixtures/lfs_codebook.xml
    ```

    <!-- output -->

    ```text
    usage: ddigraph detect [-h] [--json] xml_path
    ddigraph detect: error: argument xml_path: DDI XML path must reference a readable file: tests/fixtures/lfs_codebook.xml
    exit code 2
    Format: codebook
    File: .../tests/fixtures/lfs_codebook.xml
    ```

    Un chemin relatif part du dossier courant. Depuis `tests`,
    `tests/fixtures/...` désigne `tests/tests/fixtures/...`, qui n'existe
    pas. Revenir à la racine règle le problème.

**Exercice 3 (O4, O5).** Démarrez Neo4j 5 dans Docker, ou créez une
instance Aura Free. Définissez les trois variables `DDIGRAPH_NEO4J_`, ou
enregistrez le fichier `.env` d'Aura, puis vérifiez que ddigraph peut
joindre le serveur.

Résultat attendu :

```text
Connected as neo4j
```

??? success "Réponse"
    Pour Docker, démarrez le serveur et définissez les variables (en Bash) :

    ```bash
    docker run -d --name neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password neo4j:5
    export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
    export DDIGRAPH_NEO4J_USER=neo4j
    export DDIGRAPH_NEO4J_PASSWORD=password
    ```

    Laissez à Neo4j quelques secondes pour démarrer, puis lancez :

    <!-- runnable: neo4j -->

    ```python
    from neo4j import GraphDatabase

    from ddigraph.config import Settings

    settings = Settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        driver.verify_connectivity()
    print("Connected as", settings.neo4j_user)
    ```

    <!-- output -->

    ```text
    Connected as neo4j
    ```

    `Settings()` lit les mêmes variables, et le même fichier `.env`, que
    chaque commande `ddigraph`. Si cette connexion fonctionne,
    `ddigraph load` fonctionnera aussi. Avec Aura, le nom d'utilisateur est
    celui de son fichier.

---

## Quiz

???+ question "Question 1 (O1) : Le module 6 vérifie des graphes avec SHACL. Quelle commande installe ce qu'il lui faut ?"
    **A.** `pip install ddigraph`

    **B.** `pip install "ddigraph[shacl]"`

    **C.** `pip install ddigraph shacl`

    **D.** `pip install "ddigraph[neo4j]"`

    ??? success "Réponse"
        **B.** Un extra se place entre crochets après le nom du paquet, et
        les guillemets empêchent le shell d'interpréter les crochets. C
        installe un paquet sans rapport nommé `shacl`. A donne le paquet de
        base, qui n'a pas de validateur SHACL.

???+ question "Question 2 (O2) : Vous lancez `ddigraph detect tests/fixtures/lfs_codebook.xml` depuis votre dossier personnel et obtenez « must reference a readable file ». Qu'est-ce qui ne va pas ?"
    **A.** ddigraph n'est pas installé.

    **B.** Le fichier n'est pas du DDI valide.

    **C.** Le chemin est relatif, et votre dossier personnel ne contient pas de `tests/fixtures`.

    **D.** Neo4j ne tourne pas.

    ??? success "Réponse"
        **C.** Un chemin relatif part du dossier courant. Faites d'abord
        `cd` vers la racine du dépôt. A est tentant, mais le shell dirait
        alors `command not found`, avant même que ddigraph puisse vérifier
        le fichier.

???+ question "Question 3 (O3) : `ddigraph version` affiche `command not found`, alors que vous avez installé ddigraph il y a une heure. Quelle est la cause la plus probable ?"
    **A.** L'installation a échoué sans message.

    **B.** Ce terminal n'a pas activé l'environnement virtuel où vous avez installé ddigraph.

    **C.** ddigraph a besoin de Neo4j pour fonctionner.

    **D.** `version` n'est pas une commande de ddigraph.

    ??? success "Réponse"
        **B.** Un nouveau terminal démarre hors de l'environnement virtuel,
        et ne trouve donc pas la commande `ddigraph`. Relancez la ligne
        `activate`, ou employez `uv run ddigraph version`. ddigraph n'a
        besoin d'aucun serveur pour afficher sa version (C).

???+ question "Question 4 (O4) : Le shell contient `DDIGRAPH_NEO4J_URI=bolt://localhost:7687`, et le fichier `.env` contient `DDIGRAPH_NEO4J_URI=neo4j+s://abc.databases.neo4j.io`. Quel serveur `ddigraph load` emploie-t-il ?"
    **A.** `bolt://localhost:7687`, car la variable du shell l'emporte sur le fichier `.env`.

    **B.** Celui d'Aura, car le fichier `.env` l'emporte.

    **C.** Aucun : ddigraph s'arrête parce qu'ils ne concordent pas.

    **D.** Les deux : il charge dans chaque serveur.

    ??? success "Réponse"
        **A.** Une variable d'environnement l'emporte sur le fichier
        `.env`. Pour employer Aura, retirez la variable dans ce terminal,
        ou fermez-le et ouvrez-en un nouveau.

???+ question "Question 5 (O5) : Neo4j tourne dans Docker avec `-p 7474:7474 -p 7687:7687`. Quelle adresse ouvrez-vous dans un navigateur web pour taper du Cypher ?"
    **A.** `bolt://localhost:7687`

    **B.** `http://localhost:7687`

    **C.** `http://localhost:7474`

    **D.** `http://localhost:5432`

    ??? success "Réponse"
        **C.** Le port 7474 sert Neo4j Browser en HTTP. Le port 7687 parle
        Bolt, le protocole qu'utilisent ddigraph et le pilote : A est la
        valeur de `DDIGRAPH_NEO4J_URI`, pas une page web. Le port 5432 est
        celui de PostgreSQL.

---

## Vérifiez vos acquis

- [ ] Je sais installer ddigraph avec pip et les extras du cours, ou depuis un clone avec uv. (O1)
- [ ] Je sais cloner le dépôt et travailler depuis sa racine, pour que les chemins `tests/fixtures/...` fonctionnent. (O2)
- [ ] Je sais vérifier l'installation avec `ddigraph version` et `ddigraph detect`. (O3)
- [ ] Je sais indiquer à ddigraph où se trouve Neo4j avec les variables `DDIGRAPH_NEO4J_` ou un fichier `.env`. (O4)
- [ ] Je sais démarrer Neo4j 5 dans Docker ou sur Aura Free, et PostgreSQL et Gremlin quand un module en a besoin. (O5)

---

Suivant : [Module 3 : Regarder avant de charger](module-03-look-before-you-load.md)
