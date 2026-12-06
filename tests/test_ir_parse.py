"""Tests for ``ddigraph.ir.parse``: it picks the frontend and the dataset ID.

The frontends are replaced by a spy that records what it was called with,
so these tests check the dispatch alone: the flavor, detected or given; the
dataset ID each flavor needs or defaults to; the report; and the errors,
which come when ``parse`` is called, before anything is read.
"""

from __future__ import annotations

import tempfile
from collections.abc import Generator, Iterator
from pathlib import Path
from typing import Any

import pytest

from ddigraph import bench, ir, urn
from ddigraph.ir import _rust, cdi, cdi11, codebook, detect as detection, lifecycle, lifecycle4
from ddigraph.ir.model import GraphChunk, ParseReport, Relationship

FIXTURES = Path(__file__).parent / "fixtures"
FILES = {
    "codebook": FIXTURES / "codebook_sample.xml",
    "lifecycle": FIXTURES / "fragment_instance.xml",
    "cdi": FIXTURES / "cdi_sample.xml",
}
MODULES = {
    "codebook": codebook,
    "lifecycle": lifecycle,
    "cdi": cdi,
    "lifecycle4": lifecycle4,
    "cdi11": cdi11,
}


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, Path, dict[str, Any]]]:
    """Replace each frontend by a spy; each call is ``(flavor, path, keyword arguments)``.

    ``engine="auto"`` reads with them, as without the Rust engine.
    """
    recorded: list[tuple[str, Path, dict[str, Any]]] = []

    def spy(flavor: str) -> Any:
        def chunks(path: Path, **options: Any) -> Iterator[GraphChunk]:
            recorded.append((flavor, path, options))
            return iter([GraphChunk()])

        return chunks

    for flavor, module in MODULES.items():
        monkeypatch.setattr(module, "chunks", spy(flavor))
    monkeypatch.setattr(_rust, "available", lambda: False)
    return recorded


@pytest.mark.parametrize("flavor", ["codebook", "lifecycle", "cdi"])
def test_the_detected_flavor_picks_the_frontend(
    calls: list[tuple[str, Path, dict[str, Any]]], flavor: str
) -> None:
    report = ParseReport()
    stream = ir.parse(FILES[flavor], dataset_id="d", report=report)
    assert list(stream) == [GraphChunk()]
    assert calls == [
        (
            flavor,
            FILES[flavor],
            {
                "dataset_id": "d",
                "dataset_name": None,
                "chunk_size": 200,
                "recover": True,
                "huge_tree": False,
                "resolve": "exact",
                "report": report,
                "memory_limit": 256 * 2**20,
            },
        )
    ]
    assert calls[0][2]["report"] is report


def test_every_option_reaches_the_frontend(calls: list[tuple[str, Path, dict[str, Any]]]) -> None:
    ir.parse(
        str(FILES["lifecycle"]),
        dataset_id="d",
        dataset_name="Name",
        chunk_size=7,
        recover=False,
        huge_tree=True,
        resolve="latest-declared",
        memory_limit=1234,
    )
    ((flavor, path, options),) = calls
    assert (flavor, path) == ("lifecycle", FILES["lifecycle"])
    assert {key: options[key] for key in options if key != "report"} == {
        "dataset_id": "d",
        "dataset_name": "Name",
        "chunk_size": 7,
        "recover": False,
        "huge_tree": True,
        "resolve": "latest-declared",
        "memory_limit": 1234,
    }
    # Without a report, the frontend gets a new one to fill.
    assert options["report"] == ParseReport()


def test_a_given_flavor_is_not_detected(
    calls: list[tuple[str, Path, dict[str, Any]]], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path, *, huge_tree: bool = False) -> str:
        raise AssertionError("detected")

    monkeypatch.setattr(detection, "detect_ddi_format", refuse)
    ir.parse(FILES["cdi"], flavor="lifecycle", dataset_id="d")
    assert calls[0][0] == "lifecycle"


@pytest.mark.parametrize("flavor", detection.EXPERIMENTAL_FLAVORS)
def test_an_experimental_flavor_is_read_only_when_named(
    calls: list[tuple[str, Path, dict[str, Any]]], flavor: str, tmp_path: Path
) -> None:
    ir.parse(FILES["cdi"], flavor=flavor, dataset_id="d")
    assert calls[-1][0] == flavor
    # A DDI-Lifecycle 4.0 root is no flavor detection knows.
    path = tmp_path / "l4.xml"
    path.write_text('<ItemContainer xmlns="ddi:instance:4_0"/>', encoding="utf-8")
    with pytest.raises(ValueError, match="ItemContainer"):
        ir.parse(path, dataset_id="d")


def test_detection_honours_huge_tree(
    calls: list[tuple[str, Path, dict[str, Any]]], monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[bool] = []

    def detect(path: Path, *, huge_tree: bool = False) -> str:
        seen.append(huge_tree)
        return "cdi"

    monkeypatch.setattr(detection, "detect_ddi_format", detect)
    ir.parse(FILES["lifecycle"], huge_tree=True)
    ir.parse(FILES["lifecycle"])
    assert seen == [True, False]
    assert [flavor for flavor, _path, _options in calls] == ["cdi", "cdi"]


@pytest.mark.parametrize("flavor", ["lifecycle", "cdi"])
def test_dataset_id_defaults_to_the_file_name(
    calls: list[tuple[str, Path, dict[str, Any]]], tmp_path: Path, flavor: str
) -> None:
    path = tmp_path / "Labour Force 2024.xml"
    path.write_bytes(FILES[flavor].read_bytes())
    ir.parse(path)
    assert calls[0][2]["dataset_id"] == "Labour_Force_2024"


def test_dataset_id_is_stripped(calls: list[tuple[str, Path, dict[str, Any]]]) -> None:
    ir.parse(FILES["codebook"], dataset_id="  study  ")
    assert calls[0][2]["dataset_id"] == "study"


@pytest.mark.parametrize(
    ("arguments", "match"),
    [
        ({"path": FILES["codebook"]}, r"codebook_sample\.xml: a Codebook file needs a dataset_id"),
        ({"path": FILES["lifecycle"], "dataset_id": "  "}, "dataset_id must be a non-empty"),
        ({"path": FILES["lifecycle"], "flavor": "sdmx"}, "Unknown flavor 'sdmx'"),
        ({"path": FILES["lifecycle"], "resolve": "closest"}, "Unknown resolve 'closest'"),
        ({"path": FILES["lifecycle"], "memory_limit": 0}, "memory_limit must be positive, not 0"),
        ({"path": FIXTURES / "urn_golden.json"}, "has no XML root element"),
    ],
    ids=[
        "codebook without a dataset",
        "empty dataset",
        "flavor",
        "resolve",
        "memory",
        "undetectable",
    ],
)
def test_bad_arguments_are_refused_when_parse_is_called(
    calls: list[tuple[str, Path, dict[str, Any]]], arguments: dict[str, Any], match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        ir.parse(**arguments)
    assert calls == []


def test_parse_reads_a_file_through_its_frontend() -> None:
    """End to end, without the spy: the DDI-L fixture's stream and report."""
    report = ParseReport()
    chunks = list(ir.parse(FILES["lifecycle"], chunk_size=2, report=report))
    dataset = chunks[0].nodes[0]
    assert dataset.identity == urn.Scoped("fragment_instance", ":dataset")
    assert report.references == report.resolved == 5


@pytest.mark.parametrize(
    "name", [*sorted(path.name for path in FIXTURES.glob("*.xml")), *bench.FLAVORS]
)
def test_the_relationships_end_with_the_references_sorted(name: str, tmp_path: Path) -> None:
    """The order the stream's relationships come in, which the docs and the changelog give.

    The links written as they are come first: DDI-L's ``CONTAINS`` and the
    Codebook links to and from the Dataset node. Then come the references
    and the entry points, each once, sorted by start, type, ordinal and end.
    A generated file of each flavor holds some of each.
    """
    path = FIXTURES / name
    if name in bench.FLAVORS:
        path = bench.generate(name, 200, seed=0, path=tmp_path / "generated.xml")
    chunks = list(ir.parse(path, dataset_id="d"))
    dataset = chunks[0].nodes[0]
    assert dataset.provenance is not None
    flavor = dataset.provenance.flavor
    relationships = [rel for chunk in chunks for rel in chunk.relationships]

    def as_they_are(rel: Relationship) -> bool:
        if flavor == "lifecycle":
            return rel.type == "CONTAINS"
        return flavor == "codebook" and dataset.key in (rel.start, rel.end)

    first = [as_they_are(rel) for rel in relationships]
    assert first == sorted(first, reverse=True)
    sorted_part = [
        (rel.start, rel.type, -1 if rel.ordinal is None else rel.ordinal, rel.end)
        for rel in relationships
        if not as_they_are(rel)
    ]
    assert sorted_part == sorted(set(sorted_part))


@pytest.mark.parametrize("name", ["codebook_sample.xml", "fragment_instance.xml", "cdi_sample.xml"])
def test_the_source_has_forward_slashes_on_every_os(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One file gives one graph wherever it is read: Windows paths are not kept as written."""
    monkeypatch.chdir(FIXTURES.parent.parent)
    path = Path("tests") / "fixtures" / name

    sources = {
        node.provenance.source
        for chunk in ir.parse(path, dataset_id="d")
        for node in chunk.nodes
        if node.provenance is not None
    }

    assert sources == {f"tests/fixtures/{name}"}


def _open_handles(path: Path) -> int:
    """Count this process's open file descriptors on ``path``."""
    count = 0
    for fd in Path("/proc/self/fd").iterdir():
        try:
            count += fd.resolve() == path.resolve()
        except OSError:
            continue  # the descriptor of the listing itself
    return count


@pytest.mark.skipif(not Path("/proc/self/fd").is_dir(), reason="counts open files through /proc")
@pytest.mark.parametrize("flavor", sorted(FILES))
def test_the_file_is_closed_when_the_stream_ends(flavor: str) -> None:
    path = FILES[flavor]
    for _ in range(3):
        list(ir.parse(path, dataset_id="d"))
    assert _open_handles(path) == 0

    # The first chunk comes once the whole file is read.
    stream = ir.parse(path, dataset_id="d", chunk_size=1)
    assert isinstance(stream, Generator)
    next(stream)
    assert _open_handles(path) == 0
    stream.close()


@pytest.mark.parametrize("flavor", sorted(FILES))
def test_the_temporary_files_go_when_the_stream_ends_or_is_closed(
    flavor: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    list(ir.parse(FILES[flavor], dataset_id="d", memory_limit=1024))
    assert list(tmp_path.iterdir()) == []

    stream = ir.parse(FILES[flavor], dataset_id="d", chunk_size=1, memory_limit=1024)
    next(stream)
    found = {folder.name.rpartition("-")[0] for folder in tmp_path.iterdir()}
    assert found == {"ddigraph-parse", "ddigraph-sort"}
    stream.close()  # type: ignore[attr-defined]
    assert list(tmp_path.iterdir()) == []
