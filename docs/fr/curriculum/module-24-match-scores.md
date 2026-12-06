---
description: >-
  Module 24 du cours ddigraph : trouver les variables que deux jeux de
  données partagent avec ddigraph match, lire le score de chaque candidat
  comme une probabilité, choisir un seuil en comptant les paires justes,
  fausses et manquées, et vérifier les candidats à la main avant
  d'enregistrer une décision.
---

# Module 24 : Trouver la même variable dans deux jeux de données

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Dire pourquoi deux fichiers qui décrivent la même variable donnent deux nœuds sans lien, et pourquoi un candidat est une supposition, pas un fait.
    - **O2.** Trouver les candidats entre deux jeux de données du dépôt avec `ddigraph match`, et lire le fichier des candidats.
    - **O3.** Lire un score comme une probabilité, et dire pourquoi la même paire peut avoir un autre score avec d'autres données.
    - **O4.** Choisir un seuil en comptant les paires justes qu'il garde, les paires fausses qu'il garde, et les paires justes qu'il manque.
    - **O5.** Nommer deux façons de manquer une vraie paire, et vérifier les candidats à la main avant d'enregistrer une décision dans DDI.

**Prérequis :** [Module 11](module-11-history-and-diffs.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur. L'extra `match`, que l'extra `all` du module 2 contient avec Python 3.12 à 3.14.

**Nouveau dans ce module :** `ddigraph match`, candidat, score, `--threshold`, `--seed`, blocage, paires justes, fausses et manquées, `ddigraph.match.candidates`

---

## 1. Deux fichiers, une variable

Chaque trimestre, l'Enquête sur la population active envoie un nouveau
fichier Codebook. La plupart de ses variables sont celles du trimestre
d'avant : AGE est toujours AGE. Mais le graphe ne le sait pas.

Les ID d'un fichier Codebook n'ont de sens que dans ce fichier. `V2` dans
un fichier et `V2` dans un autre peuvent être deux choses différentes.
ddigraph rattache donc chaque ID à son jeu de données, comme l'a montré le
module 4. Lisez le même fichier comme deux jeux de données, et AGE reçoit
deux identités :

<!-- runnable -->

```python
from ddigraph import ir, urn

for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id=dataset):
        for node in chunk.nodes:
            if node.label == "Variable" and node.properties["name"].value == "AGE":
                print(urn.text(node.identity))
```

Résultat attendu :

<!-- output -->

```text
urn:ddigraph:scoped:lfs_q3:V2
urn:ddigraph:scoped:lfs_q4:V2
```

Deux identités font deux nœuds, et aucune arête ne les relie. Quelqu'un
doit dire que c'est la même variable. Avec sept variables, vous le faites
à l'œil. Avec sept cents à chaque vague, vous voulez de l'aide.

`ddigraph match` vous aide. Il compare les nœuds de deux jeux de données,
et liste les paires qui *peuvent* décrire la même chose. Chaque paire a un
**score**, de 0 à 1. Une paire avec son score est un **candidat**.

!!! warning "Un candidat est une supposition, pas un fait"
    ddigraph ne fusionne jamais deux nœuds à cause d'un candidat, et ne
    modifie jamais un nœud. Les candidats vivent à côté du graphe, dans un
    fichier à part. Une personne, ou une règle de confiance, décide
    lesquels sont vrais. Vous enregistrez ensuite cette décision dans DDI,
    par exemple avec un concept que les deux variables partagent. Le
    prochain fichier que vous chargez le dit, et tous les outils peuvent le
    lire.

## 2. Créer une deuxième vague

Le cours a un seul fichier Codebook, pour le troisième trimestre de 2025.
Pour vous exercer, créez le fichier du quatrième trimestre à partir de
lui. L'équipe de l'enquête a fait quatre changements, comme les équipes
en font souvent d'une vague à l'autre :

| Variable | Troisième trimestre | Quatrième trimestre |
| --- | --- | --- |
| SEX | Nommée `SEX`, libellé « Sex of the person » | Nommée `GENDER`, libellé « Gender of the person » |
| HOURS | Nommée `HOURS` | Nommée `HRSMAIN`, avec le même libellé |
| EDUC | Libellé « Highest level of education » | Libellé « Highest certificate, diploma or degree » |
| AGEGRP | Libellé « Age group » | Libellé « Age group of the person » |

AGE, REGION et ILOSTAT ne changent pas. Vous connaissez donc la bonne
réponse : sept paires, une pour chaque variable. Dans le vrai travail, on
la connaît rarement. Ici, elle permet de mesurer ce que vaut
l'appariement.

Cette étape copie le fichier du troisième trimestre, crée celui du
quatrième avec Python, et ajoute les deux au dépôt :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs_q3.xml
python - <<'EOF'
from pathlib import Path

text = Path("lfs_q3.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs_q3.xml
ddigraph store add lfs_q4.xml
```

Résultat attendu :

<!-- output -->

```text
Generation 1 of dataset 'lfs_q3': 80 nodes, 48 relationships
Generation 1 of dataset 'lfs_q4': 80 nodes, 48 relationships
```

Les ID des jeux de données viennent des noms de fichiers, comme au
module 11 : `lfs_q3` et `lfs_q4`.

## 3. Trouver les candidats

`ddigraph match` prend les ID des deux jeux de données et un fichier à
écrire. Il compare les variables du HEAD de chaque jeu, et garde les
paires dont le score est d'au moins 0,5 :

<!-- runnable -->

```bash
cp tests/fixtures/lfs_codebook.xml lfs_q3.xml
python - <<'EOF'
from pathlib import Path

text = Path("lfs_q3.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")
EOF
ddigraph store add lfs_q3.xml > /dev/null
ddigraph store add lfs_q4.xml > /dev/null
ddigraph match lfs_q3 lfs_q4 --out candidates.jsonl
head -n 1 candidates.jsonl
```

Résultat attendu :

<!-- output -->

```text
5 candidates between 'lfs_q3' and 'lfs_q4' in candidates.jsonl
{"start":"...","end":"...","score":0...,"model":"splink-...","generation":[1,1]}
```

Chaque ligne du fichier est un candidat, en JSON :

| Champ | Ce qu'il contient |
| --- | --- |
| `start` | La clé du nœud dans le premier jeu de données |
| `end` | La clé du nœud dans le second jeu de données |
| `score` | La probabilité que les deux décrivent la même chose, de 0 à 1 |
| `model` | La version de Splink, l'outil qui calcule le score, puis un hachage de ses réglages et de la graine |
| `generation` | Les HEAD des deux jeux de données d'où il vient |

Splink tire certaines paires au hasard pour apprendre, alors `match` prend
une **graine** : un nombre qui fixe ces tirages. Elle vaut 42 par défaut,
et `--seed` la change. Lancez `match` deux fois avec la même graine, sur
les mêmes générations, et vous obtenez le même fichier, octet pour octet.
Ajoutez une nouvelle génération et relancez-le : les scores peuvent
changer.

## 4. Mettre des noms sur les paires

Une clé ne dit pas grand-chose à une personne. Cette étape fait le même
travail en Python, avec `ddigraph.match.candidates`. Elle lit les noms des
variables dans le dépôt, et affiche chaque candidat comme un score et deux
noms, du meilleur au moins bon :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")

store = Store("ddigraph-store")
for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in store.read(dataset):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

found = candidates(store, "lfs_q3", "lfs_q4")
for candidate in sorted(found, key=lambda c: (-c.score, names[c.start])):
    print(f"{candidate.score:.2f}  {names[candidate.start]:8} {names[candidate.end]}")
```

Résultat attendu :

<!-- output -->

```text
0.89  AGE      AGE
0.89  ILOSTAT  ILOSTAT
0.89  REGION   REGION
0.63  AGEGRP   AGEGRP
0.63  EDUC     EDUC
```

Les trois variables qui n'ont pas changé ont le meilleur score. Les deux
dont le libellé a changé ont un score plus bas, mais encore au-dessus de
0,5. Les cinq paires sont justes. Mais il manque deux paires justes : SEX
avec GENDER, et HOURS avec HRSMAIN. Les sections suivantes montrent
pourquoi.

## 5. Ce que veut dire un score

Un score est une **probabilité** : la chance, de 0 à 1, que les deux
nœuds décrivent la même chose. Vous pouvez le lire sur 100 :

| Score | Lisez-le comme |
| --- | --- |
| 0,89 | Environ 89 chances sur 100 que la paire soit juste |
| 0,5 | Autant de chances que non |
| 0,07 | Environ 7 chances sur 100 |

Splink calcule le score à partir du nom et du libellé de chaque nœud. Pour
chaque champ, il se pose deux questions :

- Quand deux nœuds sont la même chose, combien de fois leurs champs
  ressemblent-ils à ceci ? Des noms égaux sont alors fréquents.
- Quand deux nœuds ne sont *pas* la même chose, combien de fois leurs
  champs ressemblent-ils à ceci ? Des noms égaux sont alors rares.

Un champ qui ressemble à ce qu'ont les vraies paires fait monter le score.
Un champ qui ressemble à ce qu'ont les autres paires le fait baisser.
Splink apprend la seconde réponse des données elles-mêmes, à partir de
paires tirées au hasard. La même paire peut donc avoir 0,89 dans un
appariement et 0,77 dans un autre, avec d'autres données. Même une paire
parfaite n'obtient pas 1 ici. Dans un petit jeu de données, beaucoup des
paires tirées au hasard sont de vraies paires, et l'accord n'y semble pas
rare.

Lisez donc les scores d'un appariement les uns par rapport aux autres,
comme un classement. Ne les lisez pas comme une promesse, et ne comparez
pas les scores de deux appariements différents.

## 6. Voir toutes les paires que Splink a comparées

`threshold` fixe le score le plus bas à garder : 0,5 par défaut, ou
`--threshold` en ligne de commande. Un seuil de 0 garde toutes les paires
que Splink a comparées, et vous voyez ce que le seuil par défaut a laissé
de côté :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")

store = Store("ddigraph-store")
for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in store.read(dataset):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

found = candidates(store, "lfs_q3", "lfs_q4", threshold=0)
for candidate in sorted(found, key=lambda c: (-c.score, names[c.start], names[c.end])):
    print(f"{candidate.score:.2f}  {names[candidate.start]:8} {names[candidate.end]}")
```

Résultat attendu :

<!-- output -->

```text
0.89  AGE      AGE
0.89  ILOSTAT  ILOSTAT
0.89  REGION   REGION
0.63  AGEGRP   AGEGRP
0.63  EDUC     EDUC
0.07  HOURS    HRSMAIN
0.02  AGE      AGEGRP
0.02  AGEGRP   AGE
```

Trois paires de plus apparaissent :

- **HOURS avec HRSMAIN, à 0,07.** Cette paire est juste. Les libellés sont
  égaux, mais les noms sont très différents, comme ceux de la plupart des
  paires fausses. Le score baisse donc.
- **AGE avec AGEGRP, et AGEGRP avec AGE, à 0,02.** Ces paires sont
  fausses. Les noms commencent pareil, donc Splink les a comparées, mais
  presque rien d'autre ne concorde.

SEX avec GENDER n'est toujours pas là, même à 0. La section 8 explique
pourquoi.

## 7. Choisir un seuil

Un seuil coupe les paires en deux : celles que vous gardez et celles que
vous écartez. Comme vous connaissez la bonne réponse, vous pouvez compter
ce que donne chaque seuil. Chaque paire juste est soit gardée, soit
**manquée**. Chaque paire gardée est soit **juste**, soit **fausse**.

Cette étape les compte pour trois seuils :

<!-- runnable -->

```python
from pathlib import Path

from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
text = text.replace("third quarter", "fourth quarter")
text = text.replace('name="SEX"', 'name="GENDER"')
text = text.replace("Sex of the person", "Gender of the person")
text = text.replace('name="HOURS"', 'name="HRSMAIN"')
text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
Path("lfs_q4.xml").write_text(text, encoding="utf-8")

store = Store("ddigraph-store")
for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
    store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

names = {}
for dataset in ("lfs_q3", "lfs_q4"):
    for chunk in store.read(dataset):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

# La bonne réponse : les paires qui ont servi à créer le fichier du quatrième trimestre.
truth = {
    ("AGE", "AGE"),
    ("AGEGRP", "AGEGRP"),
    ("EDUC", "EDUC"),
    ("HOURS", "HRSMAIN"),
    ("ILOSTAT", "ILOSTAT"),
    ("REGION", "REGION"),
    ("SEX", "GENDER"),
}
found = candidates(store, "lfs_q3", "lfs_q4", threshold=0)
for threshold in (0.5, 0.05, 0):
    kept = {(names[c.start], names[c.end]) for c in found if c.score >= threshold}
    right = len(kept & truth)
    wrong = len(kept) - right
    missed = len(truth) - right
    print(f"threshold {threshold}: kept {len(kept)}, right {right}, wrong {wrong}, missed {missed}")
```

Résultat attendu :

<!-- output -->

```text
threshold 0.5: kept 5, right 5, wrong 0, missed 2
threshold 0.05: kept 6, right 6, wrong 0, missed 1
threshold 0: kept 8, right 6, wrong 2, missed 1
```

Un seuil plus bas garde plus de paires. Vous manquez moins de paires
justes, mais vous gardez plus de paires fausses. Deux parts le résument :

- Parmi les paires gardées, la part qui est juste. À 0,5, c'est 5 sur 5.
  À 0, c'est 6 sur 8. On l'appelle la **précision**.
- Parmi les paires justes, la part gardée. À 0,5, c'est 5 sur 7. À 0,05,
  c'est 6 sur 7. On l'appelle le **rappel**.

Aucun seuil n'est le meilleur en général. Tout dépend de ce que vous
coûte une erreur :

- Si un programme relie les paires sans que personne ne les vérifie, une
  paire fausse coûte le plus cher. Gardez un seuil haut.
- Si une personne vérifie chaque paire, une paire manquée coûte le plus
  cher : personne ne la verra. Gardez un seuil bas, et laissez la personne
  écarter les paires fausses.

Ici, 0,05 fait le mieux : il garde six paires justes et aucune fausse.
Mais vous ne l'avez su que parce que vous connaissiez la bonne réponse.
Dans le vrai travail, vérifiez un échantillon à la main, comptez comme
ici, puis choisissez un seuil.

## 8. Ce que le score ne voit pas

Même à 0, une paire juste est manquée : SEX avec GENDER. Splink ne l'a
jamais comparée.

Comparer chaque nœud à tous les autres prend trop de temps dans un grand
jeu de données. Splink ne compare donc que certaines paires : celles dont
les noms ont les mêmes trois premières lettres, ou dont les libellés ont
les mêmes cinq premières. C'est le **blocage**. `SEX` et `GENDER` n'ont
pas les mêmes premières lettres, ni « Sex of the person » et « Gender of
the person ». La paire n'est donc jamais comparée, et aucun seuil ne peut
la faire revenir.

Voici les deux façons de manquer une paire juste :

- **Le blocage** ne la compare jamais, comme SEX avec GENDER.
- **Un champ est si différent** que le score passe sous le seuil, comme
  HOURS avec HRSMAIN, dont les noms sont très différents.

Un score haut peut aussi être faux. Deux variables nommées `Q1` dans deux
enquêtes ont le même nom, mais peuvent poser des questions différentes.
Le score ne voit que le nom et le libellé : pas la question, la liste de
codes ni l'univers.

Vérifiez donc les candidats à la main, du meilleur au moins bon. Pour
chacun, regardez plus que le nom : le texte de la question, les
catégories, l'univers. Enregistrez ensuite votre décision dans DDI, comme
le disait la section 1. `ddigraph match --neo4j` écrit aussi les
candidats dans Neo4j, comme arêtes d'un type à part, pour que vous les y
regardiez. [Liens candidats](../advanced/matching.md) couvre cela, et
la façon dont le score est calculé.

## Exercices

!!! example "Mise en situation"
    Vous gérez les métadonnées d'une enquête qui change un peu à chaque
    trimestre. Avant de publier un nouveau trimestre, vous reliez chacune
    de ses variables à sa jumelle du trimestre d'avant. Vous employez
    `ddigraph match` pour trouver les paires, et vous les vérifiez avant de
    leur faire confiance.

**Exercice 1 (O1, O2).** Le fichier Codebook de l'enquête et son fichier
DDI-L, `tests/fixtures/lfs_lifecycle.xml`, décrivent les sept mêmes
variables. Ajoutez les deux au dépôt, et lancez `ddigraph match` entre
eux. Lancez-le ensuite une seconde fois dans un autre fichier, et vérifiez
que les deux fichiers sont identiques.

Résultat attendu :

```text
Generation 1 of dataset 'lfs_codebook': 80 nodes, 48 relationships
Generation 1 of dataset 'lfs_lifecycle': 87 nodes, 108 relationships
7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in first.jsonl
7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in second.jsonl
same file
```

??? success "Réponse"
    <!-- runnable -->

    ```bash
    ddigraph store add tests/fixtures/lfs_codebook.xml
    ddigraph store add tests/fixtures/lfs_lifecycle.xml
    ddigraph match lfs_codebook lfs_lifecycle --out first.jsonl
    ddigraph match lfs_codebook lfs_lifecycle --out second.jsonl
    cmp first.jsonl second.jsonl && echo "same file"
    ```

    <!-- output -->

    ```text
    Generation 1 of dataset 'lfs_codebook': 80 nodes, 48 relationships
    Generation 1 of dataset 'lfs_lifecycle': 87 nodes, 108 relationships
    7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in first.jsonl
    7 candidates between 'lfs_codebook' and 'lfs_lifecycle' in second.jsonl
    same file
    ```

    Les deux fichiers décrivent la même enquête, mais leurs nœuds ont des
    identités différentes : un ID Codebook est rattaché à son jeu de
    données, et un élément DDI-L a un URN. Le graphe contient donc deux
    nœuds pour chaque variable, et `match` trouve les sept paires. La même
    graine, sur les mêmes générations, donne le même fichier : `cmp`
    n'affiche rien quand deux fichiers sont égaux.

**Exercice 2 (O3).** Affichez les scores des sept paires de l'exercice 1,
avec deux décimales, et les noms de leurs variables. Les sept paires sont
parfaites : même nom, même libellé. Pourquoi ont-elles 0,77 ici, alors que
les paires parfaites de la section 4 avaient 0,89 ?

Résultat attendu :

```text
0.77  AGE      AGE
0.77  AGEGRP   AGEGRP
0.77  EDUC     EDUC
0.77  HOURS    HOURS
0.77  ILOSTAT  ILOSTAT
0.77  REGION   REGION
0.77  SEX      SEX
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from ddigraph import ir
    from ddigraph.match import candidates
    from ddigraph.store import Store

    store = Store("ddigraph-store")
    for dataset in ("lfs_codebook", "lfs_lifecycle"):
        path = f"tests/fixtures/{dataset}.xml"
        store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

    names = {}
    for dataset in ("lfs_codebook", "lfs_lifecycle"):
        for chunk in store.read(dataset):
            for node in chunk.nodes:
                if node.label == "Variable":
                    names[node.key] = node.properties["name"].value

    found = candidates(store, "lfs_codebook", "lfs_lifecycle")
    for candidate in sorted(found, key=lambda c: (-c.score, names[c.start])):
        print(f"{candidate.score:.2f}  {names[candidate.start]:8} {names[candidate.end]}")
    ```

    <!-- output -->

    ```text
    0.77  AGE      AGE
    0.77  AGEGRP   AGEGRP
    0.77  EDUC     EDUC
    0.77  HOURS    HOURS
    0.77  ILOSTAT  ILOSTAT
    0.77  REGION   REGION
    0.77  SEX      SEX
    ```

    Splink apprend des données elles-mêmes combien de fois les autres
    paires concordent. Ici, chaque variable a une jumelle exacte, donc
    plus de paires tirées au hasard concordent. L'accord semble moins
    rare, il compte donc moins, et le même genre de paire obtient un score
    plus bas. C'est pourquoi on compare les scores d'un appariement entre
    eux, et pas avec ceux d'un autre.

**Exercice 3 (O4).** À la section 6, HOURS avec HRSMAIN avait 0,07, et les
deux paires fausses 0,02. Choisissez un `--threshold` qui garde la paire
HOURS et aucune paire fausse, et lancez `ddigraph match` avec lui sur les
deux trimestres. Combien de candidats garde-t-il ?

Résultat attendu :

```text
6 candidates between 'lfs_q3' and 'lfs_q4' in candidates.jsonl
```

??? success "Réponse"
    Tout seuil au-dessus de 0,02 et jusqu'à 0,07 convient, par exemple
    0,05 :

    <!-- runnable -->

    ```bash
    cp tests/fixtures/lfs_codebook.xml lfs_q3.xml
    python - <<'EOF'
    from pathlib import Path

    text = Path("lfs_q3.xml").read_text(encoding="utf-8")
    text = text.replace("third quarter", "fourth quarter")
    text = text.replace('name="SEX"', 'name="GENDER"')
    text = text.replace("Sex of the person", "Gender of the person")
    text = text.replace('name="HOURS"', 'name="HRSMAIN"')
    text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
    text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
    Path("lfs_q4.xml").write_text(text, encoding="utf-8")
    EOF
    ddigraph store add lfs_q3.xml > /dev/null
    ddigraph store add lfs_q4.xml > /dev/null
    ddigraph match lfs_q3 lfs_q4 --threshold 0.05 --out candidates.jsonl
    ```

    <!-- output -->

    ```text
    6 candidates between 'lfs_q3' and 'lfs_q4' in candidates.jsonl
    ```

    Il garde les cinq paires de la section 4 et HOURS avec HRSMAIN : six
    paires justes, aucune fausse. Seule SEX avec GENDER est manquée.
    Rappelez-vous que vous n'avez pu choisir 0,05 que parce que vous
    connaissiez la bonne réponse.

**Exercice 4 (O5).** L'équipe de l'enquête renomme aussi REGION en
`PROV`, avec le libellé « Province of residence ». Ajoutez ce changement
au fichier du quatrième trimestre, lancez l'appariement avec un seuil de
0, et affichez les variables du troisième trimestre qui ont un candidat.
Quelles paires justes sont manquées, et pourquoi ?

Résultat attendu :

```text
['AGE', 'AGEGRP', 'EDUC', 'HOURS', 'ILOSTAT']
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph import ir
    from ddigraph.match import candidates
    from ddigraph.store import Store

    text = Path("tests/fixtures/lfs_codebook.xml").read_text(encoding="utf-8")
    text = text.replace("third quarter", "fourth quarter")
    text = text.replace('name="SEX"', 'name="GENDER"')
    text = text.replace("Sex of the person", "Gender of the person")
    text = text.replace('name="HOURS"', 'name="HRSMAIN"')
    text = text.replace("Highest level of education", "Highest certificate, diploma or degree")
    text = text.replace("<labl>Age group</labl>", "<labl>Age group of the person</labl>")
    text = text.replace('name="REGION"', 'name="PROV"')
    text = text.replace("Region of residence", "Province of residence")
    Path("lfs_q4.xml").write_text(text, encoding="utf-8")

    store = Store("ddigraph-store")
    for dataset, path in (("lfs_q3", "tests/fixtures/lfs_codebook.xml"), ("lfs_q4", "lfs_q4.xml")):
        store.write(dataset, ir.parse(path, dataset_id=dataset), memory_limit=64 * 2**20)

    names = {}
    for chunk in store.read("lfs_q3"):
        for node in chunk.nodes:
            if node.label == "Variable":
                names[node.key] = node.properties["name"].value

    found = candidates(store, "lfs_q3", "lfs_q4", threshold=0)
    print(sorted({names[c.start] for c in found}))
    ```

    <!-- output -->

    ```text
    ['AGE', 'AGEGRP', 'EDUC', 'HOURS', 'ILOSTAT']
    ```

    REGION et SEX n'ont aucun candidat, même à 0. Le blocage ne les a
    jamais comparées : `REGION` et `PROV` n'ont pas les mêmes trois
    premières lettres, ni « Region of residence » et « Province of
    residence » les mêmes cinq premières. Aucun seuil ne fait revenir une
    telle paire. Seule une personne qui connaît l'enquête, ou un regard sur
    les questions et les catégories, la trouve.

## Quiz

???+ question "Question 1 (O1) : Deux fichiers Codebook ont chacun une variable d'ID `V2`. Vous chargez les deux. Combien de nœuds font les deux variables ?"
    **A.** Un, puisqu'elles ont le même ID.

    **B.** Deux, puisqu'un ID Codebook est rattaché à son jeu de données.

    **C.** Un, si leurs noms sont les mêmes.

    **D.** Aucun : ddigraph refuse deux fichiers avec le même ID.

    ??? success "Réponse"
        **B.** Un ID Codebook n'a de sens que dans son fichier, alors
        ddigraph le rattache au jeu de données :
        `urn:ddigraph:scoped:lfs_q3:V2` et `urn:ddigraph:scoped:lfs_q4:V2`.
        A et C sont tentantes, mais un ID ou un nom seul ne dit pas que deux
        choses sont les mêmes. C'est pour cela que `ddigraph match` existe.

???+ question "Question 2 (O1) : `ddigraph match` trouve un candidat avec un score de 0,95. Que fait ddigraph des deux nœuds ?"
    **A.** Il les fusionne en un seul nœud.

    **B.** Il ajoute un concept commun aux deux variables.

    **C.** Rien : le candidat va dans un fichier, et les nœuds restent tels quels.

    **D.** Il supprime le nœud du jeu de données le plus ancien.

    ??? success "Réponse"
        **C.** Un candidat est une supposition, jamais un fait, même à 0,95.
        Une personne, ou une règle de confiance, décide. Vous enregistrez
        ensuite la décision dans DDI, comme le dit B, mais à la main, dans
        le prochain fichier que vous chargez.

???+ question "Question 3 (O2) : Quel champ d'une ligne du fichier des candidats dit de quelles versions des jeux de données il vient ?"
    **A.** `model`

    **B.** `generation`

    **C.** `start`

    **D.** `score`

    ??? success "Réponse"
        **B.** `generation` contient les HEAD des deux jeux de données. A
        est tentante, mais `model` nomme la version de Splink et ses
        réglages, pas les données. Après une nouvelle génération, relancez
        `match`.

???+ question "Question 4 (O3) : Une paire a 0,89 dans un appariement, et une autre paire 0,77 dans un appariement sur d'autres données. Que pouvez-vous dire ?"
    **A.** La première paire a plus de chances d'être juste que la seconde.

    **B.** Rien de sûr : chaque appariement apprend de ses propres données, donc les scores de deux appariements ne se comparent pas.

    **C.** Les deux paires sont fausses, puisqu'aucune n'a 1.

    **D.** Le second appariement a pris une moins bonne graine.

    ??? success "Réponse"
        **B.** Splink apprend des données de chaque appariement combien de
        fois les autres paires concordent. Le même genre de paire peut donc
        avoir 0,89 dans l'un et 0,77 dans l'autre, comme l'a montré
        l'exercice 2. Comparez les scores au sein d'un même appariement. C
        est tentante, mais une paire parfaite obtient rarement 1.

???+ question "Question 5 (O4) : Vous baissez le seuil de 0,5 à 0. Que se passe-t-il ?"
    **A.** Vous gardez moins de paires, et toutes sont justes.

    **B.** Vous gardez plus de paires : vous pouvez manquer moins de paires justes, mais vous gardez plus de paires fausses.

    **C.** Rien ne change, puisque les scores restent les mêmes.

    **D.** Splink compare plus de paires.

    ??? success "Réponse"
        **B.** À la section 7, passer de 0,5 à 0 a gardé trois paires de
        plus : une juste, deux fausses. D est tentante, mais le seuil ne
        fait que filtrer les paires que Splink a déjà comparées. C'est le
        blocage qui décide quelles paires il compare.

???+ question "Question 6 (O5) : Les variables `SEX` et `GENDER`, libellées Sex of the person et Gender of the person, n'ont aucun candidat, même avec un seuil de 0. Pourquoi ?"
    **A.** Leur score vaut exactement 0.

    **B.** Splink ne les a jamais comparées : leurs noms n'ont pas les mêmes trois premières lettres, ni leurs libellés les mêmes cinq premières.

    **C.** ddigraph écarte les variables dont le nom a changé.

    **D.** La graine était mauvaise.

    ??? success "Réponse"
        **B.** C'est le blocage. Une paire qu'il ne compare jamais n'est
        jamais un candidat, quel que soit le seuil. A est tentante, mais un
        seuil de 0 garde toutes les paires comparées, même celles dont le
        score vaut 0.

## Vérifiez vos acquis

- [ ] Je sais dire pourquoi deux fichiers qui décrivent la même variable donnent deux nœuds sans lien, et pourquoi un candidat est une supposition, pas un fait. (O1)
- [ ] Je sais trouver les candidats entre deux jeux de données du dépôt avec `ddigraph match`, et lire le fichier des candidats. (O2)
- [ ] Je sais lire un score comme une probabilité, et dire pourquoi la même paire peut avoir un autre score avec d'autres données. (O3)
- [ ] Je sais choisir un seuil en comptant les paires justes qu'il garde, les paires fausses qu'il garde, et les paires justes qu'il manque. (O4)
- [ ] Je sais nommer deux façons de manquer une vraie paire, et vérifier les candidats à la main avant d'enregistrer une décision dans DDI. (O5)

---

Retour à la [vue d'ensemble du cours](index.md)
