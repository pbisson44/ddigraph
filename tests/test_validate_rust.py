"""The Rust engine's validating automaton (experimental), against lxml's ``XMLSchema``.

These need ``ddigraph-core`` and skip without it. ``tests/test_validate_rust_gate.py``
holds the generator of documents and the full gate, a ``slow`` test.
"""

from __future__ import annotations

from pathlib import Path

import pytest

core = pytest.importorskip("ddigraph_core")
pytest.importorskip("yaml")

import test_validate_rust_gate as gate  # noqa: E402

from ddigraph import validation  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"

_OPTIONS = {
    "dataset_id": "d",
    "dataset_name": None,
    "chunk_size": 50,
    "resolve": "exact",
    "huge_tree": False,
    "memory_limit": 1 << 28,
}


def test_each_fixture_gets_lxml_s_verdict_and_first_line() -> None:
    checked = 0
    for path, flavor, _how in gate.corpus():
        expected = validation.validate(path, flavor=flavor)
        status, line, _message = core.validate(str(path), flavor)
        assert status == ("valid" if expected.valid else "invalid"), path
        if not expected.valid:
            assert line == expected.issues[0].line, path
        checked += 1
    assert checked >= 9


def test_generated_documents_get_lxml_s_verdict_and_the_engine_s_ir() -> None:
    report = gate.run(90, seed=5)
    assert report.disagree == []
    assert report.ir_differences == []
    assert report.lxml_valid >= 30 and report.lxml_invalid >= 30
    assert report.same_first_line == report.invalid_answered
    kinds = {how.split(" (")[0] for how in report.mutations}
    assert set(gate.MUTATIONS[:8]) <= kinds


def test_a_validating_parse_gives_the_engine_s_chunks_and_a_verdict() -> None:
    path = FIXTURES / "cdi_valid_minimal.xml"
    plain = core.parse(str(path), "cdi", **_OPTIONS)
    chunks, report, verdict = core.parse(str(path), "cdi", validate=True, **_OPTIONS)
    assert (list(chunks), report) == (list(plain[0]), plain[1])
    assert verdict == ("valid", 0, "")
    _, _, verdict = core.parse(
        str(FIXTURES / "fragment_instance.xml"), "lifecycle", validate=True, **_OPTIONS
    )
    assert verdict[:2] == ("invalid", 8)
    assert len(core.parse(str(path), "cdi", **_OPTIONS)) == 2


def test_a_flavor_without_tables_is_unsupported(tmp_path: Path) -> None:
    survey = FIXTURES / "experimental" / "lifecycle4" / "survey.xml"
    status, line, reason = core.validate(str(survey), "lifecycle4")
    assert (status, line) == ("unsupported", 0)
    assert "not lifecycle4" in reason
    chunks, _, verdict = core.parse(str(survey), "lifecycle4", validate=True, **_OPTIONS)
    assert verdict[0] == "unsupported" and chunks
    with pytest.raises(core.UnsupportedFlavorError):
        core.validate(str(survey), "rdf")


def _codebook(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "codebook.xml"
    path.write_text(
        '<codeBook xmlns="ddi:codebook:2_6">\n<stdyDscr>\n<citation>\n<titlStmt>\n'
        f"<titl>T</titl>\n</titlStmt>\n</citation>\n</stdyDscr>\n{body}</codeBook>",
        encoding="utf-8",
    )
    return path


def test_xhtml_content_is_unsupported_and_lxml_decides(tmp_path: Path) -> None:
    path = _codebook(
        tmp_path,
        '<dataDscr>\n<var name="a">\n<txt><p xmlns="http://www.w3.org/1999/xhtml">x</p></txt>\n'
        "</var>\n</dataDscr>\n",
    )
    status, line, reason = core.validate(str(path), "codebook")
    assert (status, line) == ("unsupported", 11)
    assert "{http://www.w3.org/1999/xhtml}p is of a schema the model does not read" in reason
    result = validation.validate(path, engine="rust")
    assert (result.valid, result.engine) == (True, "lxml")
    assert result.unsupported == reason


def test_an_entity_reference_left_unexpanded_is_invalid_as_lxml_says(tmp_path: Path) -> None:
    path = tmp_path / "entity.xml"
    path.write_text(
        '<!DOCTYPE codeBook [<!ENTITY e "x">]>\n<codeBook xmlns="ddi:codebook:2_6">\n'
        "<stdyDscr><citation><titlStmt><titl>&e;</titl></titlStmt></citation></stdyDscr>\n"
        "</codeBook>",
        encoding="utf-8",
    )
    assert not validation.validate(path).valid
    status, _line, message = core.validate(str(path), "codebook")
    assert status == "invalid" and "not expanded" in message


def _code_points() -> list[int]:
    """Characters across the BMP and past it, and where XML 1.0's editions differ."""
    edges = [0xB7, 0xC0, 0xD7, 0xF8, 0x1C9, 0x1CD, 0x2FF, 0x300, 0x37E, 0x37F, 0x387, 0x660]
    edges += [0xE33, 0x200C, 0x203F, 0x2070, 0x218F, 0x2C00, 0x3005, 0x3007, 0xAC00, 0xD7A3]
    edges += [0xD7A4, 0xF900, 0xFDF0, 0xFFFD, 0x10000, 0xEFFFF]
    sampled = [*range(0x80, 0x3100, 41), *range(0x3100, 0xFFFE, 499)]
    sampled += range(0x10000, 0xF0000, 0x1FFF1)
    return sorted({p for p in edges + sampled if not 0xD800 <= p <= 0xDFFF})


def test_a_name_type_has_the_letters_lxml_gives_it(tmp_path: Path) -> None:
    # libxml2 checks ID, NMTOKEN and their kin with XML 1.0's fourth edition.
    verdicts = set()
    for point in _code_points():
        for value in (chr(point) + "a", "a" + chr(point)):
            for attribute in ("ID", "xml-lang"):  # xs:ID and xs:NMTOKEN
                var = f'<var name="n" {attribute}="{value}"/>'
                path = _codebook(tmp_path, f"<dataDscr>\n{var}\n</dataDscr>\n")
                expected = validation.validate(path, flavor="codebook")
                status, line, _message = core.validate(str(path), "codebook")
                assert status == ("valid" if expected.valid else "invalid"), var
                assert expected.valid or line == expected.issues[0].line
                verdicts.add((attribute, expected.valid))
    assert len(verdicts) == 4


def test_an_id_the_dtd_declares_is_unsupported_and_lxml_decides(tmp_path: Path) -> None:
    from lxml import etree

    path = _codebook(tmp_path, '<dataDscr>\n<var ID="v1" name="v1"/>\n</dataDscr>\n')
    path.write_text(
        "<!DOCTYPE codeBook [<!ATTLIST var name ID #IMPLIED>]>\n" + path.read_text("utf-8"),
        encoding="utf-8",
    )
    status, line, reason = core.validate(str(path), "codebook")
    assert (status, line) == ("unsupported", 1)
    assert "a DTD that declares elements, attributes or notations" in reason
    result = validation.validate(path, engine="rust")
    assert (result.valid, result.engine, result.unsupported) == (False, "lxml", reason)
    # Two names alike are two IDs alike: lxml refuses the file as it parses it.
    twice = path.read_text("utf-8").replace('name="v1"/>', 'name="a"/><var name="a"/>')
    path.write_text(twice, encoding="utf-8")
    with pytest.raises(etree.XMLSyntaxError, match="ID a already defined"):
        validation.validate(path, flavor="codebook", engine="rust")


@pytest.mark.parametrize(
    "declaration",
    [
        "<!ATTLIST titl xml-lang NMTOKEN 'a b'>",
        "<!ELEMENT titl ANY><!ELEMENT titl ANY>",
        "<!NOTATION n SYSTEM 'a'><!NOTATION n SYSTEM 'b'>",
    ],
    ids=["a bad default", "an element twice", "a notation twice"],
)
def test_a_dtd_libxml2_refuses_is_left_to_lxml(tmp_path: Path, declaration: str) -> None:
    """libxml2 checks the DTD's declarations as it parses; the validator does not."""
    from lxml import etree

    path = _codebook(tmp_path, "")
    path.write_text(f"<!DOCTYPE codeBook [{declaration}]>\n" + path.read_text("utf-8"), "utf-8")

    assert core.validate(str(path), "codebook")[0] == "unsupported"
    with pytest.raises(etree.XMLSyntaxError):
        validation.validate(path, flavor="codebook", engine="rust")


def test_a_file_the_engine_cannot_read_falls_back_to_lxml(tmp_path: Path) -> None:
    from lxml import etree

    path = tmp_path / "broken.xml"
    path.write_text('<codeBook xmlns="ddi:codebook:2_6"><a></b></codeBook>', encoding="utf-8")
    with pytest.raises(ValueError):
        core.validate(str(path), "codebook")
    with pytest.raises(etree.XMLSyntaxError):
        validation.validate(path, flavor="codebook", engine="rust")


_R = 'xmlns:r="ddi:reusable:3_3"'


@pytest.mark.parametrize(
    ("flavor", "text"),
    [
        *(
            (
                "lifecycle",
                f"<r:DataExistence {_R}>\n<r:DiscreteCategory>{value}</r:DiscreteCategory>\n"
                "</r:DataExistence>",
            )
            for value in ("true", "", "1", " true ", "1<!--c-->", "0")
        ),
        ("lifecycle", '<d:ItemSequenceType xmlns:d="ddi:datacollection:3_3"/>'),
        (
            "lifecycle",
            f"<r:LineParameter {_R}>\n<r:StartLine/>\n<r:StartOffset></r:StartOffset>\n"
            "<r:EndLine/>\n</r:LineParameter>",
        ),
        *(
            (
                "lifecycle",
                '<cm:Correspondence xmlns:cm="ddi:comparative:3_3">\n'
                f"<cm:CommonalityWeight>{value}</cm:CommonalityWeight>\n</cm:Correspondence>",
            )
            for value in ("1.00000001", "-1e-46", "1.0000001", "NaN", "INF")
        ),
        ("lifecycle", f"<r:Agency {_R}>a\n\n<r:URN/>\n</r:Agency>"),
        ("lifecycle", f'<r:UserID {_R} typeOfUserID="t">\n  <r:URN/>\n</r:UserID>'),
        ("lifecycle", f"<r:ResponseCardinality {_R}><!--\n\n--><r:URN/></r:ResponseCardinality>"),
        (
            "codebook",
            '<codeBook xmlns="ddi:codebook:2_6">\n<stdyDscr>\n<citation>\n<titlStmt>\n'
            "<titl>T</titl>\n</titlStmt>\n</citation>\n</stdyDscr>\n<dataDscr>\n"
            '<var name="a">\n<location StartPos="1"><!--\n--><labl>x</labl></location>\n'
            "</var>\n</dataDscr>\n</codeBook>",
        ),
    ],
)
def test_values_and_children_the_gate_does_not_write_get_lxml_s_verdict(
    tmp_path: Path, flavor: str, text: str
) -> None:
    """Fixed and default values, float bounds, and a child where none may be."""
    path = tmp_path / "f.xml"
    path.write_text(text, encoding="utf-8")
    expected = validation.validate(path, flavor=flavor)
    status, line, _message = core.validate(str(path), flavor)
    assert status == ("valid" if expected.valid else "invalid")
    assert expected.valid or line == expected.issues[0].line


def test_a_deep_or_wide_document_gets_lxml_s_verdict(tmp_path: Path) -> None:
    deep = tmp_path / "deep.xml"
    deep.write_text(
        '<codeBook xmlns="ddi:codebook:2_6"><stdyDscr>'
        + "<x>" * 200
        + "</x>" * 200
        + "</stdyDscr></codeBook>",
        encoding="utf-8",
    )
    assert core.validate(str(deep), "codebook")[:2] == ("invalid", 1)
    wide = _codebook(
        tmp_path,
        "<dataDscr>\n"
        + "".join(f'<var ID="v{n}" name="n{n}"/>\n' for n in range(20_000))
        + "</dataDscr>\n",
    )
    assert core.validate(str(wide), "codebook") == ("valid", 0, "")
    assert validation.validate(wide).valid
