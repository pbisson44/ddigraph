"""CRUD-simple public API for ``ddigraph``.

The four functions below cover the 90 % case. A load reads the file with
:func:`ddigraph.ir.parse` (an RDF file with
:func:`ddigraph.rdf.reader.read_graph`) and writes the stream with
:class:`ddigraph.lens.neo4j.Neo4jLens`; :func:`bootstrap` runs the lens's
DDL. Power users can drive those two directly; this module spares ordinary
callers from building drivers and lenses themselves.

Typical usage::

    import ddigraph

    # Bootstrap the target's schema once.
    ddigraph.bootstrap(target="bolt://localhost:7687")

    # Stream a DDI file into the target. Format auto-detected.
    result = ddigraph.load("survey.xml", target="bolt://localhost:7687")
    print(result.nodes_written, "nodes,", result.relationships_written, "relationships")

Connection credentials default to the env-driven
:class:`~ddigraph.config.Settings` model when ``target`` is omitted, so
the existing ``DDIGRAPH_NEO4J_*`` (or legacy ``NEO4J_*``) variables
continue to work.

With ``Settings.use_store``, a load writes the file as its dataset's next
generation in the store (:mod:`ddigraph.store`), and brings Neo4j to it by
applying the delta from the generation the database holds, which the
dataset's ``:DDILoad`` marker names.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import chain
from pathlib import Path
from time import perf_counter
from typing import Literal, cast

from neo4j import Driver, GraphDatabase

from ddigraph import ir
from ddigraph.config import Settings, driver_kwargs
from ddigraph.graph.bootstrap import bootstrap_schema
from ddigraph.ir.detect import detect_ddi_format, normalize_dataset_id
from ddigraph.ir.model import Conflict, GraphChunk, ParseReport, Provenance
from ddigraph.lens import WriteResult
from ddigraph.lens.neo4j import ApplyResult, Marker, Neo4jLens
from ddigraph.logging import get_logger
from ddigraph.paths import default_dataset_id
from ddigraph.store import Store
from ddigraph.utils.parsing import recovered_errors_unlogged

logger = get_logger(__name__)

#: What a dry run logs, and what ``ddigraph load --dry-run`` prints.
DRY_RUN_MESSAGE = "DDI ingestion running in dry-run/validate-only mode; no data will be written"

#: Conflicts a strict-mode refusal names; the rest are counted.
_CONFLICTS_SHOWN = 10
#: The values of :data:`ddigraph.ir.Resolve`.
_RESOLVES = ("exact", "latest-declared", "fail")

type FlavorName = Literal["codebook", "lifecycle", "cdi", "unknown"]
#: What a load reads: a DDI flavor, or an RDF file ddigraph wrote.
type LoadFlavor = Literal["codebook", "lifecycle", "cdi", "lifecycle4", "cdi11", "rdf"]


@dataclass(slots=True)
class LoadResult:
    """Summary of a single ``ddigraph.load`` invocation.

    ``nodes_written``, ``relationships_written`` and ``stubs`` come from
    the stream the lens wrote, so a dry run reports what a load would
    write; a load through the store that applied a delta counts the
    delta's rows. ``references``, ``resolved``, ``unresolved`` and ``conflicts``
    come from reading the DDI XML. An RDF file's references were resolved
    when it was written, so for an RDF file only ``nodes_written``,
    ``relationships_written`` and ``stubs`` count: ``references`` and
    ``resolved`` are 0, and ``unresolved`` and ``conflicts`` are empty.

    Attributes:
        flavor: ``"codebook"``, ``"lifecycle"``, ``"cdi"`` or ``"rdf"``, or
            the experimental ``"lifecycle4"`` or ``"cdi11"``.
        target: The connection URL the load wrote to.
        dataset_id: The dataset the file was loaded into.
        nodes_written: Nodes written (created or updated), stubs included.
        relationships_written: Relationships written.
        stubs: Stub nodes among ``nodes_written``: each stands in for a
            reference the file does not resolve. For an RDF file, the
            stubs it holds, which stood in for such references when it
            was written.
        references: References the DDI XML file holds;
            ``references == resolved + sum(unresolved.values())``. 0 for an
            RDF file.
        resolved: References whose end was found. 0 for an RDF file.
        unresolved: References not resolved, counted by reason, such as
            ``not_in_file``. Empty for an RDF file.
        conflicts: Elements dropped because an earlier element of the file
            had the same key; the first one is kept. Empty for an RDF file.
        duration_s: Wall-clock seconds the load took.
        dry_run: True if the load ran in dry-run mode (no writes), whether
            the ``dry_run`` argument or ``Settings.dry_run`` asked for it.
        nodes_removed: Nodes the delta took out of the dataset; each one no
            other dataset holds was deleted. 0 without the store.
        relationships_removed: Relationships the delta removed; one whose
            two ends another dataset holds was kept. 0 without the store.
        generation: The store generation the file was written as, which the
            dataset's graph now is; None without the store or in a dry run.
        delta_from: The generation the database held, whose delta to
            ``generation`` was applied; None when the load wrote the whole
            generation, and without the store.
    """

    flavor: LoadFlavor
    target: str
    dataset_id: str
    nodes_written: int
    relationships_written: int
    stubs: int
    references: int
    resolved: int
    unresolved: dict[str, int]
    conflicts: list[Conflict]
    duration_s: float
    dry_run: bool
    nodes_removed: int = 0
    relationships_removed: int = 0
    generation: int | None = None
    delta_from: int | None = None


def detect(path: str | Path, *, huge_tree: bool = False) -> FlavorName:
    """Return the DDI flavor of ``path``.

    Thin typed wrapper over
    :func:`ddigraph.ir.detect.detect_ddi_format` so callers
    get a real ``Literal`` instead of a free-form string. A ``DDIInstance``
    root is ``"lifecycle"``.

    Args:
        path: The DDI XML file.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``).

    Raises:
        ValueError: If the file is empty, has no root element, or has a
            root element ddigraph does not read. The message names the
            supported roots.
    """
    raw = detect_ddi_format(path, huge_tree=huge_tree)
    if raw in ("codebook", "lifecycle", "cdi"):
        return raw  # type: ignore[return-value]
    # ``detect_ddi_format`` raises for anything else; kept for the type.
    return "unknown"


def _resolve_settings(target: str | None, settings: Settings | None) -> tuple[Settings, str]:
    """Materialise a ``Settings`` instance and the URI it points at.

    If ``settings`` is given, ``target`` overrides its ``neo4j_uri``;
    otherwise a fresh ``Settings()`` is built from environment.
    """
    base = settings or Settings()
    if target is not None:
        # pydantic models are frozen by default; rebuild via model_copy.
        base = base.model_copy(update={"neo4j_uri": target})
    return base, base.neo4j_uri


def _sync_driver(settings: Settings) -> Driver:
    """Build the sync ``Driver`` the lens writes through.

    Pool and TLS settings are applied as the CLI applies them.
    """
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
        **driver_kwargs(settings),
    )


# Re-exported under its historical private name so existing callers and
# tests keep working; the implementation moved to ``ddigraph.paths`` when
# ``ddigraph.graph.view`` needed the same derivation.
_default_dataset_id = default_dataset_id


def load(
    path: str | Path,
    *,
    target: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    dry_run: bool = False,
    replace: bool = False,
    resolve: ir.Resolve = "exact",
    settings: Settings | None = None,
    fresh: bool = False,
) -> LoadResult:
    """Load a DDI file, or an RDF file ddigraph wrote, into the configured Neo4j.

    DDI-Codebook, DDI-L and DDI-CDI files are detected and read with
    :func:`ddigraph.ir.parse`. A ``.ttl``, ``.nt``, ``.jsonld`` or ``.rdf``
    file is read with :func:`ddigraph.rdf.reader.read_graph` (the ``[rdf]``
    extra). Either stream is written with
    :class:`~ddigraph.lens.neo4j.Neo4jLens`, one transaction per chunk: of
    ``settings.chunk_size`` nodes for an XML file, and of 200 nodes for an
    RDF file, which is read whole first. An XML file is read in the memory
    ``settings.memory_limit_mb`` gives its sorts, so its size does not
    matter, by the engine ``settings.engine`` names (``DDIGRAPH_ENGINE``;
    see :func:`ddigraph.ir.parse`). Run :func:`bootstrap` once first.
    Non-Neo4j backends are not driven through ``load``; use
    :func:`ddigraph.export` or the lenses in ``ddigraph.lens``.

    With ``settings.strict_parsing`` (``DDIGRAPH_STRICT_PARSING``), XML
    syntax errors raise, and a file in which two elements claim one key is
    refused before anything is purged or written: the file is read once
    without writing, then again to write it. Without it, the first element
    with each key is kept and ``LoadResult.conflicts`` lists the others.
    ``resolve="fail"`` reads the file twice the same way, so a file it
    refuses leaves the database as it was. ``replace`` reads it twice
    too, so a file refused part-way through is refused before the purge.

    With ``settings.use_store`` (``DDIGRAPH_USE_STORE``, ``ddigraph load
    --store``), the load holds the dataset's lock in the store
    (``settings.store_dir``) and writes the file, under its absolute path,
    as the dataset's next generation; the parse and the store each get
    half of ``settings.memory_limit_mb``. The file is read once, and a file
    that strict parsing or ``resolve="fail"`` refuses is refused before
    anything is written. Then, if the dataset's ``:DDILoad`` marker names a
    generation the store still holds, the delta from it is applied
    (:meth:`Neo4jLens.apply <ddigraph.lens.neo4j.Neo4jLens.apply>`), so a
    reload removes what the file no longer holds. Otherwise, or with
    ``replace``, the dataset is purged and the whole generation written;
    with ``fresh``, written with CREATE and not purged. The marker goes
    before the first write, and comes back naming the new generation after
    the last; so a load stopped part way leaves no marker, and the next
    load, of this file or another, purges the dataset and writes its whole
    generation. A load without the store also takes the marker away. A dry
    run reads and checks the file as without the store, and writes nothing
    to the store.

    Args:
        path: Filesystem path to the DDI XML or RDF file.
        target: Neo4j URL (``bolt://...`` or ``neo4j://...``). When
            omitted the env-driven ``DDIGRAPH_NEO4J_URI`` is used.
        dataset_id: The dataset to load into, without surrounding
            whitespace. For DDI XML it defaults to the file name without its
            extension; for RDF, to the file's only dataset (a file holding
            several needs it).
        dataset_name: Human-readable dataset name, for DDI XML.
        dry_run: When True, parse and check without writing. A dry run
            also happens when ``settings.dry_run`` (``DDIGRAPH_DRY_RUN``)
            is true; either one is enough.
        replace: When True, delete the ``dataset_id`` dataset before
            loading: its nodes that no other dataset holds go, the others
            only leave it. Skipped in a dry run. Only this argument counts:
            ``settings.replace`` (``DDIGRAPH_REPLACE``) is not read.
        resolve: How a reference to a versioned DDI object finds its end:
            ``"exact"`` needs the version it names, ``"latest-declared"``
            takes the highest version of the same agency and ID in the file,
            and ``"fail"`` refuses the file, before anything is purged or
            written, if a reference ``exact`` cannot resolve. RDF files are
            already resolved.
        settings: Optional pre-built ``Settings`` instance.
        fresh: With the store, write the whole generation with CREATE, which
            is faster than merging. The database must hold no ``:DDINode``.

    Returns:
        A :class:`LoadResult` describing the load outcome.

    Raises:
        ValueError: If an RDF ``path`` is not a readable file, the DDI
            flavor cannot be detected, ``dataset_id`` is only whitespace,
            ``resolve`` is unknown, ``resolve="fail"`` meets a reference it
            cannot resolve, a strict load finds conflicts, the stream holds
            what the lens refuses, or the TLS settings cannot be honoured;
            with the store, if another process holds the dataset's lock; or
            if ``fresh`` is asked without the store, or the database holds a
            ``:DDINode``.
        OSError: If a DDI XML file cannot be opened.
        ImportError: If ``settings.engine`` is ``rust`` and
            ``ddigraph-core`` is not installed.
    """
    resolved_settings, _ = _resolve_settings(target, settings)
    with _sync_driver(resolved_settings) as driver:
        return _load(
            driver,
            path,
            settings=resolved_settings,
            flavor=None,
            dataset_id=dataset_id,
            dataset_name=dataset_name,
            dry_run=dry_run,
            replace=replace,
            resolve=resolve,
            fresh=fresh,
        )


async def aload(
    path: str | Path,
    *,
    target: str | None = None,
    dataset_id: str | None = None,
    dataset_name: str | None = None,
    dry_run: bool = False,
    replace: bool = False,
    resolve: ir.Resolve = "exact",
    settings: Settings | None = None,
    fresh: bool = False,
) -> LoadResult:
    """Async equivalent of :func:`load`: it runs ``load`` in a worker thread.

    See :func:`load` for argument details.
    """
    return await asyncio.to_thread(
        load,
        path,
        target=target,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        dry_run=dry_run,
        replace=replace,
        resolve=resolve,
        settings=settings,
        fresh=fresh,
    )


def _load(  # noqa: C901 - known debt, see the quality page
    driver: Driver,
    path: str | Path,
    *,
    settings: Settings,
    flavor: LoadFlavor | None,
    dataset_id: str | None,
    dataset_name: str | None,
    dry_run: bool,
    replace: bool,
    resolve: ir.Resolve,
    fresh: bool = False,
) -> LoadResult:
    """Load a file through ``driver``; :func:`load` with a driver and a flavor.

    Args:
        driver: The sync driver to write through.
        path: The DDI XML or RDF file.
        settings: Chunk size, memory limit, engine, strict parsing,
            ``huge_tree``, dry run, database, and the store.
        flavor: The flavor to read the file as; detected when None (RDF by
            its extension).
        dataset_id: See :func:`load`.
        dataset_name: See :func:`load`.
        dry_run: See :func:`load`.
        replace: See :func:`load`.
        resolve: See :func:`load`.
        fresh: See :func:`load`.

    Returns:
        What the load wrote.
    """
    from ddigraph.validation import is_rdf_path

    if resolve not in _RESOLVES:
        raise ValueError(f"Unknown resolve {resolve!r}; expected exact, latest-declared or fail")
    if fresh and not settings.use_store:
        raise ValueError("A fresh load writes through the store: set use_store (load --store)")
    start = perf_counter()
    dry_run = dry_run or settings.dry_run
    through_store = settings.use_store and not dry_run
    # Through the store, provenance holds the absolute path, however it is spelled.
    file = Path(path).resolve() if through_store else Path(path)
    lens = Neo4jLens(driver, database=settings.neo4j_database)
    if fresh and not lens.empty():
        raise ValueError(
            "A fresh load writes with CREATE, so the database must hold no :DDINode, "
            "and it holds some; load without --fresh"
        )
    report = ParseReport()
    if flavor is None:
        detected = (
            "rdf"
            if is_rdf_path(file)
            else detect_ddi_format(file, huge_tree=settings.xml_huge_tree)
        )
        flavor = cast(LoadFlavor, detected)
    # Each branch reads the first chunk before anything is purged: it checks
    # the root and holds the Dataset node, whose dataset_id an RDF file names.
    # The RDF lens reads the whole graph before its first chunk. Through the
    # store, an XML file is read only once the store holds the dataset's lock,
    # so a second load of the dataset is refused before it reads the file.
    if flavor == "rdf":
        from ddigraph.rdf.reader import read_graph

        wanted = normalize_dataset_id(dataset_id) if dataset_id else None
        stream = iter(read_graph(file, dataset_id=wanted))
        head = _head(stream)
        target_dataset = _dataset_of(file, head)
    else:
        xml_flavor = flavor
        target_dataset = normalize_dataset_id(dataset_id or default_dataset_id(path))
        # Through the store, the store's sorts take the other half.
        memory_limit = settings.memory_limit_mb * 2**20 // (2 if through_store else 1)

        def parse(into: ParseReport) -> Iterator[GraphChunk]:
            return ir.parse(
                file,
                flavor=xml_flavor,
                dataset_id=target_dataset,
                dataset_name=dataset_name,
                chunk_size=settings.chunk_size,
                recover=not settings.strict_parsing,
                huge_tree=settings.xml_huge_tree,
                resolve=resolve,
                report=into,
                memory_limit=memory_limit,
                engine=settings.engine,
            )

        if through_store:
            # The store reads the stream to its end before it commits, so it
            # refuses what the read below refuses, and nothing is written.
            stream = parse(report)
            if settings.strict_parsing:
                stream = _refusing_conflicts(stream, file, report)
            stream = iter(stream)
        elif settings.strict_parsing or resolve == "fail" or (replace and not dry_run):
            # A refusal must come before the purge and the first write:
            # ``fail`` raises while the stream is read, at its first
            # unresolved reference, strict parsing refuses conflicts, and
            # the spec, or a size limit, can refuse the file anywhere.
            # The read below logs the XML errors this one reads past.
            checked = ParseReport()
            with recovered_errors_unlogged():
                for _chunk in parse(checked):
                    pass
            if settings.strict_parsing:
                _refuse_conflicts(file, checked.conflicts)
        if not through_store:
            stream = iter(parse(report))
        head = [] if through_store else _head(stream)

    if dry_run:
        logger.warning(DRY_RUN_MESSAGE, extra={"dataset_id": target_dataset})
    applied = ApplyResult()  # what a delta removed, through the store
    generation: int | None = None
    delta_from: int | None = None
    if through_store:
        applied, generation, delta_from = _load_through_store(
            driver,
            chain(head, stream),
            settings=settings,
            dataset_id=target_dataset,
            fresh=fresh,
            replace=replace,
        )
        written = WriteResult(applied.nodes, applied.relationships, applied.stubs)
    elif replace and dry_run:
        logger.info(
            "Replace requested, but dry-run is active; skipping purge step",
            extra={"dataset_id": target_dataset},
        )
    elif replace:
        deleted = lens.purge(target_dataset)
        logger.info(
            "Purged dataset %s: %d nodes deleted",
            target_dataset,
            deleted,
            extra={"dataset_id": target_dataset, "nodes_deleted": deleted},
        )
    if not through_store:
        written = lens.write(chain(head, stream), dataset_id=target_dataset, dry_run=dry_run)

    if report.conflicts:
        logger.warning(
            "%d elements of %s were dropped: an earlier element had the same key",
            len(report.conflicts),
            file,
            extra={"dataset_id": target_dataset, "conflicts": len(report.conflicts)},
        )
    result = LoadResult(
        flavor=flavor,
        target=settings.neo4j_uri,
        dataset_id=target_dataset,
        nodes_written=written.nodes,
        relationships_written=written.relationships,
        stubs=written.stubs,
        references=report.references,
        resolved=report.resolved,
        unresolved=dict(report.unresolved),
        conflicts=list(report.conflicts),
        duration_s=perf_counter() - start,
        dry_run=dry_run,
        nodes_removed=applied.nodes_removed,
        relationships_removed=applied.relationships_removed,
        generation=generation,
        delta_from=delta_from,
    )
    logger.info(
        "Loaded %s into dataset %s: %d nodes (%d stubs), %d relationships",
        file,
        target_dataset,
        result.nodes_written,
        result.stubs,
        result.relationships_written,
        extra={
            "dataset_id": target_dataset,
            "flavor": flavor,
            "dry_run": dry_run,
            "duration_s": round(result.duration_s, 3),
        },
    )
    return result


def _load_through_store(
    driver: Driver,
    stream: Iterator[GraphChunk],
    *,
    settings: Settings,
    dataset_id: str,
    fresh: bool,
    replace: bool,
) -> tuple[ApplyResult, int, int | None]:
    """Write a stream as the dataset's next store generation, and bring Neo4j to it.

    The dataset's lock is held throughout. The delta from the generation
    the ``:DDILoad`` marker names is applied when the store holds that
    generation as the marker describes it (its ``created`` time and key
    scheme). Otherwise the dataset is purged, unless ``fresh``, and the
    whole generation written. The marker goes before the first write and
    comes back, naming the new generation, after the last.

    Returns:
        What Neo4j was given, the new generation, and the generation the
        delta came from; None when the whole generation was written.
    """
    store = Store(settings.store_dir)
    lens = Neo4jLens(driver, database=settings.neo4j_database, batch_size=settings.chunk_size)
    with store.lock(dataset_id):
        number = store.write(dataset_id, stream, memory_limit=settings.memory_limit_mb * 2**20 // 2)
        generations = {found.number: found for found in store.generations(dataset_id)}
        new = generations[number]
        marker = None if fresh or replace else lens.marker(dataset_id)
        old = None if marker is None else generations.get(marker.generation)
        # Until the marker moves, the graph may hold part of the new generation, so a load
        # stopped part way leaves no marker, and the next one writes the whole generation.
        lens.drop_marker(dataset_id)
        delta_from = None
        if old is not None and marker == Marker(old.number, new.key_scheme, old.created):
            delta_from = old.number
            delta = store.diff_rows(dataset_id, old.number, number)
            applied = lens.apply(delta, dataset_id=dataset_id)
        else:
            if not fresh:
                lens.purge(dataset_id)
            whole = store.changes(dataset_id, 0, number)
            applied = lens.apply(whole, dataset_id=dataset_id, create=fresh)
        lens.move_marker(dataset_id, Marker(number, new.key_scheme, new.created))
    logger.info(
        "Wrote generation %d of dataset %s to Neo4j, %s: %d nodes removed, %d relationships "
        "removed",
        number,
        dataset_id,
        "whole" if delta_from is None else f"as the delta from generation {delta_from}",
        applied.nodes_removed,
        applied.relationships_removed,
        extra={"dataset_id": dataset_id, "generation": number, "delta_from": delta_from},
    )
    return applied, number, delta_from


def _refusing_conflicts(
    stream: Iterator[GraphChunk], file: Path, report: ParseReport
) -> Iterator[GraphChunk]:
    """Yield a stream, then refuse the file if its read found conflicts.

    Raises:
        ValueError: Once the stream ends, as :func:`_refuse_conflicts` does.
    """
    yield from stream
    _refuse_conflicts(file, report.conflicts)


def _head(stream: Iterator[GraphChunk]) -> list[GraphChunk]:
    """Return a stream's first chunk, as a list that is empty when there is none."""
    first = next(stream, None)
    return [] if first is None else [first]


def _refuse_conflicts(file: Path, conflicts: list[Conflict]) -> None:
    """Refuse a file in which two elements claim one key.

    Args:
        file: The file, for the message.
        conflicts: The file's conflicts, from a read that wrote nothing.

    Raises:
        ValueError: Naming the conflicts, when there are any.
    """
    if not conflicts:
        return
    shown = "; ".join(
        f"{conflict.label} {conflict.key} at {_line(conflict.dropped)} "
        f"(the one at {_line(conflict.kept)} is kept)"
        for conflict in conflicts[:_CONFLICTS_SHOWN]
    )
    more = len(conflicts) - _CONFLICTS_SHOWN
    rest = f" (and {more} more)" if more > 0 else ""
    raise ValueError(
        f"{file}: {len(conflicts)} elements claim the key of an earlier element: "
        f"{shown}{rest}. Strict parsing refuses the file before anything is written; "
        "without it, the first element with each key is kept and the others are skipped."
    )


def _line(provenance: Provenance | None) -> str:
    """Return where an element is, as a conflict message says it."""
    if provenance is None or provenance.line is None:
        return "an unknown line"
    return f"line {provenance.line}"


def _dataset_of(file: Path, head: list[GraphChunk]) -> str:
    """Return the dataset an RDF stream holds, from its Dataset node.

    Raises:
        ValueError: If the stream does not start with a Dataset node.
    """
    nodes = head[0].nodes if head else []
    value = nodes[0].properties.get("dataset_id") if nodes else None
    if not isinstance(value, str):
        raise ValueError(f"{file}: the RDF stream does not start with a Dataset node")
    return value


def bootstrap(
    *,
    target: str | None = None,
    drop_legacy: bool = False,
    dry_run: bool = False,
    settings: Settings | None = None,
) -> list[str]:
    """Create the key constraint and the indexes the Neo4j lens needs.

    The statements are :meth:`Neo4jLens.ddl() <ddigraph.lens.neo4j.Neo4jLens.ddl>`,
    each ``IF NOT EXISTS``, so running this again changes nothing. A
    database that ddigraph 0.5 bootstrapped holds constraints that make a
    second dataset's load fail, such as ``Concept.name IS UNIQUE``: run it
    once with ``drop_legacy=True`` (after a ``dry_run``) to drop them.

    Args:
        target: Neo4j URL. Defaults to env-driven settings.
        drop_legacy: First drop every constraint and index whose name does
            not start with ``ddigraph_``, except the ``LOOKUP`` indexes.
            That includes any index you created yourself.
        dry_run: Run nothing, and return the statements that would run.
        settings: Optional pre-built ``Settings`` instance. Its
            ``transaction_timeout`` applies to each statement.

    Returns:
        The statements, in the order they run (or would run): the drops,
        then the DDL.

    Raises:
        PermissionError: If the Neo4j user lacks schema privileges.
    """
    resolved_settings, _ = _resolve_settings(target, settings)
    with _sync_driver(resolved_settings) as driver:
        return bootstrap_schema(
            driver,
            database=resolved_settings.neo4j_database,
            drop_legacy=drop_legacy,
            dry_run=dry_run,
            transaction_timeout=resolved_settings.transaction_timeout,
        )


async def abootstrap(
    *,
    target: str | None = None,
    drop_legacy: bool = False,
    dry_run: bool = False,
    settings: Settings | None = None,
) -> list[str]:
    """Async equivalent of :func:`bootstrap`: it runs ``bootstrap`` in a worker thread."""
    return await asyncio.to_thread(
        bootstrap, target=target, drop_legacy=drop_legacy, dry_run=dry_run, settings=settings
    )


__all__ = [
    "DRY_RUN_MESSAGE",
    "FlavorName",
    "LoadFlavor",
    "LoadResult",
    "abootstrap",
    "aload",
    "bootstrap",
    "detect",
    "load",
]
