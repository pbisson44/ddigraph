# Glossaire

Définitions en langage clair de tous les termes techniques utilisés dans la documentation
de ddigraph. Si vous voyez un mot que vous ne comprenez pas, cherchez-le ici.

---

## A

### Adaptateur / Patron adaptateur

Un **adaptateur** est un bout de code qui relie deux choses qui ne « parlent » pas le même
langage. Dans ddigraph, un adaptateur prend le graphe que produit l'analyseur DDI et
l'écrit dans une base de données précise. ddigraph appelle ses adaptateurs des
**lentilles** (voir **Lentille**). Par exemple, `Neo4jLens` écrit le graphe dans Neo4j,
tandis que `NetworkXLens` l'écrit dans un graphe NetworkX en mémoire.

Le **patron adaptateur** est l'approche de conception qui rend cela possible : l'analyseur
ne se soucie pas de la base de données utilisée — il produit simplement des données, et
l'adaptateur s'occupe du reste.

### Asynchrone (async)

Un code **asynchrone** peut attendre une chose, comme une réponse du réseau, pendant qu'il
en fait une autre. Les mots-clés Python `async`/`await` contrôlent ce comportement.

Les chargements de ddigraph sont synchrones. `ddigraph.aload()` et `ddigraph.abootstrap()`
sont destinés aux programmes asynchrones : ils exécutent le même code dans un fil de
travail, pour que le programme ne soit pas bloqué pendant un chargement.

---

## B

### Écriture par lots (batch writing)

L'**écriture par lots** consiste à envoyer de nombreux enregistrements à la base de données
en un seul aller-retour, au lieu d'un enregistrement à la fois.

Imaginez poster 100 lettres : vous pourriez faire 100 allers-retours au bureau de poste,
ou toutes les mettre dans une boîte et faire 1 seul trajet. L'écriture par lots est la
deuxième approche. ddigraph utilise la clause Cypher `UNWIND` pour regrouper les
écritures, ce qui peut être de 10 à 100 fois plus rapide qu'un enregistrement à la fois.
Voir aussi **Lot**.

---

## C

### Lot (chunk)

Un **lot** est un paquet de nœuds et de relations tirés d'un fichier. ddigraph lit un
fichier comme un flux de lots, et écrit chaque lot dans Neo4j en une seule transaction.
`--chunk-size` fixe le nombre de nœuds par lot (200 par défaut).

### Codebook (DDI Codebook)

Le **DDI Codebook** est l'un des trois principaux formats DDI XML que lit ddigraph, avec
DDI-L et DDI-CDI. ddigraph en lit aussi deux expérimentaux (voir **Frontal**). Le Codebook
est le plus ancien et le plus simple. Il décrit un ensemble de données d'enquête avec un
nœud `Dataset` central connecté aux variables, questions et listes de codes.

Utilisez DDI Codebook si votre fichier XML a un élément racine comme `<codeBook>` ou
`<codebook>`.

### Conflit

Un **conflit** est un élément écarté parce qu'un élément antérieur du même fichier avait la
même clé, comme deux éléments Codebook de même `ID`. Le premier est gardé. Un chargement
compte les conflits, et `--strict-parsing` refuse un fichier qui en a. Voir
[Identité des nœuds](../user-guide/identity.md#conflits-et-analyse-stricte).

### Cypher

**Cypher** est le langage de requête utilisé par Neo4j — similaire à SQL, mais conçu pour
les graphes plutôt que les tables.

En SQL vous écrivez `SELECT * FROM utilisateurs WHERE name = 'Ada'`. En Cypher vous écrivez
`MATCH (u:User {name: 'Ada'}) RETURN u`. Cypher utilise des motifs visuels comme
`(nœud)-[:RELATION]->(autre)` pour exprimer comment les données sont connectées. Vous n'avez
pas besoin de connaître Cypher pour utiliser la CLI de ddigraph, mais c'est utile quand vous
voulez explorer vos données dans Neo4j Browser.

---

## D

### Jeu de données (dataset)

Un **jeu de données** est ce qu'écrit un chargement. Chacun a un nœud `Dataset`, nommé par
son `dataset_id` : le `--dataset-id` donné, ou le nom du fichier. Chaque nœud du chargement
le rejoint par une relation `IN_DATASET`. Un nœud que partagent deux chargements appartient
aux deux jeux de données.

### DDI

**DDI** signifie *Data Documentation Initiative* (Initiative de documentation des données).
C'est une norme internationale pour décrire les données d'enquêtes en sciences sociales —
questionnaires, variables, listes de codes. Les fichiers DDI sont des fichiers XML qui
contiennent les métadonnées (descriptions) d'un ensemble de données, pas les données elles-mêmes.

### DDI-CDI

**DDI-CDI** (DDI Cross-Domain Integration) est la version la plus récente de la norme DDI.
Elle peut décrire une plus grande variété de types de données, y compris les données
administratives et les données liées. ddigraph lit DDI-CDI avec `ddigraph.ir.parse()`, et
le charge dans Neo4j comme n'importe quelle autre variante.

### DDI-L (DDI Cycle de vie)

**DDI-L** (DDI Lifecycle, version 3.x) est un format DDI plus complexe qui prend en charge
des composants réutilisables appelés *fragments*. Chaque fragment est une pièce indépendante
de métadonnées qui peut être référencée par d'autres fragments.

ddigraph charge un fichier DDI-L dont l'élément racine est `<FragmentInstance>`, qui
contient des éléments `<Fragment>`. Une racine `<DDIInstance>` est aussi du DDI-L : ddigraph
la détecte comme `lifecycle`, et `ddigraph validate` la contrôle avec le schéma DDI-L. Mais
elle ne se charge pas, car seul un `FragmentInstance` se charge. Une racine que ddigraph ne
connaît pas lève une erreur.

---

## F

### Fragment / FragmentInstance

Un **fragment** en DDI-L est une seule unité réutilisable de métadonnées — par exemple,
une question, une variable ou un concept. Les fragments peuvent référencer d'autres
fragments par leur agence, leur ID et leur version.

Un **FragmentInstance** est un fichier DDI-L XML qui regroupe de nombreux fragments.
ddigraph charge ces fichiers avec `ddigraph load` ou `ddigraph.load()`, comme toutes les
autres variantes.

### Frontal (frontend)

Un **frontal** lit une variante DDI et la transforme en IR du graphe. ddigraph en a trois
pour les variantes stables : `ddigraph.ir.codebook`, `ddigraph.ir.lifecycle` et
`ddigraph.ir.cdi`. `ddigraph.ir.parse()` détecte ces variantes et choisit le bon.

Il en a aussi deux expérimentaux, pour des normes qui ne sont pas finales :
`ddigraph.ir.lifecycle4` (DDI-Lifecycle 4.0) et `ddigraph.ir.cdi11` (DDI-CDI 1.1). Ils ne
sont jamais détectés : il faut nommer la variante, par exemple `flavor="lifecycle4"`. Voir
[Variantes expérimentales](cli.md#variantes-experimentales).

---

## G

### Base de données graphe

Une **base de données graphe** stocke les données sous forme de nœuds (des choses) et de
relations (des connexions entre les choses), au lieu de tables et de lignes.

Une base de données relationnelle dit : « Une enquête a de nombreuses variables » en
utilisant une clé étrangère. Une base de données graphe dit : « Le nœud `Survey` est
connecté à un nœud `Variable` via une flèche `HAS_VARIABLE`. » Les bases de données graphe
rendent les requêtes complexes beaucoup plus rapides et simples.

ddigraph prend en charge Neo4j (une base de données graphe), mais aussi PostgreSQL et
DuckDB, RDF, Oxigraph, Gremlin, NetworkX, pandas et une lentille en mémoire.

### IR du graphe

L'**IR du graphe** (représentation intermédiaire) est le graphe que ddigraph lit dans un
fichier, avant qu'une base de données ne le voie : un flux de lots de valeurs `Node` et
`Relationship`, définies dans `ddigraph.ir.model`. Chaque chargement, export, aperçu et
backend lit la même IR : ils concordent donc.

---

## I

### Identité

L'**identité** d'un nœud dit quel objet DDI il représente. C'est une URN DDI, un ID qui a
pour portée son jeu de données, ou, pour un élément sans ID, une identité dérivée de son
parent et de son contenu. Chaque nœud en garde la forme texte dans `identity`. Voir
[Identité des nœuds](../user-guide/identity.md).

### iterparse

**iterparse** est un analyseur XML en flux continu. Au lieu de charger l'intégralité d'un
fichier XML en mémoire d'un coup, iterparse lit un élément à la fois, le traite, puis le
supprime.

C'est important pour les grands fichiers. Un programme qui charge d'un coup un fichier DDI
de 5 Go peut manquer de mémoire. Quand ddigraph lit avec lxml, il utilise `iterparse` de
lxml. Il trie ce qu'il lit dans une limite de mémoire, `memory_limit` (256 Mo par défaut),
et écrit le reste dans des fichiers temporaires. Il lit tout le fichier avant que sorte le
premier lot. Voir [Gros fichiers](../advanced/bulk-import.md#gros-fichiers).

libxml2, l'analyseur sous lxml, a aussi des limites de taille, par exemple sur la
profondeur d'imbrication des éléments. Un fichier qui dépasse une limite lève
`XMLLimitError`. `DDIGRAPH_XML_HUGE_TREE=true` relève ces limites, pour des fichiers de
confiance. Voir [Fichiers XML volumineux](configuration.md#fichiers-xml-volumineux).

---

## K

### Clé (key)

La **clé** d'un nœud est une empreinte de son identité : 32 caractères hexadécimaux,
unique dans le graphe. Un chargement fusionne chaque nœud sur sa clé, et
`ddigraph bootstrap` la rend unique par une seule contrainte.

### Graphe de connaissances (knowledge graph)

Un **graphe de connaissances** est une base de données graphe qui représente des faits sur
un domaine — qui est connecté à quoi, et pourquoi. Dans ddigraph, vos métadonnées DDI
deviennent un graphe de connaissances : vous pouvez poser des questions comme « quels
concepts sont couverts par cet instrument ? » ou « quelles variables partagent la même
liste de codes ? ».

---

## L

### Lentille (lens)

Une **lentille** écrit l'IR du graphe dans un backend et sait la relire. ddigraph livre des
lentilles pour Neo4j, PostgreSQL et DuckDB (`SQLLens`), RDF, Oxigraph, NetworkX et pandas,
dans `ddigraph.lens`. Il livre aussi `MemoryLens`, qui garde le graphe en mémoire et ne
demande aucun extra. Une lentille a quatre méthodes : `ddl()`, `write()`, `purge()` et
`read()`. Voir [Adaptateurs personnalisés](../user-guide/adapter.md).

---

## M

### Spécification de correspondance (mapping spec)

La **spécification de correspondance** (`ddigraph.mm`) est le seul endroit où le modèle du
graphe est écrit : chaque étiquette, les propriétés qui lui appartiennent, et chaque type
de relation. Le schéma Neo4j, les formes SHACL et le vocabulaire RDF en sont générés.

### MERGE (Neo4j)

**MERGE** est une opération Cypher qui signifie « trouve ce nœud/relation s'il existe,
ou crée-le s'il n'existe pas ». C'est comme un *upsert* en SQL.

ddigraph utilise MERGE sur la clé de chaque nœud, pour que charger le même fichier deux
fois ne crée pas de nœuds en double. Le deuxième chargement trouve les nœuds existants et
les met à jour au lieu d'en créer de nouveaux.

---

## N

### Nœud (Node)

Dans un graphe, un **nœud** est un élément ou une entité unique — comme une ligne dans
une table. Dans ddigraph, les exemples de nœuds incluent `Variable`, `QuestionItem`,
`Concept` et `Dataset`. Chaque nœud a l'étiquette `DDINode` et une étiquette de type, et
des propriétés (comme `key`, `ddi_id`, `name` et `label`) qui le décrivent.

### Relation (Relationship)

Dans un graphe, une **relation** est une connexion nommée et directionnelle entre deux
nœuds — comme une clé étrangère, mais avec une direction et un nom.
Par exemple : `(Question)-[:BELONGS_TO]->(Instrument)` signifie « cette question
appartient à cet instrument ».

---

## P

### Protocole (Python Protocol)

En Python, un **protocole** est une façon de définir quelles méthodes une classe doit avoir,
sans obliger cette classe à hériter de quoi que ce soit.

Pensez-y comme une fiche de poste : « Pour être une lentille, votre classe doit avoir les
méthodes `ddl()`, `write()`, `purge()` et `read()`. » N'importe quelle classe qui a ces
méthodes est qualifiée — elle n'a pas besoin d'être une sous-classe de quoi que ce soit.

Dans ddigraph, `ddigraph.lens.Lens` est un protocole qui définit l'interface que chaque
lentille doit implémenter.

---

## S

### Schéma / Initialisation du schéma

Un **schéma** dans Neo4j est l'ensemble des index et contraintes qui rendent les requêtes
rapides et les données cohérentes. Par exemple, la contrainte de ddigraph dit « chaque
`DDINode` doit avoir une `key` unique ».

L'**initialisation du schéma** est le processus de création de ces index et contraintes avant
de commencer à charger des données. Dans ddigraph, vous exécutez `ddigraph bootstrap`
pour le faire. C'est sûr de l'exécuter plusieurs fois — si le schéma existe déjà, rien ne change.

### Analyseur en flux (streaming parser)

Un **analyseur en flux** traite un fichier pièce par pièce, plutôt que de charger tout le
fichier en mémoire à la fois. Voir aussi : **iterparse**.

### Nœud provisoire (stub)

Un **nœud provisoire** tient la place de la cible d'une référence que le fichier n'a pas
pu résoudre, comme une version que le fichier ne déclare pas. Il porte l'étiquette
`Unresolved` et une raison, `unresolved_reason`. Un chargement ultérieur du vrai nœud le
remplit sur place. Voir [Identité des nœuds](../user-guide/identity.md#les-noeuds-provisoires).

---

## U

### UNWIND (Cypher)

**UNWIND** est une clause Cypher qui prend une liste d'éléments et traite chacun comme
une ligne séparée. ddigraph utilise UNWIND pour envoyer de nombreux enregistrements à
Neo4j en une seule requête (« voici 500 variables, créez-les toutes en même temps »)
au lieu d'envoyer une requête par enregistrement.

C'est la principale raison pour laquelle l'écriture par lots de ddigraph est rapide.
Au lieu de 500 allers-retours vers la base de données, il n'y en a qu'1.

### URN

Une **URN** (Uniform Resource Name) est un nom qui identifie une chose sans dire où elle se
trouve. Une URN DDI a la forme `urn:ddi:{agency}:{id}:{version}`. Chaque fragment DDI-L en
a une, et ddigraph s'en sert comme identité du nœud.
