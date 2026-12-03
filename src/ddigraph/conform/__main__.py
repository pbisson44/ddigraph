"""``python -m ddigraph.conform``: how far is each lens, the rust engine, or each query engine?

Usage::

    python -m ddigraph.conform run --corpus DIR [--lens NAME ...] [--generated N]
                                   [--postgres-uri URI] [--json]
    python -m ddigraph.conform run --corpus DIR --engine rust [--generated N] [--json]
    python -m ddigraph.conform query --corpus DIR [--generated N] [--documents N]
                                     [--lens NAME ...] [--neo4j-uri URI]
                                     [--postgres-uri URI]
                                     [--duckdb-extension-directory DIR] [--json]

It prints, per file and lens, how many differences of each kind
:func:`ddigraph.conform.run` found. Without ``--lens``, it also says which
lenses it left out (``neo4j`` and ``postgres`` always: each empties its
database, or the SQL lens's tables there). With
``--engine rust`` it compares parsers instead: per file, the differences
:func:`ddigraph.conform.run_engine` found between the rust engine and the lxml
engine, then the files it did not check (of a flavor the installed ddigraph-core
does not read, as an older build may not) and the files it skipped (not
well-formed XML, or of a flavor that cannot be detected).

``query`` runs N generated queries over each file's graph on each query
engine (:func:`ddigraph.conform.queries.run_queries`), and prints, per file
and engine, how many gave other rows than the reference evaluator, then each
such query, as Cypher, with both results. When it checks DuckDB and duckpgq
does not load, it says so.

Each command exits with 1 when there is any difference, with 2 when the run
cannot start, and with 0 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from ddigraph.config import Settings
from ddigraph.conform import (
    _ONLY_BY_NAME,
    KINDS,
    LENSES,
    Difference,
    default_lenses,
    run,
    run_engine,
)
from ddigraph.conform.queries import (
    DUCKPGQ_CHECK,
    QUERY_LENSES,
    QueryCheck,
    default_query_lenses,
    run_queries,
)
from ddigraph.query import Row

#: The most rows a report shows of each result.
SHOWN_ROWS = 10


def counts(differences: Sequence[Difference]) -> dict[str, int]:
    """Count differences by kind, in :data:`~ddigraph.conform.KINDS` order.

    Args:
        differences: The differences of one file and lens.

    Returns:
        The count of each kind that occurs.
    """
    tally = Counter(difference.kind for difference in differences)
    return {kind: tally[kind] for kind in KINDS if tally[kind]}


def not_checked() -> str | None:
    """Say which lenses a run with no ``--lens`` leaves out, and why.

    Returns:
        A line such as ``Not checked: neo4j (name it with --lens neo4j)``,
        or None when every lens is checked.
    """
    return _left_out(LENSES, default_lenses())


def _left_out(lenses: Sequence[str], checked: Sequence[str]) -> str | None:
    """Say which of the lenses are not checked: those to name, or whose extra is missing."""
    reasons = [
        f"{name} (name it with --lens {name})"
        if name in _ONLY_BY_NAME
        else f"{name} (no {name} extra)"
        for name in lenses
        if name not in checked
    ]
    return f"Not checked: {', '.join(reasons)}" if reasons else None


def build_parser() -> argparse.ArgumentParser:
    """Return the command-line parser.

    Returns:
        The parser, with its one ``run`` command.
    """
    parser = argparse.ArgumentParser(
        prog="python -m ddigraph.conform",
        description="Compare what each lens reads back with the IR the frontend produced.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("run", help="check every lens over a corpus")
    command.add_argument(
        "--corpus",
        type=Path,
        required=True,
        metavar="DIR",
        help=(
            "a folder of DDI files (*.xml, searched deeply); a file in a folder named "
            "lifecycle4 or cdi11 is read as that experimental flavor"
        ),
    )
    command.add_argument(
        "--lens",
        action="extend",
        nargs="+",
        choices=LENSES,
        default=[],
        metavar="NAME",
        help=(
            f"the lenses to check, from {', '.join(LENSES)}. Default: every lens whose extra "
            "is installed, except neo4j, which deletes every node in the database its "
            "settings name (DDIGRAPH_NEO4J_URI and DDIGRAPH_NEO4J_DATABASE), and postgres, "
            "which drops the SQL lens's tables in its database (--postgres-uri)"
        ),
    )
    command.add_argument(
        "--postgres-uri",
        metavar="URI",
        help="the PostgreSQL server of the postgres lens (default: DDIGRAPH_POSTGRES_URI)",
    )
    command.add_argument(
        "--generated",
        type=int,
        default=0,
        metavar="N",
        help=(
            "also check N generated documents, Codebook, DDI-L and DDI-CDI in turn "
            "(needs ddigraph.testing and Hypothesis)"
        ),
    )
    command.add_argument(
        "--engine",
        choices=("lxml", "rust"),
        default="lxml",
        help=(
            "rust: compare the IR the rust engine of ddigraph-core gives with the lxml "
            "engine's, file by file, instead of the lenses. Default: lxml, which checks the "
            "lenses"
        ),
    )
    command.add_argument(
        "--json", action="store_true", help="print the counts as JSON, by file and lens"
    )

    query = commands.add_parser("query", help="check every query engine over a corpus")
    query.add_argument(
        "--corpus",
        type=Path,
        required=True,
        metavar="DIR",
        help="a folder of DDI files, read as the run command reads it",
    )
    query.add_argument(
        "--generated",
        type=int,
        default=100,
        metavar="N",
        help="how many queries to draw over each file's graph (default: 100)",
    )
    query.add_argument(
        "--documents",
        type=int,
        default=0,
        metavar="N",
        help=(
            "also check N generated documents, as the run command's --generated does "
            "(needs ddigraph.testing and Hypothesis)"
        ),
    )
    query.add_argument(
        "--lens",
        action="extend",
        nargs="+",
        choices=QUERY_LENSES,
        default=[],
        metavar="NAME",
        help=(
            f"the engines to check, from {', '.join(QUERY_LENSES)}. Default: every one whose "
            "extra is installed, except neo4j, which deletes every node in its database, "
            "and postgres, which drops the SQL lens's tables in its own"
        ),
    )
    query.add_argument(
        "--neo4j-uri",
        metavar="URI",
        help="the Neo4j server of the neo4j lens (default: DDIGRAPH_NEO4J_URI)",
    )
    query.add_argument(
        "--postgres-uri",
        metavar="URI",
        help="the PostgreSQL server of the postgres lens (default: DDIGRAPH_POSTGRES_URI)",
    )
    query.add_argument(
        "--duckdb-extension-directory",
        type=Path,
        metavar="DIR",
        help=(
            "where the duckdb lens looks for the duckpgq extension, to run each query as "
            "SQL/PGQ too (default: DuckDB's own extension folder)"
        ),
    )
    query.add_argument(
        "--json", action="store_true", help="print the counts as JSON, by file and engine"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: The arguments; ``sys.argv[1:]`` when None.

    Returns:
        1 when any difference was found, 2 when the run could not start
        (with ``--engine rust``, also when ``ddigraph-core`` is not
        installed), and 0 otherwise.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.generated < 0:
        parser.error("--generated must be 0 or more")
    if args.command == "query":
        return _query(args, parser)
    if args.engine == "rust" and args.lens:
        parser.error("--engine rust compares the engines, not the lenses: drop --lens")
    notes: list[str] = []
    try:
        if args.engine == "rust":
            found = run_engine(args.corpus, generated=args.generated)
            results = found.differences
            notes += [f"Not checked: {name}: {why}" for name, why in found.not_checked.items()]
            notes += [f"Skipped: {name}: {why}" for name, why in found.skipped.items()]
        else:
            results = run(
                args.corpus,
                lenses=args.lens,
                generated=args.generated,
                postgres_uri=args.postgres_uri,
            )
            note = None if args.lens else not_checked()
            notes += [note] if note else []
    except (ImportError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    tallies = {name: counts(differences) for name, differences in results.items()}
    if args.json:
        print(json.dumps(tallies, indent=2))
        for note in notes:
            print(note, file=sys.stderr)
    else:
        for name, tally in tallies.items():
            kinds = ", ".join(f"{kind} {count}" for kind, count in tally.items())
            print(f"{name}: {sum(tally.values())} differences" + (f" ({kinds})" if kinds else ""))
        total = sum(sum(tally.values()) for tally in tallies.values())
        print(f"Total: {total} differences in {len(tallies)} checks")
        for note in notes:
            print(note)
    return 1 if any(results.values()) else 0


def _query(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Run the ``query`` command; see :func:`main`."""
    if args.documents < 0:
        parser.error("--documents must be 0 or more")
    settings = None if args.neo4j_uri is None else Settings(neo4j_uri=args.neo4j_uri)
    try:
        results = run_queries(
            args.corpus,
            lenses=args.lens,
            generated=args.generated,
            documents=args.documents,
            settings=settings,
            postgres_uri=args.postgres_uri,
            duckdb_extension_directory=args.duckdb_extension_directory,
        )
    except (ImportError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    note = None if args.lens else _left_out(QUERY_LENSES, default_query_lenses())
    notes = [note] if note else []
    if any(name.endswith(" -> duckdb") for name in results) and not any(
        name.endswith(f" -> duckdb{DUCKPGQ_CHECK}") for name in results
    ):
        notes.append(
            f"Not checked: duckdb{DUCKPGQ_CHECK} (duckpgq does not load: run INSTALL duckpgq "
            "FROM community in DuckDB, or give --duckdb-extension-directory)"
        )
    if args.json:
        tallies = {
            name: {
                "queries": check.queries,
                "differences": len(check.differences),
                "error": check.error,
            }
            for name, check in results.items()
        }
        print(json.dumps(tallies, indent=2))
        for note in notes:
            print(note, file=sys.stderr)
    else:
        for name, check in results.items():
            print(_summary(name, check))
            for difference in check.differences:
                print(f"  query {difference.number}:")
                print("    " + difference.cypher.replace("\n", "\n    "))
                print(f"    expected {_shown(difference.expected)}")
                print(f"    got {_shown(difference.actual)}")
        found = sum(
            len(check.differences) + (check.error is not None) for check in results.values()
        )
        queries = sum(check.queries for check in results.values())
        print(f"Total: {found} differences in {queries} queries over {len(results)} checks")
        for note in notes:
            print(note)
    failed = any(check.differences or check.error for check in results.values())
    return 1 if failed else 0


def _summary(name: str, check: QueryCheck) -> str:
    """Return a check's line: its differences, or the error that stopped it."""
    if check.error is not None:
        return f"{name}: error: {check.error}"
    return f"{name}: {len(check.differences)} differences in {check.queries} queries"


def _shown(rows: Sequence[Row] | str) -> str:
    """Return a result for a report: an error, or the first rows and how many there are."""
    if isinstance(rows, str):
        return f"an error: {rows}"
    more = f", and {len(rows) - SHOWN_ROWS} more" if len(rows) > SHOWN_ROWS else ""
    return f"{len(rows)} rows: {rows[:SHOWN_ROWS]!r}{more}"


__all__ = ["SHOWN_ROWS", "build_parser", "counts", "main", "not_checked"]


if __name__ == "__main__":
    sys.exit(main())
