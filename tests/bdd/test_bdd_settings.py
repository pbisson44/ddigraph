"""Steps for features/settings.feature.

``tests/conftest.py`` starts each test with no ``DDIGRAPH_*`` or ``NEO4J_*``
variable set and no ``.env`` read, so a scenario sees only what it sets.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from ddigraph.config import Settings, driver_kwargs

scenarios("features/settings.feature")


@dataclass
class Read:
    """The settings read, the driver options they give, and what was logged."""

    settings: Settings
    options: dict[str, Any]
    log: str


@given(parsers.parse('the environment sets {name} to "{value}"'))
def environment_sets(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)


@when("I read the settings", target_fixture="read")
def read_the_settings(caplog: pytest.LogCaptureFixture) -> Read:
    with caplog.at_level(logging.WARNING, logger="ddigraph.config"):
        settings = Settings()
        options = driver_kwargs(settings)
    return Read(settings, options, caplog.text)


@then(parsers.parse('the Neo4j URI is "{uri}"'))
def the_uri_is(read: Read, uri: str) -> None:
    assert read.settings.neo4j_uri == uri


@then(parsers.parse('the Neo4j database is "{database}"'))
def the_database_is(read: Read, database: str) -> None:
    assert read.settings.neo4j_database == database


@then("the driver gets no TLS options")
def no_tls_options(read: Read) -> None:
    assert read.options == {}


@then("a warning says the URI sets TLS itself")
def warning_says_so(read: Read) -> None:
    assert "sets TLS itself" in read.log
