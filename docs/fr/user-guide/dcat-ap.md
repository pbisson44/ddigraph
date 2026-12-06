---
description: >-
  Écrire une notice DCAT-AP 3.0.1 des études de fichiers DDI, pour les portails de données, et la vérifier contre les formes SHACL officielles.
---

# Notices DCAT-AP

Les portails de données trouvent les jeux de données grâce à des notices
de catalogue. En Europe, et bien au-delà, ces notices suivent DCAT-AP.
C'est un profil du vocabulaire de catalogue de données du W3C (DCAT), tenu
par SEMIC pour la Commission européenne. `ddigraph dcat-ap` lit vos
fichiers DDI et écrit un catalogue DCAT-AP 3.0.1 qu'un portail peut
moissonner.

Ce n'est pas la même chose que `ddigraph export`. Un export contient tout
le graphe dans le vocabulaire propre à ddigraph, et se relit donc à
l'identique. Une notice ne contient que ce dont un catalogue a besoin : un
jeu de données par étude, une distribution par fichier de données, et qui
contacter.

## Installer

La notice est du RDF : elle demande l'extra `rdf`. La vérifier demande
l'extra `shacl` :

```bash
pip install "ddigraph[shacl]"
```

## Écrire une notice

Une notice demande deux choses : vos fichiers DDI, et un fichier de
paramètres pour ce que le DDI ne contient pas. La commande ci-dessous
fonctionne depuis un clone du dépôt, avec ses fichiers d'exemple :

<!-- runnable -->

```bash
ddigraph dcat-ap tests/fixtures/lfs_codebook.xml tests/fixtures/dcat_ap/study_unit.xml \
  -c tests/fixtures/dcat_ap/catalogue.toml -o record.ttl --validate
```

```text
Wrote record.ttl
Datasets: 2  Triples: 89
- lfs_codebook: Labour Force Survey, third quarter 2025
  https://data.example.org/dataset/lfs_codebook  distributions: 1
- study_unit: Household Spending Survey, 2025
  https://data.example.org/dataset/study_unit  distributions: 1
  Missing, recommended: distribution format, keyword, spatial coverage, temporal coverage
Conforms to DCAT-AP 3.0.1
```

Le premier fichier est en DDI Codebook, le second en DDI-Lifecycle. Un
fichier DDI-CDI fonctionne de la même façon. Pour chaque jeu de données,
la commande liste les propriétés recommandées qu'elle n'a pas pu remplir.
Une notice reste valide sans elles, mais un portail les affiche :
ajoutez-les aux paramètres quand vous le pouvez.

`--format` choisit la sortie : `turtle` (par défaut), `jsonld`, `ntriples`
ou `rdfxml`. `--json` affiche le résumé en JSON.

## Ce qui vient du DDI

Chaque étude d'un fichier devient un `dcat:Dataset`. Une étude est un
`stdyDscr` Codebook, un `StudyUnit` DDI-Lifecycle ou un jeu de données
DDI-CDI. Un fichier qui n'en a aucun donne quand même un jeu de données,
nommé d'après le fichier.

Du DDI, la notice prend :

- le titre et la description (le résumé, pour Codebook), dans chaque
  langue présente dans le DDI ;
- l'URN DDI, comme `dct:identifier` ;
- pour Codebook, les auteurs et les contributeurs, les lieux et les dates
  couverts, et les conditions d'accès ;
- chaque fichier de données, comme `dcat:Distribution`. Pour Codebook,
  c'est un `fileDscr`. Pour DDI-Lifecycle, c'est une instance physique de
  l'unité d'étude. L'extension du nom de fichier donne le format, comme
  CSV.

Un fichier de données qui a sa propre adresse web l'utilise comme lien de
téléchargement. Sinon, il prend l'`access_url` des paramètres, puis la
page d'accueil. Un chemin local, comme une URI `file:`, n'est pas une
adresse web : un portail ne pourrait pas l'ouvrir. Sans aucune des deux,
le fichier est laissé de côté, et le résumé le dit.

## Le fichier de paramètres

Le fichier de paramètres est en TOML. Il a trois parties :

- `[catalogue]` décrit le catalogue lui-même. Son adresse, son titre, sa
  description et son éditeur sont obligatoires.
- `[dataset]` donne des valeurs par défaut pour chaque jeu de données.
- `[datasets."nom"]` remplace les valeurs par défaut pour un jeu de
  données. Le nom est celui du fichier, sans son extension. Quand un
  fichier contient plus d'une étude, chaque nom ajoute une barre oblique
  et l'identifiant DDI de l'étude, comme `"survey/study-2"`.

Voici une partie du fichier d'exemple :

```toml
[catalogue]
iri = "https://data.example.org/catalogue"
title = { en = "Example statistics catalogue", fr = "Catalogue de statistiques exemple" }
description = "Microdata from a fictional statistics office."

[catalogue.publisher]
name = "National Statistics Office"
type = "NationalAuthority"

[dataset]
iri_base = "https://data.example.org/dataset/"
themes = ["SOCI"]
access_rights = "PUBLIC"
license = "CC_BY_4_0"
contact_point = { name = "Data services", email = "data@example.org" }

[datasets.lfs_codebook]
keywords = { en = ["labour force", "employment"] }
accrual_periodicity = "QUARTERLY"
temporal_start = 2025-07-01
temporal_end = 2025-09-30
```

Un texte peut être une seule chaîne, ou une table avec une entrée par
langue. Une valeur présente dans le DDI l'emporte sur une valeur par
défaut de `[dataset]`. Une valeur de `[datasets."nom"]` l'emporte sur les
deux.

Les paramètres refusent toute clé inconnue : une faute de frappe arrête
la commande et nomme la clé. Une table `[datasets."nom"]` qui ne
correspond à aucun jeu de données donne un avertissement.

### Vocabulaires contrôlés

DCAT-AP demande des vocabulaires partagés pour plusieurs propriétés.
Donnez le code d'une entrée, ou un IRI complet :

| Paramètre | Codes |
| --- | --- |
| `themes` | Thèmes de données de l'UE, comme `SOCI` ou `ECON` |
| `access_rights` | Droits d'accès de l'UE : `PUBLIC`, `RESTRICTED`, `NON_PUBLIC` |
| `accrual_periodicity` | Fréquences de l'UE, comme `ANNUAL` ou `QUARTERLY` |
| `license` | Licences de l'UE, comme `CC_BY_4_0` |
| `language` | Codes ISO 639-1 comme `en` et `fr`, ou codes de langue de l'UE |
| `type` de l'éditeur | Types d'éditeur ADMS, comme `NationalAuthority` |

Un code devient l'IRI de son entrée dans la table de l'UE. Par exemple,
`SOCI` devient
`http://publications.europa.eu/resource/authority/data-theme/SOCI`. Un
thème d'un autre schéma, et la disponibilité prévue (`availability`)
d'un fichier, demandent aussi un libellé. Donnez-les comme une table avec
`iri` et `label`.

### Tous les paramètres

| Paramètre | Où | Donne |
| --- | --- | --- |
| `iri`, `title`, `description`, `publisher` | catalogue | Obligatoires |
| `homepage`, `language`, `license`, `issued`, `modified` | catalogue | Recommandés |
| `iri_base` | dataset | IRI des jeux de données : la base, puis le nom |
| `iri`, `title`, `description`, `identifier` | dataset | Les valeurs propres au jeu de données |
| `keywords`, `themes`, `contact_point`, `publisher` | dataset | Recommandés |
| `spatial`, `temporal_start`, `temporal_end` | dataset | Couverture |
| `landing_page`, `pages`, `language`, `access_rights` | dataset | Facultatifs |
| `accrual_periodicity`, `applicable_legislation` | dataset | Facultatifs |
| `license`, `availability`, `access_url` | dataset | Chaque distribution |

Sans `iri_base`, l'IRI d'un jeu de données est son URN DDI. Sans URN,
c'est l'identité ddigraph de l'étude.

## Vérifier une notice

`--validate` vérifie la notice contre les formes SHACL que SEMIC publie
avec DCAT-AP 3.0.1. Un fichier vérifie combien de valeurs chaque
propriété a. L'autre vérifie de quel type est chaque valeur. ddigraph
fournit les deux, sans changement, sous leur licence CC-BY 4.0.

La notice est écrite dans tous les cas. Quand elle n'est pas conforme, la
commande liste chaque problème et sort avec le statut 1. Le plus courant
est une description manquante : DCAT-AP en exige une, et certains
fichiers DDI n'en ont pas. Ajoutez `description` aux paramètres du jeu de
données pour corriger cela.

## Depuis Python

<!-- runnable -->

```python
from ddigraph.rdf.dcat_ap import build_catalogue, load_settings, validate_record

settings = load_settings("tests/fixtures/dcat_ap/catalogue.toml")
record = build_catalogue(["tests/fixtures/lfs_codebook.xml"], settings)
for dataset in record.datasets:
    print(dataset.name, dataset.distributions, dataset.missing)
print(validate_record(record.graph).valid)
record.graph.serialize("record.ttl", format="turtle")
```

```text
lfs_codebook 1 ()
True
```

`build_catalogue` renvoie le graphe et un rapport pour chaque jeu de
données. `validate_record` renvoie le même type de résultat que
`ddigraph validate --shapes`.

## Normes liées

StatDCAT-AP ajoute des propriétés statistiques à DCAT-AP. Sa prochaine
version est en révision : ddigraph ne l'écrit donc pas encore. L'annexe
de DCAT-AP pour les jeux de données de forte valeur s'applique quand un
jeu de données relève du règlement de l'UE sur ces jeux de données.
Nommez ce règlement dans `applicable_legislation` pour marquer un tel jeu
de données.
