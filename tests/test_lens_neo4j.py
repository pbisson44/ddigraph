"""The Neo4j lens on a live server: the lens laws, and the rules every lens follows.

Every test is live: it skips unless ``DOCS_NEO4J_URI`` names a Neo4j 5
server (``DOCS_NEO4J_AUTH`` gives ``user/password``, default
``neo4j/password``). Each test starts from an empty database: the module
drops every constraint and index but the two lookup indexes and runs the
lens's DDL, and each test deletes every node first. So point it only at a
server you can empty. CI runs it in the ``docs-cypher`` job.
"""

from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import msgspec
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from ir_checks import assert_conforms
from lens_laws import assert_get_put, assert_isolation, assert_put_get
from neo4j import Driver, GraphDatabase

from ddigraph import conform, ir, testing, urn
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.lens import Lens, WriteResult, memory
from ddigraph.lens.neo4j import ApplyResult, Marker, Neo4jLens
from ddigraph.mm import load_spec
from ddigraph.schema._generated import model
from ddigraph.store import Change

pytestmark = pytest.mark.live

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURES = sorted(FIXTURE_DIR.glob("*.xml"))
_PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))
_STRATEGIES = {
    "codebook": testing.codebooks,
    "lifecycle": testing.fragment_instances,
    "cdi": testing.cdi_wrappers,
}


def _empty(driver: Driver) -> None:
    driver.execute_query("MATCH (n) DETACH DELETE n")


def _drop_schema(driver: Driver) -> None:
    """Drop every constraint and every index but the lookup ones."""
    for record in driver.execute_query("SHOW CONSTRAINTS YIELD name").records:
        driver.execute_query(f"DROP CONSTRAINT `{record['name'].replace('`', '``')}`")
    shown = driver.execute_query("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP'")
    for record in shown.records:
        driver.execute_query(f"DROP INDEX `{record['name'].replace('`', '``')}`")


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with only the lens's schema."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to run the Neo4j lens on a live server")
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with GraphDatabase.driver(_LIVE_URI, auth=(user, password)) as driver:
        _empty(driver)
        _drop_schema(driver)
        for statement in model.DDL:
            driver.execute_query(statement)
        # A populating index fails on a value it refuses; an online one refuses the write.
        driver.execute_query("CALL db.awaitIndexes(300)")
        yield driver


@pytest.fixture
def lens(driver: Driver) -> Neo4jLens:
    """A lens over an empty database."""
    _empty(driver)
    return Neo4jLens(driver)


def _dataset(dataset_id: str) -> Node:
    """Return a DDI-L stream's Dataset node, as the frontends make it."""
    identity = urn.Scoped(dataset_id, DATASET_LOCAL_ID)
    properties: dict[str, Any] = {"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME}
    return Node(
        urn.key(identity),
        "Dataset",
        identity,
        properties,
        Provenance(f"{dataset_id}.xml", "lifecycle"),
    )


def _item(
    kind: str, ddi_id: str, /, *, dataset: str = "a", unresolved: str | None = None, **values: Any
) -> Node:
    """Return a DDI-L node of label ``kind`` from ``{dataset}.xml``; a stub when ``unresolved``."""
    identity = urn.Urn("test.org", ddi_id, "1")
    if unresolved is None:
        values = {"ddi_id": ddi_id, "agency": "test.org", "version": "1", **values}
    provenance = Provenance(f"{dataset}.xml", "lifecycle", 3)
    return Node(urn.key(identity), kind, identity, values, provenance, unresolved)


def _variable(**values: Any) -> Node:
    """Return a Codebook Variable of dataset "a", whose ``external_references`` is a list."""
    identity = urn.Scoped("a", "v1")
    provenance = Provenance("a.xml", "codebook", 4)
    return Node(urn.key(identity), "Variable", identity, {"dataset_id": "a", **values}, provenance)


def _edge(rel_type: str, start: Node, end: Node, ordinal: int | None = None) -> Relationship:
    return Relationship(rel_type, start.key, end.key, ordinal=ordinal, resolution="exact")


def _stored(driver: Driver, node: Node) -> dict[str, Any]:
    """Return a node's stored properties, with its sorted ``labels``."""
    records = driver.execute_query(
        "MATCH (n:DDINode {key: $key}) RETURN properties(n) AS stored, labels(n) AS labels",
        key=node.key,
    ).records
    assert len(records) == 1
    return {**records[0]["stored"], "labels": sorted(records[0]["labels"])}


def _count(driver: Driver, pattern: str = "(n)") -> int:
    records = driver.execute_query(f"MATCH {pattern} RETURN count(*) AS found").records
    return int(records[0]["found"])


def _nodes(chunks: list[GraphChunk]) -> dict[str, Node]:
    return {node.key: node for chunk in chunks for node in chunk.nodes}


def _relationships(chunks: list[GraphChunk]) -> list[Relationship]:
    return [rel for chunk in chunks for rel in chunk.relationships]


# --- The lens -----------------------------------------------------------------


def test_it_is_a_lens(driver: Driver) -> None:
    lens = Neo4jLens(driver)
    assert isinstance(lens, Lens)
    assert lens.ddl() == list(model.DDL)


def test_a_batch_size_below_one_is_refused(driver: Driver) -> None:
    with pytest.raises(ValueError, match="batch_size"):
        Neo4jLens(driver, batch_size=0)


def test_ddl_run_twice_leaves_exactly_the_ddigraph_schema(driver: Driver) -> None:
    _drop_schema(driver)
    for _run in range(2):
        for statement in Neo4jLens(driver).ddl():
            driver.execute_query(statement)

    constraints = driver.execute_query("SHOW CONSTRAINTS YIELD name").records
    indexes = driver.execute_query("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP'").records
    assert [record["name"] for record in constraints] == ["ddigraph_DDINode_key"]
    # The constraint's own index has its name.
    names = sorted(
        name for statement in model.DDL for name in re.findall(r"ddigraph_\w+", statement)
    )
    assert sorted(record["name"] for record in indexes) == names


def test_free_text_over_8_kb_is_written(lens: Neo4jLens) -> None:
    """A range index refuses a value over about 8 KB, so no free text but a name has one."""
    long = "x" * 12_000
    # A Neo4j index is on a label, whatever the flavor: cdi and cdi11 share CDIActivity.
    indexed: dict[str, set[str]] = {}
    for spec_label in load_spec().labels:
        indexed.setdefault(spec_label.name, set()).update(spec_label.indexes)
    nodes = [_dataset("a")]
    for (flavor, label), owned in model.NODE_PROPERTIES.items():
        if flavor == "system":  # the Dataset node, which the stream starts with
            continue
        values: dict[str, Any] = {
            prop.name: Text(long) if prop.type == "text" else long
            for prop in owned
            if (prop.type == "text" or prop.name == "condition") and prop.name not in indexed[label]
        }
        if values:
            identity = urn.Scoped("a", f"{flavor}.{label}")
            provenance = Provenance("a.xml", flavor, 1)
            nodes.append(Node(urn.key(identity), label, identity, values, provenance))
    assert len(nodes) > 50

    assert_put_get(lens, [GraphChunk(nodes, [])], "a")


def test_a_codebook_name_from_long_text_is_written(lens: Neo4jLens, tmp_path: Path) -> None:
    """A Codebook category or question item takes its name from long text, which has no index."""
    long = "x" * 12_000
    path = tmp_path / "long.xml"
    path.write_text(
        '<codeBook xmlns="ddi:codebook:2_6"><dataDscr><var ID="v1" name="V1">'
        f'<qstn ID="q1"><qstnLit>{long}</qstnLit></qstn>'
        f'<catgry ID="c1"><catValu>1</catValu><labl>{long}</labl></catgry>'
        "</var></dataDscr></codeBook>"
    )
    stream = list(ir.parse(path, dataset_id="a"))
    names = {node.label: node.properties.get("name") for chunk in stream for node in chunk.nodes}
    assert names["Category"] == Text(long)

    assert_put_get(lens, stream, "a")


# --- The laws -----------------------------------------------------------------


@pytest.mark.parametrize("size", [1, 200])
@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_put_get_and_get_put_hold_for_every_fixture(lens: Neo4jLens, path: Path, size: int) -> None:
    """Each fixture reads back as ir.parse gave it, provenance included, and rewrites as a no-op."""
    assert_put_get(lens, ir.parse(path, dataset_id=path.stem, chunk_size=size), path.stem)
    assert_get_put(lens, path.stem)


@pytest.mark.parametrize(
    "first, second",
    [("codebook_sample", "reusable_fragments"), ("codebook_sample", "codebook_sample")],
)
def test_isolation_holds_for_two_codebook_datasets(
    lens: Neo4jLens, first: str, second: str
) -> None:
    """Purging one Codebook dataset leaves the other, even one read from the same file."""
    streams = {
        dataset_id: ir.parse(FIXTURE_DIR / f"{name}.xml", dataset_id=dataset_id)
        for dataset_id, name in (("first", first), ("second", second))
    }
    assert_isolation(lens, ("first", streams["first"]), ("second", streams["second"]))


_SHARED = """<?xml version="1.0" encoding="UTF-8"?>
<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3"
                  xmlns:d="ddi:datacollection:3_3" xmlns:l="ddi:logicalproduct:3_3">
  <Fragment><d:QuestionItem>
    <r:Agency>test.org</r:Agency><r:ID>q2</r:ID><r:Version>1.0</r:Version>
    <d:CodeDomain><r:CodeListReference>
      <r:Agency>test.org</r:Agency><r:ID>cl1</r:ID><r:Version>1.0</r:Version>
      <r:TypeOfObject>CodeList</r:TypeOfObject>
    </r:CodeListReference></d:CodeDomain>
  </d:QuestionItem></Fragment>
  <Fragment><l:CodeList>
    <r:Agency>test.org</r:Agency><r:ID>cl1</r:ID><r:Version>1.0</r:Version>
    <r:Label><r:Content>Age Groups</r:Content></r:Label>
    <l:Code><r:CategoryReference>
      <r:Agency>test.org</r:Agency><r:ID>cat1</r:ID><r:Version>1.0</r:Version>
      <r:TypeOfObject>Category</r:TypeOfObject>
    </r:CategoryReference></l:Code>
  </l:CodeList></Fragment>
  <Fragment><l:Category>
    <r:Agency>test.org</r:Agency><r:ID>cat1</r:ID><r:Version>1.0</r:Version>
    <r:Label><r:Content>Under 18</r:Content></r:Label>
  </l:Category></Fragment>
</FragmentInstance>
"""


def test_isolation_holds_for_two_lifecycle_datasets_that_share_a_fragment(
    lens: Neo4jLens, tmp_path: Path
) -> None:
    """The fragments both files hold stay, with the edge between them and the one to them."""
    other = tmp_path / "other.xml"
    other.write_text(_SHARED, encoding="utf-8")
    first = ir.parse(FIXTURE_DIR / "fragment_instance.xml", dataset_id="first")
    assert_isolation(lens, ("first", first), ("second", ir.parse(other, dataset_id="second")))

    kept = list(lens.read(dataset_id="second"))
    labels = sorted(node.label for node in _nodes(kept).values())
    assert labels == ["Category", "CodeList", "Dataset", "QuestionItem"]
    edges = sorted(rel.type for rel in _relationships(kept))
    assert edges == ["HAS_CATEGORY", "USES_CODELIST"]


# The Category that tests/fixtures/ir_cdi_valid.xml has only a stub of.
_DDIL_CATEGORY = """<?xml version="1.0" encoding="UTF-8"?>
<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3"
                  xmlns:l="ddi:logicalproduct:3_3">
  <Fragment><l:Category>
    <r:Agency>example.org</r:Agency><r:ID>cat-unemployed</r:ID><r:Version>2.0</r:Version>
    <r:Label><r:Content>Unemployed</r:Content></r:Label>
  </l:Category></Fragment>
</FragmentInstance>
"""


@pytest.mark.parametrize("first, second", [("ddil", "cdi"), ("cdi", "ddil")])
def test_a_node_two_flavors_hold_has_a_type_label_for_each(
    lens: Neo4jLens, driver: Driver, tmp_path: Path, first: str, second: str
) -> None:
    """A DDI-L Category and a CDI stub of it, in either order: each dataset reads the node.

    The node has both flavors' type labels, and the CDI dataset reads it filled.
    """
    ddil = tmp_path / "ddil.xml"
    ddil.write_text(_DDIL_CATEGORY, encoding="utf-8")
    paths = {"ddil": ddil, "cdi": FIXTURE_DIR / "ir_cdi_valid.xml"}
    streams = {
        dataset_id: list(ir.parse(path, dataset_id=dataset_id))
        for dataset_id, path in paths.items()
    }
    (category,) = [node for node in _nodes(streams["ddil"]).values() if node.label == "Category"]
    assert _nodes(streams["cdi"])[category.key].unresolved == "version_not_in_file"

    assert_isolation(lens, (first, streams[first]), (second, streams[second]))
    lens.write(streams[first], dataset_id=first)

    assert _stored(driver, category)["labels"] == ["CDICategory", "Category", "DDINode"]
    assert _nodes(list(lens.read(dataset_id="ddil")))[category.key] == category
    in_cdi = list(lens.read(dataset_id="cdi"))
    assert_conforms(in_cdi, "cdi")
    filled = _nodes(in_cdi)[category.key]
    assert (filled.label, filled.unresolved) == ("CDICategory", None)
    assert filled.provenance == _nodes(streams["cdi"])[category.key].provenance
    # read() gives the node the provenance, so the label, of the lowest dataset: "cdi".
    assert _nodes(list(lens.read()))[category.key] == filled
    for dataset_id in ("cdi", "ddil"):
        assert_get_put(lens, dataset_id)
    assert _nodes(list(lens.read(dataset_id="ddil")))[category.key] == category


@pytest.mark.parametrize("flavor", sorted(_STRATEGIES))
def test_the_laws_hold_for_generated_documents(driver: Driver, flavor: str) -> None:
    """PutGet at chunk sizes 1 and 200, GetPut, and Isolation, for drawn documents."""
    lens = Neo4jLens(driver)

    @settings(_PROFILE, deadline=None, suppress_health_check=[HealthCheck.too_slow])
    @given(documents=st.tuples(_STRATEGIES[flavor](), _STRATEGIES[flavor]()))
    def check(documents: tuple[str, str]) -> None:
        with tempfile.TemporaryDirectory() as folder:
            first, second = Path(folder) / "first.xml", Path(folder) / "second.xml"
            first.write_text(documents[0], encoding="utf-8")
            second.write_text(documents[1], encoding="utf-8")
            for size in (1, 200):
                _empty(driver)
                assert_put_get(lens, ir.parse(first, dataset_id="first", chunk_size=size), "first")
            assert_get_put(lens, "first")
            _empty(driver)
            assert_isolation(
                lens,
                ("first", ir.parse(first, dataset_id="first")),
                ("second", ir.parse(second, dataset_id="second")),
            )

    check()


# --- Reading ------------------------------------------------------------------


def test_read_follows_the_ir_rules_in_chunks_of_batch_size(driver: Driver) -> None:
    """The Dataset first, then the members by key, two per chunk, each edge after its ends."""
    _empty(driver)
    lens = Neo4jLens(driver, batch_size=2)
    lens.write(ir.parse(FIXTURE_DIR / "codebook_sample.xml", dataset_id="cb"), dataset_id="cb")

    chunks = list(lens.read(dataset_id="cb"))

    assert_conforms(chunks, "codebook")
    assert [node.label for node in chunks[0].nodes] == ["Dataset"]
    assert all(len(chunk.nodes) <= 2 for chunk in chunks)
    keys = [node.key for chunk in chunks[1:] for node in chunk.nodes]
    assert keys == sorted(keys) and len(keys) == 51
    edges = [[memory.edge_id(rel) for rel in chunk.relationships] for chunk in chunks]
    assert all(found == sorted(found, key=memory.edge_order) for found in edges)
    assert sum(map(len, edges)) == 20
    assert list(lens.read(dataset_id="cb")) == chunks


def test_reading_every_dataset_gives_each_node_its_lowest_dataset(
    lens: Neo4jLens, driver: Driver
) -> None:
    """read() yields both Dataset nodes first, and a shared node with the provenance from "a"."""
    shared = _item("CodeList", "cl", dataset="b")
    lens.write([GraphChunk([_dataset("b"), shared])], dataset_id="b")
    shared_in_a = msgspec.structs.replace(shared, provenance=Provenance("a.xml", "lifecycle", 9))
    lens.write([GraphChunk([_dataset("a"), shared_in_a])], dataset_id="a")

    everything = list(lens.read())
    one = list(lens.read(dataset_id="b"))

    assert sorted(node.label for node in everything[0].nodes) == ["Dataset", "Dataset"]
    datasets = [node.key for node in everything[0].nodes]
    assert datasets == sorted(datasets)
    assert _nodes(everything)[shared.key].provenance == Provenance("a.xml", "lifecycle", 9)
    assert _nodes(one)[shared.key].provenance == Provenance("b.xml", "lifecycle", 3)
    assert _relationships(everything) == _relationships(one) == []
    assert _count(driver, "()-[:IN_DATASET]->()") == 2
    stored = _stored(driver, _dataset("a"))
    assert (stored["source"], stored["flavor"], "line" in stored) == ("a.xml", "lifecycle", False)
    # One node per chunk: the two Dataset nodes take a chunk each.
    chunks = list(Neo4jLens(driver, batch_size=1).read())
    assert [[node.label for node in chunk.nodes] for chunk in chunks] == [
        ["Dataset"],
        ["Dataset"],
        ["CodeList"],
    ]


def test_the_dataset_node_keeps_its_own_provenance(lens: Neo4jLens, driver: Driver) -> None:
    """It is in no dataset, so its source, flavor and line are properties of its own."""
    dataset = msgspec.structs.replace(_dataset("a"), provenance=Provenance("a.xml", "cdi", 2))
    lens.write([GraphChunk([dataset])], dataset_id="a")

    stored = _stored(driver, dataset)
    assert (stored["source"], stored["flavor"], stored["line"]) == ("a.xml", "cdi", 2)
    assert list(lens.read(dataset_id="a")) == [GraphChunk([dataset])]
    assert _count(driver, "()-[:IN_DATASET]->()") == 0


def test_reading_a_dataset_that_is_not_there_gives_nothing(lens: Neo4jLens) -> None:
    lens.write([GraphChunk([_dataset("a")])], dataset_id="a")
    assert list(lens.read(dataset_id="b")) == []


def test_a_self_loop_reads_back_once(lens: Neo4jLens) -> None:
    """An edge from a node to itself comes once, in one dataset and in the whole graph."""
    sequence = _item("Sequence", "seq")
    loop = _edge("HAS_CONSTRUCT", sequence, sequence, 0)

    assert_put_get(lens, [GraphChunk([_dataset("a"), sequence], [loop])], "a")

    assert _relationships(list(lens.read(dataset_id="a"))) == [loop]
    assert _relationships(list(lens.read())) == [loop]


def test_an_edge_type_a_user_added_is_not_read(lens: Neo4jLens, driver: Driver) -> None:
    """Only the spec's types are the stream's; a user's own edge stays in the graph."""
    codes, category = _item("CodeList", "cl"), _item("Category", "k")
    lens.write([GraphChunk([_dataset("a"), codes, category])], dataset_id="a")
    driver.execute_query(
        "MATCH (a:DDINode {key: $a}), (b:DDINode {key: $b}) CREATE (a)-[:SIMILAR_TO]->(b)",
        a=codes.key,
        b=category.key,
    )

    assert _relationships(list(lens.read(dataset_id="a"))) == []
    assert _count(driver, "()-[:SIMILAR_TO]->()") == 1


def test_a_node_with_two_type_labels_of_its_flavor_is_refused(
    lens: Neo4jLens, driver: Driver
) -> None:
    codes = _item("CodeList", "cl")
    lens.write([GraphChunk([_dataset("a"), codes])], dataset_id="a")
    driver.execute_query("MATCH (n:DDINode {key: $key}) SET n:Category", key=codes.key)

    with pytest.raises(ValueError, match="2 lifecycle labels"):
        list(lens.read(dataset_id="a"))


# --- Writing ------------------------------------------------------------------


def test_a_stub_is_filled_in_place_by_a_later_write(lens: Neo4jLens, driver: Driver) -> None:
    """The stub's labels and reason go, its edges and a label a user gave it stay."""
    sequence = _item("Sequence", "seq")
    stub = _item("Identifiable", "qc", unresolved="not_in_file")
    edge = _edge("HAS_CONSTRUCT", sequence, stub, 0)
    lens.write([GraphChunk([_dataset("a"), sequence, stub], [edge])], dataset_id="a")
    assert _stored(driver, stub)["labels"] == ["DDINode", "Identifiable", "Unresolved"]
    assert _stored(driver, stub)["unresolved_reason"] == "not_in_file"
    driver.execute_query("MATCH (n:DDINode {key: $key}) SET n:Reviewed", key=stub.key)

    real = _item("QuestionConstruct", "qc", dataset="b", name=Text("Age"))
    lens.write([GraphChunk([_dataset("b"), real])], dataset_id="b")

    stored = _stored(driver, real)
    assert stored["labels"] == ["DDINode", "QuestionConstruct", "Reviewed"]
    assert "unresolved_reason" not in stored and stored["name"] == "Age"
    in_a = list(lens.read(dataset_id="a"))
    filled = _nodes(in_a)[real.key]
    assert (filled.label, filled.unresolved, filled.properties["name"]) == (
        "QuestionConstruct",
        None,
        Text("Age"),
    )
    assert filled.provenance == stub.provenance
    assert _relationships(in_a) == [edge]

    # A stub never changes a node that is there.
    before = _stored(driver, real)
    lens.write([GraphChunk([_dataset("a"), sequence, stub], [edge])], dataset_id="a")
    assert _stored(driver, real) == before


def test_a_real_node_replaces_the_type_label_of_its_flavor(lens: Neo4jLens, driver: Driver) -> None:
    """A node read again with another label has that one only, so it reads back as one type."""
    lens.write([GraphChunk([_dataset("a"), _item("CodeList", "x")])], dataset_id="a")
    lens.write([GraphChunk([_dataset("b"), _item("Category", "x", dataset="b")])], dataset_id="b")

    assert _stored(driver, _item("Category", "x"))["labels"] == ["Category", "DDINode"]
    assert _nodes(list(lens.read(dataset_id="a")))[_item("Category", "x").key].label == "Category"


def test_a_reload_removes_what_the_source_dropped_and_keeps_what_a_user_set(
    lens: Neo4jLens, driver: Driver
) -> None:
    codes = _item("CodeList", "cl", name=Text("Ages"), label=Text("Age groups", "en"), code_count=3)
    lens.write([GraphChunk([_dataset("a"), codes])], dataset_id="a")
    assert _stored(driver, codes)["content_hash"] == urn.content_hash(dict(codes.properties))
    driver.execute_query(
        "MATCH (n:DDINode {key: $key}) SET n.embedding = [0.5, 0.25], n.note = 'mine'",
        key=codes.key,
    )

    reloaded = _item("CodeList", "cl", name=Text("Age bands"))
    lens.write([GraphChunk([_dataset("a"), reloaded])], dataset_id="a")

    stored = _stored(driver, reloaded)
    assert stored["content_hash"] == urn.content_hash(dict(reloaded.properties))
    assert stored["content_hash"] != urn.content_hash(dict(codes.properties))
    assert stored["name"] == "Age bands"
    assert not {"label", "label_lang", "code_count"} & stored.keys()
    assert (stored["embedding"], stored["note"]) == ([0.5, 0.25], "mine")
    assert _nodes(list(lens.read(dataset_id="a")))[codes.key] == reloaded


def test_values_keep_their_type(
    lens: Neo4jLens, driver: Driver, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Text keeps its language, a list its order, and 1, 1.0 and True stay apart.

    The spec has no float or bool property yet, so the test gives QuestionItem
    more, in its tables and its statement.
    """
    extra = [
        model.Property("count", "int", False),
        model.Property("ratio", "float", False),
        model.Property("flag", "bool", False),
        model.Property("tags", "list", False),
        model.Property("counts", "list", False),
        model.Property("ratios", "list", False),
        model.Property("flags", "list", False),
    ]
    owned = model.NODE_PROPERTIES["lifecycle", "QuestionItem"]
    monkeypatch.setitem(model.NODE_PROPERTIES, ("lifecycle", "QuestionItem"), (*owned, *extra))
    sets = ", ".join(f"n.{prop.name} = row.{prop.name}" for prop in extra)
    statement = model.NODE_CYPHER["lifecycle", "QuestionItem"].replace(
        "\nREMOVE", f",\n  {sets}\nREMOVE"
    )
    monkeypatch.setitem(model.NODE_CYPHER, ("lifecycle", "QuestionItem"), statement)
    item = _item(
        "QuestionItem",
        "q",
        label=Text("Âge", "fr"),
        question_text=Text("How old are you?"),
        count=1,
        ratio=1.0,
        flag=True,
        tags=["b", "a", "c"],
        counts=[2, 1],
        ratios=[2.0, 0.5],
        flags=[True, False],
    )

    lens.write([GraphChunk([_dataset("a"), item])], dataset_id="a")

    stored = _stored(driver, item)
    assert (stored["label"], stored["label_lang"]) == ("Âge", "fr")
    assert stored["question_text"] == "How old are you?" and "question_text_lang" not in stored
    read = _nodes(list(lens.read(dataset_id="a")))[item.key]
    expected, actual = (conform.canonical([GraphChunk([node])]) for node in (item, read))
    assert conform.diff(expected, actual) == []
    assert [type(read.properties[name]) for name in ("count", "ratio", "flag")] == [
        int,
        float,
        bool,
    ]
    assert read.properties["tags"] == ["b", "a", "c"]
    for name, kind in (("counts", int), ("ratios", float), ("flags", bool)):
        values = read.properties[name]
        assert isinstance(values, list) and {type(value) for value in values} == {kind}


def test_a_relationship_is_its_ends_type_and_ordinal(lens: Neo4jLens, driver: Driver) -> None:
    """Two ordinals are two edges; writing one again updates its resolution, adds no edge."""
    sequence, construct = _item("Sequence", "seq"), _item("QuestionConstruct", "qc")
    codes, item = _item("CodeList", "cl"), _item("QuestionItem", "q")
    edges = [
        _edge("HAS_CONSTRUCT", sequence, construct, 0),
        _edge("HAS_CONSTRUCT", sequence, construct, 1),
        _edge("USES_CODELIST", item, codes),
    ]
    nodes = [_dataset("a"), sequence, construct, codes, item]
    lens.write([GraphChunk(nodes, edges)], dataset_id="a")
    again = [msgspec.structs.replace(edge, resolution="latest-declared") for edge in edges[1:]]
    lens.write([GraphChunk(nodes, again)], dataset_id="a")

    assert _count(driver, "()-[:HAS_CONSTRUCT]->()") == 2
    assert _count(driver, "()-[:USES_CODELIST]->()") == 1
    read = sorted(
        (rel.type, rel.ordinal, rel.resolution)
        for rel in _relationships(list(lens.read(dataset_id="a")))
    )
    assert read == [
        ("HAS_CONSTRUCT", 0, "exact"),
        ("HAS_CONSTRUCT", 1, "latest-declared"),
        ("USES_CODELIST", None, "latest-declared"),
    ]


def test_dry_run_counts_what_a_write_would_write_and_writes_nothing(
    lens: Neo4jLens, driver: Driver
) -> None:
    stream = list(ir.parse(FIXTURE_DIR / "ir_cdi_valid.xml", dataset_id="cdi"))

    planned = lens.write(stream, dataset_id="cdi", dry_run=True)

    assert planned == WriteResult(nodes=15, relationships=9, stubs=2, dry_run=True)
    assert _count(driver) == 0
    assert lens.write(stream, dataset_id="cdi") == WriteResult(nodes=15, relationships=9, stubs=2)


_A = _dataset("a")
_SEQUENCE = _item("Sequence", "seq")
_REFUSED: dict[str, tuple[list[Node], list[Relationship]]] = {
    "a label outside the spec": ([_A, _item("NotALabel", "x")], []),
    "a label that would inject Cypher": ([_A, _item("Variable` DETACH DELETE (n", "x")], []),
    "a label of another flavor": ([_A, _item("VarGroup", "x")], []),
    "a stub of a label outside the spec": ([_A, _item("NotALabel", "x", unresolved="r")], []),
    "a type outside the spec": ([_A, _SEQUENCE], [_edge("NOT_A_TYPE", _SEQUENCE, _SEQUENCE)]),
    "the membership as a relationship": ([_A, _SEQUENCE], [_edge("IN_DATASET", _SEQUENCE, _A)]),
    "an ordered type without its ordinal": (
        [_A, _SEQUENCE],
        [_edge("HAS_CONSTRUCT", _SEQUENCE, _SEQUENCE)],
    ),
    "an unordered type with an ordinal": (
        [_A, _SEQUENCE],
        [_edge("USES_CODELIST", _SEQUENCE, _SEQUENCE, 0)],
    ),
    "a property the spec does not own": ([_A, _item("Sequence", "s", colour="red")], []),
    "a string where the spec has text": ([_A, _item("Sequence", "s", label="Main")], []),
    "a text where the spec has a string": ([_A, _item("Sequence", "s", version=Text("1"))], []),
    # Neo4j stores a list of one type only, and has no language-tagged string.
    "a list of text": (
        [_A, _variable(external_references=[Text("a", "en"), Text("b", "fr")])],
        [],
    ),
    "a list of a string and an integer": ([_A, _variable(external_references=["x", 1])], []),
    "a list of an integer and a float": ([_A, _variable(external_references=[1, 1.5])], []),
    "a list of a boolean and an integer": ([_A, _variable(external_references=[True, 1])], []),
    "an empty list": ([_A, _variable(external_references=[])], []),
    "an integer where the spec has a string": ([_A, _item("Sequence", "s", name=5)], []),
    "an integer past 64 bits": ([_A, _item("CodeList", "cl", code_count=2**63)], []),
    "a float that is not finite": ([_A, _item("CodeList", "cl", code_count=float("nan"))], []),
    "a language that is no language tag": (
        [_A, _item("Sequence", "s", label=Text("Main", "en_US"))],
        [],
    ),
    "a Dataset node without its dataset_id": (
        [msgspec.structs.replace(_A, properties={"key_scheme": urn.KEY_SCHEME}), _SEQUENCE],
        [],
    ),
    "a Dataset node that names another dataset": (
        [msgspec.structs.replace(_A, properties={**_A.properties, "dataset_id": "z"}), _SEQUENCE],
        [],
    ),
    "a node without provenance": (
        [_A, msgspec.structs.replace(_SEQUENCE, provenance=None)],
        [],
    ),
    "a stream that does not start with its Dataset node": ([_SEQUENCE, _A], []),
    "the Dataset node of another dataset": ([_dataset("b"), _SEQUENCE], []),
    "a second Dataset node": ([_A, _SEQUENCE, _dataset("b")], []),
}


@pytest.mark.parametrize("case", sorted(_REFUSED))
def test_what_the_spec_does_not_have_is_refused_before_a_statement_runs(
    lens: Neo4jLens, driver: Driver, case: str
) -> None:
    nodes, relationships = _REFUSED[case]
    for dry_run in (True, False):
        with pytest.raises(ValueError):
            lens.write([GraphChunk(nodes, relationships)], dataset_id="a", dry_run=dry_run)
    assert _count(driver) == 0


def test_a_relationship_to_no_node_is_refused_and_writes_nothing(
    lens: Neo4jLens, driver: Driver
) -> None:
    ghost = _item("QuestionConstruct", "ghost")
    stream = [GraphChunk([_A, _SEQUENCE], [_edge("HAS_CONSTRUCT", _SEQUENCE, ghost, 0)])]
    for dry_run in (True, False):
        with pytest.raises(ValueError, match=f"ends at no node: {ghost.key}"):
            lens.write(stream, dataset_id="a", dry_run=dry_run)
    assert _count(driver) == 0


def test_a_relationship_may_end_at_a_node_an_earlier_write_stored(lens: Neo4jLens) -> None:
    construct = _item("QuestionConstruct", "qc")
    lens.write([GraphChunk([_A, construct])], dataset_id="a")
    stream = [GraphChunk([_A, _SEQUENCE], [_edge("HAS_CONSTRUCT", _SEQUENCE, construct, 0)])]

    planned = lens.write(stream, dataset_id="a", dry_run=True)

    assert planned == WriteResult(nodes=2, relationships=1, dry_run=True)
    assert lens.write(stream, dataset_id="a") == WriteResult(nodes=2, relationships=1)
    assert len(_relationships(list(lens.read(dataset_id="a")))) == 1


def test_a_refused_chunk_writes_nothing_and_the_chunks_before_it_stay(
    lens: Neo4jLens, driver: Driver
) -> None:
    later = _item("CodeList", "cl")
    stream = [GraphChunk([_A, _SEQUENCE]), GraphChunk([later, _item("NotALabel", "x")])]

    with pytest.raises(ValueError, match="NotALabel"):
        lens.write(stream, dataset_id="a")

    assert _count(driver) == 2
    assert _stored(driver, _SEQUENCE)["labels"] == ["DDINode", "Sequence"]
    assert _count(driver, f"(n {{key: '{later.key}'}})") == 0


# --- Purging ------------------------------------------------------------------


def test_purge_deletes_what_only_that_dataset_holds_in_batches(driver: Driver) -> None:
    """Two members per batch: four of a's nodes go; the two b holds too stay, with their edges."""
    _empty(driver)
    lens = Neo4jLens(driver, batch_size=2)
    own = [_item("Sequence", "s1"), _item("Sequence", "s2"), _item("CodeList", "c1")]
    stub = _item("Identifiable", "gone", unresolved="not_in_file")
    shared = [_item("CodeList", "c2"), _item("Category", "k")]
    in_a = [
        _edge("HAS_CONSTRUCT", own[0], stub, 0),
        _edge("HAS_CATEGORY", shared[0], shared[1], 0),
        _edge("HAS_CATEGORY", own[2], shared[1], 0),
    ]
    lens.write([GraphChunk([_dataset("a"), *own, stub, *shared], in_a)], dataset_id="a")
    item = _item("QuestionItem", "q", dataset="b")
    in_b = [*(msgspec.structs.replace(node, provenance=item.provenance) for node in shared), item]
    lens.write(
        [GraphChunk([_dataset("b"), *in_b], [_edge("USES_CODELIST", item, shared[0])])],
        dataset_id="b",
    )

    assert lens.purge("a") == 5

    left = list(lens.read())
    assert sorted(node.label for node in _nodes(left).values()) == [
        "Category",
        "CodeList",
        "Dataset",
        "QuestionItem",
    ]
    assert sorted(rel.type for rel in _relationships(left)) == ["HAS_CATEGORY", "USES_CODELIST"]
    assert _count(driver, "()-[:IN_DATASET]->()") == 3
    assert lens.purge("a") == 0
    assert lens.purge("b") == 4
    assert _count(driver) == 0


def test_purge_goes_on_past_a_batch_that_deletes_no_node(lens: Neo4jLens, driver: Driver) -> None:
    """One member per batch: a's own node sits between two that b holds too.

    Whichever end the server starts from, the first batch takes a shared
    node and deletes none; the purge must still reach the own node.
    """
    first, own, last = _item("CodeList", "s1"), _item("Sequence", "o1"), _item("CodeList", "s2")
    lens.write([GraphChunk([_dataset("a"), first, own, last])], dataset_id="a")
    held = [_item("CodeList", ddi_id, dataset="b") for ddi_id in ("s1", "s2")]
    lens.write([GraphChunk([_dataset("b"), *held])], dataset_id="b")

    assert Neo4jLens(driver, batch_size=1).purge("a") == 2

    orphans = "(n:DDINode) WHERE NOT n:Dataset AND NOT EXISTS { (n)-[:IN_DATASET]->() }"
    assert _count(driver, orphans) == 0
    assert sorted(_nodes(list(lens.read()))) == sorted([_dataset("b").key, first.key, last.key])


# --- apply: a store delta ----------------------------------------------------------------------


def test_apply_writes_a_node_its_dataset_alone_holds_as_new(
    lens: Neo4jLens, driver: Driver
) -> None:
    """Its old label and that label's properties go, as a purge then a write would take them.

    A property a user set stays.
    """
    codes = _item("CodeList", "x", name=Text("Ages"), label=Text("Age groups", "en"), code_count=3)
    lens.write([GraphChunk([_dataset("a"), codes])], dataset_id="a")
    driver.execute_query("MATCH (n:DDINode {key: $key}) SET n.note = 'mine'", key=codes.key)

    category = _item("Category", "x", label=Text("Under 18", "en"))
    assert lens.apply([("changed", category)], dataset_id="a") == ApplyResult(nodes=1)
    stored = _stored(driver, category)
    assert stored["labels"] == ["Category", "DDINode"]
    assert not {"name", "code_count"} & stored.keys()
    assert (stored["label"], stored["note"]) == ("Under 18", "mine")

    stub = _item("Category", "x", unresolved="not_in_file")
    lens.apply([("changed", stub)], dataset_id="a")
    assert _stored(driver, stub) == {
        "key": stub.key,
        "identity": urn.text(stub.identity),
        "unresolved_reason": "not_in_file",
        "note": "mine",
        "labels": ["Category", "DDINode", "Unresolved"],
    }
    other = _item("Identifiable", "x", unresolved="wrong_label")
    lens.apply([("changed", other)], dataset_id="a")
    stored = _stored(driver, other)
    assert (stored["labels"], stored["unresolved_reason"]) == (
        ["DDINode", "Identifiable", "Unresolved"],
        "wrong_label",
    )
    assert _nodes(list(lens.read(dataset_id="a")))[other.key] == other


def test_apply_leaves_a_node_another_dataset_holds_as_a_stub_write_does(
    lens: Neo4jLens, driver: Driver
) -> None:
    """So does a node in no dataset: a purge of the dataset would not take it either."""
    codes, orphan = (
        _item("CodeList", "x", name=Text("Ages")),
        _item("CodeList", "o", name=Text("Lost")),
    )
    lens.write([GraphChunk([_dataset("a"), codes, orphan])], dataset_id="a")
    in_b = _item("CodeList", "x", dataset="b", name=Text("Ages"))
    lens.write([GraphChunk([_dataset("b"), in_b])], dataset_id="b")
    driver.execute_query(
        "MATCH (n:DDINode {key: $key})-[m:IN_DATASET]->() DELETE m", key=orphan.key
    )
    before = [_stored(driver, codes), _stored(driver, orphan)]

    lens.apply(
        [
            ("changed", _item("Category", "x", unresolved="not_in_file")),
            ("added", _item("Category", "o", unresolved="not_in_file")),
        ],
        dataset_id="a",
    )

    assert [_stored(driver, codes), _stored(driver, orphan)] == before


def test_apply_removes_rows_as_a_purge_would(lens: Neo4jLens, driver: Driver) -> None:
    """What only a held goes; a node b holds stays, as does an edge whose ends b holds."""
    own, shared, kept = _item("Sequence", "s"), _item("CodeList", "c"), _item("Category", "k")
    edges = [_edge("HAS_CONSTRUCT", own, shared, 0), _edge("HAS_CATEGORY", shared, kept, 0)]
    lens.write([GraphChunk([_dataset("a"), own, shared, kept], edges)], dataset_id="a")
    in_b = [_item("CodeList", "c", dataset="b"), _item("Category", "k", dataset="b")]
    lens.write([GraphChunk([_dataset("b"), *in_b])], dataset_id="b")
    changes: list[tuple[Change, Node | Relationship]] = [
        *(("removed_relationship", edge) for edge in edges),
        ("removed", own),
        ("removed", shared),
        ("removed", shared),  # applied again: nothing more happens
    ]

    result = lens.apply(changes, dataset_id="a")

    assert result == ApplyResult(nodes_removed=3, relationships_removed=2)
    assert sorted(_nodes(list(lens.read(dataset_id="a")))) == sorted([_dataset("a").key, kept.key])
    in_both = _nodes(list(lens.read(dataset_id="b")))
    assert own.key not in in_both and {shared.key, kept.key} <= in_both.keys()
    assert _count(driver, "()-[:HAS_CATEGORY]->()") == 1
    assert _count(driver, "()-[:HAS_CONSTRUCT]->()") == 0


def test_apply_checks_what_it_adds_and_needs_stored_ends(lens: Neo4jLens) -> None:
    lens.write([GraphChunk([_dataset("a"), _SEQUENCE])], dataset_id="a")
    ghost = _item("Sequence", "ghost")

    with pytest.raises(ValueError, match="a relationship ends at no node"):
        lens.apply(
            [("added_relationship", _edge("HAS_CONSTRUCT", _SEQUENCE, ghost, 0))], dataset_id="a"
        )
    with pytest.raises(ValueError, match="needs an ordinal"):
        lens.apply(
            [("removed_relationship", _edge("HAS_CONSTRUCT", _SEQUENCE, _SEQUENCE))], dataset_id="a"
        )
    assert _relationships(list(lens.read(dataset_id="a"))) == []


def test_apply_create_writes_the_graph_a_merge_writes(driver: Driver) -> None:
    stream = list(ir.parse(FIXTURE_DIR / "codebook_sample.xml", dataset_id="a"))
    rows: list[tuple[Change, Node | Relationship]] = [
        *(("added", node) for chunk in stream for node in chunk.nodes),
        *(("added_relationship", rel) for chunk in stream for rel in chunk.relationships),
    ]
    dumps = []
    for create in (False, True):
        _empty(driver)
        Neo4jLens(driver, batch_size=7).apply(rows, dataset_id="a", create=create)
        dumps.append(conform.canonical(Neo4jLens(driver).read(dataset_id="a")))

    assert dumps[0] == dumps[1] == conform.canonical(stream)


def test_the_marker_is_no_ddi_node_and_a_purge_drops_it_first(
    lens: Neo4jLens, driver: Driver
) -> None:
    lens.write([GraphChunk([_dataset("a"), _SEQUENCE])], dataset_id="a")
    marker = Marker(2, urn.KEY_SCHEME, datetime(2026, 11, 7, 12, tzinfo=UTC))
    lens.move_marker("a", marker)
    lens.move_marker("b", marker)

    assert lens.marker("a") == marker
    assert [node.label for node in _nodes(list(lens.read())).values()] == ["Dataset", "Sequence"]
    assert not lens.empty()
    lens.purge("a")
    assert (lens.marker("a"), lens.marker("b")) == (None, marker)
    assert lens.empty()
