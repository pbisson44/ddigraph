"""Provenance completeness: every node has source and flavor, and a line wherever lxml gives one.

lxml gives a line for each element it reads, so every node but the Dataset
node, which stands for the file and no element in it, has the line where an
element of the file starts: its own, or for a stub, the reference's. A
Codebook element with an ``ID`` must be at the line its node gives.
"""

from __future__ import annotations

from pathlib import Path

from corpus import PROFILES, Document, documents, fixtures, flavor_of, read, written
from hypothesis import given, settings
from lxml import etree

from ddigraph import urn


def _check(path: Path, flavor: str) -> None:
    chunks, _report = read(path)
    root = etree.parse(str(path)).getroot()
    starts = {elem.sourceline for elem in root.iter(etree.Element)}
    ids: dict[str, int] = {}  # the first element with each ID, the one its node is kept from
    for elem in root.iter(etree.Element):
        local_id = elem.get("ID")
        if local_id is not None and elem.sourceline is not None:
            ids.setdefault(local_id, elem.sourceline)

    for node in (node for chunk in chunks for node in chunk.nodes):
        where = f"{node.label} {urn.text(node.identity)}"
        assert node.provenance is not None, where
        assert (node.provenance.source, node.provenance.flavor) == (path.as_posix(), flavor), where
        if node.label == "Dataset":
            assert node.provenance.line is None, where
            continue
        assert node.provenance.line in starts, f"{where}: line {node.provenance.line}"
        identity = node.identity
        if flavor == "codebook" and isinstance(identity, urn.Scoped) and node.unresolved is None:
            assert ids.get(identity.local_id, node.provenance.line) == node.provenance.line, where


@fixtures
def test_every_node_of_a_fixture_says_where_it_came_from(path: Path) -> None:
    _check(path, flavor_of(path))


@PROFILES
def test_every_node_of_a_generated_document_says_where_it_came_from(profile: settings) -> None:
    @profile
    @given(documents)
    def check(document: Document) -> None:
        with written(document.text) as [path]:
            _check(path, document.flavor)

    check()
