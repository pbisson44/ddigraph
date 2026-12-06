"""Tests for :mod:`ddigraph.lens.oxigraph`: the laws and rules, the store, and the RDF it holds."""

from __future__ import annotations

import gc
from pathlib import Path
from typing import Any

import pytest
from test_lens_memory import FIXTURES, LIFECYCLE, LawTests, dataset, node, rel

from ddigraph import ir, urn
from ddigraph.conform import canonical, diff
from ddigraph.ir.model import GraphChunk, Node, Relationship, Text
from ddigraph.lens import rdf

pyoxigraph = pytest.importorskip("pyoxigraph")
rdflib = pytest.importorskip("rdflib")

from pyoxigraph import (  # noqa: E402
    BaseDirection,
    BlankNode,
    DefaultGraph,
    Literal,
    NamedNode,
    Quad,
    RdfFormat,
    Store,
    Triple,
)
from rdflib.compare import to_canonical_graph  # noqa: E402

from ddigraph.lens.oxigraph import OxigraphLens, bcp47_case  # noqa: E402
from ddigraph.lens.rdf import RDFLens  # noqa: E402

EX = "http://example.org/"


def _subject(lens: OxigraphLens, key: str) -> Any:
    (quad,) = lens.store.quads_for_pattern(None, NamedNode(rdf.KEY), Literal(key), DefaultGraph())
    return quad.subject


def _value(lens: OxigraphLens, subject: Any, name: str) -> object:
    found = lens.store.quads_for_pattern(subject, NamedNode(EX + name), None)
    values = [quad.object.value for quad in found if isinstance(quad.object, Literal)]
    assert len(values) <= 1
    return values[0] if values else None


def test_a_store_needs_no_ddl() -> None:
    assert OxigraphLens().ddl() == []


class TestOxigraphLens(LawTests):
    def make(self) -> OxigraphLens:
        return OxigraphLens()

    def set_user_property(self, lens: Any, key: str, name: str, value: str) -> None:
        lens.store.add(Quad(_subject(lens, key), NamedNode(EX + name), Literal(value)))

    def user_property(self, lens: Any, key: str, name: str) -> object:
        return _value(lens, _subject(lens, key), name)

    def set_user_edge_property(self, lens: Any, rel: Relationship, name: str, value: str) -> None:
        statement = NamedNode(rdf.statement_iri(rel))
        lens.store.add(Quad(statement, NamedNode(EX + name), Literal(value)))

    def user_edge_property(self, lens: Any, rel: Relationship, name: str) -> object:
        return _value(lens, NamedNode(rdf.statement_iri(rel)), name)

    def holds(self, lens: Any, item: Node) -> bool:
        dump = str(lens.store)
        return f"<{urn.text(item.identity)}>" in dump or item.key in dump


# -- the store holds what the RDF lens writes -----------------------------------------------


def _canonical_lines(graph: Any) -> list[str]:
    """Return a graph's triples as N-Triples lines, its blank nodes canonicalised."""
    text = to_canonical_graph(graph).serialize(format="nt")
    return sorted(line for line in text.splitlines() if line)


@pytest.mark.parametrize("path", sorted(FIXTURES.glob("*.xml")), ids=lambda path: path.name)
def test_the_store_holds_the_triples_the_rdf_lens_writes(path: Path) -> None:
    expected, lens = RDFLens(), OxigraphLens()
    for each in (expected, lens):
        each.write(ir.parse(path, dataset_id=path.stem), dataset_id=path.stem)
    dumped = lens.store.dump(format=RdfFormat.N_TRIPLES, from_graph=DefaultGraph())
    assert dumped is not None
    held = rdflib.Graph().parse(data=dumped.decode("utf-8"), format="nt")

    assert len(held) == len(expected.graph) > 0
    assert _canonical_lines(held) == _canonical_lines(expected.graph)


def test_a_reload_and_a_purge_leave_no_triple_behind() -> None:
    """The lists' blank nodes keep their labels, so a reload removes the old ones."""
    lens = OxigraphLens()
    variable = node("Variable", "v", external_references=["a", "b"])
    category = node("Category", "c", external_references=["c"])
    stream = [
        GraphChunk(
            [dataset("a"), variable, category],
            [rel("USES_CATEGORY", variable, category, ordinal=0)],
        )
    ]
    lens.write(stream, dataset_id="a")
    size = len(lens.store)

    lens.write(stream, dataset_id="a")

    assert len(lens.store) == size
    assert lens.purge("a") == 3
    assert len(lens.store) == 0


# -- the store ----------------------------------------------------------------------------


def test_the_lens_uses_the_store_it_is_given() -> None:
    store = Store()
    lens = OxigraphLens(store)
    lens.write([GraphChunk([dataset("a")])], dataset_id="a")

    assert lens.store is store
    assert len(store) > 0


def test_a_folder_store_keeps_what_was_written(tmp_path: Path) -> None:
    stream = list(ir.parse(LIFECYCLE, dataset_id="life"))
    lens = OxigraphLens(tmp_path / "store")
    lens.write(stream, dataset_id="life")
    del lens
    gc.collect()  # closes the store, which another lens can then open

    again = OxigraphLens(str(tmp_path / "store"))

    assert diff(canonical(stream), canonical(again.read(dataset_id="life"))) == []


def test_a_folder_that_holds_no_store_gets_one_and_an_open_store_is_refused(
    tmp_path: Path,
) -> None:
    """As the constructor says: no OSError for a folder of other files, one for a store in use."""
    (tmp_path / "readme.txt").write_text("hi", "utf-8")
    lens = OxigraphLens(tmp_path)

    assert len(lens.store) == 0 and (tmp_path / "readme.txt").exists()
    with pytest.raises(OSError):
        OxigraphLens(tmp_path)


def test_a_named_graph_is_never_read_or_changed() -> None:
    lens = OxigraphLens()
    variable = node("Variable", "v", name=Text("age"))
    stream = [GraphChunk([dataset("a"), variable])]
    other = Quad(
        NamedNode(urn.text(variable.identity)),
        NamedNode(rdf.NAME),
        Literal("years"),
        NamedNode(EX + "graph"),
    )
    lens.store.add(other)

    lens.write(stream, dataset_id="a")

    assert diff(canonical(stream), canonical(lens.read(dataset_id="a"))) == []
    lens.purge("a")
    assert list(lens.store) == [other]


def test_a_refused_stream_changes_nothing() -> None:
    lens = OxigraphLens()
    lens.write(
        [GraphChunk([dataset("a"), node("Variable", "v", name=Text("age"))])], dataset_id="a"
    )
    before = str(lens.store)
    variable = node("Variable", "v", name=Text("years"))
    stream = [
        GraphChunk([dataset("a"), variable], [rel("USES_CONCEPT", variable, node("Concept", "c"))])
    ]

    with pytest.raises(ValueError, match="no node"):
        lens.write(stream, dataset_id="a")

    assert str(lens.store) == before


# -- the terms Oxigraph keeps otherwise -----------------------------------------------------


def test_a_language_tag_is_kept_in_lower_case_and_read_in_the_bcp47_case() -> None:
    lens = OxigraphLens()
    variable = node("Variable", "v", label=Text("Age", "EN-us"))
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")

    tags = [quad.object.language for quad in lens.store if isinstance(quad.object, Literal)]
    assert [tag for tag in tags if tag] == ["en-us"]
    read = next(item for item in canonical(lens.read()).nodes if item.key == variable.key)
    assert read.properties["label"] == Text("Age", "en-US")


@pytest.mark.parametrize(
    ("tag", "cased"),
    [
        ("EN", "en"),
        ("en-us", "en-US"),
        ("ZH-HANT-tw", "zh-Hant-TW"),
        ("es-419", "es-419"),
        ("sgn-be-fr", "sgn-BE-FR"),
        ("de-ch-1901", "de-CH-1901"),
        ("en-us-x-twain", "en-US-x-twain"),
        ("en-a-bbbb-x-cc", "en-a-bbbb-x-cc"),
        ("x-ab-abcd", "x-ab-abcd"),
    ],
)
def test_bcp47_case(tag: str, cased: str) -> None:
    assert bcp47_case(tag) == cased


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize("tag", ["a", "en-a"])
def test_a_language_tag_oxigraph_refuses_changes_nothing(tag: str, dry_run: bool) -> None:
    lens = OxigraphLens()
    lens.write([GraphChunk([dataset("a")])], dataset_id="a")
    before = str(lens.store)
    stream = [GraphChunk([dataset("a"), node("Variable", "v", label=Text("Age", tag))])]

    with pytest.raises(ValueError, match=f"Oxigraph refuses the language tag '{tag}'"):
        lens.write(stream, dataset_id="a", dry_run=dry_run)

    assert str(lens.store) == before


@pytest.mark.parametrize(
    "value",
    [
        Triple(NamedNode(EX + "s"), NamedNode(EX + "p"), NamedNode(EX + "o")),
        Literal("x", language="ar", direction=BaseDirection.RTL),
    ],
    ids=["triple term", "base direction"],
)
def test_a_term_rdflib_cannot_hold_is_refused(value: Any) -> None:
    lens = OxigraphLens()
    lens.store.add(Quad(BlankNode("b"), NamedNode(EX + "p"), value))

    with pytest.raises(ValueError, match="holds no triple term or base direction"):
        list(lens.read())
