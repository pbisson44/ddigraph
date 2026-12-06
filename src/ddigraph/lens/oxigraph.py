"""The Oxigraph lens: the RDF lens's graph in an Oxigraph store.

>>> from ddigraph import ir
>>> from ddigraph.lens.oxigraph import OxigraphLens
>>> lens = OxigraphLens("store")  # doctest: +SKIP
>>> lens.write(ir.parse("survey.xml"), dataset_id="survey")  # doctest: +SKIP
>>> lens.store.query("SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }")  # doctest: +SKIP

The store's default graph holds what :mod:`ddigraph.lens.rdf` writes: this
lens has no mapping of its own. Each call reads the default graph into an
``rdflib`` graph and hands it to an :class:`~ddigraph.lens.rdf.RDFLens`. A
read reads it there. A write or a purge changes it there, then removes from
the store the triples that went and adds those that came, in that order. So
the lens follows the rules in :mod:`ddigraph.lens.memory`, keeps any triple
it does not own, and never reads or changes a named graph. A refused stream
changes nothing, since the store changes only once the whole stream is
written; a dry run writes it to the ``rdflib`` graph too, so it makes every
check a write makes.

A term keeps its form: an IRI, a blank node (by its label, so a write
touches only what it changes) and a literal, with these differences:

* Oxigraph keeps a language tag in lower case, as RDF allows. A read gives
  it back in the case BCP 47 recommends (:func:`bcp47_case`): ``en-US``,
  ``zh-Hant``. So a tag in that case reads back as it was written, and one
  in another case, such as ``EN``, reads back as ``en``.
* Oxigraph refuses a language tag that is not well-formed BCP 47, such as
  ``a`` or ``en-a``, which ``xs:language`` allows: the write raises
  :class:`ValueError`.
* Oxigraph keeps a number in its canonical form (``01`` as ``1``), which
  reads back as the same value.

``rdflib`` has no RDF 1.2 triple term and no base direction, so a default
graph that holds one is refused (:class:`ValueError`). ``pyoxigraph`` comes
with the ``oxigraph`` extra, and is imported only when a lens is made or
used.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING

from ddigraph.ir.model import GraphChunk
from ddigraph.lens import WriteResult
from ddigraph.lens.rdf import RDFLens
from ddigraph.rdf.vocabulary import XSD

if TYPE_CHECKING:
    from pyoxigraph import BlankNode, Literal, NamedNode, Quad, Store, Triple
    from rdflib.term import Node as Term

    #: A triple of an ``rdflib`` graph.
    type _Triple = tuple[Term, Term, Term]


class OxigraphLens:
    """A lens over a ``pyoxigraph`` store.

    Attributes:
        store: The store; the lens uses its default graph.
    """

    def __init__(self, store: Store | str | os.PathLike[str] | None = None) -> None:
        """Open a store.

        Args:
            store: A store, or the folder of one, which is made when it does
                not exist; a folder that holds no store gets a new one, next
                to the files it holds. A new store in memory when None.

        Raises:
            ImportError: If ``pyoxigraph`` is not installed.
            OSError: If another lens, ``Store`` or process has the folder open.
        """
        from pyoxigraph import Store

        self.store = store if isinstance(store, Store) else Store(store)

    def ddl(self) -> list[str]:
        """Return the statements that prepare the store.

        Returns:
            An empty list: a store needs no preparing.
        """
        return []

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Write a stream, adding each node to the dataset.

        Args:
            chunks: The stream, as a frontend yields it.
            dataset_id: The dataset every node joins.
            dry_run: Count what would be written, and write nothing.

        Returns:
            What was written: every node and relationship of the stream.

        Raises:
            ValueError: If the stream breaks a rule in
                :mod:`ddigraph.lens.memory`, or holds a language tag
                Oxigraph refuses; the store is then unchanged.
        """
        lens = self._lens()
        before = set(lens.graph)
        result = lens.write(chunks, dataset_id=dataset_id)
        self._update(before, set(lens.graph), dry_run=dry_run)
        result.dry_run = dry_run
        return result

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds.

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted.
        """
        lens = self._lens()
        before = set(lens.graph)
        deleted = lens.purge(dataset_id)
        self._update(before, set(lens.graph))
        return deleted

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read one dataset, or everything, as an IR stream.

        Args:
            dataset_id: The dataset to read; None reads everything.

        Yields:
            The chunks.

        Raises:
            ValueError: If the default graph holds what the RDF lens's reader
                refuses, or a term ``rdflib`` cannot hold.
        """
        yield from self._lens().read(dataset_id=dataset_id)

    def _lens(self) -> RDFLens:
        """Return an RDF lens over a copy of the store's default graph."""
        from pyoxigraph import DefaultGraph
        from rdflib import Graph

        graph = Graph()
        for quad in self.store.quads_for_pattern(None, None, None, DefaultGraph()):
            graph.add((_rdflib(quad.subject), _rdflib(quad.predicate), _rdflib(quad.object)))
        return RDFLens(graph)

    def _update(self, before: set[_Triple], after: set[_Triple], *, dry_run: bool = False) -> None:
        """Make the default graph go from ``before`` to ``after``; with ``dry_run``, only check."""
        removed = [_quad(triple) for triple in before - after]
        added = [_quad(triple) for triple in after - before]
        if dry_run:
            return
        for quad in removed:
            self.store.remove(quad)
        self.store.extend(added)


def bcp47_case(tag: str) -> str:
    """Return a language tag in the case BCP 47 recommends (RFC 5646, 2.1.1).

    A region (two letters) is upper case, a script (four letters) title
    case, and every other subtag lower case, as is everything from the
    first singleton on, such as the ``x`` of private use.

    Args:
        tag: A language tag, in any case.

    Returns:
        The tag, such as ``en-US``, ``zh-Hant-TW`` or ``en-US-x-twain``.
    """
    subtags = tag.lower().split("-")
    for at in range(1, len(subtags)):
        if len(subtags[at - 1]) == 1:
            break
        if len(subtags[at]) == 2:
            subtags[at] = subtags[at].upper()
        elif len(subtags[at]) == 4 and subtags[at].isalpha():
            subtags[at] = subtags[at].title()
    return "-".join(subtags)


def _rdflib(term: NamedNode | BlankNode | Literal | Triple) -> Term:
    """Return the ``rdflib`` term of an Oxigraph term."""
    from pyoxigraph import BlankNode, Literal, NamedNode
    from rdflib import BNode, Literal as RDFLiteral, URIRef

    if isinstance(term, NamedNode):
        return URIRef(term.value)
    if isinstance(term, BlankNode):
        return BNode(term.value)
    if isinstance(term, Literal) and term.direction is None:
        if term.language is not None:
            return RDFLiteral(term.value, lang=bcp47_case(term.language))
        if term.datatype.value == XSD + "string":
            return RDFLiteral(term.value)
        return RDFLiteral(term.value, datatype=URIRef(term.datatype.value))
    raise ValueError(f"{term}: rdflib, and so the RDF lens, holds no triple term or base direction")


def _quad(triple: _Triple) -> Quad:
    """Return the quad of an ``rdflib`` triple in the default graph."""
    from pyoxigraph import DefaultGraph, NamedNode, Quad

    subject, predicate, value = triple
    return Quad(_resource(subject), NamedNode(str(predicate)), _object(value), DefaultGraph())


def _resource(term: Term) -> NamedNode | BlankNode:
    """Return the Oxigraph term of an ``rdflib`` IRI or blank node."""
    from pyoxigraph import BlankNode, NamedNode
    from rdflib import BNode

    return BlankNode(str(term)) if isinstance(term, BNode) else NamedNode(str(term))


def _object(term: Term) -> NamedNode | BlankNode | Literal:
    """Return the Oxigraph term of an ``rdflib`` object.

    Raises:
        ValueError: If it is a literal with a language tag Oxigraph refuses.
    """
    from pyoxigraph import Literal, NamedNode
    from rdflib import Literal as RDFLiteral

    if not isinstance(term, RDFLiteral):
        return _resource(term)
    if term.language is not None:
        try:
            return Literal(str(term), language=term.language)
        except ValueError as exc:
            raise ValueError(
                f"Oxigraph refuses the language tag {term.language!r}: {exc}"
            ) from None
    if term.datatype is None:
        return Literal(str(term))
    return Literal(str(term), datatype=NamedNode(str(term.datatype)))


__all__ = ["OxigraphLens", "bcp47_case"]
