"""SHACL shapes for what the RDF lens writes, generated from the mapping spec.

The spec (:mod:`ddigraph.schema._generated.model`) gives each label of each
flavor the properties a lens owns, with their types and whether they are
required. :func:`shapes_graph` turns that into one ``sh:NodeShape`` per
flavor and label, which describes a node as :mod:`ddigraph.lens.rdf` writes
it:

* exactly one ``ddigraph:key``, a string, and at most one
  ``ddigraph:unresolvedReason``, on a stub;
* each owned property under its predicate, with at most one value: a
  string, integer, double or boolean literal of the property's type, or an
  ``rdf:List`` of literals for a ``list`` property;
* each ``text`` property under its predicate, with plain or
  language-tagged literals: at most one per language (``sh:uniqueLang``)
  and at most one plain one. A DDI-L text keeps each of its languages
  there; the lists that hold its translations in the IR have no predicate,
  so they have no shape;
* a DDI-L node's user IDs under ``ddigraph:userId``, each a
  ``ddigraph:UserID``, which has exactly one ``ddigraph:userIdValue`` and at
  most one ``ddigraph:userIdType``, both strings (the shape
  :data:`USER_ID_SHAPE`);
* each required property present, unless the node is a stub: a stub
  carries only what its reference gave;
* on the Dataset node, its own provenance: one ``ddigraph:source`` and
  ``ddigraph:flavor``, and at most one ``ddigraph:line``.

A shape targets its label's project class (``ddigraph:Variable``). When the
shapes cover two flavors that share a label, as Codebook and DDI-L share
``Category``, the class is targeted by one shape that asks a node to conform
to the shape of either flavor. The Dataset node's shape is always included.
The experimental flavors (``lifecycle4``, ``cdi11``) have shapes too, used
only when named: a file is never assumed to be of an experimental flavor, so
the shapes with no flavor cover the three stable ones.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import TYPE_CHECKING

from ddigraph.ir.detect import EXPERIMENTAL_FLAVORS
from ddigraph.ir.model import USER_ID_TYPES, USER_IDS
from ddigraph.lens.rdf import (
    FLAVOR,
    KEY,
    LINE,
    SOURCE,
    UNRESOLVED_REASON,
    USER_ID,
    USER_ID_CLASS,
    USER_ID_TYPE,
    USER_ID_VALUE,
    predicate,
    translations,
)
from ddigraph.logging import get_logger
from ddigraph.rdf.vocabulary import PREFIXES, RDF, RDFS, SH, XSD, project_class_iri
from ddigraph.schema._generated.model import LABELS, NODE_PROPERTIES, Property

if TYPE_CHECKING:
    from rdflib import Graph, URIRef
    from rdflib.term import Node as Term

logger = get_logger(__name__)

#: Namespace the generated node shapes live in.
SHAPES_NS = "https://pbisson44.github.io/ddigraph/shapes/1.0/"

#: The stable DDI flavors: the shapes of no flavor in particular cover these.
STABLE_FLAVORS: tuple[str, ...] = ("codebook", "lifecycle", "cdi")

#: The DDI flavors shapes can be scoped to, the experimental ones last.
FLAVORS: tuple[str, ...] = (*STABLE_FLAVORS, *EXPERIMENTAL_FLAVORS)

#: The flavor of the Dataset node, whose shape every scope includes.
_SYSTEM = "system"

#: The shape every ``list`` property's value must have: an ``rdf:List`` of literals.
LIST_SHAPE = SHAPES_NS + "List"

#: The shape of a user ID: one value and at most one type, both strings.
USER_ID_SHAPE = SHAPES_NS + "UserIDShape"

#: Spec type -> the literal datatype of its values.
_DATATYPES = {
    "str": XSD + "string",
    "int": XSD + "integer",
    "float": XSD + "double",
    "bool": XSD + "boolean",
}


def shape_iri(flavor: str, label: str) -> str:
    """Return the IRI of the shape of one flavor's label.

    Args:
        flavor: The flavor, or ``system`` for the Dataset node.
        label: The label.

    Returns:
        ``{SHAPES_NS}{flavor}/{label}Shape``.
    """
    return f"{SHAPES_NS}{flavor}/{label}Shape"


def shapes_graph(*, flavor: str | None = None) -> Graph:
    """Build the SHACL shapes of what the RDF lens writes.

    Args:
        flavor: Restrict the shapes to one DDI flavor -- ``"codebook"``,
            ``"lifecycle"`` or ``"cdi"``, or the experimental
            ``"lifecycle4"`` or ``"cdi11"`` -- and the Dataset node. None
            covers the three stable flavors (:data:`STABLE_FLAVORS`).

    Returns:
        An ``rdflib.Graph`` of ``sh:NodeShape`` definitions.

    Raises:
        ValueError: If ``flavor`` is not one of :data:`FLAVORS` or ``None``.
        ImportError: If ``rdflib`` is not installed.
    """
    if flavor is not None and flavor not in FLAVORS:
        raise ValueError(f"Unknown flavor {flavor!r}. Expected one of: {', '.join(FLAVORS)}")
    try:
        from rdflib import Graph as RDFGraph, Literal, URIRef
    except ImportError as exc:  # pragma: no cover - exercised by the CLI path
        raise ImportError(
            "SHACL shape generation needs rdflib, which is an optional extra. "
            'Install it with: pip install "ddigraph[shacl]"'
        ) from exc

    graph = RDFGraph()
    for prefix, namespace in PREFIXES.items():
        graph.bind(prefix, namespace)
    graph.bind("sh", SH)
    graph.bind("shapes", SHAPES_NS)

    flavors = [_SYSTEM, *(STABLE_FLAVORS if flavor is None else (flavor,))]
    holders: dict[str, list[str]] = defaultdict(list)
    for scope in flavors:
        for label in LABELS[scope]:
            holders[label].append(scope)
    for label, scopes in holders.items():
        target = URIRef(project_class_iri(label))
        for scope in scopes:
            shape = URIRef(shape_iri(scope, label))
            _node_shape(graph, shape, label, NODE_PROPERTIES[(scope, label)])
            if scope == _SYSTEM:
                _provenance(graph, shape)
            graph.add((shape, URIRef(RDFS + "label"), Literal(f"{scope} {label} shape")))
            if len(scopes) == 1:
                graph.add((shape, URIRef(SH + "targetClass"), target))
        if len(scopes) > 1:
            either = URIRef(f"{SHAPES_NS}{label}Shape")
            graph.add((either, URIRef(RDF + "type"), URIRef(SH + "NodeShape")))
            graph.add((either, URIRef(RDFS + "label"), Literal(f"{label} shape")))
            graph.add((either, URIRef(SH + "targetClass"), target))
            shapes = [URIRef(shape_iri(scope, label)) for scope in scopes]
            graph.add((either, URIRef(SH + "or"), _list(graph, shapes)))
    _list_shape(graph)
    if any(prop.name == USER_IDS for scope in flavors for owned in _owned(scope) for prop in owned):
        _user_id_shape(graph)

    logger.info("Generated SHACL shapes", extra={"shapes": len(holders), "triples": len(graph)})
    return graph


def _node_shape(graph: Graph, shape: URIRef, label: str, owned: tuple[Property, ...]) -> None:
    """Add the shape of one flavor's label: its key, its reason and each owned property."""
    from rdflib import URIRef

    graph.add((shape, URIRef(RDF + "type"), URIRef(SH + "NodeShape")))
    _property(graph, shape, KEY, min_count=1, datatype=XSD + "string")
    _property(graph, shape, UNRESOLVED_REASON, datatype=XSD + "string")
    companions = translations({prop.name: prop for prop in owned})
    for prop in owned:
        if prop.name in companions or prop.name == USER_ID_TYPES:
            continue
        if prop.name == USER_IDS:  # ddigraph:UserID resources, any number of them
            constraint = _shape(graph, path=USER_ID)
            graph.add((constraint, URIRef(SH + "class"), URIRef(USER_ID_CLASS)))
            graph.add((constraint, URIRef(SH + "nodeKind"), URIRef(SH + "IRI")))
            graph.add((shape, URIRef(SH + "property"), constraint))
            continue
        path = predicate(prop.name, label)
        if prop.type == "text":
            constraint = _texts(graph, shape, path)
        else:
            constraint = _property(graph, shape, path)
        if prop.type == "list":
            graph.add((constraint, URIRef(SH + "node"), URIRef(LIST_SHAPE)))
        elif prop.type != "text":
            graph.add((constraint, URIRef(SH + "datatype"), URIRef(_DATATYPES[prop.type])))
        if prop.required:
            stub = _shape(graph, path=UNRESOLVED_REASON, min_count=1)
            present = _shape(graph, path=path, min_count=1)
            graph.add((shape, URIRef(SH + "or"), _list(graph, [stub, present])))


def _owned(scope: str) -> list[tuple[Property, ...]]:
    """Return what each label of a scope owns."""
    return [NODE_PROPERTIES[(scope, label)] for label in LABELS[scope]]


def _user_id_shape(graph: Graph) -> None:
    """Add the shape of a user ID: exactly one value and at most one type, both strings."""
    from rdflib import Literal, URIRef

    shape = URIRef(USER_ID_SHAPE)
    graph.add((shape, URIRef(RDF + "type"), URIRef(SH + "NodeShape")))
    graph.add((shape, URIRef(RDFS + "label"), Literal("user ID shape")))
    graph.add((shape, URIRef(SH + "targetClass"), URIRef(USER_ID_CLASS)))
    _property(graph, shape, USER_ID_VALUE, min_count=1, datatype=XSD + "string")
    _property(graph, shape, USER_ID_TYPE, datatype=XSD + "string")


def _provenance(graph: Graph, shape: Term) -> None:
    """Add the Dataset node's own provenance: one source and flavor, at most one line."""
    _property(graph, shape, SOURCE, min_count=1, datatype=XSD + "string")
    _property(graph, shape, FLAVOR, min_count=1, datatype=XSD + "string")
    _property(graph, shape, LINE, datatype=XSD + "integer")


def _property(
    graph: Graph, shape: Term, path: str, *, min_count: int = 0, datatype: str | None = None
) -> Term:
    """Attach a property shape with at most one value to a shape, and return it."""
    from rdflib import Literal, URIRef

    constraint = _shape(graph, path=path, min_count=min_count, datatype=datatype)
    graph.add((constraint, URIRef(SH + "maxCount"), Literal(1)))
    graph.add((shape, URIRef(SH + "property"), constraint))
    return constraint


def _texts(graph: Graph, shape: Term, path: str) -> Term:
    """Attach a text property's shape to a shape, and return it.

    Its values are plain or language-tagged literals: at most one in each
    language, and at most one plain one.
    """
    from rdflib import Literal, URIRef

    constraint = _shape(graph, path=path)
    plain = _shape(graph, datatype=XSD + "string")
    tagged = _shape(graph, datatype=RDF + "langString")
    graph.add((constraint, URIRef(SH + "or"), _list(graph, [plain, tagged])))
    graph.add((constraint, URIRef(SH + "uniqueLang"), Literal(True)))
    graph.add(
        (constraint, URIRef(SH + "qualifiedValueShape"), _shape(graph, datatype=XSD + "string"))
    )
    graph.add((constraint, URIRef(SH + "qualifiedMaxCount"), Literal(1)))
    graph.add((shape, URIRef(SH + "property"), constraint))
    return constraint


def _shape(
    graph: Graph, *, path: str | None = None, min_count: int = 0, datatype: str | None = None
) -> Term:
    """Return a new blank shape with a path, a minimum count and a datatype, each if given."""
    from rdflib import BNode, Literal, URIRef

    shape = BNode()
    if path is not None:
        graph.add((shape, URIRef(SH + "path"), URIRef(path)))
    if min_count:
        graph.add((shape, URIRef(SH + "minCount"), Literal(min_count)))
    if datatype is not None:
        graph.add((shape, URIRef(SH + "datatype"), URIRef(datatype)))
    return shape


def _list_shape(graph: Graph) -> None:
    """Add :data:`LIST_SHAPE`: every cell has one literal ``rdf:first`` and one ``rdf:rest``.

    As ``dash:ListShape`` does, it walks the list with ``rdf:rest*`` rather
    than calling itself, since SHACL leaves recursive shapes undefined.
    """
    from rdflib import BNode, Literal, URIRef

    nil = URIRef(RDF + "nil")
    end = _shape(graph)
    graph.add((end, URIRef(SH + "hasValue"), nil))
    for path in ("first", "rest"):
        graph.add((end, URIRef(SH + "property"), _none(graph, RDF + path)))
    cell = _shape(graph)
    not_end = _shape(graph)
    graph.add((not_end, URIRef(SH + "hasValue"), nil))
    graph.add((cell, URIRef(SH + "not"), not_end))
    first = _property(graph, cell, RDF + "first", min_count=1)
    graph.add((first, URIRef(SH + "nodeKind"), URIRef(SH + "Literal")))
    _property(graph, cell, RDF + "rest", min_count=1)
    walk = BNode()
    graph.add((walk, URIRef(SH + "zeroOrMorePath"), URIRef(RDF + "rest")))
    each = _shape(graph)
    graph.add((each, URIRef(SH + "path"), walk))
    graph.add((each, URIRef(SH + "or"), _list(graph, [end, cell])))
    shape = URIRef(LIST_SHAPE)
    graph.add((shape, URIRef(RDF + "type"), URIRef(SH + "NodeShape")))
    graph.add((shape, URIRef(RDFS + "label"), Literal("rdf:List of literals")))
    graph.add((shape, URIRef(SH + "property"), each))


def _none(graph: Graph, path: str) -> Term:
    """Return a property shape that allows no value."""
    from rdflib import Literal, URIRef

    shape = _shape(graph, path=path)
    graph.add((shape, URIRef(SH + "maxCount"), Literal(0)))
    return shape


def _list(graph: Graph, items: Sequence[Term]) -> Term:
    """Add an ``rdf:List`` of the items and return its head."""
    from rdflib import BNode, URIRef

    head: Term = URIRef(RDF + "nil")
    for item in reversed(items):
        cell = BNode()
        graph.add((cell, URIRef(RDF + "first"), item))
        graph.add((cell, URIRef(RDF + "rest"), head))
        head = cell
    return head


__all__ = ["FLAVORS", "LIST_SHAPE", "SHAPES_NS", "USER_ID_SHAPE", "shape_iri", "shapes_graph"]
