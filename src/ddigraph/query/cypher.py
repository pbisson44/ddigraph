"""The Cypher compiler: a query as Cypher 5 or Cypher 25 text and its parameters.

Every literal is a parameter, and every label, relationship type and
property name was checked against the model when the query was built, so it
can be spliced into the text. A variable is spliced as it is, or in
backticks when it is a word Cypher reserves.
"""

from __future__ import annotations

from itertools import pairwise
from typing import Any, Literal

from ddigraph.query.model import (
    And,
    Compare,
    Count,
    EdgePattern,
    Exists,
    Filter,
    In,
    Key,
    Lang,
    Missing,
    NodePattern,
    Not,
    Or,
    Prop,
    Query,
    Scalar,
    Term,
)

#: The Cypher versions :func:`to_cypher` writes.
type Version = Literal["5", "25"]

#: Words that are no variable in Cypher, so a variable named so goes in backticks. Cypher
#: reads ``nan``, ``inf`` and ``infinity`` as floats, in any case.
_RESERVED = frozenset(
    """all and any as asc ascending by call case contains count create delete desc descending
    detach distinct else end ends exists false filter in inf infinity is limit match merge nan
    none not null on optional or order remove return set single skip starts then true union
    unwind when where with xor yield""".split()
)

#: A filter's operator -> Cypher's.
_OPERATORS = {"==": "=", "!=": "<>", "<": "<", "<=": "<=", ">": ">", ">=": ">="}


def to_cypher(query: Query, version: Version = "5") -> tuple[str, dict[str, Any]]:  # noqa: C901 - known debt, see the quality page
    """Return a query as Cypher text and its parameters.

    The text starts with ``CYPHER 5`` or ``CYPHER 25``, so a server runs it
    in that version whatever its default. Each pattern is its own ``MATCH``
    clause, so two edge patterns may match one relationship. A reach edge is
    ``MATCH (a)-[:T*1..n]->(b)`` in Cypher 5 when it starts at one hop, and
    otherwise a test that a walk of each length in its range exists, since a
    variable-length pattern never takes one relationship twice. Cypher 25
    writes every reach as ``MATCH REPEATABLE ELEMENTS (a)-[:T]->{m,n}(b)``,
    which may. A text property is returned as two columns, its value and its
    language.

    Args:
        query: The query.
        version: ``"5"`` or ``"25"``.

    Returns:
        The text, and the parameters it reads: ``p0``, ``p1``... for the
        literals, ``dataset`` for the key of the Dataset node of
        ``dataset_id``, and ``limit``.

    Raises:
        ValueError: If the version is neither.
    """
    if version not in ("5", "25"):
        raise ValueError(f"Cypher version {version!r}: write 5 or 25")
    parameters: dict[str, Any] = {}
    clauses: list[list[str]] = []  # each MATCH, with the conditions of its WHERE
    tests: list[str] = []
    if query.dataset_id is not None:
        parameters["dataset"] = query.dataset_key()
    for item in query.match:
        if isinstance(item, NodePattern):
            var = _var(item.var)
            label = f":{item.label}" if item.label else ""
            conditions = []
            if query.dataset_id is not None:
                conditions.append(
                    f"({var}.key = $dataset OR EXISTS {{ "
                    f"({var})-[:IN_DATASET]->(:DDINode {{key: $dataset}}) }})"
                )
            clauses.append([f"MATCH ({var}:DDINode{label})", *conditions])
        elif item.hops is None:
            clauses.append([f"MATCH {_hop(item.start, item.type, item.end)}"])
        elif version == "25":
            low, high = item.hops
            start, end = _var(item.start), _var(item.end)
            pattern = f"({start})-[:{item.type}]->{{{low},{high}}}({end})"
            clauses.append([f"MATCH REPEATABLE ELEMENTS {pattern}"])
        elif item.hops[0] == 1:
            start, end = _var(item.start), _var(item.end)
            clauses.append([f"MATCH ({start})-[:{item.type}*1..{item.hops[1]}]->({end})"])
        else:
            tests.append(_walks(item))
    if query.where is not None:
        tests.append(_filter(query.where, query, parameters))
    clauses[-1].extend(tests)

    lines = [f"CYPHER {version}"]
    for match, *conditions in clauses:
        lines.append(match)
        if conditions:
            lines.append("WHERE " + "\n  AND ".join(conditions))
    columns = [column for term in query.returns for column in _columns(term, query)]
    distinct = "DISTINCT " if query.distinct else ""
    lines.append(f"RETURN {distinct}" + ", ".join(columns))
    if query.order_by:
        keys = []
        for order in query.order_by:
            name = _alias(order.term)
            direction = " DESC" if order.descending else ""
            if order.descending and not isinstance(order.term, (Key, Count)):
                keys.append(f"{name} IS NULL")
            keys.append(f"{name}{direction}")
            if query.kind(order.term) == "text":
                language = _alias(order.term, lang=True)
                keys.append(f"coalesce(toLower({language}), ''){direction}")
                keys.append(f"coalesce({language}, ''){direction}")
        lines.append("ORDER BY " + ", ".join(keys))
    if query.limit is not None:
        parameters["limit"] = query.limit
        lines.append("LIMIT $limit")
    return "\n".join(lines), parameters


def _var(name: str) -> str:
    """Return a variable as Cypher reads it."""
    return f"`{name}`" if name.lower() in _RESERVED else name


def _hop(start: str, type_: str, end: str) -> str:
    return f"({_var(start)})-[:{type_}]->({_var(end)})"


def _walks(item: EdgePattern) -> str:
    """Return a test that a walk of each length of a reach's range joins its ends.

    Each relationship of the walk is its own ``MATCH``, so a walk may take one
    relationship more than once, as a reach allows.
    """
    assert item.hops is not None
    low, high = item.hops
    tests = []
    for length in range(low, high + 1):
        ends = [item.start, *(f"_x{step}" for step in range(1, length)), item.end]
        hops = " ".join(f"MATCH {_hop(a, item.type, b)}" for a, b in pairwise(ends))
        tests.append(f"EXISTS {{ {hops} }}")
    return "(" + "\n    OR ".join(tests) + ")"


def _columns(term: Term, query: Query) -> list[str]:
    """Return the RETURN columns of a term: a text property gives its value and its language."""
    if isinstance(term, Count):
        return [f"count(*) AS {_alias(term)}"]
    var = _var(term.var)
    if isinstance(term, Key):
        return [f"{var}.key AS {_alias(term)}"]
    columns = [f"{var}.{term.name} AS {_alias(term)}"]
    if query.kind(term) == "text":
        columns.append(f"{var}.{term.name}_lang AS {_alias(term, lang=True)}")
    return columns


def _alias(term: Term, *, lang: bool = False) -> str:
    """Return a column's name: ```v.key```, ```v.label```, ```v.label lang```, ```count(*)```."""
    if isinstance(term, Count):
        return "`count(*)`"
    name = "key" if isinstance(term, Key) else term.name
    return f"`{term.var}.{name}{' lang' if lang else ''}`"


def _filter(where: Filter, query: Query, parameters: dict[str, Any]) -> str:
    """Return a filter as a Cypher condition; Cypher's null is the unknown of SQL."""
    if isinstance(where, (And, Or)):
        joiner = " AND " if isinstance(where, And) else " OR "
        return "(" + joiner.join(_filter(item, query, parameters) for item in where.items) + ")"
    if isinstance(where, Not):
        return f"NOT {_filter(where.item, query, parameters)}"
    value = _value(where.term)
    if isinstance(where, Exists):
        return f"({_stored(where.term)} IS NOT NULL)"
    if isinstance(where, Missing):
        return f"({_stored(where.term)} IS NULL)"
    if isinstance(where, In):
        name = _parameter(parameters, [_literal(where.term, item) for item in where.values])
        return f"({value} IN ${name})"
    assert isinstance(where, Compare)
    name = _parameter(parameters, _literal(where.term, where.value))
    return f"({value} {_OPERATORS[where.op]} ${name})"


def _stored(term: Prop | Lang) -> str:
    """Return the property that holds a term: ``v.label``, or ``v.label_lang`` for its language."""
    suffix = "_lang" if isinstance(term, Lang) else ""
    return f"{_var(term.var)}.{term.name}{suffix}"


def _value(term: Prop | Lang) -> str:
    """Return what a filter compares: a property, or a language in lower case."""
    return f"toLower({_stored(term)})" if isinstance(term, Lang) else _stored(term)


def _literal(term: Prop | Lang, literal: Scalar) -> Scalar:
    """Return a literal as the filter compares it: a language in lower case."""
    return literal.lower() if isinstance(term, Lang) and isinstance(literal, str) else literal


def _parameter(parameters: dict[str, Any], value: object) -> str:
    """Add a literal as the next parameter, and return its name."""
    name = f"p{sum(name.startswith('p') for name in parameters)}"
    parameters[name] = value
    return name


__all__ = ["Version", "to_cypher"]
