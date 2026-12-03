"""The rust engine reads DDI Codebook as the lxml engine does.

``ddigraph.ir.parse(path, engine="rust")`` must give, for a Codebook file the
lxml engine reads, the same chunks, field by field and in the same order, and
the same report, at every chunk size and resolve mode; and every error the
lxml engine raises on a well-formed file, with the same type and message. The
lines past 65,535 are lxml's too: the engine reads each element once its tree
holds the whole 32 KB read, as lxml's does, and frees what it read as the lxml
frontend frees it. The XML reader is the one the DDI-CDI tests check
(``tests/test_engine_rust_cdi.py``), whose comparison these tests reuse.

The tests need ``ddigraph-core`` (``pip install ./rust``) and skip without it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from test_engine_rust_cdi import (
    CHUNK_SIZES,
    PROFILE,
    RESOLVES,
    _read_in_a_capped_child,
    assert_same,
    read_engine,
)

from ddigraph.testing import codebooks
from ddigraph.utils.parsing import XMLLimitError

pytest.importorskip(
    "ddigraph_core", reason="the rust engine needs ddigraph-core: pip install ./rust"
)

FIXTURES = Path(__file__).parent / "fixtures"
#: The Codebook fixtures: the reusable fragments are a Codebook file too.
CODEBOOK_FIXTURES = [FIXTURES / "codebook_sample.xml", FIXTURES / "reusable_fragments.xml"]

_HEAD = '<codeBook xmlns="ddi:codebook:2_5" xmlns:r="ddi:reusable:3_3">'


def _write(tmp_path: Path, body: str, *, head: str = "", before: int = 0) -> Path:
    """Write a codeBook that holds ``body``, after ``before`` blank lines."""
    path = tmp_path / "codebook.xml"
    path.write_text(f"{head}{_HEAD}{chr(10) * before}{body}</codeBook>\n", encoding="utf-8")
    return path


def _same(path: Path, **options: Any) -> Any:
    """Assert both engines read ``path`` as Codebook alike; return what they give."""
    return assert_same(path, flavor="codebook", **options)


# -- the fixtures and generated documents ----------------------------------------------


@pytest.mark.parametrize("path", CODEBOOK_FIXTURES, ids=lambda path: path.name)
@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_every_fixture_reads_as_the_lxml_engine_reads_it(
    path: Path, resolve: str, chunk_size: int
) -> None:
    _same(path, resolve=resolve, chunk_size=chunk_size)


@settings(PROFILE, deadline=None)
@given(document=codebooks())
def test_generated_documents_read_as_the_lxml_engine_reads_them(
    tmp_path_factory: pytest.TempPathFactory, document: str
) -> None:
    path = tmp_path_factory.mktemp("generated") / "codebook.xml"
    path.write_text(document, encoding="utf-8")
    for resolve in RESOLVES:
        for chunk_size in CHUNK_SIZES:
            _same(path, resolve=resolve, chunk_size=chunk_size)


# -- what the frontend reads ---------------------------------------------------------------

_DOCUMENTS: dict[str, str] = {
    "labels, generic elements and constructs": (
        '<stdyDscr ID="s" agency="A" version="1"><citation><titlStmt><titl>T</titl>'
        "</titlStmt></citation><stdyInfo><abstract>About</abstract></stdyInfo></stdyDscr>"
        '<docDscr><citation ID="c"><titlStmt><titl>Doc</titl></titlStmt></citation></docDscr>'
        '<dataDscr ID="dd"><notes ID="n1">a note<labl>inner</labl></notes>'
        "<notes>no ID, no node</notes><myConstruct><labl>c</labl></myConstruct>"
        '<IfThenElse ID="ite"><label>if</label></IfThenElse></dataDscr>'
        '<othrStdyMat ID="o"><relMat ID="m">material</relMat></othrStdyMat>'
    ),
    "variables, categories and their links": (
        '<fileDscr ID="F1"><fileTxt><fileName>data.csv</fileName></fileTxt></fileDscr>'
        '<dataDscr><varGrp ID="g" var="v1 v2  missing&#9;v3"><labl>Group</labl>'
        '<varRef IDREF="v1"/><var ID="v2"/></varGrp>'
        '<var ID="v1" name="AGE"><location fileid="F1"/><location FILEID="F2"/>'
        "<labl xml:lang='fr'>Âge</labl><qstn ID='q1'><qstnLit>How old?</qstnLit>"
        "<qstnItem><qstnLit>Item</qstnLit></qstnItem></qstn><universe>Adults</universe>"
        "<concept>Age</concept><catgry><catValu>1</catValu><labl>One</labl></catgry>"
        "<catgry><catValu>1</catValu><labl>One</labl></catgry>"
        '<catgryGrp ID="cg" catgry="c1"><catgryRef IDREF="c2"/></catgryGrp>'
        '<catgry ID="c1"><catValu>2</catValu></catgry></var>'
        '<var ID="v2"><txt>Second</txt></var><var name="no ID"/><var name="no ID"/>'
        '<nCube ID="n1"/><nCubeGrp ID="ng" nCube="n1 n2"><nCubeRef> n3 </nCubeRef></nCubeGrp>'
        "</dataDscr>"
    ),
    "questions, instruments and references": (
        '<dataDscr><qstn ID="q"><qstnLit>Q</qstnLit><r:ControlConstructReference>'
        "<r:Agency>a</r:Agency><r:ID>cc</r:ID><r:Version>1</r:Version>"
        "</r:ControlConstructReference><r:QuestionReference><r:URN>urn:ddi:a:x:1</r:URN>"
        "</r:QuestionReference></qstn>"
        '<instrument ID="i"><labl>Survey</labl><r:ControlConstructReference>first'
        "</r:ControlConstructReference><r:ExternalInstrumentLocation>http://x"
        "</r:ExternalInstrumentLocation><r:FieldedLanguages>en</r:FieldedLanguages>"
        "</instrument><sequence ID='cc'><labl>Main</labl></sequence>"
        '<repVar ID="rv" concept="k"><labl>Rep</labl></repVar><concept ID="k">K</concept>'
        '<studyDevelopment ID="sd"><r:DevelopmentResultsReference><r:ID>d</r:ID>'
        "</r:DevelopmentResultsReference></studyDevelopment></dataDscr>"
    ),
    "dataset links, policies and coverage": (
        '<stdyDscr><stdyInfo><sumDscr><nation>Canada</nation><timePrd start="2020"/>'
        "</sumDscr></stdyInfo><dataAccs><setAvail><accsPlac>here</accsPlac></setAvail>"
        '</dataAccs></stdyDscr><archive ID="a">Archive</archive>'
        '<producer ID="p" abbr="P"><producerName>Producer</producerName></producer>'
        '<fundAg agency="F" grantNo="g1"/><AuthEnty role="lead">Author</AuthEnty>'
    ),
    "conflicts, wrong labels and the dataset identity": (
        '<dataDscr><var ID="dup"><catgry ID="kept"/></var><var ID="dup"><catgry ID="gone"/>'
        '</var><varGrp ID="wrong" var="c1 :dataset"/><catgry ID="c1"/>'
        '<catgryGrp ID="cg" catgry="dup c1 nowhere"/><varGrp ID="g2" var="nowhere"/></dataDscr>'
    ),
    "languages and text": (
        '<dataDscr xml:lang="de"><var ID="l1"><labl>Erbt</labl></var>'
        '<var ID="l2" xml:lang=" en_CA "><labl>Own</labl><txt xml:lang="not a tag">T</txt></var>'
        '<var ID="l3"><labl>a<!-- c -->b</labl><txt><?pi x?>after</txt></var>'
        '<var ID="l4"><labl><![CDATA[x < y]]> &amp; &#233;</labl></var>'
        '<var ID="l5"><labl>\u00a0 spaced \u3000</labl><txt>\r\nline\rends\r\n</txt></var>'
        "</dataDscr>"
    ),
}


@pytest.mark.parametrize("body", _DOCUMENTS.values(), ids=list(_DOCUMENTS))
@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_what_the_frontend_reads_is_read_alike(
    tmp_path: Path, body: str, resolve: str, chunk_size: int
) -> None:
    _same(_write(tmp_path, body), resolve=resolve, chunk_size=chunk_size)


def test_the_dtd_gives_ids_and_languages_alike(tmp_path: Path) -> None:
    head = (
        '<!DOCTYPE codeBook [<!ATTLIST var ID CDATA "defaulted" xml:lang CDATA "fr">'
        '<!ATTLIST labl xml:lang CDATA #FIXED "it">]>'
    )
    body = '<dataDscr><var><labl>Etichetta</labl></var><var ID="own"><txt>T</txt></var></dataDscr>'
    found = _same(_write(tmp_path, body, head=head))
    keys = [node.properties.get("ddi_id") for chunk in found[0] for node in chunk.nodes]
    assert "defaulted" in keys and "own" in keys


def test_attributes_the_dtd_types_are_normalized_alike(tmp_path: Path) -> None:
    """libxml2 drops and collapses the spaces of a value of a type other than CDATA.

    Not those of an entity's text, though; and its declaration drops a default value
    its type does not allow, which lxml's ``get`` then does not find.
    """
    head = (
        '<!DOCTYPE codeBook [<!ENTITY e " x  y "><!ATTLIST var ID ID #IMPLIED '
        'name NMTOKENS "  a   b  "><!ATTLIST location fileid IDREF #IMPLIED>'
        "<!ATTLIST varGrp var IDREFS #IMPLIED><!ATTLIST timePrd start NMTOKEN #IMPLIED>"
        '<!ATTLIST catgry ID ID "not a name">]>'
    )
    body = (
        '<fileDscr ID="F1"/><stdyDscr><stdyInfo><sumDscr><timePrd start=" 2020 "/>'
        '</sumDscr></stdyInfo></stdyDscr><dataDscr><varGrp ID="g" var="  v1 \t v2&#32;&#32;"/>'
        '<var ID=" v1 "><location fileid="\n F1 "/><catgry/></var>'
        '<var ID="&#32;v2&#32;" name="a  &e;  b"/></dataDscr>'
    )
    found = _same(_write(tmp_path, body, head=head))
    nodes = [node for chunk in found[0] for node in chunk.nodes]
    assert {"v1", "v2"} <= {node.properties.get("ddi_id") for node in nodes}
    assert not [node for node in nodes if node.unresolved]


@pytest.mark.parametrize(
    ("declarations", "body"),
    [
        # A declared entity ends white space, even an empty one, nested or not.
        ('<!ENTITY f ""><!ATTLIST var ID ID #IMPLIED>', '<var ID="&f; v1"/>'),
        ('<!ENTITY f ""><!ENTITY n "&f;"><!ATTLIST var ID ID #IMPLIED>', '<var ID="&n; v1"/>'),
        ('<!ENTITY f ""><!ATTLIST var name NMTOKENS #IMPLIED>', '<var ID="v1" name="a &f;"/>'),
        # libxml2 lets NMTOKENS and enumeration defaults start with blanks.
        ('<!ATTLIST var name NMTOKENS "&#10;a b">', '<var ID="v1"/>'),
        ('<!ATTLIST var name NMTOKENS "&#9; a  b">', '<var ID="v1"/>'),
        ('<!ATTLIST var name (a|b) "&#9;a">', '<var ID="v1"/>'),
        ('<!ATTLIST var name (a|b) "&#13;a">', '<var ID="v1"/>'),
        ('<!ATTLIST labl xml:lang NMTOKENS "&#10;fr">', '<var ID="v1"><labl>L</labl></var>'),
        # Not those of NMTOKEN or ID.
        ('<!ATTLIST var name NMTOKEN "&#9;a">', '<var ID="v1"/>'),
    ],
)
def test_a_typed_value_s_white_space_is_read_alike(
    tmp_path: Path, declarations: str, body: str
) -> None:
    head = f"<!DOCTYPE codeBook [{declarations}]>"
    _same(_write(tmp_path, f"<dataDscr>{body}</dataDscr>", head=head))


@pytest.mark.parametrize("name", [None, "", "Labour Force Survey"])
def test_the_dataset_node_is_written_alike(tmp_path: Path, name: str | None) -> None:
    _same(_write(tmp_path, '<dataDscr><var ID="v"/></dataDscr>'), dataset_name=name)


@pytest.mark.parametrize(
    "body",
    [
        '<dataDscr><varGrp ID="g" var="v1"/></dataDscr>',
        '<dataDscr><varGrp ID="g" var="c"/><catgry ID="c"/></dataDscr>',
        '<dataDscr><catgryGrp ID="g" catgry="v"/><varGrp ID="h" var="v"/></dataDscr>',
    ],
    ids=["not in the file", "a wrong label", "a stub's label"],
)
def test_an_unresolved_reference_fails_alike(tmp_path: Path, body: str) -> None:
    error = _same(_write(tmp_path, body), resolve="fail")
    assert isinstance(error, ValueError) and "is not resolved" in str(error)


def test_the_engine_reads_codebook_and_refuses_a_flavor_name_it_does_not_know(
    tmp_path: Path,
) -> None:
    path = _write(tmp_path, '<dataDscr><var ID="v"/></dataDscr>')
    core = pytest.importorskip("ddigraph_core")
    options = {
        "dataset_id": "d",
        "dataset_name": None,
        "chunk_size": 10,
        "resolve": "exact",
        "huge_tree": False,
        "memory_limit": 2**20,
    }
    message = r'^unknown flavor "rdf"; the rust engine reads codebook, lifecycle, lifecycle4, '
    with pytest.raises(core.UnsupportedFlavorError, match=message + "cdi and cdi11$"):
        core.parse(str(path), "rdf", **options)
    chunks, _ = core.parse(str(path), "codebook", **options)
    assert chunks


# -- lines past 65,535 ---------------------------------------------------------------------

#: Elements laid out as files lay them out, many empty, whose lines past 65,535
#: lxml takes from the nodes around them, as the tree holds them then.
_LAYOUTS = [
    '<var ID="v{n}" name="V{n}">\n  <labl>Label {n}</labl>\n  <catgry><catValu>1</catValu>'
    "</catgry>\n</var>",
    '<var name="W{n}"><labl xml:lang="fr">L{n}</labl><location fileid="F1"/></var>',
    '<var ID="e{n}"/>',
    '<var ID="f{n}"></var>',
    '<notes ID="n{n}">note {n}<var ID="in{n}"/></notes>',
    '<!-- c{n} -->\n<var ID="c{n}"><qstn><qstnLit>Q{n}</qstnLit></qstn></var>',
    '<varGrp ID="g{n}" var="v{n} e{n}"/>',
    '<fileDscr ID="F{n}"><fileTxt><fileName>f{n}</fileName></fileTxt></fileDscr>',
    '<var ID="t{n}">\n\n<labl>x\ny</labl>\n<?pi x?><catgry ID="k{n}"/></var>',
    "<anlyInfo><notes>n</notes></anlyInfo>",
    '<othrStdyMat ID="o{n}"><relMat>m</relMat></othrStdyMat>',
    '<var ID="d{n}"/>' + "x" * 600 + '<var ID="d2{n}"/>',
]


@pytest.mark.parametrize("before", [65_500, 70_000])
def test_lines_past_65535_are_read_as_lxml_reads_them(tmp_path: Path, before: int) -> None:
    elements = "\n".join(layout.format(n=at) for at, layout in enumerate(_LAYOUTS * 30))
    body = f'<dataDscr ID="dd">\n{elements}\n</dataDscr>\n<fileDscr ID="F1"/>'
    path = _write(tmp_path, body, before=before)
    for resolve in RESOLVES:
        _same(path, resolve=resolve, chunk_size=200)


# -- text at the end of a read (libxml2 reads 32 KB at a time) -----------------------------


def _at_read_end(count: int, encoding: str) -> bytes:
    """Return a codeBook with a carriage return that ends a read of the file.

    An empty ``var`` past line 65,535 comes before it, and ``count`` bytes of text.
    """
    prefix = _HEAD + "\n" * 70_000 + "<dataDscr>"
    if encoding == "iso-8859-1":
        prefix = '<?xml version="1.0" encoding="ISO-8859-1"?>' + prefix
    bom = {"utf-16-be": b"\xfe\xff", "utf-16-le": b"\xff\xfe"}.get(encoding, b"")
    width = 2 if encoding.startswith("utf-16") else 1
    element = '<x/><var ID="e"/>'
    start = len(bom) + width * len(prefix + element)
    pad = (10 * 32_768 - width - start) // width - count
    text = prefix + "y" * pad + element + "x" * count + "\r\nz</dataDscr></codeBook>"
    return bom + text.encode(encoding)


@pytest.mark.parametrize("encoding", ["utf-8", "iso-8859-1", "utf-16-be", "utf-16-le"])
@pytest.mark.parametrize("count", [299, 300])
def test_text_cut_by_a_read_gives_the_line_lxml_gives(
    tmp_path: Path, encoding: str, count: int
) -> None:
    """Text that a read cuts gives an empty element the line lxml gives it.

    libxml2 hands text over at a read's end once it has 300 bytes of it, and holds
    back a last byte 0x0D: a UTF-16LE carriage return ends in 0x00, so it is read.
    """
    path = tmp_path / "codebook.xml"
    path.write_bytes(_at_read_end(count, encoding))
    found = _same(path)
    lines = {node.properties.get("ddi_id"): node.provenance.line for node in found[0][0].nodes}
    waits = count == 299 and encoding != "utf-16-le"
    assert lines["e"] == (65_535 if waits else 70_001)


def test_a_carriage_return_that_ends_a_utf16le_read_is_a_line_end_of_its_own(
    tmp_path: Path,
) -> None:
    head = _HEAD + '<dataDscr><var ID="v"><labl>'
    fill = (32_768 - 2) // 2 - 1 - len(head)
    path = tmp_path / "codebook.xml"
    text = head + "a" * fill + "\r\nb</labl></var></dataDscr></codeBook>"
    path.write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))
    found = _same(path)
    labels = [node.properties.get("label") for node in found[0][0].nodes]
    assert any(label is not None and label.value.endswith("\n\nb") for label in labels)


@pytest.mark.parametrize(
    ("unit", "line"), [("é\n", 3_333_388), ("ab\n", 3_342_310)], ids=["complex", "ascii"]
)
def test_a_text_too_long_stops_at_the_line_lxml_names(tmp_path: Path, unit: str, line: int) -> None:
    """A text too long stops at lxml's line.

    libxml2's fast path hands ASCII over to the read's end; its complex one, 300 bytes
    at a time.
    """
    body = '<dataDscr ID="d">' + unit * (10_200_000 // len(unit.encode())) + "</dataDscr>"
    error = _same(_write(tmp_path, body))
    assert isinstance(error, XMLLimitError)
    assert f"line {line}: Resource limit exceeded: Text node too long, try" in str(error)


def test_a_language_tag_over_255_characters_is_no_language_alike(tmp_path: Path) -> None:
    """A valid 1 MB tag in force for 2,000 labels: each text would hold a copy, 2 GB in all."""
    tag = "en-" + "-".join(["abcdefgh"] * 111_111)
    labelled = "".join(
        f'<var ID="v{at}" name="V{at}"><labl>Label {at}</labl></var>' for at in range(2_000)
    )
    path = _write(tmp_path, f'<dataDscr xml:lang="{tag}">{labelled}</dataDscr>')
    _read_in_a_capped_child(path, "codebook")
    assert_same(path, flavor="codebook")


# -- the defaults of the DTD ---------------------------------------------------------------


def _defaulted(tmp_path: Path, declared: str, tag: str, count: int, *, comment: int = 0) -> Path:
    """Write a codeBook whose DTD declares ``declared`` on var, then ``tag`` ``count`` times."""
    head = f"<!DOCTYPE codeBook [<!ATTLIST var {declared}>]>"
    if comment:
        head += f"<!--{'c' * comment}-->"
    return _write(tmp_path, f"<dataDscr>{tag * count}</dataDscr>", head=head)


@pytest.mark.parametrize(
    ("declared", "tag", "count"),
    [
        (f'big CDATA "{"x" * 100}"', "<var/>", 8_131),
        (f'r:big CDATA "{"x" * 100}"', "<var/>", 8_065),
        (f'xmlns:q CDATA "urn:{"x" * 96}"', "<var xmlns:q='urn:a'/>", 7_937),
        (f'big CDATA "{"&#65;" * 200}"', "<var/>", 4_485),
    ],
    ids=["a default", "a prefixed name", "a namespace the tag declares too", "a reference"],
)
def test_each_dtd_default_counts_toward_the_amplification_limit_as_lxml_counts_it(
    tmp_path: Path, declared: str, tag: str, count: int
) -> None:
    """Past 1 MB, an error: each costs its name without the colon, its value, and 20 bytes."""
    below = _same(_defaulted(tmp_path, declared, tag, count - 1))
    at = _same(_defaulted(tmp_path, declared, tag, count))
    assert not isinstance(below, Exception), below
    assert isinstance(at, XMLLimitError) and "amplification" in str(at), at


def test_each_entity_reference_in_a_dtd_default_counts_toward_the_amplification_limit(
    tmp_path: Path,
) -> None:
    """libxml2 counts 20 bytes for each as it reads the default in the DTD: past 1 MB, an error."""

    def defaulted(count: int) -> Path:
        head = f'<!DOCTYPE codeBook [<!ENTITY e "x"><!ATTLIST var a CDATA "{"&e;" * count}">]>'
        return _write(tmp_path, '<dataDscr><var a="1"/></dataDscr>', head=head)

    below = _same(defaulted(50_000))
    at = _same(defaulted(50_001))
    assert not isinstance(below, Exception), below
    assert isinstance(at, XMLLimitError) and "amplification" in str(at), at


@pytest.mark.parametrize("where", ["default", "tag"])
def test_each_entity_reference_in_an_attribute_counts_against_the_bytes_read_up_to_it(
    tmp_path: Path, where: str
) -> None:
    """libxml2 bounds the expansion by the bytes read up to each reference, not up to the value."""
    padded = "&e;    " * 50_001
    if where == "default":
        head = f'<!DOCTYPE codeBook [<!ENTITY e "x"><!ATTLIST var a CDATA "{padded}">]>'
        path = _write(tmp_path, '<dataDscr><var a="1"/></dataDscr>', head=head)
    else:
        head = '<!DOCTYPE codeBook [<!ENTITY e "x">]>'
        path = _write(tmp_path, f'<dataDscr><var a="{padded}"/></dataDscr>', head=head)

    read = _same(path)

    assert not isinstance(read, Exception), read


def test_a_default_the_tag_gives_a_value_of_its_own_costs_nothing_alike(tmp_path: Path) -> None:
    path = _defaulted(tmp_path, f'big CDATA "{"x" * 100}"', "<var big='y'/>", 8_131)
    assert not isinstance(_same(path), Exception)


@pytest.mark.parametrize(("tag", "stop"), [("<var/>", 4), ("<var></var>", 4), ("<var a='1'/>", 10)])
def test_a_dtd_default_is_counted_where_libxml2_stops_at_the_tag_s_end(
    tmp_path: Path, tag: str, stop: int
) -> None:
    """The defaults may come to 5 times the bytes read up to the tag's last ``/`` or ``>``."""
    # Each element costs 125 bytes and takes 24: so 25 more each than it takes.
    unit = tag + " " * (24 - len(tag))
    before = len(
        _defaulted(tmp_path, f'big CDATA "{"x" * 102}"', "", 0, comment=10_000).read_text()
    )
    before -= len("</dataDscr></codeBook>\n")
    count = before - 23 + stop
    below = _same(_defaulted(tmp_path, f'big CDATA "{"x" * 102}"', unit, count - 1, comment=10_000))
    at = _same(_defaulted(tmp_path, f'big CDATA "{"x" * 102}"', unit, count, comment=10_000))
    assert not isinstance(below, Exception), below
    assert isinstance(at, XMLLimitError) and "amplification" in str(at), at


# -- limits libxml2 raises late --------------------------------------------------------------

_BIG = "x" * 11_000_000


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (
            '<dataDscr><var ID="v"><labl b="' + _BIG + '"/>' + "t" * 40_000 + "</var></dataDscr>",
            "has an attribute b of 11,000,000 bytes",
        ),
        (
            '<dataDscr><var ID="v"><labl xmlns:p="' + _BIG + '"/></var></dataDscr>',
            "has an attribute xmlns:p of 11,000,000 bytes",
        ),
        (
            '<dataDscr><var ID="v"><labl b="' + _BIG + '&amp;"/></var></dataDscr>',
            "Resource limit exceeded: AttValue length too long",
        ),
        (
            '<dataDscr><var ID="v"><labl>x</labl' + " " * 10_010_000 + "></var></dataDscr>",
            "Resource limit exceeded: Buffer size limit exceeded, try XML_PARSE_HUGE",
        ),
        (
            '<dataDscr><var ID="v"><labl ' + "n" * 50_001 + '="1"/></var></dataDscr>',
            "Name too long: NCName",
        ),
        (
            '<dataDscr><var ID="v"><labl><![CDATA[' + "x\n" * 5_100_000 + "]]></labl></var>"
            "</dataDscr>",
            "line 5000000: CData section too big found",
        ),
    ],
    ids=[
        "an attribute kept as it is",
        "a namespace declaration",
        "an attribute libxml2 copies",
        "an end tag",
        "an attribute name",
        "a CDATA section",
    ],
)
def test_a_limit_is_raised_as_lxml_raises_it(tmp_path: Path, body: str, message: str) -> None:
    error = _same(_write(tmp_path, body, before=70_000 if "11,000,000" in message else 1))
    assert isinstance(error, XMLLimitError) and message in str(error)


_M = 10_000_000


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("b", ("&amp;" + "v" * 996) * 10_000, "AttValue length too long"),
        ("b", "v" * (_M - 10) + "&e;", "has an attribute b of 10,000,040 bytes"),
        ("b", "v" * (_M - 3) + "&#10;", "AttValue length too long"),
        ("t", "  " + "v" * (_M - 3) + "  ", "Buffer size limit exceeded"),
        ("t", "  " + "v" * _M + "  ", "AttValue length too long"),
        ("t", "  " + "v" * (_M + 1) + " ", "has an attribute t of 10,000,001 bytes"),
        ("t", "v" * (_M + 1) + "  " + "w" * (_M + 2), "has an attribute t of 10,000,002 bytes"),
    ],
    ids=[
        "an ampersand copied as a reference",
        "an entity reference copied as written",
        "a character reference without 4 bytes to spare",
        "a normalized copy under the limit",
        "a normalized copy that holds a trailing space",
        "a normalized value read as it is",
        "a copy never started, read from what follows",
    ],
)
def test_the_copy_of_an_attribute_value_is_limited_as_lxml_limits_it(
    tmp_path: Path, name: str, value: str, message: str
) -> None:
    """libxml2 limits its copy of a value, which keeps references, not the value lxml gives.

    It copies a value to replace a reference or normalize white space; it reads one it
    need not copy as it is, and lxml refuses that value at over 10 MB. When it refuses the
    first part of a copy, it logs the limit and reads the value in its input: the part
    after the one it refused.
    """
    head = f'<!DOCTYPE codeBook [<!ENTITY e "{"z" * 50}"><!ATTLIST labl t NMTOKENS #IMPLIED>]>'
    body = f'<dataDscr><var ID="v"><labl {name}="{value}">x</labl></var><var ID="w"/></dataDscr>'
    error = _same(_write(tmp_path, body, head=head))
    assert isinstance(error, XMLLimitError) and message in str(error)


# -- malformed files ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "data",
    [
        b"\xef\xbb\xbf\xef\xbb\xbf\n",
        b"\xfe\xff\xfe\xff\x00\n",
        b"\xff\xfe\xff\xfe\n\x00",
    ],
    ids=["utf-8", "utf-16-be", "utf-16-le"],
)
@pytest.mark.parametrize("root", [False, True], ids=["alone", "with a root"])
@pytest.mark.parametrize("flavor", ["codebook", "lifecycle", "lifecycle4", "cdi", "cdi11"])
def test_a_second_byte_order_mark_is_a_value_error_not_a_panic(
    tmp_path: Path, data: bytes, root: bool, flavor: str
) -> None:
    """quick-xml drops a U+FEFF after the byte order mark; the engine must not panic."""
    if root:
        encoding = {0xEF: "utf-8", 0xFE: "utf-16-be", 0xFF: "utf-16-le"}[data[0]]
        data += "<a/>".encode(encoding)
    path = tmp_path / "f.xml"
    path.write_bytes(data)
    try:
        error = read_engine(path, "rust", flavor=flavor)
    except BaseException as panic:  # a PanicException is a BaseException
        pytest.fail(f"the engine raised {type(panic).__name__}: {panic}")
    assert type(error) is ValueError
    assert "1:1: Start tag expected, '<' not found" in str(error)
