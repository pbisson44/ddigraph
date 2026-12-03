# Modèle des relations et champs de référence

ddigraph crée des relations en se basant sur la structure XML DDI. Une relation est un lien
étiqueté entre deux nœuds du graphe. Les types de relations diffèrent entre les formats DDI
Codebook, DDI-L FragmentInstance et DDI-CDI.

La spécification de correspondance (`ddigraph.mm`) liste chaque type de relation, avec les
étiquettes qu'il relie. Les frontaux n'écrivent que ceux-là, et chaque backend reçoit les
mêmes : Neo4j, RDF, NetworkX, pandas et Gremlin. `ddigraph.mm.load_spec()`
les liste dans son attribut `relationships`.

## Relations écrites par chaque chargement

| Relation | Label de départ | Label d'arrivée | Propriétés |
| ---------- | ----------------- | ----------------- | ------------- |
| `IN_DATASET` | Chaque nœud | Dataset | `source`, `flavor`, `line` : d'où vient le nœud dans ce jeu de données |
| `HAS_ENTRY_POINT` | Dataset | Un nœud DDI-L | Aucune : le premier niveau du fichier, et chaque `Instrument` et `StudyUnit` |

Un nœud que contiennent plusieurs jeux de données a une relation `IN_DATASET` vers chacun.

Toute autre relation vient d'une référence du fichier, et peut porter :

- **`ordinal`**, sur un type ordonné : la position de la référence, à partir de 0. Il fait
  partie de l'identité de la relation : les deux mêmes nœuds peuvent donc être reliés deux
  fois, à deux positions.
- **`resolution`**, sur une référence : comment sa cible a été trouvée, `exact` ou
  `latest-declared`. Voir [Identité des nœuds](identity.md#references-et-versions).

Les types ordonnés sont `CONTAINS`, `ELSE_IF`, `GROUPS`, `HAS_CATEGORY`, `HAS_CONSTRUCT`,
`IN_FLOW`, `IN_GRID`, `USES_CATEGORY` et `USES_VARIABLE`.

```cypher
// Les construits de chaque instrument, dans l'ordre
MATCH (i:Instrument)-[r:HAS_CONSTRUCT]->(c)
RETURN i.urn, r.ordinal, r.resolution, c.urn
ORDER BY i.urn, r.ordinal
```

## Relations DDI Codebook

Le frontal Codebook transforme chaque lien du fichier en relation : un élément enfant (une
`<catgry>` dans une `<var>`) ou une référence par ID (`<location fileid>`, `varGrp/@var`).

### Relations au niveau du jeu de données

Chaque entité est rattachée à un Dataset via `IN_DATASET`. Les relations suivantes
pointent aussi vers le Dataset, ou en partent :

| Relation | Label de départ | Label d'arrivée | Description |
| ---------- | ----------------- | ----------------- | ------------- |
| `IN_DATASET` | Divers | Dataset | L'entité appartient au jeu de données |
| `DESCRIBES` | Study | Dataset | L'étude décrit le jeu de données |
| `DESCRIBES` | Citation | Dataset | La citation décrit le jeu de données |
| `ASSOCIATED_WITH` | Organization | Dataset | Organisation associée |
| `COVERS` | Coverage | Dataset | Couverture géographique/temporelle |
| `FUNDS` | Funding | Dataset | Source de financement |
| `CONTRIBUTES_TO` | Contributor | Dataset | Rôle de contributeur |
| `INSTRUMENT_FOR` | CollectionInstrument | Dataset | Instrument de collecte |
| `USES_CONSTRUCT` | ControlConstruct | Dataset | Utilisation de construit de contrôle |
| `REPRESENTS` | RepresentedVariable | Dataset | Représentation de variable |
| `HAS_COMPARISON` | Comparison | Dataset | Information de comparaison |
| `GOVERNED_BY` | Dataset | AccessPolicy | Politique d'accès qui régit le jeu de données |

### Relations inter-entités

| Relation | Label de départ | Label d'arrivée | Ordonnée |
| ---------- | ----------------- | ----------------- | -------------------- |
| `IN_SCHEME` | Category | CodeScheme | Non |
| `USES_CONCEPT` | Variable, RepresentedVariable | Concept | Non |
| `IN_FILE` | Variable | DataFile | Non |
| `IN_UNIVERSE` | Variable | Universe | Non |
| `ASKED_AS` | Variable | Question | Non |
| `USES_CATEGORY` | Variable | Category | Oui |
| `USES_QUESTION_ITEM` | Variable | QuestionItem | Non |
| `PART_OF` | QuestionItem | Question | Non |
| `IN_GRID` | QuestionItem | QuestionGrid | Oui |
| `IN_FLOW` | QuestionItem | QuestionFlow | Oui |
| `USES_CONSTRUCT` | CollectionInstrument, Question, QuestionItem, QuestionGrid, QuestionFlow | ControlConstruct | Non |
| `GROUPS` | VarGroup | Variable | Oui |
| `GROUPS` | CategoryGroup | Category | Oui |

Un item de grille ou de flux pointe vers son parent avec `IN_GRID` ou `IN_FLOW`, et
l'`ordinal` garde sa place dans le parent :

```cypher
MATCH (item:QuestionItem)-[r:IN_GRID]->(grid:QuestionGrid)
RETURN grid.question_text AS grid, r.ordinal AS position, item.question_text AS item
ORDER BY grid, position
```

### Relations DDI-C 2.6

DDI Codebook 2.6 introduit des types d'entités supplémentaires avec de nouvelles relations :

| Relation | Label de départ | Label d'arrivée | Description |
| ---------- | ----------------- | ----------------- | ------------- |
| `IN_DATASET` | NCube | Dataset | Cube de données N-dimensionnel dans le jeu de données |
| `IN_DATASET` | NCubeGroup | Dataset | Groupe de nCubes dans le jeu de données |
| `IN_DATASET` | DocumentDescription | Dataset | Description de document dans le jeu de données |
| `IN_DATASET` | SampleFrame | Dataset | Cadre d'échantillonnage dans le jeu de données |
| `IN_DATASET` | QualityStatement | Dataset | Déclaration de qualité dans le jeu de données |
| `IN_DATASET` | StudyAuthorization | Dataset | Autorisation d'étude dans le jeu de données |
| `IN_DATASET` | StudyDevelopment | Dataset | Développement d'étude dans le jeu de données |
| `IN_DATASET` | ExPostEvaluation | Dataset | Évaluation ex-post dans le jeu de données |
| `GROUPS` | NCubeGroup | NCube | NCubeGroup regroupe les entités NCube |

## Relations DDI-L FragmentInstance

Un fragment est un objet DDI réutilisable et autonome. Le frontal DDI-L dérive les
relations à partir des éléments `*Reference` du XML. La correspondance est définie dans
`ddigraph.ir.lifecycle.REFERENCE_TYPES`. Une référence appartient au nœud le plus proche qui
la contient.

Un élément imbriqué dans un fragment et doté de sa propre identité, comme un `Code` muni
d'un ID dans sa `CodeList`, est aussi un nœud. Son parent le relie par `CONTAINS`, dans
l'ordre du document (`ordinal`).

### Relations de flux de contrôle

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `ControlConstructReference` | `HAS_CONSTRUCT` | La séquence/l'instrument contient un construit |
| `ThenConstructReference` | `THEN` | Branche vraie de IfThenElse |
| `ElseConstructReference` | `ELSE` | Branche fausse de IfThenElse |
| `ElseIf/ThenConstructReference` | `ELSE_IF` | Branche sinon-si de IfThenElse |
| `UntilConstructReference` | `UNTIL` | Corps de la boucle RepeatUntil |
| `WhileConstructReference` | `WHILE` | Corps de la boucle RepeatWhile |
| `LoopVariableReference` | `LOOP_VARIABLE` | Variable d'itération de boucle |

`ELSE_IF` ne figure pas dans la correspondance. Le frontal DDI-L le pose pour le
`ThenConstructReference` de chaque élément `ElseIf`.

### Relations code/catégorie

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `CodeListReference` | `USES_CODELIST` | La question utilise une liste de codes |
| `CategoryReference` | `HAS_CATEGORY` | Le code pointe vers sa catégorie |

DDI 3.2 et 3.3 donnent à chaque `Code` un ID propre : un code est donc un
nœud. Sa `CodeList` le contient (`CONTAINS`), dans l'ordre, et c'est le code
qui porte la relation `HAS_CATEGORY`. Seul un code sans ID, comme en DDI 3.1,
fait partie de sa liste de codes ; la relation part alors de la `CodeList`.
Pour atteindre les catégories dans les deux cas, utilisez
`(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)`.

### Relations de questions

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `QuestionReference` | `REFERENCES_QUESTION` | Le construit pose une question |
| `QuestionItemReference` | `ASKS_QUESTION` | Référence à un item de question |
| `QuestionGridReference` | `ASKS_QUESTION` | Référence à une grille de questions |
| `QuestionBlockReference` | `ASKS_QUESTION` | Référence à un bloc de questions |

### Relations de mesure

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `MeasurementReference` | `USES_MEASUREMENT` | Le construit utilise une mesure |
| `MeasurementItemReference` | `USES_MEASUREMENT` | Référence à un item de mesure |

### Relations d'instructions

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `InterviewerInstructionReference` | `HAS_INSTRUCTION` | Instruction pour l'enquêteur |
| `InstructionReference` | `HAS_INSTRUCTION` | Instruction générale |

### Relations de variables

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `VariableReference` | `REFERENCES_VARIABLE` | Référence de variable |
| `RepresentedVariableReference` | `USES_REPRESENTED_VARIABLE` | Variable représentée |
| `AssignedVariableReference` | `ASSIGNS_VARIABLE` | Affectation de variable |

### Relations de flux de paramètres

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `SourceParameterReference` | `SOURCE_PARAM` | Source des données du paramètre |
| `TargetParameterReference` | `TARGET_PARAM` | Cible des données du paramètre |

Un `InParameter` ou un `OutParameter` doté de sa propre identité est un nœud, que son
parent contient (`CONTAINS`). Un `SourceParameterReference` ou un `TargetParameterReference`,
dans un `Binding` ou non, est une relation partant du nœud le plus proche qui le contient,
comme le `ComputationItem`.

### Autres relations

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `BasedOnReference` | `BASED_ON` | Source de dérivation |
| `UniverseReference` | `IN_UNIVERSE` | Référence de population |
| `ConceptReference` | `USES_CONCEPT` | Référence de concept |
| `InstrumentReference` | `USES_INSTRUMENT` | Référence d'instrument |
| `ManagedRepresentationReference` | `HAS_REPRESENTATION` | Représentation |

### Relations d'appartenance aux schémas

Ces relations rattachent chaque objet DDI au schéma qui le contient, facilitant les requêtes
sur l'ensemble des membres d'un schéma.

| Élément de référence | Relation | Description |
| ---------------------- | ---------- | ------------- |
| `QuestionSchemeReference` | `IN_QUESTION_SCHEME` | La question appartient à un schéma de questions |
| `ControlConstructSchemeReference` | `IN_CONTROL_CONSTRUCT_SCHEME` | Le construit appartient à un schéma de construits |
| `InstrumentSchemeReference` | `IN_INSTRUMENT_SCHEME` | L'instrument appartient à un schéma d'instruments |
| `InterviewerInstructionSchemeReference` | `IN_INSTRUCTION_SCHEME` | L'instruction appartient à un schéma d'instructions |
| `ProcessingEventSchemeReference` | `IN_PROCESSING_EVENT_SCHEME` | L'événement de traitement appartient à son schéma |
| `ProcessingInstructionSchemeReference` | `IN_PROCESSING_INSTRUCTION_SCHEME` | L'instruction de traitement appartient à son schéma |
| `DevelopmentActivitySchemeReference` | `IN_DEVELOPMENT_ACTIVITY_SCHEME` | L'activité de développement appartient à son schéma |
| `MeasurementSchemeReference` | `IN_MEASUREMENT_SCHEME` | L'item de mesure appartient à un schéma de mesures |
| `SamplingInformationSchemeReference` | `IN_SAMPLING_INFORMATION_SCHEME` | L'information d'échantillonnage appartient à son schéma |
| `CodeListSchemeReference` | `IN_CODELIST_SCHEME` | La liste de codes appartient à un schéma |
| `VariableSchemeReference` | `IN_VARIABLE_SCHEME` | La variable appartient à un schéma de variables |
| `ConceptSchemeReference` | `IN_CONCEPT_SCHEME` | Le concept appartient à un schéma de concepts |
| `UniverseSchemeReference` | `IN_UNIVERSE_SCHEME` | L'univers appartient à un schéma d'univers |
| `ConceptualVariableSchemeReference` | `IN_CONCEPTUAL_VARIABLE_SCHEME` | La variable conceptuelle appartient à son schéma |
| `GeographicStructureSchemeReference` | `IN_GEOGRAPHIC_STRUCTURE_SCHEME` | La structure géographique appartient à son schéma |
| `GeographicLocationSchemeReference` | `IN_GEOGRAPHIC_LOCATION_SCHEME` | L'emplacement géographique appartient à son schéma |
| `UnitTypeSchemeReference` | `IN_UNIT_TYPE_SCHEME` | Le type d'unité appartient à son schéma |
| `ClassificationFamilyReference` | `IN_CLASSIFICATION_FAMILY` | La classification appartient à une famille |
| `OrganizationReference` | `REFERENCES_ORGANIZATION` | Référence à une organisation |
| `IndividualReference` | `REFERENCES_INDIVIDUAL` | Référence à une personne nommée |

### Références inconnues

Un élément `*Reference` dont la table ne traduit pas le nom, comme
`<CustomReference>`, arrête le chargement, avec une erreur qui le nomme. Son
`TypeOfObject` n'y change rien : il ne choisit que l'étiquette d'un nœud
provisoire.

```text
ValueError: custom.xml:93: <CustomReference> is a reference the mapping spec has no relationship type for
```

Pour charger un tel fichier, ajoutez la référence à `REFERENCE_TYPES` et son type à la
spécification de correspondance. Voir
[Contribuer](../project/contributing.md#ajouter-de-nouveaux-types-dentites-ddi).

## Accès aux définitions du schéma

Le frontal DDI-L garde le type de relation de chaque élément de référence
dans `ddigraph.ir.lifecycle.REFERENCE_TYPES` :

<!-- runnable -->

```python
from ddigraph.ir.lifecycle import REFERENCE_TYPES

# Le type de relation d'un élément de référence
print(REFERENCE_TYPES["ControlConstructReference"])  # HAS_CONSTRUCT

# Le nombre d'éléments de référence qu'elle traduit
print(len(REFERENCE_TYPES))
```

## Exemples pratiques

### Enquête irlandaise sur l'emploi (DDI-L FragmentInstance)

Le fichier `Ireland_LabourSurvey.xml` illustre les relations DDI-L typiques :

**Liaison de construits de contrôle :**

```xml
<Instrument>
  <ID>e274cbba-78ea-4a7b-bf06-e6fef1e570e1</ID>
  <ControlConstructReference>
    <ID>cdbc61f8-5a7d-4c04-bf3a-75eaf9f919ab</ID>
    <TypeOfObject>Sequence</TypeOfObject>
  </ControlConstructReference>
</Instrument>
```

Crée : `(Instrument)-[:HAS_CONSTRUCT]->(Sequence)`

**Liaison question/CodeList :**

```xml
<QuestionItem>
  <ID>97cb6944-1704-483a-b32d-3e4965bd25aa</ID>
  <CodeListReference>
    <ID>20a3c76d-a966-4c32-a908-83f8a2ba341d</ID>
    <TypeOfObject>CodeList</TypeOfObject>
  </CodeListReference>
</QuestionItem>
```

Crée : `(QuestionItem)-[:USES_CODELIST]->(CodeList)`

**Branchement conditionnel :**

```xml
<IfThenElse>
  <ID>conditional-123</ID>
  <ThenConstructReference>
    <ID>sequence-then</ID>
    <TypeOfObject>Sequence</TypeOfObject>
  </ThenConstructReference>
  <ElseConstructReference>
    <ID>sequence-else</ID>
    <TypeOfObject>Sequence</TypeOfObject>
  </ElseConstructReference>
</IfThenElse>
```

Crée :

- `(IfThenElse)-[:THEN]->(Sequence)`
- `(IfThenElse)-[:ELSE]->(Sequence)`

## Interrogation des relations

### Requêtes DDI Codebook

```cypher
// Trouver toutes les variables d'un jeu de données
MATCH (d:Dataset {dataset_id: 'demo'})<-[:IN_DATASET]-(v:Variable)
RETURN v.name, v.label;

// Variables avec leurs concepts
MATCH (v:Variable)-[:USES_CONCEPT]->(c:Concept)
RETURN v.name, c.name;

// Questions regroupées par variable
MATCH (v:Variable)-[:ASKED_AS]->(q:Question)
RETURN v.name, q.question_text;
```

### Requêtes DDI-L FragmentInstance

```cypher
// Tracer le flux du questionnaire
MATCH path = (i:Instrument)-[:HAS_CONSTRUCT*1..5]->(c)
RETURN path;

// Trouver les branches conditionnelles
MATCH (ite:IfThenElse)-[:THEN]->(then_branch)
OPTIONAL MATCH (ite)-[:ELSE]->(else_branch)
RETURN ite.urn, then_branch.urn, else_branch.urn;

// Questions avec leurs listes de codes
MATCH (qc:QuestionConstruct)-[:REFERENCES_QUESTION]->(q:QuestionItem)
       -[:USES_CODELIST]->(cl:CodeList)
RETURN q.name, q.question_text, cl.label;

// Toutes les catégories d'une liste de codes, dans l'ordre des codes
MATCH (cl:CodeList)-[c:CONTAINS*0..1]->()-[h:HAS_CATEGORY]->(cat:Category)
WITH cl, cat ORDER BY coalesce(head(c).ordinal, h.ordinal)
RETURN cl.label, collect(cat.label) AS categories;
```

## Statistiques sur les relations

Compter les relations qui partent des nœuds d'un jeu de données. Ici, le jeu de données est
`tests/fixtures/fragment_instance.xml`, chargé avec `--dataset-id fi` :

```cypher
// Compter les relations par type
MATCH (n)-[:IN_DATASET]->(d:Dataset {dataset_id: 'fi'})
MATCH (n)-[r]->(m)
WHERE type(r) <> 'IN_DATASET' OR m = d
RETURN type(r) AS relationship_type, count(*) AS count
ORDER BY count DESC, relationship_type
```

Sortie :

| Type de relation | Nombre |
| ------------------ | -------- |
| IN_DATASET | 6 |
| HAS_CONSTRUCT | 2 |
| HAS_CATEGORY | 1 |
| REFERENCES_QUESTION | 1 |
| USES_CODELIST | 1 |

Le `WHERE` ne garde que les relations `IN_DATASET` vers `fi`. Un nœud DDI-L
peut appartenir à plusieurs jeux de données, et ses relations vers les autres
ne sont pas comptées. La relation `HAS_ENTRY_POINT` du nœud Dataset n'est pas
comptée non plus : le nœud Dataset n'appartient à aucun jeu de données.

## Relations DDI-CDI 1.0

Le frontal DDI-CDI extrait les relations à partir des éléments d'association
des fichiers XML DDI-CDI. Il les couvre toutes, soit 240, entre les 210 types
d'entités CDI concrets de niveau supérieur. Chaque label CDI commence par
`CDI`, par exemple `CDIConcept`. Le tableau ci-dessous en présente
quelques-unes parmi les plus courantes. Le [vocabulaire RDF](../ns/1.0.md)
liste tous les types de relations.

| Relation | Label de départ | Label d'arrivée | Description |
| ---------- | ----------------- | ----------------- | ------------- |
| `HAS_CONCEPT` | `CDIConceptSystem` | `CDIConcept` | Le système de concepts contient un concept |
| `HAS_CODE` | `CDICodeList` | `CDICode` | La liste de codes contient un code |
| `DENOTES` | `CDICode` | `CDICategory` | Le code dénote une catégorie |
| `HAS_CLASSIFICATION_ITEM` | `CDIStatisticalClassification` | `CDIClassificationItem` | La classification contient un item |
| `MAPS_TO` | `CDICorrespondenceTable` | `CDIStatisticalClassification` | La table de correspondance renvoie à une classification |
| `HAS_CONCEPT_MAP` | `CDICorrespondenceTable`, `CDIConceptSystemCorrespondence` | `CDIConceptMap` | La correspondance contient une mise en correspondance de concepts |
| `HAS_SOURCE`, `HAS_TARGET` | `CDIConceptMap` | `CDIConcept` | La mise en correspondance relie un concept source à un concept cible |
| `IS_STRUCTURED_BY` | `CDIDataSet` | `CDIDataStructure` | Le jeu de données suit une structure |
| `HAS_COMPONENT` | `CDIDataStructure` | `CDIDataStructureComponent` | La structure possède une composante |
| `IS_DEFINED_BY` | `CDIDataStructureComponent` | `CDIRepresentedVariable` | La composante est définie par une variable |
| `HAS` | `CDILogicalRecord` | `CDIInstanceVariable` | L'enregistrement logique contient une variable |
| `MEASURES` | `CDIConceptualVariable` | `CDIUnitType` | La variable mesure un type d'unité |
| `TAKES_SUBSTANTIVE_CONCEPTS_FROM` | `CDIConceptualVariable` | `CDIGenericEntity` | La variable tire ses concepts d'un domaine (`entity_type` `SubstantiveConceptualDomain`) |
| `TAKES_SUBSTANTIVE_VALUES_FROM` | `CDIRepresentedVariable` | `CDIValueDomain` | La variable tire ses valeurs d'un domaine (`domain_type` `substantive`) |
| `HAS_SUB_ACTIVITY` | `CDIActivity` | `CDIActivity` | L'activité contient une sous-activité |

Chaque extrémité d'une relation porte le label sous lequel son nœud a été enregistré. Ce
n'est pas toujours la classe que nomme le modèle DDI-CDI. Par exemple, le modèle dit
qu'une structure possède un `DataStructureComponent`. Un `MeasureComponent`, un
`DimensionComponent`, un `AttributeComponent` ou un `IdentifierComponent` est enregistré
comme `CDIDataStructureComponent`, avec sa nature dans `component_type`. Les autres
sortes de composantes, et toute entité sans label propre, sont enregistrées comme
`CDIGenericEntity`, avec la balise XSD dans `entity_type`.

### Requêtes CDI

```cypher
// Concepts de chaque système de concepts
MATCH (cs:CDIConceptSystem)-[:HAS_CONCEPT]->(c:CDIConcept)
RETURN cs.name, c.name;

// Codes et catégories qu'ils dénotent
MATCH (cl:CDICodeList)-[:HAS_CODE]->(code:CDICode)-[:DENOTES]->(cat:CDICategory)
RETURN cl.name, code.value, cat.name;

// Variables de chaque enregistrement logique
MATCH (lr:CDILogicalRecord)-[:HAS]->(iv:CDIInstanceVariable)
RETURN lr.name, collect(iv.name) AS variables;

// Hiérarchie de classification
MATCH (sc:CDIStatisticalClassification)-[:HAS_CLASSIFICATION_ITEM]->(ci:CDIClassificationItem)
RETURN sc.name, ci.name;
```

Consultez [Architecture](architecture.md) pour comprendre comment les relations transitent à
travers le pipeline d'ingestion, et [Identité des nœuds](identity.md) pour savoir comment une
référence trouve sa cible.
