"""Differential conformance: do two paths give the same graph?

:func:`canonical` turns any IR stream into one sorted, comparable form, and
:func:`diff` lists how two of them differ. ``python -m ddigraph.conform run``
parses a corpus, sends each file through every lens, reads each back, and
reports every difference against the IR the frontend produced.

The reference is :func:`ddigraph.ir.parse` of the file, in one chunk, with
the file's stem as its dataset ID. A file in a folder named for an
experimental flavor (``lifecycle4`` or ``cdi11``, the corpus folder itself or
one at any depth under it) is read as that flavor, which is never detected;
any other file's flavor is detected. Each lens is a fresh instance, written
the same stream at :data:`IR_LENS_CHUNK_SIZE` nodes per chunk, so every
chunk boundary is tested, and read back with ``read(dataset_id=...)``:

* ``ir`` -- :class:`ddigraph.lens.memory.MemoryLens`, the reference lens.
* ``neo4j`` -- :class:`ddigraph.lens.neo4j.Neo4jLens`, on the database
  ``Settings`` names. It deletes every node there first, so it runs only
  when asked for by name.
* ``rdf`` -- :class:`ddigraph.lens.rdf.RDFLens`. Its graph is written to
  Turtle and parsed into a fresh lens before the read, so the file format
  is checked too.
* ``networkx``, ``pandas`` -- :class:`ddigraph.lens.networkx.NetworkXLens`
  and :class:`ddigraph.lens.pandas.PandasLens`, when their extra is
  installed.
* ``oxigraph`` -- :class:`ddigraph.lens.oxigraph.OxigraphLens`, on a new
  store in memory, when the ``oxigraph`` extra is installed.
* ``postgres`` -- :class:`ddigraph.lens.sql.SQLLens` on the PostgreSQL
  server ``postgres_uri`` or ``DDIGRAPH_POSTGRES_URI`` names. It drops the
  lens's tables there first, so it runs only when asked for by name.
* ``duckdb`` -- :class:`ddigraph.lens.sql.SQLLens` on a new DuckDB database
  in memory, when the ``duckdb`` extra is installed.

Over the fixtures every lens gives no difference, and ``tests/test_conform.py``
fails on the first one. ``tests/fixtures/ir/`` pins the canonical form of
each fixture.

:func:`run_engine` (``python -m ddigraph.conform run --engine rust``) compares
parsers instead of lenses: the IR the rust engine of ``ddigraph-core`` gives
with the lxml engine's, file by file.
"""

from __future__ import annotations

import contextlib
import importlib.util
import math
import os
import sys
import tempfile
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from itertools import product
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

import msgspec
from lxml import etree

from ddigraph import ir
from ddigraph.config import Settings
from ddigraph.ir.detect import EXPERIMENTAL_FLAVORS, detect_ddi_format
from ddigraph.ir.model import GraphChunk, Node, ParseReport, Relationship, Value
from ddigraph.lens.memory import MemoryLens
from ddigraph.utils.parsing import XMLLimitError

if TYPE_CHECKING:
    from hypothesis.strategies import SearchStrategy

    from ddigraph.lens import Lens
    from ddigraph.lens.neo4j import Neo4jLens
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.rdf import RDFLens
    from ddigraph.lens.sql import SQLLens

#: Every kind of :class:`Difference`, in the order reports list them.
KINDS = (
    "missing_node",
    "extra_node",
    "node_property",
    "missing_relationship",
    "extra_relationship",
    "relationship_property",
    "chunk_order",
    "parse_report",
    "lens_error",
)

#: Every lens :func:`run` knows.
LENSES = ("ir", "neo4j", "rdf", "networkx", "pandas", "oxigraph", "postgres", "duckdb")

#: The environment variable that names the PostgreSQL server of the ``postgres`` lens.
POSTGRES_URI_VARIABLE = "DDIGRAPH_POSTGRES_URI"

#: Nodes per chunk in the stream each lens is written.
IR_LENS_CHUNK_SIZE = 1

#: The resolve modes :func:`run_engine` reads each file with, in both engines.
ENGINE_RESOLVES: tuple[ir.Resolve, ...] = ("exact", "latest-declared", "fail")

#: The chunk sizes :func:`run_engine` reads each file at: every chunk boundary,
#: and the default.
ENGINE_CHUNK_SIZES = (IR_LENS_CHUNK_SIZE, 200)

#: Lenses left out when :func:`run` is given none: ``neo4j`` empties its database, and
#: ``postgres`` drops the SQL lens's tables in its own.
_ONLY_BY_NAME = frozenset({"neo4j", "postgres"})

#: Lens -> the libraries its extra installs, each of which it needs.
_EXTRA_LIBRARIES = {
    "rdf": ("rdflib",),
    "networkx": ("networkx",),
    "pandas": ("pandas",),
    "oxigraph": ("pyoxigraph", "rdflib"),
    "postgres": ("psycopg",),
    "duckdb": ("duckdb",),
}

#: A relationship's identity: ``(start, type, end, ordinal)``.
type _EdgeId = tuple[str, str, str, int | None]


class EngineRun(msgspec.Struct, frozen=True):
    """What :func:`run_engine` found.

    Attributes:
        differences: Differences per ``"{file} -> rust"``, for each file
            both engines read; empty when they agree.
        not_checked: Each file of a flavor the installed ddigraph-core does
            not read, as an older build may not, with what it says.
        skipped: Each file neither engine reads, with why, for a person to
            read: one that is not well-formed XML, with its first syntax
            error (the lxml engine reads it only by recovering, if at all,
            and the rust engine refuses it, by design), or one whose DDI
            flavor cannot be detected.
    """

    differences: dict[str, list[Difference]]
    not_checked: dict[str, str]
    skipped: dict[str, str]


class Canonical(msgspec.Struct, frozen=True):
    """A stream in canonical form: nodes sorted by key, edges by their identity.

    Attributes:
        nodes: Each node once, by key.
        relationships: Each relationship once, sorted by
            ``(start, type, end, ordinal)``.
    """

    nodes: tuple[Node, ...]
    relationships: tuple[Relationship, ...]


class Difference(msgspec.Struct, frozen=True):
    """One way two canonical graphs differ.

    Attributes:
        kind: ``missing_node``, ``extra_node``, ``node_property``,
            ``missing_relationship``, ``extra_relationship`` or
            ``relationship_property``; or, from :func:`run` only,
            ``lens_error`` when a lens failed on the file; or, from
            :func:`run_engine` only, ``chunk_order`` when two engines give
            one graph in other chunks or another order, ``parse_report``
            when their parse reports differ, and ``lens_error`` when they
            do not raise an error of the same type and message.
        key: The node key, or the relationship's identity as text; the
            lens name for a ``lens_error``; the first chunk that differs
            for a ``chunk_order``; the report's field for a
            ``parse_report``.
        detail: What differs, for a person to read.
    """

    kind: str
    key: str
    detail: str


def canonical(chunks: Iterable[GraphChunk]) -> Canonical:
    """Return the canonical form of a stream.

    A node or relationship that comes twice with the same content is kept
    once. Property names are sorted; list values keep their order.

    Args:
        chunks: Any IR stream.

    Returns:
        The canonical form; two streams that describe the same graph give
        equal forms, whatever their chunking or order.

    Raises:
        ValueError: If two nodes share a key, or two relationships an
            identity, but differ in content: no order-free form can choose.
    """
    nodes: dict[str, Node] = {}
    relationships: dict[_EdgeId, Relationship] = {}
    for chunk in chunks:
        for node in chunk.nodes:
            node = msgspec.structs.replace(node, properties=_sorted(node.properties))
            _keep(nodes, node.key, node, f"node {node.key!r}")
        for rel in chunk.relationships:
            rel = msgspec.structs.replace(rel, properties=_sorted(rel.properties))
            _keep(relationships, _edge_id(rel), rel, f"relationship {_edge_text(rel)}")
    return Canonical(
        nodes=tuple(nodes[key] for key in sorted(nodes)),
        relationships=tuple(relationships[edge] for edge in sorted(relationships, key=_edge_order)),
    )


def diff(expected: Canonical, actual: Canonical) -> list[Difference]:
    """List how ``actual`` differs from ``expected``.

    Values are compared with their types, so ``1``, ``1.0`` and ``True``
    differ. A node or relationship in both forms gives one ``*_property``
    difference per property or field (label, identity, provenance,
    unresolved; resolution) that differs.

    Args:
        expected: Usually the frontend's IR.
        actual: Usually what a lens read back.

    Returns:
        The differences, sorted; empty when the graphs are equal.
    """
    differences: list[Difference] = []
    want = {node.key: node for node in expected.nodes}
    got = {node.key: node for node in actual.nodes}
    for key in want.keys() - got.keys():
        differences.append(Difference("missing_node", key, f"a {want[key].label} node"))
    for key in got.keys() - want.keys():
        differences.append(Difference("extra_node", key, f"a {got[key].label} node"))
    for key in want.keys() & got.keys():
        changes = _changes(want[key], got[key], ("label", "identity", "provenance", "unresolved"))
        differences.extend(Difference("node_property", key, change) for change in changes)

    want_edges = {_edge_id(rel): rel for rel in expected.relationships}
    got_edges = {_edge_id(rel): rel for rel in actual.relationships}
    for edge in want_edges.keys() - got_edges.keys():
        differences.append(
            Difference("missing_relationship", _edge_text(want_edges[edge]), "not read back")
        )
    for edge in got_edges.keys() - want_edges.keys():
        differences.append(
            Difference("extra_relationship", _edge_text(got_edges[edge]), "not expected")
        )
    for edge in want_edges.keys() & got_edges.keys():
        rel = want_edges[edge]
        changes = _changes(rel, got_edges[edge], ("resolution",))
        differences.extend(
            Difference("relationship_property", _edge_text(rel), change) for change in changes
        )
    return sorted(differences, key=_difference_order)


def run(
    corpus: Path,
    *,
    lenses: Sequence[str] = (),
    generated: int = 0,
    postgres_uri: str | None = None,
) -> dict[str, list[Difference]]:
    """Check every lens against the IR over a corpus.

    Every ``*.xml`` file under ``corpus`` is read once as the reference,
    with its stem as the dataset ID, then through each lens; a file in a
    ``lifecycle4`` or ``cdi11`` folder as that flavor. A lens that raises on a file gives one
    ``lens_error`` difference for it, and the run goes on; so does a file
    the reference cannot read, reported under ``"{file} -> reference"``.

    Args:
        corpus: A folder of DDI files.
        lenses: Lens names to check; empty means every one available, the
            :func:`default_lenses`. ``neo4j`` deletes every node in the
            database ``Settings`` names, and ``postgres`` drops the SQL
            lens's tables, so each runs only when named.
        generated: How many generated documents to add (``ddigraph.testing``):
            Codebook, DDI-L and DDI-CDI (in the XSD dialect) in turn. They
            are the same every run, for one Python version and one
            Hypothesis version.
        postgres_uri: The PostgreSQL server of the ``postgres`` lens; None
            reads ``DDIGRAPH_POSTGRES_URI``.

    Returns:
        Differences per ``"{file} -> {lens}"``, where ``file`` is the path
        relative to ``corpus``.

    Raises:
        ValueError: If ``corpus`` is not a folder, a lens name is unknown,
            or ``postgres`` is named with no server.
        RuntimeError: If ``generated`` is positive and ``ddigraph.testing``
            has no document strategy, or Hypothesis cannot draw the same
            documents every run.
    """
    root = Path(corpus)
    if not root.is_dir():
        raise ValueError(f"The corpus must be a folder: {root}")
    readers = _readers(lenses, postgres_uri)
    results: dict[str, list[Difference]] = {}
    with tempfile.TemporaryDirectory() as folder:
        for name, (path, flavor) in _files(root, generated, Path(folder)).items():
            try:
                expected = canonical(_reference(path, flavor))
            except Exception as exc:  # noqa: BLE001 - a file the reference cannot read is a finding too
                detail = f"{type(exc).__name__}: {exc}"
                results[f"{name} -> reference"] = [Difference("lens_error", "reference", detail)]
                continue
            for lens, read in readers.items():
                try:
                    differences = diff(expected, canonical(read(path, flavor)))
                except Exception as exc:  # noqa: BLE001 - a failing lens is a difference, not the end of the run
                    differences = [Difference("lens_error", lens, f"{type(exc).__name__}: {exc}")]
                results[f"{name} -> {lens}"] = differences
    return results


def run_engine(corpus: Path, *, generated: int = 0) -> EngineRun:
    """Compare the IR the rust engine gives with the lxml engine's, over a corpus.

    The files are those :func:`run` reads, with its ``generated``
    documents, each with its stem as the dataset ID. Both engines read each
    file under every mode of :data:`ENGINE_RESOLVES`, at every size of
    :data:`ENGINE_CHUNK_SIZES`, the lxml engine as it reads by default. A
    file is skipped as not well-formed when lxml, read strictly with its
    size limits lifted, raises a syntax error, and the rust engine refuses it
    too, with an error that is not a limit's: lxml reads such a file only by
    recovering. So is a file whose flavor cannot be detected: the engines
    share the detection, so neither would read it. Under each mode
    the rust engine must give:

    * the same canonical graph; each way it differs is a difference, as
      :func:`diff` lists them;
    * the same chunks, in the same order; when the graphs are equal and the
      chunks are not, that is one ``chunk_order`` difference;
    * the same :class:`~ddigraph.ir.model.ParseReport`; each field that
      differs is a ``parse_report`` difference;
    * or, where the lxml engine raises, an error of the same type, with the
      same message; anything else is a ``lens_error``.

    Each difference's detail starts with its resolve mode, and a difference
    found under several modes or sizes is listed once per mode.

    Args:
        corpus: A folder of DDI files.
        generated: How many generated documents to add, as :func:`run`
            does.

    Returns:
        The differences per file, the files not checked, and the files
        skipped.

    Raises:
        ImportError: If ``ddigraph-core`` is not installed.
        ValueError: If ``corpus`` is not a folder.
        RuntimeError: As :func:`run` does, for ``generated``.
    """
    from ddigraph.ir import _rust

    unsupported = _rust.core().UnsupportedFlavorError
    root = Path(corpus)
    if not root.is_dir():
        raise ValueError(f"The corpus must be a folder: {root}")
    found = EngineRun(differences={}, not_checked={}, skipped={})
    with tempfile.TemporaryDirectory() as folder:
        for name, (path, flavor) in _files(root, generated, Path(folder)).items():
            try:
                flavor = flavor or detect_ddi_format(path)
            except (OSError, ValueError) as exc:
                detail = f"{type(exc).__name__}: {exc}"
                found.skipped[name] = f"its DDI flavor cannot be detected ({detail})"
                continue
            strict = _engine_read("lxml", path, flavor, "exact", 200, strict=True)
            refused = (
                _engine_read("rust", path, flavor, "exact", 200)
                if isinstance(strict, etree.XMLSyntaxError)
                else None
            )
            if isinstance(refused, ValueError) and not isinstance(
                refused, (XMLLimitError, unsupported)
            ):
                found.skipped[name] = (
                    "not well-formed XML, which lxml reads only by recovering and the "
                    f"rust engine refuses ({strict})"
                )
                continue
            differences: set[Difference] = set()
            for resolve, size in product(ENGINE_RESOLVES, ENGINE_CHUNK_SIZES):
                expected = _engine_read("lxml", path, flavor, resolve, size)
                actual = _engine_read("rust", path, flavor, resolve, size)
                if isinstance(actual, unsupported):
                    found.not_checked[name] = str(actual)
                    break
                differences.update(
                    Difference(each.kind, each.key, f"resolve {resolve}: {each.detail}")
                    for each in _engine_diff(expected, actual, size)
                )
            else:
                found.differences[f"{name} -> rust"] = sorted(differences, key=_difference_order)
    return found


def default_lenses() -> list[str]:
    """Return the lenses :func:`run` checks when it is given none.

    Returns:
        Each lens but ``neo4j`` whose extra is installed, in
        :data:`LENSES` order.
    """
    return [name for name in LENSES if name not in _ONLY_BY_NAME and _installed(name)]


def _files(root: Path, generated: int, folder: Path) -> dict[str, tuple[Path, str | None]]:
    """Return each file of a run, by report name, with the flavor to read it as.

    The corpus files come first, in path order, then ``generated``
    documents, written into ``folder``; a flavor of None is detected.
    """
    files = {
        path.relative_to(root).as_posix(): (path, _flavor(root, path))
        for path in sorted(root.rglob("*.xml"))
    }
    files.update((name, (path, None)) for name, path in _generated(generated, folder).items())
    return files


def _flavor(root: Path, path: Path) -> str | None:
    """Return the experimental flavor a corpus file is read as, or None to detect its flavor.

    It is the name of the nearest folder that names one, from the file's
    folder up to the corpus folder ``root``.
    """
    folders = (root.resolve().name, *path.relative_to(root).parent.parts)
    return next((name for name in reversed(folders) if name in EXPERIMENTAL_FLAVORS), None)


def _reference(path: Path, flavor: str | None = None) -> Iterator[GraphChunk]:
    """Read a file as the reference: lxml's IR, in one chunk; its flavor detected when None."""
    return ir.parse(
        path, flavor=flavor, dataset_id=path.stem, chunk_size=sys.maxsize, engine="lxml"
    )


#: A lens's reader: a file and its flavor (None to detect it) in, the dataset read back out.
type _Reader = Callable[[Path, str | None], Iterable[GraphChunk]]


def _readers(lenses: Sequence[str], postgres_uri: str | None = None) -> dict[str, _Reader]:
    """Return a reader per lens name, in order, for :func:`run`."""
    known: dict[str, _Reader] = {
        "ir": _read_ir,
        "neo4j": lambda path, flavor: _read_neo4j(path, settings=Settings(), flavor=flavor),
        "rdf": _read_rdf,
        "networkx": _read_networkx,
        "pandas": _read_pandas,
        "oxigraph": _read_oxigraph,
        "postgres": lambda path, flavor: _read_postgres(path, uri=uri, flavor=flavor),
        "duckdb": _read_duckdb,
    }
    unknown = sorted(set(lenses) - known.keys())
    if unknown:
        raise ValueError(f"Unknown lens {', '.join(unknown)}; expected one of {', '.join(LENSES)}")
    uri = postgres_server(postgres_uri) if "postgres" in lenses else ""
    return {name: known[name] for name in list(lenses) or default_lenses()}


def postgres_server(uri: str | None) -> str:
    """Return the PostgreSQL server of the ``postgres`` lens.

    Args:
        uri: The server given, if any.

    Returns:
        ``uri``, or else what ``DDIGRAPH_POSTGRES_URI`` holds.

    Raises:
        ValueError: If neither names a server.
    """
    found = uri or os.environ.get(POSTGRES_URI_VARIABLE)
    if not found:
        raise ValueError(
            f"The postgres lens needs a PostgreSQL server: give --postgres-uri, or set "
            f"{POSTGRES_URI_VARIABLE}"
        )
    return found


def _write(lens: Lens, path: Path, flavor: str | None) -> None:
    """Write a file's IR, read by lxml, to a lens, :data:`IR_LENS_CHUNK_SIZE` nodes per chunk."""
    chunks = ir.parse(
        path, flavor=flavor, dataset_id=path.stem, chunk_size=IR_LENS_CHUNK_SIZE, engine="lxml"
    )
    lens.write(chunks, dataset_id=path.stem)


def _through(lens: Lens, path: Path, flavor: str | None) -> list[GraphChunk]:
    """Write a file's IR to a lens and read its dataset back."""
    _write(lens, path, flavor)
    return list(lens.read(dataset_id=path.stem))


def _read_ir(path: Path, flavor: str | None = None) -> list[GraphChunk]:
    """The ``ir`` lens: a file through the reference lens."""
    return list(_lens_ir(path, flavor).read(dataset_id=path.stem))


def _lens_ir(path: Path, flavor: str | None = None) -> MemoryLens:
    """Return the reference lens, written a file."""
    lens = MemoryLens()
    _write(lens, path, flavor)
    return lens


def _read_rdf(path: Path, flavor: str | None = None) -> list[GraphChunk]:
    """The ``rdf`` lens: a file through RDF, a Turtle file, and a fresh lens."""
    return list(_lens_rdf(path, flavor).read(dataset_id=path.stem))


def _lens_rdf(path: Path, flavor: str | None = None) -> RDFLens:
    """Return an RDF lens over the graph of a Turtle file an RDF lens wrote a file to."""
    from rdflib import Graph

    from ddigraph.lens.rdf import RDFLens

    lens = RDFLens()
    _write(lens, path, flavor)
    turtle = lens.graph.serialize(format="turtle")
    return RDFLens(Graph().parse(data=turtle, format="turtle"))


def _read_networkx(path: Path, flavor: str | None = None) -> list[GraphChunk]:
    """The ``networkx`` lens."""
    from ddigraph.lens.networkx import NetworkXLens

    return _through(NetworkXLens(), path, flavor)


def _read_pandas(path: Path, flavor: str | None = None) -> list[GraphChunk]:
    """The ``pandas`` lens."""
    from ddigraph.lens.pandas import PandasLens

    return _through(PandasLens(), path, flavor)


def _read_oxigraph(path: Path, flavor: str | None = None) -> list[GraphChunk]:
    """The ``oxigraph`` lens, on a new store in memory."""
    return list(_lens_oxigraph(path, flavor).read(dataset_id=path.stem))


def _lens_oxigraph(path: Path, flavor: str | None = None) -> OxigraphLens:
    """Return an Oxigraph lens on a new store in memory, written a file."""
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()
    _write(lens, path, flavor)
    return lens


def _read_postgres(path: Path, *, uri: str, flavor: str | None = None) -> list[GraphChunk]:
    """The ``postgres`` lens, on tables made anew.

    **This drops the SQL lens's tables** in the database ``uri`` names, makes
    them again, writes the file and reads its dataset back.
    """
    with _lens_postgres(path, uri=uri, flavor=flavor) as lens:
        return list(lens.read(dataset_id=path.stem))


@contextlib.contextmanager
def _lens_postgres(path: Path, *, uri: str, flavor: str | None = None) -> Iterator[SQLLens]:
    """Give a SQL lens on PostgreSQL, written a file, while its connection is open.

    **This drops the SQL lens's tables** in the database ``uri`` names first.
    """
    import psycopg

    from ddigraph.lens.sql import TABLES, SQLLens

    with psycopg.connect(uri, autocommit=True) as connection:
        for table in TABLES:
            connection.execute(f"DROP TABLE IF EXISTS {table}")
        lens = SQLLens(connection)
        _write(lens, path, flavor)
        yield lens


def _read_duckdb(path: Path, flavor: str | None = None) -> list[GraphChunk]:
    """The ``duckdb`` lens, on a new database in memory."""
    with _lens_duckdb(path, flavor) as lens:
        return list(lens.read(dataset_id=path.stem))


@contextlib.contextmanager
def _lens_duckdb(
    path: Path, flavor: str | None = None, *, extension_directory: Path | None = None
) -> Iterator[SQLLens]:
    """Give a SQL lens on a new DuckDB database in memory, written a file, while it is open.

    ``extension_directory`` is where the connection finds its extensions; None
    for DuckDB's own folder.
    """
    import duckdb

    from ddigraph.lens.sql import SQLLens

    config: dict[str, str | bool | int | float | list[str]] = {}
    if extension_directory is not None:
        config["extension_directory"] = str(extension_directory)
    with duckdb.connect(config=config) as connection:
        lens = SQLLens(connection)
        _write(lens, path, flavor)
        yield lens


def _read_neo4j(path: Path, *, settings: Settings, flavor: str | None = None) -> list[GraphChunk]:
    """The ``neo4j`` lens, on an emptied database.

    **This deletes every node in the database** ``settings`` names, runs the
    lens's DDL, writes the file and reads its dataset back.
    """
    with _lens_neo4j(path, settings=settings, flavor=flavor) as lens:
        return list(lens.read(dataset_id=path.stem))


@contextlib.contextmanager
def _lens_neo4j(
    path: Path, *, settings: Settings, flavor: str | None = None
) -> Iterator[Neo4jLens]:
    """Give a Neo4j lens, written a file, while its driver is open.

    **This deletes every node in the database** ``settings`` names, and runs
    the lens's DDL, before it writes the file.
    """
    from neo4j import GraphDatabase

    from ddigraph.lens.neo4j import Neo4jLens

    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        database = settings.neo4j_database
        driver.execute_query("MATCH (n) DETACH DELETE n", database_=database)
        lens = Neo4jLens(driver, database=database)
        for statement in lens.ddl():
            driver.execute_query(statement, database_=database)
        _write(lens, path, flavor)
        yield lens


#: What one engine gave for a file: its chunks and report, or the error it raised.
type _Read = tuple[list[GraphChunk], ParseReport] | Exception


def _engine_read(
    engine: ir.Engine,
    path: Path,
    flavor: str | None,
    resolve: ir.Resolve,
    chunk_size: int,
    *,
    strict: bool = False,
) -> _Read:
    """Read a file with one engine, as it reads by default.

    ``strict`` reads it without recovering from syntax errors, and with the
    size limits lifted (``huge_tree``).
    """
    report = ParseReport()
    try:
        chunks = list(
            ir.parse(
                path,
                flavor=flavor,
                dataset_id=path.stem,
                chunk_size=chunk_size,
                recover=not strict,
                huge_tree=strict,
                resolve=resolve,
                report=report,
                engine=engine,
            )
        )
    except Exception as exc:  # noqa: BLE001 - the engines must raise alike, so an error is a result too
        return exc
    return chunks, report


def _engine_diff(expected: _Read, actual: _Read, chunk_size: int) -> Iterator[Difference]:
    """List how what the rust engine gave differs from what the lxml engine gave."""
    if isinstance(expected, Exception) or isinstance(actual, Exception):
        if type(expected) is not type(actual) or str(expected) != str(actual):
            detail = f"expected {_outcome(expected)}, got {_outcome(actual)}"
            yield Difference("lens_error", "rust", detail)
        return
    (want, want_report), (got, got_report) = expected, actual
    try:
        differences = diff(canonical(want), canonical(got))
    except ValueError as exc:
        yield Difference("lens_error", "rust", f"ValueError: {exc}")
        return
    yield from differences
    if not differences and not _same(want, got):
        pairs = enumerate(zip(want, got, strict=False))
        first = next((n for n, (w, g) in pairs if not _same(w, g)), min(len(want), len(got)))
        detail = f"at chunk size {chunk_size}, the same graph in other chunks or another order"
        yield Difference("chunk_order", f"chunk {first}", detail)
    for field in ParseReport.__struct_fields__:
        want_value, got_value = getattr(want_report, field), getattr(got_report, field)
        if not _same(want_value, got_value):
            detail = f"expected {want_value!r}, got {got_value!r}"
            yield Difference("parse_report", field, detail)


def _outcome(read: _Read) -> str:
    """Describe what an engine gave, for a ``lens_error``: its error, or chunks."""
    if isinstance(read, Exception):
        return f"{type(read).__name__}: {read}"
    return "chunks"


def _difference_order(difference: Difference) -> tuple[int, str, str]:
    """Sort key for differences: by kind, in :data:`KINDS` order, then key and detail."""
    return (KINDS.index(difference.kind), difference.key, difference.detail)


def _installed(lens: str) -> bool:
    """Return whether every library a lens needs can be imported."""
    libraries = _EXTRA_LIBRARIES.get(lens, ())
    return all(importlib.util.find_spec(library) is not None for library in libraries)


def _generated(count: int, folder: Path) -> dict[str, Path]:
    """Write ``count`` generated documents into ``folder``, by report name.

    The flavors take turns: Codebook, DDI-L, DDI-CDI (in the XSD dialect,
    which :func:`ddigraph.ir.parse` reads). Hypothesis draws them
    with a fixed seed and without the literals of loaded modules (see
    :func:`_draw`), so every run checks the same documents, whatever else
    changed in the source tree. Another Python version (its Unicode tables)
    or another Hypothesis version can still draw other documents.

    Raises:
        RuntimeError: If ``ddigraph.testing`` or its strategies are missing,
            or Hypothesis has moved the private API :func:`_draw` uses.
    """
    if count <= 0:
        return {}
    try:
        from ddigraph import testing

        strategies = {
            "codebook": testing.codebooks(),
            "lifecycle": testing.fragment_instances(),
            "cdi": testing.cdi_wrappers(),
        }
    except (ImportError, AttributeError) as exc:
        raise RuntimeError(
            "Generating documents needs the strategies in ddigraph.testing, and "
            f"Hypothesis, which the dev extra installs: {exc}"
        ) from exc

    files: dict[str, Path] = {}
    for turn, (flavor, strategy) in enumerate(strategies.items()):
        share = (count - turn + 2) // 3
        for number, document in enumerate(_draw(strategy, share), start=1):
            path = folder / f"{flavor}-{number:04d}.xml"
            path.write_text(document, encoding="utf-8")
            files[f"generated/{path.name}"] = path
    return files


def _draw(strategy: SearchStrategy[str], count: int) -> list[str]:
    """Draw up to ``count`` examples from a strategy, the same ones every run.

    Hypothesis also draws, now and then, the short literals of every loaded
    module outside site-packages, so one new string anywhere in ``src``
    would change the documents. Its private ``_get_local_constants`` is
    replaced by an empty pool while the examples are drawn, and its cache of
    pools is cleared before and after.

    Raises:
        RuntimeError: If this Hypothesis version has moved that private API.
    """
    from hypothesis import HealthCheck, Phase, given, settings

    drawn: list[str] = []
    if count <= 0:
        return drawn

    @settings(
        max_examples=count,
        database=None,
        derandomize=True,
        deadline=None,
        phases=[Phase.generate],
        suppress_health_check=list(HealthCheck),
    )
    @given(strategy)
    def collect(example: str) -> None:
        drawn.append(example)

    try:
        from hypothesis.internal.conjecture import providers
        from hypothesis.internal.constants_ast import Constants

        pools = providers.CONSTANTS_CACHE.cache
        no_local_constants = mock.patch.object(providers, "_get_local_constants", Constants)
        no_local_constants.start()
    except (ImportError, AttributeError) as exc:
        raise RuntimeError(
            f"This Hypothesis version cannot draw the same documents every run: {exc}"
        ) from exc
    pools.clear()
    try:
        collect()
    finally:
        no_local_constants.stop()
        pools.clear()
    return drawn


def _keep[K, T](seen: dict[K, T], key: K, item: T, what: str) -> None:
    """Record ``item`` under ``key``; a repeat must have the same content."""
    first = seen.setdefault(key, item)
    if first is not item and not _same(first, item):
        raise ValueError(f"The stream has two different versions of {what}")


def _sorted(properties: Mapping[str, Value]) -> dict[str, Value]:
    """Return the properties with their names in sorted order."""
    return dict(sorted(properties.items()))


def _edge_id(rel: Relationship) -> _EdgeId:
    """Return a relationship's identity."""
    return (rel.start, rel.type, rel.end, rel.ordinal)


def _edge_order(edge: _EdgeId) -> tuple[str, str, str, bool, int]:
    """Sort key for an identity: an unordered edge before its ordered ones."""
    start, type_, end, ordinal = edge
    return (start, type_, end, ordinal is not None, ordinal or 0)


def _edge_text(rel: Relationship) -> str:
    """Return a relationship's identity as text: ``(start)-[:TYPE #n]->(end)``."""
    ordinal = "" if rel.ordinal is None else f" #{rel.ordinal}"
    return f"({rel.start})-[:{rel.type}{ordinal}]->({rel.end})"


def _changes(
    want: Node | Relationship, got: Node | Relationship, fields: Sequence[str]
) -> Iterator[str]:
    """Describe each field and property that differs between two versions."""
    for field in fields:
        expected, actual = getattr(want, field), getattr(got, field)
        if not _same(expected, actual):
            yield f"{field}: expected {expected!r}, got {actual!r}"
    for name in sorted(want.properties.keys() | got.properties.keys()):
        expected, actual = want.properties.get(name), got.properties.get(name)
        if not _same(expected, actual):
            yield f"property {name!r}: expected {_shown(expected)}, got {_shown(actual)}"


def _same(first: object, second: object) -> bool:
    """Return whether two values are equal and of the same types, all the way down.

    ``1``, ``1.0`` and ``True`` are three values here, and NaN equals NaN.
    """
    if type(first) is not type(second):
        return False
    if isinstance(first, msgspec.Struct) and isinstance(second, msgspec.Struct):
        return _same(msgspec.structs.astuple(first), msgspec.structs.astuple(second))
    if isinstance(first, (list, tuple)) and isinstance(second, (list, tuple)):
        return len(first) == len(second) and all(map(_same, first, second))
    if isinstance(first, dict) and isinstance(second, dict):
        return first.keys() == second.keys() and all(_same(first[k], second[k]) for k in first)
    if isinstance(first, float) and isinstance(second, float):
        return first == second or (math.isnan(first) and math.isnan(second))
    return bool(first == second)


def _shown(value: Value | None) -> str:
    """Return a value for a report: its repr, or ``nothing`` when absent."""
    return "nothing" if value is None else repr(value)


__all__ = [
    "ENGINE_CHUNK_SIZES",
    "ENGINE_RESOLVES",
    "IR_LENS_CHUNK_SIZE",
    "KINDS",
    "LENSES",
    "POSTGRES_URI_VARIABLE",
    "Canonical",
    "Difference",
    "EngineRun",
    "canonical",
    "default_lenses",
    "diff",
    "postgres_server",
    "run",
    "run_engine",
]
