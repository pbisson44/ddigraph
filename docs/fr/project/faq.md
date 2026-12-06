# Foire aux questions

Questions fréquentes sur ddigraph.

---

## Quels formats DDI sont pris en charge ?

ddigraph prend en charge trois formats DDI :

| Format | Version DDI | Élément racine | Cas d'usage |
| --- | --- | --- | --- |
| **DDI Codebook** | 2.5 / 2.6 | `<codeBook>` | Archives d'enquêtes, catalogues de données, métadonnées au niveau des variables |
| **DDI Lifecycle** | 3.1 / 3.2 / 3.3 | `<FragmentInstance>` | Flux de questionnaires, instruments CAPI/CAWI, plans d'étude complexes |
| **DDI-CDI** | 1.0 | `<Wrapper>` | Intégration interdomaines, harmonisation des variables, correspondance de concepts |

La CLI détecte automatiquement le format en lisant l'élément racine du XML et son espace de
noms. Vous pouvez aussi imposer un format avec `--format codebook`, `--format lifecycle` ou
`--format cdi`.

```bash
# Détection automatique (par défaut)
ddigraph load survey.xml --dataset-id demo

# Format explicite
ddigraph load survey.xml --format codebook --dataset-id demo
ddigraph load questionnaire.xml --format lifecycle
```

---

## Ai-je besoin de Neo4j pour utiliser ddigraph ?

Non. Neo4j est le backend par défaut et le plus complet, mais chaque backend lit la même
IR du graphe. Chaque backend sauf Gremlin l'écrit par une lentille ; Gremlin a un
écrivain. Vous pouvez charger des données DDI dans :

- **Neo4j** -- prise en charge complète avec le pilote Bolt, l'amorçage du schéma et les lots `UNWIND`
- **PostgreSQL / DuckDB** -- de simples tables SQL, par `ddigraph.lens.sql.SQLLens` et l'extra `postgres` ou `duckdb`
- **RDF / SPARQL** -- par rdflib, avec export en Turtle, N-Triples, RDF/XML et JSON-LD
- **Oxigraph** -- un triplestore RDF avec SPARQL intégré, par `ddigraph.lens.oxigraph` et l'extra `oxigraph`
- **Gremlin** -- compatible avec JanusGraph, Amazon Neptune et Azure Cosmos DB
- **NetworkX** -- graphe en mémoire pour l'analyse locale, sans service externe
- **pandas** -- des DataFrames pour l'analyse tabulaire et l'export Excel/CSV
- **Mémoire** -- `ddigraph.lens.memory.MemoryLens`, la lentille de référence, sans extra

!!! tip "Démarrer sans base de données"
    Pour explorer et prototyper, le backend NetworkX ne demande aucun service externe :

    <!-- runnable -->

    ```python
    import networkx as nx
    from ddigraph import iter_graph

    G = nx.MultiDiGraph()
    for chunk in iter_graph("survey.xml"):
        for node in chunk.nodes:
            G.add_node(node.key, label=node.label)
        for rel in chunk.relationships:
            G.add_edge(rel.start, rel.end, type=rel.type)
    print(f"{G.number_of_nodes()} nœuds chargés")
    ```

    `ddigraph.backends.networkx.to_networkx("survey.xml")` fait de même, avec toutes les
    propriétés et l'appartenance aux jeux de données.

Consultez la section [Backends](../backends/neo4j.md) pour les guides de
configuration de chaque backend.

---

## Comment gérer les fichiers volumineux ?

ddigraph est conçu pour les gros fichiers. L'analyseur en flux, fondé sur `iterparse`, lit
le XML pas à pas : la mémoire utilisée reste bien en deçà de la taille du fichier.

Les principales stratégies pour les gros fichiers :

1. **Ajuster la taille des lots** : augmentez `--chunk-size` pour réduire le coût des
   transactions. Commencez par 500 à 1000 pour les fichiers de plus de 10 000 éléments.

    ```bash
    ddigraph load gros_fichier.xml --dataset-id demo --chunk-size 1000
    ```

2. **Prévisualiser d'abord** : `ddigraph preview` et `ddigraph load --dry-run` lisent tout
   le fichier et comptent ce qu'écrirait un chargement, sans rien écrire dans la base.

    ```bash
    ddigraph load gros_fichier.xml --dataset-id demo --dry-run
    ```

3. **Surveiller le délai du serveur** : chaque lot est une transaction, et un chargement
   emploie le `db.transaction.timeout` du serveur. Si un gros lot dépasse ce délai, réduisez
   `--chunk-size` ou augmentez le paramètre du serveur. `DDIGRAPH_TRANSACTION_TIMEOUT` ne
   vaut que pour `ddigraph bootstrap`.

Consultez [Optimisation des performances](../advanced/tuning.md) pour des conseils détaillés.

---

## Pourquoi l'ingestion est-elle lente ?

Les causes courantes d'une ingestion lente, et leurs solutions :

**1. Index ou contraintes manquants**

Lancez toujours l'amorçage du schéma avant de charger des données :

```bash
ddigraph bootstrap
```

Sans index, Neo4j parcourt tous les nœuds à chaque opération `MERGE`.

**2. Lots trop petits**

La valeur par défaut de `chunk_size`, 200, est prudente. Pour les gros fichiers, augmentez-la :

```bash
ddigraph load fichier.xml --dataset-id demo --chunk-size 1000
```

**3. Latence réseau vers Neo4j**

Pour les instances dans le nuage (Neo4j Aura, grappes distantes), les allers-retours réseau
dominent. Employez des lots plus grands. Le pilote Neo4j relance de lui-même la transaction
d'un lot en cas d'erreur passagère :

```bash
ddigraph load fichier.xml --dataset-id demo --chunk-size 500
```

**4. Ressources du serveur Neo4j**

Vérifiez que l'instance Neo4j a assez de mémoire et de processeur. Le navigateur Neo4j
(`http://localhost:7474`) montre les requêtes actives et l'usage des ressources.

!!! note "Beaucoup de nœuds provisoires"
    Un fichier DDI-L dont les références nomment des versions qu'il ne déclare pas reçoit un
    nœud provisoire pour chacune. `--resolve latest-declared` atteint plutôt la plus haute
    version déclarée, ce qui peut en supprimer la plupart. Voir
    [Identité des nœuds](../user-guide/identity.md#references-et-versions).

---

## Comment me connecter à Neo4j Aura (cloud) ?

Neo4j Aura emploie des connexions chiffrées. Utilisez le schéma d'URI `neo4j+s://`, qui
active TLS automatiquement :

```bash
export DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=votre-mot-de-passe-aura
```

Lancez ensuite les commandes comme d'habitude :

```bash
ddigraph bootstrap
ddigraph load survey.xml --dataset-id demo
```

!!! tip "Réglages pour Aura"
    Les instances dans le nuage ont une latence réseau plus élevée. Pensez à ces réglages :

    ```bash
    export DDIGRAPH_CONNECTION_TIMEOUT=10
    export DDIGRAPH_CHUNK_SIZE=200
    ```

Ne passez **ni** `--encrypted` **ni** `--trusted-certificates` avec le schéma `neo4j+s://`. Le
schéma fixe déjà TLS, et le pilote Neo4j refuse ces options avec lui : ddigraph les écarte en
émettant un avertissement. Voir les
[exemples de configuration TLS](../reference/cli.md#exemples-de-configuration-tls).

---

## Puis-je utiliser ddigraph sans programmation asynchrone ?

Oui. `ddigraph.load` et `ddigraph.bootstrap` sont synchrones : nul besoin de boucle
d'événements. `ddigraph.aload` et `ddigraph.abootstrap` lancent les mêmes appels dans un fil
d'exécution à part, pour du code déjà asynchrone :

```python
import ddigraph

result = ddigraph.load("survey.xml", target="bolt://localhost:7687", dataset_id="demo")
print(result.nodes_written, "nœuds,", result.relationships_written, "relations")
```

La CLI lance le même chargement synchrone : une commande n'a pas non plus besoin de boucle
d'événements.

---

## Comment ajouter un backend personnalisé ?

Écrivez une fonction qui lit le flux de lots de `ddigraph.backends.graph_chunks()`. Les
backends Gremlin, NetworkX et pandas livrés fonctionnent ainsi. Ce flux accepte toutes les
variantes de DDI ainsi que le RDF :

<!-- runnable -->

```python
from ddigraph.backends import graph_chunks


def write_mybackend(backend, source):
    for chunk in graph_chunks(source):
        for node in chunk.nodes:
            backend.create(node.label, node.key, node.properties)
        # Une relation arrive après ses deux extrémités : on peut l'écrire tout de suite.
        for rel in chunk.relationships:
            backend.link(rel.type, rel.start, rel.end, rel.properties)


class CountingBackend:
    """Tient lieu de client de base de données : il ne fait que compter les appels."""

    nodes = edges = 0

    def create(self, label, key, properties):
        self.nodes += 1

    def link(self, rel_type, start, end, properties):
        self.edges += 1


backend = CountingBackend()
write_mybackend(backend, "survey.xml")
print(backend.nodes, "nœuds,", backend.edges, "relations")
```

Chaque nœud est un `Node` et chaque relation un `Relationship`, de `ddigraph.ir.model` : on
lit leurs champs comme des attributs, pas comme des clés. `node.key` désigne le nœud, et
`start` et `end` d'une relation sont des clés de nœud. La section
[Ajouter de nouveaux backends de graphe](contributing.md#ajouter-de-nouveaux-backends-de-graphe)
montre le modèle complet, avec l'extra optionnel et la page de documentation qu'exige un
nouveau backend.

Une lentille (lens) est le point d'extension plus complet : une classe qui sait aussi purger
un jeu de données et relire le graphe, comme le font les lentilles Neo4j, SQL, RDF,
Oxigraph, NetworkX, pandas et mémoire livrées. La section
[Écrire votre propre adaptateur](../user-guide/adapter.md#ecrire-votre-propre-adaptateur)
montre comment en écrire une.

---

## Quelles versions de Python sont prises en charge ?

ddigraph prend en charge **Python 3.12 à 3.15**. C'est fixé dans `pyproject.toml` :

```toml
requires-python = ">=3.12,<3.16"
```

Python 3.12 ou plus récent est requis pour :

- la syntaxe moderne de l'instruction `type` et des alias de type
- les améliorations de `collections.abc` employées dans les définitions de protocoles
- les gains de performance d'`asyncio`

---

## Comment migrer de neo4ddi à ddigraph ?

Le paquet a été renommé de `neo4ddi` en `ddigraph`, pour refléter la prise en charge de
plusieurs backends.

### Étape 1 : mettre à jour le paquet

```bash
pip uninstall neo4ddi
pip install ddigraph
```

### Étape 2 : mettre à jour les imports

```python
# Avant
from neo4ddi.config import Settings

# Après
from ddigraph.config import Settings
```

Pour charger un fichier depuis Python, appelez `ddigraph.load()`. Il lit toutes les
variantes. Si vous passez aussi de ddigraph 0.5 à 0.6, voir [Passer à la 0.6](upgrading.md).

### Étape 3 : mettre à jour les variables d'environnement

Le préfixe `NEO4DDI_` a été retiré en 0.4.0 et est ignoré ; renommez chaque variable :

```bash
# Avant
export NEO4DDI_NEO4J_URI=bolt://localhost:7687

# Après
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
```

### Étape 4 : mettre à jour l'usage de la CLI

La commande est passée de `neo4ddi` à `ddigraph` :

```bash
# Avant
neo4ddi load survey.xml --dataset-id demo

# Après
ddigraph load survey.xml --dataset-id demo
```

!!! info "Noms `NEO4J_` nus"
    Les variables nues `NEO4J_URI`, `NEO4J_USER` (ou `NEO4J_USERNAME`), `NEO4J_PASSWORD` et
    `NEO4J_DATABASE` fonctionnent encore. Le nom `DDIGRAPH_` l'emporte quand les deux sont
    définis. Une variable `NEO4DDI_` restante est ignorée. La CLI et `ddigraph.load()`
    reviennent alors aux valeurs par défaut, sans avertissement visible. Un `Settings()`
    créé dans votre propre script avertit, lui : il émet un `DeprecationWarning`.

---

## Dépannage : erreurs de connexion

### « ServiceUnavailable: Unable to retrieve routing information »

Cela signifie en général que ddigraph n'atteint pas le serveur Neo4j.

1. **Vérifiez que Neo4j tourne** :

    ```bash
    # Docker
    docker ps | grep neo4j

    # Ou essayez de vous connecter directement
    curl -s http://localhost:7474
    ```

2. **Vérifiez l'URI** : assurez-vous que `DDIGRAPH_NEO4J_URI` emploie le bon protocole et le
   bon port : `bolt://localhost:7687` pour un serveur local, ou
   `neo4j+s://xxxx.databases.neo4j.io` pour Aura.

3. **Vérifiez les identifiants** : le nom d'utilisateur et le mot de passe doivent être
   corrects.

4. **Pare-feu et réseau** : le port 7687 (Bolt) doit être ouvert et joignable.

### « AuthError: The client is unauthorized »

Le nom d'utilisateur ou le mot de passe est faux. Revérifiez-les :

```bash
echo $DDIGRAPH_NEO4J_USER
echo $DDIGRAPH_NEO4J_PASSWORD
```

### « ClientError: database not found »

La base de données indiquée n'existe pas. Vérifiez `DDIGRAPH_NEO4J_DATABASE` (par défaut :
`neo4j`). Neo4j Community Edition sert une seule base utilisateur : `neo4j`, sauf si
`initial.dbms.default_database` en nomme une autre, comme après une
[bascule bleu/vert](../advanced/bulk-import.md#une-bascule-bleu-vert).

---

## Dépannage : erreurs de mémoire

### « MemoryError » ou processus tué pendant l'analyse

ddigraph lit le XML en flux (`iterparse`), ce qui devrait garder la mémoire sous contrôle.
Si vous atteignez quand même les limites de mémoire :

1. **Réduisez la taille des lots** :

    ```bash
    ddigraph load fichier.xml --dataset-id demo --chunk-size 50
    ```

2. **Vérifiez que l'analyse reste en flux** : si vous employez une lentille personnalisée,
   assurez-vous de ne pas accumuler tous les nœuds en mémoire. Traitez puis abandonnez
   chaque lot l'un après l'autre.

3. **Sachez ce que gardent les frontaux** : ils ont besoin d'une petite trace de chaque
   nœud, comme sa clé, et de chaque référence, pour repérer les conflits et résoudre les
   références une fois tout le fichier lu. Chaque tri garde en mémoire 16 Mo ou la moitié
   de `--memory-limit` (256 Mo par défaut), selon le plus petit, et écrit le reste sur
   disque. La limite couvre les tris, pas tout le processus. Un gros fichier demande plutôt de la place disque
   temporaire, environ 1 Ko par élément.
   Voir [Gros fichiers](../advanced/bulk-import.md#gros-fichiers).

---

## En quoi ddigraph diffère-t-il des autres outils DDI ?

ddigraph est conçu pour des représentations des métadonnées DDI **sous forme de graphe**.
Voici comment il se compare à d'autres approches :

| Aspect | ddigraph | Colectica | NESSTAR | Scripts maison |
| --- | --- | --- | --- | --- |
| **Sortie** | Graphe de connaissances (Neo4j, RDF, etc.) | Base relationnelle | Format propriétaire | Variable |
| **Formats DDI** | Codebook + Lifecycle + CDI | Lifecycle | Codebook | Souvent un seul |
| **Backends de graphe** | 5 (Neo4j, RDF, Gremlin, NetworkX, pandas) | N/A | N/A | Souvent un seul |
| **Flux** | Oui (mémoire maîtrisée) | Oui | Variable | Souvent non |
| **Open source** | Oui (MIT) | Non (commercial) | Non (abandonné) | Variable |
| **Extensible** | Flux de lots et protocole de lentille | API de greffons | Non | Par définition |

Principales différences :

- **Natif graphe** : ddigraph garde la structure de graphe propre aux métadonnées DDI
  (variables liées à des questions liées à des concepts liés à des listes de codes), ce qui
  rend naturels les parcours et les requêtes de chemin.
- **Plusieurs backends** : chaque backend lit la même IR du graphe, issue de
  `ddigraph.ir.parse()` : Neo4j, RDF, NetworkX, pandas et Gremlin reçoivent donc le même
  graphe. Tous, sauf Gremlin, l'écrivent par une lentille, qui peut aussi le relire.
- **Une identité par nœud** : un nœud est son URN DDI, ou un ID qui a pour portée son jeu de
  données ; le même fichier donne donc toujours les mêmes clés. Voir
  [Identité des nœuds](../user-guide/identity.md).
- **Architecture en flux** : l'analyseur lit le XML en flux, ce qui convient aux grandes
  archives d'enquêtes nationales.
- **Prêt pour la production** : relances du pilote, journaux structurés, exécutions à blanc
  et analyse stricte soutiennent les pipelines automatisés et les flux CI/CD.

---

## Mes requêtes ne renvoient plus rien après le passage à la 0.6

ddigraph 0.6 a changé le graphe. Les nœuds sont identifiés par `key` et nommés par
`identity`, et les propriétés d'identité de la 0.5 ont disparu. Une base chargée par la 0.5
garde l'ancienne forme, et son schéma fait échouer le chargement d'un deuxième jeu de
données avec une `ConstraintError`. Suivez [Passer à la 0.6](upgrading.md) : la page migre
la base, garde les propriétés que vous avez ajoutées, et liste chaque nom renommé avec
celui qui le remplace.

---

Encore des questions ? Ouvrez un ticket sur [GitHub](https://github.com/pbisson44/ddigraph/issues).
