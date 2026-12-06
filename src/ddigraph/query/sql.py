"""The SQL compilers: a query over the SQL lens's tables, as SQL or as SQL/PGQ.

:func:`to_sql` writes a :class:`~ddigraph.query.model.Query` as plain SQL
over the tables :mod:`ddigraph.lens.sql` makes, for PostgreSQL or DuckDB:

* a node pattern is a row of ``ddigraph_nodes``. One with a label (a row
  of that label in ``ddigraph_labels``) or a dataset (a row in
  ``ddigraph_memberships``, or the Dataset node) takes its nodes from a CTE
  of its own, ``MATERIALIZED``, so the database tests each node before it
  joins the patterns, and never joins every node of each pattern first;
* an edge pattern is a row of ``ddigraph_relationships`` joined to its two
  nodes, so it gives a row per relationship, as every engine does;
* a reach is a recursive CTE over the relationships of its type, bounded by
  its most hops: its rows are the pairs of nodes a walk of each length joins,
  a walk taking one relationship more than once if need be. The query keeps
  the pairs of its two nodes that are among them (an ``IN``);
* a property is a LEFT JOIN of ``ddigraph_properties``, so a missing one is
  NULL, and a filter is SQL's own three-valued logic, which is the one
  :mod:`ddigraph.query` states: a row whose filter is unknown is dropped;
* ORDER BY puts NULLs last, and sorts a text by its string, then by its
  language in lower case, then by its language as written.

Every literal is a parameter (``$1``, ``$2``...). A label, a relationship
type and a property name were checked against the model when the query was
built, so they are written into the text. Strings compare and sort by code
point: on PostgreSQL each string comparison and sort says ``COLLATE "C"``,
whatever the collation of the columns; DuckDB compares bytes.

:func:`to_pgq` writes the same query as SQL/PGQ, for DuckDB with the duckpgq
extension: the node and edge patterns are one ``GRAPH_TABLE`` match over the
property graph :meth:`ddigraph.lens.sql.SQLLens.property_graph` makes, and
the rest is the SQL of :func:`to_sql`. Two parts stay plain SQL:

* a label or a dataset, which is no label of the graph: a vertex with one
  is tested by a ``WHERE`` in the match, against the CTE :func:`to_sql`
  makes for it;
* a reach: duckpgq's quantified paths take no condition on each edge, so
  they cannot keep to one relationship type, and they find shortest paths,
  not walks of each length.

duckpgq drops the parameters of a statement that holds a ``GRAPH_TABLE``, so
:func:`to_pgq` writes each literal into the text, escaped.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from ddigraph.lens.sql import GRAPH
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
    Not,
    Or,
    Prop,
    Query,
    Scalar,
    Term,
)

#: The databases :func:`to_sql` writes for.
type Dialect = Literal["postgres", "duckdb"]

#: The column of ``ddigraph_properties`` that holds a value of each property type.
_COLUMNS = {
    "str": "string_value",
    "text": "string_value",
    "int": "integer_value",
    "float": "float_value",
    "bool": "boolean_value",
    "list": "list_value",
}

#: The kinds of value that are strings, which compare and sort by code point.
_STRINGS = frozenset({"key", "str", "text", "lang"})

#: A filter's operator -> SQL's.
_OPERATORS = {"==": "=", "!=": "<>", "<": "<", "<=": "<=", ">": ">", ">=": ">="}

#: A name of the model: a label, a relationship type or a property.
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*")

#: Each dialect's way to compare strings by code point.
_COLLATE: dict[Dialect, str] = {"postgres": ' COLLATE "C"', "duckdb": ""}


def to_sql(query: Query, dialect: Dialect = "postgres") -> tuple[str, list[Scalar]]:
    """Return a query as SQL over the SQL lens's tables, and its parameters.

    Args:
        query: The query.
        dialect: ``postgres`` or ``duckdb``.

    Returns:
        The text, and its parameters in order: ``$1`` is the first. A text
        property is returned as two columns, its string and its language.

    Raises:
        ValueError: If the dialect is neither.
    """
    if dialect not in _COLLATE:
        raise ValueError(f"SQL dialect {dialect!r}: write postgres or duckdb")
    parameters: list[Scalar] = []

    def parameter(value: Scalar) -> str:
        parameters.append(value)
        return f"${len(parameters)}"

    return _compile(query, parameter, collate=_COLLATE[dialect], pgq=False), parameters


def to_pgq(query: Query) -> str:
    """Return a query as SQL/PGQ, for DuckDB with duckpgq, over the SQL lens's graph.

    Args:
        query: The query.

    Returns:
        The text, with every literal written in it. A text property is
        returned as two columns, its string and its language.
    """
    return _compile(query, _written, collate="", pgq=True)


def _compile(query: Query, literal: Callable[[Scalar], str], *, collate: str, pgq: bool) -> str:  # noqa: C901 - known debt, see the quality page
    """Write a query as SQL, or as SQL/PGQ when ``pgq``.

    Args:
        query: The query.
        literal: Turns a literal into the text that stands for it: a
            parameter's mark, or the literal itself, escaped.
        collate: What a string comparison or sort adds to compare by code point.
        pgq: Match the node and edge patterns in a ``GRAPH_TABLE``.
    """
    nodes = {var: f"n{at}" for at, var in enumerate(query.labels())}

    def ref(var: str) -> str:
        """Return the key of a variable's node, in the match."""
        return f"g.{nodes[var]}" if pgq else f"{nodes[var]}.key"

    # A node pattern with a label or a dataset takes its nodes from a CTE of its own, made
    # once, so the database tests each node before it joins the patterns: MATERIALIZED keeps
    # PostgreSQL from folding the CTE back into the join. A reach is an IN over a subquery
    # that names no variable, which DuckDB too joins before the other patterns.
    ctes: list[str] = []
    candidates: dict[str, str] = {}  # variable -> its CTE
    if query.dataset_id is not None:
        dataset_key, dataset_id = literal(query.dataset_key() or ""), literal(query.dataset_id)
    for at, (var, label) in enumerate(query.labels().items()):
        tests = []
        if label is not None:
            tests.append(
                f"key IN (SELECT key FROM ddigraph_labels WHERE type_label = {_name(label)})"
            )
        if query.dataset_id is not None:
            tests.append(
                f"key IN (SELECT key FROM ddigraph_memberships WHERE dataset = {dataset_id}\n"
                f"      UNION ALL SELECT CAST({dataset_key} AS TEXT))"
            )
        if tests:
            candidates[var] = f"v{at}"
            ctes.append(
                f"{candidates[var]} (key) AS MATERIALIZED (\n  SELECT key FROM ddigraph_nodes\n"
                "  WHERE " + "\n    AND ".join(tests) + "\n)"
            )

    joins: list[str] = []  # the plain edge patterns, as SQL conditions or PGQ patterns
    conditions: list[str] = []
    bound: set[str] = set()  # the variables a PGQ pattern holds

    def vertex(var: str) -> str:
        """Return a variable's vertex in a PGQ pattern, with its test the first time."""
        alias, test = nodes[var], ""
        if var in candidates and var not in bound:
            test = f" WHERE {alias}.key IN (SELECT key FROM {candidates[var]})"
        bound.add(var)
        return f"({alias}:ddigraph_node{test})"

    for item in query.match:
        if not isinstance(item, EdgePattern):
            continue
        start, end = nodes[item.start], nodes[item.end]
        if item.hops is None:
            edge = f"e{len(joins)}"
            if pgq:
                joins.append(
                    f"{vertex(item.start)}-[{edge}:ddigraph_relationship"
                    f" WHERE {edge}.type = {_name(item.type)}]->{vertex(item.end)}"
                )
            else:
                joins.append(
                    f"{edge}.start_key = {start}.key AND {edge}.type = {_name(item.type)}"
                    f" AND {edge}.end_key = {end}.key"
                )
        else:
            reach = f"reach{len(conditions)}"
            ctes.append(_reach(reach, item))
            conditions.append(
                f"({start}.key, {end}.key) IN (SELECT start_key, end_key"
                f" FROM {reach} WHERE hops >= {item.hops[0]})"
            )

    selected = ", ".join(f"{ref(var)} AS {alias}" for var, alias in nodes.items())
    if pgq:
        patterns = [*joins, *(vertex(var) for var in nodes if var not in bound)]
        columns = ", ".join(f"{alias}.key AS {alias}" for alias in nodes.values())
        # duckpgq reads "GRAPH_TABLE (...) AS g" as an error, and "GRAPH_TABLE (...) g" well.
        match = "\n".join(
            [
                f"SELECT {selected}",
                f"FROM GRAPH_TABLE ({GRAPH}",
                "  MATCH " + ",\n    ".join(patterns),
                # The reach tests go inside the match, which duckpgq filters before it joins.
                *(["  WHERE " + "\n    AND ".join(conditions)] if conditions else []),
                f"  COLUMNS ({columns})",
                ") g",
            ]
        )
    else:
        tables = [f"{candidates.get(var, 'ddigraph_nodes')} AS {nodes[var]}" for var in nodes]
        tables += [f"ddigraph_relationships AS e{at}" for at in range(len(joins))]
        match = f"SELECT {selected}\nFROM {', '.join(tables)}"
        conditions = joins + conditions
        if conditions:
            match += "\nWHERE " + "\n  AND ".join(conditions)

    properties: dict[tuple[str, str], str] = {}

    def value(term: Prop | Lang, column: str | None = None) -> str:
        """Return a property's column, joining its row on first use."""
        alias = properties.setdefault((term.var, term.name), f"p{len(properties)}")
        if column is None:
            column = "language" if isinstance(term, Lang) else _COLUMNS[query.kind(term)]
        return f"{alias}.{column}"

    columns_of: dict[Term, int] = {}  # each returned term's first column
    returned: list[str] = []
    for term in query.returns:
        columns_of[term] = len(returned)
        if isinstance(term, Count):
            returned.append("count(*)")
        elif isinstance(term, Key):
            returned.append(f"m.{nodes[term.var]}")
        else:
            returned.append(value(term))
            if query.kind(term) == "text":
                returned.append(value(term, "language"))
    where = None if query.where is None else _filter(query.where, query, value, literal, collate)

    distinct = "DISTINCT " if query.distinct else ""
    body = ", ".join(f"{column} AS c{at}" for at, column in enumerate(returned))
    lines = [f"SELECT {distinct}{body}", "FROM (", _indent(match), ") AS m"]
    lines += [
        f"LEFT JOIN ddigraph_properties AS {alias}\n"
        f"  ON {alias}.key = m.{nodes[var]} AND {alias}.name = {_name(name)}"
        for (var, name), alias in properties.items()
    ]
    if where is not None:
        lines.append(f"WHERE {where}")
    text = "\n".join(lines)

    if query.order_by:
        keys = []
        for order in query.order_by:
            at, kind = columns_of[order.term], query.kind(order.term)
            direction = "DESC" if order.descending else "ASC"
            strings = collate if kind in _STRINGS else ""
            keys.append(f"c{at}{strings} {direction} NULLS LAST")
            if kind == "text":
                keys.append(f"coalesce(lower(c{at + 1}), ''){collate} {direction}")
                keys.append(f"coalesce(c{at + 1}, ''){collate} {direction}")
        names = ", ".join(f"c{at}" for at in range(len(returned)))
        # Not indented: to_pgq writes literals into the text, and a literal may hold a line break.
        text = f"SELECT {names}\nFROM (\n{text}\n) AS r\nORDER BY {', '.join(keys)}"
        if query.limit is not None:
            text += f"\nLIMIT {literal(query.limit)}"
    if ctes:
        text = "WITH RECURSIVE " + ",\n".join(ctes) + "\n" + text
    return text


def _reach(name: str, item: EdgePattern) -> str:
    """Return the recursive CTE of a reach: each pair a walk of 1 to ``max`` steps joins.

    A row ``(start_key, end_key, hops)`` says that a walk of ``hops``
    relationships of the type leads from one node to the other.
    """
    assert item.hops is not None
    type_ = _name(item.type)
    return (
        f"{name} (start_key, end_key, hops) AS (\n"
        f"  SELECT start_key, end_key, 1 FROM ddigraph_relationships WHERE type = {type_}\n"
        "  UNION\n"
        "  SELECT r.start_key, e.end_key, r.hops + 1\n"
        f"  FROM {name} AS r JOIN ddigraph_relationships AS e ON e.start_key = r.end_key\n"
        f"  WHERE e.type = {type_} AND r.hops < {item.hops[1]}\n"
        ")"
    )


def _filter(
    where: Filter,
    query: Query,
    value: Callable[[Prop | Lang], str],
    literal: Callable[[Scalar], str],
    collate: str,
) -> str:
    """Return a filter as a SQL condition; SQL's NULL is the unknown of the query."""
    if isinstance(where, (And, Or)):
        joiner = " AND " if isinstance(where, And) else " OR "
        parts = (_filter(item, query, value, literal, collate) for item in where.items)
        return "(" + joiner.join(parts) + ")"
    if isinstance(where, Not):
        return f"NOT {_filter(where.item, query, value, literal, collate)}"
    stored = value(where.term)
    if isinstance(where, Exists):
        return f"({stored} IS NOT NULL)"
    if isinstance(where, Missing):
        return f"({stored} IS NULL)"
    lang = isinstance(where.term, Lang)
    compared = f"lower({stored})" if lang else stored
    if ("lang" if lang else query.kind(where.term)) in _STRINGS:
        compared += collate

    def written(item: Scalar) -> str:
        return literal(item.lower() if lang and isinstance(item, str) else item)

    if isinstance(where, In):
        return f"({compared} IN ({', '.join(written(item) for item in where.values)}))"
    assert isinstance(where, Compare)
    return f"({compared} {_OPERATORS[where.op]} {written(where.value)})"


def _name(name: str) -> str:
    """Return a name of the model as a SQL string literal.

    Raises:
        ValueError: If it is not a name: the query's checks let none through.
    """
    if not _NAME.fullmatch(name):
        raise ValueError(f"{name!r} is no name of the model")
    return f"'{name}'"


def _written(value: Scalar) -> str:
    """Return a literal as SQL text: a string quoted, with U+0000 as ``chr(0)``."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"CAST('{value!r}' AS DOUBLE)"
    parts = ["'" + part.replace("'", "''") + "'" for part in value.split("\x00")]
    return parts[0] if len(parts) == 1 else "(" + " || chr(0) || ".join(parts) + ")"


def _indent(text: str) -> str:
    return "\n".join(f"  {line}" for line in text.splitlines())


__all__ = ["Dialect", "to_pgq", "to_sql"]
