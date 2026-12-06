---
description: >-
  Toutes les commandes ddigraph : bootstrap, load, export, shapes, preview, validate, detect, store, repair, match, serve et version, avec leurs options.
---

# Référence CLI

Le package installe une commande `ddigraph` avec douze sous-commandes. Elles
chargent des fichiers dans Neo4j, les exportent sans base de données, les
prévisualisent et les valident, gardent leurs générations dans un dépôt,
réparent Neo4j à partir de celui-ci, trouvent des liens candidats entre jeux
de données, écrivent des formes SHACL, et lancent une API HTTP ou un serveur
Arrow Flight. La CLI **détecte automatiquement le format DDI** par défaut, et
prend en charge les fichiers DDI Codebook, DDI-L FragmentInstance et
DDI-CDI.

## Vue d'ensemble des commandes

| Commande | Description |
| --------- | ------------- |
| `bootstrap` | Créer la contrainte de clé et les index dont chaque chargement a besoin ; `--drop-legacy` supprime d'abord le schéma 0.5 |
| `load` | Charger en flux un fichier DDI ou RDF dans Neo4j (détection automatique du format) |
| `export` | Écrire un fichier DDI en RDF, JSON, CSV, Arrow, ou en fichiers qu'importe `neo4j-admin`. Aucune base requise |
| `shapes` | Écrire les formes SHACL du vocabulaire DDI |
| `dcat-ap` | Écrire une notice de catalogue DCAT-AP 3.0.1 des études de fichiers DDI (requiert l'extra `rdf`). Aucune base requise |
| `preview` | Résumer le contenu d'un fichier DDI. Aucune base requise |
| `validate` | Vérifier un fichier DDI contre son XSD officiel, ou un fichier RDF contre les formes SHACL |
| `detect` | Détecter le format DDI d'un fichier sans le charger |
| `store` | Garder le graphe de chaque jeu de données en générations numérotées : `add`, `list`, `show`, `diff`, `changes`, `stubs`, `gc`. Aucune base requise |
| `repair` | Ramener ce que Neo4j contient d'un jeu de données au HEAD du dépôt |
| `match` | Donner un score aux nœuds d'un type dans deux jeux de données, comme liens candidats (requiert l'extra `match`) |
| `serve` | Lancer l'API HTTP (requiert l'extra `api`), ou avec `--flight` servir le dépôt par Arrow Flight (requiert l'extra `arrow`) |
| `version` | Afficher la version de ddigraph installée |

## Amorçage du schéma

`bootstrap` crée le schéma dont Neo4j a besoin avant votre premier
chargement : une contrainte d'unicité sur la clé `key` de chaque `DDINode`,
et des index de plage, tous nommés `ddigraph_*`. Le même schéma sert à
toutes les variantes. Vous pouvez l'exécuter plusieurs fois sans risque,
car chaque instruction est `IF NOT EXISTS`.

```bash
ddigraph bootstrap --neo4j-uri bolt://db:7687 --neo4j-user neo4j --neo4j-password password

# Afficher les instructions, sans en exécuter aucune
ddigraph bootstrap --dry-run

# Accorder au plus 60 secondes sur le serveur à chaque instruction de schéma
ddigraph bootstrap --transaction-timeout 60
```

Une exécution à blanc affiche chaque instruction, puis un décompte :

```text
CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS
FOR (n:DDINode) REQUIRE n.key IS UNIQUE;
CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS
FOR (n:DDINode) ON (n.urn);
...
Dry run: 55 statements (0 drops) would run on database 'neo4j'; none ran
```

Une vraie exécution affiche `Schema ensured for database 'neo4j'`.

`--transaction-timeout` (ou `DDIGRAPH_TRANSACTION_TIMEOUT`) ne s'applique
qu'à `bootstrap`. Chaque instruction de schéma s'exécute dans sa propre
transaction, et le serveur arrête celle qui dure plus longtemps. Les
transactions d'un chargement emploient le `db.transaction.timeout` du
serveur.

### Supprimer le schéma 0.5

Une base amorcée par ddigraph 0.5 garde d'autres contraintes, comme
`Concept.name IS UNIQUE`, qui font échouer le chargement d'un deuxième jeu
de données. `--drop-legacy` supprime chaque contrainte et chaque index dont
le nom ne commence pas par `ddigraph_`, sauf les index `LOOKUP`, puis crée
le schéma 0.6. Cela comprend les index que vous avez créés vous-même, comme
les index plein texte ou vectoriels : listez-les d'abord.

```bash
# Lister les suppressions et les instructions 0.6, sans rien exécuter
ddigraph bootstrap --drop-legacy --dry-run

# Les supprimer, puis créer le schéma 0.6
ddigraph bootstrap --drop-legacy
```

Une vraie exécution affiche chaque instruction de suppression exécutée,
puis `Schema ensured for database 'neo4j'; dropped N legacy constraints and indexes`.
Voir [Passer à la 0.6](../project/upgrading.md) pour la recette complète.

| Option | Description |
| -------- | ------------- |
| `--drop-legacy` | Supprimer d'abord chaque contrainte et index non nommé `ddigraph_*` (les index `LOOKUP` restent) |
| `--dry-run` | Afficher les instructions qui seraient exécutées, sans en exécuter aucune |
| `--transaction-timeout` | Délai côté serveur, en secondes, de chaque instruction |

Elle prend aussi les [options de connexion](#options-de-connexion).

## Exporter des fichiers

`export` écrit un fichier au lieu de charger une base : aucune connexion
Neo4j n'est nécessaire. La commande accepte les entrées Codebook,
Lifecycle et CDI.

```bash
# RDF
ddigraph export survey.xml --format turtle -o survey.ttl
ddigraph export survey.xml --format jsonld -o survey.jsonld

# Données simples. Ces trois formats ne demandent aucun extra.
ddigraph export survey.xml --format json -o survey.json
ddigraph export survey.xml --format csv -o out-dir/
ddigraph export survey.xml --format neo4j-import -o survey-import/

# Fichiers Arrow IPC. Celui-ci demande l'extra arrow.
ddigraph export survey.xml --format arrow -o arrow-dir/
```

Les formats sont `turtle`, `ntriples`, `jsonld`, `rdfxml`, `json`, `csv`,
`neo4j-import` et `arrow`. Les formats RDF demandent l'extra `rdf`, et
`arrow` demande l'extra `arrow` (`pip install "ddigraph[arrow]"`). Chacun
affiche un résumé :

```text
Wrote survey.ttl
Format: turtle
Nodes: 7  Relationships: 6
Triples: 140
```

Chaque format écrit la même IR du graphe :

- **RDF** : chaque sujet est l'identité du nœud, comme
  `urn:ddi:test.org:q1:1.0`, ou `urn:ddigraph:scoped:{dataset}:{id}` pour
  un enregistrement Codebook. Chaque nœud porte `ddigraph:key`. Voir le
  [backend RDF](../backends/rdf.md).
- **JSON** : un `summary`, une liste `nodes` (`key`, `label`, `identity`,
  `provenance`, `unresolved`, `properties`) et une liste `relationships`
  (`start`, `type`, `end`, `ordinal`, `resolution`, `properties`).
- **CSV** : `nodes.csv` et `relationships.csv` dans un dossier, car un
  graphe ne tient pas dans un seul tableau. `nodes.csv` commence par
  `key`, `node_label`, `identity`, `source`, `flavor`, `line` et
  `unresolved`, puis une colonne par propriété. `relationships.csv` donne
  `start`, `type`, `end`, `ordinal` et `resolution` ; joignez `start` et
  `end` à `nodes.key`.
- **Arrow** : `nodes.arrow` et `relationships.arrow`, des fichiers Arrow IPC
  avec les colonnes et les lignes du CSV. Une liste reste une liste et un
  nombre un nombre : pandas, Polars ou DuckDB les lisent donc avec leurs
  types.
- **neo4j-import** : `nodes.csv`, `relationships.csv` et `import.sh`, les
  fichiers que lit `neo4j-admin database import full` pour construire une
  nouvelle base Neo4j. Ils contiennent le graphe qu'écrit `ddigraph load`,
  avec les relations `IN_DATASET` et des colonnes typées. Voir
  l'[import en masse](../advanced/bulk-import.md).

| Option | Description |
| -------- | ------------- |
| `-o`, `--output` | Fichier de sortie, ou dossier pour `csv`, `arrow` et `neo4j-import` |
| `--format` | Format de sortie (par défaut : `turtle`) |
| `--dataset-id` | Identifiant du jeu de données, pour toutes les variantes (par défaut : le nom du fichier) |
| `--dataset-name` | Nom lisible du jeu de données |
| `--json` | Afficher le résumé du résultat en JSON |
| `--validate` | Vérifier d'abord le fichier contre son XSD officiel, et le refuser s'il n'est pas valide. Voir [Valider contre le XSD](#valider-contre-le-xsd) |
| `--memory-limit MB` | Mémoire que l'analyse peut utiliser pour trier (par défaut : 256). Voir [Gros fichiers](../advanced/bulk-import.md#gros-fichiers) |
| `--engine {auto,lxml,rust}` | Le code qui lit le fichier (par défaut : `auto`). Voir [Le moteur Rust](../advanced/rust-engine.md#quel-moteur-lit-un-fichier) |

## Formes SHACL

`shapes` écrit les formes SHACL du vocabulaire. Elles sont générées à
partir de la spécification de correspondance qui construit aussi les
contraintes Neo4j : elles ne peuvent donc pas diverger des données. Il y a
une forme par variante et par étiquette de type. Elle vérifie qu'un nœud a
une seule `ddigraph:key`, au plus une valeur du bon type de données pour
chaque propriété, et chaque propriété requise, sauf sur un nœud provisoire.

```bash
ddigraph shapes -o shapes.ttl
ddigraph shapes -o shapes.ttl --flavor lifecycle
```

Utilisez `--flavor` pour valider des données réelles. Un fichier a une
seule variante, et 21 noms de types DDI apparaissent dans plusieurs
variantes avec des propriétés différentes. Sans cette option, un nœud d'un
tel type passe s'il correspond à la forme de l'une ou l'autre variante.

| Option | Description |
| -------- | ------------- |
| `-o`, `--output` | Fichier de sortie des formes |
| `--flavor` | N'écrire que les formes d'une variante : `codebook`, `lifecycle`, `cdi`, ou une [variante expérimentale](#variantes-experimentales), `lifecycle4` ou `cdi11` (par défaut : les trois variantes stables) |
| `--format` | `turtle`, `ntriples`, `jsonld` ou `rdfxml` (par défaut : `turtle`) |
| `--json` | Afficher le résumé du résultat en JSON |

## Notices DCAT-AP

`dcat-ap` écrit un catalogue DCAT-AP 3.0.1 pour les portails de données.
Chaque étude des fichiers devient un `dcat:Dataset`, et chaque fichier de
données une `dcat:Distribution`. Ce que le DDI ne contient pas, comme
l'éditeur, la licence et les thèmes, vient d'un fichier de paramètres
TOML. Voir [Notices DCAT-AP](../user-guide/dcat-ap.md).

```bash
ddigraph dcat-ap survey.xml -c catalogue.toml -o record.ttl --validate
```

| Option | Description |
| -------- | ------------- |
| `xml_path` | Un ou plusieurs fichiers DDI, de toute variante |
| `-c`, `--catalogue` | Le fichier de paramètres TOML (obligatoire) |
| `-o`, `--output` | Fichier de sortie de la notice (obligatoire) |
| `--format` | `turtle`, `ntriples`, `jsonld` ou `rdfxml` (par défaut : `turtle`) |
| `--validate` | Vérifier la notice contre les formes SHACL DCAT-AP 3.0.1 fournies (requiert `[shacl]`), et sortir avec 1 si elle n'est pas conforme |
| `--json` | Afficher le résumé du résultat en JSON |
| `--memory-limit MB` | Mémoire que l'analyse peut utiliser pour trier (par défaut : 256) |
| `--engine {auto,lxml,rust}` | Le code qui lit le fichier (par défaut : `auto`) |

## Aperçu d'un fichier

`preview` répond à la question « qu'y a-t-il vraiment dans ce fichier ? »
avant de lancer un chargement. La commande analyse le fichier et affiche
ce qu'elle a trouvé. Elle n'ouvre jamais de base de données et ne demande
aucun extra.

<!-- runnable -->

```bash
ddigraph preview survey.xml
```

La première ligne donne le chemin complet (absolu) du fichier :

```text
Preview: /path/to/survey.xml
Nodes: 7   Relationships: 6

Node types
  Category           1
  CodeList           1
  Dataset            1
  Instrument         1
  QuestionConstruct  1
  QuestionItem       1
  Sequence           1

Relationships
  (CodeList)-[:HAS_CATEGORY]->(Category)  1
  (Dataset)-[:HAS_ENTRY_POINT]->(Instrument)  1
  (Instrument)-[:HAS_CONSTRUCT]->(Sequence)  1
  (QuestionConstruct)-[:REFERENCES_QUESTION]->(QuestionItem)  1
  (QuestionItem)-[:USES_CODELIST]->(CodeList)  1
  (Sequence)-[:HAS_CONSTRUCT]->(QuestionConstruct)  1
```

Les décomptes comprennent le nœud Dataset et ses relations, et les nœuds
provisoires.

C'est la *forme* du graphe, pas chaque nœud. Une enquête réelle compte des
dizaines de milliers de nœuds, et une boîte par nœud devient illisible.
Les regrouper par type et par nombre de `type -[RELATION]-> type` ramène le
tout à quelque chose qui se lit d'un coup d'œil.

Deux autres formats écrivent le même résumé pour un autre lecteur :

<!-- runnable -->

```bash
# À coller dans la documentation, un commentaire GitHub ou tout
# visualiseur Mermaid
ddigraph preview survey.xml --format mermaid

# Une page HTML autonome : sans CDN ni JavaScript, elle marche hors ligne
ddigraph preview survey.xml --format html -o preview.html
```

La sortie Mermaid est une définition `graph LR` :

```mermaid
graph LR
    Category["Category<br/>1"]
    CodeList["CodeList<br/>1"]
    Dataset["Dataset<br/>1"]
    Instrument["Instrument<br/>1"]
    QuestionConstruct["QuestionConstruct<br/>1"]
    QuestionItem["QuestionItem<br/>1"]
    Sequence["Sequence<br/>1"]
    CodeList -->|HAS_CATEGORY 1| Category
    Dataset -->|HAS_ENTRY_POINT 1| Instrument
    Instrument -->|HAS_CONSTRUCT 1| Sequence
    QuestionConstruct -->|REFERENCES_QUESTION 1| QuestionItem
    QuestionItem -->|USES_CODELIST 1| CodeList
    Sequence -->|HAS_CONSTRUCT 1| QuestionConstruct
```

Les décomptes donnent la forme, mais pas la preuve que la bonne chose a
été analysée. `--limit` ajoute des identités d'exemple par type, pour
vérifier :

<!-- runnable -->

```bash
ddigraph preview codebook.xml --limit 2
```

```text
Sample Variable
  urn:ddigraph:scoped:codebook:v1
  urn:ddigraph:scoped:codebook:v2
```

Chaque exemple est l'identité du nœud. Voir [Identité des nœuds](../user-guide/identity.md).

| Option | Description |
| -------- | ------------- |
| `--format` | `text`, `mermaid` ou `html` (par défaut : `text`) |
| `-o`, `--output` | Écrire dans un fichier plutôt que sur la sortie standard |
| `--limit` | Afficher jusqu'à N nœuds d'exemple par type (par défaut : 0, décomptes seuls) |
| `--dataset-id` | Identifiant du jeu de données, pour toutes les variantes (par défaut : le nom du fichier) |
| `--memory-limit MB` | Mémoire que l'analyse peut utiliser pour trier (par défaut : 256) |
| `--engine {auto,lxml,rust}` | Le code qui lit le fichier (par défaut : `auto`). Voir [Le moteur Rust](../advanced/rust-engine.md#quel-moteur-lit-un-fichier) |

## Valider contre le XSD

`validate` vérifie un fichier contre le schéma DDI officiel, livré avec le
package. Il choisit le schéma d'après la variante et, pour DDI-L, d'après
la version que le document déclare dans son propre espace de noms. Un
`DDIInstance` est du DDI-L : il est donc vérifié contre le schéma DDI-L.

Le fichier est lu avec les mêmes précautions et les mêmes limites de
taille qu'un chargement. Voir
[Fichiers non fiables et volumineux](#fichiers-non-fiables-et-volumineux).

<!-- runnable -->

```bash
ddigraph validate survey.xml --max-issues 3 || true
```

```text
File:   /path/to/survey.xml
Flavor: lifecycle 3.3
Schema: .../schemas/ddi/v3_3/instance_3_3.xsd
Result: invalid (22 issue(s), showing 3)
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'id': The attribute 'id' is not allowed.
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'agency': The attribute 'agency' is not allowed.
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'version': The attribute 'version' is not allowed.
```

La commande sort avec un code non nul en cas de violation : une étape de CI
tient donc en une ligne.

```bash
ddigraph validate survey.xml || exit 1
```

`load` et `export` acceptent `--validate` pour lancer la même vérification
d'abord et refuser un fichier non conforme :

```bash
ddigraph load survey.xml --validate
ddigraph export survey.xml --validate -o out.ttl
```

| Option | Description |
| -------- | ------------- |
| `--flavor` | Forcer `codebook`, `lifecycle` ou `cdi` au lieu de détecter, ou nommer une [variante expérimentale](#variantes-experimentales) |
| `--shapes` | Vérifier aussi le graphe contre les formes SHACL (requiert `[shacl]`) |
| `--max-issues` | Signaler au plus N problèmes (défaut : 20, `0` = tous) |
| `--engine {lxml,rust}` | Quel code vérifie le XSD (défaut : `lxml`, la référence). `rust` est expérimental et s'arrête au premier problème. Voir [Valider dans la même passe](../advanced/rust-engine.md#valider-dans-la-meme-passe-experimental) |
| `--json` | Afficher le résultat en JSON |

### Vérifier le graphe avec SHACL

!!! info "Nouveau en 0.5.1"
    `validate` contrôle les graphes RDF aussi bien que le XML DDI.

Le XSD vérifie le XML. SHACL vérifie le *graphe* que ddigraph en tire.
Donnez un fichier RDF à `validate` et il le vérifie contre les formes :

<!-- runnable -->

```bash
ddigraph export survey.xml --format turtle -o survey.ttl
ddigraph validate survey.ttl --flavor lifecycle
```

```text
File:   /path/to/survey.ttl
Shapes: lifecycle (140 triples)
Shapes result: conforms
```

Les triplets sont ceux du graphe de données. Passez `--flavor` avec une
entrée RDF. Un fichier RDF n'indique pas de quelle variante il provient.
Sans elle, les formes des trois variantes sont utilisées, et un type que
partagent deux variantes passe s'il correspond à l'une ou l'autre. Un
fichier RDF exporté par ddigraph 0.5 n'est pas conforme : exportez-le de
nouveau avec la 0.6.

Pour un fichier DDI XML, `--shapes` lance les deux vérifications :

<!-- runnable -->

```bash
ddigraph validate survey.xml --shapes || true
```

Le code de sortie indique à un script ce qui s'est passé :

| Code | Signification |
| ------ | --------------- |
| `0` | Toutes les vérifications ont réussi |
| `1` | Le fichier n'est pas conforme |
| `2` | Le fichier n'a pas pu être vérifié : pas de schéma, un élément racine que ddigraph ne lit pas, un fichier au-delà des limites de taille XML, ou l'extra `[shacl]` manque |

**La validation est désactivée par défaut, volontairement.** Le DDI publié
est souvent imparfait : il s'analyse, il se charge, il n'est pas
strictement valide. Tous les fichiers XML de ce dépôt sont dans ce cas.
Refuser des fichiers qui fonctionnent rendrait l'outil moins utile : la
rigueur est donc quelque chose que vous demandez.

## Chargement des données

La commande `load` détecte automatiquement le format DDI, lit le fichier
comme IR du graphe et l'écrit par la lentille Neo4j :

```bash
# Détection automatique du format (comportement par défaut)
ddigraph load /path/to/survey.xml --dataset-id demo

# Spécifier explicitement le format
ddigraph load /path/to/codebook.xml --format codebook --dataset-id demo
ddigraph load /path/to/questionnaire.xml --format lifecycle
ddigraph load /path/to/cdi.xml --format cdi

# Variantes expérimentales, qui ne sont jamais détectées
ddigraph load /path/to/items.xml --format lifecycle4
ddigraph load /path/to/cdi11.xml --format cdi11

# --dataset-id est optionnel : il vaut par défaut le nom du fichier, ici « fragments »
ddigraph load /path/to/fragments.xml

# Charger un graphe RDF écrit par ddigraph. Reconnu par l'extension du
# fichier, ou forcé avec --format rdf. Il se charge dans le jeu de données
# qu'il contient.
ddigraph load /path/to/survey.ttl
```

Chaque chargement écrit un jeu de données. Son identifiant est
`--dataset-id`, ou le nom du fichier sans son extension, avec des traits de
soulignement à la place des espaces : `fragments.xml` est donc le jeu de
données `fragments`. Un fichier RDF se charge dans le jeu de données qu'il
contient ; un fichier qui en contient plusieurs demande `--dataset-id`.

Chaque chargement affiche une ligne de récapitulatif :

<!-- runnable -->

```bash
ddigraph load survey.xml --dry-run
```

```text
Pre-ingestion: connecting to Neo4j at bolt://localhost:7687 (database 'neo4j'); credentials from DDIGRAPH_* variables; dry-run/validate-only is ON; format: lifecycle
DDI ingestion running in dry-run/validate-only mode; no data will be written
Ingestion complete: dataset_id=survey, nodes_written=7, relationships_written=6, stubs=0, references=5, resolved=5, unresolved=0, conflicts=0
```

`--json` affiche plutôt le résultat complet : les mêmes décomptes,
`unresolved` par raison, chaque conflit avec l'emplacement de ses deux
éléments, et `duration_s`. [Identité des nœuds](../user-guide/identity.md#ce-que-compte-un-chargement)
explique chaque décompte.

`--replace` purge le jeu de données avant le chargement, pour tous les
formats. Un nœud que seul ce jeu de données contient est supprimé, avec ses
relations. Un nœud qu'un autre jeu de données contient aussi est gardé, et
quitte seulement ce jeu de données. `--dry-run` saute la purge. Tout le
fichier est lu avant la purge : un fichier que ddigraph refuse à la lecture ne purge donc rien. Une écriture que Neo4j refuse vient en revanche après la purge. Voir [Remplacer un fichier](../user-guide/fragments.md#remplacer-un-fichier).

### Références, versions et conflits

`--resolve` fixe la façon dont une référence vers un objet DDI versionné
trouve sa cible :

| Valeur | Ce qu'elle fait |
| ------- | ------------- |
| `exact` (par défaut) | La cible doit avoir la version que nomme la référence ; sinon, la référence aboutit à un nœud provisoire |
| `latest-declared` | La plus haute version de la même agence et du même ID que déclare le fichier, ordonnée par valeur |
| `fail` | Refuser le fichier, sans rien écrire ni purger, si une référence n'a pas de cible exacte |

Quand deux éléments d'un fichier revendiquent la même clé, le premier est
gardé et les autres sont signalés comme conflits. `--strict-parsing` refuse
un tel fichier, avant toute écriture ou purge. Il lève aussi une erreur sur
une faute de syntaxe XML au lieu de passer outre. `--resolve fail` et
`--strict-parsing` lisent le fichier une fois sans rien écrire, puis une
seconde fois pour l'écrire. Voir [Identité des nœuds](../user-guide/identity.md)
pour un exemple complet de chacun.

### Fichiers DDI-L

!!! info "Modifié en 0.6.0"
    Un `DDIInstance` était lu comme du Codebook. Il est désormais refusé.

`load` ne lit un fichier DDI-L que si son élément racine est
`FragmentInstance`. Un `DDIInstance` est lui aussi du DDI-L, et `detect`
comme `validate` le signalent. Mais son contenu n'est pas découpé en
éléments `<Fragment>` : `load` le refuse donc avant d'écrire ou de purger
quoi que ce soit :

```text
survey.xml: only FragmentInstance documents can be loaded; this file's root element is <DDIInstance>. Save the DDI-L content as a FragmentInstance and load that file.
```

`export` et `preview` le refusent de la même façon. Enregistrez le contenu
comme un FragmentInstance, puis chargez ce fichier. Pour le DDI 3.3, la
commande `ddi to-fragment` de ddi-l le fait : voir
[Utiliser ddigraph avec ddi-l et ddi2sdmx](../user-guide/sister-packages.md#charger-une-ddiinstance).

### Fichiers non fiables et volumineux

Chaque commande traite un fichier XML DDI comme une entrée non fiable.
Elle ne lit jamais de DTD, ne lit jamais d'entité externe et ne
télécharge rien sur le réseau. Un fichier ne peut donc ni lire vos
fichiers locaux, ni appeler un serveur. Une entité utilisée dans le texte
d'un élément reste telle quelle, sans être développée. Un fichier qui
déclare une entité dont le texte contient du balisage XML est refusé, car
il ne peut pas être lu sans développer cette entité.

Une entité dans une valeur d'attribut est toutefois développée.
L'analyseur XML développe toujours une entité que le fichier déclare
lui-même quand une valeur d'attribut l'utilise. Un fichier dont les
entités se développeraient bien au-delà de sa propre taille est refusé.

Les entrées RDF sont lues par rdflib, et non par l'analyseur XML qui lit
le DDI. rdflib développerait les entités qu'un fichier RDF/XML déclare. Il
téléchargerait aussi le `@context` qu'un fichier JSON-LD désigne, sur le
réseau ou depuis un fichier local. ddigraph refuse donc un fichier RDF/XML
qui a un `DOCTYPE`. Il refuse aussi un fichier JSON-LD qui désigne un
contexte par une URL ou un nom de fichier, ou qui utilise `@import`. Les
fichiers RDF que ddigraph écrit n'ont ni l'un ni l'autre.

L'analyseur XML garde aussi ses limites de taille. Il s'arrête sur un
nœud texte de plus de 10 Mo, sur un arbre de plus de 256 niveaux ou sur
un nom de plus de 50 000 caractères, et la commande le signale. Ces
limites arrêtent les fichiers conçus pour épuiser la mémoire.
L'analyseur ne signale toutefois que les 100 premières erreurs de
syntaxe d'un fichier. Au-delà, il peut dépasser une limite sans rien
dire. Un fichier qui contient 100 erreurs de syntaxe ou plus échoue donc
lui aussi, et la commande dit pourquoi.

Un tel chargement s'arrête en cours de fichier. Ce qu'il a lu avant ce
point peut déjà être écrit. Avec `--replace`, `--strict-parsing` ou
`--resolve fail`, le fichier est lu en entier avant toute purge et toute
écriture : il échoue donc d'abord. Si vous faites confiance à un fichier
qui dépasse ces limites, levez-les avec `DDIGRAPH_XML_HUGE_TREE` :

```bash
DDIGRAPH_XML_HUGE_TREE=true ddigraph load big-survey.xml --dataset-id big
DDIGRAPH_XML_HUGE_TREE=true ddigraph validate big-survey.xml

# La même chose pour un seul chargement, sans la variable d'environnement
ddigraph load big-survey.xml --dataset-id big --tune xml_huge_tree=true
```

Le paramètre s'applique à chaque commande qui lit du XML DDI : `load`
(Codebook, DDI-L et DDI-CDI), `detect`, `validate` (avec `--shapes`
aussi), `preview` et `export`. Même activé, l'analyseur s'arrête sur un
arbre de plus de 2048 niveaux ou sur un nœud texte de plus de 1 Go
environ. L'erreur indique alors que le paramètre est déjà activé. Avec
le paramètre activé, un fichier qui contient 100 erreurs de syntaxe ou
plus est lu, et la commande consigne un avertissement indiquant que des
parties du fichier peuvent manquer.

### Options de chargement

```bash
ddigraph load FILE [OPTIONS]
Options:
  --format {auto,codebook,lifecycle,cdi,lifecycle4,cdi11,rdf}  Format d'entrée (défaut : auto)
  --dataset-id ID                     Identifiant du jeu de données (défaut : le nom du fichier)
  --dataset-name NAME                 Nom lisible du jeu de données
  --chunk-size N                      Nœuds par lot, une transaction chacun (défaut : 200)
  --memory-limit MB                   Mémoire de tri de l'analyse (défaut : 256)
  --engine {auto,lxml,rust}           Le code qui lit le fichier XML (défaut : auto)
  --resolve {exact,latest-declared,fail}  Comment une référence versionnée trouve sa cible (défaut : exact)
  --strict-parsing                    Refuser les erreurs XML et les conflits de clés avant d'écrire
  --dry-run / --validate-only         Analyser sans écrire dans Neo4j
  --replace                           Purger d'abord le jeu de données, pour tous les formats
  --validate                          Vérifier d'abord le fichier contre son XSD
  --store [DIR]                       Écrire à travers le dépôt, et envoyer le delta à Neo4j
  --fresh                             Avec --store : premier chargement par CREATE, dans une base vide
  --json                              Afficher les résultats en JSON
  --tune KEY=VALUE                    Définir n'importe quel champ de Settings (répétable)
  --config FILE                       Fichier TOML de champs Settings
```

Chaque option dédiée ci-dessus a une forme longue. Inutile d'apprendre une
option pour chaque paramètre : `--tune KEY=VALUE` définit n'importe quel
champ de `Settings` par son nom, et vous pouvez la répéter. `--config FILE`
lit une table TOML plate des mêmes champs. Une option dédiée l'emporte sur
`--tune`, qui l'emporte sur `--config`, qui l'emporte sur les variables
d'environnement.

### Exemples

```bash
# Charger en flux un DDI Codebook avec réglage de l'ingestion
ddigraph load /path/to/codebook.xml --dataset-id demo --dataset-name "Demo Survey" \
  --chunk-size 500 --log-level DEBUG
# Analyser et compter ce qui serait écrit, sans se connecter à Neo4j
ddigraph load /path/to/codebook.xml --dataset-id demo --dry-run

# Purger un jeu de données existant avant le rechargement
ddigraph load /path/to/codebook.xml --dataset-id demo --replace

# Charger un DDI-L FragmentInstance avec sortie JSON
ddigraph load /path/to/questionnaire.xml --json

# Recharger un fichier DDI-L ; les nœuds que d'autres fichiers contiennent aussi restent
ddigraph load /path/to/questionnaire.xml --replace

# Résoudre chaque référence vers la plus haute version que déclare le fichier
ddigraph load /path/to/questionnaire.xml --resolve latest-declared

# Définir n'importe quel paramètre sans option dédiée
ddigraph load /path/to/codebook.xml --dataset-id demo \
  --tune chunk_size=500 --tune strict_parsing=true

# Ou garder les mêmes paramètres dans un fichier TOML
ddigraph load /path/to/codebook.xml --dataset-id demo --config tuning.toml

# Écrire à travers le dépôt : un rechargement n'envoie à Neo4j que ce qui a
# changé, et retire ce que le fichier ne contient plus
ddigraph load /path/to/questionnaire.xml --store
```

`--store DIR` nomme le dossier du dépôt. Sans dossier, placez `--store`
après le fichier, pour qu'il ne prenne pas le nom du fichier comme dossier.
Voir [Le dépôt](../user-guide/store.md#charger-neo4j-a-travers-le-depot).

## Le dépôt {#le-depot}

`store` garde le graphe de chaque jeu de données sur disque en générations
numérotées, pour voir ce qui a changé entre deux versions d'un fichier. Il
ne demande aucune base de données. Voir [Le dépôt](../user-guide/store.md)
pour le guide complet.

```bash
ddigraph store add FILE [--dataset-id ID] [--dataset-name NAME] [--flavor F]
                        [--strict-parsing] [--resolve R] [--memory-limit MB]
                        [--engine E]
ddigraph store list
ddigraph store show DATASET [--generation N | --as-of ISO-TIME] [--json]
ddigraph store diff DATASET OLD NEW [--json]
ddigraph store changes DATASET --since N [--to M] [--json]
ddigraph store stubs DATASET [--json]
ddigraph store gc DATASET --keep N
```

| Commande | Ce qu'elle fait |
| --- | --- |
| `add` | Écrire un fichier DDI comme génération suivante de son jeu de données |
| `list` | Lister les jeux de données, avec leur HEAD et leur nombre de générations |
| `show` | Afficher le manifeste d'une génération (le HEAD par défaut), ou avec `--json` son graphe sous la forme d'`export --format json` |
| `diff` | Afficher combien de nœuds et de relations une génération ajoute, retire ou modifie ; `--json` affiche les lignes |
| `changes` | Afficher le delta de la génération N à M (le HEAD par défaut), comme `diff` ; `--json` affiche une rangée par ligne, puis la génération et sa racine. `--since 0` donne toute la génération |
| `stubs` | Lister les nœuds que le HEAD du jeu de données référence sans les contenir, et les autres jeux de données qui contiennent chacun |
| `gc` | Retirer toutes les générations sauf les N plus récentes ; le HEAD reste toujours |

Chacune accepte `--store DIR` (par défaut : `ddigraph-store`, ou
`DDIGRAPH_STORE_DIR`). Seules `add` et `gc` écrivent, et un seul processus
à la fois peut écrire un jeu de données. `add` détecte la variante du
fichier, sauf si `--flavor` en nomme une : `codebook`, `lifecycle`, `cdi`,
ou une [variante expérimentale](#variantes-experimentales).

## Réparation {#reparation}

`repair` ramène ce que Neo4j contient d'un jeu de données au HEAD du
dépôt. Elle compare les deux seau par seau, n'écrit que ce qui diffère, et
déplace le marqueur du jeu de données sur le HEAD. Voir
[Réparer Neo4j](../user-guide/store.md#reparer-neo4j).

```bash
ddigraph repair DATASET [--dry-run] [--json] [--store DIR] [options de connexion]
```

| Option | Ce qu'elle fait |
| --- | --- |
| `--dry-run` | Trouver et compter ce qui diffère, et ne rien écrire |
| `--json` | Afficher le résultat en JSON : les seaux qui différaient et les rangées de chaque sorte |
| `--store DIR` | Le dossier du dépôt (par défaut : `ddigraph-store`, ou `DDIGRAPH_STORE_DIR`) |

Elle prend les [options de connexion](#options-de-connexion) de `load`, et
écrit `chunk_size` rangées par transaction. Elle échoue si le dépôt n'a
aucune génération du jeu de données, ou si un chargement du jeu de données
est en cours.

## Liens candidats {#liens-candidats}

`match` compare les nœuds d'un type dans les HEAD de deux jeux de données du
dépôt. Elle écrit les paires qui décrivent peut-être la même chose, chacune
avec un score de Splink. Un candidat ne fusionne jamais deux nœuds. Elle
requiert l'extra `match` (`pip install "ddigraph[match]"`). Voir
[Liens candidats](../advanced/matching.md).

```bash
ddigraph match LEFT RIGHT --out FILE [--label LABEL] [--seed N] [--threshold T]
                          [--neo4j] [--store DIR] [options de connexion]
```

| Option | Ce qu'elle fait |
| --- | --- |
| `--out FILE` | Le fichier à écrire, un candidat par ligne, en JSON (obligatoire) |
| `--label LABEL` | Le type des nœuds à comparer (par défaut : `Variable`) |
| `--seed N` | La graine de l'échantillonnage aléatoire de Splink (par défaut : `42`) |
| `--threshold T` | Le plus petit score à garder, de 0 à moins de 1 (par défaut : `0.5`) |
| `--neo4j` | Écrire aussi les candidats dans Neo4j comme relations `CANDIDATE_SAME_AS`, à la place de ceux d'une exécution précédente |
| `--store DIR` | Le dossier du dépôt (par défaut : `ddigraph-store`, ou `DDIGRAPH_STORE_DIR`) |

Avec `--neo4j`, elle prend les [options de connexion](#options-de-connexion)
de `load`.

## Détection de format {#detection-de-format}

Détecter le format DDI d'un fichier sans le charger :

```bash
ddigraph detect /path/to/survey.xml

# Sortie :
# Format: lifecycle
# File: /path/to/survey.xml

ddigraph detect /path/to/survey.xml --json
# Sortie : {"path":"/path/to/survey.xml","format":"lifecycle"}

ddigraph detect /path/to/cdi-metadata.xml
# Sortie :
# Format: cdi
# File: /path/to/cdi-metadata.xml
```

Seul l'élément racine est lu, et c'est lui qui décide du format :

| Élément racine | Format |
| ---------------- | -------- |
| `codeBook` | `codebook` |
| `FragmentInstance` ou `DDIInstance` | `lifecycle` |
| `Wrapper`, ou toute racine dans un espace de noms DDI-CDI | `cdi` |

Un `DDIInstance` est `lifecycle` parce que c'est du DDI-L, même si seul un
`FragmentInstance` peut être chargé. Voir [Fichiers DDI-L](#fichiers-ddi-l).

!!! info "Modifié en 0.6.0"
    Une racine inconnue était lue comme du Codebook, tout comme un `DDIInstance`.

Toute autre racine arrête la commande avec un message qui nomme la racine
et les racines que ddigraph lit. Il en va de même d'un fichier vide, ou
d'un fichier sans élément racine. `load`, `validate`, `preview` et
`export` détectent le format de la même façon : ils s'arrêtent donc avec
le même message.

```text
Cannot tell which DDI flavor other.xml is: its root element is <StudyCatalogue>. ddigraph reads codeBook (DDI-Codebook), FragmentInstance or DDIInstance (DDI-Lifecycle), and DDI-CDI (a Wrapper root or one in a DDI-CDI namespace).
```

La fonction `detect_ddi_format()` retourne l'une des trois valeurs : `"codebook"`, `"lifecycle"` ou
`"cdi"`. Pour tout autre fichier, elle lève `ValueError` avec ce message. Pour tester un fichier
DDI-CDI, comparez `ddigraph.detect(path) == "cdi"`.

### Variantes expérimentales {#variantes-experimentales}

!!! warning "Expérimental"
    Ces deux variantes suivent des normes qui ne sont pas finales. ddigraph
    ne les détecte jamais, et elles peuvent changer dans n'importe quelle
    version.

| Variante | Norme | Élément racine |
| --- | --- | --- |
| `lifecycle4` | DDI-Lifecycle 4.0, en examen public | `ItemContainer` |
| `cdi11` | DDI-CDI 1.1, une version bêta | comme DDI-CDI 1.0 |

Vous en nommez une avec `load --format`, `store add --flavor` ou
`validate --flavor` :

```bash
ddigraph validate items.xml --flavor lifecycle4
ddigraph load items.xml --format lifecycle4
ddigraph store add items.xml --flavor lifecycle4
ddigraph load records.xml --format cdi11
```

`detect` ne retourne ni l'une ni l'autre. Une racine `ItemContainer`
l'arrête, comme toute racine qu'il ne lit pas. Un fichier DDI-CDI 1.1 garde
l'espace de noms de la 1.0 : `detect` le dit donc `cdi`. Passez
`--format cdi11` pour le lire comme du 1.1. Voir
[DDI-Lifecycle 4.0](../user-guide/lifecycle4.md) et
[DDI-CDI 1.1](../user-guide/cdi11.md) pour ce que lit chacune.

## API HTTP

`serve` lance l'API HTTP jusqu'à ce que vous l'arrêtiez. Il requiert
l'extra `api` (`pip install "ddigraph[api]"`). `/load` et `/bootstrap`
demandent aussi `DDIGRAPH_API_TOKEN`.

```bash
ddigraph serve
ddigraph serve --host 0.0.0.0 --port 9000
```

| Option | Description |
| -------- | ------------- |
| `--host` | Adresse d'écoute (par défaut : `127.0.0.1`) |
| `--port` | Port d'écoute (par défaut : `8000`, ou `8815` avec `--flight`) |
| `--flight` | Servir plutôt le dépôt, en lecture seule, avec Arrow Flight (requiert l'extra `arrow`) |
| `--allow-remote` | Avec `--flight`, permettre un `--host` que d'autres machines peuvent joindre |
| `--store DIR` | Avec `--flight`, le dossier du dépôt (par défaut : `ddigraph-store`, ou `DDIGRAPH_STORE_DIR`) |

`serve` n'a pas d'options de connexion : il lit les paramètres Neo4j dans
l'environnement ou dans un fichier `.env`. Voir [API HTTP](../user-guide/http-api.md)
pour les points d'accès.

`serve --flight` sert le dépôt avec Arrow Flight. Il ne vérifie aucun client :
il refuse donc une adresse que d'autres machines peuvent joindre, sauf si
vous ajoutez `--allow-remote`. Voir [Arrow Flight](../advanced/arrow-flight.md).

## Variables d'environnement

Exportez les informations de connexion Neo4j depuis votre shell ou un fichier `.env` :

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_NEO4J_USER=neo4j
export DDIGRAPH_NEO4J_PASSWORD=secret
export DDIGRAPH_NEO4J_DATABASE=neo4j  # optionnel, défaut : "neo4j"
```

### Correspondance complète des options et variables d'environnement

Chaque option des tableaux ci-dessous correspond 1:1 à une variable d'environnement
`DDIGRAPH_`. Une valeur prise dans l'environnement ou dans un fichier `.env` compte autant
que l'option, et l'option l'emporte si les deux sont définies. Les booléens acceptent les
chaînes vrai/faux (`true/false`, `1/0`). Les options de commande comme `--format`,
`--dataset-id`, `--json`, `--tune` et `--config` n'ont pas de variable d'environnement.

#### Options de connexion

| Option CLI | Variable d'environnement | Description |
| ---------- | --------------------- | ------------- |
| `--neo4j-uri` | `DDIGRAPH_NEO4J_URI` | URI bolt/s Neo4j |
| `--neo4j-user` | `DDIGRAPH_NEO4J_USER` | Nom d'utilisateur Neo4j |
| `--neo4j-password` | `DDIGRAPH_NEO4J_PASSWORD` | Mot de passe Neo4j |
| `--neo4j-database` | `DDIGRAPH_NEO4J_DATABASE` | Base de données cible (défaut : `neo4j`) |

#### Pool de connexions du pilote

| Option CLI | Variable d'environnement | Description |
| ---------- | --------------------- | ------------- |
| `--max-connection-pool-size` | `DDIGRAPH_MAX_CONNECTION_POOL_SIZE` | Nombre max de connexions dans le pool |
| `--connection-timeout` | `DDIGRAPH_CONNECTION_TIMEOUT` | Délai d'ouverture de connexion (secondes) |
| `--max-connection-lifetime` | `DDIGRAPH_MAX_CONNECTION_LIFETIME` | Durée de vie du pool (secondes) |
| `--session-timeout` | `DDIGRAPH_SESSION_TIMEOUT` | Obsolète, sans effet (utilisez `--transaction-timeout`) |
| `--transaction-timeout` | `DDIGRAPH_TRANSACTION_TIMEOUT` | Délai côté serveur pour chaque instruction d'un amorçage ; un chargement emploie le `db.transaction.timeout` du serveur |

#### Options TLS

| Option CLI | Variable d'environnement | Description |
| ---------- | --------------------- | ------------- |
| `--encrypted` | `DDIGRAPH_ENCRYPTED` | Activer TLS pour une URI `bolt://` ou `neo4j://` |
| `--verify-hostname` | `DDIGRAPH_VERIFY_HOSTNAME` | Vérifier le nom d'hôte dans le certificat du serveur (`--no-verify-hostname` s'en dispense) |
| `--trusted-certificates` | `DDIGRAPH_TRUSTED_CERTIFICATES` | Politique de confiance : `TRUST_SYSTEM_CA_SIGNED_CERTIFICATES`, `TRUST_ALL_CERTIFICATES` ou `TRUST_CUSTOM_CA_SIGNED_CERTIFICATES` |
| `--trusted-certificates-file` | `DDIGRAPH_TRUSTED_CERTIFICATES_FILE` | Fichier PEM des certificats d'autorité (CA) à approuver |

Les trois dernières demandent `--encrypted`. Avec une URI `+s` ou `+ssc`, ddigraph ignore
les quatre et émet un avertissement. Voir
[Exemples de configuration TLS](#exemples-de-configuration-tls).

#### Réglage de l'ingestion

| Option CLI | Variable d'environnement | Description |
| ---------- | --------------------- | ------------- |
| `--chunk-size` | `DDIGRAPH_CHUNK_SIZE` | Nœuds par lot ; chaque lot est une transaction d'écriture |
| `--memory-limit` | `DDIGRAPH_MEMORY_LIMIT_MB` | Mémoire que l'analyse peut utiliser pour trier, en Mo (par défaut : 256, au moins 16) |
| `--engine` | `DDIGRAPH_ENGINE` | Le code qui lit un fichier DDI XML : `auto` (par défaut), `lxml` ou `rust`, le moteur de `ddigraph-core`. Voir [Le moteur Rust](../advanced/rust-engine.md#quel-moteur-lit-un-fichier) |
| `--store` | `DDIGRAPH_USE_STORE` | Charger à travers le dépôt, et envoyer le delta à Neo4j |
| `--store DIR` | `DDIGRAPH_STORE_DIR` | Le dossier du dépôt (par défaut : `ddigraph-store`) |
| `--strict-parsing` | `DDIGRAPH_STRICT_PARSING` | Refuser les erreurs de syntaxe XML, et un fichier où deux éléments revendiquent une même clé, avant d'écrire |
| `--tune xml_huge_tree=true` | `DDIGRAPH_XML_HUGE_TREE` | Lever les limites de taille XML, pour les fichiers de confiance. Voir [Fichiers non fiables et volumineux](#fichiers-non-fiables-et-volumineux) |
| `--dry-run` / `--validate-only` | `DDIGRAPH_DRY_RUN` | Analyser sans écrire |
| `--replace` | `DDIGRAPH_REPLACE` | Purger d'abord le jeu de données, pour tous les formats |

`--resolve` n'a pas de variable d'environnement.

#### Journalisation

| Option CLI | Variable d'environnement | Description |
| ---------- | --------------------- | ------------- |
| `--log-level` | `DDIGRAPH_LOG_LEVEL` | Niveau de verbosité (`DEBUG`, `INFO`, etc.) |

## Exemples de configuration TLS

Il y a deux façons d'activer TLS. Choisissez-en une : elles ne se combinent pas.

- **Le schéma de l'URI.** `neo4j+s://` et `bolt+s://` utilisent TLS et font confiance aux
  autorités de certification (CA) du système. `neo4j+ssc://` et `bolt+ssc://` utilisent TLS
  et acceptent n'importe quel certificat, y compris un certificat auto-signé. Le schéma règle
  tout : avec une URI `+s` ou `+ssc`, ddigraph ignore les quatre options TLS et émet un
  avertissement.
- **Les options TLS.** Gardez une URI `bolt://` ou `neo4j://` et passez `--encrypted`.
  `--trusted-certificates-file` ou `--trusted-certificates` indique alors quels certificats
  approuver. Sans `--encrypted`, les trois autres options sont ignorées, avec un
  avertissement.

```bash
# AuraDB : le schéma +s active TLS et fait confiance aux CA du système
DDIGRAPH_NEO4J_URI=neo4j+s://<your-aura-host> \
  ddigraph bootstrap

# Déploiement privé dont le certificat est signé par votre propre CA
DDIGRAPH_NEO4J_URI=bolt://neo4j.internal:7687 \
DDIGRAPH_ENCRYPTED=true \
DDIGRAPH_TRUSTED_CERTIFICATES_FILE=/etc/ssl/certs/private-ca.pem \
  ddigraph load /path/to/codebook.xml --dataset-id demo

# Test rapide avec un certificat auto-signé. +ssc ne vérifie rien :
# évitez-le sur un réseau non fiable.
DDIGRAPH_NEO4J_URI=neo4j+ssc://neo4j.internal:7687 \
  ddigraph bootstrap
```

Un paramètre TLS incorrect arrête la commande avant toute connexion, avec un message qui
commence par `TLS settings:`. C'est le cas pour une politique de confiance inconnue, un
fichier de certificats illisible, une politique qui contredit le fichier, ou
`--verify-hostname` avec `TRUST_ALL_CERTIFICATES`.

## Relances

Chaque lot est une transaction d'écriture gérée, que le pilote Neo4j
relance en cas d'erreur passagère, comme un leader perdu ou un interblocage.
Aucun paramètre ne la règle. Un lot est contrôlé avant que sa transaction
commence : un lot que refuse la spécification de correspondance n'écrit
rien, et les lots précédents restent écrits. Rechargez le fichier pour
terminer : chaque nœud est fusionné sur sa clé.

## Exemples combinés

Extraits prêts à copier-coller pour les configurations opérationnelles courantes :

```bash
# Analyse stricte, lots plus grands, et les plus hautes versions déclarées
ddigraph load /path/to/codebook.xml --dataset-id demo \
  --strict-parsing --chunk-size 500 --resolve latest-declared

# Charger un DDI-L FragmentInstance après l'amorçage du schéma
ddigraph bootstrap
ddigraph load /path/to/questionnaire.xml --chunk-size 300

# Valider un fichier DDI-L sans écrire
ddigraph load /path/to/questionnaire.xml --dry-run --json
```

## Notes de comportement

- **Détection automatique du format** : Lorsque `--format auto` (par défaut), la CLI regarde
  d'abord l'extension du fichier. Les fichiers `.ttl`, `.turtle`, `.nt`, `.n3`, `.jsonld`,
  `.json`, `.rdf` et `.owl` sont lus comme du RDF. Tout autre fichier est lu comme du XML, et
  son élément racine indique s'il s'agit de Codebook, de DDI-L ou de CDI. Toute autre racine
  arrête la commande. Voir [Détection de format](#detection-de-format). Pour charger du
  RDF/XML enregistré en `.xml`, passez `--format rdf`.
- **Validation de l'identifiant du jeu de données** : `--dataset-id` est optionnel pour
  toutes les variantes. Par défaut, c'est le nom du fichier sans son extension, avec des
  traits de soulignement à la place des espaces, et il nomme le jeu de données que
  `--replace` purge. Un identifiant vide est refusé.
- **Dry-run** : `--dry-run` analyse le fichier et compte ce qu'il écrirait. Il ne se connecte
  jamais à Neo4j : il ne vérifie donc ni le serveur, ni les identifiants, ni la base de
  données.
- **Dry-run et replace** : `--dry-run` saute la purge demandée par `--replace` : aucune
  donnée n'est modifiée.
- **Analyse stricte vs permissive** : Le mode permissif par défaut active la récupération XML
  pour passer les balises malformées. Activez `--strict-parsing` pour échouer rapidement sur
  les erreurs de syntaxe. Un fichier qui contient 100 erreurs de syntaxe ou plus échoue aussi
  en mode permissif, sauf si `DDIGRAPH_XML_HUGE_TREE` est activé. Voir
  [Fichiers non fiables et volumineux](#fichiers-non-fiables-et-volumineux).
- **Conflits de clés** : Quand deux éléments d'un fichier revendiquent la même clé, comme
  deux éléments Codebook de même ID, le premier est gardé et l'autre est sauté. Tout ce qui
  dépend de l'élément sauté est sauté avec lui. Le chargement continue, émet un
  avertissement, et compte les éléments sautés dans `conflicts`. Avec `--strict-parsing`, le
  fichier est refusé avant toute écriture ou purge.

Voir [Architecture](../user-guide/architecture.md) et [DDI-L FragmentInstance](../user-guide/fragments.md) pour le contexte de conception.
