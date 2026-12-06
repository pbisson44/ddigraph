"""Steps for features/unsafe_xml.feature."""

from __future__ import annotations

from pathlib import Path

from pytest_bdd import given, parsers, scenarios, then, when

from bdd.bdd_support import Outcome, attempt
from ddigraph import ir

scenarios("features/unsafe_xml.feature")

#: Text that only the local file holds.
SECRET = "only-in-the-local-file-7f3a"

CODEBOOK = '<codeBook xmlns="ddi:codebook:2_5">{body}</codeBook>\n'


@given(
    "a Codebook file whose DTD declares an entity holding an element",
    target_fixture="ddi_file",
)
def entity_with_markup(tmp_path: Path) -> Path:
    path = tmp_path / "entity.xml"
    path.write_text(
        '<?xml version="1.0"?>\n'
        "<!DOCTYPE codeBook [<!ENTITY x \"<var ID='V9'/>\">]>\n"
        + CODEBOOK.format(body="<dataDscr>&x;</dataDscr>"),
        encoding="utf-8",
    )
    return path


@given(
    "a Codebook file whose title is an external entity naming a local file",
    target_fixture="ddi_file",
)
def external_entity(tmp_path: Path) -> Path:
    secret = tmp_path / "secret.txt"
    secret.write_text(SECRET, encoding="utf-8")
    path = tmp_path / "external.xml"
    path.write_text(
        '<?xml version="1.0"?>\n'
        f'<!DOCTYPE codeBook [<!ENTITY ext SYSTEM "{secret.as_uri()}">]>\n'
        + CODEBOOK.format(
            body="<stdyDscr><citation><titlStmt><titl>&ext;</titl></titlStmt></citation></stdyDscr>"
        ),
        encoding="utf-8",
    )
    return path


@given(parsers.parse('an XML file whose root element is "{root}"'), target_fixture="ddi_file")
def unknown_root(tmp_path: Path, root: str) -> Path:
    path = tmp_path / "unknown.xml"
    path.write_text(f'<?xml version="1.0"?>\n<{root}/>\n', encoding="utf-8")
    return path


@when("I parse it", target_fixture="outcome")
def parse_it(ddi_file: Path) -> Outcome:
    return attempt(lambda: list(ir.parse(ddi_file, dataset_id="unsafe")))


@when(parsers.parse('I parse it as dataset "{dataset}"'), target_fixture="outcome")
def parse_as(ddi_file: Path, dataset: str) -> Outcome:
    return attempt(lambda: list(ir.parse(ddi_file, dataset_id=dataset)))


@then("it is refused with a ValueError that names the entity")
def refused_naming_the_entity(outcome: Outcome) -> None:
    assert isinstance(outcome.error, ValueError), outcome
    assert "&x;" in str(outcome.error)


@then("no node holds the local file's text")
def no_node_holds_it(outcome: Outcome) -> None:
    assert outcome.error is None, outcome.error
    values = [
        str(value)
        for chunk in outcome.value
        for node in chunk.nodes
        for value in node.properties.values()
    ]
    assert values, "the file parsed into nodes"
    assert not any(SECRET in value for value in values)
