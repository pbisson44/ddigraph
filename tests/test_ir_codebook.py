"""The DDI-Codebook frontend, ``ddigraph.ir.codebook.chunks``.

Every stream goes through :func:`ir_checks.assert_conforms`, which checks the
IR rules and the mapping spec; the tests here check what the stream says.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from ir_checks import assert_conforms
from lxml import etree

import ddigraph.testing
from ddigraph import conform, urn
from ddigraph.ir import codebook
from ddigraph.ir.model import GraphChunk, Node, ParseReport, Text
from ddigraph.schema._generated import model
from ddigraph.utils.parsing import XMLEventReader, XMLLimitError, secure_iterparse, secure_parse

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "codebook_sample.xml"
MEMORY_LIMIT = 256 * 2**20
CODEBOOK_FIXTURES = sorted(
    path
    for path in FIXTURES.glob("*.xml")
    if etree.QName(secure_parse(path).getroot()).localname == "codeBook"
)
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
_GENERIC = "DDIGenericIdentifiable"


def _parse(
    path: Path,
    *,
    chunk_size: int = 200,
    dataset_id: str = "ds",
    dataset_name: str | None = None,
) -> tuple[list[GraphChunk], ParseReport]:
    report = ParseReport()
    stream = codebook.chunks(
        path,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        recover=True,
        huge_tree=False,
        resolve="exact",
        report=report,
        memory_limit=MEMORY_LIMIT,
    )
    return assert_conforms(stream, "codebook", report), report


def _write(tmp_path: Path, document: str) -> Path:
    path = tmp_path / "codebook.xml"
    path.write_text(document, encoding="utf-8")
    return path


def _nodes(stream: list[GraphChunk], label: str | None = None) -> list[Node]:
    return [node for chunk in stream for node in chunk.nodes if label in (None, node.label)]


def _ids(stream: list[GraphChunk]) -> dict[str, str]:
    """Map each key to the node's ``ddi_id``, or its label when it has none."""
    return {node.key: str(node.properties.get("ddi_id", node.label)) for node in _nodes(stream)}


def _edges(stream: list[GraphChunk], type_: str) -> list[tuple[str, str, int | None]]:
    """Return the edges of one type, ends by ``ddi_id`` (or label), sorted by start and ordinal."""
    ids = _ids(stream)
    edges = [
        (ids[rel.start], ids[rel.end], rel.ordinal)
        for chunk in stream
        for rel in chunk.relationships
        if rel.type == type_
    ]
    return sorted(edges, key=lambda edge: (edge[0], -1 if edge[2] is None else edge[2], edge[1]))


def _ordinals(nodes: list[Node]) -> list[int | None]:
    """Return each node's Derived ordinal, None for a node with another identity."""
    return [
        node.identity.ordinal if isinstance(node.identity, urn.Derived) else None for node in nodes
    ]


def _by_id(stream: list[GraphChunk], label: str) -> dict[str, Node]:
    return {str(node.properties["ddi_id"]): node for node in _nodes(stream, label)}


@pytest.mark.parametrize("path", CODEBOOK_FIXTURES, ids=lambda path: path.name)
def test_fixture_streams_conform_and_do_not_depend_on_chunk_size(path: Path) -> None:
    streams = {size: _parse(path, chunk_size=size)[0] for size in (1, 7, 200)}
    forms = [conform.canonical(stream) for stream in streams.values()]
    assert forms[0] == forms[1] == forms[2]
    for size, stream in streams.items():
        assert all(len(chunk.nodes) <= size for chunk in stream), size
    assert len(CODEBOOK_FIXTURES) >= 2


#: The loaded Hypothesis profile, or ``ci`` when none is: generated documents are slow.
PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


@settings(PROFILE, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(ddigraph.testing.codebooks())
def test_generated_codebooks_conform_and_hold_every_element(document: str) -> None:
    with tempfile.TemporaryDirectory() as directory:
        path = _write(Path(directory), document)
        runs = [_parse(path, chunk_size=size) for size in (1, 7, 200)]
        tree = secure_parse(path)
    forms = [conform.canonical(stream) for stream, _ in runs]
    assert forms[0] == forms[1] == forms[2]
    stream, report = runs[2]
    # The strategy's IDs are unique and its references resolve.
    assert report.conflicts == []
    assert report.unresolved == {}
    assert report.references == report.resolved

    def first_label(elem: etree._Element) -> Text:
        labl = elem.find("{*}labl")
        assert labl is not None and labl.text is not None
        return Text(labl.text, labl.get(_XML_LANG))

    variables = tree.findall(".//{*}var")
    assert len(_nodes(stream, "Variable")) == len(variables)
    for elem, node in zip(variables, _nodes(stream, "Variable"), strict=True):
        assert node.properties["name"] == Text(elem.get("name", ""))
        assert node.properties["label"] == first_label(elem)
        assert isinstance(node.identity, urn.Scoped if elem.get("ID") else urn.Derived)
    categories = tree.findall(".//{*}catgry")
    assert len(_nodes(stream, "Category")) == len(categories)
    for elem, node in zip(categories, _nodes(stream, "Category"), strict=True):
        assert node.properties["code"] == elem.findtext("{*}catValu")
        assert node.properties["label"] == first_label(elem)
        assert isinstance(node.identity, urn.Scoped if elem.get("ID") else urn.Derived)


_INSERTION = """<codeBook xmlns="ddi:codebook:2_6">
  <stdyDscr>
    <citation><titlStmt><titl>T</titl></titlStmt></citation>
    <stdyInfo><sumDscr><universe>Adults</universe></sumDscr></stdyInfo>
  </stdyDscr>
  <dataDscr>{var}
    <var name="A">
      <labl>Age</labl>
      <universe>Adults</universe>
      <qstn><qstnLit>How old?</qstnLit></qstn>
      <catgry><catValu>1</catValu><labl>Young</labl></catgry>{catgry}
      <catgry><catValu>2</catValu><labl>Old</labl></catgry>
    </var>
    <var name="B"><labl>Sex</labl><catgry><catValu>1</catValu><labl>F</labl></catgry></var>
  </dataDscr>
</codeBook>
"""


_NEW_VAR = '\n    <var name="Z"><labl>New</labl><catgry><catValu>9</catValu></catgry></var>'
_NEW_CATGRY = "\n      <catgry><catValu>5</catValu><labl>Middle</labl></catgry>"


def test_inserting_an_unrelated_element_changes_no_other_key(tmp_path: Path) -> None:
    before = _nodes(_parse(_write(tmp_path, _INSERTION.format(var="", catgry="")))[0])
    inserted = _INSERTION.format(var=_NEW_VAR, catgry=_NEW_CATGRY)
    after = _nodes(_parse(_write(tmp_path, inserted))[0])
    old_keys = {node.key for node in before}
    assert old_keys <= {node.key for node in after}
    new = [node for node in after if node.key not in old_keys]
    assert sorted(node.label for node in new) == ["Category", "Category", "Variable"]
    assert all(isinstance(node.identity, urn.Derived) for node in new)


_CITATIONS = """<codeBook><stdyDscr ID="s">
  <citation><titlStmt><titl>A</titl></titlStmt><rspStmt><AuthEnty>Jane</AuthEnty></rspStmt></citation>
  {citation}
  <citation><titlStmt><titl>B</titl></titlStmt><rspStmt><AuthEnty>Jane</AuthEnty></rspStmt></citation>
</stdyDscr></codeBook>
"""


def test_inserting_an_element_changes_no_key_inside_its_siblings(tmp_path: Path) -> None:
    # Each citation holds the same AuthEnty: its ordinal counts per citation.
    before = _nodes(_parse(_write(tmp_path, _CITATIONS.format(citation="")))[0])
    new = "<citation><titlStmt><titl>C</titl></titlStmt><rspStmt><AuthEnty>Jane</AuthEnty>"
    inserted = _CITATIONS.format(citation=f"{new}</rspStmt></citation>")
    after = _nodes(_parse(_write(tmp_path, inserted))[0])
    assert {node.key for node in before} <= {node.key for node in after}
    assert _ordinals([node for node in after if node.label == "Contributor"]) == [0, 0, 0]


def test_identical_elements_without_an_id_are_counted_not_dropped(tmp_path: Path) -> None:
    # Each <var> is read on its own, but they share the Dataset as parent.
    path = _write(
        tmp_path,
        '<codeBook><dataDscr><var name="A"><labl>X</labl></var></dataDscr>'
        '<dataDscr><var name="A"><labl>X</labl></var><var name="A"><labl>X</labl></var>'
        "</dataDscr></codeBook>",
    )
    stream, report = _parse(path)
    assert _ordinals(_nodes(stream, "Variable")) == [0, 1, 2]
    assert report.conflicts == []


def test_elements_without_an_id_get_a_derived_identity(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook><dataDscr><var name="A"><universe>Adults</universe>'
            "<catgry><catValu>1</catValu></catgry><catgry><catValu>1</catValu></catgry>"
            "</var></dataDscr></codeBook>",
        )
    )
    (dataset,) = _nodes(stream, "Dataset")
    (variable,) = _nodes(stream, "Variable")
    (universe,) = _nodes(stream, "Universe")
    categories = _nodes(stream, "Category")
    (data,) = _nodes(stream, "DDIGenericIdentifiable")

    def derived(parent: Node, node: Node, role: str, ordinal: int = 0) -> urn.Derived:
        assert model.ROLES[("codebook", node.label)] == role
        return urn.Derived(parent.key, role, urn.content_hash(dict(node.properties)), ordinal)

    assert variable.identity == derived(dataset, variable, "variable")
    assert universe.identity == derived(variable, universe, "universe")
    assert [node.identity for node in categories] == [
        derived(variable, categories[0], "category", 0),
        derived(variable, categories[1], "category", 1),
    ]
    # A DDIGenericIdentifiable is never a parent: the variable hangs off the Dataset.
    assert data.identity == derived(dataset, data, "generic_identifiable")
    assert data.properties["element_tag"] == "datadscr"
    assert _edges(stream, "USES_CATEGORY") == [
        ("Variable", "Category", 0),
        ("Variable", "Category", 1),
    ]


def test_every_scoped_identity_is_an_id_from_the_file() -> None:
    stream, _ = _parse(SAMPLE)
    ids = {elem.get("ID") for elem in secure_parse(SAMPLE).iter() if elem.get("ID")}
    scoped = {
        node.identity.local_id for node in _nodes(stream) if isinstance(node.identity, urn.Scoped)
    }
    assert scoped == ids | {":dataset"}
    assert not any(":" in local_id for local_id in scoped - {":dataset"})


def test_the_dataset_node_comes_first(tmp_path: Path) -> None:
    path = _write(tmp_path, '<codeBook><dataDscr><var ID="v1"/></dataDscr></codeBook>')
    stream, _ = _parse(path, dataset_id="  ds  ", dataset_name="Demo", chunk_size=1)
    dataset = stream[0].nodes[0]
    assert dataset.label == "Dataset"
    assert dataset.identity == urn.Scoped("ds", ":dataset")
    assert dataset.properties == {
        "dataset_id": "ds",
        "key_scheme": urn.KEY_SCHEME,
        "name": Text("Demo"),
    }
    assert all(rel.type != "IN_DATASET" for chunk in stream for rel in chunk.relationships)
    assert "name" not in _parse(path)[0][0].nodes[0].properties
    with pytest.raises(ValueError, match="dataset_id"):
        _parse(path, dataset_id=" ")


_MISSING = """<codeBook>
  <varGrp ID="vg" var="v1 nowhere"/>
  <dataDscr><var ID="v1"><location fileid="nofile"/></var></dataDscr>
</codeBook>
"""


def test_references_to_ids_the_file_lacks_end_at_stubs(tmp_path: Path) -> None:
    stream, report = _parse(_write(tmp_path, _MISSING), chunk_size=1)
    stubs = [node for node in _nodes(stream) if node.unresolved is not None]
    assert [(node.label, node.identity, node.unresolved) for node in stubs] == [
        ("Variable", urn.Scoped("ds", "nowhere"), "not_in_file"),
        ("DataFile", urn.Scoped("ds", "nofile"), "not_in_file"),
    ]
    assert all(node.properties == {} for node in stubs)
    # The stubs come after every real node.
    assert _nodes(stream)[-2:] == stubs
    assert _edges(stream, "GROUPS") == [("vg", "v1", 0), ("vg", "Variable", 1)]
    assert _edges(stream, "IN_FILE") == [("v1", "DataFile", None)]
    resolutions = {rel.end: rel.resolution for chunk in stream for rel in chunk.relationships}
    assert [resolutions[node.key] for node in stubs] == ["exact", "exact"]
    # A stub comes from the line of the first reference to it.
    assert [node.provenance.line for node in stubs if node.provenance] == [2, 3]
    assert (report.references, report.resolved, report.unresolved) == (3, 1, {"not_in_file": 2})


def test_a_stub_takes_the_label_of_the_first_reference(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><varGrp ID="vg" var="x"/><catgryGrp ID="cg" catgry="x"/></codeBook>',
        )
    )
    (stub,) = [node for node in _nodes(stream) if node.unresolved is not None]
    assert stub.label == "Variable"
    assert _edges(stream, "GROUPS") == [("vg", "Variable", 0)]
    assert report.unresolved == {"not_in_file": 1, "wrong_label": 1}


@pytest.mark.parametrize(
    ("groups", "reasons"),
    [
        (
            ('<varGrp ID="g1" var="missing"/>', '<varGrp ID="g2" var="c1"/>'),
            ["not_in_file", "wrong_label"],
        ),
        (
            ('<varGrp ID="g2" var="c1"/>', '<varGrp ID="g1" var="missing"/>'),
            ["wrong_label", "not_in_file"],
        ),
    ],
    ids=["missing first", "wrong label first"],
)
def test_unresolved_reasons_come_in_the_order_the_file_meets_them(
    tmp_path: Path, groups: tuple[str, str], reasons: list[str]
) -> None:
    """In document order, not alphabetical, nor the order ddigraph 0.5 settled them in."""
    variable = '<var ID="v1" name="v1"><catgry ID="c1"><catValu>1</catValu></catgry></var>'
    first, second = groups
    document = f"<codeBook><dataDscr>{first}{variable}{second}</dataDscr></codeBook>"
    _stream, report = _parse(_write(tmp_path, document))
    assert list(report.unresolved) == reasons


def test_two_references_to_one_node_are_one_edge(tmp_path: Path) -> None:
    # A variable in two segments of one file, a missing file twice, and a
    # second <qstn> with the ID of the first: each is one edge.
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><fileDscr ID="F1"/><dataDscr>'
            '<var ID="v1"><location fileid="F1"/><location fileid="F1"/></var>'
            '<var ID="v2"><location fileid="F9"/><location fileid="F9"/></var>'
            '<var ID="v3"><qstn ID="q1"/><qstn ID="q1"/></var>'
            "</dataDscr></codeBook>",
        ),
        chunk_size=1,
    )
    assert _edges(stream, "IN_FILE") == [("v1", "F1", None), ("v2", "DataFile", None)]
    assert _edges(stream, "ASKED_AS") == [("v3", "q1", None)]
    assert (report.references, report.resolved, report.unresolved) == (6, 4, {"not_in_file": 2})


def test_resolve_fail_raises_on_an_unresolved_reference(tmp_path: Path) -> None:
    for document, reason in (
        (_MISSING, "not_in_file"),
        ('<codeBook><varGrp ID="vg" var="c1"/><catgry ID="c1"/></codeBook>', "wrong_label"),
    ):
        path = _write(tmp_path, document)
        stream = codebook.chunks(
            path,
            dataset_id="ds",
            dataset_name=None,
            chunk_size=200,
            recover=True,
            huge_tree=False,
            resolve="fail",
            report=ParseReport(),
            memory_limit=MEMORY_LIMIT,
        )
        with pytest.raises(ValueError, match=reason):
            list(stream)


def test_resolve_fail_reports_the_conflicts_read_before_the_reference() -> None:
    """The sample's first unresolved reference, on line 64, comes before its other conflicts."""
    report = ParseReport()
    with pytest.raises(ValueError, match="wrong_label"):
        list(
            codebook.chunks(
                SAMPLE,
                dataset_id="ds",
                dataset_name=None,
                chunk_size=200,
                recover=True,
                huge_tree=False,
                resolve="fail",
                report=report,
                memory_limit=MEMORY_LIMIT,
            )
        )
    lines = [
        (c.label, c.kept.line, c.dropped.line) for c in report.conflicts if c.kept and c.dropped
    ]
    assert lines == [("QuestionItem", 35, 64)]


def test_a_repeated_var_id_is_one_conflict(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            "<codeBook><dataDscr>\n"
            '<var ID="v1" name="first"><catgry ID="c1"><catValu>1</catValu></catgry></var>\n'
            '<var ID="v1" name="second"><catgry ID="c9"/><universe>All</universe></var>\n'
            "</dataDscr></codeBook>",
        )
    )
    (conflict,) = report.conflicts
    (variable,) = _nodes(stream, "Variable")
    assert (conflict.key, conflict.label) == (variable.key, "Variable")
    assert conflict.kept is not None and conflict.dropped is not None
    assert (conflict.kept.line, conflict.dropped.line) == (2, 3)
    assert variable.properties["name"] == Text("first")
    # What hangs off the dropped variable goes with it.
    assert set(_by_id(stream, "Category")) == {"c1"}
    assert _nodes(stream, "Universe") == []


def test_a_conflict_takes_its_own_links_but_not_its_parents(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><catgryScheme ID="cs1"><catgry ID="c1"/></catgryScheme>'
            '<catgryScheme ID="cs2"><catgry ID="c1"/></catgryScheme>'
            '<dataDscr><var ID="v1"><catgry ID="c1"/></var></dataDscr></codeBook>',
        )
    )
    assert len(report.conflicts) == 2
    assert _edges(stream, "IN_SCHEME") == [("c1", "cs1", None)]
    assert _edges(stream, "USES_CATEGORY") == [("v1", "c1", 0)]


def test_a_key_first_held_inside_a_dropped_element_goes_to_the_next_one_read(
    tmp_path: Path,
) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            "<codeBook><dataDscr>\n"
            '<var ID="v1"><catgry ID="c1"/></var>\n'
            '<var ID="v1"><catgry ID="c9"><catValu>9</catValu></catgry></var>\n'
            '<var ID="v2"><catgry ID="c9"><catValu>8</catValu></catgry></var>\n'
            "</dataDscr></codeBook>",
        )
    )
    (category,) = (node for node in _nodes(stream, "Category") if node.properties["ddi_id"] == "c9")
    assert category.properties["code"] == "8"
    assert _edges(stream, "USES_CATEGORY") == [("v1", "c1", 0), ("v2", "c9", 0)]
    assert [
        (conflict.label, conflict.kept.line) for conflict in report.conflicts if conflict.kept
    ] == [("Variable", 2)]


def test_what_hangs_off_a_dropped_element_moves_no_ordinal(tmp_path: Path) -> None:
    """The first g2 is in a dropped g1, so it is not read: the second g2 is kept, from 0."""
    item = "<qstnItem><qstnLit>Same</qstnLit></qstnItem>"
    stream, _ = _parse(
        _write(
            tmp_path,
            f'<codeBook><var ID="v0"><qstnGrid ID="g1"/></var><var ID="v">'
            f'<qstnGrid ID="g1"><qstnGrid ID="g2">{item}<qstnItem ID="a"/></qstnGrid></qstnGrid>'
            f'<qstnGrid ID="g2">{item}<qstnItem ID="b"/></qstnGrid></var></codeBook>',
        )
    )
    assert _edges(stream, "IN_GRID") == [("QuestionItem", "g2", 0), ("b", "g2", 1)]
    (derived,) = (
        node for node in _nodes(stream, "QuestionItem") if "ddi_id" not in node.properties
    )
    assert isinstance(derived.identity, urn.Derived) and derived.identity.ordinal == 0
    assert "a" not in _ids(stream).values()


def test_a_reference_may_name_the_dataset_node(tmp_path: Path) -> None:
    """A Codebook ID cannot be ``:dataset``; one read past the XSD is a ``wrong_label``."""
    stream, report = _parse(
        _write(tmp_path, '<codeBook><varGrp ID="g" var=":dataset"/></codeBook>')
    )
    assert report.unresolved == {"wrong_label": 1}
    assert _edges(stream, "GROUPS") == []


def test_ordinals_count_per_parent(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook><var ID="v"><qstnGrid ID="g1"><qstnItem ID="a"/><qstnItem ID="b"/>'
            '</qstnGrid><qstnGrid ID="g2"><qstnItem ID="c"/><qstnItem ID="d"/></qstnGrid>'
            "</var></codeBook>",
        )
    )
    assert _edges(stream, "IN_GRID") == [
        ("a", "g1", 0),
        ("b", "g1", 1),
        ("c", "g2", 0),
        ("d", "g2", 1),
    ]


def test_a_conflict_on_a_generic_element_keeps_what_is_inside_it(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><dataDscr><var ID="x"/></dataDscr><stdyDscr ID="s">'
            '<stdyInfo ID="x"><universe ID="u">All</universe></stdyInfo></stdyDscr></codeBook>',
        )
    )
    assert [(conflict.label, conflict.key) for conflict in report.conflicts] == [
        ("Variable", urn.key(urn.Scoped("ds", "x")))
    ]
    assert set(_by_id(stream, "Universe")) == {"u"}


@pytest.mark.parametrize(
    ("document", "label", "lines"),
    [
        (
            '<codeBook>\n<dataDscr ID="x">\n<var ID="x"/>\n</dataDscr></codeBook>',
            _GENERIC,
            [(2, 3)],
        ),
        (
            '<codeBook>\n<stdyInfo ID="x">\n<sumDscr ID="x">\n<universe ID="x"/>\n'
            "</sumDscr></stdyInfo></codeBook>",
            _GENERIC,
            [(2, 4), (2, 3)],
        ),
        (
            '<codeBook><stdyDscr>\n<stdyInfo ID="x">\n<universe ID="x"/>\n</stdyInfo></stdyDscr>'
            "</codeBook>",
            _GENERIC,
            [(2, 3)],
        ),
        (
            '<codeBook>\n<var ID="x"/>\n<dataDscr ID="x"><var ID="y"/></dataDscr></codeBook>',
            "Variable",
            [(2, 3)],
        ),
    ],
    ids=["top-level", "generic-in-generic", "inside-a-node", "after-a-node"],
)
def test_the_first_element_with_an_id_is_kept(
    tmp_path: Path, document: str, label: str, lines: list[tuple[int, int]]
) -> None:
    # A generic element at the top level is read at its end, after the nodes
    # inside it, but it still comes first.
    stream, report = _parse(_write(tmp_path, document))
    assert [
        (conflict.kept.line, conflict.dropped.line)
        for conflict in report.conflicts
        if conflict.kept and conflict.dropped
    ] == lines
    assert {conflict.label for conflict in report.conflicts} == {label}
    (key,) = {conflict.key for conflict in report.conflicts}
    assert [node.label for node in _nodes(stream) if node.key == key] == [label]


def test_an_unlabelled_ancestor_with_the_same_id_is_no_conflict(tmp_path: Path) -> None:
    # <codeBook> has no label, so its ID is no node's and the var keeps its own.
    stream, report = _parse(
        _write(tmp_path, '<codeBook ID="x"><dataDscr><var ID="x"/></dataDscr></codeBook>')
    )
    assert report.conflicts == []
    assert set(_by_id(stream, "Variable")) == {"x"}


def test_a_generic_keeps_its_text_when_a_node_follows_it(tmp_path: Path) -> None:
    # A generic element is read at its end event, after the nodes inside it.
    document = '<codeBook><dataDscr><var name="A"/><labl>D</labl>{var}</dataDscr></codeBook>'
    before = _nodes(_parse(_write(tmp_path, document.format(var="")))[0], _GENERIC)
    after = _nodes(_parse(_write(tmp_path, document.format(var='<var name="Z"/>')))[0], _GENERIC)
    assert [node.key for node in after] == [node.key for node in before]
    assert [node.properties.get("label") for node in after] == [Text("D")]


def test_a_reference_to_a_node_of_another_label_is_dropped(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><varGrp ID="vg" var="c1 v1"/><dataDscr>'
            '<var ID="v1"><catgry ID="c1"/></var></dataDscr></codeBook>',
        )
    )
    assert _edges(stream, "GROUPS") == [("vg", "v1", 1)]
    assert (report.references, report.resolved, report.unresolved) == (3, 2, {"wrong_label": 1})


def test_text_keeps_its_language(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook xml:lang="en"><dataDscr><var ID="v1">'
            '<labl xml:lang="fr">Âge</labl><labl>Age</labl>'
            '<qstn ID="q"><qstnLit>How old?</qstnLit></qstn>'
            '<catgry ID="c"><catValu>1</catValu><labl xml:lang="">none</labl></catgry>'
            "</var></dataDscr></codeBook>",
        )
    )
    assert _by_id(stream, "Variable")["v1"].properties["label"] == Text("Âge", "fr")
    assert _by_id(stream, "Question")["q"].properties["question_text"] == Text("How old?", "en")
    category = _by_id(stream, "Category")["c"].properties
    assert (category["label"], category["code"]) == (Text("none", None), "1")


def test_a_language_is_read_as_a_tag(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook xml:lang="en_US"><dataDscr><var ID="v1"><labl>Age</labl>'
            '<qstn ID="q"><qstnLit xml:lang="not a tag">How old?</qstnLit></qstn>'
            "</var></dataDscr></codeBook>",
        )
    )
    assert _by_id(stream, "Variable")["v1"].properties["label"] == Text("Age", "en-US")
    assert _by_id(stream, "Question")["q"].properties["question_text"] == Text("How old?")


def test_links_follow_the_spec(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><stdyDscr ID="s"><citation ID="cit"><rspStmt>'
            '<AuthEnty ID="au">Jane</AuthEnty></rspStmt></citation></stdyDscr>'
            '<accessPolicy ID="ap">Open</accessPolicy>'
            '<qstnFlow ID="fl"><qstnItem ID="i1"><qstnLit>A</qstnLit></qstnItem>'
            '<qstnItem ID="i2"><qstnLit>B</qstnLit></qstnItem></qstnFlow>'
            '<qstn ID="qq"><qstnItem ID="i3"/>'
            "<ControlConstructReference>cc</ControlConstructReference></qstn>"
            '<sequence ID="cc"/></codeBook>',
        )
    )
    assert _edges(stream, "GOVERNED_BY") == [("Dataset", "ap", None)]
    assert _edges(stream, "IN_FLOW") == [("i1", "fl", 0), ("i2", "fl", 1)]
    assert _edges(stream, "PART_OF") == [("i3", "qq", None)]
    assert _edges(stream, "CONTRIBUTES_TO") == [("au", "Dataset", None)]
    assert _by_id(stream, "Contributor")["au"].properties["name"] == Text("Jane")
    assert sorted(_edges(stream, "USES_CONSTRUCT")) == [
        ("cc", "Dataset", None),
        ("qq", "cc", None),
    ]
    assert "external_references" not in _by_id(stream, "Question")["qq"].properties
    resolutions = {
        (rel.type, rel.end == _nodes(stream, "Dataset")[0].key): rel.resolution
        for chunk in stream
        for rel in chunk.relationships
    }
    assert resolutions[("DESCRIBES", True)] is None
    assert resolutions[("IN_FLOW", False)] == "exact"
    assert report.unresolved == {}


def test_list_properties_keep_their_order(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook><dataDscr><var ID="v1"><ExternalReference>r1</ExternalReference>'
            "<ExternalReference>r2</ExternalReference>"
            "<ControlConstructReference>cc</ControlConstructReference></var>"
            "</dataDscr></codeBook>",
        )
    )
    # Only a question's construct reference is an edge; a var's stays a value.
    assert _by_id(stream, "Variable")["v1"].properties["external_references"] == [
        "r1",
        "r2",
        "cc",
    ]


def test_ncube_groups_and_instruments_refer_by_id(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><dataDscr><nCube ID="n1"/><nCube ID="n2"/>'
            '<nCubeGrp ID="g"><nCubeRef>n1</nCubeRef><ncubeRef>n2</ncubeRef></nCubeGrp>'
            '</dataDscr><instrument ID="ins">'
            "<ControlConstructReference>seq</ControlConstructReference>"
            "<ControlConstructReference>other</ControlConstructReference>"
            '</instrument><sequence ID="seq"/></codeBook>',
        )
    )
    assert _edges(stream, "GROUPS") == [("g", "n1", 0), ("g", "n2", 1)]
    # An instrument uses its first construct only, as today's parser reads it.
    assert ("ins", "seq", None) in _edges(stream, "USES_CONSTRUCT")
    assert "other" not in _ids(stream).values()
    assert report.unresolved == {}


def test_an_ncube_group_refers_to_its_ncubes_through_its_ncube_attribute(tmp_path: Path) -> None:
    """DDI-C 2.6 declares ``nCubeGrp/@nCube`` (IDREFS), as ``varGrp/@var``."""
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><dataDscr><nCube ID="n1"/><nCube ID="n2"/>'
            '<nCubeGrp ID="g" nCube="n2 n1"/></dataDscr></codeBook>',
        )
    )
    assert _edges(stream, "GROUPS") == [("g", "n2", 0), ("g", "n1", 1)]
    assert report.unresolved == {}


def test_a_represented_variable_uses_the_concept_inside_it(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook><representedVariable ID="rv1"><concept ID="k1">Demographics</concept>'
            '</representedVariable><representedVariable ID="rv2"><concept>Economics</concept>'
            '</representedVariable><representedVariable ID="rv3" concept="k1"/></codeBook>',
        )
    )
    assert _edges(stream, "USES_CONCEPT") == [
        ("rv1", "k1", None),
        ("rv2", "Concept", None),
        ("rv3", "k1", None),
    ]
    assert [node.properties["name"] for node in _nodes(stream, "Concept")] == [
        Text("Demographics"),
        Text("Economics"),
    ]
    assert all(node.unresolved is None for node in _nodes(stream))
    assert report.unresolved == {}


def test_recover_reads_past_a_syntax_error(tmp_path: Path) -> None:
    path = _write(tmp_path, '<codeBook><dataDscr><var ID="v1"></dataDscr></codeBook>')
    assert set(_by_id(_parse(path)[0], "Variable")) == {"v1"}
    stream = codebook.chunks(
        path,
        dataset_id="ds",
        dataset_name=None,
        chunk_size=200,
        recover=False,
        huge_tree=False,
        resolve="exact",
        report=ParseReport(),
        memory_limit=MEMORY_LIMIT,
    )
    with pytest.raises(etree.XMLSyntaxError):
        list(stream)


def test_the_sample_holds_what_ddigraph_0_5_read() -> None:
    """The values ddigraph 0.5's Codebook parser read from the sample, frozen when it went."""
    stream, report = _parse(SAMPLE, dataset_id="codebook_sample")

    variables = _by_id(stream, "Variable")
    assert {
        id_: (
            node.properties["name"],
            node.properties["label"],
            node.properties.get("question_text"),
        )
        for id_, node in variables.items()
    } == {
        "v1": (Text("Age variable"), Text("Age"), Text("How old are you?")),
        "v2": (Text("Income"), Text("Income"), Text("What is your income?")),
        "v3": (Text("Zip"), Text("Zip"), None),
    }
    assert list(variables) == ["v1", "v2", "v3"]
    assert set(_by_id(stream, "Category")) == {"c1", "c2"}
    assert set(_by_id(stream, "QuestionItem")) == {"q1", "qi1", "qi_var"}

    # Codebook IDs are document-wide: the qstn "q1" comes after the qstnItem
    # "q1", so it is a Conflict, and v1's link to it names a QuestionItem.
    (question,) = _nodes(stream, "Question")
    assert isinstance(question.identity, urn.Derived)
    assert question.properties["question_text"] == Text("What is your income?")
    assert _edges(stream, "ASKED_AS") == [("v2", "Question", None)]
    assert sorted((conflict.label, conflict.key) for conflict in report.conflicts) == sorted(
        (label, urn.key(urn.Scoped("codebook_sample", id_)))
        for label, id_ in (("QuestionItem", "q1"), ("Universe", "u1"), ("Category", "c1"))
    )
    assert report.unresolved == {"wrong_label": 1}

    assert _edges(stream, "IN_FILE") == [("v1", "f1", None), ("v2", "f1", None)]
    assert _edges(stream, "IN_UNIVERSE") == [("v1", "u1", None), ("v3", "u2", None)]
    assert _edges(stream, "USES_CATEGORY") == [("v1", "c1", 0), ("v1", "c2", 1)]
    assert _edges(stream, "IN_SCHEME") == [("c1", "cs1", None)]
    assert _edges(stream, "IN_GRID") == [("q1", "qg1", 0)]
    assert _edges(stream, "USES_QUESTION_ITEM") == [("v2", "qi_var", None)]
    assert sorted(_edges(stream, "GROUPS")) == [
        ("cg1", "c1", 0),
        ("vg1", "v1", 0),
        ("vg1", "v2", 1),
    ]
    concepts = {node.key: node for node in _nodes(stream, "Concept")}
    assert {
        (_ids(stream)[rel.start], concepts[rel.end].properties["name"])
        for chunk in stream
        for rel in chunk.relationships
        if rel.type == "USES_CONCEPT"
    } == {
        ("v1", Text("Demographics")),
        ("v2", Text("Economics")),
        ("v3", Text("Location")),
    }


def test_every_label_reads_only_properties_the_spec_owns() -> None:
    assert set(codebook._RECIPES) == set(model.LABELS["codebook"])
    assert set(codebook._LABELS.values()) <= set(model.LABELS["codebook"])
    for label, recipe in codebook._RECIPES.items():
        owned = {prop.name for prop in model.NODE_PROPERTIES[("codebook", label)]}
        assert set(recipe) <= owned, label


def test_the_spec_owns_no_codebook_property_the_frontend_never_reads() -> None:
    """A load sets every owned property, so one nothing reads would always be null."""
    read = {"dataset_id", "ddi_id", "element_tag", *codebook._LISTS}
    read |= {name for recipe in codebook._RECIPES.values() for name in recipe}
    owned = {
        prop.name
        for label in model.LABELS["codebook"]
        for prop in model.NODE_PROPERTIES[("codebook", label)]
    }
    assert owned - read == set()


def test_huge_tree_lifts_the_text_limit(tmp_path: Path) -> None:
    path = _write(tmp_path, f'<codeBook><sampProc ID="sp">{"x" * 10_000_001}</sampProc></codeBook>')
    with pytest.raises(XMLLimitError):
        _parse(path)
    report = ParseReport()
    stream = codebook.chunks(
        path,
        dataset_id="ds",
        dataset_name=None,
        chunk_size=200,
        recover=True,
        huge_tree=True,
        resolve="exact",
        report=report,
        memory_limit=MEMORY_LIMIT,
    )
    procedure = _by_id(assert_conforms(stream, "codebook", report), "SamplingProcedure")["sp"]
    assert procedure.properties["description"] == Text("x" * 10_000_001)


def test_an_element_is_dropped_from_memory_once_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    contexts: list[XMLEventReader] = []

    def capture(*args: object, **kwargs: object) -> XMLEventReader:
        context = secure_iterparse(*args, **kwargs)  # type: ignore[arg-type]
        contexts.append(context)
        return context

    monkeypatch.setattr(codebook, "secure_iterparse", capture)
    variables = "".join(f'<var ID="v{n}"><labl>V{n}</labl></var>' for n in range(50))
    stream, _ = _parse(_write(tmp_path, f"<codeBook><dataDscr>{variables}</dataDscr></codeBook>"))
    assert len(_nodes(stream, "Variable")) == 50
    root = contexts[0].root
    assert root is not None
    (data,) = root
    assert len(data) == 1
    assert len(data[0]) == 0


# -- ported from ddigraph 0.5's parser tests (tests/test_loader.py) ---------------------

_REFERENCE = (
    "<r:URN>urn:ddi:other.org:seq-1:9</r:URN><r:Agency>other.org</r:Agency>"
    "<r:ID>seq-1</r:ID><r:Version>9</r:Version><r:TypeOfObject>Sequence</r:TypeOfObject>"
)
_OWN = (
    "<r:URN>urn:ddi:own.org:inst-1:2</r:URN><r:Agency>own.org</r:Agency>"
    "<r:ID>inst-1</r:ID><r:Version>2</r:Version><r:TypeOfObject>Instrument</r:TypeOfObject>"
)
_IDENTIFIERS = (
    "urn",
    "agency",
    "version",
    "reusable_id",
    "reusable_version",
    "reusable_urn",
    "reusable_agency",
    "reusable_type_of_object",
)


def test_identifiers_are_read_from_direct_children_only(tmp_path: Path) -> None:
    # A *Reference holds another object's identifiers.
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook xmlns:r="ddi:reusable:3_3"><dataDscr><var ID="v1"><labl>Age</labl>'
            f"<ConceptReference>{_REFERENCE}</ConceptReference></var></dataDscr>"
            f"<instrument><ControlConstructReference>{_REFERENCE}</ControlConstructReference>"
            f'</instrument><instrument ID="own">{_OWN}<ControlConstructReference>{_REFERENCE}'
            "</ControlConstructReference></instrument></codeBook>",
        )
    )
    variable = _by_id(stream, "Variable")["v1"].properties
    assert [name for name in _IDENTIFIERS if name in variable] == []
    instrument, own = _nodes(stream, "CollectionInstrument")
    assert [name for name in _IDENTIFIERS if name in instrument.properties] == []
    assert {name: own.properties.get(name) for name in _IDENTIFIERS} == {
        "urn": "urn:ddi:own.org:inst-1:2",
        "agency": "own.org",
        "version": "2",
        "reusable_id": "inst-1",
        "reusable_version": "2",
        "reusable_urn": "urn:ddi:own.org:inst-1:2",
        "reusable_agency": "own.org",
        "reusable_type_of_object": "Instrument",
    }
    # The reference is still the instrument's USES_CONSTRUCT edge.
    ids = _ids(stream)
    assert [
        (rel.start, ids[rel.end])
        for chunk in stream
        for rel in chunk.relationships
        if rel.type == "USES_CONSTRUCT"
    ] == [(instrument.key, "ControlConstruct"), (own.key, "ControlConstruct")]


def test_a_variable_description_is_its_own_txt(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook xmlns="ddi:codebook:2_5"><dataDscr><var ID="V1"><labl>Age</labl>'
            "<catgry><catValu>1</catValu><labl>Young</labl><txt>Aged 15 to 24</txt></catgry>"
            "<txt>Age in completed years.</txt></var>"
            '<var ID="V2"><catgry><catValu>1</catValu><txt>Category text only</txt></catgry>'
            "</var></dataDscr></codeBook>",
        )
    )
    variables = _by_id(stream, "Variable")
    assert variables["V1"].properties["description"] == Text("Age in completed years.")
    assert "description" not in variables["V2"].properties


def test_a_bibl_cit_is_no_citation_and_a_concept_is_one_node(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook xmlns="ddi:codebook:2_5">'
            "<docDscr><docSrc><biblCit>Source codebook.</biblCit></docSrc></docDscr>"
            '<stdyDscr><citation ID="cit1"><titlStmt><titl>LFS</titl></titlStmt>'
            "<biblCit>Agency (2024). LFS.</biblCit></citation></stdyDscr>"
            '<fileDscr ID="F1"><fileTxt><fileCitation><biblCit>Data file.</biblCit>'
            "</fileCitation></fileTxt></fileDscr><dataDscr>"
            '<var ID="V1"><concept ID="c7">Employment</concept></var>'
            '<var ID="V2"><concept>Income</concept></var>'
            '<var ID="V3"><concept><labl>Health</labl></concept></var>'
            '<var ID="V4"><concept><name>Housing</name></concept></var>'
            '<var ID="V5"><concept><conceptName>Transport</conceptName></concept></var>'
            "</dataDscr></codeBook>",
        )
    )
    (citation,) = _nodes(stream, "Citation")
    assert citation.properties["bibliographic"] == Text("Agency (2024). LFS.")
    concepts = {node.key: node.properties for node in _nodes(stream, "Concept")}
    assert sorted(
        (_ids(stream)[rel.start], concepts[rel.end].get("ddi_id"), concepts[rel.end]["name"])
        for chunk in stream
        for rel in chunk.relationships
        if rel.type == "USES_CONCEPT"
    ) == [
        ("V1", "c7", Text("Employment")),
        ("V2", None, Text("Income")),
        ("V3", None, Text("Health")),
        ("V4", None, Text("Housing")),
        ("V5", None, Text("Transport")),
    ]
    assert len(concepts) == 5


def test_a_node_keeps_what_its_children_hold(tmp_path: Path) -> None:
    # Each node reads its children at its own end event, after the nodes inside it.
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook xmlns="ddi:codebook:2_5"><stdyDscr><citation ID="cit1">'
            "<titlStmt><titl>LFS</titl></titlStmt><rspStmt><AuthEnty>Agency</AuthEnty></rspStmt>"
            "<serStmt><serName>LFS series</serName></serStmt><biblCit>Agency (2024).</biblCit>"
            "</citation><stdyInfo><sumDscr><universe>Persons 15+</universe></sumDscr></stdyInfo>"
            '</stdyDscr><fileDscr ID="F1"><fileTxt><fileName>lfs.csv</fileName>'
            "<software>SPSS</software></fileTxt></fileDscr><dataDscr>"
            '<varGrp ID="VG1" var="V1"><labl>Core</labl><concept>Labour</concept></varGrp>'
            '<nCube ID="NC1"><labl>Age by sex</labl><universe>Persons</universe></nCube>'
            '<var ID="V1" name="AGE"><labl>Age in years</labl></var></dataDscr></codeBook>',
        )
    )
    (study,) = _nodes(stream, "Study")
    assert study.properties["title"] == Text("LFS")
    citation = _by_id(stream, "Citation")["cit1"].properties
    assert (citation["title"], citation["bibliographic"]) == (Text("LFS"), Text("Agency (2024)."))
    assert [node.properties["label"] for node in _nodes(stream, "Series")] == [Text("LFS series")]
    assert _by_id(stream, "DataFile")["F1"].properties["name"] == Text("lfs.csv")
    assert _by_id(stream, "VarGroup")["VG1"].properties["label"] == Text("Core")
    assert _by_id(stream, "NCube")["NC1"].properties["label"] == Text("Age by sex")
    assert [node.properties["description"] for node in _nodes(stream, "Universe")] == [
        Text("Persons 15+"),
        Text("Persons"),
    ]


@pytest.mark.parametrize(
    "tag",
    [
        "documentDescription",
        "exPostEval",
        "geographicCoverage",
        "otherMaterial",
        "qualityStmt",
        "samplingProcedure",
        "varGroup",
    ],
)
def test_a_long_name_keeps_the_children_its_node_reads(tmp_path: Path, tag: str) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            f'<codeBook><{tag} ID="X1"><Agency>ca.example</Agency><concept>Probe</concept>'
            f"</{tag}></codeBook>",
        )
    )
    (node,) = [node for node in _nodes(stream) if node.properties.get("ddi_id") == "X1"]
    assert node.properties["agency"] == "ca.example"


@pytest.mark.parametrize("tag", ["qstnGrid", "questionGrid", "qstnFlow", "questionFlow"])
def test_a_question_in_a_grid_or_flow_hangs_off_it(tmp_path: Path, tag: str) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            f'<codeBook><{tag} ID="G1"><labl>Employment grid</labl>'
            f"<qstn><qstnLit>Did you work?</qstnLit></qstn></{tag}></codeBook>",
        )
    )
    grid = next(node for node in _nodes(stream) if node.properties.get("ddi_id") == "G1")
    (question,) = _nodes(stream, "Question")
    assert grid.properties["label"] == Text("Employment grid")
    assert isinstance(question.identity, urn.Derived)
    assert question.identity.parent_key == grid.key


def test_question_items_read_their_attributes_and_fall_back_to_the_label(tmp_path: Path) -> None:
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook><qstnItem ID="qi1" agency="NSO" URN="urn:ddi:qi1" version="2.0" '
            'name="Standalone"><qstnLit>Standalone?</qstnLit></qstnItem>'
            '<qstnItem ID="qi2"><labl>Label text only</labl></qstnItem></codeBook>',
        )
    )
    items = _by_id(stream, "QuestionItem")
    first = items["qi1"].properties
    assert (first["urn"], first["agency"], first["version"], first["name"]) == (
        "urn:ddi:qi1",
        "NSO",
        "2.0",
        Text("Standalone"),
    )
    assert items["qi2"].properties["question_text"] == Text("Label text only")


def test_an_instrument_reads_its_metadata(tmp_path: Path) -> None:
    stream, report = _parse(
        _write(
            tmp_path,
            '<codeBook xmlns:r="ddi:reusable:3_3"><instrument ID="ins">'
            "<r:URN>urn:ddi:instrument:1</r:URN><r:Agency>ACME</r:Agency>"
            "<r:ID>inst-reusable</r:ID><r:Version>1.1</r:Version>"
            "<InstrumentName><r:String>Household Questionnaire</r:String></InstrumentName>"
            "<TypeOfInstrument>CAPI</TypeOfInstrument>"
            "<ExternalInstrumentLocation> https://example.org/form.pdf "
            "</ExternalInstrumentLocation>"
            "<ExternalInstrumentLocation>https://example.org/fr.pdf</ExternalInstrumentLocation>"
            "<ControlConstructReference><r:ID>seq1</r:ID></ControlConstructReference>"
            "<FieldedLanguages>en-US</FieldedLanguages><FieldedLanguages>fr-CA</FieldedLanguages>"
            "<DevelopmentResultsReference><r:Agency>ACME</r:Agency><r:ID>dev-1</r:ID>"
            "<r:Version>2.0</r:Version></DevelopmentResultsReference>"
            "<DevelopmentResultsReference><r:URN>urn:ddi:dev:2</r:URN>"
            "</DevelopmentResultsReference>"
            "<r:Description><r:Content>Baseline wave</r:Content></r:Description></instrument>"
            '<sequence ID="seq1"/></codeBook>',
        )
    )
    instrument = _by_id(stream, "CollectionInstrument")["ins"].properties
    assert {name: value for name, value in instrument.items() if name != "dataset_id"} == {
        "ddi_id": "ins",
        "urn": "urn:ddi:instrument:1",
        "agency": "ACME",
        "version": "1.1",
        "reusable_id": "inst-reusable",
        "reusable_version": "1.1",
        "reusable_urn": "urn:ddi:instrument:1",
        "reusable_agency": "ACME",
        "name": Text("Household Questionnaire"),
        "description": Text("Baseline wave"),
        "instrument_type": "CAPI",
        "element_type": "instrument",
        "external_instrument_locations": [
            "https://example.org/form.pdf",
            "https://example.org/fr.pdf",
        ],
        "fielded_languages": ["en-US", "fr-CA"],
        "development_results_references": ["ACME:dev-1:2.0", "urn:ddi:dev:2"],
    }
    assert ("ins", "seq1", None) in _edges(stream, "USES_CONSTRUCT")
    assert report.unresolved == {}


def test_the_reusable_fragments_fixture_holds_what_ddigraph_0_5_read() -> None:
    stream, _ = _parse(FIXTURES / "reusable_fragments.xml")

    def node(label: str, id_: str, *names: str) -> tuple[object, ...]:
        properties = _by_id(stream, label)[id_].properties
        return tuple(properties.get(name) for name in names)

    assert node("Study", "study-reuse", "reusable_id", "label", "description") == (
        "study-reuse",
        Text("Reusable Study Title"),
        Text("Reusable study abstract"),
    )
    assert node(
        "CodeScheme",
        "scheme1",
        "reusable_id",
        "reusable_version",
        "reusable_agency",
        "reusable_urn",
    ) == ("scheme-reuse", "2.0", "ACME", "urn:ddi:scheme:1")
    assert node("Category", "cat1", "reusable_id", "reusable_agency", "code", "label") == (
        "cat-reuse",
        "ACME",
        "10",
        Text("Category label"),
    )
    assert node("Variable", "var-reuse", "reusable_id", "reusable_version", "name", "label") == (
        "var-reuse",
        "3.1",
        Text("Variable Name"),
        Text("Variable label"),
    )
    assert node("Series", "series1", "reusable_id", "reusable_version", "label", "description") == (
        "series-reuse",
        "1.2",
        Text("Series label"),
        Text("Series description"),
    )
    assert node("Group", "group1", "reusable_id", "reusable_version") == ("group-reuse", "0.9")
    assert node("QuestionItem", "qi1", "reusable_id", "question_text") == (
        "qi-reuse",
        Text("Question text"),
    )
    assert node("QuestionGrid", "qg1", "reusable_id", "question_text") == (
        "qg-reuse",
        Text("Grid text"),
    )
    assert node("CodeList", "cl1", "reusable_id", "reusable_urn", "label") == (
        "cl-reuse",
        "urn:ddi:cl:1",
        Text("Code list label"),
    )
    assert node("Representation", "rep1", "reusable_id", "label") == (
        "rep-reuse",
        Text("Representation label"),
    )
    assert _edges(stream, "USES_CATEGORY") == [("var-reuse", "cat1", 0)]
    assert [node.properties["name"] for node in _nodes(stream, "Concept")] == [Text("Concept name")]


#: Tags ddigraph 0.5's Codebook parser read, short and long, and the label each gives.
_TAG_LABELS = {
    "variable": "Variable",
    "producer": "Organization",
    "serName": "Series",
    "group": "Group",
    "logicalRecord": "LogicalRecord",
    "physicalStructure": "PhysicalStructure",
    "qstnItem": "QuestionItem",
    "otherMat": "OtherMaterial",
    "varGrp": "VarGroup",
    "catgryGrp": "CategoryGroup",
    "qstnGrid": "QuestionGrid",
    "qstnFlow": "QuestionFlow",
    "sampProc": "SamplingProcedure",
    "weight": "Weight",
    "representation": "Representation",
    "codeList": "CodeList",
    "methodology": "MethodologyNote",
    "processingEvent": "ProcessingEvent",
    "software": "Software",
    "accessConditions": "AccessCondition",
    "CategoryScheme": "CodeScheme",
    "Category": "Category",
    "Universe": "Universe",
    "Concept": "Concept",
    "CategoryGroup": "CategoryGroup",
    "VarGroup": "VarGroup",
    "QuestionGrid": "QuestionGrid",
    "QuestionFlow": "QuestionFlow",
    "QuestionItem": "QuestionItem",
    "SamplingProcedure": "SamplingProcedure",
    "Weight": "Weight",
    "OtherMaterial": "OtherMaterial",
    "Representation": "Representation",
    "CodeList": "CodeList",
    "Methodology": "MethodologyNote",
    "ProcessingEvent": "ProcessingEvent",
    "Software": "Software",
    "AccessConditions": "AccessCondition",
    "BibliographicCitation": "Citation",
    "FundingInformation": "Funding",
    "Contributor": "Contributor",
    "Organization": "Organization",
    "Series": "Series",
    "Group": "Group",
    "LogicalRecord": "LogicalRecord",
    "PhysicalStructure": "PhysicalStructure",
    "RepresentedVariable": "RepresentedVariable",
    "Sequence": "ControlConstruct",
    "Loop": "ControlConstruct",
    "StatementItem": "ControlConstruct",
}


def test_each_tag_ddigraph_0_5_read_keeps_its_label(tmp_path: Path) -> None:
    elements = "".join(f'<{tag} ID="{tag}"/>' for tag in _TAG_LABELS)
    stream, report = _parse(
        _write(
            tmp_path,
            f'<codeBook>{elements}<QuestionGrid ID="g"><QuestionItem ID="in_grid"/></QuestionGrid>'
            '<QuestionFlow ID="f"><QuestionItem ID="in_flow"/></QuestionFlow></codeBook>',
        )
    )
    labels = {
        str(node.properties["ddi_id"]): node.label
        for node in _nodes(stream)
        if node.properties.get("ddi_id") in _TAG_LABELS
    }
    assert labels == _TAG_LABELS
    assert report.conflicts == []
    assert _edges(stream, "IN_GRID") == [("in_grid", "g", 0)]
    assert _edges(stream, "IN_FLOW") == [("in_flow", "f", 0)]
    constructs = _by_id(stream, "ControlConstruct")
    assert [constructs[tag].properties["construct_type"] for tag in ("Sequence", "Loop")] == [
        "Sequence",
        "Loop",
    ]


def test_aliases_and_child_elements_are_read(tmp_path: Path) -> None:
    """A second spelling of a tag, or a field as a child element, reads like the first."""
    stream, _ = _parse(
        _write(
            tmp_path,
            '<codeBook><stdyDscr><citation ID="c1"><AuthEnty>Me</AuthEnty></citation>'
            '<instrument ID="i1"><ControlConstructReference>cc1</ControlConstructReference>'
            '</instrument></stdyDscr><dataDscr><repvar ID="r1"/>'
            '<var ID="v1"><agency>ag</agency><version>2</version></var>'
            "</dataDscr></codeBook>",
        )
    )

    assert set(_by_id(stream, "RepresentedVariable")) == {"r1"}
    variable = _by_id(stream, "Variable")["v1"].properties
    assert (variable["agency"], variable["version"]) == ("ag", "2")
    assert _by_id(stream, "Citation")["c1"].properties["authors"] == "Me"
    assert _edges(stream, "USES_CONSTRUCT") == [("i1", "ControlConstruct", None)]
