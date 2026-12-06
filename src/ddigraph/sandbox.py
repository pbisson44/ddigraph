"""Read a DDI file you do not trust with the Rust engine, inside a WebAssembly sandbox.

:func:`parse` runs ``ddigraph-sandbox``, the engine of ``ddigraph-core`` built
for ``wasm32-wasip1`` (``rust/crates/ddigraph-sandbox``), under wasmtime. The
guest gets no preopened directory, no network, no environment and no
arguments. It reads one request from stdin, the file's bytes and the parse
options, and writes the result to stdout, so it can read nothing but the bytes
it is given. Its memory and its output are capped, its run is metered in
fuel, and a clock stops it after a time limit, so a file that would make it
loop or allocate without end is stopped.

wasmtime comes with the ``sandbox`` extra (``pip install 'ddigraph[sandbox]'``)
and is imported when :func:`parse` is called. The guest's ``.wasm`` is not
shipped with ddigraph: build it from ``rust/`` and name it with
``DDIGRAPH_SANDBOX_WASM`` or the ``wasm`` argument
(docs/en/advanced/sandbox.md).
"""

from __future__ import annotations

import errno
import functools
import importlib
import math
import os
import tempfile
import threading
import weakref
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import msgspec

from ddigraph.utils.parsing import XMLLimitError

if TYPE_CHECKING:
    from ddigraph.ir import Resolve

__all__ = [
    "FUEL_FLOOR",
    "FUEL_PER_BYTE",
    "FUEL_PER_TAG",
    "TIME_FLOOR",
    "TIME_PER_BYTE",
    "WASM_VARIABLE",
    "parse",
]

#: The environment variable that names the guest's ``.wasm``.
WASM_VARIABLE = "DDIGRAPH_SANDBOX_WASM"

#: The fuel a parse gets for each byte of the file, unless ``fuel`` is given.
#: The engine uses about 450 per byte of DDI-CDI, 750 of DDI-Lifecycle and
#: 2,400 of Codebook, as ``ddigraph.bench`` writes them. A file of small
#: elements uses more for each byte: ``FUEL_PER_TAG`` adds to it.
FUEL_PER_BYTE = 4_000

#: The fuel a parse gets for each ``<`` of the file, on top of
#: ``FUEL_PER_BYTE``, unless ``fuel`` is given: the engine's work grows with
#: the elements more than with the bytes. A Codebook of empty variables,
#: ``<var/>``, uses about 90,000 for each, or 15,000 per byte, and one of
#: variables with dozens of empty children each about 131,000 for each ``<``.
#: Elements nested more than about 250 deep need more.
FUEL_PER_TAG = 150_000

#: The least fuel a parse gets, unless ``fuel`` is given: enough for a small
#: file whose entities expand as far as the engine's limits let them. A guest
#: that loops without end uses it in a second or two.
FUEL_FLOOR = 2_000_000_000

#: The most fuel wasmtime can count: it reads a larger number modulo 2**64.
_FUEL_MAX = 2**64 - 1

#: The seconds a parse may take for each byte of the file, unless ``timeout``
#: is given. Fuel bounds the engine's own work well before that; the clock
#: bounds the time the guest spends in WASI calls, which fuel does not meter.
TIME_PER_BYTE = 1e-5

#: The least time a parse gets, in seconds, unless ``timeout`` is given.
TIME_FLOOR = 60.0

#: The bytes of stderr kept: enough for the line of an allocation failure or a
#: panic's message.
_STDERR_KEPT = 65_536

#: How Rust's allocator starts the line it writes to stderr, before the guest
#: aborts, when the memory cap refuses it more memory.
_OUT_OF_MEMORY = b"memory allocation of "

#: The bytes in a page of WebAssembly memory.
_PAGE = 65_536

#: The most seconds to wait for wasmtime to let go of the guest's output streams.
_RELEASE_WAIT = 5.0


class _Request(msgspec.Struct):
    """What the guest reads from stdin before the file's bytes (``crates/ddigraph-sandbox``)."""

    path: str
    flavor: str
    dataset_id: str
    dataset_name: str | None
    chunk_size: int
    resolve: str
    huge_tree: bool
    size: int


class _Parsed(msgspec.Struct, tag="Parsed", tag_field="kind"):
    """What the guest writes to stdout when the parse succeeds."""

    chunks: list[bytes]
    report: bytes


class _Failed(msgspec.Struct, tag="Error", tag_field="kind"):
    """What the guest writes to stdout when the parse stops: the engine's error."""

    error: str
    message: str


_response = msgspec.msgpack.Decoder(_Parsed | _Failed)


def parse(
    path: str | os.PathLike[str],
    *,
    flavor: str,
    dataset_id: str,
    dataset_name: str | None,
    chunk_size: int,
    resolve: Resolve,
    huge_tree: bool,
    memory_cap: int = 512 * 2**20,
    fuel: int | None = None,
    timeout: float | None = None,
    wasm: str | os.PathLike[str] | None = None,
) -> tuple[list[bytes], bytes]:
    """Read a DDI file with the Rust engine inside the sandbox.

    It gives what ``ddigraph_core.parse`` gives for the file. Decode each chunk
    with ``msgspec.msgpack.Decoder(GraphChunk)`` and the report with
    ``msgspec.msgpack.Decoder(ParseReport)`` (:mod:`ddigraph.ir.model`).

    Args:
        path: The file. It is read here, in Python; the guest gets its bytes.
        flavor: The flavor to read it as, such as ``cdi``.
        dataset_id: The dataset the nodes belong to, as given (``ir.parse``
            normalises it first).
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per chunk.
        resolve: How versioned references are resolved.
        huge_tree: Lift the engine's size limits, for files you trust.
        memory_cap: The bytes of memory the guest may use. Its output may not
            be larger either.
        fuel: The fuel the guest may use, from 0 to 2**64 - 1: about one unit
            per WebAssembly instruction, and one per byte an instruction copies
            or fills. By default ``FUEL_PER_BYTE`` per byte of the file and
            ``FUEL_PER_TAG`` per ``<`` in it, and at least ``FUEL_FLOOR``.
        timeout: The seconds after which the guest is stopped, more than 0. By
            default ``TIME_PER_BYTE`` per byte of the file, and at least
            ``TIME_FLOOR``.
        wasm: The guest's ``.wasm``; by default the file that
            ``DDIGRAPH_SANDBOX_WASM`` names.

    Returns:
        Each chunk, the MessagePack of a ``GraphChunk``, and the report, the
        MessagePack of a ``ParseReport``.

    Raises:
        ImportError: If wasmtime is not installed.
        FileNotFoundError: If neither ``wasm`` nor ``DDIGRAPH_SANDBOX_WASM``
            names the guest, or the file it names is missing.
        OSError: If the file cannot be read, as ``open`` raises it.
        XMLLimitError: If the file passed one of the engine's safety limits, or
            the guest used all its fuel, reached its memory cap or ran out of
            time. Also if the file is larger than the memory cap.
        ValueError: Where ``ddigraph_core.parse`` raises one: the file is not
            well-formed XML, holds what the spec refuses, or is of a flavor the
            engine does not read; or ``resolve`` is unknown. Also if ``fuel``
            or ``timeout`` is out of range.
        OverflowError: If ``chunk_size`` is negative, as ``ddigraph_core.parse``
            raises it.
        RuntimeError: If the guest stopped in any other way, or wrote more than
            its memory cap, which is a bug.
    """
    if fuel is not None and not 0 <= fuel <= _FUEL_MAX:
        # wasmtime reads fuel modulo 2**64: -1 would be no limit at all.
        raise ValueError(f"fuel must be from 0 to 2**64 - 1, not {fuel}")
    if timeout is not None and not (timeout > 0 and math.isfinite(timeout)):
        raise ValueError(f"timeout must be a number of seconds more than 0, not {timeout}")
    if chunk_size < 0:
        raise OverflowError("can't convert negative int to unsigned")
    wasmtime = _wasmtime()
    guest = _guest(wasm)
    file = Path(path)
    if file.stat().st_size > memory_cap:
        # The guest holds the whole file, so it cannot read one this large.
        raise _memory_cap(memory_cap)
    data = file.read_bytes()
    default = FUEL_PER_BYTE * len(data) + FUEL_PER_TAG * data.count(b"<")
    budget = min(_FUEL_MAX, max(FUEL_FLOOR, default)) if fuel is None else fuel
    seconds = max(TIME_FLOOR, TIME_PER_BYTE * len(data)) if timeout is None else timeout
    request = _Request(
        # Forward slashes on Windows too: the guest is no Windows program, and
        # the engine gives provenance with forward slashes.
        path=file.as_posix(),
        flavor=flavor,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        resolve=resolve,
        huge_tree=huge_tree,
        size=len(data),
    )
    with tempfile.TemporaryDirectory(prefix="ddigraph-sandbox-", ignore_cleanup_errors=True) as tmp:
        stdin = Path(tmp) / "stdin"
        with stdin.open("wb") as file_in:
            file_in.write(msgspec.msgpack.encode(request))
            file_in.write(data)
        del data
        stdout = _Output(memory_cap)
        stderr = _Output(_STDERR_KEPT, refuse=False)
        stopped = _run(
            wasmtime,
            guest,
            stdin,
            stdout,
            stderr,
            memory_cap=memory_cap,
            fuel=budget,
            timeout=seconds,
        )
    # Once the store is gone, wasmtime lets go of the streams' writers on a
    # thread of its own, which calls into Python. Wait for it: should the
    # interpreter exit first, that call would crash the process.
    for output in (stdout, stderr):
        output.released.wait(_RELEASE_WAIT)
    if stopped is not None:
        raise stopped
    try:
        response = _response.decode(stdout.data)
    except msgspec.MsgspecError as exc:
        raise RuntimeError("The sandbox's guest wrote no valid response") from exc
    if isinstance(response, _Failed):
        raise _error(response)
    return response.chunks, response.report


def _wasmtime() -> Any:
    """Return the ``wasmtime`` module.

    Raises:
        ImportError: If it is not installed; the message says how to install it.
    """
    try:
        return importlib.import_module("wasmtime")
    except ImportError as exc:
        raise ImportError(
            "The sandbox needs wasmtime. Install it with: pip install 'ddigraph[sandbox]'"
        ) from exc


def _guest(wasm: str | os.PathLike[str] | None) -> Path:
    """Return the guest's ``.wasm``: ``wasm``, or what ``DDIGRAPH_SANDBOX_WASM`` names.

    Raises:
        FileNotFoundError: If neither names one, or the file is missing.
    """
    named = wasm if wasm is not None else os.environ.get(WASM_VARIABLE)
    if not named:
        raise FileNotFoundError(
            f"The sandbox needs its guest, ddigraph-sandbox.wasm: build it from rust/ with "
            f"cargo build --release --target wasm32-wasip1 -p ddigraph-sandbox, then set "
            f"{WASM_VARIABLE} to it or pass wasm="
        )
    guest = Path(named)
    if not guest.is_file():
        raise FileNotFoundError(f"The sandbox's guest {guest} does not exist")
    return guest


class _Output:
    """One of the guest's output streams, kept in memory up to ``bound`` bytes."""

    def __init__(self, bound: int, *, refuse: bool = True) -> None:
        """Keep up to ``bound`` bytes; past it, refuse the write if ``refuse``, else drop it."""
        self.data = bytearray()
        self.bound = bound
        self.refuse = refuse
        self.overflowed = False
        #: Set while wasmtime holds no writer of this stream (:meth:`writer`).
        self.released = threading.Event()
        self.released.set()

    def writer(self) -> Callable[[bytes], int]:
        """Return a writer to give wasmtime; ``released`` is set again once it lets go of it."""
        self.released.clear()
        write = self.write
        weakref.finalize(write, self.released.set)
        return write

    def write(self, chunk: bytes) -> int:
        """Take what the guest writes; return the bytes taken, or a negative errno."""
        if len(self.data) + len(chunk) > self.bound:
            self.overflowed = True
            if self.refuse:
                return -errno.EFBIG
            chunk = chunk[: self.bound - len(self.data)]
        self.data += chunk
        return len(chunk)


@functools.lru_cache(maxsize=4)
def _compiled(path: str, _stamp: tuple[int, int]) -> bytes:
    """Return the guest at ``path``, compiled and serialized for :func:`_engine`'s engines.

    ``_stamp`` (the file's modification time and size) makes a rebuilt guest
    compile again.
    """
    wasmtime = _wasmtime()
    return bytes(wasmtime.Module.from_file(_engine(wasmtime), path).serialize())


def _engine(wasmtime: Any) -> Any:
    """Return a new wasmtime engine that meters fuel and can be interrupted.

    Each parse has its own, so that its clock stops only its own guest.
    """
    config = wasmtime.Config()
    config.consume_fuel = True
    config.epoch_interruption = True
    return wasmtime.Engine(config)


def _run(
    wasmtime: Any,
    guest: Path,
    stdin: Path,
    stdout: _Output,
    stderr: _Output,
    *,
    memory_cap: int,
    fuel: int,
    timeout: float,
) -> Exception | None:
    """Run ``guest`` on ``stdin``; what it writes goes to ``stdout`` and ``stderr``.

    The guest gets its three streams and nothing else of WASI's: no
    directory, no environment variable and no argument. Why it stopped is
    returned, not raised, so that nothing holds ``stdin`` open once this
    returns, and Windows can remove it.

    Returns:
        ``None`` if the guest ran to its end. An ``XMLLimitError`` if it used
        all its fuel, reached its memory cap or ran out of time, or needs more
        memory than the cap to start. A ``RuntimeError`` if it wrote more than
        the cap or stopped in any other way.
    """
    stat = guest.stat()
    compiled = _compiled(str(guest), (stat.st_mtime_ns, stat.st_size))
    engine = _engine(wasmtime)
    # Bytes this module serialized, for an engine of the same configuration.
    module = wasmtime.Module.deserialize(engine, compiled)
    memory = next(export.type for export in module.exports if export.name == "memory")
    if memory_cap < memory.limits.min * _PAGE:
        return _memory_cap(memory_cap)
    store = wasmtime.Store(engine)
    store.set_limits(memory_size=memory_cap)
    store.set_fuel(fuel)
    # The guest stops at the next epoch, which the clock starts.
    store.set_epoch_deadline(1)
    wasi = wasmtime.WasiConfig()
    wasi.stdin_file = str(stdin)
    wasi.stdout_custom = stdout.writer()
    wasi.stderr_custom = stderr.writer()
    store.set_wasi(wasi)
    linker = wasmtime.Linker(engine)
    linker.define_wasi()
    instance = linker.instantiate(store, module)
    late = threading.Event()

    def stop() -> None:
        late.set()
        engine.increment_epoch()

    clock = threading.Timer(timeout, stop)
    clock.daemon = True
    clock.start()
    try:
        instance.exports(store)["_start"](store)
    except (wasmtime.Trap, wasmtime.WasmtimeError) as stopped:
        # The traceback holds this frame, and so the store: drop it, so the store
        # goes when _run returns, not at the next garbage collection.
        stopped.__traceback__ = None
        errors = bytes(stderr.data)
        if store.get_fuel() == 0:
            return XMLLimitError(
                f"The sandbox stopped the parse: it used all its fuel ({fuel:,}). "
                "If you trust the file, pass a larger fuel."
            )
        if late.is_set():
            return XMLLimitError(
                f"The sandbox stopped the parse: it ran out of time ({timeout:g} s). "
                "If you trust the file, pass a larger timeout."
            )
        if _OUT_OF_MEMORY in errors:
            return _memory_cap(memory_cap)
        if stdout.overflowed:
            return _overflowed(memory_cap)
        detail = errors.decode("utf-8", "replace").strip()
        return RuntimeError(f"The sandbox's guest stopped: {stopped}\n{detail}")
    finally:
        clock.cancel()
    if stdout.overflowed:
        return _overflowed(memory_cap)
    return None


def _overflowed(memory_cap: int) -> RuntimeError:
    """Return the error of a guest that wrote more than its memory cap, which it cannot hold."""
    return RuntimeError(
        f"The sandbox's guest wrote more than its memory cap ({memory_cap:,} bytes) "
        "to its output, which only a broken guest does"
    )


def _memory_cap(memory_cap: int) -> XMLLimitError:
    """Return the error of a parse the memory cap stopped."""
    return XMLLimitError(
        f"The sandbox stopped the parse: it reached its memory cap ({memory_cap:,} bytes). "
        "If you trust the file, pass a larger memory_cap."
    )


def _error(failed: _Failed) -> Exception:
    """Return the exception ``ddigraph_core.parse`` raises for the guest's error.

    A safety limit is an ``XMLLimitError``, and every other error a
    ``ValueError``. The guest reads no file, so it has no ``OSError`` to give.
    """
    if failed.error == "Limit":
        return XMLLimitError(failed.message)
    return ValueError(failed.message)
