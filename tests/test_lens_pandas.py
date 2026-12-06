"""Tests for :mod:`ddigraph.lens.pandas`: the laws and rules, and the frames' layout."""

from __future__ import annotations

from typing import Any

import msgspec
import pytest
from test_lens_memory import LawTests, dataset, node, rel

from ddigraph import urn
from ddigraph.conform import canonical
from ddigraph.ir.model import GraphChunk, Node, Relationship, Text

pandas = pytest.importorskip("pandas")

from ddigraph.lens.pandas import (  # noqa: E402
    MEMBERSHIP_COLUMNS,
    NODE_COLUMNS,
    RELATIONSHIP_COLUMNS,
    PandasLens,
)


def _row(frame: Any, **match: object) -> Any:
    rows = frame
    for column, value in match.items():
        rows = rows[rows[column] == value]
    assert len(rows) == 1
    return rows.index[0]


class TestPandasLens(LawTests):
    def make(self) -> PandasLens:
        return PandasLens()

    def set_user_property(self, lens: Any, key: str, name: str, value: str) -> None:
        lens.nodes[name] = None
        lens.nodes.loc[_row(lens.nodes, key=key), name] = value

    def user_property(self, lens: Any, key: str, name: str) -> object:
        return lens.nodes.loc[_row(lens.nodes, key=key), name]

    def set_user_edge_property(self, lens: Any, rel: Relationship, name: str, value: str) -> None:
        lens.relationships[name] = None
        where = _row(lens.relationships, start=rel.start, end=rel.end, ordinal=rel.ordinal)
        lens.relationships.loc[where, name] = value

    def user_edge_property(self, lens: Any, rel: Relationship, name: str) -> object:
        where = _row(lens.relationships, start=rel.start, end=rel.end, ordinal=rel.ordinal)
        return lens.relationships.loc[where, name]

    def holds(self, lens: Any, item: Node) -> bool:
        edges = lens.relationships
        return item.key in {*lens.nodes.key, *lens.memberships.key, *edges.start, *edges.end}


def test_the_frames_hold_one_row_per_node_membership_and_relationship() -> None:
    lens = PandasLens()
    variable = node("Variable", "v", line=4, name=Text("age"), label=Text("Age", "en"))
    category = node("Category", "c", unresolved="not_in_file")
    uses = rel("USES_CATEGORY", variable, category, ordinal=0, resolution="exact")
    home = dataset("a")
    lens.write([GraphChunk([home, variable, category], [uses])], dataset_id="a")

    nodes = lens.nodes.set_index("key")
    properties = ["dataset_id", "key_scheme", "label", "label_lang", "name"]
    assert list(lens.nodes.columns) == [*NODE_COLUMNS, *properties]
    assert list(lens.nodes.key) == sorted([home.key, variable.key, category.key])
    assert nodes.loc[variable.key, "identity"] == urn.text(variable.identity)
    assert nodes.loc[variable.key, ["node_labels", "label", "label_lang", "name"]].tolist() == [
        ["Variable"],
        "Age",
        "en",
        "age",
    ]
    assert nodes.loc[category.key, "unresolved_reason"] == "not_in_file"
    assert nodes.loc[home.key, ["source", "flavor", "line"]].tolist() == [
        "hand.xml",
        "codebook",
        None,
    ]
    assert nodes.loc[variable.key, "source"] is None
    assert lens.memberships.to_dict("records") == [
        {"key": key, "dataset_id": "a", "source": "hand.xml", "flavor": "codebook", "line": line}
        for key, line in sorted([(variable.key, 4), (category.key, None)])
    ]
    assert list(lens.memberships.columns) == list(MEMBERSHIP_COLUMNS)
    assert lens.relationships.to_dict("records") == [
        {
            "start": variable.key,
            "type": "USES_CATEGORY",
            "end": category.key,
            "ordinal": 0,
            "resolution": "exact",
        }
    ]
    assert list(lens.relationships.columns) == list(RELATIONSHIP_COLUMNS)


def test_a_node_two_flavors_hold_lists_a_label_of_each() -> None:
    lens = PandasLens()
    lens.write([GraphChunk([node("Category", "c", flavor="lifecycle")])], dataset_id="a")
    lens.write([GraphChunk([node("CDICategory", "c", flavor="cdi")])], dataset_id="b")

    assert lens.nodes.node_labels.tolist() == [["CDICategory", "Category"]]


def test_every_column_holds_python_objects_so_an_int_column_with_gaps_stays_int() -> None:
    lens = PandasLens()
    counted = node("Sequence", "s", flavor="lifecycle", construct_count=3)
    lens.write([GraphChunk([counted, node("Sequence", "t", flavor="lifecycle")])], dataset_id="a")

    assert {str(dtype) for dtype in lens.nodes.dtypes} == {"object"}
    assert type(lens.nodes.set_index("key").loc[counted.key, "construct_count"]) is int
    assert lens.memberships.line.tolist() == [None, None]


def test_a_failing_write_leaves_the_frames_as_they_were() -> None:
    lens = PandasLens()
    lens.write([GraphChunk([dataset("a")])], dataset_id="a")
    before = [frame.copy() for frame in (lens.nodes, lens.memberships, lens.relationships)]
    orphan = msgspec.structs.replace(node("Variable", "late"), provenance=None)

    with pytest.raises(ValueError):
        lens.write([GraphChunk([node("Variable", "early")]), GraphChunk([orphan])], dataset_id="a")

    for old, new in zip(before, (lens.nodes, lens.memberships, lens.relationships), strict=True):
        assert old.equals(new)


def test_a_missing_cell_a_user_writes_as_nan_reads_as_missing() -> None:
    lens = PandasLens()
    variable = node("Variable", "v", name=Text("age"))
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")
    lens.nodes["name"] = float("nan")
    lens.nodes["embedding"] = pandas.NA

    form = canonical(lens.read(dataset_id="a"))

    assert next(item for item in form.nodes if item.key == variable.key).properties == {}
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")
    assert lens.nodes.embedding.tolist() == [None, None]  # an empty column a user made stays


def test_a_node_whose_membership_rows_a_user_deleted_is_in_no_dataset() -> None:
    lens = PandasLens()
    variable = node("Variable", "v")
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")
    lens.memberships = lens.memberships.iloc[0:0]

    assert [item.label for item in canonical(lens.read()).nodes] == ["Dataset"]
    assert lens.purge("a") == 1
