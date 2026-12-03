"""The reference lens: the IR in plain dicts, and the rules every lens shares.

:class:`MemoryLens` keeps each node and relationship as MessagePack bytes
(``msgspec``), so what :meth:`MemoryLens.read` gives back has made the IR's
own serialisation round trip. It needs no extra. The other in-memory lenses
(:mod:`ddigraph.lens.networkx`, :mod:`ddigraph.lens.pandas` and
:mod:`ddigraph.lens.rdf`) reuse the checks, the write loop
(:class:`LensBase`) and the read order (:func:`chunked`) defined here, so
they follow the same rules:

1. **Membership.** A write adds each node of the stream, stubs included, to
   the dataset through a membership record that keeps the node's
   provenance for that dataset. A node with no provenance is refused. A
   node's flavor is its provenance's flavor, and ``system`` for the Dataset
   node. The Dataset node is no member: it keeps its own provenance, and
   its ``dataset_id`` property, which must be the dataset written, names
   its dataset. A membership is not a relationship of the stream.
2. **Reads.** ``read(dataset_id=X)`` gives X's Dataset node, X's members
   and the relationships whose two ends are among them, each node with the
   provenance of its X membership. ``read()`` gives every node, with the
   provenance of its membership in the lowest dataset ID, and every
   relationship. Nodes come sorted by key, the Dataset nodes first; each
   relationship comes in the chunk of its later end. A node is read with
   its type label of the membership's flavor, and only the properties the
   spec owns for that label.
3. **Nodes by key.** Writing a node whose key exists sets every property
   the spec owns for its label, removes an owned property it no longer
   has, and never touches anything else, such as a property a user set.
   A text's translations go with it (:func:`replaced`): writing the text
   removes those its label does not own, as an RDF graph holds every
   language of a text under one predicate. A
   stub never changes an existing node; a real node fills a stub in place,
   so the stub's label and reason go and its relationships stay. As in
   Neo4j, a node holds one type label per flavor (:func:`type_labels`): a
   DDI-L Category that a CDI file also holds, by its URN, is a
   ``Category`` and a ``CDICategory``, with one set of properties. So a
   stub does add its label to a node that has none of its flavor. A write
   that would leave another dataset that holds the node with no type label
   of its flavor, or two, is refused: ``lifecycle`` and ``lifecycle4``
   share labels, as do ``cdi`` and ``cdi11``.
4. **Relationships** are identified by ``(start, type, end, ordinal)``.
   Writing one again updates its resolution and owned properties. Both
   ends must be in the stream so far or already stored. An edge of an
   ordered type has an ordinal, and any other has none. ``IN_DATASET`` is
   the membership, never a relationship of a stream.
5. **Purge.** ``purge(X)`` deletes X's Dataset node and X's members that no
   other dataset holds, with their relationships, and X's memberships. It
   returns the number of nodes deleted.
6. **Values keep their type.** A value must have the type the spec gives
   its property (as ``tests/ir_checks.py`` checks): a ``text`` property
   holds a :class:`~ddigraph.ir.model.Text`, a ``list`` property a list
   of strings, integers, floats or booleans, all of one type (as Neo4j
   stores a list), and so on. Integers fit in a signed 64-bit integer and
   floats are finite. A
   language has the syntax of ``xs:language`` (the type of ``xml:lang``),
   which every BCP 47 tag has, so an empty or an ``en_US`` one is refused.
   A text property's translations follow the rules of
   :mod:`ddigraph.ir.model` (:func:`~ddigraph.ir.model.joined_texts`), and
   so do a node's user IDs (:func:`~ddigraph.ir.model.user_id_pairs`).
7. **Dry run.** ``write(..., dry_run=True)`` makes the same checks and
   returns the same counts, and changes nothing. The Neo4j lens's dry run
   is the exception: it sends a query only for a relationship's end that
   the stream has not given, so it does not check the stored nodes'
   labels (rule 3).

A refused stream raises :class:`ValueError`; what came before the refused
item may already be written.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Iterator, Mapping
from typing import Any

import msgspec

from ddigraph import urn
from ddigraph.ir.model import (
    LANGUAGE_TAG,
    GraphChunk,
    Node,
    Provenance,
    Relationship,
    Scalar,
    Text,
    Value,
    joined_texts,
    translation_names,
    user_id_pairs,
)
from ddigraph.lens import WriteResult
from ddigraph.schema._generated.model import LABELS, NODE_PROPERTIES, RELATIONSHIPS, Property

#: Nodes per chunk that a read yields.
READ_CHUNK_SIZE = 200

#: The label of the node a stream's dataset is.
DATASET_LABEL = "Dataset"

#: A relationship's identity: ``(start, type, end, ordinal)``.
type EdgeId = tuple[str, str, str, int | None]

#: Spec type -> the Python type of its values (a list's items are any scalar).
_TYPES: dict[str, type] = {"str": str, "int": int, "float": float, "bool": bool, "text": Text}

#: The types a list's items may have, all of one of them.
_LIST_ITEMS = frozenset({str, int, float, bool})

#: The membership: a lens's own record, never a relationship of a stream.
MEMBERSHIP_TYPE = "IN_DATASET"

#: Relationship type -> whether its edges carry an ordinal.
_ORDERED = {spec.type: spec.ordered for spec in RELATIONSHIPS}

#: Relationship type -> the properties the spec owns for it, by name.
_RELATIONSHIP_PROPERTIES: dict[str, dict[str, Property]] = {}
for _spec in RELATIONSHIPS:
    _RELATIONSHIP_PROPERTIES.setdefault(_spec.type, {}).update(
        {prop.name: prop for prop in _spec.properties}
    )

_encode = msgspec.msgpack.Encoder().encode
_decode_node = msgspec.msgpack.Decoder(Node).decode
_decode_relationship = msgspec.msgpack.Decoder(Relationship).decode
_decode_provenance = msgspec.msgpack.Decoder(Provenance).decode


def flavor_of(label: str, provenance: Provenance | None) -> str:
    """Return the flavor whose spec a node follows.

    Args:
        label: The node's label.
        provenance: The node's provenance in the dataset at hand.

    Returns:
        ``system`` for the Dataset node, otherwise the provenance's flavor.

    Raises:
        ValueError: If a node other than the Dataset node has no provenance.
    """
    if label == DATASET_LABEL:
        return "system"
    if provenance is None:
        raise ValueError(f"A {label} node needs its provenance")
    return provenance.flavor


def node_properties(label: str, flavor: str) -> dict[str, Property]:
    """Return the properties the spec owns for a label, by name.

    Raises:
        ValueError: If the spec has no such label in that flavor.
    """
    spec = NODE_PROPERTIES.get((flavor, label))
    if spec is None:
        raise ValueError(f"The spec has no {flavor} label {label!r}")
    return {prop.name: prop for prop in spec}


def type_labels(labels: Collection[str], node: Node, flavors: Iterable[str] = ()) -> list[str]:
    """Return a stored node's type labels once a checked node is written over it.

    A node holds one type label per flavor, as in Neo4j. A real node's label
    replaces the one of its flavor, a stub's included, and leaves the others.
    A stub adds its label only to a node with none of its flavor, one that
    only datasets of another flavor hold, so each dataset can read the node.

    Two flavors can share labels (``lifecycle`` and ``lifecycle4``, ``cdi``
    and ``cdi11``), so a write of one can take away or add a label the other
    reads. Such a write is refused (:func:`check_held`).

    Args:
        labels: The stored node's type labels; empty for a new node.
        node: The node written.
        flavors: The flavors of the other datasets that hold the node.

    Returns:
        The type labels, sorted.

    Raises:
        ValueError: If one of those datasets would then find no type label
            of its flavor, or more than one.
    """
    flavor = LABELS[flavor_of(node.label, node.provenance)]
    others = [label for label in labels if label not in flavor]
    if node.unresolved is not None and len(others) < len(labels):
        written = sorted(labels)
    else:
        written = sorted({*others, node.label})
    check_held(written, flavors, f"{node.label} {node.key}")
    return written


def check_held(labels: Collection[str], flavors: Iterable[str], where: str) -> None:
    """Check that a node's labels give each dataset that holds it one type label.

    Args:
        labels: The node's labels once written.
        flavors: The flavors of the other datasets that hold the node.
        where: The node, for the error message.

    Raises:
        ValueError: If a flavor finds no type label of its own, or more than one.
    """
    for flavor in sorted(set(flavors)):
        found = sorted(label for label in labels if label in LABELS[flavor])
        if len(found) != 1:
            raise ValueError(
                f"{where}: a {flavor} dataset holds the node too, and would find "
                f"{len(found)} {flavor} labels {found}; a node keeps one label per flavor"
            )


def label_in(labels: Collection[str], provenance: Provenance, where: str) -> str:
    """Return a stored node's type label in the flavor of its provenance.

    Args:
        labels: The node's type labels.
        provenance: Its provenance for the read; the Dataset node's flavor
            is ``system`` whatever this says.
        where: The node, for the error message.

    Returns:
        The label.

    Raises:
        ValueError: If the node has no type label of that flavor, or more
            than one.
    """
    flavor = "system" if DATASET_LABEL in labels else provenance.flavor
    found = [label for label in labels if label in LABELS.get(flavor, ())]
    if len(found) != 1:
        raise ValueError(f"{where}: {len(found)} {flavor} labels {found}; a node has one")
    return found[0]


def relationship_properties(type_: str) -> dict[str, Property]:
    """Return the properties the spec owns for a relationship type, by name.

    Raises:
        ValueError: If the spec has no such type.
    """
    owned = _RELATIONSHIP_PROPERTIES.get(type_)
    if owned is None:
        raise ValueError(f"The spec has no relationship type {type_!r}")
    return owned


def check_node(node: Node, dataset_id: str) -> dict[str, Property]:
    """Check a node a lens is given to write.

    Args:
        node: The node.
        dataset_id: The dataset being written.

    Returns:
        The properties the spec owns for the node's label, by name.

    Raises:
        ValueError: If the node breaks one of the rules in this module.
    """
    where = f"{node.label} {node.key}"
    if node.provenance is None:
        raise ValueError(f"{where}: a node needs its provenance")
    if node.key != urn.key(node.identity):
        raise ValueError(f"{where}: the key is not the key of {urn.text(node.identity)}")
    owned = node_properties(node.label, flavor_of(node.label, node.provenance))
    _check_values(where, node.properties, owned)
    named = node.properties.get("dataset_id")
    if node.label == DATASET_LABEL and named != dataset_id:
        raise ValueError(f"{where}: the Dataset node of {named!r}, written to {dataset_id!r}")
    return owned


def check_relationship(rel: Relationship) -> dict[str, Property]:
    """Check a relationship a lens is given to write.

    Returns:
        The properties the spec owns for its type, by name.

    Raises:
        ValueError: If the spec has no such type, or it is the membership,
            or the ordinal does not fit the type, or a property breaks rule 6.
    """
    where = f"{rel.type} {rel.start} -> {rel.end}"
    if rel.type == MEMBERSHIP_TYPE:
        raise ValueError(f"{where}: the spec has no stream relationship type {rel.type!r}")
    owned = relationship_properties(rel.type)
    if (rel.ordinal is not None) != _ORDERED[rel.type]:
        needs = "needs an" if _ORDERED[rel.type] else "takes no"
        raise ValueError(f"{where}: an edge of this type {needs} ordinal")
    _check_values(where, rel.properties, owned)
    return owned


def _check_values(where: str, properties: Mapping[str, Value], owned: dict[str, Property]) -> None:
    for name, value in properties.items():
        if name not in owned:
            raise ValueError(f"{where}: the spec does not own a property {name!r}")
        kind = owned[name].type
        if kind == "list":
            fits = isinstance(value, list) and _one_type(value)
        else:
            fits = type(value) is _TYPES[kind] and _scalar(value)
        if not fits:
            raise ValueError(f"{where}: {name} is a {kind} property, not {value!r}")
        if isinstance(value, Text) and value.lang is not None:
            if not LANGUAGE_TAG.fullmatch(value.lang):
                raise ValueError(f"{where}: {name} has {value.lang!r}, which is no language tag")
    try:
        for name, prop in owned.items():
            if prop.type == "text":
                joined_texts(properties, name)
        user_id_pairs(properties)
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from None


def _one_type(values: list[Scalar]) -> bool:
    """Return whether a list holds scalars of one type, and no Text."""
    items = {type(item) for item in values}
    return len(items) == 1 and items <= _LIST_ITEMS and all(map(_scalar, values))


def _scalar(value: object) -> bool:
    """Return whether a value is a scalar of the IR: an int fits a signed 64-bit integer."""
    if type(value) is int:
        return -(2**63) <= value < 2**63
    if type(value) is float:
        return math.isfinite(value)
    return type(value) in (str, bool, Text)


def edge_id(rel: Relationship) -> EdgeId:
    """Return a relationship's identity."""
    return (rel.start, rel.type, rel.end, rel.ordinal)


def edge_order(edge: EdgeId) -> tuple[str, str, str, bool, int]:
    """Sort key for relationship identities: an unordered edge before its ordered ones."""
    start, type_, end, ordinal = edge
    return (start, type_, end, ordinal is not None, ordinal or 0)


def chunked(nodes: Iterable[Node], relationships: Iterable[Relationship]) -> Iterator[GraphChunk]:
    """Yield what a read found, in the order rule 2 gives.

    Nodes are sorted by key, the Dataset nodes first, :data:`READ_CHUNK_SIZE`
    to a chunk. Each relationship goes into the chunk of its later end,
    sorted by its identity.

    Args:
        nodes: The nodes read, each with its provenance for the read.
        relationships: The relationships between them.

    Yields:
        The chunks; none when there are no nodes.
    """
    ordered = sorted(nodes, key=lambda node: (node.label != DATASET_LABEL, node.key))
    chunks = [
        GraphChunk(nodes=ordered[at : at + READ_CHUNK_SIZE])
        for at in range(0, len(ordered), READ_CHUNK_SIZE)
    ]
    where = {node.key: at // READ_CHUNK_SIZE for at, node in enumerate(ordered)}
    for rel in sorted(relationships, key=lambda rel: edge_order(edge_id(rel))):
        chunks[max(where[rel.start], where[rel.end])].relationships.append(rel)
    yield from chunks


def replaced(owned: Mapping[str, Property]) -> list[str]:
    """Return what a node's write sets or removes (rule 3): the owned properties.

    An owned text's translations are among them, owned or not: a DDI-L
    Category that a CDI file also holds loses its label's translations when
    the CDI file sets the label.
    """
    names = list(owned)
    for name, prop in owned.items():
        if prop.type == "text":
            names += [companion for companion in translation_names(name) if companion not in owned]
    return names


def _kept(properties: Mapping[str, Value], owned: Iterable[str]) -> dict[str, Value]:
    """Return the properties whose names are in ``owned``."""
    return {name: properties[name] for name in owned if name in properties}


# -- columns: for backends without language-tagged strings (NetworkX, pandas) ---------------


def put_node_columns(
    columns: dict[str, Any], node: Node, owned: dict[str, Property], flavors: Iterable[str] = ()
) -> None:
    """Set a node's columns as rule 3 says, leaving every other column as it is.

    A ``text`` property ``p`` is two columns, ``p`` (the text) and ``p_lang``
    (its language, absent when None); any other property is one column,
    a list copied. The type labels go in ``node_labels`` (a sorted list,
    see :func:`type_labels`), the identity's text form in ``identity`` and
    a stub's reason in ``unresolved_reason``.

    Args:
        columns: The node's columns, changed in place; empty for a new node.
        node: The checked node.
        owned: The properties the spec owns for its label.
        flavors: The flavors of the other datasets that hold the node.

    Raises:
        ValueError: If :func:`type_labels` refuses the node; the columns are
            then unchanged.
    """
    stored = "node_labels" in columns
    columns["node_labels"] = type_labels(columns.get("node_labels", ()), node, flavors)
    if stored and node.unresolved is not None:
        return
    translations = [name for name in replaced(owned) if name not in owned]  # one column each
    for name in [*_owned_columns(owned), *translations, "unresolved_reason"]:
        columns.pop(name, None)
    columns["identity"] = urn.text(node.identity)
    columns.update(_to_columns(node.properties))
    if node.unresolved is not None:
        columns["unresolved_reason"] = node.unresolved


def node_from_columns(key: str, columns: Mapping[str, Any], provenance: Provenance) -> Node:
    """Read a node back from what :func:`put_node_columns` set.

    Args:
        key: The node's key.
        columns: Its columns; those the spec does not own are left out.
        provenance: Its provenance for the read.

    Returns:
        The node.
    """
    label = label_in(columns["node_labels"], provenance, key)
    owned = node_properties(label, flavor_of(label, provenance))
    return Node(
        key=key,
        label=label,
        identity=urn.parse(columns["identity"]),
        properties=_from_columns(columns, owned),
        provenance=provenance,
        unresolved=columns.get("unresolved_reason"),
    )


def put_relationship_columns(
    columns: dict[str, Any], rel: Relationship, owned: dict[str, Property]
) -> None:
    """Set a relationship's ``resolution`` and owned columns as rule 4 says."""
    for name in [*_owned_columns(owned), "resolution"]:
        columns.pop(name, None)
    columns.update(_to_columns(rel.properties))
    if rel.resolution is not None:
        columns["resolution"] = rel.resolution


def relationship_from_columns(edge: EdgeId, columns: Mapping[str, Any]) -> Relationship:
    """Read a relationship back from its identity and its columns."""
    start, type_, end, ordinal = edge
    return Relationship(
        type=type_,
        start=start,
        end=end,
        properties=_from_columns(columns, relationship_properties(type_)),
        ordinal=ordinal,
        resolution=columns.get("resolution"),
    )


def _owned_columns(owned: dict[str, Property]) -> list[str]:
    """Return the columns the owned properties take."""
    columns = []
    for name, prop in owned.items():
        columns.append(name)
        if prop.type == "text":
            columns.append(f"{name}_lang")
    return columns


def _to_columns(properties: Mapping[str, Value]) -> dict[str, Any]:
    """Split each Text ``p`` into ``p`` and ``p_lang``; only a text property holds one."""
    columns: dict[str, Any] = {}
    for name, value in properties.items():
        if isinstance(value, Text):
            columns[name] = value.value
            if value.lang is not None:
                columns[f"{name}_lang"] = value.lang
        else:
            columns[name] = list(value) if isinstance(value, list) else value
    return columns


def _from_columns(columns: Mapping[str, Any], owned: dict[str, Property]) -> dict[str, Value]:
    """Reverse :func:`_to_columns` for the owned properties."""
    properties: dict[str, Value] = {}
    for name, prop in owned.items():
        if name in columns:
            value = columns[name]
            if prop.type == "text":
                value = Text(value, columns.get(f"{name}_lang"))
            properties[name] = list(value) if isinstance(value, list) else value
    return properties


class LensBase:
    """The write loop every in-memory lens shares; a lens supplies the storage.

    A subclass implements :meth:`_stored`, :meth:`_held`, :meth:`_put_node`
    and :meth:`_put_relationship`, and its own ``read`` and ``purge``.
    """

    def ddl(self) -> list[str]:
        """Return the statements that prepare the backend.

        Returns:
            An empty list: an in-memory backend needs no preparing.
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
            ValueError: If the stream breaks a rule in :mod:`ddigraph.lens.memory`.
        """
        result = WriteResult(dry_run=dry_run)
        seen: set[str] = set()
        for chunk in chunks:
            for node in chunk.nodes:
                owned = check_node(node, dataset_id)
                seen.add(node.key)
                result.nodes += 1
                result.stubs += node.unresolved is not None
                if dry_run:
                    labels, flavors = self._held(node, dataset_id)
                    type_labels(labels, node, flavors)
                else:
                    self._put_node(node, owned, dataset_id)
            for rel in chunk.relationships:
                owned = check_relationship(rel)
                for end in (rel.start, rel.end):
                    if end not in seen and not self._stored(end):
                        raise ValueError(f"{rel.type} {rel.start} -> {rel.end}: no node {end}")
                result.relationships += 1
                if not dry_run:
                    self._put_relationship(rel, owned)
        return result

    def _stored(self, key: str) -> bool:
        """Return whether a node with this key is stored."""
        raise NotImplementedError

    def _held(self, node: Node, dataset_id: str) -> tuple[Collection[str], list[str]]:
        """Return a node's type labels, and the flavors of the other datasets that hold it."""
        raise NotImplementedError

    def _put_node(self, node: Node, owned: dict[str, Property], dataset_id: str) -> None:
        """Store a checked node under rules 1 and 3."""
        raise NotImplementedError

    def _put_relationship(self, rel: Relationship, owned: dict[str, Property]) -> None:
        """Store a checked relationship under rule 4."""
        raise NotImplementedError


class MemoryLens(LensBase):
    """The reference lens: every node and relationship as MessagePack bytes in dicts.

    Attributes:
        nodes: Node key -> the node. A member node is stored without
            provenance (its memberships hold it); the Dataset node keeps
            its own. A read takes the label from ``labels``, not from here.
        labels: Node key -> its type labels (:func:`type_labels`); a read
            takes the one of the membership's flavor.
        memberships: Node key -> dataset ID -> the node's provenance there.
        relationships: ``(start, type, end, ordinal)`` -> the relationship.
    """

    def __init__(self) -> None:
        """Start empty."""
        self.nodes: dict[str, bytes] = {}
        self.labels: dict[str, list[str]] = {}
        self.memberships: dict[str, dict[str, bytes]] = {}
        self.relationships: dict[EdgeId, bytes] = {}

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read one dataset, or everything, as an IR stream (rule 2).

        Args:
            dataset_id: The dataset to read; None reads everything.

        Yields:
            The chunks.
        """
        nodes = []
        for key, data in self.nodes.items():
            held = self.memberships.get(key)
            if held is None:
                node = _decode_node(data)
                named = node.properties.get("dataset_id")
                if node.label == DATASET_LABEL and dataset_id in (None, named):
                    nodes.append(node)
                continue
            dataset = min(held) if dataset_id is None else dataset_id
            if dataset in held:
                provenance = _decode_provenance(held[dataset])
                label = label_in(self.labels[key], provenance, key)
                stored = _decode_node(data)
                nodes.append(msgspec.structs.replace(stored, label=label, provenance=provenance))
        for at, node in enumerate(nodes):
            owned = node_properties(node.label, flavor_of(node.label, node.provenance))
            nodes[at] = msgspec.structs.replace(node, properties=_kept(node.properties, owned))
        keys = {node.key for node in nodes}
        relationships = []
        for (start, type_, end, _ordinal), data in self.relationships.items():
            if start in keys and end in keys:
                rel = _decode_relationship(data)
                owned = relationship_properties(type_)
                relationships.append(
                    msgspec.structs.replace(rel, properties=_kept(rel.properties, owned))
                )
        yield from chunked(nodes, relationships)

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds (rule 5).

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted.
        """
        gone = set()
        for key, data in self.nodes.items():
            held = self.memberships.get(key)
            if held is None:
                node = _decode_node(data)
                if node.label == DATASET_LABEL and node.properties.get("dataset_id") == dataset_id:
                    gone.add(key)
            elif held.pop(dataset_id, None) is not None and not held:
                gone.add(key)
        for key in gone:
            del self.nodes[key]
            del self.labels[key]
            self.memberships.pop(key, None)
        for edge in [edge for edge in self.relationships if edge[0] in gone or edge[2] in gone]:
            del self.relationships[edge]
        return len(gone)

    def _stored(self, key: str) -> bool:
        return key in self.nodes

    def _held(self, node: Node, dataset_id: str) -> tuple[Collection[str], list[str]]:
        held = self.memberships.get(node.key, {})
        flavors = [_decode_provenance(data).flavor for at, data in held.items() if at != dataset_id]
        return self.labels.get(node.key, ()), flavors

    def _put_node(self, node: Node, owned: dict[str, Property], dataset_id: str) -> None:
        old_labels, flavors = self._held(node, dataset_id)
        labels = type_labels(old_labels, node, flavors)
        stored = node
        if node.label != DATASET_LABEL:
            self.memberships.setdefault(node.key, {})[dataset_id] = _encode(node.provenance)
            stored = msgspec.structs.replace(node, provenance=None)
        self.labels[node.key] = labels
        old = self.nodes.get(node.key)
        if old is not None:
            if node.unresolved is not None:
                return
            gone = set(replaced(owned))
            kept = {
                name: value
                for name, value in _decode_node(old).properties.items()
                if name not in gone
            }
            stored = msgspec.structs.replace(stored, properties=kept | node.properties)
        self.nodes[node.key] = _encode(stored)

    def _put_relationship(self, rel: Relationship, owned: dict[str, Property]) -> None:
        old = self.relationships.get(edge_id(rel))
        if old is not None:
            kept = {
                name: value
                for name, value in _decode_relationship(old).properties.items()
                if name not in owned
            }
            rel = msgspec.structs.replace(rel, properties=kept | rel.properties)
        self.relationships[edge_id(rel)] = _encode(rel)


__all__ = [
    "DATASET_LABEL",
    "MEMBERSHIP_TYPE",
    "READ_CHUNK_SIZE",
    "EdgeId",
    "LensBase",
    "MemoryLens",
    "check_held",
    "check_node",
    "check_relationship",
    "chunked",
    "edge_id",
    "edge_order",
    "flavor_of",
    "label_in",
    "node_from_columns",
    "node_properties",
    "put_node_columns",
    "put_relationship_columns",
    "relationship_from_columns",
    "relationship_properties",
    "replaced",
    "type_labels",
]
