# DDI Schemas

This directory contains official DDI Alliance schemas for three DDI families, the
next versions of two of them, which ddigraph reads as experimental flavors, and
the DCAT-AP shapes that ddigraph checks its catalogue records against.

## Schema Families

| Family | Directory | Source | Version |
| ------ | --------- | ------ | ------- |
| **DDI-Lifecycle** | `ddi/` | [ddialliance/ddi-l_3](https://github.com/ddialliance/ddi-l_3) | 3.3 |
| **DDI-Codebook** | `ddi-c/` | [ddialliance/ddi-c_2](https://github.com/ddialliance/ddi-c_2) | 2.6 |
| **DDI-CDI** | `ddi-cdi/` | [ddi-cdi/ddi-cdi](https://github.com/ddi-cdi/ddi-cdi) | 1.0 |
| **DDI-Lifecycle 4.0** (experimental) | `ddi-l4/` | [DDI-Lifecycle dev output](https://docs.ddialliance.org/DDI-Lifecycle/dev/output) | 4.0-pr |
| **DDI-CDI 1.1** (experimental) | `ddi-cdi-1.1/` | [ddi-cdi/ddi-cdi](https://github.com/ddi-cdi/ddi-cdi) | 1.1beta |
| **DCAT-AP SHACL shapes** | `dcat-ap/` | [SEMICeu/DCAT-AP](https://github.com/SEMICeu/DCAT-AP) | 3.0.1 |

### DDI-Lifecycle (DDI-L)

DDI-Lifecycle 3.3 XML Schemas covering versions 3.1, 3.2, and 3.3. Used by the
FragmentInstance loader for questionnaire flow, control constructs, and
instrument metadata.

This tree is vendored: `scripts/update_schemas.py` checks it but does not sync
it. The upstream tags (`DDI_3.1`, `DDI_3.2`, `DDI_3.3`) each hold one version,
not this `v3_1`/`v3_2`/`v3_3` layout, and `v3_3` carries local patches
(`instance_3_3.xsd`, a `UniverseReference` in `conceptualcomponent.xsd`, an
unbounded choice in `logicalproduct.xsd`) that a sync would erase. To change
it, edit the files by hand and update the `ddi-l` entry of `manifest.json`.

### DDI-Codebook (DDI-C)

DDI-Codebook 2.6 XML Schema (`codebook.xsd`) plus supporting Dublin Core and
XHTML module schemas. Used by the Codebook loader for study-level metadata,
variables, questions, and code schemes.

### DDI-CDI

DDI Cross-Domain Integration 1.0 XML Schema and OWL/Turtle ontology. Provides
a domain-independent model for research data documentation spanning multiple
DDI lineages.

### DCAT-AP shapes

The SHACL shapes that SEMIC publishes with DCAT-AP 3.0.1: `shapes.ttl` checks
the cardinality of each property and `range.ttl` the class of each value.
`ddigraph dcat-ap --validate` checks its records against both. They are not a
DDI schema, but they are pinned and checked the same way. Copyright European
Union, licensed under CC-BY 4.0.

## Updating Schemas

The helper script `scripts/update_schemas.py` refreshes this directory from the
official repositories. It writes `manifest.json` after each family, so a failure
part-way leaves the families already synced in step with the manifest. It writes
text files with LF line ends, as git stores them, so the checksums match a
checkout on any system.

```bash
# Update every synced family (all but the vendored ddi-l)
python scripts/update_schemas.py

# Update a single family
python scripts/update_schemas.py --family ddi-c
python scripts/update_schemas.py --family ddi-cdi

# Force re-download (ignore cache)
python scripts/update_schemas.py --force-download

# Validate schemas against the manifest (used in CI), ddi-l included
python scripts/update_schemas.py --check
```

After a refresh that changes a schema, rebuild what is generated from it
(`make schemas`, `python scripts/generate_metamodel_docs.py` and
`python scripts/generate_rust_tables.py`); CI's `--check` runs of each fail
otherwise.

The file-level checksums in `manifest.json` pin the expected contents per family
and are validated by `--check`.

## Licensing

See the included `license.txt` for DDI-L schema usage terms. DDI-C and DDI-CDI
schemas are published under Creative Commons Attribution 4.0 International
(CC-BY-4.0) by the DDI Alliance.
