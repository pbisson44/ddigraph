# Contributing to ddigraph

Thanks for taking the time to look at the project. This file is the
short version; the deeper guide lives at
`docs/en/project/contributing.md` (and `docs/fr/project/contributing.md`).

## Quick start

```bash
git clone https://github.com/pbisson44/ddigraph
cd ddigraph

# CI installs from uv.lock. With pip, name the engine's stand-in too:
# pip install ./rust/fallback -e ".[dev,docs]"
uv sync --locked --extra dev --extra docs

# Run every gate the CI uses, in CI order.
uv lock --check
bash scripts/ci_local.sh
```

`scripts/ci_local.sh` runs CI's gates in CI's order: `uv lock --check`,
the checks of the generated files, the XSD coverage audit, ruff, the
Markdown lint (pymarkdownlnt, `.pymarkdown.json`), mypy for Linux, Windows
and macOS, pytest with coverage, the readability gate, the sdist check,
`scripts/build_docs.sh` (the strict Zensical build of both languages), and
the cargo checks of `rust/` when cargo is on `PATH`. `--fast` skips the
Markdown lint and the docs build. A change to `pyproject.toml` needs
`uv lock` in the same commit. The
[quality page](docs/en/project/quality.md) lists every gate and threshold.

The same gates are wrapped as Makefile targets: `make lint`,
`make typecheck`, `make test`, `make lint-md`, `make check-schemas`,
`make check-schema-definitions`, `make check-vocabulary`, and
`make check-readability` (the last one needs the `docs` extra).
`make check-metamodel` cross-checks the metamodel with LinkML through
uvx. It needs uv and the network, so CI does not run it: run it when the
metamodel changes.

## Rules

- Never edit generated files by hand: `src/ddigraph/schema/_generated/`,
  `src/ddigraph/mm/model/`, `rust/crates/ddigraph-core/src/tables.rs`,
  the RDF vocabulary and `src/ddigraph/rdf/_cdi_classes.py`. Change
  `scripts/build_metamodel.py` or the other `scripts/generate_*.py` and
  run them again (`make schemas`, `make vocabulary`).
- Structural coverage of concrete identifiable DDI elements stays at 100%.
- mypy is strict, ruff's line length is 100, and docstrings follow the
  Google style.
- The core install stays small: a new backend dependency goes in an extra
  and is imported lazily (`tests/test_extras_lazy_imports.py`).
- English and French docs change together, and English docs stay at or
  below grade 10 readability.
- Every user-facing change gets a `CHANGELOG.md` entry.

## Live tests

Some tests run only against a live server, and they empty it. Point
them at a throwaway server only.

- `DOCS_NEO4J_URI=bolt://localhost:7687` (Neo4j 5, `neo4j/password`) runs
  the live tests of a plain `pytest`, and plans each Cypher block of the
  docs with `EXPLAIN`. They remove every node, constraint and index.
  `DOCS_NEO4J_AUTH=user/password` changes the login.
- `DOCS_POSTGRES_URI` names a throwaway PostgreSQL database for the SQL
  lens's live tests, which drop its `ddigraph_` tables.
- `GREMLIN_URL` (`ws://localhost:8182/gremlin`) names a Gremlin Server for
  the Gremlin adapter's live tests.
- The tests ignore your own `.env` and the `DDIGRAPH_*` and `NEO4J_*`
  variables in your shell, so an Aura `.env` in the checkout changes
  nothing. The contributing page on the docs site has the Docker commands
  for all three servers.
- `DDIGRAPH_TEST_DUCKPGQ` can name a local `duckpgq.duckdb_extension` file
  for the duckpgq tests. They skip when duckpgq does not load; never load
  it unsigned.
- `bash scripts/live_smoke.sh` runs the live load checks of CI's
  `docs-cypher` job.

`tests/test_docs_lint.py` checks every Cypher block of the docs against
the schema. Mark a block that shows a pattern ddigraph does not create
with `<!-- cypher: illustrative -->`, and a sketch that is not a
statement with `skip-explain`.

## The Rust engine and the proofs

- ddigraph depends on `ddigraph-core` at its own version. In this
  repository, `[tool.uv.sources]` points it at the pure-Python stand-in in
  `rust/fallback/`, so `uv sync` needs no Rust and every file is read with
  lxml. The tests that need the compiled engine (`tests/test_engine_rust*.py`,
  `tests/test_validate_rust*.py`) skip on the stand-in.
- To run them, build the engine over the stand-in, then run with
  `--no-sync`, since `uv run` would put the stand-in back:
  `uv pip install --reinstall-package ddigraph-core ./rust`, then
  `uv run --no-sync pytest`. With the engine installed, the default
  `engine="auto"` reads the tests' files with it.
- `rust/Cargo.toml`, `rust/fallback/pyproject.toml` and `pyproject.toml`
  (its version and its `ddigraph-core==` pin) carry one version;
  `tests/test_versions.py` checks it.
- `tests/test_sandbox.py` also needs wasmtime and the guest:
  `cargo build --release --target wasm32-wasip1 -p ddigraph-sandbox` in
  `rust/`, or `DDIGRAPH_SANDBOX_WASM` naming the file.
- `python tests/test_validate_rust_gate.py --documents 5000` compares the
  engine's validator (experimental) with lxml's XMLSchema.
- `proofs/` is a Lake project (Lean 4.35.0, from `proofs/lean-toolchain`).
  CI has no Lean, so run `cd proofs && lake build` and
  `tests/test_proofs.py` when you change `ddigraph.urn`,
  `ddigraph.lens.memory` or `proofs/`.

## Documented examples are executed

A fenced code block in `docs/` opts into being run by carrying a
`<!-- runnable -->` comment on the line before it. `tests/test_docs_examples.py`
then executes it, in both languages, against the fixtures in `tests/fixtures/`.

Prefer making an example runnable over leaving it illustrative. Three
documented examples in this repository could not run for months --
`nx.info(G)` was removed in NetworkX 3.x, and the RDF page described a
parser API that has never existed -- because nothing executed them.

Examples needing a live database cannot be marked runnable. The same test
file still checks that every `from ddigraph... import X` in the docs
resolves, which covers those blocks.

## Mutation testing

Scoped, not global, and not a CI gate:

```bash
make mutation          # a few minutes
make mutation-results  # list the survivors
```

`[tool.mutmut]` in `pyproject.toml` restricts it to the RDF vocabulary and
the graph tier, where the tests are the only thing standing between a
subtle mapping error and silently wrong output. The parsers are excluded
deliberately: they run to thousands of lines, and they are already pinned
by byte-equality snapshots and a blocking 100 % XSD coverage gate.

Read the survivors with judgement rather than chasing the number. Two
categories are not worth killing:

- Mutations of docstrings, log messages and error text.
- Mutations inside functions whose result is computed once at import into
  a module-level constant, such as `_LIFECYCLE_TERMS`. The constant is
  already built by the time a test runs, so the mutant is unreachable.

What is worth acting on is a mutation that changes behaviour and no test
notices. That is how `to_lower_camel("_")` was found to raise `ValueError`:
the emptiness guard sat after the unpack that raises.

## Where things live

- `src/ddigraph/` -- the Python package. The public CRUD entry
  points (`load`, `aload`, `detect`, `bootstrap`, `LoadResult`) live
  in `ddigraph.api`; the frontends that read DDI files sit under `ddigraph.ir/`.
- `src/ddigraph/graph/view.py` -- `iter_graph`, the backend-neutral
  seam. All three DDI flavors project to the same `GraphChunk`, and
  every exporter, previewer and validator consumes that rather than a
  parser. Reach for it before writing anything flavor-specific.
- `src/ddigraph/rdf/` -- the vocabulary, writer, reader and SHACL
  emitter. `vocabulary.py` holds plain strings and must never import
  `rdflib`; `tests/test_extras_lazy_imports.py` fails the build if any
  module here top-level-imports an optional extra.
  `docs/{en,fr}/ns/vocabulary.ttl` is *generated* from these tables --
  re-run `python scripts/generate_vocabulary.py` after touching them.
- `src/ddigraph/exporter.py` and `previewer.py` -- the file-writing
  verbs (`export`, `preview`). Neither opens a database. The module is
  `previewer`, not `preview`, so the re-exported `ddigraph.preview`
  function does not shadow it.
- `src/ddigraph/schema/_generated/` -- *generated* node and
  relationship metadata. Do not edit by hand; re-run
  `python scripts/generate_schema_definitions.py` after a schema
  change. The mapping spec in `src/ddigraph/mm/overlay/` (one TOML
  file per flavor) is the human-edited source; `make schemas`
  regenerates `_generated/` from it.
- `schemas/` -- bundled DDI XSDs (Codebook 2.6, DDI-L 3.x, DDI-CDI 1.0).
  The structural-coverage audit blocks PRs if any concrete
  identifiable element drops below 100% relationship coverage.
- `tests/` -- pytest tree. New tests follow the existing pattern;
  the `tests/test_public_api.py` guard enforces the public/private
  naming convention.
- `docs/en/` and `docs/fr/` -- the docs site in two languages, built
  with Zensical. `zensical.toml` builds the English site and
  `zensical.fr.toml` the French one; change them together
  (`tests/test_docs_config.py`). `overrides/` holds the theme
  templates and the stylesheet both builds share.

## Pull requests

1. Branch from `main`.
2. Run the gates above and `pre-commit run --all-files` if you have
   pre-commit installed.
3. Open the PR; explain *why* the change is needed in the
   description, not just *what* it does.
4. CI runs the same gates, and the publish workflow's dry-run builds the
   packages and checks them with twine, pyroma and check-manifest. Every
   gate is blocking. To save Actions minutes, a pull request tests Python 3.12
   and 3.15 on Linux, and a draft runs nothing until it is marked ready.
   A push to `main` adds 3.13, 3.14 and Windows. To run that full matrix
   on your branch first, use "Run workflow" on the CI workflow. Do it for
   a change to paths, line endings or subprocesses.

## Releasing

Releases are fully automatic. There is one manual act: bumping the
version in `pyproject.toml`, `rust/Cargo.toml` and
`rust/fallback/pyproject.toml` (and the `ddigraph-core==` pin), and
dating the matching `CHANGELOG.md` heading. Merging that to `main` does
the rest in a single workflow run:

1. `detect-release` compares the version to the existing tags.
2. The `core-*` jobs build ddigraph-core: a PGO profile, ten wheels,
   its sdist, and the stand-in wheel. They run only for a release.
3. `publish` uploads ddigraph and ddigraph-core to PyPI via OIDC
   Trusted Publishing, pushes the `vX.Y.Z` tag, and creates the GitHub
   Release with the notes taken from that version's CHANGELOG section.
   Each of the two PyPI projects needs a trusted publisher naming this
   repository, `publish.yml` and the environment `pypi`.
4. `docs` builds the site with `scripts/build_docs.sh` and pushes it to
   the `gh-pages` branch with ghp-import.

Two things about that sequence are easy to get wrong, so they are
worth stating:

- **The docs job depends on `publish`, not on the `release` event.**
  GitHub does not fire workflow events for anything created with the
  default `GITHUB_TOKEN` -- a recursion guard -- so the Release the
  workflow creates would never trigger a `release`-gated job. Keying
  the deploy off the job instead keeps it in the same run. A Release
  published by hand through the web UI still deploys the docs, because
  that one *does* fire the event.
- **Every step is idempotent.** PyPI accepts a version exactly once,
  so the upload passes `skip-existing`, and the release step edits an
  existing Release rather than failing to create it. Re-running the
  workflow is safe.

Nothing publishes without a version bump: a push to `main` that leaves
the version alone skips `publish`, and therefore skips `docs` too. Only
`pbisson44/ddigraph` releases, since PyPI's Trusted Publisher names it.
In any other copy of the repository, a push to `main` builds no release.

## Security

Please report security issues per `SECURITY.md` (do not file a
public issue).
