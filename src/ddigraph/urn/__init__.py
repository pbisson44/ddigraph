"""Identity for every node ddigraph writes.

A node has exactly one identity, of one of three kinds:

* :class:`Urn` -- a DDI URN: agency, ID and version. DDI-L fragments, and
  DDI-CDI objects that carry a ``ddiIdentifier``, have one.
* :class:`Scoped` -- an ID that is unique only inside one dataset, such as a
  Codebook ``ID`` attribute. The same ID in two datasets is two nodes.
* :class:`Derived` -- an element with no ID of its own, named by its parent,
  its role under that parent, a hash of its content, and an ordinal that
  counts identical siblings only. Inserting an unrelated element therefore
  changes no other key.

Each identity has one text form (:func:`text`), and :func:`parse` reverses
it. Every component is percent-encoded, so two different identities never
share a text form. A node's :func:`key` is BLAKE3-128 of that text, written
as 32 lowercase hex characters. :data:`KEY_SCHEME` names this scheme; it is
stored on Dataset nodes and in store manifests, so changing it is an
explicit migration.
"""

from __future__ import annotations

import re
from urllib.parse import quote, unquote_to_bytes

import blake3
import msgspec

#: The name of the key scheme: BLAKE3, 128 bits, text form version 1.
KEY_SCHEME = "b3-128/1"


class Urn(msgspec.Struct, frozen=True, tag="urn"):
    """A DDI URN: ``urn:ddi:{agency}:{id}:{version}``.

    Attributes:
        agency: The maintaining agency, such as ``int.example``.
        id: The object's ID within the agency.
        version: The object's version, as written in the source.
    """

    agency: str
    id: str
    version: str


class Scoped(msgspec.Struct, frozen=True, tag="scoped"):
    """An ID unique within one dataset: ``urn:ddigraph:scoped:{dataset}:{local_id}``.

    Attributes:
        dataset: The dataset ID the load was given.
        local_id: The element's ID in its source file.
    """

    dataset: str
    local_id: str


class Derived(msgspec.Struct, frozen=True, tag="derived"):
    """An element without an ID of its own.

    Its text form is
    ``urn:ddigraph:derived:{parent_key}:{role}:{content_hash}:{ordinal}``.

    Attributes:
        parent_key: The :func:`key` of the element's parent node.
        role: The element's role under its parent, such as ``universe``.
        content_hash: :func:`content_hash` of the element's own properties.
        ordinal: Counts siblings with the same parent, role and content,
            from 0, in document order. It is below ``2**64``, so
            MessagePack can hold it.
    """

    parent_key: str
    role: str
    content_hash: str
    ordinal: int = 0


#: Any of the three identity kinds. Each is tagged, so a msgpack or JSON
#: encoding decodes back to the right one.
type Identity = Urn | Scoped | Derived


#: A canonical ordinal: a decimal integer with no sign and no leading zero.
_ORDINAL = re.compile(r"0|[1-9][0-9]*")
#: Ordinals are unsigned 64-bit integers.
_ORDINAL_LIMIT = 2**64


def _encode(component: str) -> str:
    """Percent-encode one component, refusing an empty one."""
    if not component:
        raise ValueError("An identity component cannot be empty")
    return quote(component, safe="")


def _decode(component: str) -> str:
    """Reverse :func:`_encode`, refusing any form it would not write."""
    try:
        value = unquote_to_bytes(component).decode("utf-8")
    except UnicodeError:
        raise ValueError(f"Not a percent-encoded UTF-8 component: {component!r}") from None
    if not value or quote(value, safe="") != component:
        raise ValueError(f"Not a component this scheme writes: {component!r}")
    return value


def text(identity: Identity) -> str:
    """Return the identity's text form.

    Each component is percent-encoded: every character outside
    ``A-Z a-z 0-9 - . _ ~`` becomes ``%XX`` per UTF-8 byte, ``:`` included,
    with uppercase hex digits. A :class:`Derived` ordinal is written in
    decimal.

    Args:
        identity: The identity to write.

    Returns:
        The text form, which :func:`parse` reads back.

    Raises:
        ValueError: If a component is empty or not encodable as UTF-8, or
            an ordinal is not an integer from 0 to ``2**64 - 1``.
        TypeError: If ``identity`` is not one of the three kinds.
    """
    match identity:
        case Urn(agency, id_, version):
            return f"urn:ddi:{_encode(agency)}:{_encode(id_)}:{_encode(version)}"
        case Scoped(dataset, local_id):
            return f"urn:ddigraph:scoped:{_encode(dataset)}:{_encode(local_id)}"
        case Derived(parent_key, role, hash_, ordinal):
            if isinstance(ordinal, bool) or not isinstance(ordinal, int):
                raise ValueError(f"An ordinal must be an integer: {ordinal!r}")
            if not 0 <= ordinal < _ORDINAL_LIMIT:
                raise ValueError(f"An ordinal must be from 0 to 2**64 - 1: {ordinal}")
            return (
                f"urn:ddigraph:derived:{_encode(parent_key)}:{_encode(role)}:"
                f"{_encode(hash_)}:{ordinal}"
            )
    raise TypeError(f"Not an identity: {identity!r}")


def parse(value: str) -> Identity:
    """Read an identity from its text form.

    Args:
        value: A string :func:`text` produced.

    Returns:
        The identity, equal to the one that produced ``value``.

    Raises:
        ValueError: If ``value`` is not a text form this scheme writes: a
            wrong prefix or number of components, an empty component, a
            bad, lowercase or unnecessary escape, or an ordinal that is not
            a decimal integer from 0 to ``2**64 - 1`` without leading zeros.
    """
    parts = value.split(":")
    match parts:
        case ["urn", "ddi", agency, id_, version]:
            return Urn(_decode(agency), _decode(id_), _decode(version))
        case ["urn", "ddigraph", "scoped", dataset, local_id]:
            return Scoped(_decode(dataset), _decode(local_id))
        case ["urn", "ddigraph", "derived", parent_key, role, hash_, ordinal]:
            # 2**64 - 1 has 20 digits; checking the length first keeps int() cheap.
            if (
                len(ordinal) > 20
                or not _ORDINAL.fullmatch(ordinal)
                or int(ordinal) >= _ORDINAL_LIMIT
            ):
                raise ValueError(f"Not an ordinal this scheme writes: {ordinal!r}")
            return Derived(_decode(parent_key), _decode(role), _decode(hash_), int(ordinal))
    raise ValueError(f"Not an identity text form: {value!r}")


def key(identity: Identity) -> str:
    """Return the node key: BLAKE3-128 of :func:`text`, as 32 hex characters.

    Args:
        identity: The identity to key.

    Returns:
        The key.

    Raises:
        ValueError: If :func:`text` refuses the identity.
    """
    return _hash128(text(identity).encode("utf-8"))


def _hash128(data: bytes) -> str:
    """Return BLAKE3 of ``data``, 128 bits, as 32 lowercase hex characters."""
    return blake3.blake3(data).hexdigest(length=16)


def content_hash(properties: msgspec.Struct | dict[str, object]) -> str:
    """Return a stable hash of an element's own content, for :class:`Derived`.

    The hash covers the properties in a canonical encoding, so it does not
    depend on attribute order. The encoding is MessagePack, as
    ``msgspec.msgpack.encode(mapping, order="sorted")`` writes it:

    * The properties are one map. A Struct gives its fields, without its
      tag.
    * A property whose value is ``None`` or an empty list is dropped, so
      an absent value and a missing one hash alike.
    * Map keys are sorted by code point, which is UTF-8 byte order.
    * A :class:`ddigraph.ir.model.Text` is a map ``{"lang": ..., "value":
      ...}``, ``lang`` nil when the text has none. No other property value
      is a map, so a ``Text`` never encodes like a string or a list.
    * A list keeps its order. Integers take their smallest MessagePack
      form; floats are always float64.

    Args:
        properties: The element's properties.

    Returns:
        BLAKE3-128 of the canonical encoding, as 32 hex characters.

    Raises:
        OverflowError: If an integer is outside MessagePack's 64-bit range.
        TypeError: If a value has no MessagePack encoding.
    """
    if isinstance(properties, msgspec.Struct):
        properties = msgspec.structs.asdict(properties)
    kept = {name: value for name, value in properties.items() if value is not None and value != []}
    return _hash128(msgspec.msgpack.encode(kept, order="sorted"))


def version_key(version: str) -> tuple[tuple[int, int, str], ...]:
    """Return a sort key that orders DDI versions by value.

    The version splits on ``.`` and ``-``. A part of ASCII digits, without
    its leading zeros, becomes ``(0, len(digits), digits)``: a longer
    number is larger, and numbers of one length compare digit by digit.
    Any other part becomes ``(1, 0, part)`` and compares by code point.
    So ``1.10.0`` sorts after ``1.9.0`` and, at the same position, a
    numeric part sorts before a text part. No part is converted to an
    integer, so a part of any length compares, in linear time. The order
    is total: any two versions compare. Versions that differ only in
    separators or leading zeros (``1.0``, ``1-0``, ``1.00``) get equal
    keys; break such ties on the string itself where they matter.

    Args:
        version: A version string, such as ``1.0.0``.

    Returns:
        A tuple that sorts as the versions do.
    """
    parts = []
    for part in re.split(r"[.-]", version):
        if part.isascii() and part.isdigit():
            digits = part.lstrip("0")
            parts.append((0, len(digits), digits))
        else:
            parts.append((1, 0, part))
    return tuple(parts)


__all__ = [
    "KEY_SCHEME",
    "Derived",
    "Identity",
    "Scoped",
    "Urn",
    "content_hash",
    "key",
    "parse",
    "text",
    "version_key",
]
