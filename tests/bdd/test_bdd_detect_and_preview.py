"""Steps for features/detect_and_preview.feature."""

from __future__ import annotations

import re
from pathlib import Path

from pytest_bdd import parsers, scenarios, then, when

import ddigraph
from bdd.bdd_support import Outcome
from ddigraph import ir

scenarios("features/detect_and_preview.feature")


@then(parsers.parse('the flavor is "{flavor}"'))
def the_flavor_is(outcome: Outcome, flavor: str) -> None:
    assert outcome.error is None, outcome.error
    assert outcome.value == flavor


@when("I preview it", target_fixture="preview")
def preview_it(ddi_file: Path) -> str:
    return ddigraph.preview(ddi_file)


@then("the preview reports as many nodes as the parse makes")
def as_many_nodes(preview: str, ddi_file: Path) -> None:
    nodes = sum(len(chunk.nodes) for chunk in ir.parse(ddi_file, dataset_id=ddi_file.stem))
    reported = re.search(r"Nodes: (\d+)", preview)
    assert reported, preview
    assert int(reported.group(1)) == nodes


@then(parsers.parse('the preview lists the node type "{label}" {count:d} times'))
def lists_the_type(preview: str, label: str, count: int) -> None:
    assert re.search(rf"^\s+{re.escape(label)}\s+{count}$", preview, re.MULTILINE), preview
