"""Tests for ``ddigraph.query``: the typed query, its compilers and the reference evaluator.

The evaluator is the oracle, so its semantics are pinned here on a small
hand-made graph (:func:`stream`): multisets and homomorphism, SQL's unknown,
text and languages, walks for a reach, the order of missing values, and the
dataset restriction. Every engine without a server (the RDF lens, through a
Turtle file too, and the Oxigraph lens) must then give the same rows, on
hand-written queries and on generated ones. ``tests/test_query_live.py``
does the same on Neo4j.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import msgspec
import pytest
from hypothesis import example, given, settings, strategies as st

from ddigraph import ir, urn
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.lens import Lens
from ddigraph.lens.memory import MemoryLens
from ddigraph.query import (
    Count,
    EdgePattern,
    Lang,
    NodePattern,
    Order,
    Pattern,
    Query,
    Row,
    and_,
    asc,
    compare,
    count,
    desc,
    edge,
    evaluate,
    exists,
    generate,
    is_in,
    key,
    lang,
    missing,
    node,
    not_,
    or_,
    prop,
    run,
    to_cypher,
    to_sparql,
)
from ddigraph.query.evaluate import order_key
from ddigraph.query.generate import NO_DATASET
from ddigraph.query.model import And, Compare, Exists, Filter, In, Missing, Not, Or, filters, owned
from ddigraph.query.sparql import _string
from ddigraph.rdf import vocabulary

FIXTURES = Path(__file__).parent / "fixtures"

# --- the test graph ---------------------------------------------------------------------------


def dataset_node(dataset_id: str, flavor: str = "lifecycle") -> Node:
    """Return a stream's Dataset node, as the frontends make it."""
    identity = urn.Scoped(dataset_id, DATASET_LOCAL_ID)
    properties: dict[str, Any] = {"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME}
    return Node(
        urn.key(identity), "Dataset", identity, properties, Provenance(f"{dataset_id}.xml", flavor)
    )


def item(
    kind: str, ddi_id: str, flavor: str = "lifecycle", source: str = "a.xml", /, **values: Any
) -> Node:
    """Return a node of a label, by the URN of ``ddi_id`` in agency ``ex``."""
    identity = urn.Urn("ex", ddi_id, "1")
    return Node(urn.key(identity), kind, identity, values, Provenance(source, flavor))


def k(ddi_id: str) -> str:
    """Return the key of :func:`item`'s node."""
    return urn.key(urn.Urn("ex", ddi_id, "1"))


def rel(type_: str, start: str, end: str, ordinal: int | None = None) -> Relationship:
    return Relationship(type_, k(start), k(end), ordinal=ordinal)


#: Dataset ``a``: three variables, two concepts, two code lists and three sequences.
#: ``s1`` has a BASED_ON self-loop, and BASED_ON runs s1 -> s2 -> s3; HAS_CONSTRUCT
#: joins s1 to s2 twice (ordinals 0 and 1) and runs s2 -> s3 -> s1, a cycle.
NODES_A = [
    item("Variable", "v1", name=Text("age"), label=Text("Age", "en")),
    item("Variable", "v2", name=Text("sex"), label=Text("Sex")),
    item("Variable", "v3", label=Text("Âge", "fr")),
    item("Concept", "c1", label=Text("Age", "de-CH")),
    item("Concept", "c2"),
    item("CodeList", "l1", code_count=3, label=Text("Codes", "en")),
    item("CodeList", "l2", code_count=10, name=Text("z")),
    item("Sequence", "s1", construct_count=2),
    item("Sequence", "s2", construct_count=1),
    item("Sequence", "s3"),
]
RELATIONSHIPS_A = [
    rel("USES_CONCEPT", "v1", "c1"),
    rel("USES_CONCEPT", "v2", "c1"),
    rel("USES_CONCEPT", "v3", "c2"),
    rel("USES_CODELIST", "v1", "l1"),
    rel("USES_CODELIST", "v2", "l2"),
    rel("BASED_ON", "s1", "s1"),
    rel("BASED_ON", "s1", "s2"),
    rel("BASED_ON", "s2", "s3"),
    rel("HAS_CONSTRUCT", "s1", "s2", 0),
    rel("HAS_CONSTRUCT", "s1", "s2", 1),
    rel("HAS_CONSTRUCT", "s2", "s3", 0),
    rel("HAS_CONSTRUCT", "s3", "s1", 0),
]
#: Dataset ``b`` holds v1 too, and a variable of its own.
NODES_B = [
    item("Variable", "v1", "lifecycle", "b.xml", name=Text("age"), label=Text("Age", "en")),
    item("Variable", "v9", "lifecycle", "b.xml", name=Text("weight")),
]


def stream(dataset_id: str) -> list[GraphChunk]:
    """Return dataset ``a`` or ``b`` as a stream."""
    if dataset_id == "a":
        return [GraphChunk([dataset_node("a"), *NODES_A], list(RELATIONSHIPS_A))]
    return [GraphChunk([dataset_node("b"), *NODES_B])]


def written[L: Lens](lens: L) -> L:
    """Write datasets ``a`` and ``b`` to a lens, and return it."""
    for dataset_id in ("a", "b"):
        lens.write(stream(dataset_id), dataset_id=dataset_id)
    return lens


@pytest.fixture(scope="module")
def memory() -> MemoryLens:
    return written(MemoryLens())


def rows(query: Query, lens: MemoryLens) -> list[Row]:
    return evaluate(query, lens)


def bag(found: Sequence[Row]) -> Counter[Row]:
    return Counter(found)


def _any(value: object) -> Any:
    """Return a value as Any, to build a query of the wrong types on purpose."""
    return value


def nodes(*names: str) -> list[Pattern]:
    """Return unlabelled node patterns for variables."""
    return [node(name) for name in names]


# --- building a query: the typing checks ------------------------------------------------------


def test_a_query_keeps_lists_as_tuples_and_can_be_hashed() -> None:
    built = Query(
        match=[node("v", "Variable")],
        returns=[key("v")],
        where=and_(is_in(prop("v", "name"), ["age"]), or_(exists(prop("v", "name")))),
        order_by=[asc(key("v"))],
    )

    assert isinstance(built.match, tuple) and isinstance(built.returns, tuple)
    assert isinstance(built.order_by, tuple)
    assert isinstance(built.where, And)
    assert isinstance(built.where.items, tuple)
    assert built.where.items[0] == In(prop("v", "name"), ("age",))
    assert hash(built) == hash(msgspec.structs.replace(built))
    reach = Query(
        match=[*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=_any([1, 2]))],
        returns=[key("a")],
        distinct=True,
    )
    assert reach.match[2] == edge("a", "BASED_ON", "b", hops=(1, 2))
    assert hash(reach) == hash(msgspec.structs.replace(reach))


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (
            lambda: Query(match=[node("v", "Variabel")], returns=[key("v")]),
            "Unknown label 'Variabel'; did you mean 'Variable'?",
        ),
        (
            lambda: Query(
                match=[*nodes("a", "b"), edge("a", "USES_CONCPT", "b")], returns=[key("a")]
            ),
            "Unknown relationship type 'USES_CONCPT'; did you mean 'USES_CONCEPT'?",
        ),
        (
            lambda: Query(
                match=[*nodes("a", "b"), edge("a", "IN_DATASET", "b")], returns=[key("a")]
            ),
            "IN_DATASET is the dataset membership: use dataset_id",
        ),
        (
            lambda: Query(match=[node("v", "Variable")], returns=[prop("v", "nme")]),
            "v:Variable has no property 'nme'; did you mean 'name'?",
        ),
        (
            lambda: Query(match=[node("v", "Variable")], returns=[prop("v", "code_count")]),
            "v:Variable has no property 'code_count'",
        ),
        (
            lambda: Query(match=[node("v")], returns=[prop("v", "nam")]),
            "v (no label) has no property 'nam'; did you mean 'name'?",
        ),
        (lambda: Query(match=[node("v")], returns=[key("w")]), "Variable 'w' is not bound"),
        (
            lambda: Query(
                match=[node("a"), edge("a", "BASED_ON", "b"), node("b")], returns=[key("a")]
            ),
            "Variable 'b' is not bound",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], where=exists(prop("x", "name"))),
            "Variable 'x' is not bound",
        ),
        (
            lambda: Query(match=[node("v"), node("v")], returns=[key("v")]),
            "Variable 'v' is bound twice",
        ),
        (lambda: Query(match=[node("1v")], returns=[key("1v")]), "a variable is a letter"),
        (lambda: Query(match=[node("_v")], returns=[key("_v")]), "a variable is a letter"),
        (lambda: Query(match=[node("v-w")], returns=[key("v-w")]), "a variable is a letter"),
        (lambda: Query(match=[], returns=[count()]), "one node pattern or more"),
        (lambda: Query(match=[node("v")], returns=[]), "returns one term or more"),
        (
            lambda: Query(match=[node("v")], returns=[count(), key("v")]),
            "count(*) is returned alone",
        ),
        (lambda: Query(match=[node("v")], returns=[key("v"), key("v")]), "v.key is returned twice"),
        (
            lambda: Query(match=[node("v", "Variable")], returns=[_any(lang("v", "label"))]),
            "lang(v.label) is not returned",
        ),
        (
            lambda: Query(
                match=[node("v", "Variable")], returns=[key("v")], where=exists(lang("v", "urn"))
            ),
            "lang(v.urn): urn is a str property, not a text one",
        ),
        (
            lambda: Query(match=[node("s", "Study")], returns=[prop("s", "external_references")]),
            "is a list property",
        ),
        (
            lambda: Query(
                match=[node("s", "Study")],
                returns=[key("s")],
                where=compare(prop("s", "external_references"), "==", "x"),
            ),
            "is a list property",
        ),
        (
            lambda: Query(
                match=[node("v")], returns=[key("v")], where=compare(prop("v", "name"), "~", "x")
            ),
            "Unknown operator '~'",
        ),
        (
            lambda: Query(
                match=[node("l", "CodeList")],
                returns=[key("l")],
                where=compare(prop("l", "code_count"), ">", "3"),
            ),
            "l.code_count is an int property: compare it with an int, not '3'",
        ),
        (
            lambda: Query(
                match=[node("l", "CodeList")],
                returns=[key("l")],
                where=compare(prop("l", "code_count"), ">", True),
            ),
            "compare it with an int, not True",
        ),
        (
            lambda: Query(
                match=[node("v", "Variable")],
                returns=[key("v")],
                where=compare(prop("v", "urn"), "==", 3),
            ),
            "v.urn is a str property: compare it with a str, not 3",
        ),
        (
            lambda: Query(
                match=[node("v", "Variable")],
                returns=[key("v")],
                where=compare(prop("v", "name"), "==", 3),
            ),
            "v.name is a text property: compare it with a str, not 3",
        ),
        (
            lambda: Query(
                match=[node("v", "Variable")],
                returns=[key("v")],
                where=compare(prop("v", "label"), "==", _any(Text("x"))),
            ),
            "v.label is a text property: compare it with a str",
        ),
        (
            lambda: Query(
                match=[node("v", "Variable")],
                returns=[key("v")],
                where=is_in(lang("v", "label"), ["en", _any(1)]),
            ),
            "lang(v.label) is a language tag: compare it with a str, not 1",
        ),
        (
            lambda: Query(
                match=[node("v")], returns=[key("v")], where=is_in(prop("v", "name"), [])
            ),
            "give one value or more",
        ),
        (
            lambda: Query(
                match=[node("v")], returns=[key("v")], where=is_in(prop("v", "name"), "age")
            ),
            "in 'age': give a list of values, not a string",
        ),
        (
            lambda: Query(
                match=[node("l", "CodeList")],
                returns=[key("l")],
                where=compare(prop("l", "code_count"), "<", 2**63),
            ),
            "l.code_count: 9223372036854775808 is out of range",
        ),
        (
            lambda: Query(
                match=[node("l", "CodeList")],
                returns=[key("l")],
                where=is_in(prop("l", "code_count"), [1, -(2**63) - 1]),
            ),
            "l.code_count: -9223372036854775809 is out of range",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], where=and_()),
            "And: give one filter or more",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], where=or_()),
            "Or: give one filter or more",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], where=not_(or_())),
            "Or: give one filter or more",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], order_by=[asc(prop("v", "name"))]),
            "order by a returned term",
        ),
        (
            lambda: Query(
                match=[node("v")],
                returns=[key("v"), prop("v", "name")],
                order_by=[asc(key("v"))],
                limit=1,
            ),
            "LIMIT needs an ORDER BY over every returned term",
        ),
        (
            lambda: Query(
                match=[node("v")], returns=[key("v")], order_by=[asc(key("v"))], limit=-1
            ),
            "LIMIT takes a count of 0 or more",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], dataset_id=_any(3)),
            "dataset_id is a string",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], dataset_id=""),
            "dataset_id '' is no dataset ID",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], dataset_id="a\ud800"),
            "is no dataset ID",
        ),
    ],
)
def test_a_query_that_breaks_a_rule_is_refused_as_it_is_built(build: Any, message: str) -> None:
    with pytest.raises(ValueError) as refused:
        build()
    assert message in str(refused.value)


@pytest.mark.parametrize(
    ("hops", "message"),
    [
        ((0, 1), "1 <= min <= max <= 8"),
        ((2, 1), "1 <= min <= max <= 8"),
        ((1, 9), "1 <= min <= max <= 8"),
        ((1.0, 2), "1 <= min <= max <= 8"),
    ],
)
def test_a_reach_takes_one_to_eight_hops(hops: Any, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Query(
            match=[*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=hops)],
            returns=[key("a")],
            distinct=True,
        )


def test_a_reach_needs_distinct_and_no_count() -> None:
    match = [*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=(1, 8))]

    with pytest.raises(ValueError, match="must be DISTINCT"):
        Query(match=match, returns=[key("a")])
    with pytest.raises(ValueError, match="cannot return count"):
        Query(match=match, returns=[count()], distinct=True)
    assert Query(match=match, returns=[key("b")], distinct=True).reaches()


def test_a_query_takes_what_the_rules_allow() -> None:
    built = Query(
        match=[node("s", "Study"), node("v"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
        returns=[key("v"), prop("v", "name"), prop("c", "label")],
        where=and_(
            exists(prop("s", "external_references")),
            missing(lang("c", "label")),
            compare(prop("c", "label"), "==", "Age"),
            compare(prop("v", "code_count"), "<", 3),  # no label: a property some label owns
        ),
        order_by=[desc(prop("c", "label")), asc(key("v")), asc(prop("v", "name"))],
        limit=0,
        dataset_id="a",
    )

    assert built.kind(prop("c", "label")) == "text"
    assert built.kind(prop("v", "code_count")) == "int"
    assert built.kind(lang("c", "label")) == "lang"
    assert built.kind(key("v")) == "key" and built.kind(count()) == "count"
    assert built.labels() == {"s": "Study", "v": None, "c": "Concept"}
    assert built.dataset_key() == urn.key(urn.Scoped("a", DATASET_LOCAL_ID))
    assert Query(match=[node("v")], returns=[key("v")]).dataset_key() is None
    assert not built.reaches()


def test_owned_gives_a_labels_properties_or_every_labels() -> None:
    assert owned("Variable")["label"] == "text"
    assert "code_count" not in owned("Variable")
    assert owned(None)["code_count"] == "int"


def test_filters_yields_the_leaves_depth_first() -> None:
    first, second, third = exists(prop("v", "a")), missing(prop("v", "b")), exists(prop("v", "c"))

    assert list(filters(None)) == []
    assert list(filters(and_(first, or_(not_(second), third)))) == [first, second, third]


def test_the_helpers_build_the_structs() -> None:
    assert node("v") == NodePattern("v", None)
    assert edge("a", "T", "b", hops=(1, 2)) == EdgePattern("a", "T", "b", (1, 2))
    assert compare(prop("v", "name"), "==", "x") == Compare(prop("v", "name"), "==", "x")
    assert missing(prop("v", "name")) == Missing(prop("v", "name"))
    assert exists(prop("v", "name")) == Exists(prop("v", "name"))
    assert or_(exists(prop("v", "x"))) == Or((exists(prop("v", "x")),))
    assert not_(exists(prop("v", "x"))) == Not(exists(prop("v", "x")))
    assert desc(key("v")) == Order(key("v"), descending=True)
    assert asc(key("v")) == Order(key("v"))
    assert count() == Count()
    assert lang("v", "label") == Lang("v", "label")


# --- the reference evaluator ------------------------------------------------------------------


def test_an_edge_pattern_gives_a_row_per_relationship(memory: MemoryLens) -> None:
    match: list[Pattern] = [
        node("a", "Sequence"),
        node("b", "Sequence"),
        edge("a", "HAS_CONSTRUCT", "b"),
    ]

    found = rows(Query(match=match, returns=[key("a"), key("b")]), memory)
    distinct = rows(Query(match=match, returns=[key("a"), key("b")], distinct=True), memory)

    assert bag(found) == Counter(
        {(k("s1"), k("s2")): 2, (k("s2"), k("s3")): 1, (k("s3"), k("s1")): 1}
    )
    assert bag(distinct) == Counter(
        {(k("s1"), k("s2")): 1, (k("s2"), k("s3")): 1, (k("s3"), k("s1")): 1}
    )
    assert rows(Query(match=match, returns=[count()]), memory) == [(4,)]


def test_matching_is_a_homomorphism(memory: MemoryLens) -> None:
    # Two edge patterns may match one relationship, and two variables one node.
    match = [
        *nodes("a", "b", "c"),
        edge("a", "USES_CONCEPT", "b"),
        edge("c", "USES_CONCEPT", "b"),
    ]

    found = rows(Query(match=match, returns=[key("a"), key("c")]), memory)

    assert (k("v1"), k("v1")) in found
    assert bag(found) == Counter(
        {
            (k("v1"), k("v1")): 1,
            (k("v1"), k("v2")): 1,
            (k("v2"), k("v1")): 1,
            (k("v2"), k("v2")): 1,
            (k("v3"), k("v3")): 1,
        }
    )
    loop: list[Pattern] = [node("s"), edge("s", "BASED_ON", "s")]
    assert rows(Query(match=loop, returns=[key("s")]), memory) == [(k("s1"),)]


def test_a_node_pattern_without_an_edge_takes_every_candidate(memory: MemoryLens) -> None:
    match = [node("v", "Variable"), node("c", "Concept")]

    assert rows(Query(match=match, returns=[count()]), memory) == [(8,)]  # 4 variables, 2 concepts


def test_a_label_and_no_label(memory: MemoryLens) -> None:
    every = rows(Query(match=[node("n")], returns=[count()]), memory)
    datasets = rows(Query(match=[node("d", "Dataset")], returns=[prop("d", "dataset_id")]), memory)

    assert every == [(13,)]  # 2 Dataset nodes, 10 in a, v9 in b
    assert sorted(datasets) == [("a",), ("b",)]


def test_a_missing_value_is_unknown(memory: MemoryLens) -> None:
    def names(where: Any) -> set[str]:
        found = rows(Query(match=[node("v", "Variable")], returns=[key("v")], where=where), memory)
        return {str(row[0]) for row in found}

    named = compare(prop("v", "name"), "==", "age")
    assert names(named) == {k("v1")}
    # v3 has no name: not (unknown) is unknown, so it is dropped either way.
    assert names(not_(named)) == {k("v2"), k("v9")}
    assert names(compare(prop("v", "name"), "!=", "age")) == {k("v2"), k("v9")}
    # unknown or true is true; unknown and false is false, and not false is true.
    assert names(or_(named, exists(prop("v", "label")))) == {k("v1"), k("v2"), k("v3")}
    assert names(not_(and_(named, missing(prop("v", "label"))))) == {
        k("v1"),
        k("v2"),
        k("v3"),
        k("v9"),
    }
    # unknown and true is unknown; unknown or false is unknown.
    assert names(and_(named, exists(prop("v", "label")))) == {k("v1")}
    assert names(not_(or_(named, missing(prop("v", "label"))))) == {k("v2")}
    assert names(missing(prop("v", "name"))) == {k("v3")}
    assert names(is_in(prop("v", "name"), ["age", "weight"])) == {k("v1"), k("v9")}
    assert names(not_(is_in(prop("v", "name"), ["age", "weight"]))) == {k("v2")}


def test_a_text_compares_by_its_string_and_its_language_without_case(memory: MemoryLens) -> None:
    def labelled(where: Any) -> set[str]:
        found = rows(Query(match=[node("n")], returns=[key("n")], where=where), memory)
        return {str(row[0]) for row in found}

    assert labelled(compare(prop("n", "label"), "==", "Age")) == {k("v1"), k("c1")}
    assert labelled(compare(prop("n", "label"), ">", "B")) == {k("v2"), k("v3"), k("l1")}
    assert labelled(compare(lang("n", "label"), "==", "EN")) == {k("v1"), k("l1")}
    assert labelled(compare(lang("n", "label"), "==", "DE-ch")) == {k("c1")}
    assert labelled(is_in(lang("n", "label"), ["FR", "de-ch"])) == {k("v3"), k("c1")}
    assert labelled(compare(lang("n", "label"), "<", "e")) == {k("c1")}
    # A label without a language has an unknown language.
    assert labelled(exists(lang("n", "label"))) == {k("v1"), k("v3"), k("c1"), k("l1")}
    assert k("v2") in labelled(missing(lang("n", "label")))
    assert k("v2") not in labelled(not_(compare(lang("n", "label"), "==", "en")))
    returned = rows(Query(match=[node("c", "Concept")], returns=[prop("c", "label")]), memory)
    assert bag(returned) == Counter({(Text("Age", "de-CH"),): 1, (None,): 1})


def test_an_integer_property_compares_as_a_number(memory: MemoryLens) -> None:
    found = rows(
        Query(
            match=[node("l", "CodeList")],
            returns=[prop("l", "code_count")],
            where=compare(prop("l", "code_count"), ">", 4),
        ),
        memory,
    )

    assert found == [(10,)]


@pytest.mark.parametrize(
    ("hops", "pairs"),
    [
        # BASED_ON: s1 -> s1, s1 -> s2, s2 -> s3.
        ((1, 1), {("s1", "s1"), ("s1", "s2"), ("s2", "s3")}),
        ((2, 2), {("s1", "s1"), ("s1", "s2"), ("s1", "s3")}),  # the self-loop taken twice, too
        ((3, 3), {("s1", "s1"), ("s1", "s2"), ("s1", "s3")}),
        ((1, 8), {("s1", "s1"), ("s1", "s2"), ("s1", "s3"), ("s2", "s3")}),
        ((2, 8), {("s1", "s1"), ("s1", "s2"), ("s1", "s3")}),
    ],
)
def test_a_reach_follows_walks(
    memory: MemoryLens, hops: tuple[int, int], pairs: set[tuple[str, str]]
) -> None:
    built = Query(
        match=[*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=hops)],
        returns=[key("a"), key("b")],
        distinct=True,
    )

    assert set(rows(built, memory)) == {(k(a), k(b)) for a, b in pairs}


def test_a_reach_over_a_cycle_reaches_every_node_of_it(memory: MemoryLens) -> None:
    built = Query(
        match=[
            node("a", "Sequence"),
            node("b", "Sequence"),
            edge("a", "HAS_CONSTRUCT", "b", hops=(3, 3)),
        ],
        returns=[key("a"), key("b")],
        distinct=True,
    )

    assert set(rows(built, memory)) == {(k(s), k(s)) for s in ("s1", "s2", "s3")}


def test_missing_values_sort_last_both_ways(memory: MemoryLens) -> None:
    returns: list[Any] = [prop("v", "name"), key("v")]
    match = [node("v", "Variable")]

    up = rows(
        Query(match=match, returns=returns, order_by=[asc(returns[0]), asc(returns[1])]), memory
    )
    down = rows(
        Query(match=match, returns=returns, order_by=[desc(returns[0]), asc(returns[1])]), memory
    )

    assert [row[0] for row in up] == [Text("age"), Text("sex"), Text("weight"), None]
    assert [row[0] for row in down] == [Text("weight"), Text("sex"), Text("age"), None]


def test_a_text_sorts_by_its_string_then_its_language_in_lower_case_then_as_written() -> None:
    texts = [Text("b"), Text("a", "fr"), Text("a", "en"), Text("a", "EN"), Text("a")]

    assert sorted(texts, key=order_key) == [
        Text("a"),
        Text("a", "EN"),
        Text("a", "en"),
        Text("a", "fr"),
        Text("b"),
    ]
    assert sorted(reversed(texts), key=order_key) == sorted(texts, key=order_key)
    assert order_key(3) == (3,)


@pytest.mark.parametrize("descending", [False, True])
@pytest.mark.parametrize("limit", [1, 2, 3])
def test_languages_that_differ_in_case_alone_do_not_tie_in_an_order(
    descending: bool, limit: int
) -> None:
    pytest.importorskip("rdflib")
    from ddigraph.lens.rdf import RDFLens

    labels = [Text("x", "EN"), Text("x", "en"), Text("x", "en-gb"), Text("x", "en-GB")]
    held = [
        item("Variable", f"t{n}", "lifecycle", "t.xml", label=label)
        for n, label in enumerate(labels)
    ]
    memory, rdf = MemoryLens(), RDFLens()
    for lens in (memory, rdf):
        lens.write([GraphChunk([dataset_node("t"), *held])], dataset_id="t")
    built = Query(
        match=[node("v", "Variable")],
        returns=[prop("v", "label")],
        order_by=[Order(prop("v", "label"), descending)],
        limit=limit,
    )

    expected = evaluate(built, memory)

    ordered = sorted(labels, key=order_key, reverse=descending)
    assert expected == [(label,) for label in ordered[:limit]]
    assert run(built, rdf) == expected


@pytest.mark.parametrize(
    ("where", "found"),
    [
        (None, ["c0", "c1", "c2"]),
        (compare(prop("c", "label"), "==", "Oui"), ["c2"]),
        (compare(lang("c", "label"), "==", "fr"), ["c2"]),
        (exists(prop("c", "label_translations")), ["c0", "c1"]),
        (missing(prop("c", "label_translation_langs")), ["c2"]),
    ],
    ids=["all", "French text", "French", "translated", "untranslated"],
)
def test_a_query_reads_the_primary_text_of_each_language(
    where: Filter | None, found: list[str]
) -> None:
    """An RDF graph holds every language under one predicate, the primary one among them."""
    pytest.importorskip("rdflib")
    from ddigraph.lens.rdf import RDFLens

    texts: dict[str, dict[str, Any]] = {
        "c0": {
            "label": Text("Yes", "en"),
            "label_translations": ["Oui", "Sì"],
            "label_translation_langs": ["fr", "it"],
        },
        "c1": {
            "label": Text("Ja"),
            "label_translations": ["Yes", "Oui"],
            "label_translation_langs": ["en", "fr"],
        },
        "c2": {"label": Text("Oui", "fr")},
    }
    held = [
        item("Category", ddi_id, "lifecycle", "t.xml", **values) for ddi_id, values in texts.items()
    ]
    memory, rdf = MemoryLens(), RDFLens()
    for lens in (memory, rdf):
        lens.write([GraphChunk([dataset_node("t"), *held])], dataset_id="t")
    built = Query(
        match=[node("c", "Category")],
        returns=[key("c"), prop("c", "label")],
        where=where,
        order_by=[asc(key("c"))],
    )

    expected = evaluate(built, memory)

    assert run(built, rdf) == expected
    rows = [(k(ddi_id), texts[ddi_id]["label"]) for ddi_id in found]
    assert expected == sorted(rows, key=lambda row: str(row[0]))


@pytest.mark.parametrize(
    ("where", "found"),
    [
        (exists(prop("c", "user_ids")), ["c0", "c1"]),
        (missing(prop("c", "user_id_types")), ["c2"]),
        (not_(exists(prop("c", "user_id_types"))), ["c2"]),
    ],
    ids=["with", "without", "not with"],
)
def test_a_query_finds_the_nodes_with_user_ids(where: Filter, found: list[str]) -> None:
    """An RDF node holds its user IDs as ddigraph:userId resources, not as the two lists."""
    pytest.importorskip("rdflib")
    from ddigraph.lens.rdf import RDFLens

    ids: dict[str, dict[str, Any]] = {
        "c0": {"user_ids": ["CAT:1"], "user_id_types": ["IMDB"]},
        "c1": {"user_ids": ["a", "b"], "user_id_types": ["", ""]},
        "c2": {},
    }
    held = [
        item("Category", ddi_id, "lifecycle", "t.xml", **values) for ddi_id, values in ids.items()
    ]
    memory, rdf = MemoryLens(), RDFLens()
    for lens in (memory, rdf):
        lens.write([GraphChunk([dataset_node("t"), *held])], dataset_id="t")
    built = Query(
        match=[node("c", "Category")], returns=[key("c")], where=where, order_by=[asc(key("c"))]
    )

    expected = evaluate(built, memory)

    assert run(built, rdf) == expected
    assert expected == sorted([(k(ddi_id),) for ddi_id in found], key=lambda row: str(row[0]))


def test_a_limit_keeps_the_first_rows_of_a_total_order(memory: MemoryLens) -> None:
    built = Query(
        match=[node("v", "Variable")],
        returns=[prop("v", "name")],
        order_by=[desc(prop("v", "name"))],
        limit=2,
        distinct=True,
    )

    assert rows(built, memory) == [(Text("weight"),), (Text("sex"),)]


def test_a_dataset_restricts_every_variable_to_its_members_and_its_dataset_node(
    memory: MemoryLens,
) -> None:
    def members(dataset_id: str) -> set[str]:
        built = Query(match=[node("n")], returns=[key("n")], dataset_id=dataset_id)
        return {str(row[0]) for row in rows(built, memory)}

    assert members("b") == {k("v1"), k("v9"), dataset_node("b").key}
    assert len(members("a")) == 11
    assert members(NO_DATASET) == set()


def test_a_reach_in_a_dataset_may_step_through_a_node_outside_it(
    engines: list[tuple[str, Any]],
) -> None:
    # Dataset c holds s1 and s3, but not s2, which joins them.
    held = [item("Sequence", name, "lifecycle", "c.xml") for name in ("s1", "s3")]
    built = Query(
        match=[*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=(2, 2))],
        returns=[key("a"), key("b")],
        distinct=True,
        dataset_id="c",
    )
    lenses: list[Any] = [MemoryLens(), *(type(lens)() for _, lens in engines[::2])]

    for lens in lenses:
        written(lens).write([GraphChunk([dataset_node("c"), *held])], dataset_id="c")
        assert set(run(built, lens)) == {(k("s1"), k("s1")), (k("s1"), k("s3"))}, lens


def test_a_count_counts_the_rows_that_pass(memory: MemoryLens) -> None:
    built = Query(
        match=[node("v", "Variable")],
        returns=[count()],
        where=exists(prop("v", "name")),
        distinct=True,
        order_by=[asc(count())],
        limit=1,
    )

    assert rows(built, memory) == [(3,)]
    none = Query(
        match=[node("v", "Variable")], returns=[count()], where=missing(prop("v", "label"))
    )
    assert rows(none, memory) == [(1,)]


def test_a_node_two_flavors_hold_has_both_labels_and_both_properties() -> None:
    lens = MemoryLens()
    lens.write(
        [
            GraphChunk(
                [dataset_node("l"), item("Category", "x", "lifecycle", "l.xml", name=Text("no"))]
            )
        ],
        dataset_id="l",
    )
    cdi = item("CDICategory", "x", "cdi", "c.xml", name=Text("yes"), description=Text("d"))
    lens.write([GraphChunk([dataset_node("c", "cdi"), cdi])], dataset_id="c")

    for label in ("Category", "CDICategory"):
        assert rows(Query(match=[node("x", label)], returns=[prop("x", "name")]), lens) == [
            (Text("yes"),)
        ]
    # Only CDICategory owns a description, which the node has as a member of c.
    built = Query(
        match=[node("x")], returns=[prop("x", "description")], where=exists(prop("x", "name"))
    )
    assert rows(built, lens) == [(Text("d"),)]


# --- the compilers ----------------------------------------------------------------------------

EXAMPLE = Query(
    match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
    where=and_(
        compare(prop("v", "name"), "==", "age"), not_(compare(lang("c", "label"), "==", "EN"))
    ),
    returns=[key("v"), prop("c", "label")],
    distinct=True,
    order_by=[desc(prop("c", "label")), asc(key("v"))],
    limit=5,
    dataset_id="a",
)


def test_to_cypher_writes_each_pattern_as_its_own_match_and_every_literal_as_a_parameter() -> None:
    text, parameters = to_cypher(EXAMPLE)

    assert text == (
        "CYPHER 5\n"
        "MATCH (v:DDINode:Variable)\n"
        "WHERE (v.key = $dataset OR EXISTS { (v)-[:IN_DATASET]->(:DDINode {key: $dataset}) })\n"
        "MATCH (c:DDINode:Concept)\n"
        "WHERE (c.key = $dataset OR EXISTS { (c)-[:IN_DATASET]->(:DDINode {key: $dataset}) })\n"
        "MATCH (v)-[:USES_CONCEPT]->(c)\n"
        "WHERE ((v.name = $p0) AND NOT (toLower(c.label_lang) = $p1))\n"
        "RETURN DISTINCT v.key AS `v.key`, c.label AS `c.label`, c.label_lang AS `c.label lang`\n"
        "ORDER BY `c.label` IS NULL, `c.label` DESC, coalesce(toLower(`c.label lang`), '') DESC, "
        "coalesce(`c.label lang`, '') DESC, `v.key`\n"
        "LIMIT $limit"
    )
    assert parameters == {"dataset": EXAMPLE.dataset_key(), "p0": "age", "p1": "en", "limit": 5}


def test_to_cypher_writes_a_reach_as_each_version_runs_it_best() -> None:
    def reach(hops: tuple[int, int], version: Any) -> str:
        built = Query(
            match=[*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=hops)],
            returns=[key("b")],
            distinct=True,
        )
        return to_cypher(built, version)[0]

    assert "MATCH (a)-[:BASED_ON*1..3]->(b)\n" in reach((1, 3), "5")
    assert reach((2, 3), "5").endswith(
        "WHERE (EXISTS { MATCH (a)-[:BASED_ON]->(_x1) MATCH (_x1)-[:BASED_ON]->(b) }\n"
        "    OR EXISTS { MATCH (a)-[:BASED_ON]->(_x1) MATCH (_x1)-[:BASED_ON]->(_x2) "
        "MATCH (_x2)-[:BASED_ON]->(b) })\n"
        "RETURN DISTINCT b.key AS `b.key`"
    )
    assert reach((2, 3), "25").startswith("CYPHER 25\n")
    assert "MATCH REPEATABLE ELEMENTS (a)-[:BASED_ON]->{2,3}(b)\n" in reach((2, 3), "25")
    with pytest.raises(ValueError, match="write 5 or 25"):
        to_cypher(EXAMPLE, _any("4"))


def test_to_cypher_quotes_a_variable_cypher_reserves_and_writes_each_filter() -> None:
    built = Query(
        match=[node("match", "Variable"), node("count")],
        returns=[count()],
        where=or_(
            exists(prop("match", "name")),
            missing(lang("match", "label")),
            is_in(lang("count", "label"), ["EN", "fr"]),
            compare(prop("count", "code_count"), ">=", 2),
        ),
    )

    text, parameters = to_cypher(built)

    assert "MATCH (`match`:DDINode:Variable)\nMATCH (`count`:DDINode)\n" in text
    assert (
        "WHERE ((`match`.name IS NOT NULL) OR (`match`.label_lang IS NULL) OR "
        "(toLower(`count`.label_lang) IN $p0) OR (`count`.code_count >= $p1))"
    ) in text
    assert text.endswith("RETURN count(*) AS `count(*)`")
    assert parameters == {"p0": ["en", "fr"], "p1": 2}


@pytest.mark.parametrize("name", ["nan", "NaN", "inf", "Inf", "infinity", "Infinity"])
def test_to_cypher_quotes_a_variable_cypher_reads_as_a_float(name: str) -> None:
    built = Query(
        match=[node(name, "Variable"), node("c"), edge(name, "USES_CONCEPT", "c")],
        returns=[key(name)],
    )

    text, _ = to_cypher(built)

    assert f"MATCH (`{name}`:DDINode:Variable)\n" in text
    assert f"MATCH (`{name}`)-[:USES_CONCEPT]->(c)\n" in text
    assert f"RETURN `{name}`.key AS `{name}.key`" in text


def test_to_sparql_follows_the_rdf_lens_mapping() -> None:
    text = to_sparql(EXAMPLE)

    assert text.splitlines()[:5] == [
        "PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>",
        "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>",
        "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>",
        "PREFIX skos: <http://www.w3.org/2004/02/skos/core#>",
        "SELECT DISTINCT ?_k_v (STR(?_p0) AS ?_t0) (LANG(?_p0) AS ?_l0)",
    ]
    assert "  ?v a ddigraph:Variable .\n" in text
    assert '?_m_v ddigraph:member ?v ; ddigraph:dataset "a"' in text
    assert "?_e0 rdf:subject ?v ; rdf:predicate ddigraph:usesConcept ; rdf:object ?c .\n" in text
    assert '  FILTER(STRSTARTS(STR(?_e0), "urn:ddigraph:relationship:"))\n' in text
    # A text's primary literal: none sorts before it, as split_texts sorts the languages.
    before = 'LANG(?_o0) = "" || LCASE(LANG(?_o0)) < LCASE(LANG(?_p0))'
    assert (
        "OPTIONAL { ?c rdfs:label|skos:prefLabel ?_p0 . FILTER NOT EXISTS { "
        f'?c rdfs:label|skos:prefLabel ?_o0 . FILTER(LANG(?_p0) != "" && ({before})) }} }}'
    ) in text
    assert "OPTIONAL { ?v ddigraph:name ?_p1 . FILTER NOT EXISTS { ?v ddigraph:name ?_o1 ." in text
    assert (
        '  FILTER(((BOUND(?_p1) && COALESCE(STR(?_p1) = "age", false)) && '
        '((COALESCE(LANG(?_p0), "") != "") && COALESCE(!(LCASE(LANG(?_p0)) = "en"), false))))'
    ) in text
    assert text.endswith(
        'ORDER BY ASC(!BOUND(?_t0)) DESC(?_t0) DESC(LCASE(COALESCE(?_l0, ""))) '
        'DESC(COALESCE(?_l0, "")) ASC(?_k_v)\nLIMIT 5'
    )


def test_to_sparql_writes_a_reach_as_a_union_of_fixed_lengths() -> None:
    built = Query(
        match=[*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=(1, 3))],
        returns=[prop("a", "name")],
        distinct=True,
    )

    text = to_sparql(built)

    path = "ddigraph:basedOn"
    assert (
        f"FILTER EXISTS {{ {{ ?a {path} ?b }} UNION {{ ?a {path}/{path} ?b }} UNION "
        f"{{ ?a {path}/{path}/{path} ?b }} }}"
    ) in text
    # Every returned term may be missing, so a constant keeps rdflib from dropping a row.
    assert "SELECT DISTINCT (STR(?_p0) AS ?_t0) (LANG(?_p0) AS ?_l0) (1 AS ?_row)" in text


#: An int literal in SPARQL text.
INTEGER = '"%d"^^<http://www.w3.org/2001/XMLSchema#integer>'


def test_to_sparql_writes_the_false_side_of_each_filter() -> None:
    built = Query(
        match=[node("v")],
        returns=[count()],
        where=not_(
            or_(
                and_(exists(prop("v", "name")), missing(prop("v", "urn"))),
                not_(is_in(prop("v", "code_count"), [1, 2])),
            )
        ),
    )

    text = to_sparql(built)

    assert (
        "FILTER(((!BOUND(?_p0) || BOUND(?_p1)) && "
        f"(BOUND(?_p2) && COALESCE(?_p2 IN ({INTEGER % 1}, {INTEGER % 2}), false))))"
    ) in text
    assert "SELECT (COUNT(*) AS ?_count)" in text


@pytest.mark.parametrize(
    ("value", "literal"),
    [
        ("plain", '"plain"'),
        ('say "hi"', '"say \\"hi\\""'),
        ("a\\b", '"a\\\\b"'),
        ("line\nbreak\r\tend", '"line\\nbreak\\r\\tend"'),
        ("\\u0022", '"\\\\\\U000000750022"'),
        ("\\U0001", '"\\\\\\U000000550001"'),
        ("é中😀", '"é中😀"'),
    ],
)
def test_a_sparql_string_escapes_what_could_end_or_change_it(value: str, literal: str) -> None:
    assert _string(value) == literal


def test_a_sparql_literal_has_its_type() -> None:
    from ddigraph.query.sparql import _literal

    assert _literal(prop("v", "x"), True) == "true"
    assert _literal(prop("v", "x"), False) == "false"
    assert _literal(prop("v", "x"), -3) == INTEGER % -3
    assert _literal(prop("v", "x"), 1.5) == '"1.5"^^<http://www.w3.org/2001/XMLSchema#double>'
    assert _literal(lang("v", "x"), "EN") == '"en"'


# --- every engine without a server gives the evaluator's rows ---------------------------------


def _rdf_lenses() -> Iterator[tuple[str, Any]]:
    pytest.importorskip("rdflib")
    from rdflib import Graph

    from ddigraph.lens.rdf import RDFLens

    lens = written(RDFLens())
    yield "rdf", lens
    turtle = lens.graph.serialize(format="turtle")
    yield "turtle", RDFLens(Graph().parse(data=turtle, format="turtle"))
    pytest.importorskip("pyoxigraph")
    from ddigraph.lens.oxigraph import OxigraphLens

    yield "oxigraph", written(OxigraphLens())


@pytest.fixture(scope="module")
def engines() -> list[tuple[str, Any]]:
    return list(_rdf_lenses())


#: Hand-written queries, one per feature.
HAND_WRITTEN = [
    Query(
        match=[node("a", "Sequence"), node("b", "Sequence"), edge("a", "HAS_CONSTRUCT", "b")],
        returns=[key("a"), key("b")],
    ),
    Query(
        match=[
            *nodes("a", "b", "c"),
            edge("a", "USES_CONCEPT", "b"),
            edge("c", "USES_CONCEPT", "b"),
        ],
        returns=[key("a"), key("c")],
    ),
    Query(match=[node("s"), edge("s", "BASED_ON", "s")], returns=[key("s")]),
    Query(match=[node("v", "Variable"), node("c", "Concept")], returns=[count()]),
    Query(match=[node("n")], returns=[prop("n", "label")]),
    Query(
        match=[node("n")],
        returns=[prop("n", "name"), prop("n", "code_count")],
        order_by=[desc(prop("n", "code_count")), asc(prop("n", "name"))],
    ),
    Query(
        match=[node("v", "Variable")],
        returns=[key("v")],
        where=not_(compare(prop("v", "name"), "==", "age")),
    ),
    Query(
        match=[node("v", "Variable")],
        returns=[key("v")],
        where=not_(and_(compare(prop("v", "name"), "==", "age"), missing(prop("v", "label")))),
    ),
    Query(
        match=[node("v", "Variable")],
        returns=[key("v")],
        where=not_(or_(compare(prop("v", "name"), "==", "age"), missing(prop("v", "label")))),
    ),
    Query(
        match=[node("v")],
        returns=[key("v")],
        where=not_(is_in(prop("v", "name"), ["age", "weight"])),
    ),
    Query(match=[node("n")], returns=[key("n")], where=compare(prop("n", "label"), ">", "B")),
    Query(match=[node("n")], returns=[key("n")], where=is_in(lang("n", "label"), ["FR", "de-ch"])),
    Query(
        match=[node("n")], returns=[key("n")], where=not_(compare(lang("n", "label"), "==", "en"))
    ),
    Query(match=[node("n")], returns=[key("n")], where=missing(lang("n", "label"))),
    Query(match=[node("n")], returns=[key("n")], where=exists(lang("n", "label"))),
    Query(
        match=[node("l", "CodeList")],
        returns=[prop("l", "code_count")],
        where=compare(prop("l", "code_count"), ">", 4),
    ),
    *(
        Query(
            match=[*nodes("a", "b"), edge("a", "BASED_ON", "b", hops=hops)],
            returns=[key("a"), key("b")],
            distinct=True,
        )
        for hops in [(1, 1), (2, 2), (3, 3), (1, 8), (2, 8)]
    ),
    Query(
        match=[
            node("a", "Sequence"),
            node("b", "Sequence"),
            edge("a", "HAS_CONSTRUCT", "b", hops=(3, 3)),
        ],
        returns=[key("a"), key("b")],
        distinct=True,
    ),
    Query(
        match=[node("v", "Variable")],
        returns=[prop("v", "name"), key("v")],
        order_by=[desc(prop("v", "name")), asc(key("v"))],
    ),
    Query(
        match=[node("v", "Variable")],
        returns=[prop("v", "name")],
        order_by=[desc(prop("v", "name"))],
        limit=2,
        distinct=True,
    ),
    Query(
        match=[node("n")],
        returns=[prop("n", "label")],
        order_by=[asc(prop("n", "label"))],
        distinct=True,
    ),
    Query(
        match=[node("n")],
        returns=[prop("n", "label")],
        order_by=[desc(prop("n", "label"))],
        distinct=True,
        limit=3,
    ),
    *(
        Query(match=[node("n")], returns=[key("n")], dataset_id=dataset)
        for dataset in ("a", "b", NO_DATASET)
    ),
    Query(
        match=[node("v", "Variable")],
        returns=[count()],
        where=exists(prop("v", "name")),
        distinct=True,
    ),
    Query(match=[node("d", "Dataset")], returns=[prop("d", "dataset_id"), prop("d", "key_scheme")]),
]


def _same(query: Query, expected: list[Row], actual: list[Row]) -> bool:
    from ddigraph.conform.queries import same_rows

    return same_rows(query, expected, actual)


@pytest.mark.parametrize("built", HAND_WRITTEN, ids=[f"q{n}" for n in range(len(HAND_WRITTEN))])
def test_every_offline_engine_gives_the_evaluators_rows(
    built: Query, memory: MemoryLens, engines: list[tuple[str, Any]]
) -> None:
    expected = evaluate(built, memory)

    for name, lens in engines:
        actual = run(built, lens)
        assert _same(built, expected, actual), (name, expected, actual)


def test_the_hand_written_queries_find_rows(memory: MemoryLens) -> None:
    """Guard the guard: a query that finds nothing checks little."""
    assert all(evaluate(built, memory) for built in HAND_WRITTEN[:-4])


def test_run_gives_rows_in_the_query_order(
    memory: MemoryLens, engines: list[tuple[str, Any]]
) -> None:
    built = HAND_WRITTEN[5]
    expected = evaluate(built, memory)

    assert [row[0] for row in expected][:3] == [Text("z"), None, Text("age")]
    assert run(built, memory) == expected
    for _name, lens in engines:
        assert run(built, lens) == expected
    returned = "RETURN n.name AS `n.name`, n.name_lang AS `n.name lang`, n.code_count AS"
    assert f"{returned} `n.code_count`\n" in to_cypher(built)[0]


def test_the_oxigraph_lens_gives_a_language_in_bcp47_case() -> None:
    pytest.importorskip("pyoxigraph")
    from ddigraph.lens.oxigraph import OxigraphLens

    lens = OxigraphLens()
    lens.write(
        [
            GraphChunk(
                [
                    dataset_node("t"),
                    item("Variable", "t1", "lifecycle", "t.xml", label=Text("Hi", "en-US")),
                ]
            )
        ],
        dataset_id="t",
    )

    assert run(Query(match=[node("v", "Variable")], returns=[prop("v", "label")]), lens) == [
        (Text("Hi", "en-US"),)
    ]


def test_the_rdf_engines_compare_strings_by_code_point() -> None:
    """Neo4j does not: see ``test_neo4j_compares_a_character_above_u_ffff_by_code_point``."""
    pytest.importorskip("rdflib")
    pytest.importorskip("pyoxigraph")
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.rdf import RDFLens

    held = [
        item("Variable", "w1", "lifecycle", "w.xml", name=Text("\uff21")),
        item("Variable", "w2", "lifecycle", "w.xml", name=Text("\U00020000")),
    ]
    built = Query(
        match=[node("v", "Variable")],
        where=compare(prop("v", "name"), "<", "\U00020000"),
        returns=[prop("v", "name")],
    )
    lenses: list[Any] = [MemoryLens(), RDFLens(), OxigraphLens()]
    for lens in lenses:
        lens.write([GraphChunk([dataset_node("w"), *held])], dataset_id="w")

    assert [run(built, lens) for lens in lenses] == [[(Text("\uff21"),)]] * 3


def test_the_rdf_engines_compare_the_lowest_int() -> None:
    """Oxigraph reads the bare -9223372036854775808 as an error, so an int literal is typed."""
    pytest.importorskip("rdflib")
    pytest.importorskip("pyoxigraph")
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.rdf import RDFLens

    low = -(2**63)
    held = [
        item("CodeList", "l1", "lifecycle", "l.xml", code_count=low),
        item("CodeList", "l2", "lifecycle", "l.xml", code_count=1),
    ]
    count_ = prop("l", "code_count")
    wheres: list[Filter] = [
        compare(count_, "==", low),
        compare(count_, ">", low),
        is_in(count_, [low, 1]),
        not_(compare(count_, "==", low)),
    ]
    lenses: list[Any] = [MemoryLens(), RDFLens(), OxigraphLens()]
    for lens in lenses:
        lens.write([GraphChunk([dataset_node("l"), *held])], dataset_id="l")

    for where in wheres:
        built = Query(
            match=[node("l", "CodeList")],
            where=where,
            returns=[count_],
            order_by=[asc(count_)],
        )
        assert [run(built, lens) for lens in lenses[1:]] == [run(built, lenses[0])] * 2
    assert run(built, lenses[0]) == [(1,)]


def test_run_refuses_what_it_cannot_run() -> None:
    with pytest.raises(TypeError, match="Cannot run a query on a dict"):
        run(Query(match=[node("v")], returns=[key("v")]), _any({}))


def test_run_turns_lexical_forms_into_ir_values() -> None:
    from ddigraph.query import _row

    built = Query(
        match=[node("l", "CodeList")],
        returns=[prop("l", "code_count"), prop("l", "label"), prop("l", "urn")],
    )

    assert _row(built, ["3", "x", "", "n", "extra"]) == (3, Text("x"), "n")
    assert _row(built, [None, None, None, None]) == (None, None, None)
    assert _row(built, ["3", "x", "en-us", "n"], oxigraph=True) == (3, Text("x", "en-US"), "n")
    assert _row(built, [3, "x", None, "n"], typed=True) == (3, Text("x"), "n")
    assert _row(Query(match=[node("v")], returns=[count()]), ["7"]) == (7,)


def test_run_reads_float_and_bool_columns_should_the_model_have_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ddigraph.query import _row

    built = Query(
        match=[node("l", "CodeList")], returns=[prop("l", "code_count"), prop("l", "name")]
    )
    kinds = iter(["float", "bool"] * 2)
    monkeypatch.setattr(Query, "kind", lambda self, term: next(kinds))

    assert _row(built, ["1.5", "true"]) == (1.5, True)
    assert _row(built, ["2E0", "0"]) == (2.0, False)


@settings(max_examples=60, deadline=None)
@given(st.text(st.characters(codec="utf-8") | st.sampled_from("\\uU0041\"'\n\r\tab"), max_size=12))
@example("\\u0041")
@example("\\U00000041")
@example("\\\\u0041")
@example("\\U0000")
def test_any_string_survives_a_sparql_literal(value: str) -> None:
    rdflib = pytest.importorskip("rdflib")
    pyoxigraph = pytest.importorskip("pyoxigraph")
    text = f"SELECT ?x WHERE {{ BIND({_string(value)} AS ?x) }}"

    [rdflib_row] = list(rdflib.Graph().query(text))
    [oxigraph_row] = list(pyoxigraph.Store().query(text))

    assert str(rdflib_row[0]) == value
    assert oxigraph_row[0].value == value


# --- generated queries ------------------------------------------------------------------------


def _fixture_lens(path: Path) -> MemoryLens:
    flavor = next((part for part in ("lifecycle4", "cdi11") if part in path.parts), None)
    lens = MemoryLens()
    lens.write(
        ir.parse(path, flavor=flavor, dataset_id=path.stem, chunk_size=1), dataset_id=path.stem
    )
    return lens


def test_generate_draws_the_same_valid_queries_for_one_seed(memory: MemoryLens) -> None:
    first = generate(memory, 40, seed=3)

    assert first == generate(memory, 40, seed=3)
    assert first != generate(memory, 40, seed=4)
    assert len(first) == 40 and all(isinstance(built, Query) for built in first)
    assert generate(memory, 0) == []


def test_generate_covers_every_form(memory: MemoryLens) -> None:
    drawn = generate(memory, 300)
    leaves = [leaf for built in drawn for leaf in filters(built.where)]
    hops = [
        item.hops
        for built in drawn
        for item in built.match
        if isinstance(item, EdgePattern) and item.hops
    ]

    assert any(isinstance(built.returns[0], Count) for built in drawn)
    assert any(
        any(isinstance(term, type(prop("v", "x"))) for term in built.returns) for built in drawn
    )
    assert any(hop[0] >= 2 for hop in hops), "a reach of two steps or more, over a type that chains"
    assert {type(leaf) for leaf in leaves} == {Compare, In, Exists, Missing}
    assert any(isinstance(leaf.term, Lang) for leaf in leaves)
    assert any(isinstance(built.where, (And, Or)) for built in drawn)
    assert any(isinstance(built.where, Not) for built in drawn)
    assert any(built.limit is not None for built in drawn)
    assert any(built.order_by and len(built.order_by) < len(built.returns) for built in drawn)
    assert {built.dataset_id for built in drawn} == {None, "a", "b", NO_DATASET}
    assert any(built.distinct for built in drawn) and not all(built.distinct for built in drawn)
    assert any(
        item.label is None
        for built in drawn
        for item in built.match
        if isinstance(item, NodePattern)
    )
    assert max(sum(isinstance(item, EdgePattern) for item in built.match) for built in drawn) == 3
    assert sum(bool(evaluate(built, memory)) for built in drawn) > 100


def test_generate_needs_a_node() -> None:
    with pytest.raises(ValueError, match="holds no node"):
        generate(MemoryLens(), 1)


def test_generate_over_a_graph_without_relationships_matches_a_node_alone() -> None:
    lens = MemoryLens()
    lens.write(
        [
            GraphChunk(
                [dataset_node("n"), item("Variable", "n1", "lifecycle", "n.xml", name=Text("x"))]
            )
        ],
        dataset_id="n",
    )

    drawn = generate(lens, 20)

    assert all(len(built.match) == 1 for built in drawn)
    assert {getattr(built.match[0], "label", "") for built in drawn} <= {
        "Variable",
        "Dataset",
        None,
    }


def test_generated_queries_give_the_evaluators_rows_on_every_offline_engine(
    memory: MemoryLens, engines: list[tuple[str, Any]]
) -> None:
    for built in generate(memory, 150, seed=1):
        expected = evaluate(built, memory)
        for name, lens in engines:
            actual = run(built, lens)
            assert _same(built, expected, actual), (name, to_cypher(built)[0], expected, actual)


@pytest.mark.parametrize("path", sorted(FIXTURES.rglob("*.xml")), ids=lambda path: path.name)
def test_generated_queries_over_each_fixture_find_rows(path: Path) -> None:
    lens = _fixture_lens(path)

    drawn = generate(lens, 40)

    assert sum(bool(evaluate(built, lens)) for built in drawn) >= 5


def test_a_float_literal_must_be_finite() -> None:
    with pytest.raises(ValueError, match="compare it with an int, not nan"):
        Query(
            match=[node("l", "CodeList")],
            returns=[key("l")],
            where=compare(prop("l", "code_count"), "<", math.nan),
        )


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (lambda: Query(match=[_any("v")], returns=[key("v")]), "'v' is no node or edge pattern"),
        (lambda: Query(match=[node("v")], returns=[_any("v")]), "'v' is no term"),
        (lambda: Query(match=[node("v")], returns=[key("v")], where=_any("v")), "'v' is no filter"),
        (lambda: Query(match=[node("v")], returns=[key("v")], where=Not(_any(None))), "Not: None"),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], where=And([_any(None)])),
            "And: None",
        ),
        (
            lambda: Query(
                match=[node("v")],
                returns=[key("v")],
                where=Or([exists(prop("v", "name")), _any(None)]),
            ),
            "Or: None is no filter",
        ),
        (
            lambda: Query(
                match=[node("v")], returns=[key("v")], where=Compare(_any(key("v")), "==", "x")
            ),
            "a filter tests a property or a language",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], order_by=[_any(key("v"))]),
            "is no Order",
        ),
        (
            lambda: Query(match=[node("v")], returns=[key("v")], order_by=[asc(count())]),
            "ORDER BY count(*)",
        ),
    ],
)
def test_a_part_of_the_wrong_kind_is_refused(build: Any, message: str) -> None:
    with pytest.raises(ValueError, match=re.escape(message)):
        build()


def test_an_iri_no_prefix_covers_is_written_whole() -> None:
    from ddigraph.query.sparql import _Names

    names = _Names()

    assert names.iri("urn:x:y") == "<urn:x:y>"
    assert names.iri(vocabulary.DDIGRAPH + "a.b") == f"<{vocabulary.DDIGRAPH}a.b>"
    assert names.prefixes == {}


def test_generate_tests_a_list_property_for_being_there() -> None:
    lens = MemoryLens()
    study = item("Study", "st", "codebook", "s.xml", dataset_id="s", external_references=["x", "y"])
    lens.write([GraphChunk([dataset_node("s", "codebook"), study])], dataset_id="s")

    leaves = [leaf for built in generate(lens, 200) for leaf in filters(built.where)]
    listed = [leaf for leaf in leaves if getattr(leaf.term, "name", "") == "external_references"]

    assert listed
    assert all(isinstance(leaf, (Exists, Missing)) for leaf in listed)


class _Record:
    def __init__(self, row: list[Any]) -> None:
        self.row = row

    def values(self) -> list[Any]:
        return self.row


class _Records:
    def __init__(self, rows: list[list[Any]]) -> None:
        self.rows = rows

    def __iter__(self) -> Iterator[_Record]:
        return iter(_Record(row) for row in self.rows)

    def single(self) -> dict[str, Any] | None:
        return {"version": self.rows[0][0]} if self.rows else None


class _Session:
    def __init__(self, driver: _Driver, options: dict[str, Any]) -> None:
        self.driver, self.options = driver, options

    def __enter__(self) -> _Session:
        self.driver.sessions.append(self.options)
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def run(self, text: str, parameters: dict[str, Any] | None = None) -> _Records:
        self.driver.queries.append((text, parameters))
        if text.startswith("CALL dbms.components()"):
            return _Records([[self.driver.version]] if self.driver.version else [])
        return _Records(self.driver.rows)

    def execute_read(self, work: Any, *args: Any) -> Any:
        return work(self, *args)


class _Driver:
    """Stands in for a ``neo4j`` driver: records sessions and queries, gives fixed rows."""

    def __init__(self, version: str | None, rows: list[list[Any]]) -> None:
        self.version, self.rows = version, rows
        self.sessions: list[dict[str, Any]] = []
        self.queries: list[tuple[str, Any]] = []

    def session(self, **options: Any) -> _Session:
        return _Session(self, options)


@pytest.mark.parametrize(
    ("version", "expected"),
    [("5.26.33", "5"), ("2025.01.0", "25"), ("2026.10.2", "25"), (None, "5")],
)
def test_cypher_version_follows_the_servers_version(version: str | None, expected: str) -> None:
    from ddigraph.query import cypher_version

    assert cypher_version(_any(_Driver(version, []))) == expected


def test_run_on_a_driver_runs_the_cypher_of_the_servers_version() -> None:
    built = Query(match=[node("v", "Variable")], returns=[key("v"), prop("v", "label")])
    driver: Any = _Driver("2026.10.2", [["k1", "Age", "en"], ["k2", None, None]])

    found = run(built, driver, database="graph")

    assert found == [("k1", Text("Age", "en")), ("k2", None)]
    assert driver.queries[-1] == to_cypher(built, "25")
    assert driver.sessions == [
        {"database": "graph"},
        {"database": "graph", "notifications_min_severity": "OFF"},
    ]
    run(built, driver, cypher="5")
    assert driver.queries[-1][0].startswith("CYPHER 5\n")


def test_run_on_a_neo4j_lens_uses_its_driver_and_database() -> None:
    from ddigraph.lens.neo4j import Neo4jLens

    driver: Any = _Driver("5.26.33", [[3]])
    lens = Neo4jLens(driver, database="db")

    assert run(Query(match=[node("v")], returns=[count()]), lens) == [(3,)]
    assert driver.sessions[-1]["database"] == "db"
    assert driver.queries[-1][0].startswith("CYPHER 5\n")
