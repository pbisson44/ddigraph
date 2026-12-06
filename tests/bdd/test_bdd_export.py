"""Steps for features/export.feature."""

from __future__ import annotations

from pathlib import Path

from pytest_bdd import scenarios, then, when

import ddigraph
from ddigraph import ir
from ddigraph.backends import graph_chunks
from ddigraph.exporter import ExportResult
from ddigraph.ir.model import GraphChunk

scenarios("features/export.feature")

DATASET = "survey"


def _graph(chunks: list[GraphChunk]) -> tuple[set[str], set[tuple[str, str, str, int | None]]]:
    """Return the node keys and the relationships' identities of ``chunks``."""
    nodes = {node.key for chunk in chunks for node in chunk.nodes}
    relationships = {
        (rel.start, rel.type, rel.end, rel.ordinal)
        for chunk in chunks
        for rel in chunk.relationships
    }
    return nodes, relationships


@when("I export it to Turtle", target_fixture="exported")
def export_it(ddi_file: Path, tmp_path: Path) -> tuple[ExportResult, Path]:
    destination = tmp_path / "survey.ttl"
    return ddigraph.export(ddi_file, destination, format="turtle", dataset_id=DATASET), destination


@then("the export counts as many nodes and relationships as the parse makes")
def export_counts(exported: tuple[ExportResult, Path], ddi_file: Path) -> None:
    nodes, relationships = _graph(list(ir.parse(ddi_file, dataset_id=DATASET)))
    result, _ = exported
    assert (result.nodes, result.relationships) == (len(nodes), len(relationships))
    assert result.triples, "a Turtle export counts its triples"


@then("reading the Turtle back gives the same nodes and relationships")
def read_back(exported: tuple[ExportResult, Path], ddi_file: Path) -> None:
    _, destination = exported
    assert _graph(list(graph_chunks(destination))) == _graph(
        list(ir.parse(ddi_file, dataset_id=DATASET))
    )
