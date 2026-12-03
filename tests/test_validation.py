"""Tests for XSD validation.

The package has shipped the official DDI schemas since long before this
module existed, but only the build-time codegen ever read them. These tests
cover the gap that closed: asking whether a file is actually valid DDI.

Two things here are easy to mistake for bugs and are not. The upstream
DDI-Codebook 2.6 schema is itself invalid XSD and has to be repaired before
it will load. And every pre-existing fixture in this directory fails
validation, because they are synthetic files written to exercise the
parsers rather than to conform.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from ddigraph.validation import (
    XS,
    SchemaUnavailableError,
    ValidationResult,
    _repair_lifecycle4_decimals,
    schema_path,
    validate,
)

FIXTURES = Path(__file__).parent / "fixtures"
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CODEBOOK = FIXTURES / "codebook_sample.xml"
CDI = FIXTURES / "cdi_sample.xml"
VALID_CDI = FIXTURES / "cdi_valid_minimal.xml"
CORRESPONDENCE = FIXTURES / "cdi_correspondence.xml"


# ---------------------------------------------------------------------------
# Picking the schema
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("flavor", "version", "expected"),
    [
        ("codebook", None, "codebook.xsd"),
        ("lifecycle", "3_1", "instance_3_1.xsd"),
        ("lifecycle", "3_2", "instance_3_2.xsd"),
        ("lifecycle", "3_3", "instance_3_3.xsd"),
        ("cdi", None, "ddi-cdi.xsd"),
        ("lifecycle4", None, "lifecycle40.xsd"),
        ("cdi11", None, "ddi-cdi.xsd"),
    ],
)
def test_each_flavor_resolves_to_its_schema(
    flavor: str, version: str | None, expected: str
) -> None:
    """Each flavor and DDI-L version maps to the right entry-point XSD."""
    assert schema_path(flavor, version).name == expected


def test_all_referenced_schemas_are_actually_bundled() -> None:
    """The mapping is only useful if the files ship with the package."""
    for flavor, version in [
        ("codebook", None),
        ("lifecycle", "3_1"),
        ("lifecycle", "3_2"),
        ("lifecycle", "3_3"),
        ("cdi", None),
        ("lifecycle4", None),
        ("cdi11", None),
    ]:
        assert schema_path(flavor, version).is_file()
    assert schema_path("cdi11").parent.parent.name == "ddi-cdi-1.1"


def test_an_unknown_flavor_is_refused_by_name() -> None:
    """Better a clear error than a mysterious parse failure later."""
    with pytest.raises(SchemaUnavailableError, match="No bundled schema"):
        schema_path("sdmx")


def test_lifecycle_version_comes_from_the_document() -> None:
    """DDI-L declares its version in the namespace; use it, do not guess."""
    assert validate(LIFECYCLE).version == "3_3"


def test_only_lifecycle_carries_a_version() -> None:
    """Codebook and CDI ship one schema each, so a version would be noise."""
    assert validate(CDI).version is None


# ---------------------------------------------------------------------------
# The upstream Codebook schema defect
# ---------------------------------------------------------------------------


def test_the_codebook_schema_compiles_as_published() -> None:
    """DDI-Codebook 2.6 as published compiles with no repair.

    Its final review edition put ``xs:annotation`` after ``xs:simpleType``
    inside ``xs:attribute`` in 55 places, which no XSD processor accepts, so
    ddigraph reordered them in memory. The publication edition (2026-04-15)
    fixed them, and the repair went.
    """
    from lxml import etree

    tree = etree.parse(str(schema_path("codebook")))

    assert not [
        attribute
        for attribute in tree.iter(f"{XS}attribute")
        if (annotation := attribute.find(f"{XS}annotation")) is not None
        and list(attribute).index(annotation) != 0
    ]
    assert etree.XMLSchema(tree) is not None


def _decimal_facets(tree: object) -> dict[str, str]:
    """The facets of the DDI-L 4.0 schema's ``decimal`` type, by local name."""
    (decimal,) = tree.iterfind(f"{XS}simpleType[@name='decimal']")  # type: ignore[attr-defined]
    return {
        facet.tag.removeprefix(XS): facet.get("value")
        for facet in decimal.iter(f"{XS}*")
        if facet.get("value") is not None
    }


def test_the_lifecycle4_schema_bounds_its_decimal_with_29_digits() -> None:
    """The Windows lxml cannot read these bounds, so that schema did not compile there.

    If a future 4.0 release changes them, this test fails and the repair can go.
    """
    from lxml import etree

    tree = etree.parse(str(schema_path("lifecycle4")))

    assert _decimal_facets(tree) == {
        "totalDigits": "29",
        "fractionDigits": "28",
        "minInclusive": "-79228162514264337593543950335",
        "maxInclusive": "79228162514264337593543950335",
    }


def test_the_lifecycle4_repair_drops_the_two_bounds_only() -> None:
    """The ``totalDigits`` and ``fractionDigits`` facets stay, and the schema compiles."""
    from lxml import etree

    tree = etree.parse(str(schema_path("lifecycle4")))

    assert _repair_lifecycle4_decimals(tree) == 2
    assert _decimal_facets(tree) == {"totalDigits": "29", "fractionDigits": "28"}
    assert etree.XMLSchema(tree) is not None


def test_validation_leaves_the_bundled_schema_as_published() -> None:
    """The file must stay byte-identical to upstream, or the manifest breaks."""
    import hashlib
    import json

    from ddigraph.resources import manifest_path

    validate(CODEBOOK)  # compiles the schema

    manifest = json.loads(manifest_path().read_text(encoding="utf-8"))
    expected = manifest["ddi-c"]["files"]["codebook.xsd"]
    actual = hashlib.sha256(schema_path("codebook").read_bytes()).hexdigest()

    assert actual == expected


# ---------------------------------------------------------------------------
# Validating documents
# ---------------------------------------------------------------------------


def test_a_conforming_document_passes() -> None:
    """A validator only ever tested on bad input proves nothing."""
    result = validate(VALID_CDI)

    assert result.valid
    assert result.issues == []
    assert bool(result) is True


@pytest.mark.parametrize("fixture", [LIFECYCLE, CODEBOOK, CDI], ids=lambda p: p.stem)
def test_the_synthetic_fixtures_do_not_conform(fixture: Path) -> None:
    """Documents the reason validation is opt-in rather than automatic.

    These files parse and load perfectly well. They are not conformant DDI,
    and neither is a good deal of what real archives publish. Validating by
    default would refuse work that currently succeeds.
    """
    result = validate(fixture)

    assert not result.valid
    assert result.issues


def test_issues_carry_a_line_number() -> None:
    """A bare "invalid" is not actionable; "invalid at line 8" is."""
    issues = validate(LIFECYCLE).issues

    assert issues[0].line > 0
    assert str(issues[0]).startswith(f"line {issues[0].line}:")


def test_max_issues_bounds_the_report() -> None:
    """A badly mismatched file can produce thousands of them."""
    assert len(validate(LIFECYCLE, max_issues=2).issues) == 2


def test_zero_max_issues_keeps_everything() -> None:
    """``0`` means unbounded, matching ``--limit`` elsewhere in the CLI."""
    assert len(validate(LIFECYCLE, max_issues=0).issues) >= 3


def test_flavor_can_be_forced() -> None:
    """Detection reads the root element; sometimes you know better."""
    result = validate(CDI, flavor="cdi")

    assert result.flavor == "cdi"


def test_the_schema_used_is_reported() -> None:
    """You cannot argue with a verdict that will not say what it checked."""
    result = validate(LIFECYCLE)

    assert result.schema.name == "instance_3_3.xsd"
    assert result.schema.is_file()


def test_compiling_a_schema_is_cached() -> None:
    """Compiling costs up to a second; a loop over files must not pay it twice."""
    from ddigraph.validation import _compiled_schema

    _compiled_schema.cache_clear()
    validate(CDI)
    validate(VALID_CDI)

    info = _compiled_schema.cache_info()
    assert info.hits >= 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_validate_command_exits_zero_on_a_valid_file() -> None:
    """So it drops into a shell pipeline or a CI step without glue."""
    from ddigraph import cli

    cli.main(["validate", str(VALID_CDI)])


def test_validate_command_exits_one_on_an_invalid_file() -> None:
    """A non-zero exit is the only part a CI step actually reads."""
    from ddigraph import cli

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["validate", str(LIFECYCLE)])

    assert excinfo.value.code == 1


def test_validate_command_reports_the_violations(capsys: pytest.CaptureFixture[str]) -> None:
    """Naming the file and the schema makes the verdict checkable."""
    from ddigraph import cli

    with pytest.raises(SystemExit):
        cli.main(["validate", str(LIFECYCLE), "--max-issues", "2"])

    out = capsys.readouterr().out
    assert "instance_3_3.xsd" in out
    assert "lifecycle 3.3" in out
    assert out.count("line ") == 2


def test_validate_command_counts_the_issues_it_does_not_show(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``--max-issues`` bounds the issues shown, not the count in the result line.

    ``--max-issues 1`` said "1 issue(s)" of a file with 2.
    """
    from ddigraph import cli

    for max_issues, result in (
        ("1", "Result: invalid (2 issue(s), showing 1)"),
        ("2", "Result: invalid (2 issue(s))"),
        ("0", "Result: invalid (2 issue(s))"),
    ):
        with pytest.raises(SystemExit):
            cli.main(["validate", str(CORRESPONDENCE), "--max-issues", max_issues])
        out = capsys.readouterr().out
        assert result in out.splitlines()
        assert out.count("  line ") == (1 if max_issues == "1" else 2)


def test_the_log_counts_every_issue_when_max_issues_bounds_the_result(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="ddigraph.validation"):
        result = validate(CORRESPONDENCE, max_issues=1)

    [record] = [record for record in caplog.records if record.msg == "Validated against XSD"]
    assert (len(result.issues), record.__dict__["issues"]) == (1, 2)


def test_validate_command_emits_json(capsys: pytest.CaptureFixture[str]) -> None:
    """For anything that has to consume the result rather than read it."""
    import json

    from ddigraph import cli

    with pytest.raises(SystemExit):
        cli.main(["validate", str(LIFECYCLE), "--json", "--max-issues", "1"])

    payload = json.loads(capsys.readouterr().out)
    assert payload["valid"] is False
    assert payload["flavor"] == "lifecycle"
    assert len(payload["issues"]) == 1


def test_load_and_export_take_validate_but_do_not_default_to_it() -> None:
    """Opt-in is the whole design decision; pin it."""
    from ddigraph import cli

    parser = cli.build_parser()

    for argv in (["load", str(LIFECYCLE)], ["export", str(LIFECYCLE), "-o", "out.ttl"]):
        assert parser.parse_args(argv).validate is False
        assert parser.parse_args([*argv, "--validate"]).validate is True


def test_validate_flag_stops_export_before_it_writes(tmp_path: Path) -> None:
    """Refusing after writing the file would defeat the point."""
    from ddigraph import cli

    out = tmp_path / "out.ttl"
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["export", str(LIFECYCLE), "-o", str(out), "--validate"])

    assert "does not conform" in str(excinfo.value)
    assert not out.exists()


def test_result_is_falsy_when_invalid() -> None:
    """``if not validate(path):`` should read the way it looks."""
    assert not ValidationResult(valid=False, flavor="cdi", schema=Path("x.xsd"))


# ---------------------------------------------------------------------------
# The Rust engine's validating automaton (experimental), with a stand-in core
# ---------------------------------------------------------------------------


class _FakeCore:
    """A stand-in for ``ddigraph_core`` that gives one verdict, or raises."""

    def __init__(self, verdict: tuple[str, int, str] | Exception) -> None:
        self.verdict = verdict
        self.calls: list[tuple[str, str, bool]] = []

    def validate(self, path: str, flavor: str, *, huge_tree: bool) -> tuple[str, int, str]:
        self.calls.append((path, flavor, huge_tree))
        if isinstance(self.verdict, Exception):
            raise self.verdict
        return self.verdict


def _core(monkeypatch: pytest.MonkeyPatch, verdict: tuple[str, int, str] | Exception) -> _FakeCore:
    from ddigraph.ir import _rust

    fake = _FakeCore(verdict)
    monkeypatch.setattr(_rust, "core", lambda: fake)
    return fake


def test_the_rust_engine_decides_what_it_can(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _core(monkeypatch, ("invalid", 7, "Element 'x': This element is not expected."))
    result = validate(LIFECYCLE, engine="rust", huge_tree=True)
    assert (result.valid, result.engine, result.unsupported) == (False, "rust", None)
    assert [(issue.line, issue.message) for issue in result.issues] == [
        (7, "Element 'x': This element is not expected.")
    ]
    assert (result.flavor, result.version, result.schema.name) == (
        "lifecycle",
        "3_3",
        "instance_3_3.xsd",
    )
    assert fake.calls == [(str(LIFECYCLE), "lifecycle", True)]
    _core(monkeypatch, ("valid", 0, ""))
    assert validate(VALID_CDI, engine="rust").valid


@pytest.mark.parametrize(
    ("verdict", "reason"),
    [
        (("unsupported", 3, "x is of a schema the model does not read"), "does not read"),
        (ValueError("f.xml:1:1: Unsupported encoding"), "cannot read the file"),
    ],
)
def test_lxml_decides_what_the_rust_engine_cannot(
    monkeypatch: pytest.MonkeyPatch, verdict: tuple[str, int, str] | Exception, reason: str
) -> None:
    _core(monkeypatch, verdict)
    result = validate(LIFECYCLE, engine="rust", max_issues=1)
    assert (result.valid, result.engine) == (False, "lxml")
    assert result.unsupported is not None and reason in result.unsupported
    assert result.issues == validate(LIFECYCLE, max_issues=1).issues


def test_the_rust_engine_holds_ddi_l_3_1_to_3_3(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = _core(monkeypatch, ("valid", 0, ""))
    older = tmp_path / "older.xml"
    older.write_text('<FragmentInstance xmlns="ddi:instance:3_2"/>', encoding="utf-8")
    result = validate(older, engine="rust")
    assert (result.engine, result.version, result.schema.name) == (
        "rust",
        "3_2",
        "instance_3_2.xsd",
    )
    oldest = tmp_path / "oldest.xml"
    oldest.write_text('<FragmentInstance xmlns="ddi:instance:3_0"/>', encoding="utf-8")
    with pytest.raises(SchemaUnavailableError):  # lxml decides, as it would alone
        validate(oldest, flavor="lifecycle", engine="rust")
    mixed = tmp_path / "mixed.xml"
    mixed.write_text(
        '<FragmentInstance xmlns:r="ddi:reusable:3_1" xmlns="ddi:instance:3_3"/>', encoding="utf-8"
    )
    result = validate(mixed, engine="rust")
    assert (result.engine, result.version) == ("lxml", "3_1")
    assert result.unsupported == "the root's namespace is DDI-L 3_3, but the file declares 3_1"
    assert fake.calls == [(str(older), "lifecycle", False)]


def test_a_limit_the_rust_engine_meets_is_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    from ddigraph.utils.parsing import XMLLimitError

    _core(monkeypatch, ValueError("XMLLimitError: f.xml: too deep"))
    with pytest.raises(XMLLimitError, match="too deep"):
        validate(VALID_CDI, engine="rust")


def test_an_engine_must_be_lxml_or_rust() -> None:
    with pytest.raises(ValueError, match="Unknown engine 'xerces'"):
        validate(VALID_CDI, engine="xerces")


def test_the_rust_engine_needs_a_core_with_the_automaton(monkeypatch: pytest.MonkeyPatch) -> None:
    from ddigraph.ir import _rust

    monkeypatch.setattr(_rust, "core", lambda: object())
    with pytest.raises(ImportError, match="no validating automaton"):
        validate(VALID_CDI, engine="rust")


def test_validate_command_takes_the_rust_engine(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import json

    from ddigraph import cli

    _core(monkeypatch, ("valid", 0, ""))
    cli.main(["validate", str(VALID_CDI), "--engine", "rust"])
    assert "Engine: rust (experimental" in capsys.readouterr().out
    _core(monkeypatch, ("unsupported", 2, "xsi:type"))
    with pytest.raises(SystemExit):
        cli.main(["validate", str(LIFECYCLE), "--engine", "rust", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert (payload["engine"], payload["unsupported"]) == ("lxml", "xsi:type")
    with pytest.raises(SystemExit):
        cli.main(["validate", str(LIFECYCLE), "--engine", "rust"])
    assert "Engine: lxml, as the rust engine could not decide: xsi:type" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["validate", str(VALID_CDI), "--json"])
    assert "engine" not in json.loads(capsys.readouterr().out)


def test_validate_command_reads_its_engine_apart_from_ddigraph_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ddigraph import cli

    monkeypatch.setenv("DDIGRAPH_ENGINE", "rust")
    args = cli.build_parser().parse_args(["validate", str(VALID_CDI)])
    assert args.validate_engine == "lxml"
