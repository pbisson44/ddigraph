"""Steps for features/query.feature."""

from __future__ import annotations

import re

from pytest_bdd import given, parsers, scenarios, then, when

from bdd.bdd_support import FIXTURES
from ddigraph import ir
from ddigraph.ir.model import Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import Query, Row, asc, count, node, prop, run

scenarios("features/query.feature")


@given(
    parsers.parse('the DDI file "{name}" loaded into memory as "{dataset}"'),
    target_fixture="lens",
)
def loaded_into_memory(name: str, dataset: str) -> MemoryLens:
    lens = MemoryLens()
    lens.write(ir.parse(FIXTURES / name, dataset_id=dataset), dataset_id=dataset)
    return lens


@when("I ask for the name of each Variable, in order", target_fixture="rows")
def names_of_variables(lens: MemoryLens) -> list[Row]:
    query = Query(
        match=[node("v", "Variable")],
        returns=[prop("v", "name")],
        order_by=[asc(prop("v", "name"))],
    )
    return run(query, lens)


@then(parsers.re(r"the answer is (?P<names>.+)"))
def the_answer_is(rows: list[Row], names: str) -> None:
    assert [row[0] for row in rows] == [Text(name) for name in re.findall(r'"([^"]+)"', names)]


@when("I count the Variable nodes", target_fixture="rows")
def count_variables(lens: MemoryLens) -> list[Row]:
    return run(Query(match=[node("v", "Variable")], returns=[count()]), lens)


@then(parsers.parse("the count is {expected:d}"))
def the_count_is(rows: list[Row], expected: int) -> None:
    assert rows == [(expected,)]
