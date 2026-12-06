#!/usr/bin/env bash
# Build the ddigraph-core wheel with profile-guided optimisation (PGO).
#
#   scripts/build_core_pgo.sh OUT_DIR
#
# Made for Linux x86_64. It needs a Rust toolchain with llvm-tools
# (rustup component add llvm-tools), uv (it runs maturin 1.16.0 through uvx),
# and a Python that has ddigraph (PYTHON, default python3). CARGO_TARGET_DIR
# is honoured. It works in a temporary folder under TMPDIR, removed on exit.
#
# 1. It builds the wheel with RUSTFLAGS=-Cprofile-generate, so the engine
#    writes a profile of each run.
# 2. It reads a 100,000-element bench file of each flavor with that wheel
#    (python -m ddigraph.bench parse --engine rust), which writes the
#    profiles. A flavor the engine does not read prints {"unsupported": ...}
#    and adds nothing.
# 3. It merges the profiles with llvm-profdata into OUT_DIR/pgo.profdata.
# 4. It builds the wheel again with -Cprofile-use, into OUT_DIR.
#
# A build with --target gives its symbols other names than one without, so
# a profile from one does not fit the other. maturin-action builds with
# --target. To use OUT_DIR/pgo.profdata in such a build, set
# CARGO_BUILD_TARGET (such as x86_64-unknown-linux-gnu) when you run this
# script too: maturin then builds both of its wheels with --target.
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "usage: scripts/build_core_pgo.sh OUT_DIR" >&2
  exit 2
fi
mkdir -p "$1"
out=$(cd "$1" && pwd)
python="${PYTHON:-python3}"
# maturin runs from rust/, so a path such as .venv/bin/python is made absolute.
case "$python" in
  */*) python="$(cd "$(dirname "$python")" && pwd)/$(basename "$python")" ;;
esac
rust=$(cd "$(dirname "$0")/../rust" && pwd)

profdata=$(find "$(rustc --print sysroot)/lib/rustlib" -name llvm-profdata -type f -print -quit)
if [ -z "$profdata" ]; then
  echo "llvm-profdata not found: run rustup component add llvm-tools" >&2
  exit 1
fi

work=$(mktemp -d "${TMPDIR:-/tmp}/ddigraph-pgo.XXXXXX")
trap 'rm -rf "$work"' EXIT

build() {
  # build FLAGS DIR: build the wheel with RUSTFLAGS plus FLAGS, into DIR.
  (cd "$rust" && RUSTFLAGS="${RUSTFLAGS:-} $1" \
    uvx --from maturin==1.16.0 maturin build --release -i "$python" -o "$2")
}

echo "1. The instrumented wheel"
build "-Cprofile-generate=$work/profiles" "$work/instrumented"
"$python" -m zipfile -e "$work"/instrumented/ddigraph_core-*.whl "$work/site"

echo "2. The profiles"
for flavor in codebook lifecycle cdi; do
  file="$work/$flavor.xml"
  "$python" -c '
import sys
from pathlib import Path

from ddigraph.bench import generate

generate(sys.argv[1], 100_000, seed=0, path=Path(sys.argv[2]))
' "$flavor" "$file"
  echo "$flavor: $(PYTHONPATH="$work/site${PYTHONPATH:+:$PYTHONPATH}" \
    "$python" -m ddigraph.bench parse "$file" --flavor "$flavor" --engine rust)"
done

echo "3. $out/pgo.profdata"
"$profdata" merge -o "$out/pgo.profdata" "$work/profiles"

echo "4. The optimised wheel"
build "-Cprofile-use=$out/pgo.profdata" "$out"
