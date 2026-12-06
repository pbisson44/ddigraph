"""Tests for the shipped backends (``ddigraph.backends``).

NetworkX and pandas are thin wrappers over their lenses, so these tests
check that what they return is the lens's, read back equal to the IR
(``tests/test_lens_*.py`` test the lenses). Gremlin keeps a writer only.

The Gremlin tests need no server. A recording connection captures the
bytecode each request would send, which is what the writer actually
controls; what a given provider does with it is the provider's business.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from ddigraph import export, ir, urn
from ddigraph.backends import dataset_of, flatten, graph_chunks, stream_dataset, write
from ddigraph.conform import canonical
from ddigraph.graph.view import iter_graph
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Text
from ddigraph.lens import WriteResult
from ddigraph.lens.memory import MemoryLens
from ddigraph.utils.parsing import XMLLimitError

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CDI = FIXTURES / "cdi_sample.xml"
WITH_STUBS = FIXTURES / "ir_cdi_valid.xml"
ALL = [CODEBOOK, LIFECYCLE, CDI, WITH_STUBS]


def _drain(path: Path) -> GraphChunk:
    merged = GraphChunk()
    for chunk in iter_graph(path):
        merged.nodes.extend(chunk.nodes)
        merged.relationships.extend(chunk.relationships)
    return merged


def _stream(*nodes: Node) -> list[GraphChunk]:
    """Return a stream of a Dataset node ``d`` and the given DDI-L nodes."""
    identity = urn.Scoped(dataset="d", local_id=DATASET_LOCAL_ID)
    dataset = Node(
        key=urn.key(identity),
        label="Dataset",
        identity=identity,
        properties={"dataset_id": "d", "key_scheme": "b3-128/1"},
        provenance=Provenance("x.xml", "lifecycle"),
    )
    return [GraphChunk(nodes=[dataset, *nodes])]


def _variable(**properties: Any) -> Node:
    identity = urn.Urn(agency="a", id="v1", version="1")
    return Node(
        key=urn.key(identity),
        label="Variable",
        identity=identity,
        properties={"ddi_id": "v1", "agency": "a", "version": "1", **properties},
        provenance=Provenance("x.xml", "lifecycle", 3),
    )


# ---------------------------------------------------------------------------
# Shared input
# ---------------------------------------------------------------------------


def test_graph_chunks_passes_existing_chunks_through() -> None:
    chunks = list(iter_graph(LIFECYCLE))

    assert list(graph_chunks(chunks)) == chunks


def test_graph_chunks_passes_the_memory_limit_to_the_parse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[object] = []
    real = ir.parse

    def spy(*args: Any, **kwargs: Any) -> Iterator[GraphChunk]:
        seen.append(kwargs.get("memory_limit"))
        return real(*args, **kwargs)

    monkeypatch.setattr(ir, "parse", spy)
    assert list(graph_chunks(CODEBOOK, memory_limit=2**20))
    assert seen == [2**20]


def test_graph_chunks_reads_xml_with_the_file_name_as_dataset() -> None:
    assert canonical(graph_chunks(CODEBOOK)) == canonical(iter_graph(CODEBOOK))
    assert dataset_of(next(graph_chunks(CODEBOOK, dataset_id="x"))) == "x"


def test_graph_chunks_reads_xml_as_the_flavor_it_is_given() -> None:
    """A forced flavor replaces detection, so an unknown one is refused."""
    assert canonical(graph_chunks(CODEBOOK, flavor="codebook")) == canonical(iter_graph(CODEBOOK))
    with pytest.raises(ValueError, match="Unknown flavor 'nope'"):
        list(graph_chunks(CODEBOOK, flavor="nope"))


def test_graph_chunks_names_the_dataset_node() -> None:
    [dataset, *_] = next(graph_chunks(CODEBOOK, dataset_name="Survey")).nodes

    assert (dataset.label, dataset.properties["name"]) == ("Dataset", Text("Survey"))


def test_graph_chunks_reads_rdf_by_extension(tmp_path: Path) -> None:
    pytest.importorskip("rdflib")
    turtle = tmp_path / "survey.ttl"
    export(LIFECYCLE, turtle, format="turtle", dataset_id="s")

    assert canonical(graph_chunks(turtle)) == canonical(iter_graph(LIFECYCLE, dataset_id="s"))
    with pytest.raises(ValueError, match="holds no dataset 'other'"):
        list(graph_chunks(turtle, dataset_id="other"))


def test_flatten_joins_lists_only() -> None:
    assert flatten(["a", "b"]) == "a|b"
    assert flatten("a") == "a"
    assert flatten(3) == 3


def test_dataset_of_reads_the_dataset_node_a_stream_starts_with() -> None:
    [chunk] = _stream(_variable())

    assert dataset_of(chunk) == "d"
    with pytest.raises(ValueError, match="does not start with its Dataset node"):
        dataset_of(GraphChunk(nodes=[_variable()]))
    with pytest.raises(ValueError, match="does not start with its Dataset node"):
        dataset_of(GraphChunk())


def test_stream_dataset_lets_a_file_name_its_dataset() -> None:
    """A file's stream names its dataset; only a stream the caller made needs one."""
    assert stream_dataset(CODEBOOK, " s ") is None
    assert stream_dataset(str(CODEBOOK), "s") is None
    assert stream_dataset(_stream(_variable()), "d") == "d"


def test_write_writes_a_stream_to_the_dataset_it_names() -> None:
    lens = MemoryLens()

    assert write(lens, []) == WriteResult()
    assert write(lens, _stream(_variable())) == WriteResult(nodes=2)
    assert write(lens, _stream(_variable()), dataset_id="d").nodes == 2
    with pytest.raises(ValueError, match="written to 'e'"):
        write(lens, _stream(_variable()), dataset_id="e")
    assert canonical(lens.read(dataset_id="d")) == canonical(_stream(_variable()))


def test_backend_modules_import_without_their_libraries() -> None:
    """The extras are lazy: importing a backend must not need its library."""
    import importlib
    import sys

    for name in ("networkx", "pandas", "gremlin"):
        module = importlib.import_module(f"ddigraph.backends.{name}")
        assert module.__name__ in sys.modules


@pytest.mark.parametrize(
    ("module", "function", "extra"),
    [
        ("networkx", "to_networkx", "networkx"),
        ("pandas", "to_dataframes", "pandas"),
    ],
)
def test_a_missing_library_names_its_extra(
    monkeypatch: pytest.MonkeyPatch, module: str, function: str, extra: str
) -> None:
    import importlib
    import sys

    monkeypatch.setitem(sys.modules, extra, None)
    convert = getattr(importlib.import_module(f"ddigraph.backends.{module}"), function)

    with pytest.raises(ImportError, match=rf"ddigraph\[{extra}\]"):
        convert(LIFECYCLE)


# ---------------------------------------------------------------------------
# NetworkX
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fixture", ALL, ids=lambda p: p.stem)
def test_networkx_is_the_lens_graph_of_the_ir(fixture: Path) -> None:
    pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx
    from ddigraph.lens.networkx import NetworkXLens

    graph = to_networkx(fixture)

    read = NetworkXLens(graph).read(dataset_id=fixture.stem)
    assert canonical(read) == canonical(iter_graph(fixture))
    assert graph.number_of_nodes() == len(_drain(fixture).nodes)


def test_networkx_nodes_are_keyed_with_their_labels_as_a_list() -> None:
    pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx

    graph = to_networkx(LIFECYCLE)
    instrument = next(n for n in _drain(LIFECYCLE).nodes if n.label == "Instrument")
    data = graph.nodes[instrument.key]

    assert data["node_labels"] == ["Instrument"]
    assert data["identity"] == "urn:ddi:test.org:inst1:1.0"
    label = instrument.properties["label"]
    assert isinstance(label, Text)
    assert data["label"] == label.value


def test_networkx_graph_adds_a_second_dataset() -> None:
    pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx
    from ddigraph.lens.networkx import NetworkXLens

    graph = to_networkx(LIFECYCLE)
    assert to_networkx(CODEBOOK, graph=graph) is graph

    lens = NetworkXLens(graph)
    for fixture in (LIFECYCLE, CODEBOOK):
        assert canonical(lens.read(dataset_id=fixture.stem)) == canonical(iter_graph(fixture))


def test_networkx_reloading_does_not_duplicate() -> None:
    pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx

    once = to_networkx(LIFECYCLE)
    twice = to_networkx(LIFECYCLE, graph=to_networkx(LIFECYCLE))

    assert twice.number_of_nodes() == once.number_of_nodes()
    assert twice.number_of_edges() == once.number_of_edges()


def test_networkx_takes_a_padded_dataset_id() -> None:
    """The reader drops the whitespace, so the stream's Dataset node names ``survey``."""
    pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx
    from ddigraph.lens.networkx import NetworkXLens

    graph = to_networkx(CODEBOOK, dataset_id=" survey ")

    read = NetworkXLens(graph).read(dataset_id="survey")
    assert canonical(read) == canonical(iter_graph(CODEBOOK, dataset_id="survey"))


def test_networkx_names_the_dataset_node() -> None:
    pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx

    graph = to_networkx(CODEBOOK, dataset_name="Survey")
    dataset = next(iter_graph(CODEBOOK)).nodes[0]

    assert graph.nodes[dataset.key]["name"] == "Survey"


def test_networkx_reads_the_file_as_the_flavor_it_is_given() -> None:
    pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx

    with pytest.raises(ValueError, match="Unknown flavor 'nope'"):
        to_networkx(CODEBOOK, flavor="nope")


# ---------------------------------------------------------------------------
# pandas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fixture", ALL, ids=lambda p: p.stem)
def test_pandas_frames_are_the_lens_frames_of_the_ir(fixture: Path) -> None:
    pytest.importorskip("pandas")
    from ddigraph.backends.pandas import to_dataframes
    from ddigraph.lens.pandas import NODE_COLUMNS, RELATIONSHIP_COLUMNS, PandasLens

    frames = to_dataframes(fixture)
    lens = PandasLens()
    lens.nodes, lens.memberships, lens.relationships = (
        frames.nodes,
        frames.memberships,
        frames.relationships,
    )

    assert canonical(lens.read(dataset_id=fixture.stem)) == canonical(iter_graph(fixture))
    assert tuple(frames.nodes.columns[: len(NODE_COLUMNS)]) == NODE_COLUMNS
    assert tuple(frames.relationships.columns[:5]) == RELATIONSHIP_COLUMNS


@pytest.mark.parametrize("fixture", ALL, ids=lambda p: p.stem)
def test_pandas_relationships_join_to_nodes(fixture: Path) -> None:
    pytest.importorskip("pandas")
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes(fixture)
    keys = set(frames.nodes["key"])

    assert set(frames.relationships["start"]) <= keys
    assert set(frames.relationships["end"]) <= keys
    dataset = next(iter_graph(fixture)).nodes[0]
    assert set(frames.memberships["key"]) == keys - {dataset.key}


def test_pandas_of_keeps_only_the_rows_and_columns_a_type_uses() -> None:
    pytest.importorskip("pandas")
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes(CODEBOOK)
    variables = frames.of("Variable")

    assert len(variables) == frames.nodes["node_labels"].map(lambda ls: "Variable" in ls).sum()
    assert len(variables) == sum(1 for n in _drain(CODEBOOK).nodes if n.label == "Variable")
    assert len(variables.columns) < len(frames.nodes.columns)
    assert not variables.isna().all().any()


def test_pandas_takes_a_padded_dataset_id() -> None:
    pytest.importorskip("pandas")
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes(CODEBOOK, dataset_id=" survey ")

    assert set(frames.memberships["dataset_id"]) == {"survey"}
    assert len(frames.nodes) == len(_drain(CODEBOOK).nodes)


def test_pandas_names_the_dataset_node() -> None:
    pytest.importorskip("pandas")
    from ddigraph.backends.pandas import to_dataframes

    frames = to_dataframes(CODEBOOK, dataset_name="Survey")

    assert list(frames.of("Dataset")["name"]) == ["Survey"]


def test_pandas_reads_the_file_as_the_flavor_it_is_given() -> None:
    pytest.importorskip("pandas")
    from ddigraph.backends.pandas import to_dataframes

    with pytest.raises(ValueError, match="Unknown flavor 'nope'"):
        to_dataframes(CODEBOOK, flavor="nope")


# ---------------------------------------------------------------------------
# Gremlin
# ---------------------------------------------------------------------------


class _Recording:
    """A remote connection that records bytecode instead of sending it.

    ``answer`` decides how many results a request returns, which is how an
    upsert that found no endpoint looks from the client side.
    """

    def __init__(self, answer: Callable[[Any], int] | None = None) -> None:
        self.requests: list[Any] = []
        self.answer = answer or _branches

    def submit(self, bytecode: Any) -> Any:
        from gremlin_python.driver.remote_connection import RemoteTraversal
        from gremlin_python.process.traversal import Traverser

        self.requests.append(bytecode)
        return RemoteTraversal(iter([Traverser(1, 1)] * self.answer(bytecode)))


def _branches(bytecode: Any) -> int:
    """How many upserts one request carries: the arguments of its ``union``."""
    union = next(step for step in bytecode.step_instructions if step[0] == "union")
    return len(union) - 1


def _source(connection: _Recording) -> Any:
    from gremlin_python.driver.remote_connection import RemoteStrategy
    from gremlin_python.process.graph_traversal import GraphTraversalSource
    from gremlin_python.process.traversal import TraversalStrategies
    from gremlin_python.structure.graph import Graph

    strategies = TraversalStrategies()
    strategies.add_strategies([RemoteStrategy(connection)])
    return GraphTraversalSource(Graph(), strategies)


def _steps(bytecode: Any) -> list[Any]:
    """Every step in a request, branches included, flattened."""
    from gremlin_python.process.traversal import Bytecode

    found: list[Any] = []
    for step in bytecode.step_instructions:
        found.append(step)
        for arg in step[1:]:
            if isinstance(arg, Bytecode):
                found.extend(_steps(arg))
    return found


def _has(steps: list[Any], *args: Any) -> bool:
    return ["has", *args] in steps


def test_gremlin_writes_every_node_edge_and_membership_in_batches() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    expected = _drain(CODEBOOK)
    members = len(expected.nodes) - 1  # every node but the Dataset node
    connection = _Recording()
    result = write_gremlin(_source(connection), CODEBOOK, batch_size=10)

    assert (result.nodes, result.relationships, result.memberships, result.skipped) == (
        len(expected.nodes),
        len(expected.relationships),
        members,
        0,
    )
    batches = [len(expected.nodes), len(expected.relationships), members]
    assert len(connection.requests) == sum(-(-count // 10) for count in batches)


def test_gremlin_writes_vertices_before_any_edge() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    connection = _Recording()
    write_gremlin(_source(connection), CODEBOOK, batch_size=10)

    kinds = [
        "addE" if any(s[0] == "addE" for s in _steps(r)) else "addV" for r in connection.requests
    ]
    assert kinds == sorted(kinds, key=lambda kind: kind == "addE")


def test_gremlin_upserts_a_vertex_on_its_key_alone() -> None:
    """A key names one node across labels, so the lookup never takes the label."""
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import KEY_PROPERTY, write_gremlin

    connection = _Recording()
    write_gremlin(_source(connection), LIFECYCLE, batch_size=1000)

    steps = _steps(connection.requests[0])
    instrument = next(n for n in _drain(LIFECYCLE).nodes if n.label == "Instrument")
    assert KEY_PROPERTY == "key"
    assert _has(steps, KEY_PROPERTY, instrument.key)
    assert ["addV", "Instrument"] in steps
    assert any(step[0] == "coalesce" for step in steps), "a plain addV would duplicate on reload"
    assert ["property", _single(), "identity", "urn:ddi:test.org:inst1:1.0"] in steps


def test_gremlin_upserts_an_edge_on_its_ends_type_and_ordinal() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    connection = _Recording()
    write_gremlin(_source(connection), LIFECYCLE, batch_size=1000)
    rels = _drain(LIFECYCLE).relationships
    ordered = next(rel for rel in rels if rel.ordinal is not None)
    unordered = next(rel for rel in rels if rel.ordinal is None)

    [edges] = [r for r in connection.requests if any(s[0] == "addE" for s in _steps(r))][:1]
    steps = _steps(edges)
    assert _has(steps, "key", ordered.start) and _has(steps, "key", ordered.end)
    assert _has(steps, "ordinal", ordered.ordinal)
    assert ["property", "ordinal", ordered.ordinal] in steps
    assert ["hasNot", "ordinal"] in steps
    assert ["property", "resolution", unordered.resolution] in steps


def test_gremlin_writes_each_membership_with_its_provenance() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    connection = _Recording()
    write_gremlin(_source(connection), _stream(_variable()))
    [_vertices, memberships] = connection.requests
    steps = _steps(memberships)

    assert ["addE", "IN_DATASET"] in steps
    assert _has(steps, "key", _variable().key)
    assert _has(steps, "key", _stream()[0].nodes[0].key)
    for name, value in (("source", "x.xml"), ("flavor", "lifecycle"), ("line", 3)):
        assert ["property", name, value] in steps


def test_gremlin_writes_no_line_for_a_member_without_one() -> None:
    """TinkerPop servers refuse a null property value, so a missing line is left out."""
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    variable = _variable()
    variable.provenance = Provenance("x.xml", "lifecycle")
    connection = _Recording()
    write_gremlin(_source(connection), _stream(variable))
    [_vertices, memberships] = connection.requests
    steps = _steps(memberships)

    assert ["property", "source", "x.xml"] in steps
    assert ["property", "flavor", "lifecycle"] in steps
    assert not [step for step in steps if step[0] == "property" and step[1] == "line"]


def test_gremlin_a_stub_never_changes_a_vertex_and_a_node_drops_the_reason() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    stub = Node(
        key=_variable().key,
        label="Variable",
        identity=_variable().identity,
        provenance=Provenance("x.xml", "lifecycle"),
        unresolved="not_in_file",
    )
    for node, created_only in ((stub, True), (_variable(), False)):
        connection = _Recording()
        write_gremlin(_source(connection), _stream(node))
        [union] = [s for s in connection.requests[0].step_instructions if s[0] == "union"]
        branch = union[2]  # the node after the Dataset node
        top = [step[0] for step in branch.step_instructions]
        created = _steps(
            next(step for step in branch.step_instructions if step[0] == "coalesce")[2]
        )
        if created_only:
            assert ["property", "unresolved_reason", "not_in_file"] in created
            assert top == ["V", "has", "fold", "coalesce", "constant"], "a vertex that exists stays"
        else:
            assert top[:5] == ["V", "has", "fold", "coalesce", "sideEffect"]
            assert ["properties", "unresolved_reason"] in _steps(branch)
            assert "property" in top


def test_gremlin_creates_a_stub_vertex_with_its_identity() -> None:
    """A stub has no properties to set after the lookup, so its create step carries identity."""
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    stub = Node(
        key=_variable().key,
        label="Variable",
        identity=_variable().identity,
        provenance=Provenance("x.xml", "lifecycle"),
        unresolved="not_in_file",
    )
    connection = _Recording()
    write_gremlin(_source(connection), _stream(stub))
    [union] = [s for s in connection.requests[0].step_instructions if s[0] == "union"]
    coalesce = next(step for step in union[2].step_instructions if step[0] == "coalesce")
    created = _steps(coalesce[2])

    assert ["addV", "Variable"] in created
    assert ["property", "identity", "urn:ddi:a:v1:1"] in created


def test_gremlin_names_the_dataset_vertex() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    connection = _Recording()
    write_gremlin(
        _source(connection), CODEBOOK, batch_size=1000, dataset_id="s", dataset_name="Survey"
    )
    [union] = [s for s in connection.requests[0].step_instructions if s[0] == "union"]
    dataset = _steps(union[1])  # the stream starts with the Dataset node

    assert ["addV", "Dataset"] in dataset
    assert ["property", _single(), "dataset_id", "s"] in dataset
    assert ["property", _single(), "name", "Survey"] in dataset


def test_gremlin_reads_the_file_as_the_flavor_it_is_given() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    with pytest.raises(ValueError, match="Unknown flavor 'nope'"):
        write_gremlin(_source(_Recording()), CODEBOOK, flavor="nope")


def test_gremlin_renames_reserved_property_names_and_splits_a_text() -> None:
    """``label`` is an element accessor to some providers."""
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    connection = _Recording()
    write_gremlin(_source(connection), _stream(_variable(label=Text("Age", "en"))))
    steps = _steps(connection.requests[0])

    assert ["property", _single(), "ddi_label", "Age"] in steps
    assert ["property", _single(), "ddi_label_lang", "en"] in steps
    keys = {step[2] if len(step) == 4 else step[1] for step in steps if step[0] == "property"}
    assert "label" not in keys and "id" not in keys


@pytest.mark.parametrize(("cardinality", "arity"), [("single", 4), (None, 3)])
def test_gremlin_cardinality_is_configurable(cardinality: str | None, arity: int) -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import KEY_PROPERTY, write_gremlin

    connection = _Recording()
    write_gremlin(_source(connection), LIFECYCLE, batch_size=1000, cardinality=cardinality)

    properties = [
        step
        for step in _steps(connection.requests[0])
        if step[0] == "property" and KEY_PROPERTY not in step
    ]
    assert properties
    assert {len(step) for step in properties} == {arity}


def test_gremlin_counts_edges_it_could_not_write() -> None:
    """An edge whose end is missing emits nothing; it must not vanish silently."""
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    def lose_one_edge(bytecode: Any) -> int:
        branches = _branches(bytecode)
        is_edges = any(step[0] == "addE" for step in _steps(bytecode))
        return branches - 1 if is_edges else branches

    expected = _drain(LIFECYCLE)
    result = write_gremlin(_source(_Recording(lose_one_edge)), LIFECYCLE, batch_size=1000)

    assert result.skipped == 2  # one relationship, one membership
    assert result.relationships == len(expected.relationships) - 1
    assert result.memberships == len(expected.nodes) - 2


def test_gremlin_flattens_lists() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    connection = _Recording()
    write_gremlin(_source(connection), _stream(_variable(tags=["a", "b"])))

    assert ["property", _single(), "tags", "a|b"] in _steps(connection.requests[0])


def _single() -> Any:
    from gremlin_python.process.traversal import Cardinality

    return Cardinality.single


def test_gremlin_rejects_a_non_positive_batch_size() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    with pytest.raises(ValueError, match="batch_size"):
        write_gremlin(_source(_Recording()), [], batch_size=0)


def test_gremlin_refuses_a_node_without_provenance() -> None:
    pytest.importorskip("gremlin_python")
    from ddigraph.backends.gremlin import write_gremlin

    orphan = Node(key=_variable().key, label="Variable", identity=_variable().identity)

    with pytest.raises(ValueError, match="needs its provenance"):
        write_gremlin(_source(_Recording()), _stream(orphan))


# ---------------------------------------------------------------------------
# Large files
# ---------------------------------------------------------------------------

#: Longer than libxml2's 10 MB text-node limit.
_HUGE = 11 * 1024 * 1024


@pytest.fixture(scope="module")
def huge_cdi(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A DDI-CDI file whose one description is an 11 MB text node."""
    path = tmp_path_factory.mktemp("huge") / "huge_cdi.xml"
    path.write_text(
        '<Wrapper xmlns="http://ddi-cdi/1.0"><Concept>'
        "<Identifier><StringValue>c1</StringValue></Identifier>"
        f"<Description>{'a' * _HUGE}</Description></Concept></Wrapper>",
        encoding="utf-8",
    )
    return path


def _chunks_nodes(path: Path, **kwargs: Any) -> int:
    return sum(len(chunk.nodes) for chunk in graph_chunks(path, **kwargs))


def _networkx_nodes(path: Path, **kwargs: Any) -> int:
    from ddigraph.backends.networkx import to_networkx

    return int(to_networkx(path, **kwargs).number_of_nodes())


def _pandas_nodes(path: Path, **kwargs: Any) -> int:
    from ddigraph.backends.pandas import to_dataframes

    return len(to_dataframes(path, **kwargs).nodes)


def _gremlin_nodes(path: Path, **kwargs: Any) -> int:
    from ddigraph.backends.gremlin import write_gremlin

    return write_gremlin(_source(_Recording()), path, **kwargs).nodes


@pytest.mark.parametrize(
    ("extra", "convert"),
    [
        (None, _chunks_nodes),
        ("networkx", _networkx_nodes),
        ("pandas", _pandas_nodes),
        ("gremlin_python", _gremlin_nodes),
    ],
    ids=["graph_chunks", "networkx", "pandas", "gremlin"],
)
def test_backends_follow_huge_tree(
    huge_cdi: Path, extra: str | None, convert: Callable[..., int]
) -> None:
    """The backends had no way to lift the size limits for a file you trust.

    The error told users to set ``DDIGRAPH_XML_HUGE_TREE``, which the
    Python API does not read.
    """
    if extra is not None:
        pytest.importorskip(extra)

    with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
        convert(huge_cdi)
    assert convert(huge_cdi, huge_tree=True) == 2  # the Dataset node and the concept
