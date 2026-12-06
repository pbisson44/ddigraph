"""The canonical graph IR: the one graph truth every lens reads and writes.

A frontend turns a DDI file into a stream of :class:`GraphChunk`. A lens
writes the stream to a backend (Neo4j, RDF, NetworkX, pandas...) and can
read it back. Two lenses agree when they read back equal streams; that is
what ``ddigraph.conform`` checks.

Rules every frontend follows:

* A node's :attr:`Node.key` is ``ddigraph.urn.key(node.identity)``.
* An absent value is missing: properties never hold ``None`` or an empty
  list. Language-tagged text is :class:`Text`.
* A list holds strings, integers, floats or booleans, all of one type. A
  string in a list may be empty.
* A :class:`Text`'s language is a BCP 47 tag (the syntax of
  ``xs:language``), or None: see :func:`language_tag`.
* A text property ``p`` whose label owns its translations keeps one text
  per language. ``p`` holds the primary text: the one with no language if
  there is one, or else the one whose tag sorts first, without regard to
  case. ``p_translations`` holds the other texts and ``p_translation_langs``
  their tags, sorted by tag the same way (see :func:`split_texts`). No two
  tags are the same without regard to case. Both lists are absent when
  there is no other text.
* A DDI-L item's own ``r:UserID`` elements are two lists in step:
  ``user_ids`` holds their values and ``user_id_types`` their
  ``typeOfUserID``, or ``""`` for none. The pairs are sorted by type, then
  value, each once (see :func:`user_id_properties`). Both lists are absent
  when the item has none.
* Integers fit in a signed 64-bit integer and floats are finite, so every
  value survives MessagePack, JSON and Neo4j.
* A relationship names its ends by key. Each end is a node in the same
  stream, written in this chunk or an earlier one; a reference ddigraph
  cannot resolve ends at a stub node (:attr:`Node.unresolved` set).
* Ordered references carry :attr:`Relationship.ordinal`, which is part of
  the edge's identity: two edges with the same ends and type but different
  ordinals are two edges.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Iterable, Mapping

import msgspec

from ddigraph.urn import Identity

#: A language tag: the syntax of ``xs:language``, which every BCP 47 tag has.
LANGUAGE_TAG = re.compile(r"[a-zA-Z]{1,8}(-[a-zA-Z0-9]{1,8})*")

#: The longest language tag a source may give: BCP 47 asks to support 35
#: characters. Each text holds its language, so a longer one, which a root's
#: ``xml:lang`` gives every text inside it, would be copied into each.
_LONGEST_LANGUAGE_TAG = 255

#: The local ID of a stream's Dataset node, ``Scoped(dataset_id, DATASET_LOCAL_ID)``.
#: No ``xs:ID`` and no DDI-L ID holds a colon.
DATASET_LOCAL_ID = ":dataset"

#: The suffixes of the two lists that keep a text property's other languages:
#: ``p_translations`` holds the texts, and ``p_translation_langs`` their tags.
TRANSLATIONS_SUFFIX = "_translations"
TRANSLATION_LANGS_SUFFIX = "_translation_langs"

#: The values of a DDI-L item's own ``r:UserID`` elements.
USER_IDS = "user_ids"
#: Their ``typeOfUserID``, in step with :data:`USER_IDS`; ``""`` for none.
USER_ID_TYPES = "user_id_types"


class Text(msgspec.Struct, frozen=True):
    """A string with its language, such as an ``xml:lang`` label.

    Attributes:
        value: The text.
        lang: Its BCP 47 language tag, or None when the source gives none.
    """

    value: str
    lang: str | None = None


#: A property value. Lists keep their order.
type Scalar = str | int | float | bool | Text
type Value = Scalar | list[Scalar]


class Provenance(msgspec.Struct, frozen=True):
    """Where a node came from.

    Attributes:
        source: The file path read, with forward slashes on every OS, so one
            file gives one graph wherever it is read.
        flavor: ``codebook``, ``lifecycle``, ``cdi`` or ``rdf``.
        line: The source line of the element, when the parser knows it.
    """

    source: str
    flavor: str
    line: int | None = None


class Node(msgspec.Struct):
    """A graph node.

    Attributes:
        key: ``ddigraph.urn.key(identity)``, 32 hex characters.
        label: The node's type, such as ``Variable`` or ``QuestionItem``.
        identity: The node's identity.
        properties: The properties the mapping spec gives this label.
        provenance: Where the node came from, when known.
        unresolved: For a stub standing in for a reference ddigraph could
            not resolve, the reason; None for a real node. A later load of
            the real node fills the stub in place.
    """

    key: str
    label: str
    identity: Identity
    properties: dict[str, Value] = msgspec.field(default_factory=dict)
    provenance: Provenance | None = None
    unresolved: str | None = None


class Relationship(msgspec.Struct):
    """A directed graph relationship.

    Attributes:
        type: The relationship type, such as ``IN_GRID``.
        start: The key of the start node.
        end: The key of the end node.
        properties: The relationship's own properties.
        ordinal: The position of an ordered reference, from 0; None for an
            unordered one.
        resolution: How the end was resolved: ``exact``,
            ``latest-declared``, or None when the edge is not a reference.
    """

    type: str
    start: str
    end: str
    properties: dict[str, Value] = msgspec.field(default_factory=dict)
    ordinal: int | None = None
    resolution: str | None = None


class GraphChunk(msgspec.Struct):
    """A batch of nodes and relationships from one stream.

    Attributes:
        nodes: The nodes, each with a key no earlier chunk in the stream had.
        relationships: Relationships whose ends are in this chunk or an
            earlier one.
    """

    nodes: list[Node] = msgspec.field(default_factory=list)
    relationships: list[Relationship] = msgspec.field(default_factory=list)

    def __bool__(self) -> bool:
        """Return whether the chunk holds anything."""
        return bool(self.nodes or self.relationships)


class Conflict(msgspec.Struct, frozen=True):
    """Two elements of one stream that claimed the same key; the first was kept.

    Attributes:
        key: The key both claimed.
        label: The label of the node kept.
        kept: Where the kept element came from.
        dropped: Where the dropped one came from.
    """

    key: str
    label: str
    kept: Provenance | None = None
    dropped: Provenance | None = None


class ParseReport(msgspec.Struct):
    """What a frontend found while it parsed, beyond the chunks it yielded.

    A caller passes one to a frontend, which fills it in as it goes. Every
    reference is counted once: ``references == resolved + sum(unresolved)``.

    Attributes:
        conflicts: Elements dropped because an earlier one had their key.
        references: References read.
        resolved: References whose end was found.
        unresolved: References not resolved, counted by reason: one that
            ended at a stub (such as ``not_in_file``), or one dropped because
            the node it names has a label its type cannot end at
            (``wrong_label``).
    """

    conflicts: list[Conflict] = msgspec.field(default_factory=list)
    references: int = 0
    resolved: int = 0
    unresolved: dict[str, int] = msgspec.field(default_factory=dict)


def language_tag(value: str | None) -> str | None:
    """Return a source's language as the IR holds it: a language tag, or None.

    ``en_US``, which DDI files sometimes hold although ``xs:language`` does
    not allow it, becomes ``en-US``. An empty value, as in ``xml:lang=""``,
    one longer than 255 characters, and one that is still no language tag,
    are no language.

    Args:
        value: The language the source gives, if any.

    Returns:
        The tag, or None.
    """
    tag = (value or "").strip()
    if len(tag) > _LONGEST_LANGUAGE_TAG:
        return None
    tag = tag.replace("_", "-")
    return tag if LANGUAGE_TAG.fullmatch(tag) else None


def translation_names(name: str) -> tuple[str, str]:
    """Return the names of the two lists that keep a text property's other languages.

    >>> translation_names("label")
    ('label_translations', 'label_translation_langs')
    """
    return name + TRANSLATIONS_SUFFIX, name + TRANSLATION_LANGS_SUFFIX


def language_order(text: Text) -> tuple[bool, str]:
    """Return the sort key of a text among the texts of one property.

    The text with no language comes first, then the others by tag, without
    regard to case: RDF stores may keep a tag in lower case.
    """
    return text.lang is not None, (text.lang or "").lower()


def one_per_language(texts: Iterable[Text]) -> list[Text]:
    """Return the first text of each language, the primary one first.

    Two tags that differ only in case are one language. The result is
    sorted by :func:`language_order`.

    Args:
        texts: The texts, in document order.

    Returns:
        One text per language, the primary first.
    """
    kept: dict[str | None, Text] = {}
    for text in texts:
        kept.setdefault(None if text.lang is None else text.lang.lower(), text)
    return sorted(kept.values(), key=language_order)


def split_texts(name: str, texts: Iterable[Text]) -> dict[str, Value]:
    """Return a text property and its translations, as a frontend writes them.

    >>> found = split_texts("label", [Text("Oui", "fr"), Text("Yes", "en")])
    >>> found["label"], found["label_translations"], found["label_translation_langs"]
    (Text(value='Yes', lang='en'), ['Oui'], ['fr'])

    Args:
        name: The text property.
        texts: Its texts, in document order.

    Returns:
        ``name`` and its primary text, and the two lists of the other
        languages when there are some (see :func:`one_per_language`); empty
        when there is no text.
    """
    found = one_per_language(texts)
    if not found:
        return {}
    properties: dict[str, Value] = {name: found[0]}
    if len(found) > 1:
        values, langs = translation_names(name)
        properties[values] = [text.value for text in found[1:]]
        properties[langs] = [text.lang or "" for text in found[1:]]
    return properties


def joined_texts(properties: Mapping[str, Value], name: str) -> list[Text]:
    """Return a text property's texts: the primary one, then its translations.

    Args:
        properties: A node's properties.
        name: The text property.

    Returns:
        The texts, the primary first; empty when the node has no ``name``.

    Raises:
        ValueError: If the translations do not follow the rules in this
            module: lists of strings that pair up, with tags that are
            language tags, sorted after the primary text's language, each
            language once; and no translation without the text itself.
    """
    values_name, langs_name = translation_names(name)
    primary = properties.get(name)
    values = properties.get(values_name, [])
    langs = properties.get(langs_name, [])
    if primary is None:
        if values or langs:
            raise ValueError(f"{values_name} and {langs_name} without {name}")
        return []
    if not isinstance(primary, Text):
        raise ValueError(f"{name} is {primary!r}, not a Text")
    if not isinstance(values, list) or not isinstance(langs, list) or len(values) != len(langs):
        raise ValueError(f"{values_name} and {langs_name} do not pair up")
    texts = [primary]
    for value, lang in zip(values, langs, strict=True):
        if not isinstance(value, str) or not isinstance(lang, str):
            raise ValueError(f"{values_name} and {langs_name} hold strings only")
        if not LANGUAGE_TAG.fullmatch(lang):
            raise ValueError(f"{langs_name} holds {lang!r}, which is no language tag")
        texts.append(Text(value, lang))
    keys = [language_order(text) for text in texts]
    if any(earlier >= later for earlier, later in itertools.pairwise(keys)):
        raise ValueError(
            f"{name} and its translations are not one text per language, "
            "the primary first and the others sorted by tag"
        )
    return texts


def user_id_properties(pairs: Iterable[tuple[str, str]]) -> dict[str, Value]:
    """Return ``user_ids`` and ``user_id_types`` for some user IDs.

    Args:
        pairs: Each user ID as ``(type, value)``, the type ``""`` when it
            has none.

    Returns:
        The two lists, in step, sorted by type then value, each pair once;
        empty when there is no pair.
    """
    found = sorted(set(pairs))
    if not found:
        return {}
    return {USER_IDS: [value for _type, value in found], USER_ID_TYPES: [t for t, _ in found]}


def user_id_pairs(properties: Mapping[str, Value]) -> list[tuple[str, str]]:
    """Return a node's user IDs as ``(type, value)`` pairs, as :func:`user_id_properties` made them.

    Args:
        properties: The node's properties.

    Returns:
        The pairs, sorted; empty when the node has no user ID.

    Raises:
        ValueError: If one list comes without the other, the two do not
            pair up, an item is not a string, a value is empty, or the
            pairs are not sorted and distinct.
    """
    values, types = properties.get(USER_IDS), properties.get(USER_ID_TYPES)
    if values is None and types is None:
        return []
    if not isinstance(values, list) or not isinstance(types, list) or len(values) != len(types):
        raise ValueError(f"{USER_IDS} and {USER_ID_TYPES} do not pair up")
    pairs: list[tuple[str, str]] = []
    for type_, value in zip(types, values, strict=True):
        if not isinstance(type_, str) or not isinstance(value, str) or not value:
            raise ValueError(f"{USER_IDS} holds non-empty strings and {USER_ID_TYPES} strings")
        pairs.append((type_, value))
    if any(earlier >= later for earlier, later in itertools.pairwise(pairs)):
        raise ValueError("the user IDs are not sorted by type, then value, each once")
    return pairs


__all__ = [
    "DATASET_LOCAL_ID",
    "LANGUAGE_TAG",
    "TRANSLATIONS_SUFFIX",
    "TRANSLATION_LANGS_SUFFIX",
    "USER_IDS",
    "USER_ID_TYPES",
    "Conflict",
    "GraphChunk",
    "Node",
    "ParseReport",
    "Provenance",
    "Relationship",
    "Scalar",
    "Text",
    "Value",
    "joined_texts",
    "language_order",
    "language_tag",
    "one_per_language",
    "split_texts",
    "translation_names",
    "user_id_pairs",
    "user_id_properties",
]
