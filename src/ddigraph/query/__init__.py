"""One small, typed graph query that every engine runs and answers alike.

A :class:`Query` is a plain data structure, a core subset of GQL pattern
matching, written once in Python:

>>> from ddigraph.query import Query, compare, edge, key, node, prop
>>> query = Query(
...     match=[node("v", "Variable"), node("c", "Concept"), edge("v", "USES_CONCEPT", "c")],
...     where=compare(prop("v", "name"), "==", "age"),
...     returns=[key("v"), prop("c", "label")],
... )

:func:`to_cypher` writes it as Cypher 5 or 25 for the Neo4j lens,
:func:`to_sparql` as SPARQL for the RDF and Oxigraph lenses, :func:`to_sql`
as SQL and :func:`to_pgq` as SQL/PGQ for the SQL lens (PostgreSQL and
DuckDB), and :func:`evaluate` runs it in Python over a
:class:`~ddigraph.lens.memory.MemoryLens`, as the reference every engine is
compared with. :func:`run` runs it on any of them and gives the rows as IR
values. :func:`generate` draws valid queries over a graph, for
``python -m ddigraph.conform query``.

**Patterns.** A node pattern binds a variable to a node that has a type
label (in Neo4j, that label; in RDF, its project class), or to any
``:DDINode`` when it names none. An edge pattern joins two bound variables
by a relationship type, as the IR directs it. With ``hops=(min, max)``
(1 <= min <= max <= 8) it asks instead whether the end can be reached from
the start by a walk of min to max relationships of the type, which may take
one relationship more than once: such a query must be DISTINCT, since
engines count paths differently, and cannot return ``count(*)``.

**Semantics.** Matching is homomorphism, as SQL joins and SPARQL have: two
edge patterns may match the same relationship, and two variables the same
node. The rows are a multiset: an edge pattern gives a row per relationship
it matches. DISTINCT makes them a set.

**Filters** compare a property with a literal (``==``, ``!=``, ``<``,
``<=``, ``>``, ``>=``), test it is ``in`` a list of literals, or that it
``exists`` or is ``missing``; ``and``, ``or`` and ``not`` combine them. A
missing property compares as unknown, as in SQL: a filter that is unknown
drops the row, and ``not`` unknown is unknown. A text property compares by
its string; its language is a term of its own (:func:`lang`), which compares
in lower case, since a language tag ignores case. A list property takes
``exists`` and ``missing`` only.

**Returns** are keys and properties (a text property gives a
:class:`~ddigraph.ir.model.Text`), or ``count(*)`` alone, with optional
DISTINCT. ORDER BY sorts by returned terms, ascending or descending, with
missing values last either way; a text sorts by its string, then by its
language in lower case, one with none first, then by its language as
written (in ascending order: descending reverses the last two). LIMIT
needs an ORDER BY over every returned term, so that every engine keeps the
same rows.

**Dataset.** ``dataset_id`` restricts every node variable to the members
of that dataset, as ``read(dataset_id=...)`` reads them, and its Dataset node.
The steps of a reach may pass through any node.

**Where engines differ.** Oxigraph keeps a language in lower case, so two
texts whose languages differ only in case are one value there, and each
comes back in the case BCP 47 recommends. Neo4j compares two strings by
their UTF-16 code units in ``<``, ``<=``, ``>`` and ``>=``, so there a
character above U+FFFF comes before one from U+E000 to U+FFFF, where the
other engines put it after; its ORDER BY is not affected.

**Typing.** A query is checked as it is built. A label must be one of the
model's (:mod:`ddigraph.schema._generated.model`), a relationship type one of
its types, and a property one the variable's label owns (with no label, one
some label owns); a literal must have the property's type. A wrong name
raises :class:`ValueError` naming it and the nearest valid one. A variable
is bound by a node pattern before anything uses it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from ddigraph.ir.model import Text
from ddigraph.lens.memory import MemoryLens
from ddigraph.query.cypher import Version, to_cypher
from ddigraph.query.evaluate import evaluate
from ddigraph.query.generate import generate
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
    Order,
    Pattern,
    Prop,
    Query,
    Row,
    RowValue,
    Scalar,
    Term,
    and_,
    asc,
    compare,
    count,
    desc,
    edge,
    exists,
    is_in,
    key,
    lang,
    missing,
    node,
    not_,
    or_,
    prop,
)
from ddigraph.query.sparql import to_sparql
from ddigraph.query.sql import to_pgq, to_sql

if TYPE_CHECKING:
    from neo4j import Driver, ManagedTransaction

    from ddigraph.lens.neo4j import Neo4jLens
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.rdf import RDFLens
    from ddigraph.lens.sql import SQLLens

#: The first Neo4j release that runs Cypher 25.
_CYPHER_25_FROM = 2025


def run(
    query: Query,
    target: MemoryLens | Neo4jLens | RDFLens | OxigraphLens | SQLLens | Driver,
    *,
    cypher: Version | None = None,
    database: str | None = None,
) -> list[Row]:
    """Run a query on a lens, or on a Neo4j driver, and give its rows.

    A :class:`~ddigraph.lens.memory.MemoryLens` runs :func:`evaluate`; a
    :class:`~ddigraph.lens.neo4j.Neo4jLens` or a ``neo4j`` driver runs
    :func:`to_cypher`'s text, in Cypher 25 on Neo4j 2025 or later and in
    Cypher 5 before, unless ``cypher`` says which; an
    :class:`~ddigraph.lens.rdf.RDFLens` or an
    :class:`~ddigraph.lens.oxigraph.OxigraphLens` runs :func:`to_sparql`'s;
    a :class:`~ddigraph.lens.sql.SQLLens` runs :func:`to_pgq`'s on DuckDB
    with duckpgq loaded on its connection, and :func:`to_sql`'s otherwise.
    The Oxigraph lens gives each language in the case BCP 47 recommends, as
    its reads do.

    Args:
        query: The query.
        target: The lens or driver.
        cypher: The Cypher version, for Neo4j; None picks it by the
            server's version.
        database: The database of a driver; a Neo4j lens uses its own.

    Returns:
        The rows, as tuples of keys, strings, integers, floats, booleans,
        Texts and None, in the query's order when it has one.

    Raises:
        TypeError: If the target is none of those.
    """
    from ddigraph.lens.oxigraph import OxigraphLens
    from ddigraph.lens.rdf import RDFLens
    from ddigraph.lens.sql import SQLLens

    if isinstance(target, MemoryLens):
        return evaluate(query, target)
    if isinstance(target, SQLLens):
        if target.property_graph():
            found = target.fetch(to_pgq(query))
        else:
            sql, sql_parameters = to_sql(query, target.dialect)
            found = target.fetch(sql, sql_parameters)
        return [_row(query, list(values), typed=True) for values in found]
    if isinstance(target, OxigraphLens):
        solutions = target.store.query(to_sparql(query))
        width = len(solutions.variables)  # type: ignore[union-attr]
        return [
            _row(query, [_oxigraph_lexical(solution[at]) for at in range(width)], oxigraph=True)
            for solution in solutions  # type: ignore[union-attr]
        ]
    if isinstance(target, RDFLens):
        result = target.graph.query(to_sparql(query))
        return [_row(query, [_lexical(term) for term in row]) for row in result]  # type: ignore[union-attr]
    driver, database = _driver(target, database)
    version = cypher or cypher_version(driver, database=database)
    text, parameters = to_cypher(query, version)
    with driver.session(database=database, notifications_min_severity="OFF") as session:
        records = session.execute_read(_values, text, parameters)
    return [_row(query, values, typed=True) for values in records]


def cypher_version(target: Neo4jLens | Driver, *, database: str | None = None) -> Version:
    """Return the Cypher version :func:`run` picks for a server: 25 from Neo4j 2025, else 5.

    Args:
        target: A Neo4j lens, or a driver for the server.
        database: The database of a driver to ask through; None for the default.

    Returns:
        ``"25"`` or ``"5"``.

    Raises:
        TypeError: If the target is neither.
    """
    driver, database = _driver(target, database)
    with driver.session(database=database) as session:
        record = session.run(
            "CALL dbms.components() YIELD name, versions "
            "WHERE name = 'Neo4j Kernel' RETURN versions[0] AS version"
        ).single()
    major = int(str(record["version"] if record else "5").split(".")[0])
    return "25" if major >= _CYPHER_25_FROM else "5"


def _driver(target: object, database: str | None) -> tuple[Driver, str | None]:
    """Return the driver and database of a Neo4j lens, or a driver and the database given.

    Raises:
        TypeError: If the target is neither.
    """
    from ddigraph.lens.neo4j import Neo4jLens

    if isinstance(target, Neo4jLens):
        return target.driver, target.database
    if callable(getattr(target, "session", None)):
        return cast("Driver", target), database
    raise TypeError(f"Cannot run a query on a {type(target).__name__}")


def _values(tx: ManagedTransaction, text: str, parameters: dict[str, Any]) -> list[list[Any]]:
    return [record.values() for record in tx.run(text, parameters)]


def _lexical(term: object) -> str | None:
    """Return the lexical form of an ``rdflib`` term, or None when unbound."""
    return None if term is None else str(term)


def _oxigraph_lexical(term: Any) -> str | None:
    """Return the lexical form of a ``pyoxigraph`` term, or None when unbound."""
    return None if term is None else str(term.value)


def _row(query: Query, values: list[Any], *, typed: bool = False, oxigraph: bool = False) -> Row:
    """Turn an engine's columns into a row of IR values.

    Args:
        query: The query; its returned terms say what each column holds.
        values: The columns: a text property's value and language take two.
        typed: Whether the columns hold Python values already (Neo4j), not
            lexical forms (SPARQL).
        oxigraph: Whether a language comes from Oxigraph, in lower case.
    """
    from ddigraph.lens.oxigraph import bcp47_case

    row: list[RowValue] = []
    columns = iter(values)
    for term in query.returns:
        kind = query.kind(term)
        found = next(columns)
        if kind == "text":
            language = next(columns) or None
            if language is not None and oxigraph:
                language = bcp47_case(language)
            row.append(None if found is None else Text(str(found), language))
        elif found is None or typed:
            row.append(found)
        elif kind in ("int", "count"):
            row.append(int(found))
        elif kind == "float":
            row.append(float(found))
        elif kind == "bool":
            row.append(found in ("true", "1"))
        else:
            row.append(str(found))
    return tuple(row)


__all__ = [
    "And",
    "Compare",
    "Count",
    "EdgePattern",
    "Exists",
    "Filter",
    "In",
    "Key",
    "Lang",
    "Missing",
    "NodePattern",
    "Not",
    "Or",
    "Order",
    "Pattern",
    "Prop",
    "Query",
    "Row",
    "RowValue",
    "Scalar",
    "Term",
    "Version",
    "and_",
    "asc",
    "compare",
    "count",
    "cypher_version",
    "desc",
    "edge",
    "evaluate",
    "exists",
    "generate",
    "is_in",
    "key",
    "lang",
    "missing",
    "node",
    "not_",
    "or_",
    "prop",
    "run",
    "to_cypher",
    "to_pgq",
    "to_sparql",
    "to_sql",
]
