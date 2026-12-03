"""The generated graph model: tables that match the spec, DDL and Cypher.

``src/ddigraph/schema/_generated/model.py`` is written by
``scripts/generate_schema_definitions.py`` from the mapping spec. With
``DOCS_NEO4J_URI`` set, the DDL is run and every Cypher template planned
with ``EXPLAIN``, and the Cypher's promises (a reload removes what the row
lacks and keeps a user's property; a stub never touches a real node; the
ordinal is part of an edge's identity) are checked, each in a transaction
that is rolled back.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from ddigraph.mm import load_spec
from ddigraph.mm.spec import NODE_LABEL, STUB_LABEL
from ddigraph.schema._generated import model

SPEC = load_spec()
_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
_ASSIGNMENT = re.compile(r"\b([nr])\.(\w+) = row\.(\w+)")


def _columns(properties: tuple[Any, ...]) -> list[str]:
    """Return the row columns of some properties: a text property has two."""
    columns: list[str] = []
    for prop in properties:
        columns += [prop.name, f"{prop.name}_lang"] if prop.type == "text" else [prop.name]
    return columns


def _assignments(statement: str, variable: str) -> list[str]:
    """Return the properties a statement sets from the row, checking each is ``x = row.x``."""
    found = _ASSIGNMENT.findall(statement)
    assert all(var == variable and prop == col for var, prop, col in found), statement
    return [prop for _var, prop, _col in found]


def _only_the_model(generator: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make ``generate`` skip the XSD-derived modules, which these tests do not change."""
    for name in (
        "_generate_cdi",
        "_generate_cdi11",
        "_generate_lifecycle",
        "_generate_lifecycle4",
        "_generate_codebook",
    ):
        monkeypatch.setattr(generator, name, lambda write: (False, "unchanged"))


@pytest.fixture(scope="module")
def generator() -> Iterator[ModuleType]:
    """The generator script, imported as a module."""
    scripts = str(Path(__file__).resolve().parent.parent / "scripts")
    sys.path.insert(0, scripts)
    try:
        import generate_schema_definitions

        yield generate_schema_definitions
    finally:
        sys.path.remove(scripts)


# --- Tables -------------------------------------------------------------------


def test_the_labels_and_identities_match_the_spec() -> None:
    """LABELS, IDENTITY and ROLES are the spec's, in spec order."""
    assert (model.NODE_LABEL, model.STUB_LABEL) == (NODE_LABEL, STUB_LABEL)
    flavors: dict[str, list[str]] = {}
    for label in SPEC.labels:
        flavors.setdefault(label.flavor, []).append(label.name)
        assert model.IDENTITY[label.flavor] == label.identity
    assert {flavor: list(names) for flavor, names in model.LABELS.items()} == flavors
    assert model.ROLES == {
        (label.flavor, label.name): label.role for label in SPEC.labels if label.role
    }
    assert {flavor: len(names) for flavor, names in model.LABELS.items()} == {
        "system": 1,
        "codebook": 46,
        "lifecycle": 192,
        "cdi": 33,
        "lifecycle4": 198,
        "cdi11": 33,
    }


def test_the_owned_properties_match_the_spec() -> None:
    """NODE_PROPERTIES gives each label's owned properties, in spec order."""
    assert list(model.NODE_PROPERTIES) == [(label.flavor, label.name) for label in SPEC.labels]
    for label in SPEC.labels:
        expected = [(prop.name, prop.type, prop.required) for prop in label.properties]
        assert [tuple(prop) for prop in model.NODE_PROPERTIES[label.flavor, label.name]] == (
            expected
        )


def test_the_relationships_match_the_spec() -> None:
    """RELATIONSHIPS gives every type with its ends, ordering and properties."""
    assert len(model.RELATIONSHIPS) == len(SPEC.relationships)
    for generated, rel in zip(model.RELATIONSHIPS, SPEC.relationships, strict=True):
        assert (generated.type, generated.start, generated.end, generated.ordered) == (
            rel.type,
            rel.start,
            rel.end,
            rel.ordered,
        )
        assert [tuple(prop) for prop in generated.properties] == [
            (prop.name, prop.type, prop.required) for prop in rel.properties
        ]


# --- DDL ----------------------------------------------------------------------


def _one_line(statement: str) -> str:
    return " ".join(statement.split())


def test_the_ddl_has_the_decision_4_shape() -> None:
    """One key constraint on :DDINode, its range indexes, then each label's indexes."""
    ddl = [_one_line(statement) for statement in model.DDL]
    assert ddl[:4] == [
        "CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS "
        "FOR (n:DDINode) REQUIRE n.key IS UNIQUE",
        "CREATE RANGE INDEX ddigraph_DDINode_urn IF NOT EXISTS FOR (n:DDINode) ON (n.urn)",
        "CREATE RANGE INDEX ddigraph_DDINode_ddi_id IF NOT EXISTS FOR (n:DDINode) ON (n.ddi_id)",
        "CREATE RANGE INDEX ddigraph_DDINode_dataset_id IF NOT EXISTS "
        "FOR (n:DDINode) ON (n.dataset_id)",
    ]
    assert sum("CONSTRAINT" in statement for statement in ddl) == 1
    index = re.compile(
        r"CREATE RANGE INDEX ddigraph_(\w+?)_(\w+) IF NOT EXISTS FOR \(n:(\w+)\) ON \(n\.(\w+)\)"
    )
    pairs = []
    for statement in ddl[1:]:
        match = index.fullmatch(statement)
        assert match is not None, statement
        name_label, name_property, label, prop = match.groups()
        assert (name_label, name_property) == (label, prop), statement
        pairs.append((label, prop))
    expected = {(label.name, prop) for label in SPEC.labels for prop in label.indexes}
    assert pairs[3:] == sorted(expected)


def test_no_text_but_a_name_is_indexed() -> None:
    """A range index refuses a value over about 8 KB, so free text has none; a name is short."""
    for label in SPEC.labels:
        types = {prop.name: prop.type for prop in label.properties}
        for name in label.indexes:
            assert types[name] != "text" or name == "name", (label.flavor, label.name, name)


def test_the_ddl_uses_no_enterprise_constraint() -> None:
    """No existence, key or type constraint; the live test runs the DDL on Community."""
    for statement in model.DDL:
        flat = _one_line(statement)
        assert not re.search(r"IS NOT NULL|\bKEY\b|IS TYPED|IS ::", flat), flat
        assert flat.split()[2].startswith("ddigraph_") or flat.split()[3].startswith("ddigraph_")


# --- Cypher -------------------------------------------------------------------


def _balanced(statement: str) -> bool:
    depth = {"(": 0, "[": 0, "{": 0}
    closing = {")": "(", "]": "[", "}": "{"}
    for char in statement:
        if char in depth:
            depth[char] += 1
        elif char in closing:
            depth[closing[char]] -= 1
            if depth[closing[char]] < 0:
                return False
    return not any(depth.values())


def test_node_cypher_sets_exactly_the_owned_properties() -> None:
    """A node statement merges on key, sets its label and every owned column, fills a stub."""
    assert list(model.NODE_CYPHER) == [(label.flavor, label.name) for label in SPEC.labels]
    for label in SPEC.labels:
        statement = model.NODE_CYPHER[label.flavor, label.name]
        lines = statement.split("\n")
        assert lines[:3] == [
            "UNWIND $rows AS row",
            "MERGE (n:DDINode {key: row.key})",
            lines[2],
        ]
        assert lines[2].startswith(f"SET n:{label.name}, "), statement
        # A text's translations go with it: a label removes those it does not own.
        owned = {prop.name for prop in label.properties}
        gone = [
            f"n.{prop.name}{suffix}"
            for prop in label.properties
            if prop.type == "text"
            for suffix in ("_translations", "_translation_langs")
            if f"{prop.name}{suffix}" not in owned
        ]
        removed = _one_line(statement[statement.index("\nREMOVE ") :])
        assert removed == "REMOVE " + ", ".join(["n:Unresolved", "n.unresolved_reason", *gone])
        expected = ["identity", "content_hash", *_columns(label.properties)]
        assert _assignments(statement, "n") == expected
        assert _balanced(statement), statement


def test_stub_cypher_creates_stubs_and_leaves_real_nodes() -> None:
    """A stub statement sets anything only when it creates the node."""
    assert sorted(model.STUB_CYPHER) == sorted({label.name for label in SPEC.labels})
    for name, statement in model.STUB_CYPHER.items():
        assert _one_line(statement) == (
            "UNWIND $rows AS row MERGE (n:DDINode {key: row.key}) "
            f"ON CREATE SET n:{name}:Unresolved, n.identity = row.identity, "
            "n.unresolved_reason = row.unresolved_reason"
        )


def test_relationship_cypher_merges_on_the_ordinal_of_ordered_types() -> None:
    """An edge is merged between keys, on its ordinal when ordered, and sets its columns."""
    shapes = {rel.type: rel for rel in SPEC.relationships}
    assert sorted(model.RELATIONSHIP_CYPHER) == sorted(shapes)
    for rel_type, statement in model.RELATIONSHIP_CYPHER.items():
        rel = shapes[rel_type]
        ordinal = " {ordinal: row.ordinal}" if rel.ordered else ""
        lines = statement.split("\n")
        assert lines[:4] == [
            "UNWIND $rows AS row",
            "MATCH (a:DDINode {key: row.start})",
            "MATCH (b:DDINode {key: row.end})",
            f"MERGE (a)-[r:{rel_type}{ordinal}]->(b)",
        ]
        assert _assignments(statement, "r") == ["resolution", *_columns(rel.properties)]
        assert _balanced(statement), statement


def test_cypher_lines_stay_short() -> None:
    """A Cypher line, indented and quoted in model.py, stays inside 100 columns."""
    statements = [
        *model.DDL,
        *model.NODE_CYPHER.values(),
        *model.STUB_CYPHER.values(),
        *model.RELATIONSHIP_CYPHER.values(),
    ]
    # Eight columns of indent, two quotes and the two characters of \n leave 88.
    assert max(len(line) for statement in statements for line in statement.split("\n")) <= 88


# --- The generator ------------------------------------------------------------


def test_check_fails_when_the_model_is_stale(
    generator: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--check`` reports drift in model.py, and a write brings it back to current."""
    stale = tmp_path / "model.py"
    stale.write_text(Path(model.__file__).read_text().replace("DDINode", "Node", 1))
    monkeypatch.setattr(generator, "MODEL_FILE", stale)
    monkeypatch.setattr(generator, "REPO_ROOT", tmp_path)
    _only_the_model(generator, monkeypatch)
    changed, message = generator._generate_model(write=False)
    assert changed and message.startswith("DRIFT")
    assert generator.generate(check_only=True) == 1
    changed, message = generator._generate_model(write=True)
    assert changed and message.startswith("wrote")
    assert stale.read_text() == Path(model.__file__).read_text()
    changed, message = generator._generate_model(write=False)
    assert not changed and "already up to date (503 labels, 388 relationship types)" in message
    assert generator.generate(check_only=True) == 0


def test_a_broken_spec_fails_the_generator_cleanly(
    generator: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A spec error is reported as an error line, not a traceback."""
    broken = tmp_path / "broken.toml"
    broken.write_text("[flavors.lifecycle]\nidentity = []\n")
    # The generator loads its own copy of ddigraph.mm.spec, with its own SpecError.
    own_load_spec = generator.load_spec
    monkeypatch.setattr(generator, "load_spec", lambda: own_load_spec(broken))
    _only_the_model(generator, monkeypatch)
    assert generator.generate(check_only=True) == 1
    assert "ERROR:" in capsys.readouterr().err


def test_a_label_that_owns_nothing_renders_valid_python(
    generator: ModuleType, tmp_path: Path
) -> None:
    """An empty property tuple was written as ``(,)``, which is not Python."""
    path = tmp_path / "spec.toml"
    path.write_text(
        '[flavors.lifecycle]\nidentity = ["urn"]\n\n[flavors.lifecycle.labels]\nVariable = {}\n'
    )

    source = generator._render_model_module(load_spec(path), "0" * 64)

    compile(source, "model.py", "exec")


def test_the_tables_record_the_hash_of_the_model_files() -> None:
    from ddigraph.mm.model import model_hash

    assert model.MODEL_HASH == model_hash()


def test_check_fails_when_a_model_file_changed_and_the_tables_did_not(
    generator: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tables hold the model's hash, so new model files are drift until a write."""
    target = tmp_path / "model.py"
    target.write_text(Path(model.__file__).read_text())
    monkeypatch.setattr(generator, "MODEL_FILE", target)
    monkeypatch.setattr(generator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(generator, "model_hash", lambda: "f" * 64)
    _only_the_model(generator, monkeypatch)

    changed, message = generator._generate_model(write=False)
    assert changed and message.startswith("DRIFT")
    assert generator.generate(check_only=True) == 1

    generator._generate_model(write=True)
    assert f'MODEL_HASH: str = "{"f" * 64}"' in target.read_text()
    assert generator.generate(check_only=True) == 0


@pytest.mark.parametrize(
    ("emit", "counts"),
    [
        ("_generate_cdi", "(209 entities, 240 associations)"),
        ("_generate_cdi11", "(206 entities, 226 associations)"),
        ("_generate_lifecycle", "(189 identifiables, 282 reference types)"),
        ("_generate_lifecycle4", "(164 identifiables, 251 reference types)"),
        ("_generate_codebook", "(73 in-scope elements, 10 layout-excluded)"),
    ],
)
def test_the_committed_tables_are_the_ones_the_model_gives(
    generator: ModuleType, emit: str, counts: str
) -> None:
    changed, message = getattr(generator, emit)(write=False)

    assert (changed, message.endswith(f"already up to date {counts}")) == (False, True)


def _model_of(**classes: Any) -> Any:
    from ddigraph.mm.model import Model

    return Model(
        id="https://w3id.org/ddigraph/model/test",
        name="test",
        prefixes={},
        default_prefix="test",
        default_range="string",
        imports=["linkml:types"],
        classes=classes,
    )


def test_the_cdi_tables_follow_the_model(generator: ModuleType) -> None:
    """Entities are the global elements; an association holds on its subclasses."""
    from ddigraph.mm.model import Attribute, ModelClass

    element = Attribute(annotations={"xml": "element"})
    model = _model_of(
        Document=ModelClass(
            tree_root=True,
            attributes={"Code": Attribute(range="Code"), "DDICDIModels": Attribute()},
        ),
        Concept=ModelClass(attributes={"Concept_uses_Concept": element, "name": element}),
        Code=ModelClass(is_a="Concept", attributes={"Code_denotes_Category": element}),
    )

    entities, associations, superclasses = generator._cdi_tables(model)

    assert entities == ["Code"]
    assert associations == [
        ("Code_denotes_Category", "Code", "denotes", "Category"),
        ("Concept_uses_Concept", "Concept", "uses", "Concept"),
    ]
    assert superclasses == {"Code": "Concept"}


def test_the_lifecycle_tables_follow_the_model(generator: ModuleType) -> None:
    """A concrete element of a class with a kind is an entity; any *Reference is a reference."""
    from ddigraph.mm.model import Attribute, ModelClass

    model = _model_of(
        Document=ModelClass(
            tree_root=True,
            attributes={
                "CodeList": Attribute(range="CodeListType"),
                "ControlConstruct": Attribute(
                    range="CodeListType", annotations={"abstract": "true"}
                ),
                "Label": Attribute(range="LabelType"),
                "CodeListReference": Attribute(range="ReferenceType"),
            },
        ),
        CodeListType=ModelClass(annotations={"kind": "maintainable"}),
        LabelType=ModelClass(),
        ReferenceType=ModelClass(),
    )

    assert generator._lifecycle_tables(model) == (
        [("CodeList", "Maintainable")],
        ["CodeListReference"],
    )


def test_the_lifecycle4_tables_follow_the_model(generator: ModuleType) -> None:
    """An item is a slot of ItemContainer's class; a reference is any slot marked as one."""
    from ddigraph.mm.model import Attribute, ModelClass

    reference = Attribute(range="ReferenceType", annotations={"reference": "true"})
    model = _model_of(
        Document=ModelClass(
            tree_root=True, attributes={"ItemContainer": Attribute(range="ItemContainerType")}
        ),
        ItemContainerType=ModelClass(
            attributes={
                "TopLevelReference": reference,
                "CodeList": Attribute(range="CodeList"),
                "Category": Attribute(range="Category"),
            }
        ),
        CodeList=ModelClass(
            annotations={"kind": "maintainable"},
            attributes={
                "CodedDataAsText": Attribute(range="Category", annotations={"reference": "true"}),
                "Code": Attribute(range="CodeType"),
            },
        ),
        Category=ModelClass(annotations={"kind": "versionable"}),
        CodeType=ModelClass(annotations={"kind": "identifiable"}),
        ReferenceType=ModelClass(),
    )

    assert generator._lifecycle4_tables(model) == (
        [("Category", "Versionable"), ("CodeList", "Maintainable")],
        ["CodedDataAsText", "TopLevelReference"],
    )


def test_generate_writes_every_table_module(
    generator: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    called: list[str] = []
    steps = ["_generate_cdi", "_generate_cdi11", "_generate_lifecycle", "_generate_lifecycle4"]
    steps += ["_generate_codebook", "_generate_model", "_generate_package"]
    for name in steps:

        def step(write: bool, name: str = name) -> tuple[bool, str]:
            called.append(name)
            return False, "unchanged"

        monkeypatch.setattr(generator, name, step)

    assert generator.generate(check_only=True) == 0
    assert called == steps


def test_the_lifecycle4_module_names_its_source(generator: ModuleType) -> None:
    source = generator._render_lifecycle_module([("Category", "Versionable")], [], "lifecycle4")

    assert "DDI-L 4.0 (experimental)" in source and "schemas/ddi-l4/lifecycle40.xsd" in source
    compile(source, "lifecycle4.py", "exec")


def test_the_codebook_table_follows_the_model(generator: ModuleType) -> None:
    """Every element of a class of kind ``element``, lowercased, layout markup flagged."""
    from ddigraph.mm.model import Attribute, ModelClass

    model = _model_of(
        Document=ModelClass(
            tree_root=True,
            attributes={
                "var": Attribute(range="varType"),
                "table": Attribute(range="tableType"),
                "catgryGrp": Attribute(range="catgryGrpType"),
                "p": Attribute(range="pType"),
            },
        ),
        varType=ModelClass(annotations={"kind": "element"}),
        tableType=ModelClass(annotations={"kind": "element"}),
        catgryGrpType=ModelClass(annotations={"kind": "element"}),
        pType=ModelClass(),
    )

    assert generator._codebook_tables(model) == [
        ("catgrygrp", "catgryGrpType", False),
        ("table", "tableType", True),
        ("var", "varType", False),
    ]


def test_a_missing_model_file_fails_the_generator_cleanly(
    generator: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(generator, "MODEL_DIR", tmp_path)

    assert generator.generate(check_only=True) == 1
    assert "ERROR: missing codebook model" in capsys.readouterr().err

    # An experimental flavor's model is an input too.
    for flavor in ("codebook", "lifecycle", "cdi", "lifecycle4"):
        (tmp_path / f"{flavor}.yaml").write_text("", encoding="utf-8")
    assert generator.generate(check_only=True) == 1
    assert "ERROR: missing cdi11 model" in capsys.readouterr().err


def test_the_generator_does_not_import_the_package_it_writes_into() -> None:
    """``ddigraph`` imports ``_generated``, so a broken file there would stop the repair."""
    script = Path(__file__).resolve().parents[1] / "scripts" / "generate_schema_definitions.py"
    code = (
        "import importlib.util, sys\n"
        f"found = importlib.util.spec_from_file_location('g', {str(script)!r})\n"
        "module = importlib.util.module_from_spec(found)\n"
        "found.loader.exec_module(module)\n"
        "print('ddigraph' in sys.modules)\n"
    )

    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)

    assert result.stdout.strip() == "False", result.stderr


# --- Live ---------------------------------------------------------------------


@pytest.fixture(scope="module")
def neo4j_session() -> Iterator[Any]:
    """A session on the server ``DOCS_NEO4J_URI`` names."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to plan the generated Cypher on a live server")
    from neo4j import GraphDatabase

    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with (
        GraphDatabase.driver(_LIVE_URI, auth=(user, password)) as driver,
        driver.session() as session,
    ):
        yield session


@pytest.mark.live
def test_the_ddl_runs_on_a_live_server(neo4j_session: Any) -> None:
    """The server runs every DDL statement, in a transaction that is rolled back.

    EXPLAIN checks only the syntax, so the DDL is run for real: on Neo4j 5
    Community, the edition of CI's ``neo4j:5`` image, that shows no statement
    needs Enterprise.
    """
    tx = neo4j_session.begin_transaction()
    try:
        for statement in model.DDL:
            tx.run(statement).consume()
    finally:
        tx.rollback()


@pytest.mark.live
def test_every_template_plans_on_a_live_server(neo4j_session: Any) -> None:
    """Neo4j 5 plans every node, stub and relationship template, as written."""
    statements = [
        *model.NODE_CYPHER.values(),
        *model.STUB_CYPHER.values(),
        *model.RELATIONSHIP_CYPHER.values(),
    ]
    for statement in statements:
        neo4j_session.run(f"EXPLAIN {statement}", rows=[]).consume()


@pytest.mark.live
def test_the_cypher_keeps_its_promises_live(neo4j_session: Any) -> None:
    """Reload, stub and ordinal semantics, in a transaction that is rolled back."""
    item = model.NODE_CYPHER["lifecycle", "QuestionItem"]
    stub = model.STUB_CYPHER["QuestionItem"]
    edge = model.RELATIONSHIP_CYPHER["HAS_CONSTRUCT"]
    row = {"key": "k-item", "identity": "urn:ddi:a:q:1", "ddi_id": "q", "agency": "a"}
    row |= {"version": "1", "question_text": "Age?", "question_text_lang": "en"}
    tx = neo4j_session.begin_transaction()
    try:

        def node(key: str) -> dict[str, Any]:
            record = tx.run(
                "MATCH (n:DDINode {key: $key}) RETURN n, labels(n) AS labels", key=key
            ).single()
            assert record is not None
            return {**dict(record["n"]), "labels": sorted(record["labels"])}

        tx.run(stub, rows=[{"key": "k-item", "identity": "i", "unresolved_reason": "missing"}])
        assert node("k-item")["labels"] == ["DDINode", "QuestionItem", "Unresolved"]
        tx.run(item, rows=[row])
        tx.run("MATCH (n:DDINode {key: 'k-item'}) SET n.embedding = [1.0]")
        filled = node("k-item")
        assert filled["labels"] == ["DDINode", "QuestionItem"]
        assert "unresolved_reason" not in filled
        assert (filled["question_text"], filled["question_text_lang"]) == ("Age?", "en")

        tx.run(item, rows=[{key: value for key, value in row.items() if "question" not in key}])
        reloaded = node("k-item")
        assert "question_text" not in reloaded and "question_text_lang" not in reloaded
        assert reloaded["embedding"] == [1.0]

        tx.run(stub, rows=[{"key": "k-item", "identity": "i", "unresolved_reason": "again"}])
        assert node("k-item") == reloaded

        tx.run(item, rows=[{**row, "key": "k-seq"}])
        edges = [{"start": "k-seq", "end": "k-item", "ordinal": n} for n in (0, 1)]
        tx.run(edge, rows=edges)
        tx.run(edge, rows=edges)
        count = tx.run(
            "MATCH (:DDINode {key: 'k-seq'})-[r:HAS_CONSTRUCT]->(:DDINode {key: 'k-item'}) "
            "RETURN collect(r.ordinal) AS ordinals"
        ).single()
        assert count is not None and sorted(count["ordinals"]) == [0, 1]
    finally:
        tx.rollback()
