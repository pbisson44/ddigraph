"""Tests for ``ddigraph.graph.view``: ``iter_graph`` is a thin wrapper over ``ir.parse``.

What the stream holds is ``ir.parse``'s, and ``tests/test_ir_*.py`` test it.
These check what the wrapper adds: a default dataset ID for every flavor,
the readable-path check, and each argument passed on.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import msgspec
import pytest

import ddigraph
from ddigraph import ir
from ddigraph.graph import view
from ddigraph.graph.view import iter_graph
from ddigraph.ir.model import GraphChunk
from ddigraph.utils.parsing import XMLLimitError

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CDI = FIXTURES / "cdi_sample.xml"
ALL = [CODEBOOK, LIFECYCLE, CDI]


def _dataset(chunks: list[GraphChunk]) -> str:
    """Return the dataset ID the stream's first node, its Dataset node, names."""
    first = chunks[0].nodes[0]
    assert first.label == "Dataset"
    return str(first.properties["dataset_id"])


def _encoded(chunks: list[GraphChunk]) -> bytes:
    return msgspec.msgpack.encode(chunks)


def test_the_package_graph_chunk_is_the_irs() -> None:
    assert ddigraph.GraphChunk is GraphChunk is view.GraphChunk


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.stem)
def test_iter_graph_is_ir_parse_with_the_file_name_as_dataset(path: Path) -> None:
    """Every flavor, Codebook included, defaults to the file name."""
    chunks = list(iter_graph(path, chunk_size=3))

    assert _dataset(chunks) == path.stem
    assert _encoded(chunks) == _encoded(list(ir.parse(path, dataset_id=path.stem, chunk_size=3)))


def test_provenance_keeps_the_path_as_given(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(FIXTURES)

    chunks = list(iter_graph("fragment_instance.xml"))

    assert {node.provenance.source for c in chunks for node in c.nodes if node.provenance} == {
        "fragment_instance.xml"
    }


def test_the_default_dataset_id_is_the_one_paths_derives(tmp_path: Path) -> None:
    """``default_dataset_id`` turns spaces into underscores."""
    path = tmp_path / "my survey.xml"
    path.write_bytes(LIFECYCLE.read_bytes())

    assert _dataset(list(iter_graph(path))) == "my_survey"


@pytest.mark.parametrize("path", ALL, ids=lambda p: p.stem)
def test_an_explicit_dataset_id_is_honoured(path: Path) -> None:
    assert _dataset(list(iter_graph(path, dataset_id="custom"))) == "custom"


def test_arguments_reach_ir_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def parse(path: Path, **kwargs: Any) -> list[GraphChunk]:
        seen.update(path=path, **kwargs)
        return []

    monkeypatch.setattr(ir, "parse", parse)
    iter_graph(
        CODEBOOK,
        flavor="codebook",
        dataset_id="d",
        dataset_name="A survey",
        chunk_size=7,
        recover=False,
        huge_tree=True,
        resolve="latest-declared",
        memory_limit=2**20,
        engine="rust",
    )

    assert seen == {
        "path": CODEBOOK,
        "flavor": "codebook",
        "dataset_id": "d",
        "dataset_name": "A survey",
        "chunk_size": 7,
        "recover": False,
        "huge_tree": True,
        "resolve": "latest-declared",
        "memory_limit": 2**20,
        "engine": "rust",
    }


def test_the_flavor_is_detected_when_not_given(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    monkeypatch.setattr(ir, "parse", lambda path, **kwargs: seen.update(kwargs) or [])

    iter_graph(CDI)

    assert seen["flavor"] == "cdi"


def test_a_forced_unknown_flavor_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown flavor 'sdmx'"):
        iter_graph(LIFECYCLE, flavor="sdmx")


def test_a_missing_path_is_rejected(tmp_path: Path) -> None:
    """The path is checked before any parsing work."""
    with pytest.raises(ValueError, match="readable file"):
        iter_graph(tmp_path / "nope.xml")


def test_huge_tree_lifts_the_size_limit(tmp_path: Path) -> None:
    path = tmp_path / "huge.xml"
    path.write_text(
        '<Wrapper xmlns="http://ddi-cdi/1.0"><Concept>'
        "<Identifier><StringValue>c1</StringValue></Identifier>"
        f"<Description>{'a' * (11 * 1024 * 1024)}</Description></Concept></Wrapper>",
        encoding="utf-8",
    )

    with pytest.raises(XMLLimitError):
        list(iter_graph(path))
    assert sum(len(chunk.nodes) for chunk in iter_graph(path, huge_tree=True)) == 2
