"""The SKOS and XKOS page's tables say what the RDF export writes.

``docs/{en,fr}/advanced/skos-xkos.md`` lists the published class of each
label, the published property of each graph property and the published
predicate of each relationship type. The vocabulary
(:mod:`ddigraph.rdf.vocabulary`) and the RDF lens decide them, so these tests
read the tables and compare them with the vocabulary, both ways: a row the
export does not back fails, and so does a mapping the page leaves out.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ddigraph.rdf import vocabulary as v
from ddigraph.schema._generated.model import LABELS, NODE_PROPERTIES, RELATIONSHIPS

DOCS = Path(__file__).resolve().parents[1] / "docs"
PAGES = [DOCS / lang / "advanced" / "skos-xkos.md" for lang in ("en", "fr")]

#: A table row: its first cell's names, and the published term it leads with.
_ROW = re.compile(r"^\| (?P<names>`[^|]+`) \| `(?P<term>(?:skos|xkos):\w+)`", re.MULTILINE)
_NAME = re.compile(r"`(\w+)`")

_LABELS = frozenset(label for flavor in LABELS.values() for label in flavor)
_TYPES = frozenset(spec.type for spec in RELATIONSHIPS)
_PROPERTIES = frozenset(prop.name for props in NODE_PROPERTIES.values() for prop in props)


def _short(iri: str | None) -> str | None:
    """Return a SKOS or XKOS IRI with its prefix, or None for any other."""
    for prefix, namespace in (("skos:", v.SKOS), ("xkos:", v.XKOS)):
        if iri and iri.startswith(namespace):
            return prefix + iri[len(namespace) :]
    return None


def _rows(page: Path) -> dict[str, str]:
    """Return each name the page's tables list, with the published term of its row."""
    found: dict[str, str] = {}
    for row in _ROW.finditer(page.read_text(encoding="utf-8")):
        for name in _NAME.findall(row.group("names")):
            found[name] = row.group("term")
    return found


def test_the_page_has_its_tables() -> None:
    for page in PAGES:
        assert len(_rows(page)) > 20, f"{page} lost its tables"


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.parent.name)
def test_the_class_table_is_the_vocabulary_s(page: Path) -> None:
    expected = {label: _short(v.standard_class_iri(label)) for label in _LABELS}
    expected = {label: term for label, term in expected.items() if term}
    documented = {name: term for name, term in _rows(page).items() if name in _LABELS}

    assert documented == expected


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.parent.name)
def test_the_relationship_table_is_what_the_export_writes(page: Path) -> None:
    """HAS_CATEGORY has no published predicate: the RDF lens writes its skos:inScheme.

    And a type whose published predicate depends on its start label has the
    row of that predicate (:data:`ddigraph.rdf.vocabulary.START_PREDICATES`).
    """
    expected = {rel_type: _short(v.predicate_iri(rel_type)) for rel_type in _TYPES}
    expected = {rel_type: term for rel_type, term in expected.items() if term}
    expected["HAS_CATEGORY"] = "skos:inScheme"
    for (_label, rel_type), iri in v.START_PREDICATES.items():
        term = _short(iri)
        assert term, iri
        expected[rel_type] = term
    documented = {name: term for name, term in _rows(page).items() if name in _TYPES}

    assert documented == expected


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.parent.name)
def test_the_property_table_is_what_a_skos_node_gets(page: Path) -> None:
    expected = {name: _short(v.property_iri(name, skos_typed=True)) for name in _PROPERTIES}
    expected = {name: term for name, term in expected.items() if term}
    documented = {name: term for name, term in _rows(page).items() if name in _PROPERTIES}

    assert documented == expected
