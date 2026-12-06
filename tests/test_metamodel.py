"""The metamodel, ``src/ddigraph/mm/model/<flavor>.yaml``, against its build and the spec.

``scripts/build_metamodel.py`` writes one LinkML file per flavor from the
bundled XSDs. These tests check that the files are current; how the builder
reads an XSD; that every label and every relationship of the mapping spec
fits the model; and that the files round-trip.

The label and relationship checks go through the IR frontends' own tables,
which say which element each label comes from (``codebook._LABELS``, a DDI-L
label being its element's name, ``cdi._CLASSES``) and which reference or
association each relationship type comes from (``lifecycle.REFERENCE_TYPES``,
``cdi.ASSOCIATION_TYPES``, ``codebook._CONTAINS``).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import msgspec
import pytest

pytest.importorskip("yaml")

from lxml import etree

from ddigraph.ir import cdi, codebook, lifecycle
from ddigraph.mm import load_spec
from ddigraph.mm.model import (
    EXPERIMENTAL_MODEL_FLAVORS,
    MODEL_DIR,
    MODEL_FLAVORS,
    Attribute,
    Model,
    ModelClass,
    dump_model,
    load_model,
    model_hash,
)

SPEC = load_spec()
_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

#: Labels of the spec that no class of the model carries, and why.
_NO_CLASS = {
    ("system", "Dataset"): "the node ddigraph makes for each load; no DDI model has it",
    ("lifecycle", "Identifiable"): (
        "the label of a stub whose TypeOfObject the spec has no label for"
    ),
    **dict.fromkeys(
        [
            ("codebook", label)
            for label in (
                "AccessCondition AccessPolicy CodeList CodeScheme CollectionInstrument "
                "Comparison ControlConstruct Group LogicalRecord MethodologyNote "
                "PhysicalStructure ProcessingEvent QuestionFlow QuestionGrid QuestionItem "
                "Representation RepresentedVariable"
            ).split()
        ],
        "ddigraph 0.5's Codebook parser read its tags (qstnItem, logicalRecord and the "
        "like), which DDI-C 2.6 does not declare",
    ),
}

#: Relationship types ddigraph makes itself, and reference elements the model
#: does not hold as a reference, and why. Any other relationship fits the model.
_EDGES_EXCEPTED = {
    "IN_DATASET": "every node's link to the Dataset of its load",
    "HAS_ENTRY_POINT": "from the Dataset to a DDI-L file's top level, its TopLevelReference",
    "GOVERNED_BY": "from the Dataset to a Codebook access policy",
    **dict.fromkeys(
        (
            "DESCRIBES ASSOCIATED_WITH COVERS FUNDS CONTRIBUTES_TO INSTRUMENT_FOR REPRESENTS "
            "HAS_COMPARISON"
        ).split(),
        "a Codebook element's link to the Dataset it describes",
    ),
    **dict.fromkeys(
        ("IN_GRID", "IN_FLOW"), "a question item's place in a grid or flow, as ddigraph 0.5 made it"
    ),
    "CONTAINS": "a DDI-L node nested in another node",
    "ELSE_IF": "the order of an IfThenElse's ElseIf branches",
    "ExternalURLReference": "a URL (xs:anyURI) in OtherMaterialType, not a DDI reference",
    **dict.fromkeys(
        ("HighestLevelReference", "LowestLevelReference", "VariableValueReference"),
        "its type holds a reference (a GeographicLevelReference, a VariableReference) "
        "rather than being one",
    ),
    **dict.fromkeys(
        (
            "DefaultDateTimeDataTypeReference DefaultNumericDataTypeReference "
            "DefaultTextDataTypeReference NCubeInstanceReference"
        ).split(),
        "only the RecordLayoutType of the ncube and proprietary modules holds it, and the "
        "model keeps the first type of that name, physicaldataproduct.xsd's",
    ),
}

#: The Codebook relationships the frontend reads by ID (``codebook._references``),
#: by type and start label, and the IDREF slot each comes from: a path of slots
#: from the start's class, the last an XML attribute. The XSD gives an IDREF no
#: class, so such an edge fits when that slot exists and is a reference.
_IDREF_SLOTS = {
    ("GROUPS", "VarGroup"): ("var",),
    ("GROUPS", "CategoryGroup"): ("catgry",),
    ("GROUPS", "NCubeGroup"): ("nCube",),
    ("IN_FILE", "Variable"): ("location", "fileid"),
}

#: The child element each other Codebook relationship comes from, by type and start
#: label (``codebook._CONTAINS``): the edge fits when that slot ranges over its end.
_CHILD_SLOTS = {
    ("USES_CONCEPT", "Variable"): "concept",
    ("IN_UNIVERSE", "Variable"): "universe",
    ("ASKED_AS", "Variable"): "qstn",
    ("USES_CATEGORY", "Variable"): "catgry",
}


@pytest.fixture(scope="module")
def builder() -> Iterator[ModuleType]:
    """The builder script, imported as a module."""
    sys.path.insert(0, str(_SCRIPTS))
    try:
        import build_metamodel

        yield build_metamodel
    finally:
        sys.path.remove(str(_SCRIPTS))


# --- The build ----------------------------------------------------------------


def test_the_model_files_are_current(builder: ModuleType) -> None:
    assert builder.main(["--check"]) == 0


def test_check_names_a_stale_file_and_writes_nothing(
    builder: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(builder, "MODEL_DIR", tmp_path)
    monkeypatch.setattr(builder, "MODEL_FLAVORS", ("codebook",))
    monkeypatch.setattr(builder, "EXPERIMENTAL_MODEL_FLAVORS", ())
    stale = tmp_path / "codebook.yaml"
    stale.write_text("stale\n", encoding="utf-8")

    assert builder.main(["--check"]) == 1
    assert "codebook.yaml would change" in capsys.readouterr().err
    assert stale.read_text(encoding="utf-8") == "stale\n"

    assert builder.main([]) == 0
    assert builder.main(["--check"]) == 0
    assert stale.read_bytes() == (MODEL_DIR / "codebook.yaml").read_bytes()


def test_the_build_writes_every_flavor(builder: ModuleType) -> None:
    assert set(builder.FLAVORS) == {*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS}
    assert MODEL_FLAVORS == ("codebook", "lifecycle", "cdi")
    assert EXPERIMENTAL_MODEL_FLAVORS == ("lifecycle4", "cdi11")


_XSD = """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns="urn:test"
    targetNamespace="urn:test" elementFormDefault="qualified">{}</xs:schema>"""


def _build(
    builder: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    folder: Path,
    body: str,
    **flavor: object,
) -> Model:
    """Build a model from one XSD file holding ``body``."""
    folder.mkdir(exist_ok=True)
    (folder / "test.xsd").write_text(_XSD.format(body), encoding="utf-8")
    monkeypatch.setitem(builder.FLAVORS, "test", builder.Flavor(folder, "ddi-l", **flavor))
    model: Model = builder.build_model("test")
    return model


def test_a_class_is_a_complex_type_with_its_children_and_attributes(
    builder: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    model = _build(
        builder,
        monkeypatch,
        tmp_path / "xsd",
        """
        <xs:complexType name="IdentifiableType" abstract="true">
          <xs:sequence><xs:element ref="ID"/></xs:sequence>
          <xs:attribute name="lang" type="xs:language"/>
        </xs:complexType>
        <xs:complexType name="ReferenceType"><xs:sequence><xs:element ref="ID"/></xs:sequence>
        </xs:complexType>
        <xs:complexType name="CodeListType"><xs:complexContent>
          <xs:extension base="IdentifiableType"><xs:sequence>
            <xs:element ref="Code" maxOccurs="unbounded"/>
            <xs:choice><xs:element ref="Label"/><xs:element name="Note" type="xs:string"/>
            </xs:choice>
            <xs:element ref="CodeListReference" minOccurs="0"/>
            <xs:element ref="Construct"/>
          </xs:sequence>
          <xs:attribute name="kind" use="required"><xs:simpleType>
            <xs:restriction base="xs:NMTOKEN">
              <xs:enumeration value="open"/><xs:enumeration value="closed"/>
            </xs:restriction></xs:simpleType></xs:attribute>
          <xs:attribute name="count" type="xs:integer"/>
          </xs:extension></xs:complexContent>
        </xs:complexType>
        <xs:complexType name="CodeType"><xs:complexContent>
          <xs:restriction base="IdentifiableType">
            <xs:sequence><xs:element ref="ID"/></xs:sequence>
            <xs:attribute name="lang" use="prohibited"/>
          </xs:restriction></xs:complexContent>
        </xs:complexType>
        <xs:simpleType name="ColorType"><xs:restriction base="xs:string">
          <xs:enumeration value="red"/><xs:enumeration value="blue"/></xs:restriction>
        </xs:simpleType>
        <xs:element name="ID" type="xs:string"/>
        <xs:element name="Label" type="ColorType"/>
        <xs:element name="OtherList" type="CodeListType"/>
        <xs:element name="CodeList" type="CodeListType"/>
        <xs:element name="Code" type="CodeType"/>
        <xs:element name="CodeListReference" type="ReferenceType"/>
        <xs:element name="Construct" type="IdentifiableType" abstract="true"/>
        <xs:element name="Sequence" substitutionGroup="Construct"/>
        """,
        kinds=("MaintainableType", "VersionableType", "IdentifiableType"),
        reference_type="ReferenceType",
    )

    code_list = model.classes["CodeListType"]
    assert (code_list.is_a, code_list.abstract) == ("IdentifiableType", False)
    assert code_list.annotations == {
        "content": "(Code+,(Label|Note),CodeListReference?,Construct)",
        "element": "CodeList OtherList",
        "kind": "identifiable",
        "namespace": "urn:test",
    }
    slots = {
        name: (slot.range, slot.required, slot.multivalued, slot.annotations)
        for name, slot in code_list.attributes.items()
    }
    local, attribute = {"xml": "element"}, {"xml": "attribute"}
    element = {**local, "global": "true"}  # a ref to a global element
    assert slots == {
        "Code": ("CodeType", True, True, element),
        "CodeListReference": ("ReferenceType", False, False, {**element, "reference": "true"}),
        "Construct": ("IdentifiableType", True, False, element),
        "Label": ("ColorType", False, False, element),
        "Note": ("string", False, False, local),
        "count": ("integer", False, False, {**attribute, "type": "xs:integer"}),
        "kind": (
            "CodeListType_kind",
            True,
            False,
            {**attribute, "type": '{"base":"xs:NMTOKEN","enum":"CodeListType_kind"}'},
        ),
    }
    assert list(code_list.attributes) == sorted(code_list.attributes)
    assert model.classes["IdentifiableType"].abstract
    assert "lang" in model.classes["IdentifiableType"].attributes
    assert model.classes["CodeType"].annotations["derivation"] == "restriction"
    assert "lang" not in model.classes["CodeType"].attributes  # prohibited
    assert {name: list(enum.permissible_values) for name, enum in model.enums.items()} == {
        "CodeListType_kind": ["closed", "open"],
        "ColorType": ["blue", "red"],
    }
    document = model.classes["Document"]
    assert document.tree_root
    assert document.attributes["Construct"].annotations["abstract"] == "true"
    sequence = document.attributes["Sequence"]
    assert (sequence.range, sequence.annotations["substitutes"]) == (
        "IdentifiableType",
        "Construct",
    )
    assert document.attributes["CodeListReference"].annotations["reference"] == "true"
    assert document.attributes["Label"].annotations == {
        "namespace": "urn:test",
        "type": "#ColorType",  # Document's simple_types describes it
        "xml": "element",
    }
    assert (model.version, model.default_range, model.imports) == (
        "3.3",
        "string",
        ["linkml:types"],
    )


def test_a_reference_with_an_inline_type_points_to_the_class_its_targets_share(
    builder: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A DDI-L 4.0 TypeOfObject or a CDI validType lists the classes; CDI types lose XsdType."""
    ontology = tmp_path / "owl"
    ontology.mkdir()
    (ontology / "test.onto.ttl").write_text(
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "<http://example.org/cdi/Agent> a owl:Class .\n",
        encoding="utf-8",
    )
    allowed = "".join(f'<xs:enumeration value="{name}"/>' for name in ("Individual", "Machine"))
    model = _build(
        builder,
        monkeypatch,
        tmp_path / "xsd",
        f"""
        <xs:complexType name="AgentXsdType"/>
        <xs:complexType name="IndividualXsdType"><xs:complexContent>
          <xs:extension base="AgentXsdType"/></xs:complexContent></xs:complexType>
        <xs:complexType name="MachineXsdType"><xs:complexContent>
          <xs:extension base="AgentXsdType"/></xs:complexContent></xs:complexType>
        <xs:complexType name="StudyXsdType"><xs:sequence>
          <xs:element name="Study_has_Agent" minOccurs="0" maxOccurs="unbounded">
            <xs:complexType><xs:sequence><xs:element name="validType">
              <xs:simpleType><xs:restriction base="xs:NMTOKEN">{allowed}</xs:restriction>
              </xs:simpleType></xs:element></xs:sequence></xs:complexType>
          </xs:element>
          <xs:element name="MachineReference"><xs:complexType><xs:sequence>
            <xs:element name="TypeOfObject"><xs:simpleType><xs:restriction base="xs:string">
              <xs:enumeration value="Machine"/></xs:restriction></xs:simpleType></xs:element>
          </xs:sequence></xs:complexType></xs:element>
        </xs:sequence></xs:complexType>
        <xs:element name="Agent" type="AgentXsdType"/>
        """,
        ontology=ontology,
    )

    study = model.classes["Study"].attributes
    assert (study["Study_has_Agent"].range, study["Study_has_Agent"].multivalued) == ("Agent", True)
    association = study["Study_has_Agent"].annotations
    assert {key: association[key] for key in ("reference", "xml")} == {
        "reference": "true",
        "xml": "element",
    }
    assert json.loads(association["type"]) == {  # what a validator needs of its anonymous type
        "complex": {
            "content": "(validType)",
            "elements": {
                "validType": {
                    "type": {"base": "xs:NMTOKEN", "enumeration": ["Individual", "Machine"]}
                }
            },
            "namespace": "urn:test",
        }
    }
    assert study["MachineReference"].range == "Machine"
    agent = model.classes["Agent"]
    assert agent.class_uri == "http://example.org/cdi/Agent"
    assert agent.annotations == {"element": "Agent", "kind": "entity", "namespace": "urn:test"}
    assert model.classes["Individual"].is_a == "Agent"
    assert "kind" not in model.classes["Individual"].annotations  # no OWL class of that name


def test_a_codebook_type_carries_globals_through_extension_only(
    builder: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    model = _build(
        builder,
        monkeypatch,
        tmp_path / "xsd",
        """
        <xs:attributeGroup name="GLOBALS"><xs:attribute name="ID" type="xs:ID"/>
        </xs:attributeGroup>
        <xs:complexType name="baseElementType"><xs:attributeGroup ref="GLOBALS"/>
        </xs:complexType>
        <xs:complexType name="varType"><xs:complexContent>
          <xs:extension base="baseElementType"><xs:sequence>
            <xs:element ref="qstn" maxOccurs="unbounded"/></xs:sequence>
            <xs:attribute name="qstn" type="xs:IDREFS"/>
          </xs:extension></xs:complexContent></xs:complexType>
        <xs:complexType name="textType"><xs:complexContent>
          <xs:restriction base="baseElementType"/></xs:complexContent></xs:complexType>
        <xs:element name="var" type="varType"/>
        <xs:element name="qstn" type="textType"/>
        """,
    )

    var = model.classes["varType"]
    assert var.annotations["kind"] == "element"
    assert "kind" not in model.classes["textType"].annotations
    assert var.attributes["qstn"].range == "textType"
    idrefs = var.attributes["qstn_attribute"]
    assert (idrefs.range, idrefs.multivalued, idrefs.annotations) == (
        "string",
        True,
        {"reference": "true", "xml": "attribute", "type": "xs:IDREFS"},
    )
    assert model.classes["baseElementType"].attributes["ID"].annotations == {
        "xml": "attribute",
        "type": "xs:ID",
    }


def test_a_class_records_what_a_validator_needs(
    builder: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Content models, attributes and simple types, as the module's docstring encodes them."""
    folder = tmp_path / "xsd"
    folder.mkdir()
    schema = (
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" elementFormDefault="qualified" '
        'xmlns:xml="http://www.w3.org/XML/1998/namespace" {}>{}</xs:schema>'
    )
    (folder / "a.xsd").write_text(
        schema.format(
            'xmlns="urn:a" xmlns:b="urn:b" xmlns:h="http://www.w3.org/1999/xhtml" '
            'targetNamespace="urn:a"',
            """
            <xs:import namespace="http://www.w3.org/1999/xhtml" schemaLocation="x.xsd"/>
            <xs:import namespace="urn:b"/>
            <xs:simpleType name="CodeType"><xs:restriction base="xs:token">
              <xs:pattern value="[A-Z]{2}"/><xs:maxLength value="2"/></xs:restriction>
            </xs:simpleType>
            <xs:simpleType name="DateType"><xs:union memberTypes="xs:date xs:gYear"/>
            </xs:simpleType>
            <xs:simpleType name="CodesType"><xs:list itemType="CodeType"/></xs:simpleType>
            <xs:complexType name="BaseType"><xs:sequence>
              <xs:element name="Name" type="xs:string" minOccurs="2" maxOccurs="unbounded"/>
            </xs:sequence><xs:attribute name="id" type="xs:ID" use="required"/>
            <xs:attribute name="lang" type="xs:language"/></xs:complexType>
            <xs:complexType name="ItemType" mixed="true"><xs:complexContent>
              <xs:extension base="BaseType"><xs:choice maxOccurs="3">
                <xs:group ref="b:Names"/>
                <xs:any namespace="##other" processContents="lax"/>
                <xs:group ref="h:Block.mix"/>
                <xs:element ref="Note" maxOccurs="0"/>
              </xs:choice>
              <xs:attribute name="codes" type="CodesType"/>
              <xs:attribute ref="xml:lang"/>
              <xs:attribute name="when" type="DateType" fixed="2020"/>
              <xs:anyAttribute namespace="##targetNamespace ##local" processContents="skip"/>
            </xs:extension></xs:complexContent></xs:complexType>
            <xs:complexType name="NarrowType"><xs:complexContent>
              <xs:restriction base="BaseType"><xs:sequence>
                <xs:element name="Name" type="xs:string" minOccurs="2" maxOccurs="2" default="x"/>
              </xs:sequence><xs:attribute name="lang" use="prohibited"/></xs:restriction>
            </xs:complexContent></xs:complexType>
            <xs:complexType name="CountType"><xs:simpleContent>
              <xs:extension base="xs:integer"><xs:attribute name="unit"/></xs:extension>
            </xs:simpleContent></xs:complexType>
            <xs:complexType name="SmallCountType"><xs:simpleContent>
              <xs:restriction base="CountType"><xs:maxInclusive value="9"/></xs:restriction>
            </xs:simpleContent></xs:complexType>
            <xs:element name="Item" type="ItemType"/>
            <xs:element name="Note" type="xs:string" fixed="n"/>
            <xs:element name="Count" type="xs:integer" default="0"/>
            <xs:element name="Title" substitutionGroup="b:Title"/>
            """,
        ),
        encoding="utf-8",
    )
    (folder / "b.xsd").write_text(
        schema.format(
            'xmlns="urn:b" targetNamespace="urn:b"',
            """
            <xs:group name="Names"><xs:sequence><xs:element name="Alias" type="xs:string"/>
            </xs:sequence></xs:group>
            <xs:element name="Title" type="xs:string" abstract="true"/>
            <xs:element name="Item" type="xs:string"/>
            """,
        ),
        encoding="utf-8",
    )
    (folder / "xml.xsd").write_text(
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" '
        'targetNamespace="http://www.w3.org/XML/1998/namespace">'
        '<xs:attribute name="lang" type="xs:language"/></xs:schema>',
        encoding="utf-8",
    )
    monkeypatch.setitem(builder.FLAVORS, "test", builder.Flavor(folder, "ddi-l"))
    model = builder.build_model("test")

    classes = model.classes
    assert classes["BaseType"].annotations["content"] == "(Name{2,})"
    item = classes["ItemType"]
    assert item.annotations == {
        "any_attribute": "skip urn:a ##local",
        "content": "(({urn:b}Alias)|any[lax ##other=urn:a]|any[unread http://www.w3.org/1999/xhtml]){1,3}",
        "element": "Item",
        "mixed": "true",
        "namespace": "urn:a",
    }
    slots = {name: slot.annotations for name, slot in item.attributes.items()}
    assert slots["codes"]["type"] == "#CodesType"
    assert slots["lang"] == {
        "namespace": "http://www.w3.org/XML/1998/namespace",
        "type": "xs:language",
        "xml": "attribute",
    }
    assert (slots["when"]["type"], slots["when"]["fixed"]) == ("#DateType", "2020")
    assert slots["Alias"] == {"xml": "element"}  # a string: its range says it
    narrow = classes["NarrowType"].annotations
    assert (narrow["content"], narrow["prohibited"]) == ("(Name{2,2})", "lang")
    assert classes["NarrowType"].attributes["Name"].annotations["default"] == "x"
    assert classes["CountType"].annotations["simple"] == "xs:integer"
    assert json.loads(classes["SmallCountType"].annotations["simple"]) == {
        "base": "xs:integer",
        "maxInclusive": "9",
    }
    document = classes["Document"]
    # b.xsd's Title and Item are shadowed by a.xsd's, read first.
    assert document.annotations["shadowed"] == "{urn:b}Item {urn:b}Title"
    assert document.annotations["unread"] == "http://www.w3.org/1999/xhtml"
    assert json.loads(document.annotations["attributes"]) == {
        "{http://www.w3.org/XML/1998/namespace}lang": "xs:language"
    }
    assert json.loads(document.annotations["simple_types"]) == {
        "CodeType": {"base": "xs:token", "maxLength": 2, "pattern": ["[A-Z]{2}"]},
        "CodesType": {"list": "#CodeType"},
        "DateType": {"union": ["xs:date", "xs:gYear"]},
    }
    elements = document.attributes
    assert (elements["Note"].annotations["fixed"], elements["Note"].range) == ("n", "string")
    assert elements["Count"].annotations["default"] == "0"
    assert elements["Title"].annotations["head"] == "{urn:b}Title"
    assert "Note" not in item.annotations["content"]  # maxOccurs="0" is left out


def test_a_global_element_is_found_by_its_namespace(
    builder: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Codebook's ``format`` and DCMI's share a name; ``extent`` is DCMI's, typed by ``any``."""
    folder = tmp_path / "xsd"
    folder.mkdir()
    schema = '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" {}>{}</xs:schema>'
    (folder / "a.xsd").write_text(
        schema.format(
            'xmlns="urn:a" targetNamespace="urn:a"',
            '<xs:complexType name="ConceptType"/><xs:element name="format" type="ConceptType"/>',
        ),
        encoding="utf-8",
    )
    (folder / "b.xsd").write_text(
        schema.format(
            'xmlns="urn:b" xmlns:a="urn:a" targetNamespace="urn:b"',
            """
            <xs:complexType name="LiteralType"/>
            <xs:element name="any" type="LiteralType" abstract="true"/>
            <xs:element name="format" substitutionGroup="any"/>
            <xs:element name="extent" substitutionGroup="format"/>
            <xs:complexType name="CitationType"><xs:sequence>
              <xs:element ref="extent"/><xs:element ref="a:format"/>
            </xs:sequence></xs:complexType>
            """,
        ),
        encoding="utf-8",
    )
    monkeypatch.setitem(builder.FLAVORS, "test", builder.Flavor(folder, "ddi-c"))
    model = builder.build_model("test")

    document = model.classes["Document"].attributes
    assert (document["format"].range, document["format"].annotations["namespace"]) == (
        "ConceptType",
        "urn:a",
    )
    assert (document["extent"].range, document["extent"].annotations["substitutes"]) == (
        "LiteralType",
        "any",  # b:format, its head, is not the format the model keeps
    )
    assert model.classes["ConceptType"].annotations["element"] == "format"
    assert model.classes["LiteralType"].annotations["element"] == "any extent"
    citation = model.classes["CitationType"].attributes
    assert (citation["extent"].range, citation["format"].range) == ("LiteralType", "ConceptType")


@pytest.mark.parametrize(
    ("body", "error"),
    [
        (
            '<xs:complexType name="T"><xs:sequence><xs:element name="x"><xs:complexType/>'
            "</xs:element></xs:sequence></xs:complexType>",
            "T/x has an inline type it cannot read",
        ),
        ('<xs:complexType name="Document"/>', "a type is named Document"),
        (
            '<xs:complexType name="Pot_tint"/><xs:complexType name="Pot"><xs:sequence>'
            '<xs:element name="tint"><xs:simpleType><xs:restriction base="xs:string">'
            '<xs:enumeration value="red"/></xs:restriction></xs:simpleType></xs:element>'
            "</xs:sequence></xs:complexType>",
            "names used twice: ['Pot_tint']",
        ),
        (
            '<xs:complexType name="T"><xs:sequence><xs:element name="x" type="xs:string"/>'
            '<xs:element name="x" type="xs:integer"/></xs:sequence></xs:complexType>',
            "T.x is declared twice, differently",
        ),
    ],
)
def test_a_schema_the_model_cannot_hold_is_refused(
    builder: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    body: str,
    error: str,
) -> None:
    with pytest.raises(ValueError, match=re.escape(error)):
        _build(builder, monkeypatch, tmp_path / "xsd", body)


def test_the_models_hold_what_the_xsds_say() -> None:
    lifecycle_model = load_model("lifecycle")
    code_list = lifecycle_model.classes["CodeListType"]
    assert code_list.annotations["kind"] == "maintainable"
    assert "CodeList" in code_list.annotations["element"].split()
    assert code_list.attributes["Code"].range == "CodeType"
    cdi_model = load_model("cdi")
    denotes = cdi_model.classes["Code"].attributes["Code_denotes_Category"]
    assert (denotes.range, denotes.annotations["reference"]) == ("Category", "true")
    assert cdi_model.classes["InstanceVariable"].class_uri == (
        "http://ddialliance.org/Specification/DDI-CDI/1.0/RDF/InstanceVariable"
    )
    assert cdi_model.classes["InstanceVariable"].is_a == "RepresentedVariable"
    codebook_model = load_model("codebook")
    assert codebook_model.classes["varType"].annotations["kind"] == "element"
    extent = codebook_model.classes["Document"].attributes["extent"]  # DCMI Terms', not DDI's
    assert (extent.range, extent.annotations["substitutes"]) == ("SimpleLiteral", "any")
    assert "type" not in codebook_model.classes["pType"].attributes  # prohibited
    description = codebook_model.classes["developmentActivityType"].attributes["description"]
    assert description.annotations == {"xml": "element"}  # local, not dc:description
    lifecycle4_model = load_model("lifecycle4")
    assert lifecycle4_model.classes["CodeList"].annotations["kind"] == "maintainable"
    top = lifecycle4_model.classes["ItemContainerType"].attributes["TopLevelReference"]
    assert (top.range, top.annotations["reference"]) == ("ReferenceType", "true")
    assert load_model("cdi11").classes["InstanceVariable"].class_uri is not None


# --- Labels -------------------------------------------------------------------


def _frontend_label(flavor: str, name: str) -> str | None:
    """Return the label the flavor's frontend gives an element (or class) name."""
    if flavor == "lifecycle":
        return name if name in lifecycle._LABELS else None
    if flavor == "codebook":
        return codebook._label(etree.Element(name))
    return cdi._label(name)


def _classes_by_label(flavor: str) -> dict[str, set[str]]:
    """Map each label to the classes that carry it: by their elements, or their own name."""
    found: dict[str, set[str]] = {}
    for name, cls in load_model(flavor).classes.items():
        if cls.tree_root:
            continue
        for element in [*cls.annotations.get("element", "").split(), name]:
            label = _frontend_label(flavor, element)
            if label is not None:
                found.setdefault(label, set()).add(name)
    return found


@pytest.mark.parametrize("flavor", MODEL_FLAVORS)
def test_every_label_of_the_spec_is_a_class_of_its_model(flavor: str) -> None:
    labels = {label.name for label in SPEC.labels if label.flavor == flavor}
    excepted = {label for (of, label) in _NO_CLASS if of == flavor}

    assert labels - set(_classes_by_label(flavor)) == excepted

    print(f"{flavor}: {len(labels) - len(excepted)} labels found, {len(excepted)} excepted")


def test_the_label_exceptions_name_spec_labels() -> None:
    assert set(_NO_CLASS) <= {(label.flavor, label.name) for label in SPEC.labels}


# --- Relationships ------------------------------------------------------------


def _lineage(model: Model, name: str) -> list[str]:
    """Return a class and its ancestors, nearest first; a range that is no class alone."""
    chain = [name]
    while (parent := model.classes.get(chain[-1], ModelClass()).is_a) is not None:
        chain.append(parent)
    return chain


def _fits(model: Model, starts: set[str], ends: set[str], *, slot: str | None = None) -> bool:
    """Return whether a start class (or an ancestor) has a slot ranging over an end's lineage."""
    return any(
        attribute.range in _lineage(model, end)
        for start in starts
        for name in _lineage(model, start)
        for slot_name, attribute in model.classes.get(name, ModelClass()).attributes.items()
        if slot in (None, slot_name)
        for end in ends
    )


def test_every_cdi_association_fits_its_classes() -> None:
    """``<Source>_<verb>_<Target>``: Source has the slot, ranging over Target."""
    model = load_model("cdi")
    types = {rel.type for rel in SPEC.relationships if rel.start == ("cdi",)}
    for tag, type_ in cdi.ASSOCIATION_TYPES.items():
        match = re.match(r"^([A-Z]\w*)_(\w+)_([A-Z]\w*)$", tag)
        assert match is not None, tag
        source, _verb, target = match.groups()
        assert type_ in types
        assert _fits(model, {source}, {target}, slot=tag), tag
        assert model.classes[source].attributes[tag].annotations["reference"] == "true"
    assert types <= set(cdi.ASSOCIATION_TYPES.values())

    print(f"cdi: {len(cdi.ASSOCIATION_TYPES)} associations fit, 0 excepted")


def test_every_lifecycle_reference_is_a_reference_slot() -> None:
    """Every DDI-L reference the frontend reads is held as a reference, or substitutes one.

    DDI-L 3.3 gives a reference no target class (its ``TypeOfObject`` says it
    in the document), so a reference's range is ``ReferenceType``.
    """
    model = load_model("lifecycle")
    held = {
        name
        for cls in model.classes.values()
        if not cls.tree_root
        for name, attribute in cls.attributes.items()
        if attribute.annotations.get("reference") == "true"
    }
    (document,) = (cls for cls in model.classes.values() if cls.tree_root)

    def is_held(tag: str) -> bool:
        while tag not in held and tag in document.attributes:
            if document.attributes[tag].annotations.get("reference") != "true":
                return False
            tag = document.attributes[tag].annotations.get("substitutes", "")
        return tag in held

    missing = {tag for tag in lifecycle.REFERENCE_TYPES if not is_held(tag)}
    excepted = {tag for tag in _EDGES_EXCEPTED if tag.endswith("Reference")}
    assert missing == excepted
    types = {rel.type for rel in SPEC.relationships if rel.start == ("lifecycle",)}
    assert types - set(lifecycle.REFERENCE_TYPES.values()) <= set(_EDGES_EXCEPTED)

    print(
        f"lifecycle: {len(lifecycle.REFERENCE_TYPES) - len(missing)} references held, "
        f"{len(missing)} excepted"
    )


def _slot(model: Model, start: str, path: tuple[str, ...]) -> Attribute | None:
    """Return the slot a path of slot names reaches from a class, through ranges; or None."""
    found: Attribute | None = None
    for name in path:
        holders = [
            model.classes.get(cls, ModelClass()).attributes for cls in _lineage(model, start)
        ]
        found = next((attributes[name] for attributes in holders if name in attributes), None)
        if found is None:
            return None
        start = found.range
    return found


def _check_codebook_relationships(model: Model) -> tuple[int, int]:
    """Assert that every Codebook relationship fits the model; return (checked, excepted)."""
    classes = _classes_by_label("codebook")
    checked = excepted = 0
    for rel in SPEC.relationships:
        ends = [*rel.start, *rel.end]
        if not any(end.startswith("codebook.") for end in ends):
            continue
        for start in rel.start:
            for end in rel.end:
                (start_flavor, start_label), (end_flavor, end_label) = (
                    start.split("."),
                    end.split("."),
                )
                if rel.type in _EDGES_EXCEPTED or {
                    (start_flavor, start_label),
                    (end_flavor, end_label),
                } & set(_NO_CLASS):
                    excepted += 1
                    continue
                checked += 1
                starts, stops = classes[start_label], classes[end_label]
                path = _IDREF_SLOTS.get((rel.type, start_label))
                if path is not None:
                    slots = [_slot(model, name, path) for name in starts]
                    assert any(
                        slot is not None
                        and slot.annotations.get("reference") == "true"
                        and slot.annotations["xml"] == "attribute"
                        for slot in slots
                    ), (rel.type, start, end)
                else:
                    slot = _CHILD_SLOTS[rel.type, start_label]
                    assert _fits(model, starts, stops, slot=slot), (rel.type, start, end)
    return checked, excepted


def test_every_codebook_relationship_fits_its_classes() -> None:
    """S's class (or an ancestor) has the slot ``_CHILD_SLOTS`` names, ranging over T's class.

    The range may be an ancestor of T's class. A relationship read by ID
    instead has the IDREF slot ``_IDREF_SLOTS`` names.
    """
    checked, excepted = _check_codebook_relationships(load_model("codebook"))
    assert (checked, excepted) == (8, 22)

    print(f"codebook: {checked} relationships fit, {excepted} excepted")


@pytest.mark.parametrize(
    ("cls", "slot"),
    [
        ("varGrpType", "var"),
        ("catgryGrpType", "catgry"),
        ("nCubeGrpType", "nCube"),
        ("locationType", "fileid"),
        # A child element: other varType slots, such as TotlResp, range over an ancestor.
        ("varType", "concept"),
        ("varType", "universe"),
        ("varType", "qstn"),
        ("varType", "catgry"),
    ],
)
def test_a_codebook_relationship_needs_the_slot_it_comes_from(cls: str, slot: str) -> None:
    """Without the slot an edge comes from, the check fails, whatever other slots exist."""
    model = load_model("codebook")
    attributes = {name: a for name, a in model.classes[cls].attributes.items() if name != slot}
    classes = {
        **model.classes,
        cls: msgspec.structs.replace(model.classes[cls], attributes=attributes),
    }

    with pytest.raises(AssertionError):
        _check_codebook_relationships(msgspec.structs.replace(model, classes=classes))


def test_the_edge_exceptions_name_spec_types_and_xsd_references() -> None:
    types = {rel.type for rel in SPEC.relationships}
    for name in _EDGES_EXCEPTED:
        assert name in types or name in lifecycle.REFERENCE_TYPES, name
    assert {"IN_DATASET", "HAS_ENTRY_POINT", "IN_GRID", "IN_FLOW", "GOVERNED_BY"} <= set(
        _EDGES_EXCEPTED
    )


# --- Round trips --------------------------------------------------------------


@pytest.mark.parametrize("flavor", [*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS])
def test_a_model_file_loads_and_dumps_to_the_same_bytes(flavor: str) -> None:
    text = (MODEL_DIR / f"{flavor}.yaml").read_text(encoding="utf-8")
    model = load_model(flavor)

    assert dump_model(model) == text
    (document,) = (cls for cls in model.classes.values() if cls.tree_root)
    assert list(model.classes) == sorted(model.classes)
    assert document.attributes


def test_the_model_hash_is_stable_and_follows_the_stable_files(tmp_path: Path) -> None:
    folder = tmp_path / "model"
    shutil.copytree(MODEL_DIR, folder)
    assert model_hash(model_dir=folder) == model_hash() == model_hash()

    for flavor in MODEL_FLAVORS:
        path = folder / f"{flavor}.yaml"
        before = model_hash(model_dir=folder)
        path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        assert model_hash(model_dir=folder) != before
