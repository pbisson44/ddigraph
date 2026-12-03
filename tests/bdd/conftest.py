"""Steps the Gherkin features share (tests/bdd/features/*.feature).

The features describe ddigraph's user-facing behaviour in plain English;
the unit tests beside them pin the details. Each scenario runs in the
normal suite, with no network and no database.
"""

from __future__ import annotations

from pathlib import Path

from pytest_bdd import given, parsers, then, when

import ddigraph
from bdd.bdd_support import FIXTURES, Outcome, attempt


@given(parsers.parse('the DDI file "{name}"'), target_fixture="ddi_file")
def the_ddi_file(name: str) -> Path:
    path = FIXTURES / name
    assert path.is_file(), path
    return path


@when("I detect its flavor", target_fixture="outcome")
def detect_its_flavor(ddi_file: Path) -> Outcome:
    return attempt(lambda: ddigraph.detect(ddi_file))


@then(parsers.parse('it is refused with a ValueError that names "{text}"'))
def refused_naming(outcome: Outcome, text: str) -> None:
    assert isinstance(outcome.error, ValueError), outcome
    assert text in str(outcome.error)
