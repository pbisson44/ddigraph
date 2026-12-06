"""Tests for ``ddigraph.conform``: the canonical form, the diff, the readers and the CLI.

:func:`ddigraph.conform.run` reads each file through the lenses over the new
IR, and over the fixtures no lens differs from it: the offline lenses here,
and the ``neo4j`` lens on a live server.

``tests/fixtures/ir/{fixture}.json`` holds the canonical form of each
``tests/fixtures/*.xml``, read from that folder so its provenance names the
file the same way everywhere. They pin the IR's shape. After a change that
conform shows is the intended one, regenerate them with:

    REGEN=1 python -m pytest tests/test_conform.py -k snapshot

and review the diff in the same commit as the change that caused it.

The live tests need ``DOCS_NEO4J_URI`` (``DOCS_NEO4J_AUTH`` gives
``user/password``, default ``neo4j/password``) and delete every node on
that server; those of the ``postgres`` lens need ``DOCS_POSTGRES_URI``, and
drop the SQL lens's tables in that database.
"""

from __future__ import annotations

import copy
import importlib
import json
import os
import random
import shutil
import subprocess
import sys
import types
from collections.abc import Iterable
from pathlib import Path
from typing import Any, ClassVar

import msgspec
import pytest
from hypothesis import given, settings, strategies as st
from pydantic import SecretStr
from test_ir_engine import UnsupportedFlavorError, answer_as_lxml, fake_core

import ddigraph
from ddigraph import conform, ir
from ddigraph.config import Settings
from ddigraph.conform import Canonical, Difference, canonical, diff, run
from ddigraph.conform.__main__ import counts, main, not_checked
from ddigraph.ir.model import (
    Conflict,
    GraphChunk,
    Node,
    ParseReport,
    Provenance,
    Relationship,
    Text,
)
from ddigraph.lens import WriteResult
from ddigraph.lens.memory import MemoryLens
from ddigraph.urn import Identity, Scoped, Urn

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CDI = FIXTURES / "cdi_sample.xml"
CDI11 = FIXTURES / "experimental" / "cdi11" / "cdi11_records.xml"
#: A DDI-CDI file with a reference that ``resolve="fail"`` refuses.
CDI_UNRESOLVED = FIXTURES / "ir_cdi_valid.xml"
IR_SNAPSHOTS = FIXTURES / "ir"

#: For the tests that count the lenses a run takes when given none, with the
#: pandas lens made to miss: the others it takes must be installed.
needs_lens_libraries = pytest.mark.skipif(
    not all(conform._installed(lens) for lens in ("rdf", "networkx", "oxigraph", "duckdb")),
    reason="needs the rdf, networkx, oxigraph and duckdb extras",
)

#: Every fixture conform reads in ``tests/fixtures``, the experimental ones included.
CORPUS = {path.relative_to(FIXTURES).as_posix() for path in FIXTURES.rglob("*.xml")}

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
_POSTGRES_URI = os.environ.get("DOCS_POSTGRES_URI")

#: The lenses that need no server.
_OFFLINE = ["ir", "rdf", "networkx", "pandas", "oxigraph", "duckdb"]

#: Hypothesis's ci profile, unless HYPOTHESIS_PROFILE names another.
PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


def _node(key: str, label: str = "Variable", **properties: object) -> Node:
    return Node(
        key=key,
        label=label,
        identity=Scoped(dataset="d", local_id=key),
        properties=properties,  # type: ignore[arg-type]
    )


def _rel(start: str, end: str, type_: str = "R", ordinal: int | None = None) -> Relationship:
    return Relationship(type=type_, start=start, end=end, ordinal=ordinal)


def _form(nodes: list[Node] = [], relationships: list[Relationship] = []) -> Canonical:  # noqa: B006
    return canonical([GraphChunk(nodes=list(nodes), relationships=list(relationships))])


# --- canonical ------------------------------------------------------------------------------


def test_canonical_sorts_nodes_by_key_and_edges_by_identity() -> None:
    form = _form(
        [_node("b"), _node("a")],
        [_rel("b", "a", ordinal=1), _rel("b", "a", ordinal=0), _rel("a", "b", "S"), _rel("b", "a")],
    )

    assert [node.key for node in form.nodes] == ["a", "b"]
    assert [(r.start, r.type, r.end, r.ordinal) for r in form.relationships] == [
        ("a", "S", "b", None),
        ("b", "R", "a", None),
        ("b", "R", "a", 0),
        ("b", "R", "a", 1),
    ]


def test_canonical_keeps_a_repeated_node_or_edge_once() -> None:
    """The old Codebook stream sends its Dataset node in every chunk."""
    chunks = [
        GraphChunk(nodes=[_node("d", "Dataset", id="d")], relationships=[_rel("v", "d")]),
        GraphChunk(
            nodes=[_node("d", "Dataset", id="d"), _node("v")], relationships=[_rel("v", "d")]
        ),
    ]

    form = canonical(chunks)

    assert [node.key for node in form.nodes] == ["d", "v"]
    assert len(form.relationships) == 1


def test_canonical_refuses_two_different_nodes_with_one_key() -> None:
    with pytest.raises(ValueError, match="two different versions of node 'a'"):
        _form([_node("a", name="x"), _node("a", name="y")])


def test_canonical_refuses_one_and_one_point_zero_under_one_key() -> None:
    """Content is compared with types, as diff compares it."""
    with pytest.raises(ValueError, match="node 'a'"):
        _form([_node("a", count=1), _node("a", count=1.0)])


def test_canonical_refuses_two_different_edges_with_one_identity() -> None:
    first = _rel("a", "b")
    second = Relationship(type="R", start="a", end="b", resolution="exact")
    with pytest.raises(ValueError, match=r"relationship \(a\)-\[:R\]->\(b\)"):
        _form([], [first, second])


def test_canonical_sorts_property_names_but_not_list_values() -> None:
    form = _form([_node("a", zeta=["z", "a"], alpha=1)])

    properties = form.nodes[0].properties
    assert list(properties) == ["alpha", "zeta"]
    assert properties["zeta"] == ["z", "a"]


def test_canonical_does_not_change_its_input() -> None:
    node = _node("a", zeta=1, alpha=2)
    _form([node])
    assert list(node.properties) == ["zeta", "alpha"]


# A small graph with unique node keys and unique edge identities: a valid IR stream.
# Every text has an explicit alphabet: text over all of Unicode makes Hypothesis build
# its character table first, which a fresh checkout's health check reports as too slow.
_names = st.text("abcxyz_", min_size=1, max_size=3)
_texts = st.text("ab é:|", max_size=3)
_scalars = st.one_of(
    _texts,
    st.integers(-2, 2),
    st.floats(allow_nan=False, width=32),
    st.booleans(),
    st.builds(Text, _texts, st.none() | st.sampled_from(["en", "fr"])),
)
_properties = st.dictionaries(_names, _scalars | st.lists(_scalars, min_size=1, max_size=3))
_provenance = st.none() | st.builds(
    Provenance, st.sampled_from(["a.xml", "b.xml"]), st.just("codebook"), st.none() | st.integers(1)
)


def _identities(key: str) -> list[Identity]:
    return [Scoped("d", key), Urn("ag", key, "1")]


@st.composite
def _graphs(draw: st.DrawFn) -> tuple[list[Node], list[Relationship]]:
    keys = draw(st.lists(st.text("0123456789abcdef", min_size=1, max_size=3), unique=True))
    nodes = [
        Node(
            key=key,
            label=draw(st.sampled_from(["A", "B"])),
            identity=draw(st.sampled_from(_identities(key))),
            properties=draw(_properties),
            provenance=draw(_provenance),
            unresolved=draw(st.none() | st.just("not in file")),
        )
        for key in keys
    ]
    ends = st.sampled_from(keys) if keys else st.just("x")
    edges = draw(
        st.lists(
            st.tuples(ends, st.sampled_from(["R", "S"]), ends, st.none() | st.integers(0, 2)),
            unique=True,
            max_size=10,
        )
    )
    relationships = [
        Relationship(
            type=type_,
            start=start,
            end=end,
            ordinal=ordinal,
            properties=draw(_properties),
            resolution=draw(st.none() | st.just("exact")),
        )
        for start, type_, end, ordinal in edges
    ]
    return nodes, relationships


def _reshuffled(
    nodes: list[Node], relationships: list[Relationship], rng: random.Random
) -> list[GraphChunk]:
    """Shuffle a graph, repeat some of it, shuffle property order, and cut it into chunks."""
    items: list[Node | Relationship] = [*nodes, *relationships]
    items += [copy.copy(item) for item in rng.sample(items, len(items) // 3)]
    for item in items:
        item.properties = dict(rng.sample(list(item.properties.items()), len(item.properties)))
    rng.shuffle(items)
    chunks = [GraphChunk()]
    for item in items:
        if rng.random() < 0.3:
            chunks.append(GraphChunk())
        if isinstance(item, Node):
            chunks[-1].nodes.append(item)
        else:
            chunks[-1].relationships.append(item)
    return chunks


@PROFILE
@given(_graphs(), st.randoms(use_true_random=False))
def test_canonical_ignores_order_repeats_and_chunking(
    graph: tuple[list[Node], list[Relationship]], rng: random.Random
) -> None:
    nodes, relationships = graph
    once = canonical([GraphChunk(nodes=nodes, relationships=relationships)])

    again = canonical(_reshuffled(nodes, relationships, rng))

    assert again == once
    assert msgspec.json.encode(again) == msgspec.json.encode(once)


@PROFILE
@given(_graphs(), st.randoms(use_true_random=False))
def test_diff_of_a_reshuffled_graph_is_empty(
    graph: tuple[list[Node], list[Relationship]], rng: random.Random
) -> None:
    nodes, relationships = graph
    once = canonical([GraphChunk(nodes=nodes, relationships=relationships)])
    assert diff(once, canonical(_reshuffled(nodes, relationships, rng))) == []


@PROFILE
@given(_graphs(), st.data())
def test_diff_finds_a_node_and_an_edge_taken_out(
    graph: tuple[list[Node], list[Relationship]], data: st.DataObject
) -> None:
    nodes, relationships = graph
    full = _form(nodes, relationships)
    node = data.draw(st.sampled_from(nodes)) if nodes else None
    edge = data.draw(st.sampled_from(relationships)) if relationships else None

    fewer = _form([n for n in nodes if n is not node], [r for r in relationships if r is not edge])

    found = diff(full, fewer)
    assert [d.kind for d in found] == (["missing_node"] if node else []) + (
        ["missing_relationship"] if edge else []
    )
    assert [d.kind for d in diff(fewer, full)] == (["extra_node"] if node else []) + (
        ["extra_relationship"] if edge else []
    )


# --- diff -----------------------------------------------------------------------------------


def test_diff_reports_each_kind_sorted() -> None:
    expected = _form(
        [_node("a", name="x"), _node("b"), _node("gone")],
        [_rel("a", "b"), _rel("a", "gone"), Relationship(type="R", start="b", end="a")],
    )
    actual = _form(
        [_node("a", name="y"), _node("b"), _node("new")],
        [
            _rel("a", "b"),
            _rel("a", "new"),
            Relationship(type="R", start="b", end="a", properties={"weight": 2}),
        ],
    )

    assert diff(expected, actual) == [
        Difference("missing_node", "gone", "a Variable node"),
        Difference("extra_node", "new", "a Variable node"),
        Difference("node_property", "a", "property 'name': expected 'x', got 'y'"),
        Difference("missing_relationship", "(a)-[:R]->(gone)", "not read back"),
        Difference("extra_relationship", "(a)-[:R]->(new)", "not expected"),
        Difference(
            "relationship_property", "(b)-[:R]->(a)", "property 'weight': expected nothing, got 2"
        ),
    ]


def test_diff_sorts_by_kind_then_key() -> None:
    keys = [f"k{number:02d}" for number in range(20)]
    random.Random(7).shuffle(keys)

    found = diff(_form([_node(key) for key in keys]), _form([_node("x")]))

    assert [d.key for d in found] == [*sorted(keys), "x"]
    assert [d.kind for d in found] == ["missing_node"] * 20 + ["extra_node"]


def test_diff_of_equal_forms_is_empty() -> None:
    form = _form([_node("a", name="x")], [_rel("a", "a")])
    assert diff(form, form) == []


def test_diff_reports_a_property_on_one_side_only() -> None:
    found = diff(_form([_node("a", variable_id="v1")]), _form([_node("a", id="v1")]))
    assert [d.detail for d in found] == [
        "property 'id': expected nothing, got 'v1'",
        "property 'variable_id': expected 'v1', got nothing",
    ]


@pytest.mark.parametrize(("want", "got"), [(1, 1.0), (1, True), ([1], [1.0]), ("1", 1)])
def test_diff_compares_values_with_their_types(want: object, got: object) -> None:
    found = diff(_form([_node("a", n=want)]), _form([_node("a", n=got)]))
    assert [d.kind for d in found] == ["node_property"]


@pytest.mark.parametrize("value", [float("nan"), 2**70, -(2**70), [float("nan")]])
def test_diff_finds_a_value_equal_to_itself(value: object) -> None:
    form = _form([_node("a", n=value)])
    assert diff(form, _form([_node("a", n=value)])) == []


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_diff_tells_a_special_float_from_no_value(value: float) -> None:
    found = diff(_form([_node("a", n=value)]), _form([_node("a")]))
    assert [d.kind for d in found] == ["node_property"]


def test_diff_compares_language_tags() -> None:
    found = diff(_form([_node("a", title=Text("x", "en"))]), _form([_node("a", title=Text("x"))]))
    assert [d.kind for d in found] == ["node_property"]


def test_diff_reports_node_fields_apart_from_properties() -> None:
    want = Node(key="a", label="A", identity=Scoped("d", "a"))
    got = Node(
        key="a",
        label="B",
        identity=Scoped("e", "a"),
        provenance=Provenance("f.xml", "cdi"),
        unresolved="not in file",
    )

    found = diff(_form([want]), _form([got]))

    assert {d.kind for d in found} == {"node_property"}
    assert [d.detail.split(":")[0] for d in found] == [
        "identity",
        "label",
        "provenance",
        "unresolved",
    ]


def test_diff_reports_a_changed_resolution() -> None:
    found = diff(
        _form([], [_rel("a", "b")]),
        _form([], [Relationship(type="R", start="a", end="b", resolution="exact")]),
    )
    assert found == [
        Difference(
            "relationship_property", "(a)-[:R]->(b)", "resolution: expected None, got 'exact'"
        )
    ]


def test_diff_treats_another_ordinal_as_another_edge() -> None:
    found = diff(_form([], [_rel("a", "b", ordinal=0)]), _form([], [_rel("a", "b", ordinal=1)]))
    assert found == [
        Difference("missing_relationship", "(a)-[:R #0]->(b)", "not read back"),
        Difference("extra_relationship", "(a)-[:R #1]->(b)", "not expected"),
    ]


def _live_settings() -> Settings:
    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    return Settings(
        neo4j_uri=_LIVE_URI or "",
        neo4j_user=user,
        neo4j_password=SecretStr(password),
        dry_run=True,
    )


# --- the reference and the lenses ----------------------------------------------------------


def test_the_reference_is_the_ir_of_the_file_in_one_chunk() -> None:
    chunks = list(conform._reference(CODEBOOK))

    assert len(chunks) == 1
    assert chunks[0].nodes[0].properties["dataset_id"] == "codebook_sample"
    assert canonical(chunks) == canonical(ir.parse(CODEBOOK, dataset_id="codebook_sample"))


class _Recording(MemoryLens):
    """A memory lens that records each lens made and the chunks it was written."""

    made: ClassVar[list[_Recording]] = []

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__()
        self.args, self.kwargs, self.sizes, self.datasets = args, kwargs, list[int](), list[str]()
        _Recording.made.append(self)

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        stream = list(chunks)
        self.sizes += [len(chunk.nodes) for chunk in stream]
        self.datasets.append(dataset_id)
        return super().write(stream, dataset_id=dataset_id, dry_run=dry_run)

    def ddl(self) -> list[str]:
        return ["CREATE CONSTRAINT made_up IF NOT EXISTS FOR (n:X) REQUIRE n.key IS UNIQUE"]


@pytest.fixture
def recording(monkeypatch: pytest.MonkeyPatch) -> list[_Recording]:
    made: list[_Recording] = []
    monkeypatch.setattr(_Recording, "made", made)
    return made


@pytest.mark.parametrize(
    ("lens", "where"),
    [
        ("ir", "ddigraph.conform.MemoryLens"),
        ("networkx", "ddigraph.lens.networkx.NetworkXLens"),
        ("pandas", "ddigraph.lens.pandas.PandasLens"),
        ("oxigraph", "ddigraph.lens.oxigraph.OxigraphLens"),
    ],
)
def test_each_lens_is_a_fresh_one_written_at_the_lens_chunk_size(
    lens: str,
    where: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    recording: list[_Recording],
) -> None:
    for library in conform._EXTRA_LIBRARIES.get(lens, ()):
        pytest.importorskip(library)
    monkeypatch.setattr(where, _Recording)

    results = run(_corpus(tmp_path, CODEBOOK, LIFECYCLE), lenses=[lens])

    assert all(differences == [] for differences in results.values())
    assert [made.datasets for made in recording] == [["codebook_sample"], ["fragment_instance"]]
    assert max(size for made in recording for size in made.sizes) == conform.IR_LENS_CHUNK_SIZE


def test_the_rdf_lens_reads_back_through_a_turtle_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rdflib = pytest.importorskip("rdflib")
    parsed: list[str] = []
    parse = rdflib.Graph.parse

    def parse_turtle(graph: Any, *, data: str, format: str) -> Any:
        parsed.append(format)
        parse(graph, data=data, format=format)
        # Drop every rdfs:label, to show the read sees only the graph the file gave.
        return graph.remove((None, rdflib.RDFS.label, None))

    monkeypatch.setattr(rdflib.Graph, "parse", parse_turtle)

    results = run(_corpus(tmp_path, LIFECYCLE), lenses=["rdf"])

    assert parsed == ["turtle"]
    # Instrument, Sequence and QuestionItem; CodeList and Category take skos:prefLabel.
    assert counts(results["nested/fragment_instance.xml -> rdf"]) == {"node_property": 3}


def test_generated_cdi_documents_are_read_in_the_xsd_dialect(tmp_path: Path) -> None:
    (tmp_path / "drawn").mkdir()
    (tmp_path / "corpus").mkdir()
    files = conform._generated(3, tmp_path / "drawn")
    cdi = conform._reference(files["generated/cdi-0001.xml"])

    labels = {node.label for chunk in cdi for node in chunk.nodes}

    assert "Dataset" in labels
    assert any(label.startswith("CDI") for label in labels)
    results = run(tmp_path / "corpus", lenses=["ir"], generated=3)
    assert results == {f"{name} -> ir": [] for name in files}


class _Driver:
    """Records the queries the ``neo4j`` reader runs."""

    def __init__(self, uri: str, auth: tuple[str, str]) -> None:
        self.uri, self.auth, self.queries = uri, auth, list[tuple[str, object]]()

    def __enter__(self) -> _Driver:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute_query(self, query: str, **options: object) -> None:
        self.queries.append((query, options.get("database_")))


def test_the_neo4j_lens_empties_the_database_runs_its_ddl_and_reads_the_dataset(
    monkeypatch: pytest.MonkeyPatch, recording: list[_Recording]
) -> None:
    import neo4j

    drivers: list[_Driver] = []

    def driver(uri: str, auth: tuple[str, str]) -> _Driver:
        drivers.append(_Driver(uri, auth))
        return drivers[-1]

    monkeypatch.setattr(neo4j.GraphDatabase, "driver", driver)
    module = types.ModuleType("ddigraph.lens.neo4j")
    module.Neo4jLens = _Recording  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ddigraph.lens.neo4j", module)
    settings = Settings(
        neo4j_uri="bolt://example:7687",
        neo4j_user="u",
        neo4j_password=SecretStr("p"),
        neo4j_database="graph",
    )

    chunks = conform._read_neo4j(LIFECYCLE, settings=settings)

    [used] = drivers
    assert (used.uri, used.auth) == ("bolt://example:7687", ("u", "p"))
    [lens] = recording
    assert used.queries == [
        ("MATCH (n) DETACH DELETE n", "graph"),
        (lens.ddl()[0], "graph"),
    ]
    assert (lens.args, lens.kwargs) == ((used,), {"database": "graph"})
    assert lens.datasets == ["fragment_instance"]
    assert diff(canonical(conform._reference(LIFECYCLE)), canonical(chunks)) == []


@pytest.mark.live
@pytest.mark.skipif(not _LIVE_URI, reason="set DOCS_NEO4J_URI to check the Neo4j lens")
def test_the_neo4j_lens_reads_a_load_back_from_an_emptied_database() -> None:
    from neo4j import GraphDatabase

    settings = _live_settings()
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        driver.execute_query("CREATE (:ConformLeftover {id: 'old'})")
        chunks = conform._read_neo4j(LIFECYCLE, settings=settings)
        records, _summary, _keys = driver.execute_query(
            "MATCH (n:ConformLeftover) RETURN count(n) AS n"
        )

    assert records[0]["n"] == 0
    assert diff(canonical(conform._reference(LIFECYCLE)), canonical(chunks)) == []


# --- no lens differs over the fixtures -----------------------------------------------------


def _checked(results: dict[str, list[Difference]]) -> set[str]:
    """Return the files a run checked, and fail on its first difference."""
    differing = {name: found for name, found in results.items() if found}
    assert not differing, f"{len(differing)} checks differ, first {next(iter(differing.items()))}"
    return {name.split(" -> ")[0] for name in results}


def test_no_offline_lens_differs_from_the_ir_over_the_fixtures() -> None:
    for library in ("rdflib", "networkx", "pandas", "pyoxigraph", "duckdb"):
        pytest.importorskip(library)

    results = run(FIXTURES, lenses=_OFFLINE, generated=6)

    assert "experimental/cdi11/cdi11_records.xml" in CORPUS
    assert _checked(results) - CORPUS == {
        f"generated/{flavor}-000{number}.xml"
        for flavor in ("codebook", "lifecycle", "cdi")
        for number in (1, 2)
    }
    assert len(results) == (len(CORPUS) + 6) * len(_OFFLINE)


@pytest.mark.live
@pytest.mark.skipif(not _LIVE_URI, reason="set DOCS_NEO4J_URI to check the Neo4j lens")
def test_the_neo4j_lens_does_not_differ_from_the_ir_over_the_fixtures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _live_settings()
    monkeypatch.setenv("DDIGRAPH_NEO4J_URI", settings.neo4j_uri)
    monkeypatch.setenv("DDIGRAPH_NEO4J_USER", settings.neo4j_user)
    monkeypatch.setenv("DDIGRAPH_NEO4J_PASSWORD", settings.neo4j_password.get_secret_value())

    results = run(FIXTURES, lenses=["neo4j"])

    assert _checked(results) == CORPUS


# --- the IR snapshots ------------------------------------------------------------------------


def _snapshot(name: str) -> bytes:
    """Return the canonical form of a fixture in the current folder, as its snapshot holds it."""
    form = canonical(ir.parse(Path(name), dataset_id=Path(name).stem))
    return msgspec.json.format(msgspec.json.encode(form), indent=2) + b"\n"


@pytest.mark.parametrize(
    "path", sorted(FIXTURES.glob("*.xml")), ids=lambda path: f"snapshot-{path.name}"
)
def test_each_fixture_reads_as_its_ir_snapshot(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(FIXTURES)
    actual = _snapshot(path.name)
    snapshot = IR_SNAPSHOTS / f"{path.stem}.json"

    if os.environ.get("REGEN"):
        IR_SNAPSHOTS.mkdir(exist_ok=True)
        snapshot.write_bytes(actual)
        pytest.skip(f"regenerated {snapshot.name}")

    assert snapshot.exists(), "run REGEN=1 python -m pytest tests/test_conform.py -k snapshot"
    assert actual == snapshot.read_bytes()


def test_each_ir_snapshot_is_of_a_fixture() -> None:
    snapshots = sorted(path.stem for path in IR_SNAPSHOTS.glob("*.json"))
    assert snapshots == sorted(path.stem for path in FIXTURES.glob("*.xml"))


def test_an_ir_snapshot_reads_back_as_its_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(FIXTURES)
    snapshot = (IR_SNAPSHOTS / "codebook_sample.json").read_bytes()

    form = msgspec.json.decode(snapshot, type=Canonical)

    assert diff(canonical(ir.parse(CODEBOOK.name, dataset_id="codebook_sample")), form) == []
    [dataset] = [node for node in form.nodes if node.label == "Dataset"]
    assert dataset.provenance == Provenance("codebook_sample.xml", "codebook")


# --- run and the command line ---------------------------------------------------------------


def _corpus(tmp_path: Path, *paths: Path) -> Path:
    corpus = tmp_path / "corpus"
    (corpus / "nested").mkdir(parents=True)
    for path in paths:
        shutil.copy(path, corpus / "nested" / path.name)
    (corpus / "notes.txt").write_text("not DDI", encoding="utf-8")
    return corpus


def test_run_checks_each_file_against_each_named_lens(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, CODEBOOK, CDI)

    results = run(corpus, lenses=["ir", "ir"])

    assert results == {"nested/cdi_sample.xml -> ir": [], "nested/codebook_sample.xml -> ir": []}


@needs_lens_libraries
def test_run_defaults_to_every_installed_lens_but_neo4j(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(conform._EXTRA_LIBRARIES, "pandas", ("no_such_library_for_conform",))

    results = run(_corpus(tmp_path, CDI))

    expected = ["ir", "rdf", "networkx", "oxigraph", "duckdb"]
    assert [name.split(" -> ")[1] for name in results] == expected
    assert conform.default_lenses() == expected


@pytest.mark.parametrize(
    ("lens", "library"),
    [
        ("rdf", "rdflib"),
        ("networkx", "networkx"),
        ("pandas", "pandas"),
        ("oxigraph", "pyoxigraph"),
        ("duckdb", "duckdb"),
    ],
)
def test_a_lens_whose_library_is_missing_is_no_default(
    monkeypatch: pytest.MonkeyPatch, lens: str, library: str
) -> None:
    find_spec = importlib.util.find_spec

    def missing(name: str, *args: Any) -> Any:
        return None if name == library else find_spec(name, *args)

    monkeypatch.setattr(importlib.util, "find_spec", missing)

    assert lens not in conform.default_lenses()
    assert "ir" in conform.default_lenses()


def test_the_oxigraph_lens_is_left_out_without_rdflib(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("pyoxigraph")
    monkeypatch.setitem(sys.modules, "rdflib", None)

    assert "oxigraph" not in conform.default_lenses()
    assert "oxigraph (no oxigraph extra)" in (not_checked() or "")


def test_a_file_in_a_folder_named_for_an_experimental_flavor_is_read_as_it(
    tmp_path: Path,
) -> None:
    """DDI-CDI 1.1 keeps the 1.0 namespace: only its folder says a file is 1.1.

    The nearest folder that names a flavor wins.
    """
    corpus = tmp_path / "corpus"
    folders = ("cdi11", "deep/cdi11/er", "lifecycle4/cdi11", "cdi11/lifecycle4", "lifecycle")
    for folder in folders:
        (corpus / folder).mkdir(parents=True)
        shutil.copy(CDI11, corpus / folder / CDI11.name)

    results = run(corpus, lenses=["ir", "rdf"])

    assert {name: counts(found) for name, found in results.items()} == {
        "cdi11/cdi11_records.xml -> ir": {},
        "cdi11/cdi11_records.xml -> rdf": {},
        "deep/cdi11/er/cdi11_records.xml -> ir": {},
        "deep/cdi11/er/cdi11_records.xml -> rdf": {},
        "lifecycle4/cdi11/cdi11_records.xml -> ir": {},
        "lifecycle4/cdi11/cdi11_records.xml -> rdf": {},
        # Read as DDI-Lifecycle 4.0, whose files hold an ItemContainer.
        "cdi11/lifecycle4/cdi11_records.xml -> reference": {"lens_error": 1},
        # Read as DDI-CDI 1.0, which has no LogicalRecordRepository.
        "lifecycle/cdi11_records.xml -> reference": {"lens_error": 1},
    }
    # The corpus folder's own name counts too.
    assert run(corpus / "lifecycle4" / "cdi11", lenses=["ir"]) == {"cdi11_records.xml -> ir": []}


def test_the_neo4j_reader_reads_a_file_as_its_folder_says(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, recording: list[_Recording]
) -> None:
    import neo4j

    monkeypatch.setattr(neo4j.GraphDatabase, "driver", _Driver)
    module = types.ModuleType("ddigraph.lens.neo4j")
    module.Neo4jLens = _Recording  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ddigraph.lens.neo4j", module)
    (tmp_path / "cdi11").mkdir()
    shutil.copy(CDI11, tmp_path / "cdi11" / CDI11.name)

    assert run(tmp_path, lenses=["neo4j"]) == {"cdi11/cdi11_records.xml -> neo4j": []}
    [lens] = recording
    nodes = [node for chunk in lens.read() for node in chunk.nodes]
    assert {node.provenance.flavor for node in nodes if node.provenance} == {"cdi11"}


def test_run_refuses_an_unknown_lens(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown lens gremlin"):
        run(tmp_path, lenses=["gremlin"])


def test_run_needs_a_folder(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must be a folder"):
        run(tmp_path / "missing", lenses=["ir"])


def test_run_records_a_failing_lens_and_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(path: Path, flavor: str | None) -> list[GraphChunk]:
        raise OSError(f"cannot write {path.name}")

    monkeypatch.setattr(conform, "_read_rdf", broken)

    results = run(_corpus(tmp_path, CDI, LIFECYCLE), lenses=["rdf", "ir"])

    assert results["nested/cdi_sample.xml -> rdf"] == [
        Difference("lens_error", "rdf", "OSError: cannot write cdi_sample.xml")
    ]
    assert results["nested/fragment_instance.xml -> rdf"][0].kind == "lens_error"
    assert results["nested/fragment_instance.xml -> ir"] == []


def test_run_records_a_file_the_reference_cannot_read_and_goes_on(tmp_path: Path) -> None:
    """One stray *.xml file used to stop the whole run."""
    corpus = _corpus(tmp_path, CDI)
    (corpus / "stray.xml").write_text("<html><body/></html>", encoding="utf-8")

    results = run(corpus, lenses=["ir"])

    [error] = results["stray.xml -> reference"]
    assert (error.kind, error.key) == ("lens_error", "reference")
    assert "stray.xml -> ir" not in results
    assert results["nested/cdi_sample.xml -> ir"] == []


def test_run_adds_generated_documents_flavor_by_flavor(tmp_path: Path) -> None:
    results = run(tmp_path, lenses=["ir"], generated=4)

    assert list(results) == [
        "generated/codebook-0001.xml -> ir",
        "generated/codebook-0002.xml -> ir",
        "generated/lifecycle-0001.xml -> ir",
        "generated/cdi-0001.xml -> ir",
    ]


def test_run_with_one_generated_document_draws_a_codebook(tmp_path: Path) -> None:
    assert list(run(tmp_path, lenses=["ir"], generated=1)) == ["generated/codebook-0001.xml -> ir"]


def test_generated_documents_are_the_same_every_run(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()

    first = conform._generated(9, tmp_path / "a")
    second = conform._generated(9, tmp_path / "b")

    texts = [path.read_text(encoding="utf-8") for path in first.values()]
    assert [path.read_text(encoding="utf-8") for path in second.values()] == texts
    assert len(set(texts)) > 3
    assert [path.name for path in second.values()][::3] == [
        "codebook-0001.xml",
        "lifecycle-0001.xml",
        "cdi-0001.xml",
    ]


#: A module of short literals, which Hypothesis would mix into what it draws.
_LITERALS = (
    "LITERALS = ("
    + ", ".join(repr(text) for text in ("a", "b", "x", "id", "ab", "fr", "en", "0", "1", "-", ":"))
    + ", "
    + ", ".join(str(number) for number in range(-3, 40))
    + ")\n"
)


def test_generated_documents_do_not_change_with_the_source_tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hypothesis import Phase, settings
    from hypothesis.internal.conjecture import providers

    import ddigraph.testing

    def texts(folder: str) -> list[str]:
        files = conform._generated(30, tmp_path / folder)
        return [path.read_text(encoding="utf-8") for path in files.values()]

    @settings(max_examples=30, database=None, derandomize=True, phases=[Phase.generate])
    @given(ddigraph.testing.codebooks())
    def fill_the_constant_cache(document: str) -> None:
        pass

    for folder in ("a", "b", "literals"):
        (tmp_path / folder).mkdir()
    before = texts("a")
    (tmp_path / "literals" / "conform_scratch_literals.py").write_text(_LITERALS, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path / "literals"))
    original = providers._get_local_constants
    try:
        importlib.import_module("conform_scratch_literals")
        fill_the_constant_cache()
        after = texts("b")
    finally:
        sys.modules.pop("conform_scratch_literals", None)

    assert after == before
    assert providers._get_local_constants is original
    assert not providers.CONSTANTS_CACHE.cache


def test_generated_documents_need_the_private_hypothesis_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hypothesis.internal.conjecture import providers

    monkeypatch.delattr(providers, "_get_local_constants")
    with pytest.raises(RuntimeError, match="cannot draw the same documents every run"):
        conform._generated(1, tmp_path)


def test_run_without_the_testing_strategies_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import ddigraph.testing

    monkeypatch.delattr(ddigraph.testing, "cdi_wrappers")
    with pytest.raises(RuntimeError, match=r"needs the strategies in ddigraph\.testing"):
        run(tmp_path, lenses=["ir"], generated=1)


def test_run_without_generated_documents_needs_no_testing_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "ddigraph.testing", None)
    corpus = _corpus(tmp_path, CDI)

    assert run(corpus, lenses=["ir"]) == {"nested/cdi_sample.xml -> ir": []}


def test_run_without_hypothesis_says_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(ddigraph, "testing", raising=False)
    monkeypatch.setitem(sys.modules, "ddigraph.testing", None)
    with pytest.raises(RuntimeError, match=r"needs the strategies in ddigraph\.testing"):
        run(tmp_path, lenses=["ir"], generated=1)


def test_counts_lists_kinds_in_report_order() -> None:
    found = [
        Difference("lens_error", "rdf", "boom"),
        Difference("extra_node", "b", ""),
        Difference("missing_node", "a", ""),
        Difference("extra_node", "c", ""),
    ]
    assert list(counts(found).items()) == [
        ("missing_node", 1),
        ("extra_node", 2),
        ("lens_error", 1),
    ]


def test_main_prints_counts_and_exits_1_on_differences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def without_edges_or_a_dataset(path: Path, flavor: str | None) -> list[GraphChunk]:
        nodes = [node for chunk in conform._reference(path, flavor) for node in chunk.nodes]
        return [GraphChunk(nodes=[node for node in nodes if node.label != "Dataset"])]

    monkeypatch.setattr(conform, "_read_ir", without_edges_or_a_dataset)
    code = main(["run", "--corpus", str(_corpus(tmp_path, CDI, LIFECYCLE)), "--lens", "ir"])

    assert code == 1
    assert capsys.readouterr().out.splitlines() == [
        "nested/cdi_sample.xml -> ir: 4 differences (missing_node 1, missing_relationship 3)",
        "nested/fragment_instance.xml -> ir: 7 differences (missing_node 1, "
        "missing_relationship 6)",
        "Total: 11 differences in 2 checks",
    ]


def test_main_prints_json_and_exits_0_without_differences(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("networkx")
    corpus = _corpus(tmp_path, CDI)

    code = main(["run", "--corpus", str(corpus), "--lens", "ir", "--lens", "networkx", "--json"])

    assert code == 0
    assert json.loads(capsys.readouterr().out) == {
        "nested/cdi_sample.xml -> ir": {},
        "nested/cdi_sample.xml -> networkx": {},
    }


def test_main_takes_several_lenses_after_one_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("networkx")
    corpus = _corpus(tmp_path, CDI)

    assert main(["run", "--lens", "networkx", "ir", "--corpus", str(corpus), "--json"]) == 0
    assert list(json.loads(capsys.readouterr().out)) == [
        "nested/cdi_sample.xml -> networkx",
        "nested/cdi_sample.xml -> ir",
    ]


@needs_lens_libraries
def test_main_without_lenses_says_which_it_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(conform._EXTRA_LIBRARIES, "pandas", ("no_such_library_for_conform",))
    corpus = _corpus(tmp_path, CDI)

    note = (
        "Not checked: neo4j (name it with --lens neo4j), pandas (no pandas extra), "
        "postgres (name it with --lens postgres)"
    )
    assert main(["run", "--corpus", str(corpus)]) == 0
    assert capsys.readouterr().out.splitlines()[-2:] == ["Total: 0 differences in 5 checks", note]

    assert main(["run", "--corpus", str(corpus), "--json"]) == 0
    printed = capsys.readouterr()
    assert list(json.loads(printed.out)) == [
        "nested/cdi_sample.xml -> ir",
        "nested/cdi_sample.xml -> rdf",
        "nested/cdi_sample.xml -> networkx",
        "nested/cdi_sample.xml -> oxigraph",
        "nested/cdi_sample.xml -> duckdb",
    ]
    assert printed.err == note + "\n"


@pytest.mark.skipif(
    not all(conform._installed(lens) for lens in conform.LENSES),
    reason="needs every lens's library: the rdf, networkx, pandas, oxigraph, postgres and "
    "duckdb extras",
)
def test_not_checked_is_none_when_the_default_checks_every_lens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(conform, "_ONLY_BY_NAME", frozenset())

    assert conform.default_lenses() == list(conform.LENSES)
    assert not_checked() is None


def test_main_exits_2_when_the_run_cannot_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import ddigraph.testing

    monkeypatch.delattr(ddigraph.testing, "codebooks")

    assert main(["run", "--corpus", str(tmp_path), "--generated", "1"]) == 2
    assert "needs the strategies in ddigraph.testing" in capsys.readouterr().err
    assert main(["run", "--corpus", str(tmp_path / "missing")]) == 2


@pytest.mark.parametrize(
    "argv",
    [
        ["run"],
        ["run", "--corpus", ".", "--lens", "gremlin"],
        ["run", "--corpus", ".", "--generated", "-1"],
    ],
)
def test_main_rejects_bad_arguments(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        main(argv)
    assert raised.value.code == 2


# --- the SQL lens: postgres on a server, duckdb in memory ---------------------------------------


def test_the_postgres_lens_needs_a_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DDIGRAPH_POSTGRES_URI", raising=False)
    corpus = _corpus(tmp_path, CDI)

    with pytest.raises(ValueError, match="needs a PostgreSQL server: give --postgres-uri"):
        run(corpus, lenses=["postgres"])
    assert main(["run", "--corpus", str(corpus), "--lens", "postgres"]) == 2
    assert "or set DDIGRAPH_POSTGRES_URI" in capsys.readouterr().err
    assert "postgres" not in conform.default_lenses()


def test_the_postgres_server_comes_from_the_option_or_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DDIGRAPH_POSTGRES_URI", "postgresql://from-the-environment/db")

    assert conform.postgres_server(None) == "postgresql://from-the-environment/db"
    assert conform.postgres_server("postgresql://given/db") == "postgresql://given/db"


def test_main_passes_the_postgres_server_to_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []

    def record(*args: Any, **options: Any) -> dict[str, list[Difference]]:
        calls.append(options)
        return {}

    monkeypatch.setattr(conform.__main__, "run", record)

    assert main(["run", "--corpus", str(tmp_path), "--postgres-uri", "postgresql://x/y"]) == 0
    assert main(["run", "--corpus", str(tmp_path)]) == 0
    assert [call["postgres_uri"] for call in calls] == ["postgresql://x/y", None]


def test_a_postgres_lens_that_cannot_connect_is_a_lens_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(path: Path, *, uri: str, flavor: str | None = None) -> list[GraphChunk]:
        raise ConnectionError(f"no server at {uri}")

    monkeypatch.setattr(conform, "_read_postgres", refused)

    results = run(_corpus(tmp_path, CDI), lenses=["postgres"], postgres_uri="postgresql://x")

    assert results == {
        "nested/cdi_sample.xml -> postgres": [
            Difference("lens_error", "postgres", "ConnectionError: no server at postgresql://x")
        ]
    }


@pytest.mark.live
@pytest.mark.skipif(not _POSTGRES_URI, reason="set DOCS_POSTGRES_URI to check the postgres lens")
def test_the_postgres_lens_does_not_differ_from_the_ir_over_the_fixtures() -> None:
    import psycopg

    assert _POSTGRES_URI is not None
    with psycopg.connect(_POSTGRES_URI, autocommit=True) as connection:
        connection.execute("DROP TABLE IF EXISTS ddigraph_nodes")
        connection.execute("CREATE TABLE ddigraph_nodes (left_over text)")  # the run drops it

    results = run(FIXTURES, lenses=["postgres"], postgres_uri=_POSTGRES_URI)

    assert _checked(results) == CORPUS


def test_module_runs_as_a_script(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, CDI)

    source = Path(__file__).resolve().parents[1] / "src"
    done = subprocess.run(
        [sys.executable, "-m", "ddigraph.conform", "run", "--corpus", str(corpus), "--lens", "ir"],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(source)},
    )

    assert done.returncode == 0, done.stderr
    assert "nested/cdi_sample.xml -> ir: 0 differences" in done.stdout


# --- the rust engine against the lxml engine ---------------------------------------------------


def _reads_cdi(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
    """A fake rust engine that reads DDI-CDI as the lxml engine does, and no other flavor.

    It refuses the file of :func:`_broken`, as the real engine does.
    """
    if flavor != "cdi":
        raise UnsupportedFlavorError(f"the rust engine does not read {flavor} files yet")
    if Path(path).name == "broken.xml":
        raise ValueError(f"{path}:1: xmlParseEntityRef: no name")
    return answer_as_lxml(path, flavor, **options)


def _broken(corpus: Path) -> Path:
    """Write a DDI-CDI file with a bare ``&``, which lxml reads only by recovering."""
    text = CDI.read_text(encoding="utf-8").replace("Labour Force Concepts", "Labour & Force", 1)
    path = corpus / "broken.xml"
    path.write_text(text, encoding="utf-8")
    return path


def _decoded(path: str, flavor: str, **options: Any) -> tuple[list[GraphChunk], ParseReport]:
    """What the lxml engine gives, decoded, for a fake to change."""
    chunks, report = answer_as_lxml(path, flavor, **options)
    decoded = [msgspec.msgpack.decode(chunk, type=GraphChunk) for chunk in chunks]
    return decoded, msgspec.msgpack.decode(report, type=ParseReport)


def _encoded(chunks: list[GraphChunk], report: ParseReport) -> tuple[list[bytes], bytes]:
    return [msgspec.msgpack.encode(chunk) for chunk in chunks], msgspec.msgpack.encode(report)


def test_run_engine_checks_each_file_the_rust_engine_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A flavor the engine does not read is not checked, and a file lxml recovers is skipped."""
    calls = fake_core(monkeypatch, _reads_cdi)
    corpus = _corpus(tmp_path, CDI, CODEBOOK)
    _broken(corpus)

    found = conform.run_engine(corpus)

    assert found.differences == {"nested/cdi_sample.xml -> rust": []}
    assert found.not_checked == {
        "nested/codebook_sample.xml": "the rust engine does not read codebook files yet"
    }
    assert list(found.skipped) == ["broken.xml"]
    assert "xmlParseEntityRef" in found.skipped["broken.xml"]
    # Each file is read under every resolve mode, at every chunk size, until it is set aside.
    read = [(Path(call["path"]).name, call["resolve"], call["chunk_size"]) for call in calls]
    assert [each for each in read if each[0] == "cdi_sample.xml"] == [
        ("cdi_sample.xml", resolve, size)
        for resolve in ("exact", "latest-declared", "fail")
        for size in (conform.IR_LENS_CHUNK_SIZE, 200)
    ]
    assert [each for each in read if each[0] != "cdi_sample.xml"] == [
        ("broken.xml", "exact", 200),
        ("codebook_sample.xml", "exact", conform.IR_LENS_CHUNK_SIZE),
    ]


def test_run_engine_lists_each_difference_once_per_resolve_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def without_an_edge(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        chunks, report = _decoded(path, flavor, **options)
        dropped = next(chunk for chunk in chunks if chunk.relationships)
        dropped.relationships.pop(0)
        return _encoded(chunks, report)

    fake_core(monkeypatch, without_an_edge)

    [(name, found)] = conform.run_engine(_corpus(tmp_path, CDI)).differences.items()

    assert name == "nested/cdi_sample.xml -> rust"
    assert [(each.kind, each.detail) for each in found] == [
        ("missing_relationship", f"resolve {resolve}: not read back")
        for resolve in ("exact", "fail", "latest-declared")
    ]


def test_run_engine_finds_the_same_graph_in_other_chunks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def in_one_chunk(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        chunks, report = _decoded(path, flavor, **options)
        nodes = [node for chunk in chunks for node in chunk.nodes]
        relationships = [rel for chunk in chunks for rel in chunk.relationships]
        return _encoded([GraphChunk(nodes=nodes, relationships=relationships)], report)

    fake_core(monkeypatch, in_one_chunk)

    found = conform.run_engine(_corpus(tmp_path, CDI)).differences["nested/cdi_sample.xml -> rust"]

    # At 200 nodes a chunk, the whole file is one chunk for both engines.
    assert [(each.kind, each.key, each.detail) for each in found] == [
        (
            "chunk_order",
            "chunk 0",
            f"resolve {resolve}: at chunk size 1, the same graph in other chunks or another order",
        )
        for resolve in ("exact", "fail", "latest-declared")
    ]


def test_run_engine_keys_a_chunk_order_by_the_first_chunk_that_differs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def two_chunks_swapped(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        chunks, report = _decoded(path, flavor, **options)
        if len(chunks) > 3:  # at one node a chunk, chunks 2 and 3 swap their node
            chunks[2], chunks[3] = chunks[3], chunks[2]
        return _encoded(chunks, report)

    def one_more_chunk(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        chunks, report = _decoded(path, flavor, **options)
        return _encoded([*chunks, GraphChunk()], report)

    corpus = _corpus(tmp_path, CDI)
    fake_core(monkeypatch, two_chunks_swapped)
    found = conform.run_engine(corpus).differences["nested/cdi_sample.xml -> rust"]
    assert {(each.kind, each.key) for each in found} == {("chunk_order", "chunk 2")}

    # The lxml stream is a prefix of the rust one: the first chunk past its end differs.
    lengths = {
        len(list(ir.parse(CDI, dataset_id="cdi_sample", chunk_size=size)))
        for size in conform.ENGINE_CHUNK_SIZES
    }
    fake_core(monkeypatch, one_more_chunk)
    found = conform.run_engine(corpus).differences["nested/cdi_sample.xml -> rust"]
    assert {(each.kind, each.key) for each in found} == {
        ("chunk_order", f"chunk {length}") for length in lengths
    }
    assert len(lengths) == 2


def test_run_engine_compares_the_parse_reports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def one_more_reference(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        chunks, report = _decoded(path, flavor, **options)
        report.references += 1
        return _encoded(chunks, report)

    fake_core(monkeypatch, one_more_reference)

    found = conform.run_engine(_corpus(tmp_path, CDI)).differences["nested/cdi_sample.xml -> rust"]

    assert {(each.kind, each.key) for each in found} == {("parse_report", "references")}
    assert found[0].detail == "resolve exact: expected 3, got 4"
    assert len(found) == 3


def _another_conflict(report: ParseReport) -> None:
    report.conflicts.append(Conflict(key="k", label="Variable"))


def _one_more_resolved(report: ParseReport) -> None:
    report.resolved += 1


def _another_unresolved_reason(report: ParseReport) -> None:
    report.unresolved["another_reason"] = 1


def _one_more_reference(report: ParseReport) -> None:
    report.references += 1


#: A change to each field of a parse report.
_REPORT_CHANGES = {
    "conflicts": _another_conflict,
    "references": _one_more_reference,
    "resolved": _one_more_resolved,
    "unresolved": _another_unresolved_reason,
}


@pytest.mark.parametrize(
    "fields", [*([field] for field in _REPORT_CHANGES), list(_REPORT_CHANGES)], ids=str
)
def test_run_engine_compares_each_field_of_the_parse_reports(
    fields: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert sorted(_REPORT_CHANGES) == sorted(ParseReport.__struct_fields__)

    def changed(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        chunks, report = _decoded(path, flavor, **options)
        for field in fields:
            _REPORT_CHANGES[field](report)
        return _encoded(chunks, report)

    fake_core(monkeypatch, changed)

    found = conform.run_engine(_corpus(tmp_path, CDI)).differences["nested/cdi_sample.xml -> rust"]

    # One difference per field and resolve mode, though each is read at two chunk sizes.
    assert sorted((each.kind, each.key, each.detail.split(":")[0]) for each in found) == sorted(
        ("parse_report", field, f"resolve {resolve}")
        for field in fields
        for resolve in conform.ENGINE_RESOLVES
    )


def test_run_engine_needs_an_error_of_the_type_lxml_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``resolve="fail"`` refuses this file: the rust engine must refuse it too, as lxml does."""
    corpus = _corpus(tmp_path, CDI_UNRESOLVED)
    fake_core(monkeypatch)
    assert conform.run_engine(corpus).differences == {"nested/ir_cdi_valid.xml -> rust": []}

    def never_fails(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        return answer_as_lxml(path, flavor, **{**options, "resolve": "exact"})

    fake_core(monkeypatch, never_fails)
    [(kind, key, detail)] = [
        (each.kind, each.key, each.detail)
        for each in conform.run_engine(corpus).differences["nested/ir_cdi_valid.xml -> rust"]
        if each.kind == "lens_error"
    ]
    assert (kind, key) == ("lens_error", "rust")
    assert detail.startswith("resolve fail: expected ValueError: ")
    assert detail.endswith(", got chunks")

    def over_a_limit_when_it_fails(
        path: str, flavor: str, **options: Any
    ) -> tuple[list[bytes], bytes]:
        if options["resolve"] == "fail":
            raise ValueError("XMLLimitError: a text node is over 10 MB")
        return answer_as_lxml(path, flavor, **options)

    # XMLLimitError is a ValueError, but not the type of error lxml raises.
    fake_core(monkeypatch, over_a_limit_when_it_fails)
    [only] = conform.run_engine(corpus).differences["nested/ir_cdi_valid.xml -> rust"]
    assert (only.kind, only.key) == ("lens_error", "rust")
    assert only.detail.startswith("resolve fail: expected ValueError: ")
    assert only.detail.endswith(", got XMLLimitError: a text node is over 10 MB")

    def refuses(*_args: Any, **_options: Any) -> Any:
        raise OSError("cannot read it")

    fake_core(monkeypatch, refuses)
    exact, fail, latest = conform.run_engine(corpus).differences["nested/ir_cdi_valid.xml -> rust"]
    assert exact.detail == "resolve exact: expected chunks, got OSError: cannot read it"
    assert latest.detail == "resolve latest-declared: expected chunks, got OSError: cannot read it"
    assert fail.detail.startswith("resolve fail: expected ValueError: ")
    assert fail.detail.endswith(", got OSError: cannot read it")


def test_run_engine_needs_an_error_of_the_very_type_lxml_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lxml engine raises an XMLLimitError, a ValueError: a plain ValueError is not it."""
    corpus = _corpus(tmp_path)
    text = CDI.read_text(encoding="utf-8")
    end = text.rindex("</")
    deep = "<a>" * 300 + "</a>" * 300  # past libxml2's depth limit of 256
    (corpus / "deep.xml").write_text(text[:end] + deep + text[end:], encoding="utf-8")

    def a_plain_error_when_exact(
        path: str, flavor: str, **options: Any
    ) -> tuple[list[bytes], bytes]:
        if options["resolve"] == "exact":
            raise ValueError("too deep")
        return answer_as_lxml(path, flavor, **options)

    fake_core(monkeypatch, a_plain_error_when_exact)

    [only] = conform.run_engine(corpus).differences["deep.xml -> rust"]

    assert (only.kind, only.key) == ("lens_error", "rust")
    assert only.detail.startswith("resolve exact: expected XMLLimitError: ")
    assert ", got ValueError: too deep" in only.detail


def test_run_engine_needs_an_error_with_the_message_lxml_gives(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = _corpus(tmp_path, CDI_UNRESOLVED)

    def another_message_when_it_fails(
        path: str, flavor: str, **options: Any
    ) -> tuple[list[bytes], bytes]:
        if options["resolve"] == "fail":
            raise ValueError("unresolved")
        return answer_as_lxml(path, flavor, **options)

    fake_core(monkeypatch, another_message_when_it_fails)

    [only] = conform.run_engine(corpus).differences["nested/ir_cdi_valid.xml -> rust"]

    assert (only.kind, only.key) == ("lens_error", "rust")
    assert only.detail.startswith("resolve fail: expected ValueError: ")
    assert only.detail.endswith(", got ValueError: unresolved")


def test_run_engine_compares_a_well_formed_file_lxml_reads_strictly_only_past_a_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read strictly, lxml names a processing instruction over 10 MB a syntax error.

    By default, as the rust engine must, it raises an XMLLimitError: the file is
    compared, not skipped.
    """
    fake_core(monkeypatch)
    corpus = _corpus(tmp_path)
    text = CDI.read_text(encoding="utf-8")
    end = text.rindex("</")
    pi = f"<?p {'x' * (11 * 2**20)}?>"
    (corpus / "pi.xml").write_text(text[:end] + pi + text[end:], encoding="utf-8")

    found = conform.run_engine(corpus)

    assert found.skipped == {}
    assert found.differences == {"pi.xml -> rust": []}


def test_run_engine_compares_a_well_formed_file_lxml_reads_strictly_only_past_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read strictly, lxml stops at an ``xml:id`` used twice, which it notes and reads past.

    The file is well-formed and the rust engine reads it: it is compared, not skipped.
    """
    fake_core(monkeypatch)
    corpus = _corpus(tmp_path)
    concept = (
        '<Concept xml:id="a"><identifier><ddiIdentifier><dataIdentifier>{}</dataIdentifier>'
        "<registrationAuthorityIdentifier>ra</registrationAuthorityIdentifier>"
        "<versionIdentifier>1</versionIdentifier></ddiIdentifier></identifier></Concept>"
    )
    (corpus / "xmlid_twice.xml").write_text(
        '<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">'
        f"{concept.format('c0')}{concept.format('c1')}</Wrapper>",
        encoding="utf-8",
    )

    found = conform.run_engine(corpus)

    assert found.skipped == {}
    assert found.differences == {"xmlid_twice.xml -> rust": []}


def test_run_engine_reports_a_stream_no_canonical_form_can_take(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def a_key_twice(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        chunks, report = _decoded(path, flavor, **options)
        node = chunks[-1].nodes[-1] if chunks[-1].nodes else chunks[0].nodes[-1]
        twin = msgspec.structs.replace(node, label="Other")
        return _encoded([*chunks, GraphChunk(nodes=[twin])], report)

    fake_core(monkeypatch, a_key_twice)

    found = conform.run_engine(_corpus(tmp_path, CDI)).differences["nested/cdi_sample.xml -> rust"]

    assert {each.kind for each in found} == {"lens_error"}
    assert "ValueError: The stream has two different versions of node" in found[0].detail


def test_run_engine_skips_a_file_whose_flavor_cannot_be_detected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The engines share the detection, so neither reads such a file: it is no check."""
    calls = fake_core(monkeypatch)
    corpus = _corpus(tmp_path)
    (corpus / "empty.xml").write_bytes(b"")
    (corpus / "other.xml").write_text("<other/>", encoding="utf-8")
    (corpus / "folder.xml").mkdir()  # open() raises an OSError

    found = conform.run_engine(corpus)

    assert found.differences == {}
    assert found.not_checked == {}
    assert found.skipped["empty.xml"].startswith("its DDI flavor cannot be detected (ValueError: ")
    assert found.skipped["empty.xml"].endswith(" is empty: there is no DDI document to read)")
    assert "its root element is <other>" in found.skipped["other.xml"]
    assert found.skipped["folder.xml"].startswith("its DDI flavor cannot be detected (")
    assert list(found.skipped) == ["empty.xml", "folder.xml", "other.xml"]
    assert calls == []

    assert main(["run", "--corpus", str(corpus), "--engine", "rust"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "Total: 0 differences in 0 checks"
    assert lines[1].startswith("Skipped: empty.xml: its DDI flavor cannot be detected (")


def test_run_engine_needs_ddigraph_core(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)

    with pytest.raises(ImportError, match=r"pip install --force-reinstall \./rust"):
        conform.run_engine(tmp_path)
    assert main(["run", "--corpus", str(tmp_path), "--engine", "rust"]) == 2


def test_run_engine_needs_a_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_core(monkeypatch)
    with pytest.raises(ValueError, match="must be a folder"):
        conform.run_engine(tmp_path / "missing")


def test_run_engine_adds_generated_documents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_core(monkeypatch, _reads_cdi)

    found = conform.run_engine(tmp_path, generated=3)

    assert found.differences == {"generated/cdi-0001.xml -> rust": []}
    assert list(found.not_checked) == [
        "generated/codebook-0001.xml",
        "generated/lifecycle-0001.xml",
    ]


def test_main_with_the_rust_engine_prints_each_check_then_what_it_set_aside(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_core(monkeypatch, _reads_cdi)
    corpus = _corpus(tmp_path, CDI, CODEBOOK)
    _broken(corpus)

    assert main(["run", "--corpus", str(corpus), "--engine", "rust"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[:3] == [
        "nested/cdi_sample.xml -> rust: 0 differences",
        "Total: 0 differences in 1 checks",
        "Not checked: nested/codebook_sample.xml: the rust engine does not read codebook files yet",
    ]
    assert lines[3].startswith(
        "Skipped: broken.xml: not well-formed XML, which lxml reads only by recovering and "
        "the rust engine refuses ("
    )
    assert len(lines) == 4

    assert main(["run", "--corpus", str(corpus), "--engine", "rust", "--json"]) == 0
    printed = capsys.readouterr()
    assert json.loads(printed.out) == {"nested/cdi_sample.xml -> rust": {}}
    assert printed.err.splitlines()[0].startswith("Not checked: nested/codebook_sample.xml")
    assert printed.err.splitlines()[1].startswith("Skipped: broken.xml")


def test_main_with_the_rust_engine_exits_1_on_a_difference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def another_dataset_name(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
        return answer_as_lxml(path, flavor, **{**options, "dataset_name": "Other"})

    fake_core(monkeypatch, another_dataset_name)

    assert main(["run", "--corpus", str(_corpus(tmp_path, CDI)), "--engine", "rust"]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "nested/cdi_sample.xml -> rust: 3 differences (node_property 3)",
        "Total: 3 differences in 1 checks",
    ]


def test_main_with_the_rust_engine_compares_no_lens(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as raised:
        main(["run", "--corpus", str(tmp_path), "--engine", "rust", "--lens", "ir"])
    assert raised.value.code == 2


def test_the_rust_engine_does_not_differ_from_lxml_over_the_fixtures() -> None:
    """With the real ddigraph-core: each fixture is checked, not checked yet, or skipped."""
    pytest.importorskip("ddigraph_core")

    found = conform.run_engine(FIXTURES)

    assert _checked(found.differences) | found.not_checked.keys() | found.skipped.keys() == CORPUS
    assert all("does not read" in why for why in found.not_checked.values())
