"""The RDF lens: the IR as an ``rdflib`` graph.

>>> from ddigraph import ir
>>> from ddigraph.lens.rdf import RDFLens
>>> lens = RDFLens()  # doctest: +SKIP
>>> lens.write(ir.parse("survey.xml"), dataset_id="survey")  # doctest: +SKIP
>>> lens.graph.serialize(format="turtle")  # doctest: +SKIP

**Nodes.** A node's IRI is the text form of its identity
(:func:`ddigraph.urn.text`) as it is: a URN, injective by construction. It
carries:

* ``ddigraph:key`` -- its key;
* ``rdf:type`` -- :func:`ddigraph.rdf.vocabulary.class_iris` of each of
  its type labels: the project class, which names the label, a published
  class beside it where the vocabulary aligns one, and the DDI-CDI class of
  a CDI label (a ``CDICategory`` is a ``cdi:Category``). As in Neo4j,
  a node has one type label per flavor that holds it
  (:func:`ddigraph.lens.memory.type_labels`), so a DDI-L Category that a
  CDI file also holds, by its URN, is a ``Category`` and a
  ``CDICategory``, and each dataset reads it with the label of its flavor;
* ``ddigraph:unresolvedReason`` -- on a stub only;
* each owned property, under :func:`ddigraph.rdf.vocabulary.property_iri`,
  except ``name``, which is ``ddigraph:name`` because ``title`` has
  ``dcterms:title``. ``label`` and ``description`` take the SKOS labelling
  predicates when one of the node's type labels is SKOS-typed
  (:func:`ddigraph.rdf.vocabulary.is_skos_typed`), so a property has one
  predicate whichever flavor writes or reads it, and they move to the other
  predicates when a write changes that.

**Values.** A string is a plain literal. A :class:`~ddigraph.ir.model.Text`
is a literal with its language tag, or a plain literal when it has none:
only a ``text`` property holds one, so the reader knows it from the spec.
A text property keeps all its texts under its one predicate, one literal
per language: the primary text and each of its translations
(:func:`ddigraph.ir.model.joined_texts`), as in
``skos:prefLabel "Yes"@en, "Oui"@fr``. The two lists that hold the
translations in the IR have no predicate of their own. The reader rebuilds
them from the literals (:func:`ddigraph.ir.model.split_texts`): the
primary text is the plain literal if there is one, or else the one whose
tag sorts first. It refuses two plain literals, or two literals of one
language, and keeps only the primary text for a label that owns no
translations.

**User IDs.** A node's user IDs (``user_ids`` and ``user_id_types``, as
:func:`ddigraph.ir.model.user_id_properties` makes them) have no list of
their own either. Each is a ``ddigraph:UserID`` resource,
``urn:ddigraph:user-id:{key}:{type}:{value}`` (each part percent-encoded),
that the node links with ``ddigraph:userId``. It carries
``ddigraph:userIdValue`` and, when it has a type, ``ddigraph:userIdType``,
both plain literals. A write of the node removes the old ones first, and so
does a purge that deletes it. The reader refuses a user ID without one
value, with two types, or with the type and value of another.

**Other values.** An integer is ``xsd:integer``, a float ``xsd:double`` and a boolean
``xsd:boolean``. A list is an ``rdf:List``, in order, of one of those
types; a list never holds a Text (:mod:`ddigraph.lens.memory`, rule 6), so
the reader refuses a language-tagged item. (``rdflib`` writes an
``xsd:double`` to Turtle with 7 significant digits, so a float item comes
back from a Turtle file rounded; the spec owns no float property.)

**Relationships.** Each is the plain triple ``start
vocabulary.project_predicate_iri(type) end``, for queries. Where the
vocabulary aligns a published predicate (:func:`vocabulary.predicate_iri`),
that triple is written beside it, from the end's side when the published
predicate runs the other way (:func:`vocabulary.is_inverted_predicate`, such
as ``skos:inScheme``), as a node's published class is. A type that aligns
only from one start label (:func:`vocabulary.start_predicate_iri`) gets its
published triple when the start, already stored, has that label: a concept
map's ``HAS_SOURCE`` and ``HAS_TARGET`` are ``xkos:sourceConcept`` and
``xkos:targetConcept``, and a correspondence table's are not. The reader reads
neither: each relationship is also an ``rdf:Statement`` with the IRI
``urn:ddigraph:relationship:{start}:{type}:{end}[:{ordinal}]`` (keys, and
the type percent-encoded) that carries ``rdf:subject``, ``rdf:predicate``,
``rdf:object``, ``ddigraph:ordinal``, ``ddigraph:resolution`` and the owned
properties. The reader reads the statements under that prefix, and leaves
any other ``rdf:Statement``, such as one a user adds, alone.

**A category's scheme.** ``HAS_CATEGORY`` has no published predicate of its
own: a DDI-L code with an ID of its own is a node that its code list
``CONTAINS``, and the edge starts at the code. After each write, the lens
puts each category ``skos:inScheme`` the code list: the edge's start when
that is a ``skos:ConceptScheme``, or else the scheme that ``CONTAINS`` it.

**Memberships and provenance.** A member node's membership in a dataset is
a ``ddigraph:Membership``, ``urn:ddigraph:membership:{dataset}:{key}``,
with ``ddigraph:member`` (the node), ``ddigraph:dataset`` (the dataset ID)
and the provenance in ``ddigraph:source``, ``ddigraph:flavor`` and
``ddigraph:line``. The member also carries ``dcterms:isPartOf``
(:func:`vocabulary.predicate_iri` of ``IN_DATASET``) to the dataset's
Dataset node, when that is written first, as the stream puts it. The
Dataset node carries its own provenance under those three predicates.

The lens follows the rules in :mod:`ddigraph.lens.memory`; a triple it does
not own, such as one a user adds, is kept. The reader parses each identity
with :func:`ddigraph.urn.parse` and never guesses: it refuses
(:class:`ValueError`) a node, member or statement end that is not an IRI of
an identity (an empty one included), a ``ddigraph:key`` that disagrees with
the IRI, a node without one key, or without one type label of the flavor
read, and two values where the lens writes one (a property that is no
text, a text's value in one language, a user ID's value or type, a
statement's end, predicate,
ordinal or resolution, a stub's reason, a membership's
node or dataset, each part of a provenance, and a node's membership in a
dataset). Every IRI is deterministic, so two writes of one stream serialise
to the same Turtle. ``rdflib`` comes with the ``rdf`` extra and is imported
only when a lens is used. The terms below that the published vocabulary
lacks are defined here under the ddigraph namespace.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from typing import TYPE_CHECKING
from urllib.parse import quote

from ddigraph import urn
from ddigraph.ir.model import (
    USER_ID_TYPES,
    USER_IDS,
    GraphChunk,
    Node,
    Provenance,
    Relationship,
    Scalar,
    Text,
    Value,
    joined_texts,
    language_order,
    split_texts,
    translation_names,
    user_id_pairs,
    user_id_properties,
)
from ddigraph.lens import WriteResult
from ddigraph.lens.memory import (
    DATASET_LABEL,
    MEMBERSHIP_TYPE,
    LensBase,
    chunked,
    flavor_of,
    label_in,
    node_properties,
    relationship_properties,
    type_labels,
)
from ddigraph.rdf import vocabulary
from ddigraph.schema._generated.model import NODE_PROPERTIES, RELATIONSHIPS, Property

if TYPE_CHECKING:
    from collections.abc import Collection

    from rdflib import Graph, URIRef
    from rdflib.term import Node as Term

_NS = vocabulary.DDIGRAPH

#: The node's key.
KEY = _NS + "key"
#: A stub's reason.
UNRESOLVED_REASON = _NS + "unresolvedReason"
#: The ``name`` property (``dcterms:title`` is ``title``'s).
NAME = _NS + "name"
#: A relationship statement's ordinal.
ORDINAL = _NS + "ordinal"
#: A relationship statement's resolution.
RESOLUTION = _NS + "resolution"
#: The class of a membership.
MEMBERSHIP = _NS + "Membership"
#: A membership's node.
MEMBER = _NS + "member"
#: A membership's dataset ID.
DATASET = _NS + "dataset"
#: Provenance: the source read, its flavor, and the element's line.
SOURCE = _NS + "source"
FLAVOR = _NS + "flavor"
LINE = _NS + "line"
#: A node's user ID, a :data:`USER_ID_CLASS` resource.
USER_ID = _NS + "userId"
#: The class of a user ID.
USER_ID_CLASS = _NS + "UserID"
#: A user ID's ``typeOfUserID``, absent when it has none.
USER_ID_TYPE = _NS + "userIdType"
#: A user ID's value.
USER_ID_VALUE = _NS + "userIdValue"

#: Every term this module defines.
TERMS = (
    KEY,
    UNRESOLVED_REASON,
    NAME,
    ORDINAL,
    RESOLUTION,
    MEMBERSHIP,
    MEMBER,
    DATASET,
    SOURCE,
    FLAVOR,
    LINE,
    USER_ID,
    USER_ID_CLASS,
    USER_ID_TYPE,
    USER_ID_VALUE,
)

#: The start of every relationship statement's IRI.
STATEMENT_PREFIX = "urn:ddigraph:relationship:"
#: The start of every user ID's IRI.
USER_ID_PREFIX = "urn:ddigraph:user-id:"
#: The lists that hold a node's user IDs, which have no predicate of their own.
_USER_ID_LISTS = frozenset({USER_IDS, USER_ID_TYPES})

#: The plain triple's predicate -> its relationship type.
_TYPE_OF: dict[str, str] = {
    vocabulary.project_predicate_iri(spec.type): spec.type for spec in RELATIONSHIPS
}


def predicate(name: str, *labels: str) -> str:
    """Return the predicate of a property.

    Args:
        name: The property's name.
        *labels: The node's type labels: when one is SKOS-typed, ``label``
            and ``description`` take the SKOS labelling predicates. None for
            a relationship's property.

    Returns:
        The predicate IRI.
    """
    if name == "name":
        return NAME
    skos = any(vocabulary.is_skos_typed(label) for label in labels)
    return vocabulary.property_iri(name, skos_typed=skos)


#: The properties whose predicate depends on SKOS typing: ``description`` and ``label``.
_LABELLING = sorted(
    {
        prop.name
        for spec in NODE_PROPERTIES.values()
        for prop in spec
        if vocabulary.property_iri(prop.name) != vocabulary.property_iri(prop.name, skos_typed=True)
    }
)


def translations(owned: Mapping[str, Property]) -> frozenset[str]:
    """Return the owned properties that hold a text property's translations.

    They have no predicate: their texts are literals under the text
    property's own predicate.
    """
    return frozenset(
        companion
        for name, prop in owned.items()
        if prop.type == "text"
        for companion in translation_names(name)
        if companion in owned
    )


def statement_iri(rel: Relationship) -> str:
    """Return the IRI of a relationship's statement.

    Returns:
        ``urn:ddigraph:relationship:{start}:{type}:{end}``, then
        ``:{ordinal}`` for an ordered one, each part percent-encoded.
    """
    parts = [quote(part, safe="") for part in (rel.start, rel.type, rel.end)]
    ordinal = "" if rel.ordinal is None else f":{rel.ordinal}"
    return f"{STATEMENT_PREFIX}{':'.join(parts)}{ordinal}"


def user_id_iri(key: str, type_: str, value: str) -> str:
    """Return the IRI of a node's user ID.

    Returns:
        ``urn:ddigraph:user-id:{key}:{type}:{value}``, each part
        percent-encoded; the type is empty when the user ID has none.
    """
    parts = [quote(part, safe="") for part in (key, type_, value)]
    return f"{USER_ID_PREFIX}{':'.join(parts)}"


def membership_iri(dataset_id: str, key: str) -> str:
    """Return the IRI of a node's membership in a dataset.

    Returns:
        ``urn:ddigraph:membership:{dataset}:{key}``, each part percent-encoded.
    """
    return f"urn:ddigraph:membership:{quote(dataset_id, safe='')}:{quote(key, safe='')}"


class RDFLens(LensBase):
    """A lens over an ``rdflib`` graph.

    Attributes:
        graph: The graph, laid out as the module docstring says.
    """

    def __init__(self, graph: Graph | None = None) -> None:
        """Wrap a graph.

        Args:
            graph: The graph to write to and read from, such as one parsed
                from a Turtle file; a new one, with the vocabulary's
                prefixes bound, when None.

        Raises:
            ImportError: If ``rdflib`` is not installed.
        """
        if graph is None:
            from rdflib import Graph

            graph = Graph()
            for prefix, namespace in vocabulary.PREFIXES.items():
                graph.bind(prefix, namespace)
        self.graph = graph

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Write a stream, then put each category in its code list's scheme.

        Args:
            chunks: The stream.
            dataset_id: The dataset each node is added to.
            dry_run: Count what would be written, and write nothing.

        Returns:
            What was written, or would be.

        Raises:
            ValueError: As :meth:`ddigraph.lens.memory.LensBase.write` does.
        """
        result = super().write(chunks, dataset_id=dataset_id, dry_run=dry_run)
        if not dry_run:
            self._place_categories()
        return result

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read one dataset, or everything, as an IR stream.

        Args:
            dataset_id: The dataset to read; None reads everything.

        Yields:
            The chunks.

        Raises:
            ValueError: If the graph holds what the reader refuses (see the
                module docstring).
        """
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDF

        graph = self.graph
        found: dict[Term, Provenance] = {}
        if dataset_id is None:
            for subject in set(graph.subjects(URIRef(KEY), None)):
                held: dict[str, Term] = {}
                for membership in graph.subjects(URIRef(MEMBER), subject):
                    dataset = self._dataset(membership)
                    if dataset in held:
                        raise ValueError(f"{subject}: 2 memberships in {dataset!r}; it has one")
                    held[dataset] = membership
                if held:
                    found[subject] = self._provenance(held[min(held)])
                elif DATASET_LABEL in self._labels(subject):
                    found[subject] = self._provenance(subject)
        else:
            for membership in graph.subjects(URIRef(DATASET), Literal(dataset_id)):
                subject = self._member(membership)
                if subject in found:
                    raise ValueError(f"{subject}: 2 memberships in {dataset_id!r}; it has one")
                found[subject] = self._provenance(membership)
            for subject in self._datasets(dataset_id):
                found[subject] = self._provenance(subject)
        nodes = [self._node(subject, provenance) for subject, provenance in found.items()]
        keys = {node.key for node in nodes}
        relationships = []
        for statement in graph.subjects(RDF.type, RDF.Statement):
            if not _is_statement(statement):
                continue
            start = urn.key(_identity(self._one(statement, RDF.subject)))
            end = urn.key(_identity(self._one(statement, RDF.object)))
            if start in keys and end in keys:
                relationships.append(self._relationship(statement, start, end))
        yield from chunked(nodes, relationships)

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds.

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted.
        """
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDF

        graph = self.graph
        gone = self._datasets(dataset_id)
        for membership in list(graph.subjects(URIRef(DATASET), Literal(dataset_id))):
            subject = self._member(membership)
            self._drop(membership)
            if (None, URIRef(MEMBER), subject) not in graph:
                gone.append(subject)
        for subject in gone:
            ends = [*graph.subjects(RDF.subject, subject), *graph.subjects(RDF.object, subject)]
            for statement in filter(_is_statement, ends):
                self._drop(statement)
            self._drop_user_ids(subject)
            self._drop(subject)
            graph.remove((None, None, subject))
        return len(gone)

    def _stored(self, key: str) -> bool:
        from rdflib import Literal, URIRef

        return (None, URIRef(KEY), Literal(key)) in self.graph

    def _held(self, node: Node, dataset_id: str) -> tuple[Collection[str], list[str]]:
        from rdflib import URIRef

        subject = URIRef(urn.text(node.identity))
        flavors = [
            self._provenance(membership).flavor
            for membership in self.graph.subjects(URIRef(MEMBER), subject)
            if self._dataset(membership) != dataset_id
        ]
        return self._labels(subject), flavors

    def _put_node(self, node: Node, owned: dict[str, Property], dataset_id: str) -> None:
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDF

        assert node.provenance is not None  # checked by the write loop
        graph = self.graph
        subject = URIRef(urn.text(node.identity))
        existed = (subject, URIRef(KEY), None) in graph
        old, flavors = self._held(node, dataset_id)
        labels = type_labels(old, node, flavors)
        for type_ in {iri for label in old for iri in vocabulary.class_iris(label)}:
            graph.remove((subject, RDF.type, URIRef(type_)))
        for label in labels:
            for type_ in vocabulary.class_iris(label):
                graph.add((subject, RDF.type, URIRef(type_)))
        if node.label == DATASET_LABEL:
            self._set_provenance(subject, node.provenance)
        else:
            self._put_membership(subject, node.key, node.provenance, dataset_id)
        unlisted = translations(owned) | (_USER_ID_LISTS & owned.keys())  # no predicate
        if existed:
            for name in _LABELLING:  # one predicate for every flavor: move when it changes
                self._move_values(subject, predicate(name, *old), predicate(name, *labels))
            if node.unresolved is not None:
                return
            stored = [predicate(name, *labels) for name in owned if name not in unlisted]
            for owned_predicate in [UNRESOLVED_REASON, *stored]:
                self._drop_values(subject, URIRef(owned_predicate))
            if USER_IDS in owned:
                self._drop_user_ids(subject)
        graph.add((subject, URIRef(KEY), Literal(node.key)))
        if node.unresolved is not None:
            graph.add((subject, URIRef(UNRESOLVED_REASON), Literal(node.unresolved)))
        for name, value in node.properties.items():
            if name in unlisted:
                continue
            values = joined_texts(node.properties, name) if isinstance(value, Text) else [value]
            for item in values:
                graph.add((subject, URIRef(predicate(name, *labels)), self._object(item)))
        self._put_user_ids(subject, node.key, node.properties)

    def _put_user_ids(self, subject: URIRef, key: str, properties: Mapping[str, Value]) -> None:
        """Add a node's user IDs, each a resource the node links to."""
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDF

        graph = self.graph
        for type_, value in user_id_pairs(properties):
            user_id = URIRef(user_id_iri(key, type_, value))
            graph.add((subject, URIRef(USER_ID), user_id))
            graph.add((user_id, RDF.type, URIRef(USER_ID_CLASS)))
            if type_:
                graph.add((user_id, URIRef(USER_ID_TYPE), Literal(type_)))
            graph.add((user_id, URIRef(USER_ID_VALUE), Literal(value)))

    def _put_membership(
        self, subject: URIRef, key: str, provenance: Provenance, dataset_id: str
    ) -> None:
        """Add a member node's membership in a dataset, and its link to the Dataset node."""
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDF

        graph = self.graph
        membership = URIRef(membership_iri(dataset_id, key))
        graph.add((membership, RDF.type, URIRef(MEMBERSHIP)))
        graph.add((membership, URIRef(MEMBER), subject))
        graph.add((membership, URIRef(DATASET), Literal(dataset_id)))
        self._set_provenance(membership, provenance)
        part_of = URIRef(vocabulary.predicate_iri(MEMBERSHIP_TYPE))
        for home in self._datasets(dataset_id):
            graph.add((subject, part_of, home))

    def _put_relationship(self, rel: Relationship, owned: dict[str, Property]) -> None:
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDF

        graph = self.graph
        start, end = self._subject(rel.start), self._subject(rel.end)
        relation = URIRef(vocabulary.project_predicate_iri(rel.type))
        statement = URIRef(statement_iri(rel))
        graph.add((start, relation, end))
        published = URIRef(vocabulary.predicate_iri(rel.type))
        if published != relation:
            inverted = vocabulary.is_inverted_predicate(rel.type)
            graph.add((end, published, start) if inverted else (start, published, end))
        if rel.type in vocabulary.START_PREDICATE_TYPES:
            aligned = vocabulary.start_predicate_iri(rel.type, self._labels(start))
            if aligned:
                graph.add((start, URIRef(aligned), end))
        graph.add((statement, RDF.type, RDF.Statement))
        graph.add((statement, RDF.subject, start))
        graph.add((statement, RDF.predicate, relation))
        graph.add((statement, RDF.object, end))
        if rel.ordinal is not None:
            graph.add((statement, URIRef(ORDINAL), Literal(rel.ordinal)))
        for owned_predicate in [RESOLUTION, *(predicate(name) for name in owned)]:
            self._drop_values(statement, URIRef(owned_predicate))
        if rel.resolution is not None:
            graph.add((statement, URIRef(RESOLUTION), Literal(rel.resolution)))
        for name, value in rel.properties.items():
            graph.add((statement, URIRef(predicate(name)), self._object(value)))

    def _place_categories(self) -> None:
        """Put each category ``skos:inScheme`` the code list it belongs to.

        A ``HAS_CATEGORY`` edge starts at a code list, or at a code that has
        an ID of its own, which DDI 3.2 and 3.3 require: such a code is a
        node its code list ``CONTAINS``. Either way the category belongs to
        the code list's scheme, and no other ``skos:inScheme`` is written for
        the edge. A start that is neither leaves the category in no scheme.
        """
        from rdflib import URIRef
        from rdflib.namespace import RDF

        graph = self.graph
        scheme = URIRef(vocabulary.SKOS + "ConceptScheme")
        in_scheme = URIRef(vocabulary.SKOS + "inScheme")
        contains = URIRef(vocabulary.project_predicate_iri("CONTAINS"))
        has_category = URIRef(vocabulary.project_predicate_iri("HAS_CATEGORY"))
        for owner, category in list(graph.subject_objects(has_category)):
            if (owner, RDF.type, scheme) in graph:
                graph.add((category, in_scheme, owner))
                continue
            for code_list in graph.subjects(contains, owner):
                if (code_list, RDF.type, scheme) in graph:
                    graph.add((category, in_scheme, code_list))

    # -- writing helpers ----------------------------------------------------------------------

    def _set_provenance(self, subject: URIRef, provenance: Provenance) -> None:
        from rdflib import Literal, URIRef

        for term in (SOURCE, FLAVOR, LINE):
            self.graph.remove((subject, URIRef(term), None))
        self.graph.add((subject, URIRef(SOURCE), Literal(provenance.source)))
        self.graph.add((subject, URIRef(FLAVOR), Literal(provenance.flavor)))
        if provenance.line is not None:
            self.graph.add((subject, URIRef(LINE), Literal(provenance.line)))

    def _object(self, value: Value) -> Term:
        """Return the RDF term of a property value, adding a list's cells."""
        from rdflib import BNode
        from rdflib.namespace import RDF

        if not isinstance(value, list):
            return _literal(value)
        head: Term = RDF.nil
        for item in reversed(value):
            cell = BNode()
            self.graph.add((cell, RDF.first, _literal(item)))
            self.graph.add((cell, RDF.rest, head))
            head = cell
        return head

    def _move_values(self, subject: Term, old: str, new: str) -> None:
        """Move a subject's values from one predicate to another."""
        from rdflib import URIRef

        if old != new:
            for value in list(self.graph.objects(subject, URIRef(old))):
                self.graph.remove((subject, URIRef(old), value))
                self.graph.add((subject, URIRef(new), value))

    def _drop_values(self, subject: Term, owned_predicate: URIRef) -> None:
        """Remove a subject's values under one predicate, lists included."""
        from rdflib import BNode

        for value in list(self.graph.objects(subject, owned_predicate)):
            self.graph.remove((subject, owned_predicate, value))
            if isinstance(value, BNode):
                self._drop(value)

    def _drop_user_ids(self, subject: Term) -> None:
        """Unlink a node's user IDs, and remove those the lens made (by their IRI)."""
        from rdflib import URIRef

        for user_id in list(self.graph.objects(subject, URIRef(USER_ID))):
            self.graph.remove((subject, URIRef(USER_ID), user_id))
            if isinstance(user_id, URIRef) and user_id.startswith(USER_ID_PREFIX):
                self._drop(user_id)

    def _drop(self, subject: Term) -> None:
        """Remove every triple about a subject, and the blank nodes it holds."""
        from rdflib import BNode

        for owned_predicate, value in list(self.graph.predicate_objects(subject)):
            self.graph.remove((subject, owned_predicate, value))
            if isinstance(value, BNode):
                self._drop(value)

    # -- reading helpers ----------------------------------------------------------------------

    def _subject(self, key: str) -> Term:
        """Return the IRI of the stored node with this key."""
        from rdflib import Literal, URIRef

        subject = self.graph.value(None, URIRef(KEY), Literal(key))
        assert subject is not None  # the write loop checked the node is stored
        return subject

    def _one(self, subject: Term, predicate: str) -> Term | None:
        """Return a subject's value under a predicate, or None; refuse two."""
        from rdflib import URIRef

        values = list(self.graph.objects(subject, URIRef(predicate)))
        if len(values) > 1:
            raise ValueError(f"{subject}: {len(values)} values of {predicate}; it has one")
        return values[0] if values else None

    def _member(self, membership: Term) -> Term:
        """Return a membership's node."""
        subject = self._one(membership, MEMBER)
        if subject is None:
            raise ValueError(f"{membership}: a membership without its ddigraph:member")
        return subject

    def _dataset(self, membership: Term) -> str:
        """Return a membership's dataset ID."""
        dataset = self._one(membership, DATASET)
        if dataset is None:
            raise ValueError(f"{membership}: a membership without its ddigraph:dataset")
        return str(dataset)

    def _datasets(self, dataset_id: str) -> list[Term]:
        """Return the Dataset nodes of a dataset."""
        from rdflib import Literal, URIRef
        from rdflib.namespace import RDF

        named = URIRef(predicate("dataset_id", DATASET_LABEL))
        return [
            subject
            for subject in self.graph.subjects(
                RDF.type, URIRef(vocabulary.project_class_iri(DATASET_LABEL))
            )
            if (subject, named, Literal(dataset_id)) in self.graph
        ]

    def _labels(self, subject: Term) -> set[str]:
        """Return a node's type labels, from its project classes."""
        from rdflib.namespace import RDF

        return {
            label
            for type_ in self.graph.objects(subject, RDF.type)
            if (label := vocabulary.label_for_class_iri(str(type_))) is not None
        }

    def _provenance(self, subject: Term) -> Provenance:
        source = self._one(subject, SOURCE)
        flavor = self._one(subject, FLAVOR)
        line = self._one(subject, LINE)
        if source is None or flavor is None:
            raise ValueError(f"{subject}: no provenance")
        return Provenance(
            source=str(source), flavor=str(flavor), line=None if line is None else _int(line)
        )

    def _node(self, subject: Term, provenance: Provenance) -> Node:
        from rdflib import URIRef

        identity = _identity(subject)
        keys = [str(key) for key in self.graph.objects(subject, URIRef(KEY))]
        if keys != [urn.key(identity)]:
            raise ValueError(f"{subject}: the ddigraph:key {keys} is not the IRI's key")
        labels = self._labels(subject)
        label = label_in(labels, provenance, str(subject))
        reason = self._one(subject, UNRESOLVED_REASON)
        owned = node_properties(label, flavor_of(label, provenance))
        return Node(
            key=keys[0],
            label=label,
            identity=identity,
            properties=self._properties(subject, owned, labels),
            provenance=provenance,
            unresolved=None if reason is None else str(reason),
        )

    def _relationship(self, statement: Term, start: str, end: str) -> Relationship:
        from rdflib.namespace import RDF

        relation = str(self._one(statement, RDF.predicate))
        type_ = _TYPE_OF.get(relation)
        if type_ is None:
            raise ValueError(f"{statement}: {relation} is no relationship type of the spec")
        ordinal = self._one(statement, ORDINAL)
        resolution = self._one(statement, RESOLUTION)
        return Relationship(
            type=type_,
            start=start,
            end=end,
            properties=self._properties(statement, relationship_properties(type_), ()),
            ordinal=None if ordinal is None else _int(ordinal),
            resolution=None if resolution is None else str(resolution),
        )

    def _properties(
        self, subject: Term, owned: dict[str, Property], labels: Collection[str]
    ) -> dict[str, Value]:
        from rdflib.namespace import RDF

        properties: dict[str, Value] = {}
        companions = translations(owned)
        if USER_IDS in owned:
            properties |= user_id_properties(self._user_ids(subject))
        for name, prop in owned.items():
            if name in companions or name in _USER_ID_LISTS:
                continue
            if prop.type == "text":
                properties |= self._texts(subject, name, labels, companions)
                continue
            value = self._one(subject, predicate(name, *labels))
            if value is None:
                continue
            if prop.type != "list":
                properties[name] = _scalar(value)
                continue
            items: list[Scalar] = []
            cells: set[Term] = set()
            cell = value
            while cell != RDF.nil:
                if cell in cells:
                    raise ValueError(f"{subject}: {name} is a cyclic rdf:List")
                cells.add(cell)
                first = self._one(cell, RDF.first)
                rest = self._one(cell, RDF.rest)
                if first is None or rest is None:
                    raise ValueError(f"{subject}: {name} is not an rdf:List")
                items.append(_scalar(first))
                cell = rest
            properties[name] = items
        return properties

    def _user_ids(self, subject: Term) -> list[tuple[str, str]]:
        """Read a node's user IDs back as ``(type, value)`` pairs, refusing two alike."""
        from rdflib import URIRef

        pairs = []
        for user_id in self.graph.objects(subject, URIRef(USER_ID)):
            value, type_ = self._one(user_id, USER_ID_VALUE), self._one(user_id, USER_ID_TYPE)
            if value is None:
                raise ValueError(f"{user_id}: a user ID without its ddigraph:userIdValue")
            pair = ("" if type_ is None else _string(type_), _string(value))
            if not pair[1]:
                raise ValueError(f"{user_id}: a user ID with an empty value")
            pairs.append(pair)
        if len(set(pairs)) != len(pairs):
            raise ValueError(f"{subject}: two user IDs of one type and value")
        return pairs

    def _texts(
        self, subject: Term, name: str, labels: Collection[str], companions: Collection[str]
    ) -> dict[str, Value]:
        """Read a text property back from its literals, and its translations if it owns them."""
        from rdflib import URIRef

        found = self.graph.objects(subject, URIRef(predicate(name, *labels)))
        texts = sorted((_text(term) for term in found), key=language_order)
        keys = [language_order(text) for text in texts]
        if len(set(keys)) != len(keys):
            raise ValueError(
                f"{subject}: {name} has two values with no language, or two of one language; "
                "it has one value per language"
            )
        read = split_texts(name, texts)
        if translation_names(name)[0] not in companions:
            return {name: read[name]} if read else {}
        return read


def _literal(value: Scalar) -> Term:
    """Return the literal of a scalar, as the module docstring says."""
    from rdflib import Literal

    if isinstance(value, Text):
        return Literal(value.value, lang=value.lang)
    return Literal(value)


def _text(term: Term) -> Text:
    """Read a text property's value back from its literal."""
    from rdflib import Literal

    if not isinstance(term, Literal):
        raise ValueError(f"{term!r} is not a literal")
    return Text(str(term), term.language)


def _string(term: Term) -> str:
    """Read a string back from its plain literal."""
    value = _scalar(term)
    if not isinstance(value, str):
        raise ValueError(f"{term!r} is not a string")
    return value


def _scalar(term: Term) -> Scalar:
    """Read any other scalar back from its literal."""
    from rdflib import Literal

    if not isinstance(term, Literal):
        raise ValueError(f"{term!r} is not a literal")
    if term.language is not None:
        raise ValueError(f"{term!r} has a language, which only a text property's value has")
    if term.datatype is None:
        return str(term)
    value = term.toPython()
    if type(value) not in (str, int, float, bool):
        raise ValueError(f"{term!r} is not a value this lens writes")
    return value  # type: ignore[no-any-return]


def _int(term: Term) -> int:
    value = _scalar(term)
    if type(value) is not int:
        raise ValueError(f"{term!r} is not an integer")
    return value


def _is_statement(term: Term) -> bool:
    """Return whether a resource is one of the lens's relationship statements."""
    from rdflib import URIRef

    return isinstance(term, URIRef) and term.startswith(STATEMENT_PREFIX)


def _identity(term: Term | None) -> urn.Identity:
    """Parse the identity a node's IRI is; never guess."""
    from rdflib import URIRef

    if not isinstance(term, URIRef):
        raise ValueError(f"{term!r} is not an IRI, so it names no identity")
    try:
        return urn.parse(str(term))
    except ValueError as exc:
        raise ValueError(f"<{term}> is not the IRI of an identity: {exc}") from None


__all__ = [
    "DATASET",
    "FLAVOR",
    "KEY",
    "LINE",
    "MEMBER",
    "MEMBERSHIP",
    "NAME",
    "ORDINAL",
    "RESOLUTION",
    "SOURCE",
    "STATEMENT_PREFIX",
    "TERMS",
    "UNRESOLVED_REASON",
    "USER_ID",
    "USER_ID_CLASS",
    "USER_ID_PREFIX",
    "USER_ID_TYPE",
    "USER_ID_VALUE",
    "RDFLens",
    "membership_iri",
    "predicate",
    "statement_iri",
    "translations",
    "user_id_iri",
]
