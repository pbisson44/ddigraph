"""Tests for ``scripts/generate_metamodel_docs.py``: the metamodel page's table."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml")

from ddigraph.mm.model import (
    EXPERIMENTAL_MODEL_FLAVORS,
    MODEL_FLAVORS,
    Attribute,
    Model,
    ModelClass,
    load_model,
)

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import generate_metamodel_docs as docs  # noqa: E402


def test_the_pages_are_current(capsys: pytest.CaptureFixture[str]) -> None:
    assert docs.main(["--check"]) == 0
    assert capsys.readouterr().out.count("already up to date") == 2


def test_the_table_has_a_row_per_model_file_the_experimental_ones_marked() -> None:
    rows = docs.table("en").splitlines()

    assert rows[0] == (
        "| Flavor | Standard | Version | Classes | Enums | Identifiable classes | Size |"
    )
    flavors = (*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS)
    assert [row.split(" | ")[0] for row in rows[2:]] == [
        f"| `{flavor}`" + (" (experimental)" if flavor in EXPERIMENTAL_MODEL_FLAVORS else "")
        for flavor in flavors
    ]
    cdi = load_model("cdi")
    assert rows[4].split(" | ")[1:5] == ["DDI-CDI", "1.0", str(len(cdi.classes)), "16"]
    assert docs.table("fr").splitlines()[6].startswith("| `cdi11` (expérimentale) | DDI-CDI |")


def test_a_class_is_identifiable_by_its_kind_or_an_identifier_it_inherits() -> None:
    model = Model(
        id="x",
        name="x",
        prefixes={},
        default_prefix="x",
        default_range="string",
        imports=[],
        classes={
            "Document": ModelClass(tree_root=True, attributes={"identifier": Attribute()}),
            "Concept": ModelClass(attributes={"identifier": Attribute()}),
            "Category": ModelClass(is_a="Concept"),
            "Text": ModelClass(),
            "Scheme": ModelClass(annotations={"kind": "maintainable"}),
            "Entity": ModelClass(annotations={"kind": "entity"}),
        },
    )

    assert docs.identifiable(model) == 3


def test_check_names_a_stale_page_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stale = f"# Metamodel\n\nBefore.\n\n{docs.START}\n\n| old |\n\n{docs.END}\n\nAfter.\n"
    pages = {"en": tmp_path / "en.md", "fr": tmp_path / "fr.md"}
    for page in pages.values():
        page.write_text(stale, encoding="utf-8")
    monkeypatch.setattr(docs, "PAGES", pages)
    monkeypatch.setattr(docs, "REPO_ROOT", tmp_path)

    assert docs.main(["--check"]) == 1
    assert "DRIFT: en.md would change" in capsys.readouterr().out
    assert pages["en"].read_text(encoding="utf-8") == stale

    assert docs.main([]) == 0
    written = pages["fr"].read_text(encoding="utf-8")
    assert written == (
        f"# Metamodel\n\nBefore.\n\n{docs.START}\n\n{docs.table('fr')}\n{docs.END}\n\nAfter.\n"
    )
    assert docs.main(["--check"]) == 0


@pytest.mark.parametrize(
    "page", ["no markers\n", f"{docs.END}\n{docs.START}\n"], ids=["none", "reversed"]
)
def test_a_page_without_its_markers_is_refused(page: str) -> None:
    with pytest.raises(ValueError, match="the page needs"):
        docs.render(page, "en")
