"""Incremental SHACL validation of what the RDF lens writes (experimental).

A full run of ``pyshacl`` over a large graph takes seconds, and a store delta
(:meth:`ddigraph.store.Store.diff_rows`) usually touches a few nodes.
:class:`IncrementalReport` holds the results of one full run over a graph
that :mod:`ddigraph.lens.rdf` wrote, against :func:`ddigraph.rdf.shacl.shapes_graph`.
:meth:`IncrementalReport.apply` then takes a delta and the graph after it,
and revalidates only the nodes the delta touches.

>>> report = IncrementalReport(graph, flavor="lifecycle")  # doctest: +SKIP
>>> report.apply(store.diff_rows("survey", 1, 2), graph_after)  # doctest: +SKIP

**What it revalidates.** The nodes of the delta's node rows (added, changed
or removed), the two ends of each relationship row, which it finds by key
in the graph after the delta, the Dataset node, and the user IDs of these
nodes. It trusts the delta to
name every node whose triples changed, as a store delta written through the
lens does: for a graph changed some other way, make a new report. A node
that several datasets share takes its properties from the dataset written
last, so when a graph holds several datasets, write them in the same order
each time: a new order can change nodes that no delta names.

**Why that equals a full run.** Each shape of :func:`shapes_graph` targets
a node by its class and reads only the node's own triples: its types, key,
reason and properties, the cells of a list value, which are blank nodes
only that node holds, and the type of each of its user IDs. A user ID is a
resource only that node links to, and its IRI starts with the node's key
(:func:`ddigraph.lens.rdf.user_id_iri`), so its results go with the node's.
So the results of a node change only when its own triples do, and the lens
changes them only for a node the delta names:

* a node row writes the node, which may change its types, so it may fall
  under another shape, such as the ``sh:or`` over the flavors that share a
  label;
* a relationship row adds or removes a triple from each end: the plain
  triple from the start, and the published one, which runs from the end
  when the vocabulary inverts it. No shape reads either today, but a future
  vocabulary could map one onto a property, so both ends are revalidated;
* the Dataset node is the one whose shape also checks the provenance a
  write sets on it, so it is revalidated each time, at the cost of one node.

A touched node's old results are all dropped and found again, with those
of every user ID its key starts, so a result with no path, such as a failed
``sh:or``, goes with the rest. The run reads a copy of the touched nodes'
triples, the blank nodes and user IDs they reach and the graph's
``rdfs:subClassOf`` triples (which a class target follows), which
gives each touched node the results a full run gives it. It does not use
``pyshacl``'s ``focus_nodes`` option: in pyshacl 0.40 that option also
filters the nested shapes a value is checked against (``sh:node``,
``sh:or``), which then pass, so a text property with an integer value
would go unreported.

``rdflib`` and ``pyshacl`` come with the ``shacl`` extra and are imported
only when a report is made.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from typing import TYPE_CHECKING, NamedTuple
from urllib.parse import quote

from ddigraph import urn
from ddigraph.ir.model import Node, Relationship
from ddigraph.lens.memory import DATASET_LABEL
from ddigraph.lens.rdf import KEY, USER_ID_PREFIX
from ddigraph.logging import get_logger
from ddigraph.rdf.shacl import shapes_graph
from ddigraph.rdf.vocabulary import RDF, RDFS, SH, project_class_iri

if TYPE_CHECKING:
    from rdflib import Graph, URIRef
    from rdflib.term import Node as Term

    from ddigraph.store import Change

logger = get_logger(__name__)


class ShapeResult(NamedTuple):
    """The identity of one SHACL result.

    A result says which node failed, on which property, which kind of
    constraint, how badly, and which shape holds the constraint. These five
    are the same in every run over one shapes graph, so they identify the
    result. The rest is not: the message is pyshacl's text, which changes
    between releases, and the value is often a blank node, such as a list's
    head, whose id changes each time the lens writes the graph. A property
    shape is a blank node of the shapes graph, so compare results made with
    one shapes graph (:attr:`IncrementalReport.shapes`). Results that agree
    on all five are one: pyshacl reports two failed ``sh:or`` of one shape,
    such as two required properties missing from a node, with the same
    message and value, so nothing in its report tells them apart.

    Each term is its IRI, or ``_:`` and its id for a blank node.

    Attributes:
        focus_node: The node that failed.
        path: The property the constraint is about, or None for a
            constraint on the node itself, such as an ``sh:or``.
        constraint: The constraint component, such as
            ``http://www.w3.org/ns/shacl#MinCountConstraintComponent``.
        severity: ``sh:Violation``, ``sh:Warning`` or ``sh:Info``, as an IRI.
        source_shape: The shape that holds the constraint.
    """

    focus_node: str
    path: str | None
    constraint: str
    severity: str
    source_shape: str


def shape_results(data: Graph, shapes: Graph) -> frozenset[ShapeResult]:
    """Run pyshacl once over a whole graph and return its results.

    A result is one of the report's ``sh:result``. pyshacl also gives the
    results of the nested shape a value failed, under ``sh:detail``; those
    are part of the result that holds them, so they are left out.

    Args:
        data: The data graph.
        shapes: The shapes graph, such as :attr:`IncrementalReport.shapes`.

    Returns:
        Each result's identity; empty when the graph conforms.

    Raises:
        ImportError: If ``pyshacl`` is not installed.
    """
    try:
        import pyshacl  # it imports rdflib
    except ImportError as exc:
        raise ImportError(
            "SHACL validation needs rdflib and pyshacl, which are optional. "
            'Install them with: pip install "ddigraph[shacl]"'
        ) from exc
    from rdflib import Graph, URIRef

    _conforms, report, _text = pyshacl.validate(data, shacl_graph=shapes)
    assert isinstance(report, Graph)

    def one(result: Term, name: str) -> Term | None:
        return report.value(result, URIRef(SH + name))

    found: set[ShapeResult] = set()
    for result in report.objects(None, URIRef(SH + "result")):
        path = one(result, "resultPath")
        found.add(
            ShapeResult(
                focus_node=_name(one(result, "focusNode")),
                path=None if path is None else _name(path),
                constraint=_name(one(result, "sourceConstraintComponent")),
                severity=_name(one(result, "resultSeverity")),
                source_shape=_name(one(result, "sourceShape")),
            )
        )
    return frozenset(found)


class IncrementalReport:
    """The SHACL results of a graph the RDF lens wrote, kept up to date delta by delta.

    Experimental. It starts from one full pyshacl run; see the module
    docstring for what :meth:`apply` revalidates, and why the results equal
    a full run.

    Attributes:
        shapes: The shapes graph every run uses.
        results: The current results; empty when the graph conforms.
    """

    def __init__(self, data: Graph, *, flavor: str | None = None) -> None:
        """Validate a whole graph once.

        Args:
            data: A graph :mod:`ddigraph.lens.rdf` wrote.
            flavor: Scope the shapes to one flavor, as
                :func:`ddigraph.rdf.shacl.shapes_graph` does; None covers the
                three stable flavors.

        Raises:
            ValueError: If ``flavor`` is not a flavor of the shapes.
            ImportError: If ``rdflib`` or ``pyshacl`` is not installed.
        """
        self.shapes = shapes_graph(flavor=flavor)
        self.results = shape_results(data, self.shapes)

    def apply(
        self, rows: Iterable[tuple[Change, Node | Relationship]], data: Graph
    ) -> frozenset[ShapeResult]:
        """Revalidate the nodes a delta touches, and keep the results.

        Args:
            rows: The delta from the graph the results are of to ``data``,
                as :meth:`ddigraph.store.Store.diff_rows` or
                :meth:`ddigraph.store.Store.changes` gives it.
            data: The graph after the delta, as the RDF lens writes it.

        Returns:
            The new results, which :attr:`results` now holds: those of the
            nodes the delta does not touch, and those pyshacl finds for the
            nodes it does.
        """
        focus, keys = _touched(rows, data)
        if not focus:
            return self.results
        part = _part(data, focus)
        names = {_name(node) for node in [*focus, *filter(_is_user_id, part.subjects())]}
        gone = tuple(f"{USER_ID_PREFIX}{quote(key, safe='')}:" for key in keys)  # as user_id_iri
        found = shape_results(part, self.shapes)
        kept = {
            result
            for result in self.results
            if result.focus_node not in names and not result.focus_node.startswith(gone)
        }
        self.results = frozenset(kept | {result for result in found if result.focus_node in names})
        logger.debug(
            "Revalidated the nodes of a delta",
            extra={"nodes": len(focus), "results": len(self.results)},
        )
        return self.results


def _touched(
    rows: Iterable[tuple[Change, Node | Relationship]], data: Graph
) -> tuple[set[URIRef], set[str]]:
    """Return the nodes a delta touches, and the keys the delta names.

    The nodes are the delta's own, its relationships' ends and the Dataset
    node. A node row names its node by its identity, so a removed node is
    found too. A relationship row names its ends by key, which the graph
    after the delta gives the IRI of, unless the end is a node of the delta.
    """
    from rdflib import Literal, URIRef

    nodes: dict[str, URIRef] = {}
    ends: set[str] = set()
    for _change, row in rows:
        if isinstance(row, Node):
            nodes[row.key] = URIRef(urn.text(row.identity))
        else:
            ends.update((row.start, row.end))
    if not nodes and not ends:
        return set(), set()
    focus = set(nodes.values())
    found: list[Term] = []
    for key in ends - nodes.keys():
        found.extend(data.subjects(URIRef(KEY), Literal(key)))
    found.extend(data.subjects(URIRef(RDF + "type"), URIRef(project_class_iri(DATASET_LABEL))))
    focus.update(node for node in found if isinstance(node, URIRef))
    return focus, nodes.keys() | ends


def _is_user_id(term: Term) -> bool:
    """Tell whether a term is a user ID the lens wrote."""
    return str(term).startswith(USER_ID_PREFIX)


def _part(data: Graph, focus: Collection[URIRef]) -> Graph:
    """Copy the triples of some nodes, of what they hold, and every subclass triple."""
    from rdflib import BNode, Graph, URIRef

    part = Graph()
    for triple in data.triples((None, URIRef(RDFS + "subClassOf"), None)):
        part.add(triple)
    todo: list[Term] = list(focus)
    seen: set[Term] = set(todo)
    while todo:
        subject = todo.pop()
        for predicate, value in data.predicate_objects(subject):
            part.add((subject, predicate, value))
            held = isinstance(value, BNode) or _is_user_id(value)
            if held and value not in seen:
                seen.add(value)
                todo.append(value)
    return part


def _name(term: Term | None) -> str:
    """Return a term as a result names it: its IRI, or ``_:`` and its id."""
    from rdflib import BNode

    return f"_:{term}" if isinstance(term, BNode) else str(term)


__all__ = ["IncrementalReport", "ShapeResult", "shape_results"]
