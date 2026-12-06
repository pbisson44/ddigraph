# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## 0.6.1 — 2026-12-06

0.6.1 adds DCAT-AP catalogue records, a new course module, a page on the
sister packages ddi-l and ddi2sdmx, two notes on the proofs, and newer
dependencies. The graph does not change, and the existing CLI and Python
API work as before.

### Added

- **`ddigraph dcat-ap` writes DCAT-AP 3.0.1 catalogue records.** It reads
  DDI Codebook, DDI-L and DDI-CDI files and writes one `dcat:Catalog`, with
  a `dcat:Dataset` for each study and a `dcat:Distribution` for each data
  file. What DDI does not hold (the publisher, contact point, licence,
  themes and the like) comes from a TOML settings file, with defaults for
  every dataset and overrides for one. Codes of the EU vocabularies, such
  as `SOCI` or `CC_BY_4_0`, turn into their IRIs. `--validate` checks the
  record against the official shapes and exits 1 if it does not conform.
  The new user-guide page, DCAT-AP Records, explains the settings.
- **`ddigraph.rdf.dcat_ap`**, the Python API behind the command:
  `load_settings`, `build_catalogue` and `validate_record`. It needs the
  `rdf` extra, and validation the `shacl` extra.
- **The DCAT-AP 3.0.1 SHACL shapes are bundled** in `schemas/dcat-ap`
  (`shapes.ttl` and `range.ttl` from SEMIC, CC-BY 4.0, pinned by SHA-256
  in `scripts/update_schemas.py`).

### Documentation

- The training curriculum has a 24th module, "Find the same variable in two
  datasets", in English and French. It teaches `ddigraph match`: how to read
  a score as a probability, and how to choose a threshold by counting the
  right, wrong and missed pairs. It opens a new tier, Tier 4: Topics.
- Modules 4 and 12 now say what Lean proves: two identities never share a
  text form, and the memory lens keeps PutGet and GetPut.
- A new User Guide page, "Use ddigraph with ddi-l and ddi2sdmx", in English
  and French, covers ddigraph's two sister packages and which one does what.
  It shows how ddi-l's `ddi to-fragment` turns a DDI 3.3 `DDIInstance`,
  which ddigraph refuses, into a `FragmentInstance` it loads. It also shows
  how ddi2sdmx turns the same study into SDMX, and how its provenance meets
  ddigraph's RDF on each item's DDI URN, so a query finds the question
  behind each SDMX component. The pages that explain the refusal, and the
  README, now point to it.
- "Standards Interoperability" has a new section, "Match by URN with
  ddi2sdmx": when ddi2sdmx wrote the SDMX structure, its provenance links
  each DDI variable to its SDMX dimension by URN, not by name.

### Dependencies

- `uv.lock` is refreshed: 13 packages, among them cryptography 51.0.1,
  fastapi 0.165.2 and sqlglot 30.38.0.
- ddigraph-core 0.6.1 is the same engine, built with blake3 1.8.9.
- Development and CI: mutmut 3.10.0, and astral-sh/setup-uv 10.4.2.

## 0.6.0 — 2026-12-03

0.6.0 builds one graph from every DDI flavor, which changes the graph and
several APIs (see Upgrading to 0.6.0). The rest is fixes and hardening,
plus an optional HTTP API. A review of the
documentation site turned up stale pages, and checking each page against
the code turned up the bugs below, several of them in loaders that have
shipped for a while. Every XML parse and the DDI-L writer are now hardened
against hostile input (see Security). Every code fix has a test, and a new
CI job runs the docs' Cypher and real loads against Neo4j 5.

### Upgrading to 0.6.0

0.6.0 builds one graph from every flavor. Every load, export, preview and
backend now reads the file with `ddigraph.ir.parse()` and writes it
through a lens (`ddigraph.lens`), so a graph or export made by 0.5 does
not match a 0.6 one.

**Migrate a Neo4j database.**

- **Every load writes the 0.6 graph.** This covers `ddigraph.load`,
  `ddigraph.aload`, `ddigraph load` and the HTTP API's `/load`. A database
  that 0.5 loaded holds the old shape, and its `Concept.name IS UNIQUE`
  constraint makes a second dataset's load fail with `ConstraintError`.
  Before the first 0.6 load:
  1. Run `ddigraph bootstrap --drop-legacy --dry-run` and review the
     statements it prints.
  2. Run `ddigraph bootstrap --drop-legacy`, then `ddigraph bootstrap`.
  3. Reload each file with its old `--dataset-id`.
  4. Copy the properties you added from each 0.5 node to its 0.6 node,
     with the Cypher statement in the upgrading guide. It matches a 0.5
     Dataset by `id`, a DDI-L node by agency, ID and version, and a
     Codebook node by its XML `id` in the same dataset. It copies only the
     names 0.5 never wrote.
  5. Delete the 0.5 nodes with the statement in the upgrading guide, and
     check with its count statement that none is left. It picks a node
     without `:DDINode` only when the node has a label 0.5 gave or a
     `fragment_id`, so the nodes ddigraph did not write stay. A
     relationship you added to a 0.5 node goes with that node, since
     step 4 copies properties only.

  Steps 4 and 5 need Neo4j 5.26. A 0.5 node without an XML ID cannot be
  matched: the Codebook elements 0.5 named by position, the Concepts it
  keyed by name, and every 0.5 DDI-CDI node. Copy what you added to those
  by hand. `tests/test_migration_live.py` checks the recipe: a graph that
  0.5.1 loaded comes out equal to a fresh 0.6 load, with your properties
  kept.
- **`--drop-legacy` drops every constraint and index whose name does not
  start with `ddigraph_`,** except the `LOOKUP` indexes. That includes
  indexes you made yourself, such as full-text or vector indexes. Check
  the `--dry-run` list, and recreate yours afterwards.

**Bootstrap and load.**

- **ddigraph installs its Rust engine, and reads with it by default where
  it fits.** ddigraph now depends on `ddigraph-core` at its own version. pip
  takes its compiled wheel where one fits (Linux x86_64 and aarch64, macOS,
  Windows x64), and a pure-Python stand-in elsewhere, so nothing is compiled
  at install time. The engine setting (`--engine`, `DDIGRAPH_ENGINE`,
  `Settings.engine`, and the `engine` argument of `ddigraph.ir.parse`,
  `iter_graph`, `export`, `preview` and `backends.graph_chunks`) now defaults
  to `auto`: the Rust engine when it is installed and its memory peak for
  the file fits the memory limit, lxml otherwise or for a file the Rust
  engine refuses. The graph is lxml's either way, apart from the rare cases
  the Rust engine page lists. To read every file with lxml, as 0.5 did, set
  `DDIGRAPH_ENGINE=lxml`.
- **`ddigraph bootstrap` makes the same schema for every flavor:** one key
  constraint and the range indexes, all named `ddigraph_*`.
  `--include-fragments`, `--no-include-fragments` and `--include-cdi` are
  gone, and so are `include_fragments` and `include_cdi` in
  `ddigraph.bootstrap()`, `ddigraph.abootstrap()` and `/bootstrap`. Drop
  them from your calls. `bootstrap()` and `abootstrap()` now return the
  statements they ran. A `/bootstrap` job's result is now
  `{drop_legacy, dry_run, statements}`.
- **`LoadResult.totals` is gone.** Use `nodes_written`,
  `relationships_written` and the new `stubs`, `references`, `resolved`,
  `unresolved` (counted by reason) and `conflicts`. `dataset_id` is always
  set, and `flavor` can be `"rdf"`. `ddigraph load --json` prints the
  whole `LoadResult`, and the text summary is `Ingestion complete:
  dataset_id=..., nodes_written=..., ...`. A `/load` job's result has the
  same fields.
- **`--strict-parsing` refuses any file in which two elements claim the
  same key,** not only Codebook variables with the same ID. The file is
  read once without writing, and the refusal names the conflicts and
  their lines. Without it, the first element with each key is kept, and
  `LoadResult.conflicts` lists the others. That replaces
  `totals["duplicate_variables"]`. `tests/fixtures/codebook_sample.xml`
  has 3 such conflicts, so it fails `--strict-parsing`.
- **Settings only the old writers read are removed:** `queue_maxsize`,
  `writer_concurrency`, `batch_metrics`, `write_retry_attempts`,
  `write_retry_base_delay` and `write_retry_jitter`. That covers their
  `DDIGRAPH_*` variables, their `--tune` and `--config` keys, and the
  flags `--queue-maxsize`, `--writer-concurrency`, `--batch-metrics`,
  `--write-retry-attempts`, `--write-retry-base-delay` and
  `--write-retry-jitter`. `--tune` and `--config` now refuse them as
  unknown. Each chunk is one managed write transaction, which the Neo4j
  driver retries on transient errors. `--chunk-size` still sets the nodes
  per chunk of an XML file. An RDF load reads the whole file, then writes
  200 nodes per transaction.
- **`--transaction-timeout` (`DDIGRAPH_TRANSACTION_TIMEOUT`) now applies to
  `ddigraph bootstrap` only.** A load's transactions use the server's
  `db.transaction.timeout`.
- **A DDI-L element or reference ddigraph has no name for stops the load.**
  A `<Fragment>` whose element the mapping spec has no label for, or a
  `*Reference` element whose name `ddigraph.ir.lifecycle.REFERENCE_TYPES`
  does not map, raises `ValueError` with the file, the line and the
  element, for example `<CustomReference> is a reference the mapping spec
  has no relationship type for`. 0.5.1 read such a fragment as a node
  named after its tag, and dropped such a reference. To load such a file,
  add the label or the reference to the mapping spec.
- **No free text has an index.** A range index refuses a value over
  about 8 KB, so a long label, description or question text would fail
  the Neo4j write. `ddigraph bootstrap` indexes `name` and short fields
  such as `code`, but no `label`, `category_label`, `description`,
  `question_text`, `title` or `condition`, and no `name` of a Category or
  a QuestionItem, which a Codebook file fills from a label or a question.
  It runs 55 statements. A query that finds nodes by one of these scans
  their label instead, so add your own index if you need one. Any other
  `name` over about 8 KB still fails the write.
- **A `--replace` load reads a DDI XML file whole before its purge,** as
  `--strict-parsing` and `--resolve fail` do, then reads it again to
  write it. A file refused past its first chunk, by an element or
  reference the mapping spec has no name for or by a size limit, leaves
  the dataset as it was. This also applies to
  `ddigraph.load(..., replace=True)` and to `/load` with `replace=true`.
- **A reload without `--replace` only adds and updates.** It sets every
  property the spec owns on each node it writes, but keeps the nodes and
  edges the file no longer holds. An edited element with no ID gets a new
  key, so it becomes a new node beside the old one, and a reordered
  reference list keeps its old edges too, since the `ordinal` is part of
  an edge's identity. Reload an edited file with `--replace`.
- **An HTTP upload's provenance is the server's temporary copy.** `/load`
  and `/export` record the path of the temporary file, such as
  `/tmp/ddigraph-api-1q3r9x2d/upload.xml`, as the `source` of each node,
  not the uploaded file's name. The path changes with every upload.
- **A load logs different records.** `DDI ingestion finished with totals
  ...` is now `Loaded FILE into dataset X: N nodes (S stubs), R
  relationships`. The CLI's `Ingestion complete` record carries
  `dataset_id`, `nodes_written` and `relationships_written` instead of
  `totals`.

**Removed: the old writers, parsers and tables.**

- `ddigraph.schema.neo4j_adapter` (`Neo4jGraphAdapter`),
  `ddigraph.schema.adapter` (`GraphWriteAdapter`, also from
  `ddigraph.schema`), `ddigraph.graph.writer` (`GraphChunkWriter`,
  `statements`, `node_query`, `relationship_query`,
  `UnsafeGraphNameError`) and `AsyncFragmentGraphWriter` (from
  `ddigraph.ingest.fragment_loader` and `ddigraph.ingest`).
- From `ddigraph.graph.bootstrap` and `ddigraph.graph`: `bootstrap_queries`,
  `ensure_schema`, `ensure_fragment_schema`, `fragment_bootstrap_queries`,
  `CONSTRAINT_QUERIES` and `INDEX_QUERIES`.
- `DDILoader` and `DDIFragmentLoader`, from `ddigraph` and
  `ddigraph.ingest`. Use `ddigraph.load(path, dataset_id=...)`, which
  loads every flavor.
- `ddigraph.metrics` (`MetricsEmitter`, `NullMetrics`), and the `metrics=`
  argument of `parse_ddi_batches`, `parse_ddi_variables`, `DDIBatchStream`
  and `DDIFragmentParser`. `DRY_RUN_MESSAGE` moved from
  `ddigraph.ingest.loader` to `ddigraph.api`.
- **`ddigraph.ingest`**: the 0.5 parsers `ddigraph.ingest.loader`,
  `ddigraph.ingest.fragment_loader` and `ddigraph.ingest.cdi_loader`, with
  their batch and record types and `parse_ddi_variables`. Read any DDI
  file with `ddigraph.ir.parse(path, dataset_id=...)`, or load it with
  `ddigraph.load`.
- **The power-user names from `ddigraph`:** `DDIBatch`, `CDIBatch`,
  `CDIBatchStream`, `DDISchema`, `Fragment`, `FragmentReference`,
  `DDIFragmentParser`, `is_cdi_format`, `parse_ddi_batches` and
  `parse_cdi_batches`. Use `ddigraph.ir.parse()` instead of the parsers
  and their batches, and `ddigraph.detect(path) == "cdi"` instead of
  `is_cdi_format(path)`. `ddigraph.detect_ddi_format` stays; it now lives
  in `ddigraph.ir.detect`, with `normalize_dataset_id`.
- **The hand-written schema tables:** `ddigraph.schema.definitions`
  (`DDISchema`, its tables and its query builders),
  `ddigraph.schema.ddi_graph` (`DDIIngestGraph`, `DDI_RELATIONSHIPS`) and
  `ddigraph.schema._overrides` with its `schema_overrides.toml`. The
  mapping spec is now the only table: `ddigraph.mm.load_spec()` lists the
  labels and relationship types, `Neo4jLens.ddl()` gives the Neo4j
  constraints and indexes, and `ddigraph shapes` writes the SHACL.
  `ddigraph.ir.lifecycle.REFERENCE_TYPES` maps each DDI-L `*Reference`
  element to its relationship type, as
  `DDISchema.FRAGMENT_RELATIONSHIP_TYPES` did.
- **`metrics_namespace`**, from `Settings`, with `--metrics-namespace` and
  `DDIGRAPH_METRICS_NAMESPACE`. It only fed a debug log line. `--config`
  now refuses it as an unknown setting, and the environment variable is
  ignored.
- **`ddigraph.utils.retry` (`retry_transient`)**, `ddigraph.utils.as_dicts`,
  and six helpers of `ddigraph.utils.parsing` that only the 0.5 parsers
  used: `get_nested_text`, `get_identifier`, `get_language`,
  `extract_reusable_identifiers`, `extract_common_metadata` and
  `extract_textual_metadata`. The Neo4j driver retries each chunk's
  transaction on transient errors. If you used a helper, copy it into
  your own code.
- **The recovered XML errors are logged for every flavor,** once each,
  after the file is read (0.5 logged them for Codebook only). The warning
  is still `Recovered DDI XML parse error`, with `line`, `column` and
  `parse_error`, but it now comes from the `ddigraph.utils.parsing` logger,
  not `ddigraph.ingest.loader`. A load with `--resolve fail` or
  `--strict-parsing` reads the file twice, and still logs each error once.
- `demo/load_ddi.py` and `demo/load_sdmx_lfs.py` load through
  `ddigraph.bootstrap` and `ddigraph.load`, into the 0.6 graph.
  `scripts/xsd_coverage.py` measures what the IR frontends read.
- To drive a load yourself, write `ddigraph.ir.parse(path)` with
  `ddigraph.lens.neo4j.Neo4jLens(driver)`, which takes a sync
  `neo4j.Driver`. For the schema, run `Neo4jLens.ddl()` or
  `ddigraph.graph.bootstrap.bootstrap_schema(driver)`.

**The graph IR, export and preview.**

- **`ddigraph.iter_graph` and `ddigraph.GraphChunk` are the graph IR**
  (`ddigraph.ir.model`). A node has `key`, `label`, `identity` (a
  `ddigraph.urn` identity, not a dict of ID fields), `properties`,
  `provenance` and `unresolved` (a stub's reason). A relationship names
  its ends by key (`start`, `end`, not nodes), and has `type`, `ordinal`,
  `resolution` and `properties`. Each node comes once. The first chunk
  starts with a Dataset node, and a relationship comes after both of its
  ends. `dataset_id` now applies to every flavor and defaults to the file
  name; DDI-L and DDI-CDI used to ignore it.
  `ddigraph.graph.view.node_key` is gone: use `node.key`, or
  `ddigraph.urn.text(node.identity)` for a readable ID, and look up a
  relationship end's label by its key.
- **`ddigraph.export()` no longer takes `base`,** and `ddigraph export`
  no longer takes `--base-uri` (nor `/export` its `base`). Every RDF subject is
  now the node's identity: a DDI URN as it is (`urn:ddi:...`), or
  `urn:ddigraph:scoped:{dataset}:{id}` for a Codebook record that has
  none. Change SPARQL that matched `{base}/{Label}/{id}` IRIs to use the
  URN.
- **The RDF export is what the RDF lens writes.** Each node carries
  `ddigraph:key`, and a stub also carries `ddigraph:unresolvedReason`.
  The Dataset node is in the export. Each node's membership of a dataset
  is a `ddigraph:Membership` with `ddigraph:member`, `ddigraph:dataset`,
  `ddigraph:source`, `ddigraph:flavor` and `ddigraph:line`, and the node
  is `dcterms:isPartOf` the Dataset node. Each relationship is the triple
  `start ddigraph:{type} end`, and also an `rdf:Statement` with
  `ddigraph:ordinal` and `ddigraph:resolution`. Where 0.5 wrote a
  published predicate, such as `skos:inScheme` or `disco:responseDomain`,
  that triple is still written beside it. A list property, such as
  `external_references`, is now one `rdf:List` in order, not one triple
  per item. The 0.5 identity predicates (`ddigraph:fragmentId`,
  `ddigraph:variableId` and the others) are gone: use `ddigraph:key` or
  `ddigraph:ddiId`.
- **External references have their own RDF predicate.**
  `external_references` is one `rdf:List`, in order, under
  `ddigraph:externalReferences`. It is no longer `skos:exactMatch`, which
  said a node is the same thing as each reference. Change SPARQL that read
  external references through `skos:exactMatch`.
- **The JSON export is the IR.** It holds a `summary`, a list of `nodes`
  (`key`, `label`, `identity`, `provenance` with `source`, `flavor` and
  `line`, `unresolved`, `properties`) and a list of `relationships`
  (`start`, `type`, `end`, `ordinal`, `resolution`, `properties`). A text
  property is `{"value", "lang"}`. Nodes come sorted by key with the
  Dataset node first, and relationships by `(start, type, end, ordinal)`.
  Read a node's type from `label` and its properties from `properties`,
  and join a relationship's `start` and `end` to a node's `key`.
- **The CSV export is the IR.** `nodes.csv` starts with `key`,
  `node_label` (the node's type), `identity`, `source`, `flavor`, `line`
  and `unresolved`, then one column per property, sorted. A text property
  `p` fills `p` and `p_lang`. A list is joined with `|`.
  `relationships.csv` is `start`, `type`, `end`, `ordinal`, `resolution`,
  then the properties. `node_id`, the identity-field columns,
  `start_label`, `start_id`, `end_label` and `end_id` are gone: join
  `relationships.start` and `relationships.end` to `nodes.key`.
- **`ddigraph preview` counts the IR.** The counts now include the Dataset
  node and its edges, such as `(Dataset)-[:HAS_ENTRY_POINT]->(Instrument)`
  for DDI-L. `tests/fixtures/codebook_sample.xml` gives 52 nodes and 20
  relationships, not 55 and 71. A `--limit` sample line is the identity's
  text form (`urn:ddigraph:scoped:codebook_sample:v1`), not
  `variable_id=v1`.

- **Three values that 0.5 wrote are gone.** For `dataset_name` on Codebook
  nodes, read the `name` of the node's Dataset:
  `(n)-[:IN_DATASET]->(d:Dataset)` and `d.name`. The mapping spec no longer
  owns `dataset_name`, and the vocabulary term `ddigraph:datasetName` is
  gone. For `label` on Dataset nodes, read `name`. A DDI-CDI node's
  `label` no longer falls back to its `name`: it comes only from a
  `displayLabel` or `LabelForDisplay`.
- **A DDI-CDI correspondence table holds its concept maps by
  `HAS_CONCEPT_MAP`,** as a concept system correspondence does. 0.5 wrote
  a plain `HAS`, the type a logical record's variables have. Match
  `(:CDICorrespondenceTable)-[:HAS_CONCEPT_MAP]->(:CDIConceptMap)`
  instead.

**Backends, RDF and SHACL.**

- **A DDI-L text keeps each of its languages.** A name, label,
  description, category label, question or measurement text, or title
  keeps one text per language. `p` holds the primary one (no language, or
  else the tag that sorts first), and `p_translations` and
  `p_translation_langs` the rest. The RDF export writes every language
  under `p`'s predicate. `name` is now a text in every flavor, and DDI-L
  nodes gain `description`. In SPARQL, match a name with
  `FILTER(str(?n) = "X")` and one label with `FILTER(lang(?l) = "en")`.
- **A DDI-L node keeps its `r:UserID` elements** in `user_ids` and
  `user_id_types`. The RDF export links each as a `ddigraph:UserID` with
  `ddigraph:userId`, `ddigraph:userIdType` and `ddigraph:userIdValue`:
  four new terms; the namespace stays `1.0`.
- **`to_networkx` returns the NetworkX lens's graph.** A node's ID is its
  key, not `"Label:key"`. Its type labels are `node_labels`, a sorted
  list, not `node_type`. `identity` is the text form, and `memberships`
  maps each dataset to its provenance. A text property `p` is `p` and
  `p_lang`. An edge's key is `(type, ordinal)`. `flatten_lists` and
  `ddigraph.backends.networkx.node_id` are gone. To write GraphML, copy
  the graph with scalar attributes only.
- **`to_dataframes` returns the pandas lens's frames.** `nodes` has `key`,
  `node_labels` (a sorted list, not `node_label`), `identity`,
  `unresolved_reason`, `source`, `flavor` and `line`, then one column per
  property. A new `memberships` frame has one row per node and dataset
  that holds it. `relationships` is `start`, `type`, `end`, `ordinal` and
  `resolution`, joined on `nodes.key`. The `node_id`, `start_label`,
  `start_id`, `end_label` and `end_id` columns are gone.
  `RELATIONSHIP_COLUMNS` moved to `ddigraph.lens.pandas`.
  `GraphFrames.of(label)` still works.
- **`write_gremlin` keys vertices by `key`.** Look a vertex up with
  `g.V().has("key", key)`, not `has(label, "node_key", ...)`. A vertex
  carries `identity`, `unresolved_reason` on a stub, and its properties,
  with a text property `p` as `p` and `p_lang`. `label` is still written
  as `ddi_label`. An edge carries `ordinal` and `resolution`. Each node
  gets an `IN_DATASET` edge to the Dataset vertex with `source`, `flavor`
  and `line`, and `GremlinResult` gains `memberships`. Reload into an
  empty graph: vertices that 0.5 wrote do not match the new keys.
- **`ddigraph.rdf.reader.read_graph` reads only RDF that ddigraph wrote,
  one dataset at a time.** It takes `dataset_id`, and `chunk_size` is
  gone. A file that holds no dataset, or more than one without
  `dataset_id`, raises `ValueError`, as does a graph the RDF lens refuses.
  It used to skip the subjects it did not know. Export RDF that 0.5 wrote
  again with 0.6. `ddigraph.rdf.writer.build_graph(chunks, *,
  dataset_id=None)` replaces `base` with `dataset_id`.
- **Removed from `ddigraph.rdf.vocabulary`:** `DEFAULT_BASE_URI`,
  `subject_iri` (also from `ddigraph.rdf`), `property_field_for`,
  `relationship_type_for` and `is_ambiguous_predicate`. A subject IRI is
  now `ddigraph.urn.text(node.identity)`, and `read_graph` maps it back.
- **The SHACL shapes describe what 0.6 writes.** This covers
  `ddigraph.rdf.shacl.shapes_graph`, `ddigraph shapes` and
  `ddigraph validate`. The shapes are generated from the mapping spec,
  with one shape per flavor and type label. Each node has exactly one
  `ddigraph:key`. Each property it owns has at most one value, of its
  datatype, as a plain or language-tagged literal or as an `rdf:List`; a
  text has one literal per language and at most one plain one. A
  required property must be present, except on a stub. The shapes no
  longer check a relationship's class. An RDF file that 0.5 exported
  reports violations, so export it again with 0.6.
- **`ddigraph.ir.parse()` reads the whole file before its first chunk,
  and its stream comes in a new order.** This covers `iter_graph()` too.
  First comes the Dataset node, then the nodes in document order, then
  the stubs. Next come the links written as they are, in document order:
  DDI-L `CONTAINS`, and the Codebook links to and from the Dataset node.
  Last come the references and entry points, each once, sorted by start,
  type, ordinal and end. A Codebook edge no longer comes as soon as both
  of its ends are read. Each relationship still comes after both of its
  ends, and the graph is the same. Errors still come in document order:
  the first error in the file is raised, and chunks read before it may
  already be written, as in 0.5. A strict parse (`recover=False`) raises a
  syntax error the same way: after the chunks of the nodes read before it.
  If your code relied on the order of nodes and edges in the stream, sort
  them yourself.
- **Codebook unresolved references are reported in document order.**
  `ParseReport.unresolved`, and the `unresolved` field of a load's result,
  now list the reasons in the order the file first meets them, as DDI-L
  and DDI-CDI already did. ddigraph 0.5 listed a Codebook file's
  `not_in_file` references last. With `resolve="fail"`, a Codebook file
  is refused on its first unresolved reference in document order,
  `wrong_label` included, so the message can name a different reference
  than 0.5 did. The report's `references` and `resolved` then count only
  the references before it.

### Upgrading: parsing, settings and logs

These change output that you may already depend on. Each one fixes
something that was wrong, but check them before you upgrade.

- **Codebook variables keep what each `<var>` says** (see Fixed).
  Variables gain their name, label, question, concept and universe. The
  empty placeholder nodes 0.5 invented (`series_N`, `group_N`, `event_N`,
  a Concept named after a category label, and a Citation for every
  `<biblCit>`) are gone, and a `<var>`'s question and universe get one
  node each. A `<concept ID="...">` links to the Concept node with that
  ID.
- **`--session-timeout` / `DDIGRAPH_SESSION_TIMEOUT` is deprecated.** The
  driver has no such option, so the setting made every Codebook load fail.
  It is now ignored with a warning; use `--transaction-timeout`.
- **TLS settings from the environment now apply.** `DDIGRAPH_ENCRYPTED`
  and the other TLS variables, including from `.env`, used to be ignored
  unless also given as flags. With a `neo4j+s://` or `neo4j+ssc://` URI,
  TLS options are now dropped with a warning instead of crashing the
  driver. A blank TLS variable, such as `DDIGRAPH_ENCRYPTED=` in `.env`,
  now means no value: a blank `DDIGRAPH_ENCRYPTED` or
  `DDIGRAPH_VERIFY_HOSTNAME` stopped every command with a validation error.
- **lxml 6.2.0 or later is required.** It fixes several security issues,
  among them GHSA-59qx-3jjv-x996, a crash of `iterparse` on a malformed
  entity. 6.1.3 fixed CVE-2026-41066, an XXE through `iterparse`.
- **libxml2's size limits stay on.** The loaders lifted them for every
  file. A file with a text node over 10 MB, a tree deeper than 256 levels
  or a name over 50,000 characters now fails with `XMLLimitError`, a
  `ValueError` that says what to do. So does a file with 100 or more XML
  syntax errors, even without `--strict-parsing`: libxml2 reports only the
  first 100, and past them it can go over a limit without a report. If you
  trust such a file, set `DDIGRAPH_XML_HUGE_TREE=true` (`xml_huge_tree`,
  `--tune xml_huge_tree=true`, or `huge_tree=True` in Python). With it on,
  a file with many errors is read, with a warning. Such a load stops
  part-way through the file, so what it read before the error may already
  be written, after any `--replace` purge. With `--strict-parsing` or
  `--resolve fail`, the file is read whole before anything is written.
- **A file that declares an entity with XML markup in its text is
  refused.** libxml2 left the entity unexpanded in the tree but still
  reported the elements in its text, so the loaders read them as if the
  document held them. Replace each such entity with its text.
- **Format detection is stricter.** A `DDIInstance` root is now
  `lifecycle`, so `validate` checks it against the DDI-L schema. It used to
  be `codebook` and loaded through the Codebook loader. `load`, `preview`
  and `export` now refuse it: only a `FragmentInstance` can be loaded
  (`--format codebook` still reads it as Codebook). An empty file, a
  file with no root element and an unknown root raise `ValueError`, which
  names the root and the roots ddigraph reads. An unknown root used to be
  read as Codebook, or as DDI-L when it held `<Fragment>` children, or as
  DDI-CDI when its tag held `ddi-cdi`; now only a `Wrapper` root or a
  DDI-CDI namespace is DDI-CDI. `ddigraph.detect()` raises instead of returning `"unknown"`. The CLI
  reports each case as a message, not a traceback, and `ddigraph validate`
  exits 2.
- **`validate()` reports unexpanded entities.** Each entity reference
  left unexpanded in element text (anything beyond the five built-ins and
  character references) is reported as an issue, and the schema check is
  skipped. ddigraph never expands them in element text, and the DDI-L
  schema validator failed with an internal error on them. An entity used
  in an attribute value is expanded and checked as usual.
- **Log lines show their fields.** The log format prints each record's
  `extra=` fields after the message as sorted `key=value` pairs (see
  Fixed). A parser that reads ddigraph's logs may need updating. The
  "Recovered DDI XML parse error" warning sends the parser's message as
  `parse_error`, not `message`.

### Security

- **Every XML parse of user input is hardened.** Format detection,
  `ddigraph validate` and the Codebook, DDI-L and DDI-CDI readers now share
  one parser setup (`ddigraph.utils.parsing.secure_iterparse`,
  `secure_parser`, `secure_parse`). Entities in element text are never
  expanded, no DTD is loaded and nothing is fetched over the network, so a
  file cannot read local files (XXE) or call out to a server. Detection
  and validation used lxml's defaults before. libxml2 still expands an
  entity the file declares itself in an attribute value, and a file whose
  entities expand far beyond its own size ("billion laughs") is always
  refused. The limits hold with the libxml2 2.11 that the lxml wheels for
  Windows bundle, too: it reports each limit with a generic error code,
  and on a value over 10 MB a recovering parse there stopped at once and
  loaded nothing, without an error. Python opens every file, so libxml2 no
  longer gunzips one:
  `validate --flavor codebook` turned a 19 KB gzip upload into about
  620 MB of memory.
- **An RDF file is read without fetching anything.** `ddigraph.load`,
  `ddigraph load`, the HTTP API's `/load` and `validate --shapes` read RDF
  with rdflib. Its JSON-LD parser fetches each `@context` a file names,
  over the network with no timeout or from a local file, and its RDF/XML
  parser expands the entities a `DOCTYPE` declares. So an upload could
  make the server send a request, show which of its local files exist,
  or hang the job worker for good. ddigraph now refuses a JSON-LD file
  that has an `@context` string at any depth (in a list, a list of lists
  or a scoped context) or an `@import`, and an RDF/XML or TriX file with
  a `DOCTYPE`. The files ddigraph writes have neither.
- **A cyclic `rdf:List` is refused.** Reading an RDF file whose list
  property loops back on itself ran forever and grew memory until the
  process was killed, which on the HTTP API also blocked the job worker.
  The RDF lens now raises `ValueError` (`... is a cyclic rdf:List`).
- **A recovering parse fails loudly at a safety limit.** It used to stop
  at the limit and quietly drop the rest of the file. Each attribute
  value, namespace URI and text node is also held to the 10 MB limit
  (1 GB with `xml_huge_tree`) before the reader gets it, since libxml2
  keeps an over-long attribute value or namespace URI in a recovering
  parse. The errors are counted as the file is read, so a file with 100
  or more stops early; what was read before that may already be written. With `xml_huge_tree` already
  on, an `XMLLimitError` says the limit cannot be lifted, not to turn the
  setting on. Warnings, such as a relative namespace URI, do not count
  toward the 100.
- **A file's tag names can no longer change the Cypher a load sends.**
  0.5's DDI-L writer built labels and relationship types from the file's
  tag names. Every label, relationship type and property a load writes now
  comes from the mapping spec, and the Neo4j lens refuses a chunk that
  holds anything else before it writes any of it.
- **The HTTP API checks a request before reading its body.** The rate
  limit, the bearer token and a declared size more than 64 KB (room for
  the form) over `DDIGRAPH_API_MAX_UPLOAD_MB` are checked first, so such a
  refused request (401, 403, 413 or 429) never puts its upload on disk. A
  file just over the limit, or a body sent without a `Content-Length`, is
  cut off with 413 once it passes the limit.
- **The HTTP API caps its job queue.** At most 10 jobs wait or run at
  once, since each waiting load keeps its upload on disk. Past that,
  `/load` and `/bootstrap` answer 503 with `Retry-After`.
- **`ddigraph serve` ignores `X-Forwarded-For`,** so a client on the same
  machine cannot get round the rate limit by forging it. Behind a proxy,
  run `uvicorn --factory ddigraph.server:create_app --proxy-headers
  --forwarded-allow-ips <proxy>` to count each client on its own.

### Fixed

- **A DDI-L reference with no `TypeOfObject` is kept.** It was dropped
  without a word. Its stub takes the label its tag names, such as
  `CodeList`, or else `Identifiable`. Both engines.
- **A DDI-L 3.3 condition is read from `r:CommandContent`,** such as
  `WORK = 1` in an `IfThenElse`. Both engines.
- **XML is read the same way under lxml 6.2.** lxml 6.2's `iterparse`
  drops the elements it read just before an error. It also closes the open
  elements of a parse that libxml2 stopped. So detection failed on a small
  file with a later error, the elements before a syntax error were lost, and
  a parse that stopped at the depth limit after 100 errors was read with a
  warning. ddigraph now reads through its own `XMLEventReader`, which
  `secure_iterparse` returns in place of lxml's `iterparse` and which is
  used the same way.
- **A DDI-L code keeps its value.** A DDI 3.2 or 3.3 `Code` node now has
  a `value` property, such as `1`, read from `r:Value` by both engines.
  Before, the value was dropped.
- **A DDI-L category stays in its code list's SKOS scheme.** DDI 3.2 and
  3.3 give each code an ID of its own, so 0.6 makes the code a node, and the
  `HAS_CATEGORY` edge starts at the code. The RDF export then put the
  category `skos:inScheme` the code, which is not a scheme, so a SKOS tool
  found no concepts in the code list. The vocabulary's
  `ddigraph:hasCategory owl:inverseOf skos:inScheme` said the same to a
  reasoner. The export now puts the category in the code list's scheme,
  through the code when there is one. The vocabulary declares
  `hasCategory` with no `inverseOf`, since it is the inverse only when it
  starts at a code list. A file whose codes have no ID exports as before.
- **A DDI-CDI correspondence is XKOS from end to end.** The RDF export wrote
  no `xkos:madeOf` from a correspondence table to its concept maps, since
  the graph linked them by a plain `HAS`. It also wrote no
  `xkos:sourceConcept` or `xkos:targetConcept` for a concept map's two
  concepts. Now a correspondence table holds its concept maps by
  `HAS_CONCEPT_MAP`, which is `xkos:madeOf`. A concept map's `HAS_SOURCE`
  and `HAS_TARGET` are `xkos:sourceConcept` and `xkos:targetConcept`.
  Other DDI-CDI classes use `HAS_SOURCE` and `HAS_TARGET` too: a
  correspondence table's source is a level, not a concept. So only an edge
  from a concept map gets the XKOS term, and the vocabulary declares neither
  type a subproperty of it.
- **DDI-L 4.0 validation works on Windows.** The 4.0 schema's `decimal` type
  is bounded at +-(2**96 - 1), a number of 29 digits that lxml's Windows
  wheels cannot read, so `ddigraph validate --flavor lifecycle4` failed
  there for every file. ddigraph drops those two bounds from the schema in
  memory, on every system, so each validates alike; the type's 29-digit
  `totalDigits` still holds. `scripts/nsjail_config.py` now writes
  `/dev/urandom` and the system libraries as Linux paths on any system, and
  a store test escapes the path in its expected message: the test suite
  passed neither on Windows.
- **`scripts/update_schemas.py` no longer stops at DDI-Lifecycle 3.x.**
  Its `ddi-l` family asked for a `v3.3` tag that `ddialliance/ddi-l_3`
  never had (its tags are `DDI_3.1`, `DDI_3.2` and `DDI_3.3`), so a run
  of all families failed there with HTTP 404, after it had already
  rewritten the families before it but before it wrote `manifest.json`.
  No tag holds the `v3_1`/`v3_2`/`v3_3` tree of `schemas/ddi` either, and
  its 3.3 schemas carry local patches, so `ddi-l` is now vendored: the
  script checks it with `--check` and refuses to sync it, and a run of
  all families skips it. The script now writes the manifest after each
  family, so a later failure no longer leaves synced schemas the
  manifest does not match, and writes text files with LF line ends, so
  a refresh on Windows records the checksums a checkout has, and lists
  the files in the same order on every system, and writes the manifest
  with LF line ends, so `git status` no longer flags it after a run on
  Windows. DDI-C is
  pinned to its `2.6` tag, not the `master` branch.
- **DDI-Codebook 2.6 is the publication edition (2026-04-15)**, not the
  final review edition. `accsPlac` gains the agent attributes
  (`affiliation`, `abbr`, `agentIdentifier`, `typeOfAgentIdentifier`,
  `isPersistentIdentifier`, `agentType`) and `grantNo` gains `fundAgRefs`;
  the metamodel, the generated tables and the Rust engine's tables are
  rebuilt from it. The edition puts every `xs:annotation` first in its
  `xs:attribute`, so the schema compiles as published, and the in-memory
  repair `ddigraph.validation` applied to the 55 it misordered is gone.
- **The test suite skips, not fails, where an optional extra is missing.**
  A documented example that ddigraph refuses for want of an extra (its
  `pip install "ddigraph[...]"` message, or a missing optional package)
  skips when that extra is really absent, and fails as before when it is
  installed. The lens-order invariant and the conform tests leave out the
  lenses whose library is missing. `ddigraph.match.candidates`, and so
  `ddigraph match`, now refuses a dataset the store lacks before it needs
  the `match` extra.
- **rdflib's `NTSerializer always uses UTF-8 encoding` warning is gone**
  from `ddigraph export --format ntriples` and `ddigraph shapes --format
  ntriples`: both now pass the encoding.
- **`ddigraph load` and `ddigraph.load()` write DDI-CDI.** The CLI sent a
  CDI file to the Codebook loader, and `ddigraph.load()` raised
  `NotImplementedError`. `load --format` accepts `cdi`.
- **CDI edges to abstract or inherited classes are no longer dropped.**
  0.5 matched each edge end by the class the association declares, not
  the label its node was written with. An edge to a `MeasureComponent`
  (declared `DataStructureComponent`), to an `Organization` (declared
  `Agent`), or carried by an `InstanceVariable` (declared on
  `ConceptualVariable`) matched no node and was lost, about 72 association
  endpoints in all. Edges now name their ends by key.
- **Edges that arrive before their nodes are no longer dropped.** 0.5 wrote
  each chunk's relationships with that chunk, so an edge to a node in a
  later chunk found nothing, and still counted as written. The IR puts
  both ends of an edge before the edge.
- **A Codebook load no longer loses `<var>` content.** 0.5's streaming
  parser cleared each handled child element (`<labl>`, `<qstn>`,
  `<concept>`, `<universe>`) as soon as it ended, before the variable that
  contains it was read. Every Variable therefore had no name or label, no
  `ASKED_AS` question, and a concept taken from a category label. The same
  loss hit citations, file descriptions, cubes, variable groups and the
  study description. `var/@name` is now the variable's name, and `var/txt`
  its description.
- **`--replace` works for Codebook datasets.** 0.5's purge statement
  failed on Neo4j 5.26, and would have found no member to delete. It now
  deletes the dataset and its members, keeping any node another dataset
  also uses.
- **`--transaction-timeout` no longer breaks a Codebook load.** 0.5 passed
  it in a way that made every Codebook write fail with a `TypeError`. It
  now applies to `ddigraph bootstrap` (see Upgrading to 0.6.0).
- **`ddigraph.load(..., dry_run=True)` writes nothing.** The DDI-L branch
  never passed the flag on, so a dry run wrote the file, and with
  `replace=True` deleted every DDI-L node first. `Settings.dry_run` and
  `DDIGRAPH_DRY_RUN` are honoured for every flavor too. A DDI-L dry run
  now counts what it would write, as the other flavors do.
- **`ddigraph load survey.ttl` auto-detects RDF.** The `--dataset-id`
  check parsed every file as XML first, so Turtle, JSON-LD and N-Triples
  crashed, and RDF/XML was asked for a dataset id. `--validate` on an RDF
  file now points to `ddigraph validate` instead of an XML traceback.
- **`--dry-run` no longer writes RDF or CDI input.** 0.5 wrote it
  anyway.
- **TLS options work.** `--trusted-certificates`,
  `--trusted-certificates-file` and `--verify-hostname` were passed to the
  driver as raw strings or unknown keys and crashed it. They are now
  translated into the driver's trust objects and SSL context, and the
  Python API applies them, and the pool settings, too.
- **The French site no longer shows English theme text,** and English
  readers get an English 404 page: the French build ran last and
  overwrote the site-root `404.html`.
- **Codebook question items without an ID are no longer dropped after the
  first batch.** Their fallback key restarted at `question_item_1` on every
  flush, and the duplicate check then skipped them.
- **Codebook elements no longer take identifiers from nested references.**
  When an element had no identifier of its own, its `reusable_*` fields
  came from its first nested `*Reference`, and so did a collection
  instrument's `id`, `urn`, `agency` and `version`. Only direct children
  are read now.
- **A duplicate Codebook `<var>` ID no longer leaves a partial load.** It
  raised `ValueError` mid-stream, after earlier batches were written. The
  first element with each key is now kept, and `LoadResult.conflicts`
  lists the others. With `--strict-parsing`, the file is refused before
  anything is purged or written (see Upgrading to 0.6.0).
- **DDI-L relationships attach to the right nodes.** 0.5 matched an edge's
  ends on `fragment_id` alone, so an edge could attach to any node with
  that ID, whatever its label. Edges now name their ends by key.
- **Loads run in managed write transactions** (`execute_write`), not as
  auto-commit `session.run` calls, so the driver retries them on transient
  errors.
- **A DDI-L document that is not a FragmentInstance fails clearly.**
  Loading, previewing or exporting one used to produce nothing, without a
  word. It now raises, and `load` raises before any purge. The root is
  read with the same recovery setting as the rest of the file, so a
  recovering load still reads a root tag with a fixable error.
- **Log records keep their context.** `ddigraph.logging.get_logger`
  returned a stdlib `LoggerAdapter`, which replaced the `extra=` of every
  call with its own empty one, so fields such as `dataset_id` and `path`
  never reached a handler. They do now, and the log format prints
  them, quoting values that would break the line. An `extra` key that names
  a standard record attribute, such as `message`, is kept as
  `extra_message` instead of raising `KeyError`.
- **A Codebook `nCubeGrp` links to the cubes its `nCube` attribute names.**
  DDI-Codebook 2.6 lists a group's cubes in that attribute, as `varGrp`
  lists its variables in `var`, but the parser read only `nCubeRef`
  children, which 2.6 does not declare. So a 2.6 file got no `GROUPS`
  edge from an `NCubeGroup`. The metamodel check found it.
- **The tests ignore your own connection settings.** `Settings` reads
  `DDIGRAPH_*` and Aura's `NEO4J_*` names from the shell and from a `.env`
  file. So an Aura `.env` in the checkout made ten tests fail on its
  database name and its `neo4j+s://` address. Each test now starts with
  none of these set and no `.env` file read. Also,
  `resolve_credentials_source({})` now describes the empty mapping it is
  given. An empty mapping made it read the process environment instead.
- **The demo's audit scripts read the 0.6 graph.** They still queried the
  retired `EntryPoint` label and `fragment_id`, read categories straight
  off a code list, and counted `DDINode` as a type, so most sections came
  back empty or null; the standalone script's Cypher did not parse.
  `demo/audit_graph.py` now does both jobs with 0.6 queries and needs only
  the neo4j driver; `audit_other_nodes.py` moved from `audit/` into
  `demo/` and looks a node up by `--urn` or `--key`; `audit/` is gone. A
  test checks every Cypher string in `demo/` against the schema, and CI
  plans each one on Neo4j 5.
- **The package metadata names the schemas' licence.** The wheel ships the
  DDI Alliance's XML schemas, which are CC-BY-4.0, but declared MIT only.
  It now declares `MIT AND CC-BY-4.0` (PEP 639) and ships
  `schemas/license.txt` and a NOTICE that credits the DDI Alliance. The
  ddigraph-core stand-in ships its LICENSE too.
- **A closed pipe ends a command quietly.** `ddigraph ... | head -n 1`
  could end in a `BrokenPipeError` traceback. The command now exits with
  status 1 and prints nothing more, as Python's `signal` docs advise. So
  it does on Windows, where the error is an `OSError` with `EINVAL`.
- **`--strict-parsing` reports a syntax error in one line.** `load` and
  `store add` ended in a traceback on a file that is not well-formed XML,
  since lxml's `XMLSyntaxError` is not a `ValueError`. They now print the
  file, the line and libxml2's message, and exit with status 1.
- **The entity-bomb message has one period.** libxml2's message ends with
  one, and both engines added another: `xmlCtxtSetMaxAmplification..`.
- **`validate` counts every issue.** Its result line counted only the
  issues `--max-issues` let it show. It now gives the total, and how many
  it shows: `Result: invalid (22 issue(s), showing 3)`. The log of
  `ddigraph.validation.validate` counts them all too.
- **A setting out of range is a usage error.** `--memory-limit 8`, or the
  same value from the environment or `.env`, printed pydantic's traceback.
  The CLI now names the setting and the rule it broke, and exits with
  status 2.
- **A load names `.env` as its credentials' source.** With the connection
  in `.env` and none in the shell, `load` said its credentials came from
  the defaults. It now says `legacy NEO4J_* variables in .env`, or
  `DDIGRAPH_* variables in .env`.
- **The docs lint matches a retired name whole.** It flagged the retired
  `EntryPoint` label inside the RDF predicate `ddigraph:hasEntryPoint`.

### Added

- **Python 3.15 support.** `requires-python` is now `>=3.12,<3.16`, the
  package lists the 3.15 classifier, and mypy checks against 3.15. CI's
  3.15 leg installs from `uv.lock` and can now fail a build, like the
  other legs. The publish workflow tests on 3.15 too.
- **The DDI-Lifecycle 4.0 and DDI-CDI 1.1 schemas.** The package now
  bundles the DDI-Lifecycle 4.0 public review XML schema
  (`schemas/ddi-l4`) and the DDI-CDI 1.1 beta XML schema and ontology
  (`schemas/ddi-cdi-1.1`). Neither standard is final, so they back
  experimental flavors only. `scripts/update_schemas.py` can now pin
  single files at URLs by their SHA-256 (`--family ddi-l4`), since
  DDI-Lifecycle 4.0 has no release archive yet.
- **`ddigraph.urn`: one identity per node,** the start of 0.6.0's single
  graph model. A node is a `Urn` (agency, ID, version), a `Scoped` ID
  (dataset, local ID) or a `Derived` one (parent key, role, content hash,
  ordinal). Each has an injective, percent-encoded text form that
  `parse()` reads back exactly, and a BLAKE3-128 `key()` (scheme
  `b3-128/1`). `content_hash()` hashes an element's properties in a
  documented canonical MessagePack encoding, and `version_key()` orders
  DDI versions by value, so 1.10.0 sorts after 1.9.0. Golden vectors in
  `tests/fixtures/urn_golden.json` pin the encoding. The new IR types are
  in `ddigraph.ir`. `msgspec` and `blake3` join the core dependencies.
- **`ddigraph.ir.parse()`** reads a DDI-Codebook 2.x, DDI-Lifecycle
  FragmentInstance or DDI-CDI 1.0 file as a stream of IR chunks. The first
  chunk holds the one Dataset node, and edges across chunks are kept.
  - **Codebook:** an ID is scoped to the dataset. An element without one
    gets an identity derived from its parent, its role and a hash of its
    content, so inserting an element changes no other key.
  - **DDI-L:** a node is its agency, ID and version. An identifiable nested
    in another, such as a `Code` in a `CodeList`, is a node of its own,
    which its parent `CONTAINS` in document order.
  - **DDI-CDI:** it reads the dialect of the bundled CDI XSD (a
    `ddiIdentifier` is a DDI URN, any other identifier is scoped to the
    dataset), and still reads the earlier `Identifier/StringValue` one.
    Objects in a `Wrapper` inside `DDICDIModels` are read too.
  - **References:** each one is an edge. One the file cannot resolve ends
    at a stub that records why. `resolve="latest-declared"` takes the
    highest version declared by the same agency, ordered by value (1.10
    after 1.9), and never crosses agencies; `resolve="fail"` raises. When
    two elements claim one key, the first is kept and the second reported
    as a conflict in a `ParseReport`, which also counts the references.
  - **Languages:** a language is a BCP 47 tag. `en_US`, which the DDI
    schemas do not allow but some files hold, is read as `en-US`; an
    empty `xml:lang` means no language, as in XML, and so does a value
    that is no tag or is longer than 255 characters (each text holds its
    language, so a long `xml:lang` over a whole file would be copied into
    every text). The Rust engine reads it the same way.

  Every load, export, preview and backend now reads its file with
  `ir.parse()`.
- **`python -m ddigraph.conform run`** checks that every lens gives back
  the graph `ddigraph.ir.parse()` reads. `--corpus DIR` parses each DDI
  file in a folder, writes it to a fresh lens (`ir`, `rdf`, `networkx`,
  `pandas`, and `neo4j` when named with `--lens`), reads it back, and
  counts the differences by kind; it exits with 1 when it finds any. The
  `rdf` lens is read back through a Turtle file. The `neo4j` lens deletes
  every node in its database, so it runs only when named; a run without
  `--lens` ends with a line naming the lenses it left out. `--generated N`
  adds N documents from `ddigraph.testing` (Codebook, DDI-L and DDI-CDI in
  turn), the same ones every run on one Python and Hypothesis version.
  Over the fixtures and 300 generated documents it finds no difference,
  and a test fails if any count rises.
- **Lenses over the IR (`ddigraph.lens`).** `Neo4jLens`, `MemoryLens` (no
  extra), `NetworkXLens`, `PandasLens` and `RDFLens` write an IR stream
  and read it back, and follow one set of rules, written in
  `ddigraph.lens.memory`:
  - Each node joins its dataset with its provenance; in Neo4j that is an
    `IN_DATASET {source, flavor, line}` edge.
  - A reload sets the properties the spec owns and keeps the ones a user
    added. A real node fills a stub in place.
  - A node that datasets of two flavors hold, such as a DDI-L Category
    that a DDI-CDI file refers to by its URN, has a type label for each,
    and each dataset reads it with its own. A write that would leave
    another dataset with no type label of its flavor, or two, is refused
    (`ddigraph.lens.memory.check_held`): `lifecycle` and `lifecycle4`
    share labels, as do `cdi` and `cdi11`.
  - `purge()` removes a dataset and keeps the nodes another dataset holds.
    Neo4j purges in batches.
  - A stream that breaks the spec is refused before anything of its chunk
    is written: an unknown label, type or property, a value of the wrong
    type, a list of mixed types, an integer past 64 bits, a language that
    is no BCP 47 tag, or an edge to a node that is neither in the stream
    nor stored.
  - The RDF lens names a node by its identity, keeps language tags and
    list order, gives `name` and `title` their own predicates, and writes
    the same Turtle for the same stream.

  PutGet, GetPut and Isolation hold for every fixture and for generated
  documents. Every load, export, preview and backend now writes through
  them (see Upgrading to 0.6.0).
- **`--resolve exact|latest-declared|fail`** on `ddigraph load`, and
  `resolve=` on `ddigraph.load`, `ddigraph.aload` and `/load`. It sets how
  a reference to a versioned DDI object finds its end. The default,
  `exact`, needs the version the reference names. `fail` refuses the file
  before anything is purged or written: the file is read once without
  writing, as strict parsing does.
- **`ddigraph bootstrap --drop-legacy [--dry-run]`**, with
  `bootstrap(drop_legacy=..., dry_run=...)` and `/bootstrap`'s
  `drop_legacy` and `dry_run`. It drops the constraints and indexes
  ddigraph 0.5 made, or in a dry run only lists them, before it makes the
  0.6 schema.
- **`--replace` works for every format,** DDI-CDI and RDF included: the
  dataset is deleted, then loaded, and nodes another dataset also holds
  are kept. The first chunk is read before the purge, so a file whose
  root is refused purges nothing.
- **`ddigraph load` needs no `--dataset-id` for a Codebook file:** like
  `ddigraph.load`, it defaults to the file name without its extension. An
  RDF file loads into the dataset it holds. `ddigraph.load` and `/load`
  now read RDF files (`.ttl`, `.nt`, `.jsonld`, `.rdf`) too.
  `ddigraph.aload` and `ddigraph.abootstrap` run the sync code in a worker
  thread.
- **The ddigraph vocabulary (`ns/1.0/vocabulary.ttl`) defines the terms
  the RDF export uses for the graph itself:** `ddigraph:key`,
  `unresolvedReason`, `name`, `ordinal`, `resolution`, `Membership`,
  `member`, `dataset`, `source`, `flavor` and `line`. It is generated from
  the mapping spec, and drops the 0.5 identity predicates and
  `ddigraph:inDataset`.
- **Helpers to write an IR stream to any lens:**
  `ddigraph.backends.write(lens, chunks, *, dataset_id=None)`,
  `dataset_of(chunk)` and `stream_dataset(source, dataset_id)`.
  `ddigraph.rdf.reader.datasets(graph)` lists the datasets an RDF graph
  holds. `ddigraph.exporter.NODE_COLUMNS` and `RELATIONSHIP_COLUMNS` name
  the first CSV columns.
- **`ddigraph.mm`: the mapping spec,** the one place 0.6.0's graph model
  is written down (`src/ddigraph/mm/overlay/`, one TOML file per flavor). For every
  label of every flavor it gives the identity rule, the properties a lens
  owns (with type, and whether each is required) and the indexes; for
  every relationship type, the labels it joins and whether it carries an
  ordinal. `ddigraph.mm.load_spec()` reads and checks it.
  `scripts/generate_schema_definitions.py` generates
  `schema/_generated/model.py` from it: the labels, the owned properties,
  the DDL (one `key` constraint on `:DDINode` plus range indexes, all named
  `ddigraph_*`) and the Cypher the Neo4j lens runs.
- **`scripts/xsd_coverage.py --emission`** measures element coverage by
  what `ddigraph.ir.parse()` emits: one minimal document per identifiable
  element, parsed, and checked for a node with the element's label and ID.
  Coverage is 100% for DDI-L (189 elements), DDI-Codebook (73) and DDI-CDI.
  For DDI-CDI it leaves out the 49 structured datatypes that have no
  identifier, and the `Wrapper` and `DDICDIModels` containers.
- **`ddigraph.testing`** (the new `testing` extra): Hypothesis strategies
  `codebooks()`, `fragment_instances()` and `cdi_wrappers()` that draw small
  DDI-Codebook 2.6 and DDI-Lifecycle 3.3 FragmentInstance documents, and
  DDI-CDI Wrapper documents in the dialect of the bundled CDI XSD, which
  they validate against. They include odd IDs, elements without IDs, nested
  and ordered references, references to missing targets and versions, a
  second agency, and labels in several languages.
- **An HTTP API**, in the new `api` extra (`pip install "ddigraph[api]"`,
  FastAPI and uvicorn), started with `ddigraph serve [--host] [--port]`
  (default `127.0.0.1:8000`). `GET /health`, and `POST /detect`,
  `/preview`, `/validate` and `/export` on an uploaded file, need no
  database. `POST /load` and `POST /bootstrap` write to Neo4j, need
  `Authorization: Bearer <DDIGRAPH_API_TOKEN>`, and run as jobs. Each
  answers 202 at once with `{"job_id", "status"}` and a `Location` header.
  One worker runs the jobs in order, off the event loop, so the other
  endpoints keep answering during a load. `GET /jobs/{job_id}` reports
  `queued`, `running`, `succeeded` or `failed`, with UTC timestamps and the
  load result or an error. The server keeps the last 100 finished jobs.
  Uploads over `DDIGRAPH_API_MAX_UPLOAD_MB` (default 100) get 413.
- **HTTP API access control and rate limit.** Once `DDIGRAPH_API_TOKEN` is
  set, every endpoint but `/health` needs it, `/docs`, `/redoc` and
  `/openapi.json` included. `DDIGRAPH_API_PUBLIC_READS=true` keeps the
  read endpoints and the docs open. With no token, the read endpoints stay
  open and `/load`, `/bootstrap` and `/jobs` answer 403. Each client (by IP
  address) may send `DDIGRAPH_API_RATE_LIMIT` requests a minute (default
  60, `0` turns it off). Past that, the answer is 429 with `Retry-After`.
  `/health` does not count.
- **`huge_tree` keyword** (default `False`) on `ddigraph.detect()`,
  `ddigraph.preview()`, `ddigraph.export()`, `ddigraph.iter_graph()`,
  `validate()` and `validate_shapes()`, `ddigraph.ir.parse()` and
  `detect_ddi_format()`, and the backends' `graph_chunks()`,
  `to_networkx()`, `to_dataframes()` and `write_gremlin()`. The CLI and the
  HTTP API pass `xml_huge_tree` to every one they call. Also new:
  `ddigraph.utils.parsing.XMLLimitError`, `checked_events` and
  `raise_for_limits`.
- **CI installs from `uv.lock`.** The blocking build legs and the
  `docs-cypher` job use `astral-sh/setup-uv@v9.0.0` with uv 0.11.32. They
  run `uv lock --check` and `uv sync --locked`, so CI tests the pinned
  versions and fails when the lock file drifts from `pyproject.toml`.
  `scripts/ci_local.sh [--fast]` runs the same gate list locally, and
  `scripts/live_smoke.sh` holds the live Neo4j load checks the
  `docs-cypher` job runs.
- A `docs-cypher` CI job plans every Cypher block in the docs with
  `EXPLAIN` on Neo4j 5, and runs the live lens, load, invariant and
  migration tests. It then loads the Codebook, DDI-L, DDI-CDI and RDF
  fixtures for real, and fails if a load writes fewer relationships than
  the IR plans.
- `tests/test_docs_lint.py` checks the docs' Cypher against the labels and
  relationship types of the mapping spec, the reference tables against
  the DDI-L frontend, a list of retired names, and README links.
- **Large files read in bounded memory.** `ddigraph.ir.parse()` takes
  `memory_limit`, the bytes its sorts may use (default 256 MB). The DDI-L,
  DDI-CDI and Codebook readers no longer keep every node's key and every
  reference in memory. They sort them with an external sort, and resolve
  references by a sort-merge join. At most two sorts run at once, each
  using up to 16 MB, or half the limit when that is less, so a limit
  above 32 MB leaves the parse as it is. What does not fit goes to
  temporary files in the system temporary folder (`TMPDIR`). They grow
  with the number of elements, about 1 KB each at peak (3.7 times the
  file for DDI-L, 19 times for a compact Codebook file), and are removed
  when the parse ends. The graph and the report do not change. One table
  still grows with the file: each Codebook element with no ID at the top
  level, such as a `<var>` with no `ID`, costs about 200 bytes until the
  file is read. `ddigraph load`, `export`, `preview` and `store add`,
  `ddigraph.load()` and `aload()`, and the HTTP API's `/load`, `/export`
  and `/preview` use `Settings.memory_limit_mb` (`--memory-limit`,
  `DDIGRAPH_MEMORY_LIMIT_MB`). `ddigraph.export()`, `ddigraph.preview()`,
  `iter_graph()` and the backends' `graph_chunks()` take `memory_limit`,
  in bytes. A parse of 400,000 elements peaks at 69 to 73 MB for every
  flavor, the same as at 50,000, where ddigraph 0.5.1's DDI-L parse grew
  to 393 MB. It is slower than 0.5.1, though: 1.5 times on Codebook and
  2.6 times on DDI-L at 400,000 elements. ddigraph 0.5.1 reads no element
  of a DDI-CDI file that follows the DDI-CDI XML schema, so DDI-CDI has no
  comparison.
- **`ddigraph.bench`, to measure large files.** `python -m ddigraph.bench
  run` writes synthetic DDI-L, DDI-CDI and Codebook files of the sizes you
  ask for (`--sizes`, default 50,000 to 400,000 elements). It reads each
  one with `ddigraph.ir.parse()` in a fresh process and records its wall
  time and peak memory. It checks them against `benchmarks/budgets.toml`
  (or `--budgets`; it stops if the file is not found), and exits with 1
  if a budget fails. `--before 0.5.1` also measures that release from
  PyPI, in a throwaway venv (needs uv).
  `ddigraph.bench.generate(flavor, n, seed=..., path=...)` writes one
  such file, valid against the bundled XSD. The runner is Unix only, and
  `import ddigraph` does not load it.
- **`ddigraph.store`: each dataset's graph on disk as numbered
  generations.** `Store(root)` keeps one folder per dataset, a `{n:06d}/`
  folder per generation and a `HEAD` file that names the current one. A
  dataset's folder name is its ID percent-encoded, upper case included,
  so two IDs never share a folder, even on a case-insensitive file
  system. An ID that encodes to more than 100 characters gets a shorter
  name that ends in `~` and a hash of the ID. On Windows without long
  paths, a whole path must fit in 260 characters, so keep the store's
  root short there. `Store.write(dataset_id, chunks, memory_limit=...)`
  sorts the nodes by key and the relationships by `(start, type, end,
  ordinal)`, and past the limit it spills into the new generation's
  folder. It writes them as segments of MessagePack blocks of up to 1,000
  rows. A `MANIFEST.json` records the number, the UTC creation time, the
  key scheme, the counts, each segment's SHA-256, and each block's first
  key and offset. A write is atomic: every file and folder is fsynced
  before `HEAD` is replaced. So a killed write leaves `HEAD` on the last
  complete generation, and the next write or `gc` removes what it left. A
  refused stream leaves the store as it was. A write or `gc` removes only
  the folders the store made: a numbered folder that holds other files, or
  is a link, stops it with an error before it removes any folder. The
  files a file browser leaves, such as `.DS_Store`, `Thumbs.db` and
  `desktop.ini`, do not count. Only one process at a time writes or gcs a
  dataset: each holds the dataset's lock (see `load --store`). A damaged
  segment, a `HEAD` that holds no generation number, or a `MANIFEST.json`
  that does not decode stops a read, write or `gc` with an error that
  names the file and says the store is damaged. One stream
  written twice gives byte-equal segments. `read()` streams a generation
  back in IR order: the Dataset node first, then the nodes, then the
  relationships, at most 1,000 to a chunk. `diff()` lists the added,
  removed and changed nodes, and the added and removed relationships, in
  one streaming pass. `as_of()` finds the generation that was current at
  a time; each generation is created at least a microsecond after the one
  before, so it tells them all apart. `gc(keep=N)` removes all but the
  newest N, and never `HEAD`.
- **`ddigraph store add|list|show|diff|gc`.** `add FILE` writes a DDI file
  as its dataset's next generation, under the dataset ID `ddigraph load`
  would use. `list` shows each dataset with its HEAD and its number of
  generations. It skips a folder with no numbered generation folder, such
  as `.git` in a store kept in git, and stops on a dataset whose `HEAD` or
  manifest is damaged. `show DATASET` prints a generation's
  manifest (`--generation N` or `--as-of ISO-TIME`), or with `--json` its
  graph in the shape of `export --format json`. `diff DATASET OLD NEW`
  prints the counts, or with `--json` the rows. `gc DATASET --keep N`
  removes old generations. Each takes `--store DIR`, and only `add` and
  `gc` write.
- **The CLI starts in half the time.** `import ddigraph` and the commands
  that need no database (`detect`, `export`, `preview`, `validate`,
  `shapes`, `store`) no longer import the Neo4j driver, which took most
  of the start-up. `ddigraph.load()`, `bootstrap()` and the other names
  from `ddigraph.api` import it on first use.
- **Settings `memory_limit_mb` and `store_dir`.** `memory_limit_mb` is the
  memory a load may use for sorting: set it with
  `DDIGRAPH_MEMORY_LIMIT_MB`, or with `--memory-limit MB` on `load`,
  `export`, `preview` and `store add`. It defaults to 256 and must be at
  least 16, and `store add` gives half to the parse and half to the
  store. `store_dir` (`DDIGRAPH_STORE_DIR`, `--store DIR`; default
  `ddigraph-store`) is the folder the store keeps its generations in. A
  leading `~` in it is your home folder, also in a `.env` file. Both can
  also be set with `--tune`.
- **`ddigraph load --store [DIR]`: a reload applies only what changed.**
  With `--store`, `DDIGRAPH_USE_STORE=true` or the setting `use_store`,
  a load writes the file as its dataset's next generation in the store
  (`store_dir`). The path is made absolute first, so the same file
  reached by another path gives the same graph. Then the load brings
  Neo4j to that generation. Each dataset has one marker, `(:DDILoad
  {dataset_id, generation, key_scheme, updated})`. If it names a
  generation the store still holds, matching the time it was created and
  its key scheme, the load applies the delta between the two
  generations, in this order: removed relationships; removed nodes, each
  deleted only when no other dataset holds it, as a purge does; added
  and changed nodes; added relationships. Each step goes in batches of
  `chunk_size` rows, streamed from the store in bounded memory.
  Otherwise (no marker, a generation gc removed, another key scheme, or
  `--replace`), the load purges the dataset and writes the whole
  generation. So a reload removes what the edited file no longer holds,
  and a reload of an unchanged file writes nothing. One exception: a
  relationship between two nodes that another dataset also holds stays
  when the file drops it, as a purge would keep it. It stays even once the
  other dataset no longer holds those nodes, until a load with `--replace`
  removes it. The load removes the
  marker before its first write, and writes it again, naming the new
  generation, after the last batch commits. A load stopped part way
  therefore leaves no marker, and the next load of the dataset, of the
  same file or an edited one, writes the whole generation. The parse and
  the store each get half of `memory_limit_mb`. `--strict-parsing` and
  `--resolve fail` still refuse a file before anything is written, and
  `--dry-run` writes nothing to the store. The summary gets one more
  line, `Store: generation=N, delta_from=M, nodes_removed=...,
  relationships_removed=...`. `ddigraph.load()` and `aload()` take the
  same setting. A load without `--store` removes the dataset's marker
  too. `Neo4jLens.write()` removes it in its own transaction once the
  first chunk passes its checks, before writing that chunk. That is one
  statement, `MATCH (m:DDILoad {dataset_id: $dataset_id}) DELETE m`, and
  it does nothing in a database that never used the store. The purge of
  `--replace` removes the marker first. So the next load through the
  store purges the dataset and writes it whole, instead of applying a
  delta to a graph the marker no longer describes.
- **`ddigraph load --store --fresh`** writes the whole generation with
  `CREATE` instead of `MERGE`. It is for a first load into a database
  that holds no `:DDINode`. It refuses any other database, and it needs
  `--store`. `ddigraph.load(..., fresh=True)` and `aload()` take it too.
  If a fresh load stops part way, finish it with a load without
  `--fresh`.
- **`LoadResult` gains `nodes_removed`, `relationships_removed`,
  `generation` and `delta_from`.** A load through the store reports the
  generation it wrote, and the one its delta came from (None for a whole
  write). `nodes_written` and `relationships_written` then count the
  delta's rows. Without the store, the new fields are 0 or None. `load
  --json` and the HTTP API's `/load` job result carry them.
- **One writer per dataset in the store.** `Store.write`, `Store.gc` and
  a load through the store each hold the dataset's lock: the `LOCK` file
  in its folder, locked with `fcntl.flock` (`msvcrt.locking` on
  Windows). A second writer fails at once with "Another process is
  writing dataset ... Try again once it ends." The operating system lets
  go of the lock when the process that holds it ends, even when it is
  killed. `Store.lock(dataset_id)` holds the lock across several steps.
  `LOCK` stays in the folder. A load through the store takes the lock
  before it reads a DDI XML file, so a second load of the dataset fails
  before it reads anything.
- **`Store.diff_rows(dataset_id, old, new)`** streams a delta row by
  row, each row with its kind (`ddigraph.store.Change`), in the order a
  database applies it, holding only a few blocks in memory. `Store.diff`
  is built on it. **`Neo4jLens.apply()`** writes such rows, or a whole
  generation, in batches. `Neo4jLens.marker()`, `move_marker()`,
  `drop_marker()` and `empty()` read and write the marker.
  `ddigraph.lens.neo4j.Marker` and `ApplyResult` are their types.
- **`ddigraph store add` takes `--strict-parsing` and `--dataset-name`,
  as `load` does.** With `--strict-parsing`, a file with an XML syntax
  error, or in which two elements claim one key, is refused before a
  generation is written.
- **`ddigraph export --format neo4j-import`: the files `neo4j-admin
  database import full` reads.** It writes `nodes.csv`,
  `relationships.csv` and `import.sh` into the output folder. They hold
  the graph `ddigraph load` writes. Each node has its `key` (as
  `key:ID`), its labels (`DDINode`, its type label, and `Unresolved` on
  a stub), `identity`, `content_hash` or a stub's `unresolved_reason`,
  and a typed column for each property of the mapping spec; a text `p`
  is `p` and `p_lang`. The relationships keep their `ordinal` and
  `resolution`, `HAS_ENTRY_POINT` included, with an `IN_DATASET` edge
  from each node to its Dataset node that carries the node's provenance.
  Labels and list items are joined with U+001F, and a list becomes a
  string array. XML does not allow U+001F, but a parse that reads past XML
  errors, the default, reads `&#x1F;` as it. So the export refuses a list
  item that holds it, since the import would split the item in two.
  `import.sh` moves to its own folder and runs `neo4j-admin database
  import full --array-delimiter=U+001F --multiline-fields=true` on the
  files there, into the database its first argument names (default
  `neo4j`). It names the files from that folder, since `neo4j-admin` reads
  an `=` or a `,` in a `--nodes` path as a label or a second file. It
  writes the import report to `import.report` in the folder you run it
  from. The columns come from the spec, so the export writes rows as the
  file is read, in bounded memory. A test imports
  every test fixture with `neo4j-admin` in a Neo4j 5 container and
  checks that the database holds the same nodes, labels, properties and
  relationships as `ddigraph load` writes. The import creates no
  constraint or index, so run `ddigraph bootstrap` once the new database
  serves. `ddigraph.exporter.IMPORT_OPTIONS` holds the import options,
  and `DIRECTORY_FORMATS` names the formats that write a folder. The
  HTTP API's `/export` refuses `csv`, `arrow` and `neo4j-import` with
  400, since they write a folder; use the command for them.
- **`ddigraph export --format arrow` and the `arrow` extra.** `pip
  install "ddigraph[arrow]"` adds pyarrow, which only this format
  imports. It writes `nodes.arrow` and `relationships.arrow`, Arrow IPC
  files with the columns and rows of the `csv` export, except that a
  list stays a list and a number a number. Without pyarrow, the export
  says which extra to install and writes nothing.
- **The metamodel.** `scripts/build_metamodel.py` reads the bundled XSDs
  and the DDI-CDI OWL ontology, and writes one model file per flavor to
  `src/ddigraph/mm/model/`, in a subset of LinkML 1.x: DDI-Codebook 2.6,
  DDI-Lifecycle 3.3 and DDI-CDI 1.0, plus the experimental DDI-Lifecycle
  4.0 and DDI-CDI 1.1. It is now the only code that reads the XSDs, and it
  resolves each reference by namespace. `scripts/generate_schema_definitions.py`
  and `scripts/xsd_coverage.py` read the model instead; the generated
  tables and the coverage numbers are unchanged, and the tables record the
  model's hash as `MODEL_HASH`. `make schemas` builds the model, then the
  tables, and `build_metamodel.py --check` runs in CI and pre-commit.
  `tests/test_metamodel.py` checks that every label of the mapping spec
  is a class of its flavor's model, and that every relationship from a
  reference fits the classes it joins; it names each exception and why.
  `tests/test_ir_lifecycle4.py` and `tests/test_ir_cdi11.py` check the
  experimental flavors' labels and relationships against their models.
  The model files stay out of the wheel, since the runtime reads only the
  generated tables, and `xmlschema` is no longer a dev dependency.
- **The store records the model.** Each generation's `MANIFEST.json` has
  a `model_hash`: the SHA-256 of the model files the writing ddigraph was
  built from. `ddigraph store show` prints it. A manifest written before
  has none and reads as empty.
- **The Oxigraph lens and the `oxigraph` extra.** `pip install
  "ddigraph[oxigraph]"` adds pyoxigraph and rdflib.
  `ddigraph.lens.oxigraph.OxigraphLens` writes the graph the RDF lens
  writes into a pyoxigraph store, in memory or in a folder, so a load can
  be queried with SPARQL where it is. It keeps the lens laws, writes only
  the store's default graph, and changes nothing when a stream is refused.
  Oxigraph keeps language tags in lower case, so the lens reads a tag back
  in the case BCP 47 recommends (`en-US`, `zh-Hant`), and it refuses a tag
  that is not well-formed BCP 47, such as `en-a`, with `ValueError`. Each
  write, purge and read copies the store's default graph through rdflib,
  so it suits files and test corpora more than a large store.
  `python -m ddigraph.conform run` checks it too (`--lens oxigraph`), by
  default when the extra is installed.
- **CDI nodes carry their DDI-CDI class in RDF.** A node with a CDI type
  also has the `rdf:type` of its class in the bundled DDI-CDI 1.0
  ontology, such as `cdi:Category` for a `CDICategory`, beside its
  published and ddigraph classes. `cdi:` is
  `http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/`, bound on every
  graph ddigraph writes. `CDIGenericEntity` has no such class.
  `scripts/generate_vocabulary.py` generates the table from the ontology,
  so the runtime never reads it. The vocabulary document declares each CDI
  type a subclass of its DDI-CDI class. The reader still takes the type
  from the ddigraph class, so round trips are unchanged.
- **Experimental `lifecycle4` flavor, for DDI-Lifecycle 4.0,** which is in
  public review and not final. `ddigraph load --format lifecycle4`,
  `ddigraph store add --flavor lifecycle4` and `ddigraph validate --flavor
  lifecycle4` read an `ItemContainer` of the bundled
  `schemas/ddi-l4/lifecycle40.xsd` (`ir.parse(path, flavor="lifecycle4")`
  in Python). The graph has the DDI-L 3 shape. Each item is a node of its
  URN. A nested element with its own identity, such as a `Code`, is a node
  its parent `CONTAINS`, in order. Each reference is an edge with its
  DDI-L 3 name; a reference only 4.0 has is its tag without `Reference`, in
  upper case. A `TopLevelReference` is a `HAS_ENTRY_POINT` edge, and a
  reference the file cannot resolve ends at a stub labelled by its
  `TypeOfObject`. `--resolve` works as for DDI-L 3. Where 4.0 writes a copy
  of an object instead of a reference (a `CodeReference` in a
  `CategoryValue`, a `<Name>_IdentifiableType`, a superseded or preceding
  `LocationValue`), nothing in the copy becomes a node or a relationship.
  Some names and properties DDI-L 3 reads are not read yet; the new
  DDI-Lifecycle 4.0 page lists them, and a node keeps only the properties
  the `lifecycle4` spec owns for its label, so a 4.0 file that holds an
  element in its DDI-L 3 shape, such as a `Code` with a text `Value`,
  still loads. A node that a DDI-L 3 dataset and a 4.0 dataset both hold
  keeps a type label for each. When both files hold the object and one of
  its two names is a label both versions have and the other is not, such
  as a 3.3 `RecordLayout` that 4.0 calls `ProprietaryRecordLayout`, the
  second write stops with an error, and the first dataset still reads as it
  was. A node whose two names are each a label of one version only, such as
  a 3.3 `CategoryMap` that 4.0 calls `GenericMap`, keeps both labels and
  reads back in each dataset. The dry run of the memory, RDF, NetworkX,
  pandas and Oxigraph lenses refuses such a node as the write does; the
  Neo4j lens's dry run, and so `ddigraph load --dry-run`, reads nothing
  from the database and does not see it. ddigraph never detects the
  flavor, and it may change in any release.
- **Experimental `cdi11` flavor, for DDI-CDI 1.1,** which is a beta.
  `ddigraph load --format cdi11`, `ddigraph store add --flavor cdi11` and
  `ddigraph validate --flavor cdi11` (`ir.parse(path, flavor="cdi11")` in
  Python) read a file of the bundled `schemas/ddi-cdi-1.1` schema. DDI-CDI
  1.1 keeps the 1.0 namespace, so it is never detected and must be named.
  It reads a file as
  the `cdi` flavor reads 1.0, with the same code (`ddigraph.ir.cdi.read`
  takes a version's `Tables`), and 1.0's output is unchanged. Classes 1.0
  labels keep their labels and properties. `LogicalRecordRepository` and
  `Segment`, which replace 1.0's `DataStore` and `PhysicalRecordSegment`,
  become `CDILogicalRecordRepository` and `CDISegment`, typed in RDF with
  their class in the bundled 1.1 ontology. Other new classes are
  `CDIGenericEntity`. New relationship types are `HAS_SEGMENT` and
  `HAS_WEIGHT`. The 1.1 beta XSD names three element types it never
  defines, so `validate` drops them in memory before it compiles the
  schema; the bundled file stays as published. A node that a `cdi` and a
  `cdi11` dataset both hold keeps a type label for each; when one of the
  two objects is a 1.0 `DataStore` or `PhysicalRecordSegment`, or a 1.1
  `LogicalRecordRepository` or `Segment`, and the other is of a class both
  versions label, the second write stops with an error, as for
  `lifecycle4`, and the first dataset still reads as it was.
- **The experimental flavors in the tools.** `ddigraph shapes --flavor` and
  `ddigraph.rdf.shacl.shapes_graph(flavor=...)` accept `lifecycle4` and
  `cdi11`; with no flavor, the shapes still cover the three stable flavors.
  `python -m ddigraph.conform run` reads a corpus file in a folder named
  `lifecycle4` or `cdi11` as that flavor. `scripts/xsd_coverage.py
  --emission --experimental` also measures them: each frontend emits every
  element in its scope (164 DDI-L 4.0 items, 155 DDI-CDI 1.1 classes), and
  the stable audits' output is unchanged.
- **`scripts/check_metamodel.py` (`make check-metamodel`)** cross-checks
  the metamodel with LinkML 1.12.1 through uvx: `linkml-lint`, `gen-yaml`,
  `gen-shacl` and `gen-owl` on each model file. It needs uv and the
  network, so it is run by hand, not in CI.
- **A Rust engine, `ddigraph-core`.** ddigraph installs it (see Upgrading
  to 0.6.0), and `auto` picks it where it fits. `--engine rust` on
  `ddigraph load`, `export`, `preview` and `store add`, or
  `DDIGRAPH_ENGINE=rust` (`Settings.engine`), reads DDI XML with the Rust
  engine of `ddigraph-core` instead of lxml. In
  Python, pass `engine="rust"` to `ddigraph.ir.parse`, `iter_graph`,
  `export`, `preview` and `ddigraph.backends.graph_chunks`; `ddigraph.load`
  and the HTTP API take it from their settings. It reads every flavor
  ddigraph reads: DDI-Codebook 2.x, DDI-CDI 1.0 and the experimental 1.1,
  DDI-Lifecycle 3.1 to 3.3 FragmentInstance files and the experimental
  DDI-Lifecycle 4.0. It gives the same chunks, in the same order, with the
  same parse report and the same errors as lxml. That covers nested
  identifiables with their `CONTAINS` edges, references and their stubs,
  entry points, the 4.0 copies and every `--resolve` mode; for Codebook, the
  same labels, identities, properties, Dataset edges and wrong-label counts
  too. At 50,000 to 400,000 elements it read 5 to 7.5 times as fast as
  lxml, start-up included, but it peaked at about 1.1 GB at 400,000
  elements, where lxml stays near 80 MB. A flavor name it does not know
  raises `ddigraph_core.UnsupportedFlavorError`, a `ValueError`: `unknown
  flavor "x"; the rust engine reads codebook, lifecycle, lifecycle4, cdi and
  cdi11`. It keeps lxml's safety limits: no DTD or external entity is
  fetched, a DTD entity with markup is refused, the text, depth, name and
  entity-expansion limits and the 10 MB limit of libxml2's input buffer hold
  unless `huge_tree` lifts them. It applies the attribute defaults a file's
  internal DTD declares, as lxml does. For an attribute the DTD types other
  than CDATA (ID, IDREF, NMTOKEN, an enumeration and so on), it drops and
  collapses the spaces of its value and its default as libxml2 does, and
  ignores a default its type does not allow. Defaults count toward the
  entity-expansion limit as in libxml2: each attribute a default gives an
  element costs its name and value plus 20 bytes, and each entity reference
  in a default costs 20 bytes. An entity bomb in a default is checked once,
  never expanded. It raises each limit where lxml
  does. The buffer limit comes once libxml2 has parsed the whole 32 KB read,
  so an error among that read's elements comes first. The limits libxml2
  notes and reads past come at its next check, at the end of the file, or
  in place of a later limit: a name over 50,000 bytes in an attribute, an
  entity reference or a processing instruction; a CDATA section, an
  entity's text or an attribute default over 10 MB; and entities nested too
  deep in an attribute value. An attribute value over 10 MB is refused at
  its element's first event, with lxml's message and line. Messages are
  libxml2's, such as `Buffer size limit exceeded, try XML_PARSE_HUGE`. It
  hands text over in parts at the end of each 32 KB read, as libxml2 does,
  so lines past 65,535, which libxml2 keeps in 16 bits, are lxml's too. A
  file that starts with a byte order mark and then U+FEFF is a `ValueError`
  (`Start tag expected, '<' not found`), as in lxml, and no longer a panic.
  The Rust engine page names the few rare cases where a line or an error
  still differs. It differs in three main ways: it
  reads well-formed XML only (where lxml would recover from a syntax error,
  it raises `ValueError`; so it also refuses a colon in a processing
  instruction's target or an entity's name, a namespace name that is no URI,
  and an entity whose text is not well-formed where it is used), it holds the whole parse in memory
  (`memory_limit` is not applied), and it decodes UTF-8, UTF-16, US-ASCII,
  ISO-8859-1 to 16, windows-874, windows-1250 to 1254, 1256 and 1257, KOI8-R
  and IBM866 only, under the names libxml2 knows them by, such as `latin2`
  or `IBM819` (UTF-32 or another encoding is a `ValueError`, `Unsupported
  encoding`). A file it cannot open raises the `OSError` that `open` raises,
  with its errno and file name. Reading a Codebook file takes time linear in
  its elements. ddigraph installs it (see ddigraph-core packaging); where no
  compiled wheel fits, `--engine rust` stops with a one-line message that
  says how to build it.
- **`python -m ddigraph.conform run --engine rust`** compares the IR the
  Rust engine gives with the lxml engine's, for each corpus file and
  generated document (`--generated N`). It reads each under every
  `--resolve` mode, at 1 and 200 nodes per chunk, and checks the graph, the
  chunk order, the parse report, and the type and message of any error. lxml
  reads each file as it does by default, which is the engine's contract.
  Files it cannot compare are listed apart, with the reason, and do not count
  as checks: Not checked (a flavor the installed ddigraph-core does not read,
  as an older build may not) and Skipped (not well-formed XML, or a DDI
  flavor that cannot be detected). A file is skipped as not well-formed only
  when a strict lxml read, with its size limits lifted, raises a syntax error
  and the Rust engine refuses the file with an error that is not a limit's.
  So a well-formed file that a strict read stops on, such as one with an
  `xml:id` used twice, is compared. Codebook files and generated Codebook documents are
  compared too. In Python it is
  `ddigraph.conform.run_engine`, and `Difference` gains the kinds
  `chunk_order` and `parse_report`.
- **ddigraph-core packaging.** ddigraph depends on `ddigraph-core` at its
  own version. `rust/pyproject.toml` carries the PyPI metadata and the
  version from `rust/Cargo.toml`; the wheels and sdist carry the MIT license
  text (`rust/LICENSE`). `rust/fallback/` is a pure-Python stand-in of the
  same name and version, published as a wheel only, whose import raises
  `ModuleNotFoundError`: pip takes it where no compiled wheel fits, so
  installing ddigraph never compiles Rust, and `engine="auto"` reads with
  lxml. In a checkout, `[tool.uv.sources]` points the dependency at the
  stand-in, so `uv sync` needs no Rust; `uv pip install --reinstall-package
  ddigraph-core ./rust` builds the engine over it. `tests/test_versions.py`
  checks that the three files carry one version. A release publishes both
  projects from `.github/workflows/publish.yml`, at once, with Trusted
  Publishing (environment `pypi`): its `core-*` jobs, which run only for a
  release, build for Linux (x86_64, aarch64), macOS (x86_64, arm64) and
  Windows (x64) an abi3 wheel for Python 3.12 and later and an abi3t wheel
  for Python 3.15 and later (below), plus the sdist and the stand-in wheel.
  The Linux x86_64 wheels use a profile from `scripts/build_core_pgo.sh`,
  made by the same rustc; if the profile cannot be made, they are built
  plain, and an abi3t wheel that fails to build does not stop the release.
  CI's new `rust` job runs cargo
  fmt, clippy and test, builds the wheel and the sandbox's guest, runs their
  tests, and compares the engines over the fixtures and 300 generated
  documents, then runs the whole default suite with the engine installed,
  where `engine="auto"` picks it. `scripts/generate_rust_tables.py` writes the
  engine's tables from the spec and the Python frontends' tables, and its
  `--check` runs in CI; `scripts/ci_local.sh` runs the cargo checks when
  cargo is installed, and builds the guest when the `wasm32-wasip1` target
  is. `tests/test_workflows.py` checks that the `core-*` jobs run only for a
  release and that `publish` waits on them.
- **`ddigraph.sandbox`: read a file you do not trust with the Rust engine
  inside WebAssembly.** `ddigraph.sandbox.parse(path, flavor=...,
  dataset_id=..., dataset_name=..., chunk_size=..., resolve=...,
  huge_tree=...)` runs the engine, built for `wasm32-wasip1`
  (`rust/crates/ddigraph-sandbox`), under wasmtime with no preopened folder,
  no network, no environment and no arguments. The guest gets the file's
  bytes on its input and nothing else. It returns what `ddigraph_core.parse`
  returns, the chunks and the report as MessagePack, and raises the same
  errors: a safety limit is an `XMLLimitError`, and any other refusal a
  `ValueError`. Four limits of its own stop a guest that loops, allocates or
  writes without end, each with an `XMLLimitError` that names it: its memory
  is capped (`memory_cap`, 512 MiB by default), and so is its output; its
  work is metered in fuel (`fuel`; by default 4,000 units per byte of the
  file plus 150,000 per `<` in it, `FUEL_PER_TAG`, at least 2 billion); and
  a clock stops it (`timeout`; by default 10 seconds per MB, at least 60),
  since fuel does not count the time spent in a system call. The engine's
  work grows with the elements more than with the bytes: about 450 units a
  byte of DDI-CDI, 750 of DDI-Lifecycle and 2,400 of Codebook (the files
  `ddigraph.bench` writes), about 90,000 for each empty Codebook variable,
  and up to about 131,000 for each `<` of variables with dozens of empty
  elements. The default reads all of these; elements nested more than about
  250 deep need more fuel. A guest that runs out of memory anywhere raises
  the memory-cap error. When a guest stops early, `parse` frees its store at
  once and waits for wasmtime to let go of its output streams before it
  returns, so a process that exits right after a refused parse does not
  crash. A file
  larger than the memory cap is not read. wasmtime
  46.0.1 or later comes with the new `sandbox` extra (`pip install
  'ddigraph[sandbox]'`) and is imported only when `parse` is called; older
  releases charge no more fuel to copy a large block of memory than a small
  one. The guest is not shipped yet: build it with `cargo build --release
  --target wasm32-wasip1 -p ddigraph-sandbox` in `rust/`, then name it with
  `DDIGRAPH_SANDBOX_WASM` or `wasm=`. The guest reads every flavor the
  engine reads; a Codebook file needs about 40 times its size in memory, so
  the default cap reads one of up to about 12 MB. `tests/test_sandbox.py` checks that
  every DDI-CDI fixture reads as both engines read it, that the hostile files
  of the XML-hardening tests are refused as the engine refuses them, that no
  file and no network is reached, and that each limit stops a guest that
  would run, allocate or write without end.
- **`scripts/nsjail_config.py`** writes an nsjail config that reads one DDI
  file with `ddigraph_core` in a jail. The file, the interpreter, the
  package folders of `ddigraph_core` and msgspec, `/dev/urandom` and the
  system libraries are bound read-only. The jail gets a network namespace
  with no interface and no environment. rlimits cap the address space, the
  CPU time and the output size, and a time limit stops the run. The test
  that runs the config skips unless nsjail is installed and works.
- **`python -m ddigraph.bench run --engine lxml rust`** reads each generated
  file with each engine named, each in a fresh process and with lxml first.
  `lxml` is the default; `rust` needs ddigraph-core. With both engines, each
  Rust run records its `speedup` (the lxml time over its own) and its
  `peak_ratio` (its peak over the lxml peak). The budgets in
  `benchmarks/budgets.toml` hold for lxml, so only its runs are checked. A
  flavor that an older ddigraph-core build does not read
  (`UnsupportedFlavorError`) is skipped with a printed note and listed under
  `skipped` in `--out`; it does not fail the run. `python -m ddigraph.bench
  parse FILE --flavor F --engine rust` reads one file with the engine given.
- **`scripts/build_core_pgo.sh OUT_DIR`** builds the ddigraph-core wheel
  with profile-guided optimisation on Linux x86_64. It builds an
  instrumented wheel, reads a 100,000-element bench file of each flavor with
  it, merges the profiles with llvm-profdata (`rustup component add
  llvm-tools`) into `OUT_DIR/pgo.profdata`, then builds the wheel again with
  them, into `OUT_DIR`. `PYTHON` names a Python that has ddigraph, by name
  or by path, and `CARGO_TARGET_DIR` is honoured. A build with `--target`,
  as maturin-action makes, gives its symbols other names: to use the profile
  in such a build, set `CARGO_BUILD_TARGET` when you run the script too.
  Here the engine alone read Codebook about 5% to 11% faster than with the
  plain release wheel, and DDI-L and DDI-CDI about 14% to 19% faster.
- **cargo-fuzz targets for the Rust engine** live in `rust/fuzz/`, a cargo
  workspace of its own that needs nightly and cargo-fuzz; the engine's
  workspace excludes it and CI never builds it. `cdi` (DDI-CDI 1.0 and
  1.1), `lifecycle` (DDI-L 3 and 4.0) and `every_flavor` (all five flavors)
  parse the fuzzer's bytes under every resolve mode, at one node per chunk,
  with the default safety limits; `rust/fuzz/xml.dict` is their XML
  dictionary. A panic, a hang or a run out of memory is a bug;
  `rust/README.md` gives the run, replay and `tmin` commands. Their first
  runs found a panic on a U+FEFF in a comment, now a `ValueError`; each
  target then ran 10 minutes on the final engine with no crash.
- **ddigraph-core on free-threaded Python.** `maturin build --features
  abi3t`, with Python 3.15 or later, free-threaded or not, builds an abi3t
  wheel (PEP 803) for Python 3.15 and later; the default build stays one
  abi3 wheel for Python 3.12 and later. The `ddigraph_core` module declares
  that it runs without the GIL (`gil_used = false`): it holds no state but
  its exception type, and it reads with the GIL released, so threads can
  read files at once. ddigraph itself cannot be installed on a free-threaded
  Python yet, since orjson does not build there, and lxml 6.1 turns the GIL
  back on when it is imported.
- **Merkle buckets in every store generation.** Each `MANIFEST.json` now
  holds `buckets`, the SHA-256 of each of the generation's 4,096 buckets,
  and their `root`. A node falls in the bucket of its key's first three hex
  digits, and a relationship in its start's. The store computes them as it
  writes the segments; `ddigraph.store.merkle` describes them. A manifest
  written before them still reads: the store then works them out from the
  segments and never writes to that generation. A store write now refuses a
  node key or relationship start that does not begin with three lower-case
  hex digits, which every key `ddigraph.urn.key` makes does. `ddigraph store
  show` prints the `root` but not the 4,096 hashes. New:
  `Store.manifest`, `Store.buckets`, `Store.bucket_nodes`,
  `Store.bucket_relationships`, `Store.check_buckets` and
  `ddigraph.store.merge_delta`.
- **`Store.diff_rows`, `store diff` and `load --store` read only the
  buckets whose hashes differ,** seeking to them. They check each bucket
  they read against its hash, and a damaged one gives `Bucket p of ... does
  not match its manifest: the store is damaged`. The rows and their order
  are unchanged, and a generation without buckets falls back to the full
  merge. On a 100,000-node generation where 10 nodes change, the diff reads
  120 blocks instead of 812, in about 0.1 s instead of 0.9 s.
- **`ddigraph store changes DATASET --since N [--to M] [--json]`** and
  `Store.changes`: the delta from generation N (0 for nothing) to M, HEAD by
  default. With `--json` it prints one `{"change", "row"}` line per row, in
  the order a database applies them, then `{"generation", "root"}`, so a
  consumer can follow a dataset. `--since 0` gives the whole generation, the
  Dataset node first.
- **`ddigraph store stubs DATASET [--json]`** and `Store.stubs`: the open
  stubs of a dataset's HEAD (key, label, identity, reason), and the other
  datasets whose HEAD holds each one as a real node. They read only the
  blocks that may hold one. `Store.stubs(dataset_id, generations)` searches
  the given generation of each named dataset instead of its HEAD.
- **`ddigraph repair DATASET [--dry-run] [--json]`: anti-entropy for
  Neo4j.** `Neo4jLens.repair` hashes what Neo4j holds of a dataset into the
  store's buckets (`Neo4jLens.bucket_hashes`), rewrites only the buckets
  that differ from HEAD, then moves the `:DDILoad` marker to HEAD. It puts
  back deleted nodes, edges and memberships, changed values (even of the
  wrong type, such as a Neo4j date), lost type labels, and an `:Unresolved`
  label lost or added. It removes stray edges, edges whose ordinal does not
  fit their type or is not a number or that hold a value of no IR type,
  extra copies of an edge or a membership, and members whose key falls in no
  bucket or is not text. It turns a real node back into a stub when no
  dataset that holds the node has it real, judging each other dataset by the
  generation its marker names; drift on a node that fills another dataset's
  stub is for the holder's repair. It reads every bucket that differs before
  it writes, so a dry run counts exactly what the repair writes; it holds
  those rows in memory. It never touches properties, labels or relationship
  types the spec does not own, or other datasets' nodes, Dataset nodes
  included, and it holds the dataset's store lock while it writes.
  `bucket_hashes` raises `ValueError` when a member's key falls in no
  bucket. `Neo4jLens` gains the read-only `driver` and `database`.
- **`ddigraph.query`: one typed graph query that every engine answers
  alike.** A `Query` is written once in Python. It holds node and edge
  patterns, reach edges of 1 to 8 steps, and filters: `==`, `!=`, `<`,
  `<=`, `>`, `>=`, `in`, `exists` and `missing`, combined with and, or
  and not. A missing value is unknown, as in SQL. A query returns keys,
  properties or `count(*)`, with DISTINCT, ORDER BY (missing values last),
  LIMIT and a dataset restriction. It is checked against the model as it is
  built: a wrong label, relationship type or property raises `ValueError`
  with the nearest valid name, and so does a dataset ID no engine can
  encode. `to_cypher` writes it as Cypher 5 or Cypher 25, and `to_sparql`
  as SPARQL for the RDF and Oxigraph lenses. `evaluate` runs it in Python
  over the in-memory lens, as the reference. `run` runs it on any of them,
  or on a Neo4j driver. In SPARQL, and in Cypher 5 when `min` is 2 or more,
  a reach lists every walk, so on data with cycles its time grows fast with
  `max`: keep reaches short. A query refuses None inside `and_`, `or_` or
  `not_`.
- **`python -m ddigraph.conform query --corpus DIR --generated N --lens
  memory neo4j rdf oxigraph`** draws N valid queries over each file's graph
  (`ddigraph.query.generate`) and compares every engine's rows with the
  reference evaluator's. On Neo4j 2025 or later it checks Cypher 5 and
  Cypher 25. It prints each difference with the query as Cypher and both
  results, and exits with 1 on any. `--documents N` adds generated
  documents, as `conform run --generated` does.
- **The SQL lens (`ddigraph.lens.sql.SQLLens`): the graph in plain tables,
  on PostgreSQL (`ddigraph[postgres]`, psycopg 3) or DuckDB
  (`ddigraph[duckdb]`).** The `duckdb` and `match` extras need DuckDB 1.5
  or later, below 2: the duckpgq extension loads on DuckDB 2.0, but its
  SQL/PGQ syntax does not parse there yet. DuckDB 1.x has no wheel for
  Python 3.15, so the `all` extra leaves DuckDB and Splink out there.
  Making the lens makes its
  tables, each named `ddigraph_...`: nodes, type labels (one row per flavor
  that has the label), properties, relationships, relationship properties
  and memberships. A property is one row, with its value in the column of its
  type (`string_value`, `integer_value`, `float_value`, `boolean_value`,
  `list_value`) and a text's language in `language`, so every value reads
  back with its type. Strings compare and sort by code point (PostgreSQL's
  columns use the `"C"` collation). The lens follows every rule of the other
  lenses: `write` (one transaction per chunk, so a refused chunk writes
  nothing), `read`, `purge` and dry runs. `apply` writes a store delta as
  the Neo4j lens does. It keeps rows and columns the spec does not own, such
  as your own. `python -m ddigraph.conform run` checks it as the `duckdb`
  lens (in memory, by default) and the `postgres` lens (only when you name
  it: it drops the lens's tables in the database that `--postgres-uri` or
  `DDIGRAPH_POSTGRES_URI` names).
- **`ddigraph.query.to_sql` and `to_pgq`, and `run` on the SQL lens.**
  `to_sql(query, "postgres" | "duckdb")` writes a query as SQL over the
  lens's tables, with every literal a parameter. Each node pattern with a
  label or a dataset is a `MATERIALIZED` CTE of its own, so the database
  tests each pattern's nodes before it joins the patterns, and a query with
  many patterns stays fast on both databases. A reach is a recursive query
  bounded by its most steps. A filter uses SQL's own rules for NULL.
  `to_pgq(query)` writes the query as SQL/PGQ for DuckDB with the duckpgq
  extension: a `GRAPH_TABLE` match over a property graph the lens makes. A
  label or a dataset is a `WHERE` on its vertex, and a reach stays SQL.
  Literals are written into the text, because duckpgq drops the parameters
  of a `GRAPH_TABLE` statement. `run(query, sql_lens)` uses SQL/PGQ when
  duckpgq is loaded on the connection, and SQL otherwise. The lens never
  installs or loads an extension. `python -m ddigraph.conform query` gains
  the `duckdb` and `postgres` engines (`--postgres-uri`). On DuckDB it also
  checks SQL/PGQ when duckpgq loads (`--duckdb-extension-directory`). Over
  the fixtures, 200 generated queries give the reference's rows on memory,
  Neo4j 5, rdflib, Oxigraph, PostgreSQL 18, and DuckDB with and without
  duckpgq.
- **`ddigraph serve --flight`: the store over Arrow Flight** (the `arrow`
  extra), read only. There is one flight per dataset, with HEAD's number and
  row counts. A JSON ticket, `{"dataset", "generation", "part"}`, reads the
  nodes or the relationships of any generation as record batches, one per
  store block, with the columns and types of `export --format arrow`. The
  server listens on 127.0.0.1:8815 and checks no client, so it refuses
  another address without `--allow-remote`. `ddigraph.flight.server` makes
  the server in Python. A client gets an error of the store as a
  `FlightServerError`, with no traceback and no path.
- **`ddigraph match LEFT RIGHT --out FILE` and `ddigraph.match.candidates`:
  candidate links between datasets.** They compare the nodes of one type
  (`--label`, default `Variable`) in the HEADs of two datasets of the store,
  on `name` and the label text, with Splink 5 on DuckDB (the `match` extra).
  Each line of the file holds `start`, `end`, `score`, `model` and
  `generation`. The model is fixed, so two runs with the same `--seed` write
  the same file, byte for byte. A candidate is never a fact: it merges
  nothing and changes no node. `--neo4j` also writes the candidates as
  `CANDIDATE_SAME_AS {score, model, generation, datasets}` edges, 10,000 per
  transaction, in place of those of an earlier run of the same two datasets,
  in the same order, and type. A lens read and a repair never see these
  edges. `match` refuses to run when its blocking rules would compare more
  than ten million pairs (`ddigraph.match.MAX_COMPARISONS`).
- **Validating in the same pass (experimental).** The Rust engine
  can now check a file against its XSD while it reads it: `ddigraph validate
  --engine rust`, `ddigraph.validation.validate(..., engine="rust")`,
  `ddigraph_core.validate(path, flavor)`, and `ddigraph_core.parse(...,
  validate=True)`, which returns the verdict beside the chunks it gives
  without the option. The metamodel now records each type's content model,
  attributes and facets, and `scripts/generate_rust_tables.py` compiles them
  into automata, with counters for bounded occurrences. The metamodel also
  records element default values, so an empty `d:ItemSequenceType` or
  `r:StartLine` takes its default, as in libxml2, and an empty CDATA section
  counts as text there, as it does in libxml2. Like libxml2, the check
  compares an element's fixed value with its text as written. It holds an
  `xs:float` in single precision for its bounds, and a NaN fails a maximum.
  It reports a child of an element of simple or empty content on that
  element's line. Past line 65,535, the first error's line can differ from
  lxml's: the check gives the start tag's line. The check covers
  DDI-Codebook 2.6, DDI-Lifecycle 3.1 to 3.3 and DDI-CDI 1.0. It stops at
  the first error. Like libxml2, it checks the XSD name types, such as `ID`
  and `NMTOKEN`, with the letters of XML 1.0's fourth edition. It answers
  "unsupported", and lxml decides, for what it does not check: XHTML
  content, `xsi:type` and `xsi:nil`, `xml:id`, a DTD that declares elements,
  attributes or notations, `base64Binary`, patterns with Unicode classes and
  bounds on dates. Its own state grows with the depth of the file, not its
  size, plus the IDs it has seen. The engine still holds the whole file in
  memory while it reads it. lxml's `XMLSchema` stays the default and the
  reference. On the fixtures and 5,000 generated documents (5,009 in all),
  every verdict the automaton gave equals lxml's.
- **Experimental incremental SHACL validation (`ddigraph.rdf.shacl_inc`).**
  `IncrementalReport(graph, flavor=None)` runs `pyshacl` once over a graph
  the RDF lens wrote. `report.apply(rows, graph_after)` takes a delta from
  `Store.diff_rows` or `Store.changes`. It checks again only the nodes the
  delta touches: its nodes, both ends of each relationship, and the Dataset
  node. It keeps the other results. Results compare as `ShapeResult` (focus
  node, result path, constraint component, severity, source shape), and
  `shape_results(graph, shapes)` is one full run. A slow test checks 500
  seeded random deltas against a full run, including deltas that make nodes
  invalid and valid again. On generated files of about 5,000 nodes, a delta
  of 1 to 100 nodes takes 0.02 to 0.15 s, against 3 to 4 s for a full run.
  `apply` trusts the delta. When a graph holds several datasets that share
  nodes, write them in the same order each time. It needs the `shacl` extra.
- **Proofs (experimental).** A new Lean 4 project in `proofs/` (Lean 4.35.0,
  no Mathlib) proves that a model of the identity text form
  (`ddigraph.urn.text`) is injective: two different identities never share a
  text form. It also proves that a model of the memory lens
  (`ddigraph.lens.memory`) keeps the PutGet and GetPut laws.
  `tests/test_proofs.py` runs the model on the vectors in
  `proofs/vectors.json` and checks each line against `ddigraph.urn.text`. It
  also searches the sources for `sorry`, `sorryAx`, `admit`, `stop` and
  `axiom`, a cheap guard that CI runs, and checks with Lake that the main
  theorems use only Lean's standard axioms. The tests that need Lean find
  Lake from `DDIGRAPH_LAKE` or `PATH`, and skip without it. CI has no Lean,
  so it does not run them. The new page Advanced > Proofs (experimental)
  says what is proved and what the models leave out.

- **A quality toolchain for contributors.** Gherkin scenarios
  (`tests/bdd`, pytest-bdd) describe the user-facing behaviour; mutation
  testing covers node identity, the memory lens and the query model too,
  and runs by hand in a workflow of its own; `make quality` prints the
  metrics, and CI adds them to each run's summary. Ruff now caps
  complexity, refuses blind excepts and imports of internal names, and the
  Markdown lint runs in Python (pymarkdownlnt). The new Quality Assurance
  page lists every gate.

### Documentation

**A training curriculum** replaces the eight Learn lessons, in English and
French: 23 modules in three tiers (foundations, advanced work, and a track
for each backend), each with objectives, exercises, a quiz and a
self-check. An overview, an instructor guide, a cheat sheet and generated
answer keys go with it, and code boxes switch between backends in tabs.
The examples use one fictional but realistic Labour Force Survey, in
DDI-Codebook, DDI-Lifecycle and DDI-CDI (`tests/fixtures/lfs_*.xml`).
Every example runs in the docs tests, which now check the output each page
shows, and the examples that need Neo4j, PostgreSQL or Gremlin run in CI.
The old `learn/` addresses redirect to their modules. A new Demos page
and six `demo/backend_*.py` scripts ask one question of that survey in
every backend and flavor, with a picture of each answer.

Both languages throughout. The getting-started pages, home page, CLI and
configuration references, backend pages, relationship model, AI
Readiness, Interoperability and Presentation pages were checked against
the code and corrected. Among the fixes: the source install cloned the old
`neo4ddi` repository; examples named the test harness's `$FIXTURE`
variable; several Cypher queries used `--` comments (SQL syntax), a
`size()` pattern expression Neo4j 5 removed, or relationship types and
properties the loaders never write; the CDI relationship table listed
mostly invented edges; the French configuration page documented a
setting that does not exist; and the Presentation page is now marked as
an advocacy page with illustrative numbers. A new HTTP API page covers
the `api` extra, `ddigraph serve`, the token, the upload limit and every
endpoint. The FAQ's answer on custom backends now matches the
contributing guide. Custom Adapters moved from Advanced to Understanding
ddigraph in the navigation. French pages call a relationship a
« relation » and use « nœud » throughout. The README's links work on PyPI, its summary
names DDI-CDI and pandas, and the package author is Philippe Bisson.
The 0.4.0, 0.4.1 and 0.5.1 entries below now carry their PyPI dates. The
HTTP API page covers jobs, who needs the token and the rate limit. The CLI
and configuration references say exactly what the XML parser expands,
which limits `DDIGRAPH_XML_HUGE_TREE` lifts, why it is off by default and
when to turn it on. The architecture, first-queries, tuning and glossary
pages no longer say a `DDIInstance` loads through the Codebook loader.

The guides, references, course, backend and advanced pages, in English
and French, describe the 0.6 graph: `key` and `identity`, `IN_DATASET`
membership, `HAS_ENTRY_POINT`, `IN_GRID` and `IN_FLOW`, stubs, the single
`ddigraph_*` schema and `--drop-legacy`, `--resolve`, `--strict-parsing`,
the new `LoadResult` counts, the RDF layout, the SHACL shapes from the
mapping spec and the three pandas frames, each example with its real
output. Two pages are new: **Node Identity** (`user-guide/identity.md`)
explains how a node is named, how a reference finds its end, stubs and
conflicts, and **Upgrading to 0.6** (`project/upgrading.md`) gives the
migration recipe for a 0.5 database and a table of every renamed or
removed name. `ddigraph export --dataset-id` and `--dataset-name` and
`ddigraph preview --dataset-id` no longer say they are for Codebook input
only.

Two new pages, in English and French. **The Store**
(`user-guide/store.md`) covers generations and HEAD, the store's layout
and settings, each `ddigraph store` command with its real output,
`--as-of`, what `diff` counts as a change, atomic writes, leftovers and
the per-dataset lock, and the segment and manifest format. It also
covers loads through the store: `load --store`, the order in which a
delta is applied, the `:DDILoad` marker, why a rerun after a crash
converges, and `--fresh`. **Bulk Import and Large Files**
(`advanced/bulk-import.md`) shows the `neo4j-import` export and a
blue/green switch on Community Edition, which serves one user database
at a time: import the new database while the old one serves, switch
`initial.dbms.default_database` and restart, then set
`DDIGRAPH_NEO4J_DATABASE` and run `ddigraph bootstrap`. It also covers
`--memory-limit`, the temporary files (about 1 KB per element at peak),
and `python -m ddigraph.bench run`, with one run's numbers against
0.5.1. The CLI and configuration references gain the `store` command,
`--memory-limit`, `--store`, `--fresh`, the two new export formats, and
`DDIGRAPH_MEMORY_LIMIT_MB`, `DDIGRAPH_STORE_DIR` and
`DDIGRAPH_USE_STORE`. The architecture, FAQ, DDI-L, Learn 3 and HTTP API
pages now say that a parse reads the whole file first and sorts on disk
past the memory limit, and they give the stream's order. The FAQ no
longer says that Community Edition serves only a database named `neo4j`.

The RDF page has a section on storing a graph in Oxigraph and querying it
with SPARQL, and covers the DDI-CDI class of a CDI node and the
`ddigraph:externalReferences` predicate; Learn 4, the RDF case study and
the upgrade guide no longer say external references are
`skos:exactMatch`. The installation page lists the `oxigraph` and `arrow`
extras. The contributing page says how the model is built and
regenerated, and the store page lists the manifest's `model_hash`.

New pages DDI-Lifecycle 4.0 (experimental) and DDI-CDI 1.1 (experimental)
say what each flavor reads, how to load and validate a file with it, and
what it does not read yet. A new metamodel reference page describes the
model files, the LinkML subset and the annotations ddigraph adds; its
table of classes, enums, identifiable classes and file size per flavor is
written by `scripts/generate_metamodel_docs.py`, whose `--check` runs in CI.
The CLI reference lists the experimental choices of `load --format`,
`store add --flavor` and `validate --flavor`.

A new page, The Rust engine, covers installing it, `--engine` and
`DDIGRAPH_ENGINE`, what it reads, how it differs from lxml, and how to
compare the two. Another, The sandbox, covers why to read untrusted files in
the sandbox, how to build the guest, `ddigraph.sandbox.parse`, its limits and
errors, how the guest is contained, and the nsjail config. The CLI and configuration references list `--engine`
and `DDIGRAPH_ENGINE`. The Rust engine page and `rust/README.md` say that
the engine reads every flavor, how it raises limits as libxml2 and lxml do,
which wheel serves which Python, its speed, the rare cases that still
differ, and (the README) how to fuzz it. The Rust engine page also says
that `DDIGRAPH_ENGINE` applies to load, export, preview, store add and the
HTTP API, not to every command (`validate --shapes` reads with lxml), and
which files `conform --engine rust` skips. The sandbox page gives the fuel
each flavor and dense Codebook files use, and says that the clock may stop
a large file made mostly of `<` before the fuel does. Bulk Import and Large Files
documents `python -m ddigraph.bench run --engine`, with a table of the Rust
engine's times and peaks against lxml's for Codebook, DDI-L and DDI-CDI at
50,000 to 400,000 elements.

The store page covers the Merkle buckets, `store changes`, `store stubs` and
repair, and the Neo4j backend page and the CLI reference cover `ddigraph
repair`. A new page, Queries Across Engines, covers `ddigraph.query`:
building a query, the rules it is checked against, its Cypher and SPARQL,
running it on each lens, `conform query`, and where engines still differ
(Oxigraph keeps a language in lower case; Neo4j compares strings by UTF-16
code units in `<`, `<=`, `>` and `>=`).

New pages: PostgreSQL and DuckDB Backend, Arrow Flight, and Candidate
Links. The first covers installing the extras, loading and reading back,
the tables and why each value has a typed column, querying with
`ddigraph.query`, SQL/PGQ with duckpgq and what stays plain SQL, checking
with `conform`, and what the SQL lens does not do. Queries Across Engines
covers `to_sql` and `to_pgq`, and says that after a purge a query still
finds a node another dataset holds by the purged flavor's label, on every
engine. The CLI reference covers `match` and `serve --flight`.

The site now builds with [Zensical](https://zensical.org/) instead of
MkDocs, in both languages. `zensical.toml` builds the English site and
`zensical.fr.toml` the French one, and `scripts/build_docs.sh` builds both,
strict. The `docs` extra installs Zensical and ghp-import in place of
MkDocs and its plugins, and the release still pushes the site to the
`gh-pages` branch.

The site also has a new look, Zensical's modern theme, and is easier to
browse. The sections are tabs across the top, so the side menu lists only
the current section's pages. Pages load without a full reload, show where
they sit in the site, and end with links to the previous and next page.
The home page has a logo, a tagline and an icon on each card, and a bar at
the top points 0.5 users to the upgrade guide. The colour toggle adds a
third setting that follows the system. Every page shows its title again: a
style meant for the home page had hidden all of them. The language
selector stays on the same page, as before.

The docs now reach a code list's answer categories through its codes. A
code with an ID of its own is a node in 0.6, and DDI 3.2 and 3.3 require
one, so recipes that went from a `CodeList` straight to `HAS_CATEGORY`
found nothing in a valid file. They use
`(cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)` now, and a docs
lint check keeps it that way. This covers the AI readiness, Neo4j,
first-queries, ten-minutes, relationship model and interoperability pages,
and lesson 8's tool. The AI readiness recipes also use the `urn` index,
leave stubs and non-code questions out of the answer-list check, and no
longer count a construct scheme as reaching its constructs. Its vector
search note says when embeddings or the index must be made again. Lessons 7
and 8 use the current Claude model, and lesson 7 shows its real output. The
SDMX pattern names its nodes `SDMX*`, as the demo does, so they never mix
with the `Code` and `Attribute` nodes ddigraph writes, and `demo/demo.md`
gives the SDMX scripts' order and the extras they need.

A new page, SKOS and XKOS, documents what the RDF export maps for you: the
published class of each code list, category and classification label, the
SKOS properties of their labels and codes, and the SKOS and XKOS predicates
of their relationships. It says which XKOS terms are not written (a
classification's levels), gives runnable SPARQL for both, and shows how to
link your categories to a published
classification with `skos:exactMatch`, in RDF or in Neo4j. A test keeps its
tables equal to the vocabulary.

The Installation page lists every extra, with the `postgres`, `duckdb`,
`match` and `sandbox` extras it lacked. A new table there says what each
backend needs, and the page gives Docker commands for local PostgreSQL
and Gremlin servers. The home page's list of extras adds the five it
lacked. Both say that on Python 3.15, `all` leaves out `duckdb` and
`match`. The PostgreSQL page says how to run a server to try the lens.
The Contributing page now says how to run the live tests: the three
servers, the variables that name them, and that the tests empty them.

The docs caught up with 0.6 everywhere. Source installs use `uv sync`,
since pip alone cannot find ddigraph-core 0.6 before its release; the pip
form names `./rust/fallback`. The upgrade guide gains a Behaviour Changes
section. Every list of backends names the SQL, Oxigraph and memory lenses,
DDI-Lifecycle reads "3.1 to 3.3", the NetworkX, pandas and Gremlin pages
say what changed in 0.6, and the CLI reference documents `export
--validate` and the `shapes` options. The README, both contributing guides
and SECURITY.md say what is current. A new Quality Assurance page lists the
gates, thresholds, tests, mutation scores, naming rule, metrics and the
release checklist.

The HTTP API page says that the test client needs `httpx2`, which the
`api` extra does not install. The tuning page says that a Codebook chunk
also ends at `chunk_size` relationships. The Gremlin page shows how to
remove one dataset and keep the vertices another dataset shares. The
architecture page says which Codebook elements become
`DDIGenericIdentifiable` nodes, with or without an ID. The NetworkX page
reads node-link JSON back, with each edge key a tuple again.

## 0.5.1 — 2026-10-04

Finishes what 0.5.0 deferred, and fixes what turned up on the way. Every
backend the README names now ships, is tested and reads all three DDI
flavors; `ddigraph validate` checks graphs as well as XML; and the RDF
vocabulary covers statistical classifications. Three silent data-loss bugs
are fixed: namespaced DDI-Codebook input, and two in the JSON/CSV export.

Of the 0.5.0 "Deferred to 0.6.0" list, all but content negotiation on the
vocabulary namespace landed here; that one needs hosting the project does
not have.

### Upgrading from 0.5.0

Four changes alter output that 0.5.0 users may already depend on. Each one
fixes something that was wrong, but check them before upgrading.

- **JSON and CSV exports:** node records carry the type as `node_label`,
  not `label`, plus a new `node_id`. In 0.5.0, `label` held the type for
  some nodes and the display name for most. It is now always the display
  name, the node's own property.
- **Composite-identity relationships** in JSON and CSV name their
  endpoints by every identity part, joined with `|`. Single-key endpoints
  are unchanged.
- **RDF types:** `Dataset` nodes are `dcat:Dataset`, not
  `dcterms:Dataset`, and `CDIStatisticalClassification` is
  `skos:ConceptScheme`, not `xkos:ClassificationLevel`. Queries that
  matched the old types need updating. The `ddigraph:` project types are
  unchanged.
- **`ddigraph validate` exits 2**, not 1, when it cannot check a file at
  all, such as a flavor with no bundled schema.

### Added

- **`ddigraph validate` checks graphs against the SHACL shapes.** XSD
  answers "is this valid DDI?"; SHACL answers "is this the graph ddigraph
  promises?", which is the question whoever receives an export is asking.
  Until now it took `ddigraph shapes`, a `pyshacl` install and a script.

  ```bash
  ddigraph validate survey.ttl --flavor lifecycle   # an RDF export
  ddigraph validate survey.xml --shapes             # XSD, then SHACL
  ```

  RDF input is recognised by extension and checked against the shapes
  alone. DDI XML is projected the way `export` would and checked against
  the shapes for its detected flavor. Results are read from pyshacl's
  report graph rather than its text, sorted so a report is stable, and
  `--json` carries each one's focus node, path and constraint. An RDF file
  that does not parse is reported as not conforming (exit 1), not as a
  traceback. Also available as `ddigraph.validation.validate_shapes()`,
  which raises `GraphParseError` for such a file. Needs the `[shacl]`
  extra.

- **NetworkX, pandas and Gremlin adapters ship in the package**
  (`ddigraph.backends`). Before, they were `demo/` scripts outside both
  the wheel and the sdist, and the Gremlin and pandas ones only read
  DDI-L. Each is one call, takes DDI XML of any flavor or an RDF export,
  and is tested:

  ```python
  from ddigraph.backends.networkx import to_networkx
  from ddigraph.backends.pandas import to_dataframes
  from ddigraph.backends.gremlin import write_gremlin

  G = to_networkx("survey.xml")  # nx.MultiDiGraph
  frames = to_dataframes("survey.xml")  # frames.nodes, frames.relationships
  result = write_gremlin(g, "survey.xml")  # any TinkerPop server
  ```

  - **NetworkX**: node ids are `"<label>:<key>"`, because a key is only
    unique within its label; the type is `node_type`, so it cannot
    collide with a record's own `label`. Edges are keyed by type, so a
    reload adds nothing. `flatten_lists=True` makes the graph writable
    as GraphML or GEXF.
  - **pandas**: the same columns as the CSV export, and `frames.of(label)`
    for one type with only the columns it uses.
  - **Gremlin**: idempotent upserts in batched requests. Vertices are
    found by label and a `node_key` property; edges are written after
    every vertex, so a codebook edge that points at a later batch is
    not lost. `label` and `id` properties become `ddi_label` and
    `ddi_id`, because Cosmos DB and others reserve them; lists are
    joined with `|`. The result counts any edge skipped for a missing
    endpoint. Verified against Apache TinkerPop Gremlin Server 3.8.2 by
    `tests/test_backends_gremlin_live.py`, which runs when
    `GREMLIN_URL` is set.

  New backend pages for pandas, rewritten NetworkX and Gremlin pages, and
  quickstart tabs for all three, in both languages. The Gremlin page's
  "full example" called `fragment.element_type`, `.references` and
  `.to_dict()`, none of which exist, and its path query followed
  `ASKS_QUESTION` from a `QuestionConstruct`. The construct's edge to its
  question is `REFERENCES_QUESTION`.

- **Classification structure is aligned to XKOS, for DDI-L and DDI-CDI
  alike.** Each alignment was checked against the XKOS specification
  rather than inferred from names; a wrong alignment is worse than none,
  because consumers act on it.

  - Classes: `StatisticalClassification` and its CDI twin are
    `skos:ConceptScheme` ("each major version of a classification is
    represented in XKOS by a `skos:ConceptScheme`"); `ClassificationItem`
    and `CDIClassificationItem` are `skos:Concept`; `ClassificationLevel`
    is `xkos:ClassificationLevel`; the three correspondence-table types
    are `xkos:Correspondence` and `CDIConceptMap` is
    `xkos:ConceptAssociation`; `CDICategorySet` is `skos:ConceptScheme`;
    `DataSet` and `CDIDataSet` are `dcat:Dataset`.
  - Predicates: `HAS_CLASSIFICATION_ITEM` becomes `skos:inScheme` from
    the item's side, like `HAS_CATEGORY`; `HAS_CONCEPT_MAP` becomes
    `xkos:madeOf`; `IS_SUCCESSOR_OF` becomes `xkos:follows`, and
    `IS_PREDECESSOR_OF` the same predicate turned around, because XKOS
    reads "NACE rev. 2 followed NACE rev. 1.1".

  Left unaligned on purpose: XKOS defines no class for a classification
  series or family, and `MAPS`/`MAPS_TO` also join record relations to
  logical records, where `xkos:compares` would be wrong. 18 of the 32
  curated DDI-CDI types were unaligned; 11 still are.

### Changed

- **`ddigraph validate` exits 2 when it cannot check a file** -- no
  bundled schema for the flavor, or the `[shacl]` extra missing -- where
  it used to exit 1, the same as a file that fails. Scripts can now tell
  bad data from a broken setup. `0` and `1` are unchanged.
- **`pandas` and `gremlinpython` are in `[dev]`**, so the new adapters'
  tests and runnable doc examples execute in CI rather than skip.

### Fixed

- **JSON and CSV exports wrote the node type where the display label
  belonged, and could not be joined.** Two faults in the same record:

  - The node type went under `label`, and the node's own `label`
    *property* -- its human-readable name, which most nodes have -- then
    overwrote it. The type column held names like "Test Instrument", and
    the JSON summary's `nodes_by_label` counted those names.
  - A relationship named its endpoints by their *first* identity value
    alone. A composite identity's first part is shared: all fourteen
    `DDIGenericIdentifiable` nodes in the sample codebook are keyed on
    `(dataset_id, element_tag, identifiable_id)`, so every edge leaving
    any of them named the same start node.

  Node records now carry **`node_label`** (the type) and **`node_id`**,
  written after the properties so nothing can overwrite them, and
  `start_id`/`end_id` use the same key. `node_id` is the identity value
  itself for single-key nodes, so those edges read exactly as before; a
  composite key joins its parts with `|`. The `label` key is now always
  the property. The key function is public as
  `ddigraph.graph.node_key()`. RDF output was never affected: its writer
  already used every identity part.

- **`Dataset` nodes were typed with a class that does not exist.**
  `dcterms:Dataset` is not in DCMI Metadata Terms -- `Dataset` lives in
  the separate DCMI Type vocabulary -- so every exported dataset carried
  an undefined type. It is now `dcat:Dataset`, the W3C class data
  catalogs read, and `dcat:` is a bound prefix.
- **`CDIStatisticalClassification` was typed `xkos:ClassificationLevel`.**
  A level is a layer *within* a classification; the classification itself
  is a `skos:ConceptScheme`. Both shipped in 0.5.0, so RDF exported with
  it carries the old types; re-export to get the corrected ones.
- **A DDI-Codebook file in its official namespace silently lost data.**
  Real codebooks declare `ddi:codebook:2_5` (or `2_6`); the test fixtures
  do not, and the demo corpus is all DDI-L, so no namespaced codebook had
  ever been parsed in CI. The top-level dispatch ignored namespaces, but a
  dozen nested lookups -- questions, universes, categories, concepts,
  series, groups, collection events, and every label -- matched bare tag
  names only. On the sample codebook, 9 of 62 nodes and 17 of 73
  relationships disappeared with no error. Lookups now match in any
  namespace, and a test requires a namespaced copy of each codebook
  fixture to project an identical graph, properties included.

  The same change fills two labels the parser had been dropping on mixed
  documents: a `<l:labl>` inside a DDI-L `logicalRecord` or
  `physicalStructure` embedded in a codebook was invisible to the bare
  `labl` lookup.

### Removed

- **`demo/load_networkx.py`, `demo/load_pandas.py` and
  `demo/load_gremlin.py`**, superseded by `ddigraph.backends`, as
  `demo/load_rdf.py` was by `ddigraph export` in 0.5.0.

### Testing

- **Line endings are LF on every checkout.** `.gitattributes` now sets
  `eol=lf`, so a Windows clone with `core.autocrlf=true` no longer fails
  the schema checksum and `ruff format` gates on bytes nobody changed.
- **CI runs on Windows** (Python 3.12, every blocking gate), alongside the
  three Linux legs. The two failures above were invisible to a
  Linux-only matrix.
- **The served RDF vocabulary is checked in CI.** `vocabulary.ttl` is
  generated from the alignment tables and published at the namespace IRI,
  but nothing caught it drifting from them.
- **Python 3.15 release candidates run in CI**, non-blocking. The
  `requires-python` cap stays at `<3.15` until 3.15.0 final passes.
- **Documented bash examples run on Windows.** A bare `"bash"` in
  `subprocess` resolves to the WSL launcher in `System32` before `PATH` is
  searched, and WSL cannot see the virtualenv. The test now finds bash on
  `PATH` (Git Bash) and skips the bash examples when only the WSL
  launcher is available.

## 0.5.0 — 2026-08-16

Makes the RDF story real. The package advertised five graph backends and
shipped one, and the RDF surface that did exist was spread across four
mutually inconsistent namespaces and three predicate conventions, so
nothing it produced could be joined to anyone else's data. This release
settles the vocabulary, gives every DDI flavor one graph shape, and
removes the CLI verbs deprecated in 0.4.0rc1.

### Added

- **Backend-neutral graph view** (`ddigraph.graph.view`). `iter_graph()`
  streams any DDI file as `GraphChunk` values built from the existing
  `Node` and `Relationship` dataclasses, so exporters, previewers and
  validators target one shape instead of three. Previously only
  DDI-Codebook had such a projection, which is why every `demo/load_*.py`
  script works on DDI-L alone.
- **DDI-CDI reaches the graph tier for the first time.** It was
  parse-only: `api.aload` raises `NotImplementedError` for it, no adapter
  writes it, and the CLI has no `cdi` format choice, so a parsed CDI file
  had nowhere to go. It now projects to the same nodes and relationships
  as the other two flavors.
- **A defined RDF vocabulary** (`ddigraph.rdf.vocabulary`). One project
  namespace, versioned independently of the package, aligned to the DDI
  Alliance's own published RDF work: DISCO for
  Study/Variable/Question/Universe/DataFile, SKOS for code lists and
  categories, XKOS for classification levels. Neither vocabulary was
  referenced anywhere in this repo before. Every node carries two
  `rdf:type` triples -- the standard class for interoperability and the
  project class for identity -- because the standard alignment is
  many-to-one and could not otherwise be reversed.
- **`ddigraph export`**, the first command that writes a file rather than
  loading a database. Emits Turtle, N-Triples, JSON-LD, RDF/XML, JSON or
  CSV, needs no Neo4j connection, and works for all three DDI flavors:

  ```bash
  ddigraph export survey.xml --format turtle -o out.ttl
  ```

  RDF formats need the `[rdf]` extra; JSON and CSV work on a base
  install. Also available as `ddigraph.export()` from Python, alongside
  `ddigraph.iter_graph()` for building your own consumer.
- **RDF as an input format** (`ddigraph.rdf.read_graph`). Turtle,
  N-Triples, JSON-LD and RDF/XML parse back into the same `GraphChunk`
  stream the XML parsers produce, so everything built on the graph view
  consumes them unchanged. The round trip is lossless at triple level:
  exporting a fixture, reading it back and re-exporting reproduces the
  original graph exactly, for all four fixtures and all four
  serialisations.

  Two things make that possible, and neither is an accident. Every node
  already carried a project-namespace `rdf:type` beside its standard
  class. Relationships needed the same treatment: three published
  predicates are reached by more than one relationship type
  (`disco:question`, `skos:inScheme`, `dcterms:isPartOf` -- nine of 369
  types), and `skos:inScheme` also reverses the graph's edge direction,
  so those now carry a project-namespace companion triple. The other
  published predicates are one-to-one and get none, keeping the extra
  triples to the cases that need them.

  The reader skips subjects with no project type rather than guessing, so
  pointing it at unrelated RDF yields nothing instead of nonsense, and a
  mixed graph still yields the part it understands.
- **`ddigraph load` accepts RDF**, closing the loop:

  ```bash
  ddigraph export survey.xml --format turtle -o out.ttl
  ddigraph load out.ttl
  ```

  This needed a Neo4j writer over `GraphChunk`
  (`ddigraph.graph.writer.GraphChunkWriter`). `Neo4jGraphAdapter` takes a
  `DDIIngestGraph`, which only the codebook parser produces, so RDF and
  DDI-CDI had no way into a database. The new writer groups a chunk by
  label and identity shape and issues one `UNWIND` per group, so it needs
  no knowledge of the schema -- and it gives **DDI-CDI its first write
  path**. Labels and relationship types are validated before being
  interpolated into Cypher, because Neo4j cannot parameterise them and an
  RDF input's labels come from a file someone else wrote.
- **Code lists and categories are emitted as SKOS.** A `CodeList` becomes
  a `skos:ConceptScheme` and a `Category` a `skos:Concept`, with
  `skos:prefLabel`, `skos:notation` and `skos:definition`. Membership is
  emitted from the member's side as `skos:inScheme`, inverting the graph
  edge, because `skos:member` belongs to `skos:Collection` rather than
  `skos:ConceptScheme`. `external_references` becomes `skos:exactMatch`,
  which is the hook for joining a code list to EuroVoc, DBpedia or any
  other published vocabulary.
- **`ddigraph shapes`**, writing SHACL derived from `DDISchema` -- the same
  table that generates the Neo4j constraints, so the shapes cannot drift
  from the data:

  ```bash
  ddigraph shapes -o shapes.ttl --flavor lifecycle
  ```

  Every exported fixture is validated against them with `pyshacl` in the
  test suite, which holds the vocabulary and the writer to the contract
  consumers are asked to validate against. `--flavor` is recommended for
  real data: 21 labels appear in more than one DDI flavor with different
  identity fields, and constraints the flavors disagree on are dropped
  rather than guessed at.
- **`ddigraph preview`**, answering "what is actually in this file?"
  without a database and without an optional extra:

  ```bash
  ddigraph preview survey.xml --format html -o preview.html
  ```

  Until now the only way to see what a load had produced was to open
  Neo4j Browser and start writing Cypher; `ddigraph load` reports
  `nodes=1247, relationships=3891` and nothing about what any of them
  are. Preview reports the *shape* -- counts per node type and per
  `type -[EDGE]-> type` -- because the demo corpus runs to 65 MB and a
  box per node is unreadable. `--limit N` adds example identities when
  the counts alone do not tell you whether the right thing was parsed.

  Three renderers: `text` for the terminal, `mermaid` to paste into the
  docs or a GitHub comment, and `html` as one self-contained page with an
  inline SVG chart -- no CDN, no external stylesheet, no JavaScript, so
  it works offline and survives being emailed.
- **`ddigraph validate`**, checking a file against the official DDI XSD:

  ```bash
  ddigraph validate survey.xml || exit 1
  ```

  The package has shipped the official schemas all along -- 154 XSD files
  across Codebook 2.6, Lifecycle 3.1/3.2/3.3 and CDI 1.0 -- and only the
  build-time codegen ever read them. Nothing let a user ask the question a
  data archivist asks first. It picks the schema from the flavor and, for
  DDI-L, from the version the document declares in its own namespace, and
  exits non-zero on a violation. `load` and `export` take `--validate` to
  run the same check as a pre-flight. No new dependency: `lxml` was already
  required and covers XSD 1.0, which is what the DDI schemas are.

  **It is opt-in, and the reason matters.** Every XML fixture in this
  repository fails validation -- they are synthetic, and the Codebook one
  is a bare `<codeBook>` with no namespace at all -- as does a good deal of
  published DDI. Those files parse and load correctly. Validating by
  default would refuse work that currently succeeds.

  It also required working around a defect in the DDI Alliance's own
  Codebook 2.6 schema, which is not itself valid XSD: in 55 places an
  `xs:attribute` holds its `xs:annotation` after its `xs:simpleType`, while
  the specification requires `(annotation?, simpleType?)`. Every conforming
  parser rejects it, so without intervention Codebook could not be
  validated at all. The file's checksum matches `schemas/manifest.json`, so
  this is upstream rather than a vendoring accident. ddigraph reorders the
  annotations in the in-memory tree and leaves the file byte-identical, and
  a test asserts the repair changes no element and no name.
- **`--include-cdi`** on `ddigraph bootstrap`, for pre-provisioning the
  DDI-CDI schema when CDI data is written by something other than
  ddigraph.
- **The vocabulary namespace resolves.** `vocabulary.py` described the
  namespace IRI as dereferenceable, and it was not: nothing was served at
  it, so every IRI in every exported file pointed at a 404. There is now a
  reference page at `https://pbisson44.github.io/ddigraph/ns/1.0/` and a
  `vocabulary.ttl` beside it, defining 249 classes, 369 object properties
  and 85 datatype properties.

  It is generated from `DDISchema` -- the same table behind the Neo4j
  constraints and the SHACL shapes -- so it cannot describe terms the
  exporter does not emit, and a test fails if the committed copy drifts.
  A hand-maintained mapping table that no code implemented is what this
  release started out fixing; a hand-maintained vocabulary document would
  have been the same bug one level up.

  Terms with a published equivalent are declared against it rather than
  redefined (`rdfs:subClassOf disco:Question`, not `owl:equivalentClass`,
  because the alignment is many-to-one). The three predicates whose graph
  direction is opposite to the published one are declared `owl:inverseOf`
  rather than `rdfs:subPropertyOf`, since calling them subproperties would
  tell a reasoner the scheme is in the concept. The document asserts
  nothing about DISCO, SKOS or XKOS terms themselves.
- **`shacl` extra** (`pip install "ddigraph[shacl]"`), pulling `rdflib`
  and `pyshacl`.
- **`tests/fixtures/cdi_sample.xml`**, a small materialised DDI-CDI file.
  The demo corpus lives in Git LFS and is not materialised in CI, so the
  suite needed its own.

### Changed

- **`xmlschema` is no longer a runtime dependency.** It appears nowhere
  under `src/`; its only use is `scripts/generate_schema_definitions.py`,
  the XSD codegen, which is not shipped in the wheel. Every base install
  was pulling it, and `elementpath` behind it, for nothing. It now lives
  in `[dev]`.
- **`ddigraph bootstrap` no longer creates DDI-CDI constraints by
  default.** A codebook bootstrap issued 154 queries, 77 of them for a
  format with no shipped writer; it now issues 77. Use `--include-cdi` to
  restore the old behaviour.
- **The `__version__` fallback for uninstalled checkouts reads
  `0.0.0.dev0`.** It had been pinned at `"0.4.0"` through three patch
  releases, because nothing makes a hard-coded literal follow
  `pyproject.toml`. A version that cannot be trusted now looks like it.

### Documentation

- **Documented examples are executed by the test suite.** A fenced block
  opts in with a `<!-- runnable -->` marker and is then run for real, in
  both languages. Nothing checked this before, which is why three
  documented examples could not run: `backends/networkx.md` called
  `nx.info(G)`, removed in NetworkX 3.x while the extra requires `>=3.6.1`,
  and `backends/rdf.md` documented a `DDIFragmentParser()` / `.parse(path)`
  API that has never existed.
- **`backends/rdf.md` rewritten** in both languages. It described four
  different namespaces across two examples, a predicate mapping table no
  code implemented, and an API that does not exist. It now documents the
  shipped commands, the real vocabulary, and the SKOS output.
- **Python examples that cannot be executed must still parse.** Plenty of
  them legitimately cannot run in CI -- they need a database, a Gremlin
  server, or an API key -- so they are now syntax-checked instead. That
  caught `backends/gremlin.md` in both languages: a nested `for` with no
  indented body, which raised `IndentationError` before reaching the API it
  was demonstrating, using `fragment.element_type` and `.fragment_id`,
  which no object in the package has. Rewritten against `iter_graph`, with
  the two-phase collect-then-wire ordering the DDI-L parser requires.
- **Documented `ddigraph` imports are verified.** Every
  `from ddigraph... import X` in the docs must resolve, which covers the
  examples that need a database and so cannot be executed. It found
  `CDILoader`, which has never existed, and a `ddigraph.settings` module
  that is called `ddigraph.config`.
- **The parser API that never existed is gone from the docs.** Twenty-five
  occurrences of `DDIFragmentParser()` followed by `.parse(path)` were
  spread across seven pages in both languages; the real class takes the
  path in `__init__` and exposes `parse_batches()`. Those examples now use
  `iter_graph`, and a test rejects the old idiom.
- **An eight-lesson course**, `learn/`, in both languages. It teaches the
  concepts and the package together: why survey metadata is a graph, how to
  inspect a file before loading it, the node/edge/identity model, the RDF
  vocabulary and why every node carries two types, XSD against SHACL,
  building a pipeline to a store ddigraph has never heard of, and two
  lessons on putting the graph in front of a language model -- grounding it
  so it stops inventing your survey, then giving it a tool so it can query
  the graph itself. Each lesson carries an exercise with a hidden solution,
  and every code block in all eighteen pages is executed by the test suite
  except the two that need an API key, which are marked as such.
- **New case study**, `advanced/rdf-case-study.md`, walking a code list
  from DDI to validated linked data. Every step in it runs in CI.
- **"Included with ddigraph" corrected** for rdflib, gremlinpython and
  networkx across three pages and two languages. All three have been
  optional extras since 0.4.0rc1.
- `reference/cli.md` covers `export`, `shapes`, `preview`, `--include-cdi`
  and RDF input; `getting-started/installation.md` covers the `shacl`
  extra and no longer lists `xmlschema` as a runtime dependency.

### Removed

- **`demo/load_rdf.py` and `demo/export_files.py`**, both superseded by
  `ddigraph export`. `load_rdf.py` in particular had become an
  anti-example: it minted its own namespace, emitted Neo4j relationship
  names as predicates, and flattened DDI URNs, which is precisely what
  this release set out to stop.
- **`ddigraph ensure-schema` and `ddigraph ensure-fragment-schema`**
  (breaking). Both were deprecated in 0.4.0rc1 and have named 0.5.0 as
  their removal release ever since. `bootstrap` replaces both: it
  includes the DDI-L fragment schema by default, and takes
  `--no-include-fragments` for the codebook-only case. The library
  function `ensure_fragment_schema` is unaffected -- only the CLI
  subcommands were deprecated.
- **`src/ddigraph/schema/definitions.py`**, 102 KB of unreachable code.
  Both it and the `schema/definitions/` package were tracked, and Python
  resolves a package before a same-named module, so the file had not been
  imported since the package landed -- while still shipping in every
  wheel and sdist.

### Testing

- **Mutation testing** (`make mutation`), scoped to the RDF vocabulary and
  the graph tier via `[tool.mutmut]`. Not a CI gate. It found a real
  crash -- `to_lower_camel("_")` raised `ValueError`, because the
  emptiness guard sat after the unpack that raises -- and showed that the
  Cypher generator's tests asserted substrings loosely enough that
  swapping a match variable to `None`, or dropping the row payload
  entirely, went unnoticed. Both are now pinned exactly.

### Fixed

- **`to_lower_camel` raised `ValueError` on a separator-only name.** The
  guard on an empty result ran after `head, *tail = parts`, which is what
  raises when there is nothing to unpack.
- **`NEO4J_*` silently overrode `DDIGRAPH_NEO4J_*`.** `AliasChoices` is
  first-match-wins and every connection field listed the bare industry
  name first, so the prefix the docstring called "preferred" always lost.
  A stale `NEO4J_URI` in a shell or `.env` redirected writes to the wrong
  database while `resolve_credentials_source()` reported `DDIGRAPH_*` as
  the source. Bare `NEO4J_*` names still apply when no `DDIGRAPH_*` value
  is set, so Aura credential files keep working.
- **`include_cdi` was unreachable.** `bootstrap_queries` forwarded its
  flag positionally into `generate_all_schema_queries(include_fragments,
  include_cdi)`, leaving `include_cdi` at its `True` default regardless of
  the caller.
- **`DDIIngestGraph.nodes()` raised `AttributeError` on any codebook file
  containing a processing event.** `_NODE_MAPPINGS` gave `ProcessingEvent`
  an identity field of `event_id` against a record whose attribute is
  `processing_event_id`. It survived because the Neo4j adapter writes
  through `as_dict()` and never touches that projection.
- **DDI-CDI relationship endpoints named labels no node could have.**
  Endpoint labels came straight from the association tag, but the parser
  collapses many concrete tags into shared collections -- `Step` lands in
  `activities` and surfaces as `CDIActivity` -- so 102 of 134 endpoint
  labels were unreachable and a consumer joining on `(label, identity)`
  would fabricate a node beside the real one.
- **Bootstrap permission errors pointed at `NEO4DDI_NEO4J_DATABASE`**,
  removed in 0.4.0 and ignored since.
- **Composite-identity nodes collapsed onto one RDF subject.** The writer
  minted subject IRIs from the first identity value alone, so all fourteen
  `DDIGenericIdentifiable` nodes in a codebook fixture -- keyed on
  `(dataset_id, element_tag, identifiable_id)` and sharing a `dataset_id`
  -- landed on one IRI with their properties merged. Every identity value
  now participates.
- **`ruff check .` failed on `main`.** `demo/audit_graph_standalone.py`
  carried a non-raw docstring containing backslashes (`D301`), failing the
  blocking lint gate; its `audit/` twin already had the `r` prefix.

### Deferred to 0.6.0

- **Gremlin, NetworkX and pandas remain demo scripts, not adapters.**
  `src/ddigraph/` ships two write paths -- `Neo4jGraphAdapter` and the new
  `GraphChunkWriter` -- and nothing else. This release stopped the README
  and the backend pages from claiming otherwise, and `iter_graph` now
  makes writing one of these a short piece of work rather than a parser
  rewrite, but a shipped, tested adapter for each is its own iteration.
- **Content negotiation on the vocabulary namespace.** GitHub Pages serves
  the reference page at the namespace IRI, which is what makes it
  dereferenceable for a human. It cannot answer `Accept: text/turtle` with
  `vocabulary.ttl`, and individual term IRIs
  (`.../ns/1.0/Study`) do not resolve on their own -- only the namespace
  document does. Both need hosting that this project does not currently
  have. The Turtle is published and linked; it just has to be fetched by
  its own URL.
- **SHACL validation behind a CLI verb.** `ddigraph validate` checks a
  document against its XSD; nothing checks an *export* against the shapes.
  `ddigraph shapes` writes the SHACL and the test suite runs `pyshacl`
  against it, so that second check is two commands and a `pyshacl` install
  rather than one verb. Folding it in is small, but it wants a considered
  exit-code and report format rather than printing whatever `pyshacl`
  returns.
- **SKOS coverage beyond code lists.** Categories, code lists and concept
  schemes are mapped. `xkos:ClassificationLevel` is used for
  `CategoryGroup` alone; the wider XKOS surface -- classification
  correspondences, levels across a whole scheme -- is untouched.
- **DDI-CDI is readable and writable but not curated.** It reaches the
  graph tier and RDF for the first time in this release, and every one of
  its 210 entity types resolves to a project-namespace term. None of them
  are hand-aligned to published classes the way the DDI-C and DDI-L
  concepts are.

## 0.4.3 — 2026-08-12

- ruff format and check

## 0.4.2 — 2026-06-13

Operational hardening for multi-file graphs and the packaged
distribution, plus a graph-audit tool and broader loader test
coverage.

### Added

- **Survey-root entry-point labelling**
  (``AsyncFragmentGraphWriter.mark_entry_points``): every ``Instrument``
  and ``StudyUnit`` is now labelled ``:EntryPoint``, not just the file's
  declared ``TopLevelReference``. A single FragmentInstance declares one
  top level, but a file -- or an accumulated multi-file graph -- can hold
  many survey roots; all of them are now discoverable as traversal entry
  points regardless of how many files were loaded.
- **``audit/audit_other_nodes.py``** -- a standalone audit script that
  explains the generic "Other" nodes in a loaded graph and flags any
  genuine problems.
- **Expanded loader tests**: fragment entry-point marking,
  ``_resolve_reference`` fallback paths, a loader integration test, and
  coverage for declared-top-level vs. survey-root labelling.

### Changed

- **``audit/`` excluded from the published sdist** so the packaged
  distribution stays lean; audit tooling now lives under ``audit/``.
- mkdocs-material "grid cards" rendering fix on the docs home page.

### Fixed

- Silenced the ``DeprecationWarning``s that ddigraph's own deprecation
  shims emitted during the test run.
- markdownlint ``MD007`` (unordered-list indentation) addressed via
  inline directives.

## 0.4.1 — 2026-06-04

Correctness release. Makes DDI-L fragment identity version-aware and
smooths Neo4j Aura configuration, alongside CI/publish hardening.

### Added

- **``NEO4J_USERNAME`` recognised** as a config alias (added to the
  ``neo4j_user`` ``AliasChoices``) so Neo4j Aura ``.env`` files -- which
  ship ``NEO4J_USERNAME`` -- work without edits.
- **Automated PyPI publishing** wired into the release workflow.

### Changed

- **Version-aware DDI-L fragment identity (URN-based node key).**
  ``Fragment.node_key`` / ``FragmentReference.node_key`` now key nodes on
  the full DDI URN (``urn:ddi:<agency>:<id>:<version>``) instead of the
  bare id, so two versions of the same DDI id become distinct nodes.
  ``Fragment.to_dict()`` writes the version-aware key as ``fragment_id``
  and keeps the bare DDI id as ``ddi_id``; a fragment and the references
  pointing at it derive the same key. Falls back to the bare id when no
  version is present.
- Workflow permission hardening from code-scanning alerts (explicit
  ``permissions:`` blocks on the GitHub Actions workflows).
- Bumped ``codecov/codecov-action`` from 6 to 7.

### Fixed

- Demo script fixes (``demo/load_ddi.py``, ``demo/load_sdmx_lfs.py``).

## 0.4.0 — 2026-06-03

Final milestone of the 0.4.0 simplification work. The bespoke
DDI-Codebook record builders collapse onto a declarative,
mypy-checked composition registry, and the redundant generic-dispatch
table folds into a single fallback. The XSD files remain the source of
truth for items, their fields, and their relationships.

### Added

- **Declarative composition registry**
  (``src/ddigraph/ingest/_composition_specs.py``): one typed
  ``CompositionSpec`` per regular flat codebook handler. A single
  walker (``BatchBuilder._run_composition``) consumes the registry,
  replacing ~30 near-identical hand-written ``ingest_*`` bodies. The
  registry is typed Python data, not a string mini-language -- it is
  mypy-checked and needs no parser (see
  ``docs/en/project/dsl-design.md`` for why a string DSL was
  rejected).
- **Selector primitives** (``src/ddigraph/ingest/_compose.py``): the
  small set of pure extraction functions (``text``, ``text_any``,
  ``metadata``, ``textual``, ``refs_by_suffix``, ``child_texts``, ...)
  the registry composes, with unit tests pinning each to the loader
  helper it mirrors.
- **Byte-equality snapshot gate**
  (``tests/test_codebook_loader_snapshot.py``): every per-handler
  migration is verified to produce a byte-identical record set against
  a committed baseline.

### Changed

- **Generic codebook dispatch collapsed**: the 77-line block in
  ``_build_handlers`` that registered one identical lambda per
  ``_GENERIC_IDENTIFIABLE_TAGS`` member is gone. The iterparse loop now
  falls back to ``ingest_generic_identifiable`` directly, leaving the
  frozenset as the single source of truth for generic dispatch. The
  audit script and dispatch-coverage tests import that frozenset
  instead of scraping it from source.
- **``ingest/loader.py`` reduced** from 4,289 to ~3,500 lines with no
  behaviour change; the remaining bespoke handlers are genuinely
  recursive (spawn child records) or irregular (custom id derivation,
  metadata-dict mutation) and stay as clean Python.

## 0.4.0rc1

Third milestone of the 0.4.0 simplification work. Adds the tooling,
naming, packaging, and CI gates that make the package PyPI-ready,
along with the contributor on-ramp and an advisory readability tool
for the docs tree.

### Added

- **CRUD-simple Python API** (carried from 0.4.0b1) is now backed by
  a comprehensive guard suite: 34 ``tests/test_extras_lazy_imports.py``
  cases enforce that no module under ``src/ddigraph/`` top-level
  imports any optional extra; 54 ``tests/test_public_api.py`` cases
  enforce the public/private naming convention (every public module
  declares ``__all__``; no name in any ``__all__`` starts with a
  single underscore; private modules are not referenced from docs
  or demos).
- **Packaging audit gates** in ``publish.yml``'s dry-run job:
  ``twine check``, ``pyroma -d`` (now scores 10/10), and
  ``check-manifest`` (clean against the hatch sdist target).
- **OIDC Trusted Publishing** wired into the PyPI publish job;
  drops ``secrets.PYPI_TOKEN`` and adds the standard
  ``environment: pypi`` + ``id-token: write`` configuration.
- **Markdownlint gate** (``DavidAnson/markdownlint-cli2-action@v23``)
  on every PR. The repo passes the comprehensive ruleset at 0
  violations after auto-fixes plus targeted annotations of bare
  ``` fences with the ``text`` language.
- **``scripts/check_readability.py``** advisory Flesch-Kincaid
  grade-level audit over ``docs/en/``. Uses ``textstat`` (optional
  ``docs`` extra) and strips YAML front matter, fenced code, HTML
  tags, and mkdocs admonition markers before scoring.
- **``CONTRIBUTING.md``** at the repo root with the dev-loop
  checklist; deep guide lives at ``docs/en/project/contributing.md``.

### Changed

- **Tooling retargeted to Python 3.14**:
  ``[tool.ruff] target-version = "py314"``,
  ``[tool.mypy] python_version = "3.14"``. ``requires-python``
  drops the ``!=3.14.1`` exclusion.
- **``pydocstyle`` retired** in favour of ruff's ``D`` rule family
  (Google convention). The separate ``ruff check --select D`` CI
  step is gone; ``ruff check .`` now exercises the whole file tree.
- **ruff ``N`` (pep8-naming) enabled** with documented per-rule
  ignores (``N802``/``N806``/``N811``) for stdlib mirror names,
  uppercase namespace locals in demos, and constant-alias imports
  in tests.
- **Optional extras split**: rdflib, gremlinpython, networkx,
  pandas + openpyxl, and sdmx1 are now ``[project.optional-dependencies]``
  groups (``[rdf]``, ``[gremlin]``, ``[networkx]``, ``[pandas]``,
  ``[sdmx]``) plus an ``[all]`` aggregator. Base install drops to
  six packages (lxml, neo4j, orjson, pydantic, pydantic-settings,
  xmlschema).
- **`NEO4DDI_*` env-var aliases removed**, with a one-shot
  ``DeprecationWarning`` in ``Settings.model_post_init`` listing
  every offending variable still in the environment. Use
  ``DDIGRAPH_*`` going forward.
- **CLI four-verb shape**: added ``ddigraph bootstrap`` and
  ``ddigraph version``. ``ensure-schema`` and
  ``ensure-fragment-schema`` are retained as deprecated wrappers
  pointing users at ``bootstrap``; scheduled for removal in 0.5.0.

### Deprecated

- ``NEO4DDI_*`` environment variables (removed from the validation
  alias chain; still detected at startup for the warning).
- ``ddigraph ensure-schema`` and ``ddigraph ensure-fragment-schema``
  CLI subcommands (still functional through 0.4.x; removal in 0.5.0).

### Fixed

- Worked around a ruff 0.15.12 ``target-version = "py314"``
  formatter bug that strips parens from ``except (A, B):`` clauses
  and emits invalid Python 3 syntax. Three call sites (demos and
  the readability script) now hoist the exception tuple to a
  named module-level variable; ``except _TUPLE:`` is not a
  multi-exception clause syntactically so ruff format leaves it alone.
- mypy now excludes ``demo/`` from strict checking. Demo scripts
  depend on optional extras that the base install does not pull
  in; they are user-facing examples, not part of the typed
  package surface.

### Deferred to 0.4.0 final / 0.5.0

- **Declarative composition DSL** for the bespoke codebook
  handlers. ``ingest/loader.py`` currently sits at ~4,300 lines
  after the ``_claim_id`` consolidation; the target is ~900 lines
  once the selector DSL absorbs the remaining hand-coded
  ``ingest_*`` methods. Designing and validating that DSL is its
  own iteration.
- **Grade-10 documentation readability** rewrite across
  every ``docs/en/`` page and French parity for the eight missing
  ``docs/fr/`` pages (``user-guide/``, ``advanced/``,
  ``backends/``, ``project/``). The tooling
  (``scripts/check_readability.py``) is in; the translation +
  rewrite work is a multi-week pass.
- **Demo data to Git LFS**. The 88 MB of XML in
  ``demo/`` still ships in the repo via plain git; LFS migration
  is its own ops change.
- **``--tune key=value`` CLI flag collapse**.
  The 25+ tuning flags on ``ddigraph load`` still work; the
  collapsed form is a behaviour change for power users that
  deserves a dedicated commit.

---

## 0.4.0b1

Second milestone of the 0.4.0 simplification work. Adds the user-facing
CRUD API as the primary usage goal and starts factoring shared
loader helpers.

### Added

- **`ddigraph.load(path, *, target=...)`** -- one-line sync ingestion
  that auto-detects DDI flavor and dispatches to the right loader.
- **`ddigraph.aload(...)`** -- the async equivalent.
- **`ddigraph.detect(path)`** -- typed ``Literal["codebook","lifecycle","cdi","unknown"]``
  flavor detector.
- **`ddigraph.bootstrap(*, target=..., include_fragments=True)`** /
  **`ddigraph.abootstrap(...)`** -- create indexes and constraints
  for the configured Neo4j target.
- **`LoadResult` dataclass** with ``nodes_written``,
  ``relationships_written``, ``duration_s``, ``flavor``, ``target``,
  ``dataset_id``, ``dry_run``, and the raw ``totals`` mapping.
- **`ddigraph bootstrap`** CLI subcommand (canonical alias for
  ``ensure-schema --include-fragments``; the legacy command remains
  as a deprecated wrapper until 0.5.0).
- **`ddigraph version`** CLI subcommand that prints
  ``ddigraph.__version__``.
- **``BatchBuilder._claim_id(dedup_set, identifier)``** helper that
  consolidates the dedup-by-id pattern previously inlined in 39
  codebook ``ingest_*`` handlers.

### Changed

- The package's top-level docstring now anchors examples on the new
  CRUD API.
- ``__all__`` reordered to put the CRUD entry points first, with the
  power-user surface (loaders, batches, schema container) listed
  below as still-supported public exports.

### Deprecated

- ``ddigraph ensure-schema`` and ``ddigraph ensure-fragment-schema``
  emit a ``DeprecationWarning`` and forward to ``ddigraph bootstrap``.
  Removal scheduled for 0.5.0.

### Deferred

- The full handler collapse for the DDI-Codebook loader
  (``_capture`` driven by ``NodeDefinition.properties``) requires the
  selector DSL described in the composition design doc. The
  ``_claim_id`` helper added in this milestone is its smallest piece.
- ``--tune key=value`` / ``--config FILE`` CLI flag collapse. The
  existing 25+ tuning flags on ``load`` keep working in 0.4.0b1; the
  collapse is a backward-incompatible change for power users that
  lands in 0.4.0rc1.

---

## 0.4.0a1

First alpha cut of the 0.4.0 simplification work. Behaviour is mostly
the same as 0.3.0 -- existing imports and CLI commands keep working --
but the schema/loader internals have been reorganised so the XSDs in
``schemas/`` are now the single source of truth for node and
relationship metadata.

### Added

- **XSD-driven schema generator** (`scripts/generate_schema_definitions.py`)
  parses every bundled DDI XSD and emits Python tables under
  `src/ddigraph/schema/_generated/{codebook,lifecycle,cdi}.py`:
  - DDI-CDI 1.0: 209 entities + 240 association tags.
  - DDI-L 3.x: 189 concrete identifiables + 282 `*Reference` element types.
  - DDI-Codebook 2.6: 73 in-scope elements + 10 layout exclusions.
  CI runs the generator with `--check` so any drift between the
  committed artefacts and the XSDs blocks PRs.
- **XSD structural relationship coverage audit**
  (`scripts/xsd_coverage.py --structural`) reports per-flavor coverage
  between XSD-declared relationships and the runtime relationship
  tables. Threshold is enforced at 100 % in CI.
- **`src/ddigraph/schema/_overrides/schema_overrides.toml`** is the
  human-edited bridge between XSD-derived metadata and runtime
  `NodeDefinition` / relationship-type tables. The TOML carries 32
  curated CDI node definitions and 64 curated DDI-L relationship-type
  names; everything else falls back to deterministic defaults derived
  from the XSDs.
- **CDI public surface** at the top-level package: `CDIBatch`,
  `CDIBatchStream`, `is_cdi_format`, `parse_cdi_batches` are now
  importable as `from ddigraph import ...`.
- Pinned the 3.14 entry of the CI matrix to `3.14.4` exactly.

### Changed

- **`src/ddigraph/schema/definitions.py`** (3,218 lines) replaced with
  a `definitions/` package: `_dataclasses.py` + `codebook.py` +
  `lifecycle.py` + `cdi.py` + `__init__.py`. Every public name the old
  monolith exposed (`DDISchema`, `NodeDefinition`,
  `RelationshipDefinition`, `CODEBOOK_NODES`, `FRAGMENT_NODES`,
  `FRAGMENT_RELATIONSHIP_TYPES`, `CDI_NODES`) remains importable from
  `ddigraph.schema.definitions`.
- **CDI loader collapse.** `src/ddigraph/ingest/cdi_loader.py` shrinks
  1,617 -> 850 lines:
  - `_CDI_RELATIONSHIP_MAP` (128-line literal) becomes a one-line call
    to `cdi_relationships()` in the override loader. Every one of the
    240 XSD-declared CDI associations now produces a runtime
    relationship (was 26). 10 explicit `[ddi_cdi.relationship_overrides]`
    entries preserve historical rel_type names like `HAS_CONCEPT`.
  - `_CDI_TAG_MAP` (700-line literal) becomes a 52-entry
    `_CDI_BESPOKE_MAP` plus an XSD-driven auto-derivation for the
    remaining 158 generic-default entries.
  - 26 near-identical `CDI*Record` subclasses are deleted. Their
    optional fields (`agent_type`, `value`, `version`, `code`,
    `structure_type`, `component_type`, `dataset_type`, `domain_type`,
    `entity_type`) are promoted onto `CDIRecord`. `CDIGenericRecord`
    is kept as a backward-compatible alias.
- **DDI-L lifecycle relationship coverage.** `FRAGMENT_RELATIONSHIP_TYPES`
  now derives from `FRAGMENT_GENERATED_REFERENCES`: every one of the
  282 `*Reference` element types declared in `schemas/ddi/v3_3/*.xsd`
  has a runtime entry. The 64 curated rel_type names with semantic
  prefixes (`USES_CONCEPT`, `IN_CATEGORY_GROUP`, etc.) are preserved
  via `[ddi_l.relationship_overrides]`.
- Removed the non-existent `ddigraph audit` references from the EN/FR
  documentation indexes.

### Fixed

- Added `xmlschema>=3.4` as a runtime dependency (used by the
  CDI-flavor generator path).
- Added explicit `__all__` to `paths.py` and `schema/neo4j_adapter.py`.

### Deferred to later 0.4.0 milestones

- `cdi_loader.py` still has 33 hand-named `CDIBatch` collections; the
  downstream adapter dispatch on those is preserved unchanged. A
  follow-up commit can fold them into a dict-keyed structure once the
  Cypher adapter is ready.
- `fragment_loader.py:_extract_properties` still has type-specific
  branches (CodeList `code_count`, QuestionItem `question_text`, etc.).
  Replacing them needs a declarative-selector DSL in the override
  file; the DSL design lands once there.
- Public CRUD API (`ddigraph.load` / `aload` / `detect` / `bootstrap`),
  CLI slim, docstring + readability passes, FR docs parity, PyPI
  Trusted Publishing, and the demo data move to Git LFS land in the
  0.4.0b1 and 0.4.0rc1 milestones.

---

## Pre-0.4.0 groundwork

Retitled from "Unreleased": this section sits below 0.4.0a1 and describes
the XSD-coverage work that shipped with it, so the old heading claimed
these changes were still pending years after they landed.

### Added

- **Real XSD-driven coverage for every DDI flavor.** The bundled parsers now
  recognize every concrete identifiable element declared in
  `schemas/ddi/v3_3`, `schemas/ddi-c/codebook.xsd`, and
  `schemas/ddi-cdi/xml-schema/ddi-cdi.xsd`:
  - DDI-L 3.x: 189/189 concrete Maintainable/Versionable/Identifiable elements
  - DDI-C 2.x: 73/73 codebook elements carrying the `GLOBALS` attribute group
  - DDI-CDI 1.0: 210/210 concrete top-level entity elements
- `scripts/xsd_coverage.py` -- real XSD-parsing audit with machine-readable
  JSON output (`--json`) and configurable threshold (`--threshold`); used by
  CI and the `TestRealXSDCoverage` pytest class.
- `GenericIdentifiableRecord` and `BatchBuilder.ingest_generic_identifiable()`
  in `ddigraph.ingest.loader` -- uniform capture for concrete codebook
  elements without a bespoke record class.
- `CDIGenericRecord` and the `generic_entities` collection on `CDIBatch` --
  round-trip storage for the DDI-CDI entity classes beyond the ~35
  hand-tuned record types.
- 106 DDI-L identifiable `NodeDefinition` entries (and matching `NAME_TAGS`)
  covering every remaining concrete element in DDI-L 3.3.

### Changed

- `DDIBatchStream.__iter__` tracks whether each matched element was dispatched
  to a generic or bespoke handler and skips in-place `elem.clear()` for
  generic captures so parent handlers can still reach nested children.
- `CDIBatchStream.__iter__` only processes elements that are the XML root or
  direct children of the root, preventing nested reusable types (e.g.
  `Identifier`, `ObjectName`) from being cleared before their parent entity
  finishes parsing.
- `BatchBuilder._count_records()` (the chunk-flush trigger) no longer counts
  `generic_identifiables`, keeping existing chunk-size semantics intact even
  as broader XSD coverage introduces many auxiliary records per document.

---

## 0.1.0

### Added

**DDI Format Support**

- **DDI Codebook** (DDI-C 2.5 and 2.6) support with streaming XML parsing for files of any size
- **DDI Lifecycle** (DDI-L 3.2/3.3) FragmentInstance support with batched writes and full async I/O
- **DDI-CDI 1.0** support with a streaming parser for 25 core entity types and 12 relationship types
- **Format auto-detection** -- `detect_ddi_format()` inspects the root element and namespace to pick
  the right parser automatically
- DDI-C 2.6 entity types: NCube, NCubeGroup, DocumentDescription, SampleFrame, QualityStatement,
  StudyAuthorization, StudyDevelopment, ExPostEvaluation

**Multi-Backend Architecture**

- **`GraphWriteAdapter` protocol** (`ddigraph.schema.adapter`) for pluggable backend implementations
  (sync and async)
- **Neo4j** -- Bolt driver, schema bootstrap, UNWIND batching, retry with exponential backoff
- **RDF/SPARQL** -- via rdflib and SPARQLWrapper
- **Gremlin** -- via gremlinpython (JanusGraph, Neptune, Cosmos DB)
- **NetworkX** -- in-memory graph for local analysis and prototyping
- **pandas** -- tabular analysis and CSV/Excel export
- Demo scripts for all backends (`demo/load_rdf.py`, `demo/load_gremlin.py`,
  `demo/load_networkx.py`, `demo/load_pandas.py`)

**CLI**

- `load` with format auto-detection, `--dry-run`, `--replace`, and configurable batching
- `ensure-schema` / `ensure-fragment-schema` for database constraint and index setup
- `detect` to identify DDI format without loading
- `audit` for graph content verification
- Credential source auditing at startup

**Core Engine**

- Streaming `iterparse`-based XML parsing -- memory stays constant regardless of file size
- Async write pipeline with `asyncio.Queue` back-pressure and configurable writer concurrency
- UNWIND-based batched writes reducing Neo4j transactions by 10--100x
- Retry with exponential backoff and jitter for transient write failures
- Unified schema definitions in `ddigraph.schema.definitions` (single source of truth)
- Shared parsing utilities in `ddigraph.utils.parsing`
- Shared retry logic in `ddigraph.utils.retry.retry_transient`
- Configuration via environment variables with `.env` file support (pydantic-settings v2)
- Structured logging with configurable log levels
- Python 3.12--3.14 support

**Documentation and Project**

- Bilingual docs (English / French) with mkdocs-material and mkdocs-static-i18n
- Demo scripts for all backends
- SECURITY.md, CODE_OF_CONDUCT.md, `.pre-commit-config.yaml`
- GitHub issue/PR templates and Dependabot configuration
- `pytest-cov` with 70 % branch-coverage gate
- PyPI publication -- installable via `pip install ddigraph`
- MIT License

---

[Release history on PyPI](https://pypi.org/project/ddigraph/#history)
