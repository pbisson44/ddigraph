---
description: >-
  ddigraph match : trouver les nœuds de deux jeux de données qui décrivent peut-être la même
  chose, comme une variable dans deux vagues d'une enquête. Chaque candidat a un score de
  Splink, et ne fusionne jamais rien.
---

# Liens candidats

Deux jeux de données décrivent souvent les mêmes choses. Les vagues 1 et 2
d'une enquête ont toutes deux une variable d'âge. Mais leurs fichiers DDI
donnent à chacune son propre identifiant : le graphe contient donc deux
nœuds, sans lien entre eux.

`ddigraph match` trouve ces paires. Il compare les nœuds d'un type dans deux
jeux de données du [dépôt](../user-guide/store.md), et donne un score à
chaque paire avec [Splink](https://moj-analytical-services.github.io/splink/).
Une paire avec son score est un **candidat**.

Le [module 24](../curriculum/module-24-match-scores.md) du programme de
formation l'enseigne pas à pas : comment lire un score, et comment
choisir un seuil.

## Un candidat n'est pas un fait

Un candidat est une hypothèse. Le score dit à quel point l'hypothèse est
probable, pas qu'elle est vraie. ddigraph ne fusionne donc jamais deux nœuds
à cause d'un candidat, et ne modifie jamais un nœud :

- L'identité d'un nœud vient du fichier DDI (voir
  [Identité des nœuds](../user-guide/identity.md)). Deux nœuds ne sont le
  même nœud que si leurs fichiers le disent.
- Les candidats vivent à côté du graphe : dans un fichier, et dans Neo4j
  comme des relations d'un type à part. Supprimez-les, et le graphe est tel
  qu'il était.
- La lecture d'une lentille ne renvoie jamais une relation candidate, et une
  réparation n'en touche jamais. Le graphe relu est donc celui que décrivent
  les fichiers.

Une personne, ou une règle à laquelle vous vous fiez, décide quels candidats
sont vrais. Vous consignez alors cette décision dans le DDI, par exemple
avec un concept que partagent les deux variables.

## La commande

L'appariement vient avec l'extra `match`, qui installe Splink et DuckDB :

```bash
pip install "ddigraph[match]"
```

Ajoutez les deux jeux de données au dépôt, puis appariez-les. Ici, le même
fichier Codebook joue les deux vagues :

<!-- runnable -->

```bash
ddigraph store add codebook.xml --dataset-id wave1
ddigraph store add codebook.xml --dataset-id wave2
ddigraph match wave1 wave2 --out candidates.jsonl
```

```text
Generation 1 of dataset 'wave1': 52 nodes, 20 relationships
Generation 1 of dataset 'wave2': 52 nodes, 20 relationships
3 candidates between 'wave1' and 'wave2' in candidates.jsonl
```

```bash
ddigraph match LEFT RIGHT --out FILE [--label LABEL] [--seed N] [--threshold T]
                          [--neo4j] [--store DIR] [connection options]
```

| Option | Ce qu'elle fait |
| --- | --- |
| `--out FILE` | Le fichier à écrire, un candidat par ligne (obligatoire) |
| `--label LABEL` | Le type des nœuds à comparer (par défaut : `Variable`) |
| `--seed N` | La graine de l'échantillonnage aléatoire de Splink (par défaut : `42`) |
| `--threshold T` | Le plus petit score à garder, de 0 à moins de 1 (par défaut : `0.5`) |
| `--neo4j` | Écrit aussi les candidats dans Neo4j, comme plus bas |
| `--store DIR` | Le dossier du dépôt (par défaut : `ddigraph-store`, ou `DDIGRAPH_STORE_DIR`) |

La commande compare le HEAD de chaque jeu de données. Un nœud de remplacement
(*stub*), auquel un jeu de données ne fait que renvoyer, est laissé de côté. Un
nœud que contiennent les deux jeux de données n'est jamais apparié avec
lui-même : c'est déjà un seul nœud.

## Le fichier

Chaque ligne du fichier est un candidat, en JSON :

```json
{"start":"8b12a3a8e7b5b111c17da58af332368b","end":"392d18b0768991189be300a0fca55b3b","score":0.6539792387543253,"model":"splink-5.0.0+f679c27947b6931f","generation":[1,1]}
```

| Champ | Ce qu'il contient |
| --- | --- |
| `start` | La clé du nœud dans le jeu de données de gauche |
| `end` | La clé du nœud dans le jeu de données de droite |
| `score` | La probabilité d'appariement de Splink, de 0 à 1 |
| `model` | La version de Splink, puis un hachage des réglages et de la graine |
| `generation` | Les HEAD des jeux de gauche et de droite dont il vient |

Les lignes sont triées par `start`, puis par `end`. Deux exécutions avec la
même graine, sur les mêmes générations, écrivent le même fichier, octet pour
octet. Quand `model` ou `generation` change, les scores peuvent changer
aussi : relancez la commande après avoir ajouté une nouvelle génération.

## Dans Neo4j

Avec `--neo4j`, `match` écrit aussi chaque candidat comme une relation entre
les deux nœuds. La relation a les mêmes `score`, `model` et `generation`, et
`datasets` : les identifiants des jeux de gauche et de droite.

```text
(:DDINode)-[:CANDIDATE_SAME_AS {score, model, generation, datasets}]->(:DDINode)
```

La commande prend les [options de connexion](../reference/cli.md#options-de-connexion)
de `load`. Elle supprime d'abord les candidats
d'une exécution précédente : chaque relation `CANDIDATE_SAME_AS` qui part
d'un nœud de ce type et dont `datasets` nomme les deux mêmes jeux de
données, dans le même ordre. Une nouvelle exécution remplace donc
l'ancienne, même pour un nœud qui a quitté l'un des jeux depuis. Une
exécution sur un autre type, ou sur les deux jeux de données dans l'autre
sens, les garde. Un candidat dont Neo4j ne contient pas les nœuds, comme un
candidat d'une génération qu'il n'a pas chargée, n'est pas écrit. Chaque
transaction supprime ou écrit au plus 10 000 relations, pour qu'une grosse
exécution ne remplisse pas la mémoire du serveur. Si une exécution s'arrête
en cours de route, la suivante sur les deux mêmes jeux de données supprime
ce qu'elle a laissé.

Listez ensuite les meilleurs :

<!-- cypher: illustrative -->

```cypher
MATCH (a:Variable)-[c:CANDIDATE_SAME_AS]->(b:Variable)
WHERE c.score >= 0.9
RETURN a.name, a.label, b.name, b.label, c.score
ORDER BY c.score DESC
```

Une purge ou un chargement delta qui supprime un nœud supprime aussi ses
candidats.

## Comment le score est calculé

Le modèle est petit et fixe, pour qu'une exécution puisse être refaite :

1. Chaque nœud est son `name` et le texte de son `label`, sans espaces
   superflus et en minuscules.
2. Pour garder le travail petit, Splink ne compare que certaines paires :
   celles dont les noms partagent leurs trois premières lettres, ou dont les
   libellés partagent leurs cinq premières. C'est le **blocage**
   (*blocking*). Une paire jamais comparée n'est jamais un candidat. Si le
   blocage donne encore plus de dix millions de paires, `match` s'arrête
   avec une erreur, car Splink a besoin d'environ 1,4 Go de mémoire pour en
   noter dix millions.
   Cela arrive quand la plupart des noms commencent de la même façon, comme
   `VAR00001` à `VAR05000`, ou la plupart des libellés.
3. Pour chaque champ, une paire tombe dans l'un de quatre niveaux : égal,
   très proche (une similarité de Jaro-Winkler de 0,9 ou plus), proche (0,7
   ou plus), ou pas proche. Une valeur absente ne compte pour rien.
4. La part des vraies paires dans chaque niveau est fixe (les probabilités
   *m*). Celle des autres paires est apprise des données, par échantillonnage
   aléatoire avec la graine (les probabilités *u*).
5. Avant de regarder une paire, Splink suppose que chaque nœud a une
   correspondance de l'autre côté.
6. DuckDB tourne sur un seul fil d'exécution, pour que ses sommes
   s'additionnent toujours dans le même ordre.

## Lire les scores

Le score est une probabilité. À 0,5, une correspondance est aussi probable
que non. Près de 1, les deux champs concordent là où les autres paires
concordent rarement. Près de 0, ils divergent.

Lisez les scores d'une exécution les uns par rapport aux autres, pas comme
une promesse :

- Les probabilités *u* viennent des données. Dans un petit jeu de données,
  beaucoup des paires que Splink échantillonne sont de vraies paires. Il
  apprend donc que la concordance est courante, et même une paire parfaite
  obtient un score plus bas. Dans l'exemple ci-dessus, les trois variables
  correspondent exactement à leurs jumelles, et obtiennent pourtant 0,65.
- Une paire qui concorde sur un champ, quand l'autre champ est absent,
  obtient moins de 0,5 dès que chaque côté a quatre nœuds ou plus, et
  environ 0,4 dans un grand jeu de données. Si vos nœuds ont des noms mais pas de
  libellés, ou des libellés mais pas de noms, abaissez donc `--threshold`,
  par exemple à 0,3.
- Le blocage peut manquer une paire. `income` et `hh_income` ne partagent
  pas leurs trois premières lettres : si leurs libellés diffèrent aussi,
  Splink ne les compare jamais.
- Un nom et un libellé disent peu de chose. Deux variables nommées `q1` dans
  deux enquêtes peuvent poser des questions différentes.

Vérifiez donc les candidats à la main, les meilleurs d'abord. Un
`--threshold` de 0 garde chaque paire que Splink a comparée, ce qui aide à
voir ce qu'il a manqué. Chaque candidat gardé prend de la mémoire, environ
un demi-gigaoctet par million : essayez-le d'abord sur de petits jeux de
données.

## En Python

<!-- runnable -->

```python
from ddigraph import ir
from ddigraph.match import candidates
from ddigraph.store import Store

store = Store("ddigraph-store")
for wave in ("wave1", "wave2"):
    store.write(wave, ir.parse("codebook.xml", dataset_id=wave), memory_limit=2**26)

for candidate in candidates(store, "wave1", "wave2", label="Variable", seed=42):
    print(candidate.start, candidate.end, round(candidate.score, 2))
```

```text
8b12a3a8e7b5b111c17da58af332368b 392d18b0768991189be300a0fca55b3b 0.65
95f0a0f55d14b07a776adbfef2412ec3 c4e764fae1fb1c7518641ea3803996f3 0.65
c9a44a16fd8e1dfa93b53abafe147a3c 8f684b53f68ed602f32a4836cd84ed2a 0.65
```

`candidates` renvoie une liste de `Candidate`, avec les champs du fichier.
`ddigraph.match.write_candidates(driver, found, left=..., right=...)` les
écrit dans Neo4j, comme le fait `--neo4j`.
