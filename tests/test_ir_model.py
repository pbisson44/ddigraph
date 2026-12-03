"""Tests for the IR types in ``ddigraph.ir.model``.

Every lens and the store serialise the IR with msgspec, so each type
must come back from msgpack and JSON equal to what went in, with the
identity kind and the ``Text`` values intact.
"""

from __future__ import annotations

from typing import Any

import msgspec
import pytest
from hypothesis import given, strategies as st

from ddigraph.ir.model import (
    Conflict,
    GraphChunk,
    Node,
    ParseReport,
    Provenance,
    Relationship,
    Text,
    joined_texts,
    language_tag,
    split_texts,
    user_id_pairs,
    user_id_properties,
)
from ddigraph.urn import Derived, Identity, Scoped, Urn, key

_CODECS = [
    pytest.param((msgspec.msgpack.encode, msgspec.msgpack.decode), id="msgpack"),
    pytest.param((msgspec.json.encode, msgspec.json.decode), id="json"),
]

_IDENTITIES: list[Identity] = [
    Urn("int.example", "V1", "1.0.0"),
    Scoped("demo", "v:1 é"),
    Derived(key(Scoped("demo", "v1")), "universe", "0" * 32, 2),
]

_PROPERTIES: dict[str, Any] = {
    "name": "AGE",
    "label": Text("Âge", "fr"),
    "untagged": Text("Age"),
    "labels": [Text("Age", "en"), Text("Âge", "fr")],
    "codes": ["2", "1", "3"],
    "count": 3,
    "weight": 0.5,
    "whole": 1.0,
    "required": True,
    "mixed": [1, 2.5, False, "x", Text("y", "de")],
}


def _round_trip(codec: tuple[Any, Any], value: Any, type_: Any) -> Any:
    encode, decode = codec
    return decode(encode(value), type=type_)


@pytest.mark.parametrize("codec", _CODECS)
@pytest.mark.parametrize("identity", _IDENTITIES, ids=lambda identity: type(identity).__name__)
def test_node_round_trips_with_each_identity_kind(
    codec: tuple[Any, Any], identity: Identity
) -> None:
    node = Node(
        key=key(identity),
        label="Variable",
        identity=identity,
        properties=_PROPERTIES,
        provenance=Provenance("survey.xml", "codebook", line=12),
    )
    back = _round_trip(codec, node, Node)
    assert back == node
    assert type(back.identity) is type(identity)


@pytest.mark.parametrize("codec", _CODECS)
def test_property_values_keep_their_types(codec: tuple[Any, Any]) -> None:
    """``1.0`` stays a float, ``True`` a bool, and a ``Text`` a ``Text``."""
    node = Node(key="k", label="Variable", identity=Scoped("demo", "v1"), properties=_PROPERTIES)
    back = _round_trip(codec, node, Node).properties
    assert back == _PROPERTIES
    assert [type(back[name]) for name in ("whole", "required", "count", "label")] == [
        float,
        bool,
        int,
        Text,
    ]
    assert [type(item) for item in back["mixed"]] == [int, float, bool, str, Text]
    assert back["untagged"].lang is None


@pytest.mark.parametrize("codec", _CODECS)
def test_stub_round_trips(codec: tuple[Any, Any]) -> None:
    identity = Urn("int.example", "missing", "1")
    stub = Node(key=key(identity), label="Category", identity=identity, unresolved="not-found")
    back = _round_trip(codec, stub, Node)
    assert back == stub
    assert back.unresolved == "not-found"
    assert back.properties == {}
    assert back.provenance is None


@pytest.mark.parametrize("codec", _CODECS)
def test_chunk_round_trips(codec: tuple[Any, Any]) -> None:
    nodes = [
        Node(key=key(identity), label="Variable", identity=identity) for identity in _IDENTITIES
    ]
    relationships = [
        Relationship("IN_GRID", nodes[0].key, nodes[1].key, ordinal=0, resolution="exact"),
        Relationship("IN_GRID", nodes[0].key, nodes[1].key, ordinal=1, resolution="exact"),
        Relationship("HAS", nodes[1].key, nodes[2].key, properties={"role": Text("x", "en")}),
    ]
    chunk = GraphChunk(nodes=nodes, relationships=relationships)
    assert _round_trip(codec, chunk, GraphChunk) == chunk


@pytest.mark.parametrize("codec", _CODECS)
def test_parse_report_round_trips(codec: tuple[Any, Any]) -> None:
    report = ParseReport(
        conflicts=[Conflict("k", "Variable", Provenance("a.xml", "codebook", 3), None)],
        references=5,
        resolved=3,
        unresolved={"not-found": 1, "other-agency": 1},
    )
    assert _round_trip(codec, report, ParseReport) == report


_texts = st.builds(Text, st.text(), st.none() | st.text(min_size=1))
_scalars = st.one_of(
    st.text(),
    st.integers(-(2**63), 2**64 - 1),
    st.floats(allow_nan=False, allow_infinity=False),
    st.booleans(),
    _texts,
)
_values = st.one_of(_scalars, st.lists(_scalars, min_size=1, max_size=4))


@pytest.mark.parametrize("codec", _CODECS)
@given(properties=st.dictionaries(st.text(), _values, max_size=5))
def test_any_property_values_round_trip(codec: tuple[Any, Any], properties: dict[str, Any]) -> None:
    node = Node(key="k", label="L", identity=Scoped("demo", "v1"), properties=properties)
    assert _round_trip(codec, node, Node) == node


def test_identity_tag_selects_the_kind() -> None:
    """A JSON identity names its kind in ``type``, and a wrong kind is refused."""
    encoded = msgspec.json.encode(Node(key="k", label="L", identity=Scoped("demo", "v1")))
    assert b'"identity":{"type":"scoped","dataset":"demo","local_id":"v1"}' in encoded
    with pytest.raises(msgspec.ValidationError):
        msgspec.json.decode(encoded.replace(b'"scoped"', b'"other"'), type=Node)


def test_graph_chunk_truthiness() -> None:
    node = Node(key="k", label="L", identity=Scoped("demo", "v1"))
    assert not GraphChunk()
    assert GraphChunk(nodes=[node])
    assert GraphChunk(relationships=[Relationship("HAS", "a", "b")])


def test_parse_report_defaults() -> None:
    report = ParseReport()
    assert report.conflicts == []
    assert report.references == 0
    assert report.resolved == 0
    assert report.unresolved == {}
    other = ParseReport()
    report.conflicts.append(Conflict("k", "L"))
    report.unresolved["not-found"] = 1
    assert other.conflicts == []
    assert other.unresolved == {}


def test_defaults_are_absent_values() -> None:
    node = Node(key="k", label="L", identity=Scoped("demo", "v1"))
    assert (node.properties, node.provenance, node.unresolved) == ({}, None, None)
    rel = Relationship("HAS", "a", "b")
    assert (rel.properties, rel.ordinal, rel.resolution) == ({}, None, None)
    assert Provenance("a.xml", "cdi").line is None
    assert Text("x").lang is None


@pytest.mark.parametrize(
    ("given", "tag"),
    [
        ("en", "en"),
        ("zh-Hant-TW", "zh-Hant-TW"),
        ("en_US", "en-US"),
        (" fr-CA ", "fr-CA"),
        ("", None),
        (None, None),
        ("not a tag", None),
        ("toolongtag", None),
    ],
)
def test_a_language_is_a_tag_or_none(given: str | None, tag: str | None) -> None:
    assert language_tag(given) == tag


def test_a_language_tag_has_at_most_255_characters() -> None:
    longest = "a" + "-abcdefgh" * 28 + "-x"

    assert len(longest) == 255
    assert language_tag(f" {longest} ") == longest
    assert language_tag(longest + "y") is None


# -- a text property's translations ------------------------------------------------


def test_the_primary_text_is_the_one_whose_tag_sorts_first() -> None:
    """French then English gives English: the order of the file does not choose."""
    found = split_texts("label", [Text("Oui", "fr"), Text("Yes", "en")])
    assert found == {
        "label": Text("Yes", "en"),
        "label_translations": ["Oui"],
        "label_translation_langs": ["fr"],
    }


def test_a_text_with_no_language_is_the_primary_one() -> None:
    texts = [Text("Yes", "en"), Text("Oui", "fr"), Text("Ja")]
    found = split_texts("label", texts)
    assert found["label"] == Text("Ja")
    assert found["label_translations"] == ["Yes", "Oui"]
    assert found["label_translation_langs"] == ["en", "fr"]


def test_each_language_keeps_its_first_text_and_tags_ignore_case() -> None:
    texts = [Text("One", "en"), Text("Un"), Text("Two", "EN"), Text("Deux"), Text("Uno", "es")]
    assert split_texts("name", texts) == {
        "name": Text("Un"),
        "name_translations": ["One", "Uno"],
        "name_translation_langs": ["en", "es"],
    }


def test_one_text_has_no_translations_and_none_has_nothing() -> None:
    assert split_texts("name", [Text("One", "en")]) == {"name": Text("One", "en")}
    assert split_texts("name", []) == {}


def test_the_texts_join_back_in_order() -> None:
    texts = [Text("Oui", "fr"), Text("Yes", "en"), Text("Ja")]
    assert joined_texts(split_texts("label", texts), "label") == [
        Text("Ja"),
        Text("Yes", "en"),
        Text("Oui", "fr"),
    ]
    assert joined_texts({}, "label") == []


_YES = Text("Yes", "en")


@pytest.mark.parametrize(
    "properties",
    [
        {"label_translations": ["Oui"], "label_translation_langs": ["fr"]},
        {"label": "Yes"},
        {"label": _YES, "label_translations": ["Oui"]},
        {"label": _YES, "label_translations": [1], "label_translation_langs": ["fr"]},
        {"label": _YES, "label_translations": ["Ja"], "label_translation_langs": [""]},
        {"label": Text("Y", "fr"), "label_translations": ["O"], "label_translation_langs": ["en"]},
        {"label": _YES, "label_translations": ["Y"], "label_translation_langs": ["EN"]},
    ],
    ids=[
        "no-primary",
        "not-a-text",
        "unpaired",
        "not-strings",
        "no-language",
        "primary-sorts-after",
        "language-twice",
    ],
)
def test_broken_translations_are_refused(properties: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        joined_texts(properties, "label")


def test_user_ids_are_sorted_by_type_then_value_each_once() -> None:
    pairs = [("SSME", "CL5"), ("IMDB", "100"), ("", "plain"), ("IMDB", "100"), ("IMDB", "099")]
    found = user_id_properties(pairs)
    assert found == {
        "user_ids": ["plain", "099", "100", "CL5"],
        "user_id_types": ["", "IMDB", "IMDB", "SSME"],
    }
    assert user_id_pairs(found) == sorted(set(pairs))
    assert user_id_properties([]) == {}
    assert user_id_pairs({}) == []


@pytest.mark.parametrize(
    ("properties", "message"),
    [
        ({"user_ids": ["1"]}, "do not pair up"),
        ({"user_id_types": [""]}, "do not pair up"),
        ({"user_ids": ["1", "2"], "user_id_types": [""]}, "do not pair up"),
        ({"user_ids": "1", "user_id_types": ""}, "do not pair up"),
        ({"user_ids": [""], "user_id_types": [""]}, "non-empty strings"),
        ({"user_ids": [1], "user_id_types": [""]}, "non-empty strings"),
        ({"user_ids": ["1"], "user_id_types": [None]}, "non-empty strings"),
        ({"user_ids": ["2", "1"], "user_id_types": ["", ""]}, "not sorted"),
        ({"user_ids": ["1", "1"], "user_id_types": ["A", "A"]}, "not sorted"),
        ({"user_ids": ["1", "1"], "user_id_types": ["B", "A"]}, "not sorted"),
    ],
    ids=[
        "no-types",
        "no-values",
        "lengths",
        "not-lists",
        "empty-value",
        "not-a-string",
        "type-not-a-string",
        "values-unsorted",
        "twice",
        "types-unsorted",
    ],
)
def test_broken_user_ids_are_refused(properties: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        user_id_pairs(properties)
