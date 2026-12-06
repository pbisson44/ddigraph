#!/usr/bin/env bash
# Run the CI gates locally, in the order .github/workflows/ci.yml runs them:
# the build job's static checks and tests, then the rust job's cargo checks.
# docs/en/project/quality.md lists every gate and threshold.
#
# Usage: scripts/ci_local.sh [--fast]
#
#   --fast  skip the Markdown lint, the curriculum's examples and the docs build.
#
# Run it from an environment that has the dev and docs extras, for example
# after "uv sync --locked --extra dev --extra docs", with ".venv/bin" on PATH
# or through "uv run scripts/ci_local.sh". Set PYTHON to use another
# interpreter. The cargo checks of rust/ run when cargo is on PATH, and are
# skipped with a note otherwise.
set -euo pipefail

fast=false
for arg in "$@"; do
  case "$arg" in
    --fast) fast=true ;;
    -h | --help)
      sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "ci_local.sh: unknown option: $arg (try --help)" >&2
      exit 2
      ;;
  esac
done

cd "$(dirname "$0")/.."
python="${PYTHON:-python}"

step() {
  echo
  echo "==> $*"
  "$@"
}

if command -v uv >/dev/null 2>&1; then
  step uv lock --check
fi
step "$python" scripts/update_schemas.py --check
step "$python" scripts/build_metamodel.py --check
step "$python" scripts/generate_metamodel_docs.py --check
step "$python" scripts/generate_answer_keys.py --check
step "$python" scripts/generate_schema_definitions.py --check
step "$python" scripts/generate_vocabulary.py --check
step "$python" scripts/generate_rust_tables.py --check
step "$python" scripts/xsd_coverage.py --structural --structural-threshold 100
step "$python" -m ruff check .
step "$python" -m ruff format --check .
if [[ "$fast" == false ]]; then
  # One argument per tracked Markdown file.
  # shellcheck disable=SC2046
  step "$python" -m pymarkdown --config .pymarkdown.json scan $(git ls-files '*.md')
fi
step "$python" -m mypy .
step "$python" -m mypy . --platform win32
step "$python" -m mypy . --platform darwin
step "$python" -m pytest --cov=ddigraph --cov-report=term-missing --cov-report=xml
if [[ "$fast" == false ]]; then
  # CI's docs-cypher job runs these, with the servers the live ones need.
  step "$python" -m pytest tests/test_docs_examples.py -m "curriculum and not live"
fi
step env NLTK_ALLOW_PROXIED_URLOPEN=1 \
  "$python" scripts/check_readability.py docs/en --threshold 10 --fail-on-error
sdist_dir="$(mktemp -d)"
trap 'rm -rf "$sdist_dir"' EXIT
step "$python" -m build --sdist --outdir "$sdist_dir"
step "$python" scripts/check_sdist.py "$sdist_dir"
if [[ "$fast" == false ]]; then
  step bash scripts/build_docs.sh
fi
if command -v cargo >/dev/null 2>&1; then
  step cargo fmt --manifest-path rust/Cargo.toml --all --check
  step cargo clippy --manifest-path rust/Cargo.toml --all-targets -- -D warnings
  step cargo test --manifest-path rust/Cargo.toml
  if rustup target list --installed 2>/dev/null | grep -qx wasm32-wasip1; then
    step cargo build --manifest-path rust/Cargo.toml --release --target wasm32-wasip1 \
      -p ddigraph-sandbox
  else
    echo "==> the wasm32-wasip1 target is not installed: skipped the sandbox's guest build"
  fi
else
  echo
  echo "==> cargo is not on PATH: skipped cargo fmt, clippy and test of rust/"
fi

echo
if [[ "$fast" == true ]]; then
  echo "All gates passed (--fast: the Markdown lint and the docs build were skipped)."
else
  echo "All gates passed."
fi
