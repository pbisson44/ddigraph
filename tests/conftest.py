import asyncio
import functools
import inspect
import os
import sys
import warnings
from pathlib import Path
from typing import Any

import pytest
from hypothesis import settings
from pydantic import AliasChoices

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# HYPOTHESIS_PROFILE=ci runs fewer examples, =deep many more. Without it,
# Hypothesis keeps its own default.
settings.register_profile("ci", max_examples=25)
settings.register_profile("deep", max_examples=500)
if os.environ.get("HYPOTHESIS_PROFILE"):
    settings.load_profile(os.environ["HYPOTHESIS_PROFILE"])

warnings.filterwarnings(
    "ignore",
    message=r"'asyncio\.iscoroutinefunction' is deprecated and slated for removal in Python 3\.16",
    category=DeprecationWarning,
    module=r"neo4j\._warnings",
)


@functools.cache
def _settings_variables() -> frozenset[str]:
    """Return the upper-case name of every variable ``Settings`` reads."""
    from ddigraph.config import Settings

    prefix = Settings.model_config.get("env_prefix", "")
    names: set[str] = set()
    for name, field in Settings.model_fields.items():
        alias = field.validation_alias
        if isinstance(alias, AliasChoices):
            names.update(str(choice).upper() for choice in alias.choices)
        elif isinstance(alias, str):
            names.add(alias.upper())
        else:
            names.add(f"{prefix}{name}".upper())
    return frozenset(names)


@pytest.fixture(autouse=True)
def _ignore_the_developers_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run each test as if no setting were set outside it.

    ``Settings`` reads ``DDIGRAPH_*`` and Aura's ``NEO4J_*`` names from the
    environment, and from a ``.env`` file in the working directory. Without
    this, an Aura ``.env`` in the checkout, or those names in the shell, gave
    the tests the developer's database and TLS settings. A test of the
    ``.env`` file asks for the ``dotenv`` fixture.
    """
    from ddigraph.config import Settings

    names = _settings_variables()
    for key in list(os.environ):
        if key.upper() in names:
            monkeypatch.delenv(key)
    monkeypatch.setitem(Settings.model_config, "env_file", None)


@pytest.fixture
def dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let ``Settings`` read the ``.env`` file in the working directory again."""
    from ddigraph.config import Settings

    monkeypatch.setitem(Settings.model_config, "env_file", ".env")


def pytest_pyfunc_call(pyfuncitem: Any) -> bool | None:
    testfunction = pyfuncitem.obj
    if inspect.iscoroutinefunction(testfunction):
        fixture_info = getattr(pyfuncitem, "_fixtureinfo", None)
        fixture_names = fixture_info.argnames if fixture_info is not None else ()
        kwargs = {name: pyfuncitem.funcargs[name] for name in fixture_names}
        asyncio.run(testfunction(**kwargs))
        return True

    return None
