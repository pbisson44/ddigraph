"""Prepare a Neo4j database for the Neo4j lens.

:func:`bootstrap_schema` runs :meth:`Neo4jLens.ddl()
<ddigraph.lens.neo4j.Neo4jLens.ddl>`: the key constraint on ``:DDINode`` and
the range indexes, each named ``ddigraph_*`` and created ``IF NOT EXISTS``,
so running it again changes nothing. With ``drop_legacy`` it first drops
every other constraint and index but the ``LOOKUP`` ones, such as the
schema ddigraph 0.5 created, whose ``Concept.name IS UNIQUE`` constraint
makes a second dataset's load fail.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from neo4j import unit_of_work
from neo4j.exceptions import Forbidden

from ddigraph.lens.neo4j import Neo4jLens
from ddigraph.logging import get_logger

if TYPE_CHECKING:
    from neo4j import Driver, ManagedTransaction

logger = get_logger(__name__)

#: The prefix of every constraint and index name the lens's DDL creates.
PREFIX = "ddigraph_"

_SHOW_CONSTRAINTS = "SHOW CONSTRAINTS YIELD name RETURN name ORDER BY name"
# An index that backs a constraint goes with its constraint.
_SHOW_INDEXES = (
    "SHOW INDEXES YIELD name, type, owningConstraint\n"
    "WHERE type <> 'LOOKUP' AND owningConstraint IS NULL\n"
    "RETURN name ORDER BY name"
)


def legacy_drops(driver: Driver, *, database: str | None = None) -> list[str]:
    """Return the statements that drop every constraint and index not named ``ddigraph_*``.

    ``LOOKUP`` indexes are kept, and so is an index that backs a constraint:
    dropping the constraint drops it.

    Args:
        driver: A sync driver for the server.
        database: The database to read; None for the server's default.

    Returns:
        The ``DROP CONSTRAINT`` statements, then the ``DROP INDEX`` ones.
    """
    with driver.session(database=database) as session:
        constraints = session.execute_read(_names, _SHOW_CONSTRAINTS)
        indexes = session.execute_read(_names, _SHOW_INDEXES)
    drops = [f"DROP CONSTRAINT {_quoted(name)} IF EXISTS" for name in _legacy(constraints)]
    return drops + [f"DROP INDEX {_quoted(name)} IF EXISTS" for name in _legacy(indexes)]


def bootstrap_schema(
    driver: Driver,
    *,
    database: str | None = None,
    drop_legacy: bool = False,
    dry_run: bool = False,
    transaction_timeout: float | None = None,
) -> list[str]:
    """Create the lens's constraint and indexes, after dropping the legacy schema if asked.

    Args:
        driver: A sync driver for the server.
        database: The database to prepare; None for the server's default.
        drop_legacy: First run :func:`legacy_drops`.
        dry_run: Run nothing, and return the statements that would run.
        transaction_timeout: Server-side timeout in seconds for each
            statement's transaction. None leaves the server's default.

    Returns:
        The statements, in the order they run: the drops, then the DDL.

    Raises:
        PermissionError: If the Neo4j user lacks the schema privileges.
    """

    def run(tx: ManagedTransaction, statement: str) -> None:
        tx.run(statement).consume()

    if transaction_timeout is not None:
        # ``execute_write`` hands extra keywords to the function, not to the
        # transaction: the timeout has to ride on the function.
        run = unit_of_work(timeout=transaction_timeout)(run)
    try:
        statements = legacy_drops(driver, database=database) if drop_legacy else []
        statements += Neo4jLens(driver, database=database).ddl()
        if dry_run:
            return statements
        with driver.session(database=database) as session:
            for statement in statements:
                logger.info("Executing bootstrap query", extra={"query": statement})
                session.execute_write(run, statement)
    except Forbidden as exc:
        raise PermissionError(
            "Schema bootstrap failed because the Neo4j user lacks permission "
            "to show, create or drop constraints and indexes. Use a user with the schema "
            "privileges (e.g., `schema_admin` or `admin`), supply the correct "
            "database via DDIGRAPH_NEO4J_DATABASE (or the bare NEO4J_DATABASE "
            "name, which DDIGRAPH_NEO4J_DATABASE overrides), or "
            "pre-provision the schema manually before running ddigraph."
        ) from exc
    return statements


def _names(tx: ManagedTransaction, query: str) -> list[str]:
    return [record["name"] for record in tx.run(query)]


def _legacy(names: list[str]) -> list[str]:
    return [name for name in names if not name.startswith(PREFIX)]


def _quoted(name: str) -> str:
    """Return a schema name as a Cypher identifier: in backticks, each backtick doubled."""
    return "`" + name.replace("`", "``") + "`"


__all__ = ["PREFIX", "bootstrap_schema", "legacy_drops"]
