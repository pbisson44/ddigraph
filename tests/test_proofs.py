"""Tests for ``proofs/``, the Lean 4 model of identity and of the memory lens (experimental).

The Lean model writes the text form of each identity in ``proofs/vectors.json``, and
:func:`test_the_model_writes_what_urn_text_writes` checks each line against
:func:`ddigraph.urn.text`. Both sides read that one file, so the vectors cannot drift. The
other checks need no Lean: the vectors cover each case the proof is about, the proofs pages show
every line the model prints, no declaration in ``proofs/`` is left unproved, and the project
needs no package.

The tests that run Lean find Lake from ``DDIGRAPH_LAKE``, or ``lake`` on ``PATH``, and skip
without it, as CI has no Lean. They build the project first (``lake build``).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import msgspec
import pytest

from ddigraph import urn

ROOT = Path(__file__).resolve().parents[1]
PROOFS = ROOT / "proofs"
VECTORS = PROOFS / "vectors.json"
#: The pages that show what ``lake exe vectors`` prints.
PAGES = [ROOT / "docs" / lang / "advanced" / "proofs.md" for lang in ("en", "fr")]

#: The main theorems, which ``proofs/Axioms.lean`` prints the axioms of.
THEOREMS = {
    "Ddigraph.Identity.text_injective",
    "Ddigraph.Lens.put_get",
    "Ddigraph.Lens.get_put",
}
#: Lean's standard axioms. ``sorryAx`` is not one: a proof left open depends on it.
STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

#: A proof left open (``sorry``, ``sorryAx``, ``admit``, ``stop``) or an assumption (an
#: ``axiom`` declaration). A cheap guard for CI, which has no Lean: ``#print axioms`` in
#: :func:`test_the_main_theorems_use_only_the_standard_axioms` is the full check.
_UNPROVED = re.compile(r"\b(?:sorry|sorryAx|admit|stop|axiom)\b")
#: One line of ``#print axioms``.
_AXIOMS = re.compile(r"'(?P<name>[^']+)' (?:depends on axioms: \[(?P<axioms>[^]]*)\]|does not)")
#: The command block for ``lake exe vectors`` on a page, and the output block after it.
_PRINTED = re.compile(
    r"```bash\nlake exe vectors vectors\.json\n```\n\n```text\n(?P<lines>.*?)\n```", re.S
)


def _vectors() -> list[urn.Identity]:
    return msgspec.json.decode(VECTORS.read_bytes(), type=list[urn.Identity])


def _run(lake: str, *args: str) -> str:
    """Run Lake in ``proofs/``, and return what it prints."""
    done = subprocess.run(
        [lake, *args],
        cwd=PROOFS,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=900,
        check=False,
    )
    assert done.returncode == 0, f"lake {' '.join(args)} failed:\n{done.stdout}\n{done.stderr}"
    return done.stdout


@pytest.fixture(scope="module")
def lake() -> str:
    """Return Lake, once the project is built; skip without Lake."""
    found = os.environ.get("DDIGRAPH_LAKE") or shutil.which("lake")
    if not found:
        pytest.skip("needs Lean 4: set DDIGRAPH_LAKE, or put lake on PATH")
    _run(found, "build")
    return found


def test_the_vectors_cover_each_case() -> None:
    vectors = _vectors()
    assert {type(vector) for vector in vectors} == {urn.Urn, urn.Scoped, urn.Derived}
    components = [
        value
        for vector in vectors
        for value in msgspec.structs.astuple(vector)
        if isinstance(value, str)
    ]
    for wanted in (":", "%", " "):
        assert any(wanted in value for value in components), wanted
    assert any(any(ord(char) > 0x7F for char in value) for value in components)
    assert any(any(ord(char) > 0xFFFF for char in value) for value in components)
    ordinals = {vector.ordinal for vector in vectors if isinstance(vector, urn.Derived)}
    assert ordinals >= {0, 9, 10, 2**64 - 1}


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.parts[-3])
def test_the_page_shows_all_the_model_prints(page: Path) -> None:
    found = _PRINTED.search(page.read_text(encoding="utf-8"))
    assert found, f"{page}: no output block after lake exe vectors"
    assert found["lines"].splitlines() == [urn.text(vector) for vector in _vectors()]


def test_no_declaration_is_left_unproved() -> None:
    sources = sorted(
        path for path in PROOFS.rglob("*.lean") if ".lake" not in path.relative_to(PROOFS).parts
    )
    assert len(sources) >= 4, sources
    for path in sources:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not _UNPROVED.search(line), f"{path.name}:{number}: {line.strip()}"


@pytest.mark.parametrize(
    "line", ["  sorry", "  exact sorryAx _ false", "  admit", "  stop", "axiom a : False"]
)
def test_the_search_finds_each_way_to_leave_a_proof_open(line: str) -> None:
    assert _UNPROVED.search(line)


def test_the_project_needs_no_package() -> None:
    assert "require" not in (PROOFS / "lakefile.toml").read_text(encoding="utf-8")
    manifest = json.loads((PROOFS / "lake-manifest.json").read_text(encoding="utf-8"))
    assert manifest["packages"] == []
    toolchain = (PROOFS / "lean-toolchain").read_text(encoding="utf-8").strip()
    assert toolchain == "leanprover/lean4:v4.35.0"


def test_the_model_writes_what_urn_text_writes(lake: str) -> None:
    lines = _run(lake, "exe", "vectors", str(VECTORS)).splitlines()
    assert lines == [urn.text(vector) for vector in _vectors()]


def test_the_main_theorems_use_only_the_standard_axioms(lake: str) -> None:
    found: dict[str, set[str]] = {}
    for match in _AXIOMS.finditer(_run(lake, "env", "lean", "Axioms.lean")):
        axioms = match["axioms"] or ""
        found[match["name"]] = {name.strip() for name in axioms.split(",") if name.strip()}
    assert set(found) == THEOREMS
    for name, axioms in found.items():
        assert axioms <= STANDARD_AXIOMS, f"{name} depends on {sorted(axioms)}"
