#!/usr/bin/env python3
"""List a variable's codes and categories with SQL, in each DDI flavor.

The course's sample Labour Force Survey comes in three files, one per DDI
flavor. The script writes each one to PostgreSQL, or to DuckDB, as its own
dataset, then asks the same question of each: which codes and categories
does the variable have? Each flavor keeps them its own way, so each one has
its own SQL. In ddigraph's tables, each edge is a join on
ddigraph_relationships and each property is a join on ddigraph_properties:

- DDI-Codebook: Variable -USES_CATEGORY-> Category. The code is on the
  category.
- DDI-Lifecycle: Variable -USES_CODELIST-> CodeList -CONTAINS-> Code
  -HAS_CATEGORY-> Category. The value is on the code.
- DDI-CDI: InstanceVariable -TAKES_SUBSTANTIVE_VALUES_FROM-> ValueDomain
  -TAKES_VALUES_FROM-> CodeList -HAS_CODE-> Code -DENOTES-> Category, and
  Code -USES-> Notation, which holds the value.

PostgreSQL needs a server (see demo.md) and its address in --postgres or
DDIGRAPH_POSTGRES_URI. Never point it at a database you care about: it
replaces its three demo datasets. --duckdb needs no server: the database is
in memory. Usage, from the repository root:
    uv run --extra postgres python demo/backend_postgresql.py --postgres postgresql://postgres:postgres@localhost:5432/postgres
    uv run --extra duckdb python demo/backend_postgresql.py --duckdb --flavor cdi --variable SEX
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from ddigraph import ir
from ddigraph.lens.sql import SQLLens

#: The sample survey, one file per flavor, and the dataset each one loads as.
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
FILES = {
    "codebook": ("DDI-Codebook", "lfs_codebook.xml", "demo-lfs-codebook"),
    "lifecycle": ("DDI-Lifecycle", "lfs_lifecycle.xml", "demo-lfs-lifecycle"),
    "cdi": ("DDI-CDI", "lfs_cdi.xml", "demo-lfs-cdi"),
}

#: The variable: a node of the dataset ($1) with this type label and name ($2).
VARIABLE = """FROM ddigraph_memberships AS m
JOIN ddigraph_labels AS type ON type.key = m.key AND type.flavor = m.flavor
JOIN ddigraph_properties AS name ON name.key = m.key AND name.name = 'name'"""

#: One query per flavor.
QUERIES = {
    "codebook": f"""
SELECT code.string_value AS code, label.string_value AS label
{VARIABLE}
JOIN ddigraph_relationships AS uses ON uses.start_key = m.key AND uses.type = 'USES_CATEGORY'
JOIN ddigraph_properties AS code ON code.key = uses.end_key AND code.name = 'code'
JOIN ddigraph_properties AS label ON label.key = uses.end_key AND label.name = 'label'
WHERE m.dataset = $1 AND type.type_label = 'Variable' AND name.string_value = $2
ORDER BY uses.ordinal
""",
    "lifecycle": f"""
SELECT value.string_value AS code, label.string_value AS label
{VARIABLE}
JOIN ddigraph_relationships AS uses ON uses.start_key = m.key AND uses.type = 'USES_CODELIST'
JOIN ddigraph_relationships AS item ON item.start_key = uses.end_key AND item.type = 'CONTAINS'
JOIN ddigraph_relationships AS cat ON cat.start_key = item.end_key AND cat.type = 'HAS_CATEGORY'
JOIN ddigraph_properties AS value ON value.key = item.end_key AND value.name = 'value'
JOIN ddigraph_properties AS label ON label.key = cat.end_key AND label.name = 'label'
WHERE m.dataset = $1 AND type.type_label = 'Variable' AND name.string_value = $2
ORDER BY item.ordinal
""",
    "cdi": f"""
SELECT value.string_value AS code, label.string_value AS label
{VARIABLE}
JOIN ddigraph_relationships AS domain
  ON domain.start_key = m.key AND domain.type = 'TAKES_SUBSTANTIVE_VALUES_FROM'
JOIN ddigraph_relationships AS list
  ON list.start_key = domain.end_key AND list.type = 'TAKES_VALUES_FROM'
JOIN ddigraph_relationships AS item ON item.start_key = list.end_key AND item.type = 'HAS_CODE'
JOIN ddigraph_relationships AS cat ON cat.start_key = item.end_key AND cat.type = 'DENOTES'
JOIN ddigraph_relationships AS notation
  ON notation.start_key = item.end_key AND notation.type = 'USES'
JOIN ddigraph_properties AS value ON value.key = notation.end_key AND value.name = 'value'
JOIN ddigraph_properties AS label ON label.key = cat.end_key AND label.name = 'label'
WHERE m.dataset = $1 AND type.type_label = 'CDIInstanceVariable' AND name.string_value = $2
ORDER BY code
""",
}


def connect(args: argparse.Namespace) -> object:
    """Return a DuckDB connection in memory, or a psycopg one."""
    if args.duckdb:
        import duckdb

        return duckdb.connect()
    import psycopg

    uri = args.postgres or os.environ.get("DDIGRAPH_POSTGRES_URI")
    if not uri:
        raise SystemExit("Give --postgres URI, set DDIGRAPH_POSTGRES_URI, or use --duckdb")
    return psycopg.connect(uri, autocommit=True)


def rows(connection: object, sql: str, params: tuple[str, str]) -> list[tuple[str, str]]:
    """Run a query with $1 and $2 in its text, on DuckDB or PostgreSQL."""
    if type(connection).__module__.startswith("psycopg"):
        import psycopg

        # A raw cursor takes $1 and $2, as PostgreSQL itself does.
        with psycopg.RawCursor(connection) as cursor:
            return cursor.execute(sql, params).fetchall()
    return connection.execute(sql, params).fetchall()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--flavor", choices=[*FILES, "all"], default="all")
    parser.add_argument("--variable", default="ILOSTAT", help="a variable name (default ILOSTAT)")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--postgres", metavar="URI", help="a PostgreSQL address")
    where.add_argument("--duckdb", action="store_true", help="use DuckDB in memory instead")
    args = parser.parse_args()
    connection = connect(args)
    lens = SQLLens(connection)
    for flavor in FILES if args.flavor == "all" else [args.flavor]:
        title, file, dataset = FILES[flavor]
        lens.purge(dataset)
        lens.write(ir.parse(FIXTURES / file, dataset_id=dataset), dataset_id=dataset)
        print(f"{title} ({file}): {args.variable}")
        for code, label in rows(connection, QUERIES[flavor], (dataset, args.variable)):
            print(f"  {code}  {label}")


if __name__ == "__main__":
    main()
