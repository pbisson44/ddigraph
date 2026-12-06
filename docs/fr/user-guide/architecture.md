# Comment ddigraph charge vos données

!!! note "Lecture approfondie optionnelle"
    Vous n'avez pas besoin de lire cette page pour utiliser ddigraph. Elle explique la
    conception interne — utile quand vous voulez optimiser les performances ou comprendre
    pourquoi quelque chose se comporte d'une certaine façon. Si vous débutez, allez à
    [Vos premières requêtes](../getting-started/first-queries.md).

---

ddigraph convertit des fichiers DDI XML en graphe. Il repose sur trois objectifs :

- **Un seul graphe** — chaque variante DDI, et chaque backend, donne le même graphe
- **Scalabilité** — fonctionne sur des fichiers de toute taille sans manquer de mémoire
- **Observabilité** — vous voyez ce qu'a fait un chargement, et ce qu'il n'a pas pu faire

---

## Le déroulement d'un chargement

Chaque chargement, export, aperçu et backend suit le même chemin. Un
**frontal** (frontend) lit le fichier comme un flux de **lots** (chunks) :
l'IR du graphe (représentation intermédiaire). Une **lentille** (lens)
écrit le flux dans un backend, et sait le relire.

```mermaid
flowchart LR
    XML[Fichier DDI XML] --> D{détection}
    D -->|codeBook| CB[Frontal Codebook]
    D -->|FragmentInstance| LC[Frontal DDI-L]
    D -->|espace de noms DDI-CDI| CDI[Frontal DDI-CDI]
    CB --> IR[Flux de GraphChunk]
    LC --> IR
    CDI --> IR
    IR --> N[Neo4jLens] --> Neo[(Neo4j)]
    IR --> R[RDFLens] --> TTL[(RDF)]
    IR --> O[OxigraphLens] --> Oxi[(Oxigraph)]
    IR --> S[SQLLens] --> SQL[(PostgreSQL ou DuckDB)]
    IR --> X[Lentilles NetworkX, pandas et mémoire] --> Mem[(En mémoire)]
    IR --> G[Écrivain Gremlin] --> Grem[(Serveur Gremlin)]
```

1. `ddigraph.ir.parse()` détecte la variante et choisit son frontal :
   `ddigraph.ir.codebook`, `ddigraph.ir.lifecycle` ou `ddigraph.ir.cdi`.
2. Le frontal lit tout le fichier, puis produit des valeurs `GraphChunk`.
   Le premier lot commence par l'unique nœud Dataset. Viennent ensuite les
   nœuds dans l'ordre du document, puis les nœuds provisoires, puis les
   relations. Chaque nœud vient une seule fois, nommé par son
   [identité](identity.md) et identifié par sa clé `key`. Chaque relation
   vient après ses deux extrémités.
3. Chaque référence devient une relation. Celle que le fichier ne peut pas
   résoudre aboutit à un nœud provisoire, qui note pourquoi.
4. Une lentille écrit les lots. `ddigraph.load()` emploie
   `ddigraph.lens.neo4j.Neo4jLens`, qui écrit chaque lot en une seule
   transaction.

La [spécification de correspondance](#comment-fonctionne-le-schema) décide
quelles étiquettes, propriétés et types de relations existent. Chaque
frontal et chaque lentille lisent les mêmes tables : ils concordent donc.

Lire un flux vous-même, sans base de données :

<!-- runnable -->

```python
from ddigraph import ir, urn

for chunk in ir.parse("survey.xml"):
    for node in chunk.nodes[:3]:
        print(node.label, urn.text(node.identity))
    for rel in chunk.relationships[:3]:
        print(rel.type, rel.ordinal, rel.resolution)
```

```text
Dataset urn:ddigraph:scoped:survey:%3Adataset
Instrument urn:ddi:test.org:inst1:1.0
Sequence urn:ddi:test.org:seq1:1.0
HAS_CONSTRUCT 0 exact
HAS_CONSTRUCT 0 exact
REFERENCES_QUESTION None exact
```

---

## Formats DDI pris en charge

ddigraph lit trois familles de formats DDI. Chacune a son frontal, et les
trois produisent le même genre de flux.

### DDI Codebook

Le format plus ancien et plus simple. Chaque nœud rejoint un nœud central
`Dataset`. `ddigraph.ir.codebook` le lit.

- Un élément muni d'un `ID` a pour portée le jeu de données : le même ID
  dans deux jeux de données donne deux nœuds.
- Un élément sans `ID` reçoit une identité dérivée de son parent, de son
  rôle et de son contenu.
- Le nœud Dataset est écrit une seule fois, dans le premier lot, et les
  relations qui franchissent les lots sont gardées.

### DDI-L FragmentInstance

Le format DDI Lifecycle 3.x, plus récent. Chaque `<Fragment>` est une pièce
de métadonnées réutilisable qui peut référencer d'autres fragments : le
fichier est déjà un graphe. `ddigraph.ir.lifecycle` le lit.

- Chaque fragment est une URN DDI : son agence, son ID et sa version.
- Un élément imbriqué dans un fragment, comme un `Code` dans une
  `CodeList`, est un nœud à part entière quand il a une identité. Son
  parent le contient (`CONTAINS`).
- Les références sont résolues une fois tous les fragments lus, selon la
  règle `--resolve`.
- Le nœud Dataset pointe vers le premier niveau du fichier par
  `HAS_ENTRY_POINT`, et vers chaque `Instrument` et chaque `StudyUnit`.

### DDI-CDI 1.0

DDI Cross-Domain Integration — le plus récent des standards DDI. Il décrit un éventail plus
large de types de données : concepts, variables, classifications, structures de données et
processus. `ddigraph.ir.cdi` le lit.

- Un objet muni d'un `ddiIdentifier` est une URN DDI. Un objet muni d'un
  autre identifiant a pour portée le jeu de données. Un objet sans
  identifiant n'a pas de nœud.
- Chaque association, comme `Code_denotes_Category`, est une référence.

### Détection automatique du format

ddigraph détecte le format de votre fichier. Il lit l'élément XML racine :

- `FragmentInstance` → le frontal DDI-L
- `codeBook`, `codebook` → le frontal Codebook
- une racine `Wrapper`, ou l'espace de noms DDI-CDI → le frontal DDI-CDI
- `DDIInstance` → détecté comme DDI-L (`lifecycle`), et `ddigraph validate` le contrôle
  avec le schéma DDI-L. Il ne se charge pas : seul un `FragmentInstance` se charge.
- Toute autre racine → une erreur qui nomme la racine

Vous pouvez aussi appeler `detect_ddi_format("votre_fichier.xml")` en Python, ou laisser la
CLI choisir automatiquement avec `ddigraph load`.

---

## Ce qui est chargé

### DDI Codebook

Le frontal Codebook extrait ces catégories de métadonnées en nœuds du graphe :

- **Jeux de données et études** — l'étude globale et ses événements de collecte de données
- **Fichiers et structures** — fichiers de données, enregistrements logiques et structures physiques
- **Variables et questions** — questions, grilles de questions, flux de questions et variables
  (incluant les liens vers les univers, catégories et questions sources)
- **Codes et concepts** — listes de codes, catégories, concepts, univers et représentations
- **Groupes et organisations** — organisations, séries, groupes et groupes de catégories
- **Méthodologie et traitement** — procédures d'échantillonnage, pondérations, notes
  méthodologiques et événements de traitement
- **Couverture étendue** — citations, couverture géographique/temporelle, financement,
  instruments de collecte et politiques d'accès

ddigraph dresse une liste d'éléments Codebook sans type de nœud propre,
comme `<stdyInfo>`, `<location>` et `<dataDscr>`. Chacun d'eux devient un
nœud `DDIGenericIdentifiable`, qu'il ait un ID ou non. Il en va de même de
tout autre élément qui a un ID mais pas de type propre. Le nœud garde la
balise de l'élément dans `element_tag`. La racine `<codeBook>` est la
seule exception : le nœud Dataset la représente.

### DDI-L FragmentInstance

Le frontal DDI-L préserve la structure de graphe des fichiers DDI-L 3.x.
Quelques-uns de ses types de nœuds :

| Type de nœud | Ce qu'il représente |
| --------------- | ------------------- |
| `Instrument` | L'instrument d'enquête (point d'entrée) |
| `Sequence` | Une liste ordonnée de questions |
| `IfThenElse` | Une branche conditionnelle (montrer la question seulement si...) |
| `Loop` | Une section répétée |
| `QuestionConstruct` | Une référence de question dans le flux |
| `QuestionItem` | Une seule question |
| `QuestionGrid` | Une grille/matrice de questions |
| `CodeList` | Une liste de choix de réponses |
| `Category` | Un seul choix de réponse |
| `StatementItem` | Texte d'affichage (pas une question) |
| `ComputationItem` | Une variable dérivée ou calculée |
| `Universe` | La population à laquelle cette question s'applique |
| `Concept` | Une définition conceptuelle |
| `Variable` | Une variable de données |
| `StudyUnit` | Métadonnées globales de l'étude |
| `DataCollection` | Métadonnées de collecte de données |

Consultez [DDI-L FragmentInstance](fragments.md) pour une couverture détaillée.

### DDI-CDI 1.0

Le frontal DDI-CDI couvre l'ensemble des 210 éléments d'entité concrets de niveau supérieur
déclarés dans `ddi-cdi.xsd`. 52 d'entre eux correspondent à 32 étiquettes dédiées. Chaque
étiquette CDI commence par `CDI`, et certaines balises en partagent une : `WideDataSet`,
`LongDataSet` et `DimensionalDataSet` deviennent toutes `CDIDataSet`, avec leur nature dans
`dataset_type`. Un échantillon des étiquettes dédiées par domaine :

| Étiquette | Domaine |
| ------- | ------- |
| `CDIConcept`, `CDIConceptSystem`, `CDIUnitType`, `CDIUniverse`, `CDIPopulation` | Concepts |
| `CDIInstanceVariable`, `CDIRepresentedVariable`, `CDIConceptualVariable`, `CDIValueDomain` | Variables |
| `CDICategory`, `CDICode`, `CDICodeList`, `CDIClassificationItem`, `CDIStatisticalClassification` | Classifications |
| `CDIDataSet` (y compris `WideDataSet`), `CDIDataStructure`, `CDIDataStore`, `CDILogicalRecord` | Structures de données |
| `CDIAgent` (`Individual`, `Organization`, `Machine`), `CDIActivity`, `CDICorrespondenceTable` | Agents et processus |

Les entités sans étiquette dédiée sont enregistrées comme `CDIGenericEntity`, avec la balise
XSD dans `entity_type`.

---

## Configuration

ddigraph lit ses paramètres depuis des variables d'environnement (ou un fichier `.env`). Les
principaux paramètres sont :

- **Connexion Neo4j** — URI, nom d'utilisateur, mot de passe, nom de la base de données
- **Lots** — `chunk_size`, le nombre de nœuds par lot ; chaque lot est une transaction d'écriture
- **Analyse** — `strict_parsing` (refuser les erreurs XML et les conflits de clés),
  `xml_huge_tree`, `dry_run`, `replace`
- **Amorçage** — `transaction_timeout`, le délai de chaque instruction de schéma

Voir [Configuration](../reference/configuration.md) pour tous les paramètres disponibles.

---

## Comment fonctionne le schéma {#comment-fonctionne-le-schema}

Tous les types de nœuds, les propriétés et les relations sont définis à un
seul endroit : la spécification de correspondance, `ddigraph.mm`, dont les
fichiers sont dans `src/ddigraph/mm/overlay/`. Les frontaux, les
lentilles, l'initialisation du schéma et les formes SHACL lisent tous les
tables qui en sont générées.

<!-- runnable -->

```python
from ddigraph.ir.lifecycle import REFERENCE_TYPES
from ddigraph.mm import load_spec

spec = load_spec()  # toutes les étiquettes et tous les types de relations du graphe
print(len(spec.labels), "labels,", len(spec.relationships), "relationship types")

# Le type de relation d'un élément de référence DDI-L
print(REFERENCE_TYPES["ControlConstructReference"])  # HAS_CONSTRUCT
```

### Initialisation du schéma

Lancez `ddigraph bootstrap` une fois avant votre premier chargement. Elle
crée, tous nommés `ddigraph_*` :

- **Une contrainte d'unicité** sur la clé `key` de chaque `DDINode`. Un
  chargement fusionne chaque nœud sur sa clé : la contrainte empêche les
  doublons et rend la fusion rapide.
- **Des index de plage** sur `urn`, `ddi_id` et `dataset_id` pour chaque
  nœud, et sur des propriétés comme `name` pour certains types. Le texte
  libre, comme `label`, `description` ou `question_text`, n'a pas d'index :
  un index de plage refuse une valeur de plus de 8 Ko environ. Le `name`
  d'une Category ou d'un QuestionItem n'a pas d'index non plus, car un
  fichier Codebook le tire d'un libellé ou d'une question. Tout autre
  `name` de plus de 8 Ko environ fait échouer l'écriture dans Neo4j.

Le même schéma sert à toutes les variantes, et l'édition Community suffit.
On peut le lancer plusieurs fois sans risque : chaque instruction est
`IF NOT EXISTS`.

```bash
ddigraph bootstrap                          # créer le schéma
ddigraph bootstrap --dry-run                # afficher les instructions, sans en lancer
ddigraph bootstrap --drop-legacy --dry-run  # lister aussi le schéma 0.5 qu'elle supprimerait
```

Une base chargée par ddigraph 0.5 demande une fois `--drop-legacy`. Voir
[Passer à la 0.6](../project/upgrading.md).

---

## Comment les grands fichiers restent rapides

### Analyse en flux (Streaming)

ddigraph utilise `iterparse` — un analyseur XML en flux qui lit un élément à la fois. Après le
traitement de chaque élément, il est supprimé de la mémoire. La consommation mémoire reste
faible, quelle que soit la taille du fichier.

```python
# Chaque élément est traité puis immédiatement supprimé de la mémoire
for _, elem in etree.iterparse(xml_file, events=("end",)):
    process(elem)
    elem.clear()
    while elem.getprevious() is not None:
        del elem.getparent()[0]
```

Sans flux, un fichier de 5 Go demanderait 5 Go de mémoire vive. Les
frontaux ont tout de même besoin d'une petite trace de chaque nœud, comme
sa clé, et de chaque référence, pour régler les conflits et résoudre les
références une fois tout le fichier lu. Ils trient ces traces. Chaque tri
garde en mémoire 16 Mo ou la moitié de la limite de mémoire
(`--memory-limit`), selon le plus petit, et écrit le reste dans des
fichiers temporaires. Les tris ne gardent donc qu'un tampon en mémoire,
quelle que soit la taille du fichier. Une table fait exception : un fichier
Codebook garde environ 200 octets pour chaque élément de premier niveau
sans ID. Voir [Gros fichiers](../advanced/bulk-import.md#gros-fichiers).

### Écritures par lots

Au lieu d'écrire les nœuds un par un dans Neo4j, la lentille Neo4j envoie
chaque lot en quelques requêtes, avec la clause Cypher `UNWIND`. Chaque
requête fusionne les nœuds d'une étiquette sur leur clé :

```cypher
UNWIND $rows AS row
MERGE (n:DDINode {key: row.key})
SET n:Sequence, n.identity = row.identity, n.name = row.name
```

Cela réduit les allers-retours avec la base. Au lieu de 1 000 requêtes (une
par nœud), il peut y en avoir quelques dizaines. `chunk_size` fixe le
nombre de nœuds par lot.

---

## Tolérance aux pannes

| Fonctionnalité | Ce que cela signifie |
|---|---|
| Initialisation du schéma rejouable | Utilise `IF NOT EXISTS` — l'exécuter deux fois ne casse rien |
| Une transaction par lot | Un lot est écrit en entier, ou pas du tout |
| Contrôle avant écriture | Un lot qui enfreint la spécification de correspondance est refusé avant que sa transaction commence ; les lots précédents restent écrits |
| `MERGE` sur la clé | Recharger un fichier met ses nœuds à jour ; cela ne crée jamais de doublons |
| Relances du pilote | Le pilote Neo4j relance la transaction d'un lot en cas d'erreur passagère |
| Refus avant la première écriture | `--replace`, `--strict-parsing` et `--resolve fail` lisent d'abord tout le fichier : un fichier que ddigraph refuse à la lecture laisse la base telle quelle. Une écriture que Neo4j refuse vient après la purge de `--replace` : le jeu de données est alors purgé et écrit en partie |
| Validation des entrées | Les mauvaises valeurs de configuration sont détectées au démarrage, pas en plein chargement |

---

## Ajouter un backend personnalisé

Chaque backend lit le même flux de lots. Neo4j, SQL (PostgreSQL et
DuckDB), RDF, Oxigraph, NetworkX, pandas et la mémoire sont des lentilles ;
Gremlin a un écrivain, sans lecteur. Pour brancher une
autre base, écrivez une classe dotée des quatre méthodes d'une lentille. Voir [Adaptateurs personnalisés](adapter.md) pour
des exemples.

### Ajouter des types de nœuds personnalisés

Pour ajouter vos propres types de nœuds ou de relations :

1. Ajoutez l'étiquette, ses propriétés ou le type de relation à la
   spécification de correspondance, dans `src/ddigraph/mm/overlay/` (un
   fichier TOML par variante).
2. Lancez `make schemas` pour régénérer `src/ddigraph/schema/_generated/`.
3. Apprenez au frontal à lire les nouveaux éléments XML, s'il ne le fait
   pas déjà.

Voir [Contribuer](../project/contributing.md#ajouter-de-nouveaux-types-dentites-ddi).

---

## CI/CD

GitHub Actions exécute Ruff (style de code), mypy (vérification de types) et pytest (tests) à
chaque push et pull request. Cela évite les régressions et maintient une qualité de code
constante.
