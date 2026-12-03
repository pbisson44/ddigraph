# Contributing to ddigraph

Thank you for your interest in contributing to ddigraph. This guide covers everything you need
to get started, from setting up a development environment to submitting pull requests.

## Development Setup

### Prerequisites

- Python 3.12 to 3.15
- Git, with [Git LFS](https://git-lfs.com/) for the demo's data files
- [uv](https://docs.astral.sh/uv/)
- Docker, for the live tests (optional)

### Clone and Install

```bash
git clone https://github.com/pbisson44/ddigraph.git
cd ddigraph
uv sync --locked --extra dev --extra docs
```

uv takes ddigraph-core, the Rust engine's package, from this checkout (its
pure-Python stand-in in `rust/fallback/`). With pip, name it too:
`pip install ./rust/fallback -e ".[dev,docs]"`.

This installs ddigraph in editable mode with two extras, which `pyproject.toml` lists:

- **dev**: the tools (pytest, pytest-bdd, hypothesis, mypy, ruff, mutmut, pymarkdownlnt and
  the packaging checks) and every backend's library, so their tests run instead of skipping
- **docs**: Zensical and its Markdown extensions, and textstat for the readability gate

### Verify Installation

```bash
# Check that the CLI works
ddigraph --help

# Check that the package imports correctly
python -c "import ddigraph; print(ddigraph.__version__)"
```

---

## Running Tests

The test suite uses [pytest](https://docs.pytest.org/) with async support via
[pytest-asyncio](https://github.com/pytest-dev/pytest-asyncio):

```bash
# Run the full test suite
pytest

# Run with verbose output
pytest -v

# Run a specific test file
pytest tests/test_config.py

# Run tests matching a pattern
pytest -k "test_fragment"
```

Tests are configured with `asyncio_mode = "auto"` in `pyproject.toml`, so async test functions
are detected automatically without needing the `@pytest.mark.asyncio` decorator.

### Live tests

Some tests run only against a live server. They skip until you name one.
They also **empty the server**, so name a throwaway server only. Never
name one that holds data you need, such as your Aura instance. Start
local servers with Docker:

```bash
docker run -d --name neo4j-test \
    -p 7474:7474 -p 7687:7687 \
    -e NEO4J_AUTH=neo4j/password \
    neo4j:5
docker run -d --name ddigraph-postgres -p 5432:5432 \
    -e POSTGRES_PASSWORD=postgres postgres:18
docker run -d --name ddigraph-gremlin -p 8182:8182 tinkerpop/gremlin-server:3.8.2
```

Then name them, and run the tests:

=== "Bash"

    ```bash
    export DOCS_NEO4J_URI=bolt://localhost:7687
    export DOCS_POSTGRES_URI=postgresql://postgres:postgres@localhost:5432/postgres
    export GREMLIN_URL=ws://localhost:8182/gremlin
    pytest
    ```

=== "PowerShell"

    ```powershell
    $env:DOCS_NEO4J_URI = "bolt://localhost:7687"
    $env:DOCS_POSTGRES_URI = "postgresql://postgres:postgres@localhost:5432/postgres"
    $env:GREMLIN_URL = "ws://localhost:8182/gremlin"
    pytest
    ```

The Neo4j tests log in as `neo4j` with the password `password`.
`DOCS_NEO4J_AUTH=user/password` changes that.

The tests ignore your own settings. A `.env` file in the checkout, and
`DDIGRAPH_*` or `NEO4J_*` variables in your shell, do not change them.

`DDIGRAPH_TEST_DUCKPGQ` can name a local `duckpgq.duckdb_extension` file
for the SQL/PGQ tests, which skip when duckpgq does not load. `bash
scripts/live_smoke.sh` runs the live load checks of CI's docs-cypher job.

A plain `pytest` also leaves out three kinds of tests. `pytest -m slow`
runs the long property-based runs, and `pytest -m bench` runs the
benchmarks. `pytest tests/test_docs_examples.py -m curriculum` runs the
training curriculum's examples, which take a few minutes; CI's
docs-cypher job runs them, with the servers some of them need.

---

## Linting and Formatting

ddigraph uses [ruff](https://docs.astral.sh/ruff/) for both linting and formatting:

```bash
# Check for lint errors, docstrings included
ruff check .

# Auto-fix lint errors where possible
ruff check . --fix

# Format code
ruff format .

# Check formatting without modifying files
ruff format . --check
```

### Ruff Configuration

The project is configured in `pyproject.toml`:

- **Line length**: 100 characters
- **Target version**: Python 3.12
- **Quote style**: double quotes
- **Indent style**: spaces
- **Line ending**: LF
- **Lint rules**: E, F, I, B, UP, RUF, D (docstrings), N (names), C90 (complexity at most 15)
  and BLE (no blind `except Exception`)
- **Docstring convention**: Google (via Ruff pydocstyle rules)

The Markdown files are linted in Python too, with
[pymarkdownlnt](https://github.com/jackdewinter/pymarkdown) and the rules in
`.pymarkdown.json`:

```bash
pymarkdown --config .pymarkdown.json scan $(git ls-files '*.md')   # or: make lint-md
```

---

## Type Checking

ddigraph uses strict [mypy](https://mypy-lang.org/) type checking, for each platform it
supports:

```bash
mypy .
mypy . --platform win32
mypy . --platform darwin
```

The mypy configuration in `pyproject.toml` enables:

- `strict = true` -- all optional strictness flags
- `warn_unreachable = true` -- flag dead code
- `plugins = ["pydantic.mypy"]` -- pydantic model validation
- `namespace_packages = true` -- support for the `src/` layout

All new code must pass strict mypy. Use `TYPE_CHECKING` imports and `from __future__ import
annotations` for forward references.

---

## Documentation

The documentation site is built with [Zensical](https://zensical.org/), in English and
French. Each language is its own build:

- `zensical.toml` builds `docs/en` into `site/`.
- `zensical.fr.toml` builds `docs/fr` into `site/fr`.

The two files differ only in their French strings and paths, so change them together.
`tests/test_docs_config.py` checks that they match, and that both languages have the same
pages.

### Local Preview

```bash
zensical serve -f zensical.toml
```

This starts a local server at `http://localhost:8000/ddigraph/` with live reload, for the
English pages. Use `-f zensical.fr.toml` for the French ones.

To build both languages as CI does, run `bash scripts/build_docs.sh`. It builds in strict
mode, so a broken link fails the build.

### Documentation Structure

```text
docs/
  en/                     # English documentation
    index.md
    getting-started/
    user-guide/
    backends/
    reference/
    advanced/
    project/
  fr/                     # French documentation
    ...
```

### Writing Guidelines

- Use [admonition blocks](https://zensical.org/docs/authoring/admonitions/)
  (`!!! tip`, `!!! warning`, etc.) for callouts
- Use [content tabs](https://zensical.org/docs/authoring/content-tabs/)
  (`=== "Tab Name"`) for multi-option examples
- Use [Mermaid diagrams](https://zensical.org/docs/authoring/diagrams/) for
  architecture and flow illustrations
- Keep code examples copy-pasteable and tested
- Cross-link related pages using relative markdown links

---

## Releases

A release happens when a version bump reaches `main` in `pbisson44/ddigraph`.
`publish.yml` then tags it, publishes ddigraph and ddigraph-core to PyPI with Trusted
Publishing, and writes the GitHub release notes from `CHANGELOG.md`. The
[Quality assurance](quality.md) page has the checklist for a release.

CI checks every pull request's source distribution: `python -m build --sdist`, then
`python scripts/check_sdist.py dist/`, which fails if a file a build needs is missing.

---

## Pull Request Process

### Before You Start

1. Check the [issue tracker](https://github.com/pbisson44/ddigraph/issues) for existing issues
   or discussions related to your change.
2. For large changes or new features, open an issue first to discuss the approach.

### Creating a Pull Request

1. **Fork and branch**: Create a feature branch from `main`:

    ```bash
    git checkout -b feature/my-improvement
    ```

2. **Make your changes**: Write code, tests, and documentation.

3. **Run the checks CI runs**, in CI's order (`--fast` skips the Markdown lint and the
   docs build):

    ```bash
    bash scripts/ci_local.sh --fast   # or: make check
    ```

4. **Commit with clear messages**: Use descriptive commit messages that explain the *why*, not
   just the *what*.

5. **Push and open a PR**: Push your branch and open a pull request against `main`. Say
   what the change does and why, how you tested it, and what it breaks or needs migrating.

### Review Checklist

All pull requests should satisfy:

- [ ] `bash scripts/ci_local.sh` passes
- [ ] New features include tests: unit tests, and a Gherkin scenario for a user-facing
      behaviour
- [ ] Documentation is updated in English and French if behavior changes
- [ ] `CHANGELOG.md` has an entry for a user-facing change
- [ ] No secrets or credentials in committed files

---

## Code Conventions

### Style

- **Formatter**: ruff with double quotes, 100-character line length, space indentation
- **Imports**: sorted by ruff (isort-compatible), with `ddigraph` as a known first-party package
- **Type annotations**: required on all public functions and methods (strict mypy)
- **Docstrings**: use Google-style docstrings for public APIs

### Sync First

The loads, the lenses and the bootstrap are synchronous, and take a sync
`neo4j.Driver`. The async entry points, `ddigraph.aload()` and
`ddigraph.abootstrap()`, run the sync code in a worker thread. Follow the same
pattern for new code:

```python
import asyncio

from neo4j import Driver


def count_nodes(driver: Driver) -> int:
    records, _, _ = driver.execute_query("MATCH (n:DDINode) RETURN count(n) AS nodes")
    return int(records[0]["nodes"])


async def acount_nodes(driver: Driver) -> int:
    return await asyncio.to_thread(count_nodes, driver)
```

### Error Handling

- Raise `ValueError` for invalid user input (file paths, dataset IDs, configuration)
- Raise `ValueError` for a stream the mapping spec refuses, before anything of its chunk is
  written
- Use structured logging (`get_logger(__name__)`) for operational messages
- Never swallow exceptions silently

---

## The Rust Engine

ddigraph depends on `ddigraph-core`, its Rust engine, at its own version. In this
repository, `[tool.uv.sources]` points it at the pure-Python stand-in in `rust/fallback/`,
so `uv sync` needs no Rust, every file is read with lxml, and the tests that need the
compiled engine skip. To run them, build the engine over the stand-in, then run with
`--no-sync`, since `uv run` would put the stand-in back:

```bash
uv pip install --reinstall-package ddigraph-core ./rust
uv run --no-sync pytest
```

`rust/README.md` covers the engine's own checks (cargo fmt, clippy, test) and the
WebAssembly sandbox. See also the [Rust engine](../advanced/rust-engine.md) page.

---

## The Metamodel

The metamodel says what the official DDI models hold: one YAML file per flavor in
`src/ddigraph/mm/model/`. `scripts/build_metamodel.py` builds it from the bundled XSDs and,
for DDI-CDI, the OWL ontology. No other code reads the XSDs: the code generator and
`scripts/xsd_coverage.py` read the model.

The files are a subset of [LinkML](https://linkml.io/) 1.x: classes with `is_a`,
`abstract` and `attributes`, and enums. `src/ddigraph/mm/model.py` describes the subset and
the facts ddigraph adds as annotations. The build writes the files; do not edit them by hand.

After a change to the bundled XSDs (`python scripts/update_schemas.py`), rebuild the model,
then the tables:

```bash
make schemas
# or, in this order:
python scripts/build_metamodel.py
python scripts/generate_schema_definitions.py
python scripts/generate_rust_tables.py
python scripts/generate_metamodel_docs.py
```

`python scripts/build_metamodel.py --check` fails when a model file is out of date. The
generator's `--check` fails when the tables come from other model files, as the tables
hold the model's hash. The `lifecycle4` and `cdi11` models (DDI-Lifecycle 4.0 and
DDI-CDI 1.1) are experimental. `generate_rust_tables.py` writes the Rust engine's tables,
and `generate_metamodel_docs.py` writes the table of the
[metamodel page](../reference/metamodel.md). Each script's `--check` runs in CI and in
pre-commit.

`make check-metamodel` (`python scripts/check_metamodel.py`) asks LinkML whether the files
are valid LinkML. It runs `linkml-lint`, `gen-yaml`, `gen-shacl` and `gen-owl` on each
file, through `uvx` and LinkML 1.12.1, and fails if any of them reports an error.
It needs [uv](https://docs.astral.sh/uv/) and the network, and takes a few minutes, so CI
does not run it. Run it after you change `scripts/build_metamodel.py` or
`src/ddigraph/mm/model.py`, after you rebuild the model from new XSDs, and before a
release.

## Adding New DDI Entity Types

The mapping spec is the one place the graph model is written down. To add support for a
new DDI element type:

1. **Add the label** to the spec, in the TOML file of its flavor in
   `src/ddigraph/mm/overlay/` (`codebook.toml`, `lifecycle.toml` or `cdi.toml`).
   `system.toml` explains the format:

    ```toml
    [flavors.codebook.labels.MyNewEntity]
    role = "my_new_entity"      # its role under its parent, for an element without an ID
    indexes = ["name"]
    properties.description = "text"
    ```

2. **Add its relationships**: If the new label connects to existing types, add a
   `[[relationships]]` entry with its `types`, `start` and `end`, and `ordered = true` when
   the order of the references matters.

3. **Regenerate**: Run `make schemas` to regenerate
   `src/ddigraph/schema/_generated/model.py` and the Rust engine's tables, and
   `make vocabulary` for the RDF
   vocabulary. Never edit `_generated/` by hand. `tests/test_metamodel.py` checks that the
   new label is a class of the [metamodel](#the-metamodel) and that its relationships fit it.

4. **Teach the frontend**: The DDI-L frontend reads any element whose tag has a label in the
   spec; a new `*Reference` element needs an entry in `REFERENCE_TYPES` in
   `src/ddigraph/ir/lifecycle.py`. The Codebook frontend maps tags to labels in `_LABELS`
   in `src/ddigraph/ir/codebook.py`.

5. **Write tests**: Cover the parse and a lens round trip. Regenerate the IR snapshots with
   `REGEN=1 python -m pytest tests/test_conform.py -k snapshot`, and check that
   `python scripts/xsd_coverage.py --structural --structural-threshold 100` still passes.

6. **Update documentation**: Document the new entity in the relationship model and
   reference pages, in English and French.

---

## Adding New Graph Backends

The shipped backends (`write_gremlin`, `to_networkx` and `to_dataframes`) are plain
functions in `src/ddigraph/backends/`. Each one reads the graph IR from
`graph_chunks()`. That stream works for every DDI flavor and for RDF input. Follow
the same pattern for a new backend:

```python
"""Write the graph to MyBackend."""

from __future__ import annotations

from typing import Any

from ddigraph import urn
from ddigraph.backends import GraphSource, graph_chunks


def write_mybackend(client: Any, source: GraphSource, *, chunk_size: int = 200) -> int:
    """Upsert a DDI or RDF source into MyBackend.

    Args:
        client: A connected MyBackend client.
        source: A DDI XML path, an RDF path, or an iterable of chunks.
        chunk_size: Records per streamed chunk.

    Returns:
        The number of nodes written.

    Raises:
        ImportError: If ``mybackend`` is not installed.
    """
    try:
        import mybackend  # noqa: F401  (the optional extra)
    except ImportError as exc:
        raise ImportError('MyBackend needs: pip install "ddigraph[mybackend]"') from exc

    nodes = 0
    for chunk in graph_chunks(source, chunk_size=chunk_size):
        for node in chunk.nodes:
            identity = urn.text(node.identity)
            client.upsert_node(node.label, node.key, {"identity": identity, **node.properties})
            nodes += 1
        # An edge comes after both of its ends, so it can be written at once.
        for rel in chunk.relationships:
            client.upsert_edge(rel.type, rel.start, rel.end, rel.properties)
    return nodes
```

A node is a `Node`, from `ddigraph.ir.model`, with `key`, `label`, `identity` and
`properties`. A relationship is a `Relationship` with `type`, `start`, `end`, `ordinal`,
`resolution` and `properties`, where `start` and `end` are node keys. Read them as
attributes, not keys.

A lens is the fuller hook: a class that can also purge a dataset and read the graph
back. [Custom Adapters](../user-guide/adapter.md) shows how to write one.

### Implementation Guidelines

1. **Batch operations**: Write each chunk in one batch.
2. **Idempotent writes**: Merge each node on its `key`, and each edge on its ends, type and
   `ordinal`, so a reload or a retry changes nothing.
3. **Stubs**: A node with `unresolved` set is a stub. Never let it overwrite a stored node.
4. **Ship it as a module**: Put the converter in `src/ddigraph/backends/`, import its
   dependency lazily, and add the dependency as an extra (see
   `tests/test_extras_lazy_imports.py`).
5. **Add a documentation page**: Create `docs/en/backends/mybackend.md` and its French twin,
   with a `<!-- runnable -->` example so the docs tests run it.

See [Custom Adapters](../user-guide/adapter.md) for lens examples, and the shipped
modules in `src/ddigraph/backends/` and `src/ddigraph/lens/` for working code.

---

## Issue Reporting Guidelines

When opening a new issue, please include:

- **ddigraph version**: output of `ddigraph version` or `python -c "import ddigraph; print(ddigraph.__version__)"`
- **Python version**: output of `python --version`
- **Operating system**: e.g., Ubuntu 22.04, macOS 14, Windows 11
- **Neo4j version** (if applicable): e.g., Neo4j 5.x Community/Enterprise
- **Steps to reproduce**: minimal commands or code to trigger the issue
- **Expected vs. actual behavior**: what you expected and what happened instead
- **Full error traceback**: the complete stack trace, not just the final line
- **DDI file details** (if applicable): format (Codebook/Lifecycle/CDI), approximate size, and
  whether you can share the file or a reduced sample

!!! tip "Minimal reproducible example"
    If your issue involves a specific DDI file, try to reduce it to the smallest XML snippet that
    still triggers the problem. This significantly speeds up debugging.

---

## License

ddigraph is released under the [MIT License](https://github.com/pbisson44/ddigraph/blob/main/LICENSE).
By contributing, you agree that your contributions will be licensed under the same terms.

---

See the [FAQ](faq.md) for common questions and the [Changelog](changelog.md) for release history.
