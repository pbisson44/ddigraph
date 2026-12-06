---
description: >-
  La variante expérimentale cdi11 : lire un fichier DDI-CDI 1.1 bêta dans le graphe.
---

# DDI-CDI 1.1 (expérimental)

!!! warning "Expérimental"
    La variante `cdi11` suit DDI-CDI 1.1, qui est une version bêta et non finale. ddigraph
    ne la détecte jamais : vous devez la nommer. Ses étiquettes et ses relations peuvent
    changer dans n'importe quelle version, au gré du standard.

La variante `cdi11` lit un fichier XML DDI-CDI 1.1 : une racine `Wrapper` ou `DDICDIModels`
qui contient les objets, comme les écrit le schéma fourni
(`schemas/ddi-cdi-1.1/xml-schema/ddi-cdi.xsd`). Elle lit un fichier comme la variante `cdi`
lit DDI-CDI 1.0, avec le même code. Un objet qui a un `ddiIdentifier` est une URN DDI. Un
objet qui a un autre identifiant est propre au jeu de données. Chaque association, comme
`Code_denotes_Category`, est une relation.

## Pourquoi il faut la nommer

DDI-CDI 1.1 garde l'espace de noms XML de la 1.0. Un fichier 1.1 ressemble donc à un
fichier 1.0, et ddigraph le lit comme `cdi` si vous ne dites rien. Un fichier qui utilise
une classe propre à la 1.1, comme `LogicalRecordRepository`, échoue alors : la 1.0 n'a pas
cette classe. Nommez la variante avec `--format cdi11` pour `load`, et avec
`--flavor cdi11` pour `validate`, `store add` et `shapes`. En Python, passez
`flavor="cdi11"`.

## Charger et valider un fichier

```bash
ddigraph validate study.xml --flavor cdi11
ddigraph load study.xml --format cdi11 --dry-run
ddigraph load study.xml --format cdi11
```

`validate` vérifie le fichier avec le schéma DDI-CDI 1.1 fourni. Le schéma bêta laisse trois
types d'éléments non définis : aucun outil XSD ne peut donc le lire tel quel. ddigraph
accepte n'importe quel contenu pour ces trois éléments, en mémoire seulement. `--dry-run`
lit le fichier et compte ce qu'il écrirait, sans rien écrire.

```python
import ddigraph

for chunk in ddigraph.ir.parse("study.xml", flavor="cdi11"):
    print(len(chunk.nodes), len(chunk.relationships))
```

## Ce qui change dans le graphe par rapport à `cdi`

- Une classe que la 1.0 étiquette garde son étiquette en 1.1, avec les mêmes propriétés. Un
  nœud que détiennent un jeu de données `cdi` et un jeu de données `cdi11` a donc les mêmes
  propriétés dans les deux.
- Un tel nœud garde une étiquette pour chaque variante. Quand l'un des deux objets est un
  `DataStore` ou un `PhysicalRecordSegment` de la 1.0, ou un `LogicalRecordRepository` ou un
  `Segment` de la 1.1, et que l'autre est d'une classe que les deux versions étiquettent, la
  seconde écriture s'arrête sur une erreur. Le premier jeu de données se lit toujours comme
  avant.
- La 1.1 retire `DataStore` et `PhysicalRecordSegment`. Les classes qui les remplacent,
  `LogicalRecordRepository` et `Segment`, reçoivent les étiquettes
  `CDILogicalRecordRepository` et `CDISegment`.
- Toute autre classe nouvelle en 1.1, comme `StatisticsCollection`, est un
  `CDIGenericEntity`, avec sa classe dans `entity_type`.
- Les types de relation sont nommés comme pour `cdi`. Deux sont nouveaux : `HAS_SEGMENT`
  (un jeu de données physique a un segment) et `HAS_WEIGHT` (une variable de pondération).
  `APPLIES_TO` et `HAS_PHYSICAL_RECORD_SEGMENT` disparaissent, car la 1.1 n'a plus
  l'association qu'ils représentent.
- En RDF, un nœud porte sa classe DDI-CDI, comme pour `cdi`. Les deux nouvelles étiquettes
  prennent la leur dans l'ontologie 1.1, qui garde l'espace de noms de la 1.0 : un
  `CDISegment` est un `cdi:Segment`.
- Les étiquettes `cdi11` n'ajoutent aucun index à Neo4j. Les index de `cdi` couvrent les
  étiquettes que les deux variantes partagent ; `CDILogicalRecordRepository` et `CDISegment`
  n'en ont aucun.
