"""Tests for ``ddigraph.ir.lifecycle``: a DDI-L FragmentInstance file as an IR stream.

Every stream is checked with :func:`ir_checks.assert_conforms`, so it follows
the IR rules and the mapping spec. The tests then check what the frontend
decides: identity and nested identifiables, references and how each
resolution mode resolves them, stubs, entry points, conflicts, and that the
stream does not depend on the chunk size.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from ir_checks import assert_conforms
from lxml import etree

from ddigraph import ir, urn
from ddigraph.conform import canonical
from ddigraph.ir import _rust, lifecycle
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import Conflict, GraphChunk, Node, ParseReport, Provenance, Text
from ddigraph.testing import fragment_instances

FIXTURES = Path(__file__).parent / "fixtures"
LIFECYCLE_FIXTURES = [
    path for path in sorted(FIXTURES.glob("*.xml")) if detect_ddi_format(path) == "lifecycle"
]

_NAMESPACES = (
    'xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
    'xmlns:d="ddi:datacollection:3_3" xmlns:l="ddi:logicalproduct:3_3" '
    'xmlns:s="ddi:studyunit:3_3" xmlns:c="ddi:conceptualcomponent:3_3"'
)

#: An edge as the tests compare it: type, start, end (as identity text), ordinal, resolution.
type _Edge = tuple[str, str, str, int | None, str | None]


def _identification(agency: str, id_: str, version: str) -> str:
    return f"<r:Agency>{agency}</r:Agency><r:ID>{id_}</r:ID><r:Version>{version}</r:Version>"


def _ref(tag: str, agency: str, id_: str, version: str, kind: str) -> str:
    identification = _identification(agency, id_, version)
    return f"<{tag}>{identification}<r:TypeOfObject>{kind}</r:TypeOfObject></{tag}>"


def _category(agency: str, id_: str, version: str, content: str = "") -> str:
    return f"<l:Category>{_identification(agency, id_, version)}{content}</l:Category>"


def _write(tmp_path: Path, *fragments: str, top: str = "") -> Path:
    """Write a FragmentInstance; the fragment at index ``i`` starts on line ``i + 2``."""
    lines = [f"<FragmentInstance {_NAMESPACES}>{top}"]
    lines += [f"<Fragment>{fragment}</Fragment>" for fragment in fragments]
    lines.append("</FragmentInstance>")
    path = tmp_path / "survey.xml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _parse(path: Path, **options: object) -> tuple[list[GraphChunk], ParseReport]:
    report = ParseReport()
    stream = ir.parse(path, report=report, **options)  # type: ignore[arg-type]
    return assert_conforms(stream, "lifecycle", report), report


def _nodes(chunks: list[GraphChunk]) -> dict[str, Node]:
    """Return the nodes by their identity's text."""
    return {urn.text(node.identity): node for chunk in chunks for node in chunk.nodes}


def _edges(chunks: list[GraphChunk]) -> list[_Edge]:
    texts = {node.key: urn.text(node.identity) for chunk in chunks for node in chunk.nodes}
    return [
        (rel.type, texts[rel.start], texts[rel.end], rel.ordinal, rel.resolution)
        for chunk in chunks
        for rel in chunk.relationships
    ]


def _urn(agency: str, id_: str, version: str) -> str:
    return urn.text(urn.Urn(agency, id_, version))


DATASET = urn.text(urn.Scoped("survey", ":dataset"))


# -- every fixture and every generated document conforms -----------------------


@pytest.mark.parametrize("path", LIFECYCLE_FIXTURES, ids=lambda path: path.name)
@pytest.mark.parametrize("resolve", ["exact", "latest-declared"])
def test_every_lifecycle_fixture_conforms(path: Path, resolve: str) -> None:
    chunks, report = _parse(path, chunk_size=3, resolve=resolve)
    assert report.references == report.resolved + sum(report.unresolved.values())
    assert len(chunks) > 1


def test_the_fixture_gives_its_nodes_and_edges() -> None:
    """fragment_instance.xml: one node per fragment, one edge per reference, every one found."""
    chunks, report = _parse(FIXTURES / "fragment_instance.xml")
    labels = sorted(node.label for node in _nodes(chunks).values())
    assert labels == [
        "Category",
        "CodeList",
        "Dataset",
        "Instrument",
        "QuestionConstruct",
        "QuestionItem",
        "Sequence",
    ]
    assert sorted(edge[0] for edge in _edges(chunks)) == [
        "HAS_CATEGORY",
        "HAS_CONSTRUCT",
        "HAS_CONSTRUCT",
        "HAS_ENTRY_POINT",
        "REFERENCES_QUESTION",
        "USES_CODELIST",
    ]
    assert (report.references, report.resolved, report.unresolved) == (5, 5, {})


#: The loaded Hypothesis profile, or ``ci`` when none is: generated documents are slow.
PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


@settings(PROFILE, deadline=None)
@given(document=fragment_instances())
def test_generated_documents_conform(
    tmp_path_factory: pytest.TempPathFactory, document: str
) -> None:
    path = tmp_path_factory.mktemp("generated") / "survey.xml"
    path.write_text(document, encoding="utf-8")
    for resolve in ("exact", "latest-declared"):
        chunks, report = _parse(path, chunk_size=3, recover=False, resolve=resolve)
        # Every reference element is read, the TopLevelReference included.
        assert report.references == document.count("<r:TypeOfObject>")
        assert canonical(chunks) == canonical(_parse(path, chunk_size=200, resolve=resolve)[0])


@pytest.mark.parametrize("path", LIFECYCLE_FIXTURES, ids=lambda path: path.name)
def test_the_stream_does_not_depend_on_the_chunk_size(path: Path) -> None:
    forms = {size: canonical(_parse(path, chunk_size=size)[0]) for size in (1, 7, 200)}
    assert forms[1] == forms[7] == forms[200]


def test_a_chunk_holds_at_most_chunk_size_nodes_or_relationships() -> None:
    chunks, _report = _parse(FIXTURES / "fragment_instance.xml", chunk_size=2)
    assert all(len(chunk.nodes) <= 2 and len(chunk.relationships) <= 2 for chunk in chunks)
    assert all(chunks)


def test_a_syntax_error_comes_after_the_chunks_read_before_it(tmp_path: Path) -> None:
    """As in ddigraph 0.5, what was read before the error may already be written."""
    path = _write(tmp_path, _category("a", "c", "1"), "<l:Category><r:Agency>")
    received: list[GraphChunk] = []
    with pytest.raises(etree.XMLSyntaxError):
        for chunk in ir.parse(path, chunk_size=1, recover=False):
            received.append(chunk)
    labels = [node.label for chunk in received for node in chunk.nodes]
    assert labels == ["Dataset", "Category"]


_BAD_REFERENCE = (
    f"<d:Sequence>{_identification('a', 's', '1')}"
    f"{_ref('d:NoSuchReference', 'a', 'x', '1', 'Sequence')}</d:Sequence>"
)
_UNKNOWN_ELEMENT = f"<d:Gadget>{_identification('a', 'g', '1')}</d:Gadget>"


@pytest.mark.parametrize("resolve", ["exact", "latest-declared", "fail"])
@pytest.mark.parametrize(
    ("fragments", "match"),
    [
        ((_BAD_REFERENCE, _UNKNOWN_ELEMENT), r"survey\.xml:2: <NoSuchReference>"),
        ((_UNKNOWN_ELEMENT, _BAD_REFERENCE), r"survey\.xml:2: <Gadget>"),
        ((_BAD_REFERENCE, "<l:Category><r:Agency>"), r"survey\.xml:2: <NoSuchReference>"),
    ],
    ids=["reference then element", "element then reference", "reference then syntax"],
)
def test_the_first_error_in_the_file_is_raised(
    tmp_path: Path, fragments: tuple[str, str], match: str, resolve: str
) -> None:
    """No error is raised before the reading stops; then the first in the file is, as in 0.5."""
    path = _write(tmp_path, *fragments)
    with pytest.raises(ValueError, match=match):
        _parse(path, resolve=resolve, recover=False)


# -- the Dataset node and the nodes' properties ----------------------------------


def test_the_first_chunk_starts_with_the_dataset_node(tmp_path: Path) -> None:
    path = _write(tmp_path, _category("a", "c", "1"))
    chunks, _report = _parse(path, chunk_size=1, dataset_name="The survey")
    dataset = chunks[0].nodes[0]
    assert chunks[0].nodes == [dataset]
    assert dataset.label == "Dataset"
    assert dataset.identity == urn.Scoped("survey", ":dataset")
    assert dataset.properties == {
        "dataset_id": "survey",
        "key_scheme": urn.KEY_SCHEME,
        "name": Text("The survey"),
    }
    assert dataset.provenance == Provenance(path.as_posix(), "lifecycle")
    assert "name" not in _parse(path)[0][0].nodes[0].properties


def test_a_language_is_read_as_a_tag(tmp_path: Path) -> None:
    """``en_US`` is ``en-US``; an inner ``xml:lang=""`` means no language, as in XML."""
    tagged = (
        f'<l:Category xml:lang="fr_CA">{_identification("int.example", "c", "1")}'
        "<r:Label><r:Content>Jeunes</r:Content></r:Label></l:Category>"
    )
    untagged = (
        f'<l:Category xml:lang="fr">{_identification("int.example", "d", "1")}'
        '<r:Label><r:Content xml:lang="">Moins de 18</r:Content></r:Label></l:Category>'
    )
    nodes = _nodes(_parse(_write(tmp_path, tagged, untagged))[0])
    assert nodes[_urn("int.example", "c", "1")].properties["label"] == Text("Jeunes", "fr-CA")
    assert nodes[_urn("int.example", "d", "1")].properties["label"] == Text("Moins de 18")


def test_a_node_carries_its_identity_text_and_provenance(tmp_path: Path) -> None:
    category = (
        f"<l:Category>{_identification('int.example', 'c:1', '1.0')}"
        '<r:Label><r:Content xml:lang="fr">Moins de 18</r:Content>'
        '<r:Content xml:lang="en">Under 18</r:Content></r:Label></l:Category>'
    )
    question = (
        f'<d:QuestionItem xml:lang="de">{_identification("int.example", "q", "2")}'
        "<d:QuestionItemName><r:String>Q1</r:String></d:QuestionItemName>"
        "<d:QuestionText><d:LiteralText><d:Text>Wie alt?</d:Text></d:LiteralText>"
        "</d:QuestionText><d:TextDomain/></d:QuestionItem>"
    )
    path = _write(tmp_path, category, question)
    nodes = _nodes(_parse(path)[0])
    node = nodes[_urn("int.example", "c:1", "1.0")]
    assert node.label == "Category"
    assert node.properties == {
        "ddi_id": "c:1",
        "agency": "int.example",
        "version": "1.0",
        "urn": "urn:ddi:int.example:c:1:1.0",
        "label": Text("Under 18", "en"),
        "label_translations": ["Moins de 18"],
        "label_translation_langs": ["fr"],
        "category_label": Text("Under 18", "en"),
        "category_label_translations": ["Moins de 18"],
        "category_label_translation_langs": ["fr"],
    }
    assert node.provenance == Provenance(path.as_posix(), "lifecycle", 2)
    question_node = nodes[_urn("int.example", "q", "2")]
    assert question_node.properties["name"] == Text("Q1", "de")
    # The language comes from the nearest ancestor that gives one.
    assert question_node.properties["question_text"] == Text("Wie alt?", "de")
    assert question_node.properties["response_type"] == "text"


def test_an_identity_can_come_from_the_urn_alone(tmp_path: Path) -> None:
    """Agency and version hold no colon, so a colon in the URN's middle part is the ID's."""
    path = _write(
        tmp_path,
        "<l:Category><r:URN>urn:ddi:int.example:c:1:2.0</r:URN></l:Category>",
        "<l:Category><r:URN>URN:DDI:a.b:x:1</r:URN><r:Agency>a.b</r:Agency></l:Category>",
    )
    assert {node.identity for node in _nodes(_parse(path)[0]).values()} >= {
        urn.Urn("int.example", "c:1", "2.0"),
        urn.Urn("a.b", "x", "1"),
    }


# -- texts in several languages -----------------------------------------------------


def _code_list(body: str) -> str:
    return f"<l:CodeList>{_identification('a', 'cl', '1')}{body}</l:CodeList>"


def test_each_language_of_a_text_is_kept_and_the_primary_one_sorts_first(
    tmp_path: Path,
) -> None:
    """French then English gives English, whatever order the file has them in."""
    body = (
        '<l:CodeListName><r:String xml:lang="fr">Oui / Non</r:String>'
        '<r:String xml:lang="en">Yes / No</r:String></l:CodeListName>'
        '<r:Label><r:Content xml:lang="fr">Oui</r:Content></r:Label>'
        '<r:Label><r:Content xml:lang="en">Yes</r:Content></r:Label>'
        '<r:Description><r:Content xml:lang="en">A choice</r:Content>'
        '<r:Content xml:lang="de">Eine Wahl</r:Content></r:Description>'
    )
    node = _nodes(_parse(_write(tmp_path, _code_list(body)))[0])[_urn("a", "cl", "1")]
    assert node.properties["name"] == Text("Yes / No", "en")
    assert node.properties["name_translations"] == ["Oui / Non"]
    assert node.properties["name_translation_langs"] == ["fr"]
    assert node.properties["label"] == Text("Yes", "en")
    assert node.properties["label_translations"] == ["Oui"]
    assert node.properties["description"] == Text("Eine Wahl", "de")
    assert node.properties["description_translations"] == ["A choice"]
    assert node.properties["description_translation_langs"] == ["en"]


def test_a_text_with_no_language_is_the_primary_one(tmp_path: Path) -> None:
    body = (
        '<r:Label><r:Content xml:lang="en">Yes</r:Content><r:Content>Ja</r:Content>'
        '<r:Content xml:lang="fr">Oui</r:Content></r:Label>'
    )
    node = _nodes(_parse(_write(tmp_path, _code_list(body)))[0])[_urn("a", "cl", "1")]
    assert node.properties["label"] == Text("Ja")
    assert node.properties["label_translations"] == ["Yes", "Oui"]
    assert node.properties["label_translation_langs"] == ["en", "fr"]


def test_each_language_keeps_its_first_text(tmp_path: Path) -> None:
    """A second text in a language, or a second with none, is not kept; tags ignore case."""
    body = (
        '<r:Label><r:Content xml:lang="en">Yes</r:Content><r:Content>One</r:Content></r:Label>'
        '<r:Label type="short"><r:Content xml:lang="EN">Y</r:Content>'
        "<r:Content>Two</r:Content></r:Label>"
    )
    node = _nodes(_parse(_write(tmp_path, _code_list(body)))[0])[_urn("a", "cl", "1")]
    assert node.properties["label"] == Text("One")
    assert node.properties["label_translations"] == ["Yes"]
    assert node.properties["label_translation_langs"] == ["en"]


def test_a_text_in_one_language_has_no_translations(tmp_path: Path) -> None:
    body = '<r:Label><r:Content xml:lang="en">Yes</r:Content></r:Label>'
    node = _nodes(_parse(_write(tmp_path, _code_list(body)))[0])[_urn("a", "cl", "1")]
    assert node.properties["label"] == Text("Yes", "en")
    assert "label_translations" not in node.properties
    assert "label_translation_langs" not in node.properties


def test_a_nested_node_s_texts_are_its_own(tmp_path: Path) -> None:
    """A title or a description inside a nested node, or a reference, is not its parent's."""
    nested = (
        f"<r:OtherMaterial>{_identification('a', 'om', '1')}"
        '<r:Citation><r:Title><r:String xml:lang="fr">Annexe</r:String></r:Title></r:Citation>'
        '<r:Description><r:Content xml:lang="fr">Pas la mienne</r:Content></r:Description>'
        "</r:OtherMaterial>"
    )
    study = (
        f"<s:StudyUnit>{_identification('a', 'su', '1')}"
        '<r:Citation><r:Title><r:String xml:lang="en">Survey</r:String></r:Title></r:Citation>'
        f"{nested}</s:StudyUnit>"
    )
    nodes = _nodes(_parse(_write(tmp_path, study))[0])
    found = nodes[_urn("a", "su", "1")].properties
    assert found["title"] == Text("Survey", "en")
    assert "title_translations" not in found
    assert "description" not in found
    assert nodes[_urn("a", "om", "1")].properties["description"] == Text("Pas la mienne", "fr")


def test_an_item_s_user_ids_are_sorted_by_type_then_value_each_once(tmp_path: Path) -> None:
    """A user ID with no type has the type ""; one with no text is left out."""
    body = (
        '<r:UserID typeOfUserID="SSME">CL5</r:UserID>'
        '<r:UserID typeOfUserID="IMDB"> 100 </r:UserID>'
        "<r:UserID>plain</r:UserID>"
        '<r:UserID typeOfUserID="IMDB">100</r:UserID>'
        '<r:UserID typeOfUserID="IMDB"> </r:UserID>'
        '<r:UserID typeOfUserID="">empty type</r:UserID>'
    )
    found = _nodes(_parse(_write(tmp_path, _code_list(body)))[0])[_urn("a", "cl", "1")].properties
    assert found["user_ids"] == ["empty type", "plain", "100", "CL5"]
    assert found["user_id_types"] == ["", "", "IMDB", "SSME"]


def test_a_nested_item_s_user_ids_are_its_own(tmp_path: Path) -> None:
    """A code's user IDs are not its code list's, and an item with none has neither list."""
    code = (
        f"<l:Code>{_identification('a', 'c', '1')}"
        '<r:UserID typeOfUserID="IMDB">code</r:UserID><r:Value>1</r:Value></l:Code>'
    )
    nodes = _nodes(_parse(_write(tmp_path, _code_list(code)))[0])
    assert {"user_ids", "user_id_types"}.isdisjoint(nodes[_urn("a", "cl", "1")].properties)
    found = nodes[_urn("a", "c", "1")].properties
    assert (found["user_ids"], found["user_id_types"]) == (["code"], ["IMDB"])


def test_a_question_s_text_keeps_each_language(tmp_path: Path) -> None:
    question = (
        f"<d:QuestionItem>{_identification('a', 'q', '1')}"
        '<d:QuestionText xml:lang="fr"><d:LiteralText><d:Text>Quel âge?</d:Text>'
        "</d:LiteralText></d:QuestionText>"
        '<d:QuestionText xml:lang="en"><d:LiteralText><d:Text>How old?</d:Text>'
        "</d:LiteralText></d:QuestionText><d:TextDomain/></d:QuestionItem>"
    )
    found = _nodes(_parse(_write(tmp_path, question))[0])[_urn("a", "q", "1")].properties
    assert found["question_text"] == Text("How old?", "en")
    assert found["question_text_translations"] == ["Quel âge?"]
    assert found["question_text_translation_langs"] == ["fr"]


#: Text past the cuts today's parser makes (1,000 characters, or 500 for titles and conditions).
LONG = " ".join(["word"] * 300)


def _command(container: str, expression: str) -> str:
    command = f"<r:Command><r:Expression>{expression}</r:Expression></r:Command>"
    return f"<d:{container}>{command}</d:{container}>"


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        # DDI-L 3.3: the text is in CommandContent, beside the program's language.
        (
            "<r:Command><r:ProgramLanguage>pseudo-code</r:ProgramLanguage>"
            "<r:CommandContent>WORK = 1</r:CommandContent></r:Command>",
            "WORK = 1",
        ),
        ("<r:Command><r:Expression>x &gt; 1</r:Expression></r:Command>", "x > 1"),
        ("<r:Command> y &lt; 2 </r:Command>", "y < 2"),
        ("<r:Command><r:Code/><r:Code> z = 3 </r:Code></r:Command>", "z = 3"),
        ("<r:Command><r:ProgramLanguage>SPSS</r:ProgramLanguage></r:Command>", None),
    ],
    ids=["CommandContent", "Expression", "Command", "Code", "none"],
)
def test_an_if_then_else_reads_its_condition(
    tmp_path: Path, condition: str, expected: str | None
) -> None:
    construct = (
        f"<d:IfThenElse>{_identification('a', 'if', '1')}"
        f"<d:IfCondition>{condition}</d:IfCondition></d:IfThenElse>"
    )
    found = _nodes(_parse(_write(tmp_path, construct))[0])[_urn("a", "if", "1")].properties
    assert found.get("condition") == expected


def test_the_lfs_fixture_s_condition_is_read() -> None:
    nodes = _nodes(_parse(FIXTURES / "lfs_lifecycle.xml")[0])
    assert nodes[_urn("example.nso", "if-worked", "1")].properties["condition"] == "WORK = 1"


@pytest.mark.parametrize(
    ("element", "body", "expected"),
    [
        (
            "d:MeasurementItem",
            f'<d:MeasurementText><d:LiteralText><d:Text xml:lang="en">{LONG}</d:Text>'
            "</d:LiteralText></d:MeasurementText>",
            {"measurement_text": Text(LONG, "en")},
        ),
        (
            "d:QuestionItem",
            f"<d:QuestionText><d:LiteralText><d:Text>{LONG}</d:Text></d:LiteralText>"
            "</d:QuestionText><d:NumericDomain/>",
            {"question_text": Text(LONG), "response_type": "numeric"},
        ),
        (
            # A grid's response domain may be nested; a QuestionItem's is its child.
            "d:QuestionGrid",
            "<d:StructuredMixedGridResponseDomain><d:GridResponseDomainInMixed>"
            "<d:DateTimeDomain/></d:GridResponseDomainInMixed></d:StructuredMixedGridResponseDomain>",
            {"response_type": "datetime"},
        ),
        (
            "s:StudyUnit",
            f'<r:Citation><r:Title><r:String xml:lang="en">{LONG}</r:String></r:Title>'
            "</r:Citation>",
            {"title": Text(LONG, "en")},
        ),
        (
            "g:ResourcePackage",
            "<r:Citation><r:Title><r:String>Package</r:String></r:Title></r:Citation>",
            {"title": Text("Package")},
        ),
        (
            "l:Variable",
            "<l:VariableRepresentation><r:CodeRepresentation/></l:VariableRepresentation>",
            {"representation_type": "code"},
        ),
        (
            "l:CategoryScheme",
            _category("a", "c1", "1") + _category("a", "c2", "1"),
            {"category_count": 2},
        ),
        (
            # A data file stores the code's value, such as 1, for its category.
            "l:Code",
            "<r:Value>1</r:Value><r:CategoryReference/>",
            {"value": "1"},
        ),
        (
            # Only a Code with a Value is counted.
            "l:CodeList",
            "<l:Code><r:Value>1</r:Value></l:Code><l:Code><r:Value>2</r:Value></l:Code><l:Code/>",
            {"code_count": 2},
        ),
        (
            "d:Loop",
            _command("InitialValue", "i = 0") + _command("LoopWhile", LONG),
            {"condition": LONG},
        ),
        ("d:RepeatWhile", _command("WhileCondition", "x &lt; 3"), {"condition": "x < 3"}),
        ("d:RepeatUntil", _command("UntilCondition", "x &gt;= 3"), {"condition": "x >= 3"}),
    ],
    ids=[
        "MeasurementItem",
        "QuestionItem",
        "QuestionGrid",
        "StudyUnit",
        "ResourcePackage",
        "Variable",
        "CategoryScheme",
        "Code",
        "CodeList",
        "Loop",
        "RepeatWhile",
        "RepeatUntil",
    ],
)
def test_each_label_carries_the_properties_the_spec_owns_for_it(
    tmp_path: Path, element: str, body: str, expected: dict[str, object]
) -> None:
    """The text is whole: nothing is cut at a length."""
    fragment = f"<{element} xmlns:g='ddi:group:3_3'>{_identification('a', 'n', '1')}{body}"
    nodes = _nodes(_parse(_write(tmp_path, f"{fragment}</{element}>"))[0])
    assert nodes[_urn("a", "n", "1")].properties == {
        "ddi_id": "n",
        "agency": "a",
        "version": "1",
        "urn": "urn:ddi:a:n:1",
        **expected,
    }


# -- nested identifiables ----------------------------------------------------------


def test_identifiables_nested_in_a_fragment_are_nodes_of_their_own(tmp_path: Path) -> None:
    code_list = (
        f"<l:CodeList>{_identification('a', 'cl', '1')}"
        f"<l:Code>{_identification('a', 'c1', '1')}"
        f"{_ref('r:CategoryReference', 'a', 'cat1', '1', 'Category')}<r:Value>1</r:Value></l:Code>"
        # A Code with no ID of its own is part of its CodeList, as in DDI 3.1.
        f"<l:Code>{_ref('r:CategoryReference', 'a', 'cat2', '1', 'Category')}"
        "<r:Value>2</r:Value></l:Code>"
        f"<l:Code>{_identification('a', 'c3', '1')}"
        f"{_ref('r:CategoryReference', 'a', 'cat1', '1', 'Category')}<r:Value>3</r:Value></l:Code>"
        "</l:CodeList>"
    )
    computation = (
        f"<d:ComputationItem>{_identification('a', 'ci', '1')}"
        f"<r:InParameter>{_identification('a', 'in', '1')}</r:InParameter>"
        f"<r:Binding>{_ref('r:SourceParameterReference', 'a', 'out', '1', 'OutParameter')}"
        f"{_ref('r:TargetParameterReference', 'a', 'in', '1', 'InParameter')}</r:Binding>"
        "</d:ComputationItem>"
    )
    categories = [_category("a", c, "1") for c in ("cat1", "cat2")]
    path = _write(tmp_path, code_list, computation, *categories)
    chunks, report = _parse(path, chunk_size=2)
    nodes = _nodes(chunks)
    assert nodes[_urn("a", "c1", "1")].label == "Code"
    assert nodes[_urn("a", "c1", "1")].provenance == Provenance(path.as_posix(), "lifecycle", 2)
    assert nodes[_urn("a", "in", "1")].label == "InParameter"
    assert nodes[_urn("a", "cl", "1")].properties["code_count"] == 3
    cl, c1, c3 = _urn("a", "cl", "1"), _urn("a", "c1", "1"), _urn("a", "c3", "1")
    cat1, cat2 = _urn("a", "cat1", "1"), _urn("a", "cat2", "1")
    ci, param = _urn("a", "ci", "1"), _urn("a", "in", "1")
    assert sorted(_edges(chunks)) == sorted(
        [
            ("CONTAINS", cl, c1, 0, None),
            ("CONTAINS", cl, c3, 1, None),
            ("HAS_CATEGORY", c1, cat1, 0, "exact"),
            ("HAS_CATEGORY", cl, cat2, 0, "exact"),
            ("HAS_CATEGORY", c3, cat1, 0, "exact"),
            ("CONTAINS", ci, param, 0, None),
            ("SOURCE_PARAM", ci, _urn("a", "out", "1"), None, "exact"),
            ("TARGET_PARAM", ci, param, None, "exact"),
        ]
    )
    assert nodes[_urn("a", "out", "1")].unresolved == "not_in_file"
    assert (report.references, report.resolved) == (5, 4)


def test_else_if_branches_are_ordered(tmp_path: Path) -> None:
    def branch(id_: str) -> str:
        return (
            "<d:ElseIf><d:IfCondition/>"
            f"{_ref('d:ThenConstructReference', 'a', id_, '1', 'Sequence')}</d:ElseIf>"
        )

    construct = (
        f"<d:IfThenElse>{_identification('a', 'if', '1')}"
        "<d:IfCondition><r:Command><r:Expression>x &gt; 1</r:Expression></r:Command>"
        f"</d:IfCondition>{_ref('d:ThenConstructReference', 'a', 'then', '1', 'Sequence')}"
        f"{branch('b1')}{branch('b2')}</d:IfThenElse>"
    )
    sequences = [
        f"<d:Sequence>{_identification('a', s, '1')}</d:Sequence>" for s in ("then", "b1", "b2")
    ]
    chunks, _report = _parse(_write(tmp_path, construct, *sequences))
    start = _urn("a", "if", "1")
    assert sorted(edge[:4] for edge in _edges(chunks) if edge[1] == start) == [
        ("ELSE_IF", start, _urn("a", "b1", "1"), 0),
        ("ELSE_IF", start, _urn("a", "b2", "1"), 1),
        ("THEN", start, _urn("a", "then", "1"), None),
    ]
    assert _nodes(chunks)[start].properties["condition"] == "x > 1"


def test_ordered_references_keep_each_position_and_others_are_written_once(
    tmp_path: Path,
) -> None:
    sequence = (
        f"<d:Sequence>{_identification('a', 's', '1')}"
        + _ref("d:ControlConstructReference", "a", "q", "1", "QuestionConstruct") * 2
        + _ref("r:ConceptReference", "a", "k", "1", "Concept") * 2
        + "</d:Sequence>"
    )
    construct = f"<d:QuestionConstruct>{_identification('a', 'q', '1')}</d:QuestionConstruct>"
    concept = f"<c:Concept xmlns:c='ddi:conceptualcomponent:3_3'>{_identification('a', 'k', '1')}"
    chunks, report = _parse(_write(tmp_path, sequence, construct, concept + "</c:Concept>"))
    s, q, k = _urn("a", "s", "1"), _urn("a", "q", "1"), _urn("a", "k", "1")
    assert sorted(_edges(chunks)) == [
        ("HAS_CONSTRUCT", s, q, 0, "exact"),
        ("HAS_CONSTRUCT", s, q, 1, "exact"),
        ("USES_CONCEPT", s, k, None, "exact"),
    ]
    assert report.references == report.resolved == 4
    assert _nodes(chunks)[s].properties["construct_count"] == 2


# -- resolution -----------------------------------------------------------------------


def _resolution_document(tmp_path: Path) -> Path:
    """Categories X 1.10 and 1.9 from agency a, in that file order, X 9 from b; refs to them."""
    pairs = (("a", "1.10"), ("a", "1.9"), ("b", "9"))
    categories = [_category(agency, "X", version) for agency, version in pairs]
    references = [
        ("a", "X", "2"),
        ("a", "X", "1.9"),
        ("a", "X", "1.10"),
        ("a", "Y", "1"),
        ("c", "X", "1"),
    ]
    codes = "".join(
        f"<l:Code>{_ref('r:CategoryReference', *target, 'Category')}</l:Code>"
        for target in references
    )
    code_list = f"<l:CodeList>{_identification('a', 'cl', '1')}{codes}</l:CodeList>"
    return _write(tmp_path, *categories, code_list)


def test_exact_needs_agency_id_and_version_to_match(tmp_path: Path) -> None:
    chunks, report = _parse(_resolution_document(tmp_path), resolve="exact")
    cl = _urn("a", "cl", "1")
    assert _edges(chunks)[-5:] == [
        ("HAS_CATEGORY", cl, _urn("a", "X", "2"), 0, "exact"),
        ("HAS_CATEGORY", cl, _urn("a", "X", "1.9"), 1, "exact"),
        ("HAS_CATEGORY", cl, _urn("a", "X", "1.10"), 2, "exact"),
        ("HAS_CATEGORY", cl, _urn("a", "Y", "1"), 3, "exact"),
        ("HAS_CATEGORY", cl, _urn("c", "X", "1"), 4, "exact"),
    ]
    nodes = _nodes(chunks)
    assert nodes[_urn("a", "X", "2")].unresolved == "version_not_in_file"
    assert nodes[_urn("a", "Y", "1")].unresolved == "not_in_file"
    assert nodes[_urn("c", "X", "1")].unresolved == "not_in_file"
    assert (report.references, report.resolved) == (5, 2)
    assert report.unresolved == {"version_not_in_file": 1, "not_in_file": 2}


@pytest.mark.parametrize(
    "bad",
    [
        _category("a", "M", "1", _ref("r:NoSuchReference", "a", "K", "1", "Category")),
        "<l:NoSuchThing/>",
    ],
    ids=["a kept element's error", "an error while reading"],
)
def test_a_failed_parse_reports_the_conflicts_read_before_its_error(
    tmp_path: Path, bad: str
) -> None:
    category = _category("a", "K", "1")
    path = _write(tmp_path, category, category, bad, category, _category("a", "N", "1"))
    report = ParseReport()
    with pytest.raises(ValueError, match="NoSuch"):
        list(ir.parse(path, report=report))
    lines = [
        (c.label, c.kept.line, c.dropped.line) for c in report.conflicts if c.kept and c.dropped
    ]
    assert lines == [("Category", 2, 3)]


def test_a_version_lower_than_every_one_in_the_file_is_version_not_in_file(
    tmp_path: Path,
) -> None:
    code = f"<l:Code>{_ref('r:CategoryReference', 'a', 'X', '1', 'Category')}</l:Code>"
    code_list = f"<l:CodeList>{_identification('a', 'cl', '1')}{code}</l:CodeList>"
    chunks, report = _parse(_write(tmp_path, _category("a", "X", "2"), code_list))
    assert _nodes(chunks)[_urn("a", "X", "1")].unresolved == "version_not_in_file"
    assert report.unresolved == {"version_not_in_file": 1}


def test_latest_declared_takes_the_highest_version_of_the_same_agency(tmp_path: Path) -> None:
    """1.10 is after 1.9 by value, though the file declares it first; b's 9 is never taken.

    The highest version is taken even when the version named is in the file;
    the edge says ``exact`` only when the version named is the highest.
    """
    chunks, report = _parse(_resolution_document(tmp_path), resolve="latest-declared")
    cl, latest = _urn("a", "cl", "1"), _urn("a", "X", "1.10")
    assert _edges(chunks)[-5:] == [
        ("HAS_CATEGORY", cl, latest, 0, "latest-declared"),
        ("HAS_CATEGORY", cl, latest, 1, "latest-declared"),
        ("HAS_CATEGORY", cl, latest, 2, "exact"),
        ("HAS_CATEGORY", cl, _urn("a", "Y", "1"), 3, "exact"),
        ("HAS_CATEGORY", cl, _urn("c", "X", "1"), 4, "exact"),
    ]
    assert _nodes(chunks)[_urn("c", "X", "1")].unresolved == "not_in_file"
    assert (report.references, report.resolved, report.unresolved) == (5, 3, {"not_in_file": 2})


def test_latest_declared_breaks_a_tie_in_value_on_the_version_text(tmp_path: Path) -> None:
    """1-0 and 1.0 have one value; the version string decides, the same in any file order."""
    for order in (("1-0", "1.0"), ("1.0", "1-0")):
        categories = [_category("a", "X", version) for version in order]
        reference = _ref("r:CategoryReference", "a", "X", "2", "Category")
        code_list = f"<l:CodeList>{_identification('a', 'cl', '1')}<l:Code>{reference}</l:Code>"
        chunks, _report = _parse(
            _write(tmp_path, *categories, code_list + "</l:CodeList>"), resolve="latest-declared"
        )
        assert _edges(chunks)[-1][2:] == (_urn("a", "X", "1.0"), 0, "latest-declared")


def test_fail_raises_on_the_first_reference_exact_cannot_resolve(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r":\d+: <CategoryReference> refers to urn:ddi:a:X:2,"):
        _parse(_resolution_document(tmp_path), resolve="fail")
    _chunks, report = _parse(FIXTURES / "fragment_instance.xml", resolve="fail")
    assert report.references == report.resolved == 5


def test_fail_leaves_a_report_that_adds_up(tmp_path: Path) -> None:
    codes = "".join(
        f"<l:Code>{_ref('r:CategoryReference', 'a', id_, '1', 'Category')}</l:Code>"
        for id_ in ("c", "gone")
    )
    code_list = f"<l:CodeList>{_identification('a', 'cl', '1')}{codes}</l:CodeList>"
    path = _write(tmp_path, _category("a", "c", "1"), code_list)
    report = ParseReport()
    with pytest.raises(ValueError, match="refers to urn:ddi:a:gone:1"):
        list(ir.parse(path, resolve="fail", report=report))
    # The reference that raised is not counted: it was neither resolved nor given a stub.
    assert (report.references, report.resolved, report.unresolved) == (1, 1, {})


def test_a_stub_is_labelled_by_the_type_of_object_the_spec_knows(tmp_path: Path) -> None:
    construct = (
        f"<d:QuestionConstruct>{_identification('a', 'qc', '1')}"
        f"{_ref('d:QuestionReference', 'a', 'q', '1', 'QuestionItem')}"
        f"{_ref('d:QuestionReference', 'a', 'odd', '1', 'NoSuchType')}</d:QuestionConstruct>"
    )
    other = (
        f"<d:QuestionConstruct>{_identification('a', 'qc2', '1')}"
        f"{_ref('d:QuestionReference', 'a', 'q', '1', 'QuestionGrid')}</d:QuestionConstruct>"
    )
    path = _write(tmp_path, construct, other)
    chunks, report = _parse(path)
    nodes = _nodes(chunks)
    stub = nodes[_urn("a", "q", "1")]
    # One stub per missing target, labelled and placed by its first reference.
    assert (stub.label, stub.unresolved, stub.properties) == ("QuestionItem", "not_in_file", {})
    assert stub.provenance == Provenance(path.as_posix(), "lifecycle", 2)
    assert nodes[_urn("a", "odd", "1")].label == "Identifiable"
    assert report.unresolved == {"not_in_file": 3}
    stubs = [node for chunk in chunks for node in chunk.nodes if node.unresolved]
    assert len(stubs) == 2


def _untyped(tag: str, agency: str, id_: str, version: str, kind: str = "") -> str:
    """A reference with no TypeOfObject, or an empty one when ``kind`` is ``"empty"``."""
    empty = "<r:TypeOfObject/>" if kind == "empty" else ""
    return f"<{tag}>{_identification(agency, id_, version)}{empty}</{tag}>"


#: A reference of each kind to a target the file does not hold: the element
#: that makes it, the ID of its start, its relationship type, and the label
#: of the stub it ends at.
_UNRESOLVED = {
    "code list": (
        f"<l:Variable>{_identification('a', 'v', '1')}"
        f"{_ref('r:CodeListReference', 'a', 'gone', '1', 'CodeList')}</l:Variable>",
        "v",
        "USES_CODELIST",
        "CodeList",
    ),
    "question": (
        f"<d:QuestionConstruct>{_identification('a', 'qc', '1')}"
        f"{_ref('d:QuestionReference', 'a', 'gone', '1', 'QuestionItem')}</d:QuestionConstruct>",
        "qc",
        "REFERENCES_QUESTION",
        "QuestionItem",
    ),
    "concept": (
        f"<l:Variable>{_identification('a', 'v', '1')}"
        f"{_ref('r:ConceptReference', 'a', 'gone', '1', 'Concept')}</l:Variable>",
        "v",
        "USES_CONCEPT",
        "Concept",
    ),
    "control construct": (
        f"<d:Sequence>{_identification('a', 's', '1')}"
        f"{_ref('d:ControlConstructReference', 'a', 'gone', '1', 'IfThenElse')}</d:Sequence>",
        "s",
        "HAS_CONSTRUCT",
        "IfThenElse",
    ),
    "category": (
        f"<l:CodeList>{_identification('a', 'cl', '1')}<l:Code>{_identification('a', 'c', '1')}"
        f"{_ref('r:CategoryReference', 'a', 'gone', '1', 'Category')}</l:Code></l:CodeList>",
        "c",
        "HAS_CATEGORY",
        "Category",
    ),
    "unknown type": (
        f"<d:Sequence>{_identification('a', 's', '1')}"
        f"{_ref('d:ControlConstructReference', 'a', 'gone', '1', 'Gadget')}</d:Sequence>",
        "s",
        "HAS_CONSTRUCT",
        "Identifiable",
    ),
    # No TypeOfObject (the XSD asks for one): the tag names the label, if the spec has it.
    "no type, a label in its tag": (
        f"<l:Variable>{_identification('a', 'v', '1')}"
        f"{_untyped('r:CodeListReference', 'a', 'gone', '1')}</l:Variable>",
        "v",
        "USES_CODELIST",
        "CodeList",
    ),
    "empty type, a label in its tag": (
        f"<l:Variable>{_identification('a', 'v', '1')}"
        f"{_untyped('r:ConceptReference', 'a', 'gone', '1', 'empty')}</l:Variable>",
        "v",
        "USES_CONCEPT",
        "Concept",
    ),
    "no type, no label in its tag": (
        f"<d:QuestionConstruct>{_identification('a', 'qc', '1')}"
        f"{_untyped('d:QuestionReference', 'a', 'gone', '1')}</d:QuestionConstruct>",
        "qc",
        "REFERENCES_QUESTION",
        "Identifiable",
    ),
}


@pytest.mark.parametrize(
    ("fragment", "start", "rel_type", "label"), _UNRESOLVED.values(), ids=list(_UNRESOLVED)
)
def test_a_reference_to_a_target_not_in_the_file_ends_at_a_stub(
    tmp_path: Path, fragment: str, start: str, rel_type: str, label: str
) -> None:
    """The relationship is kept, and only its end has a reason: the convention every lens keeps."""
    chunks, report = _parse(_write(tmp_path, fragment))
    nodes = _nodes(chunks)
    gone = _urn("a", "gone", "1")

    assert [edge[:3] for edge in _edges(chunks) if edge[2] == gone] == [
        (rel_type, _urn("a", start, "1"), gone)
    ]
    assert (nodes[gone].label, nodes[gone].unresolved, nodes[gone].properties) == (
        label,
        "not_in_file",
        {},
    )
    assert [text for text, node in nodes.items() if node.unresolved] == [gone]
    assert report.unresolved == {"not_in_file": 1}


def test_a_reference_with_no_type_of_object_resolves_as_any_other(tmp_path: Path) -> None:
    """A URL reference, with no identity, and a tag the spec does not know are no references."""
    variable = (
        f"<l:Variable>{_identification('a', 'v', '1')}"
        f"{_untyped('r:ConceptReference', 'a', 'k', '1')}"
        "<r:ExternalURLReference>https://example.org/v</r:ExternalURLReference>"
        f"{_untyped('r:CustomReference', 'a', 'x', '1')}</l:Variable>"
    )
    concept = f"<c:Concept>{_identification('a', 'k', '1')}</c:Concept>"
    chunks, report = _parse(_write(tmp_path, variable, concept))

    assert [edge for edge in _edges(chunks) if edge[0] == "USES_CONCEPT"] == [
        ("USES_CONCEPT", _urn("a", "v", "1"), _urn("a", "k", "1"), None, "exact")
    ]
    assert (report.references, report.resolved) == (1, 1)


# -- entry points -----------------------------------------------------------------------


def test_entry_points_are_the_top_level_references_instruments_and_study_units(
    tmp_path: Path,
) -> None:
    top = _ref("TopLevelReference", "a", "inst", "1", "Instrument") + _ref(
        "TopLevelReference", "a", "gone", "1", "ResourcePackage"
    )
    instrument = f"<d:Instrument>{_identification('a', 'inst', '1')}</d:Instrument>"
    other = f"<d:Instrument>{_identification('a', 'other', '1')}</d:Instrument>"
    study = (
        f"<s:StudyUnit>{_identification('a', 'study', '1')}"
        f"<d:DataCollection>{_identification('a', 'dc', '1')}"
        f"<d:Instrument>{_identification('a', 'nested', '1')}</d:Instrument>"
        "</d:DataCollection></s:StudyUnit>"
    )
    chunks, report = _parse(_write(tmp_path, instrument, other, study, top=top))
    entry_points = sorted(edge for edge in _edges(chunks) if edge[0] == "HAS_ENTRY_POINT")
    assert entry_points == sorted(
        [
            ("HAS_ENTRY_POINT", DATASET, _urn("a", "inst", "1"), None, "exact"),
            ("HAS_ENTRY_POINT", DATASET, _urn("a", "gone", "1"), None, "exact"),
            ("HAS_ENTRY_POINT", DATASET, _urn("a", "other", "1"), None, None),
            ("HAS_ENTRY_POINT", DATASET, _urn("a", "study", "1"), None, None),
            ("HAS_ENTRY_POINT", DATASET, _urn("a", "nested", "1"), None, None),
        ]
    )
    assert _nodes(chunks)[_urn("a", "gone", "1")].label == "ResourcePackage"
    assert (report.references, report.resolved) == (2, 1)


def test_each_top_level_reference_is_freed_once_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As each fragment is, so memory does not grow with the references a file lists."""
    monkeypatch.setattr(_rust, "available", lambda: False)  # the lxml frontend reads it
    top = "".join(_ref("TopLevelReference", "a", f"i{n}", "1", "Instrument") for n in range(50))
    instrument = f"<d:Instrument>{_identification('a', 'i0', '1')}</d:Instrument>"
    held: list[int] = []  # the elements still before each reference as it is read
    hold = lifecycle._hold

    def holding(stream: Any, path: Path, reference: etree._Element, *args: Any) -> None:
        root = reference.getparent()
        if root is not None and root.getparent() is None:
            held.append(len(list(reference.itersiblings(preceding=True))))
        hold(stream, path, reference, *args)

    monkeypatch.setattr(lifecycle, "_hold", holding)
    _chunks, report = _parse(_write(tmp_path, instrument, top=top))

    assert (len(held), max(held), report.references, report.resolved) == (50, 1, 50, 1)


# -- conflicts --------------------------------------------------------------------------


def test_a_second_element_with_a_key_already_used_is_dropped(tmp_path: Path) -> None:
    first = _category("a", "c", "1", "<r:Label><r:Content>One</r:Content></r:Label>")
    code_list = (
        f"<l:CodeList>{_identification('a', 'cl', '1')}"
        f"<l:Code>{_identification('a', 'code', '1')}"
        f"{_ref('r:CategoryReference', 'a', 'c', '1', 'Category')}</l:Code></l:CodeList>"
    )
    duplicate = (
        f"<l:CodeList>{_identification('a', 'cl', '1')}"
        f"<l:Code>{_identification('a', 'other', '1')}"
        f"{_ref('r:CategoryReference', 'a', 'c', '1', 'Category')}</l:Code></l:CodeList>"
    )
    second = _category("a", "c", "1", "<r:Label><r:Content>Two</r:Content></r:Label>")
    path = _write(tmp_path, first, code_list, duplicate, second)
    chunks, report = _parse(path)
    nodes = _nodes(chunks)
    assert nodes[_urn("a", "c", "1")].properties["label"] == Text("One")
    # The dropped CodeList's Code and reference go with it.
    assert _urn("a", "other", "1") not in nodes
    assert report.references == 1
    source = path.as_posix()
    assert report.conflicts == [
        Conflict(
            urn.key(urn.Urn("a", "cl", "1")),
            "CodeList",
            Provenance(source, "lifecycle", 3),
            Provenance(source, "lifecycle", 4),
        ),
        Conflict(
            urn.key(urn.Urn("a", "c", "1")),
            "Category",
            Provenance(source, "lifecycle", 2),
            Provenance(source, "lifecycle", 5),
        ),
    ]


def test_a_dropped_nested_element_is_still_contained_by_its_parent(tmp_path: Path) -> None:
    """An identifiable keeps its version until it changes, so two CodeLists can hold one Code."""

    def code(id_: str, category: str) -> str:
        reference = _ref("r:CategoryReference", "a", category, "1", "Category")
        return f"<l:Code>{_identification('a', id_, '1')}{reference}<r:Value>1</r:Value></l:Code>"

    first = f"<l:CodeList>{_identification('a', 'cl', '1')}{code('c1', 'yes')}</l:CodeList>"
    second = (
        f"<l:CodeList>{_identification('a', 'cl', '2')}{code('c1', 'yes')}{code('c2', 'no')}"
        "</l:CodeList>"
    )
    categories = [_category("a", id_, "1") for id_ in ("yes", "no")]
    path = _write(tmp_path, first, second, *categories)
    chunks, report = _parse(path, chunk_size=1)
    cl1, cl2 = _urn("a", "cl", "1"), _urn("a", "cl", "2")
    c1, c2 = _urn("a", "c1", "1"), _urn("a", "c2", "1")
    assert [edge for edge in _edges(chunks) if edge[0] == "CONTAINS"] == [
        ("CONTAINS", cl1, c1, 0, None),
        ("CONTAINS", cl2, c1, 0, None),
        ("CONTAINS", cl2, c2, 1, None),
    ]
    assert _nodes(chunks)[cl2].properties["code_count"] == 2
    # The second c1 is dropped with its reference; the kept c1 has its own.
    assert [conflict.key for conflict in report.conflicts] == [urn.key(urn.Urn("a", "c1", "1"))]
    assert (report.references, report.resolved) == (2, 2)


def test_a_key_first_held_by_a_dropped_element_goes_to_the_next_element_read(
    tmp_path: Path,
) -> None:
    """A Code new in a dropped CodeList is not read; the next Code with its key is kept."""

    def code(id_: str, category: str = "") -> str:
        reference = _ref("r:CategoryReference", "a", category, "1", "Category") if category else ""
        return f"<l:Code>{_identification('a', id_, '1')}{reference}<r:Value>1</r:Value></l:Code>"

    first = f"<l:CodeList>{_identification('a', 'cl', '1')}{code('x')}</l:CodeList>"
    dropped = f"<l:CodeList>{_identification('a', 'cl', '1')}{code('b', 'c1')}</l:CodeList>"
    kept = (
        f"<l:CodeList>{_identification('a', 'cl2', '1')}{code('b', 'c2')}{code('b')}</l:CodeList>"
    )
    alone = f"<l:CodeList>{_identification('a', 'cl', '1')}{code('only')}</l:CodeList>"
    path = _write(tmp_path, first, dropped, kept, alone)
    for memory_limit in (1, 256 * 2**20):
        chunks, report = _parse(path, memory_limit=memory_limit)
        b = _nodes(chunks)[_urn("a", "b", "1")]
        assert b.provenance is not None and b.provenance.line == 4
        assert _urn("a", "only", "1") not in _nodes(chunks)
        # Only the kept b's reference counts; the second b in cl2 is a conflict with it.
        assert sorted(edge[2] for edge in _edges(chunks) if edge[0] == "HAS_CATEGORY") == [
            _urn("a", "c2", "1")
        ]
        lines = [(c.kept.line, c.dropped.line) for c in report.conflicts if c.kept and c.dropped]
        assert lines == [(2, 3), (4, 4), (2, 5)]


def test_an_error_in_a_dropped_element_is_not_raised(tmp_path: Path) -> None:
    """A dropped element's references are not read, so what is wrong in them goes with it."""
    bad = (
        f"<d:Sequence>{_identification('a', 's', '1')}"
        f"{_ref('d:NoSuchReference', 'a', 'x', '1', 'Sequence')}</d:Sequence>"
    )
    missing = (
        f"<d:Sequence>{_identification('a', 's', '1')}<d:ControlConstructReference>"
        "<r:ID>x</r:ID><r:TypeOfObject>Sequence</r:TypeOfObject>"
        "</d:ControlConstructReference></d:Sequence>"
    )
    good = f"<d:Sequence>{_identification('a', 's', '1')}</d:Sequence>"
    _chunks, report = _parse(_write(tmp_path, good, bad, missing))
    assert [conflict.dropped.line for conflict in report.conflicts if conflict.dropped] == [3, 4]
    with pytest.raises(ValueError, match="<NoSuchReference> is a reference"):
        _parse(_write(tmp_path, bad, good))
    with pytest.raises(ValueError, match="<ControlConstructReference> has no Agency"):
        _parse(_write(tmp_path, missing, good))


def test_unresolved_reasons_come_in_the_order_the_file_meets_them(tmp_path: Path) -> None:
    # A version it lacks, then an ID it lacks: not the reasons' alphabetical order.
    references = [("a", "X", "9"), ("a", "Z", "1")]
    codes = "".join(
        f"<l:Code>{_ref('r:CategoryReference', *target, 'Category')}</l:Code>"
        for target in references
    )
    code_list = f"<l:CodeList>{_identification('a', 'cl', '1')}{codes}</l:CodeList>"
    path = _write(tmp_path, _category("a", "X", "1"), code_list)
    _chunks, report = _parse(path)
    assert list(report.unresolved.items()) == [("version_not_in_file", 1), ("not_in_file", 1)]


def test_fail_raises_on_the_first_unresolved_reference_and_counts_those_before(
    tmp_path: Path,
) -> None:
    references = [("a", "X", "1"), ("a", "Z", "1"), ("a", "X", "1"), ("a", "Y", "1")]
    codes = "".join(
        f"<l:Code>{_ref('r:CategoryReference', *target, 'Category')}</l:Code>"
        for target in references
    )
    code_list = f"<l:CodeList>{_identification('a', 'cl', '1')}{codes}</l:CodeList>"
    path = _write(tmp_path, _category("a", "X", "1"), code_list)
    report = ParseReport()
    with pytest.raises(ValueError, match=r"refers to urn:ddi:a:Z:1, which is not in the file"):
        list(ir.parse(path, resolve="fail", report=report))
    assert (report.references, report.resolved, report.unresolved) == (1, 1, {})


# -- what the frontend refuses -------------------------------------------------------------


@pytest.mark.parametrize(
    ("fragment", "match"),
    [
        (
            f"<d:Sequence>{_identification('a', 's', '1')}"
            f"{_ref('d:NoSuchReference', 'a', 'x', '1', 'Sequence')}</d:Sequence>",
            r"survey\.xml:2: <NoSuchReference> is a reference the mapping spec has no "
            "relationship type for",
        ),
        (
            f"<d:Sequence>{_identification('a', 's', '1')}"
            f"{_ref('TopLevelReference', 'a', 'x', '1', 'Sequence')}</d:Sequence>",
            "<TopLevelReference> is a reference the mapping spec has no relationship type for",
        ),
        (
            f"<d:Gadget>{_identification('a', 'g', '1')}</d:Gadget>",
            "<Gadget> is not a DDI-L element the mapping spec has a label for",
        ),
        (
            "<d:Sequence><r:Agency>a</r:Agency><r:ID>s</r:ID></d:Sequence>",
            "<Sequence> has no Agency, ID and Version, and no DDI URN",
        ),
        (
            f"<d:Sequence>{_identification('a', 's', '1')}<d:ControlConstructReference>"
            "<r:ID>x</r:ID><r:TypeOfObject>Sequence</r:TypeOfObject>"
            "</d:ControlConstructReference></d:Sequence>",
            "<ControlConstructReference> has no Agency, ID and Version, and no DDI URN",
        ),
    ],
    ids=["unknown reference", "nested top level", "unknown element", "no version", "bad ref"],
)
def test_what_the_spec_does_not_know_is_refused(tmp_path: Path, fragment: str, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        _parse(_write(tmp_path, fragment))


def test_a_root_other_than_fragment_instance_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "instance.xml"
    path.write_text('<DDIInstance xmlns="ddi:instance:3_3"/>', encoding="utf-8")
    with pytest.raises(ValueError, match="only FragmentInstance documents can be loaded"):
        _parse(path)
