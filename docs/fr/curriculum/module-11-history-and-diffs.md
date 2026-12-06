---
description: >-
  Module 11 du cours ddigraph : garder chaque version d'un fichier DDI dans
  le dépôt ddigraph comme une génération numérotée, voir ce qui a changé
  entre deux versions, lire le graphe tel qu'il était à une date donnée, et
  recharger Neo4j avec les seuls changements.
---

# Module 11 : Rechargement, historique et différences

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Ajouter un fichier DDI au dépôt comme nouvelle génération avec `ddigraph store add`, et lire `store list` et le dossier du dépôt.
    - **O2.** Lire le manifeste d'une génération avec `store show`, et trouver la génération qui était HEAD à un moment donné avec `--as-of`.
    - **O3.** Comparer deux générations avec `store diff`, et expliquer quand un nœud compte comme ajouté, retiré ou modifié.
    - **O4.** Suivre les changements d'un jeu de données avec `store changes --since N`, en ligne de commande et avec la classe `Store` en Python.

**Prérequis :** [Module 10](module-10-one-query-many-engines.md)

**Durée :** 40 min en autonomie / 55 min avec instructeur.

**Besoins :** Aucun serveur. La section 8 est facultative et utilise le serveur Neo4j du module 7.

**Nouveau dans ce module :** `ddigraph store add`, `store list`, `store show`, `store diff`, `store changes`, `--as-of`, génération, HEAD, `ddigraph.store.Store`, `ddigraph load --store`

---

## 1. Les fichiers changent

Les métadonnées ne s'écrivent pas une fois pour toutes. Une nouvelle vague
d'enquête renomme une variable, ajoute une réponse, retire une question.
Vous recevez une nouvelle version du fichier DDI, et vous voulez savoir
trois choses :

- Qu'est-ce qui a changé depuis la dernière version ?
- À quoi ressemblait le graphe à une date donnée ?
- Une base de données peut-elle recevoir les seuls changements, et non le
  fichier entier une nouvelle fois ?

Un simple `ddigraph load` ne peut pas répondre. Il fusionne le fichier dans
Neo4j, et ne garde aucune trace de la version d'avant.

Le **dépôt** (*store*) le peut. Il garde le graphe de chaque jeu de
données sur disque, dans un dossier, sous forme d'une suite de
**générations** numérotées. Chaque fois que vous ajoutez un fichier, son
graphe devient la génération suivante du jeu de données. Une génération ne
change plus une fois écrite. Le **HEAD** du jeu de données nomme sa
génération courante, la dernière écrite. Le dépôt ne demande ni base de
données ni extra.

## 2. Ajouter un fichier au dépôt

Ce module suit l'Enquête sur la population active d'exemple dans son
fichier Codebook, `tests/fixtures/lfs_codebook.xml`. Travaillez sur une
copie, `lfs.xml`, pour pouvoir la modifier ensuite. `ddigraph store add`
lit le fichier et écrit son graphe comme une génération. L'identifiant du
jeu de données est le nom du fichier sans son extension, comme pour
`load` :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml
ddigraph store list
find ddigraph-store | sort
```

Résultat attendu :

<!-- output -->

```text
Generation 1 of dataset 'lfs': 80 nodes, 48 relationships
lfs: HEAD 1, 1 generations
ddigraph-store
ddigraph-store/lfs
ddigraph-store/lfs/000001
ddigraph-store/lfs/000001/MANIFEST.json
ddigraph-store/lfs/000001/nodes.seg
ddigraph-store/lfs/000001/relationships.seg
ddigraph-store/lfs/HEAD
ddigraph-store/lfs/LOCK
```

Le dépôt est un simple dossier, `ddigraph-store` par défaut.
`--store DIR` en choisit un autre. Il contient un dossier par jeu de
données, et dans celui-ci un dossier par génération, ici `000001` :

- `MANIFEST.json` décrit la génération ;
- `nodes.seg` et `relationships.seg` contiennent le graphe, trié par clé ;
- `HEAD` contient le numéro de la génération courante ;
- `LOCK` ne laisse qu'un processus à la fois écrire le jeu de données.

## 3. Regarder une génération

`ddigraph store show` affiche le manifeste du HEAD du jeu de données :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml > /dev/null
ddigraph store show lfs
```

Résultat attendu :

<!-- output -->

```text
{
  "number": 1,
  "created": "...",
  "key_scheme": "b3-128/1",
  "dataset_id": "lfs",
  "dataset_key": "fc01e3add92c1c11565250caadaf0fb8",
  "nodes": {
    "rows": 80,
    "sha256": "...",
    "blocks": [
      {
        "first": "0dd72ce252f92a36fb4439b4e508bf78",
        "offset": 0
      }
    ]
  },
  "relationships": {
    "rows": 48,
    "sha256": "...",
    "blocks": [
      {
        "first": [
          "195bc8feaa9f94e650e87d3cf243beae",
          "ASKED_AS",
          "9b90d3520b93a9990a8649e5b6255393",
          null
        ],
        "offset": 0
      }
    ]
  },
  "model_hash": "...",
  "root": "..."
}
```

Les `...` marquent les valeurs qui changent à chaque exécution. Les champs
les plus utiles :

- `number` est le numéro de la génération, à partir de 1.
- `created` est le moment où le dépôt l'a écrite, en UTC. C'est le
  **temps de transaction** : le moment où le dépôt a appris l'existence
  du graphe, pas la date que décrivent les métadonnées.
- `dataset_key` est la clé du nœud Dataset du jeu de données.
- `rows` compte les nœuds et les relations. Le `sha256` et les `blocks`
  permettent au dépôt de vérifier chaque fichier et de sauter à une clé.
- `root` résume toute la génération en une seule empreinte. Deux
  générations qui ont la même racine contiennent le même graphe.

`--generation N` affiche une autre génération. `--json` affiche le graphe
lui-même, sous la forme de `ddigraph export --format json`.

## 4. Modifier le fichier, et l'ajouter de nouveau

Jouez maintenant le rôle de l'équipe d'enquête. Elle envoie une nouvelle
version du fichier, avec deux changements que les équipes d'enquête font
souvent :

**Une nouvelle région.** Le pays a créé une région, Central, avec des
parties du Nord et du Sud. Les catégories de REGION passent donc de cinq à
six (les libellés restent en anglais, comme dans le fichier) :

| Code | Avant | Après |
| --- | --- | --- |
| 1 | Capital region | Capital region |
| 2 | North | North |
| 3 | South | South |
| 4 | East | East |
| 5 | West | West |
| 6 | | Central |

**Une question reformulée.** Certaines personnes oubliaient leurs heures
supplémentaires dans leurs heures habituelles. La question HOURS dit donc
maintenant qu'elles comptent :

| Version | Texte de la question HOURS |
| --- | --- |
| Avant | How many hours a week do you usually work in your main job? |
| Après | How many hours a week do you usually work in your main job, including overtime? |

Ce petit bout de Python fait les deux changements, sur les lignes qui
existent déjà, pour qu'aucun autre élément ne bouge. Le fichier repart
ensuite dans le dépôt, et `store diff` compare les deux générations :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml
python - <<'EOF'
from pathlib import Path

path = Path("lfs.xml")
text = path.read_text(encoding="utf-8")
text = text.replace("<labl>West</labl></catgry>", "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>")
text = text.replace("usually work in your main job?", "usually work in your main job, including overtime?")
path.write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs.xml
ddigraph store list
ddigraph store diff lfs 1 2
```

Résultat attendu :

<!-- output -->

```text
Generation 1 of dataset 'lfs': 80 nodes, 48 relationships
Generation 2 of dataset 'lfs': 81 nodes, 49 relationships
lfs: HEAD 2, 2 generations
Nodes: 1 added, 0 removed, 2 changed
Relationships: 1 added, 0 removed
```

La nouvelle région est un nœud ajouté, une Category. Son arête
`USES_CATEGORY` depuis REGION est une relation ajoutée. La nouvelle
formulation a modifié deux nœuds, comme le montre la section suivante. La
génération 1 est toujours là, inchangée, et HEAD vaut maintenant 2.

## 5. Ce qui compte comme un changement

`store diff --json` affiche les lignes elles-mêmes. Cette étape les lit et
affiche, pour chacune, la sorte de changement, le type du nœud et son
libellé :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml > /dev/null
python - <<'EOF'
from pathlib import Path

path = Path("lfs.xml")
text = path.read_text(encoding="utf-8")
text = text.replace("<labl>West</labl></catgry>", "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>")
text = text.replace("usually work in your main job?", "usually work in your main job, including overtime?")
path.write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs.xml > /dev/null
ddigraph store diff lfs 1 2 --json | python -c "
import json, sys
delta = json.load(sys.stdin)
for kind, rows in delta.items():
    for row in rows:
        what = row.get('label') or row.get('type')
        label = row['properties'].get('label') or {}
        print(kind, what, label.get('value', ''))
"
```

Résultat attendu :

<!-- output -->

```text
added Category Central
changed Variable Usual weekly hours in the main job
changed Question How many hours a week do you usually work in your main job, including overtime?
added_relationships USES_CATEGORY
```

La Question est modifiée : son texte est nouveau. La variable HOURS est
modifiée aussi, alors que son libellé n'a pas changé. Dans un Codebook, une
variable garde une copie du texte de sa question, dans sa propriété
`question_text` : cette copie a donc changé elle aussi.

Les règles derrière ces mots :

- **Un nœud est le même nœud** dans les deux générations quand il a la
  même clé (module 4). Une clé absente de la nouvelle génération est
  **retirée** ; une clé que seule la nouvelle possède est **ajoutée**.
- **Un nœud est modifié** quand ses propriétés, son étiquette de type, la
  raison qui en fait un nœud provisoire ou sa **provenance** diffèrent. La provenance dit où le
  nœud a été lu : le chemin du fichier et la ligne. Un nœud qui a seulement
  bougé dans le fichier compte donc comme modifié, de même que chaque nœud
  d'un fichier lu depuis un autre chemin (exercice 3). Voilà pourquoi le
  bout de Python ci-dessus a gardé chaque élément sur sa ligne.
- **Une relation** se reconnaît à son départ, son type, son arrivée et son
  ordinal. Elle n'est jamais qu'ajoutée ou retirée. Quand sa résolution ou
  ses propriétés changent, l'ancienne est retirée et la nouvelle ajoutée.

## 6. Suivre les changements

`store diff` compare deux générations quelconques. `store changes` est
fait pour un programme qui suit un jeu de données. `--since N` nomme la
génération que le programme détient, et `--to M` celle qu'il veut, HEAD
par défaut. Sans `--json`, il affiche les comptes. Avec `--json`, il
affiche un objet JSON par ligne, puis une dernière ligne avec la génération
atteinte :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml > /dev/null
python - <<'EOF'
from pathlib import Path

path = Path("lfs.xml")
text = path.read_text(encoding="utf-8")
text = text.replace("<labl>West</labl></catgry>", "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>")
text = text.replace("usually work in your main job?", "usually work in your main job, including overtime?")
path.write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs.xml > /dev/null
ddigraph store changes lfs --since 1
ddigraph store changes lfs --since 1 --json
```

Résultat attendu :

<!-- output -->

```text
Nodes: 1 added, 0 removed, 2 changed
Relationships: 1 added, 0 removed
{"change":"added","row":{"key":"7f7871d6b3e7886f0c5d070a9109c442","label":"Category",...}}
{"change":"changed","row":{"key":"8108b790af0484c90f7174ca08253e3c","label":"Variable",...}}
{"change":"changed","row":{"key":"84475a04f0a2e39eefc99684d883f9fd","label":"Question",...}}
{"change":"added_relationship","row":{"type":"USES_CATEGORY","start":"2df0c080b51783641d565baffce1b668",...}}
{"generation":2,"root":"..."}
```

Les lignes viennent dans l'ordre où une base de données les applique :
relations retirées, nœuds retirés, nœuds ajoutés et modifiés, puis
relations ajoutées. Un programme applique donc les lignes dans l'ordre,
puis garde la génération de la dernière ligne comme prochain `--since`.
`--since 0` donne la génération entière, comme si le programme ne
détenait rien.

## 7. Voyager dans le temps avec --as-of

`store show --as-of TIME` affiche la génération qui était HEAD à ce
moment-là. Une heure sans décalage est en UTC. Cette étape garde l'heure
`created` de la génération 1, ajoute la génération 2, puis demande quelle
génération était HEAD à l'heure gardée, et laquelle est HEAD maintenant :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph store add lfs.xml > /dev/null
first=$(ddigraph store show lfs | python -c "import json, sys; print(json.load(sys.stdin)['created'])")
python - <<'EOF'
from pathlib import Path

path = Path("lfs.xml")
text = path.read_text(encoding="utf-8")
text = text.replace("<labl>West</labl></catgry>", "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>")
text = text.replace("usually work in your main job?", "usually work in your main job, including overtime?")
path.write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs.xml > /dev/null
ddigraph store show lfs --as-of "$first" | python -c "import json, sys; print('then:', json.load(sys.stdin)['number'])"
ddigraph store show lfs | python -c "import json, sys; print('now:', json.load(sys.stdin)['number'])"
ddigraph store show lfs --as-of 2000-01-01T00:00:00 2>&1 || echo "exit code $?"
```

Résultat attendu :

<!-- output -->

```text
then: 1
now: 2
The store has no generation of dataset 'lfs' created at or before 2000-01-01T00:00:00
exit code 1
```

Une heure antérieure à la première génération est refusée, avec le code de
sortie 1. `--as-of` marche aussi avec `--json`, pour lire tout le graphe
tel qu'il était alors (exercice 2). La [page du dépôt](../user-guide/store.md)
couvre `gc`, qui retire les anciennes générations, et `stubs`.

## 8. Facultatif : recharger Neo4j avec les seuls changements

Un chargement **à travers le dépôt** écrit le fichier comme génération
suivante, puis n'envoie à Neo4j que le delta depuis la génération que
Neo4j détient. Neo4j garde un petit nœud marqueur par jeu de données qui
nomme cette génération. Ajoutez `--store` après le fichier. Cette étape
demande le serveur Neo4j et les variables `DDIGRAPH_NEO4J_*` définies au
module 2. Elle utilise le jeu de données `m11-lfs`, et retire le jeu de
données et son marqueur à la fin :

<!-- runnable: neo4j -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs.xml
ddigraph load lfs.xml --dataset-id m11-lfs --store | tail -n 2
python - <<'EOF'
from pathlib import Path

path = Path("lfs.xml")
text = path.read_text(encoding="utf-8")
text = text.replace("<labl>West</labl></catgry>", "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>")
text = text.replace("usually work in your main job?", "usually work in your main job, including overtime?")
path.write_text(text, encoding="utf-8")
EOF
ddigraph load lfs.xml --dataset-id m11-lfs --store | tail -n 2
python - <<'EOF'
import os

from neo4j import GraphDatabase

from ddigraph.lens.neo4j import Neo4jLens

auth = (os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"])
with GraphDatabase.driver(os.environ["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
    print("purged", Neo4jLens(driver).purge("m11-lfs"), "nodes")
    driver.execute_query("MATCH (marker:DDILoad {dataset_id: $id}) DELETE marker", id="m11-lfs")
EOF
```

Résultat attendu :

<!-- output -->

```text
Ingestion complete: dataset_id=m11-lfs, nodes_written=80, relationships_written=48, ...
Store: generation=1, delta_from=None, nodes_removed=0, relationships_removed=0
Ingestion complete: dataset_id=m11-lfs, nodes_written=3, relationships_written=1, ...
Store: generation=2, delta_from=1, nodes_removed=0, relationships_removed=0
purged 81 nodes
```

Le premier chargement a écrit la génération entière : `delta_from=None`.
Le second n'a écrit que les trois nœuds et la relation qui ont changé,
comme delta depuis la génération 1. Sur un fichier de 100 000 nœuds dont dix
changent, c'est la différence entre des minutes et une seconde. La
[page du dépôt](../user-guide/store.md) explique comment une panne en
plein milieu aboutit quand même au bon graphe, et comment
`ddigraph repair` remet ce que quelqu'un a modifié à la main.

---

## Exercices

!!! example "Mise en situation"
    Vous gérez la chaîne de traitement des métadonnées d'un organisme
    statistique. Chaque trimestre, l'équipe de l'Enquête sur la population
    active envoie de nouvelles versions de ses fichiers DDI. Vos
    utilisateurs demandent ce qui a changé, et le site web ne veut que les
    changements.

**Exercice 1 (O1).** Créez un dépôt dans un dossier nommé `agency-store`
(employez `--store`). Ajoutez le fichier DDI-L de l'enquête,
`tests/fixtures/lfs_lifecycle.xml`, comme jeu de données `lfs-lifecycle`,
et son fichier DDI-CDI, `tests/fixtures/lfs_cdi.xml`, comme jeu de données
`lfs-cdi`. Listez ensuite le dépôt.

Résultat attendu :

```text
Generation 1 of dataset 'lfs-lifecycle': 87 nodes, 108 relationships
Generation 1 of dataset 'lfs-cdi': 91 nodes, 92 relationships
lfs-cdi: HEAD 1, 1 generations
lfs-lifecycle: HEAD 1, 1 generations
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    ddigraph store add tests/fixtures/lfs_lifecycle.xml --dataset-id lfs-lifecycle --store agency-store
    ddigraph store add tests/fixtures/lfs_cdi.xml --dataset-id lfs-cdi --store agency-store
    ddigraph store list --store agency-store
    ```

    <!-- output -->

    ```text
    Generation 1 of dataset 'lfs-lifecycle': 87 nodes, 108 relationships
    Generation 1 of dataset 'lfs-cdi': 91 nodes, 92 relationships
    lfs-cdi: HEAD 1, 1 generations
    lfs-lifecycle: HEAD 1, 1 generations
    ```

    Chaque jeu de données a son dossier et son HEAD : un même dépôt
    contient donc de nombreux fichiers, de toute variante, ici la même
    enquête dans deux d'entre elles. `store list` trie les jeux de données
    par identifiant.

**Exercice 2 (O2).** Créez les deux générations de `lfs` comme à la
section 4, en gardant l'heure `created` de la génération 1. Employez
ensuite `store show --as-of` avec `--json` pour afficher le texte de la
question HOURS (identifiant DDI `Q-HOURS`) tel qu'il était à ce
moment-là, et `store show --json` pour l'afficher maintenant.

Résultat attendu :

```text
then: How many hours a week do you usually work in your main job?
now: How many hours a week do you usually work in your main job, including overtime?
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    cp tests/fixtures/lfs_codebook.xml lfs.xml
    ddigraph store add lfs.xml > /dev/null
    first=$(ddigraph store show lfs | python -c "import json, sys; print(json.load(sys.stdin)['created'])")
    python - <<'EOF'
    from pathlib import Path

    path = Path("lfs.xml")
    text = path.read_text(encoding="utf-8")
    text = text.replace("<labl>West</labl></catgry>", "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>")
    text = text.replace("usually work in your main job?", "usually work in your main job, including overtime?")
    path.write_text(text, encoding="utf-8")
    EOF
    ddigraph store add lfs.xml > /dev/null
    cat > label.py <<'EOF'
    import json
    import sys

    graph = json.load(sys.stdin)
    for node in graph["nodes"]:
        if node["properties"].get("ddi_id") == "Q-HOURS":
            print(sys.argv[1], node["properties"]["label"]["value"])
    EOF
    ddigraph store show lfs --as-of "$first" --json | python label.py then:
    ddigraph store show lfs --json | python label.py now:
    ```

    <!-- output -->

    ```text
    then: How many hours a week do you usually work in your main job?
    now: How many hours a week do you usually work in your main job, including overtime?
    ```

    La génération 1 ne change jamais : `--as-of` relit donc le graphe
    exactement tel qu'il était à son écriture. Dans le JSON, une propriété
    texte est un objet avec sa `value` et sa `lang`.

**Exercice 3 (O3).** Un collègue renomme le fichier avant de l'ajouter de
nouveau, sans rien changer à son contenu. Ajoutez `lfs.xml`, copiez-le
sous le nom `renamed.xml`, ajoutez la copie au même jeu de données avec
`--dataset-id lfs`, et affichez la différence. Expliquez le résultat.

Résultat attendu :

```text
Generation 2 of dataset 'lfs': 80 nodes, 48 relationships
Nodes: 0 added, 0 removed, 80 changed
Relationships: 0 added, 0 removed
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    cp tests/fixtures/lfs_codebook.xml lfs.xml
    ddigraph store add lfs.xml > /dev/null
    cp lfs.xml renamed.xml
    ddigraph store add renamed.xml --dataset-id lfs
    ddigraph store diff lfs 1 2
    ```

    <!-- output -->

    ```text
    Generation 2 of dataset 'lfs': 80 nodes, 48 relationships
    Nodes: 0 added, 0 removed, 80 changed
    Relationships: 0 added, 0 removed
    ```

    Chaque nœud est modifié, alors qu'aucune valeur ne l'est. La provenance
    de chaque nœud contient le chemin du fichier, et ce chemin a changé.
    Gardez donc le fichier d'un jeu de données à un seul chemin, ou
    attendez-vous à une différence qui liste chaque nœud.

**Exercice 4 (O4).** Créez les deux générations de `lfs` comme à la
section 4. Écrivez ensuite un script Python qui emploie
`ddigraph.store.Store` pour afficher le HEAD du jeu de données, le nombre
de nœuds de chaque génération, le libellé de chaque nœud ajouté et le type
de chaque nœud modifié de la génération 1 à la 2, et chaque ligne de
`changes(since=1)`, avec le nom de classe de la ligne.

Résultat attendu :

```text
HEAD 2
generation 1: 80 nodes
generation 2: 81 nodes
added: ['Central']
changed: ['Variable', 'Question']
added Node
changed Node
changed Node
added_relationship Relationship
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import shutil
    from pathlib import Path

    from ddigraph import ir
    from ddigraph.store import Store

    shutil.copyfile("tests/fixtures/lfs_codebook.xml", "lfs.xml")
    store = Store("ddigraph-store")
    store.write("lfs", ir.parse("lfs.xml", dataset_id="lfs"), memory_limit=64 * 2**20)

    path = Path("lfs.xml")
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "<labl>West</labl></catgry>",
        "<labl>West</labl></catgry><catgry><catValu>6</catValu><labl>Central</labl></catgry>",
    )
    text = text.replace(
        "usually work in your main job?", "usually work in your main job, including overtime?"
    )
    path.write_text(text, encoding="utf-8")
    store.write("lfs", ir.parse("lfs.xml", dataset_id="lfs"), memory_limit=64 * 2**20)

    print("HEAD", store.head("lfs"))
    for generation in store.generations("lfs"):
        print(f"generation {generation.number}: {generation.nodes.rows} nodes")

    delta = store.diff("lfs", 1, 2)
    print("added:", [node.properties["label"].value for node in delta.added])
    print("changed:", [node.label for node in delta.changed])

    for change, row in store.changes("lfs", since=1):
        print(change, type(row).__name__)
    ```

    <!-- output -->

    ```text
    HEAD 2
    generation 1: 80 nodes
    generation 2: 81 nodes
    added: ['Central']
    changed: ['Variable', 'Question']
    added Node
    changed Node
    changed Node
    added_relationship Relationship
    ```

    `Store.write` prend n'importe quel flux de graphe, ici celui
    d'`ir.parse`, et une limite de mémoire pour son tri. `diff` donne tout
    le delta d'un coup ; `changes` le diffuse en paires
    `(change, row)`, chaque ligne étant un `Node` ou une `Relationship` de
    l'IR, dans l'ordre où une base de données les applique.

---

## Quiz

???+ question "Question 1 (O1) : Vous ajoutez une nouvelle version d'un fichier au dépôt. Qu'advient-il de la génération précédente ?"
    **A.** Elle est remplacée par la nouvelle.

    **B.** Elle reste sur disque, inchangée ; HEAD nomme maintenant la nouvelle génération.

    **C.** Elle est fusionnée avec la nouvelle, comme `ddigraph load` fusionne.

    **D.** Elle est supprimée une fois la nouvelle écrite.

    ??? success "Réponse"
        **B.** Une génération ne change plus une fois écrite, et les
        anciennes restent jusqu'à ce que `store gc` les retire. C est
        tentant, car c'est ce que fait un simple chargement dans Neo4j,
        mais le dépôt garde chaque version entière.

???+ question "Question 2 (O2) : Le `created` d'un manifeste vaut `2026-03-02T09:15:00Z`, mais l'enquête décrit 2025. Qu'enregistre `created` ?"
    **A.** La période de référence de l'enquête.

    **B.** La date de la citation du fichier DDI.

    **C.** Le moment où le dépôt a écrit la génération, en UTC : quand le dépôt a appris l'existence du graphe.

    **D.** La dernière fois que quelqu'un a lu la génération.

    ??? success "Réponse"
        **C.** C'est le temps de transaction. A et B sont tentants, car ce
        sont des dates qui concernent les métadonnées, mais le dépôt ne
        les lit jamais : le DDI les garde dans ses propres versions et
        dates.

???+ question "Question 3 (O2) : Vous lancez `store show lfs --as-of 2026-03-01T12:00:00`. La génération 1 a été créée à 9 h UTC ce jour-là, et la génération 2 à 15 h UTC. Laquelle obtenez-vous ?"
    **A.** La génération 1, la plus récente créée à cette heure ou avant.

    **B.** La génération 2, la plus proche dans le temps.

    **C.** Une erreur, puisqu'aucune génération n'a été créée exactement à 12 h.

    **D.** Cela dépend du fuseau horaire de votre ordinateur.

    ??? success "Réponse"
        **A.** `--as-of` donne la génération qui était HEAD à ce moment-là.
        D est tentant, mais une heure sans décalage est toujours lue en
        UTC, quel que soit le fuseau horaire de votre ordinateur.

???+ question "Question 4 (O3) : Vous ajoutez une ligne vide en haut d'un fichier DDI et l'ajoutez de nouveau au dépôt. Que rapporte `store diff` ?"
    **A.** Aucun changement, puisqu'aucune valeur n'a changé.

    **B.** Chaque nœud dont l'élément commence sous la nouvelle ligne est modifié, car sa ligne fait partie de sa provenance.

    **C.** Chaque nœud est retiré puis ajouté de nouveau.

    **D.** Seul le nœud Dataset est modifié.

    ??? success "Réponse"
        **B.** La clé ne change pas : rien n'est retiré ni ajouté (C). Mais
        la provenance contient la ligne : les nœuds qui ont bougé sont
        modifiés. A est ce qu'on pourrait attendre, et c'est pourquoi la
        section 4 modifie le fichier sans ajouter de lignes.

???+ question "Question 5 (O3) : Une référence passe de la deuxième à la première place d'une liste ordonnée. Comment la différence la montre-t-elle ?"
    **A.** Comme une relation modifiée.

    **B.** Comme une relation retirée et une relation ajoutée, puisque l'ordinal fait partie de son identité.

    **C.** Elle ne la montre pas : l'ordre n'est pas stocké.

    **D.** Comme un nœud modifié au départ de la relation.

    ??? success "Réponse"
        **B.** Une relation se reconnaît à son départ, son type, son arrivée
        et son ordinal : un nouvel ordinal fait donc une nouvelle relation.
        A est tentant, mais une relation n'est jamais « modifiée », seulement
        retirée et ajoutée.

???+ question "Question 6 (O4) : Un programme a appliqué les lignes de `store changes lfs --since 3 --json`. Quel `--since` doit-il passer la prochaine fois ?"
    **A.** 3 encore, par prudence.

    **B.** 4.

    **C.** La `generation` de la dernière ligne de la sortie qu'il a appliquée.

    **D.** 0, pour tout recevoir.

    ??? success "Réponse"
        **C.** La dernière ligne nomme la génération à laquelle mènent les
        lignes, qui peut être plus d'une étape après 3. B suppose une
        nouvelle génération par exécution, ce qui est souvent faux. D
        fonctionne, mais envoie le graphe entier à chaque fois.

---

## Vérifiez vos acquis

- [ ] Je sais ajouter un fichier DDI au dépôt comme nouvelle génération avec `ddigraph store add`, et lire `store list` et le dossier du dépôt. (O1)
- [ ] Je sais lire le manifeste d'une génération avec `store show`, et trouver la génération qui était HEAD à un moment donné avec `--as-of`. (O2)
- [ ] Je sais comparer deux générations avec `store diff`, et expliquer quand un nœud compte comme ajouté, retiré ou modifié. (O3)
- [ ] Je sais suivre les changements d'un jeu de données avec `store changes --since N`, en ligne de commande et avec la classe `Store` en Python. (O4)

---

Suivant : [Module 12 : Construire votre propre chaîne et votre lentille](module-12-your-own-pipeline.md)
