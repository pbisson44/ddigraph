"""Merkle buckets: a graph cut by key into 4,096 hashed buckets.

Bucket ``p``, one of the 4,096 three-digit hex prefixes from ``000`` to
``fff``, holds the nodes whose key starts with ``p`` and the relationships
whose ``start`` does. Its hash is the SHA-256, in hex, of its rows as a
store segment holds them: the nodes in key order, then the relationships
in identity order, each row as ``msgspec`` encodes it in MessagePack, with
its property names sorted, prefixed by its 8-byte little-endian length. An
empty bucket's hash is the SHA-256 of nothing. The root is the SHA-256 of
the 4,096 bucket digests, 32 bytes each, in bucket order.

Two graphs with equal bucket hashes hold the same rows there, so a diff, or
a repair, reads only the buckets whose hashes differ. Every node key is 32
hex digits (:func:`ddigraph.urn.key`), so the keys spread evenly over the
buckets.
"""

from __future__ import annotations

import hashlib
import struct
from collections.abc import Iterable, Sequence
from typing import Any

import msgspec

from ddigraph.ir.model import Node, Relationship

#: How many buckets a graph has.
BUCKETS = 4096

#: Each bucket's key prefix, in bucket order.
PREFIXES: tuple[str, ...] = tuple(f"{number:03x}" for number in range(BUCKETS))

#: The hash of an empty bucket: the SHA-256 of nothing.
EMPTY = hashlib.sha256().hexdigest()

#: Prefix -> its bucket's number.
_NUMBERS = {prefix: number for number, prefix in enumerate(PREFIXES)}

#: Each row is prefixed by its length.
_LENGTH = struct.Struct("<Q")

_encode = msgspec.msgpack.Encoder().encode


def bucket(key: str) -> int:
    """Return the number of the bucket a node key, or a relationship's start, falls in.

    Args:
        key: The key.

    Returns:
        Its bucket's number, from 0 to 4,095.

    Raises:
        ValueError: If the key does not start with three lower-case hex
            digits, as every key :func:`ddigraph.urn.key` makes does.
    """
    number = _NUMBERS.get(key[:3])
    if number is None:
        raise ValueError(f"{key!r} is no node key: a key starts with three lower-case hex digits")
    return number


def digests() -> list[Any]:
    """Return 4,096 empty SHA-256 objects, one per bucket, for :func:`add` to fill."""
    return [hashlib.sha256() for _ in range(BUCKETS)]


def add(found: list[Any], key: str, data: bytes) -> None:
    """Add one row's bytes, length first, to its bucket's digest.

    Args:
        found: The digests, from :func:`digests`.
        key: The row's node key, or its start.
        data: The row as the segment holds it.

    Raises:
        ValueError: If the key is no node key (:func:`bucket`).
    """
    digest = found[bucket(key)]
    digest.update(_LENGTH.pack(len(data)))
    digest.update(data)


def bucket_hash(nodes: Iterable[Node], relationships: Iterable[Relationship]) -> str:
    """Return the hash of one bucket's rows, as a store writes and hashes them.

    Args:
        nodes: The bucket's nodes, in any order.
        relationships: The bucket's relationships, in any order.

    Returns:
        The SHA-256 of the rows, in hex.
    """
    digest = hashlib.sha256()
    rows: list[Node | Relationship] = [
        *sorted(nodes, key=lambda node: node.key),
        *sorted(relationships, key=_edge_order),
    ]
    for row in rows:
        data = encoded(row)
        digest.update(_LENGTH.pack(len(data)))
        digest.update(data)
    return digest.hexdigest()


def encoded(row: Node | Relationship) -> bytes:
    """Return a row's bytes as a store segment holds them: its property names sorted.

    Two rows are the same row of a store when these bytes are, so ``1``,
    ``1.0`` and ``True`` differ, as they do in Neo4j.
    """
    return _encode(msgspec.structs.replace(row, properties=dict(sorted(row.properties.items()))))


def root(hashes: Sequence[str]) -> str:
    """Return the root of a graph's 4,096 bucket hashes.

    Args:
        hashes: The bucket hashes, in hex, in bucket order.

    Returns:
        The SHA-256, in hex, of the hashes' 32-byte digests in order.
    """
    return hashlib.sha256(b"".join(bytes.fromhex(found) for found in hashes)).hexdigest()


def _edge_order(rel: Relationship) -> tuple[str, str, str, bool, int]:
    """Sort key for relationships: an unordered edge before its ordered ones."""
    return (rel.start, rel.type, rel.end, rel.ordinal is not None, rel.ordinal or 0)


__all__ = [
    "BUCKETS",
    "EMPTY",
    "PREFIXES",
    "add",
    "bucket",
    "bucket_hash",
    "digests",
    "encoded",
    "root",
]
