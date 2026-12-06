"""The CDI frontend's tables against the XSD-derived ``_generated/cdi.py`` and the spec.

``ddigraph.ir.cdi`` names a label for some CDI classes and a relationship type
for some associations; every other class and association gets its label and
type by rule. These tests check that each name it gives is of something the
bundled XSD declares and that the spec has, so no table entry goes stale.
"""

from __future__ import annotations

from ddigraph.ir import cdi
from ddigraph.schema._generated.cdi import CDI_GENERATED_ASSOCIATIONS, CDI_GENERATED_ENTITIES
from ddigraph.schema._generated.model import LABELS, RELATIONSHIPS

_CDI_TYPES = {rel.type for rel in RELATIONSHIPS if rel.start == ("cdi",)}


def test_every_class_with_a_label_is_an_xsd_entity_with_a_spec_label() -> None:
    assert set(cdi._CLASSES) <= set(CDI_GENERATED_ENTITIES)
    assert {label for label, _properties in cdi._CLASSES.values()} <= set(LABELS["cdi"])


def test_every_spec_label_is_given_to_some_class() -> None:
    given = {label for label, _properties in cdi._CLASSES.values()} | {cdi.GENERIC}
    assert given == set(LABELS["cdi"])


def test_a_class_is_labelled_by_the_table_or_else_generic() -> None:
    assert cdi._label("WideDataSet") == "CDIDataSet"
    assert cdi._label("DataPoint") == cdi.GENERIC
    assert cdi._label("NoSuchClass") is None
    assert cdi._label("Code_denotes_Category") is None


def test_every_association_of_the_xsd_has_a_type_the_spec_has() -> None:
    assert set(cdi.ASSOCIATION_TYPES) == {assoc.tag for assoc in CDI_GENERATED_ASSOCIATIONS}
    assert set(cdi.ASSOCIATION_TYPES.values()) <= _CDI_TYPES


def test_an_association_is_named_by_its_verb_unless_the_table_names_it() -> None:
    assert set(cdi._ASSOCIATION_NAMES) <= set(cdi.ASSOCIATION_TYPES)
    assert cdi.ASSOCIATION_TYPES["DataSet_isStructuredBy_DataStructure"] == "IS_STRUCTURED_BY"
    assert cdi.ASSOCIATION_TYPES["Code_denotes_Category"] == "DENOTES"
    assert cdi.ASSOCIATION_TYPES["CodeList_has_Code"] == "HAS_CODE"
