---
description: >-
  Module 6 du cours ddigraph : vérifier un fichier DDI par rapport à son XSD
  officiel avant de lui faire confiance, vérifier le graphe obtenu par
  rapport à des formes SHACL après, et voir pourquoi la variante compte.
---

# Module 6 : Prouver que c'est juste : XSD et SHACL

!!! info "Objectifs d'apprentissage"
    À la fin de ce module, vous saurez :

    - **O1.** Vérifier un fichier DDI par rapport à son XSD officiel avec `ddigraph validate`, et lire sa variante, son schéma, ses problèmes et son code de sortie.
    - **O2.** Lancer la même vérification XSD depuis Python avec `ddigraph.validation.validate`, et employer son résultat dans un script.
    - **O3.** Écrire des formes SHACL avec `ddigraph shapes`, et vérifier un export RDF par rapport à elles avec pyshacl ou `ddigraph validate`.
    - **O4.** Expliquer pourquoi `--flavor` compte quand on vérifie un graphe par rapport aux formes.
    - **O5.** Dire quelle vérification répond à quelle question : le XSD pour le fichier lu, SHACL pour le graphe produit.

**Prérequis :** [Module 5](module-05-query-in-memory.md)

**Durée :** 45 min en autonomie / 60 min avec instructeur.

**Besoins :** Aucun serveur. La partie SHACL demande l'extra `shacl` : `pip install "ddigraph[shacl]"`.

**Nouveau dans ce module :** `ddigraph validate`, `ddigraph.validation.validate`, `validate_shapes`, `ddigraph shapes`, `shapes_graph`, `ddigraph export`, pyshacl, `--flavor`, `--shapes`

---

## 1. Deux questions, deux outils

Il y a deux moments où « est-ce juste ? » mérite d'être posé, et ils
demandent des outils différents.

- **Avant de charger.** Ce fichier est-il du DDI valide ? C'est une
  question sur le XML. La réponse vient du **XSD**, le schéma XML que
  publie la DDI Alliance pour chaque variante et chaque version. Un schéma
  dit quels éléments peuvent apparaître, où, et combien de fois.
- **Après avoir bâti le graphe.** Le graphe a-t-il les classes et les
  propriétés qu'il promet ? C'est une question sur le graphe. La réponse
  vient de **formes SHACL**. SHACL est un langage du W3C qui décrit à quoi
  doit ressembler un graphe RDF.

L'une ne remplace pas l'autre. Un fichier DDI valide peut quand même
donner un graphe faux si le convertisseur a un bogue. Un graphe parfait
peut venir d'un fichier qui n'a jamais suivi le schéma.

---

## 2. Avant : le XSD

ddigraph fournit les schémas officiels : Codebook 2.6, Lifecycle 3.1 à 3.3
et CDI 1.0. `ddigraph validate` choisit le bon tout seul. Vérifiez le
fichier DDI-L de l'Enquête sur la population active :

<!-- runnable -->

```bash
ddigraph validate tests/fixtures/lfs_lifecycle.xml
```

Résultat attendu (vos chemins seront différents) :

<!-- output -->

```text
File:   .../tests/fixtures/lfs_lifecycle.xml
Flavor: lifecycle 3.3
Schema: .../schemas/ddi/v3_3/instance_3_3.xsd
Result: valid
```

- **Variante et version.** La variante vient de l'élément racine, comme au
  module 1. La version, `3.3`, vient des espaces de noms que déclare le
  fichier, comme `ddi:datacollection:3_3`. Vérifier un fichier 3.3 par
  rapport au schéma 3.1 donnerait une page d'absurdités : ddigraph ne vous
  laisse donc pas ce choix.
- **Résultat.** Le fichier suit le schéma : la commande sort donc avec 0.

Un fichier qui enfreint le schéma reçoit une liste de problèmes.
`fragment_instance.xml` est un petit fichier de test, fait pour enfreindre
le schéma DDI 3.3. Ce n'est pas une vraie enquête :

<!-- runnable -->

```bash
ddigraph validate tests/fixtures/fragment_instance.xml --max-issues 3 || echo "exit code $?"
```

Résultat attendu :

<!-- output -->

```text
File:   .../tests/fixtures/fragment_instance.xml
Flavor: lifecycle 3.3
Schema: .../schemas/ddi/v3_3/instance_3_3.xsd
Result: invalid (22 issue(s), showing 3)
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'id': The attribute 'id' is not allowed.
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'agency': The attribute 'agency' is not allowed.
  line 8: Element '{ddi:datacollection:3_3}Instrument', attribute 'version': The attribute 'version' is not allowed.
exit code 1
```

- **Problèmes.** Chaque problème donne une ligne et le message du schéma.
  En DDI 3.3, l'agence, l'ID et la version sont des éléments enfants, pas
  des attributs : le schéma refuse donc ces trois attributs. La ligne du
  résultat compte tous les problèmes, 22 ici ; `--max-issues 3` montre les
  trois premiers, et `0` les montre tous.
- **Code de sortie.** La commande sort avec 1 quand le fichier est
  invalide, et 0 quand il est valide. Le `|| echo` l'affiche. Une
  vérification dans un script de construction tient donc en une ligne :
  `ddigraph validate survey.xml || exit 1`.

!!! warning "Les fichiers de test échouent exprès"
    Les quatre fichiers de l'enquête, `lfs_*.xml`, sont valides. La plupart
    des autres fichiers de `tests/fixtures/` échouent au XSD. Ce sont des
    fichiers de test, écrits pour tester les lecteurs, pas pour suivre le
    schéma.

    Une bonne part du DDI publié est dans le même cas : il se lit, il se
    charge, et il ne valide pas strictement. C'est pourquoi
    `ddigraph load` ne vérifie pas le XSD sauf si vous le demandez.
    Refuser des fichiers qui fonctionnent rendrait l'outil moins utile.
    Demandez-le avec `ddigraph load survey.xml --validate`, qui refuse un
    fichier non conforme.

---

## 3. La même vérification depuis Python

`ddigraph.validation.validate` renvoie le résultat sous forme d'objet : un
script peut donc agir dessus. Ici, il vérifie le fichier de test de la
section 2 :

<!-- runnable -->

```python
from ddigraph.validation import validate

result = validate("tests/fixtures/fragment_instance.xml", max_issues=1)

print("valid:  ", result.valid)
print("flavor: ", result.flavor, result.version)
print("schema: ", result.schema.name)
for issue in result.issues:
    print("issue:  ", issue.line, issue.message)
```

Résultat attendu :

<!-- output -->

```text
valid:   False
flavor:  lifecycle 3_3
schema:  instance_3_3.xsd
issue:   8 Element '{ddi:datacollection:3_3}Instrument', attribute 'id': The attribute 'id' is not allowed.
```

`result.valid` est un booléen. `result.issues` est une liste de problèmes,
chacun avec une `line` et un `message`. `max_issues=1` ne garde que le
premier : un fichier invalide peut en donner des milliers, et un seul
suffit pour dire « non ».

---

## 4. Après : SHACL

Une **forme** (*shape*) dit ce que doivent contenir les nœuds d'une classe.
ddigraph écrit ses formes à partir de la même correspondance qui donne le
schéma Neo4j et le vocabulaire RDF : les formes ne peuvent donc pas
s'écarter de ce qu'écrit l'export. Écrivez-les dans un fichier, pour
n'importe quel outil SHACL :

<!-- runnable -->

```bash
ddigraph shapes -o shapes.ttl --flavor lifecycle
```

Résultat attendu :

<!-- output -->

```text
Wrote shapes.ttl
Flavor: lifecycle
Triples: 19095
```

SHACL vérifie du **RDF**, le format de graphe du web de données, que
présente le [module 8](module-08-linked-data.md). `ddigraph export` écrit un
fichier DDI en RDF, ici dans la syntaxe Turtle. Puis `ddigraph validate`
vérifie un fichier RDF par rapport aux formes :

<!-- runnable -->

```bash
ddigraph export tests/fixtures/lfs_lifecycle.xml --format turtle -o survey.ttl
ddigraph validate survey.ttl --flavor lifecycle
```

Résultat attendu :

<!-- output -->

```text
Wrote survey.ttl
Format: turtle
Nodes: 87  Relationships: 108
Triples: 2106
File:   .../survey.ttl
Shapes: lifecycle (2106 triples)
Shapes result: conforms
```

Le graphe est **conforme** : il a la forme qu'il promet. Ici, les deux
vérifications concordent, puisque le fichier de l'enquête a aussi passé le
XSD à la section 2. Ce n'est pas obligé. Les deux vérifications répondent à
des questions différentes, et le lecteur est tolérant : il lit un fichier
qui s'écarte du schéma et bâtit quand même un graphe bien formé. Exportez
le fichier de test de la section 2 : son graphe est conforme lui aussi.
L'exercice 1 examine un cas de ce genre.

N'importe quel outil SHACL peut faire la vérification. La voici avec
pyshacl, le validateur SHACL de Python, et les mêmes formes, tirées de
`shapes_graph` :

<!-- runnable -->

```python
import pyshacl
import rdflib

import ddigraph
from ddigraph.rdf.shacl import shapes_graph

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")

data = rdflib.Graph().parse("survey.ttl", format="turtle")
conforms, _report, _text = pyshacl.validate(data, shacl_graph=shapes_graph(flavor="lifecycle"))
print("conforms:", conforms)
```

Résultat attendu :

<!-- output -->

```text
conforms: True
```

---

## 5. Ce que vérifient les formes

Il y a une forme pour chaque type de chaque variante, comme le
`QuestionItem` de Lifecycle. Elle s'applique à chaque nœud de cette classe,
et vérifie :

- **La clé.** Chaque nœud a exactement une `ddigraph:key`.
- **Une valeur.** Chaque propriété a au plus une valeur. Un texte a au
  plus une valeur par langue, et au plus une sans langue.
- **Le type de la valeur.** Une chaîne, un nombre ou un booléen, comme le
  dit la correspondance. Un texte peut porter une étiquette de langue.
- **Les propriétés obligatoires.** Une propriété que la correspondance
  exige doit être là, comme l'agence, l'ID et la version d'un nœud
  Lifecycle. Un nœud provisoire, qui porte `ddigraph:unresolvedReason`, en est
  dispensé : il ne contient que ce que disait la référence.
- **Le nœud `Dataset`.** Il a une `ddigraph:source` et une
  `ddigraph:flavor`.

Les formes ne vérifient pas vers quoi pointe une relation. Pour voir un
échec, cassez un export exprès, comme pourrait le faire un convertisseur
défaillant. Ce code retire la clé de la question `WORK`, et lui donne un
second nom, `WORKED` :

<!-- runnable -->

```python
import pyshacl
import rdflib

import ddigraph
from ddigraph.rdf.shacl import shapes_graph
from ddigraph.rdf.vocabulary import DDIGRAPH

ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")
data = rdflib.Graph().parse("survey.ttl", format="turtle")

question = rdflib.URIRef("urn:ddi:example.nso:q-work:1")
data.remove((question, rdflib.URIRef(DDIGRAPH + "key"), None))
data.add((question, rdflib.URIRef(DDIGRAPH + "name"), rdflib.Literal("WORKED")))

conforms, report, _text = pyshacl.validate(data, shacl_graph=shapes_graph(flavor="lifecycle"))
print("conforms:", conforms)
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
for message in sorted(str(m) for m in report.objects(None, SH.resultMessage)):
    print(" ", message)
```

Résultat attendu :

<!-- output -->

```text
conforms: False
  Less than 1 values on <urn:ddi:example.nso:q-work:1>->ddigraph:key
```

Chaque message nomme le nœud, la propriété et la règle enfreinte.
`ddigraph validate` signale les deux mêmes résultats pour un tel fichier,
et sort avec 1.

---

## 6. Pourquoi `--flavor` compte

Codebook et Lifecycle partagent 21 noms de types, comme `Category`,
`CodeList` et `QuestionItem`, et leur donnent des règles différentes. Un
nœud Lifecycle doit avoir une agence, un ID et une version. Un nœud
Codebook, non.

`ddigraph validate` ne peut pas lire la variante dans un fichier RDF. Sans
`--flavor`, il emploie les formes des trois variantes, et un nœud d'un type
partagé passe s'il correspond à la forme de *l'une ou l'autre* variante.
C'est une vérification plus lâche. `validate_shapes` montre la différence
sur l'export du dictionnaire de codes de l'enquête :

<!-- runnable -->

```python
import ddigraph
from ddigraph.validation import validate_shapes

ddigraph.export("tests/fixtures/lfs_codebook.xml", "codebook.ttl", format="turtle")

for flavor in (None, "codebook", "lifecycle"):
    result = validate_shapes("codebook.ttl", flavor=flavor)
    print(f"{flavor or 'all flavors':12} conforms={result.valid} results={result.total}")
```

Résultat attendu :

<!-- output -->

```text
all flavors  conforms=True results=0
codebook     conforms=True results=0
lifecycle    conforms=False results=109
```

L'export est du Codebook correct : il passe les formes de sa propre
variante. Avec les formes Lifecycle, 109 résultats disent que 39 de ses
nœuds, comme ses catégories, ses concepts et ses variables, n'ont pas
l'agence, l'ID ou la version qu'exige un nœud Lifecycle. Supposez
maintenant que ce graphe devait être du Lifecycle. La vérification sans
variante dirait quand même « conforme », et laisserait passer ces 109
problèmes. Donnez la variante du fichier, et la vérification
est aussi stricte qu'elle doit l'être.

Vous avez déjà rencontré ce conflit au module 3 : DDI-CDI l'évite en
plaçant `CDI` devant chaque nom de type.

Pour un fichier XML DDI, `--shapes` fait les deux vérifications d'un coup.
Il bâtit le graphe, comme le ferait `ddigraph export`, et emploie la
variante détectée :

<!-- runnable -->

```bash
ddigraph validate tests/fixtures/lfs_codebook.xml --shapes
```

Résultat attendu :

<!-- output -->

```text
File:   .../tests/fixtures/lfs_codebook.xml
Flavor: codebook
Schema: .../schemas/ddi-c/codebook.xsd
Result: valid
Shapes: codebook (1343 triples)
Shapes result: conforms
```

Le fichier suit le schéma, et son graphe a la bonne forme. Les deux
vérifications réussissent : la commande sort donc avec 0, et une étape de
construction continue. La [référence de la CLI](../reference/cli.md#valider-contre-le-xsd)
décrit chaque option.

---

## Exercices

!!! example "Mise en situation"
    Votre archive reçoit des fichiers DDI de partenaires, et veut une
    vérification avant que chaque fichier n'entre au catalogue. Vous
    essayez les deux vérifications sur quelques fichiers, et décidez de ce
    que chacune peut vous apprendre.

**Exercice 1 (O1, O5).** `tests/fixtures/cdi_sample.xml` est un petit
fichier de test, pas une enquête, fait avec un espace de noms inhabituel.
Vérifiez-le par rapport à son XSD. Puis exportez-le en Turtle dans
`cdi.ttl`, et vérifiez l'export par rapport aux formes CDI. Les deux
vérifications concordent-elles ? Qu'est-ce que cela vous apprend ?

Résultat attendu : le résultat XSD, puis le résultat SHACL.

??? success "Réponse"
    <!-- runnable -->

    ```bash
    ddigraph validate tests/fixtures/cdi_sample.xml || echo "exit code $?"
    ddigraph export tests/fixtures/cdi_sample.xml --format turtle -o cdi.ttl
    ddigraph validate cdi.ttl --flavor cdi
    ```

    <!-- output -->

    ```text
    File:   .../tests/fixtures/cdi_sample.xml
    Flavor: cdi
    Schema: .../schemas/ddi-cdi/xml-schema/ddi-cdi.xsd
    Result: invalid (1 issue(s))
      line 10: Element '{http://ddi-cdi/1.0}Wrapper': No matching global declaration available for the validation root.
    exit code 1
    Wrote cdi.ttl
    Format: turtle
    Nodes: 9  Relationships: 3
    Triples: 149
    File:   .../cdi.ttl
    Shapes: cdi (149 triples)
    Shapes result: conforms
    ```

    Elles ne concordent pas : le XSD dit non, SHACL dit oui. Le fichier
    déclare l'espace de noms `http://ddi-cdi/1.0`, qui n'est pas celui du
    schéma publié : le schéma n'a donc rien à associer à son élément
    racine. Le lecteur ne s'en soucie pas, et bâtit un graphe correct. Un
    désaccord de ce genre désigne le *fichier d'entrée*, pas ce que vous
    en avez tiré.

**Exercice 2 (O2).** Écrivez un script qui vérifie chaque fichier XML de
`tests/fixtures/` par rapport à son XSD, et affiche son nom puis `valid` ou
`invalid`, dans l'ordre des noms.

Résultat attendu :

```text
cdi_correspondence.xml invalid
cdi_inherited_endpoints.xml invalid
cdi_sample.xml invalid
cdi_valid_minimal.xml valid
codebook_sample.xml invalid
fragment_instance.xml invalid
ir_cdi_valid.xml valid
lfs_cdi.xml valid
lfs_codebook.xml valid
lfs_correspondence.xml valid
lfs_lifecycle.xml valid
reusable_fragments.xml invalid
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    from pathlib import Path

    from ddigraph.validation import validate

    for path in sorted(Path("tests/fixtures").glob("*.xml")):
        result = validate(path, max_issues=1)
        print(path.name, "valid" if result.valid else "invalid")
    ```

    <!-- output -->

    ```text
    cdi_correspondence.xml invalid
    cdi_inherited_endpoints.xml invalid
    cdi_sample.xml invalid
    cdi_valid_minimal.xml valid
    codebook_sample.xml invalid
    fragment_instance.xml invalid
    ir_cdi_valid.xml valid
    lfs_cdi.xml valid
    lfs_codebook.xml valid
    lfs_correspondence.xml valid
    lfs_lifecycle.xml valid
    reusable_fragments.xml invalid
    ```

    `max_issues=1` arrête le décompte après le premier problème : pour
    trier les fichiers en valides et invalides, un seul suffit. Les quatre
    fichiers de l'enquête passent, ainsi que deux fichiers de test CDI. Les
    autres fichiers de test échouent exprès, comme le disait la section 2.

**Exercice 3 (O3).** Exportez `tests/fixtures/lfs_lifecycle.xml` en Turtle.
Retirez la version de la liste de codes « Highest level of education »
(`owl:versionInfo` sur `urn:ddi:example.nso:cl-education:1`), enregistrez
le graphe sous `broken.ttl`, et vérifiez-le par rapport aux formes
Lifecycle. Affichez s'il est conforme, combien il y a de résultats, et le
nœud et la contrainte de chacun.

Résultat attendu :

```text
conforms: False results: 1
urn:ddi:example.nso:cl-education:1 OrConstraintComponent
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import rdflib

    import ddigraph
    from ddigraph.validation import validate_shapes

    ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")
    data = rdflib.Graph().parse("survey.ttl", format="turtle")
    code_list = rdflib.URIRef("urn:ddi:example.nso:cl-education:1")
    data.remove((code_list, rdflib.OWL.versionInfo, None))
    data.serialize("broken.ttl", format="turtle")

    result = validate_shapes("broken.ttl", flavor="lifecycle")
    print("conforms:", result.valid, "results:", result.total)
    for issue in result.issues:
        print(issue.focus_node, issue.constraint)
    ```

    <!-- output -->

    ```text
    conforms: False results: 1
    urn:ddi:example.nso:cl-education:1 OrConstraintComponent
    ```

    Une propriété obligatoire s'écrit comme un « ou » : le nœud doit avoir
    la version, *ou* être un nœud provisoire avec une `unresolvedReason`. Ce
    nœud n'est ni l'un ni l'autre : le « ou » échoue donc. Le message
    complet énumère les deux choix.

**Exercice 4 (O4).** Exportez `tests/fixtures/lfs_lifecycle.xml`, un
fichier Lifecycle correct, et vérifiez l'export par rapport aux formes
Codebook, puis aux formes Lifecycle. Affichez la variante, la conformité
et le nombre de résultats. À quel résultat vous fiez-vous ?

Résultat attendu :

```text
codebook   conforms=False results=51
lifecycle  conforms=True results=0
```

??? success "Réponse"
    <!-- runnable -->

    ```python
    import ddigraph
    from ddigraph.validation import validate_shapes

    ddigraph.export("tests/fixtures/lfs_lifecycle.xml", "survey.ttl", format="turtle")

    for flavor in ("codebook", "lifecycle"):
        result = validate_shapes("survey.ttl", flavor=flavor)
        print(f"{flavor:10} conforms={result.valid} results={result.total}")
    ```

    <!-- output -->

    ```text
    codebook   conforms=False results=51
    lifecycle  conforms=True results=0
    ```

    Fiez-vous au résultat Lifecycle : il emploie la variante du fichier.
    Les formes Codebook attendent un `dataset_id` sur chaque `Category`,
    `CodeList`, `Concept`, `QuestionItem`, `Universe` et `Variable`, parce
    que les ID Codebook sont limités à un jeu de données. Un nœud DDI-L a
    un URN à la place. La mauvaise variante déclenche donc 51 fausses
    alertes, une pour chaque nœud de ces six types : 23 catégories, 6
    listes de codes, 5 concepts, 8 questions, 2 univers et 7 variables.

---

## Quiz

???+ question "Question 1 (O1) : Dans un script de construction, `ddigraph validate survey.xml` trouve deux problèmes. Que se passe-t-il ensuite ?"
    **A.** Rien : la commande se contente d'afficher les problèmes.

    **B.** Elle sort avec le code 1 : une étape comme `ddigraph validate survey.xml || exit 1` arrête donc la construction.

    **C.** Elle corrige le fichier.

    **D.** Elle charge quand même le fichier dans Neo4j.

    ??? success "Réponse"
        **B.** Le code de sortie vaut 1 pour un fichier invalide et 0 pour
        un fichier valide : c'est tout ce qu'il faut à une étape de
        construction. La commande ne modifie jamais le fichier (C).

???+ question "Question 2 (O5) : Le fichier d'un partenaire contient une faute dans un nom d'élément, `<r:Agnecy>`. Quelle vérification la détecte ?"
    **A.** Le XSD, parce que le schéma n'autorise pas cet élément à cet endroit.

    **B.** SHACL, parce que l'agence est une propriété obligatoire.

    **C.** Aucune : ddigraph corrige les fautes de frappe.

    **D.** Les deux, de la même façon.

    ??? success "Réponse"
        **A.** Un élément erroné est une question sur le XML : c'est le
        schéma qui y répond. B est tentant, mais SHACL ne voit que le
        graphe, jamais le XML : il ne peut pas désigner l'élément mal
        écrit.

???+ question "Question 3 (O5) : Un bogue dans un convertisseur écrit un nœud sans `ddigraph:key`. Quelle vérification le détecte ?"
    **A.** Le XSD du fichier source.

    **B.** Les formes SHACL, qui exigent exactement une clé sur chaque nœud.

    **C.** `ddigraph detect`.

    **D.** Aucune : les clés sont facultatives.

    ??? success "Réponse"
        **B.** Le fichier source peut être parfait alors que le graphe est
        faux. Seule une vérification du graphe voit ce qu'a produit le
        convertisseur.

???+ question "Question 4 (O1) : Pourquoi `ddigraph load` ne vérifie-t-il pas le XSD, sauf avec `--validate` ?"
    **A.** La vérification est trop lente pour servir.

    **B.** Beaucoup de DDI réel se lit et se charge bien sans suivre strictement le schéma, et le refuser n'aiderait personne.

    **C.** Les schémas ne sont pas fournis avec ddigraph.

    **D.** Neo4j vérifie lui-même le XSD.

    ??? success "Réponse"
        **B.** C'est vous qui choisissez quand être strict. Les schémas
        sont bien fournis avec ddigraph (C) : `ddigraph validate` les
        emploie.

???+ question "Question 5 (O4) : Un export Codebook passe sans `--flavor`, et échoue avec `--flavor lifecycle`. Que faut-il en conclure ?"
    **A.** L'export est cassé.

    **B.** Rien d'utile : vérifiez-le avec `--flavor codebook`, sa propre variante.

    **C.** Le XSD est faux.

    **D.** N'employez jamais de variante, puisque l'export passe sans.

    ??? success "Réponse"
        **B.** Les formes Lifecycle attendent une agence, un ID et une
        version que les nœuds Codebook n'ont pas à avoir. Sans variante,
        un type partagé passe s'il correspond à la forme de l'une
        quelconque des variantes, ce qui est plus lâche (D). La variante
        du fichier donne la bonne vérification.

???+ question "Question 6 (O3) : Qu'écrit `ddigraph shapes -o shapes.ttl --flavor lifecycle` ?"
    **A.** Le XSD de Lifecycle.

    **B.** Des formes SHACL en Turtle, tirées de la correspondance de ddigraph, que tout outil SHACL peut employer.

    **C.** Un export RDF d'un fichier DDI.

    **D.** Un rapport des problèmes d'un fichier.

    ??? success "Réponse"
        **B.** Les formes sont elles-mêmes un graphe. Passez-les à
        pyshacl, ou à un autre outil SHACL, pour vérifier un export. C est
        ce qu'écrit `ddigraph export`.

???+ question "Question 7 (O2) : `validate(path, max_issues=1)` renvoie un seul problème. Le fichier n'a-t-il qu'un seul défaut ?"
    **A.** Oui : `issues` liste tous les problèmes.

    **B.** Pas forcément : `max_issues=1` ne garde que le premier.

    **C.** Non : il en a toujours au moins deux.

    **D.** Oui, parce que le fichier est valide.

    ??? success "Réponse"
        **B.** `max_issues` plafonne la liste. Employez `max_issues=0` pour
        les garder tous. Un fichier qui a un problème est invalide (D) :
        `result.valid` vaut `False`.

---

## Vérifiez vos acquis

- [ ] Je sais vérifier un fichier DDI par rapport à son XSD avec `ddigraph validate`, et lire sa variante, son schéma, ses problèmes et son code de sortie. (O1)
- [ ] Je sais lancer la vérification XSD depuis Python avec `ddigraph.validation.validate` et employer son résultat. (O2)
- [ ] Je sais écrire des formes SHACL avec `ddigraph shapes`, et vérifier un export avec pyshacl ou `ddigraph validate`. (O3)
- [ ] Je sais expliquer pourquoi `--flavor` compte quand on vérifie un graphe par rapport aux formes. (O4)
- [ ] Je sais dire quelle vérification répond à quelle question : le XSD pour le fichier, SHACL pour le graphe. (O5)

---

Suivant : [Module 7 : Votre première base de données graphe : Neo4j](module-07-first-database.md)
