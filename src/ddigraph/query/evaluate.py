"""The reference evaluator: a query run in Python over a lens's read API.

:func:`evaluate` reads the graph back from a
:class:`~ddigraph.lens.memory.MemoryLens` and runs the query over it with the
semantics :mod:`ddigraph.query` states. It is the oracle every engine is
compared with, so it is written for clarity first.
"""

from __future__ import annotations

import functools
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

import msgspec

from ddigraph.ir.model import Node, Text, Value
from ddigraph.lens.memory import DATASET_LABEL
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
    Row,
    RowValue,
    Term,
)

if TYPE_CHECKING:
    from ddigraph.lens.memory import MemoryLens

#: A binding of variables to node keys.
type _Binding = dict[str, str]


class Graph:
    """The graph a lens holds, indexed for matching.

    Attributes:
        labels: Node key -> its type labels, one per flavor that holds it,
            as the lens stores them. A purge keeps every type label of a node
            another dataset holds, in every lens, so a query still matches
            the label of the purged flavor.
        properties: Node key -> its properties, as the lens stores them.
            Those a dataset does not read stay stored, as in every lens: those
            of a purged flavor, or of a label the node lost.
        datasets: Node key -> the datasets it is a member of; a Dataset
            node's own dataset counts.
        edges: ``(start, type, end)`` -> how many relationships join them.
        out: ``(start, type)`` -> each end, with how many relationships.
        into: ``(end, type)`` -> each start, with how many relationships.
        dataset_ids: The ID of each Dataset node.
    """

    def __init__(self, lens: MemoryLens) -> None:
        """Read every dataset of a lens, then everything.

        Args:
            lens: The lens; its ``read``, and the type labels and the
                properties it stores.
        """
        self.labels: dict[str, set[str]] = defaultdict(set)
        self.properties: dict[str, dict[str, Value]] = defaultdict(dict)
        self.datasets: dict[str, set[str]] = defaultdict(set)
        self.edges: Counter[tuple[str, str, str]] = Counter()
        self.out: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
        self.into: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
        self._reached: dict[tuple[str, str, tuple[int, int]], frozenset[str]] = {}
        self.dataset_ids: list[str] = []
        for chunk in lens.read():
            for found in chunk.nodes:
                self.labels[found.key].add(found.label)
                if found.label == DATASET_LABEL:
                    self.dataset_ids.append(str(found.properties["dataset_id"]))
            for rel in chunk.relationships:
                self.edges[rel.start, rel.type, rel.end] += 1
                self.out[rel.start, rel.type][rel.end] += 1
                self.into[rel.end, rel.type][rel.start] += 1
        for dataset_id in self.dataset_ids:
            for chunk in lens.read(dataset_id=dataset_id):
                for found in chunk.nodes:
                    self.labels[found.key].add(found.label)
                    self.datasets[found.key].add(dataset_id)
        for key, labels in self.labels.items():
            labels.update(lens.labels.get(key, ()))
            self.properties[key] = msgspec.msgpack.decode(lens.nodes[key], type=Node).properties

    def candidates(self, label: str | None, dataset_id: str | None) -> list[str]:
        """Return the keys of the nodes a node pattern matches, sorted."""
        return sorted(
            key
            for key, labels in self.labels.items()
            if (label is None or label in labels)
            and (dataset_id is None or dataset_id in self.datasets[key])
        )

    def reaches(self, start: str, type_: str, hops: tuple[int, int], end: str) -> bool:
        """Return whether a walk of ``hops`` relationships of a type joins two nodes.

        A walk may take one relationship more than once, so the nodes ``n``
        steps away are the ends of the relationships that leave the nodes
        ``n - 1`` steps away.
        """
        reached = self._reached.get((start, type_, hops))
        if reached is None:
            low, high = hops
            frontier, found = {start}, set[str]()
            for step in range(1, high + 1):
                frontier = {to for at in frontier for to in self.out.get((at, type_), ())}
                if step >= low:
                    found |= frontier
            reached = self._reached[start, type_, hops] = frozenset(found)
        return end in reached


def evaluate(query: Query, lens: MemoryLens) -> list[Row]:
    """Run a query over a lens in Python, with the semantics of :mod:`ddigraph.query`.

    Args:
        query: The query.
        lens: The lens to read, through its ``read`` alone.

    Returns:
        The rows, in the query's order when it has one.
    """
    graph = Graph(lens)
    labels = query.labels()
    candidates = {var: graph.candidates(label, query.dataset_id) for var, label in labels.items()}
    bindings = _join(query, graph, candidates)

    def value(term: Prop | Lang, binding: _Binding) -> Value | None:
        return graph.properties[binding[term.var]].get(term.name)

    rows: list[Row] = []
    total = 0
    for binding, times in bindings:
        if query.where is not None and _test(query.where, binding, value) is not True:
            continue
        total += times
        row = tuple(_returned(term, binding, value) for term in query.returns)
        rows.extend([row] * times)
    if isinstance(query.returns[0], Count):
        rows = [(total,)]
    if query.distinct:
        rows = list(dict.fromkeys(rows))
    if query.order_by:
        positions = [
            (query.returns.index(order.term), order.descending) for order in query.order_by
        ]
        rows.sort(key=functools.cmp_to_key(functools.partial(_compare_rows, positions)))
    if query.limit is not None:
        rows = rows[: query.limit]
    return rows


def _join(
    query: Query, graph: Graph, candidates: dict[str, list[str]]
) -> list[tuple[_Binding, int]]:
    """Return every binding of the variables the patterns allow, with how often it occurs.

    The plain edges join first, each from a variable already bound when
    there is one; then any variable no edge bound takes each of its
    candidates; then the reach edges filter. The rows are a multiset: an
    edge occurs once per relationship it matches.
    """
    plain = [item for item in query.match if isinstance(item, EdgePattern) and not item.hops]
    reach = [item for item in query.match if isinstance(item, EdgePattern) and item.hops]
    allowed = {var: set(keys) for var, keys in candidates.items()}
    rows: list[tuple[_Binding, int]] = [({}, 1)]
    bound: set[str] = set()
    while plain:
        at = next((n for n, item in enumerate(plain) if {item.start, item.end} & bound), 0)
        item = plain.pop(at)
        rows = [joined for row in rows for joined in _extend(row, item, graph, allowed)]
        bound |= {item.start, item.end}
    for var in candidates:
        if var not in bound:
            rows = [
                ({**binding, var: key}, times) for binding, times in rows for key in candidates[var]
            ]
    for item in reach:
        assert item.hops is not None
        rows = [
            (binding, times)
            for binding, times in rows
            if graph.reaches(binding[item.start], item.type, item.hops, binding[item.end])
        ]
    return rows


def _extend(
    row: tuple[_Binding, int], item: EdgePattern, graph: Graph, allowed: dict[str, set[str]]
) -> Iterable[tuple[_Binding, int]]:
    """Yield a row joined with each relationship an edge pattern matches."""
    binding, times = row
    start, end = binding.get(item.start), binding.get(item.end)
    if start is not None and end is not None:
        pairs: Iterable[tuple[str, str, int]] = [(start, end, graph.edges[start, item.type, end])]
    elif start is not None:
        pairs = [(start, other, n) for other, n in graph.out[start, item.type].items()]
    elif end is not None:
        pairs = [(other, end, n) for other, n in graph.into[end, item.type].items()]
    else:
        pairs = [(a, b, n) for (a, type_, b), n in graph.edges.items() if type_ == item.type]
    for first, last, n in pairs:
        if n and first in allowed[item.start] and last in allowed[item.end]:
            if item.start == item.end and first != last:
                continue
            yield {**binding, item.start: first, item.end: last}, times * n


def _test(
    where: Filter, binding: _Binding, value: Callable[[Prop | Lang, _Binding], Value | None]
) -> bool | None:
    """Return whether a filter holds for a binding: True, False, or None for unknown."""
    if isinstance(where, And):
        results = [_test(item, binding, value) for item in where.items]
        return False if False in results else (None if None in results else True)
    if isinstance(where, Or):
        results = [_test(item, binding, value) for item in where.items]
        return True if True in results else (None if None in results else False)
    if isinstance(where, Not):
        result = _test(where.item, binding, value)
        return None if result is None else not result
    found = _scalar(where.term, value(where.term, binding))
    if isinstance(where, Exists):
        return found is not None
    if isinstance(where, Missing):
        return found is None
    if found is None:
        return None
    if isinstance(where, In):
        return found in [_literal(where.term, item) for item in where.values]
    assert isinstance(where, Compare)
    literal = _literal(where.term, where.value)
    return bool(
        {
            "==": found == literal,
            "!=": found != literal,
            "<": found < literal,  # type: ignore[operator]
            "<=": found <= literal,  # type: ignore[operator]
            ">": found > literal,  # type: ignore[operator]
            ">=": found >= literal,  # type: ignore[operator]
        }[where.op]
    )


def _scalar(term: Prop | Lang, found: Value | None) -> object:
    """Return what a filter compares: a text's string, a language in lower case, or None."""
    if isinstance(term, Lang):
        language = found.lang if isinstance(found, Text) else None
        return None if language is None else language.lower()
    return found.value if isinstance(found, Text) else found


def _literal(term: Prop | Lang, literal: object) -> object:
    """Return a literal as a filter compares it: a language in lower case."""
    return literal.lower() if isinstance(term, Lang) and isinstance(literal, str) else literal


def _returned(
    term: Term, binding: _Binding, value: Callable[[Prop | Lang, _Binding], Value | None]
) -> RowValue:
    if isinstance(term, Key):
        return binding[term.var]
    if isinstance(term, Count):
        return None  # the count is the whole row; evaluate sets it
    found = value(term, binding)
    assert not isinstance(found, list)  # a list property is never returned
    return found


def order_key(found: RowValue) -> tuple[object, ...]:
    """Return what an ORDER BY compares in a value: a text by its string, then its language.

    A text's language compares in lower case, a text with none first, then
    as written, so that ``EN`` and ``en`` do not tie.
    """
    if isinstance(found, Text):
        return (found.value, (found.lang or "").lower(), found.lang or "")
    return (found,)


def _compare_rows(positions: list[tuple[int, bool]], first: Row, second: Row) -> int:
    """Compare two rows by the ORDER BY's columns: missing values last, either way."""
    for at, descending in positions:
        one, two = first[at], second[at]
        if (one is None) != (two is None):
            return 1 if one is None else -1
        if one is None:
            continue
        left, right = order_key(one), order_key(two)
        if left != right:
            smaller = left < right
            return (1 if smaller else -1) if descending else (-1 if smaller else 1)
    return 0


__all__ = ["Graph", "evaluate", "order_key"]
