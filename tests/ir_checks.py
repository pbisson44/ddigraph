"""Shared checks that a frontend's IR stream follows the IR rules and the mapping spec.

The frontend tests (``tests/test_ir_*.py``) call :func:`assert_conforms` on
every stream they parse, so the three frontends answer to one definition of
"conforms": the rules in :mod:`ddigraph.ir.model` and the tables generated
from the spec into ``ddigraph.schema._generated.model``.
"""

from __future__ import annotations

from collections.abc import Iterable

from ddigraph import urn
from ddigraph.ir.model import (
    LANGUAGE_TAG,
    GraphChunk,
    Node,
    ParseReport,
    Text,
    joined_texts,
    user_id_pairs,
)
from ddigraph.schema._generated import model

_KINDS = {urn.Urn: "urn", urn.Scoped: "scoped", urn.Derived: "derived"}
_TYPES: dict[str, type] = {"str": str, "int": int, "float": float, "text": Text, "list": list}


def _flavor(node: Node, flavor: str) -> str:
    """The Dataset node belongs to the system flavor; every other node to the stream's."""
    return "system" if node.label == "Dataset" else flavor


def _fits(ends: tuple[str, ...], flavor: str, label: str) -> bool:
    """Return whether a spec end (a flavor, or ``flavor.Label``) covers this node."""
    return any(end in (flavor, f"{flavor}.{label}") for end in ends)


def _has_type(value: object, kind: str) -> bool:
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "list":
        items = {type(item) for item in value} if isinstance(value, list) else set()
        return len(items) == 1 and items <= {str, int, float, bool}
    if isinstance(value, Text) and value.lang is not None:
        return kind == "text" and LANGUAGE_TAG.fullmatch(value.lang) is not None
    # A bool is an int in Python, but never an int property.
    return isinstance(value, _TYPES[kind]) and not isinstance(value, bool)


def assert_conforms(
    chunks: Iterable[GraphChunk], flavor: str, report: ParseReport | None = None
) -> list[GraphChunk]:
    """Check one frontend's stream against the IR rules and the spec.

    Args:
        chunks: The stream.
        flavor: ``codebook``, ``lifecycle`` or ``cdi``.
        report: The frontend's report, whose reference counts must add up.

    Returns:
        The chunks, as a list, for further checks.
    """
    stream = list(chunks)
    assert stream, "the stream is empty"
    datasets = [node for chunk in stream for node in chunk.nodes if node.label == "Dataset"]
    assert len(datasets) == 1, f"{len(datasets)} Dataset nodes; there must be one"
    assert datasets[0] in stream[0].nodes, "the Dataset node must be in the first chunk"

    seen: dict[str, Node] = {}
    edges: set[tuple[str, str, str, int | None]] = set()
    for chunk in stream:
        for node in chunk.nodes:
            where = f"{node.label} {node.key}"
            node_flavor = _flavor(node, flavor)
            assert node.key not in seen, f"{where}: key given twice"
            assert node.key == urn.key(node.identity), f"{where}: key is not key(identity)"
            assert node.label in model.LABELS[node_flavor], f"{where}: not a {node_flavor} label"
            kind = _KINDS[type(node.identity)]
            assert kind in model.IDENTITY[node_flavor], f"{where}: a {kind} identity"
            owned = {prop.name: prop for prop in model.NODE_PROPERTIES[(node_flavor, node.label)]}
            extra = set(node.properties) - set(owned)
            assert not extra, f"{where}: properties the spec does not own: {sorted(extra)}"
            for name, value in node.properties.items():
                assert value is not None and value != [], f"{where}: {name} is empty"
                assert _has_type(value, owned[name].type), f"{where}: {name}={value!r}"
            for name in owned:
                if owned[name].type == "text":
                    joined_texts(node.properties, name)  # raises on broken translations
            user_id_pairs(node.properties)  # raises on user IDs out of step or order
            if node.unresolved is None:
                required = {prop.name for prop in owned.values() if prop.required}
                missing = required - set(node.properties)
                assert not missing, f"{where}: required properties missing: {sorted(missing)}"
            seen[node.key] = node
        for rel in chunk.relationships:
            where = f"{rel.type} {rel.start} -> {rel.end}"
            assert rel.start in seen, f"{where}: the start is not in this chunk or an earlier one"
            assert rel.end in seen, f"{where}: the end is not in this chunk or an earlier one"
            start, end = seen[rel.start], seen[rel.end]
            fitting = [
                spec
                for spec in model.RELATIONSHIPS
                if spec.type == rel.type
                and _fits(spec.start, _flavor(start, flavor), start.label)
                and _fits(spec.end, _flavor(end, flavor), end.label)
            ]
            assert fitting, f"{where}: {start.label} -> {end.label} is not in the spec"
            assert (rel.ordinal is not None) == fitting[0].ordered, f"{where}: ordinal"
            edge = (rel.type, rel.start, rel.end, rel.ordinal)
            assert edge not in edges, f"{where}: written twice"
            edges.add(edge)

    if report is not None:
        counted = report.resolved + sum(report.unresolved.values())
        assert report.references == counted, "references != resolved + unresolved"
    return stream
