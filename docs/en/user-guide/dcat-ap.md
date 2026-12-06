---
description: >-
  Write a DCAT-AP 3.0.1 catalogue record of the studies in DDI files, for data portals, and check it against the official SHACL shapes.
---

# DCAT-AP Records

Data portals find datasets through catalogue records. In Europe, and in
many places beyond, those records follow DCAT-AP. It is a profile of the
W3C Data Catalog Vocabulary (DCAT), kept by SEMIC for the European
Commission. `ddigraph dcat-ap` reads your DDI files and writes one DCAT-AP
3.0.1 catalogue that a portal can harvest.

This is not the same as `ddigraph export`. An export holds the whole
graph in ddigraph's own vocabulary, so it reads back exactly. A record
holds only what a catalogue needs: one dataset per study, one
distribution per data file, and who to contact.

## Install

The record is RDF, so it needs the `rdf` extra. Checking it needs the
`shacl` extra:

```bash
pip install "ddigraph[shacl]"
```

## Write a record

A record needs two things: your DDI files, and a settings file for what
DDI does not hold. The command below works from a clone of the
repository, with its sample files:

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

The first file is DDI Codebook and the second is DDI-Lifecycle. A
DDI-CDI file works the same way. For each dataset, the command lists the
recommended properties it could not fill. A record is valid without them,
but a portal shows them, so add them to the settings when you can.

`--format` picks the output: `turtle` (the default), `jsonld`, `ntriples`
or `rdfxml`. `--json` prints the summary as JSON.

## What comes from the DDI

Each study in a file becomes a `dcat:Dataset`. A study is a Codebook
`stdyDscr`, a DDI-Lifecycle `StudyUnit` or a DDI-CDI data set. A file with
none of them still gives one dataset, named after the file.

From the DDI, the record takes:

- the title and the description (the abstract, for Codebook), in every
  language the DDI has;
- the DDI URN, as `dct:identifier`;
- for Codebook, the authors and contributors, the places and dates it
  covers, and its access conditions;
- each data file, as a `dcat:Distribution`. For Codebook it is a
  `fileDscr`. For DDI-Lifecycle it is a physical instance of the study
  unit. The file name's extension gives the format, such as CSV.

A data file with its own web address uses it as the download link. One
without uses the `access_url` of the settings, then the landing page. A local
path, such as a `file:` URI, is not a web address: a portal could not open it.
With neither, the file is left out, and the summary says so.

## The settings file

The settings file is TOML. It has three parts:

- `[catalogue]` describes the catalogue itself. Its address, title,
  description and publisher are required.
- `[dataset]` gives defaults for every dataset.
- `[datasets."name"]` overrides the defaults for one dataset. The name is
  the file name without its extension. When a file holds more than one
  study, each name adds a slash and the study's DDI ID, as in
  `"survey/study-2"`.

Here is part of the sample file:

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

Text can be one string, or a table with one entry per language. A value
the DDI has wins over a default in `[dataset]`. An override in
`[datasets."name"]` wins over both.

The settings refuse a key they do not know, so a typo stops the command
with the key's name. A `[datasets."name"]` table that matches no dataset
gives a warning.

### Controlled vocabularies

DCAT-AP asks for shared vocabularies on several properties. Give the code
of an entry, or a full IRI:

| Setting | Codes |
| --- | --- |
| `themes` | EU data themes, such as `SOCI` or `ECON` |
| `access_rights` | EU access rights: `PUBLIC`, `RESTRICTED`, `NON_PUBLIC` |
| `accrual_periodicity` | EU frequencies, such as `ANNUAL` or `QUARTERLY` |
| `license` | EU licences, such as `CC_BY_4_0` |
| `language` | ISO 639-1 codes such as `en` and `fr`, or EU language codes |
| publisher `type` | ADMS publisher types, such as `NationalAuthority` |

A code turns into the IRI of its entry in the EU table. For example,
`SOCI` becomes
`http://publications.europa.eu/resource/authority/data-theme/SOCI`. A
theme from another scheme, and the planned `availability` of a file, need
a label too. Give them as a table with `iri` and `label`.

### Every setting

| Setting | Where | Gives |
| --- | --- | --- |
| `iri`, `title`, `description`, `publisher` | catalogue | Required |
| `homepage`, `language`, `license`, `issued`, `modified` | catalogue | Recommended |
| `iri_base` | dataset | Dataset IRIs: the base, then the name |
| `iri`, `title`, `description`, `identifier` | dataset | The dataset's own values |
| `keywords`, `themes`, `contact_point`, `publisher` | dataset | Recommended |
| `spatial`, `temporal_start`, `temporal_end` | dataset | Coverage |
| `landing_page`, `pages`, `language`, `access_rights` | dataset | Optional |
| `accrual_periodicity`, `applicable_legislation` | dataset | Optional |
| `license`, `availability`, `access_url` | dataset | Each distribution |

Without `iri_base`, a dataset's IRI is its DDI URN. Without a URN, it is
the ddigraph identity of the study.

## Check a record

`--validate` checks the record against the SHACL shapes that SEMIC
publishes with DCAT-AP 3.0.1. One file checks how many values each
property has. The other checks what kind of thing each value is. ddigraph
ships both, unchanged, under their CC-BY 4.0 licence.

The record is written either way. When it does not conform, the command
lists each problem and exits with status 1. The most common one is a
missing description: DCAT-AP requires one, and some DDI files have none.
Add `description` to the dataset's settings to fix it.

## From Python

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

`build_catalogue` returns the graph and a report for each dataset.
`validate_record` returns the same kind of result as `ddigraph validate
--shapes`.

## Related standards

StatDCAT-AP adds statistical properties to DCAT-AP. Its next version is
in review, so ddigraph does not write it yet. The DCAT-AP annex for
high-value datasets applies when a dataset falls under the EU high-value
datasets regulation. Name that regulation in `applicable_legislation` to
mark such a dataset.
