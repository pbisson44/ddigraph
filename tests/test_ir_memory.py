"""The frontends read a file in bounded memory, and the memory limit changes nothing they give.

``ir.parse`` sorts what it reads with ``ddigraph.store.sort.external_sort``,
two sorts at a time, each with its share of ``memory_limit`` up to
``SORT_MEMORY``. A tiny limit spills every sort to disk; the stream and the
report must be the same, byte for byte, as with the default limit, for every
fixture, generated document and resolution mode.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import msgspec
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from ddigraph import ir, testing
from ddigraph.bench import generate
from ddigraph.ir import _stream
from ddigraph.ir.model import ParseReport
from ddigraph.store.sort import external_sort

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.xml"))
RESOLVES = ("exact", "latest-declared", "fail")

#: The loaded Hypothesis profile, or ``ci`` when none is: generated documents are slow.
PROFILE = settings(
    settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci")),
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
)


def _read(path: Path, resolve: str, memory_limit: int) -> bytes:
    """Return the stream and report, or the error and report, as MessagePack."""
    report = ParseReport()
    try:
        stream = list(
            ir.parse(
                path,
                dataset_id="d",
                resolve=resolve,  # type: ignore[arg-type]
                chunk_size=3,
                report=report,
                memory_limit=memory_limit,
            )
        )
    except ValueError as error:
        return msgspec.msgpack.encode((str(error), report))
    return msgspec.msgpack.encode((stream, report))


@pytest.mark.parametrize("resolve", RESOLVES)
@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.name)
def test_a_tiny_memory_limit_gives_a_fixture_the_same_stream(path: Path, resolve: str) -> None:
    assert _read(path, resolve, 1) == _read(path, resolve, 256 * 2**20)


@pytest.mark.parametrize("flavor", ["codebook", "lifecycle", "cdi"])
def test_a_tiny_memory_limit_gives_a_large_file_the_same_stream(
    flavor: str, tmp_path: Path
) -> None:
    """Each sort spills several runs, which the merge reads back."""
    path = generate(flavor, 500, seed=3, path=tmp_path / f"{flavor}.xml")
    for resolve in RESOLVES:
        assert _read(path, resolve, 2**16) == _read(path, resolve, 256 * 2**20)


_DOCUMENTS = st.one_of(
    testing.codebooks().map(lambda text: ("codebook", text)),
    testing.fragment_instances().map(lambda text: ("lifecycle", text)),
    testing.cdi_wrappers().map(lambda text: ("cdi", text)),
)


@PROFILE
@given(document=_DOCUMENTS, resolve=st.sampled_from(RESOLVES))
def test_a_tiny_memory_limit_gives_a_generated_document_the_same_stream(
    tmp_path: Path, document: tuple[str, str], resolve: str
) -> None:
    flavor, text = document
    path = tmp_path / f"{flavor}.xml"
    path.write_text(text, encoding="utf-8")
    assert _read(path, resolve, 1) == _read(path, resolve, 256 * 2**20)


@pytest.fixture
def scratch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Make the parse's temporary folders in a folder of their own."""
    folder = tmp_path / "scratch"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    yield folder


@pytest.mark.parametrize("flavor", ["codebook", "lifecycle", "cdi"])
def test_a_small_limit_spills_to_disk_and_a_small_file_stays_in_memory(
    flavor: str, scratch: Path, tmp_path: Path
) -> None:
    """While the nodes are read back, the spools and the claims' sort are files past a budget."""
    path = generate(flavor, 500, seed=1, path=tmp_path / f"{flavor}.xml")
    stream = ir.parse(path, dataset_id="d", chunk_size=1, memory_limit=2**14)
    next(stream)
    (spools,) = scratch.glob("ddigraph-parse-*")
    assert "read" in {spool.name for spool in spools.iterdir()}
    assert list(scratch.glob("ddigraph-sort-*/run-*"))
    stream.close()  # type: ignore[attr-defined]
    assert list(scratch.iterdir()) == []

    stream = ir.parse(path, dataset_id="d", chunk_size=1)
    next(stream)
    assert list(scratch.iterdir()) == []
    stream.close()  # type: ignore[attr-defined]


def test_each_sort_gets_half_the_limit_up_to_its_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    limits: list[int] = []

    def recording(items: Any, **options: Any) -> Any:
        limits.append(options["memory_limit"])
        return external_sort(items, **options)

    monkeypatch.setattr("ddigraph.ir._stream.external_sort", recording)
    for limit in (1, 2**20, 2**40):
        limits.clear()
        list(ir.parse(FIXTURES[0], dataset_id="d", memory_limit=limit, engine="lxml"))
        assert len(limits) == 5
        assert set(limits) == {max(1, min(limit // _stream.SORTS, _stream.SORT_MEMORY))}
