"""Tests for ``scripts/xsd_coverage.py --emission``: coverage by what the frontends emit.

The audit writes one minimal document per in-scope element, parses it with
an emitter, and counts the element when a node with the label the spec
gives it carries the element's ID. These tests run the IR frontends
(``ddigraph.ir.parse``) on every element of each flavor, and stand-in
emitters for the reasons an element is not emitted.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from lxml import etree

from ddigraph.schema._generated.model import LABELS

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import xsd_coverage as xc  # noqa: E402


def _chain(key: str, element: str) -> list[str]:
    spec = xc._EMISSION_FLAVORS[key]
    return xc._ancestor_chain(xc._content_model(spec.flavor), spec.root, element)


def _nothing(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
    return iter(())


# -- where each element goes -----------------------------------------------------


@pytest.mark.parametrize(
    ("key", "element", "chain"),
    [
        # Element references, through sequences, choices and complexContent.
        ("ddi_l", "Code", ["Fragment", "CodeList", "Code"]),
        # Fragment holds the abstract BaseLogicalProduct; LogicalProduct substitutes it.
        ("ddi_l", "LogicalProduct", ["Fragment", "LogicalProduct"]),
        (
            "ddi_l",
            "SpatialCoverage",
            ["Fragment", "ConceptualComponent", "Coverage", "SpatialCoverage"],
        ),
        # ComputationItem holds InParameter through its type's extension base.
        ("ddi_l", "InParameter", ["Fragment", "ComputationItem", "InParameter"]),
        ("ddi_c", "catgry", ["codeBook", "dataDscr", "var", "catgry"]),
        # notes holds ExtLink through the type it extends: a model group, in a restriction.
        ("ddi_c", "ExtLink", ["codeBook", "dataDscr", "notes", "ExtLink"]),
        # Wrapper holds every CDI class through a model group.
        ("ddi_cdi", "Code", ["Wrapper", "Code"]),
        # No element holds a CDI datatype, so it is the root of its own document.
        ("ddi_cdi", "Address", ["Address"]),
    ],
)
def test_ancestor_chain_is_the_shortest_the_xsd_allows(
    key: str, element: str, chain: list[str]
) -> None:
    assert _chain(key, element) == chain


def test_content_model_follows_extension_substitution_and_global_elements_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A restriction declares all its children; an XML attribute or local element is none.

    A local element is none even when a global element has its name (Codebook's
    ``developmentActivity/description`` is not ``dc:description``).
    """
    from ddigraph.mm.model import Attribute, Model, ModelClass

    element = Attribute(annotations={"xml": "element", "global": "true"})
    local = Attribute(annotations={"xml": "element"})
    model = Model(
        id="https://w3id.org/ddigraph/model/test",
        name="test",
        prefixes={},
        default_prefix="test",
        default_range="string",
        imports=["linkml:types"],
        classes={
            "Document": ModelClass(
                tree_root=True,
                attributes={
                    name: Attribute(range=f"{name}Type", annotations=annotations)
                    for name, annotations in {
                        "Base": {"namespace": "urn:a"},
                        "Wide": {"namespace": "urn:b"},
                        "Narrow": {"namespace": "urn:b"},
                        "Head": {"namespace": "urn:a", "abstract": "true"},
                        "Member": {"namespace": "urn:a", "substitutes": "Head"},
                        "Leaf": {"namespace": "urn:a"},
                    }.items()
                },
            ),
            "BaseType": ModelClass(attributes={"Leaf": element}),
            "WideType": ModelClass(
                is_a="BaseType",
                attributes={
                    "Head": element,
                    "local": local,
                    "Base": local,
                    "Narrow": Attribute(annotations={"xml": "attribute"}),
                },
            ),
            "NarrowType": ModelClass(is_a="BaseType", annotations={"derivation": "restriction"}),
        },
    )
    monkeypatch.setattr(xc, "_model", lambda flavor: model)

    content = xc._content_model.__wrapped__("test")

    assert content.children["Wide"] == ["Head", "Leaf", "Member"]
    assert content.children["Narrow"] == []
    assert content.children["Base"] == ["Leaf"]
    assert content.namespaces["Wide"] == "urn:b"
    assert content.abstract == {"Head"}


def test_codebook_content_model_reads_dublin_core_by_namespace() -> None:
    """DCMI Terms' extent stands for dc:any (in a citation), not for Codebook's own format."""
    model = xc._content_model("codebook")
    assert {"extent", "medium"} <= set(model.children["citation"])
    assert "extent" not in model.children["fileTxt"]  # fileTxt holds Codebook's format
    assert "tableOfContents" not in model.children["developmentActivity"]  # a local description


def test_cdi_document_gives_the_element_a_ddi_identifier() -> None:
    """The CDI dialect is the XSD's: identifier/ddiIdentifier, not Identifier/StringValue."""
    model = xc._content_model("cdi")
    targets = xc._emission_targets("ddi_cdi")
    root = etree.fromstring(xc._emission_document("cdi", model, ["Wrapper", "Code"], targets))
    cdi = "{http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/}"
    assert root.tag == f"{cdi}Wrapper"
    assert root.find(f"{cdi}identifier") is None  # a container is not in scope
    identifier = root.find(f"{cdi}Code/{cdi}identifier/{cdi}ddiIdentifier")
    assert identifier is not None
    assert identifier.findtext(f"{cdi}dataIdentifier") == xc.EMISSION_ID
    assert identifier.findtext(f"{cdi}registrationAuthorityIdentifier") == "emission"
    assert identifier.findtext(f"{cdi}versionIdentifier") == "1"


def test_document_gives_the_element_and_its_in_scope_ancestors_an_id() -> None:
    model = xc._content_model("lifecycle")
    document = xc._emission_document(
        "lifecycle", model, ["Fragment", "CodeList", "Code"], {"CodeList", "Code"}
    )
    root = etree.fromstring(document)
    assert root.tag == "{ddi:instance:3_3}FragmentInstance"
    fragment = root[0]
    assert fragment.tag == "{ddi:instance:3_3}Fragment"
    assert fragment.find("{ddi:reusable:3_3}ID") is None
    code_list = fragment[0]
    assert code_list.tag == "{ddi:logicalproduct:3_3}CodeList"
    assert code_list.findtext("{ddi:reusable:3_3}ID") == "emission-ancestor-2"
    code = code_list.find("{ddi:logicalproduct:3_3}Code")
    assert code is not None
    assert code.findtext("{ddi:reusable:3_3}Agency") == "emission"
    assert code.findtext("{ddi:reusable:3_3}ID") == xc.EMISSION_ID
    assert code.findtext("{ddi:reusable:3_3}Version") == "1"


def test_a_ddi_l4_document_holds_the_item_in_an_item_container() -> None:
    """Each item is a child of ItemContainer, with the URN, Agency, ID and Version 4.0 requires."""
    model = xc._content_model("lifecycle4")
    targets = xc._emission_targets("ddi_l4")
    root = etree.fromstring(
        xc._emission_document("lifecycle4", model, ["ItemContainer", "Category"], targets)
    )
    ddi = "{ddi:instance:4_0}"
    assert root.tag == f"{ddi}ItemContainer"
    (category,) = root
    assert [(etree.QName(child).localname, child.text) for child in category] == [
        ("URN", f"urn:ddi:emission:{xc.EMISSION_ID}:1"),
        ("Agency", "emission"),
        ("ID", xc.EMISSION_ID),
        ("Version", "1"),
    ]


def test_a_ddi_l4_reference_names_its_type_of_object() -> None:
    model = xc._content_model("lifecycle4")
    chain = ["ItemContainer", "Sequence", "ControlConstructReference"]
    document = xc._emission_document("lifecycle4", model, chain, {"Sequence"}, reference=True)
    reference = etree.fromstring(document)[0][-1]
    assert etree.QName(reference).localname == "ControlConstructReference"
    assert reference.findtext("{ddi:instance:4_0}ID") == xc.EMISSION_ID
    assert reference.findtext("{ddi:instance:4_0}TypeOfObject") == "Identifiable"


def test_ddi_l4_targets_are_the_items_of_item_container() -> None:
    from ddigraph.schema._generated.lifecycle4 import FRAGMENT_GENERATED_ENTITIES

    targets = xc._emission_targets("ddi_l4")
    assert targets == {item.name for item in FRAGMENT_GENERATED_ENTITIES}
    assert "TopLevelReference" not in targets


def test_codebook_targets_use_the_xsd_names() -> None:
    targets = xc._emission_targets("ddi_c")
    assert {"catgryGrp", "stdyDscr", "var"} <= targets
    assert len(targets) == len(xc._ddi_c_identifiable_elements() - xc.DDI_C_LAYOUT_EXCLUDES)


def test_targets_are_the_elements_the_nominal_audit_counts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The same elements, but for the CDI datatypes and containers, which are no nodes."""
    xc.run_audit(json_output=True, threshold=0.0)
    nominal = json.loads(capsys.readouterr().out)
    assert xc._emission_targets("ddi_l") == set(nominal["ddi_l"]["target"])
    cdi = set(nominal["ddi_cdi"]["target"])
    assert xc.DDI_CDI_VALUES | xc.DDI_CDI_CONTAINERS <= cdi
    assert xc._emission_targets("ddi_cdi") == cdi - xc.DDI_CDI_VALUES - xc.DDI_CDI_CONTAINERS
    # The nominal audit lowercases Codebook names.
    codebook = [name.lower() for name in xc._emission_targets("ddi_c")]
    assert sorted(codebook) == nominal["ddi_c"]["target"]


# -- which label each element should get ----------------------------------------


def test_cdi_values_are_the_datatypes_with_no_identifier() -> None:
    """The documented list is every global CDI element whose class holds no identifier."""
    model = xc._model("cdi")

    def identified(name: str) -> bool:
        while name in model.classes:
            if "identifier" in model.classes[name].attributes:
                return True
            name = model.classes[name].is_a or ""
        return False

    unidentified = {
        name
        for name, element in xc._global_elements("cdi").items()
        if "_" not in name and not identified(element.range)
    }
    assert unidentified - xc.DDI_CDI_CONTAINERS == xc.DDI_CDI_VALUES
    assert {"Address", "ObjectName", "Identifier"} <= xc.DDI_CDI_VALUES
    assert not {"Address", "Wrapper", "DDICDIModels"} & xc._emission_targets("ddi_cdi")
    # A datatype with an identifier of its own stays in scope.
    assert "CatalogDetails" in xc._emission_targets("ddi_cdi")


def test_codebook_labels_are_spec_labels_of_in_scope_elements() -> None:
    labels = set(LABELS["codebook"])
    assert set(xc.CODEBOOK_LABELS.values()) | {"DDIGenericIdentifiable"} <= labels
    assert set(xc.CODEBOOK_LABELS) <= xc._emission_targets("ddi_c")


@pytest.mark.parametrize(
    ("flavor", "element", "label"),
    [
        ("codebook", "var", "Variable"),
        ("codebook", "catgry", "Category"),
        ("codebook", "titlStmt", "DDIGenericIdentifiable"),
        ("lifecycle", "Code", "Code"),
        ("lifecycle", "Fragment", None),
        # A spec label that no table of today's write paths has.
        ("lifecycle", "Identifiable", "Identifiable"),
        ("cdi", "Code", "CDICode"),
        ("cdi", "MeasureComponent", "CDIDataStructureComponent"),
        ("cdi", "Notation", "CDIGenericEntity"),
        ("cdi", "Fragment", None),
        ("lifecycle4", "Category", "Category"),
        ("lifecycle4", "ItemContainer", None),
    ],
)
def test_expected_label(flavor: str, element: str, label: str | None) -> None:
    assert xc._expected_label(flavor, element) == label


# -- the IR frontends ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "elements"),
    [
        # Code and SpatialCoverage sit inside another item; today's parser dropped them.
        ("ddi_l", ["CodeList", "LogicalProduct", "Code", "SpatialCoverage", "InParameter"]),
        # Every element with a label of its own, and two generic ones.
        ("ddi_c", [*xc.CODEBOOK_LABELS, "titlStmt", "ExtLink"]),
        ("ddi_cdi", ["Code", "MeasureComponent", "CatalogDetails"]),
    ],
)
def test_frontends_on_a_slice(key: str, elements: list[str]) -> None:
    report = xc.emission_coverage(key, elements=elements)
    assert report["missing"] == {}
    assert report["target_count"] == report["emitted_count"] == len(elements)
    assert report["coverage_pct"] == 100.0


def test_frontends_emit_every_element() -> None:
    """The IR frontends emit every in-scope element of each flavor."""
    report = {key: xc.emission_coverage(key) for key in xc._EMISSION_FLAVORS}
    assert {key: (r["emitted_count"], r["target_count"]) for key, r in report.items()} == {
        "ddi_l": (189, 189),
        "ddi_c": (73, 73),
        "ddi_cdi": (159, 159),
    }
    assert all(r["missing"] == {} for r in report.values())


def test_the_lifecycle4_frontend_emits_every_item() -> None:
    """Experimental: every item a DDI-L 4.0 ItemContainer may hold comes out as its node."""
    report = xc.emission_coverage("ddi_l4")
    assert (report["emitted_count"], report["target_count"], report["missing"]) == (164, 164, {})
    assert report["coverage_pct"] == 100.0


def test_a_ddi_l4_item_is_measured_in_an_item_container() -> None:
    report = xc.emission_coverage("ddi_l4", _nothing, elements=["Category"])
    assert report["missing"] == {"Category": "dropped, in ItemContainer/Category"}


def test_ir_emitter_yields_nodes_with_their_identity_text(tmp_path: Path) -> None:
    """Each real node, with urn.text of its identity; a stub is not emitted."""
    path = tmp_path / "doc.xml"
    path.write_text(
        '<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
        'xmlns:d="ddi:datacollection:3_3"><Fragment><d:Sequence>'
        "<r:Agency>a.b</r:Agency><r:ID>s:1</r:ID><r:Version>1</r:Version>"
        "<d:ControlConstructReference><r:Agency>a.b</r:Agency><r:ID>gone</r:ID>"
        "<r:Version>1</r:Version><r:TypeOfObject>Sequence</r:TypeOfObject>"
        "</d:ControlConstructReference></d:Sequence></Fragment></FragmentInstance>",
        encoding="utf-8",
    )
    assert list(xc.ir_emitter(path, "lifecycle")) == [
        ("Dataset", "urn:ddigraph:scoped:emission:%3Adataset"),
        ("Sequence", "urn:ddi:a.b:s%3A1:1"),
    ]


# -- the emitter is an argument, and why an element is not emitted ---------------


def test_emitter_gets_each_document_with_the_parsers_flavor() -> None:
    calls: list[tuple[str, str]] = []

    def record(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
        calls.append((flavor, path.read_text(encoding="utf-8")))
        return iter(())

    xc.emission_coverage("ddi_cdi", record, elements=["Code", "Category"])
    assert [flavor for flavor, _ in calls] == ["cdi", "cdi"]
    assert all(f"<dataIdentifier>{xc.EMISSION_ID}</dataIdentifier>" in text for _, text in calls)


@pytest.mark.parametrize(
    ("nodes", "reason"),
    [
        ([], "dropped"),
        # The label is right, but the node does not carry the element's ID.
        ([("CodeList", "urn:ddi:emission:other:1")], "dropped"),
        (
            [("Wrong", f"urn:ddi:emission:{xc.EMISSION_ID}:1")],
            "wrong label Wrong (the spec says CodeList)",
        ),
    ],
)
def test_reason_an_element_is_not_emitted(nodes: list[tuple[str, str]], reason: str) -> None:
    report = xc.emission_coverage("ddi_l", lambda path, flavor: iter(nodes), elements=["CodeList"])
    assert report["missing"] == {"CodeList": f"{reason}, in Fragment/CodeList"}
    assert report["emitted_count"] == 0


def test_element_the_schema_gives_no_label() -> None:
    def everything(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
        yield "Fragment", xc.EMISSION_ID

    report = xc.emission_coverage("ddi_l", everything, elements=["Fragment"])
    assert report["missing"] == {"Fragment": "no label, in Fragment"}


def test_parser_error_fails_only_that_element() -> None:
    def fail_on_code(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
        if "<Code>" in path.read_text(encoding="utf-8"):
            raise ValueError("boom")
        yield "CDICategory", xc.EMISSION_ID

    report = xc.emission_coverage("ddi_cdi", fail_on_code, elements=["Code", "Category"])
    assert report["missing"] == {"Code": "error: ValueError: boom, in Wrapper/Code"}
    assert report["emitted_count"] == 1


# -- the audit and its command line ----------------------------------------------


def test_audit_fails_below_the_threshold(capsys: pytest.CaptureFixture[str]) -> None:
    assert xc.run_emission_audit(json_output=True, threshold=0.0, emitter=_nothing) == 0
    report = json.loads(capsys.readouterr().out)
    assert {key: flavor["target_count"] for key, flavor in report.items()} == {
        key: len(xc._emission_targets(key)) for key in ("ddi_l", "ddi_c", "ddi_cdi")
    }
    assert xc.run_emission_audit(threshold=0.1, emitter=_nothing) == 1
    captured = capsys.readouterr()
    assert "DDI-L emission" in captured.out
    assert "NOT EMITTED (189):" in captured.out
    assert "    - Code: dropped, in Fragment/CodeList/Code\n" in captured.out
    for label in ("DDI-L", "DDI-C", "DDI-CDI"):
        assert f"FAIL: {label} emission coverage 0.0% is below threshold 0.1%" in captured.err


def test_command_line_runs_the_frontends(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        sys, "argv", ["xsd_coverage.py", "--emission", "--json", "--emission-threshold", "100"]
    )
    assert xc.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert set(report) == {"ddi_l", "ddi_c", "ddi_cdi"}
    for flavor in report.values():
        assert flavor["emitted_count"] == flavor["target_count"] > 0
    # No coverage reaches 100.1%, so this fails whatever the parsers emit.
    monkeypatch.setattr(
        sys, "argv", ["xsd_coverage.py", "--emission", "--emission-threshold", "100.1"]
    )
    assert xc.main() == 1


def test_the_experimental_flavors_are_measured_only_when_asked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert xc.run_emission_audit(json_output=True, emitter=_nothing, experimental=True) == 0
    report = json.loads(capsys.readouterr().out)
    assert list(report) == ["ddi_l", "ddi_c", "ddi_cdi", "ddi_l4", "ddi_cdi11"]
    assert xc.run_emission_audit(threshold=0.1, emitter=_nothing, experimental=True) == 1
    assert "FAIL: DDI-L 4.0 emission coverage 0.0%" in capsys.readouterr().err

    calls: list[dict[str, object]] = []

    def record(**options: object) -> int:
        calls.append(options)
        return 0

    monkeypatch.setattr(xc, "run_emission_audit", record)
    for argv in (["--emission"], ["--emission", "--experimental"]):
        monkeypatch.setattr(sys, "argv", ["xsd_coverage.py", *argv])
        assert xc.main() == 0
    assert [call["experimental"] for call in calls] == [False, True]


def test_experimental_needs_the_emission_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["xsd_coverage.py", "--experimental"])
    with pytest.raises(SystemExit) as exit_info:
        xc.main()
    assert exit_info.value.code == 2


def test_command_line_runs_one_audit_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["xsd_coverage.py", "--emission", "--structural"])
    with pytest.raises(SystemExit) as exit_info:
        xc.main()
    assert exit_info.value.code == 2
