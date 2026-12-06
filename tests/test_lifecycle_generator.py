"""The DDI-L frontend's tables against the XSD-derived ``_generated/lifecycle.py`` and the spec.

``ddigraph.ir.lifecycle`` names a relationship type for some ``*Reference``
elements, and says where some labels keep their name; every other reference
and label follows a rule. These tests check that each entry names something
the bundled XSDs declare and the spec has, so no table entry goes stale.
"""

from __future__ import annotations

from ddigraph.ir import lifecycle
from ddigraph.schema._generated.lifecycle import (
    FRAGMENT_GENERATED_ENTITIES,
    FRAGMENT_GENERATED_REFERENCES,
)
from ddigraph.schema._generated.model import LABELS, RELATIONSHIPS

_XSD_REFERENCES = {ref.tag for ref in FRAGMENT_GENERATED_REFERENCES}
_LIFECYCLE_TYPES = {rel.type for rel in RELATIONSHIPS if rel.start == ("lifecycle",)}

# Spec labels that are no concrete XSD identifiable. ``Collection``'s type
# extends none of the three base types, ``DevelopmentActivity`` is an
# abstract substitution-group head, and ``Identifiable`` labels a stub whose
# TypeOfObject the spec has no label for.
_NOT_IN_THE_XSD = frozenset({"Collection", "DevelopmentActivity", "Identifiable"})


def test_every_spec_label_is_an_xsd_identifiable() -> None:
    generated = {entity.name for entity in FRAGMENT_GENERATED_ENTITIES}
    assert set(LABELS["lifecycle"]) - generated == _NOT_IN_THE_XSD


def test_every_reference_of_the_xsds_has_a_type_the_spec_has() -> None:
    """All but TOPLEVEL, which no fragment holds.

    A ``TopLevelReference`` is a FragmentInstance child: the frontend reads it
    as the Dataset's ``HAS_ENTRY_POINT``.
    """
    assert set(lifecycle.REFERENCE_TYPES) == _XSD_REFERENCES | {"ExternalURLReference"}
    assert set(lifecycle.REFERENCE_TYPES.values()) - _LIFECYCLE_TYPES == {"TOPLEVEL"}


def test_a_reference_is_named_by_its_tag_unless_the_table_names_it() -> None:
    assert set(lifecycle._REFERENCE_NAMES) - _XSD_REFERENCES == {"ExternalURLReference"}
    assert lifecycle.REFERENCE_TYPES["ArchiveReference"] == "ARCHIVE"
    assert lifecycle.REFERENCE_TYPES["CodeListReference"] == "USES_CODELIST"


def test_the_name_tables_name_spec_labels() -> None:
    labels = set(LABELS["lifecycle"])
    assert lifecycle._CONSTRUCT_NAMED <= labels
    assert lifecycle._NAME_ONLY <= labels
    assert not lifecycle._CONSTRUCT_NAMED & lifecycle._NAME_ONLY


def test_identifiable_kind_classification_is_consistent() -> None:
    """No XSD element should appear under more than one identifiable kind."""
    seen: dict[str, str] = {}
    duplicates: list[str] = []
    for entity in FRAGMENT_GENERATED_ENTITIES:
        previous = seen.get(entity.name)
        if previous is not None and previous != entity.kind:
            duplicates.append(f"{entity.name}: {previous} vs {entity.kind}")
        seen[entity.name] = entity.kind
    assert not duplicates, f"identifiable kind disagreement: {duplicates}"
