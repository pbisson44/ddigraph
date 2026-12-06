"""The rust engine reads DDI-Lifecycle as the lxml engine does.

``ddigraph.ir.parse(path, engine="rust")`` must give, for a DDI-L 3
FragmentInstance (``lifecycle``) or an experimental DDI-L 4.0 ItemContainer
(``lifecycle4``) that the lxml engine reads, the same chunks, field by field
and in the same order, and the same report, at every chunk size and resolve
mode; and every error the lxml engine raises on a well-formed file, with the
same type and message. The XML reader is the one the DDI-CDI tests check
(``tests/test_engine_rust_cdi.py``), whose comparison these tests reuse.

The tests need ``ddigraph-core`` (``pip install ./rust``) and skip without it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from test_engine_rust_cdi import CHUNK_SIZES, PROFILE, RESOLVES, assert_same

from ddigraph.testing import fragment_instances
from ddigraph.utils.parsing import XMLLimitError

pytest.importorskip(
    "ddigraph_core", reason="the rust engine needs ddigraph-core: pip install ./rust"
)

FIXTURES = Path(__file__).parent / "fixtures"
#: Each DDI-L fixture, with the flavor it is read as. The reusable fragments
#: are a Codebook file, which both engines refuse as DDI-L alike.
LIFECYCLE_FIXTURES = [
    (FIXTURES / "fragment_instance.xml", "lifecycle"),
    (FIXTURES / "reusable_fragments.xml", "lifecycle"),
    # A Themis sample: a code list in two languages, with user IDs.
    (FIXTURES / "rdf" / "themis_multilingual.xml", "lifecycle"),
    *(
        (path, "lifecycle4")
        for path in sorted((FIXTURES / "experimental" / "lifecycle4").glob("*.xml"))
    ),
]

_NAMESPACES = (
    'xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
    'xmlns:d="ddi:datacollection:3_3" xmlns:l="ddi:logicalproduct:3_3" '
    'xmlns:s="ddi:studyunit:3_3" xmlns:g="ddi:group:3_3" xmlns:c="ddi:conceptualcomponent:3_3"'
)


def _id(id_: str, version: str = "1", agency: str = "a") -> str:
    return f"<r:Agency>{agency}</r:Agency><r:ID>{id_}</r:ID><r:Version>{version}</r:Version>"


def _ref(tag: str, id_: str, kind: str, version: str = "1", agency: str = "a") -> str:
    return f"<{tag}>{_id(id_, version, agency)}<r:TypeOfObject>{kind}</r:TypeOfObject></{tag}>"


def _write(tmp_path: Path, *fragments: str, top: str = "", head: str = "") -> Path:
    """Write a FragmentInstance; the fragment at index ``i`` starts on line ``i + 2``."""
    lines = [f"{head}<FragmentInstance {_NAMESPACES}>{top}"]
    lines += [f"<Fragment>{fragment}</Fragment>" for fragment in fragments]
    lines.append("</FragmentInstance>")
    path = tmp_path / "survey.xml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _id4(id_: str, version: str = "1", agency: str = "a") -> str:
    return f"<Agency>{agency}</Agency><ID>{id_}</ID><Version>{version}</Version>"


def _ref4(tag: str, id_: str, kind: str, version: str = "1") -> str:
    return f"<{tag}>{_id4(id_, version)}<TypeOfObject>{kind}</TypeOfObject></{tag}>"


def _write4(tmp_path: Path, *items: str) -> Path:
    """Write a DDI-L 4.0 ItemContainer; the item at index ``i`` starts on line ``i + 2``."""
    lines = ['<ItemContainer xmlns="ddi:instance:4_0">', *items, "</ItemContainer>"]
    path = tmp_path / "items.xml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _same(path: Path, flavor: str, **options: Any) -> Any:
    """Assert both engines read ``path`` as ``flavor`` alike; return what they give."""
    return assert_same(path, flavor=flavor, **options)


# -- the fixtures and generated documents ----------------------------------------------


@pytest.mark.parametrize(("path", "flavor"), LIFECYCLE_FIXTURES, ids=lambda value: str(value))
@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_every_fixture_reads_as_the_lxml_engine_reads_it(
    path: Path, flavor: str, resolve: str, chunk_size: int
) -> None:
    _same(path, flavor, resolve=resolve, chunk_size=chunk_size)


@settings(PROFILE, deadline=None)
@given(document=fragment_instances())
def test_generated_documents_read_as_the_lxml_engine_reads_them(
    tmp_path_factory: pytest.TempPathFactory, document: str
) -> None:
    path = tmp_path_factory.mktemp("generated") / "survey.xml"
    path.write_text(document, encoding="utf-8")
    for resolve in RESOLVES:
        for chunk_size in CHUNK_SIZES:
            _same(path, "lifecycle", resolve=resolve, chunk_size=chunk_size)


# -- what the DDI-L 3 frontend reads ------------------------------------------------------


def _category(id_: str, version: str = "1", agency: str = "a", body: str = "") -> str:
    return f"<l:Category>{_id(id_, version, agency)}{body}</l:Category>"


def _command(container: str, expression: str) -> str:
    command = f"<r:Command><r:Expression>{expression}</r:Expression></r:Command>"
    return f"<d:{container}>{command}</d:{container}>"


_DOCUMENTS: dict[str, list[str]] = {
    "nested identifiables": [
        f"<l:CodeList>{_id('cl')}"
        f"<l:Code>{_id('c1')}{_ref('r:CategoryReference', 'cat1', 'Category')}<r:Value>1</r:Value>"
        f"<l:Code>{_id('c1a')}<r:Value>1a</r:Value></l:Code></l:Code>"
        f"<l:Code>{_ref('r:CategoryReference', 'cat2', 'Category')}<r:Value>2</r:Value></l:Code>"
        f"<l:Code>{_id('c3')}{_ref('r:CategoryReference', 'cat1', 'Category')}</l:Code>"
        "</l:CodeList>",
        f"<d:ComputationItem>{_id('ci')}<r:InParameter>{_id('in')}</r:InParameter>"
        f"<r:Binding>{_ref('r:SourceParameterReference', 'out', 'OutParameter')}"
        f"{_ref('r:TargetParameterReference', 'in', 'InParameter')}</r:Binding>"
        "</d:ComputationItem>",
        _category("cat1"),
        _category("cat2"),
    ],
    "branches and conditions": [
        f"<d:IfThenElse>{_id('if')}"
        "<d:IfCondition><r:Command><r:Expression>x &gt; 1</r:Expression></r:Command>"
        f"</d:IfCondition>{_ref('d:ThenConstructReference', 'then', 'Sequence')}"
        + "".join(
            f"<d:ElseIf><d:IfCondition/>{_ref('d:ThenConstructReference', b, 'Sequence')}"
            "</d:ElseIf>"
            for b in ("b1", "b2")
        )
        + "</d:IfThenElse>",
        *(f"<d:Sequence>{_id(s)}</d:Sequence>" for s in ("then", "b1")),
        f"<d:Loop>{_id('loop')}{_command('InitialValue', 'i = 0')}"
        f"{_command('LoopWhile', 'i &lt; 3')}</d:Loop>",
        f"<d:RepeatWhile>{_id('rw')}<d:WhileCondition><r:Command><r:Code/>"
        "<r:Code> code </r:Code></r:Command></d:WhileCondition></d:RepeatWhile>",
        f"<d:RepeatUntil>{_id('ru')}{_command('UntilCondition', 'x &gt;= 3')}</d:RepeatUntil>",
        # DDI-L 3.3 holds the text in CommandContent.
        f"<d:IfThenElse>{_id('if33')}<d:IfCondition><r:Command>"
        "<r:ProgramLanguage>pseudo-code</r:ProgramLanguage>"
        "<r:CommandContent> WORK = 1 </r:CommandContent></r:Command></d:IfCondition>"
        "</d:IfThenElse>",
        f"<d:Loop>{_id('loop33')}<d:LoopWhile><r:Command><r:ProgramLanguage>SPSS"
        "</r:ProgramLanguage></r:Command></d:LoopWhile></d:Loop>",
    ],
    "ordered references": [
        f"<d:Sequence>{_id('s')}"
        + _ref("d:ControlConstructReference", "q", "QuestionConstruct") * 2
        + _ref("d:ControlConstructReference", "missing", "Gadget")
        + _ref("r:ConceptReference", "k", "Concept") * 2
        + "</d:Sequence>",
        f"<d:QuestionConstruct>{_id('q')}</d:QuestionConstruct>",
        f"<c:Concept>{_id('k')}</c:Concept>",
    ],
    "resolution by version": [
        _category("X", "1.10"),
        _category("X", "1.9"),
        _category("X", "9", "b"),
        _category("Z", "1.00"),
        _category("Z", "1.0"),
        f"<l:CodeList>{_id('cl')}"
        + "".join(
            f"<l:Code>{_ref('r:CategoryReference', id_, 'Category', version, agency)}</l:Code>"
            for agency, id_, version in [
                ("a", "X", "2"),
                ("a", "X", "1.9"),
                ("a", "X", "1.10"),
                ("a", "Y", "1"),
                ("c", "X", "1"),
                ("a", "Z", "1"),
                ("a", "X", "10"),
                ("a", "X", "9"),
            ]
        )
        + "</l:CodeList>",
    ],
    "properties of each label": [
        f"<d:MeasurementItem>{_id('mi')}<d:MeasurementText><d:LiteralText>"
        '<d:Text xml:lang="en">Measure</d:Text></d:LiteralText></d:MeasurementText>'
        "</d:MeasurementItem>",
        f"<d:QuestionItem>{_id('qi')}<d:QuestionItemName><r:String>Q</r:String>"
        "</d:QuestionItemName><d:QuestionText><d:LiteralText><d:Text>Age?</d:Text>"
        "</d:LiteralText></d:QuestionText><d:NumericDomain/><d:CodeDomain/></d:QuestionItem>",
        f"<d:QuestionGrid>{_id('qg')}<d:StructuredMixedGridResponseDomain>"
        "<d:GridResponseDomainInMixed><d:DateTimeDomain/></d:GridResponseDomainInMixed>"
        "</d:StructuredMixedGridResponseDomain></d:QuestionGrid>",
        f"<s:StudyUnit>{_id('su')}<r:Citation><r:Title><r:String xml:lang='fr'>Étude</r:String>"
        "</r:Title></r:Citation><r:Name>Named</r:Name><s:StudyUnitName>Not this</s:StudyUnitName>"
        "</s:StudyUnit>",
        f"<g:ResourcePackage>{_id('rp')}<r:Citation><r:Title><r:String>Package</r:String>"
        "</r:Title></r:Citation></g:ResourcePackage>",
        f"<l:Variable>{_id('v')}<l:VariableName><r:String>V1</r:String></l:VariableName>"
        "<l:VariableRepresentation><r:CodeRepresentation/></l:VariableRepresentation></l:Variable>",
        f"<l:CategoryScheme>{_id('cs')}{_category('c1')}{_category('c2')}</l:CategoryScheme>",
        f"<l:Category>{_id('cn')}<r:Label><r:Content>Shown</r:Content></r:Label>"
        "<l:CategoryName><r:String>Named</r:String></l:CategoryName></l:Category>",
        f"<d:Instrument>{_id('inst')}<d:InstrumentName><r:String>I</r:String></d:InstrumentName>"
        "<r:Name>Not this</r:Name></d:Instrument>",
        f"<d:Sequence>{_id('seq')}<d:ConstructName><r:String>Main</r:String></d:ConstructName>"
        "</d:Sequence>",
        f"<l:CodeList>{_id('cl2')}<r:Label><r:Content/><r:Content>Second</r:Content></r:Label>"
        "<l:CodeListName><r:String> </r:String></l:CodeListName><r:Name>Fallback</r:Name>"
        "<l:Code><r:Value>1</r:Value></l:Code><l:Code/></l:CodeList>",
    ],
    "conflicts and dropped elements": [
        _category("K", body="<r:Label><r:Content>first</r:Content></r:Label>"),
        _category("K", body=_ref("r:NoSuchReference", "x", "Category")),
        f"<l:CodeList>{_id('cl')}<l:Code>{_id('code')}</l:Code></l:CodeList>",
        # Dropped with its codes: the second CodeList still contains the kept code.
        f"<l:CodeList>{_id('cl')}<l:Code>{_id('code')}</l:Code><l:Code>{_id('new')}</l:Code>"
        "</l:CodeList>",
        # A code first held by a dropped list goes to the next element read.
        f"<l:CodeList>{_id('other')}<l:Code>{_id('new')}</l:Code><l:Code>{_id('new')}</l:Code>"
        "</l:CodeList>",
    ],
    "identity from the urn": [
        "<l:Category><r:URN>urn:ddi:int.example:c:1:2.0</r:URN></l:Category>",
        "<l:Category><r:URN>URN:DDI:a.b:x:1</r:URN><r:Agency>a.b</r:Agency></l:Category>",
        f"<l:CodeList>{_id('cl')}<l:Code><r:URN>urn:ddi:a</r:URN></l:Code>"
        "<l:Code><r:URN>urn:isbn:1</r:URN></l:Code></l:CodeList>",
    ],
    "stubs and their labels": [
        f"<d:QuestionConstruct>{_id('qc')}"
        f"{_ref('d:QuestionReference', 'q1', 'QuestionItem')}"
        f"{_ref('d:QuestionReference', 'q1', 'Gadget')}"
        f"{_ref('d:QuestionReference', 'q2', ' QuestionItem ')}"
        f"<d:Wrapper><d:Deeper>{_ref('r:ConceptReference', 'k', 'Concept')}</d:Deeper></d:Wrapper>"
        "</d:QuestionConstruct>",
        # No TypeOfObject, or an empty one: the tag names the label, if the spec has it.
        f"<l:Variable>{_id('v')}<r:CodeListReference>{_id('cl')}</r:CodeListReference>"
        f"<r:ConceptReference>{_id('k2')}<r:TypeOfObject/></r:ConceptReference>"
        f"<r:ConceptReference><r:URN>urn:ddi:a:k3:1</r:URN></r:ConceptReference>"
        f"<d:QuestionReference>{_id('q3')}</d:QuestionReference>"
        f"<r:UniverseReference>{_id('u')}</r:UniverseReference>"
        "<r:ExternalURLReference>https://example.org</r:ExternalURLReference>"
        f"<r:CustomReference>{_id('x')}</r:CustomReference>"
        "<r:CodeListReference><r:Agency>a</r:Agency></r:CodeListReference></l:Variable>",
        f"<l:Universe>{_id('u')}</l:Universe>",
    ],
    "languages and text": [
        f"<l:Category xml:lang='fr'>{_id('l1')}<r:Label><r:Content>Étiquette</r:Content>"
        "</r:Label></l:Category>",
        f"<l:Category>{_id('l2')}<r:Label xml:lang='en_CA'><r:Content xml:lang=''>None"
        "</r:Content></r:Label></l:Category>",
        f"<l:Category>{_id('l3')}<r:Label><r:Content xml:lang='not a tag'>Bad</r:Content>"
        "</r:Label><l:CategoryName>a<!-- c -->b</l:CategoryName></l:Category>",
        f"<l:Category>{_id('l4')}<r:Label><r:Content><![CDATA[x < y]]> &amp; &#233;</r:Content>"
        "</r:Label><l:CategoryName><r:String><b>child</b>tail</r:String>own</l:CategoryName>"
        "</l:Category>",
    ],
    "user IDs": [
        f"<l:CodeList>{_id('cl')}<r:UserID typeOfUserID='SSME'>CL5</r:UserID>"
        "<r:UserID typeOfUserID='IMDB'> 100 </r:UserID><r:UserID>plain</r:UserID>"
        "<r:UserID typeOfUserID='IMDB'>100</r:UserID><r:UserID typeOfUserID='X'> </r:UserID>"
        "<r:UserID typeOfUserID=' spaced\ttype '>v</r:UserID>"
        f"<l:Code>{_id('code')}<r:UserID typeOfUserID='IMDB'>code</r:UserID></l:Code>"
        "</l:CodeList>",
        _category("cat", body="<r:UserID typeOfUserID=''>e</r:UserID><r:UserID>e</r:UserID>"),
    ],
    # A fragment is read at its end, then freed with what comes before it.
    "a fragment in an item": [
        f"<l:CodeList>{_id('cl')}<Fragment>{_category('inner')}</Fragment>"
        f"<l:Code>{_id('code')}</l:Code></l:CodeList>",
    ],
    "a fragment before an item": [
        f"<Fragment>{_category('inner')}</Fragment>\n<l:CodeList>{_id('cl')}"
        f"<l:Code>{_id('code')}</l:Code></l:CodeList>",
    ],
}


# A sequence whose untyped references count as no construct, in both engines.
_DOCUMENTS["an untyped construct"] = [
    f"<d:Sequence>{_id('s')}<d:ControlConstructReference>{_id('q')}</d:ControlConstructReference>"
    f"{_ref('d:ControlConstructReference', 'q', 'QuestionConstruct')}</d:Sequence>",
    f"<d:QuestionConstruct>{_id('q')}</d:QuestionConstruct>",
]


@pytest.mark.parametrize("fragments", _DOCUMENTS.values(), ids=list(_DOCUMENTS))
@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_what_the_frontend_reads_is_read_alike(
    tmp_path: Path, fragments: list[str], resolve: str, chunk_size: int
) -> None:
    _same(_write(tmp_path, *fragments), "lifecycle", resolve=resolve, chunk_size=chunk_size)


@pytest.mark.parametrize("resolve", RESOLVES)
def test_top_level_references_and_entry_points_are_read_alike(tmp_path: Path, resolve: str) -> None:
    top = (
        _ref("TopLevelReference", "inst", "Instrument")
        + _ref("TopLevelReference", "su", "StudyUnit")
        + _ref("TopLevelReference", "gone", "Sequence")
    )
    fragments = [
        f"<d:Instrument>{_id('inst')}</d:Instrument>",
        f"<s:StudyUnit>{_id('su')}</s:StudyUnit>",
        f"<s:StudyUnit>{_id('su2')}</s:StudyUnit>",
    ]
    _same(_write(tmp_path, *fragments, top=top), "lifecycle", resolve=resolve)


@pytest.mark.parametrize("name", [None, "", "Survey"])
def test_the_dataset_node_is_written_alike(tmp_path: Path, name: str | None) -> None:
    _same(_write(tmp_path, _category("c")), "lifecycle", dataset_name=name)


def test_the_root_s_language_is_inherited_alike(tmp_path: Path) -> None:
    path = tmp_path / "survey.xml"
    path.write_text(
        f"<FragmentInstance {_NAMESPACES} xml:lang='de'><Fragment>"
        f"{_category('c', body='<r:Label><r:Content>Kategorie</r:Content></r:Label>')}"
        "</Fragment></FragmentInstance>",
        encoding="utf-8",
    )
    _same(path, "lifecycle")


# -- what the DDI-L 4.0 frontend reads ------------------------------------------------------


def _code4(tag: str, attributes: str = "") -> str:
    """Return a Code of the Category cat-1 holding the Code code-1a, as the element ``tag``."""
    nested = f"<Code>{_id4('code-1a')}</Code>"
    category = _ref4("CategoryReference", "cat-1", "Category")
    return f"<{tag}{attributes}>{_id4('code-1')}{category}{nested}</{tag}>"


_XSI = ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="CodeType"'

_ITEMS: dict[str, list[str]] = {
    "copies are not read": [
        f"<VariableStatistics>{_id4('vs-1')}<UnfilteredCategoryStatistics><VariableCategory>"
        f"<CategoryValue>{_code4('CodeReference')}</CategoryValue></VariableCategory>"
        "</UnfilteredCategoryStatistics></VariableStatistics>",
        f"<OtherMaterial>{_id4('om-1')}<Relationship>"
        f"{_code4('RelatedToReference_IdentifiableType', _XSI)}</Relationship></OtherMaterial>",
        f"<CodeList>{_id4('cl-1')}{_code4('Code')}</CodeList>",
    ],
    "location value copies": [
        f"<GeographicLocation>{_id4('gl-1')}<LocationValue>{_id4('lv-1')}"
        + "".join(
            f"<{copy}>{_id4('lv-0')}<DefiningCharacteristic><Characteristic>"
            f"{_ref4('ControlledVocabularyCodeListReference', 'cl-9', 'CodeList')}"
            f"</Characteristic></DefiningCharacteristic></{copy}>"
            for copy in ("SupersedesLocationValue", "PrecedesPartialLocationValue")
        )
        + "</LocationValue></GeographicLocation>",
    ],
    "references of every kind": [
        f"<DataRelationship>{_id4('dr-1')}<LogicalRecord>{_id4('lr-1')}<VariableValueReference>"
        f"{_ref4('VariableReference', 'v-1', 'Variable')}</VariableValueReference>"
        "</LogicalRecord></DataRelationship>",
        f"<ProprietaryRecordLayout>{_id4('pl-1')}"
        f"{_ref4('CodedDataAsText', 'mtr-1', 'ManagedTextRepresentation')}"
        "</ProprietaryRecordLayout>",
        f"<IfThenElse>{_id4('if-1')}{_ref4('ThenConstructReference', 's-1', 'Sequence')}"
        + "".join(
            f"<ElseIf>{_ref4('ThenConstructReference', s, 'Sequence')}</ElseIf>"
            for s in ("s-2", "s-3")
        )
        + "</IfThenElse>",
        f"<Sequence>{_id4('s-1')}</Sequence>",
    ],
    "properties 4.0 owns": [
        f"<CodeList>{_id4('cl-1')}<Code>{_id4('c-1')}<Value>1</Value></Code></CodeList>",
        f"<QuestionGrid>{_id4('qg-1')}<GridDimension><CodeDomain/><Rank>1</Rank></GridDimension>"
        "</QuestionGrid>",
        f"<Category>{_id4('cat-1')}<Label><Content xml:lang='en'>Yes</Content></Label></Category>",
    ],
    "top-level references": [
        _ref4("TopLevelReference", "cat-1", "Category"),
        _ref4("TopLevelReference", "gone", "Category"),
        f"<Category>{_id4('cat-1')}</Category>",
    ],
}


@pytest.mark.parametrize("items", _ITEMS.values(), ids=list(_ITEMS))
@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_what_the_4_0_frontend_reads_is_read_alike(
    tmp_path: Path, items: list[str], resolve: str, chunk_size: int
) -> None:
    _same(_write4(tmp_path, *items), "lifecycle4", resolve=resolve, chunk_size=chunk_size)


def test_a_ddi_l_3_file_read_as_4_0_and_back_is_read_alike(tmp_path: Path) -> None:
    _same(_write(tmp_path, _category("c")), "lifecycle4")
    _same(_write4(tmp_path, f"<Category>{_id4('c')}</Category>"), "lifecycle")


# -- refusals ---------------------------------------------------------------------------------

_REFUSED: dict[str, tuple[str, list[str], str]] = {
    "an unknown element": ("lifecycle", ["<l:Gadget/>"], ""),
    "an element without an identity": ("lifecycle", ["<l:Category><r:Label/></l:Category>"], ""),
    "an unknown reference": (
        "lifecycle",
        [_category("c", body=_ref("r:NoSuchReference", "x", "Category"))],
        "",
    ),
    "a reference without an identity": (
        "lifecycle",
        [
            _category(
                "c",
                body="<r:ConceptReference><r:TypeOfObject>Concept</r:TypeOfObject>"
                "</r:ConceptReference>",
            )
        ],
        "",
    ),
    "a top-level reference without an identity": (
        "lifecycle",
        [_category("c")],
        "<TopLevelReference><r:TypeOfObject>Category</r:TypeOfObject></TopLevelReference>",
    ),
    "a kept element's error before a later one": (
        "lifecycle",
        [_category("c", body=_ref("r:NoSuchReference", "x", "Category")), "<l:Gadget/>"],
        "",
    ),
    "an unresolved reference before an unknown element": (
        "lifecycle",
        [_category("c", body=_ref("r:ConceptReference", "x", "Concept")), "<l:Gadget/>"],
        "",
    ),
    "a 4.0 fragment": ("lifecycle4", [f"<Fragment>{_id4('f')}</Fragment>"], ""),
    "a 4.0 item without an identity": ("lifecycle4", ["<Category><Label/></Category>"], ""),
}


@pytest.mark.parametrize(("flavor", "fragments", "top"), _REFUSED.values(), ids=list(_REFUSED))
@pytest.mark.parametrize("resolve", RESOLVES)
def test_what_the_lxml_engine_refuses_is_refused_alike(
    tmp_path: Path, flavor: str, fragments: list[str], top: str, resolve: str
) -> None:
    if flavor == "lifecycle":
        path = _write(tmp_path, *fragments, top=top)
    else:
        path = _write4(tmp_path, *fragments)
    error = _same(path, flavor, resolve=resolve)
    assert isinstance(error, ValueError)


@pytest.mark.parametrize(
    ("root", "flavor"),
    [("DDIInstance", "lifecycle"), ("FragmentInstance", "lifecycle4"), ("Wrapper", "lifecycle")],
)
def test_another_root_is_refused_alike(tmp_path: Path, root: str, flavor: str) -> None:
    path = tmp_path / "survey.xml"
    path.write_text(f'<{root} xmlns="ddi:instance:3_3"><Fragment/></{root}>', encoding="utf-8")
    error = _same(path, flavor)
    assert isinstance(error, ValueError) and f"<{root}>" in str(error)


# -- lines past 65,535 -----------------------------------------------------------------------

#: Fragments laid out as files lay them out, for lines past libxml2's 65,535.
_LAYOUTS = [
    # Indented, with a nested code and a reference.
    "\n  <l:CodeList>\n    {id}\n    <l:Code>\n      {code}\n"
    "      {ref}\n    </l:Code>\n  </l:CodeList>\n",
    # On one line.
    "<l:CodeList>{id}<l:Code>{code}{ref}</l:Code></l:CodeList>",
    # A blank line, or a comment, before the first child.
    "<l:CodeList>\n\n{id}<l:Code>\n\n{code}</l:Code></l:CodeList>",
    "<l:CodeList><!-- c -->\n{id}<l:Code><!-- c -->{code}\n{ref}</l:Code></l:CodeList>",
    # A start tag over lines, and a reference with a comment first.
    "<l:CodeList\n\n>{id}<r:CategoryReference><!-- c -->\n<r:Agency>a</r:Agency><r:ID>x</r:ID>"
    "<r:Version>1</r:Version><r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference>"
    "</l:CodeList>",
    # The same key again: a conflict, whose lines the report carries.
    "<l:CodeList>\n{again}</l:CodeList>",
    # A Fragment nested after the item's first text, which freeing the Fragment keeps.
    "<l:CodeList>\n<Fragment>{category}</Fragment>{split}</l:CodeList>",
]


@pytest.mark.parametrize("before", [65_500, 70_000])
def test_lines_past_65535_are_read_as_lxml_reads_them(tmp_path: Path, before: int) -> None:
    fragments = [
        layout.format(
            id=_id(f"cl{at}"),
            code=_id(f"c{at}"),
            ref=_ref("r:CategoryReference", f"cat{at}", "Category"),
            again=_id("cl0"),
            category=_category(f"k{at}"),
            split=_id(f"cl{at}").replace("<r:Agency>", "<r:Agency>\n"),
        )
        for at, layout in enumerate(_LAYOUTS * 20)
    ]
    top = "\n" * before + _ref("TopLevelReference", "cl0", "CodeList").replace("><", ">\n<")
    path = _write(tmp_path, *fragments, top=top)
    assert len(path.read_text(encoding="utf-8").splitlines()) > 65_535
    for resolve in RESOLVES:
        _same(path, "lifecycle", resolve=resolve, chunk_size=1)
    items = [f"<Category>\n{_id4(f'k{at}')}</Category>" for at in range(30)]
    path = _write4(tmp_path, "\n" * before, *items)
    _same(path, "lifecycle4")


def test_an_error_past_line_65535_names_the_line_lxml_names(tmp_path: Path) -> None:
    bad = _category("c", body="\n" + _ref("r:NoSuchReference", "x", "Category"))
    error = _same(_write(tmp_path, "\n" * 70_000 + _category("ok"), bad), "lifecycle")
    assert isinstance(error, ValueError) and ":70" in str(error)


# -- a safety limit soon after another error -------------------------------------------------

#: A tree deeper than libxml2's limit of 256 levels.
_DEEP = "<a>" * 300 + "</a>" * 300

#: A DTD with an entity that expands 10 times another of 150,000 bytes.
_BOMB = f'<!DOCTYPE FragmentInstance [<!ENTITY n "{"x" * 150_000}"><!ENTITY e "{"&n;" * 10}">]>'


@pytest.mark.parametrize(
    ("root", "flavor"), [("DDIInstance", "lifecycle"), ("FragmentInstance", "lifecycle4")]
)
@pytest.mark.parametrize("spaces", [0, 40_000])
def test_a_limit_in_the_root_s_read_comes_before_a_wrong_root(
    tmp_path: Path, root: str, flavor: str, spaces: int
) -> None:
    """The lxml engine reads the root first, and stops at a limit in the same 32 KB."""
    path = tmp_path / "survey.xml"
    body = f"{' ' * spaces}<Fragment>{_DEEP}</Fragment>"
    path.write_text(f'<{root} xmlns="ddi:instance:3_3">{body}</{root}>', encoding="utf-8")
    error = _same(path, flavor)
    assert isinstance(error, XMLLimitError) == (spaces == 0)


@pytest.mark.parametrize("between", [0, 300])
def test_a_limit_in_the_root_s_read_comes_before_a_kept_element_s_error(
    tmp_path: Path, between: int
) -> None:
    bad = _category("bad", body=_ref("r:NoSuchReference", "x", "Category"))
    filler = [_category(f"f{at}") for at in range(between)]
    bomb = _category("c", body="<r:Label><r:Content>&e;</r:Content></r:Label>")
    error = _same(_write(tmp_path, bad, *filler, bomb, head=_BOMB), "lifecycle")
    assert isinstance(error, XMLLimitError) == (between == 0)


@pytest.mark.parametrize("count", [900, 1_100])
def test_a_limit_in_the_read_of_a_1000th_element_comes_before_an_error_after_it(
    tmp_path: Path, count: int
) -> None:
    """At every 1,000th element's end, lxml looks for a limit in the 32 KB libxml2 read."""
    path = tmp_path / "survey.xml"
    body = f"{' ' * 40_000}{'<x/>' * count}<Fragment><l:Gadget/></Fragment><Fragment>{_DEEP}"
    path.write_text(
        f"<FragmentInstance {_NAMESPACES}>{body}</Fragment></FragmentInstance>", encoding="utf-8"
    )
    error = _same(path, "lifecycle")
    assert isinstance(error, XMLLimitError) == (count > 1_000)


# -- limits libxml2 raises late ---------------------------------------------------------------

_OVER = "x" * 11_000_000


@pytest.mark.parametrize(
    ("fragment", "root", "message"),
    [
        (
            "\n" * 70_000 + _category("c", body=f'<r:Label b="{_OVER}"/>' + "t" * 40_000),
            "",
            "the element at line 70002 has an attribute b of 11,000,000 bytes",
        ),
        (_category("c"), f' b="{_OVER}"', "the element at line 1 has an attribute b of"),
    ],
    ids=["nested, before a tail the read cuts", "the root"],
)
def test_an_attribute_value_over_the_limit_is_refused_as_lxml_refuses_it(
    tmp_path: Path, fragment: str, root: str, message: str
) -> None:
    """An attribute value over 10 MB is refused with lxml's message and line.

    The lxml engine refuses it at the element's end, with the line its tree gives the
    element once it holds the whole read; the root's, as it reads the root first.
    """
    path = _write(tmp_path, fragment)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("<FragmentInstance ", f"<FragmentInstance{root} ", 1))
    error = _same(path, "lifecycle")
    assert isinstance(error, XMLLimitError) and message in str(error)


@pytest.mark.parametrize("then", [False, True], ids=["alone", "then a refused element"])
def test_the_buffer_limit_comes_at_the_end_of_the_read_after_its_elements(
    tmp_path: Path, then: bool
) -> None:
    """An element refused in the read of a buffer's limit is refused first.

    libxml2 checks its buffer once it has parsed the whole read: the frontend reads
    the read's elements first.
    """
    big = _category("c", body=f"<r:Label>x</r:Label{' ' * 10_010_000}>")
    bad = _category("bad", body=_ref("r:NoSuchReference", "x", "Category")) if then else ""
    error = _same(_write(tmp_path, big, *([bad] if then else [])), "lifecycle")
    assert isinstance(error, XMLLimitError) != then
