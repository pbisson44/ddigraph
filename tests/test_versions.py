"""ddigraph and ddigraph-core share one version, and the stand-in stays a stand-in.

ddigraph depends on ddigraph-core at its own version. The release publishes
the compiled wheels from ``rust/`` and the pure-Python stand-in from
``rust/fallback/`` under that version, so the three files must agree.
"""

from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FALLBACK = REPO_ROOT / "rust" / "fallback"


def _toml(path: Path) -> dict[str, object]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def test_ddigraph_ddigraph_core_and_the_stand_in_share_one_version() -> None:
    project = _toml(REPO_ROOT / "pyproject.toml")["project"]
    assert isinstance(project, dict)
    version = project["version"]
    cargo = _toml(REPO_ROOT / "rust" / "Cargo.toml")["workspace"]
    assert isinstance(cargo, dict)
    stand_in = _toml(FALLBACK / "pyproject.toml")["project"]
    assert isinstance(stand_in, dict)

    assert cargo["package"]["version"] == version
    assert stand_in["name"] == "ddigraph-core"
    assert stand_in["version"] == version
    assert f"ddigraph-core=={version}" in project["dependencies"]


def test_the_stand_in_raises_module_not_found_for_ddigraph_core() -> None:
    """The engine choice and pytest's importorskip both rely on this exact error."""
    probe = (
        f"import sys\nsys.path.insert(0, {str(FALLBACK)!r})\n"
        "import ddigraph_core\nprint('imported')\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert done.returncode != 0
    assert "ModuleNotFoundError: ddigraph-core has no compiled engine" in done.stderr
    assert "imported" not in done.stdout


def test_each_distribution_ships_the_repository_license() -> None:
    """MIT needs its notice in every copy, and a license file must sit in its project's folder.

    ``rust/`` (ddigraph-core) and ``rust/fallback/`` (its stand-in) each keep
    a copy of the repository's LICENSE; it must not drift.
    """
    license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    for folder in (REPO_ROOT / "rust", FALLBACK):
        assert (folder / "LICENSE").read_text(encoding="utf-8") == license_text, folder


def test_ddigraph_declares_the_schemas_licence() -> None:
    """The wheel ships the DDI Alliance's CC-BY-4.0 schemas, so its metadata says so."""
    project = _toml(REPO_ROOT / "pyproject.toml")["project"]
    assert isinstance(project, dict)
    assert project["license"] == "MIT AND CC-BY-4.0"
    assert "schemas/license.txt" in project["license-files"]
    assert "CC-BY-4.0" in (REPO_ROOT / "NOTICE").read_text(encoding="utf-8")
