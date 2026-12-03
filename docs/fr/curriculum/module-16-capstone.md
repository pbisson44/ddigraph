---
description: >-
  Module 16 du cours ddigraph : trois projets de synthèse sur l'Enquête sur
  la population active d'exemple, une archive Codebook, un questionnaire
  DDI-Lifecycle et des correspondances DDI-CDI, chacun vérifié, chargé dans
  le système de votre choix, exploré et commenté dans un rapport.
---

# Module 16 : Projets de synthèse

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Planifier une chaîne de traitement ddigraph pour un fichier : les étapes dans l'ordre, ce que prouve chaque étape, et ce que vous allez remettre.
    - **O2.** Vérifier un fichier avant de le charger, avec un aperçu, une validation XSD et un essai à blanc, et expliquer chaque résultat.
    - **O3.** Charger le graphe dans le système que vous utilisez, et suivre les chemins dont votre parcours a besoin : variables, listes de codes ou correspondances.
    - **O4.** Exporter le graphe en données liées et le vérifier, avec SHACL et avec une requête SPARQL sur des termes publiés (DISCO, SKOS, XKOS).
    - **O5.** Rédiger un court rapport de qualité, et défendre deux choix de conception face aux options écartées.

**Prérequis :** Modules 1–15, jusqu'à [Donner à un modèle des outils sur le graphe](module-15-tools-over-the-graph.md)

**Durée :** 60 min en autonomie / 80 min avec instructeur.

**Besoins :** Aucun serveur pour les onglets DuckDB et Oxigraph. Les onglets Neo4j demandent Neo4j 5, et les onglets Gremlin un serveur Gremlin ; le [module 2](module-02-setup.md) démarre les deux.

**Nouveau dans ce module :** rien de nouveau. Vous combinez `ddigraph preview`, `validate`, `load` et `export`, `iter_graph`, les lentilles et les systèmes des modules précédents.

---

## Comment fonctionne le projet de synthèse

Vous avez appris chaque outil séparément. Vous les assemblez maintenant sur
un seul fichier, du premier coup d'œil jusqu'à un rapport auquel quelqu'un
d'autre peut se fier.

Choisissez le **parcours** qui correspond à votre travail. Chaque parcours
fait passer un fichier par les mêmes cinq étapes : planifier, vérifier,
charger et explorer, prouver, rendre compte. Les parcours diffèrent par le
fichier et par les chemins suivis. Les trois fichiers décrivent l'enquête
d'exemple du cours, l'Enquête sur la population active du troisième
trimestre de 2025.

| Parcours | Pour | Fichier | Ce que vous suivez | Modules à revoir |
| --- | --- | --- | --- | --- |
| A | Archives de données | `tests/fixtures/lfs_codebook.xml` | Les variables, leurs questions, catégories et concepts | 3, 5, 6, 7 |
| B | Équipes d'enquête | `tests/fixtures/lfs_lifecycle.xml`, plus une variable que vous ajoutez | Des questions aux variables puis aux listes de codes | 4, 6, 8, 9 |
| C | Équipes de classification | `tests/fixtures/lfs_correspondence.xml` | Les correspondances entre classifications (XKOS) | 8, 9, 10 |

L'étape « charger et explorer » de chaque parcours a une solution type sur
quatre systèmes : **Neo4j**, **Gremlin**, **DuckDB** et **Oxigraph**.
Choisissez l'onglet du système que vous utilisez. Chaque onglet charge le
fichier sous son propre identifiant de jeu de données, `m16-codebook`,
`m16-survey` ou `m16-cdi`, et affiche le même résultat. C'est un seul
graphe, quel que soit l'endroit où il est stocké.

Si vous hésitez, prenez le parcours A. C'est celui qui compte le moins
d'étapes.

---

## Planifier votre projet

**(O1)** Écrivez un plan avant tout code. Un plan est un court tableau : une
ligne par étape, la commande ou la fonction que vous utiliserez, et ce que
l'étape prouve. C'est votre premier livrable, et il fait gagner du temps,
car la plupart des erreurs d'un projet de synthèse viennent d'étapes faites
dans le mauvais ordre. Par exemple, un chargement avec `--replace` avant que
quiconque ait vérifié le fichier.

Voici trois lignes d'un plan pour le parcours A :

| Étape | Commande ou fonction | Ce qu'elle prouve |
| --- | --- | --- |
| Regarder | `ddigraph preview` | Le fichier contient les variables attendues |
| Vérifier | `ddigraph validate`, `ddigraph load --dry-run` | S'il est du DDI valide, et ce qu'un chargement écrirait |
| Charger | `ddigraph load --replace`, ou une lentille | Le graphe est dans le système, une seule fois |

Sous le tableau, écrivez deux notes :

- **Livrables :** ce que vous allez remettre. Chaque parcours donne les
  siens.
- **Deux choix de conception** que vous défendrez à la fin. Par exemple :
  lecture tolérante ou stricte, quel système, ou quelles vérifications vont
  dans le rapport.

---

## Exercices

!!! example "Mise en situation"
    Votre bureau national de statistique transfère dans un graphe les
    métadonnées de son Enquête sur la population active. Trois équipes
    envoient chacune un fichier : l'archive, l'équipe d'enquête et l'équipe
    de classification. Vous faites partie de l'une d'elles. Votre fichier
    doit ressortir vérifié, chargé, exploré et commenté dans un rapport,
    pour que la personne suivante puisse s'y fier sans tout reprendre.

### Parcours A : une archive Codebook

**Mandat.** L'archive détient `tests/fixtures/lfs_codebook.xml`, l'Enquête
sur la population active sous forme de Codebook DDI : une étude, un fichier
de données et sept variables. Avant de la publier dans un catalogue, la
personne responsable demande un rapport : le fichier est-il valide, que
contient le graphe, quelles variables n'ont pas de question, de catégories
ou de concept, et chaque variable codée a-t-elle un jeu complet de
catégories ?

**Livrables.** Votre plan ; le résultat de chaque vérification ; le tableau
des variables tiré de votre système ; un rapport de qualité en Markdown.

**Exercice 1 (O1, O2).** Écrivez les deux premières lignes de votre plan.
Regardez ensuite le fichier et vérifiez-le : sa saveur, la taille de son
graphe, ses résultats XSD et SHACL, et ce qu'écrirait un essai à blanc.

Résultat attendu :

```text
Format: codebook
Nodes: 80   Relationships: 48
Result: valid
Shapes result: conforms
Ingestion complete: dataset_id=m16-codebook, nodes_written=80, relationships_written=48, stubs=0, references=41, resolved=41, unresolved=0, conflicts=0
```

??? success "Réponse"
    | Étape | Commande | Ce qu'elle prouve |
    | --- | --- | --- |
    | Regarder | `ddigraph detect`, `ddigraph preview` | C'est un Codebook, et la taille de son graphe |
    | Vérifier | `ddigraph validate --shapes`, `ddigraph load --dry-run` | Il passe le XSD et les formes, et ce qu'un chargement écrirait |

    <!-- runnable -->

    ```bash
    ddigraph detect tests/fixtures/lfs_codebook.xml | sed -n 1p
    ddigraph preview tests/fixtures/lfs_codebook.xml 2> /dev/null | sed -n 2p
    ddigraph validate tests/fixtures/lfs_codebook.xml --shapes > checks.txt 2> /dev/null || echo "Check failed: exit $?"
    grep "Result\|result" checks.txt
    ddigraph load tests/fixtures/lfs_codebook.xml --dataset-id m16-codebook --dry-run 2> /dev/null | tail -n 1
    ```

    <!-- output -->

    ```text
    Format: codebook
    Nodes: 80   Relationships: 48
    Result: valid
    Shapes result: conforms
    Ingestion complete: dataset_id=m16-codebook, nodes_written=80, relationships_written=48, stubs=0, references=41, resolved=41, unresolved=0, conflicts=0
    ```

    Le fichier passe le XSD et les formes de ddigraph, et l'essai à blanc
    ne trouve aucun conflit ni aucune référence non résolue : les 41
    références trouvent toutes leur cible. Un fichier valide peut pourtant
    manquer de contenu dont ses utilisateurs ont besoin : les deux exercices
    suivants regardent à l'intérieur.

**Exercice 2 (O3).** Chargez le fichier dans votre système comme jeu de
données `m16-codebook`. Pour chaque variable, affichez son ID et son nom,
si elle a un texte de question, et combien elle a de catégories
(`USES_CATEGORY`) et de concepts (`USES_CONCEPT`).

Résultat attendu :

```text
Loaded: 80 nodes, 48 relationships
V1 SEX: asked=True, categories=2, concepts=1
V2 AGE: asked=True, categories=0, concepts=1
V3 AGEGRP: asked=False, categories=6, concepts=1
V4 REGION: asked=True, categories=5, concepts=1
V5 EDUC: asked=True, categories=5, concepts=1
V6 ILOSTAT: asked=False, categories=3, concepts=1
V7 HOURS: asked=True, categories=0, concepts=1
```

??? success "Réponse"
    === "Neo4j"

        Du Cypher, avec le pilote `neo4j`. Les dernières lignes purgent le jeu
        de données : l'exemple laisse votre base comme il l'a trouvée.
        Retirez-les pour garder les données.

        <!-- runnable: neo4j -->

        ```python
        import os

        from neo4j import GraphDatabase

        import ddigraph
        from ddigraph.lens.neo4j import Neo4jLens

        result = ddigraph.load("tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook", replace=True)
        print("Loaded:", result.nodes_written, "nodes,", result.relationships_written, "relationships")

        VARIABLES = """
        MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
        RETURN v.ddi_id AS id, v.name AS name, v.question_text IS NOT NULL AS asked,
               COUNT { (v)-[:USES_CATEGORY]->() } AS categories,
               COUNT { (v)-[:USES_CONCEPT]->() } AS concepts
        ORDER BY id
        """
        driver = GraphDatabase.driver(
            os.environ["DDIGRAPH_NEO4J_URI"],
            auth=(os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"]),
        )
        records, _, _ = driver.execute_query(VARIABLES, dataset="m16-codebook")
        for row in records:
            print(
                f"{row['id']} {row['name']}: asked={row['asked']}, categories={row['categories']}, concepts={row['concepts']}"
            )

        Neo4jLens(driver).purge("m16-codebook")  # ménage : retire le jeu de données du projet
        driver.close()
        ```

        <!-- output -->

        ```text
        Loaded: 80 nodes, 48 relationships
        V1 SEX: asked=True, categories=2, concepts=1
        V2 AGE: asked=True, categories=0, concepts=1
        V3 AGEGRP: asked=False, categories=6, concepts=1
        V4 REGION: asked=True, categories=5, concepts=1
        V5 EDUC: asked=True, categories=5, concepts=1
        V6 ILOSTAT: asked=False, categories=3, concepts=1
        V7 HOURS: asked=True, categories=0, concepts=1
        ```

    === "Gremlin"

        Un parcours Gremlin. Gremlin stocke la propriété `label` sous le nom
        `ddi_label`, car certains serveurs réservent `label` pour eux-mêmes.
        Les dernières lignes suppriment les sommets que seul ce jeu de
        données détient.

        <!-- runnable: gremlin -->

        ```python
        from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
        from gremlin_python.process.anonymous_traversal import traversal
        from gremlin_python.process.graph_traversal import __

        from ddigraph.backends.gremlin import write_gremlin

        connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
        g = traversal().with_(connection)

        result = write_gremlin(g, "tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook")
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        rows = (
            g.V()
            .has("Dataset", "dataset_id", "m16-codebook")
            .in_("IN_DATASET")
            .hasLabel("Variable")
            .order()
            .by("ddi_id")
            .project("id", "name", "asked", "categories", "concepts")
            .by("ddi_id")
            .by("name")
            .by(__.properties("question_text").count())
            .by(__.out("USES_CATEGORY").count())
            .by(__.out("USES_CONCEPT").count())
            .to_list()
        )
        for row in rows:
            print(
                f"{row['id']} {row['name']}: asked={row['asked'] > 0}, categories={row['categories']}, concepts={row['concepts']}"
            )

        # Ménage : supprime les sommets que seul ce jeu de données détient, puis son sommet Dataset
        dataset = g.V().has("Dataset", "dataset_id", "m16-codebook")
        dataset.in_("IN_DATASET").where(__.out("IN_DATASET").count().is_(1)).drop().iterate()
        g.V().has("Dataset", "dataset_id", "m16-codebook").drop().iterate()
        connection.close()
        ```

        <!-- output -->

        ```text
        Loaded: 80 nodes, 48 relationships
        V1 SEX: asked=True, categories=2, concepts=1
        V2 AGE: asked=True, categories=0, concepts=1
        V3 AGEGRP: asked=False, categories=6, concepts=1
        V4 REGION: asked=True, categories=5, concepts=1
        V5 EDUC: asked=True, categories=5, concepts=1
        V6 ILOSTAT: asked=False, categories=3, concepts=1
        V7 HOURS: asked=True, categories=0, concepts=1
        ```

    === "DuckDB"

        Du SQL sur les tables de la lentille SQL, dans une base DuckDB en
        mémoire.

        <!-- runnable -->

        ```python
        import duckdb

        from ddigraph import ir
        from ddigraph.lens.sql import SQLLens

        connection = duckdb.connect()  # une base en mémoire
        lens = SQLLens(connection)
        result = lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook"),
            dataset_id="m16-codebook",
        )
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        VARIABLES = """
        SELECT ddi_id.string_value AS id, name.string_value AS name, asked.key IS NOT NULL AS asked,
               (SELECT count(*) FROM ddigraph_relationships AS r
                WHERE r.start_key = m.key AND r.type = 'USES_CATEGORY') AS categories,
               (SELECT count(*) FROM ddigraph_relationships AS r
                WHERE r.start_key = m.key AND r.type = 'USES_CONCEPT') AS concepts
        FROM ddigraph_memberships AS m
        JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor AND l.type_label = 'Variable'
        LEFT JOIN ddigraph_properties AS ddi_id ON ddi_id.key = m.key AND ddi_id.name = 'ddi_id'
        LEFT JOIN ddigraph_properties AS name ON name.key = m.key AND name.name = 'name'
        LEFT JOIN ddigraph_properties AS asked ON asked.key = m.key AND asked.name = 'question_text'
        WHERE m.dataset = ?
        ORDER BY id
        """
        for id_, name, asked, categories, concepts in connection.execute(
            VARIABLES, ["m16-codebook"]
        ).fetchall():
            print(f"{id_} {name}: asked={asked}, categories={categories}, concepts={concepts}")
        ```

        <!-- output -->

        ```text
        Loaded: 80 nodes, 48 relationships
        V1 SEX: asked=True, categories=2, concepts=1
        V2 AGE: asked=True, categories=0, concepts=1
        V3 AGEGRP: asked=False, categories=6, concepts=1
        V4 REGION: asked=True, categories=5, concepts=1
        V5 EDUC: asked=True, categories=5, concepts=1
        V6 ILOSTAT: asked=False, categories=3, concepts=1
        V7 HOURS: asked=True, categories=0, concepts=1
        ```

    === "Oxigraph"

        Du SPARQL sur le graphe de la lentille RDF, dans un dépôt Oxigraph en
        mémoire.

        <!-- runnable -->

        ```python
        from ddigraph import ir
        from ddigraph.lens.oxigraph import OxigraphLens

        lens = OxigraphLens()  # un dépôt en mémoire
        result = lens.write(
            ir.parse("tests/fixtures/lfs_codebook.xml", dataset_id="m16-codebook"),
            dataset_id="m16-codebook",
        )
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        VARIABLES = """
        PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
        PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
        SELECT ?id ?name ?asked (COUNT(DISTINCT ?category) AS ?categories) (COUNT(DISTINCT ?concept) AS ?concepts)
        WHERE {
          ?membership a ddigraph:Membership ; ddigraph:dataset "m16-codebook" ; ddigraph:member ?v .
          ?v a ddigraph:Variable ; ddigraph:ddiId ?id ; ddigraph:name ?name .
          BIND(EXISTS { ?v disco:questionText ?text } AS ?asked)
          OPTIONAL { ?v ddigraph:usesCategory ?category }
          OPTIONAL { ?v ddigraph:usesConcept ?concept }
        }
        GROUP BY ?id ?name ?asked
        ORDER BY ?id
        """
        for row in lens.store.query(VARIABLES):
            asked = row["asked"].value == "true"
            print(
                f"{row['id'].value} {row['name'].value}: asked={asked}, categories={row['categories'].value}, concepts={row['concepts'].value}"
            )
        ```

        <!-- output -->

        ```text
        Loaded: 80 nodes, 48 relationships
        V1 SEX: asked=True, categories=2, concepts=1
        V2 AGE: asked=True, categories=0, concepts=1
        V3 AGEGRP: asked=False, categories=6, concepts=1
        V4 REGION: asked=True, categories=5, concepts=1
        V5 EDUC: asked=True, categories=5, concepts=1
        V6 ILOSTAT: asked=False, categories=3, concepts=1
        V7 HOURS: asked=True, categories=0, concepts=1
        ```

    Quatre langages de requête, une seule réponse : chaque système contient
    le même graphe. La requête lit les variables par leur appartenance à
    `m16-codebook` : les données d'autres jeux de données n'y entrent jamais.

**Exercice 3 (O5).** Rédigez le rapport de qualité pour la personne
responsable. Utilisez le résultat XSD, les comptes d'un essai à blanc
(`ddigraph.load(..., dry_run=True)`) et le graphe lui-même. Listez les
variables qui n'ont pas de question, pas de catégories ou pas de concept,
et les variables codées qui ont moins de deux catégories.

Résultat attendu :

```text
# Quality report: lfs_codebook.xml

- XSD: valid, 0 issue(s)
- Graph: 80 nodes, 48 relationships
- References: 41, resolved 41, unresolved {}
- Conflicts: 0
- Variables: 7
- Variables with no question: Text(value='AGEGRP', lang=None), Text(value='ILOSTAT', lang=None)
- Variables with no categories: Text(value='AGE', lang=None), Text(value='HOURS', lang=None)
- Variables with no concept: none
- Coded variables with fewer than 2 categories: none
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import ddigraph
    from ddigraph import iter_graph
    from ddigraph.validation import validate

    path = "tests/fixtures/lfs_codebook.xml"
    xsd = validate(path)
    load = ddigraph.load(path, dataset_id="m16-codebook", dry_run=True)

    variables, edges = {}, []
    for chunk in iter_graph(path):
        for node in chunk.nodes:
            if node.label == "Variable":
                variables[node.key] = node
        for edge in chunk.relationships:
            edges.append((edge.start, edge.type))


    def count(key, rel_type):
        """How many `rel_type` edges start at the node `key`."""
        return edges.count((key, rel_type))


    def names(test):
        """The name of each variable that passes a test, or 'none'."""
        found = [str(node.properties["name"]) for key, node in variables.items() if test(key)]
        return ", ".join(found) or "none"


    report = [
        "# Quality report: lfs_codebook.xml",
        "",
        f"- XSD: {'valid' if xsd.valid else 'invalid'}, {len(xsd.issues)} issue(s)",
        f"- Graph: {load.nodes_written} nodes, {load.relationships_written} relationships",
        f"- References: {load.references}, resolved {load.resolved}, unresolved {dict(load.unresolved)}",
        f"- Conflicts: {len(load.conflicts)}",
        f"- Variables: {len(variables)}",
        f"- Variables with no question: {names(lambda key: 'question_text' not in variables[key].properties)}",
        f"- Variables with no categories: {names(lambda key: count(key, 'USES_CATEGORY') == 0)}",
        f"- Variables with no concept: {names(lambda key: count(key, 'USES_CONCEPT') == 0)}",
        f"- Coded variables with fewer than 2 categories: {names(lambda key: count(key, 'USES_CATEGORY') == 1)}",
    ]
    print("\n".join(report))
    ```

    <!-- output -->

    ```text
    # Quality report: lfs_codebook.xml

    - XSD: valid, 0 issue(s)
    - Graph: 80 nodes, 48 relationships
    - References: 41, resolved 41, unresolved {}
    - Conflicts: 0
    - Variables: 7
    - Variables with no question: Text(value='AGEGRP', lang=None), Text(value='ILOSTAT', lang=None)
    - Variables with no categories: Text(value='AGE', lang=None), Text(value='HOURS', lang=None)
    - Variables with no concept: none
    - Coded variables with fewer than 2 categories: none
    ```

    Un essai à blanc n'a besoin d'aucune base : le rapport s'exécute
    partout. Chaque ligne est un fait sur lequel la personne responsable
    peut agir. `AGEGRP` et `ILOSTAT` n'ont pas de question parce qu'elles
    sont dérivées : le codebook dit comment, dans le `<derivation>` de
    chaque variable. ddigraph ne lit pas ce texte dans le graphe : la
    personne responsable le vérifie donc dans le fichier. `AGE` et `HOURS`
    n'ont pas de catégories parce que ce sont des nombres, des âges et des
    heures. Le rapport pose la question, il ne tranche pas.

    La dernière ligne protège les listes de codes. Une variable codée qui
    n'a qu'une catégorie n'apprend rien à l'utilisateur des données, car
    chaque personne recevrait le même code. Une variable qui n'en a aucune
    peut être un nombre, comme ici, ou avoir perdu sa liste de codes.

### Parcours B : une enquête Lifecycle

**Mandat.** L'équipe d'enquête tient son questionnaire sous forme de
FragmentInstance DDI-Lifecycle, `tests/fixtures/lfs_lifecycle.xml` :
8 questions, 6 listes de codes et 7 variables. La variable `ILOSTAT`,
la situation d'activité, est dérivée des réponses à trois questions,
`WORK`, `LOOK` et `AVAIL`. Les utilisateurs veulent aussi la réponse à
`WORK` seule : la personne a-t-elle travaillé la semaine dernière ?
L'équipe ajoute donc la variable `WORK`, qui vient de la question `WORK`
et prend ses valeurs dans la liste de codes `Yes or no`. Vous vérifiez le
nouveau fichier, vous remontez de chaque variable codée à ses questions et
à ses réponses, et vous publiez le résultat en données liées qui passent
SHACL.

**Livrables.** Votre plan ; les vérifications ; le parcours tiré de votre
système ; l'export Turtle avec son résultat SHACL ; une requête SPARQL sur
des termes publiés.

**Exercice 4 (O1, O2).** Écrivez la nouvelle variable comme un fragment,
enregistrez l'enquête sous `survey-plus.xml`, et vérifiez-la. Montrez les
relations des variables dans l'aperçu, le résultat XSD, et un essai à blanc
avec `--resolve fail`, qui refuse le fichier si une référence n'aboutit
nulle part.

Résultat attendu :

```text
  Variable           8
  (Variable)-[:REFERENCES_QUESTION]->(QuestionItem)  10
  (Variable)-[:IN_UNIVERSE]->(Universe)  8
  (Variable)-[:USES_CONCEPT]->(Concept)  8
  (Variable)-[:USES_CODELIST]->(CodeList)  6
Result: valid
Ingestion complete: dataset_id=m16-survey, nodes_written=88, relationships_written=112, stubs=0, references=89, resolved=89, unresolved=0, conflicts=0
```

??? success "Réponse"
    | Étape | Commande | Ce qu'elle prouve |
    | --- | --- | --- |
    | Construire | un court script Python | La variable est un fragment avec quatre références |
    | Regarder | `ddigraph preview` | L'enquête a maintenant 8 variables, avec leurs relations |
    | Vérifier | `ddigraph validate`, `ddigraph load --dry-run --resolve fail` | Elle passe le XSD, et chaque référence aboutit à un nœud |

    <!-- runnable -->

    ```bash
    python - <<'PY'
    from pathlib import Path

    # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
    VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
    <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
    <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
    <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
    <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
    <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
    <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
    <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
    <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
    <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
    </l:Variable></Fragment>"""
    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    Path("survey-plus.xml").write_text(text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8")
    PY
    ddigraph preview survey-plus.xml 2> /dev/null | grep "Variable"
    ddigraph validate survey-plus.xml > xsd.txt 2> /dev/null || echo "XSD check: exit $?"
    grep "^Result" xsd.txt
    ddigraph load survey-plus.xml --dataset-id m16-survey --dry-run --resolve fail 2> /dev/null | tail -n 1
    ```

    <!-- output -->

    ```text
      Variable           8
      (Variable)-[:REFERENCES_QUESTION]->(QuestionItem)  10
      (Variable)-[:IN_UNIVERSE]->(Universe)  8
      (Variable)-[:USES_CONCEPT]->(Concept)  8
      (Variable)-[:USES_CODELIST]->(CodeList)  6
    Result: valid
    Ingestion complete: dataset_id=m16-survey, nodes_written=88, relationships_written=112, stubs=0, references=89, resolved=89, unresolved=0, conflicts=0
    ```

    Chaque référence nomme sa cible par son URN et par `TypeOfObject`. DDI
    3.3 exige `TypeOfObject`, et ddigraph en a besoin pour voir une
    référence : sans lui, la relation manque sans un mot. Les éléments de
    la variable viennent aussi dans l'ordre que fixe le XSD : nom, libellé,
    univers, concept, question, puis représentation. Le fichier reste
    valide, et `--resolve fail` passe : les 89 références trouvent toutes
    leur cible.

**Exercice 5 (O3).** Chargez `survey-plus.xml` dans votre système comme jeu
de données `m16-survey`. Pour chaque variable qui a une liste de codes,
affichez son nom, les questions dont elle vient, sa liste de codes, et ses
réponses dans l'ordre de leurs codes. Suivez le chemin des listes de codes
du module 9, qui marche que les codes aient un ID ou non.

Résultat attendu :

```text
Loaded: 88 nodes, 112 relationships
AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
REGION: REGION -> Region -> Capital region, North, South, East, West
SEX: SEX -> Sex -> Male, Female
WORK: WORK -> Yes or no -> Yes, No
```

??? success "Réponse"
    === "Neo4j"

        Du Cypher, avec le pilote `neo4j`. Les dernières lignes purgent le jeu
        de données : l'exemple laisse votre base comme il l'a trouvée.
        Retirez-les pour garder les données.

        <!-- runnable: neo4j -->

        ```python
        import os
        from pathlib import Path

        from neo4j import GraphDatabase

        import ddigraph
        from ddigraph.lens.neo4j import Neo4jLens

        # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
        VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
        <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
        <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
        <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
        <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
        <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
        <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
        <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
        <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
        <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
        </l:Variable></Fragment>"""
        text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
        Path("survey-plus.xml").write_text(
            text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
        )

        result = ddigraph.load("survey-plus.xml", dataset_id="m16-survey", replace=True)
        print("Loaded:", result.nodes_written, "nodes,", result.relationships_written, "relationships")

        TRACE = """
        MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
        MATCH (v)-[:USES_CODELIST]->(cl:CodeList)-[:CONTAINS*0..1]->(code)-[:HAS_CATEGORY]->(cat:Category)
        WITH v, cl, cat ORDER BY code.value
        WITH v, cl, collect(cat.label) AS answers
        MATCH (v)-[:REFERENCES_QUESTION]->(q:QuestionItem)
        WITH v, cl, answers, q ORDER BY q.name
        RETURN v.name AS variable, collect(q.name) AS questions, cl.label AS code_list, answers
        ORDER BY variable
        """
        driver = GraphDatabase.driver(
            os.environ["DDIGRAPH_NEO4J_URI"],
            auth=(os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"]),
        )
        records, _, _ = driver.execute_query(TRACE, dataset="m16-survey")
        for row in records:
            print(
                f"{row['variable']}: {', '.join(row['questions'])} -> {row['code_list']} -> {', '.join(row['answers'])}"
            )

        Neo4jLens(driver).purge("m16-survey")  # ménage : retire le jeu de données du projet
        driver.close()
        ```

        <!-- output -->

        ```text
        Loaded: 88 nodes, 112 relationships
        AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
        EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
        ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
        REGION: REGION -> Region -> Capital region, North, South, East, West
        SEX: SEX -> Sex -> Male, Female
        WORK: WORK -> Yes or no -> Yes, No
        ```

    === "Gremlin"

        Un parcours Gremlin. Gremlin stocke la propriété `label` sous le nom
        `ddi_label`, car certains serveurs réservent `label` pour eux-mêmes.
        Les dernières lignes suppriment les sommets que seul ce jeu de
        données détient.

        <!-- runnable: gremlin -->

        ```python
        from pathlib import Path

        from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
        from gremlin_python.process.anonymous_traversal import traversal
        from gremlin_python.process.graph_traversal import __

        from ddigraph.backends.gremlin import write_gremlin

        # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
        VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
        <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
        <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
        <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
        <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
        <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
        <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
        <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
        <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
        <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
        </l:Variable></Fragment>"""
        text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
        Path("survey-plus.xml").write_text(
            text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
        )

        connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
        g = traversal().with_(connection)

        result = write_gremlin(g, "survey-plus.xml", dataset_id="m16-survey")
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        rows = (
            g.V()
            .has("Dataset", "dataset_id", "m16-survey")
            .in_("IN_DATASET")
            .hasLabel("Variable")
            .where(__.out("USES_CODELIST"))
            .order()
            .by("name")
            .project("variable", "questions", "code_list", "answers")
            .by("name")
            .by(__.out("REFERENCES_QUESTION").values("name").order().fold())
            .by(__.out("USES_CODELIST").values("ddi_label"))
            .by(
                __.out("USES_CODELIST")
                .union(__.identity(), __.out("CONTAINS"))
                .order()
                .by(__.coalesce(__.values("value"), __.constant("")))
                .out("HAS_CATEGORY")
                .values("ddi_label")
                .fold()
            )
            .to_list()
        )
        for row in rows:
            print(
                f"{row['variable']}: {', '.join(row['questions'])} -> {row['code_list']} -> {', '.join(row['answers'])}"
            )

        # Ménage : supprime les sommets que seul ce jeu de données détient, puis son sommet Dataset
        dataset = g.V().has("Dataset", "dataset_id", "m16-survey")
        dataset.in_("IN_DATASET").where(__.out("IN_DATASET").count().is_(1)).drop().iterate()
        g.V().has("Dataset", "dataset_id", "m16-survey").drop().iterate()
        connection.close()
        ```

        <!-- output -->

        ```text
        Loaded: 88 nodes, 112 relationships
        AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
        EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
        ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
        REGION: REGION -> Region -> Capital region, North, South, East, West
        SEX: SEX -> Sex -> Male, Female
        WORK: WORK -> Yes or no -> Yes, No
        ```

    === "DuckDB"

        Du SQL sur les tables de la lentille SQL, dans une base DuckDB en
        mémoire.

        <!-- runnable -->

        ```python
        from pathlib import Path

        import duckdb

        from ddigraph import ir
        from ddigraph.lens.sql import SQLLens

        # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
        VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
        <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
        <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
        <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
        <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
        <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
        <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
        <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
        <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
        <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
        </l:Variable></Fragment>"""
        text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
        Path("survey-plus.xml").write_text(
            text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
        )

        connection = duckdb.connect()  # une base en mémoire
        lens = SQLLens(connection)
        result = lens.write(ir.parse("survey-plus.xml", dataset_id="m16-survey"), dataset_id="m16-survey")
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        TRACE = """
        SELECT vn.string_value AS variable,
               (SELECT string_agg(qn.string_value, ', ' ORDER BY qn.string_value)
                FROM ddigraph_relationships AS rq
                JOIN ddigraph_properties AS qn ON qn.key = rq.end_key AND qn.name = 'name'
                WHERE rq.start_key = m.key AND rq.type = 'REFERENCES_QUESTION') AS questions,
               cl.string_value AS code_list,
               string_agg(cat.string_value, ', ' ORDER BY cv.string_value) AS answers
        FROM ddigraph_memberships AS m
        JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor AND l.type_label = 'Variable'
        JOIN ddigraph_properties AS vn ON vn.key = m.key AND vn.name = 'name'
        JOIN ddigraph_relationships AS rl ON rl.start_key = m.key AND rl.type = 'USES_CODELIST'
        JOIN ddigraph_properties AS cl ON cl.key = rl.end_key AND cl.name = 'label'
        JOIN ddigraph_relationships AS hc ON hc.type = 'HAS_CATEGORY' AND (
            hc.start_key = rl.end_key
            OR hc.start_key IN (SELECT end_key FROM ddigraph_relationships
                                WHERE start_key = rl.end_key AND type = 'CONTAINS'))
        LEFT JOIN ddigraph_properties AS cv ON cv.key = hc.start_key AND cv.name = 'value'
        JOIN ddigraph_properties AS cat ON cat.key = hc.end_key AND cat.name = 'label'
        WHERE m.dataset = ?
        GROUP BY m.key, vn.string_value, cl.string_value
        ORDER BY variable
        """
        for variable, questions, code_list, answers in connection.execute(TRACE, ["m16-survey"]).fetchall():
            print(f"{variable}: {questions} -> {code_list} -> {answers}")
        ```

        <!-- output -->

        ```text
        Loaded: 88 nodes, 112 relationships
        AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
        EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
        ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
        REGION: REGION -> Region -> Capital region, North, South, East, West
        SEX: SEX -> Sex -> Male, Female
        WORK: WORK -> Yes or no -> Yes, No
        ```

    === "Oxigraph"

        Du SPARQL sur le graphe de la lentille RDF, dans un dépôt Oxigraph en
        mémoire. La requête renvoie une ligne par question et par réponse ;
        Python les regroupe.

        <!-- runnable -->

        ```python
        from pathlib import Path

        from ddigraph import ir
        from ddigraph.lens.oxigraph import OxigraphLens

        # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
        VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
        <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
        <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
        <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
        <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
        <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
        <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
        <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
        <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
        <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
        </l:Variable></Fragment>"""
        text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
        Path("survey-plus.xml").write_text(
            text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
        )

        lens = OxigraphLens()  # un dépôt en mémoire
        result = lens.write(ir.parse("survey-plus.xml", dataset_id="m16-survey"), dataset_id="m16-survey")
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        TRACE = """
        PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
        SELECT ?variable ?question ?codeList ?answer
        WHERE {
          ?membership a ddigraph:Membership ; ddigraph:dataset "m16-survey" ; ddigraph:member ?v .
          ?v a ddigraph:Variable ; ddigraph:name ?variable ;
             ddigraph:referencesQuestion/ddigraph:name ?question ;
             ddigraph:usesCodelist ?list .
          ?list skos:prefLabel ?codeList ;
                ddigraph:contains? ?code .
          ?code ddigraph:hasCategory/skos:prefLabel ?answer .
          OPTIONAL { ?code ddigraph:value ?value }
        }
        ORDER BY ?variable ?question ?value
        """
        trace = {}
        for row in lens.store.query(TRACE):
            entry = trace.setdefault(row["variable"].value, ([], row["codeList"].value, []))
            questions, _code_list, answers = entry
            for found, value in ((questions, row["question"].value), (answers, row["answer"].value)):
                if value not in found:
                    found.append(value)
        for variable, (questions, code_list, answers) in sorted(trace.items()):
            print(f"{variable}: {', '.join(questions)} -> {code_list} -> {', '.join(answers)}")
        ```

        <!-- output -->

        ```text
        Loaded: 88 nodes, 112 relationships
        AGEGRP: AGE -> Age group -> 15-24, 25-34, 35-44, 45-54, 55-64, 65 and over
        EDUC: EDUC -> Highest level of education -> Primary or less (ISCED 0-1), Lower secondary (ISCED 2), Upper secondary (ISCED 3), Post-secondary non-tertiary (ISCED 4), Tertiary (ISCED 5-8)
        ILOSTAT: AVAIL, LOOK, WORK -> Labour force status (ILO) -> Employed, Unemployed, Not in the labour force
        REGION: REGION -> Region -> Capital region, North, South, East, West
        SEX: SEX -> Sex -> Male, Female
        WORK: WORK -> Yes or no -> Yes, No
        ```

    Chaque onglet suit les mêmes relations : `REFERENCES_QUESTION` vers les
    questions, puis `USES_CODELIST`, `CONTAINS` zéro ou une fois et
    `HAS_CATEGORY` vers les réponses. Cypher écrit l'étape facultative
    `[:CONTAINS*0..1]`, Gremlin une `union` avec `identity()`, SQL un `OR`,
    et SPARQL le chemin `ddigraph:contains?`. Un dépôt ne garde aucun ordre
    propre : chaque onglet trie donc les réponses selon la `value` de leur
    code.

    Le parcours répond à la question que les utilisateurs posent le plus
    souvent sur cette enquête : d'où vient `ILOSTAT` ? De trois questions,
    `AVAIL`, `LOOK` et `WORK`, dont les réponses sont `Yes` ou `No`. La
    nouvelle variable `WORK` partage leur liste de codes.

La partie `ILOSTAT` du même graphe dans trois visionneuses : choisissez un
onglet. Chaque cercle est un nœud, coloré selon son type, comme le dit la
légende sous l'image. Chaque flèche est une relation, nommée par son type.
Cliquez sur une image pour la voir en grand.

=== "Neo4j"

    [![Neo4j Browser montre la variable ILOSTAT, les trois questions dont elle vient, et les deux listes de codes Yes or no et Labour force status (ILO) avec leurs codes et leurs catégories](images/neo4j-capstone-survey.png){ loading=lazy }](images/neo4j-capstone-survey.png)

    Cette image utilise la disposition hiérarchique de Browser, qui dessine
    la trace de haut en bas. Choisissez-la avec le bouton de disposition en
    bas à droite du résultat.

=== "Gremlin"

    [![gremlin-visualizer montre la variable ILOSTAT, ses trois questions et ses deux listes de codes avec leurs codes et leurs catégories, depuis Gremlin Server](images/gremlin-capstone-survey.png){ loading=lazy }](images/gremlin-capstone-survey.png)

    Gremlin Server n'a pas de visionneuse. Cette image vient de l'outil libre
    [gremlin-visualizer](https://github.com/prabushitha/gremlin-visualizer),
    qui dessine ce que renvoie ce parcours, avec ses propres couleurs :

    ```groovy
    g.V().has('Dataset','dataset_id','m16-survey').in('IN_DATASET').has('Variable','name','ILOSTAT').union(identity(), out('REFERENCES_QUESTION'), out('USES_CODELIST'), out('REFERENCES_QUESTION').out('USES_CODELIST')).dedup().union(identity(), out('CONTAINS'), out('CONTAINS').out('HAS_CATEGORY')).dedup()
    ```

    Ici, la physique de l'outil est coupée et chaque nœud est placé comme dans
    l'onglet NetworkX. Vous pourriez faire de même en faisant glisser les nœuds.

=== "NetworkX"

    [![La variable ILOSTAT, ses trois questions et ses deux listes de codes avec leurs codes et leurs catégories, dessinées par NetworkX et matplotlib](images/networkx-capstone-survey.png){ loading=lazy }](images/networkx-capstone-survey.png)

    NetworkX n'a pas de visionneuse non plus. Cette image est dessinée avec
    `networkx.draw_networkx` et matplotlib, à partir du graphe que donne `to_networkx`.

**Exercice 6 (O4).** Exportez `survey-plus.xml` en Turtle, et vérifiez
l'export avec les formes SHACL de lifecycle. Interrogez ensuite le graphe
avec des termes publiés seulement, DISCO et SKOS, pour que n'importe quel
outil de données liées puisse exécuter la requête : chaque variable, sa
liste de codes et son nombre de réponses. Terminez par les listes de codes
qui ont moins de deux réponses.

Résultat attendu :

```text
Triples: 2150
Shapes: lifecycle (2150 triples)
Shapes result: conforms
Age group: Age group, 6 answers
Highest level of education: Highest level of education, 5 answers
Labour force status (ILO): Labour force status (ILO), 3 answers
Region of residence: Region, 5 answers
Sex of the person: Sex, 2 answers
Worked last week: Yes or no, 2 answers
Code lists with fewer than 2 answers: none
```

??? success "Réponse"
    L'export et sa vérification, en ligne de commande :

    <!-- runnable -->

    ```bash
    python - <<'PY'
    from pathlib import Path

    # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
    VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
    <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
    <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
    <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
    <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
    <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
    <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
    <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
    <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
    <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
    </l:Variable></Fragment>"""
    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    Path("survey-plus.xml").write_text(text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8")
    PY
    ddigraph export survey-plus.xml --format turtle -o survey.ttl --dataset-id m16-survey 2> /dev/null | tail -n 1
    ddigraph validate survey.ttl --flavor lifecycle 2> /dev/null | tail -n 2
    ```

    <!-- output -->

    ```text
    Triples: 2150
    Shapes: lifecycle (2150 triples)
    Shapes result: conforms
    ```

    La requête sur des termes publiés, en Python avec `rdflib` :

    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph import iter_graph
    from ddigraph.rdf.writer import build_graph

    # La nouvelle variable WORK : la réponse à la question WORK, codée avec la liste Yes or no
    VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
    <r:URN>urn:ddi:example.nso:var-work:1</r:URN>
    <r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
    <l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
    <r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
    <r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN><r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
    <r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN><r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
    <r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN><r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
    <l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference><r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
    <r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation></l:VariableRepresentation>
    </l:Variable></Fragment>"""
    text = Path("tests/fixtures/lfs_lifecycle.xml").read_text(encoding="utf-8")
    Path("survey-plus.xml").write_text(
        text.replace("</FragmentInstance>", VARIABLE + "</FragmentInstance>"), encoding="utf-8"
    )

    graph = build_graph(iter_graph("survey-plus.xml", dataset_id="m16-survey"))
    query = """
    PREFIX disco: <http://rdf-vocabulary.ddialliance.org/discovery#>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    SELECT ?variable ?list (COUNT(?answer) AS ?answers) WHERE {
      ?v a disco:Variable ; rdfs:label ?variable ; disco:responseDomain ?scheme .
      ?scheme a skos:ConceptScheme ; skos:prefLabel ?list .
      ?concept skos:inScheme ?scheme ; skos:prefLabel ?answer .
    }
    GROUP BY ?variable ?list
    ORDER BY ?variable
    """
    short = []
    for row in graph.query(query):
        print(f"{row.variable}: {row.list}, {row.answers} answers")
        if int(row.answers) < 2:
            short.append(str(row.list))
    print("Code lists with fewer than 2 answers:", ", ".join(short) or "none")
    ```

    <!-- output -->

    ```text
    Age group: Age group, 6 answers
    Highest level of education: Highest level of education, 5 answers
    Labour force status (ILO): Labour force status (ILO), 3 answers
    Region of residence: Region, 5 answers
    Sex of the person: Sex, 2 answers
    Worked last week: Yes or no, 2 answers
    Code lists with fewer than 2 answers: none
    ```

    SHACL vérifie que le graphe a la forme que ddigraph promet. La requête
    montre que l'outil d'un inconnu peut le lire : `disco:responseDomain`
    relie la variable à sa liste de codes, un `skos:ConceptScheme`, et
    chaque réponse est un `skos:Concept` de ce schéma. La dernière ligne
    est la vérification d'une liste de codes complète, faite sur des termes
    publiés : aucune liste de codes n'a moins de deux réponses. Une liste
    de codes à une seule réponse ne permet pas de distinguer les personnes.

### Parcours C : un jeu de données CDI

**Mandat.** L'équipe de classification publie la correspondance entre deux
classifications de l'enquête et d'autres classifications. Les six groupes
d'âge de l'enquête correspondent aux quatre grands groupes d'âge des
tableaux du marché du travail. Les niveaux de la CITE 1997 correspondent à
ceux de la CITE 2011, le changement que les enquêtes sur la population
active ont fait en 2014. Le fichier, `tests/fixtures/lfs_correspondence.xml`,
contient les deux correspondances en DDI-CDI. Vous le vérifiez, vous listez
chaque paire que relie une correspondance, et vous publiez le résultat en
XKOS qui passe SHACL.

**Livrables.** Votre plan ; les vérifications ; les paires tirées de votre
système ; les requêtes XKOS et le résultat SHACL ; un rapport de trois
lignes.

**Exercice 7 (O1, O2).** Écrivez les premières lignes de votre plan.
Vérifiez ensuite le fichier : ses résultats XSD et SHACL, la taille de son
graphe et ses liens de concepts, et un essai à blanc avec `--resolve fail`.

Résultat attendu :

```text
Result: valid
Shapes result: conforms
Nodes: 85   Relationships: 130
  (CDICorrespondenceTable)-[:HAS_CONCEPT_MAP]->(CDIConceptMap)  9
  (CDIConceptSystemCorrespondence)-[:HAS_CONCEPT_MAP]->(CDIConceptMap)  6
Ingestion complete: dataset_id=m16-cdi, nodes_written=85, relationships_written=130, stubs=0, references=130, resolved=130, unresolved=0, conflicts=0
```

??? success "Réponse"
    | Étape | Commande | Ce qu'elle prouve |
    | --- | --- | --- |
    | Vérifier | `ddigraph validate --shapes` | Il passe le XSD et les formes de CDI |
    | Regarder | `ddigraph preview` | La taille du graphe, et combien de liens de concepts porte chaque correspondance |
    | Essai à blanc | `ddigraph load --dry-run --resolve fail` | Les 130 références trouvent toutes leur cible |

    <!-- runnable -->

    ```bash
    ddigraph validate tests/fixtures/lfs_correspondence.xml --shapes > checks.txt 2> /dev/null || echo "Check failed: exit $?"
    grep "Result\|result" checks.txt
    ddigraph preview tests/fixtures/lfs_correspondence.xml 2> /dev/null | grep "^Nodes\|HAS_CONCEPT_MAP"
    ddigraph load tests/fixtures/lfs_correspondence.xml --dataset-id m16-cdi --dry-run --resolve fail 2> /dev/null | tail -n 1
    ```

    <!-- output -->

    ```text
    Result: valid
    Shapes result: conforms
    Nodes: 85   Relationships: 130
      (CDICorrespondenceTable)-[:HAS_CONCEPT_MAP]->(CDIConceptMap)  9
      (CDIConceptSystemCorrespondence)-[:HAS_CONCEPT_MAP]->(CDIConceptMap)  6
    Ingestion complete: dataset_id=m16-cdi, nodes_written=85, relationships_written=130, stubs=0, references=130, resolved=130, unresolved=0, conflicts=0
    ```

    Le fichier passe les deux vérifications, et chaque référence est
    résolue. L'aperçu montre les deux sortes de correspondance : une table
    de correspondance avec 9 liens de concepts, pour la CITE, et une
    correspondance de systèmes de concepts avec 6, pour les groupes d'âge.

**Exercice 8 (O3).** Chargez le fichier dans votre système comme jeu de
données `m16-cdi`. Pour chaque correspondance, affichez son libellé (ou son
ID si elle n'en a pas) et chaque paire que relient ses liens de concepts,
de la source vers la cible.

Résultat attendu :

```text
Loaded: 85 nodes, 130 relationships
LFS age groups to broad age groups: 15-24 -> 15-24
LFS age groups to broad age groups: 25-34 -> 25-54
LFS age groups to broad age groups: 35-44 -> 25-54
LFS age groups to broad age groups: 45-54 -> 25-54
LFS age groups to broad age groups: 55-64 -> 55-64
LFS age groups to broad age groups: 65 and over -> 65 and over
isced1997-2011: 0 Pre-primary -> 0 Early childhood education
isced1997-2011: 1 Primary -> 1 Primary
isced1997-2011: 2 Lower secondary -> 2 Lower secondary
isced1997-2011: 3 Upper secondary -> 3 Upper secondary
isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
```

??? success "Réponse"
    === "Neo4j"

        Du Cypher, avec le pilote `neo4j`. Les dernières lignes purgent le jeu
        de données : l'exemple laisse votre base comme il l'a trouvée.
        Retirez-les pour garder les données.

        <!-- runnable: neo4j -->

        ```python
        import os

        from neo4j import GraphDatabase

        import ddigraph
        from ddigraph.lens.neo4j import Neo4jLens

        result = ddigraph.load("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi", replace=True)
        print("Loaded:", result.nodes_written, "nodes,", result.relationships_written, "relationships")

        PAIRS = """
        MATCH (c)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset})
        WHERE c:CDICorrespondenceTable OR c:CDIConceptSystemCorrespondence
        MATCH (c)-[:HAS_CONCEPT_MAP]->(map:CDIConceptMap)
        MATCH (map)-[:HAS_SOURCE]->(source)
        MATCH (map)-[:HAS_TARGET]->(target)
        RETURN coalesce(c.label, c.ddi_id) AS correspondence, source.label AS source, target.label AS target
        ORDER BY correspondence, source, target
        """
        driver = GraphDatabase.driver(
            os.environ["DDIGRAPH_NEO4J_URI"],
            auth=(os.environ["DDIGRAPH_NEO4J_USER"], os.environ["DDIGRAPH_NEO4J_PASSWORD"]),
        )
        records, _, _ = driver.execute_query(PAIRS, dataset="m16-cdi")
        for row in records:
            print(f"{row['correspondence']}: {row['source']} -> {row['target']}")

        Neo4jLens(driver).purge("m16-cdi")  # ménage : retire le jeu de données du projet
        driver.close()
        ```

        <!-- output -->

        ```text
        Loaded: 85 nodes, 130 relationships
        LFS age groups to broad age groups: 15-24 -> 15-24
        LFS age groups to broad age groups: 25-34 -> 25-54
        LFS age groups to broad age groups: 35-44 -> 25-54
        LFS age groups to broad age groups: 45-54 -> 25-54
        LFS age groups to broad age groups: 55-64 -> 55-64
        LFS age groups to broad age groups: 65 and over -> 65 and over
        isced1997-2011: 0 Pre-primary -> 0 Early childhood education
        isced1997-2011: 1 Primary -> 1 Primary
        isced1997-2011: 2 Lower secondary -> 2 Lower secondary
        isced1997-2011: 3 Upper secondary -> 3 Upper secondary
        isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
        isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
        isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
        ```

    === "Gremlin"

        Un parcours Gremlin. Gremlin stocke la propriété `label` sous le nom
        `ddi_label`, car certains serveurs réservent `label` pour eux-mêmes.
        Les dernières lignes suppriment les sommets que seul ce jeu de
        données détient.

        <!-- runnable: gremlin -->

        ```python
        from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
        from gremlin_python.process.anonymous_traversal import traversal
        from gremlin_python.process.graph_traversal import __

        from ddigraph.backends.gremlin import write_gremlin

        connection = DriverRemoteConnection("ws://localhost:8182/gremlin", "g")
        g = traversal().with_(connection)

        result = write_gremlin(g, "tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi")
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        rows = (
            g.V()
            .has("Dataset", "dataset_id", "m16-cdi")
            .in_("IN_DATASET")
            .hasLabel("CDICorrespondenceTable", "CDIConceptSystemCorrespondence")
            .as_("c")
            .out("HAS_CONCEPT_MAP")
            .project("correspondence", "source", "target")
            .by(__.select("c").coalesce(__.values("ddi_label"), __.values("ddi_id")))
            .by(__.out("HAS_SOURCE").values("ddi_label"))
            .by(__.out("HAS_TARGET").values("ddi_label"))
            .to_list()
        )
        for row in sorted(rows, key=lambda row: (row["correspondence"], row["source"], row["target"])):
            print(f"{row['correspondence']}: {row['source']} -> {row['target']}")

        # Ménage : supprime les sommets que seul ce jeu de données détient, puis son sommet Dataset
        dataset = g.V().has("Dataset", "dataset_id", "m16-cdi")
        dataset.in_("IN_DATASET").where(__.out("IN_DATASET").count().is_(1)).drop().iterate()
        g.V().has("Dataset", "dataset_id", "m16-cdi").drop().iterate()
        connection.close()
        ```

        <!-- output -->

        ```text
        Loaded: 85 nodes, 130 relationships
        LFS age groups to broad age groups: 15-24 -> 15-24
        LFS age groups to broad age groups: 25-34 -> 25-54
        LFS age groups to broad age groups: 35-44 -> 25-54
        LFS age groups to broad age groups: 45-54 -> 25-54
        LFS age groups to broad age groups: 55-64 -> 55-64
        LFS age groups to broad age groups: 65 and over -> 65 and over
        isced1997-2011: 0 Pre-primary -> 0 Early childhood education
        isced1997-2011: 1 Primary -> 1 Primary
        isced1997-2011: 2 Lower secondary -> 2 Lower secondary
        isced1997-2011: 3 Upper secondary -> 3 Upper secondary
        isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
        isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
        isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
        ```

    === "DuckDB"

        Du SQL sur les tables de la lentille SQL, dans une base DuckDB en
        mémoire.

        <!-- runnable -->

        ```python
        import duckdb

        from ddigraph import ir
        from ddigraph.lens.sql import SQLLens

        connection = duckdb.connect()  # une base en mémoire
        lens = SQLLens(connection)
        result = lens.write(
            ir.parse("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi"), dataset_id="m16-cdi"
        )
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        PAIRS = """
        SELECT coalesce(cl.string_value, ci.string_value) AS correspondence,
               sl.string_value AS source, tl.string_value AS target
        FROM ddigraph_memberships AS m
        JOIN ddigraph_labels AS l ON l.key = m.key AND l.flavor = m.flavor
             AND l.type_label IN ('CDICorrespondenceTable', 'CDIConceptSystemCorrespondence')
        LEFT JOIN ddigraph_properties AS cl ON cl.key = m.key AND cl.name = 'label'
        LEFT JOIN ddigraph_properties AS ci ON ci.key = m.key AND ci.name = 'ddi_id'
        JOIN ddigraph_relationships AS hm ON hm.start_key = m.key AND hm.type = 'HAS_CONCEPT_MAP'
        JOIN ddigraph_relationships AS hs ON hs.start_key = hm.end_key AND hs.type = 'HAS_SOURCE'
        JOIN ddigraph_relationships AS ht ON ht.start_key = hm.end_key AND ht.type = 'HAS_TARGET'
        JOIN ddigraph_properties AS sl ON sl.key = hs.end_key AND sl.name = 'label'
        JOIN ddigraph_properties AS tl ON tl.key = ht.end_key AND tl.name = 'label'
        WHERE m.dataset = ?
        ORDER BY correspondence, source, target
        """
        for correspondence, source, target in connection.execute(PAIRS, ["m16-cdi"]).fetchall():
            print(f"{correspondence}: {source} -> {target}")
        ```

        <!-- output -->

        ```text
        Loaded: 85 nodes, 130 relationships
        LFS age groups to broad age groups: 15-24 -> 15-24
        LFS age groups to broad age groups: 25-34 -> 25-54
        LFS age groups to broad age groups: 35-44 -> 25-54
        LFS age groups to broad age groups: 45-54 -> 25-54
        LFS age groups to broad age groups: 55-64 -> 55-64
        LFS age groups to broad age groups: 65 and over -> 65 and over
        isced1997-2011: 0 Pre-primary -> 0 Early childhood education
        isced1997-2011: 1 Primary -> 1 Primary
        isced1997-2011: 2 Lower secondary -> 2 Lower secondary
        isced1997-2011: 3 Upper secondary -> 3 Upper secondary
        isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
        isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
        isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
        ```

    === "Oxigraph"

        Du SPARQL sur le graphe de la lentille RDF, dans un dépôt Oxigraph en
        mémoire.

        <!-- runnable -->

        ```python
        from ddigraph import ir
        from ddigraph.lens.oxigraph import OxigraphLens

        lens = OxigraphLens()  # un dépôt en mémoire
        result = lens.write(
            ir.parse("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi"), dataset_id="m16-cdi"
        )
        print("Loaded:", result.nodes, "nodes,", result.relationships, "relationships")

        PAIRS = """
        PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
        SELECT ?correspondence ?source ?target
        WHERE {
          ?membership a ddigraph:Membership ; ddigraph:dataset "m16-cdi" ; ddigraph:member ?c .
          { ?c a ddigraph:CDICorrespondenceTable } UNION { ?c a ddigraph:CDIConceptSystemCorrespondence }
          ?c ddigraph:ddiId ?id ; ddigraph:hasConceptMap ?map .
          OPTIONAL { ?c rdfs:label ?label }
          ?map ddigraph:hasSource/skos:prefLabel ?source ; ddigraph:hasTarget/skos:prefLabel ?target .
          BIND(STR(COALESCE(?label, ?id)) AS ?correspondence)
        }
        ORDER BY ?correspondence ?source ?target
        """
        for row in lens.store.query(PAIRS):
            print(f"{row['correspondence'].value}: {row['source'].value} -> {row['target'].value}")
        ```

        <!-- output -->

        ```text
        Loaded: 85 nodes, 130 relationships
        LFS age groups to broad age groups: 15-24 -> 15-24
        LFS age groups to broad age groups: 25-34 -> 25-54
        LFS age groups to broad age groups: 35-44 -> 25-54
        LFS age groups to broad age groups: 45-54 -> 25-54
        LFS age groups to broad age groups: 55-64 -> 55-64
        LFS age groups to broad age groups: 65 and over -> 65 and over
        isced1997-2011: 0 Pre-primary -> 0 Early childhood education
        isced1997-2011: 1 Primary -> 1 Primary
        isced1997-2011: 2 Lower secondary -> 2 Lower secondary
        isced1997-2011: 3 Upper secondary -> 3 Upper secondary
        isced1997-2011: 4 Post-secondary non-tertiary -> 4 Post-secondary non-tertiary
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 6 Bachelor's or equivalent
        isced1997-2011: 5A Tertiary, theory-based (first stage) -> 7 Master's or equivalent
        isced1997-2011: 5B Tertiary, practical (first stage) -> 5 Short-cycle tertiary
        isced1997-2011: 6 Advanced research (second stage of tertiary) -> 8 Doctoral or equivalent
        ```

    DDI-CDI a deux sortes de correspondance, une table de correspondance et
    une correspondance de systèmes de concepts. Les deux portent leurs liens
    de concepts par `HAS_CONCEPT_MAP` : une seule requête couvre donc les
    deux. Les liens d'âge relient des concepts, et les liens de la CITE
    relient les catégories que désignent les niveaux : la requête ne nomme
    donc pas le type des extrémités. La table de correspondance n'a pas de
    libellé : la requête se rabat sur son ID.

    Les paires montrent les deux formes que peut prendre un changement.
    Trois groupes d'âge fusionnent en `25-54`, et le niveau `5A` se divise
    en Bachelor's et Master's. Un utilisateur qui compare des données en
    CITE 1997 et en CITE 2011 doit connaître cette division : un ancien
    niveau ne peut pas être ramené à un seul nouveau niveau.

**Exercice 9 (O4, O5).** Exportez le fichier en Turtle et vérifiez-le avec
les formes SHACL de CDI. Utilisez ensuite des termes XKOS et SKOS seulement
pour compter les correspondances et leurs paires de concepts, et pour
trouver tout lien de concepts sans source ou sans cible. Écrivez les trois
lignes de votre rapport à partir des résultats.

Résultat attendu :

```text
Triples: 2215
Shapes: cdi (2215 triples)
Shapes result: conforms
Correspondences: 2, concept pairs: 15
Concept maps missing an end: 0
```

??? success "Réponse"
    L'export et sa vérification :

    <!-- runnable -->

    ```bash
    ddigraph export tests/fixtures/lfs_correspondence.xml --format turtle -o cdi.ttl --dataset-id m16-cdi 2> /dev/null | tail -n 1
    ddigraph validate cdi.ttl --flavor cdi 2> /dev/null | tail -n 2
    ```

    <!-- output -->

    ```text
    Triples: 2215
    Shapes: cdi (2215 triples)
    Shapes result: conforms
    ```

    Les requêtes XKOS :

    <!-- runnable -->

    ```python
    from ddigraph import iter_graph
    from ddigraph.rdf.writer import build_graph

    graph = build_graph(iter_graph("tests/fixtures/lfs_correspondence.xml", dataset_id="m16-cdi"))

    # Termes XKOS et SKOS seulement : tout outil qui lit XKOS peut les exécuter
    PAIRS = """
    PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
    PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
    SELECT (COUNT(DISTINCT ?correspondence) AS ?correspondences) (COUNT(?map) AS ?pairs) WHERE {
      ?correspondence a xkos:Correspondence ; xkos:madeOf ?map .
      ?map xkos:sourceConcept/skos:prefLabel ?source ; xkos:targetConcept/skos:prefLabel ?target .
    }
    """
    INCOMPLETE = """
    PREFIX xkos: <http://rdf-vocabulary.ddialliance.org/xkos#>
    SELECT (COUNT(?map) AS ?missing) WHERE {
      ?map a xkos:ConceptAssociation .
      FILTER NOT EXISTS { ?map xkos:sourceConcept ?source ; xkos:targetConcept ?target }
    }
    """
    for row in graph.query(PAIRS):
        print(f"Correspondences: {row.correspondences}, concept pairs: {row.pairs}")
    for row in graph.query(INCOMPLETE):
        print(f"Concept maps missing an end: {row.missing}")
    ```

    <!-- output -->

    ```text
    Correspondences: 2, concept pairs: 15
    Concept maps missing an end: 0
    ```

    Un rapport tiré de ces résultats :

    1. Le fichier passe le XSD et les formes de CDI, et les 130 références
       sont résolues.
    2. L'export XKOS passe les formes de CDI, et contient 2
       correspondances avec 15 paires de concepts.
    3. Aucun lien de concepts ne manque de source ou de cible : chaque
       ancien groupe d'âge et chaque niveau de la CITE 1997 peut être suivi
       jusqu'à son nouveau groupe ou niveau. Le niveau `5A` correspond à
       deux niveaux, ce que les utilisateurs doivent savoir.

---

## Présenter votre projet

**(O5)** Terminez par une présentation de cinq minutes à votre groupe, ou par
une note d'une page si vous travaillez seul. Suivez cet ordre :

1. **Le fichier et ses lecteurs** (30 secondes) : ce que contient le
   fichier, et qui utilisera le graphe.
2. **Le plan** (1 minute) : votre tableau des étapes.
3. **La preuve** (1 minute) : lancez en direct votre vérification et votre
   étape d'exploration, sur votre système.
4. **Deux choix de conception** (2 minutes) : pour chacun, ce que vous avez
   choisi, l'option écartée, et pourquoi.
5. **Une chose que vous changeriez** la prochaine fois (30 secondes).

Des choix qui méritent d'être défendus :

- Lecture tolérante ou stricte pour ce fichier ([module 13](module-13-big-broken-untrusted.md)).
- Quel système, et pourquoi il convient aux personnes qui interrogeront le
  graphe.
- Si un échec XSD arrête le chargement, ou va dans le rapport.
- `--resolve exact` ou `fail`, et ce que chacun fait d'une référence sans
  cible.
- Quelles vérifications le rapport exécute, et lesquelles il laisse à une
  personne.

---

## Grille d'évaluation

Notez votre travail, ou celui d'un partenaire. Le maximum est de 100 points.

| Critère | Objectif | Modules | Points |
| --- | --- | --- | ---: |
| Un plan, écrit avant le code, avec chaque étape, sa commande et ce qu'elle prouve | O1 | 3, 12 | 15 |
| Les vérifications s'exécutent dans le bon ordre, avant tout chargement, et chaque résultat est expliqué | O2 | 3, 6, 13 | 20 |
| Le graphe est chargé sous l'identifiant de jeu de données du parcours, et l'étape d'exploration donne les lignes attendues | O3 | 5, 7, 10 | 20 |
| Parcours B et C : l'export passe SHACL, et une requête sur des termes publiés le lit. Parcours A : le rapport lit le graphe lui-même, pas seulement les comptes | O4 | 6, 8, 9 | 15 |
| Un rapport de qualité qui énonce des faits sur lesquels un lecteur peut agir | O5 | 6, 11 | 15 |
| Une présentation de cinq minutes qui défend deux choix de conception face aux options écartées | O5 | Tous | 15 |

**Barème :**

- **90 à 100 :** vous savez faire passer un fichier DDI d'un premier coup
  d'œil à un graphe fiable dans votre système, et expliquer chaque étape.
- **70 à 89 :** bien. Revoyez les modules indiqués à côté des lignes où
  vous avez perdu des points.
- **50 à 69 :** refaites les exercices des modules indiqués à côté de vos
  lignes les plus faibles, puis reprenez le parcours.
- **Moins de 50 :** recommencez avec le parcours A, une étape à la fois.

---

## Quiz

???+ question "Question 1 (O1) : Pourquoi le plan place-t-il les vérifications avant le chargement ?"
    **A.** Parce qu'un chargement ne peut pas s'exécuter sur un fichier qui échoue au XSD.

    **B.** Parce qu'une vérification ne coûte rien à défaire, alors qu'un chargement avec `--replace` purge d'abord le jeu de données.

    **C.** Parce que les vérifications sont plus rapides.

    **D.** Parce que ddigraph refuse de charger un fichier jamais prévisualisé.

    ??? success "Réponse"
        **B.** Un essai à blanc et une validation ne changent rien. Un
        chargement écrit, et avec `--replace` il purge d'abord l'ancien jeu
        de données. A est tentante, mais fausse : `ddigraph load` ne vérifie
        le XSD que si vous passez `--validate`, comme l'explique le
        [module 6](module-06-validation.md). C'est pourquoi le rapport doit
        dire si le fichier est valide.

???+ question "Question 2 (O2) : Le fichier d'un partenaire échoue au XSD, et pourtant ddigraph le charge. Que doit faire le rapport ?"
    **A.** Laisser le XSD de côté : le chargement a marché.

    **B.** Refuser le fichier : un fichier invalide n'a pas de graphe.

    **C.** Donner le résultat XSD et son premier problème, à côté de ce que contient le graphe, pour que le lecteur juge les deux.

    **D.** Corriger le fichier dans le graphe.

    ??? success "Réponse"
        **C.** La validité et le contenu sont deux faits distincts, et un
        lecteur a besoin des deux. A cache un vrai problème. B jette un
        graphe utilisable : un fichier peut échouer au XSD à cause de son
        style, par exemple des ID écrits en attributs, sans qu'aucune donnée
        ne manque.

???+ question "Question 3 (O3) : Votre parcours Gremlin n'affiche aucun libellé, alors que la requête Neo4j le fait. Quelle est la cause probable ?"
    **A.** Le chargement Gremlin a échoué.

    **B.** Gremlin stocke la propriété `label` sous le nom `ddi_label` : `values("label")` ne trouve donc rien.

    **C.** Gremlin n'a aucun libellé.

    **D.** L'identifiant du jeu de données est faux.

    ??? success "Réponse"
        **B.** Certains serveurs Gremlin réservent `label` au libellé propre
        du sommet : ddigraph écrit donc le libellé DDI sous `ddi_label`. A
        et D ne donneraient aucune ligne, pas des lignes aux libellés vides.

???+ question "Question 4 (O4) : Pourquoi interroger l'export avec des termes DISCO, SKOS et XKOS, et pas seulement ceux de ddigraph ?"
    **A.** Parce que les termes de ddigraph ne sont pas dans l'export.

    **B.** Parce que des outils qui ignorent tout de ddigraph lisent les termes publiés : la requête prouve que d'autres peuvent utiliser vos données.

    **C.** Parce que SHACL en a besoin.

    **D.** Parce que SPARQL refuse les autres préfixes.

    ??? success "Réponse"
        **B.** L'export porte les deux : la classe ou la propriété publiée
        pour n'importe quel outil, et celle de ddigraph pour que ddigraph
        puisse la relire. A est faux : les termes `ddigraph:` y sont aussi.
        Une requête sur les termes publiés est celle qu'écrirait un
        partenaire.

???+ question "Question 5 (O5) : Un collègue dit que votre rapport devrait simplement dire « le fichier est correct ». Qu'est-ce qui ne va pas ?"
    **A.** Rien : un rapport court est un bon rapport.

    **B.** Il ne donne au lecteur rien à vérifier ni sur quoi agir : aucun compte, aucune vérification en échec, aucune liste de ce qui manque.

    **C.** Il est trop familier pour un catalogue.

    **D.** Les rapports doivent être en Markdown.

    ??? success "Réponse"
        **B.** Un bon rapport énonce des faits avec leur source : le
        résultat XSD, les comptes, les conflits, et les éléments à qui il
        manque quelque chose. Le lecteur peut alors s'y fier, ou le
        vérifier. C porte sur le ton ; le vrai problème est qu'il n'y a rien
        à vérifier.

---

## Vérifiez vos acquis

- [ ] Je sais planifier une chaîne de traitement ddigraph pour un fichier, avec chaque étape, ce qu'elle prouve et ce que je vais remettre. (O1)
- [ ] Je sais vérifier un fichier avant de le charger, avec un aperçu, une validation XSD et un essai à blanc, et expliquer chaque résultat. (O2)
- [ ] Je sais charger le graphe dans mon système et suivre les chemins dont mon parcours a besoin. (O3)
- [ ] Je sais exporter le graphe en données liées et le vérifier avec SHACL et avec une requête sur des termes publiés. (O4)
- [ ] Je sais rédiger un court rapport de qualité, et défendre deux choix de conception face aux options écartées. (O5)

---

Suivant : [Module 17 : Neo4j en profondeur](module-17-neo4j-in-depth.md)
