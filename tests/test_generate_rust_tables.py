"""Tests for ``scripts/generate_rust_tables.py``: the Rust engine's tables are current."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from ddigraph.ir import cdi, cdi11, codebook, lifecycle, lifecycle4
from ddigraph.schema._generated import model

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import generate_rust_tables as tables  # noqa: E402


def test_the_committed_tables_are_current(capsys: pytest.CaptureFixture[str]) -> None:
    assert tables.main(["--check"]) == 0
    assert "tables.rs already up to date" in capsys.readouterr().out


def test_a_stale_file_fails_the_check_and_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stale = tmp_path / "rust" / "crates" / "ddigraph-core" / "src" / "tables.rs"
    stale.parent.mkdir(parents=True)
    stale.write_text(
        tables.render().replace('"HAS_CATEGORY"', '"HAS_CATEGORIES"'), encoding="utf-8"
    )
    monkeypatch.setattr(tables, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(tables, "OUTPUT", stale)

    assert tables.main(["--check"]) == 1
    assert "rust/crates/ddigraph-core/src/tables.rs out of date" in capsys.readouterr().err
    stale.unlink()
    assert tables.main(["--check"]) == 1

    assert tables.main([]) == 0
    assert stale.read_text(encoding="utf-8") == tables.render()
    assert tables.main(["--check"]) == 0


def test_the_tables_hold_what_the_python_frontends_read() -> None:
    text = tables.render()
    assert '    ("cdi", &["urn", "scoped"]),' in text
    assert '    ("codebook", &["scoped", "derived"]),' in text
    assert '    ("system", &["Dataset"]),' in text
    for rel in model.RELATIONSHIPS:
        assert f'name: "{rel.type}", ' in text
    assert text.count("    Relationship { name: ") == len(model.RELATIONSHIPS)
    assert text.count(", ordered: true }") == sum(rel.ordered for rel in model.RELATIONSHIPS)
    properties = text[
        text.index("pub static NODE_PROPERTIES") : text.index("pub static RELATIONSHIPS")
    ]
    assert properties.count("\n    (") == len(model.NODE_PROPERTIES)
    assert '("cdi", "CDICode", &[("ddi_id", "str", true), ' in text
    assert '("Individual", "CDIAgent", &[("agent_type", "Individual")]),' in text
    assert '("LogicalRecordRepository", "CDILogicalRecordRepository", &[]),' in text
    for version in (cdi.TABLES, cdi11.TABLES):
        for tag, rel_type in version.associations.items():
            assert f'        ("{tag}", "{rel_type}"),' in text
        for tag in version.entities:
            assert f'        "{tag}",' in text


def test_the_tables_are_sorted_where_the_engine_searches_them() -> None:
    text = tables.render()
    cdi11_at = text.index("pub static CDI11")
    for section in (text[:cdi11_at], text[cdi11_at:]):
        entities = section[
            section.index("    entities: &[") : section.index("    associations: &[")
        ]
        tags = [line.strip().strip('",') for line in entities.splitlines()[1:-1]]
        assert tags == sorted(tags)
        assert len(tags) > 200


def test_the_tables_hold_what_the_ddi_l_frontends_read() -> None:
    text = tables.render()
    for name, version in (("LIFECYCLE", lifecycle._LIFECYCLE), ("LIFECYCLE4", lifecycle4._TABLES)):
        start = text.index(f"pub static {name}: LifecycleTables")
        section = text[start : text.index("};", start)]
        tags = [line.split('"')[1] for line in section.splitlines() if line.startswith("        (")]
        assert tags == sorted(version.references)
        for tag, rel_type in version.references.items():
            assert f'        ("{tag}", "{rel_type}"),' in section
        fragments, copies = str(version.fragments).lower(), str(version.copies).lower()
        flags = f"    fragments: {fragments},\n    copies: {copies},"
        assert flags in section
    assert '    unknown_type: "Identifiable",' in text
    assert '    entry_points: &["Instrument", "StudyUnit"],' in text
    assert '("CodeDomain", "code")' in text
    assert '("IfThenElse", "IfCondition")' in text
    frontends = text[: text.index("/// The tables of the validating automaton")]
    assert frontends.count('"SupersedesLocationValue"') == 1


def test_ddi_l_tables_that_no_longer_follow_the_spec_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The engine takes a version's labels, types and owned properties from the spec."""
    fewer = lifecycle._LIFECYCLE.labels - {"Category"}
    monkeypatch.setattr(lifecycle, "_LIFECYCLE", lifecycle._LIFECYCLE._replace(labels=fewer))
    with pytest.raises(ValueError, match="no longer hold what the spec gives lifecycle"):
        tables.render()


def test_a_control_character_is_refused() -> None:
    with pytest.raises(ValueError, match="control character"):
        tables._lit("a\nb")
    assert tables._lit('say "hi" \\ there') == '"say \\"hi\\" \\\\ there"'


def test_the_tables_hold_what_the_codebook_frontend_reads() -> None:
    text = tables.render()
    start = text.index("pub static CODEBOOK: CodebookTables")
    section = text[start : text.index("};", start)]
    labels = section[section.index("    labels: &[") : section.index("    generic:")]
    tags = [line.split('"')[1] for line in labels.splitlines() if line.startswith("        (")]
    assert tags == sorted(codebook._LABELS)
    assert '        ("var", "Variable"),' in section
    assert '    generic: "DDIGenericIdentifiable",' in section
    assert f"    lists: {tables._strs(codebook._LISTS)}," in section
    assert '        ("Question", "QuestionItem", "PART_OF", false),' in section
    assert '        ("Variable", "Category", "USES_CATEGORY", true),' in section
    questions = '    questions: &["Question", "QuestionFlow", "QuestionGrid", "QuestionItem"],'
    assert questions in section
    assert '        ("DDIGenericIdentifiable", "generic_identifiable"),' in section
    # _COMMON's properties come first, in their own order, as Python's ``|`` keeps them.
    software = next(line for line in section.splitlines() if line.startswith('        ("Software"'))
    names = re.findall(r'\("(\w+)", Held::\w+, &\[', software)
    assert names == [*codebook._COMMON, "name"]
    assert '("name", Held::Untagged, &[' in software
    assert '("label", Held::Text, &[Source::Path(&[("labl", false)]), ' in section
    assert '("urn", Held::Str, &[' in software
    assert 'Source::Attribute("xml:lang")' in section


@pytest.mark.parametrize(
    ("source", "rust"),
    [
        (codebook._TAG, "Source::Tag"),
        (".", "Source::Text"),
        ("@ID", 'Source::Attribute("ID")'),
        ("@{http://www.w3.org/XML/1998/namespace}lang", 'Source::Attribute("xml:lang")'),
        ("qstn/qstnLit", 'Source::Path(&[("qstn", false), ("qstnLit", false)])'),
        (".//titl", 'Source::Path(&[("titl", true)])'),
        ("./name", 'Source::Path(&[("name", false)])'),
        (
            ".//InstrumentName//String",
            'Source::Path(&[("InstrumentName", true), ("String", true)])',
        ),
    ],
)
def test_a_codebook_source_is_written_as_the_engine_reads_it(source: str, rust: str) -> None:
    assert tables._source(source) == rust


@pytest.mark.parametrize(
    "source", ["@{urn:x}y", "a[1]", "/a", "a/", "a///b", ".a", "", "a/*", "../a", "@"]
)
def test_a_codebook_source_the_engine_cannot_read_is_refused(source: str) -> None:
    with pytest.raises(ValueError, match="cannot read the Codebook source"):
        tables._source(source)


def _recipes_with(label: str, name: str, sources: tuple[str, ...]) -> dict[str, object]:
    recipes: dict[str, object] = dict(codebook._RECIPES)
    recipes[label] = {**codebook._RECIPES[label], name: sources}
    return recipes


@pytest.mark.parametrize(
    ("attribute", "value", "message"),
    [
        ("_LABELS", {**codebook._LABELS, "gadget": "Gadget"}, "Gadget is not one the spec gives"),
        (
            "_RECIPES",
            {key: value for key, value in codebook._RECIPES.items() if key != "Weight"},
            "Weight has no recipe or no role",
        ),
        (
            "_RECIPES",
            _recipes_with("Weight", "colour", (".",)),
            r"Weight reads \['colour'\], not its own",
        ),
        (
            "_LISTS",
            {**codebook._LISTS, "colours": codebook._LISTS["fielded_languages"]},
            "cannot read the list properties",
        ),
        (
            "_CONTAINS",
            {**codebook._CONTAINS, ("Weight", "Variable"): ("ASKED_AS", True)},
            "does not allow ASKED_AS from Weight to Variable",
        ),
        (
            "_ALLOWED",
            codebook._ALLOWED | {("OWNS", "Study", "Dataset")},
            "Study has two relationship types with the Dataset",
        ),
        (
            "_ALLOWED",
            codebook._ALLOWED | {("OWNS", "Dataset", "AccessPolicy")},
            "AccessPolicy has two relationship types with the Dataset",
        ),
        (
            "_RECIPES",
            _recipes_with("Weight", "description", ("a[1]",)),
            "cannot read the Codebook source 'a\\[1\\]'",
        ),
    ],
    ids=[
        "an unknown label",
        "a label without a recipe",
        "a property the label does not own",
        "a list the engine cannot read",
        "a link the spec does not allow",
        "two types to the Dataset",
        "two types from the Dataset",
        "a source the engine cannot read",
    ],
)
def test_codebook_tables_the_engine_cannot_read_are_refused(
    monkeypatch: pytest.MonkeyPatch, attribute: str, value: object, message: str
) -> None:
    monkeypatch.setattr(codebook, attribute, value)
    with pytest.raises(ValueError, match=message):
        tables.render()


def test_a_codebook_label_without_a_role_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    roles = {key: role for key, role in model.ROLES.items() if key != ("codebook", "Weight")}
    monkeypatch.setattr(model, "ROLES", roles)
    with pytest.raises(ValueError, match="Weight has no recipe or no role"):
        tables.render()
