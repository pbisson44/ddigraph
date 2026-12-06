"""Serialisation fixpoint: IR to MessagePack to IR, and to JSON to IR, is equal.

Equal means equal values of equal types, so :func:`ddigraph.conform.diff`
finds nothing, and the decoded stream encodes to the same bytes again. The
report the frontend fills in makes the same round trips.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import msgspec
import pytest
from corpus import PROFILES, Document, documents, fixtures, read, written
from hypothesis import given, settings

from ddigraph.conform import canonical, diff
from ddigraph.ir.model import GraphChunk, ParseReport

type _Codec = tuple[
    Callable[[object], bytes], Callable[[bytes], tuple[list[GraphChunk], ParseReport]]
]

_CODECS: dict[str, _Codec] = {
    "msgpack": (
        msgspec.msgpack.encode,
        msgspec.msgpack.Decoder(tuple[list[GraphChunk], ParseReport]).decode,
    ),
    "json": (
        msgspec.json.encode,
        msgspec.json.Decoder(tuple[list[GraphChunk], ParseReport]).decode,
    ),
}
codecs = pytest.mark.parametrize("codec", _CODECS)


def _check(path: Path, codec: str) -> None:
    encode, decode = _CODECS[codec]
    chunks, report = read(path)
    data = encode((chunks, report))

    back, back_report = decode(data)

    assert diff(canonical(chunks), canonical(back)) == []
    assert (back, back_report) == (chunks, report)
    assert encode((back, back_report)) == data


@fixtures
@codecs
def test_a_fixture_makes_the_round_trip(path: Path, codec: str) -> None:
    _check(path, codec)


@PROFILES
@codecs
def test_a_generated_document_makes_the_round_trip(profile: settings, codec: str) -> None:
    @profile
    @given(documents)
    def check(document: Document) -> None:
        with written(document.text) as [path]:
            _check(path, codec)

    check()
