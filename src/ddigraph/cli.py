"""Command-line entrypoints for ddigraph."""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import errno
import importlib
import os
import sys
import tomllib
from collections import Counter
from collections.abc import Iterator, Sequence
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import msgspec
import orjson
from lxml import etree  # type: ignore[import-untyped,unused-ignore]
from pydantic import ValidationError

from ddigraph.config import Settings, driver_kwargs, resolve_credentials_source
from ddigraph.exporter import FORMATS as export_formats, RDF_FORMATS as rdf_formats
from ddigraph.ir.detect import EXPERIMENTAL_FLAVORS, detect_ddi_format, normalize_dataset_id
from ddigraph.logging import configure_logging, get_logger
from ddigraph.paths import validate_readable_xml_path
from ddigraph.previewer import FORMATS as preview_formats
from ddigraph.rdf.shacl import FLAVORS as shacl_flavors

if TYPE_CHECKING:
    from neo4j import Driver

    from ddigraph.ir.model import GraphChunk, ParseReport
    from ddigraph.rdf.dcat_ap import Record
    from ddigraph.validation import ShapesResult

logger = get_logger(__name__)


def _resolve_xml_path(raw_path: str) -> str:
    """Validate that a user-supplied XML path points to a readable file.

    Args:
        raw_path: Path string as entered on the command line.

    Returns:
        The validated absolute path as a string.

    Raises:
        argparse.ArgumentTypeError: If the path is missing, unreadable, or
            does not look like an XML file.
    """
    try:
        return str(validate_readable_xml_path(raw_path))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _resolve_dataset_id(raw_dataset_id: str) -> str:
    """Normalize a user-supplied dataset identifier.

    Args:
        raw_dataset_id: Dataset ID as entered on the command line.

    Returns:
        The normalized dataset identifier.

    Raises:
        argparse.ArgumentTypeError: If the identifier is empty or malformed.
    """
    try:
        return normalize_dataset_id(raw_dataset_id)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _driver_kwargs(settings: Settings) -> dict[str, Any]:
    """Build common keyword arguments for Neo4j driver construction.

    Wraps :func:`ddigraph.config.driver_kwargs`, which maps the TLS
    settings onto what the driver accepts, whether they came from a flag,
    ``--tune``, ``--config``, the environment or a ``.env`` file.

    Raises:
        SystemExit: If the TLS settings cannot be honoured; the message
            says which setting is wrong.
    """
    try:
        return driver_kwargs(settings)
    except ValueError as exc:
        raise SystemExit(f"TLS settings: {exc}") from exc


def _create_driver(settings: Settings) -> Driver:
    """Create the sync Neo4j driver a load or a bootstrap writes through."""
    from neo4j import GraphDatabase

    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
        **_driver_kwargs(settings),
    )


def _add_connection_options(parser: argparse.ArgumentParser) -> None:
    """Attach Neo4j connection flags to a parser."""
    parser.add_argument("--neo4j-uri", dest="neo4j_uri", help="Neo4j bolt URI")
    parser.add_argument("--neo4j-user", dest="neo4j_user", help="Neo4j username")
    parser.add_argument(
        "--neo4j-password",
        dest="neo4j_password",
        help="Neo4j password (plain-text string)",
    )
    parser.add_argument(
        "--neo4j-database",
        dest="neo4j_database",
        help="Neo4j database name to target",
    )
    parser.add_argument(
        "--max-connection-pool-size",
        type=int,
        dest="max_connection_pool_size",
        help="Maximum pooled connections used by the Neo4j driver",
    )
    parser.add_argument(
        "--connection-timeout",
        type=float,
        dest="connection_timeout",
        help="Seconds to wait when opening a new Neo4j connection",
    )
    parser.add_argument(
        "--max-connection-lifetime",
        type=float,
        dest="max_connection_lifetime",
        help="Seconds to keep pooled Neo4j connections alive before recycling",
    )
    parser.add_argument(
        "--session-timeout",
        type=float,
        dest="session_timeout",
        help="Deprecated: has no effect (use --transaction-timeout)",
    )
    parser.add_argument(
        "--transaction-timeout",
        type=float,
        dest="transaction_timeout",
        help="Server-side timeout in seconds for each statement of a bootstrap",
    )
    parser.add_argument(
        "--encrypted",
        dest="encrypted",
        default=None,
        action=argparse.BooleanOptionalAction,
        help="Require encrypted (TLS) connections to Neo4j",
    )
    parser.add_argument(
        "--verify-hostname",
        dest="verify_hostname",
        default=None,
        action=argparse.BooleanOptionalAction,
        help="Verify the Neo4j server hostname in TLS certificates",
    )
    parser.add_argument(
        "--trusted-certificates",
        dest="trusted_certificates",
        help=(
            "Trust policy: TRUST_ALL_CERTIFICATES, TRUST_SYSTEM_CA_SIGNED_CERTIFICATES "
            "or TRUST_CUSTOM_CA_SIGNED_CERTIFICATES (needs --encrypted; not with +s/+ssc URIs)"
        ),
    )
    parser.add_argument(
        "--trusted-certificates-file",
        dest="trusted_certificates_file",
        help="PEM file of CA certificates to trust (needs --encrypted; not with +s/+ssc URIs)",
    )


def _add_memory_limit(parser: argparse.ArgumentParser) -> None:
    """Attach ``--memory-limit``, which sets ``Settings.memory_limit_mb``."""
    parser.add_argument(
        "--memory-limit",
        type=int,
        dest="memory_limit_mb",
        metavar="MB",
        help="Memory a read may use for sorting, in MB (default: 256, at least 16)",
    )


def _add_engine(parser: argparse.ArgumentParser) -> None:
    """Attach ``--engine``, which sets ``Settings.engine``."""
    parser.add_argument(
        "--engine",
        choices=["auto", "lxml", "rust"],
        help=(
            "Which code reads a DDI XML file: auto (the default) reads with rust, the compiled "
            "engine of ddigraph-core, where it is installed and the file fits --memory-limit, "
            "and with lxml otherwise or for a file rust refuses; lxml or rust forces one"
        ),
    )


def _add_ingestion_tuning(parser: argparse.ArgumentParser) -> None:
    """Attach the flags that tune a load."""
    parser.add_argument(
        "--chunk-size",
        type=int,
        dest="chunk_size",
        help="Nodes per chunk; each chunk is written in one transaction",
    )
    _add_memory_limit(parser)
    _add_engine(parser)
    parser.add_argument(
        "--strict-parsing",
        dest="strict_parsing",
        default=None,
        action=argparse.BooleanOptionalAction,
        help=(
            "Raise on XML syntax errors instead of recovering, and refuse a file in which "
            "two elements claim one key before anything is written"
        ),
    )
    parser.add_argument(
        "--dry-run",
        "--validate-only",
        dest="dry_run",
        default=None,
        action=argparse.BooleanOptionalAction,
        help="Parse and validate without writing to Neo4j",
    )
    parser.add_argument(
        "--replace",
        dest="replace",
        default=None,
        action=argparse.BooleanOptionalAction,
        help=(
            "Delete the --dataset-id dataset before loading, for every format (skipped "
            "during dry-run). A node that another dataset also holds is kept for it"
        ),
    )
    parser.add_argument(
        "--resolve",
        dest="resolve",
        choices=["exact", "latest-declared", "fail"],
        default="exact",
        help=(
            "How a reference to a versioned DDI object finds its end: exact (the version it "
            "names), latest-declared (the highest version of the same agency and ID in the "
            "file), or fail (refuse the file, writing and purging nothing, if a reference "
            "exact cannot resolve). Default: exact"
        ),
    )
    parser.add_argument(
        "--log-level",
        dest="log_level",
        help="Logging verbosity (e.g. DEBUG, INFO, WARNING)",
    )


def _tuning_overrides(args: argparse.Namespace) -> dict[str, object]:
    """Collect ``Settings`` overrides from ``--config`` then ``--tune``.

    The collapsed power-user surface: any ``Settings`` field can be set
    without a dedicated flag. ``--config FILE`` is a flat TOML table of
    field/value pairs; ``--tune KEY=VALUE`` (repeatable) overrides it.
    Both sit *below* the explicit per-flag options, which the caller
    applies last. An unknown key is a hard error so a typo fails fast
    instead of being silently dropped.
    """
    valid = set(Settings.model_fields)
    layered: dict[str, object] = {}

    config_file = getattr(args, "config_file", None)
    if config_file is not None:
        try:
            with open(config_file, "rb") as handle:
                data = tomllib.load(handle)
        except OSError as exc:
            raise SystemExit(f"--config: cannot read {config_file}: {exc}") from exc
        except tomllib.TOMLDecodeError as exc:
            raise SystemExit(f"--config: invalid TOML in {config_file}: {exc}") from exc
        for key, value in data.items():
            if key not in valid:
                raise SystemExit(f"--config: unknown setting {key!r} in {config_file}")
            layered[key] = value

    for item in getattr(args, "tune", None) or []:
        key, sep, value = item.partition("=")
        key = key.strip()
        if not sep or not key:
            raise SystemExit(f"--tune expects KEY=VALUE, got {item!r}")
        if key not in valid:
            raise SystemExit(f"--tune: unknown setting {key!r}")
        layered[key] = value

    return layered


def _settings_from_args(args: argparse.Namespace) -> Settings:
    """Merge CLI overrides into the pydantic Settings model.

    Precedence (highest first): explicit per-flag options, ``--tune``,
    ``--config`` file, environment / ``.env``, model defaults.
    """
    explicit = {
        field: value
        for field in (
            "neo4j_uri",
            "neo4j_user",
            "neo4j_password",
            "neo4j_database",
            "max_connection_pool_size",
            "connection_timeout",
            "max_connection_lifetime",
            "session_timeout",
            "transaction_timeout",
            "encrypted",
            "verify_hostname",
            "trusted_certificates",
            "trusted_certificates_file",
            "chunk_size",
            "memory_limit_mb",
            "engine",
            "store_dir",
            "strict_parsing",
            "dry_run",
            "replace",
            "log_level",
        )
        if (value := getattr(args, field, None)) is not None
    }
    # ``load --store [DIR]``: True alone, or the folder.
    store = getattr(args, "load_store", None)
    if store is not None:
        explicit["use_store"] = True
        if isinstance(store, Path):
            explicit["store_dir"] = store
    # Explicit per-flag options win over the --config/--tune layer.
    merged = {**_tuning_overrides(args), **explicit}
    return Settings(**merged)


def _bootstrap_command(args: argparse.Namespace, settings: Settings) -> None:
    """Create the lens's constraint and indexes, after dropping the legacy schema if asked.

    A dry run prints every statement it would run. A real run prints the
    drops it ran, if any, then a summary.
    """
    from ddigraph.graph.bootstrap import bootstrap_schema

    drop_legacy = getattr(args, "drop_legacy", False)
    dry_run = getattr(args, "dry_run", False)
    driver = _create_driver(settings)
    try:
        statements = bootstrap_schema(
            driver,
            database=settings.neo4j_database,
            drop_legacy=drop_legacy,
            dry_run=dry_run,
            transaction_timeout=settings.transaction_timeout,
        )
    finally:
        driver.close()

    drops = [statement for statement in statements if statement.startswith("DROP ")]
    for statement in statements if dry_run else drops:
        print(f"{statement};")
    database = settings.neo4j_database
    if dry_run:
        print(
            f"Dry run: {len(statements)} statements ({len(drops)} drops) would run on "
            f"database '{database}'; none ran"
        )
        return
    logger.info("Schema ensured", extra={"database": database, "dropped": len(drops)})
    dropped = f"; dropped {len(drops)} legacy constraints and indexes" if drop_legacy else ""
    print(f"Schema ensured for database '{database}'{dropped}")


def _detect_load_format(path: str, *, huge_tree: bool = False) -> str:
    """Return the format ``load`` should use for a path.

    RDF is recognised by extension rather than by sniffing: ``detect_ddi_format``
    reads the file as XML, and while RDF/XML would parse, Turtle and JSON-LD
    would not, so the three serialisations would disagree about the same graph.

    Args:
        path: The input file path.
        huge_tree: Lift libxml2's size limits (``Settings.xml_huge_tree``).

    Returns:
        ``"rdf"``, or the DDI flavor reported by ``detect_ddi_format``.

    Raises:
        ValueError: If the DDI flavor cannot be detected.
    """
    from ddigraph.validation import is_rdf_path

    if is_rdf_path(path):
        return "rdf"
    return detect_ddi_format(path, huge_tree=huge_tree)


def _load_command(args: argparse.Namespace, settings: Settings) -> None:
    """Load a DDI or RDF file into Neo4j through the Neo4j lens.

    With ``--store``, the file is written as its dataset's next generation
    in the store, and Neo4j gets the delta from the generation it holds;
    the summary then also gives the generation, the one the delta came
    from, and what it removed.

    Raises:
        SystemExit: With the message of a ``ValueError`` the load raised: a
            file whose flavor cannot be detected, a DDI-L file whose root is
            not ``FragmentInstance``, a file past the XML size limits, a
            file with conflicting keys under ``--strict-parsing``, or one
            with a reference ``--resolve fail`` cannot resolve; with
            ``--store``, a dataset another process is writing; with
            ``--fresh``, no ``--store`` or a database that holds a node.
            With the message of an ``ImportError`` too: ``--engine rust``
            without ``ddigraph-core``. With the file, line and message of
            an XML syntax error under ``--strict-parsing``.
    """
    from ddigraph import api

    _preflight_validate(args, settings)

    ddi_format = getattr(args, "format", "auto")
    if ddi_format == "auto":  # ``main`` detects it; a direct call may not have
        try:
            ddi_format = _detect_load_format(args.xml_path, huge_tree=settings.xml_huge_tree)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc

    credentials_source = resolve_credentials_source(
        cli_overrides=any(
            getattr(args, field, None) for field in ("neo4j_uri", "neo4j_user", "neo4j_password")
        )
    )
    dry_run_status = "ON" if settings.dry_run else "OFF"
    print(
        f"Pre-ingestion: connecting to Neo4j at "
        f"{settings.neo4j_uri} (database '{settings.neo4j_database}'); "
        f"credentials from {credentials_source}; dry-run/validate-only is {dry_run_status}; "
        f"format: {ddi_format}"
    )
    if settings.dry_run:
        print(api.DRY_RUN_MESSAGE)

    driver = _create_driver(settings)
    try:
        result = api._load(
            driver,
            args.xml_path,
            settings=settings,
            flavor=cast(api.LoadFlavor, ddi_format),
            dataset_id=getattr(args, "dataset_id", None),
            dataset_name=getattr(args, "dataset_name", None),
            dry_run=settings.dry_run,
            replace=settings.replace,
            resolve=getattr(args, "resolve", "exact"),
            fresh=getattr(args, "fresh", False),
        )
    except (ImportError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    # A SyntaxError, not a ValueError. Its msg ends with the line and column.
    except etree.XMLSyntaxError as exc:
        raise SystemExit(f"{args.xml_path}: not well-formed XML: {exc.msg}") from exc
    finally:
        driver.close()

    if getattr(args, "json_output", False):
        print(msgspec.json.encode(result).decode())
    else:
        unresolved = sum(result.unresolved.values())
        print(
            f"Ingestion complete: dataset_id={result.dataset_id}, "
            f"nodes_written={result.nodes_written}, "
            f"relationships_written={result.relationships_written}, stubs={result.stubs}, "
            f"references={result.references}, resolved={result.resolved}, "
            f"unresolved={unresolved}, conflicts={len(result.conflicts)}"
        )
        if result.generation is not None:
            print(
                f"Store: generation={result.generation}, delta_from={result.delta_from}, "
                f"nodes_removed={result.nodes_removed}, "
                f"relationships_removed={result.relationships_removed}"
            )
    logger.info(
        "Ingestion complete",
        extra={
            "dataset_id": result.dataset_id,
            "nodes_written": result.nodes_written,
            "relationships_written": result.relationships_written,
        },
    )


def _detect_command(args: argparse.Namespace, settings: Settings) -> None:
    """Detect the DDI format of an XML file.

    Raises:
        SystemExit: If the file is empty, has no root element, or has a root
            element ddigraph does not read; the message names the root.
    """
    try:
        ddi_format = detect_ddi_format(args.xml_path, huge_tree=settings.xml_huge_tree)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    if getattr(args, "json_output", False):
        print(orjson.dumps({"path": args.xml_path, "format": ddi_format}).decode())
    else:
        print(f"Format: {ddi_format}")
        print(f"File: {args.xml_path}")


def _export_command(args: argparse.Namespace, settings: Settings) -> None:
    """Export a DDI file to RDF, JSON, CSV, Arrow or neo4j-admin import files.

    Needs no Neo4j connection: the whole path runs off the parser tier and
    the backend-neutral graph view.
    """
    from ddigraph.exporter import export

    _preflight_validate(args, settings)

    try:
        result = export(
            args.xml_path,
            args.output,
            format=args.format,
            dataset_id=getattr(args, "dataset_id", None),
            dataset_name=getattr(args, "dataset_name", None),
            chunk_size=settings.chunk_size,
            huge_tree=settings.xml_huge_tree,
            memory_limit=settings.memory_limit_mb * 2**20,
            engine=settings.engine,
        )
    # ValueError: a flavor that cannot be detected, or a DDI-L root that is
    # not FragmentInstance. ImportError: a missing extra, or ddigraph-core.
    except (ImportError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    if getattr(args, "json_output", False):
        payload = {
            "path": str(result.path),
            "format": result.format,
            "nodes": result.nodes,
            "relationships": result.relationships,
            "triples": result.triples,
        }
        print(orjson.dumps(payload).decode())
        return

    print(f"Wrote {result.path}")
    print(f"Format: {result.format}")
    print(f"Nodes: {result.nodes}  Relationships: {result.relationships}")
    if result.triples is not None:
        print(f"Triples: {result.triples}")


def _shapes_command(args: argparse.Namespace, settings: Settings) -> None:
    """Write SHACL shapes derived from the mapping spec.

    Takes no input document: the shapes come from the spec
    (:mod:`ddigraph.mm`), which also generates the Neo4j constraints.
    """
    from ddigraph.exporter import RDF_FORMATS

    try:
        from ddigraph.rdf.shacl import shapes_graph
    except ImportError as exc:  # pragma: no cover - defensive
        raise SystemExit(str(exc)) from exc

    try:
        graph = shapes_graph(flavor=args.flavor)
    except ImportError as exc:
        raise SystemExit(str(exc)) from exc

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(destination=str(output), format=RDF_FORMATS[args.format], encoding="utf-8")

    if getattr(args, "json_output", False):
        payload = {"path": str(output), "flavor": args.flavor, "triples": len(graph)}
        print(orjson.dumps(payload).decode())
        return

    print(f"Wrote {output}")
    print(f"Flavor: {args.flavor or 'all'}")
    print(f"Triples: {len(graph)}")


def _dcat_ap_command(args: argparse.Namespace, settings: Settings) -> None:
    """Write a DCAT-AP record of the studies in DDI files.

    Needs no Neo4j connection. Prints each dataset with the recommended
    properties it lacks, and with ``--validate`` the SHACL results; exits 1
    when ``--validate`` finds the record does not conform.
    """
    from ddigraph.exporter import RDF_FORMATS

    try:
        from ddigraph.rdf.dcat_ap import build_catalogue, load_settings, validate_record

        record_settings = load_settings(args.catalogue)
        record = build_catalogue(
            args.xml_paths,
            record_settings,
            chunk_size=settings.chunk_size,
            huge_tree=settings.xml_huge_tree,
            memory_limit=settings.memory_limit_mb * 2**20,
            engine=settings.engine,
        )
        result = validate_record(record.graph) if args.validate else None
    # ValueError: bad settings, an unreadable file or two datasets with one name.
    # ImportError: a missing extra. OSError: an unreadable settings file.
    except (ImportError, OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    record.graph.serialize(
        destination=str(output), format=RDF_FORMATS[args.format], encoding="utf-8"
    )

    if getattr(args, "json_output", False):
        payload: dict[str, object] = {
            "path": str(output),
            "triples": len(record.graph),
            "datasets": [dataclasses.asdict(report) for report in record.datasets],
            "unmatched": list(record.unmatched),
        }
        if result is not None:
            payload["valid"] = result.valid
            payload["issues"] = [dataclasses.asdict(issue) for issue in result.issues]
        print(orjson.dumps(payload).decode())
    else:
        _print_dcat_ap(output, record, result)
    if result is not None and not result.valid:
        raise SystemExit(1)


def _print_dcat_ap(output: Path, record: Record, result: ShapesResult | None) -> None:
    """Print what ``ddigraph dcat-ap`` wrote, dataset by dataset."""
    print(f"Wrote {output}")
    print(f"Datasets: {len(record.datasets)}  Triples: {len(record.graph)}")
    for report in record.datasets:
        print(f"- {report.name}: {report.title}")
        print(f"  {report.iri}  distributions: {report.distributions}")
        if report.missing_mandatory:
            print(f"  Missing, mandatory: {', '.join(report.missing_mandatory)}")
        if report.missing:
            print(f"  Missing, recommended: {', '.join(report.missing)}")
        if report.skipped_files:
            print(f"  Left out, no access URL: {', '.join(report.skipped_files)}")
    for name in record.unmatched:
        print(f'Warning: [datasets."{name}"] names no dataset', file=sys.stderr)
    if result is None:
        return
    if result.valid:
        print("Conforms to DCAT-AP 3.0.1")
        return
    print(f"Does not conform to DCAT-AP 3.0.1: {result.total} result(s)")
    for issue in result.issues:
        print(f"  {issue}")


def _preflight_validate(args: argparse.Namespace, settings: Settings) -> None:
    """Refuse to process a file that fails its XSD, when asked to.

    Only runs when ``--validate`` was passed. Reads the same flavor the
    command itself will use, so the two never disagree about what the file
    is. ``settings.xml_huge_tree`` reaches the parse.
    """
    if not getattr(args, "validate", False):
        return

    from ddigraph.validation import SchemaUnavailableError, is_rdf_path, validate

    # ``--format`` means different things on different verbs: the DDI flavor
    # on ``load``, but the *output* format on ``export``, where it is
    # "turtle" or "csv". Only forward it when it actually names a flavor;
    # otherwise let the document speak for itself.
    requested = getattr(args, "format", None)
    if requested == "rdf" or (requested == "auto" and is_rdf_path(args.xml_path)):
        # Parsing Turtle or JSON-LD as XML only gives an lxml traceback.
        raise SystemExit(
            "--validate checks DDI XML against its official XSD, and RDF input has none. "
            f"Run `ddigraph validate {args.xml_path}` to check it against the SHACL "
            "shapes, then load it without --validate."
        )
    flavor = (
        requested if requested in {"codebook", "lifecycle", "cdi", *EXPERIMENTAL_FLAVORS} else None
    )

    try:
        result = validate(
            args.xml_path, flavor=flavor, max_issues=20, huge_tree=settings.xml_huge_tree
        )
    # ValueError: no flavor detected, or the file is past the XML size limits.
    except (SchemaUnavailableError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    if result.valid:
        return

    lines = [f"{args.xml_path} does not conform to {result.schema.name}:"]
    lines += [f"  {issue}" for issue in result.issues]
    lines.append("Drop --validate to process it anyway.")
    raise SystemExit("\n".join(lines))


def _validate_command(args: argparse.Namespace, settings: Settings) -> None:  # noqa: C901 - known debt, see the quality page
    """Validate a file against the official XSD, the SHACL shapes, or both.

    DDI XML is checked against its XSD, and with ``--shapes`` the graph
    ddigraph makes of it is checked against the SHACL shapes as well. An RDF
    file is checked against the shapes alone -- it has no XSD.

    Exit status: 0 when every check passes, 1 when the input does not
    conform, 2 when it could not be checked at all (a missing optional
    extra, no bundled schema for the flavor, a root element ddigraph does
    not read, or a file past the XML size limits). Scripts can tell "bad
    data" from "broken setup" without parsing the output.
    """
    from ddigraph.validation import (
        GraphParseError,
        SchemaUnavailableError,
        is_rdf_path,
        validate,
        validate_shapes,
    )

    flavor = None if args.flavor == "auto" else args.flavor
    rdf_input = is_rdf_path(args.xml_path)

    try:
        # Every issue, so the result line counts them all; --max-issues
        # bounds the ones shown.
        xsd = (
            None
            if rdf_input
            else validate(
                args.xml_path,
                flavor=flavor,
                huge_tree=settings.xml_huge_tree,
                engine=args.validate_engine,
            )
        )
        shapes = (
            validate_shapes(
                args.xml_path,
                flavor=flavor or (xsd.flavor if xsd else None),
                max_issues=args.max_issues,
                huge_tree=settings.xml_huge_tree,
            )
            if rdf_input or args.shapes
            else None
        )
    # First: ``GraphParseError`` is a ``ValueError``, caught below as exit 2.
    except GraphParseError as exc:
        # Malformed RDF is bad data, not a broken setup: it does not conform.
        if getattr(args, "json_output", False):
            failure = {"path": str(args.xml_path), "valid": False, "error": str(exc)}
            print(orjson.dumps(failure).decode())
        else:
            print(f"File:   {args.xml_path}")
            print("Result: not valid RDF")
            print(f"  {exc}")
        raise SystemExit(1) from exc
    # ValueError: no flavor detected, a DDI-L root the shapes check cannot
    # project, or a file past the XML size limits.
    except (SchemaUnavailableError, ImportError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    valid = (xsd is None or xsd.valid) and (shapes is None or shapes.valid)
    # The issues shown: --max-issues 0 shows them all.
    xsd_issues = [] if xsd is None else xsd.issues[: args.max_issues or None]

    if getattr(args, "json_output", False):
        payload: dict[str, Any] = {"path": str(args.xml_path), "valid": valid}
        if xsd is not None:
            payload.update(
                flavor=xsd.flavor,
                version=xsd.version,
                schema=str(xsd.schema),
                issues=[
                    {"line": issue.line, "column": issue.column, "message": issue.message}
                    for issue in xsd_issues
                ],
            )
            if args.validate_engine == "rust":
                payload.update(engine=xsd.engine, unsupported=xsd.unsupported)
        if shapes is not None:
            payload["shapes"] = {
                "valid": shapes.valid,
                "flavor": shapes.flavor,
                "triples": shapes.triples,
                "total": shapes.total,
                "issues": [
                    {
                        "focus_node": issue.focus_node,
                        "path": issue.path,
                        "constraint": issue.constraint,
                        "severity": issue.severity,
                        "message": issue.message,
                        "value": issue.value,
                    }
                    for issue in shapes.issues
                ],
            }
        print(orjson.dumps(payload).decode())
        raise SystemExit(0 if valid else 1)

    print(f"File:   {args.xml_path}")
    if xsd is not None:
        version = f" {xsd.version.replace('_', '.')}" if xsd.version else ""
        print(f"Flavor: {xsd.flavor}{version}")
        print(f"Schema: {xsd.schema}")
        if args.validate_engine == "rust":
            if xsd.unsupported is None:
                print("Engine: rust (experimental; it stops at the first issue)")
            else:
                print(f"Engine: lxml, as the rust engine could not decide: {xsd.unsupported}")
        if xsd.valid:
            print("Result: valid")
        else:
            total = len(xsd.issues)
            more = f", showing {len(xsd_issues)}" if len(xsd_issues) < total else ""
            print(f"Result: invalid ({total} issue(s){more})")
            for issue in xsd_issues:
                print(f"  {issue}")

    if shapes is not None:
        print(f"Shapes: {shapes.flavor or 'all flavors'} ({shapes.triples} triples)")
        if shapes.valid:
            print("Shapes result: conforms")
        else:
            shown = len(shapes.issues)
            more = f", showing {shown}" if shown < shapes.total else ""
            print(f"Shapes result: does not conform ({shapes.total} result(s){more})")
            for violation in shapes.issues:
                print(f"  {violation}")
        if rdf_input and flavor is None:
            print(
                "Note: validate does not read the flavor from an RDF file, so the "
                "shapes of all three flavors were used; a type two flavors share, "
                "such as Category, need only match one of them. Pass --flavor for "
                "the full set."
            )

    if not valid:
        raise SystemExit(1)


def _preview_command(args: argparse.Namespace, settings: Settings) -> None:
    """Summarise a DDI file's graph shape, with no database involved."""
    from ddigraph.previewer import preview

    try:
        rendered = preview(
            args.xml_path,
            format=args.format,
            limit=args.limit,
            dataset_id=getattr(args, "dataset_id", None),
            chunk_size=settings.chunk_size,
            huge_tree=settings.xml_huge_tree,
            memory_limit=settings.memory_limit_mb * 2**20,
            engine=settings.engine,
        )
    # A flavor that cannot be detected, or a DDI-L root that is not
    # FragmentInstance; or --engine rust without ddigraph-core.
    except (ImportError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        print(f"Wrote {output}")
        return

    print(rendered, end="")


def _store_add_command(args: argparse.Namespace, settings: Settings) -> None:
    """Read a DDI file and write it as its dataset's next generation in the store.

    The frontend and the store's sorts each get half of ``--memory-limit``,
    since they run at once. With ``--strict-parsing``, as with ``load``, a
    file with an XML syntax error, or in which two elements claim one key,
    is refused.

    Raises:
        SystemExit: With the message of a ``ValueError`` the read or the
            write raised, or when another process is writing the dataset;
            no generation is written then. With the message of an
            ``ImportError`` too: ``--engine rust`` without ``ddigraph-core``.
            With the file, line and message of an XML syntax error under
            ``--strict-parsing``.
    """
    from ddigraph import ir
    from ddigraph.ir.model import ParseReport
    from ddigraph.paths import default_dataset_id
    from ddigraph.store import Store

    store = Store(settings.store_dir)
    limit = settings.memory_limit_mb * 2**20 // 2
    report = ParseReport()
    try:
        # As ddigraph load names it, so both write the same dataset.
        dataset_id = normalize_dataset_id(args.dataset_id or default_dataset_id(args.xml_path))
        chunks = ir.parse(
            args.xml_path,
            flavor=None if args.flavor == "auto" else args.flavor,
            dataset_id=dataset_id,
            dataset_name=args.dataset_name,
            chunk_size=settings.chunk_size,
            recover=not settings.strict_parsing,
            huge_tree=settings.xml_huge_tree,
            resolve=args.resolve,
            report=report,
            memory_limit=limit,
            engine=settings.engine,
        )
        if settings.strict_parsing:
            chunks = _refusing_conflicts(chunks, Path(args.xml_path), report)
        number = store.write(dataset_id, chunks, memory_limit=limit)
    except (ImportError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    except etree.XMLSyntaxError as exc:  # as in _load_command
        raise SystemExit(f"{args.xml_path}: not well-formed XML: {exc.msg}") from exc
    generation = store.generations(dataset_id)[-1]
    print(
        f"Generation {number} of dataset {dataset_id!r}: {generation.nodes.rows} nodes, "
        f"{generation.relationships.rows} relationships"
    )


def _refusing_conflicts(
    chunks: Iterator[GraphChunk], path: Path, report: ParseReport
) -> Iterator[GraphChunk]:
    """Yield a parse's chunks, then refuse the file if two elements claim one key.

    The refusal is a strict load's. ``ddigraph.api``, and with it the Neo4j
    driver, is imported only to word it.

    Raises:
        ValueError: Once the chunks end, naming the conflicts.
    """
    yield from chunks
    if report.conflicts:
        from ddigraph.api import _refuse_conflicts

        _refuse_conflicts(path, report.conflicts)


def _store_list_command(args: argparse.Namespace, settings: Settings) -> None:
    """Print each dataset in the store, with its HEAD and its number of generations.

    Raises:
        SystemExit: If a dataset's HEAD or manifest is damaged.
    """
    from ddigraph.store import Store

    store = Store(settings.store_dir)
    try:
        datasets = store.datasets()
        if not datasets:
            print(f"No datasets in {store.root}")
        for dataset_id in datasets:
            count = len(store.generations(dataset_id))
            print(f"{dataset_id}: HEAD {store.head(dataset_id)}, {count} generations")
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


def _store_show_command(args: argparse.Namespace, settings: Settings) -> None:
    """Print a generation's manifest, or with ``--json`` its graph in the JSON export's shape.

    The manifest is printed without its 4,096 bucket hashes, which
    ``MANIFEST.json`` holds; their ``root`` stays.

    Raises:
        SystemExit: If the dataset has no such generation, or a segment the
            JSON streams turns out damaged; the JSON then stops part way.
    """
    from ddigraph.exporter import _node_record, _relationship_record
    from ddigraph.store import Store

    store = Store(settings.store_dir)
    number = args.generation
    if args.as_of is not None:
        number = store.as_of(args.dataset_id, args.as_of)
        if number is None:
            raise SystemExit(
                f"The store has no generation of dataset {args.dataset_id!r} "
                f"created at or before {args.as_of.isoformat()}"
            )
    try:
        chunks = store.read(args.dataset_id, number)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if not args.json_output:
        manifest = msgspec.to_builtins(store.manifest(args.dataset_id, number))
        del manifest["buckets"]
        print(msgspec.json.format(msgspec.json.encode(manifest)).decode())
        return
    # Streamed, so the graph need not fit in memory: the summary comes last,
    # and every node comes before the first relationship.
    labels: Counter[str] = Counter()
    types: Counter[str] = Counter()
    sys.stdout.write('{"nodes":[')
    try:
        for chunk in chunks:
            for node in chunk.nodes:
                record = orjson.dumps(_node_record(node)).decode()
                sys.stdout.write(("," if labels else "") + record)
                labels[node.label] += 1
            for rel in chunk.relationships:
                record = orjson.dumps(_relationship_record(rel)).decode()
                sys.stdout.write(("," if types else '],"relationships":[') + record)
                types[rel.type] += 1
    except ValueError as exc:
        sys.stdout.write("\n")
        raise SystemExit(str(exc)) from exc
    summary = {
        "nodes": labels.total(),
        "relationships": types.total(),
        "nodes_by_label": dict(sorted(labels.items())),
        "relationships_by_type": dict(sorted(types.items())),
    }
    sys.stdout.write(("]," if types else '],"relationships":[],') + '"summary":')
    sys.stdout.write(f"{orjson.dumps(summary).decode()}}}\n")


def _store_diff_command(args: argparse.Namespace, settings: Settings) -> None:
    """Print how one generation differs from another: the counts, or with ``--json`` the rows.

    Raises:
        SystemExit: If the dataset lacks either generation.
    """
    from ddigraph.exporter import _node_record, _relationship_record
    from ddigraph.store import Store

    try:
        delta = Store(settings.store_dir).diff(args.dataset_id, args.old, args.new)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if args.json_output:
        rows = {
            "added": [_node_record(node) for node in delta.added],
            "removed": [_node_record(node) for node in delta.removed],
            "changed": [_node_record(node) for node in delta.changed],
            "added_relationships": [_relationship_record(rel) for rel in delta.added_relationships],
            "removed_relationships": [
                _relationship_record(rel) for rel in delta.removed_relationships
            ],
        }
        print(orjson.dumps(rows).decode())
        return
    _print_counts(
        Counter(
            {
                "added": len(delta.added),
                "removed": len(delta.removed),
                "changed": len(delta.changed),
                "added_relationship": len(delta.added_relationships),
                "removed_relationship": len(delta.removed_relationships),
            }
        )
    )


def _print_counts(counts: Counter[str]) -> None:
    """Print a delta's rows of each kind, as ``store diff`` and ``store changes`` do."""
    print(
        f"Nodes: {counts['added']} added, {counts['removed']} removed, {counts['changed']} changed"
    )
    print(
        f"Relationships: {counts['added_relationship']} added, "
        f"{counts['removed_relationship']} removed"
    )


def _store_changes_command(args: argparse.Namespace, settings: Settings) -> None:
    """Print the delta from generation ``--since`` to ``--to`` (HEAD by default).

    Without ``--json``, the counts, as ``store diff`` prints them. With it,
    one JSON object per line, ``{"change": kind, "row": row}``, in the order
    a database applies them, then ``{"generation": M, "root": root}``, so a
    consumer applies the lines in order and keeps M as its next ``--since``.

    Raises:
        SystemExit: If the dataset lacks either generation, or a segment
            the delta reads is damaged; the lines then stop part way.
    """
    from ddigraph.store import Store, merkle

    store = Store(settings.store_dir)
    counts: Counter[str] = Counter()
    try:
        number = store.manifest(args.dataset_id, args.to).number
        for change, row in store.changes(args.dataset_id, args.since, number):
            if args.json_output:
                sys.stdout.write(msgspec.json.encode({"change": change, "row": row}).decode())
                sys.stdout.write("\n")
            counts[change] += 1
        root = merkle.root(store.buckets(args.dataset_id, number))
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if args.json_output:
        print(msgspec.json.encode({"generation": number, "root": root}).decode())
        return
    _print_counts(counts)


def _store_stubs_command(args: argparse.Namespace, settings: Settings) -> None:
    """Print the open stubs of a dataset's HEAD, and the other datasets that hold each.

    Raises:
        SystemExit: If the store has no HEAD of the dataset, or a segment or
            manifest it reads is damaged.
    """
    from ddigraph.store import Store

    try:
        stubs = Store(settings.store_dir).stubs(args.dataset_id)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if args.json_output:
        print(msgspec.json.encode(stubs).decode())
        return
    if not stubs:
        print(f"Dataset {args.dataset_id!r} has no open stubs")
    for stub in stubs:
        held = ", ".join(stub.held_by) if stub.held_by else "no other dataset"
        print(f"{stub.label} {stub.identity} ({stub.reason}): held by {held}")


def _store_gc_command(args: argparse.Namespace, settings: Settings) -> None:
    """Remove all but a dataset's newest ``--keep`` generations, and print what went.

    Raises:
        SystemExit: If ``--keep`` is negative.
    """
    from ddigraph.store import Store

    try:
        removed = Store(settings.store_dir).gc(args.dataset_id, keep=args.keep)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if not removed:
        print(f"Nothing to remove from dataset {args.dataset_id!r}")
        return
    print(
        f"Removed generation folders {', '.join(map(str, removed))} of dataset {args.dataset_id!r}"
    )


def _iso_time(value: str) -> datetime:
    """Parse ``--as-of``: an ISO 8601 time, taken as UTC without an offset.

    Raises:
        argparse.ArgumentTypeError: If the value is no ISO 8601 time.
    """
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not an ISO 8601 time: {value!r}") from exc


def _add_store_parser(subcommands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Attach ``ddigraph store`` and its subcommands."""
    store_parser = subcommands.add_parser(
        "store",
        help="Keep each dataset's graph on disk as numbered generations",
    )
    commands = store_parser.add_subparsers(dest="store_command", required=True)
    add = commands.add_parser("add", help="Read a DDI file and write it as a new generation")
    add.add_argument("xml_path", type=_resolve_xml_path, help="The DDI XML file")
    add.add_argument(
        "--dataset-id",
        type=_resolve_dataset_id,
        help="The dataset (default: the file name without its extension)",
    )
    add.add_argument("--dataset-name", help="Human-readable name for the dataset")
    add.add_argument(
        "--flavor",
        choices=["auto", "codebook", "lifecycle", "cdi", *EXPERIMENTAL_FLAVORS],
        default="auto",
        help=(
            "Read the file as this DDI flavor instead of detecting it (default: auto). "
            "lifecycle4 (DDI-Lifecycle 4.0) and cdi11 (DDI-CDI 1.1) are experimental"
        ),
    )
    add.add_argument(
        "--strict-parsing",
        dest="strict_parsing",
        default=None,
        action=argparse.BooleanOptionalAction,
        help=(
            "Raise on XML syntax errors instead of recovering, and refuse a file in which "
            "two elements claim one key, as load does"
        ),
    )
    add.add_argument(
        "--resolve",
        choices=["exact", "latest-declared", "fail"],
        default="exact",
        help="How a reference to a versioned DDI object finds its end (default: exact)",
    )
    _add_memory_limit(add)
    _add_engine(add)
    add.set_defaults(handler=_store_add_command)

    listing = commands.add_parser("list", help="List the datasets, with their HEAD")
    listing.set_defaults(handler=_store_list_command)

    show = commands.add_parser(
        "show", help="Print a generation's manifest, or with --json its graph"
    )
    show.add_argument("dataset_id", type=_resolve_dataset_id, help="The dataset")
    which = show.add_mutually_exclusive_group()
    which.add_argument("--generation", type=int, help="The generation (default: HEAD)")
    which.add_argument(
        "--as-of",
        type=_iso_time,
        metavar="ISO-TIME",
        help="The generation that was HEAD at this time (UTC unless it names an offset)",
    )
    show.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Print the graph in the shape of export --format json",
    )
    show.set_defaults(handler=_store_show_command)

    delta = commands.add_parser("diff", help="Print how one generation differs from another")
    delta.add_argument("dataset_id", type=_resolve_dataset_id, help="The dataset")
    delta.add_argument("old", type=int, help="The older generation")
    delta.add_argument("new", type=int, help="The newer generation")
    delta.add_argument(
        "--json", dest="json_output", action="store_true", help="Print the rows that differ"
    )
    delta.set_defaults(handler=_store_diff_command)

    changes = commands.add_parser(
        "changes", help="Print the delta from one generation to another, or to HEAD"
    )
    changes.add_argument("dataset_id", type=_resolve_dataset_id, help="The dataset")
    changes.add_argument(
        "--since",
        type=int,
        required=True,
        metavar="N",
        help="The generation the consumer holds; 0 gives the whole of the newer one",
    )
    changes.add_argument("--to", type=int, metavar="M", help="The newer generation (default: HEAD)")
    changes.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Print one JSON row per line, then the generation and its Merkle root",
    )
    changes.set_defaults(handler=_store_changes_command)

    stubs = commands.add_parser(
        "stubs", help="List the nodes a dataset refers to and does not hold"
    )
    stubs.add_argument("dataset_id", type=_resolve_dataset_id, help="The dataset")
    stubs.add_argument(
        "--json", dest="json_output", action="store_true", help="Print the stubs as JSON"
    )
    stubs.set_defaults(handler=_store_stubs_command)

    gc = commands.add_parser("gc", help="Remove all but a dataset's newest generations")
    gc.add_argument("dataset_id", type=_resolve_dataset_id, help="The dataset")
    gc.add_argument(
        "--keep",
        type=int,
        required=True,
        metavar="N",
        help="How many generations to keep; HEAD always stays",
    )
    gc.set_defaults(handler=_store_gc_command)

    for command in (add, listing, show, delta, changes, stubs, gc):
        _add_store_dir(command)


def _add_store_dir(parser: argparse.ArgumentParser) -> None:
    """Attach ``--store DIR``, which sets ``Settings.store_dir``."""
    parser.add_argument(
        "--store",
        dest="store_dir",
        type=Path,
        metavar="DIR",
        help="The store's folder (default: ddigraph-store, or DDIGRAPH_STORE_DIR)",
    )


def _repair_command(args: argparse.Namespace, settings: Settings) -> None:
    """Bring what Neo4j holds of a dataset back to the store's HEAD, and print what changed.

    Raises:
        SystemExit: If the store has no HEAD of the dataset or is damaged,
            another process is writing the dataset, or a row is refused.
    """
    from ddigraph.lens.neo4j import Neo4jLens
    from ddigraph.store import Store

    driver = _create_driver(settings)
    try:
        lens = Neo4jLens(driver, database=settings.neo4j_database, batch_size=settings.chunk_size)
        result = lens.repair(Store(settings.store_dir), args.dataset_id, dry_run=args.dry_run)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        driver.close()
    if args.json_output:
        print(msgspec.json.encode(result).decode())
        return
    verb = "would write" if result.dry_run else "wrote"
    print(
        f"Dataset {result.dataset_id!r} against generation {result.generation}: "
        f"{len(result.buckets)} buckets differed; {verb} nodes: {result.added} added, "
        f"{result.removed} removed, {result.changed} changed; relationships: "
        f"{result.added_relationships} added, {result.removed_relationships} removed"
    )


def _match_command(args: argparse.Namespace, settings: Settings) -> None:
    """Write the candidate links between two datasets, and with ``--neo4j`` send them to Neo4j.

    Raises:
        SystemExit: If the ``match`` extra is not installed, the store has no
            HEAD of a dataset or is damaged, or an option is refused.
    """
    from ddigraph.match import LABEL, SEED, THRESHOLD, candidates, write_candidates
    from ddigraph.store import Store

    label = LABEL if args.label is None else args.label
    try:
        found = candidates(
            Store(settings.store_dir),
            args.left,
            args.right,
            label=label,
            seed=SEED if args.seed is None else args.seed,
            threshold=THRESHOLD if args.threshold is None else args.threshold,
        )
    except ImportError as exc:
        raise SystemExit(
            "Candidate matching needs the match extra: pip install 'ddigraph[match]'"
        ) from exc
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("wb") as handle:
        for candidate in found:
            handle.write(msgspec.json.encode(candidate) + b"\n")
    print(f"{len(found)} candidates between {args.left!r} and {args.right!r} in {args.out}")
    if not args.write_neo4j:
        return
    driver = _create_driver(settings)
    try:
        removed, written = write_candidates(
            driver,
            found,
            left=args.left,
            right=args.right,
            label=label,
            database=settings.neo4j_database,
        )
    finally:
        driver.close()
    print(
        f"Neo4j: {written} CANDIDATE_SAME_AS edges written, {removed} from an earlier run removed"
    )


def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level CLI argument parser.

    Returns:
        A fully configured :class:`argparse.ArgumentParser` whose
        subparsers wire each ``ddigraph`` subcommand to its handler via
        ``parser.set_defaults(handler=...)``.
    """
    parser = argparse.ArgumentParser(
        prog="ddigraph",
        description=(
            "DDI to knowledge graph tools - reads DDI Codebook, DDI-L FragmentInstance "
            "and DDI-CDI files, and writes Neo4j, RDF, JSON, CSV and Arrow"
        ),
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    # load command
    load_parser = subcommands.add_parser(
        "load",
        help="Stream a DDI or RDF file into Neo4j (auto-detects the format)",
    )
    _add_connection_options(load_parser)
    _add_ingestion_tuning(load_parser)
    load_parser.add_argument(
        "--tune",
        action="append",
        metavar="KEY=VALUE",
        dest="tune",
        help=(
            "Set any Settings field without a dedicated flag, e.g. "
            "--tune chunk_size=500 (repeatable; overrides --config; "
            "a dedicated flag still wins)"
        ),
    )
    load_parser.add_argument(
        "--config",
        type=Path,
        dest="config_file",
        metavar="FILE",
        help="TOML file: a flat table of Settings fields (per-flag options win over it)",
    )
    load_parser.add_argument(
        "xml_path",
        type=_resolve_xml_path,
        help="Path to the DDI XML file, or to an RDF file ddigraph wrote",
    )
    load_parser.add_argument(
        "--format",
        dest="format",
        choices=["auto", "codebook", "lifecycle", "cdi", *EXPERIMENTAL_FLAVORS, "rdf"],
        default="auto",
        help=(
            "Input format: auto (detect), codebook, lifecycle, cdi, or rdf for a "
            "Turtle/JSON-LD/N-Triples/RDF-XML graph (default: auto). The experimental "
            "lifecycle4 (DDI-Lifecycle 4.0) and cdi11 (DDI-CDI 1.1) are never detected"
        ),
    )
    load_parser.add_argument(
        "--dataset-id",
        type=_resolve_dataset_id,
        help=(
            "Dataset to load into (default: for DDI XML, the file name without its "
            "extension; for RDF, the file's only dataset)"
        ),
    )
    load_parser.add_argument(
        "--dataset-name",
        help="Human-readable name for the dataset",
    )
    load_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Print the load result as JSON",
    )
    load_parser.add_argument(
        "--validate",
        action="store_true",
        help="Check the file against its official XSD first, and refuse to load it if invalid",
    )
    load_parser.add_argument(
        "--store",
        dest="load_store",
        nargs="?",
        const=True,
        type=Path,
        metavar="DIR",
        help=(
            "Write the file as its dataset's next generation in the store (DIR, or "
            "ddigraph-store, or DDIGRAPH_STORE_DIR), and apply to Neo4j only the delta from "
            "the generation it holds, so a reload removes what the file no longer holds. "
            "Without DIR, put the option after the file"
        ),
    )
    load_parser.add_argument(
        "--fresh",
        action="store_true",
        help=(
            "With --store: write the whole generation with CREATE, which is faster, into a "
            "database that holds no ddigraph node yet"
        ),
    )
    load_parser.set_defaults(handler=_load_command)

    # detect command
    detect_parser = subcommands.add_parser(
        "detect",
        help="Detect the DDI format of an XML file without loading it",
    )
    detect_parser.add_argument(
        "xml_path",
        type=_resolve_xml_path,
        help="Filesystem path to the DDI XML input",
    )
    detect_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Output detection result as JSON",
    )
    detect_parser.set_defaults(handler=_detect_command)

    # export command -- writes a file instead of loading a database. Needs no
    # Neo4j connection, so it deliberately carries none of the connection
    # options; RDF formats need the optional ``[rdf]`` extra.
    export_parser = subcommands.add_parser(
        "export",
        help=(
            "Export a DDI file to RDF, JSON, CSV, Arrow or neo4j-admin import files without "
            "touching Neo4j (RDF formats need the [rdf] extra, arrow the [arrow] extra)"
        ),
    )
    export_parser.add_argument(
        "xml_path",
        type=_resolve_xml_path,
        help="Path to a DDI Codebook, DDI-L FragmentInstance, or DDI-CDI file",
    )
    export_parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output file, or output directory for csv, arrow and neo4j-import",
    )
    export_parser.add_argument(
        "--format",
        choices=list(export_formats),
        default="turtle",
        help="Output format (default: turtle)",
    )
    export_parser.add_argument(
        "--dataset-id",
        dest="dataset_id",
        type=_resolve_dataset_id,
        default=None,
        help="Dataset identifier (default: the file name without its extension)",
    )
    export_parser.add_argument(
        "--dataset-name",
        dest="dataset_name",
        default=None,
        help="Human-readable name for the dataset",
    )
    export_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Emit the result summary as JSON",
    )
    export_parser.add_argument(
        "--validate",
        action="store_true",
        help="Check the input against its official XSD first, and refuse it if invalid",
    )
    _add_memory_limit(export_parser)
    _add_engine(export_parser)
    export_parser.set_defaults(handler=_export_command)

    # shapes command -- derives SHACL from the mapping spec. It takes no input
    # document because the shapes describe the vocabulary, not one file.
    shapes_parser = subcommands.add_parser(
        "shapes",
        help="Write SHACL shapes for the DDI vocabulary (needs the [shacl] extra)",
    )
    shapes_parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output file for the shapes graph",
    )
    shapes_parser.add_argument(
        "--flavor",
        choices=list(shacl_flavors),
        default=None,
        help=(
            "Restrict shapes to one DDI flavor. Recommended when validating "
            "real data, since a document has exactly one flavor and the "
            "flavors key some shared labels differently"
        ),
    )
    shapes_parser.add_argument(
        "--format",
        choices=list(rdf_formats),
        default="turtle",
        help="Serialisation for the shapes graph (default: turtle)",
    )
    shapes_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Emit the result summary as JSON",
    )
    shapes_parser.set_defaults(handler=_shapes_command)

    # dcat-ap command -- a catalogue record of the studies, for data portals.
    dcat_parser = subcommands.add_parser(
        "dcat-ap",
        help=(
            "Write a DCAT-AP 3.0.1 catalogue record of the studies in DDI files, for data "
            "portals (needs the [rdf] extra; --validate needs [shacl])"
        ),
    )
    dcat_parser.add_argument(
        "xml_paths",
        nargs="+",
        type=_resolve_xml_path,
        metavar="xml_path",
        help="DDI Codebook, DDI-L FragmentInstance or DDI-CDI files, one dataset or more each",
    )
    dcat_parser.add_argument(
        "-c",
        "--catalogue",
        required=True,
        help="TOML settings file: the catalogue, dataset defaults and per-dataset overrides",
    )
    dcat_parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output file for the record",
    )
    dcat_parser.add_argument(
        "--format",
        choices=list(rdf_formats),
        default="turtle",
        help="Serialisation of the record (default: turtle)",
    )
    dcat_parser.add_argument(
        "--validate",
        action="store_true",
        help=(
            "Check the record against the DCAT-AP 3.0.1 SHACL shapes, and exit with status 1 "
            "if it does not conform (the record is still written)"
        ),
    )
    dcat_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Emit the result summary as JSON",
    )
    _add_memory_limit(dcat_parser)
    _add_engine(dcat_parser)
    dcat_parser.set_defaults(handler=_dcat_ap_command)

    # preview command -- answers "what is actually in this file?" without a
    # database and without an optional extra.
    preview_parser = subcommands.add_parser(
        "preview",
        help="Summarise a DDI file's graph shape as text, Mermaid, or a self-contained HTML page",
    )
    preview_parser.add_argument(
        "xml_path",
        type=_resolve_xml_path,
        help="Path to a DDI Codebook, DDI-L FragmentInstance, or DDI-CDI file",
    )
    preview_parser.add_argument(
        "--format",
        choices=list(preview_formats),
        default="text",
        help="Output format (default: text)",
    )
    preview_parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Write to a file instead of stdout",
    )
    preview_parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Show up to N example nodes per type (default: 0, counts only)",
    )
    preview_parser.add_argument(
        "--dataset-id",
        dest="dataset_id",
        type=_resolve_dataset_id,
        default=None,
        help="Dataset identifier (default: the file name without its extension)",
    )
    _add_memory_limit(preview_parser)
    _add_engine(preview_parser)
    preview_parser.set_defaults(handler=_preview_command)

    # validate command -- checks a file against the official DDI XSDs that
    # ship with the package. Opt-in rather than automatic: published DDI is
    # frequently imperfect, and refusing to read a file that parses and
    # loads perfectly well would make the tool less useful, not more.
    validate_parser = subcommands.add_parser(
        "validate",
        help="Validate DDI XML against its official XSD, or RDF against the SHACL shapes",
    )
    validate_parser.add_argument(
        "xml_path",
        type=_resolve_xml_path,
        help=(
            "A DDI Codebook, DDI-L FragmentInstance or DDI-CDI file, or an RDF "
            "export (.ttl, .nt, .jsonld, .rdf) to check against the shapes"
        ),
    )
    validate_parser.add_argument(
        "--shapes",
        action="store_true",
        help=(
            "Also check the graph ddigraph makes of a DDI XML file against the "
            "SHACL shapes (needs the [shacl] extra). Always on for RDF input"
        ),
    )
    validate_parser.add_argument(
        "--flavor",
        choices=["auto", "codebook", "lifecycle", "cdi", *EXPERIMENTAL_FLAVORS],
        default="auto",
        help=(
            "Force a DDI flavor instead of detecting it (default: auto). "
            "lifecycle4 and cdi11 are experimental and never detected"
        ),
    )
    validate_parser.add_argument(
        "--engine",
        dest="validate_engine",
        choices=["lxml", "rust"],
        default="lxml",
        help=(
            "Which code checks the XSD: lxml (the default, and the reference) or rust, the "
            "experimental validating automaton of ddigraph-core, the Rust engine, "
            "which stops at the first issue; lxml decides what it cannot"
        ),
    )
    validate_parser.add_argument(
        "--max-issues",
        dest="max_issues",
        type=int,
        default=20,
        help="Report at most N issues; 0 reports all of them (default: 20)",
    )
    validate_parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Print the result as JSON",
    )
    validate_parser.set_defaults(handler=_validate_command)

    # bootstrap command -- the single schema-creation verb. It replaced
    # ``ensure-schema`` and ``ensure-fragment-schema``, which were deprecated
    # in 0.4.0rc1 and removed in 0.5.0.
    bootstrap_parser = subcommands.add_parser(
        "bootstrap",
        help=(
            "Create the key constraint and indexes the loads need; --drop-legacy first "
            "drops the schema ddigraph 0.5 created"
        ),
    )
    _add_connection_options(bootstrap_parser)
    bootstrap_parser.add_argument(
        "--drop-legacy",
        dest="drop_legacy",
        action="store_true",
        help=(
            "First drop every constraint and index whose name does not start with "
            "ddigraph_ (LOOKUP indexes are kept), your own included; review them with "
            "--dry-run first"
        ),
    )
    bootstrap_parser.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="Print the statements that would run, and run none",
    )
    bootstrap_parser.set_defaults(handler=_bootstrap_command)

    # serve command -- the HTTP API. ``ddigraph.server`` needs the ``api``
    # extra, so it is imported only when this command runs.
    serve_parser = subcommands.add_parser(
        "serve",
        help=(
            "Run the HTTP API (needs the [api] extra; /load and /bootstrap need DDIGRAPH_API_TOKEN)"
        ),
    )
    serve_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Address to listen on (default: 127.0.0.1)",
    )
    serve_parser.add_argument(
        "--port",
        type=int,
        help="Port to listen on (default: 8000, or 8815 with --flight)",
    )
    serve_parser.add_argument(
        "--flight",
        action="store_true",
        help="Serve the store, read only, with Arrow Flight instead (needs the [arrow] extra)",
    )
    serve_parser.add_argument(
        "--allow-remote",
        dest="allow_remote",
        action="store_true",
        help=(
            "With --flight, listen on an address other machines can reach; Flight checks "
            "no client, so put it behind TLS and authentication"
        ),
    )
    _add_store_dir(serve_parser)
    serve_parser.set_defaults(handler=_serve_command)

    # store command -- the generations on disk; only add and gc write.
    _add_store_parser(subcommands)

    # repair command -- anti-entropy: Neo4j back to the store's HEAD.
    repair_parser = subcommands.add_parser(
        "repair",
        help="Bring what Neo4j holds of a dataset back to the store's HEAD",
    )
    _add_connection_options(repair_parser)
    _add_store_dir(repair_parser)
    repair_parser.add_argument("dataset_id", type=_resolve_dataset_id, help="The dataset")
    repair_parser.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="Find what differs, and write nothing",
    )
    repair_parser.add_argument(
        "--json", dest="json_output", action="store_true", help="Print the result as JSON"
    )
    repair_parser.set_defaults(handler=_repair_command)

    # match command -- candidate links between two datasets, scored by Splink.
    match_parser = subcommands.add_parser(
        "match",
        help=(
            "Score the nodes of one label in two datasets' HEADs as candidate links "
            "(needs the [match] extra)"
        ),
    )
    match_parser.add_argument("left", type=_resolve_dataset_id, help="One dataset")
    match_parser.add_argument("right", type=_resolve_dataset_id, help="Another dataset")
    match_parser.add_argument("--label", help="The type label of the nodes (default: Variable)")
    match_parser.add_argument(
        "--seed", type=int, help="The seed of Splink's random sampling (default: 42)"
    )
    match_parser.add_argument(
        "--threshold",
        type=float,
        help="The lowest score to keep, from 0 to less than 1 (default: 0.5)",
    )
    match_parser.add_argument(
        "--out",
        type=Path,
        required=True,
        metavar="FILE",
        help="The JSON Lines file to write, one candidate per line",
    )
    match_parser.add_argument(
        "--neo4j",
        dest="write_neo4j",
        action="store_true",
        help=(
            "Also write them to Neo4j as CANDIDATE_SAME_AS edges, replacing those of an "
            "earlier run for these datasets and label"
        ),
    )
    _add_connection_options(match_parser)
    _add_store_dir(match_parser)
    match_parser.set_defaults(handler=_match_command)

    # version command -- prints the installed ddigraph version.
    version_parser = subcommands.add_parser(
        "version",
        help="Print the installed ddigraph version and exit.",
    )
    version_parser.set_defaults(handler=_version_command)

    return parser


def _serve_command(args: argparse.Namespace, settings: Settings) -> None:
    """Run the HTTP API, or with ``--flight`` the Arrow Flight server, until it is stopped.

    Raises:
        SystemExit: If the ``api`` extra (FastAPI, Uvicorn) is not installed.
            ``ddigraph.server`` imports them when it starts the app, so an
            ImportError can come from ``run`` as well as from the import.
            For Flight, as :func:`_serve_flight` says.
    """
    if args.flight:
        _serve_flight(args, settings)
        return
    try:
        server = importlib.import_module("ddigraph.server")
        server.run(settings, host=args.host, port=8000 if args.port is None else args.port)
    except ImportError as exc:
        raise SystemExit("The HTTP API needs the api extra: pip install 'ddigraph[api]'") from exc


def _serve_flight(args: argparse.Namespace, settings: Settings) -> None:
    """Serve the store with Arrow Flight until the process is stopped.

    Raises:
        SystemExit: If the address is not a loopback one and ``--allow-remote``
            is not given, the ``arrow`` extra is not installed, or the server
            cannot listen there.
    """
    from ddigraph import flight
    from ddigraph.store import Store

    if not (args.allow_remote or flight.is_loopback(args.host)):
        raise SystemExit(
            f"--host {args.host} lets other machines read the store, and Arrow Flight checks no "
            "client: put it behind TLS and authentication, then add --allow-remote"
        )
    port = flight.DEFAULT_PORT if args.port is None else args.port
    try:
        server = flight.server(Store(settings.store_dir), host=args.host, port=port)
    except ImportError as exc:
        raise SystemExit(
            "Arrow Flight needs the arrow extra: pip install 'ddigraph[arrow]'"
        ) from exc
    except OSError as exc:
        raise SystemExit(str(exc)) from exc
    print(
        f"Serving the store in {settings.store_dir} with Arrow Flight on "
        f"{flight.location(args.host, server.port)}; stop it with Ctrl-C",
        flush=True,
    )
    with contextlib.suppress(KeyboardInterrupt):
        server.serve()


def _version_command(args: argparse.Namespace, settings: Settings) -> None:
    """Print the installed package version."""
    from ddigraph import __version__

    print(__version__)


def _invalid_settings(error: ValidationError) -> str:
    """Name each setting that ``error`` refused, with the rule it broke.

    The value is left out: the setting may be a password or a token.
    """
    return "; ".join(
        f"setting {'.'.join(str(part) for part in entry['loc'])}: {entry['msg']}"
        for entry in error.errors()
    )


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entrypoint configured via ``[project.scripts]``.

    A reader that closes the pipe early, as ``| head -n 1`` does, ends the
    command with status 1 and no traceback, as the "Note on SIGPIPE" in
    Python's :mod:`signal` docs advises. On Windows too, where that write
    fails another way (see :func:`_closed_pipe`).

    Args:
        argv: Optional argument vector. When ``None`` (the default), argparse
            consumes ``sys.argv[1:]``. Passed explicitly by tests and by
            programmatic callers.
    """
    try:
        try:
            _main(argv)
        finally:
            # Flush here, so that a closed pipe fails inside the try.
            sys.stdout.flush()
    except OSError as error:
        if not _closed_pipe(error):
            raise
        # Python flushes stdout again at exit: send what is left to devnull,
        # so that this flush does not fail too.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        sys.exit(1)


def _closed_pipe(error: OSError) -> bool:
    """Return whether an error is a write to a pipe whose reader is gone.

    Linux and macOS raise :class:`BrokenPipeError`. Windows raises an
    ``OSError`` with ``EINVAL`` ("Invalid argument") instead. A bad path
    raises ``EINVAL`` on Windows too, but names its file, so an ``EINVAL``
    without a file name is the pipe.

    Args:
        error: What a write to stdout, or the command, raised.

    Returns:
        True when the pipe's reader closed it.
    """
    if isinstance(error, BrokenPipeError):
        return True
    return sys.platform == "win32" and error.errno == errno.EINVAL and error.filename is None


def _main(argv: Sequence[str] | None) -> None:
    """Parse the arguments and the settings, then run the command (see :func:`main`).

    Raises:
        SystemExit: With status 2 and a usage message, if a setting from a
            flag, the environment or ``.env`` breaks one of its rules.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        settings = _settings_from_args(args)
    except ValidationError as exc:
        parser.error(_invalid_settings(exc))
    configure_logging(settings)
    if settings.session_timeout is not None:
        logger.warning(
            "--session-timeout is deprecated and has no effect (also when set as "
            "DDIGRAPH_SESSION_TIMEOUT); use --transaction-timeout"
        )

    # Detect a load's format before any handler connects. This runs under
    # --dry-run too, so a dry run also validates the command.
    if getattr(args, "command", None) == "load" and getattr(args, "format", "auto") == "auto":
        # RDF is recognised by extension; sniffing Turtle as XML fails.
        try:
            args.format = _detect_load_format(args.xml_path, huge_tree=settings.xml_huge_tree)
        except ValueError as exc:
            parser.error(str(exc))
        logger.info(f"Auto-detected DDI format: {args.format}")

    args.handler(args, settings)


__all__ = ["build_parser", "main"]
