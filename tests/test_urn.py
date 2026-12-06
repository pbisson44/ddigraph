"""Tests for ``ddigraph.urn``: identity text forms, keys, content hashes, versions.

The properties: the text form is injective and :func:`parse` is its exact
inverse, keys are stable, and versions order by value.
``tests/fixtures/urn_golden.json`` pins the text forms, keys, content hashes
and version order for ports such as the Rust core.
"""

from __future__ import annotations

import builtins
import json
import re
import sys
from pathlib import Path
from typing import Any

import blake3
import msgspec
import pytest
from hypothesis import given, strategies as st

import ddigraph.urn as urn_module
from ddigraph.ir.model import Text
from ddigraph.urn import (
    KEY_SCHEME,
    Derived,
    Identity,
    Scoped,
    Urn,
    content_hash,
    key,
    parse,
    text,
    version_key,
)

GOLDEN = Path(__file__).parent / "fixtures" / "urn_golden.json"

#: One percent-encoded component, as :func:`text` writes it.
_COMPONENT = re.compile(r"(?:[A-Za-z0-9._~-]|%[0-9A-F]{2})+")
_HEX32 = re.compile(r"[0-9a-f]{32}")


def _identities(components: st.SearchStrategy[str]) -> st.SearchStrategy[Identity]:
    """Return identities of every kind, built from ``components``."""
    return st.one_of(
        st.builds(Urn, components, components, components),
        st.builds(Scoped, components, components),
        st.builds(Derived, components, components, components, st.integers(0, 2**64 - 1)),
    )


#: Any identity: components are any non-empty text (no lone surrogates).
identities = _identities(st.text(min_size=1))
#: Identities from a tiny alphabet heavy in separators and escapes, so
#: near-collisions such as ``Urn("a:b", "c", ...)`` and ``Urn("a", "b:c", ...)``
#: come up often.
tricky = _identities(st.text(alphabet="a:%A~ é", min_size=1, max_size=3))


def _golden() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(GOLDEN.read_text(encoding="utf-8"))
    return data


def _text_values(value: Any) -> Any:
    """Turn the golden file's ``{"value", "lang"}`` objects back into ``Text``."""
    if isinstance(value, dict):
        return Text(value["value"], value["lang"])
    if isinstance(value, list):
        return [_text_values(item) for item in value]
    return value


# -- text and parse ----------------------------------------------------------


@given(identities)
def test_parse_reverses_text(identity: Identity) -> None:
    assert parse(text(identity)) == identity


@given(tricky, tricky)
def test_distinct_identities_have_distinct_text(a: Identity, b: Identity) -> None:
    assert (text(a) == text(b)) == (a == b)


@given(identities)
def test_every_component_is_percent_encoded(identity: Identity) -> None:
    kind_prefix = {"Urn": 2, "Scoped": 3, "Derived": 3}[type(identity).__name__]
    components = text(identity).split(":")[kind_prefix:]
    if isinstance(identity, Derived):
        assert components.pop() == str(identity.ordinal)
    assert all(_COMPONENT.fullmatch(component) for component in components)


@pytest.mark.parametrize(
    ("identity", "expected"),
    [
        (Urn("int.example", "V1", "1.0"), "urn:ddi:int.example:V1:1.0"),
        (Urn("a:b", "c", "1"), "urn:ddi:a%3Ab:c:1"),
        (Urn("a", "b:c", "1"), "urn:ddi:a:b%3Ac:1"),
        (Scoped("demo", "100% sure"), "urn:ddigraph:scoped:demo:100%25%20sure"),
        (Scoped("demo", "é~"), "urn:ddigraph:scoped:demo:%C3%A9~"),
        (Derived("k", "universe", "h", 0), "urn:ddigraph:derived:k:universe:h:0"),
        (Derived("k", "r/s", "h", 12), "urn:ddigraph:derived:k:r%2Fs:h:12"),
    ],
)
def test_text_form(identity: Identity, expected: str) -> None:
    assert text(identity) == expected


@given(
    st.sampled_from(["urn:ddi:", "urn:ddigraph:scoped:", "urn:ddigraph:derived:", "urn:"]),
    st.text(alphabet="aA:%0123456789fF-~ é", max_size=16),
)
def test_parse_accepts_only_what_text_writes(prefix: str, rest: str) -> None:
    """``parse`` is the exact inverse: whatever it accepts, ``text`` writes back."""
    value = prefix + rest
    try:
        identity = parse(value)
    except ValueError:
        return
    assert text(identity) == value


@pytest.mark.parametrize(
    "value",
    [
        "",
        "urn",
        "urn:ddi:a:b",
        "urn:ddi:a:b:c:d",
        "URN:ddi:a:b:c",
        "urn:DDI:a:b:c",
        "urn:isbn:a:b:c",
        "urn:ddigraph:other:a:b",
        "urn:ddigraph:scoped:a",
        "urn:ddigraph:scoped:a:b:c",
        "urn:ddigraph:derived:a:b:c",
        "urn:ddigraph:derived:a:b:c:0:0",
        " urn:ddi:a:b:c",
        "urn:ddi:a:b:c ",
        "urn:ddi::b:c",
        "urn:ddi:a::c",
        "urn:ddi:a:b:",
        "urn:ddigraph:scoped::b",
        "urn:ddigraph:derived:a::c:0",
        "urn:ddi:a%3a:b:c",
        "urn:ddi:%c3%a9:b:c",
        "urn:ddi:%41:b:c",
        "urn:ddi:%7E:b:c",
        "urn:ddi:%:b:c",
        "urn:ddi:%4:b:c",
        "urn:ddi:%zz:b:c",
        "urn:ddi:%FF:b:c",
        "urn:ddi:%C3:b:c",
        "urn:ddi:é:b:c",
        "urn:ddi:a b:b:c",
        "urn:ddi:a/b:b:c",
        "urn:ddi:a\ud800:b:c",
        "urn:ddigraph:derived:a:b:c:",
        "urn:ddigraph:derived:a:b:c:-1",
        "urn:ddigraph:derived:a:b:c:01",
        "urn:ddigraph:derived:a:b:c:+1",
        "urn:ddigraph:derived:a:b:c:1.0",
        "urn:ddigraph:derived:a:b:c:x",
        "urn:ddigraph:derived:a:b:c:%31",
        "urn:ddigraph:derived:a:b:c:18446744073709551616",
        "urn:ddigraph:derived:a:b:c:" + "9" * 5000,
        "urn:ddigraph:derived:a:b:c:\u0661",
    ],
)
def test_parse_refuses_malformed_text(value: str) -> None:
    with pytest.raises(ValueError):
        parse(value)


def test_parse_refuses_a_long_ordinal_before_converting_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """int() on a long digit string is slow, or raises, by PYTHONINTMAXSTRDIGITS."""
    seen: list[str] = []

    def spy(value: str) -> int:
        seen.append(value)
        return builtins.int(value)

    monkeypatch.setattr(urn_module, "int", spy, raising=False)

    with pytest.raises(ValueError):
        parse("urn:ddigraph:derived:a:b:c:" + "9" * 21)

    assert seen == []


@pytest.mark.parametrize(
    "identity",
    [
        Urn("", "b", "c"),
        Urn("a", "", "c"),
        Urn("a", "b", ""),
        Scoped("", "b"),
        Scoped("a", ""),
        Derived("", "b", "c", 0),
        Derived("a", "", "c", 0),
        Derived("a", "b", "", 0),
        Derived("a", "b", "c", -1),
        Derived("a", "b", "c", 2**64),
        Derived("a", "b", "c", True),
        Derived("a", "b", "c", "1"),  # type: ignore[arg-type]
        Urn("a\ud800", "b", "c"),
    ],
)
def test_text_refuses_what_parse_would_refuse(identity: Identity) -> None:
    with pytest.raises(ValueError):
        text(identity)
    with pytest.raises(ValueError):
        key(identity)


def test_text_refuses_a_non_identity() -> None:
    with pytest.raises(TypeError):
        text("urn:ddi:a:b:c")  # type: ignore[arg-type]


@given(identities)
def test_identity_round_trips_through_msgspec(identity: Identity) -> None:
    """The tag keeps the kind, so a decoded identity is the right class."""
    assert msgspec.json.decode(msgspec.json.encode(identity), type=Identity) == identity
    assert msgspec.msgpack.decode(msgspec.msgpack.encode(identity), type=Identity) == identity


# -- key ---------------------------------------------------------------------


def test_key_scheme() -> None:
    assert KEY_SCHEME == "b3-128/1"


@given(identities)
def test_key_is_32_lowercase_hex(identity: Identity) -> None:
    assert _HEX32.fullmatch(key(identity))


@given(identities)
def test_key_is_blake3_128_of_the_text(identity: Identity) -> None:
    expected = blake3.blake3(text(identity).encode("utf-8")).hexdigest(length=16)
    assert key(identity) == expected
    assert key(parse(text(identity))) == expected


@given(tricky, tricky)
def test_distinct_identities_have_distinct_keys(a: Identity, b: Identity) -> None:
    assert (key(a) == key(b)) == (a == b)


# -- golden vectors ----------------------------------------------------------


def test_golden_vectors_still_hold() -> None:
    golden = _golden()
    assert golden["key_scheme"] == KEY_SCHEME
    for vector in golden["identities"]:
        identity = msgspec.convert(vector["identity"], Identity)
        assert text(identity) == vector["text"]
        assert parse(vector["text"]) == identity
        assert key(identity) == vector["key"]


def test_golden_vectors_cover_the_hard_cases() -> None:
    """The file stays useful to a port only if it keeps its awkward cases."""
    vectors = _golden()["identities"]
    assert len(vectors) >= 50
    assert {vector["identity"]["type"] for vector in vectors} == {"urn", "scoped", "derived"}
    components = [
        value
        for vector in vectors
        for name, value in vector["identity"].items()
        if name != "type" and isinstance(value, str)
    ]
    assert any(not value.isascii() for value in components)
    assert any(ord(char) > 0xFFFF for value in components for char in value)
    for char in ":% ":
        assert any(char in value for value in components), char
    assert any(len(value) >= 200 for value in components)
    assert {vector["identity"].get("ordinal", 0) for vector in vectors} >= {0, 1, 2**64 - 1}


def test_golden_version_order_still_holds() -> None:
    groups: list[list[str]] = _golden()["version_order"]["groups"]
    ranked = [(rank, version) for rank, group in enumerate(groups) for version in group]
    assert len(ranked) >= 30
    assert any(len(part) > 39 for _, version in ranked for part in re.split(r"[.-]", version))
    for rank_a, a in ranked:
        for rank_b, b in ranked:
            assert (version_key(a) < version_key(b)) == (rank_a < rank_b), (a, b)
            assert (version_key(a) == version_key(b)) == (rank_a == rank_b), (a, b)


def test_golden_content_hashes_still_hold() -> None:
    for vector in _golden()["content_hash"]["vectors"]:
        properties = {name: _text_values(value) for name, value in vector["properties"].items()}
        encoding = bytes.fromhex(vector["msgpack"])
        assert content_hash(properties) == vector["content_hash"]
        assert blake3.blake3(encoding).hexdigest(length=16) == vector["content_hash"]


# -- content_hash ------------------------------------------------------------

_scalars = st.one_of(
    st.text(max_size=5),
    st.integers(-(2**63), 2**64 - 1),
    st.floats(allow_nan=False),
    st.booleans(),
    st.builds(Text, st.text(max_size=5), st.none() | st.sampled_from(["en", "fr"])),
)
_properties = st.dictionaries(
    st.text(max_size=5), st.one_of(_scalars, st.lists(_scalars, min_size=1, max_size=3))
)


@given(_properties)
def test_content_hash_ignores_key_order(properties: dict[str, object]) -> None:
    reordered = dict(reversed(list(properties.items())))
    assert content_hash(reordered) == content_hash(properties)
    assert _HEX32.fullmatch(content_hash(properties))


@given(_properties)
def test_content_hash_drops_none_and_empty_lists(properties: dict[str, object]) -> None:
    padded = {**properties, "\x00none": None, "\x00empty": []}
    assert content_hash(padded) == content_hash(properties)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ({"label": "Yes"}, {"label": Text("Yes")}),
        ({"label": Text("Yes", "en")}, {"label": Text("Yes", "fr")}),
        ({"label": Text("Yes", "en")}, {"label": ["Yes", "en"]}),
        ({"codes": ["1", "2"]}, {"codes": ["2", "1"]}),
        ({"n": 1}, {"n": 1.0}),
        ({"n": 1}, {"n": True}),
        ({"n": 1}, {"n": "1"}),
        ({"a": "x"}, {"b": "x"}),
        ({"a": ""}, {}),
        ({"a": 0}, {}),
    ],
)
def test_content_hash_tells_values_apart(a: dict[str, object], b: dict[str, object]) -> None:
    assert content_hash(a) != content_hash(b)


def test_content_hash_refuses_an_integer_msgpack_cannot_hold() -> None:
    with pytest.raises(OverflowError):
        content_hash({"n": 2**64})


def test_content_hash_of_a_struct_is_the_hash_of_its_fields() -> None:
    assert content_hash(Text("Yes", "en")) == content_hash({"value": "Yes", "lang": "en"})
    assert content_hash(Text("Yes")) == content_hash({"value": "Yes"})
    assert content_hash(Urn("a", "b", "c")) == content_hash(
        {"agency": "a", "id": "b", "version": "c"}
    )


# -- version_key -------------------------------------------------------------


@pytest.mark.parametrize(
    ("lower", "higher"),
    [
        ("1.9.0", "1.10.0"),
        ("1.0", "1.0.0"),
        ("1.0", "1.0.1"),
        ("1.99", "2"),
        ("9", "10"),
        ("1.0", "1.a"),
        ("1.a", "1.b"),
        ("1.0", "1.0-beta"),
        ("1-9", "1-10"),
        ("0", ""),
        ("1.9", "1.\u0661"),  # ARABIC-INDIC DIGIT ONE is text, not a number
        ("1.9", "1.\u00b2"),  # so is SUPERSCRIPT TWO
        ("1.B", "1.a"),  # text compares by code point, so case matters
        ("1_10", "1_9"),  # an underscore is not a separator: one text part
    ],
)
def test_version_key_orders_by_value(lower: str, higher: str) -> None:
    assert version_key(lower) < version_key(higher)


@pytest.mark.parametrize(("a", "b"), [("1.0", "1-0"), ("1.00", "1.0"), ("01", "1")])
def test_version_key_ties_on_equal_values(a: str, b: str) -> None:
    assert version_key(a) == version_key(b)


def test_version_key_compares_parts_of_any_length() -> None:
    """No part is too long, whatever the interpreter's integer digit limit."""
    limit = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(640)  # the lowest limit Python allows
    try:
        assert version_key("1." + "9" * 4999) < version_key("1.1" + "0" * 4999)
        assert version_key("1." + "0" * 5000 + "7") == version_key("1.7")
    finally:
        sys.set_int_max_str_digits(limit)


@given(
    st.lists(st.integers(min_value=0, max_value=10**6), min_size=1, max_size=5),
    st.lists(st.integers(min_value=0, max_value=10**6), min_size=1, max_size=5),
)
def test_version_key_agrees_with_numeric_order(a: list[int], b: list[int]) -> None:
    key_a = version_key(".".join(map(str, a)))
    key_b = version_key(".".join(map(str, b)))
    assert (key_a < key_b, key_a == key_b) == (a < b, a == b)


_versions = st.text(alphabet="019.-aZ", max_size=8)


@given(_versions, _versions, _versions)
def test_version_key_is_a_total_order(a: str, b: str, c: str) -> None:
    key_a, key_b, key_c = version_key(a), version_key(b), version_key(c)
    assert [key_a < key_b, key_a == key_b, key_a > key_b].count(True) == 1
    if key_a <= key_b and key_b <= key_c:
        assert key_a <= key_c
    ordered = sorted([a, b, c], key=version_key)
    assert [version_key(v) for v in ordered] == sorted([key_a, key_b, key_c])


@pytest.mark.parametrize(
    "identity", [Urn("a", "i", "1"), Scoped("d", "v1"), Derived("p" * 32, "role", "h" * 32, 2)]
)
def test_an_identity_is_frozen_and_hashable(identity: Identity) -> None:
    """Nodes are keyed and compared by identity, so an identity never changes."""
    assert hash(identity) == hash(msgspec.structs.replace(identity))
    first = msgspec.structs.fields(identity)[0].name
    with pytest.raises(AttributeError):
        setattr(identity, first, "x")


def test_a_derived_identity_counts_from_ordinal_0() -> None:
    plain = Derived("p" * 32, "role", "h" * 32)

    assert plain.ordinal == 0
    assert text(plain) == text(Derived("p" * 32, "role", "h" * 32, 0))


def test_a_numeric_version_part_sorts_before_a_text_part() -> None:
    """``1.0.1`` comes before ``1.0.alpha``, and ``1.0.9`` before ``1.0.10``."""
    ordered = ["1.0.1", "1.0.9", "1.0.10", "1.0.alpha", "1.0.beta"]

    assert sorted(ordered, key=version_key) == ordered
