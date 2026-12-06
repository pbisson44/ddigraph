"""Tests for the XSD-driven DDI-Codebook schema generator output.

Verifies that ``src/ddigraph/schema/_generated/codebook.py`` (produced by
``scripts/generate_schema_definitions.py``) and the Codebook frontend
(``ddigraph.ir.codebook``) agree: the frontend gives every in-scope element of
the XSD a label, and none of the layout markup.
"""

from __future__ import annotations

from pathlib import Path

from lxml import etree

from ddigraph.ir import codebook
from ddigraph.schema._generated.codebook import CODEBOOK_GENERATED_ELEMENTS

# CALS table / XHTML presentation markup. These elements appear in
# the XSD because the codebook spec lets data files include arbitrary
# tabular renderings, but they are not graph-relevant. The frontend
# gives them no label either.
_LAYOUT_TAGS: frozenset[str] = frozenset(
    {element.tag for element in CODEBOOK_GENERATED_ELEMENTS if element.is_layout}
)


def _labelled(tags: set[str]) -> set[str]:
    """Return the tags the Codebook frontend gives a label to."""
    return {tag for tag in tags if codebook._label(etree.Element(tag)) is not None}


def test_every_xsd_in_scope_codebook_element_has_a_label() -> None:
    in_scope_xsd = {element.tag for element in CODEBOOK_GENERATED_ELEMENTS if not element.is_layout}
    missing = sorted(in_scope_xsd - _labelled(in_scope_xsd))
    assert not missing, f"in-scope XSD codebook elements the frontend gives no label: {missing}"


def test_layout_elements_have_no_label() -> None:
    """Catches the regression of giving a CALS table tag a label."""
    leaked = sorted(_labelled(set(_LAYOUT_TAGS)))
    assert not leaked, f"layout-only XSD tags the frontend gives a label: {leaked}"


def test_layout_set_matches_xsd_coverage_audit() -> None:
    """The generator's layout-exclusion config must equal the audit script's.

    Both ``scripts/generate_schema_definitions.py:_DDI_C_LAYOUT_EXCLUDES``
    and ``scripts/xsd_coverage.py:DDI_C_LAYOUT_EXCLUDES`` are *config*
    sets applied to the model's GLOBALS elements. They must stay identical. Some
    entries in the config (e.g. ``entry``) never appear in
    the generated output because their XSD type does not inherit
    GLOBALS, so this test compares the config sets directly rather
    than what materially gets emitted.
    """
    import sys

    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    try:
        from generate_schema_definitions import (
            _DDI_C_LAYOUT_EXCLUDES as generator_excludes,
        )
        from xsd_coverage import DDI_C_LAYOUT_EXCLUDES as audit_excludes
    finally:
        sys.path.pop(0)
    assert set(generator_excludes) == set(audit_excludes), (
        f"generator layout config ({sorted(generator_excludes)}) "
        f"diverged from xsd_coverage.py ({sorted(audit_excludes)})"
    )


def test_generated_element_count_is_stable() -> None:
    """Sanity-check element counts so XSD swaps surface immediately.

    The DDI-C 2.6 XSD bundled in ``schemas/ddi-c`` declares 83 elements
    with GLOBALS; 10 of those are layout/presentation markup, leaving
    73 in-scope graph elements.
    """
    in_scope = sum(1 for el in CODEBOOK_GENERATED_ELEMENTS if not el.is_layout)
    layout = sum(1 for el in CODEBOOK_GENERATED_ELEMENTS if el.is_layout)
    assert in_scope == 73, f"unexpected in-scope codebook element count: {in_scope}"
    assert layout == 10, f"unexpected layout-element count: {layout}"
