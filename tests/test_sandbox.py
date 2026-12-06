"""The sandbox: the Rust engine as a WebAssembly guest under wasmtime (``ddigraph.sandbox``).

Inside the sandbox the engine must give what it gives outside: the same chunks
and report as ``ddigraph_core`` and the lxml engine for every DDI-CDI fixture,
and the same refusal of each hostile file of ``tests/test_xml_hardening.py``.
The guest must reach no file and no network, and a guest that loops or
allocates without end must be stopped by the fuel and memory limits.

Most tests need wasmtime (the ``sandbox`` extra) and the guest's ``.wasm``, and
skip without them. Build the guest from ``rust/``::

    rustup target add wasm32-wasip1
    cargo build --release --target wasm32-wasip1 -p ddigraph-sandbox

It lands in ``rust/target/wasm32-wasip1/release/ddigraph-sandbox.wasm``, which
the tests use unless ``DDIGRAPH_SANDBOX_WASM`` names another. The comparisons
with ``ddigraph_core`` also need ddigraph-core (``pip install ./rust``).
"""

from __future__ import annotations

import errno
import importlib
import importlib.util
import os
import subprocess
import sys
import threading
import time
import types
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import msgspec
import pytest

from ddigraph import ir, sandbox
from ddigraph.ir import Engine, _rust
from ddigraph.ir.model import GraphChunk, ParseReport
from ddigraph.utils.parsing import XMLLimitError

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
CDI_FIXTURES = [
    *sorted(FIXTURES.glob("*cdi*.xml")),
    *sorted((FIXTURES / "experimental" / "cdi11").glob("*.xml")),
]
GUEST = Path(
    os.environ.get(sandbox.WASM_VARIABLE)
    or ROOT / "rust" / "target" / "wasm32-wasip1" / "release" / "ddigraph-sandbox.wasm"
)
HAS_WASMTIME = importlib.util.find_spec("wasmtime") is not None
HAS_CORE = _rust.available()

needs_sandbox = pytest.mark.skipif(
    not (HAS_WASMTIME and GUEST.is_file()),
    reason="needs wasmtime (pip install 'ddigraph[sandbox]') and the guest: "
    "cargo build --release --target wasm32-wasip1 -p ddigraph-sandbox in rust/",
)
ENGINES = pytest.mark.parametrize(
    "engine",
    [
        "lxml",
        pytest.param("rust", marks=pytest.mark.skipif(not HAS_CORE, reason="needs ddigraph-core")),
    ],
)

#: Longer than the engine's 10 MB text-node limit.
_HUGE = 11 * 1024 * 1024

#: A DDI-CDI file whose one Description holds ``{payload}``, after ``{doctype}``.
_CDI = (
    '{doctype}<Wrapper xmlns="http://ddi-cdi/1.0"><Concept>'
    "<Identifier><StringValue>c1</StringValue></Identifier>"
    "<Description>{payload}</Description></Concept></Wrapper>"
)

_chunk = msgspec.msgpack.Decoder(GraphChunk)
_report = msgspec.msgpack.Decoder(ParseReport)

type _Result = tuple[list[GraphChunk], ParseReport] | Exception


def _flavor(path: Path) -> str:
    return "cdi11" if path.parent.name == "cdi11" else "cdi"


def _options(path: Path, **options: Any) -> dict[str, Any]:
    """The options of a parse of ``path``: ``options`` over the defaults."""
    return {
        "flavor": _flavor(path),
        "dataset_id": "study",
        "dataset_name": "Study",
        "chunk_size": 200,
        "resolve": "exact",
        "huge_tree": False,
        **options,
    }


def _sandboxed(path: Path, **options: Any) -> _Result:
    """Return what the sandbox gives for ``path``, decoded, or the error it raises."""
    try:
        encoded, report = sandbox.parse(path, **_options(path, **options), wasm=GUEST)
    except Exception as error:
        return error
    return [_chunk.decode(chunk) for chunk in encoded], _report.decode(report)


def _engine(path: Path, engine: Engine, **options: Any) -> _Result:
    """Return what ``ir.parse`` gives for ``path`` with ``engine``, or the error it raises."""
    report = ParseReport()
    try:
        chunks = list(ir.parse(path, report=report, engine=engine, **_options(path, **options)))
    except Exception as error:
        return error
    return chunks, report


def _assert_same(path: Path, engine: Engine, **options: Any) -> _Result:
    """Assert the sandbox gives for ``path`` what ``engine`` gives; return it.

    An error is of the same type, and, from the rust engine, has the same
    message, but for the file's name: the sandbox writes it with forward
    slashes, on Windows too. The lxml engine words a few of libxml2's limits
    its own way.
    """
    expected = _engine(path, engine, **options)
    found = _sandboxed(path, **options)
    if isinstance(expected, Exception):
        assert isinstance(found, Exception), f"{engine} raised {expected!r}, the sandbox did not"
        assert type(found) is type(expected)
        if engine == "rust":
            assert str(found) == str(expected).replace(str(path), path.as_posix())
        return found
    assert not isinstance(found, Exception), f"the sandbox raised {found!r}"
    assert found == expected
    return found


def _texts(result: _Result) -> str:
    """Every property of every node in ``result``, as text."""
    assert not isinstance(result, Exception), result
    return repr([node.properties for chunk in result[0] for node in chunk.nodes])


def _write(path: Path, payload: str, doctype: str = "") -> Path:
    path.write_text(_CDI.format(doctype=doctype, payload=payload), encoding="utf-8")
    return path


def _wat(tmp_path: Path, name: str, text: str) -> Path:
    """Compile the WebAssembly text ``text`` to ``tmp_path/name``: a guest for the tests."""
    wasmtime = importlib.import_module("wasmtime")

    path = tmp_path / name
    path.write_bytes(wasmtime.wat2wasm(text))
    return path


@pytest.fixture
def http_hits() -> Iterator[tuple[str, list[str]]]:
    """Serve an entity on localhost, recording every request."""
    hits: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            hits.append(self.path)
            body = b'<!ENTITY ext "FETCHED-OVER-HTTP">'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", hits
    finally:
        server.shutdown()
        server.server_close()


# ------------------------------------------------- without wasmtime or a guest


def test_the_module_imports_without_wasmtime_and_says_how_to_get_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "wasmtime", None)

    with pytest.raises(ImportError, match=r"pip install 'ddigraph\[sandbox\]'"):
        sandbox.parse(FIXTURES / "cdi_sample.xml", **_options(FIXTURES / "cdi_sample.xml"))


def test_without_a_guest_it_says_how_to_build_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "wasmtime", types.ModuleType("wasmtime"))
    monkeypatch.delenv(sandbox.WASM_VARIABLE, raising=False)
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(FileNotFoundError, match="--target wasm32-wasip1 -p ddigraph-sandbox"):
        sandbox.parse(sample, **_options(sample))
    with pytest.raises(FileNotFoundError, match=r"missing\.wasm does not exist"):
        sandbox.parse(sample, **_options(sample), wasm=tmp_path / "missing.wasm")
    monkeypatch.setenv(sandbox.WASM_VARIABLE, str(tmp_path / "named.wasm"))
    with pytest.raises(FileNotFoundError, match=r"named\.wasm does not exist"):
        sandbox.parse(sample, **_options(sample))


# ------------------------------------------------------------------ parity


@needs_sandbox
@ENGINES
@pytest.mark.parametrize("resolve", ["exact", "latest-declared", "fail"])
@pytest.mark.parametrize("chunk_size", [1, 200])
@pytest.mark.parametrize("path", CDI_FIXTURES, ids=lambda path: path.name)
def test_each_cdi_fixture_reads_as_the_engines_read_it(
    path: Path, chunk_size: int, resolve: str, engine: Engine
) -> None:
    _assert_same(path, engine, chunk_size=chunk_size, resolve=resolve)


@needs_sandbox
@pytest.mark.skipif(not HAS_CORE, reason="needs ddigraph-core")
def test_it_gives_the_bytes_ddigraph_core_gives() -> None:
    ddigraph_core = importlib.import_module("ddigraph_core")

    path = FIXTURES / "cdi_sample.xml"
    options = _options(path, chunk_size=1)

    expected = ddigraph_core.parse(str(path), memory_limit=2**28, **options)

    assert sandbox.parse(path, **options, wasm=GUEST) == expected


@needs_sandbox
def test_wasmtime_lets_go_of_the_output_streams_before_the_parse_returns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Once the store is gone, wasmtime frees each stream's writer on a thread of its own.

    That thread calls into Python, so it must be done before ``parse`` returns: the
    interpreter may exit then, and a call into it as it exits crashes the process.
    """
    outputs = importlib.import_module("wasmtime._wasi").CUSTOM_OUTPUTS
    deallocate = outputs.deallocate

    def late(index: int) -> None:
        if threading.current_thread() is not threading.main_thread():
            time.sleep(0.5)
        deallocate(index)

    monkeypatch.setattr(outputs, "deallocate", late)
    held = set(outputs.handles)
    path = FIXTURES / "cdi_sample.xml"

    sandbox.parse(path, **_options(path), wasm=GUEST)

    assert set(outputs.handles) <= held


@needs_sandbox
def test_wasmtime_lets_go_of_the_output_streams_of_a_guest_that_stops_early() -> None:
    """A guest that stops does not keep its store alive through the trap's traceback.

    Else wasmtime would hold each writer until the next garbage collection: the
    parse would wait for it in vain, and the process could crash as it exits.
    """
    outputs = importlib.import_module("wasmtime._wasi").CUSTOM_OUTPUTS
    held = set(outputs.handles)
    path = FIXTURES / "cdi_sample.xml"

    for _ in range(2):
        start = time.monotonic()
        with pytest.raises(XMLLimitError, match="it used all its fuel"):
            sandbox.parse(path, **_options(path), fuel=10**6, wasm=GUEST)
        assert time.monotonic() - start < 5

    assert set(outputs.handles) <= held


@needs_sandbox
@pytest.mark.skipif(not HAS_CORE, reason="needs ddigraph-core")
def test_the_chunk_size_is_read_as_ddigraph_core_reads_it() -> None:
    """Past 32 bits too, as ``ddigraph.conform`` asks: the guest's ``usize`` has 32."""
    ddigraph_core = importlib.import_module("ddigraph_core")
    path = FIXTURES / "cdi_sample.xml"
    whole = _options(path, chunk_size=sys.maxsize)

    expected = ddigraph_core.parse(str(path), memory_limit=2**28, **whole)
    with pytest.raises(OverflowError) as negative:
        ddigraph_core.parse(str(path), memory_limit=2**28, **_options(path, chunk_size=-1))

    assert len(expected[0]) == 1
    assert sandbox.parse(path, **whole, wasm=GUEST) == expected
    zero = _options(path, chunk_size=0)
    assert sandbox.parse(path, **zero, wasm=GUEST) == ddigraph_core.parse(
        str(path), memory_limit=2**28, **zero
    )
    with pytest.raises(OverflowError) as found:
        sandbox.parse(path, **_options(path, chunk_size=-1), wasm=GUEST)
    assert str(found.value) == str(negative.value)


def test_an_output_keeps_a_write_that_fills_it_and_refuses_the_next() -> None:
    output = sandbox._Output(4)

    assert output.write(b"abcd") == 4
    assert output.write(b"e") == -errno.EFBIG
    assert (bytes(output.data), output.overflowed) == (b"abcd", True)


@pytest.mark.parametrize("fuel", [-1, 2**64])
def test_a_fuel_wasmtime_cannot_count_is_refused(fuel: int) -> None:
    """Fuel is read modulo 2**64 by wasmtime: -1 would be no limit, and 2**64 would be 0."""
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(ValueError, match=rf"^fuel must be from 0 to 2\*\*64 - 1, not {fuel}$"):
        sandbox.parse(sample, **_options(sample), fuel=fuel)


@pytest.mark.parametrize("timeout", [0, -1.0, float("inf"), float("nan")])
def test_a_timeout_that_is_no_time_limit_is_refused(timeout: float) -> None:
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(ValueError, match=r"^timeout must be a number of seconds more than 0"):
        sandbox.parse(sample, **_options(sample), timeout=timeout)


@needs_sandbox
def test_the_guest_is_found_by_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(sandbox.WASM_VARIABLE, str(GUEST))
    path = FIXTURES / "cdi_sample.xml"

    chunks, _report = sandbox.parse(path, **_options(path))

    assert chunks


@needs_sandbox
@ENGINES
def test_a_refused_file_is_refused_alike(engine: Engine) -> None:
    found = _assert_same(FIXTURES / "ir_cdi_valid.xml", engine, resolve="fail")

    assert type(found) is ValueError


@needs_sandbox
@pytest.mark.skipif(not HAS_CORE, reason="needs ddigraph-core")
def test_a_syntax_error_is_the_engines_value_error(tmp_path: Path) -> None:
    found = _assert_same(_write(tmp_path / "broken.xml", "Labour & Force"), "rust")

    assert type(found) is ValueError
    assert str(found).startswith(f"{(tmp_path / 'broken.xml').as_posix()}:1:")


@needs_sandbox
def test_a_missing_file_is_a_file_not_found_error(tmp_path: Path) -> None:
    missing = tmp_path / "missing.xml"

    with pytest.raises(FileNotFoundError, match=r"missing\.xml"):
        sandbox.parse(missing, **_options(missing), wasm=GUEST)


@needs_sandbox
def test_what_the_engine_does_not_read_is_a_value_error() -> None:
    sample = FIXTURES / "cdi_sample.xml"

    unknown = r'^unknown flavor "rdf"; the rust engine reads codebook, lifecycle, lifecycle4, '
    with pytest.raises(ValueError, match=unknown + r"cdi and cdi11$"):
        sandbox.parse(sample, **_options(sample, flavor="rdf"), wasm=GUEST)
    with pytest.raises(ValueError, match=r'^Unknown resolve "newest"$'):
        sandbox.parse(sample, **_options(sample, resolve="newest"), wasm=GUEST)


# ----------------------------------------------------- the hostile files


@needs_sandbox
@ENGINES
def test_an_external_entity_does_not_read_a_local_file(tmp_path: Path, engine: Engine) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-CONTENT", encoding="utf-8")
    doctype = f'<!DOCTYPE Wrapper [<!ENTITY xxe SYSTEM "{secret.as_uri()}">]>'
    path = _write(tmp_path / "xxe.xml", "before &xxe; after", doctype)

    found = _assert_same(path, engine)

    # The Description is read, and would hold the file had the entity been.
    assert "before" in _texts(found)
    assert "TOP-SECRET" not in _texts(found)


@needs_sandbox
@ENGINES
def test_nothing_is_fetched_over_the_network(
    tmp_path: Path, engine: Engine, http_hits: tuple[str, list[str]]
) -> None:
    base, hits = http_hits
    doctype = (
        f'<!DOCTYPE Wrapper SYSTEM "{base}/external.dtd" ['
        f'<!ENTITY % remote SYSTEM "{base}/parameter"> %remote;'
        f'<!ENTITY net SYSTEM "{base}/general">]>'
    )
    path = _write(tmp_path / "net.xml", "before &net;&ext; after", doctype)

    found = _sandboxed(path)

    assert hits == []
    assert "before" in _texts(found)
    assert "FETCHED" not in _texts(found)
    _assert_same(path, engine)


@needs_sandbox
@ENGINES
def test_an_external_dtd_is_not_loaded(tmp_path: Path, engine: Engine) -> None:
    dtd = tmp_path / "external.dtd"
    dtd.write_text('<!ENTITY ext "FROM-THE-DTD">', encoding="utf-8")
    path = _write(
        tmp_path / "dtd.xml", "before &ext;", f'<!DOCTYPE Wrapper SYSTEM "{dtd.as_uri()}">'
    )

    found = _assert_same(path, engine)

    assert "before" in _texts(found)
    assert "FROM-THE-DTD" not in _texts(found)


@needs_sandbox
@ENGINES
def test_an_entity_bomb_is_refused(tmp_path: Path, engine: Engine) -> None:
    entities = "".join(
        f'<!ENTITY lol{i} "{(f"&lol{i - 1};" if i > 1 else "&lol;") * 10}">' for i in range(1, 10)
    )
    doctype = f'<!DOCTYPE Wrapper [<!ENTITY lol "lol">{entities}]>'

    found = _assert_same(_write(tmp_path / "bomb.xml", "&lol9;", doctype), engine)

    assert isinstance(found, XMLLimitError)
    assert "expand far beyond" in str(found)


@needs_sandbox
@ENGINES
def test_an_entity_with_markup_is_refused(tmp_path: Path, engine: Engine) -> None:
    doctype = '<!DOCTYPE Wrapper [<!ENTITY e "<x>INJECTED</x>">]>'

    found = _assert_same(_write(tmp_path / "markup.xml", "&e;", doctype), engine)

    assert type(found) is ValueError
    assert "the DTD declares the entity &e; with XML markup" in str(found)


@needs_sandbox
@ENGINES
@pytest.mark.parametrize("huge_tree", [False, True], ids=["limits", "huge_tree"])
def test_a_deep_tree_is_refused(tmp_path: Path, engine: Engine, huge_tree: bool) -> None:
    """256 levels are the limit, and 2048 with ``huge_tree``, which 2100 pass."""
    deep = "<x>" * 2100 + "</x>" * 2100

    found = _assert_same(_write(tmp_path / "deep.xml", deep), engine, huge_tree=huge_tree)

    assert isinstance(found, XMLLimitError)


@needs_sandbox
@ENGINES
def test_a_tree_huge_tree_allows_is_read(tmp_path: Path, engine: Engine) -> None:
    deep = "<x>" * 2000 + "</x>" * 2000

    _assert_same(_write(tmp_path / "deep.xml", deep), engine, huge_tree=True)


@pytest.fixture(scope="module")
def huge_file(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A DDI-CDI file with an 11 MB text node."""
    return _write(tmp_path_factory.mktemp("huge") / "huge.xml", "a" * _HUGE)


@needs_sandbox
@ENGINES
def test_a_huge_text_node_is_refused(huge_file: Path, engine: Engine) -> None:
    found = _assert_same(huge_file, engine)

    assert isinstance(found, XMLLimitError)
    assert "DDIGRAPH_XML_HUGE_TREE" in str(found)


@needs_sandbox
@ENGINES
def test_a_huge_text_node_is_read_with_huge_tree(huge_file: Path, engine: Engine) -> None:
    _assert_same(huge_file, engine, huge_tree=True)


# ------------------------------------------------------------ containment


@needs_sandbox
def test_the_guest_can_call_no_file_or_socket_function() -> None:
    """The guest imports only what reads stdin and writes stdout and stderr.

    And what reads the time: Rust 1.100's standard library imports
    ``clock_time_get``, which 1.97's did not. It opens no file or socket.
    """
    wasmtime = importlib.import_module("wasmtime")

    module = wasmtime.Module.from_file(wasmtime.Engine(), str(GUEST))
    imports = {(item.module, item.name) for item in module.imports}

    assert imports <= {
        ("wasi_snapshot_preview1", name)
        for name in (
            "fd_read",
            "fd_write",
            "proc_exit",
            "environ_get",
            "environ_sizes_get",
            "random_get",
            "clock_time_get",
        )
    }


def _response(message: str) -> str:
    """WebAssembly text data: a guest's response that is an error saying ``message``."""
    encoded = msgspec.msgpack.encode({"kind": "Error", "error": "Probe", "message": message})
    return "".join(f"\\{byte:02x}" for byte in encoded)


@needs_sandbox
def test_a_guest_gets_no_file_socket_variable_or_argument(tmp_path: Path) -> None:
    """A guest that looks for a directory or socket (fd 3), a variable or an argument finds none."""
    nothing, something = _response("nothing"), _response("something")
    probe = _wat(
        tmp_path,
        "probe.wasm",
        f"""
        (module
          (import "wasi_snapshot_preview1" "fd_fdstat_get"
            (func $fdstat (param i32 i32) (result i32)))
          (import "wasi_snapshot_preview1" "environ_sizes_get"
            (func $environ (param i32 i32) (result i32)))
          (import "wasi_snapshot_preview1" "args_sizes_get"
            (func $args (param i32 i32) (result i32)))
          (import "wasi_snapshot_preview1" "fd_write"
            (func $write (param i32 i32 i32 i32) (result i32)))
          (memory (export "memory") 1)
          (data (i32.const 1024) "{nothing}")
          (data (i32.const 2048) "{something}")
          (func (export "_start")
            (local $found i32)
            ;; 8 is EBADF: there is no fd 3.
            (local.set $found (i32.ne (call $fdstat (i32.const 3) (i32.const 128)) (i32.const 8)))
            (drop (call $environ (i32.const 64) (i32.const 68)))
            (local.set $found (i32.or (local.get $found) (i32.load (i32.const 64))))
            (drop (call $args (i32.const 64) (i32.const 68)))
            (local.set $found (i32.or (local.get $found) (i32.load (i32.const 64))))
            (i32.store (i32.const 0) (select (i32.const 2048) (i32.const 1024) (local.get $found)))
            (i32.store (i32.const 4)
              (select (i32.const {len(something) // 3}) (i32.const {len(nothing) // 3})
                (local.get $found)))
            (drop (call $write (i32.const 1) (i32.const 0) (i32.const 1) (i32.const 8)))))
        """,
    )
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(ValueError, match=r"^nothing$"):
        sandbox.parse(sample, **_options(sample), wasm=probe)


@needs_sandbox
def test_a_guest_that_loops_without_end_runs_out_of_fuel(tmp_path: Path) -> None:
    spin = _wat(
        tmp_path,
        "spin.wasm",
        '(module (memory (export "memory") 1) (func (export "_start") (loop $spin (br $spin))))',
    )
    sample = FIXTURES / "cdi_sample.xml"

    started = time.monotonic()
    with pytest.raises(XMLLimitError, match=rf"used all its fuel \({sandbox.FUEL_FLOOR:,}\)"):
        sandbox.parse(sample, **_options(sample), wasm=spin)
    # About 1.5 s here: wasmtime meters this loop at about 1.3 billion a second.
    assert time.monotonic() - started < 30
    with pytest.raises(XMLLimitError, match=r"used all its fuel \(1,000\)"):
        sandbox.parse(sample, **_options(sample), wasm=spin, fuel=1_000)


@needs_sandbox
@pytest.mark.parametrize(
    "instruction",
    [
        "(memory.copy (i32.const 0) (i32.const 33554432) (i32.const 33554432))",
        "(memory.fill (i32.const 0) (i32.const 0) (i32.const 67108864))",
    ],
    ids=["copy", "fill"],
)
def test_a_guest_that_copies_memory_without_end_runs_out_of_fuel(
    tmp_path: Path, instruction: str
) -> None:
    """It copies or fills 32 or 64 MiB at a time, as the engine's memcpy and memset do.

    wasmtime 46 charges a unit of fuel for each byte. Before, it charged no
    more than for one byte, and ran this guest for days, so the parse runs in
    a child process that the bound stops.
    """
    copy = _wat(
        tmp_path,
        "copy.wasm",
        f'(module (memory (export "memory") 1024) (func (export "_start") '
        f"(loop $copy {instruction} (br $copy))))",
    )
    code = (
        "import sys; from ddigraph import sandbox; "
        "sandbox.parse(sys.argv[1], wasm=sys.argv[2], flavor='cdi', dataset_id='s', "
        "dataset_name=None, chunk_size=200, resolve='exact', huge_tree=False)"
    )

    try:
        done = subprocess.run(
            [sys.executable, "-c", code, str(FIXTURES / "cdi_sample.xml"), str(copy)],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired:
        pytest.fail("the guest was not stopped within 30 s: is wasmtime older than 46.0.1?")

    assert f"used all its fuel ({sandbox.FUEL_FLOOR:,})" in done.stderr.decode("utf-8", "replace")


@needs_sandbox
def test_a_guest_that_allocates_without_end_reaches_the_memory_cap(tmp_path: Path) -> None:
    """It takes memory a page at a time until the cap refuses it, then aborts as Rust does.

    Rust's allocator writes this line to stderr, and traps. The guest checks
    it got no more than the cap's 1,024 pages first, and traps without the
    line if it did.
    """
    line = "memory allocation of 65536 bytes failed\n"
    text = line.replace("\n", "\\0a")
    hungry = _wat(
        tmp_path,
        "hungry.wasm",
        f"""
        (module
          (import "wasi_snapshot_preview1" "fd_write"
            (func $write (param i32 i32 i32 i32) (result i32)))
          (memory (export "memory") 1)
          (data (i32.const 16) "{text}")
          (func (export "_start")
            (loop $grow
              (br_if $grow (i32.ne (memory.grow (i32.const 1)) (i32.const -1))))
            (if (i32.gt_u (memory.size) (i32.const 1024)) (then unreachable))
            (i32.store (i32.const 0) (i32.const 16))
            (i32.store (i32.const 4) (i32.const {len(line)}))
            (drop (call $write (i32.const 2) (i32.const 0) (i32.const 1) (i32.const 8)))
            unreachable))
        """,
    )
    sample = FIXTURES / "cdi_sample.xml"

    started = time.monotonic()
    with pytest.raises(XMLLimitError, match=r"memory cap \(67,108,864 bytes\).*memory_cap"):
        sandbox.parse(sample, **_options(sample), wasm=hungry, memory_cap=64 * 2**20)
    assert time.monotonic() - started < 30


@needs_sandbox
def test_the_memory_cap_stops_the_engine(tmp_path: Path) -> None:
    """The engine needs about 6 times the size of this DDI-CDI file; under the cap it aborts."""
    concept = (
        "<Concept><Identifier><StringValue>c{}</StringValue></Identifier>"
        "<Description>{}</Description></Concept>"
    )
    path = tmp_path / "large.xml"
    path.write_text(
        '<Wrapper xmlns="http://ddi-cdi/1.0">'
        + "".join(concept.format(at, "text " * 20) for at in range(25_000))
        + "</Wrapper>",
        encoding="utf-8",
    )
    assert path.stat().st_size > 4 * 2**20

    with pytest.raises(XMLLimitError, match=r"memory cap \(8,388,608 bytes\)"):
        sandbox.parse(path, **_options(path), wasm=GUEST, memory_cap=8 * 2**20)
    chunks, _report = sandbox.parse(path, **_options(path), wasm=GUEST, memory_cap=128 * 2**20)
    assert chunks


@needs_sandbox
def test_a_cap_below_what_the_guest_needs_to_start_is_the_memory_cap() -> None:
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(XMLLimitError, match=r"memory cap \(65,536 bytes\)"):
        sandbox.parse(sample, **_options(sample), wasm=GUEST, memory_cap=65_536)


@needs_sandbox
def test_a_guest_short_of_memory_reaches_the_memory_cap_wherever_it_runs_out() -> None:
    """From the least memory the guest starts with, page by page: as it encodes a chunk too."""
    wasmtime = importlib.import_module("wasmtime")
    stat = GUEST.stat()
    compiled = sandbox._compiled(str(GUEST), (stat.st_mtime_ns, stat.st_size))
    module = wasmtime.Module.deserialize(sandbox._engine(wasmtime), compiled)
    memory = next(export.type for export in module.exports if export.name == "memory")
    sample = FIXTURES / "cdi_sample.xml"
    found = []

    for pages in range(memory.limits.min, memory.limits.min + 8):
        try:
            sandbox.parse(sample, **_options(sample), wasm=GUEST, memory_cap=pages * 65_536)
        except XMLLimitError as error:
            assert "memory cap" in str(error)
            found.append("cap")
        else:
            found.append("read")

    assert found[0] == "cap" and found[-1] == "read"


@needs_sandbox
def test_the_default_fuel_grows_with_the_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sample = FIXTURES / "cdi_sample.xml"
    size = sample.stat().st_size
    tags = sample.read_bytes().count(b"<")
    monkeypatch.setattr(sandbox, "FUEL_FLOOR", 1)
    monkeypatch.setattr(sandbox, "FUEL_PER_BYTE", 2)
    monkeypatch.setattr(sandbox, "FUEL_PER_TAG", 3)

    with pytest.raises(XMLLimitError, match=rf"fuel \({2 * size + 3 * tags:,}\)"):
        sandbox.parse(sample, **_options(sample), wasm=GUEST)
    monkeypatch.setattr(sandbox, "FUEL_FLOOR", 10**9)
    assert sandbox.parse(sample, **_options(sample), wasm=GUEST)[0]


@needs_sandbox
def test_a_codebook_of_empty_variables_reads_with_the_default_fuel(tmp_path: Path) -> None:
    """The engine's work grows with the elements: these need more than 4,000 fuel per byte."""
    path = tmp_path / "codebook.xml"
    path.write_text(
        f'<codeBook xmlns="ddi:codebook:2_5"><dataDscr>{"<var/>" * 40_000}</dataDscr></codeBook>',
        encoding="utf-8",
    )

    chunks, _ = sandbox.parse(path, **_options(path, flavor="codebook"), wasm=GUEST)

    assert len(chunks) == 201


@needs_sandbox
def test_a_codebook_of_variables_with_many_empty_elements_reads_with_the_default_fuel(
    tmp_path: Path,
) -> None:
    """Each empty element costs about 131,000 fuel: more than its bytes and 100,000 per ``<``."""
    path = tmp_path / "codebook.xml"
    variable = "<var>" + "<qstn/>" * 50 + "</var>"
    path.write_text(
        f'<codeBook xmlns="ddi:codebook:2_5"><dataDscr>{variable * 1_000}</dataDscr></codeBook>',
        encoding="utf-8",
    )

    chunks, _ = sandbox.parse(path, **_options(path, flavor="codebook"), wasm=GUEST)

    assert chunks


@needs_sandbox
def test_a_codebook_with_a_comment_before_each_variable_reads_with_the_default_fuel(
    tmp_path: Path,
) -> None:
    """The comments stay in ``dataDscr``: each variable's end must not look at them all again."""
    body = "".join(
        f'<!-- variable {at} --><var ID="v{at}" name="V{at}"><labl>Variable {at}</labl></var>\n'
        for at in range(5_000)
    )
    path = tmp_path / "codebook.xml"
    path.write_text(
        f'<codeBook xmlns="ddi:codebook:2_5"><dataDscr>\n{body}</dataDscr></codeBook>',
        encoding="utf-8",
    )

    chunks, _ = sandbox.parse(path, **_options(path, flavor="codebook"), wasm=GUEST)

    assert chunks


@needs_sandbox
def test_a_guest_that_fails_otherwise_is_a_runtime_error(tmp_path: Path) -> None:
    crash = _wat(
        tmp_path,
        "crash.wasm",
        '(module (memory (export "memory") 1) (func (export "_start") unreachable))',
    )
    garbled = _wat(
        tmp_path,
        "garbled.wasm",
        """
        (module
          (import "wasi_snapshot_preview1" "fd_write"
            (func $write (param i32 i32 i32 i32) (result i32)))
          (memory (export "memory") 1)
          (data (i32.const 16) "not MessagePack")
          (func (export "_start")
            (i32.store (i32.const 0) (i32.const 16))
            (i32.store (i32.const 4) (i32.const 15))
            (drop (call $write (i32.const 1) (i32.const 0) (i32.const 1) (i32.const 8)))))
        """,
    )
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(RuntimeError, match="guest stopped"):
        sandbox.parse(sample, **_options(sample), wasm=crash)
    with pytest.raises(RuntimeError, match="no valid response"):
        sandbox.parse(sample, **_options(sample), wasm=garbled)


@needs_sandbox
def test_a_guest_that_loops_on_a_wasi_call_runs_out_of_time(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Fuel charges a call to WASI a few units, however long the call takes; the clock stops it.

    The guest asks for 64 MiB of random numbers at a time, which takes the host
    far longer than the fuel it costs.
    """
    random = _wat(
        tmp_path,
        "random.wasm",
        """
        (module
          (import "wasi_snapshot_preview1" "random_get"
            (func $random (param i32 i32) (result i32)))
          (memory (export "memory") 1024)
          (func (export "_start")
            (loop $again
              (drop (call $random (i32.const 0) (i32.const 67108864)))
              (br $again))))
        """,
    )
    sample = FIXTURES / "cdi_sample.xml"

    started = time.monotonic()
    with pytest.raises(XMLLimitError, match=r"ran out of time \(1 s\).*larger timeout"):
        sandbox.parse(sample, **_options(sample), wasm=random, timeout=1)
    assert time.monotonic() - started < 30
    # The default grows with the file, from TIME_FLOOR.
    monkeypatch.setattr(sandbox, "TIME_FLOOR", 0.5)
    with pytest.raises(XMLLimitError, match=r"ran out of time \(0\.5 s\)"):
        sandbox.parse(sample, **_options(sample), wasm=random)
    monkeypatch.setattr(sandbox, "TIME_PER_BYTE", 1 / sample.stat().st_size)
    with pytest.raises(XMLLimitError, match=r"ran out of time \(1 s\)"):
        sandbox.parse(sample, **_options(sample), wasm=random)


@needs_sandbox
def test_the_clock_stops_a_guest_that_has_fuel_left(tmp_path: Path) -> None:
    spin = _wat(
        tmp_path,
        "spin.wasm",
        '(module (memory (export "memory") 1) (func (export "_start") (loop $spin (br $spin))))',
    )
    sample = FIXTURES / "cdi_sample.xml"

    started = time.monotonic()
    with pytest.raises(XMLLimitError, match=r"ran out of time \(0\.5 s\)"):
        sandbox.parse(sample, **_options(sample), wasm=spin, fuel=2**64 - 1, timeout=0.5)
    assert time.monotonic() - started < 30


def _writer(tmp_path: Path, stream: int, end: str) -> Path:
    """A guest that writes 64 MiB at a time to ``stream`` until a write fails, then runs ``end``."""
    return _wat(
        tmp_path,
        f"writer{stream}-{len(end)}.wasm",
        f"""
        (module
          (import "wasi_snapshot_preview1" "fd_write"
            (func $write (param i32 i32 i32 i32) (result i32)))
          (memory (export "memory") 1025)
          (func (export "_start")
            (local $count i32)
            (i32.store (i32.const 0) (i32.const 65536))
            (i32.store (i32.const 4) (i32.const 67108864))
            (loop $again
              (local.set $count (i32.add (local.get $count) (i32.const 1)))
              (br_if $again
                (i32.and
                  (i32.lt_u (local.get $count) (i32.const 8))
                  (i32.eqz
                    (call $write (i32.const {stream}) (i32.const 0) (i32.const 1)
                      (i32.const 8))))))
            {end}))
        """,
    )


@needs_sandbox
def test_a_guest_cannot_write_more_than_its_memory_cap(tmp_path: Path) -> None:
    """Its output is refused past the cap, which a guest that holds its response never needs."""
    sample = FIXTURES / "cdi_sample.xml"

    # Whether the guest then ends or traps.
    for end in ("", "unreachable"):
        writer = _writer(tmp_path, 1, end)
        with pytest.raises(RuntimeError, match=r"wrote more than its memory cap \(136,314,880"):
            sandbox.parse(sample, **_options(sample), wasm=writer, memory_cap=130 * 2**20)


@needs_sandbox
def test_only_the_start_of_what_a_guest_writes_to_stderr_is_kept(tmp_path: Path) -> None:
    writer = _writer(tmp_path, 2, "unreachable")
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(RuntimeError, match="guest stopped") as found:
        sandbox.parse(sample, **_options(sample), wasm=writer, memory_cap=130 * 2**20)
    assert len(str(found.value)) < 2 * 65_536


@needs_sandbox
def test_a_file_larger_than_the_memory_cap_is_not_read(tmp_path: Path) -> None:
    """The guest holds the whole file, so a file larger than the cap stops before it starts."""
    sample = FIXTURES / "cdi_sample.xml"

    with pytest.raises(XMLLimitError, match=r"memory cap \(1,000 bytes\)"):
        sandbox.parse(sample, **_options(sample), wasm=GUEST, memory_cap=1_000)
