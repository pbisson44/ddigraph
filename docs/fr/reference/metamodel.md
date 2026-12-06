---
description: >-
  Les fichiers du métamodèle : ce que contiennent les modèles DDI officiels, dans un
  sous-ensemble de LinkML, et comment les reconstruire et les vérifier.
---

# Métamodèle

Le métamodèle dit ce que contiennent les modèles DDI officiels. C'est un fichier YAML par
variante, dans `src/ddigraph/mm/model/`. `scripts/build_metamodel.py` écrit ces fichiers à
partir des XSD fournis. Pour DDI-CDI, il lit aussi l'ontologie OWL.

Le reste de ddigraph lit ces fichiers, et non les XSD. Le générateur de code en tire les
tables de `src/ddigraph/schema/_generated/`, et l'audit de couverture
(`scripts/xsd_coverage.py`) compte ce que lit chaque frontal par rapport à eux. La
spécification de correspondance (`src/ddigraph/mm/overlay/*.toml`) dit ensuite comment
chaque classe devient un nœud du graphe.

## Les fichiers

<!-- metamodel-table:start -->

| Variante | Standard | Version | Classes | Énumérations | Classes identifiables | Taille |
| --- | --- | --- | --- | --- | --- | --- |
| `codebook` | DDI-Codebook | 2.6 | 195 | 67 | 83 | 191 Ko |
| `lifecycle` | DDI-Lifecycle | 3.3 | 517 | 29 | 189 | 752 Ko |
| `cdi` | DDI-CDI | 1.0 | 211 | 16 | 160 | 365 Ko |
| `lifecycle4` (expérimentale) | DDI-Lifecycle | 4.0-pr | 485 | 41 | 207 | 1093 Ko |
| `cdi11` (expérimentale) | DDI-CDI | 1.1beta | 208 | 16 | 156 | 349 Ko |

<!-- metamodel-table:end -->

Une classe identifiable est une classe dont les objets ont une identité que ddigraph lit :

- un objet maintenable, versionnable ou identifiable de DDI-Lifecycle ;
- un type Codebook qui porte les attributs `GLOBALS`, lui-même ou par le type qu'il étend
  (`kind: element`) ;
- une classe DDI-CDI qui a un `identifier`, le sien ou un identifiant hérité.

Les modèles `lifecycle4` et `cdi11` suivent DDI-Lifecycle 4.0 et DDI-CDI 1.1. Aucun de ces
deux standards n'est final : ces deux modèles peuvent donc changer dans n'importe quelle
version.

## Le sous-ensemble de LinkML

Les fichiers utilisent une petite partie de [LinkML](https://linkml.io/) 1.x, pour que les
outils de LinkML puissent les lire :

- Une **classe** a `is_a`, `abstract`, `tree_root`, `description`, `class_uri`,
  `attributes` et `annotations`.
- Un **attribut** a `range`, `required`, `multivalued`, `description` et `annotations`.
- Une **énumération** a `permissible_values`.

Une classe est un type complexe XSD, et `is_a` est son type de base. Un type DDI-CDI perd
son suffixe `XsdType` : il porte donc le nom de sa classe OWL. Les attributs sont les
éléments enfants et les attributs XML propres au type. Un `range` est une classe, une
énumération ou un type LinkML. Une classe de plus, `Document`, est la racine de l'arbre.
Ses attributs sont les éléments globaux, car chacun d'eux peut être la racine d'un document.

## Ce qu'ajoute ddigraph

ddigraph écrit ses propres faits dans `annotations`, sous forme de texte. Sur une classe :

| Annotation | Ce qu'elle dit |
| --- | --- |
| `element` | Les éléments globaux de ce type, séparés par des espaces |
| `namespace` | L'espace de noms cible du fichier qui déclare le type |
| `kind` | `maintainable`, `versionable` ou `identifiable` pour DDI-Lifecycle ; `entity` pour une classe DDI-CDI de l'ontologie ; `element` pour un type Codebook qui a les attributs `GLOBALS` |
| `derivation` | `restriction` quand le type restreint son type de base |

Sur un attribut :

| Annotation | Ce qu'elle dit |
| --- | --- |
| `xml` | `element` ou `attribute` |
| `global` | `"true"` quand l'enfant est un élément global : les membres de son groupe de substitution peuvent alors le remplacer |
| `reference` | `"true"` quand l'attribut pointe vers un autre objet |

Un attribut de `Document` donne aussi l'espace de noms de l'élément (`namespace`), dit s'il
est abstrait (`abstract`) et nomme la tête de son groupe de substitution (`substitutes`). La
docstring de `src/ddigraph/mm/model.py` donne toutes les règles.

Le modèle enregistre aussi, en annotations de plus, ce dont l'automate de validation du
moteur Rust a besoin : le modèle de contenu de chaque type (`content`, `mixed`, `simple`),
les attributs qu'une restriction interdit et le joker d'attributs, et le type XSD exact de
chaque attribut (`type`). `scripts/generate_rust_tables.py` les compile en tables pour le
moteur : les XSD ne sont donc toujours lus qu'à un seul endroit. La docstring de
`scripts/build_metamodel.py` donne l'encodage. Voir [Valider dans la même
passe](../advanced/rust-engine.md#valider-dans-la-meme-passe-experimental).

## Reconstruire et vérifier

Ne modifiez pas les fichiers à la main. Après un changement des XSD fournis, reconstruisez
le modèle, puis les tables, puis cette page :

```bash
make schemas
python scripts/generate_metamodel_docs.py
```

Ces vérifications tournent dans la CI :

```bash
python scripts/build_metamodel.py --check
python scripts/generate_schema_definitions.py --check
python scripts/generate_metamodel_docs.py --check
```

La première échoue quand un fichier du modèle n'est pas à jour. La deuxième échoue quand les
tables viennent d'autres fichiers du modèle. La troisième échoue quand le tableau ci-dessus
ne correspond plus aux fichiers.

LinkML peut aussi vérifier les fichiers. `make check-metamodel` lance `linkml-lint`,
`gen-yaml`, `gen-shacl` et `gen-owl` sur chaque fichier, avec `uvx` et LinkML 1.12.1. Il
faut [uv](https://docs.astral.sh/uv/) et le réseau : ce n'est donc pas une étape de la CI.
Voir [Contribuer](../project/contributing.md#le-metamodele) pour savoir quand le lancer.
