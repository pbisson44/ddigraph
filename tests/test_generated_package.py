"""``scripts/generate_schema_definitions.py`` writes ``_generated/__init__.py`` too.

The package's docstring says what it holds, so it changes only with the
generator, like the modules beside it.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest

from ddigraph.schema import _generated

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


@pytest.fixture(scope="module")
def generator() -> Iterator[ModuleType]:
    sys.path.insert(0, str(_SCRIPTS))
    try:
        import generate_schema_definitions

        yield generate_schema_definitions
    finally:
        sys.path.remove(str(_SCRIPTS))


def test_the_committed_package_file_is_current(generator: ModuleType) -> None:
    assert generator._generate_package(write=False) == (
        False,
        "src/ddigraph/schema/_generated/__init__.py already up to date",
    )
    assert _generated.__doc__ and "Do not\nedit these modules by hand" in _generated.__doc__


def test_a_stale_package_file_is_drift_and_a_write_fixes_it(
    generator: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "src" / "ddigraph" / "schema" / "_generated"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text('"""Hand-edited."""\n')
    monkeypatch.setattr(generator, "GENERATED_DIR", package)

    changed, message = generator._generate_package(write=False)
    assert (changed, message.split(":")[0]) == (True, "DRIFT")
    assert generator._generate_package(write=True)[0]
    assert (package / "__init__.py").read_text() == Path(_generated.__file__).read_text()
    assert not generator._generate_package(write=False)[0]
