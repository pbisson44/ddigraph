# Interopérabilité des standards

!!! note "À qui s'adresse cette page ?"
    Cette page est destinée aux équipes qui utilisent **à la fois les métadonnées DDI et les
    structures de données SDMX** et souhaitent les relier dans le même graphe. Si vous ne
    travaillez pas avec SDMX, vous pouvez passer cette page. Pour SKOS et XKOS, que ddigraph
    fait correspondre lui-même, voyez [SKOS et XKOS](skos-xkos.md).

    **SDMX** (Statistical Data and Metadata eXchange) est une norme internationale pour
    partager des statistiques entre organisations comme les banques centrales, les agences
    gouvernementales et Eurostat. Elle décrit les *structures de données* — quelles colonnes
    existent dans un jeu de données, quelles valeurs sont autorisées et comment elles se
    rapportent les unes aux autres.

    **DDI** décrit les *métadonnées* d'enquête — quelles questions ont été posées, quelles
    variables ont été collectées et ce que signifient les réponses. Ces deux standards décrivent
    les mêmes données sous des angles différents, et un graphe facilite leur liaison.

!!! warning "Un modèle, pas une fonctionnalité"
    ddigraph ne charge que le côté DDI. Il n'a pas de chargeur SDMX. Tout ce
    qui relève de SDMX sur cette page est un modèle que vous construisez
    vous-même, avec votre propre Cypher, une fois les deux côtés dans Neo4j.
    Cela comprend les nœuds `SDMXDataStructure`, `SDMXDimension`,
    `SDMXMeasure`, `SDMXAttribute`, `SDMXCodelist`, `SDMXCode` et
    `SDMXDataType`, ainsi que les relations `MAPS_TO_*`, `ALIGNED_WITH`,
    `HAS_LOCAL_REPRESENTATION`, `HAS_DIMENSION`, `HAS_ATTRIBUTE`, `HAS_SDMX_CODE` et
    `CORRESPONDS_TO_SDMX`. Le côté DDI est ce qu'écrit `ddigraph load` pour un
    fichier DDI-L. Le script `demo/load_sdmx_lfs.py` du dépôt source en est
    un exemple complet.

    Les noms SDMX commencent par `SDMX`, comme dans la démo, car ddigraph a
    ses propres noms qui entreraient en conflit. Il écrit des nœuds `Code` et
    `Attribute` pour DDI-L, et des relations `HAS_CODE` et `CORRESPONDS_TO`
    pour DDI-CDI.

    Les nœuds SDMX de cette page gardent leur identifiant SDMX dans
    `sdmx_id`, comme le fait la démo : il n'est donc jamais confondu avec le
    `ddi_id` ou la `key` d'un nœud DDI. Ce ne sont pas des `DDINode` :
    `--replace` les laisse donc en place. Leurs relations vers un nœud DDI
    disparaissent quand une purge supprime ce nœud.

    Le paquet frère de ddigraph, [ddi2sdmx](https://pbisson44.github.io/ddi2sdmx/fr/),
    écrit le côté SDMX à partir du même fichier DDI. Sa provenance dit de
    quelle variable DDI vient chaque composant SDMX : vous pouvez donc
    [relier par URN](#relier-par-urn-avec-ddi2sdmx) plutôt que par nom.

---

## Pourquoi les graphes pour l'interopérabilité ?

Les approches traditionnelles de la mise en correspondance des standards reposent sur des
scripts de transformation, des feuilles de style XSLT ou des schémas relationnels rigides.
Ces approches peinent avec :

- **Évolution du schéma** : L'ajout de nouvelles correspondances nécessite des modifications
  de code
- **Relations plusieurs-à-plusieurs** : Un seul concept DDI peut correspondre à plusieurs
  composants SDMX
- **Correspondances contextuelles** : Le même élément peut être mis en correspondance
  différemment selon le contexte
- **Traçabilité** : Difficile d'auditer pourquoi une correspondance a été établie

Les bases de données graphe répondent à ces défis grâce à leur schéma flexible et leur
modélisation explicite des relations.

### Avantages du graphe

| Défi | Approche relationnelle | Approche graphe |
| ----- | ---------------------- | --------------- |
| Modifications du schéma | ALTER TABLE, migrations | Ajout dynamique de nouveaux types de nœuds/relations |
| Plusieurs-à-plusieurs | Tables de jonction | Relations directes avec propriétés |
| Contexte | JOINs complexes | Traversée de chemins spécifiques |
| Traçabilité | Tables d'audit | Les propriétés des relations capturent la provenance |

## Motif d'intégration DDI-SDMX

La tâche principale est de relier les variables DDI aux composants de structure de données SDMX.

Dans SDMX, chaque variable dans un jeu de données joue l'un des trois rôles suivants :

- **Dimension** — une colonne qui *identifie* un point de données (ex. : pays, année, groupe
  d'âge). Les dimensions indiquent *à quoi* une valeur fait référence.
- **Mesure** — le nombre réel rapporté (ex. : taux de chômage, nombre de personnes).
- **Attribut** — des informations de plus sur une valeur ou une série, comme son unité ou un
  indicateur de statut.

Une variable DDI correspond au rôle qu'elle joue dans la structure SDMX.

Chaque variable a aussi un **domaine de valeurs** — l'ensemble des valeurs autorisées (ex. :
une liste de codes de pays, ou une plage numérique). Dans SDMX, cela est représenté par une
**liste de codes** (pour les valeurs catégorielles) ou un **type de données** (pour les
nombres/textes). Dans ddigraph, une variable DDI-L à valeurs codées est reliée directement à
sa `CodeList` par `USES_CODELIST`.

### Correspondance par identifiant

La façon la plus simple de relier DDI et SDMX est la **correspondance par identifiant**.
Quand le nom d'une variable DDI et l'identifiant d'un composant SDMX sont identiques, on peut
les relier automatiquement. Cela fonctionne pour la plupart des jeux de données structurés où
les noms et les identifiants ont été attribués de façon cohérente.

```uml
Variable DDI ──────────────────────> Composant SDMX
     │                                      │
     ├── name         ◄─ correspond à ─► sdmx_id ou concept
     ├── ddi_id       ◄─ correspond à ─► sdmx_id (repli)
     │                                      │
     └── CodeList     ─────────────────> liste de codes de la dimension
         (USES_CODELIST)
```

Dans Neo4j, ce lien devient une relation explicite :

<!-- cypher: illustrative, skip-explain -->

```cypher
// Variable comme dimension
(v:Variable)-[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
(v)-[:USES_CODELIST]->(:CodeList)-[:ALIGNED_WITH]->(cl:SDMXCodelist)

// Variable comme mesure : une variable numérique n'a pas de CodeList, et son
// representation_type ('numeric') tient lieu de type de données
(v:Variable)-[:MAPS_TO_MEASURE]->(m:SDMXMeasure)
```

### Schéma du graphe pour l'intégration

<!-- cypher: illustrative, skip-explain -->

```cypher
// Nœuds DDI (créés par ddigraph, pour un fichier DDI-L)
(:Variable {key, urn, ddi_id, name, label})
  -[:USES_CODELIST]->(:CodeList {key, urn, ddi_id, label, code_count})
  -[:CONTAINS {ordinal}]->(:Code {key, urn, ddi_id})
  -[:HAS_CATEGORY]->(:Category {key, urn, ddi_id, label, category_label})
// Un code sans ID propre (DDI 3.1) fait partie de sa liste de codes,
// et la relation HAS_CATEGORY part alors de la CodeList.
(:Variable)-[:REFERENCES_QUESTION]->(:QuestionItem {key, urn, ddi_id, name, question_text})

// Nœuds SDMX (créés par vous)
(:SDMXDataStructure {sdmx_id, agency, version})
(:SDMXDimension {sdmx_id, position, concept_identity})
(:SDMXMeasure {sdmx_id, concept_identity})
(:SDMXAttribute {sdmx_id, concept_identity})
(:SDMXCodelist {sdmx_id, agency, version})  // liste de codes SDMX
(:SDMXCode {sdmx_id, value, name})

// Relations d'intégration (créées par vous)
(:Variable)-[:MAPS_TO_DIMENSION {match_type, confidence}]->(:SDMXDimension)
(:Variable)-[:MAPS_TO_MEASURE {match_type, confidence}]->(:SDMXMeasure)
(:Variable)-[:MAPS_TO_ATTRIBUTE {match_type, confidence}]->(:SDMXAttribute)
(:CodeList)-[:ALIGNED_WITH {alignment_date, method}]->(:SDMXCodelist)
(:Category)-[:CORRESPONDS_TO_SDMX]->(:SDMXCode)
```

### Création des correspondances

Exécutez ces requêtes Cypher pour créer les liens. La première requête fait correspondre le
`name` de la variable avec l'identifiant ou le concept de la dimension. La seconde se replie
sur l'identifiant brut de la variable, `ddi_id`, qu'ont aussi bien une variable Codebook
qu'une variable DDI-L :

<!-- cypher: illustrative -->

```cypher
// Relier les variables DDI aux dimensions SDMX par leur nom
MATCH (v:Variable)
WHERE v.name IS NOT NULL
MATCH (d:SDMXDimension)
WHERE d.sdmx_id = v.name OR d.concept_identity = v.name
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'name',
    m.matched_on = datetime(),
    m.confidence = 1.0
RETURN v.name, d.sdmx_id, m.match_type
```

<!-- cypher: illustrative -->

```cypher
// Se replier sur l'identifiant brut pour les variables encore sans correspondance
MATCH (v:Variable)
WHERE NOT (v)-[:MAPS_TO_DIMENSION]->()
MATCH (d:SDMXDimension)
WHERE d.sdmx_id = v.ddi_id
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'id',
    m.matched_on = datetime(),
    m.confidence = 0.9
RETURN v.name, d.sdmx_id, m.match_type
```

### Relier par URN avec ddi2sdmx

Une correspondance par nom ou par identifiant est une supposition. Quand
[ddi2sdmx](https://pbisson44.github.io/ddi2sdmx/fr/) a écrit la structure
SDMX, inutile de supposer. Son fichier de provenance dit de quelle variable
DDI vient chaque composant SDMX, par l'URN DDI de la variable. `ddigraph
load` garde la même URN dans la propriété `urn` de chaque nœud DDI-L.

Ceci lit les paires dans la provenance avec rdflib. Le fichier vient de
`ddi2sdmx convert --output-prov pets_prov.ttl`, comme dans
[Utiliser ddigraph avec ddi-l et ddi2sdmx](../user-guide/sister-packages.md#faire-de-letude-du-sdmx) :

```python
import re

from rdflib import Graph

# L'URN d'un composant SDMX finit par =AGENCE:DSD(VERSION).ID
COMPONENT = re.compile(r"=(?P<agency>[^:]+):(?P<dsd>[^(]+)\((?P<version>[^)]+)\)\.(?P<id>.+)$")

prov = Graph().parse("pets_prov.ttl")
pairs = [
    {**COMPONENT.search(str(component)).groupdict(), "urn": str(variable)}
    for component, variable in prov.query(
        """
        PREFIX prov: <http://www.w3.org/ns/prov#>
        PREFIX ddi2sdmx: <https://ddi2sdmx.example.org/prov#>
        SELECT ?component ?variable WHERE {
          ?component prov:wasDerivedFrom ?variable ;
                     ddi2sdmx:sdmxType "Dimension" .
        }
        """
    )
]
```

Chaque paire contient l'identifiant de la dimension, comme `REGION`, et
l'URN de sa variable. Elle contient aussi l'agence, l'identifiant et la
version de la DSD de la dimension, comme `EXAMPLE`, `PETS` et `1.0.0`.
Deux DSD peuvent avoir chacune une dimension `REGION` : la correspondance
passe donc par la bonne DSD. Passez la liste à Cypher comme paramètre
`pairs` :

<!-- cypher: illustrative -->

```cypher
// Relier chaque variable à la dimension que ddi2sdmx en a faite, dans sa DSD
UNWIND $pairs AS pair
MATCH (v:Variable {urn: pair.urn})
MATCH (:SDMXDataStructure {sdmx_id: pair.dsd, agency: pair.agency, version: pair.version})
      -[:HAS_DIMENSION]->(d:SDMXDimension {sdmx_id: pair.id})
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'provenance',
    m.matched_on = datetime(),
    m.confidence = 1.0
RETURN v.name, d.sdmx_id, m.match_type
```

Une dimension temporelle a le type `"TimeDimension"`. Pour les attributs,
demandez `"DataAttribute"`, atteignez le `SDMXAttribute` depuis sa DSD
avec `HAS_ATTRIBUTE`, et reliez-le avec `MAPS_TO_ATTRIBUTE`.

### Alignement des domaines de valeurs

Une fois les variables mises en correspondance avec les dimensions, leurs domaines de valeurs
doivent être alignés avec les listes de codes SDMX :

<!-- cypher: illustrative -->

```cypher
// Trouver les CodeList DDI à aligner sur les listes de codes SDMX
MATCH (v:Variable)-[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
MATCH (v)-[:USES_CODELIST]->(ddi_cl:CodeList)
MATCH (d)-[:HAS_LOCAL_REPRESENTATION]->(sdmx_cl:SDMXCodelist)
MERGE (ddi_cl)-[a:ALIGNED_WITH]->(sdmx_cl)
SET a.alignment_date = datetime()
RETURN ddi_cl.label, sdmx_cl.sdmx_id
```

La requête suivante fait correspondre le libellé de chaque catégorie avec le nom du code
SDMX. Quand les deux listes ont les mêmes codes, faites plutôt correspondre la `value` du
nœud `Code` DDI avec l'identifiant du code SDMX :

<!-- cypher: illustrative -->

```cypher
// Relier chaque catégorie à un code
MATCH (ddi_cl:CodeList)-[:ALIGNED_WITH]->(sdmx_cl:SDMXCodelist)
MATCH (ddi_cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
MATCH (sdmx_cl)-[:HAS_SDMX_CODE]->(code:SDMXCode)
WHERE cat.label = code.name
MERGE (cat)-[:CORRESPONDS_TO_SDMX]->(code)
RETURN cat.label, code.name
```

## Interrogation des données intégrées

### Trouver toutes les variables mises en correspondance

<!-- cypher: illustrative -->

```cypher
MATCH (v:Variable)-[m:MAPS_TO_DIMENSION|MAPS_TO_MEASURE]->(component)
RETURN v.name AS variable,
       type(m) AS mapping_type,
       labels(component)[0] AS component_type,
       component.sdmx_id AS component_id,
       m.confidence AS confidence
ORDER BY m.confidence DESC
```

### Tracer la lignée complète

<!-- cypher: illustrative -->

```cypher
// De la question DDI à la dimension SDMX
MATCH (q:QuestionItem)<-[:REFERENCES_QUESTION]-(v:Variable)
      -[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
RETURN q.name AS question,
       q.question_text AS question_text,
       v.name AS variable,
       d.sdmx_id AS sdmx_dimension
```

### Trouver les variables non mises en correspondance

<!-- cypher: illustrative -->

```cypher
MATCH (v:Variable)
WHERE NOT (v)-[:MAPS_TO_DIMENSION|MAPS_TO_MEASURE]->()
RETURN v.urn, v.name
ORDER BY v.name
```

### Rapport d'alignement des listes de codes

<!-- cypher: illustrative -->

```cypher
MATCH (ddi_cl:CodeList)-[:ALIGNED_WITH]->(sdmx_cl:SDMXCodelist)
OPTIONAL MATCH (ddi_cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)
OPTIONAL MATCH (cat)-[:CORRESPONDS_TO_SDMX]->(code:SDMXCode)
WITH ddi_cl, sdmx_cl,
     count(DISTINCT cat) AS ddi_categories,
     count(DISTINCT code) AS mapped_codes
RETURN ddi_cl.label AS ddi_codelist,
       sdmx_cl.sdmx_id AS sdmx_codelist,
       ddi_categories,
       mapped_codes,
       round(100.0 * mapped_codes / ddi_categories) AS pct_mapped
```

## Avantages de l'approche graphe

### 1. Cardinalité flexible des correspondances

Une seule variable DDI peut correspondre à plusieurs composants SDMX (ou inversement) sans
modification du schéma :

<!-- cypher: illustrative, skip-explain -->

```cypher
// La variable correspond à la fois à une dimension et à un attribut
(v:Variable)-[:MAPS_TO_DIMENSION]->(d:SDMXDimension)
(v:Variable)-[:MAPS_TO_ATTRIBUTE]->(a:SDMXAttribute)
```

### 2. Métadonnées de correspondance riches

Les relations portent des propriétés qui documentent la correspondance :

<!-- cypher: illustrative, skip-explain -->

```cypher
[:MAPS_TO_DIMENSION {
  match_type: 'name',         // Comment la correspondance a été établie
  confidence: 0.95,           // Score de confiance
  matched_on: datetime(),     // Quand
  matched_by: 'auto',         // Qui ou quoi
  notes: 'Vérifié par un expert'  // Documentation
}]
```

### 3. Enrichissement incrémental

Ajoutez de nouveaux types de correspondance sans modifier les données existantes :

<!-- cypher: illustrative -->

```cypher
// Plus tard : ajouter des correspondances par similarité sémantique
MATCH (v:Variable), (d:SDMXDimension)
WHERE vector.similarity.cosine(v.embedding, d.embedding) > 0.8
MERGE (v)-[m:MAPS_TO_DIMENSION]->(d)
SET m.match_type = 'semantic',
    m.confidence = vector.similarity.cosine(v.embedding, d.embedding)
```

### 4. Navigation bidirectionnelle

Interrogez depuis la perspective de chaque standard :

<!-- cypher: illustrative -->

```cypher
// Côté DDI : à quels composants SDMX cette variable correspond-elle ?
MATCH (v:Variable {name: 'AGE'})-[:MAPS_TO_DIMENSION|MAPS_TO_MEASURE]->(c)
RETURN c;

// Côté SDMX : quelles variables DDI alimentent cette dimension ?
MATCH (d:SDMXDimension {sdmx_id: 'AGE'})<-[:MAPS_TO_DIMENSION]-(v:Variable)
RETURN v;
```

### 5. Analyse d'impact

Comprendre les effets en aval des modifications :

<!-- cypher: illustrative -->

```cypher
// Si cette CodeList change, quelles structures SDMX sont touchées ?
MATCH (cl:CodeList {ddi_id: 'CL_SEX'})-[:ALIGNED_WITH]->(sdmx_cl:SDMXCodelist)
      <-[:HAS_LOCAL_REPRESENTATION]-(d:SDMXDimension)
      <-[:HAS_DIMENSION]-(dsd:SDMXDataStructure)
RETURN dsd.sdmx_id AS affected_structure, d.sdmx_id AS via_dimension
```

## Implémentation avec ddigraph

### Étape 1 : Charger les données DDI

```bash
ddigraph load survey.xml --format lifecycle
```

### Étape 2 : Charger la structure SDMX

Créer les nœuds SDMX (exemple en Cypher) :

<!-- cypher: illustrative -->

```cypher
// Charger la DSD
CREATE (dsd:SDMXDataStructure {
  sdmx_id: 'DSD_LFS',
  agency: 'EUROSTAT',
  version: '1.0'
})

// Charger les dimensions
CREATE (:SDMXDimension {sdmx_id: 'FREQ', position: 1, concept_identity: 'FREQ'})
CREATE (:SDMXDimension {sdmx_id: 'GEO', position: 2, concept_identity: 'GEO'})
// ... etc.
```

### Étape 3 : Exécuter les requêtes de correspondance

Lancez les requêtes de poignée de main pour créer les relations d'intégration.

### Étape 4 : Valider et rapporter

<!-- cypher: illustrative -->

```cypher
// Statistiques récapitulatives
MATCH (v:Variable)
OPTIONAL MATCH (v)-[m:MAPS_TO_DIMENSION]->(d)
OPTIONAL MATCH (v)-[m2:MAPS_TO_MEASURE]->(measure)
RETURN count(v) AS total_variables,
       count(d) AS mapped_to_dimension,
       count(measure) AS mapped_to_measure,
       count(v) - count(d) - count(measure) AS unmapped
```

## Conclusion

Les bases de données graphe transforment l'interopérabilité des standards, d'un processus
fragile et lourd en code, en un modèle de données flexible et interrogeable. La représentation
explicite des correspondances sous forme de relations permet :

- Une logique d'intégration auto-documentée
- Une extension facile vers de nouveaux types de correspondance
- Des requêtes puissantes de lignée et d'impact
- Un raffinement incrémental des correspondances au fil du temps

Pour l'intégration DDI-SDMX en particulier, le modèle en graphe représente naturellement la
« poignée de main » entre les noms de variables et les identifiants de composants, tout
en préservant le contexte complet nécessaire pour comprendre et maintenir les correspondances.
