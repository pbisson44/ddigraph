"""Tests for :mod:`ddigraph.lens.networkx`: the laws and rules, and the graph's layout."""

from __future__ import annotations

from typing import Any

import pytest
from test_lens_memory import LawTests, dataset, node, rel

from ddigraph import urn
from ddigraph.conform import canonical, diff
from ddigraph.ir.model import GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.schema._generated.model import NODE_PROPERTIES

networkx = pytest.importorskip("networkx")

from ddigraph.lens.networkx import SYSTEM_ATTRIBUTES, NetworkXLens  # noqa: E402


class TestNetworkXLens(LawTests):
    def make(self) -> NetworkXLens:
        return NetworkXLens()

    def set_user_property(self, lens: Any, key: str, name: str, value: str) -> None:
        lens.graph.nodes[key][name] = value

    def user_property(self, lens: Any, key: str, name: str) -> object:
        return lens.graph.nodes[key].get(name)

    def set_user_edge_property(self, lens: Any, rel: Relationship, name: str, value: str) -> None:
        lens.graph.edges[rel.start, rel.end, (rel.type, rel.ordinal)][name] = value

    def user_edge_property(self, lens: Any, rel: Relationship, name: str) -> object:
        return lens.graph.edges[rel.start, rel.end, (rel.type, rel.ordinal)].get(name)

    def holds(self, lens: Any, item: Node) -> bool:
        return item.key in lens.graph


def test_nodes_are_keyed_by_key_and_edges_by_type_and_ordinal() -> None:
    lens = NetworkXLens()
    variable = node("Variable", "v", line=4, name=Text("age"), label=Text("Age", "en"))
    category = node("Category", "c", label=Text("Old"), unresolved="not_in_file")
    edges = [
        rel("USES_CATEGORY", variable, category, ordinal=0, resolution="exact"),
        rel("USES_CATEGORY", variable, category, ordinal=1),
    ]
    home = dataset("a")
    lens.write([GraphChunk([home, variable, category], edges)], dataset_id="a")

    assert lens.graph.nodes[variable.key] == {
        "node_labels": ["Variable"],
        "identity": urn.text(variable.identity),
        "name": "age",
        "label": "Age",
        "label_lang": "en",
        "memberships": {"a": Provenance("hand.xml", "codebook", 4)},
    }
    assert lens.graph.nodes[category.key]["unresolved_reason"] == "not_in_file"
    assert "label_lang" not in lens.graph.nodes[category.key]
    assert lens.graph.nodes[home.key]["provenance"] == home.provenance
    assert "memberships" not in lens.graph.nodes[home.key]
    assert sorted(lens.graph.edges(keys=True, data=True)) == [
        (variable.key, category.key, ("USES_CATEGORY", 0), {"resolution": "exact"}),
        (variable.key, category.key, ("USES_CATEGORY", 1), {}),
    ]


def test_a_node_two_flavors_hold_lists_a_label_of_each() -> None:
    lens = NetworkXLens()
    lens.write([GraphChunk([node("Category", "c", flavor="lifecycle")])], dataset_id="a")
    lens.write([GraphChunk([node("CDICategory", "c", flavor="cdi")])], dataset_id="b")

    assert lens.graph.nodes[node("Category", "c").key]["node_labels"] == ["CDICategory", "Category"]


def test_the_lens_writes_to_the_graph_it_is_given() -> None:
    graph = networkx.MultiDiGraph()
    graph.add_node("user")
    variable, concept = node("Variable", "v"), node("Concept", "c")
    stream = [
        GraphChunk([dataset("a"), variable, concept], [rel("USES_CONCEPT", variable, concept)])
    ]

    lens = NetworkXLens(graph)
    lens.write(stream, dataset_id="a")
    lens.write([GraphChunk([dataset("b")])], dataset_id="b")

    assert lens.graph is graph
    assert set(graph) == {"user", dataset("a").key, dataset("b").key, variable.key, concept.key}
    # The user's own edges: an int key, a type the spec lacks, and one from their node.
    weighted = graph.add_edge(variable.key, concept.key, weight=0.9)
    graph.add_edge(variable.key, concept.key, key=("SIMILAR_TO", None), weight=0.5)
    graph.add_edge("user", variable.key, key=("USES_CONCEPT", None))
    assert diff(canonical(stream), canonical(lens.read(dataset_id="a"))) == []
    assert len(canonical(lens.read()).nodes) == 4
    assert lens.purge("b") == 1
    assert "user" in graph
    assert graph.edges[variable.key, concept.key, weighted] == {"weight": 0.9}
    assert graph.has_edge("user", variable.key, ("USES_CONCEPT", None))
    assert lens.purge("a") == 3
    assert set(graph) == {"user"}  # a node goes with its edges, a user's included


def test_lists_are_copied_in_and_out() -> None:
    lens = NetworkXLens()
    references = ["a", "b"]
    variable = node("Variable", "v", external_references=references)
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")
    references.append("c")

    read = next(i for c in lens.read() for i in c.nodes if i.key == variable.key)
    assert read.properties["external_references"] == ["a", "b"]
    given = read.properties["external_references"]
    assert isinstance(given, list)
    given.append("z")
    assert lens.graph.nodes[variable.key]["external_references"] == ["a", "b"]


def test_a_reload_removes_an_old_language() -> None:
    lens = NetworkXLens()
    lens.write(
        [GraphChunk([dataset("a"), node("Variable", "v", label=Text("Age", "en"))])], dataset_id="a"
    )

    lens.write(
        [GraphChunk([dataset("a"), node("Variable", "v", label=Text("Age"))])], dataset_id="a"
    )

    assert "label_lang" not in lens.graph.nodes[node("Variable", "v").key]


def test_the_system_attributes_are_no_property_names() -> None:
    names = {prop.name for spec in NODE_PROPERTIES.values() for prop in spec}
    texts = {f"{prop.name}_lang" for spec in NODE_PROPERTIES.values() for prop in spec}
    assert not set(SYSTEM_ATTRIBUTES) & (names | texts)
    assert not names & texts
