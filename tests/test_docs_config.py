"""Keep the two Zensical configs in step.

``zensical.toml`` builds the English site and ``zensical.fr.toml`` the French
one, into ``site/fr``. Zensical has no i18n plugin, so the French file is a
full copy: these tests check that it differs from the English file only in
its French strings and paths, and that both sites hold the same pages, which
the language selector (``overrides/partials/alternate.html``) relies on.
"""

from __future__ import annotations

import copy
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
ENGLISH = REPO_ROOT / "zensical.toml"
FRENCH = REPO_ROOT / "zensical.fr.toml"


def _load(path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        project: dict[str, Any] = tomllib.load(handle)["project"]
    return project


def _pages(nav: list[Any]) -> list[Any]:
    """The nav with its titles dropped: the pages, in order, in their sections."""
    pages: list[Any] = []
    for entry in nav:
        ((_, value),) = entry.items()
        pages.append(value if isinstance(value, str) else _pages(value))
    return pages


def _titles(nav: list[Any]) -> list[str]:
    titles: list[str] = []
    for entry in nav:
        ((title, value),) = entry.items()
        titles.append(title)
        if not isinstance(value, str):
            titles.extend(_titles(value))
    return titles


def test_the_french_config_differs_only_in_its_french_strings_and_paths() -> None:
    """Put the English values back in the French keys, and the two files are equal."""
    english, french = _load(ENGLISH), _load(FRENCH)
    merged = copy.deepcopy(french)
    for key in (
        "site_description",
        "site_url",
        "copyright",
        "docs_dir",
        "site_dir",
        "edit_uri",
        "nav",
    ):
        merged[key] = english[key]
    merged["theme"]["language"] = english["theme"]["language"]
    palettes = zip(merged["theme"]["palette"], english["theme"]["palette"], strict=True)
    for palette, original in palettes:
        palette["toggle"]["name"] = original["toggle"]["name"]
    for link, original in zip(merged["extra"]["social"], english["extra"]["social"], strict=True):
        link["name"] = original["name"]
    del merged["markdown_extensions"]["toc"]["permalink_title"]

    assert merged == english


def test_the_french_config_builds_the_french_site() -> None:
    french = _load(FRENCH)

    assert french["docs_dir"] == "docs/fr"
    assert french["site_dir"] == "site/fr"
    assert french["theme"]["language"] == "fr"
    assert french["markdown_extensions"]["toc"]["permalink_title"] == "Lien permanent"


@pytest.mark.parametrize("path", [ENGLISH, FRENCH], ids=["en", "fr"])
def test_the_edit_links_are_set_by_hand(path: Path) -> None:
    r"""Zensical's default ``edit_uri`` breaks every page on Windows.

    Without one, Zensical 0.1 sets ``edit/master/<docs_dir>`` from a ``Path``,
    which Windows writes as ``docs\en``. Every page's edit link then fails to
    parse, and ``zensical serve`` and ``zensical build`` panic. CI builds the
    docs on Linux only, so this test is the check that runs on Windows too.
    """
    project = _load(path)

    assert project["edit_uri"] == f"edit/main/{project['docs_dir']}/"


@pytest.mark.parametrize("path", [ENGLISH, FRENCH], ids=["en", "fr"])
def test_the_language_links_match_the_site_urls(path: Path) -> None:
    """The selector builds each link from ``extra.alternate``, so it must name each site's base."""
    english, french = _load(ENGLISH), _load(FRENCH)
    links = {alt["lang"]: alt["link"] for alt in _load(path)["extra"]["alternate"]}

    assert links == {
        "en": urlparse(english["site_url"]).path,
        "fr": urlparse(french["site_url"]).path,
    }


def test_both_navs_list_the_same_pages_in_the_same_order() -> None:
    assert _pages(_load(FRENCH)["nav"]) == _pages(_load(ENGLISH)["nav"])


def test_the_french_nav_is_translated() -> None:
    """Every English title that the French nav repeats is a name, not a missed translation."""
    english = _titles(_load(ENGLISH)["nav"])
    french = _titles(_load(FRENCH)["nav"])
    same = {title for title, other in zip(english, french, strict=True) if title == other}

    assert same == {
        "Backends",
        "Installation",
        "DDI-L FragmentInstance",
        "Neo4j",
        "RDF / SPARQL",
        "Gremlin",
        "NetworkX",
        "pandas",
        "PostgreSQL / DuckDB",
        "CLI",
        "Configuration",
        "Arrow Flight",
        "FAQ",
        "18. NetworkX",
        "19. pandas",
        "22. Gremlin",
    }


def test_both_sites_hold_the_same_pages() -> None:
    """A page in one language only would make the other language's selector link a 404."""

    def files(root: Path) -> set[str]:
        return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}

    english = files(REPO_ROOT / _load(ENGLISH)["docs_dir"])
    french = files(REPO_ROOT / _load(FRENCH)["docs_dir"])

    assert english == french
