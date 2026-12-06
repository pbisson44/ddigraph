"""The query: a plain data structure that every compiler and the evaluator walk.

A :class:`Query` is built from patterns, filters and terms, each a frozen
``msgspec`` Struct, and is checked against the model
(:mod:`ddigraph.schema._generated.model`) as it is built: a wrong name or a
literal of the wrong type raises :class:`ValueError` there, before any engine
sees it. The tiny helpers (:func:`node`, :func:`edge`, :func:`prop`,
:func:`compare`...) build the parts.
"""

from __future__ import annotations

import difflib
import math
import re
from collections.abc import Iterator, Sequence
from typing import Any

import msgspec

from ddigraph import urn
from ddigraph.ir.model import DATASET_LOCAL_ID, Text
from ddigraph.lens.memory import MEMBERSHIP_TYPE
from ddigraph.schema._generated.model import LABELS, NODE_PROPERTIES, RELATIONSHIPS

#: The most hops a reach edge may span.
MAX_HOPS = 8

#: The comparison operators, as a filter names them.
OPERATORS = ("==", "!=", "<", "<=", ">", ">=")

#: A literal a filter compares with.
type Scalar = str | int | float | bool

#: A value in a row: a key, a property value (a text property's is a Text), a count, or None.
type RowValue = str | int | float | bool | Text | None

#: One row of a result.
type Row = tuple[RowValue, ...]

#: A variable: a letter, then letters, digits or ``_``. A compiler's own names start with ``_``.
_VARIABLE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")

#: Every type label of every flavor.
_LABELS = frozenset(label for labels in LABELS.values() for label in labels)

#: Label -> property -> its type, over every flavor that has the label.
_OWNED: dict[str, dict[str, str]] = {}
for (_flavor, _label), _properties in NODE_PROPERTIES.items():
    _OWNED.setdefault(_label, {}).update({prop.name: prop.type for prop in _properties})

#: Property -> its type, over every label. No property has two types.
_ANY: dict[str, str] = {name: kind for owned in _OWNED.values() for name, kind in owned.items()}

#: Every relationship type of a stream; ``IN_DATASET`` is the lens's membership.
_TYPES = frozenset(spec.type for spec in RELATIONSHIPS) - {MEMBERSHIP_TYPE}

#: A property's type -> the Python type of a literal compared with it.
_LITERALS: dict[str, type] = {"str": str, "text": str, "int": int, "float": float, "bool": bool}

#: The range of an int literal: a signed 64-bit integer, as an int property is.
_INT_MIN, _INT_MAX = -(2**63), 2**63 - 1


class NodePattern(msgspec.Struct, frozen=True):
    """A node: a variable, and the type label it must have, if any.

    Attributes:
        var: The variable it binds.
        label: A type label of the model, such as ``Variable``; None matches
            any ``:DDINode``.
    """

    var: str
    label: str | None = None


class EdgePattern(msgspec.Struct, frozen=True):
    """A relationship from one bound variable to another, as the IR directs it.

    Attributes:
        start: The variable at its start.
        type: A relationship type of the model, such as ``USES_CONCEPT``.
        end: The variable at its end.
        hops: None for one relationship; ``(min, max)`` asks whether ``end``
            can be reached from ``start`` over ``min`` to ``max`` relationships
            of the type, the same one more than once if need be.
    """

    start: str
    type: str
    end: str
    hops: tuple[int, int] | None = None

    def __post_init__(self) -> None:
        """Keep the hops as a tuple."""
        if self.hops is not None:
            msgspec.structs.force_setattr(self, "hops", tuple(self.hops))


class Key(msgspec.Struct, frozen=True):
    """A node's key.

    Attributes:
        var: The node's variable.
    """

    var: str


class Prop(msgspec.Struct, frozen=True):
    """A node's property: a text property's value is a Text, and compares by its string.

    Attributes:
        var: The node's variable.
        name: The property's name.
    """

    var: str
    name: str


class Lang(msgspec.Struct, frozen=True):
    """The language of a node's text property, which compares without regard to case.

    Attributes:
        var: The node's variable.
        name: The text property's name.
    """

    var: str
    name: str


class Count(msgspec.Struct, frozen=True):
    """``count(*)``: the number of rows the match gives."""


class Compare(msgspec.Struct, frozen=True):
    """A property, or a language, compared with a literal.

    Attributes:
        term: The property or language.
        op: One of :data:`OPERATORS`.
        value: A literal of the property's type; a string for a text
            property or a language.
    """

    term: Prop | Lang
    op: str
    value: Scalar


class In(msgspec.Struct, frozen=True):
    """A property, or a language, equal to one of a few literals.

    Attributes:
        term: The property or language.
        values: The literals, at least one, each of the property's type.
    """

    term: Prop | Lang
    values: Sequence[Scalar]

    def __post_init__(self) -> None:
        """Keep the values as a tuple; a string is refused, not split into its characters.

        Raises:
            ValueError: If the values are a string.
        """
        if isinstance(self.values, str):
            raise ValueError(f"in {self.values!r}: give a list of values, not a string")
        msgspec.structs.force_setattr(self, "values", tuple(self.values))


class Exists(msgspec.Struct, frozen=True):
    """A property, or a language, that the node has.

    Attributes:
        term: The property or language.
    """

    term: Prop | Lang


class Missing(msgspec.Struct, frozen=True):
    """A property, or a language, that the node lacks.

    Attributes:
        term: The property or language.
    """

    term: Prop | Lang


class And(msgspec.Struct, frozen=True):
    """Every filter holds.

    Attributes:
        items: The filters, at least one.
    """

    items: Sequence[Filter]

    def __post_init__(self) -> None:
        """Keep the filters as a tuple."""
        msgspec.structs.force_setattr(self, "items", tuple(self.items))


class Or(msgspec.Struct, frozen=True):
    """One filter or more holds.

    Attributes:
        items: The filters, at least one.
    """

    items: Sequence[Filter]

    def __post_init__(self) -> None:
        """Keep the filters as a tuple."""
        msgspec.structs.force_setattr(self, "items", tuple(self.items))


class Not(msgspec.Struct, frozen=True):
    """The filter does not hold; not unknown is unknown.

    Attributes:
        item: The filter.
    """

    item: Filter


class Order(msgspec.Struct, frozen=True):
    """One key of an ORDER BY: a returned term, ascending or descending, missing values last.

    Attributes:
        term: A term the query returns.
        descending: Whether the largest value comes first.
    """

    term: Key | Prop | Count
    descending: bool = False


type Pattern = NodePattern | EdgePattern
type Term = Key | Prop | Count
type Filter = Compare | In | Exists | Missing | And | Or | Not


class Query(msgspec.Struct, frozen=True):
    """A query that every engine runs alike.

    It is checked as it is built (see the module docstring of
    :mod:`ddigraph.query`), and lists are kept as tuples.

    Attributes:
        match: The node and edge patterns. A variable is bound by a node
            pattern, before any edge or term uses it.
        returns: The returned terms: keys and properties, or ``count(*)`` alone.
        where: The filter a row must pass, if any.
        distinct: Whether to drop repeated rows; a query with a reach edge must.
        order_by: The returned terms to sort by, in order.
        limit: The most rows to give; only with an order over every returned term.
        dataset_id: Match only that dataset's members, and its Dataset node.

    Raises:
        ValueError: If the query breaks a rule; the message names what is
            wrong, and the nearest valid name when a name is wrong.
    """

    match: Sequence[Pattern]
    returns: Sequence[Term]
    where: Filter | None = None
    distinct: bool = False
    order_by: Sequence[Order] = ()
    limit: int | None = None
    dataset_id: str | None = None

    def __post_init__(self) -> None:
        """Keep lists as tuples, and check the query."""
        for field in ("match", "returns", "order_by"):
            msgspec.structs.force_setattr(self, field, tuple(getattr(self, field)))
        _check(self)

    def labels(self) -> dict[str, str | None]:
        """Return each variable's label (None when it has none), in the order they are bound."""
        return {item.var: item.label for item in self.match if isinstance(item, NodePattern)}

    def kind(self, term: Term | Lang) -> str:
        """Return what a term gives: ``key``, ``count``, ``lang`` or its property's type.

        Args:
            term: A term of this query.

        Returns:
            ``key``, ``count``, ``lang``, or ``str``, ``int``, ``float``,
            ``bool``, ``text`` or ``list``.
        """
        if isinstance(term, Key):
            return "key"
        if isinstance(term, Count):
            return "count"
        if isinstance(term, Lang):
            return "lang"
        return owned(self.labels()[term.var])[term.name]

    def reaches(self) -> bool:
        """Return whether an edge pattern asks for reachability."""
        return any(isinstance(item, EdgePattern) and item.hops for item in self.match)

    def dataset_key(self) -> str | None:
        """Return the key of the Dataset node of :attr:`dataset_id`, or None."""
        if self.dataset_id is None:
            return None
        return urn.key(urn.Scoped(self.dataset_id, DATASET_LOCAL_ID))


# -- helpers -----------------------------------------------------------------------------------


def node(var: str, label: str | None = None) -> NodePattern:
    """Return a node pattern: ``(var:label)``."""
    return NodePattern(var, label)


def edge(start: str, type_: str, end: str, *, hops: tuple[int, int] | None = None) -> EdgePattern:
    """Return an edge pattern: ``(start)-[:type]->(end)``, or a reach over ``hops``."""
    return EdgePattern(start, type_, end, hops)


def key(var: str) -> Key:
    """Return the key of a node."""
    return Key(var)


def prop(var: str, name: str) -> Prop:
    """Return a property of a node."""
    return Prop(var, name)


def lang(var: str, name: str) -> Lang:
    """Return the language of a node's text property."""
    return Lang(var, name)


def count() -> Count:
    """Return ``count(*)``."""
    return Count()


def compare(term: Prop | Lang, op: str, value: Scalar) -> Compare:
    """Return a comparison, such as ``compare(prop("v", "name"), "==", "age")``."""
    return Compare(term, op, value)


def is_in(term: Prop | Lang, values: Sequence[Scalar]) -> In:
    """Return a filter that the term equals one of the values."""
    return In(term, values)


def exists(term: Prop | Lang) -> Exists:
    """Return a filter that the node has the property, or the language."""
    return Exists(term)


def missing(term: Prop | Lang) -> Missing:
    """Return a filter that the node lacks the property, or the language."""
    return Missing(term)


def and_(*items: Filter) -> And:
    """Return a filter that every one of the filters holds."""
    return And(items)


def or_(*items: Filter) -> Or:
    """Return a filter that one of the filters holds."""
    return Or(items)


def not_(item: Filter) -> Not:
    """Return a filter that the filter does not hold."""
    return Not(item)


def asc(term: Term) -> Order:
    """Return an ascending order on a returned term."""
    return Order(term)


def desc(term: Term) -> Order:
    """Return a descending order on a returned term."""
    return Order(term, descending=True)


def filters(where: Filter | None) -> Iterator[Compare | In | Exists | Missing]:
    """Yield the comparisons and tests of a filter, depth first.

    Args:
        where: A filter, or None.

    Yields:
        Each leaf of the filter.
    """
    if where is None:
        return
    if isinstance(where, (And, Or)):
        for item in where.items:
            yield from filters(item)
    elif isinstance(where, Not):
        yield from filters(where.item)
    else:
        yield where


# -- checks ------------------------------------------------------------------------------------


def _check(query: Query) -> None:  # noqa: C901 - known debt, see the quality page
    """Check a query against the model and the rules of :mod:`ddigraph.query`.

    Raises:
        ValueError: If it breaks one.
    """
    if not query.match:
        raise ValueError("A query matches one node pattern or more")
    bound: dict[str, str | None] = {}
    for item in query.match:
        if isinstance(item, NodePattern):
            _check_node(item, bound)
        elif isinstance(item, EdgePattern):
            _check_edge(item, bound)
        else:
            raise ValueError(f"{item!r} is no node or edge pattern")

    if not query.returns:
        raise ValueError("A query returns one term or more")
    if any(isinstance(term, Count) for term in query.returns) and len(query.returns) > 1:
        raise ValueError("count(*) is returned alone")
    for at, term in enumerate(query.returns):
        _check_term(term, bound, returned=True)
        if term in query.returns[:at]:
            raise ValueError(f"{_shown(term)} is returned twice")
    if query.reaches():
        if not query.distinct:
            raise ValueError(
                "A query with a reach edge must be DISTINCT: engines count the paths "
                "of a reach differently"
            )
        if isinstance(query.returns[0], Count):
            raise ValueError("A query with a reach edge cannot return count(*), which counts paths")

    for leaf in filters(query.where):
        _check_filter(leaf, bound)
    _check_tree(query.where)

    for order in query.order_by:
        if not isinstance(order, Order):
            raise ValueError(f"{order!r} is no Order; use asc() or desc()")
        if order.term not in query.returns:
            raise ValueError(f"ORDER BY {_shown(order.term)}: order by a returned term")
    if query.limit is not None:
        if type(query.limit) is not int or query.limit < 0:
            raise ValueError(f"LIMIT takes a count of 0 or more, not {query.limit!r}")
        ordered = {order.term for order in query.order_by}
        if not ordered >= set(query.returns):
            raise ValueError(
                "LIMIT needs an ORDER BY over every returned term, so that every engine "
                "keeps the same rows"
            )
    if query.dataset_id is not None:
        if not isinstance(query.dataset_id, str):
            raise ValueError(f"dataset_id is a string, not {query.dataset_id!r}")
        try:
            query.dataset_key()
        except ValueError as error:  # as every engine but the evaluator would refuse it
            raise ValueError(f"dataset_id {query.dataset_id!r} is no dataset ID: {error}") from None


def _check_node(item: NodePattern, bound: dict[str, str | None]) -> None:
    if not isinstance(item.var, str) or not _VARIABLE.fullmatch(item.var):
        raise ValueError(
            f"Variable {item.var!r}: a variable is a letter, then letters, digits or _"
        )
    if item.var in bound:
        raise ValueError(f"Variable {item.var!r} is bound twice")
    if item.label is not None and item.label not in _LABELS:
        raise ValueError(f"Unknown label {item.label!r}{_nearest(item.label, _LABELS)}")
    bound[item.var] = item.label


def _check_edge(item: EdgePattern, bound: dict[str, str | None]) -> None:
    for var in (item.start, item.end):
        _check_bound(var, bound)
    if item.type == MEMBERSHIP_TYPE:
        raise ValueError(f"{MEMBERSHIP_TYPE} is the dataset membership: use dataset_id")
    if item.type not in _TYPES:
        raise ValueError(f"Unknown relationship type {item.type!r}{_nearest(item.type, _TYPES)}")
    if item.hops is not None:
        low, high = item.hops
        if not all(type(hop) is int for hop in item.hops) or not 1 <= low <= high <= MAX_HOPS:
            raise ValueError(f"hops {item.hops!r}: a reach takes 1 <= min <= max <= {MAX_HOPS}")


def _check_bound(var: str, bound: dict[str, str | None]) -> None:
    if var not in bound:
        raise ValueError(f"Variable {var!r} is not bound: bind it with a node pattern first")


def _check_term(term: Term | Lang, bound: dict[str, str | None], *, returned: bool) -> str:
    """Check a term, and return what it gives (see :meth:`Query.kind`)."""
    if isinstance(term, Count):
        return "count"
    if not isinstance(term, (Key, Prop, Lang)):
        raise ValueError(f"{term!r} is no term")
    _check_bound(term.var, bound)
    if isinstance(term, Key):
        return "key"
    label = bound[term.var]
    properties = owned(label)
    if term.name not in properties:
        where = f"{term.var}:{label}" if label else f"{term.var} (no label)"
        raise ValueError(f"{where} has no property {term.name!r}{_nearest(term.name, properties)}")
    kind = properties[term.name]
    if isinstance(term, Lang):
        if returned:
            raise ValueError(f"{_shown(term)} is not returned: return {term.var}.{term.name}")
        if kind != "text":
            raise ValueError(f"{_shown(term)}: {term.name} is a {kind} property, not a text one")
        return "lang"
    if returned and kind == "list":
        raise ValueError(f"{_shown(term)} is a list property: it takes exists or missing only")
    return kind


def _check_filter(leaf: Compare | In | Exists | Missing, bound: dict[str, str | None]) -> None:
    if not isinstance(leaf, (Compare, In, Exists, Missing)):
        raise ValueError(f"{leaf!r} is no filter")
    if not isinstance(leaf.term, (Prop, Lang)):
        raise ValueError(f"{leaf!r}: a filter tests a property or a language")
    kind = _check_term(leaf.term, bound, returned=False)
    if isinstance(leaf, (Exists, Missing)):
        return
    if kind == "list":
        raise ValueError(f"{_shown(leaf.term)} is a list property: it takes exists or missing only")
    if isinstance(leaf, Compare):
        if leaf.op not in OPERATORS:
            raise ValueError(
                f"Unknown operator {leaf.op!r}; expected one of {', '.join(OPERATORS)}"
            )
        values: Sequence[Any] = (leaf.value,)
    else:
        if not leaf.values:
            raise ValueError(f"{_shown(leaf.term)} in (): give one value or more")
        values = leaf.values
    wanted = _LITERALS["str" if kind == "lang" else kind]
    what = "a language tag" if kind == "lang" else f"{_a(kind)} property"
    for value in values:
        if type(value) is not wanted or (type(value) is float and not math.isfinite(value)):
            raise ValueError(
                f"{_shown(leaf.term)} is {what}: compare it with {_a(wanted.__name__)}, "
                f"not {value!r}"
            )
        if type(value) is int and not _INT_MIN <= value <= _INT_MAX:
            raise ValueError(
                f"{_shown(leaf.term)}: {value} is out of range; an int literal fits in "
                "a signed 64-bit integer, as an int property does"
            )


def _check_tree(where: Filter | None) -> None:
    """Check that every And and Or holds a filter or more, and no And, Or or Not holds None."""
    if isinstance(where, (And, Or)):
        if not where.items:
            raise ValueError(f"{type(where).__name__}: give one filter or more")
        items = where.items
    elif isinstance(where, Not):
        items = [where.item]
    else:
        return
    for item in items:
        if item is None:
            raise ValueError(f"{type(where).__name__}: {item!r} is no filter")
        _check_tree(item)


def owned(label: str | None) -> dict[str, str]:
    """Return the properties a label owns, with their types; with no label, every label's.

    Args:
        label: A type label of the model, or None.

    Returns:
        Property name -> its type (``str``, ``int``, ``float``, ``bool``,
        ``text`` or ``list``), over every flavor that has the label.
    """
    return _ANY if label is None else _OWNED[label]


def _nearest(name: str, valid: Sequence[str] | frozenset[str] | dict[str, str]) -> str:
    """Return ``"; did you mean 'x'?"`` for the valid name nearest ``name``."""
    found = difflib.get_close_matches(name, sorted(valid), n=1, cutoff=0)
    return f"; did you mean {found[0]!r}?" if found else ""


def _a(word: str) -> str:
    """Return a word after its article: ``an int``, ``a str``."""
    return f"{'an' if word[0] in 'aeiou' else 'a'} {word}"


def _shown(term: Term | Lang) -> str:
    """Return a term as a person reads it: ``v.key``, ``v.name``, ``lang(v.label)``."""
    if isinstance(term, Count):
        return "count(*)"
    if isinstance(term, Key):
        return f"{term.var}.key"
    if isinstance(term, Lang):
        return f"lang({term.var}.{term.name})"
    return f"{term.var}.{term.name}"


__all__ = [
    "MAX_HOPS",
    "OPERATORS",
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
    "and_",
    "asc",
    "compare",
    "count",
    "desc",
    "edge",
    "exists",
    "filters",
    "is_in",
    "key",
    "lang",
    "missing",
    "node",
    "not_",
    "or_",
    "owned",
    "prop",
]
