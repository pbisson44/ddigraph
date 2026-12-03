---
description: >-
  Comment ddigraph nomme chaque nœud : les trois sortes d'identité, la clé,
  les URN DDI et leurs versions, --resolve, les nœuds provisoires, les
  conflits et les propriétés lisibles.
---

# Identité des nœuds

Chaque nœud qu'écrit ddigraph a une seule **identité**. Elle dit quel objet
DDI le nœud représente. Un chargement s'en sert pour fusionner un nœud avec
celui qui est déjà stocké, et pour trouver la cible de chaque référence.
Cette page explique comment un nœud est nommé, et ce qui se passe quand une
référence ne trouve pas sa cible.

Les exemples portent sur les fichiers de test, depuis un clone du dépôt.
Chargez-les d'abord :

```bash
ddigraph bootstrap
ddigraph load tests/fixtures/codebook_sample.xml --dataset-id survey_2024
ddigraph load tests/fixtures/codebook_sample.xml --dataset-id survey_2025
ddigraph load tests/fixtures/fragment_instance.xml
ddigraph load tests/fixtures/fragment_instance.xml --dataset-id questionnaire_v2
ddigraph load tests/fixtures/ir_cdi_valid.xml
```

---

## Les trois sortes d'identité

Une identité est de l'une de trois sortes. Chacune a une forme texte, que
ddigraph range dans la propriété `identity` du nœud.

| Sorte | Forme texte | Pour quoi |
| ----- | ----------- | --------- |
| URN DDI | `urn:ddi:{agency}:{id}:{version}` | Chaque fragment DDI-L, et un objet DDI-CDI muni d'un `ddiIdentifier` |
| Portée (scoped) | `urn:ddigraph:scoped:{dataset}:{id}` | Un élément Codebook muni d'un `ID`, un objet DDI-CDI muni d'un autre identifiant, et le nœud Dataset |
| Dérivée (derived) | `urn:ddigraph:derived:{clé du parent}:{rôle}:{empreinte du contenu}:{rang}` | Un élément Codebook sans `ID` |

- Une **URN DDI** est globale. La même agence, le même ID et la même version
  nomment le même objet dans tous les fichiers.
- Un ID **à portée** n'est unique qu'à l'intérieur d'un jeu de données. Un
  attribut `ID` Codebook n'est unique que dans son fichier : ddigraph y
  ajoute donc le jeu de données. Le nœud Dataset est lui aussi à portée :
  son ID est `:dataset`.
- Une identité **dérivée** nomme un élément par son nœud parent, son rôle
  sous ce parent (par exemple `question`), une empreinte de ses propres
  propriétés et un rang. Le rang ne compte que les frères identiques qui le
  précèdent. Insérer un élément sans rapport ne change donc aucune autre
  clé.

Chaque partie d'une forme texte est encodée en pourcent : deux identités ne
partagent jamais la même. Une espace devient `%20` et un deux-points `%3A`.
Le jeu de données `survey 2024` et l'ID `v:1` donnent
`urn:ddigraph:scoped:survey%202024:v%3A1`.

Compter les nœuds de chaque sorte dans un jeu de données :

```cypher
MATCH (n:DDINode)-[:IN_DATASET]->(:Dataset {dataset_id: 'survey_2024'})
RETURN CASE
         WHEN n.identity STARTS WITH 'urn:ddi:' THEN 'urn'
         WHEN n.identity STARTS WITH 'urn:ddigraph:scoped:' THEN 'scoped'
         ELSE 'derived'
       END AS kind, count(*) AS nodes
ORDER BY kind
```

```text
kind      nodes
derived   19
scoped    32
```

Les 19 nœuds dérivés sont des éléments sans `ID`, comme les douze nœuds
`DDIGenericIdentifiable` et les trois nœuds `Concept`.

---

## La clé

La clé `key` d'un nœud est une empreinte de la forme texte de son
identité : BLAKE3 sur 128 bits, écrite en 32 caractères hexadécimaux.
`ddigraph bootstrap` la rend unique, par une seule contrainte sur
l'étiquette `DDINode`. Chaque nœud Dataset note le schéma d'empreinte dans
`key_scheme`, qui vaut `b3-128/1`.

`ddigraph.urn` calcule une clé sans base de données :

<!-- runnable -->

```python
from ddigraph import urn

identity = urn.Scoped("survey_2024", "v1")
print(urn.text(identity))
print(urn.key(identity))
```

```text
urn:ddigraph:scoped:survey_2024:v1
d5e1ad8dd32f5044c0167dec5196f7b2
```

Retrouver un nœud par sa clé. L'index de la contrainte rend la recherche
rapide :

```cypher
MATCH (n:DDINode {key: 'd5e1ad8dd32f5044c0167dec5196f7b2'})
RETURN labels(n) AS labels, n.identity AS identity
```

```text
labels                   identity
["Variable", "DDINode"]  urn:ddigraph:scoped:survey_2024:v1
```

### Le même ID dans deux jeux de données

Un ID Codebook a pour portée son jeu de données. Le même fichier chargé
dans deux jeux de données donne donc deux ensembles de nœuds, qui ne se
touchent pas :

```cypher
MATCH (v:Variable {ddi_id: 'v1'})
RETURN v.dataset_id AS dataset, v.identity AS identity, v.key AS key
ORDER BY dataset
```

```text
dataset      identity                            key
survey_2024  urn:ddigraph:scoped:survey_2024:v1  d5e1ad8dd32f5044c0167dec5196f7b2
survey_2025  urn:ddigraph:scoped:survey_2025:v1  6e3f151b424b71cc05bd4e22b3fc2c76
```

Deux fichiers Codebook réutilisent souvent des ID comme `v1` pour des
variables différentes : ainsi, elles restent séparées. Rechargez un
fichier avec le même `--dataset-id` pour mettre ses nœuds à jour.

Sans `--replace`, un rechargement ne fait qu'ajouter et mettre à jour. Un
élément sans ID que vous avez modifié a une nouvelle clé : il devient donc
un nouveau nœud à côté de l'ancien. Une liste de références que vous avez
réordonnée garde aussi ses anciennes relations, car l'`ordinal` d'une
relation fait partie de son identité. Rechargez donc un fichier modifié
avec `--replace`.

Une URN DDI n'a pas de portée. Le même fichier DDI-L chargé dans deux jeux
de données donne un seul ensemble de nœuds, et chaque nœud appartient aux
deux :

```cypher
MATCH (c:Category {ddi_id: 'cat1'})-[:IN_DATASET]->(d:Dataset)
RETURN c.identity AS identity, collect(d.dataset_id) AS datasets
```

```text
identity                   datasets
urn:ddi:test.org:cat1:1.0  ["questionnaire_v2", "fragment_instance"]
```

Un nœud que contiennent des jeux de données de deux variantes, comme une
`Category` DDI-L qu'un fichier DDI-CDI nomme par son URN, porte une
étiquette de type pour chacune : `Category` et `CDICategory`. Il n'a qu'un
jeu de propriétés, et c'est le dernier chargement qui les fixe.

---

## Les propriétés lisibles

`key` et `identity` servent à ddigraph. Les propriétés suivantes sont pour
vous, et `ddigraph bootstrap` indexe la première, la quatrième et la
cinquième :

| Propriété | Ce qu'elle contient | Quels nœuds la portent |
| --------- | ------------------- | ---------------------- |
| `ddi_id` | L'ID que donne le fichier : un `ID` Codebook, un `ID` DDI-L, un identifiant DDI-CDI | Chaque nœud muni d'un ID ; pas un nœud dérivé |
| `agency` | L'agence responsable | Les nœuds DDI-L, les nœuds DDI-CDI munis d'une URN DDI, et les éléments Codebook munis d'un attribut `agency` |
| `version` | La version, telle que le fichier l'écrit | Les mêmes nœuds que `agency` |
| `urn` | L'URN DDI | Les nœuds DDI-L et les nœuds DDI-CDI munis d'une URN DDI ; un élément Codebook dont le fichier en donne une |
| `dataset_id` | Le jeu de données | Les nœuds Codebook, les nœuds DDI-CDI à portée et les nœuds Dataset |

Un nœud muni d'une URN DDI n'a pas de `dataset_id`, car il peut
appartenir à plusieurs jeux de données. Suivez plutôt ses relations
`IN_DATASET`. Les `urn`, `agency` et `version` d'un élément Codebook sont
ce que dit le fichier. Ils ne changent pas son identité, qui garde pour
portée le jeu de données :

```cypher
MATCH (v:Variable {dataset_id: 'survey_2024', ddi_id: 'v1'})
RETURN v.identity AS identity, v.urn AS urn, v.agency AS agency, v.version AS version
```

```text
identity                            urn         agency  version
urn:ddigraph:scoped:survey_2024:v1  urn:ddi:v1  NSO     1.0
```

Chaque nœud, sauf un [nœud provisoire](#les-noeuds-provisoires), a aussi un
`content_hash`, une empreinte de ses propriétés.

---

## Références et versions {#references-et-versions}

Une référence dans un fichier devient une relation. Une référence DDI-L ou
DDI-CDI nomme une agence, un ID et une version. `--resolve` (`resolve=` en
Python) fixe la façon dont un chargement trouve sa cible :

| `--resolve` | Ce qu'il fait |
| ----------- | ------------- |
| `exact` (par défaut) | La cible doit avoir la version que nomme la référence. |
| `latest-declared` | La cible est la plus haute version de la même agence et du même ID que déclare le fichier. |
| `fail` | Le chargement refuse le fichier si une référence n'a pas de cible exacte. Rien n'est purgé ni écrit. |

`latest-declared` ordonne les versions par valeur : `1.10` vient après
`1.9`. Il ne franchit jamais la limite d'une agence. Il prend la plus haute
version même quand le fichier déclare aussi celle qui est nommée. Chaque
relation de référence note comment sa cible a été trouvée, dans sa
propriété `resolution` : `exact` ou `latest-declared`. Les références
Codebook n'ont pas de version : `exact` et `latest-declared` les lisent de
la même façon.

### Un exemple complet

`tests/fixtures/ir_cdi_valid.xml` déclare la catégorie `cat-unemployed` aux
versions 1.9 et 1.10 chez `example.org`, et à la version 5 chez
`other.org`. Un code nomme la version 2.0, que personne ne déclare. Une
autre référence nomme un code absent du fichier. Chaque chargement
ci-dessous affiche aussi une ligne `Pre-ingestion:` et des lignes de journal
`INFO`, omises ici. Par défaut, les deux références aboutissent à des nœuds
provisoires :

```text
$ ddigraph load tests/fixtures/ir_cdi_valid.xml
Ingestion complete: dataset_id=ir_cdi_valid, nodes_written=15, relationships_written=9, stubs=2, references=9, resolved=7, unresolved=2, conflicts=0
```

Avec `fail`, le chargement s'arrête avant d'écrire quoi que ce soit, et
sort avec le code 1 :

```text
$ ddigraph load tests/fixtures/ir_cdi_valid.xml --resolve fail
/home/you/ddigraph/tests/fixtures/ir_cdi_valid.xml:140: <Code_denotes_Category> refers to urn:ddi:example.org:cat-unemployed:2.0, which is not in the file (version_not_in_file)
```

Avec `latest-declared`, le code atteint la version 1.10 d'`example.org`.
Ici, `--replace` supprime les nœuds du premier chargement, y compris le
nœud provisoire de la version 2.0 :

```text
$ ddigraph load tests/fixtures/ir_cdi_valid.xml --resolve latest-declared --replace
Ingestion complete: dataset_id=ir_cdi_valid, nodes_written=14, relationships_written=9, stubs=1, references=9, resolved=8, unresolved=1, conflicts=0
```

Voir comment chaque code a trouvé sa catégorie :

```cypher
MATCH (code:CDICode)-[r:DENOTES]->(cat:CDICategory)
RETURN code.ddi_id AS code, cat.identity AS category, r.resolution AS resolution
ORDER BY code
```

```text
code    category                                resolution
code-1  urn:ddi:example.org:cat-employed:1      exact
code-2  urn:ddi:example.org:cat-unemployed:1.10 latest-declared
```

La résolution ne cherche que dans le fichier. Si un chargement antérieur a
déjà stocké la cible, la relation l'atteint quand même : le nœud
provisoire a la même clé, et il ne change jamais un nœud déjà présent.

---

## Les nœuds provisoires {#les-noeuds-provisoires}

Une référence qui n'a pas de cible dans le fichier aboutit à un **nœud
provisoire** (stub). Il porte les étiquettes `DDINode` et `Unresolved`,
plus le type qu'attend la référence. Il a sa `key`, son `identity` et une
raison, `unresolved_reason`, et aucune autre propriété :

| Raison | Sens |
| ------ | ---- |
| `not_in_file` | Le fichier ne déclare aucun objet de cet ID. |
| `version_not_in_file` | Le fichier déclare l'objet, mais pas à cette version. |

Lister les nœuds provisoires :

```cypher
MATCH (s:Unresolved)
RETURN [l IN labels(s) WHERE NOT l IN ['DDINode', 'Unresolved']] AS type,
       s.identity AS identity, s.unresolved_reason AS reason
```

```text
type        identity                      reason
["CDICode"] urn:ddi:example.org:code-3:1  not_in_file
```

Un chargement ultérieur du vrai nœud remplit le nœud provisoire sur place.
Il retire l'étiquette `Unresolved` et la raison, fixe les propriétés du
nœud et garde ses relations. Enregistrez ceci sous `code-3.xml`, un fichier
qui déclare le code manquant :

```xml
<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">
  <Code>
    <identifier>
      <ddiIdentifier>
        <dataIdentifier>code-3</dataIdentifier>
        <registrationAuthorityIdentifier>example.org</registrationAuthorityIdentifier>
        <versionIdentifier>1</versionIdentifier>
      </ddiIdentifier>
    </identifier>
  </Code>
</Wrapper>
```

```text
$ ddigraph load code-3.xml
Ingestion complete: dataset_id=code-3, nodes_written=2, relationships_written=0, stubs=0, references=0, resolved=0, unresolved=0, conflicts=0
```

Le nœud est réel désormais, il appartient aux deux jeux de données, et la
liste de codes pointe toujours vers lui :

```cypher
MATCH (list:CDICodeList)-[:HAS_CODE]->(code:CDICode {ddi_id: 'code-3'})
MATCH (code)-[:IN_DATASET]->(d:Dataset)
RETURN list.ddi_id AS list, code:Unresolved AS stub, collect(d.dataset_id) AS datasets
```

```text
list                stub   datasets
labour-force-codes  false  ["code-3", "ir_cdi_valid"]
```

Une référence qui atteint un nœud d'un type où sa relation ne peut pas
aboutir ne donne ni relation ni nœud provisoire. Le chargement la compte
comme non résolue, avec la raison `wrong_label`. Dans
`codebook_sample.xml`, la variable `v1` pose une question dont un
`QuestionItem` antérieur a pris l'ID (voir
[Conflits](#conflits-et-analyse-stricte)) : sa relation `ASKED_AS`
aboutirait donc à un `QuestionItem`. `--resolve fail` refuse ce fichier
pour cette raison.

### Ce que compte un chargement

`ddigraph load` affiche les décomptes, et `ddigraph.load()` les renvoie
dans son `LoadResult` :

- `stubs` compte les nœuds provisoires écrits. Ils font partie de
  `nodes_written`.
- `references` compte les références que porte le fichier. Il vaut
  toujours `resolved` plus les décomptes `unresolved`.
- `unresolved` compte les références sans cible, par raison. Le
  récapitulatif texte en affiche le total ; `--json` donne chaque raison.

Un fichier RDF écrit par ddigraph a été résolu à son écriture : son
chargement ne compte que `nodes_written`, `relationships_written` et
`stubs`.

---

## Conflits et analyse stricte

Quand deux éléments d'un même fichier revendiquent la même clé, le
chargement garde le premier et écarte le second, avec tous les nœuds qui
en dépendent. Dans un fichier Codebook, cela arrive quand deux éléments
partagent un `ID`. L'élément gardé est le premier du fichier, et chaque
élément écarté est un **conflit**.

`tests/fixtures/codebook_sample.xml` en a trois. L'un d'eux est un
`<qstn ID="q1">` dans la variable `v1`, qui reprend l'ID d'un
`<qstnItem ID="q1">` antérieur. Le chargement émet un avertissement, et
`LoadResult.conflicts` liste chaque conflit avec sa clé, son étiquette et
l'emplacement des éléments gardé et écarté :

```text
$ ddigraph load tests/fixtures/codebook_sample.xml --dataset-id survey_2024
2026-11-21 00:57:59,929 WARNING [ddigraph.api] 3 elements of /home/you/ddigraph/tests/fixtures/codebook_sample.xml were dropped: an earlier element had the same key conflicts=3 dataset_id=survey_2024
Ingestion complete: dataset_id=survey_2024, nodes_written=52, relationships_written=20, stubs=0, references=17, resolved=16, unresolved=1, conflicts=3
```

Seul le premier `q1` est devenu un nœud :

```cypher
MATCH (n:DDINode {dataset_id: 'survey_2024', ddi_id: 'q1'})
RETURN labels(n) AS labels, n.question_text AS text
```

```text
labels                       text
["QuestionItem", "DDINode"]  Grid item detail
```

`--strict-parsing` (`DDIGRAPH_STRICT_PARSING=true`) refuse un tel fichier.
Le fichier est lu une fois sans rien écrire : rien n'est purgé ni écrit,
et le chargement sort avec le code 1 :

```text
$ ddigraph load tests/fixtures/codebook_sample.xml --strict-parsing --dataset-id strict_test
/home/you/ddigraph/tests/fixtures/codebook_sample.xml: 3 elements claim the key of an earlier element: QuestionItem a6085af806e54f1473a867b768c9fe75 at line 64 (the one at line 35 is kept); Universe a90841a086eee4c32d84b97669ef8551 at line 65 (the one at line 15 is kept); Category eec0a88f0e36ec21b87e798300cc2dcc at line 67 (the one at line 28 is kept). Strict parsing refuses the file before anything is written; without it, the first element with each key is kept and the others are skipped.
```

L'analyse stricte lève aussi une erreur sur une faute de syntaxe XML au
lieu de passer outre. Le message nomme au plus dix conflits.

---

## Venir de la 0.5

ddigraph 0.5 nommait les nœuds par d'autres propriétés, et ne donnait pas
pour portée un jeu de données aux ID Codebook. Une base chargée par la 0.5
ne correspond pas aux clés de la 0.6. Voir [Passer à la 0.6](../project/upgrading.md)
pour les étapes, et pour chaque ancien nom avec celui qui le remplace.
