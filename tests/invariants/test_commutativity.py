"""Commutativity: loading A then B gives the same graph as loading B then A.

The graph is what a lens reads back: everything, and each dataset alone.
Two files that hold one node with different properties are the exception,
by design: the last write sets a node's properties (rule 3 of
:mod:`ddigraph.lens.memory`). So a generated pair agrees on what it shares:
B is A again under another dataset, which shares every DDI-L and DDI-CDI
node, or another document that agrees with A on each node they share. Every
pair of fixtures goes through the reference lens. The fixtures share no
node, so documents that share DDI-L and DDI-CDI nodes with them, or fill in
each other's stubs, go through every in-memory lens too. All of them go
through Neo4j when ``DOCS_NEO4J_URI`` names a server it may empty.
"""

from __future__ import annotations

import importlib
import itertools
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from corpus import (
    FIXTURES,
    PROFILES,
    Document,
    agree,
    documents,
    emptied,
    live_driver,
    needs_neo4j,
    read,
    written,
)
from hypothesis import assume, given, settings, strategies as st
from neo4j import Driver
from test_lens_memory import CDI_REFERRING, CDI_SHARING, SHARING

from ddigraph.conform import Canonical, _installed, canonical, diff
from ddigraph.ir.model import GraphChunk
from ddigraph.lens import Lens
from ddigraph.lens.memory import MemoryLens

#: A dataset: its ID and its stream.
type _Dataset = tuple[str, list[GraphChunk]]

#: Documents that share nodes with ``fragment_instance.xml``, or with each other.
_SHARING = {"sharing": SHARING, "cdi_sharing": CDI_SHARING, "cdi_referring": CDI_REFERRING}
#: The pairs that share nodes and agree on them; ``cdi_sharing`` gives
#: ``fragment_instance.xml``'s Category other properties, so it is not paired with it.
_SHARED_PAIRS = [
    ("fragment_instance.xml", "sharing"),
    ("fragment_instance.xml", "cdi_referring"),
    ("cdi_sharing", "cdi_referring"),
]
#: Those, and every pair of fixtures, which share no node.
_PAIRS = [*itertools.combinations([path.name for path in FIXTURES], 2), *_SHARED_PAIRS]


def _in_memory_lenses() -> dict[str, Callable[[], Lens]]:
    """Return a maker for each in-memory lens whose extra is installed."""
    makers: dict[str, Callable[[], Lens]] = {"memory": MemoryLens}
    lenses = (
        ("networkx", "NetworkXLens"),
        ("pandas", "PandasLens"),
        ("rdf", "RDFLens"),
        ("oxigraph", "OxigraphLens"),
    )
    for name, cls in lenses:
        # A lens module imports its library only when a lens is made.
        if _installed(name):
            makers[name] = getattr(importlib.import_module(f"ddigraph.lens.{name}"), cls)
    return makers


_LENSES = _in_memory_lenses()


def _graph(lens: Lens, first: _Dataset, second: _Dataset) -> list[Canonical]:
    """Write two datasets in order, and read back everything, then ``first``, then ``second``."""
    for dataset_id, chunks in (first, second):
        lens.write(chunks, dataset_id=dataset_id)
    return [canonical(lens.read(dataset_id=name)) for name in (None, first[0], second[0])]


def _check(make: Callable[[], Lens], a: _Dataset, b: _Dataset) -> None:
    whole, of_a, of_b = _graph(make(), a, b)
    other_whole, other_b, other_a = _graph(make(), b, a)
    for what, expected, actual in (
        ("everything", whole, other_whole),
        (a[0], of_a, other_a),
        (b[0], of_b, other_b),
    ):
        differences = diff(expected, actual)
        assert not differences, f"{what}: {differences[:5]}"


def _dataset(path: Path) -> _Dataset:
    return path.stem, read(path)[0]


@pytest.fixture(scope="module")
def datasets(tmp_path_factory: pytest.TempPathFactory) -> dict[str, _Dataset]:
    """Each fixture's dataset, and each sharing document's, by name."""
    folder = tmp_path_factory.mktemp("sharing")
    found = {path.name: _dataset(path) for path in FIXTURES}
    for name, text in _SHARING.items():
        path = folder / f"{name}.xml"
        path.write_text(text, encoding="utf-8")
        found[name] = _dataset(path)
    return found


#: Every pair through the reference lens, and the pairs that share nodes through every lens.
_CASES = [
    *((first, second, "memory") for first, second in _PAIRS),
    *(
        (first, second, lens)
        for first, second in _SHARED_PAIRS
        for lens in _LENSES
        if lens != "memory"
    ),
]


@pytest.mark.parametrize(("first", "second", "lens"), _CASES)
def test_two_files_load_in_either_order_to_one_graph(
    first: str, second: str, lens: str, datasets: dict[str, _Dataset]
) -> None:
    assert agree(datasets[first][1], datasets[second][1])
    _check(_LENSES[lens], datasets[first], datasets[second])


@PROFILES
def test_two_generated_documents_load_in_either_order_to_one_graph(profile: settings) -> None:
    @profile
    @given(documents, st.none() | documents)
    def check(document: Document, other: Document | None) -> None:
        with written(document.text, (other or document).text) as [path_a, path_b]:
            a, b = _dataset(path_a), _dataset(path_b)
        assume(agree(a[1], b[1]))
        _check(MemoryLens, a, b)

    check()


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    with live_driver() as driver:
        yield driver


@pytest.mark.live
@needs_neo4j
@pytest.mark.parametrize(("first", "second"), _PAIRS)
def test_two_files_load_into_neo4j_in_either_order_to_one_graph(
    first: str, second: str, datasets: dict[str, _Dataset], driver: Driver
) -> None:
    from ddigraph.lens.neo4j import Neo4jLens

    _check(lambda: Neo4jLens(emptied(driver)), datasets[first], datasets[second])
