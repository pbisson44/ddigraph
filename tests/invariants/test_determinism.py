"""Determinism: one file read twice gives the same stream, byte-equal as MessagePack.

Twice means twice in one process, and in two processes with other hash
seeds, so no set or dict order of one interpreter run can reach the stream.
The report the frontend fills in is part of what must be equal.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import msgspec
import pytest
from corpus import FIXTURES, PROFILES, Document, documents, fixtures, read, written
from hypothesis import given, settings

from ddigraph.ir import Resolve

_SRC = Path(__file__).resolve().parents[2] / "src"

# Prints the MessagePack of each file named on the command line, one hex line each.
_PRINT_STREAMS = """
import sys
from pathlib import Path

import msgspec

from ddigraph import ir
from ddigraph.ir.model import ParseReport

for name in sys.argv[1:]:
    path = Path(name)
    report = ParseReport()
    chunks = list(ir.parse(path, dataset_id=path.stem, report=report))
    print(msgspec.msgpack.encode([chunks, report]).hex())
"""


def _bytes(path: Path, resolve: Resolve = "exact") -> bytes:
    """Return a file's stream and report as MessagePack."""
    return msgspec.msgpack.encode(read(path, resolve=resolve))


@fixtures
@pytest.mark.parametrize("resolve", ["exact", "latest-declared"])
def test_a_fixture_read_twice_gives_the_same_bytes(path: Path, resolve: Resolve) -> None:
    assert _bytes(path, resolve) == _bytes(path, resolve)


def test_other_hash_seeds_give_the_same_bytes() -> None:
    expected = [_bytes(path).hex() for path in FIXTURES]
    for seed in ("1", "2"):
        done = subprocess.run(
            [sys.executable, "-c", _PRINT_STREAMS, *map(str, FIXTURES)],
            capture_output=True,
            text=True,
            check=True,
            env={**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(_SRC)},
        )
        assert done.stdout.split() == expected, f"PYTHONHASHSEED={seed}"


@PROFILES
def test_a_generated_document_read_twice_gives_the_same_bytes(profile: settings) -> None:
    @profile
    @given(documents)
    def check(document: Document) -> None:
        with written(document.text) as [path]:
            assert _bytes(path) == _bytes(path)

    check()
