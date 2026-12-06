"""Tests for ``ddigraph.testing``: the generated documents are valid DDI.

Every document a strategy draws must validate against the bundled XSD of
its flavor, and be read without error, with recovery from XML errors turned
off: Codebook and DDI-L by today's parsers, CDI by the CDI frontend, since
the CDI documents are in the XSD's dialect, which today's CDI parser does
not read. These must come out of the parser: every Codebook variable, every
DDI-L fragment and reference, and every CDI object that has an identifier,
with every association. No element may have two labels in one language.

Today a Codebook ``catgry`` without an ID gets no Category, though it still
becomes a DDIGenericIdentifiable with a positional ID.
``test_expected_today_no_category_without_an_id`` records that; the
Codebook frontend gives it a Derived identity instead. A CDI object without
an identifier gets no node: a CDI identity is a URN or scoped, never
derived, which
``test_cdi_object_without_an_identifier_has_no_node`` records.

The coverage tests show that each strategy draws the cases other tests rely
on: odd IDs, elements without an ID, nested and ordered references,
references to what the document lacks, forward references, and labels in
several languages.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest
from hypothesis import Phase, find, given, settings, strategies as st
from lxml import etree

from ddigraph import ir, urn
from ddigraph.testing import cdi_wrappers, codebooks, fragment_instances
from ddigraph.validation import validate

CB = "{ddi:codebook:2_6}"
DDI = "{ddi:instance:3_3}"
R = "{ddi:reusable:3_3}"
D = "{ddi:datacollection:3_3}"
L = "{ddi:logicalproduct:3_3}"
CDI = "{http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
#: The label elements, which may carry ``xml:lang``.
LABELS = {f"{CB}labl", f"{R}Content", f"{R}String"}
#: A CDI label: a languageSpecificString, whose language is a child element.
CDI_LABEL = f"{CDI}languageSpecificString"


@pytest.fixture(scope="module")
def document_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One file each example overwrites; module-scoped so Hypothesis can reuse it."""
    return tmp_path_factory.mktemp("generated") / "document.xml"


def _tree(document: str) -> etree._Element:
    return etree.fromstring(document.encode("utf-8"))


def _write(path: Path, document: str) -> Path:
    path.write_text(document, encoding="utf-8")
    return path


def _label_languages(parent: etree._Element) -> list[str | None]:
    """Return the language of each label ``parent`` holds, None for one without."""
    languages = [child.get(XML_LANG) for child in parent if child.tag in LABELS]
    return languages + [
        child.findtext(f"{CDI}language") for child in parent if child.tag == CDI_LABEL
    ]


def _one_label_per_language(document: str) -> bool:
    """Whether no element has two labels in one language, or two without one."""
    for parent in _tree(document).iter():
        languages = _label_languages(parent)
        if len(languages) != len(set(languages)):
            return False
    return True


# -- the documents parse and validate -----------------------------------------


#: The loaded Hypothesis profile, or ``ci`` when none is: generated documents are slow.
PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


@settings(PROFILE, deadline=None)
@given(document=codebooks())
def test_codebooks_parse_and_validate(document_path: Path, document: str) -> None:
    path = _write(document_path, document)
    elements = list(_tree(document).iter(f"{CB}var"))
    chunks = ir.parse(path, dataset_id="generated", chunk_size=3, recover=False)
    variables = [
        node
        for chunk in chunks
        for node in chunk.nodes
        if node.label == "Variable" and node.unresolved is None
    ]
    assert len(variables) == len(elements)
    declared = {element.get("ID") for element in elements} - {None}
    assert declared <= {variable.properties.get("ddi_id") for variable in variables}
    assert _one_label_per_language(document)
    result = validate(path)
    assert result.valid, result.issues


@settings(PROFILE, deadline=None)
@given(document=fragment_instances())
def test_fragment_instances_parse_and_validate(document_path: Path, document: str) -> None:
    path = _write(document_path, document)
    report = ir.ParseReport()
    chunks = list(ir.parse(path, chunk_size=3, recover=False, report=report))
    keys = {node.key for chunk in chunks for node in chunk.nodes if node.unresolved is None}
    tree = _tree(document)
    for fragment in tree.findall(f"{DDI}Fragment"):
        content = fragment[0]
        identity = urn.Urn(
            *(content.findtext(f"{R}{name}", "") for name in ("Agency", "ID", "Version"))
        )
        assert urn.key(identity) in keys
    references = list(tree.iterfind(f"{DDI}Fragment//*[{R}TypeOfObject]"))
    top_level = tree.findall(f"{DDI}TopLevelReference")
    assert top_level
    assert report.references == len(references) + len(top_level)
    edges = [rel.type for chunk in chunks for rel in chunk.relationships]
    assert "HAS_ENTRY_POINT" in edges
    assert _one_label_per_language(document)
    result = validate(path)
    assert result.valid, result.issues


@settings(PROFILE, deadline=None)
@given(document=cdi_wrappers())
def test_cdi_wrappers_parse_and_validate(document_path: Path, document: str) -> None:
    path = _write(document_path, document)
    tree = _tree(document)
    identified = [entity for entity in tree if entity.find(f"{CDI}identifier") is not None]
    associations = [
        child for entity in tree for child in entity if "_" in etree.QName(child).localname
    ]
    report = ir.ParseReport()
    chunks = list(ir.parse(path, chunk_size=3, recover=False, report=report))
    nodes = [node for chunk in chunks for node in chunk.nodes if node.unresolved is None]
    assert len(nodes) == len(identified) + 1  # and the Dataset
    assert report.references == len(associations)
    assert _one_label_per_language(document)
    result = validate(path)
    assert result.valid, result.issues


def _draw_until(strategy: st.SearchStrategy[str], condition: Callable[[str], bool]) -> str:
    """Return the first document the strategy draws that has the case."""
    draw_until = settings(database=None, max_examples=2000, phases=[Phase.generate])
    return find(strategy, condition, settings=draw_until)


def test_cdi_object_without_an_identifier_has_no_node(tmp_path: Path) -> None:
    """A CDI identity is a URN or scoped, never derived, so a Concept with no identifier is lost."""
    cdi = _draw_until(
        cdi_wrappers(),
        lambda doc: any(entity.find(f"{CDI}identifier") is None for entity in _tree(doc)),
    )
    path = _write(tmp_path / "cdi.xml", cdi)
    concepts = [entity for entity in _tree(cdi) if entity.tag == f"{CDI}Concept"]
    assert [concept.find(f"{CDI}identifier") for concept in concepts] == [None]
    nodes = [node for chunk in ir.parse(path, recover=False) for node in chunk.nodes]
    assert [node for node in nodes if node.label == "CDIConcept"] == []
    assert len([node for node in nodes if node.unresolved is None]) == len(_tree(cdi))


def test_a_category_without_an_id_is_derived(tmp_path: Path) -> None:
    """A ``catgry`` with an ID is Scoped to the dataset; one without is Derived from its parent."""
    draw_until = settings(database=None, max_examples=2000, phases=[Phase.generate])
    codebook = find(
        codebooks(),
        lambda doc: any(cat.get("ID") is None for cat in _tree(doc).iter(f"{CB}catgry")),
        settings=draw_until,
    )
    path = _write(tmp_path / "codebook.xml", codebook)
    catgry = list(_tree(codebook).iter(f"{CB}catgry"))
    ids = sorted(cat.get("ID", "") for cat in catgry if cat.get("ID"))
    chunks = ir.parse(path, dataset_id="generated", chunk_size=3, recover=False)
    categories = [
        node
        for chunk in chunks
        for node in chunk.nodes
        if node.label == "Category" and node.unresolved is None
    ]
    assert len(categories) == len(catgry)
    scoped = [node for node in categories if isinstance(node.identity, urn.Scoped)]
    assert sorted(str(node.properties["ddi_id"]) for node in scoped) == ids
    derived = [node for node in categories if isinstance(node.identity, urn.Derived)]
    assert len(derived) == len(catgry) - len(ids) > 0


# -- the documents cover the hard cases ----------------------------------------


def _codebook_ids(document: str) -> list[str]:
    return [element.get("ID", "") for element in _tree(document).iter() if element.get("ID")]


def _lifecycle_ids(document: str) -> list[str]:
    return [element.text or "" for element in _tree(document).iter(f"{R}ID")]


def _cdi_ids(document: str) -> list[str]:
    tree = _tree(document)
    return [element.text or "" for element in tree.iter(f"{CDI}dataIdentifier", f"{CDI}value")]


def _languages(document: str) -> int:
    """Return the most languages any one parent's labels are in."""
    return max(
        len({lang for lang in _label_languages(parent) if lang})
        for parent in _tree(document).iter()
    )


def _lifecycle_targets(document: str) -> tuple[set[tuple[str, str]], set[str]]:
    """Return the Categories' (ID, version) pairs, and their IDs."""
    categories = {
        (category.findtext(f"{R}ID", ""), category.findtext(f"{R}Version", ""))
        for category in _tree(document).iter(f"{L}Category")
    }
    return categories, {id_ for id_, _ in categories}


def _lifecycle_references(document: str) -> list[tuple[str, str]]:
    return [
        (reference.findtext(f"{R}ID", ""), reference.findtext(f"{R}Version", ""))
        for reference in _tree(document).iter(f"{R}CategoryReference")
    ]


def _missing_category_id(document: str) -> bool:
    _, ids = _lifecycle_targets(document)
    return any(id_ not in ids for id_, _ in _lifecycle_references(document))


def _missing_category_version(document: str) -> bool:
    pairs, ids = _lifecycle_targets(document)
    return any(
        id_ in ids and (id_, version) not in pairs
        for id_, version in _lifecycle_references(document)
    )


def _forward_reference(document: str) -> bool:
    order = [fragment[0].tag for fragment in _tree(document).iter(f"{DDI}Fragment")]
    return order.index(f"{D}QuestionConstruct") < order.index(f"{D}QuestionItem")


def _cdi_triple(element: etree._Element | None) -> tuple[str, str, str]:
    """Return the agency, ID and version of a ddiIdentifier or a ddiReference."""
    if element is None:
        return "", "", ""
    names = ("registrationAuthorityIdentifier", "dataIdentifier", "versionIdentifier")
    agency, id_, version = (element.findtext(f"{CDI}{name}", "") for name in names)
    return agency, id_, version


def _cdi_declared(document: str) -> list[tuple[str, str, str]]:
    return [
        _cdi_triple(entity.find(f"{CDI}identifier/{CDI}ddiIdentifier"))
        for entity in _tree(document)
    ]


def _cdi_denoted(document: str) -> list[tuple[str, str, str]]:
    path = f".//{CDI}Code_denotes_Category/{CDI}ddiReference"
    return [_cdi_triple(reference) for reference in _tree(document).iterfind(path)]


def _missing_cdi_target(document: str) -> bool:
    declared = {id_ for _agency, id_, _version in _cdi_declared(document)}
    return any(id_ not in declared for _agency, id_, _version in _cdi_denoted(document))


def _missing_cdi_version(document: str) -> bool:
    declared = _cdi_declared(document)
    ids = {(agency, id_) for agency, id_, _version in declared}
    return any(
        (agency, id_) in ids and (agency, id_, version) not in declared
        for agency, id_, version in _cdi_denoted(document)
    )


def _out_of_order(references: list[str], declared: list[str]) -> bool:
    """Whether ``references`` names declared IDs in another order than the document.

    Only references to an ID the document declares count, each ID once, so a
    reference to a missing ID or a second reference to one ID cannot make
    the order differ.
    """
    refs = [reference for reference in dict.fromkeys(references) if reference in declared]
    return refs != [id_ for id_ in declared if id_ in refs]


def _codebook_group_reordered(document: str, group: str, attribute: str, member: str) -> bool:
    tree = _tree(document)
    declared = [element.get("ID", "") for element in tree.iter(f"{CB}{member}")]
    return any(
        _out_of_order(element.get(attribute, "").split(), declared)
        for element in tree.iter(f"{CB}{group}")
    )


def _sequence_reordered(document: str) -> bool:
    tree = _tree(document)
    declared = [element.findtext(f"{R}ID", "") for element in tree.iter(f"{D}QuestionConstruct")]
    references = [
        reference.findtext(f"{R}ID", "") for reference in tree.iter(f"{D}ControlConstructReference")
    ]
    return _out_of_order(references, declared)


def _codes_reordered(document: str) -> bool:
    tree = _tree(document)
    declared = [element.findtext(f"{R}ID", "") for element in tree.iter(f"{L}Category")]
    references = [
        reference.findtext(f"{R}ID", "") for reference in tree.iter(f"{R}CategoryReference")
    ]
    return _out_of_order(references, declared)


def _code_list_reordered(document: str) -> bool:
    tree = _tree(document)
    path = f"{CDI}identifier/{CDI}ddiIdentifier/{CDI}dataIdentifier"
    declared = [code.findtext(path, "") for code in tree.iter(f"{CDI}Code")]
    references = [
        reference.findtext(f"{CDI}ddiReference/{CDI}dataIdentifier", "")
        for reference in tree.iter(f"{CDI}CodeList_has_Code")
    ]
    return _out_of_order(references, declared)


def _cdi_forward_reference(document: str) -> bool:
    """Whether an association names an object declared after the one that holds it."""
    entities = list(_tree(document))
    position = {
        _cdi_triple(entity.find(f"{CDI}identifier/{CDI}ddiIdentifier")): index
        for index, entity in enumerate(entities)
    }
    return any(
        position.get(_cdi_triple(target), -1) > index
        for index, entity in enumerate(entities)
        for tag in ("Code_denotes_Category", "CodeList_has_Code")
        for target in entity.iterfind(f"{CDI}{tag}/{CDI}ddiReference")
    )


def _most(document: str, parent: str, child: str) -> int:
    return max((len(element.findall(child)) for element in _tree(document).iter(parent)), default=0)


_CASES: list[tuple[str, st.SearchStrategy[str], Callable[[str], bool]]] = [
    (
        "codebook variable without an ID",
        codebooks(),
        lambda doc: any(var.get("ID") is None for var in _tree(doc).iter(f"{CB}var")),
    ),
    (
        "codebook category without an ID",
        codebooks(),
        lambda doc: any(cat.get("ID") is None for cat in _tree(doc).iter(f"{CB}catgry")),
    ),
    (
        "codebook variable without a question",
        codebooks(),
        lambda doc: any(var.find(f"{CB}qstn") is None for var in _tree(doc).iter(f"{CB}var")),
    ),
    (
        "codebook question without an ID",
        codebooks(),
        lambda doc: any(qstn.get("ID") is None for qstn in _tree(doc).iter(f"{CB}qstn")),
    ),
    (
        "codebook category group without an ID",
        codebooks(),
        lambda doc: any(grp.get("ID") is None for grp in _tree(doc).iter(f"{CB}catgryGrp")),
    ),
    (
        "codebook ID outside ASCII",
        codebooks(),
        lambda doc: any(not id_.isascii() for id_ in _codebook_ids(doc)),
    ),
    (
        "codebook IDs with a middle dot and a combining mark",
        codebooks(),
        lambda doc: all(any(char in id_ for id_ in _codebook_ids(doc)) for char in "·\u0301"),
    ),
    (
        "codebook ID with a dot and a dash",
        codebooks(),
        lambda doc: any("." in id_ and "-" in id_ for id_ in _codebook_ids(doc)),
    ),
    (
        "codebook label in two languages",
        codebooks(),
        lambda doc: _languages(doc) >= 2,
    ),
    (
        "codebook variable group of three references",
        codebooks(),
        lambda doc: any(
            len(group.get("var", "").split()) >= 3 for group in _tree(doc).iter(f"{CB}varGrp")
        ),
    ),
    (
        "codebook category group nested in a variable",
        codebooks(),
        lambda doc: any(
            len(group.get("catgry", "").split()) >= 2
            for group in _tree(doc).iterfind(f".//{CB}var/{CB}catgryGrp")
        ),
    ),
    (
        "codebook variable group out of document order",
        codebooks(),
        lambda doc: _codebook_group_reordered(doc, "varGrp", "var", "var"),
    ),
    (
        "codebook category group out of document order",
        codebooks(),
        lambda doc: _codebook_group_reordered(doc, "catgryGrp", "catgry", "catgry"),
    ),
    (
        "lifecycle ID without a dot",
        fragment_instances(),
        lambda doc: any("." not in id_ for id_ in _lifecycle_ids(doc)),
    ),
    (
        "lifecycle ID with a symbol before the dot",
        fragment_instances(),
        lambda doc: any(set("*@$") & set(id_.split(".")[0]) for id_ in _lifecycle_ids(doc)),
    ),
    (
        "lifecycle ID with a colon",
        fragment_instances(),
        lambda doc: any(":" in id_ for id_ in _lifecycle_ids(doc)),
    ),
    (
        "lifecycle ID with a percent sign",
        fragment_instances(),
        lambda doc: any("%" in id_ for id_ in _lifecycle_ids(doc)),
    ),
    (
        "lifecycle ID with a slash",
        fragment_instances(),
        lambda doc: any("/" in id_ for id_ in _lifecycle_ids(doc)),
    ),
    (
        "lifecycle ID with a markup character",
        fragment_instances(),
        lambda doc: any("&" in id_ or "<" in id_ for id_ in _lifecycle_ids(doc)),
    ),
    (
        "lifecycle label in two languages",
        fragment_instances(),
        lambda doc: _languages(doc) >= 2,
    ),
    (
        "lifecycle sequence of two references",
        fragment_instances(),
        lambda doc: _most(doc, f"{D}Sequence", f"{D}ControlConstructReference") >= 2,
    ),
    (
        "lifecycle code list of three codes",
        fragment_instances(),
        lambda doc: _most(doc, f"{L}CodeList", f"{L}Code") >= 3,
    ),
    ("lifecycle sequence out of document order", fragment_instances(), _sequence_reordered),
    ("lifecycle codes out of document order", fragment_instances(), _codes_reordered),
    ("lifecycle reference to a missing ID", fragment_instances(), _missing_category_id),
    ("lifecycle reference to a missing version", fragment_instances(), _missing_category_version),
    ("lifecycle forward reference", fragment_instances(), _forward_reference),
    (
        "lifecycle second agency",
        fragment_instances(),
        lambda doc: len({agency.text for agency in _tree(doc).iter(f"{R}Agency")}) >= 2,
    ),
    (
        "cdi object without an identifier",
        cdi_wrappers(),
        lambda doc: any(entity.find(f"{CDI}identifier") is None for entity in _tree(doc)),
    ),
    (
        "cdi object with a non-DDI identifier",
        cdi_wrappers(),
        lambda doc: _tree(doc).find(f".//{CDI}nonDdiIdentifier/{CDI}value") is not None,
    ),
    (
        "cdi IDs with a colon, a percent sign and a space",
        cdi_wrappers(),
        lambda doc: all(any(char in id_ for id_ in _cdi_ids(doc)) for char in ":% "),
    ),
    (
        "cdi IDs with each markup character",
        cdi_wrappers(),
        lambda doc: all(any(char in id_ for id_ in _cdi_ids(doc)) for char in "&<'\""),
    ),
    ("cdi label in two languages", cdi_wrappers(), lambda doc: _languages(doc) >= 2),
    (
        "cdi code list of three codes",
        cdi_wrappers(),
        lambda doc: _most(doc, f"{CDI}CodeList", f"{CDI}CodeList_has_Code") >= 3,
    ),
    ("cdi code list out of document order", cdi_wrappers(), _code_list_reordered),
    ("cdi reference to a missing ID", cdi_wrappers(), _missing_cdi_target),
    ("cdi reference to a missing version", cdi_wrappers(), _missing_cdi_version),
    ("cdi forward reference", cdi_wrappers(), _cdi_forward_reference),
    (
        "cdi second agency",
        cdi_wrappers(),
        lambda doc: len({agency for agency, _id, _version in _cdi_declared(doc) if agency}) >= 2,
    ),
]


@pytest.mark.parametrize(
    ("strategy", "condition"),
    [pytest.param(strategy, condition, id=name) for name, strategy, condition in _CASES],
)
def test_strategy_draws_the_case(
    strategy: st.SearchStrategy[str], condition: Callable[[str], bool]
) -> None:
    """Some document the strategy draws has the case; no shrinking, it is not a failure."""
    find(
        strategy,
        condition,
        settings=settings(database=None, max_examples=2000, phases=[Phase.generate]),
    )
