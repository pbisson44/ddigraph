---
description: >-
  Faire passer au graphe 0.6 une base Neo4j chargée par ddigraph 0.5, et
  mettre à jour le code, les requêtes et les paramètres qui emploient des
  noms retirés en 0.6.
---

# Passer à la 0.6

ddigraph 0.6 construit un seul graphe à partir de toutes les variantes DDI.
Chaque chargement, export, aperçu et backend lit le fichier avec
`ddigraph.ir.parse()` et l'écrit par une lentille. Un graphe, un export ou
un script conçu pour la 0.5 ne correspond donc pas à la 0.6. Cette page
montre comment faire passer une base Neo4j. Elle liste ensuite chaque nom
que la 0.6 a renommé ou retiré, avec ce qu'il faut employer à la place, et
les comportements qui ont changé. Le
[journal des modifications](changelog.md) donne l'historique complet, et
[Identité des nœuds](../user-guide/identity.md) explique les nouveaux noms.

---

## Migrer une base Neo4j

Une base chargée par la 0.5 garde l'ancienne forme. Sa contrainte
`Concept.name IS UNIQUE` fait aussi échouer le chargement d'un deuxième jeu
de données, avec une `ConstraintError`. Avant le premier chargement 0.6,
suivez les étapes ci-dessous. Elles gardent les propriétés que vous avez
ajoutées aux nœuds 0.5, comme des notes ou des plongements (embeddings).
`tests/test_migration_live.py` les applique à un graphe chargé par la
0.5.1. Il vérifie que le résultat est égal à un chargement 0.6 neuf, avec
vos propriétés en plus.

!!! warning "Avant de commencer"
    - **Sauvegardez la base.** L'étape 2 supprime ses contraintes et ses
      index. L'étape 6 supprime les nœuds 0.5 avec leurs relations, y
      compris celles que vous leur avez ajoutées, car l'étape 5 ne copie
      que les propriétés.
    - **Employez Neo4j 5.26 ou plus récent** (l'image `neo4j:5`). Les
      étapes 5 et 6 emploient `CALL (old) { ... }` et `SET new[name]`, que
      les serveurs plus anciens refusent.
    - **Notez l'identifiant de jeu de données de chaque fichier Codebook et
      DDI-CDI** en 0.5. L'étape 4 recharge chaque fichier avec le même. La
      0.5 ne plaçait un fichier DDI-L dans aucun jeu de données : choisissez
      pour lui l'identifiant que vous voulez garder.

### 1. Lister ce qui sera supprimé

```bash
ddigraph bootstrap --drop-legacy --dry-run
```

Elle ne supprime rien. Elle affiche un `DROP CONSTRAINT` ou un `DROP INDEX`
pour chaque contrainte et chaque index dont le nom ne commence pas par
`ddigraph_`. Elle affiche ensuite les instructions 0.6 et un décompte. Sur
une base amorcée par la 0.5.1, le début et la fin ressemblent à ceci :

```text
DROP CONSTRAINT `constraint_100dbabe` IF EXISTS;
DROP CONSTRAINT `constraint_10b3963e` IF EXISTS;
...
DROP INDEX `index_fed50bee` IF EXISTS;
CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS
FOR (n:DDINode) REQUIRE n.key IS UNIQUE;
CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS
FOR (n:DDINode) ON (n.urn);
...
Dry run: 335 statements (280 drops) would run on database 'neo4j'; none ran
```

Lisez la liste. `--drop-legacy` supprime **chaque** contrainte et chaque
index dont le nom ne commence pas par `ddigraph_`, sauf les index `LOOKUP`.
Cela comprend les index que vous avez créés vous-même, comme les index
plein texte ou vectoriels. Notez-les, et recréez-les après l'étape 3.

### 2. Supprimer le schéma 0.5

```bash
ddigraph bootstrap --drop-legacy
```

Elle affiche chaque instruction de suppression exécutée, crée le schéma
0.6, et finit par :

```text
Schema ensured for database 'neo4j'; dropped 280 legacy constraints and indexes
```

### 3. Créer le schéma 0.6

```bash
ddigraph bootstrap
```

Elle ne change rien ici, puisque l'étape 2 a créé le schéma. C'est la
commande à lancer désormais sur chaque nouvelle base : une contrainte de
clé et les index de plage, tous nommés `ddigraph_*`. Recréez maintenant
vos propres index.

### 4. Recharger chaque fichier

Chargez de nouveau chaque fichier. Donnez à un fichier Codebook ou DDI-CDI
l'identifiant de jeu de données qu'il avait en 0.5, car l'étape 5 cherche
ses nœuds dans ce jeu de données. L'étape 5 retrouve les nœuds DDI-L par
leur URN : tout identifiant convient donc à un fichier DDI-L.

```bash
ddigraph load codebook_sample.xml --dataset-id cb
ddigraph load fragment_instance.xml --dataset-id fi
ddigraph load cdi_sample.xml --dataset-id cdi
```

Les nœuds 0.6 portent l'étiquette `DDINode`. Ils sont écrits à côté des
nœuds 0.5, qui ne l'ont pas. Chaque chargement affiche un récapitulatif
comme :

```text
Ingestion complete: dataset_id=cb, nodes_written=52, relationships_written=20, stubs=0, references=17, resolved=16, unresolved=1, conflicts=3
```

### 5. Copier les propriétés que vous avez ajoutées

Cette étape copie chaque propriété ajoutée à un nœud 0.5 sur le nœud 0.6
qu'il est devenu. Fixez d'abord `$written` aux noms de toutes les
propriétés qu'écrivait la 0.5.x, pour qu'elles ne soient pas copiées. Dans
Neo4j Browser ou `cypher-shell`, lancez cette ligne seule :

<!-- cypher: skip-explain -->

```cypher
:param written => ['abbreviation', 'abstract', 'access_condition_id', 'access_policy_id', 'activity_type', 'agency', 'agent_type', 'authorization_id', 'authorization_statement', 'authors', 'bibliographic', 'category_count', 'category_group_id', 'category_id', 'category_ids', 'category_label', 'cdi_id', 'citation_id', 'code', 'code_count', 'code_list_id', 'code_scheme_id', 'comparison_id', 'comparison_type', 'completion_date', 'component_type', 'concept', 'condition', 'construct_count', 'construct_id', 'construct_type', 'contributor_id', 'control_construct_reference', 'control_construct_references', 'coverage_id', 'coverage_type', 'dataset_id', 'dataset_name', 'dataset_type', 'ddi_id', 'description', 'development_id', 'development_results_references', 'doc_id', 'domain_type', 'element_tag', 'element_type', 'end_date', 'entity_type', 'evaluation_id', 'event_id', 'external_instrument_locations', 'external_references', 'fielded_languages', 'file_id', 'fragment_id', 'funding_id', 'grant_number', 'group_id', 'id', 'identifiable_id', 'instrument_id', 'instrument_type', 'label', 'language', 'logical_record_id', 'material_id', 'measurement_text', 'name', 'ncube_group_id', 'ncube_id', 'ncube_ids', 'note_id', 'organization_id', 'parent_flow_id', 'parent_grid_id', 'parent_question_id', 'physical_structure_id', 'policy_type', 'processing_event_id', 'producer', 'quality_id', 'question_flow_id', 'question_grid_id', 'question_id', 'question_item_id', 'question_text', 'rationale', 'referenced_construct_id', 'representation_id', 'representation_type', 'represented_variable_id', 'response_type', 'reusable_agency', 'reusable_id', 'reusable_type_of_object', 'reusable_urn', 'reusable_version', 'role', 'sample_frame_id', 'sampling_id', 'series_id', 'software_id', 'standard', 'start_date', 'structure_type', 'study_id', 'text', 'title', 'universe_id', 'uri', 'urn', 'value', 'var_group_id', 'variable_id', 'variable_ids', 'version', 'weight_id']
```

Fixez ensuite `$labels` à toutes les étiquettes que la 0.5.x donnait à un
nœud. Les étapes 5 à 7 ne portent que sur les nœuds sans `DDINode` qui ont
l'une de ces étiquettes ou un `fragment_id`. Les nœuds que ddigraph n'a pas
écrits restent donc intacts, sauf si l'un d'eux a une telle étiquette :

<!-- cypher: skip-explain -->

```cypher
:param labels => ['Access', 'AccessCondition', 'AccessPolicy', 'ActionToMinimizeLosses', 'AggregationVariables', 'ApprovalReview', 'ApprovalReviewDocument', 'Archive', 'Attribute', 'AuthorizedSource', 'CDIActivity', 'CDIAgent', 'CDICategory', 'CDICategorySet', 'CDIClassificationFamily', 'CDIClassificationIndex', 'CDIClassificationItem', 'CDIClassificationSeries', 'CDICode', 'CDICodeList', 'CDIConcept', 'CDIConceptMap', 'CDIConceptSystem', 'CDIConceptSystemCorrespondence', 'CDIConceptualVariable', 'CDICorrespondenceTable', 'CDIDataSet', 'CDIDataStore', 'CDIDataStructure', 'CDIDataStructureComponent', 'CDIInstanceVariable', 'CDILogicalRecord', 'CDIPhysicalDataSet', 'CDIPhysicalRecordSegment', 'CDIPopulation', 'CDIProcessingAgent', 'CDIRepresentedVariable', 'CDIStatisticalClassification', 'CDIUnitType', 'CDIUniverse', 'CDIValueDomain', 'CDIVariableRelationship', 'Category', 'CategoryGroup', 'CategoryMap', 'CategoryScheme', 'Citation', 'ClassificationCorrespondenceTable', 'ClassificationFamily', 'ClassificationIndex', 'ClassificationItem', 'ClassificationLevel', 'ClassificationSeries', 'Code', 'CodeList', 'CodeListGroup', 'CodeListScheme', 'CodeScheme', 'CognitiveExpertReviewActivity', 'CognitiveInterviewActivity', 'Collection', 'CollectionEvent', 'CollectionInstrument', 'CollectionSituation', 'Comparison', 'ComputationItem', 'Concept', 'ConceptGroup', 'ConceptMap', 'ConceptScheme', 'ConceptualComponent', 'ConceptualVariable', 'ConceptualVariableGroup', 'ConceptualVariableScheme', 'ContentReviewActivity', 'Contributor', 'ContributorRole', 'ControlConstruct', 'ControlConstructGroup', 'ControlConstructScheme', 'CoordinateRegion', 'Coverage', 'DDIGenericIdentifiable', 'DDIInstance', 'DDIProfile', 'DataCaptureDevelopment', 'DataCollection', 'DataCollectionEvent', 'DataCollectionMethodology', 'DataFile', 'DataRelationship', 'DataSet', 'Dataset', 'DefaultAccess', 'DevelopmentActivity', 'DevelopmentActivityGroup', 'DevelopmentActivityScheme', 'DevelopmentImplementation', 'DevelopmentPlan', 'DevelopmentResults', 'DevelopmentStep', 'DeviationFromSampleDesign', 'DocumentDescription', 'Embargo', 'ExPostEvaluation', 'FocusGroupActivity', 'Funding', 'FundingDocument', 'GeneralInstruction', 'GenerationInstruction', 'GeographicLevel', 'GeographicLocation', 'GeographicLocationGroup', 'GeographicLocationScheme', 'GeographicStructure', 'GeographicStructureGroup', 'GeographicStructureScheme', 'GrossFileStructure', 'GrossRecordStructure', 'Group', 'IfThenElse', 'InParameter', 'Individual', 'InformationClassification', 'Instruction', 'InstructionGroup', 'Instrument', 'InstrumentGroup', 'InstrumentScheme', 'InterviewerInstructionScheme', 'ItemMap', 'LifecycleEvent', 'LocalGroupContent', 'LocalHoldingPackage', 'LocalResourcePackageContent', 'LocalStudyUnitContent', 'LocationValue', 'LogicalProduct', 'LogicalRecord', 'Loop', 'ManagedDateTimeRepresentation', 'ManagedItemMap', 'ManagedMissingValuesRepresentation', 'ManagedNumericRepresentation', 'ManagedRepresentationGroup', 'ManagedRepresentationScheme', 'ManagedScaleRepresentation', 'ManagedTextRepresentation', 'MeasureDefinition', 'MeasurementConstruct', 'MeasurementGroup', 'MeasurementItem', 'MeasurementScheme', 'Methodology', 'MethodologyNote', 'ModeOfCollection', 'NCube', 'NCubeGroup', 'NCubeInstance', 'NCubeScheme', 'Organization', 'OrganizationGroup', 'OrganizationScheme', 'OtherMaterial', 'OtherMaterialGroup', 'OtherMaterialScheme', 'OutParameter', 'PhysicalDataProduct', 'PhysicalInstance', 'PhysicalInstanceGroup', 'PhysicalRecordSegment', 'PhysicalStructure', 'PhysicalStructureGroup', 'PhysicalStructureScheme', 'PretestActivity', 'ProcessingEvent', 'ProcessingEventGroup', 'ProcessingEventScheme', 'ProcessingInstructionGroup', 'ProcessingInstructionScheme', 'QualityScheme', 'QualityStandard', 'QualityStandardGroup', 'QualityStatement', 'QualityStatementGroup', 'Question', 'QuestionBlock', 'QuestionConstruct', 'QuestionFlow', 'QuestionGrid', 'QuestionGroup', 'QuestionItem', 'QuestionMap', 'QuestionScheme', 'RecordLayout', 'RecordLayoutGroup', 'RecordLayoutScheme', 'RecordRelationship', 'Relation', 'RepeatUntil', 'RepeatWhile', 'Representation', 'RepresentationMap', 'RepresentedVariable', 'RepresentedVariableGroup', 'RepresentedVariableScheme', 'ResourcePackage', 'Sample', 'SampleFrame', 'SampleFrameAccess', 'SampleStep', 'SamplingInformationGroup', 'SamplingInformationScheme', 'SamplingPlan', 'SamplingProcedure', 'SamplingStage', 'Sequence', 'Series', 'Software', 'SpatialCoverage', 'Split', 'SplitJoin', 'StandardWeight', 'StatementItem', 'StatisticalClassification', 'Study', 'StudyAuthorization', 'StudyDevelopment', 'StudyUnit', 'SubUniverseClass', 'TemporalCoverage', 'TimeMethod', 'TopicalCoverage', 'TranslationActivity', 'UnitType', 'UnitTypeGroup', 'UnitTypeScheme', 'Universe', 'UniverseGroup', 'UniverseMap', 'UniverseScheme', 'VarGroup', 'Variable', 'VariableGroup', 'VariableMap', 'VariableScheme', 'VariableStatistics', 'Weight', 'Weighting', 'WeightingMethodology']
```

Lancez ensuite la copie :

```cypher
MATCH (old) WHERE NOT old:DDINode
  AND (old.fragment_id IS NOT NULL OR any(label IN labels(old) WHERE label IN $labels))
CALL (old) {
  MATCH (new:DDINode:Dataset {dataset_id: old.id}) WHERE old:Dataset
  RETURN new
  UNION
  MATCH (new:DDINode {ddi_id: old.ddi_id, agency: old.agency, version: old.version})
  WHERE old.fragment_id IS NOT NULL
  RETURN new
  UNION
  MATCH (old)-[:IN_DATASET]->(home:Dataset)
  MATCH (new:DDINode {ddi_id: old.id})-[:IN_DATASET]->(:DDINode:Dataset {dataset_id: home.id})
  RETURN new
}
UNWIND [name IN keys(old) WHERE NOT name IN $written AND new[name] IS NULL] AS name
SET new[name] = old[name]
RETURN new.key AS key, name
```

Elle renvoie une ligne par propriété copiée. Supposons que vous ayez mis
une `note` sur la variable `v1`, un indicateur `reviewed` sur la catégorie
DDI-L `cat1` et un `owner` sur le jeu de données `cb`. Elle renvoie alors :

```text
key                               name
a8bc6c5b92a74160b1ddcfef254fc4ef  owner
3606606eebc19440cc7ba5ce55c6bd61  note
4fc41f4fb59acbab4031c11f34883242  reviewed
```

Ce que fait chaque partie :

- Le `MATCH` trouve chaque nœud écrit par la 0.5. Un tel nœud n'a pas
  l'étiquette 0.6, et a une étiquette 0.5 ou un `fragment_id`. La 0.5
  donnait un `fragment_id` à chaque nœud DDI-L. Elle donnait aussi pour
  étiquette à un élément DDI-L qu'elle ne connaissait pas sa propre balise :
  le `fragment_id` trouve donc ceux-là.
- La première branche associe un `Dataset` 0.5 au `Dataset` 0.6 dont le
  `dataset_id` est son `id`.
- La deuxième branche associe un nœud DDI-L (la 0.5 lui donnait un
  `fragment_id`) au nœud 0.6 de même agence, même ID et même version : les
  parties de son URN.
- La troisième branche associe un nœud Codebook au nœud 0.6 dont le
  `ddi_id` est son `id` XML, dans un jeu de données qui contenait le nœud
  0.5. La 0.5 partageait un nœud entre jeux de données, et la 0.6 donne pour
  portée un jeu de données aux ID. Elle peut donc trouver un nœud par jeu de
  données, et chacun reçoit la propriété.
- L'`UNWIND` garde les noms que la 0.5 n'a jamais écrits et que le nœud 0.6
  n'a pas. Rien de ce qu'ont écrit la 0.5 ou la 0.6 n'est donc copié ni
  écrasé.
- `SET new[name] = old[name]` copie chacune.

L'index `ddi_id` sert aux deuxième et troisième recherches. Depuis Python,
passez `written` et `labels` comme paramètres de requête au lieu de lancer
les lignes `:param`.

Certains nœuds 0.5 n'ont pas d'ID XML : aucun nœud 0.6 ne leur correspond.
Ce sont les éléments Codebook que la 0.5 nommait par leur position (comme
`cb:citation_1`), les Concepts qu'elle identifiait par leur nom, et tous
les nœuds DDI-CDI 0.5 (comme `cdi:code_list_1`). Copiez à la main ce que
vous leur avez ajouté.

### 6. Supprimer les nœuds 0.5

Supprimez-les par transactions de 10 000 :

```cypher
MATCH (old) WHERE NOT old:DDINode
  AND (old.fragment_id IS NOT NULL OR any(label IN labels(old) WHERE label IN $labels))
CALL (old) { DETACH DELETE old } IN TRANSACTIONS OF 10000 ROWS
```

`CALL ... IN TRANSACTIONS` ne s'exécute qu'en dehors d'une transaction
explicite. Dans Neo4j Browser, faites-la précéder de `:auto`.
`cypher-shell` l'exécute telle quelle.

### 7. Vérifier qu'il n'en reste aucun

```cypher
MATCH (old) WHERE NOT old:DDINode
  AND (old.fragment_id IS NOT NULL OR any(label IN labels(old) WHERE label IN $labels))
RETURN count(old) AS left
```

Elle doit renvoyer 0.

---

## Noms renommés et retirés

Chaque tableau donne le nom 0.5 et ce qu'il faut employer en 0.6.

### Propriétés du graphe

| 0.5 | 0.6 |
| --- | --- |
| `id` (nœuds Codebook) | `ddi_id`, l'ID du fichier ; le nœud a pour portée son `dataset_id` |
| `id` (nœuds Dataset) | `dataset_id` |
| `fragment_id` (nœuds DDI-L) | `urn`, ou `ddi_id`, `agency` et `version` |
| `cdi_id` (nœuds DDI-CDI) | `ddi_id`, et `urn` pour un objet muni d'un `ddiIdentifier` |
| `variable_id`, `question_id`, `study_id` et les autres noms d'identité `<étiquette>_id` | `ddi_id` |
| Les champs de liaison `file_id`, `universe_id`, `category_ids`, `variable_ids`, `ncube_ids`, `code_scheme_id`, `parent_grid_id`, `parent_flow_id`, `concept` et les références de constructions de contrôle | Des relations, comme `IN_FILE`, `IN_UNIVERSE`, `USES_CATEGORY` et `USES_CONSTRUCT` |
| Aucun jeu de données sur les nœuds DDI-L | `(n)-[:IN_DATASET]->(:Dataset)`, une relation par jeu de données qui contient le nœud, pour toutes les variantes |
| `Question.text` | `question_text`, comme sur toutes les questions |
| `dataset_name` (nœuds Codebook) | Le `name` du Dataset du nœud : `(n)-[:IN_DATASET]->(d:Dataset)` et `d.name` |
| `label` (nœuds Dataset) | `name` |
| `label` (nœuds DDI-CDI), mis au `name` quand l'objet n'a pas de libellé d'affichage | `label` vient seulement d'un `displayLabel` ou d'un `LabelForDisplay` ; sinon, lisez `name` |
| Aucun | `key` (32 caractères hexadécimaux, unique), `identity` et `content_hash` sur chaque nœud ; `key_scheme` sur les nœuds Dataset |

### Étiquettes et relations

| 0.5 | 0.6 |
| --- | --- |
| L'étiquette `EntryPoint` | `(:Dataset)-[:HAS_ENTRY_POINT]->(n)`, propre au jeu de données |
| L'étiquette `ContributorRole` | `Contributor` |
| `(QuestionGrid)-[:HAS_ITEM]->(QuestionItem)` | `(QuestionItem)-[:IN_GRID]->(QuestionGrid)`, avec un `ordinal` |
| `(QuestionFlow)-[:HAS_ITEM]->(QuestionItem)` | `(QuestionItem)-[:IN_FLOW]->(QuestionFlow)`, avec un `ordinal` |
| `GOVERNED_BY` d'AccessPolicy vers Dataset, dans les exports et les backends | `(Dataset)-[:GOVERNED_BY]->(AccessPolicy)` partout, comme Neo4j l'avait déjà |
| `(CDICorrespondenceTable)-[:HAS]->(CDIConceptMap)` | `(CDICorrespondenceTable)-[:HAS_CONCEPT_MAP]->(CDIConceptMap)`, comme pour une correspondance entre systèmes de concepts |
| Aucun | `DDINode` sur chaque nœud ; `Unresolved` et `unresolved_reason` sur un nœud provisoire ; `ordinal` sur une relation ordonnée ; `resolution` sur une relation de référence |

### Cypher

| 0.5 | 0.6 |
| --- | --- |
| `MATCH (v:Variable {id: 'v1'})` | `MATCH (v:Variable {dataset_id: 'cb', ddi_id: 'v1'})` |
| `MATCH (d:Dataset {id: 'cb'})` | `MATCH (d:Dataset {dataset_id: 'cb'})` |
| `MATCH (n {fragment_id: 'urn:ddi:test.org:cat1:1.0'})` | `MATCH (n:DDINode {urn: 'urn:ddi:test.org:cat1:1.0'})` |
| `MATCH (n)-[:IN_DATASET]->(:Dataset {id: 'cb'})` | `MATCH (n)-[:IN_DATASET]->(:Dataset {dataset_id: 'cb'})` |
| `MATCH (n:EntryPoint)` | `MATCH (:Dataset)-[:HAS_ENTRY_POINT]->(n)` |
| `MATCH (g:QuestionGrid)-[:HAS_ITEM]->(i)` | `MATCH (i:QuestionItem)-[:IN_GRID]->(g:QuestionGrid)` |
| `RETURN q.text` | `RETURN q.question_text` |

### Python

| 0.5 | 0.6 |
| --- | --- |
| `DDILoader`, `DDIFragmentLoader` | `ddigraph.load(path, dataset_id=...)`, qui charge toutes les variantes |
| `DDIFragmentLoader.load(clear_first=True)` | `ddigraph.load(path, dataset_id=..., replace=True)`, qui ne supprime que ce jeu de données |
| `GraphChunkWriter`, `Neo4jGraphAdapter`, `AsyncFragmentGraphWriter` | `ddigraph.lens.neo4j.Neo4jLens(driver).write(chunks, dataset_id=...)`, avec `chunks = ddigraph.ir.parse(path, dataset_id=...)` |
| `GraphWriteAdapter` | Une lentille : le protocole `ddigraph.lens.Lens` (voir [Adaptateurs personnalisés](../user-guide/adapter.md)) |
| `ensure_schema`, `ensure_fragment_schema`, `bootstrap_queries`, `fragment_bootstrap_queries`, `CONSTRAINT_QUERIES`, `INDEX_QUERIES` | `ddigraph.bootstrap()`, `ddigraph.graph.bootstrap.bootstrap_schema(driver)` ou `Neo4jLens.ddl()` |
| `bootstrap(include_fragments=..., include_cdi=...)` | `bootstrap()`, ou `bootstrap(drop_legacy=True, dry_run=True)` ; elle renvoie les instructions |
| `LoadResult.totals` | `nodes_written`, `relationships_written`, `stubs`, `references`, `resolved`, `unresolved` et `conflicts` |
| `parse_ddi_batches`, `parse_cdi_batches`, `DDIFragmentParser`, `DDIBatch`, `CDIBatch`, `CDIBatchStream`, `Fragment`, `FragmentReference`, `parse_ddi_variables` et le reste de `ddigraph.ingest` | `ddigraph.ir.parse(path, dataset_id=...)` |
| `is_cdi_format(path)` | `ddigraph.detect(path) == "cdi"` |
| `DDISchema`, `ddigraph.schema.definitions`, `DDIIngestGraph`, `DDI_RELATIONSHIPS` | `ddigraph.mm.load_spec()`, et les tables de `ddigraph.schema._generated.model` |
| `DDISchema.FRAGMENT_RELATIONSHIP_TYPES` | `ddigraph.ir.lifecycle.REFERENCE_TYPES` |
| `ddigraph.graph.view.node_key(node)` | `node.key`, ou `ddigraph.urn.text(node.identity)` pour un ID lisible |
| Le dictionnaire `identity` d'un nœud de `GraphChunk`, et les nœuds `start` et `end` d'une relation | `node.identity` est une identité `ddigraph.urn` ; `rel.start` et `rel.end` sont des clés |
| `ddigraph.metrics` (`MetricsEmitter`, `NullMetrics`) et les arguments `metrics=` | Retirés ; lisez les décomptes de `LoadResult` et le journal |
| `ddigraph.utils.retry.retry_transient`, `ddigraph.utils.as_dicts` et six fonctions de `ddigraph.utils.parsing` | Retirés ; le pilote Neo4j relance la transaction de chaque lot. Copiez une fonction dans votre propre code si vous en avez besoin |
| `ddigraph.ingest.loader.DRY_RUN_MESSAGE` | `ddigraph.api.DRY_RUN_MESSAGE` |
| `ddigraph.ingest.fragment_loader.detect_ddi_format` | `ddigraph.detect_ddi_format`, ou `ddigraph.ir.detect`, qui a aussi `normalize_dataset_id` |
| `ddigraph.export(..., base=...)` | Plus de `base` : chaque sujet RDF est l'identité du nœud |
| `ddigraph.rdf.reader.read_graph(..., chunk_size=...)` | `read_graph(path, dataset_id=...)` |
| `ddigraph.rdf.writer.build_graph(chunks, base=...)` | `build_graph(chunks, dataset_id=...)` |
| `DEFAULT_BASE_URI`, `subject_iri`, `property_field_for`, `relationship_type_for`, `is_ambiguous_predicate` | `ddigraph.urn.text(node.identity)`, qui est l'IRI du sujet |
| `to_networkx(..., flatten_lists=True)`, `ddigraph.backends.networkx.node_id` | L'identifiant d'un nœud est sa `key` ; pour GraphML, copiez le graphe avec des valeurs simples |
| `node_type` (NetworkX) | `node_labels`, une liste triée |
| `node_label`, `node_id`, `start_label`, `start_id`, `end_label`, `end_id` (pandas) | `key`, `node_labels` (une liste), et `start` et `end`, joints sur `nodes.key` |
| `g.V().has(label, "node_key", key)` (Gremlin) | `g.V().has("key", key)` |

### Ligne de commande

| 0.5 | 0.6 |
| --- | --- |
| `ddigraph bootstrap --include-fragments`, `--no-include-fragments`, `--include-cdi` | `ddigraph bootstrap` : un seul schéma pour toutes les variantes |
| Aucun | `ddigraph bootstrap --drop-legacy [--dry-run]` |
| `ddigraph export --base-uri` | Aucune option : chaque sujet RDF est l'identité du nœud |
| `--queue-maxsize`, `--writer-concurrency`, `--batch-metrics`, `--write-retry-attempts`, `--write-retry-base-delay`, `--write-retry-jitter`, `--metrics-namespace` | Retirées ; `--chunk-size` fixe toujours le nombre de nœuds par lot |
| `--transaction-timeout` sur un chargement | Elle ne vaut que pour `ddigraph bootstrap` ; un chargement emploie le `db.transaction.timeout` du serveur |
| Le récapitulatif `Ingestion complete: Category=45, ..., batches=5, relationships=410` | `Ingestion complete: dataset_id=..., nodes_written=..., relationships_written=..., stubs=..., references=..., resolved=..., unresolved=..., conflicts=...` ; `--json` affiche tout le `LoadResult` |
| `--replace` supprimait tous les nœuds DDI-L pour un fichier DDI-L, et ne faisait rien pour RDF | `--replace` ne supprime que le jeu de données, pour tous les formats ; un nœud qu'un autre jeu de données contient reste |
| `--dataset-id` exigé pour un chargement Codebook, et ignoré pour DDI-L | Elle vaut pour toutes les variantes, et vaut par défaut le nom du fichier sans son extension |
| Les lignes de `ddigraph preview --limit` comme `variable_id=v1` | La forme texte de l'identité, comme `urn:ddigraph:scoped:codebook_sample:v1` |
| Aucun | `ddigraph load --resolve exact`, `latest-declared` ou `fail` |

### Paramètres {#parametres}

| 0.5 | 0.6 |
| --- | --- |
| `queue_maxsize`, `writer_concurrency`, `batch_metrics`, `write_retry_attempts`, `write_retry_base_delay`, `write_retry_jitter`, `metrics_namespace` | Retirés, avec leurs variables `DDIGRAPH_*`. `--tune` et `--config` les refusent comme inconnus |
| `strict_parsing` ne refusait que des variables Codebook de même ID | Il refuse tout fichier où deux éléments revendiquent une même clé, avant toute écriture |
| `transaction_timeout` limitait chaque écriture | Il limite chaque instruction d'un amorçage |

### API HTTP

| 0.5 | 0.6 |
| --- | --- |
| `/bootstrap` avec `include_fragments` et `include_cdi` | `drop_legacy` et `dry_run` ; le résultat de la tâche est `{drop_legacy, dry_run, statements}` |
| Un résultat de `/load` avec `totals` | Les champs de `LoadResult` ; `/load` accepte aussi `resolve` |
| `/export` avec `base` | Retiré |

### Exports

| 0.5 | 0.6 |
| --- | --- |
| Les sujets RDF `{base}/{Label}/{id}` | L'identité du nœud : `urn:ddi:...`, ou `urn:ddigraph:scoped:{dataset}:{id}` |
| `ddigraph:fragmentId`, `ddigraph:variableId` et les autres prédicats d'identité | `ddigraph:key`, ou `ddigraph:ddiId` |
| `ddigraph:inDataset` | Une `ddigraph:Membership`, et `dcterms:isPartOf` vers le nœud Dataset |
| `skos:exactMatch`, une fois par référence externe | Une `rdf:List` des références, dans l'ordre, sous `ddigraph:externalReferences` |
| L'export JSON des étiquettes et des champs d'identité | L'IR : `nodes` avec `key`, `label`, `identity`, `provenance`, `unresolved` et `properties` ; `relationships` avec `start`, `type`, `end`, `ordinal` et `resolution` |
| Les colonnes CSV `node_id`, `start_label`, `start_id`, `end_label`, `end_id` | `nodes.csv` commence par `key`, `node_label` et `identity` ; joignez `relationships.start` et `relationships.end` à `nodes.key` |

Un fichier RDF exporté par la 0.5 ne se charge pas en 0.6, et il échoue aux
formes SHACL 0.6. Exportez de nouveau le fichier DDI avec la 0.6.

---

## Changements de comportement

Ils changent ce que fait ddigraph avec les mêmes données. Chacun corrige
quelque chose, mais vérifiez-les avant de passer à la 0.6. Le
[journal des modifications](changelog.md) donne le détail de chacun.

### Lecture des fichiers

- **Le moteur Rust lit par défaut.** Le réglage du moteur vaut désormais
  `auto` : le moteur Rust quand il est installé et que le fichier tient
  dans la limite de mémoire, lxml sinon. Le graphe est le même. Pour lire
  chaque fichier avec lxml, comme la 0.5, réglez `DDIGRAPH_ENGINE=lxml`.
- **La détection du format est plus stricte.** Une racine `DDIInstance`
  est maintenant du DDI-L, et seule une `FragmentInstance` se charge. Un
  fichier vide ou une racine inconnue lève `ValueError`, et
  `ddigraph.detect()` lève une exception au lieu de renvoyer `"unknown"`.
- **Un élément DDI-L inconnu arrête le chargement.** Un fragment ou une
  `*Reference` pour lesquels la spécification de correspondance n'a pas de
  nom lèvent `ValueError`, avec le fichier et la ligne. La 0.5 gardait le
  fragment sous le nom de sa balise et laissait tomber la référence.
- **Les limites de taille de libxml2 restent actives.** Un nœud texte de
  plus de 10 Mo, un arbre de plus de 256 niveaux, un nom de plus de
  50 000 caractères, ou 100 erreurs de syntaxe ou plus lèvent
  `XMLLimitError`. Ne réglez `DDIGRAPH_XML_HUGE_TREE=true` que pour un
  fichier de confiance.
- **Une entité qui contient du balisage est refusée.** Un fichier qui
  déclare une entité dont le texte contient du balisage XML est refusé.
  Remplacez chacune de ces entités par son texte.
- **lxml 6.2.0 ou plus est requis.** Cette version corrige plusieurs
  failles de sécurité, dont GHSA-59qx-3jjv-x996 et CVE-2026-41066.
- **`ddigraph.ir.parse()` lit d'abord tout le fichier.** Il émet ensuite
  le nœud Dataset, les nœuds, les substituts et enfin les références, dans
  un nouvel ordre. Le graphe est le même. Si votre code comptait sur
  l'ordre, triez le flux vous-même.
- **Les références Codebook non résolues suivent l'ordre du document,**
  comme le faisaient déjà DDI-L et DDI-CDI.
- **Une référence DDI-L sans `TypeOfObject` est gardée.** Avant, elle
  tombait sans rien dire. C'est maintenant une relation, comme
  toute autre référence.
- **Une condition DDI-L 3.3 est lue.** Un `IfThenElse`, un `Loop`, un
  `RepeatWhile` ou un `RepeatUntil` a maintenant la `condition` que
  contient son `r:CommandContent`, comme `WORK = 1`.

### Chargement dans Neo4j

- **Un rechargement sans `--replace` ne fait qu'ajouter et mettre à
  jour.** Il garde les nœuds et les relations que le fichier ne contient
  plus. Rechargez un fichier modifié avec `--replace`.
- **Aucun texte libre n'a d'index.** `ddigraph bootstrap` n'indexe plus
  les libellés, descriptions, textes de question, titres ni conditions,
  car une longue valeur ferait échouer l'écriture. Ajoutez votre propre
  index si vous en avez besoin.
- **`--transaction-timeout` ne s'applique qu'à `ddigraph bootstrap`.** Les
  transactions d'un chargement suivent le `db.transaction.timeout` du
  serveur. `--session-timeout` est déprécié et ignoré avec un
  avertissement.
- **Les réglages TLS de l'environnement s'appliquent désormais,** depuis
  `.env` aussi. Avec une URI `neo4j+s://` ou `neo4j+ssc://`, les options
  TLS sont écartées avec un avertissement.
- **La provenance d'un envoi HTTP est la copie temporaire du serveur,**
  pas le nom du fichier envoyé.

### Textes en plusieurs langues

- **Un texte DDI-L garde chacune de ses langues.** C'est le cas d'un nom,
  d'un libellé, d'une description, du libellé d'une catégorie, du texte
  d'une question ou d'une mesure, et d'un titre. La 0.5 ne gardait que le
  premier texte. Désormais, `p` contient le texte principal : celui qui
  n'a pas de langue, sinon celui dont l'étiquette vient en premier, donc
  `en` avant `fr`. `p_translations` et `p_translation_langs` contiennent
  les autres. Un nœud DDI-L a aussi une `description`, tirée de sa propre
  `<r:Description>`.
- **Un nom est un texte.** Dans chaque saveur, `name` est désormais un
  texte, comme `label`. Un nom DDI-L a sa langue dans `name_lang`. En
  Python, l'IR et une ligne de requête donnent un `Text`, pas une chaîne :
  lisez `name.value`.
- **L'export RDF écrit un littéral par langue.** Un nom DDI-L, comme
  `ddigraph:name "Yes / No"@en, "Oui / Non"@fr`, a maintenant sa langue.
  Un filtre SPARQL qui le comparait à une chaîne simple ne trouve plus
  rien. Comparez plutôt sa chaîne :

  ```sparql
  FILTER(str(?n) = "Yes / No")
  ```

  Une requête qui attendait un seul libellé par nœud peut maintenant
  donner une ligne par langue. Choisissez la langue voulue :

  ```sparql
  FILTER(lang(?l) = "en")
  ```

  Les formes SHACL permettent un littéral par langue, et au plus un sans
  langue. Exportez de nouveau le fichier DDI avec la 0.6.
- **Un nœud DDI-L a ses identifiants d'utilisateur.** Les listes
  `user_ids` et `user_id_types` contiennent ses propres éléments
  `<r:UserID>`. L'export RDF relie chacun avec `ddigraph:userId` (voir
  [Les identifiants d'utilisateur](../ns/1.0.md#les-identifiants-dutilisateur)).
  Il n'y a rien à changer, mais le `content_hash` d'un nœud qui a des
  identifiants change.

### Journaux et sorties Python

- **Un chargement journalise d'autres enregistrements.** `Loaded FILE
  into dataset X: N nodes (S stubs), R relationships` remplace `DDI
  ingestion finished with totals`. L'enregistrement `Ingestion complete`
  de la CLI porte `dataset_id`, `nodes_written` et
  `relationships_written`.
- **Les lignes de journal montrent leurs champs,** en paires `clé=valeur`
  triées après le message. L'avertissement `Recovered DDI XML parse error`
  vient du journal `ddigraph.utils.parsing`, avec son message dans
  `parse_error`.
- **`RELATIONSHIP_COLUMNS` a déménagé** dans `ddigraph.lens.pandas`, et
  `to_dataframes` ajoute un tableau `memberships` : une ligne par nœud et
  par jeu de données qui le contient.
