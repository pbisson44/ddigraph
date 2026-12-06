.PHONY: lint format typecheck test check quality lint-md fix-md check-readability update-schemas check-schemas schemas check-schema-definitions check-metamodel answer-keys vocabulary check-vocabulary mutation mutation-results docs docs-serve demo-load demo-audit clean

# Every target runs through uv, in the environment uv.lock describes.
# Code quality
lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run mypy .
	uv run mypy . --platform win32
	uv run mypy . --platform darwin

test:
	uv run pytest

# The gates CI runs, in its order (see scripts/ci_local.sh). Without --fast
# it also lints the Markdown and builds the docs.
check:
	bash scripts/ci_local.sh --fast

# The quality metrics as a Markdown table: tests, coverage, complexity,
# mutation scores and XSD coverage (docs/en/project/quality.md).
quality:
	uv run python scripts/quality_report.py

# Markdown lint (pymarkdownlnt, .pymarkdown.json) over every tracked .md file
lint-md:
	uv run pymarkdown --config .pymarkdown.json scan $$(git ls-files '*.md')

fix-md:
	uv run pymarkdown --config .pymarkdown.json fix $$(git ls-files '*.md')

# Flesch-Kincaid grade of each English docs page. CI fails a page above
# grade 10: --threshold 10 --fail-on-error.
check-readability:
	uv run python scripts/check_readability.py docs/en --threshold 10 --fail-on-error

# Schema management
update-schemas:
	uv run python scripts/update_schemas.py

check-schemas:
	uv run python scripts/update_schemas.py --check

# Everything generated from the bundled XSDs: the metamodel
# (src/ddigraph/mm/model/*.yaml), the tables and the spec
# (src/ddigraph/schema/_generated/), the Rust engine's tables
# (rust/crates/ddigraph-core/src/tables.rs) and the metamodel reference page.
schemas:
	uv run python scripts/build_metamodel.py
	uv run python scripts/generate_schema_definitions.py
	uv run python scripts/generate_rust_tables.py
	uv run python scripts/generate_metamodel_docs.py

# The curriculum's answer-key pages, built from its modules.
answer-keys:
	uv run python scripts/generate_answer_keys.py

check-schema-definitions:
	uv run python scripts/build_metamodel.py --check
	uv run python scripts/generate_schema_definitions.py --check
	uv run python scripts/generate_rust_tables.py --check
	uv run python scripts/generate_metamodel_docs.py --check
	uv run python scripts/xsd_coverage.py --structural --structural-threshold 100

# Cross-check the metamodel with LinkML 1.12.1 (linkml-lint, gen-yaml, gen-shacl,
# gen-owl) through uvx. Needs uv and the network, so it is not a CI gate.
check-metamodel:
	uv run python scripts/check_metamodel.py

# The served RDF vocabulary (docs/{en,fr}/ns/vocabulary.ttl), generated
# from the same schema tables so it cannot describe terms we do not emit.
vocabulary:
	uv run python scripts/generate_vocabulary.py

check-vocabulary:
	uv run python scripts/generate_vocabulary.py --check

# Mutation testing, scoped by [tool.mutmut] in pyproject.toml. Not a CI gate:
# run it here, or start the "Mutation testing" workflow by hand. mutmut
# needs Linux, macOS or WSL.
mutation:
	uv run mutmut run --max-children 4

mutation-results:
	uv run mutmut results

# Documentation
docs:
	uv run bash scripts/build_docs.sh

# English only: the French site builds with zensical.fr.toml.
docs-serve:
	uv run zensical serve -f zensical.toml

# Demo (the data files are in Git LFS: run git lfs pull first)
demo-load:
	cd demo && uv run python load_ddi.py

demo-audit:
	cd demo && uv run python audit_graph.py

# Cleanup
clean:
	rm -rf dist/ build/ site/ mutants/ *.egg-info/ .pytest_cache/ .mypy_cache/ .ruff_cache/ .hypothesis/ .coverage coverage.xml rust/target/ rust/dist/
	find . -type d -name __pycache__ -not -path "./.venv/*" -exec rm -rf {} + 2>/dev/null || true
