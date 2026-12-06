"""The rust engine reads DDI-CDI as the lxml engine does.

``ddigraph.ir.parse(path, engine="rust")`` must give, for a file the lxml
engine reads, the same chunks, field by field and in the same order, and the
same report, at every chunk size and resolve mode; and every error the lxml
engine raises on a well-formed file, with the same type and message (a
safety limit is an ``XMLLimitError`` either way). It reads well-formed XML
only: where lxml recovers from a syntax error, it raises ``ValueError``. It
also raises ``ValueError`` for an 8-bit encoding it does not decode.

The tests need ``ddigraph-core`` (``pip install ./rust``) and skip without it.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from lxml import etree

from ddigraph import ir
from ddigraph.conform import canonical
from ddigraph.ir import Engine
from ddigraph.ir.model import GraphChunk, ParseReport, Text
from ddigraph.testing import cdi_wrappers
from ddigraph.utils.parsing import XMLLimitError, secure_parser

pytest.importorskip(
    "ddigraph_core", reason="the rust engine needs ddigraph-core: pip install ./rust"
)

FIXTURES = Path(__file__).parent / "fixtures"
CDI_FIXTURES = [
    *sorted(FIXTURES.glob("*cdi*.xml")),
    *sorted((FIXTURES / "experimental" / "cdi11").glob("*.xml")),
]
NAMESPACE = "http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/"
RESOLVES = ["exact", "latest-declared", "fail"]
CHUNK_SIZES = [1, 200]

#: The loaded Hypothesis profile, or ``ci`` when none is.
PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))

#: Longer than libxml2's 10 MB text-node limit.
_HUGE = 11 * 1024 * 1024

#: Over half of it: two of them pass it.
_HALF = "x" * (6 * 1024 * 1024)

#: An entity that expands 10 times another of 150,000 bytes, and 2 MB of text,
#: past which the expansion is less than 5 times what the file holds before it.
_NESTED_BOMB = f'<!DOCTYPE Wrapper [<!ENTITY n "{"x" * 150_000}"><!ENTITY e "{"&n;" * 10}">]>'
_LATE = "y" * 2_000_000

type _Result = tuple[list[GraphChunk], ParseReport] | Exception


def _flavor(path: Path) -> str:
    return "cdi11" if path.parent.name == "cdi11" else "cdi"


def read_engine(path: Path, engine: Engine, **options: Any) -> _Result:
    """Return what ``ir.parse`` gives with ``engine``: the chunks and the report, or the error."""
    report = ParseReport()
    options.setdefault("flavor", _flavor(path))
    try:
        chunks = list(ir.parse(path, dataset_id="study", report=report, engine=engine, **options))
    except Exception as error:
        return error
    return chunks, report


def assert_same(path: Path, **options: Any) -> _Result:
    """Assert both engines give the same for ``path``; return it."""
    expected = read_engine(path, "lxml", **options)
    found = read_engine(path, "rust", **options)
    if isinstance(expected, Exception):
        assert isinstance(found, Exception), f"lxml raised {expected!r}, rust did not"
        assert (type(found), str(found)) == (type(expected), str(expected))
        return found
    assert not isinstance(found, Exception), f"rust raised {found!r}"
    assert found[0] == expected[0]
    assert canonical(found[0]) == canonical(expected[0])
    assert found[1] == expected[1]
    return found


def _write(tmp_path: Path, *objects: str, root: str = "Wrapper", head: str = "") -> Path:
    """Write a CDI document; the object at index ``i`` starts on line ``i + 2``."""
    lines = [f'{head}<{root} xmlns="{NAMESPACE}">', *objects, f"</{root}>"]
    path = tmp_path / "study.xml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _ddi(agency: str, id_: str, version: str) -> str:
    return (
        f"<dataIdentifier>{id_}</dataIdentifier>"
        f"<registrationAuthorityIdentifier>{agency}</registrationAuthorityIdentifier>"
        f"<versionIdentifier>{version}</versionIdentifier>"
    )


def _scoped(tag: str, local_id: str, body: str = "") -> str:
    return f"<{tag}><Identifier><StringValue>{local_id}</StringValue></Identifier>{body}</{tag}>"


# -- the fixtures and generated documents ----------------------------------------------


@pytest.mark.parametrize("path", CDI_FIXTURES, ids=lambda path: path.name)
@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_every_fixture_reads_as_the_lxml_engine_reads_it(
    path: Path, resolve: str, chunk_size: int
) -> None:
    assert_same(path, resolve=resolve, chunk_size=chunk_size)


@settings(PROFILE, deadline=None)
@given(document=cdi_wrappers())
def test_generated_documents_read_as_the_lxml_engine_reads_them(
    tmp_path_factory: pytest.TempPathFactory, document: str
) -> None:
    path = tmp_path_factory.mktemp("generated") / "study.xml"
    path.write_text(document, encoding="utf-8")
    for resolve in RESOLVES:
        for chunk_size in CHUNK_SIZES:
            assert_same(path, resolve=resolve, chunk_size=chunk_size)


# -- what the frontend reads -------------------------------------------------------------

_DOCUMENTS = {
    "conflicts and the dataset identity": [
        _scoped("Concept", "k", "<ObjectName>first</ObjectName>"),
        "<Category><identifier><nonDdiIdentifier><type>t</type><value>k</value>"
        "</nonDdiIdentifier></identifier></Category>",
        _scoped("Concept", ":dataset"),
        _scoped(
            "Concept",
            "k",
            "<Concept_uses_Concept><Identifier>x</Identifier></Concept_uses_Concept>",
        ),
    ],
    "errors in dropped objects": [
        _scoped("Concept", "k"),
        _scoped(
            "Concept",
            "k",
            "<Concept_isNot_Anything><Identifier>x</Identifier></Concept_isNot_Anything>",
        ),
        _scoped(
            "Concept",
            "k",
            "<Concept_uses_Concept><Identifier>:dataset</Identifier></Concept_uses_Concept>",
        ),
    ],
    "identity in both dialects": [
        f"<Category><identifier><ddiIdentifier>{_ddi('a', 'c', '1')}</ddiIdentifier>"
        "</identifier><identifier><uri>ignored</uri></identifier></Category>",
        "<Category><identifier><uri> u-1 </uri></identifier></Category>",
        "<Category><Identifier> plain </Identifier></Category>",
        "<Category><Identifier><StringValue/><StringValue>second</StringValue></Identifier>"
        "</Category>",
        "<Concept><ObjectName>no identifier</ObjectName></Concept>",
        "<Concept><identifier/></Concept>",
    ],
    "properties in both dialects": [
        "<Concept><identifier><nonDdiIdentifier><value>c1</value></nonDdiIdentifier></identifier>"
        "<name><name/><name> Name </name></name><ObjectName>not this</ObjectName>"
        "<displayLabel><languageSpecificString><content>Shown</content><language>en_CA</language>"
        "</languageSpecificString><languageSpecificString><content>Montré</content>"
        "</languageSpecificString></displayLabel>"
        "<description><languageSpecificString><content> </content></languageSpecificString>"
        "</description><Description xml:lang='fr'>Décrit</Description></Concept>",
        _scoped(
            "Category",
            "c2",
            "<ObjectName> Old </ObjectName><LabelForDisplay xml:lang=' de '>Alt</LabelForDisplay>"
            "<Description xml:lang='not a tag'>Old one</Description>",
        ),
        _scoped("Code", "c3", "<Notation>7</Notation><value>8</value>"),
        _scoped("ClassificationItem", "c4", "<value> 9 </value>"),
        _scoped("Notation", "c5", "<content><content> 10 </content></content>"),
        _scoped("Individual", "c6"),
        _scoped("ConceptualValue", "c7"),
        _scoped("DescriptorValueDomain", "c8"),
    ],
    "text the way lxml holds it": [
        _scoped("Concept", "t1", "<ObjectName>a<!-- c -->b</ObjectName>"),
        _scoped("Concept", "t2", "<ObjectName><?pi x?>after</ObjectName>"),
        _scoped("Concept", "t3", "<ObjectName><![CDATA[x < y]]> &amp; &#233;&#x41;</ObjectName>"),
        _scoped("Concept", "t4", "<ObjectName>\u00a0 spaced \u3000</ObjectName>"),
        _scoped("Concept", "t5", "<ObjectName><b>child</b>tail</ObjectName>"),
        _scoped("Concept", "t6", "<ObjectName>\r\nline\rends\r\n</ObjectName>"),
        "<Concept\n  ><Identifier\n><StringValue>t7</StringValue></Identifier\n></Concept>",
    ],
    "languages in force": [
        "<Wrapper xml:lang='fr'>"
        + _scoped("Concept", "l1", "<LabelForDisplay>Étiquette</LabelForDisplay>")
        + _scoped("Concept", "l2", "<LabelForDisplay xml:lang=''>Aucune</LabelForDisplay>")
        + "</Wrapper>",
        _scoped("Concept", "l3", "<LabelForDisplay xml:lang='en'>English</LabelForDisplay>"),
    ],
    "associations, positions and stubs": [
        f"<CategorySet><identifier><ddiIdentifier>{_ddi('a', 'set', '1')}</ddiIdentifier>"
        "</identifier>"
        + "".join(
            f"<CategorySet_has_Category><ddiReference>{_ddi('a', name, version)}</ddiReference>"
            f"<validType>{valid}</validType></CategorySet_has_Category>"
            for name, version, valid in [
                ("cat", "1", "Category"),
                ("cat", "2", "Wrapper"),
                ("other", "1", ""),
                ("cat", "1", "Category"),
            ]
        )
        + "<CategorySet_has_Category/><notAnAssociation/></CategorySet>",
        f"<Category><identifier><ddiIdentifier>{_ddi('a', 'cat', '1.10')}</ddiIdentifier>"
        "</identifier></Category>",
        f"<Category><identifier><ddiIdentifier>{_ddi('a', 'cat', '1.9')}</ddiIdentifier>"
        "</identifier></Category>",
        f"<Category><identifier><ddiIdentifier>{_ddi('b', 'cat', '5')}</ddiIdentifier>"
        "</identifier></Category>",
        _scoped(
            "Code",
            "code",
            "<Code_denotes_Category><Identifier>c-1</Identifier></Code_denotes_Category>"
            "<Code_denotes_Category><Identifier>c-1</Identifier></Code_denotes_Category>"
            "<Code_denotes_Category><Identifier>later</Identifier></Code_denotes_Category>"
            # A DDI URN's stub comes after every scoped one, whatever its agency.
            f"<Code_denotes_Category><ddiReference>{_ddi('0', 'zero', '1')}</ddiReference>"
            "</Code_denotes_Category>",
        ),
        _scoped("Category", "later"),
    ],
    "versions in version order": [
        f"<CategorySet><identifier><ddiIdentifier>{_ddi('a', 'set', '1')}</ddiIdentifier>"
        "</identifier>"
        + "".join(
            f"<CategorySet_has_Category><ddiReference>{_ddi('a', name, version)}</ddiReference>"
            "</CategorySet_has_Category>"
            # Stubs sort by version value: 9 before 10.
            for name, version in [("same", "0"), ("gone", "10"), ("gone", "9")]
        )
        + "</CategorySet>",
        # Two versions alike in value: the latest declared is the higher string, 1.00.
        f"<Category><identifier><ddiIdentifier>{_ddi('a', 'same', '1.00')}</ddiIdentifier>"
        "</identifier></Category>",
        f"<Category><identifier><ddiIdentifier>{_ddi('a', 'same', '1.0')}</ddiIdentifier>"
        "</identifier></Category>",
    ],
    "nested containers": [
        "<DDICDIModels><Wrapper>" + _scoped("Concept", "n1") + "</Wrapper></DDICDIModels>",
        _scoped("Concept", "n2", "<Wrapper>" + _scoped("Concept", "inner") + "</Wrapper>"),
    ],
}


#: Objects laid out as files lay them out, for lines past libxml2's 65,535.
_LAYOUTS = [
    # Indented, with an association.
    "<Concept>\n  <Identifier>{id}</Identifier>\n  <Concept_uses_Concept>\n"
    "    <Identifier>x{id}</Identifier>\n  </Concept_uses_Concept>\n</Concept>",
    # On one line.
    "<Concept><Identifier>{id}</Identifier><Concept_uses_Concept><Identifier>x{id}</Identifier>"
    "</Concept_uses_Concept></Concept>",
    # A blank line, a comment or an instruction before the first child.
    "<Concept>\n\n<Identifier>{id}</Identifier></Concept>",
    "<Concept><!-- c -->\n<Identifier>{id}</Identifier></Concept>",
    "<Concept><?pi x?><Identifier>\n{id}</Identifier></Concept>",
    # A start tag over lines, text over lines, and an empty association.
    "<Concept\n\n><Identifier>{id}\n\n</Identifier>\n<Concept_uses_Concept/></Concept>",
    "<Concept><ObjectName>a\nb<![CDATA[\nc]]></ObjectName><Identifier>{id}</Identifier></Concept>",
    # The same key again: a conflict, whose lines the report carries.
    "<Concept>\n<Identifier>c0</Identifier></Concept>",
]


@pytest.mark.parametrize("before", [65_500, 70_000])
def test_lines_past_65535_are_read_as_lxml_reads_them(tmp_path: Path, before: int) -> None:
    """libxml2 keeps a line in 16 bits; past them lxml looks for it in the nodes around."""
    objects = [layout.format(id=f"c{at}") for at, layout in enumerate(_LAYOUTS * 20)]
    path = _write(tmp_path, "\n" * before, *objects)
    assert len(path.read_text(encoding="utf-8").splitlines()) > 65_535
    for resolve in RESOLVES:
        assert_same(path, resolve=resolve, chunk_size=1)
    assert_same(path)


@pytest.mark.parametrize(
    "object_",
    [
        _scoped("Concept", "c", "\n<Concept_rhymesWith_Category\n/>"),
        "<Category>\n<identifier>\n<ddiIdentifier>\n<dataIdentifier>c</dataIdentifier>"
        "</ddiIdentifier></identifier></Category>",
        "<Gadget>\n<Identifier>g</Identifier></Gadget>",
    ],
    ids=["an unknown association", "a partial identifier", "an unknown class"],
)
def test_an_error_past_line_65535_names_the_line_lxml_names(tmp_path: Path, object_: str) -> None:
    error = assert_same(_write(tmp_path, "\n" * 70_000, object_))
    assert isinstance(error, ValueError) and ":70" in str(error)


@pytest.mark.parametrize("objects", _DOCUMENTS.values(), ids=list(_DOCUMENTS))
@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("chunk_size", CHUNK_SIZES)
def test_what_the_frontend_reads_is_read_alike(
    tmp_path: Path, objects: list[str], resolve: str, chunk_size: int
) -> None:
    assert_same(_write(tmp_path, *objects), resolve=resolve, chunk_size=chunk_size)


_LABEL = _scoped("Concept", "c", "<LabelForDisplay>Étiquette</LabelForDisplay>")


@pytest.mark.parametrize(
    ("head", "objects"),
    [
        ('<!ATTLIST LabelForDisplay xml:lang CDATA "fr">', [_LABEL]),
        ('<!ATTLIST Wrapper xml:lang CDATA "fr">', [_LABEL]),
        ('<!ATTLIST LabelForDisplay xml:lang CDATA #FIXED "fr">', [_LABEL]),
        (
            '<!ENTITY % ext SYSTEM "absent.dtd"> %ext;'
            "<!ATTLIST LabelForDisplay xml:lang CDATA #IMPLIED>"
            '<!ATTLIST LabelForDisplay xml:lang CDATA "de"><!ATTLIST Concept xml:lang CDATA "fr">',
            [_LABEL],
        ),
        (
            '<!ATTLIST Concept xmlns:p CDATA "urn:p">',
            [_scoped("Concept", "c", "<p:ObjectName>Nom</p:ObjectName>")],
        ),
        (
            f'<!ATTLIST p:Concept xmlns:p CDATA "{NAMESPACE}">',
            ["<p:Concept><p:Identifier>c</p:Identifier></p:Concept>"],
        ),
    ],
    ids=[
        "a default language",
        "a default language on the container",
        "a fixed language",
        "the first declaration",
        "a default namespace prefix",
        "a default namespace prefix on the object",
    ],
)
def test_the_dtd_attribute_defaults_are_read_alike(
    tmp_path: Path, head: str, objects: list[str]
) -> None:
    assert_same(_write(tmp_path, *objects, head=f"<!DOCTYPE Wrapper [{head}]>"))


def test_a_root_that_is_an_object_is_read_alike(tmp_path: Path) -> None:
    path = tmp_path / "study.xml"
    path.write_text(
        f'<Category xmlns="{NAMESPACE}"><Identifier>root</Identifier>'
        "<Category><Identifier>inner</Identifier></Category></Category>",
        encoding="utf-8",
    )
    assert_same(path)


def test_the_experimental_classes_of_cdi11_are_read_alike(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        _scoped(
            "LogicalRecordRepository",
            "r",
            "<LogicalRecordRepository_has_LogicalRecord>"
            "<Identifier>lr</Identifier></LogicalRecordRepository_has_LogicalRecord>",
        ),
        _scoped("DataStore", "gone"),
        _scoped("Segment", "s"),
    )
    assert_same(path, flavor="cdi11")
    assert_same(path, flavor="cdi")


@pytest.mark.parametrize("name", [None, "", "Labour Force Survey"])
def test_the_dataset_node_is_written_alike(tmp_path: Path, name: str | None) -> None:
    assert_same(_write(tmp_path, _scoped("Concept", "c")), dataset_name=name)


def test_memory_limit_is_accepted_and_not_applied(tmp_path: Path) -> None:
    path = _write(tmp_path, *(_scoped("Concept", f"c{at}") for at in range(50)))
    assert read_engine(path, "rust", memory_limit=1) == read_engine(path, "lxml")


@pytest.mark.parametrize(
    "encoding", ["utf-8-sig", "utf-16", "utf-16-be", "iso-8859-1", "windows-1252"]
)
def test_an_encoded_file_is_read_alike(tmp_path: Path, encoding: str) -> None:
    label = {"utf-8-sig": "UTF-8", "utf-16-be": "UTF-16"}.get(encoding, encoding)
    document = (
        f'<?xml version="1.0" encoding="{label}"?>\n<Wrapper xmlns="{NAMESPACE}">'
        + _scoped(
            "Concept",
            "é",
            "<ObjectName>Économie €</ObjectName>"
            if encoding != "iso-8859-1"
            else "<ObjectName>Économie</ObjectName>",
        )
        + "</Wrapper>"
    )
    path = tmp_path / "study.xml"
    data = document.encode(encoding)
    if encoding == "utf-16-be":
        data = b"\xfe\xff" + data
    path.write_bytes(data)
    assert_same(path)


#: Every name of an 8-bit encoding the rust engine decodes (in any case).
_ENCODINGS = [
    *("ISO-8859-1", "ISO_8859-1", "iso8859-1", "latin1", "L1", "US-ASCII", "ascii"),
    *(
        f"{prefix}{part}"
        for part in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16)
        for prefix in ("ISO-8859-", "ISO_8859-", "iso8859-")
    ),
    *(
        f"{prefix}{page}"
        for page in (874, 1250, 1251, 1252, 1253, 1254, 1256, 1257)
        for prefix in ("windows-", "CP")
    ),
    *("KOI8-R", "IBM866", "cp866"),
    # The other names iconv gives them.
    *("ANSI_X3.4-1968", "ANSI_X3.4-1986", "ISO646-US", "ISO-IR-6", "IBM367", "CP367", "us"),
    *("csASCII", "ISO-Latin-1", "ISO-IR-100", "IBM819", "CP819", "csISOLatin1", "latin2"),
    *("L2", "ISO-IR-101", "csISOLatin2", "latin3", "L3", "ISO-IR-109", "csISOLatin3"),
    *("latin4", "L4", "ISO-IR-110", "csISOLatin4", "cyrillic", "ISO-IR-144"),
    *("csISOLatinCyrillic", "arabic", "ECMA-114", "ASMO-708", "ISO-IR-127", "csISOLatinArabic"),
    *("greek", "greek8", "ECMA-118", "ELOT_928", "ISO-IR-126", "csISOLatinGreek", "hebrew"),
    *("ISO-IR-138", "csISOLatinHebrew", "latin5", "L5", "ISO-IR-148", "csISOLatin5", "latin6"),
    *("L6", "ISO-IR-157", "csISOLatin6", "latin7", "L7", "ISO-IR-179", "latin8", "L8"),
    *("ISO-IR-199", "ISO-celtic", "latin-9", "ISO-IR-203", "latin10", "L10", "ISO-IR-226"),
    *("MS-EE", "MS-CYRL", "MS-ANSI", "MS-GREEK", "MS-TURK", "MS-ARAB", "WINBALTRIM"),
    *("csKOI8R", "csIBM866"),
]


def _encoded(label: str, text: bytes) -> bytes:
    """Return a CDI document in the encoding ``label`` names, with ``text`` as an object's name."""
    before, after = _scoped("Concept", "c", "<ObjectName>|</ObjectName>").split("|")
    head = f'<?xml version="1.0" encoding="{label}"?>\n<Wrapper xmlns="{NAMESPACE}">{before}'
    return head.encode() + text + f"{after}</Wrapper>".encode()


@pytest.mark.parametrize("label", _ENCODINGS)
def test_each_byte_of_an_8_bit_encoding_reads_alike(tmp_path: Path, label: str) -> None:
    def lxml_reads(byte: int) -> bool:
        try:
            etree.fromstring(_encoded(label, bytes([byte])), secure_parser(recover=False))
        except etree.XMLSyntaxError:
            return False
        return True

    high = range(0x80, 0x100)
    defined = [byte for byte in high if lxml_reads(byte)]
    # The bytes lxml decodes, between letters so that no white space is stripped.
    path = tmp_path / "study.xml"
    path.write_bytes(_encoded(label, b"a" + b"a".join(bytes([byte]) for byte in defined) + b"a"))
    assert_same(path)
    for byte in set(high) - set(defined):
        path.write_bytes(_encoded(label, bytes([byte])))
        error = read_engine(path, "rust")
        assert isinstance(error, ValueError) and "Invalid bytes" in str(error), (byte, error)


@pytest.mark.parametrize(
    "label",
    [
        # iconv decodes these otherwise than their WHATWG namesakes.
        "windows-1255",
        "windows-1258",
        "TIS-620",
        "KOI8-U",
        "macintosh",
        "Shift_JIS",
        "Big5",
        "GB2312",
        # These have no WHATWG decoder, or libxml2 does not know them.
        "EUC-JP",
        "UTF-7",
        "CP850",
        "LATIN-1",
        "latin9",
        "unicode-1-1-utf-8",
    ],
)
def test_another_encoding_is_refused(tmp_path: Path, label: str) -> None:
    path = tmp_path / "study.xml"
    path.write_bytes(_encoded(label, b"a"))
    error = read_engine(path, "rust")
    assert isinstance(error, ValueError) and f"Unsupported encoding: {label}" in str(error)


@pytest.mark.parametrize("encoding", ["utf-32", "utf-32-be", "utf-32-le"])
def test_a_utf_32_file_is_refused_as_another_encoding(tmp_path: Path, encoding: str) -> None:
    path = tmp_path / "study.xml"
    path.write_bytes(
        f'<Wrapper xmlns="{NAMESPACE}">{_scoped("Concept", "c")}</Wrapper>'.encode(encoding)
    )
    error = read_engine(path, "rust")
    assert isinstance(error, ValueError) and "Unsupported encoding: UTF-32" in str(error)


# -- errors ----------------------------------------------------------------------------------

_REFUSED = {
    "an unknown class": ["<Gadget><Identifier>g</Identifier></Gadget>"],
    "an unknown association": [
        _scoped(
            "Code",
            "c",
            "<Code_rhymesWith_Category><Identifier>x</Identifier></Code_rhymesWith_Category>",
        )
    ],
    "the dataset identity": [
        _scoped(
            "Code",
            "c",
            "<Code_denotes_Category><Identifier>:dataset</Identifier></Code_denotes_Category>",
        )
    ],
    "a partial identifier": [
        "<Category><identifier><ddiIdentifier><dataIdentifier>c</dataIdentifier>"
        "</ddiIdentifier></identifier></Category>"
    ],
    "a partial reference": [
        _scoped(
            "Code",
            "c",
            "<Code_denotes_Category><ddiReference><dataIdentifier>x"
            "</dataIdentifier></ddiReference></Code_denotes_Category>",
        )
    ],
    "a kept object's error before a later one": [
        _scoped(
            "Code",
            "c",
            "<Code_rhymesWith_Category><Identifier>x</Identifier></Code_rhymesWith_Category>",
        ),
        "<Gadget><Identifier>g</Identifier></Gadget>",
    ],
    "an unresolved reference before an unknown class": [
        _scoped(
            "Code", "c", "<Code_denotes_Category><Identifier>x</Identifier></Code_denotes_Category>"
        ),
        "<Gadget><Identifier>g</Identifier></Gadget>",
    ],
}


@pytest.mark.parametrize("objects", _REFUSED.values(), ids=list(_REFUSED))
@pytest.mark.parametrize("resolve", RESOLVES)
def test_what_the_lxml_engine_refuses_is_refused_alike(
    tmp_path: Path, objects: list[str], resolve: str
) -> None:
    error = assert_same(_write(tmp_path, *objects), resolve=resolve)
    assert isinstance(error, ValueError)


def test_a_cdi_file_read_as_codebook_is_read_alike() -> None:
    assert_same(CDI_FIXTURES[0], flavor="codebook")


@pytest.mark.parametrize("name", ["missing.xml", "."], ids=["missing", "a folder"])
def test_a_file_that_cannot_be_read_is_the_os_error_open_raises(tmp_path: Path, name: str) -> None:
    errors = [read_engine(tmp_path / name, engine, flavor="cdi") for engine in ("lxml", "rust")]
    expected, found = [
        (type(error), error.errno, error.strerror, error.filename, str(error))
        for error in errors
        if isinstance(error, OSError)
    ]
    assert found == expected


# -- the safety limits ---------------------------------------------------------------------


def _billion_laughs() -> str:
    entities = "".join(
        f'<!ENTITY lol{i} "{(f"&lol{i - 1};" if i > 1 else "&lol;") * 10}">' for i in range(1, 10)
    )
    return f'<!DOCTYPE Wrapper [<!ENTITY lol "lol">{entities}]>'


@pytest.mark.parametrize(
    ("objects", "head", "hint"),
    [
        (
            [_scoped("Concept", "c", f"<ObjectName>{'a' * _HUGE}</ObjectName>")],
            "",
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        ([_scoped("Concept", "c", "<a>" * 300 + "</a>" * 300)], "", "DDIGRAPH_XML_HUGE_TREE"),
        ([_scoped("Concept", "c", f"<{'n' * 50_001}/>")], "", "DDIGRAPH_XML_HUGE_TREE"),
        (
            [_scoped("Concept", "c", "<ObjectName>&lol9;</ObjectName>")],
            _billion_laughs(),
            "expand far beyond",
        ),
        (
            [_scoped("Concept", "c", "<ObjectName xml:lang='&lol9;'/>")],
            _billion_laughs(),
            "expand far beyond",
        ),
        ([_scoped("Concept", "c", f"<?pi {'a' * _HUGE}?>")], "", "DDIGRAPH_XML_HUGE_TREE"),
        (
            [_scoped("Concept", "c")],
            f"<!DOCTYPE Wrapper [<?pi {'a' * _HUGE}?>]>",
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        (
            [_scoped("Concept", "c")],
            f'<?xml version="1.0"?><?pi {"a" * _HUGE}?>',
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        (
            [_scoped("Concept", "c")],
            f"<!DOCTYPE Wrapper [<!ELEMENT Wrapper {'(' * 257}a{')' * 257}>]>",
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        (
            [_scoped("Concept", "c", f"<a>x</a{' ' * _HUGE}>")],
            "",
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        (
            [_scoped("Concept", "c")],
            f'<?xml version="1.0"{" " * _HUGE}?>',
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        (
            [_scoped("Concept", "c")],
            f"<!DOCTYPE Wrapper [{' ' * _HUGE}]>",
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        (
            [_scoped("Concept", "c")],
            f'<!DOCTYPE Wrapper [<!ENTITY a "{_HALF}"><!ENTITY b "{_HALF}">]>',
            "DDIGRAPH_XML_HUGE_TREE",
        ),
        (
            [
                _scoped(
                    "Concept",
                    "c",
                    f"<Description>{_LATE}</Description><ObjectName>&e;</ObjectName>",
                )
            ],
            _NESTED_BOMB,
            "expand far beyond",
        ),
        (
            [_scoped("Concept", "c", f"<ObjectName>{'&x;' * 60_000}</ObjectName>")],
            '<!DOCTYPE Wrapper [<!ENTITY x SYSTEM "x.txt">]>',
            "expand far beyond",
        ),
    ],
    ids=[
        "text",
        "depth",
        "name",
        "entity bomb",
        "entity bomb in an attribute",
        "processing instruction",
        "processing instruction in the DTD",
        "processing instruction before the root",
        "content model depth",
        "end tag",
        "xml declaration",
        "white space of the internal subset",
        "two entities of the internal subset",
        "nested entity bomb late in the file",
        "references to an external entity",
    ],
)
def test_a_safety_limit_is_an_xml_limit_error_alike(
    tmp_path: Path, objects: list[str], head: str, hint: str
) -> None:
    path = _write(tmp_path, *objects, head=head)
    engines: tuple[Engine, ...] = ("lxml", "rust")
    for engine in engines:
        error = read_engine(path, engine)
        assert isinstance(error, XMLLimitError), (engine, error)
        assert hint in str(error), (engine, error)


@pytest.mark.parametrize("count", [400, 600])
def test_a_limit_in_the_read_of_a_1000th_event_comes_before_an_error_after_it(
    tmp_path: Path, count: int
) -> None:
    """At every 1,000th start or end, lxml looks for a limit in the 32 KB libxml2 read."""
    deep = "<a>" * 300 + "</a>" * 300
    gadget = "<Gadget><Identifier>g</Identifier></Gadget>"
    path = _write(tmp_path, " " * 40_000 + "<x/>" * count + gadget + _scoped("Concept", "c", deep))
    error = assert_same(path)
    assert isinstance(error, XMLLimitError) == (count > 500)


#: Objects before a piece of markup, so that libxml2 has shrunk its buffer.
_FILLER = [_scoped("Concept", f"f{at}") for at in range(1_000)]


@pytest.mark.parametrize(
    ("piece", "passes"),
    # The first size lxml refuses, for each.
    [("<a>x</a{}>", 9_999_904), ("<a{}>x</a>", 9_999_900), ("<!--{}-->", 9_999_900)],
    ids=["end tag", "start tag", "comment"],
)
def test_a_piece_just_under_10_mb_passes_the_buffer_limit_where_lxml_finds(
    tmp_path: Path, piece: str, passes: int
) -> None:
    """libxml2 counts the bytes its buffer kept before the piece, so a piece under 10 MB passes."""
    for size, expected in [(passes - 1, None), (passes, XMLLimitError)]:
        fill = "c" if piece.startswith("<!--") else " "
        body = piece.format(fill * (size - len(piece) + 2))
        path = _write(tmp_path, *_FILLER, _scoped("Concept", "c", body))
        found = assert_same(path) if expected is None else read_engine(path, "rust")
        if expected is None:
            assert not isinstance(found, Exception), found
        else:
            assert isinstance(read_engine(path, "lxml"), XMLLimitError)
            assert isinstance(found, XMLLimitError), found


@pytest.mark.parametrize(
    ("encoding", "passes"), [("utf-8-sig", 9_999_845), ("iso-8859-1", 9_999_846)]
)
def test_the_buffer_of_a_file_in_another_encoding_is_counted_alike(
    tmp_path: Path, encoding: str, passes: int
) -> None:
    """libxml2 keeps a UTF-8 byte order mark in its buffer, and drops an 8-bit file's start.

    It drops what it read of an 8-bit file up to the encoding's name, to decode the rest.
    """
    head = "" if encoding == "utf-8-sig" else f'<?xml version="1.0" encoding="{encoding}"?>'
    path = tmp_path / "study.xml"
    for size, expected in [(passes - 1, None), (passes, XMLLimitError)]:
        document = (
            f"{head}<!DOCTYPE Wrapper [{' ' * size}]>"
            f'<Wrapper xmlns="{NAMESPACE}"><Concept><Identifier>c</Identifier></Concept></Wrapper>'
        )
        path.write_bytes(document.encode(encoding))
        if expected is None:
            assert not isinstance(assert_same(path), Exception)
        else:
            assert isinstance(read_engine(path, "lxml"), XMLLimitError)
            assert isinstance(read_engine(path, "rust"), XMLLimitError)


def test_huge_tree_lifts_the_size_limits_alike(tmp_path: Path) -> None:
    path = _write(tmp_path, _scoped("Concept", "c", f"<ObjectName>{'a' * _HUGE}</ObjectName>"))
    found = assert_same(path, huge_tree=True)
    assert not isinstance(found, Exception)
    deep = _write(tmp_path, _scoped("Concept", "c", "<a>" * 2100 + "</a>" * 2100))
    engines: tuple[Engine, ...] = ("lxml", "rust")
    for engine in engines:
        error = read_engine(deep, engine, huge_tree=True)
        assert isinstance(error, XMLLimitError) and "already on" in str(error), (engine, error)


def test_an_entity_with_markup_is_refused_alike(tmp_path: Path) -> None:
    head = '<!DOCTYPE Wrapper [<!ENTITY e "<Concept><Identifier>x</Identifier></Concept>">]>'
    error = assert_same(_write(tmp_path, "&e;", head=head))
    assert isinstance(error, ValueError) and "with XML markup in its text" in str(error)


def test_no_entity_or_dtd_is_fetched_alike(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET", encoding="utf-8")
    dtd = tmp_path / "external.dtd"
    dtd.write_text('<!ENTITY ext "FROM-THE-DTD">', encoding="utf-8")
    head = (
        f'<!DOCTYPE Wrapper SYSTEM "{dtd.as_uri()}" [<!ENTITY xxe SYSTEM "{secret.as_uri()}">'
        '<!ENTITY plain "text">]>'
    )
    body = "<Description>&xxe;&ext;&plain;after</Description><ObjectName>a&plain;b</ObjectName>"
    found = assert_same(_write(tmp_path, _scoped("Concept", "c", body), head=head))
    assert "SECRET" not in repr(found) and "FROM-THE-DTD" not in repr(found)


#: Read a file with the rust engine; a child process runs it, so that an engine that
#: allocates without end fails the test and not the run.
_READ_IN_A_CHILD = """
import sys
from ddigraph import ir
try:
    list(ir.parse(sys.argv[1], flavor=sys.argv[2], dataset_id="study", engine="rust"))
except ValueError:
    pass
"""


def _read_in_a_capped_child(path: Path, flavor: str = "cdi") -> None:
    """Read ``path`` with the rust engine in a child with 1 GB of memory and 2 minutes.

    Unix only, since the cap needs ``resource``. The ``else`` keeps mypy on Windows
    from checking the Unix-only calls.
    """
    if sys.platform == "win32":
        pytest.skip("caps the child's memory with resource, which Windows lacks")
    else:
        import resource

        def cap() -> None:
            resource.setrlimit(resource.RLIMIT_AS, (2**30, 2**30))

        done = subprocess.run(
            [sys.executable, "-c", _READ_IN_A_CHILD, str(path), flavor],
            capture_output=True,
            text=True,
            timeout=120,
            preexec_fn=cap,
            check=False,
        )
        assert done.returncode == 0, done.stderr[-500:]


def test_an_entity_bomb_in_an_attribute_default_no_element_takes_is_read_alike(
    tmp_path: Path,
) -> None:
    """libxml2 checks the default's entities once each and expands none: 10**10 bytes here."""
    entities = "".join(f'<!ENTITY e{at} "{f"&e{at - 1};" * 10}">' for at in range(1, 11))
    head = f'<!DOCTYPE Wrapper [<!ENTITY e0 "lol">{entities}<!ATTLIST x a CDATA "&e10;">]>'
    path = _write(tmp_path, _scoped("Concept", "c"), head=head)
    _read_in_a_capped_child(path)
    assert_same(path)


@pytest.mark.parametrize(
    ("element", "count"), [("StringValue", 1_000), ("Wrapper", 1)], ids=["copied", "once"]
)
def test_a_dtd_default_counts_as_an_entity_s_expansion_alike(
    tmp_path: Path, element: str, count: int
) -> None:
    """libxml2 counts each attribute it takes from the DTD: 5 MB from 11 KB is a bomb."""
    head = f'<!DOCTYPE Wrapper [<!ATTLIST {element} big CDATA "{"x" * 5_000}">]>'
    path = _write(tmp_path, *[_scoped("Concept", f"c{at}") for at in range(count)], head=head)
    error = assert_same(path)
    assert isinstance(error, XMLLimitError) == (count > 1), error


def test_a_1_mb_dtd_default_on_many_elements_is_refused_alike(tmp_path: Path) -> None:
    head = f'<!DOCTYPE Wrapper [<!ATTLIST x a CDATA "{"x" * 1_000_000}">]>'
    path = _write(tmp_path, _scoped("Concept", "c", "<x/>" * 4_000), head=head)
    _read_in_a_capped_child(path)
    error = assert_same(path)
    assert isinstance(error, XMLLimitError) and "amplification" in str(error)


def test_an_inherited_language_is_shared_not_copied(tmp_path: Path) -> None:
    """A 1 MB xml:lang over 2,000 elements holds 1 MB, as lxml holds it, not 2 GB."""
    path = tmp_path / "study.xml"
    path.write_text(
        f'<Wrapper xmlns="{NAMESPACE}" xml:lang="{"x" * 1_000_000}">'
        f"{_scoped('Concept', 'c', '<a/>' * 2_000)}</Wrapper>",
        encoding="utf-8",
    )
    _read_in_a_capped_child(path)
    assert_same(path)


def test_entities_nested_too_deep_cost_one_walk_however_often_an_attribute_names_them(
    tmp_path: Path,
) -> None:
    """Each of 1,000 references walks 400,000 others unless the first walk is remembered."""
    chain = "".join(f'<!ENTITY e{at} "{"&k;" * 20_000}&e{at + 1};">' for at in range(20))
    path = tmp_path / "study.xml"
    path.write_text(
        f'<!DOCTYPE Wrapper [<!ENTITY k "x">{chain}<!ENTITY e20 "y">]>'
        f"<Wrapper xmlns='{NAMESPACE}' b='{'&e0;' * 1_000}'>{_scoped('Concept', 'c')}</Wrapper>",
        encoding="utf-8",
    )
    start = time.perf_counter()
    error = read_engine(path, "rust")
    assert time.perf_counter() - start < 5
    assert isinstance(error, XMLLimitError) and "nesting depth" in str(error)
    assert_same(path)


# -- limits libxml2 raises late ---------------------------------------------------------------

_GADGET = "<Gadget><Identifier>g</Identifier></Gadget>"
_SPACES = " " * 10_010_000
_HALF_VALUE = "h" * 5_005_000
#: Entities nested 26 deep, past libxml2's 20.
_NESTED = "".join(f'<!ENTITY e{at} "&e{at + 1};">' for at in range(25)) + '<!ENTITY e25 "x">'


@pytest.mark.parametrize(
    "body",
    [
        f"<a>x</a{_SPACES}>",
        f"<a{_SPACES}>x</a>",
        f"<?pi {_SPACES}?>",
        f'<a b="{_HALF_VALUE}" c="{_HALF_VALUE}"/>',
    ],
    ids=["an end tag", "a start tag", "a processing instruction", "two attributes"],
)
@pytest.mark.parametrize("then", ["", _GADGET], ids=["alone", "then a refused object"])
def test_the_buffer_limit_comes_at_the_end_of_the_read_after_its_objects(
    tmp_path: Path, body: str, then: str
) -> None:
    """An object refused in the read of a buffer's limit is refused first.

    libxml2 checks its buffer once it has parsed the whole 32 KB read, and lxml gives
    the frontend the read's events first.
    """
    error = assert_same(_write(tmp_path, _scoped("Concept", "c", body) + then))
    if then:
        assert type(error) is ValueError and "<Gadget> is not a DDI-CDI class" in str(error)
    else:
        assert isinstance(error, XMLLimitError)
        assert "Buffer size limit exceeded, try XML_PARSE_HUGE." in str(error)


@pytest.mark.parametrize(
    ("objects", "head", "message"),
    [
        ([_scoped("Concept", "c", f'<a {"n" * 50_001}="1"/>')], "", "Name too long: NCName"),
        ([_scoped("Concept", "c", f"<a>&{'e' * 50_001};</a>")], "", "Name too long: Name"),
        ([_scoped("Concept", "c", f"<?{'p' * 50_001} x?>")], "", "Name too long: Name"),
        (
            [_scoped("Concept", "c", f'<a b="&{"e" * 50_001};"/>')],
            '<!DOCTYPE Wrapper [<!ENTITY e "x">]>',
            "Name too long: Name",
        ),
        (
            [_scoped("Concept", "c", "<a><![CDATA[" + "x\n" * 5_100_000 + "]]></a>")],
            "",
            "line 5000000: CData section too big found",
        ),
        (
            [_scoped("Concept", "c")],
            f'<!DOCTYPE Wrapper [<!ENTITY e "{"x" * 10_100_000}">]>',
            "Resource limit exceeded: entity length too long",
        ),
        (
            [_scoped("Concept", "c")],
            f'<!DOCTYPE Wrapper [<!ATTLIST a b CDATA "{"x" * 10_100_000}">]>',
            "Resource limit exceeded: AttValue length too long",
        ),
        (
            [_scoped("Concept", "c", '<a b="&e0;"/>')],
            f"<!DOCTYPE Wrapper [{_NESTED}]>",
            "Maximum entity nesting depth exceeded",
        ),
        (
            [_scoped("Concept", "c", '<a b="' + "x" * 10_100_000 + '\n"/>')],
            "",
            "line 3: Resource limit exceeded: AttValue length too long",
        ),
    ],
    ids=[
        "an attribute name",
        "an entity name",
        "a processing instruction target",
        "an entity name in an attribute",
        "a CDATA section",
        "an entity value",
        "an attribute default",
        "entities nested in an attribute",
        "an attribute value libxml2 copies",
    ],
)
@pytest.mark.parametrize("then", ["", _GADGET], ids=["alone", "then a refused object"])
def test_a_limit_libxml2_reads_past_is_raised_at_the_end_or_in_place_of_a_later_one(
    tmp_path: Path, objects: list[str], head: str, message: str, then: str
) -> None:
    """A limit libxml2 logs is raised later, as lxml raises it.

    libxml2 logs these limits and reads on; lxml raises the first it logged when it
    next searches its log, at the end, or in place of a limit that stops the parse.
    """
    error = assert_same(_write(tmp_path, *objects, then, head=head))
    if then:
        assert type(error) is ValueError and "<Gadget> is not a DDI-CDI class" in str(error)
    else:
        assert isinstance(error, XMLLimitError) and message in str(error)


_OVER = "x" * 11_000_000


@pytest.mark.parametrize(
    ("objects", "root", "message"),
    [
        (
            ["\n" * 70_000 + _scoped("Concept", "c", f'<ObjectName b="{_OVER}"/>' + "t" * 40_000)],
            "Wrapper",
            "the element at line 70002 has an attribute b of 11,000,000 bytes",
        ),
        (
            [f'<Concept xmlns:p="{_OVER}"><Identifier>c</Identifier></Concept>'],
            "Wrapper",
            "the element at line 2 has an attribute xmlns:p of 11,000,000 bytes",
        ),
        (
            [_scoped("Concept", "c")],
            f'Wrapper b="{_OVER}"',
            "the element at line 1 has an attribute b of 11,000,000 bytes",
        ),
    ],
    ids=["nested, before a tail the read cuts", "a namespace declaration", "a container"],
)
def test_an_attribute_value_over_the_limit_is_refused_as_lxml_refuses_it(
    tmp_path: Path, objects: list[str], root: str, message: str
) -> None:
    """An attribute value over 10 MB is refused with lxml's message and line.

    libxml2 keeps a value it need not copy, and lxml refuses it at the element's
    first event, with the line its tree then gives the element.
    """
    path = _write(tmp_path, *objects, root=root)
    path.write_text(path.read_text(encoding="utf-8").replace(f"</{root}>", "</Wrapper>"))
    error = assert_same(path)
    assert isinstance(error, XMLLimitError) and message in str(error)


@pytest.mark.parametrize(
    ("head", "message"),
    [
        (f'<!DOCTYPE Wrapper [<!ENTITY {"e" * 50_001} "x">]>', "Name too long: Name"),
        (f'<!DOCTYPE Wrapper PUBLIC "{"p" * 50_001}" "s">', "Name too long: Public ID"),
        (f'<!DOCTYPE Wrapper SYSTEM "{"s" * 50_001}">', "Name too long: SystemLiteral"),
        (f"<!DOCTYPE {'W' * 50_001}>", "Name too long: Name"),
        (f"<!DOCTYPE Wrapper [<!-- {'c' * 11_000_000} -->]>", "Comment too big found"),
        (
            f"<!DOCTYPE Wrapper [<!ELEMENT Wrapper {'(' * 257}a{')' * 257}>]>",
            "xmlParseElementChildrenContentDecl : depth 257 too deep, use XML_PARSE_HUGE",
        ),
        (
            f"<!DOCTYPE Wrapper [<!ATTLIST x y ({'n' * 50_001}) #IMPLIED>]>",
            "Name too long: NmToken",
        ),
        (
            "<!DOCTYPE Wrapper [<?pi " + "x\n" * 5_500_000 + "?>]>",
            "line 5000000: Resource limit exceeded: Buffer size limit exceeded",
        ),
    ],
    ids=[
        "an entity name",
        "a public ID",
        "a system literal",
        "the document type name",
        "a comment",
        "a content model",
        "a name token",
        "a processing instruction",
    ],
)
def test_a_limit_in_the_doctype_is_worded_as_lxml_words_it(
    tmp_path: Path, head: str, message: str
) -> None:
    """libxml2 checks the declarations before its buffer."""
    error = assert_same(_write(tmp_path, _scoped("Concept", "c"), head=head))
    assert isinstance(error, XMLLimitError) and message in str(error)


@pytest.mark.parametrize("size", [9_999_996, 10_000_000])
def test_a_processing_instruction_at_the_start_of_the_file_stops_where_lxml_stops(
    tmp_path: Path, size: int
) -> None:
    """libxml2 gives up an instruction 5 bytes short of 10 MB, then skips white space.

    Its buffer then passes the limit at the read's end, on the line it stopped on.
    """
    head = "<?pi " + "x\n" * (size // 2) + "?>"
    error = assert_same(_write(tmp_path, _scoped("Concept", "c"), head=head))
    assert isinstance(error, XMLLimitError)
    assert "line 4999999: Resource limit exceeded: Buffer size limit exceeded" in str(error)


# -- text at the end of a read -----------------------------------------------------------------


def test_a_carriage_return_that_ends_a_utf16le_read_is_a_line_end_of_its_own(
    tmp_path: Path,
) -> None:
    """A UTF-16LE carriage return that ends a read gives two line ends, as in lxml.

    libxml2 holds back a read's last byte when it is 0x0D, which a UTF-16LE carriage
    return does not end with: it reads it alone, and the next read's line feed too.
    """
    head = f'<Wrapper xmlns="{NAMESPACE}"><Concept><Identifier>c</Identifier><ObjectName>'
    fill = (32_768 - 2) // 2 - 1 - len(head)
    path = tmp_path / "study.xml"
    text = head + "a" * fill + "\r\nb</ObjectName></Concept></Wrapper>"
    path.write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))
    found = assert_same(path)
    assert not isinstance(found, Exception)
    name = found[0][0].nodes[1].properties["name"]
    assert isinstance(name, Text) and name.value.endswith("\n\nb")


# -- malformed files -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("objects", "head"),
    [
        ([_scoped("Concept", "c", "<ObjectName>a & b</ObjectName>")], ""),
        ([_scoped("Concept", "c", "<ObjectName>&undeclared;</ObjectName>")], ""),
        ([_scoped("Concept", "c", "<ObjectName>x</Name>")], ""),
        ([_scoped("Concept", "c", "<p:ObjectName>x</p:ObjectName>")], ""),
        ([_scoped("Concept", "c", "<ObjectName a='1' a='2'>x</ObjectName>")], ""),
        ([_scoped("Concept", "c", "<ObjectName>\x01</ObjectName>")], ""),
        ([_scoped("Concept", "c"), "</Wrapper><Concept/>"], ""),
        ([_scoped("Concept", "c")], "<!DOCTYPE Wrapper [<!ATTLIST>]>"),
        ([_scoped("Concept", "c")], "<!DOCTYPE Wrapper [<!ELEMENT>]>"),
        ([_scoped("Concept", "c")], "<!DOCTYPE Wrapper [<!NOTATION x>]>"),
        ([_scoped("Concept", "c")], "<!DOCTYPE Wrapper [<!ELEMENT Wrapper (a|b,c)>]>"),
        ([_scoped("Concept", "c")], f"<?pi {'a' * _HUGE}?>"),
        ([_scoped("Concept", "c", "<?p:q x?>")], ""),
        ([_scoped("Concept", "c")], '<!DOCTYPE Wrapper [<!ENTITY a:b "x">]>'),
        (["<Concept xmlns:p='a b'><Identifier>c</Identifier></Concept>"], ""),
        (["<Concept xmlns='http://h/\u00e9'><Identifier>c</Identifier></Concept>"], ""),
        (
            [_scoped("Concept", "c", "<ObjectName>&e;</ObjectName>")],
            '<!DOCTYPE Wrapper [<!ENTITY e "&#38;#0;">]>',
        ),
        (
            [_scoped("Concept", "c", "<ObjectName>&e;</ObjectName>")],
            '<!DOCTYPE Wrapper [<!ENTITY e "x]]>y">]>',
        ),
        (
            [_scoped("Concept", "c", "<ObjectName>&e;</ObjectName>")],
            '<!DOCTYPE Wrapper SYSTEM "x.dtd" [<!ENTITY e "&#38;x y;">]>',
        ),
        (
            [_scoped("Concept", "c", "<ObjectName a='&e;'/>")],
            '<!DOCTYPE Wrapper SYSTEM "x.dtd" [<!ENTITY e "&#38;x">]>',
        ),
    ],
    ids=[
        "bare ampersand",
        "undeclared entity",
        "mismatched tag",
        "undeclared prefix",
        "duplicate attribute",
        "control character",
        "two roots",
        "attribute list declaration",
        "element declaration",
        "notation declaration",
        "content model",
        "processing instruction at the start",
        "processing instruction target with a colon",
        "entity name with a colon",
        "namespace that is no URI",
        "default namespace that is no URI",
        "entity text with a character reference to no character",
        "entity text with a CDATA end",
        "entity text with a malformed reference",
        "entity text with a malformed reference in an attribute",
    ],
)
def test_a_malformed_file_is_a_value_error_where_lxml_recovers(
    tmp_path: Path, objects: list[str], head: str
) -> None:
    path = _write(tmp_path, *objects, head=head)
    assert not isinstance(read_engine(path, "lxml"), Exception)
    assert isinstance(read_engine(path, "lxml", recover=False), Exception)
    error = read_engine(path, "rust")
    assert isinstance(error, ValueError) and not isinstance(error, XMLLimitError), error
    assert str(path) in str(error)
