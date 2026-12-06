# Prise en charge de DDI-L FragmentInstance

ddigraph prend en charge les fichiers DDI Lifecycle 3.x FragmentInstance avec une **couverture
XSD complète** — chaque objet identifiable de manière indépendante défini dans le schéma
DDI-L 3.2 possède un type de nœud correspondant dans le graphe. Ce format est très différent
du DDI Codebook. Au lieu d'une structure plate centrée sur le jeu de données, DDI-L utilise
des fragments réutilisables qui se référencent mutuellement pour former un graphe orienté.

## Qu'est-ce que FragmentInstance ?

Dans le format DDI-L FragmentInstance :

- Chaque élément `<Fragment>` contient un composant DDI réutilisable (Instrument, Sequence,
  CodeList, QuestionItem, etc.)
- Les composants se référencent mutuellement via des éléments `*Reference` (par exemple,
  `ControlConstructReference`, `CodeListReference`)
- La structure forme naturellement un graphe, ce qui la rend idéale pour Neo4j

Exemple de structure :

```xml
<FragmentInstance>
  <TopLevelReference>
    <Agency>ie.cso</Agency>
    <ID>instrument-123</ID>
    <TypeOfObject>Instrument</TypeOfObject>
  </TopLevelReference>
  <Fragment>
    <Instrument>
      <Agency>ie.cso</Agency>
      <ID>instrument-123</ID>
      <ControlConstructReference>
        <Agency>ie.cso</Agency>
        <ID>sequence-456</ID>
        <TypeOfObject>Sequence</TypeOfObject>
      </ControlConstructReference>
    </Instrument>
  </Fragment>
  <Fragment>
    <Sequence>
      <Agency>ie.cso</Agency>
      <ID>sequence-456</ID>
      <!-- Autres références... -->
    </Sequence>
  </Fragment>
</FragmentInstance>
```

### Seul FragmentInstance se charge

!!! info "Modifié en 0.6.0"
    Un `DDIInstance` était lu comme du Codebook. Il est désormais refusé.

ddigraph ne lit un fichier DDI-L que si son élément racine est
`<FragmentInstance>`. Un `<DDIInstance>` est lui aussi du DDI-L : `detect`
le signale donc comme `lifecycle`, et `validate` le vérifie contre le
schéma DDI-L. Mais son contenu n'est pas découpé en éléments
`<Fragment>`, et le frontal DDI-L n'y trouve rien à lire. `load`, `preview` et
`export` le refusent avec un message qui nomme la racine, avant toute
écriture ou purge :

```text
survey.xml: only FragmentInstance documents can be loaded; this file's root element is <DDIInstance>. Save the DDI-L content as a FragmentInstance and load that file.
```

Enregistrez le contenu comme un FragmentInstance, puis chargez ce
fichier. Pour le DDI 3.3, la commande `ddi to-fragment` de ddi-l le fait :
voir [Utiliser ddigraph avec ddi-l et ddi2sdmx](sister-packages.md#charger-une-ddiinstance). Un fichier avec toute autre racine est refusé dès la détection
de son format. Voir [Détection de format](../reference/cli.md#detection-de-format).

## Démarrage rapide

```bash
# Détection automatique du format et chargement
ddigraph load questionnaire.xml

# Spécifier explicitement le format lifecycle
ddigraph load questionnaire.xml --format lifecycle

# Détecter le format sans charger
ddigraph detect questionnaire.xml
```

### API Python

```python
import ddigraph

print(ddigraph.detect("questionnaire.xml"))  # lifecycle

result = ddigraph.load("questionnaire.xml")
print(result.flavor, result.nodes_written, "nœuds,", result.relationships_written, "relations")
```

## Types de nœuds pris en charge

Le frontal DDI-L reconnaît chaque élément concret de type Maintainable, Versionable
ou Identifiable défini dans DDI-L 3.3 — 189 types de nœuds au total (même ensemble que 3.1/3.2),
organisés ci-dessous par module DDI. Les tableaux présentent le sous-ensemble le plus couramment
référencé ; la couverture des autres éléments concrets identifiables est vérifiée par
`scripts/xsd_coverage.py`.

Un fragment de tout autre type d'élément arrête le chargement, avec une
erreur qui le nomme. Seuls les types DDI-L que connaît la spécification de
correspondance sont écrits comme étiquettes :

```text
ValueError: bogus.xml:3: <Bogus> is not a DDI-L element the mapping spec has a label for
```

Un élément imbriqué dans un fragment, doté d'une étiquette et de sa propre
identité, comme un `Code` dans une `CodeList`, est aussi un nœud. Son parent
le contient (`CONTAINS`), dans l'ordre du document.

### Instruments d'enquête et construits de contrôle

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `Instrument` | `<Instrument>` | Point d'entrée de l'instrument d'enquête |
| `Sequence` | `<Sequence>` | Liste ordonnée de construits de contrôle |
| `IfThenElse` | `<IfThenElse>` | Branchement conditionnel (si/alors/sinon) |
| `Loop` | `<Loop>` | Répète un bloc un nombre fixé de fois |
| `QuestionConstruct` | `<QuestionConstruct>` | Lie une question au flux de contrôle |
| `StatementItem` | `<StatementItem>` | Affiche du texte au répondant |
| `ComputationItem` | `<ComputationItem>` | Calcule une valeur dérivée |
| `RepeatWhile` | `<RepeatWhile>` | Répète tant qu'une condition est vraie |
| `RepeatUntil` | `<RepeatUntil>` | Répète jusqu'à ce qu'une condition soit vraie |
| `Split` | `<Split>` | Divise le flux en branches parallèles |
| `SplitJoin` | `<SplitJoin>` | Rejoint des branches parallèles |
| `DevelopmentStep` | `<DevelopmentStep>` | Étape dans un processus de développement de questionnaire |
| `SamplingStage` | `<SamplingStage>` | Étape dans un plan de sondage |
| `SampleStep` | `<SampleStep>` | Étape individuelle dans une étape d'échantillonnage |
| `MeasurementConstruct` | `<MeasurementConstruct>` | Lie un item de mesure au flux de contrôle |

### Questions et mesures

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `QuestionItem` | `<QuestionItem>` | Question individuelle avec un domaine de réponse |
| `QuestionGrid` | `<QuestionGrid>` | Grille ou tableau de questions liées |
| `QuestionBlock` | `<QuestionBlock>` | Bloc de questions réutilisable |
| `MeasurementItem` | `<MeasurementItem>` | Item d'un instrument de mesure |

### Schémas de collecte de données

Les types de schémas sont des conteneurs nommés qui regroupent des objets DDI de même nature.

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `QuestionScheme` | `<QuestionScheme>` | Conteneur d'items de questions |
| `ControlConstructScheme` | `<ControlConstructScheme>` | Conteneur de construits de contrôle |
| `InstrumentScheme` | `<InstrumentScheme>` | Conteneur d'instruments |
| `InterviewerInstructionScheme` | `<InterviewerInstructionScheme>` | Conteneur d'instructions pour enquêteurs |
| `ProcessingEventScheme` | `<ProcessingEventScheme>` | Conteneur d'événements de traitement |
| `ProcessingInstructionScheme` | `<ProcessingInstructionScheme>` | Conteneur d'instructions de traitement |
| `DevelopmentActivityScheme` | `<DevelopmentActivityScheme>` | Conteneur d'activités de développement |
| `MeasurementScheme` | `<MeasurementScheme>` | Conteneur d'items de mesure |
| `SamplingInformationScheme` | `<SamplingInformationScheme>` | Conteneur d'informations d'échantillonnage |

### Variables et domaines de valeurs

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `Variable` | `<Variable>` | Variable de données |
| `ConceptualVariable` | `<ConceptualVariable>` | Définition de variable conceptuelle |
| `RepresentedVariable` | `<RepresentedVariable>` | Variable avec une représentation de valeur |
| `RepresentedVariableGroup` | `<RepresentedVariableGroup>` | Groupe de variables représentées |
| `RepresentedVariableScheme` | `<RepresentedVariableScheme>` | Conteneur de variables représentées |
| `VariableGroup` | `<VariableGroup>` | Groupe de variables liées |
| `VariableScheme` | `<VariableScheme>` | Conteneur de variables |

### Codes et catégories

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `CodeList` | `<CodeList>` | Liste de codes de réponse |
| `Category` | `<Category>` | Une catégorie dans une liste de codes |
| `CategoryScheme` | `<CategoryScheme>` | Conteneur de catégories |
| `CategoryGroup` | `<CategoryGroup>` | Groupe de catégories liées |
| `CodeListScheme` | `<CodeListScheme>` | Conteneur de listes de codes |
| `NCubeScheme` | `<NCubeScheme>` | Conteneur de cubes de données n-dimensionnels |

### Classifications statistiques

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `ClassificationFamily` | `<ClassificationFamily>` | Famille de classifications statistiques liées |
| `StatisticalClassification` | `<StatisticalClassification>` | Un système de classification statistique |
| `ClassificationItem` | `<ClassificationItem>` | Un item dans une classification |

### Concepts et composantes conceptuelles

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `Concept` | `<Concept>` | Une définition conceptuelle |
| `ConceptScheme` | `<ConceptScheme>` | Conteneur de concepts |
| `ConceptGroup` | `<ConceptGroup>` | Groupe de concepts liés |
| `ConceptualVariableScheme` | `<ConceptualVariableScheme>` | Conteneur de variables conceptuelles |
| `ConceptualVariableGroup` | `<ConceptualVariableGroup>` | Groupe de variables conceptuelles |

### Univers et géographie

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `Universe` | `<Universe>` | Définition d'une population ou d'un univers |
| `UniverseScheme` | `<UniverseScheme>` | Conteneur d'univers |
| `UniverseGroup` | `<UniverseGroup>` | Groupe d'univers liés |
| `GeographicStructure` | `<GeographicStructure>` | Structure de classification géographique |
| `GeographicStructureScheme` | `<GeographicStructureScheme>` | Conteneur de structures géographiques |
| `GeographicLocation` | `<GeographicLocation>` | Un emplacement géographique précis |
| `GeographicLocationScheme` | `<GeographicLocationScheme>` | Conteneur d'emplacements géographiques |

### Types d'unités

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `UnitType` | `<UnitType>` | Type d'unité observée ou mesurée |
| `UnitTypeScheme` | `<UnitTypeScheme>` | Conteneur de types d'unités |
| `UnitTypeGroup` | `<UnitTypeGroup>` | Groupe de types d'unités |

### Étude et gestion des données

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `StudyUnit` | `<StudyUnit>` | Métadonnées de l'étude ou de l'enquête |
| `DataCollection` | `<DataCollection>` | Métadonnées du processus de collecte de données |
| `DataCollectionMethodology` | `<DataCollectionMethodology>` | Détails de la méthodologie de collecte |
| `SamplingProcedure` | `<SamplingProcedure>` | Description de la procédure d'échantillonnage |
| `DevelopmentActivity` | `<DevelopmentActivity>` | Activité de conception ou de développement |
| `Methodology` | `<Methodology>` | Description de la méthodologie |
| `ResourcePackage` | `<ResourcePackage>` | Ensemble de ressources DDI réutilisables |
| `PhysicalInstance` | `<PhysicalInstance>` | Référence à un fichier de données physique |
| `DataRelationship` | `<DataRelationship>` | Relation entre éléments de données |
| `LogicalRecord` | `<LogicalRecord>` | Structure d'enregistrement logique |
| `RecordLayout` | `<RecordLayout>` | Description de la structure d'enregistrement physique |
| `OtherMaterial` | `<OtherMaterial>` | Référence à du matériel complémentaire |

### Conteneurs au niveau des modules

Ces types de nœuds servent de conteneurs de premier niveau regroupant du contenu DDI de même nature.

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `ConceptualComponent` | `<ConceptualComponent>` | Module regroupant le contenu conceptuel |
| `LogicalProduct` | `<LogicalProduct>` | Module regroupant le contenu du produit logique |
| `PhysicalDataProduct` | `<PhysicalDataProduct>` | Module regroupant les données physiques |
| `Archive` | `<Archive>` | Module regroupant le contenu archivistique |
| `DDIProfile` | `<DDIProfile>` | Profil définissant les éléments DDI utilisés |
| `LocalHoldingPackage` | `<LocalHoldingPackage>` | Conservation locale de ressources DDI |

### Archives et organisations

| Label du nœud | Élément DDI-L | Description |
| ---------------- | --------------- | ------------- |
| `Individual` | `<Individual>` | Une personne nommée dans les archives |
| `Collection` | `<Collection>` | Une collection archivistique |
| `Access` | `<Access>` | Conditions et restrictions d'accès |

## Types de relations

Les relations sont dérivées des éléments `*Reference` de DDI-L. Les types les plus courants
sont listés ci-dessous ; la correspondance complète se trouve dans
`ddigraph.ir.lifecycle.REFERENCE_TYPES`. Une référence appartient au nœud le plus proche qui la
contient, et chacune note sa `resolution`.

### Flux de contrôle

| Élément de référence | Relation | Description |
| ---------------------- | --------- | ------------- |
| `ControlConstructReference` | `HAS_CONSTRUCT` | La séquence ou l'instrument contient un construit |
| `ThenConstructReference` | `THEN` | Branche vraie de IfThenElse |
| `ElseConstructReference` | `ELSE` | Branche fausse de IfThenElse |
| `ElseIf/ThenConstructReference` | `ELSE_IF` | Branche sinon-si de IfThenElse (posée par le frontal DDI-L) |
| `UntilConstructReference` | `UNTIL` | Corps de la boucle RepeatUntil |
| `WhileConstructReference` | `WHILE` | Corps de la boucle RepeatWhile |

### Questions, codes et catégories

| Élément de référence | Relation | Description |
| ---------------------- | --------- | ------------- |
| `QuestionReference` | `REFERENCES_QUESTION` | Le construit pose une question |
| `QuestionItemReference` | `ASKS_QUESTION` | Référence à un item de question |
| `QuestionGridReference` | `ASKS_QUESTION` | Le construit pose une grille de questions |
| `QuestionBlockReference` | `ASKS_QUESTION` | Le construit utilise un bloc de questions |
| `CodeListReference` | `USES_CODELIST` | La question utilise une liste de codes |
| `CategoryReference` | `HAS_CATEGORY` | La liste de codes contient une catégorie |

### Variables, concepts et univers

| Élément de référence | Relation | Description |
| ---------------------- | --------- | ------------- |
| `VariableReference` | `REFERENCES_VARIABLE` | Référence à une variable |
| `RepresentedVariableReference` | `USES_REPRESENTED_VARIABLE` | Référence à une variable représentée |
| `ConceptReference` | `USES_CONCEPT` | Référence à un concept |
| `UniverseReference` | `IN_UNIVERSE` | L'objet appartient à un univers |
| `BasedOnReference` | `BASED_ON` | L'objet est dérivé d'un autre |

### Appartenance aux schémas

Ces relations rattachent chaque objet DDI au schéma qui le contient.

| Élément de référence | Relation | Description |
| ---------------------- | --------- | ------------- |
| `QuestionSchemeReference` | `IN_QUESTION_SCHEME` | La question appartient à un schéma de questions |
| `ControlConstructSchemeReference` | `IN_CONTROL_CONSTRUCT_SCHEME` | Le construit appartient à un schéma de construits |
| `InstrumentSchemeReference` | `IN_INSTRUMENT_SCHEME` | L'instrument appartient à un schéma d'instruments |
| `CodeListSchemeReference` | `IN_CODELIST_SCHEME` | La liste de codes appartient à un schéma |
| `VariableSchemeReference` | `IN_VARIABLE_SCHEME` | La variable appartient à un schéma de variables |
| `ConceptSchemeReference` | `IN_CONCEPT_SCHEME` | Le concept appartient à un schéma de concepts |
| `UniverseSchemeReference` | `IN_UNIVERSE_SCHEME` | L'univers appartient à un schéma d'univers |
| `GeographicStructureSchemeReference` | `IN_GEOGRAPHIC_STRUCTURE_SCHEME` | La structure géographique appartient à son schéma |
| `GeographicLocationSchemeReference` | `IN_GEOGRAPHIC_LOCATION_SCHEME` | L'emplacement géographique appartient à son schéma |
| `UnitTypeSchemeReference` | `IN_UNIT_TYPE_SCHEME` | Le type d'unité appartient à son schéma |
| `ClassificationFamilyReference` | `IN_CLASSIFICATION_FAMILY` | La classification appartient à une famille |

### Flux de paramètres

| Élément de référence | Relation | Description |
| ---------------------- | --------- | ------------- |
| `SourceParameterReference` | `SOURCE_PARAM` | Source des données du paramètre |
| `TargetParameterReference` | `TARGET_PARAM` | Cible des données du paramètre |

Un `InParameter` ou un `OutParameter` doté de sa propre identité est un nœud, que son parent
contient (`CONTAINS`). Un `SourceParameterReference` ou un `TargetParameterReference`, dans un
`Binding` ou non, est une relation partant du nœud le plus proche qui le contient.

Un élément `*Reference` dont `REFERENCE_TYPES` ne traduit pas le nom, comme
`<CustomReference>`, arrête le chargement, avec une erreur qui le nomme. Son
`TypeOfObject` n'y change rien : il ne choisit que l'étiquette d'un nœud
provisoire.

## Propriétés des nœuds

Chaque nœud de fragment inclut :

| Propriété | Description |
| ----------- | ------------- |
| `key` | Clé du nœud : une empreinte d'`identity`, 32 caractères hexadécimaux, unique dans le graphe |
| `identity` | L'URN DDI `urn:ddi:<agence>:<id>:<version>`, faite des éléments `<Agency>`, `<ID>` et `<Version>` (ou de l'`<URN>` quand l'un d'eux manque) |
| `ddi_id` | Identifiant nu (élément `<ID>`), commun à toutes les versions |
| `agency` | Agence responsable (élément `<Agency>`) |
| `version` | Chaîne de version (élément `<Version>`) |
| `urn` | L'URN DDI |
| `label` | Libellé lisible (élément `<Label>`), avec sa langue dans `label_lang` |
| `name` | Nom de l'élément (selon le type d'élément), avec sa langue dans `name_lang` |
| `description` | La `<r:Description>` propre à l'élément, avec sa langue dans `description_lang` |
| `p_translations`, `p_translation_langs` | Les autres langues d'un texte `p`, comme `label`, et leurs étiquettes |
| `user_ids`, `user_id_types` | Les valeurs des `<r:UserID>` propres à l'élément et leur `typeOfUserID` (`""` pour aucun), triées par type, puis par valeur |
| `content_hash` | Une empreinte des propriétés du nœud |

Un texte, comme un nom, un libellé ou une description, peut venir en
plusieurs langues. ddigraph garde un texte par langue : le premier que le
fichier donne dans cette langue. `p` contient le texte principal. C'est
celui qui n'a pas de langue s'il y en a un, sinon celui dont l'étiquette
vient en premier dans l'ordre alphabétique : `en` vient avant `fr`.
`p_translations` contient les autres textes, et `p_translation_langs` leurs
étiquettes, dans le même ordre. Les deux listes sont absentes quand le
texte n'a qu'une langue. L'export RDF écrit chaque langue comme un
littéral du prédicat de `p` (voir
[le vocabulaire](../ns/1.0.md#les-textes-en-plusieurs-langues)).

Un nœud DDI-L n'a pas de `dataset_id` : le même fragment peut appartenir à
plusieurs jeux de données. Chaque jeu de données qui le contient a une
relation `IN_DATASET` qui part de lui (voir [Remplacer un fichier](#remplacer-un-fichier)).
[Identité des nœuds](identity.md) explique la clé et l'URN.

### Propriétés spécifiques au type

| Type de nœud | Propriétés supplémentaires |
| -------------- | ---------------------------- |
| `CodeList` | `code_count` - nombre de codes munis d'une valeur |
| `Code` | `value` - la valeur qu'un fichier de données enregistre pour le code, par exemple `1` |
| `Category` | `category_label` - nom de la catégorie |
| `QuestionItem` | `question_text` - texte de la question ; `response_type` - la sorte de domaine de réponse |
| `IfThenElse` | `condition` - expression de condition |
| `Sequence` | `construct_count` - nombre de construits enfants |

## Versions et références

Une référence nomme une agence, un ID et une version. Par défaut
(`--resolve exact`), sa cible doit avoir exactement cette version. Une
référence vers une version que le fichier ne déclare pas aboutit à un nœud
provisoire : un nœud doté de l'étiquette `Unresolved` et d'une raison,
`unresolved_reason`. `--resolve latest-declared` prend plutôt la plus haute
version de la même agence et du même ID que déclare le fichier.
`--resolve fail` refuse le fichier avant toute écriture.

L'enquête irlandaise sur l'emploi (voir [plus bas](#exemple-pratique-enquete-irlandaise-sur-lemploi))
montre pourquoi cela compte. Beaucoup de ses références nomment des
versions qu'elle ne déclare pas :

```text
$ ddigraph load Ireland_LabourSurvey.xml
Ingestion complete: dataset_id=Ireland_LabourSurvey, nodes_written=8790, relationships_written=12275, stubs=2484, references=9096, resolved=5054, unresolved=4042, conflicts=5

$ ddigraph load Ireland_LabourSurvey.xml --resolve latest-declared --dry-run
Ingestion complete: dataset_id=Ireland_LabourSurvey, nodes_written=6457, relationships_written=12275, stubs=151, references=9096, resolved=8943, unresolved=153, conflicts=5
```

Lister les nœuds provisoires d'un jeu de données, par type et par raison :

```cypher
MATCH (s:Unresolved)-[:IN_DATASET]->(:Dataset {dataset_id: 'Ireland_LabourSurvey'})
RETURN [l IN labels(s) WHERE NOT l IN ['DDINode', 'Unresolved']][0] AS type,
       s.unresolved_reason AS reason, count(*) AS stubs
ORDER BY stubs DESC LIMIT 5
```

```text
type          reason               stubs
OutParameter  version_not_in_file  1896
InParameter   version_not_in_file  429
QuestionItem  not_in_file          99
IfThenElse    not_in_file          42
QuestionItem  version_not_in_file  6
```

L'étiquette d'un nœud provisoire est le `TypeOfObject` de la référence, ou
`Identifiable` quand la spécification n'a pas cette étiquette. Une
référence sans `TypeOfObject` est gardée aussi : son nœud provisoire prend
l'étiquette que nomme sa balise, comme `CodeList` pour un
`CodeListReference`, sinon `Identifiable`. Un
chargement ultérieur d'un fichier qui déclare le vrai nœud remplit le nœud
provisoire sur place. Voir [Identité des nœuds](identity.md#les-noeuds-provisoires).

## Points d'entrée

Un chargement ajoute une relation `HAS_ENTRY_POINT`, du nœud Dataset du jeu
de données vers deux sortes de nœuds, pour que les points de départ d'une
enquête soient faciles à trouver :

- le fragment désigné par `<TopLevelReference>` ;
- chaque `Instrument` et chaque `StudyUnit` du fichier.

```cypher
MATCH (d:Dataset)-[:HAS_ENTRY_POINT]->(n)
RETURN d.dataset_id, labels(n), n.urn
```

!!! info "Modifié en 0.6.0"
    La 0.5 marquait d'une étiquette chaque `Instrument` et chaque
    `StudyUnit` de la base, quel que soit le chargement qui les avait
    écrits. Chaque jeu de données a désormais ses propres relations :
    charger un fichier ne change jamais les points d'entrée d'un autre.

Pour lister les points d'entrée d'un jeu de données :

```cypher
MATCH (:Dataset {dataset_id: 'questionnaire'})-[:HAS_ENTRY_POINT]->(n)
RETURN n
```

## Amorçage du schéma

Avant de charger des fichiers FragmentInstance, assurez-vous que le schéma
est créé :

```bash
ddigraph bootstrap
```

Cela crée, pour toutes les variantes :

- **Une contrainte d'unicité** sur `key`, pour chaque `DDINode`
- **Des index de plage** sur `urn`, `ddi_id` et `dataset_id`, et sur `name`
  et des champs propres au type comme `code`. Le texte libre, comme `label`,
  `description` ou `question_text`, n'a pas d'index : un index de plage refuse
  une valeur de plus de 8 Ko environ. Le `name` d'une Category ou d'un
  QuestionItem n'a pas d'index non plus, car un fichier Codebook le tire
  d'un libellé ou d'une question. Tout autre `name` de plus de 8 Ko environ
  fait échouer l'écriture dans Neo4j.

## Performances

Le frontal DDI-L lit le fichier en flux, et la lentille Neo4j l'écrit par
lots :

| Aspect | Implémentation |
| -------- | ---------------- |
| Analyse | `iterparse` en flux - mémoire bornée |
| Références | Triées, sur disque au-delà de la part de mémoire du tri, et résolues par une jointure par tri-fusion une fois tout le fichier lu |
| Lots | `chunk_size` nœuds par lot, une transaction d'écriture chacun |
| Écritures | Cypher par `UNWIND`, généré à partir de la spécification de correspondance |
| Relances | Le pilote Neo4j relance la transaction d'un lot en cas d'erreur passagère |

L'enquête irlandaise sur l'emploi (148 479 lignes, 2 762 fragments) s'est
chargée en 5,5 secondes dans un Neo4j 5 local, sur la machine à 4 cœurs où
cette page a été vérifiée.

## Configuration

Les mêmes paramètres s'appliquent à toutes les variantes :

```bash
# Ajuster la taille des lots
ddigraph load questionnaire.xml --chunk-size 300

# Activer la validation à blanc
ddigraph load questionnaire.xml --dry-run

# Purger le jeu de données de ce fichier (« questionnaire ») avant de le recharger
ddigraph load questionnaire.xml --replace

# Prendre la plus haute version déclarée de chaque référence
ddigraph load questionnaire.xml --resolve latest-declared

# Sortie détaillée complète
ddigraph load questionnaire.xml --log-level DEBUG --json
```

## Remplacer un fichier

Chaque chargement DDI-L est un jeu de données. Son identifiant est
`--dataset-id`. Sans cette option, c'est le nom du fichier sans son
extension, les espaces devenant des soulignés. Ainsi `questionnaire.xml`
est le jeu de données `questionnaire`, et `Labour Survey.xml` est
`Labour_Survey`. Deux fichiers peuvent contenir le même fragment : un même
nœud peut donc appartenir à plusieurs jeux de données. Il a une relation
`IN_DATASET` vers chacun.

`--replace` purge le jeu de données avant de charger le fichier :

- Un nœud que seul ce jeu de données contient est supprimé, avec ses
  relations. Cela comprend les nœuds provisoires du jeu de données.
- Un nœud qu'un autre jeu de données contient aussi est gardé. Seule sa
  relation `IN_DATASET` vers ce jeu de données disparaît.
- Le nœud Dataset du jeu de données est supprimé, puis réécrit par le
  chargement.

La même règle vaut pour `ddigraph.load(..., replace=True)`, pour le `/load`
de l'API HTTP avec `replace=true`, et pour toutes les variantes.
`ddigraph load` lit `DDIGRAPH_REPLACE` quand vous ne donnez pas l'option ;
`ddigraph.load()` ne lit que son argument. Une exécution à blanc ne purge
rien. Tout le fichier est lu avant la purge : un fichier que ddigraph
refuse à la lecture ne purge donc rien. Il est ensuite relu pour être
écrit. Une écriture que Neo4j refuse, comme un `name` de plus de 8 Ko
environ, vient en revanche après la purge. Le jeu de données est alors
purgé, et ne contient que les lots écrits avant elle.

L'identifiant par défaut vient du nom du fichier : un fichier renommé est
donc un nouveau jeu de données. Pour remplacer ce que l'ancien nom avait
chargé, passez son identifiant avec `--dataset-id`, tel qu'il a été
enregistré : `--dataset-id Labour_Survey`, et non `"Labour Survey"`. La CLI
suit d'abord les liens symboliques : un lien porte donc le nom du fichier
vers lequel il pointe.

Une relation entre deux nœuds qu'un autre jeu de données garde reste en
place, même quand seul ce fichier la portait.

Une base chargée par ddigraph 0.5 garde des nœuds de l'ancienne forme,
qu'aucun jeu de données 0.6 ne contient. Voir [Passer à la 0.6](../project/upgrading.md)
pour les faire passer.

## Exemples de requêtes

Après le chargement, explorez le graphe :

```cypher
// Trouver tous les instruments
MATCH (i:Instrument)
RETURN i.urn, i.name, i.label;

// Tracer le flux du questionnaire depuis chaque point d'entrée
MATCH (:Dataset)-[:HAS_ENTRY_POINT]->(entry)
MATCH path = (entry)-[:HAS_CONSTRUCT*1..5]->(construct)
RETURN path;

// Trouver les questions avec leurs listes de codes
MATCH (qc:QuestionConstruct)-[:REFERENCES_QUESTION]->(q:QuestionItem)
OPTIONAL MATCH (q)-[:USES_CODELIST]->(cl:CodeList)
RETURN q.name, q.question_text, cl.label, cl.code_count;

// Compter les construits par type dans une séquence
MATCH (s:Sequence)-[:HAS_CONSTRUCT]->(c)
RETURN s.name, [l IN labels(c) WHERE l <> 'DDINode'][0] AS construct_type, count(*) AS count
ORDER BY s.name, count DESC;

// Trouver les branches conditionnelles
MATCH (ite:IfThenElse)-[:THEN]->(then_branch)
OPTIONAL MATCH (ite)-[:ELSE]->(else_branch)
RETURN ite.condition, then_branch.urn, else_branch.urn;
```

## Exemple pratique : enquête irlandaise sur l'emploi {#exemple-pratique-enquete-irlandaise-sur-lemploi}

L'enquête irlandaise sur la population active
(`demo/Ireland_LabourSurvey.xml`, stockée avec Git LFS) est un fichier
DDI-L réel qui comprend :

- 148 479 lignes de XML
- 2 762 fragments
- 1 Instrument, 388 Sequences, 376 QuestionConstructs, 373 QuestionItems
- 357 constructions de branchement IfThenElse
- 196 CodeLists avec 1 065 Categories

Chargement de ce fichier :

```bash
ddigraph bootstrap
ddigraph load Ireland_LabourSurvey.xml --json
```

Sortie (sans les cinq entrées de `conflicts`) :

```json
{
  "flavor": "lifecycle",
  "target": "bolt://localhost:7687",
  "dataset_id": "Ireland_LabourSurvey",
  "nodes_written": 8790,
  "relationships_written": 12275,
  "stubs": 2484,
  "references": 9096,
  "resolved": 5054,
  "unresolved": {
    "version_not_in_file": 3889,
    "not_in_file": 153
  },
  "duration_s": 5.53362280500005,
  "dry_run": false
}
```

Les 8 790 nœuds sont le nœud Dataset, 6 305 vrais nœuds et 2 484 nœuds
provisoires. Compter les vrais nœuds par type :

```cypher
MATCH (n:DDINode)-[:IN_DATASET]->(:Dataset {dataset_id: 'Ireland_LabourSurvey'})
WHERE NOT n:Unresolved
RETURN [l IN labels(n) WHERE l <> 'DDINode'][0] AS type, count(*) AS nodes
ORDER BY nodes DESC
```

En plus des fragments, le fichier contient 1 096 éléments `Code`, 2 014
`OutParameter` et 433 `InParameter` dotés de leur propre identité. Chacun
est un nœud, que son parent contient (`CONTAINS`).

## Référence de l'API

### `ddigraph.load`

```python
def load(
    path: str | Path,
    *,
    target: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    dry_run: bool = False,
    replace: bool = False,
    resolve: Literal["exact", "latest-declared", "fail"] = "exact",
    settings: Settings | None = None,
    fresh: bool = False,
) -> LoadResult: ...
```

Elle charge toutes les variantes, DDI-L compris. `ddigraph.aload` prend les
mêmes arguments.

### `ddigraph.ir.parse`

```python
def parse(
    path: str | Path,
    *,
    flavor: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    chunk_size: int = 200,
    recover: bool = True,
    huge_tree: bool = False,
    resolve: Literal["exact", "latest-declared", "fail"] = "exact",
    report: ParseReport | None = None,
    memory_limit: int = 256 * 2**20,
    engine: Literal["auto", "lxml", "rust"] = "auto",
) -> Iterator[GraphChunk]: ...
```

Pour un fichier DDI-L, elle lève `ValueError` si l'élément racine n'est
pas `FragmentInstance`. Un fichier Codebook exige `dataset_id`, car ses
identifiants sont propres au jeu de données. En DDI-L et en DDI-CDI, il
prend par défaut le nom du fichier.
`huge_tree=True` lève les limites de taille XML pour un fichier de
confiance. Un chargement transmet le paramètre `xml_huge_tree`
(`DDIGRAPH_XML_HUGE_TREE`). Un `ParseReport` passé en argument est rempli
avec les conflits et les décomptes de références.

### `detect_ddi_format`

```python
def detect_ddi_format(path: Path | str, *, huge_tree: bool = False) -> str:
    """Returns 'codebook', 'lifecycle' or 'cdi'; raises ValueError otherwise."""
```

Une racine `DDIInstance` renvoie `"lifecycle"`. Un fichier vide, un fichier
sans élément racine, ou toute racine inconnue lève `ValueError`.

## Limitations

Limitations actuelles du frontal DDI-L :

1. **Pas de résolution entre fichiers** : une référence ne se résout que parmi les fragments de
   son propre fichier. Celle qui vise un fragment d'un autre fichier aboutit à un nœud
   provisoire, que remplit un chargement de cet autre fichier.
2. **Extraction de propriétés limitée** : tous les éléments DDI-L n'ont pas une extraction de
   propriétés dédiée
3. **Pas de `DDIInstance`** : seul un `FragmentInstance` se charge

De futures versions pourraient lever ces limitations.
