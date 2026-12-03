"""Chunk-size invariance: every ``chunk_size`` gives the same canonical graph.

The canonical form (:func:`ddigraph.conform.canonical`) is compared as
MessagePack bytes, so values must keep their types too, and the report the
frontend fills in must be the same.
"""

from __future__ import annotations

import sys
from pathlib import Path

import msgspec
import pytest
from corpus import PROFILES, Document, documents, fixtures, read, written
from hypothesis import given, settings, strategies as st

from ddigraph.conform import canonical


def _graph(path: Path, chunk_size: int) -> bytes:
    """Return a file's canonical graph and report at one chunk size, as MessagePack."""
    chunks, report = read(path, chunk_size=chunk_size)
    assert all(len(chunk.nodes) <= chunk_size for chunk in chunks)
    return msgspec.msgpack.encode((canonical(chunks), report))


@fixtures
@pytest.mark.parametrize("chunk_size", [1, 2, 3, 7])
def test_a_fixture_gives_one_graph_at_every_chunk_size(path: Path, chunk_size: int) -> None:
    assert _graph(path, chunk_size) == _graph(path, sys.maxsize)


@PROFILES
def test_a_generated_document_gives_one_graph_at_every_chunk_size(profile: settings) -> None:
    @profile
    @given(documents, st.integers(1, 12))
    def check(document: Document, chunk_size: int) -> None:
        with written(document.text) as [path]:
            assert _graph(path, chunk_size) == _graph(path, sys.maxsize)

    check()
