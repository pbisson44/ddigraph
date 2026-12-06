---
description: >-
  La variante expérimentale lifecycle4 : lire un fichier DDI-Lifecycle 4.0 en examen public dans le graphe.
---

# DDI-Lifecycle 4.0 (expérimental)

!!! warning "Expérimental"
    DDI-Lifecycle 4.0 est en examen public. Ce n'est pas une norme finale.
    ddigraph ne lit un fichier 4.0 que si vous nommez la variante `lifecycle4` :
    il n'en détecte jamais. Cette variante peut changer dans n'importe quelle
    version, comme la norme.

## Ce qu'elle lit

Un fichier DDI-Lifecycle 4.0 est un `ItemContainer` dans l'espace de noms
`ddi:instance:4_0`. Il peut d'abord lister des éléments `TopLevelReference`.
Viennent ensuite ses items :

```xml
<ItemContainer xmlns="ddi:instance:4_0">
  <TopLevelReference>
    <URN>urn:ddi:example.org:inst-1:1</URN>
    <Agency>example.org</Agency><ID>inst-1</ID><Version>1</Version>
    <TypeOfObject>Instrument</TypeOfObject>
  </TopLevelReference>
  <Instrument>
    <URN>urn:ddi:example.org:inst-1:1</URN>
    <Agency>example.org</Agency><ID>inst-1</ID><Version>1</Version>
    <InstrumentName xml:lang="en">Health survey</InstrumentName>
    <ControlConstructReference>
      <URN>urn:ddi:example.org:seq-1:1</URN>
      <Agency>example.org</Agency><ID>seq-1</ID><Version>1</Version>
      <TypeOfObject>Sequence</TypeOfObject>
    </ControlConstructReference>
  </Instrument>
</ItemContainer>
```

Le graphe a la forme d'un [graphe DDI-L 3](fragments.md) :

- **Items.** Chaque item est un nœud. Son étiquette est le nom de son
  élément, comme `Instrument`, `CodeList` ou `Category`. Son identité est
  l'URN de son `Agency`, de son `ID` et de sa `Version`.
- **Nœuds imbriqués.** Un élément dans un item est aussi un nœud quand il a
  sa propre identité et que DDI-L 3 a une étiquette pour lui. Un `Code` dans
  sa `CodeList` en est un. Son parent le contient (`CONTAINS`), dans l'ordre
  du document.
- **Références.** Chaque référence est une relation, du nom que lui donne
  DDI-L 3. Une `ControlConstructReference` est `HAS_CONSTRUCT`, et une
  `ConceptReference` est `USES_CONCEPT`. Une référence nouvelle en 4.0
  prend le nom de son élément sans `Reference`, en majuscules. Ainsi une
  `BroaderReference` est `BROADER`.
- **Points d'entrée.** Une `TopLevelReference` est une relation
  `HAS_ENTRY_POINT` depuis le nœud Dataset, comme en DDI-L 3. Il en va de
  même de chaque `Instrument` et de chaque `StudyUnit` du fichier.
- **Résolution.** Les références se résolvent comme en DDI-L 3, selon
  `--resolve`, et jamais d'une agence à une autre. Une référence à un item
  que le fichier ne contient pas aboutit à un nœud provisoire. Son étiquette
  est le `TypeOfObject` de la référence.
- **Texte.** Les noms et les libellés gardent leur langue, d'après
  `xml:lang`.

## Charger et valider un fichier

Nommez la variante à chaque commande :

```bash
ddigraph validate items.xml --flavor lifecycle4
ddigraph load items.xml --format lifecycle4
ddigraph store add items.xml --flavor lifecycle4
```

`validate` vérifie le fichier par rapport au schéma 4.0 fourni,
`schemas/ddi-l4/lifecycle40.xsd`. Sans la variante, chaque commande
s'arrête, car elle ne peut pas savoir de quelle variante est le fichier.

Le type `decimal` du schéma a une valeur minimale et une valeur maximale de
29 chiffres. lxml sous Windows ne lit pas des nombres aussi longs : ddigraph
retire donc ces deux limites, en mémoire seulement et sur tous les systèmes.
Un décimal a toujours au plus 29 chiffres.

En Python, donnez la variante à `ddigraph.ir.parse` et écrivez le flux
avec une lentille :

```python
from ddigraph import ir
from ddigraph.lens.memory import MemoryLens

lens = MemoryLens()
lens.write(ir.parse("items.xml", flavor="lifecycle4", dataset_id="items"), dataset_id="items")
```

## Ce qu'elle ne fait pas encore

- **Certaines propriétés.** Elle lit le libellé de chaque nœud, le libellé
  d'une catégorie et le nombre de constructions d'une séquence. Le type de
  réponse d'une grille vaut `code` quand une des dimensions de la grille a
  une liste de codes, et n'est pas fixé sinon. La version 4.0 place
  d'autres propriétés de DDI-L 3 dans de nouveaux éléments. Celles-ci ne
  sont pas encore lues : le texte et le type de réponse d'une question, le
  texte d'une mesure, le titre d'une étude, le nombre de codes d'une liste
  de codes, le nombre de catégories d'un schéma de catégories, la condition
  d'une construction et le type de représentation d'une variable.
- **Certains noms.** Elle lit le nom d'un nœud dans l'élément où DDI-L 3 le
  lit. Certains nœuds de la version 4.0 gardent leur nom dans un autre
  élément, comme `ArchiveModuleName` ou `DevelopmentActivityName`. Ces noms
  ne sont pas encore lus : ceux d'`Archive`, de `ConceptualComponent`, de
  `DataCollection`, de `DDIProfile`, de `GenericMap`, de `LogicalProduct`,
  de `Methodology` et de `PhysicalDataProduct`, des six activités de
  développement, et des nœuds d'accès et de paramètre.
- **Copies d'objets.** La version 4.0 écrit certaines références sous la
  forme d'une copie de l'objet qu'elles nomment, et non d'une référence.
  Une `CodeReference` dans une `CategoryValue` en est une : c'est un `Code`
  entier. Il en va de même d'un élément dont le nom finit par
  `_IdentifiableType`, et de la `LocationValue` qu'une `LocationValue`
  remplace ou précède. Une copie n'a pas de `TypeOfObject`. ddigraph ne la
  lit pas : il ne fait aucun nœud ni aucune relation de la copie ou de ce
  qu'elle contient.
- **Un nœud en deux versions.** Un nœud que détiennent un jeu de données
  DDI-L 3 et un jeu de données 4.0 garde une étiquette pour chacun. La
  plupart des étiquettes sont les mêmes dans les deux versions, mais la
  version 4.0 renomme certains objets. Quand chacun des deux noms du nœud
  est une étiquette que seule sa version a, comme une `CategoryMap` de la
  version 3.3 que la version 4.0 appelle `GenericMap`, le nœud garde les
  deux étiquettes et se relit dans chaque jeu de données. Quand les deux
  fichiers contiennent l'objet, qu'un des noms est une étiquette des deux
  versions et que l'autre ne l'est pas, la seconde écriture s'arrête sur
  une erreur, et le premier jeu de données se lit toujours comme avant. Un
  `RecordLayout` de la version 3.3 que la version 4.0 appelle
  `ProprietaryRecordLayout` est un tel nœud, car la version 4.0 a aussi un
  `RecordLayout`. Chargez ces deux versions dans deux bases de données. Un
  fichier 4.0 qui ne fait que renvoyer à un tel nœud n'est pas refusé : il
  lit le nœud comme le `RecordLayout` que détient le jeu de données 3.3.
- **Détection.** `ddigraph detect` ne retourne jamais `lifecycle4`.
