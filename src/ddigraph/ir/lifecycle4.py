"""The experimental DDI-Lifecycle 4.0 frontend: a file in, IR chunks out.

DDI-Lifecycle 4.0 is in public review, not final, so ddigraph never detects
it: a file is read as one only with ``flavor="lifecycle4"``. It reads an
``ItemContainer`` (namespace ``ddi:instance:4_0``) of the bundled schema,
``schemas/ddi-l4/lifecycle40.xsd``. Each item is a
:class:`~ddigraph.urn.Urn` of its ``Agency``, ``ID`` and ``Version``, and
each reference an edge, resolved as in the DDI-L 3 frontend. The tables come
from ``ddigraph.schema._generated.lifecycle4``, generated from the
metamodel (``src/ddigraph/mm/model/lifecycle4.yaml``), and the labels and
relationship types from the mapping spec (``mm/overlay/lifecycle4.toml``).

The file is read as :mod:`ddigraph.ir.lifecycle` reads a DDI-L 3 fragment,
with that module's helpers and this flavor's :class:`~ddigraph.ir.lifecycle.Tables`:

* Each child of the ``ItemContainer`` is an item, and a node. An element
  nested in an item that the spec has a label for and that has an identity
  of its own (a ``Code`` in its ``CodeList``, or in another ``Code``) is a
  node too, and its parent ``CONTAINS`` it, in document order.
* A reference is an element the model marks as one (``ReferenceType``, or
  a type that names the items it may point to); its relationship type is
  its tag's in DDI-L 3 (:data:`ddigraph.ir.lifecycle.REFERENCE_TYPES`), or
  the tag without ``Reference`` in upper case. 4.0 writes a choice between
  an inline object and a reference as two elements, ``<Name>_IdentifiableType``
  and ``<Name>_Versionable``: the reference is named as ``<Name>`` is.
* 4.0 types some other ``*Reference`` elements, and each
  ``<Name>_IdentifiableType``, as the object they name (a ``CodeReference``
  of a ``CategoryValue`` is a ``CodeType``). Such a copy is not read:
  nothing in it is a node, or a relationship of the item that holds it.
* A ``TopLevelReference`` is not a relationship type of its own. As in
  DDI-L 3, it is a ``HAS_ENTRY_POINT`` edge from the Dataset node to the
  item it names, and so is every Instrument and StudyUnit the file holds.
* Names, labels and the other properties are read as in DDI-L 3, with
  their language. 4.0 nests some of them in other elements (a question's
  text, a study's title), which this frontend does not read yet.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from ddigraph.ir import lifecycle
from ddigraph.ir._stream import Stream
from ddigraph.ir.detect import root_element
from ddigraph.ir.model import GraphChunk, ParseReport
from ddigraph.schema._generated import model
from ddigraph.schema._generated.lifecycle4 import FRAGMENT_GENERATED_REFERENCES

if TYPE_CHECKING:
    from ddigraph.ir import Resolve


def _reference_type(tag: str) -> str:
    """Return the relationship type of a reference element, named as DDI-L 3 names it."""
    name = tag.removesuffix("_Versionable")
    return lifecycle.REFERENCE_TYPES.get(name, name.removesuffix("Reference").upper())


#: The relationship type of each reference element of the 4.0 schema.
REFERENCE_TYPES: dict[str, str] = {
    ref.tag: _reference_type(ref.tag) for ref in FRAGMENT_GENERATED_REFERENCES
}

_TABLES = lifecycle.Tables(
    labels=frozenset(model.LABELS["lifecycle4"]),
    types=frozenset(
        rel.type
        for rel in model.RELATIONSHIPS
        if rel.start == ("lifecycle4",) and rel.end == ("lifecycle4",)
    ),
    references=REFERENCE_TYPES,
    owned=lifecycle._owned("lifecycle4"),
    fragments=False,
    copies=True,
)


def chunks(
    path: Path,
    *,
    dataset_id: str,
    dataset_name: str | None,
    chunk_size: int,
    recover: bool,
    huge_tree: bool,
    resolve: Resolve,
    report: ParseReport,
    memory_limit: int,
) -> Iterator[GraphChunk]:
    """Stream a DDI-Lifecycle 4.0 file as IR chunks.

    Args:
        path: The file.
        dataset_id: The dataset the nodes belong to.
        dataset_name: A readable name for the Dataset node.
        chunk_size: Nodes per chunk.
        recover: Read past XML syntax errors the parser can recover from.
        huge_tree: Lift libxml2's size limits, for files you trust.
        resolve: How versioned references are resolved.
        report: Filled in with conflicts and reference counts.
        memory_limit: The bytes the stream may use for sorting.

    Yields:
        The chunks: the Dataset node first, then the nodes in document
        order, the stubs, and the relationships.

    Raises:
        ValueError: If the root element is not ``ItemContainer``; if an
            item's element has no label in the spec, or an element or a
            reference of a kept element has no identity; if a reference of
            a kept element has no relationship type in the spec or names
            the Dataset node's identity; or if ``resolve`` is ``fail`` and a
            reference cannot be resolved exactly.
    """
    root, _tag = root_element(path, huge_tree=huge_tree, recover=recover)
    if root != "ItemContainer":
        raise ValueError(
            f"{path}: a DDI-Lifecycle 4.0 file holds its items in an ItemContainer; "
            f"this file's root element is <{root}>."
        )
    with Stream(
        path,
        "lifecycle4",
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        resolve=resolve,
        report=report,
        memory_limit=memory_limit,
    ) as stream:
        claims = lifecycle._claims(
            stream, path, dataset_id, recover=recover, huge_tree=huge_tree, tables=_TABLES
        )
        yield from stream.run(claims)


__all__ = ["REFERENCE_TYPES", "chunks"]
