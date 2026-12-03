"""Order invariance: reordering sibling elements that have IDs changes no key.

An element with an ID has a key of its own (Scoped or Urn), and an element
without one has a Derived key whose ordinal counts only the identical
siblings read before it (same parent, role and content), so moving the
elements with IDs past their other siblings moves no ordinal either, and
neither does moving one without an ID past siblings that are not identical
to it. What has an ID: a Codebook element with an ``ID`` attribute, a DDI-L
``Fragment`` or an element with an ``ID`` or ``URN`` of its own, and a
DDI-CDI object with an ``identifier``. Only Codebook elements get Derived
keys.
"""

from __future__ import annotations

import itertools
import random
from collections.abc import Callable
from pathlib import Path

from corpus import PROFILES, Document, documents, fixtures, flavor_of, written
from hypothesis import given, settings, strategies as st
from lxml import etree

from ddigraph import ir

#: An element's children in their new order, given those with IDs and the others.
type _Order = Callable[[list[etree._Element], list[etree._Element]], list[etree._Element]]


def _local(elem: etree._Element) -> str:
    return str(etree.QName(elem).localname)


def _has_id(elem: etree._Element, flavor: str) -> bool:
    if not isinstance(elem.tag, str):
        return False
    if flavor == "codebook":
        return elem.get("ID") is not None
    children = {_local(child) for child in elem if isinstance(child.tag, str)}
    if flavor == "lifecycle":
        return _local(elem) == "Fragment" or (
            not _local(elem).endswith("Reference") and bool(children & {"ID", "URN"})
        )
    return bool(children & {"identifier", "Identifier"})


def _serialised(root: etree._Element) -> bytes:
    return bytes(etree.tostring(root, xml_declaration=True, encoding="UTF-8"))


def _reordered(text: bytes, flavor: str, order: _Order) -> bytes:
    """Return the document with each element's children put in ``order``."""
    root = etree.fromstring(text)
    for elem in list(root.iter(etree.Element)):
        kids = list(elem)
        with_ids = [kid for kid in kids if _has_id(kid, flavor)]
        elem[:] = order(with_ids, [kid for kid in kids if not _has_id(kid, flavor)])
    return _serialised(root)


def _keys(path: Path) -> set[str]:
    """Return the key of every node, as dataset ``a``: a Scoped key names the dataset."""
    return {node.key for chunk in ir.parse(path, dataset_id="a") for node in chunk.nodes}


def _check(text: bytes, flavor: str, order: _Order) -> bytes:
    """Check that reordering a document changes no key, and return the reordered one."""
    reordered = _reordered(text, flavor, order)
    with written("", "") as [before, after]:
        before.write_bytes(text)
        after.write_bytes(reordered)
        assert _keys(before) == _keys(after)
    return reordered


@fixtures
def test_reversing_the_siblings_with_ids_of_a_fixture_changes_no_key(path: Path) -> None:
    flavor, text = flavor_of(path), path.read_bytes()

    reordered = _check(text, flavor, lambda with_ids, others: others + with_ids[::-1])

    if path.name != "cdi_valid_minimal.xml":  # the one fixture with no element in its root
        assert reordered != _serialised(etree.fromstring(text))


@PROFILES
def test_shuffling_the_siblings_with_ids_of_a_document_changes_no_key(profile: settings) -> None:
    @profile
    @given(documents, st.randoms(use_true_random=False))
    def check(document: Document, rng: random.Random) -> None:
        def shuffled(
            with_ids: list[etree._Element], others: list[etree._Element]
        ) -> list[etree._Element]:
            return rng.sample(with_ids, len(with_ids)) + others

        _check(document.text.encode(), document.flavor, shuffled)

    check()


#: Categories without an ID: two identical ones, and two that differ from them and each other.
_CATEGORIES = [
    "<catgry><catValu>1</catValu></catgry>",
    "<catgry><catValu>1</catValu></catgry>",
    "<catgry><catValu>2</catValu></catgry>",
    "<catgry><catValu>3</catValu><labl>Three</labl></catgry>",
]


def test_moving_a_derived_sibling_past_ones_not_identical_to_it_changes_no_key() -> None:
    found: set[frozenset[tuple[str, str]]] = set()
    for order in set(itertools.permutations(_CATEGORIES)):
        text = (
            '<codeBook xmlns="ddi:codebook:2_6"><dataDscr>'
            f'<var ID="v">{"".join(order)}</var></dataDscr></codeBook>'
        )
        with written(text) as [path]:
            chunks = ir.parse(path, dataset_id="a")
            found.add(frozenset((node.label, node.key) for chunk in chunks for node in chunk.nodes))

    assert len(found) == 1, "an order of the categories changed a key"
    [keys] = found
    assert sum(label == "Category" for label, _key in keys) == len(_CATEGORIES)
