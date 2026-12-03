"""A seeded generator of valid queries over a written graph.

:func:`generate` reads a :class:`~ddigraph.lens.memory.MemoryLens` and draws
queries that fit what it holds: labels and relationship types that occur in
it, one to three edge patterns, reach edges now and then, filters on
properties the labels own with literals drawn from the graph, and every
return form. ``python -m ddigraph.conform query`` runs them on every engine.
"""

from __future__ import annotations

import random
from collections import defaultdict
from typing import TYPE_CHECKING

from ddigraph.ir.model import Text
from ddigraph.query.evaluate import Graph
from ddigraph.query.model import (
    OPERATORS,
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
    Scalar,
    Term,
    owned,
)

if TYPE_CHECKING:
    from ddigraph.lens.memory import MemoryLens

#: Variable names, in the order a query binds them.
_VARIABLES = "abcdefg"

#: Languages a filter may name besides the graph's: another case, and one no text has.
_LANGUAGES = ("EN", "de-ch", "zz")

#: Integers a filter may name besides the graph's.
_INTEGERS = (0, -1, 2**40)

#: A dataset ID no graph holds.
NO_DATASET = "no-such-dataset"


def generate(lens: MemoryLens, count: int, *, seed: int = 0) -> list[Query]:
    """Draw valid queries over the graph a lens holds, the same ones for one graph and seed.

    Args:
        lens: The graph; only its ``read`` is used.
        count: How many queries to draw.
        seed: The seed of the draw.

    Returns:
        The queries.

    Raises:
        ValueError: If the lens holds no node.
    """
    graph = Graph(lens)
    if not graph.labels:
        raise ValueError("The lens holds no node to draw queries over")
    drawer = _Drawer(graph, random.Random(seed))
    return [drawer.query() for _ in range(count)]


class _Drawer:
    """What a graph holds, and the draws over it."""

    def __init__(self, graph: Graph, rng: random.Random) -> None:
        self.rng = rng
        triples = {
            (first, type_, last)
            for start, type_, end in graph.edges
            for first in graph.labels[start]
            for last in graph.labels[end]
        }
        self.triples = sorted(triples)
        self.labels = sorted({label for labels in graph.labels.values() for label in labels})
        held: dict[str, set[str]] = defaultdict(set)
        values: dict[str, set[Scalar]] = defaultdict(set)
        languages: set[str] = set()
        for key, labels in graph.labels.items():
            for name, value in graph.properties[key].items():
                for label in labels:
                    held[label].add(name)
                if isinstance(value, Text):
                    values[name].add(value.value)
                    languages.update([value.lang] if value.lang else [])
                elif not isinstance(value, list):
                    values[name].add(value)
        # A label's properties that its nodes hold, or, when they hold none, those it owns.
        self.names = {
            label: sorted(held[label] & owned(label).keys()) or sorted(owned(label))
            for label in self.labels
        }
        self.values = {name: sorted(seen, key=repr) for name, seen in values.items()}
        self.strings = sorted({v for seen in values.values() for v in seen if isinstance(v, str)})
        self.languages = [*sorted(languages), *_LANGUAGES]
        self.datasets = sorted(graph.dataset_ids)
        starts = {(start, type_) for start, type_, _ in graph.edges}
        self.chains = {type_ for _, type_, end in graph.edges if (end, type_) in starts}

    def query(self) -> Query:
        """Draw one query."""
        rng = self.rng
        state = _State(self)
        state.match()
        reach = any(isinstance(item, EdgePattern) and item.hops for item in state.patterns)
        returns = self._returns(state.labels, reach)
        order_by: list[Order] = []
        limit = None
        draw = rng.random()
        if draw < 0.45:
            order_by = [
                Order(term, rng.random() < 0.5) for term in rng.sample(returns, len(returns))
            ]
            limit = rng.randint(0, 5) if rng.random() < 0.5 else None
        elif draw < 0.6:
            part = rng.sample(returns, rng.randint(1, len(returns)))
            order_by = [Order(term, rng.random() < 0.5) for term in part]
        dataset_id = None
        draw = rng.random()
        if draw < 0.25 and self.datasets:
            dataset_id = rng.choice(self.datasets)
        elif draw < 0.35:
            dataset_id = NO_DATASET
        return Query(
            match=state.patterns,
            returns=returns,
            where=self._filter(state.labels, 0) if rng.random() < 0.7 else None,
            distinct=reach or rng.random() < 0.5,
            order_by=order_by,
            limit=limit,
            dataset_id=dataset_id,
        )

    def _returns(self, labels: dict[str, str], reach: bool) -> list[Term]:
        """Draw the returned terms: count(*) alone, or one to three keys and properties."""
        rng = self.rng
        if not reach and rng.random() < 0.15:
            return [Count()]
        pool: list[Term] = [Key(var) for var in labels]
        pool += [
            Prop(var, name)
            for var, label in labels.items()
            for name in self.names[label]
            if owned(label)[name] != "list"
        ]
        return rng.sample(pool, min(len(pool), rng.randint(1, 3)))

    def _filter(self, labels: dict[str, str], depth: int) -> Filter:
        """Draw a filter: a tree of and, or and not, two levels deep at most."""
        rng = self.rng
        draw = rng.random()
        if depth < 2 and draw < 0.3:
            items = tuple(self._filter(labels, depth + 1) for _ in range(rng.randint(1, 3)))
            return And(items) if draw < 0.15 else Or(items)
        if depth < 2 and draw < 0.4:
            return Not(self._filter(labels, depth + 1))
        var = rng.choice(sorted(labels))
        name = rng.choice(self.names[labels[var]])
        kind = owned(labels[var])[name]
        term: Prop | Lang = (
            Lang(var, name) if kind == "text" and rng.random() < 0.3 else Prop(var, name)
        )
        draw = rng.random()
        if kind == "list" or draw < 0.2:
            return Exists(term) if rng.random() < 0.5 else Missing(term)
        literals = self._literals("lang" if isinstance(term, Lang) else kind, name)
        if draw < 0.35:
            return In(term, tuple(rng.sample(literals, min(len(literals), rng.randint(1, 3)))))
        return Compare(term, rng.choice(OPERATORS), rng.choice(literals))

    def _literals(self, kind: str, name: str) -> list[Scalar]:
        """Return literals to compare with: the graph's values of the property, and a few more."""
        if kind == "lang":
            return list(self.languages)
        seen = self.values.get(name, [])
        if kind == "int":
            near = [value + 1 for value in seen if isinstance(value, int)]
            return [*seen, *near, *_INTEGERS]
        others = self.rng.sample(self.strings, min(len(self.strings), 2))
        return [*seen, *others, ""]


class _State:
    """The patterns of the query being drawn, and the label each variable has in the graph."""

    def __init__(self, drawer: _Drawer) -> None:
        self.drawer = drawer
        self.rng = drawer.rng
        self.patterns: list[Pattern] = []
        self.labels: dict[str, str] = {}

    def match(self) -> None:
        """Draw one to three edge patterns joined by their variables, or a node alone."""
        rng, triples = self.rng, self.drawer.triples
        if not triples:
            self.bind(rng.choice(self.drawer.labels))
            return
        for at in range(rng.randint(1, 3)):
            reach = rng.random() < 0.25
            # A reach over a type that chains, where a node has edges of it in and out,
            # can take more than one step.
            fits = [t for t in triples if not reach or t[1] in self.drawer.chains] or triples
            if at == 0:
                first, type_, last = rng.choice(fits)
                start = self.bind(first)
                end = start if first == last and rng.random() < 0.1 else self.bind(last)
            else:
                var = rng.choice(sorted(self.labels))
                label = self.labels[var]
                near = [t for t in triples if label in (t[0], t[2])]
                first, type_, last = rng.choice([t for t in near if t in fits] or near)
                if label == first and (label != last or rng.random() < 0.5):
                    start, end = var, self.other(last)
                else:
                    start, end = self.other(first), var
            hops = None
            if reach:
                low = rng.randint(1, 3) if type_ in self.drawer.chains else 1
                hops = (low, low + rng.randint(0, 2))
            self.patterns.append(EdgePattern(start, type_, end, hops))

    def bind(self, label: str) -> str:
        """Bind a new variable to a label; its pattern names the label four times in five."""
        var = _VARIABLES[len(self.labels)]
        self.labels[var] = label
        self.patterns.append(NodePattern(var, None if self.rng.random() < 0.2 else label))
        return var

    def other(self, label: str) -> str:
        """Return a bound variable of a label, one time in four, or else a new one."""
        same = [var for var, found in sorted(self.labels.items()) if found == label]
        if same and self.rng.random() < 0.25:
            return self.rng.choice(same)
        return self.bind(label)


__all__ = ["NO_DATASET", "generate"]
