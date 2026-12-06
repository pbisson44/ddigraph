# ddigraph-core

The Rust engine of [ddigraph](https://github.com/pbisson44/ddigraph). It
reads a DDI XML file into the same graph IR as ddigraph's own lxml engine: the
same chunks, in the same order, with the same parse report. ddigraph depends
on it at its own version and, by default (`engine="auto"`), reads a file with
it where it is installed and the file fits the memory limit.

## Install

`pip install ddigraph` installs it. pip takes a wheel where one fits: Linux
(x86_64, aarch64), macOS (x86_64, arm64) or Windows (x64), an abi3 wheel for
Python 3.12 to 3.14, and an abi3t wheel (PEP 803) for Python 3.15 and later,
with or without the GIL. Elsewhere it takes a pure-Python stand-in of the same
name and version (`fallback/`), whose import raises `ModuleNotFoundError`, and
ddigraph reads every file with lxml. So installing ddigraph never compiles
Rust.

The engine runs without the GIL, but ddigraph itself cannot be installed on a
free-threaded Python yet (orjson does not build there), and lxml 6.1 turns the
GIL back on when it is imported.

To build it from a ddigraph checkout, which needs a Rust toolchain:

```bash
pip install --force-reinstall ./rust
```

In a checkout, `uv sync` installs the stand-in (`[tool.uv.sources]`); build the
engine over it with `uv pip install --reinstall-package ddigraph-core ./rust`
and run with `uv run --no-sync`.

## Use

```bash
ddigraph load survey.xml --engine rust
DDIGRAPH_ENGINE=lxml ddigraph export survey.xml -o survey.ttl
```

```python
from ddigraph import ir

chunks = ir.parse("survey.xml", engine="rust")
```

It reads every flavor ddigraph reads: DDI Codebook 2.x (`codebook`), DDI-CDI
1.0 (`cdi`), the experimental DDI-CDI 1.1 (`cdi11`), DDI-Lifecycle 3.1 to 3.3
FragmentInstance files (`lifecycle`) and the experimental DDI-Lifecycle 4.0
(`lifecycle4`). `ddigraph_core.UnsupportedFlavorError`, a `ValueError`, means
a flavor name it does not know; `ddigraph.ir.parse` refuses such a name first.

It differs from the lxml engine in three main ways, and in the rare cases
below:

- It reads well-formed XML only. Where lxml would recover from a syntax error,
  it raises a `ValueError`. So it also refuses what lxml reads past unless
  it parses strictly: a colon in the target of a processing instruction or in
  an entity's name, a namespace name that is no URI, and an entity whose text
  is not well-formed where it is used (a character reference to no
  character, a stray `&`, or `]]>` in element content).
- It holds the whole parse in memory: it accepts `memory_limit`
  (`DDIGRAPH_MEMORY_LIMIT_MB`) and does not apply it.
- It decodes UTF-8, UTF-16, US-ASCII, ISO-8859-1 to ISO-8859-16, windows-874,
  windows-1250 to windows-1254, windows-1256, windows-1257, KOI8-R and IBM866
  only, by the names libxml2 knows them by (`latin2`, `IBM819`, ...). A file in
  another encoding, UTF-32 too, raises a `ValueError` (`Unsupported encoding`).

It keeps lxml's safety limits: no DTD fetch, no external entity, no entity
declaration with markup, the text, depth and name limits that `huge_tree`
lifts, entity bombs, and the 10 MB limit of libxml2's input buffer, for any
piece of markup, as lxml feeds it a file 32 KB at a time. Where a limit comes
soon after another error, it raises the one the lxml engine raises by default:
lxml searches the 32 KB it has read for a limit at the root of a DDI-L file and
at every 1,000th element event. With strict parsing (`recover=False`) lxml
skips the search at the root, so it may raise the other error first.

libxml2 checks its buffer at the end of each 32 KB read, once it has parsed the
whole read, so the engine reads that read's elements first: an error in one of
them comes before the buffer's limit. libxml2 logs some limits and reads on: a
name over 50,000 bytes in an attribute, an entity reference or a processing
instruction, a CDATA section over 10 MB, an entity's text or an attribute's
default over 10 MB, and entities nested too deep in an attribute value. The
engine raises the first of them where lxml does: at its next search, at the end
of the file, or in place of a later limit. An attribute value over 10 MB that
libxml2 keeps as it is, lxml refuses at its element's first event, and so does
the engine, with the line lxml gives.

Line numbers past 65,535 are lxml's too: the engine hands text over in parts at
the end of each 32 KB read, as libxml2 does. These rare cases differ:

- the line in the error for an empty top-level element (a `TopLevelReference`
  or a 4.0 item);
- the line of an item that holds a nested `Fragment` and no text before its
  first child, which lxml may take from a node after the `Fragment`;
- past line 65,535, the line in the error for an attribute value over 10 MB,
  where lxml takes it from a sibling the frontend's tree never holds: an empty
  top-level DDI-L element, an empty DDI-CDI object, a DDI-CDI container
  (`Wrapper`, `DDICDIModels`), or a DDI-L root that starts past that line;
- an attribute name over 50,000 bytes: libxml2 drops the attribute and mends
  the start tag, which may change what follows;
- a comment over 10 MB in element content: lxml may read its end as text, and
  name the limit of a text;
- a processing instruction of nearly 10 MB or more at the very start of the
  file: libxml2 may give it up just short of its buffer's limit, and lxml then
  reads the file as empty;
- a namespace declaration that the DTD types other than CDATA, with spaces in
  the text of an entity it refers to: libxml2 collapses them, the engine does
  not;
- a limit met in the text of an entity that element text refers to (an entity
  bomb, entities nested too deep, an entity that refers to itself): lxml gives
  a line in the entity's text, the engine the line of the reference;
- a well-formed file in which libxml2 logs 100 errors and reads on, such as an
  `xml:id` used twice: lxml stops with an `XMLLimitError`, the engine reads it.

`python -m ddigraph.conform run --corpus DIR --engine rust` compares what the
two engines give for each file. See
[The Rust engine](https://pbisson44.github.io/ddigraph/advanced/rust-engine/).

## Layout

- `crates/ddigraph-core`: the engine, a Rust library.
- `crates/ddigraph-core-py`: its Python module, `ddigraph_core` (PyO3). A
  default build gives an abi3 wheel for Python 3.12 and later.
  `maturin build --features abi3t`, with Python 3.15 or later, free-threaded
  or not, gives an abi3t wheel (PEP 803) for Python 3.15 and later.
- `crates/ddigraph-sandbox`: the engine as a WebAssembly guest
  (`wasm32-wasip1`), which `ddigraph.sandbox` runs. Build it with
  `cargo build --release --target wasm32-wasip1 -p ddigraph-sandbox`.
- `fuzz`: the cargo-fuzz targets, a workspace of their own (see Fuzzing).

Check it from this folder:

```bash
cargo fmt --all --check
cargo clippy --all-targets -- -D warnings
cargo test
```

## Fuzzing

`fuzz/` holds cargo-fuzz targets for the engine. It is a cargo workspace of
its own: the engine's workspace excludes it, and CI never builds it. It needs
the nightly toolchain and cargo-fuzz. Each target reads the fuzzer's bytes as
a DDI file, under each resolve mode, at one node per chunk, with the default
safety limits:

- `cdi`: as DDI-CDI 1.0 and 1.1 (`cdi`, `cdi11`);
- `lifecycle`: as DDI-Lifecycle 3 and 4.0 (`lifecycle`, `lifecycle4`);
- `every_flavor`: as each of the five flavors.

A result or an error is fine. A panic, a hang or a run out of memory is a
bug. Run a target for ten minutes, from this folder:

```bash
rustup toolchain install nightly
cargo install cargo-fuzz
mkdir -p fuzz/corpus/cdi fuzz/seeds
find ../tests/fixtures -name '*.xml' -exec cp {} fuzz/seeds/ \;
cargo +nightly fuzz run cdi fuzz/corpus/cdi fuzz/seeds -- -dict=fuzz/xml.dict -max_total_time=600 -timeout=10
```

The fuzzer saves an input that fails under `fuzz/artifacts/cdi/`. Replay it,
then shrink it to a smaller input that fails the same way:

```bash
cargo +nightly fuzz run cdi fuzz/artifacts/cdi/crash-...
cargo +nightly fuzz tmin cdi fuzz/artifacts/cdi/crash-...
```
