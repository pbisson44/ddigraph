"""``bootstrap_schema`` runs the Neo4j lens's DDL, after the legacy drops when asked.

A recording driver stands in for Neo4j here; ``tests/test_load_live.py``
runs the same statements on a live server, a 0.5-style schema included.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

import pytest
from neo4j import Driver
from neo4j.exceptions import Forbidden

from ddigraph.graph.bootstrap import (
    _SHOW_CONSTRAINTS,
    _SHOW_INDEXES,
    bootstrap_schema,
    legacy_drops,
)
from ddigraph.lens.neo4j import Neo4jLens
from ddigraph.schema._generated import model


class _Result:
    def __init__(self, records: list[dict[str, str]]) -> None:
        self.records = records

    def __iter__(self) -> Any:
        return iter(self.records)

    def consume(self) -> None:
        return None


class _Tx:
    def __init__(self, driver: _Driver) -> None:
        self.driver = driver

    def run(self, query: str) -> _Result:
        self.driver.queries.append(query)
        return _Result([{"name": name} for name in self.driver.shown.get(query, [])])


class _Session:
    def __init__(self, driver: _Driver, database: str | None) -> None:
        self.driver = driver
        driver.databases.append(database)

    def __enter__(self) -> _Session:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def _execute(self, kind: str, fn: Callable[..., Any], *args: Any) -> Any:
        self.driver.functions.append((kind, fn))
        if self.driver.fail:
            raise Forbidden("schema writes not permitted")
        return fn(_Tx(self.driver), *args)

    def execute_read(self, fn: Callable[..., Any], *args: Any) -> Any:
        return self._execute("read", fn, *args)

    def execute_write(self, fn: Callable[..., Any], *args: Any) -> Any:
        return self._execute("write", fn, *args)


class _Driver:
    """Records each query, and answers the two SHOW queries with ``shown``."""

    def __init__(self, shown: dict[str, list[str]] | None = None, *, fail: bool = False) -> None:
        self.shown = shown or {}
        self.fail = fail
        self.queries: list[str] = []
        self.functions: list[tuple[str, Callable[..., Any]]] = []
        self.databases: list[str | None] = []

    def session(self, database: str | None = None) -> _Session:
        return _Session(self, database)


def _legacy_driver() -> _Driver:
    return _Driver(
        {
            _SHOW_CONSTRAINTS: ["constraint_1", "ddigraph_DDINode_key", "odd`name"],
            _SHOW_INDEXES: ["ddigraph_DDINode_urn", "index_2"],
        }
    )


def test_bootstrap_runs_the_lens_ddl_in_order() -> None:
    driver = _Driver()

    statements = bootstrap_schema(cast(Driver, driver), database="graphs")

    assert statements == Neo4jLens(cast(Driver, driver)).ddl() == list(model.DDL)
    assert driver.queries == list(model.DDL)
    assert {kind for kind, _fn in driver.functions} == {"write"}
    assert set(driver.databases) == {"graphs"}


def test_every_statement_is_named_and_idempotent() -> None:
    for statement in bootstrap_schema(cast(Driver, _Driver()), dry_run=True):
        assert " ddigraph_" in statement
        assert "IF NOT EXISTS" in statement


def test_nothing_creates_the_0_5_concept_name_constraint() -> None:
    """``Concept.name IS UNIQUE`` made a second dataset's load fail with ConstraintError."""
    statements = bootstrap_schema(cast(Driver, _Driver()), dry_run=True)

    assert not [s for s in statements if "Concept" in s and "UNIQUE" in s]
    assert [s for s in statements if "UNIQUE" in s] == [model.DDL[0]]


def test_a_dry_run_runs_nothing() -> None:
    driver = _Driver()

    assert bootstrap_schema(cast(Driver, driver), dry_run=True) == list(model.DDL)
    assert driver.queries == []


@pytest.mark.parametrize("timeout", [None, 12.0])
def test_the_transaction_timeout_rides_on_each_statement(timeout: float | None) -> None:
    driver = _Driver()

    bootstrap_schema(cast(Driver, driver), transaction_timeout=timeout)

    assert len(driver.functions) == len(model.DDL)
    assert all(getattr(fn, "timeout", None) == timeout for _kind, fn in driver.functions)


def test_a_missing_privilege_is_a_permission_error() -> None:
    with pytest.raises(PermissionError, match="lacks permission"):
        bootstrap_schema(cast(Driver, _Driver(fail=True)))


def test_legacy_drops_keep_the_ddigraph_names_and_quote_the_others() -> None:
    driver = _legacy_driver()

    drops = legacy_drops(cast(Driver, driver), database="graphs")

    assert drops == [
        "DROP CONSTRAINT `constraint_1` IF EXISTS",
        "DROP CONSTRAINT `odd``name` IF EXISTS",
        "DROP INDEX `index_2` IF EXISTS",
    ]
    assert driver.queries == [_SHOW_CONSTRAINTS, _SHOW_INDEXES]
    assert {kind for kind, _fn in driver.functions} == {"read"}
    assert set(driver.databases) == {"graphs"}


def test_the_index_query_leaves_out_lookup_indexes_and_constraint_indexes() -> None:
    assert "type <> 'LOOKUP'" in _SHOW_INDEXES
    assert "owningConstraint IS NULL" in _SHOW_INDEXES


def test_drop_legacy_drops_before_the_ddl() -> None:
    driver = _legacy_driver()

    statements = bootstrap_schema(cast(Driver, driver), drop_legacy=True)

    drops = legacy_drops(cast(Driver, _legacy_driver()))
    assert statements == drops + list(model.DDL)
    assert driver.queries == [_SHOW_CONSTRAINTS, _SHOW_INDEXES, *drops, *model.DDL]


def test_drop_legacy_in_a_dry_run_only_reads() -> None:
    driver = _legacy_driver()

    statements = bootstrap_schema(cast(Driver, driver), drop_legacy=True, dry_run=True)

    assert statements[:3] == legacy_drops(cast(Driver, _legacy_driver()))
    assert driver.queries == [_SHOW_CONSTRAINTS, _SHOW_INDEXES]
