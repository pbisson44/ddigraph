"""Tests for ``scripts/release_notes.py``, which writes a GitHub release's notes."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import release_notes

CHANGELOG = """# Changelog

## 0.6.0 — 2026-12-03

### Fixed

- A fix.

## 0.5.1 — 2026-10-04

- An older fix.
"""


def test_the_section_runs_to_the_next_version() -> None:
    assert release_notes.section(CHANGELOG, "0.6.0") == "### Fixed\n\n- A fix."
    assert release_notes.section(CHANGELOG, "0.5.1") == "- An older fix."


def test_a_version_is_matched_whole() -> None:
    """``0.6`` is not ``0.6.0``, and a missing version has no section."""
    assert release_notes.section(CHANGELOG, "0.6") == ""
    assert release_notes.notes(CHANGELOG, "9.9.9", "o/r") == "See CHANGELOG.md for details.\n"


def test_short_notes_are_the_whole_section() -> None:
    assert release_notes.notes(CHANGELOG, "0.6.0", "o/r") == "### Fixed\n\n- A fix.\n"


def test_long_notes_are_cut_at_a_paragraph_and_link_the_changelog() -> None:
    paragraphs = "\n\n".join(f"- Entry {n} " + "x" * 80 for n in range(100))
    changelog = f"## 1.0.0\n\n{paragraphs}\n\n## 0.9.0\n"

    text = release_notes.notes(changelog, "1.0.0", "owner/repo", limit=2_000)

    assert len(text) <= 2_000
    assert "- Entry 0 " in text
    assert "- Entry 99 " not in text
    assert text.endswith(
        "[CHANGELOG.md](https://github.com/owner/repo/blob/v1.0.0/CHANGELOG.md).\n"
    )
    kept = text.split("\n\n---\n\n")[0]
    assert kept.endswith("x"), "the cut falls between entries, not inside one"


def test_the_real_changelog_fits_a_release() -> None:
    """The 0.6.0 notes are long; whatever their length, the release takes them."""
    changelog = release_notes.CHANGELOG.read_text(encoding="utf-8")
    version = "0.6.0"
    assert len(release_notes.notes(changelog, version, "o/r")) <= release_notes.LIMIT


def test_main_writes_the_notes(capsys: pytest.CaptureFixture[str]) -> None:
    assert release_notes.main(["0.6.0", "o/r"]) == 0
    assert capsys.readouterr().out.strip()
    assert release_notes.main([]) == 2
