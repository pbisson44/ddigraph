"""The experimental DDI-CDI 1.1 frontend: a file in, IR chunks out.

DDI-CDI 1.1 is a beta, not final, and keeps the 1.0 XML namespace, so
ddigraph never detects it: a file is read as one only with
``flavor="cdi11"``. It reads the dialect of the bundled schema,
``schemas/ddi-cdi-1.1/xml-schema/ddi-cdi.xsd``, as :mod:`ddigraph.ir.cdi`
reads 1.0, with the same code (:func:`ddigraph.ir.cdi.read`): the same
identities, containers and associations, with the 1.1 classes and
associations of ``ddigraph.schema._generated.cdi11`` (generated from
``src/ddigraph/mm/model/cdi11.yaml``) and the labels of the mapping spec's
``cdi11`` flavor (``mm/overlay/cdi11.toml``).

A class 1.0 labels keeps its label in 1.1. 1.1 drops two of them,
``DataStore`` and ``PhysicalRecordSegment``; the classes that take their
places, ``LogicalRecordRepository`` and ``Segment``, get labels of their own.
Any other class, a class new in 1.1 included, is a ``CDIGenericEntity``.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from ddigraph.ir import cdi
from ddigraph.ir.model import GraphChunk, ParseReport
from ddigraph.schema._generated.cdi11 import CDI_GENERATED_ASSOCIATIONS, CDI_GENERATED_ENTITIES

if TYPE_CHECKING:
    from ddigraph.ir import Resolve

_ENTITIES = frozenset(CDI_GENERATED_ENTITIES)
_TAGS = frozenset(association.tag for association in CDI_GENERATED_ASSOCIATIONS)

#: The classes with a label of their own: those of 1.0 that 1.1 keeps, and
#: the two that take the places of 1.0's ``DataStore`` and ``PhysicalRecordSegment``.
_CLASSES: dict[str, tuple[str, dict[str, str]]] = {
    **{tag: entry for tag, entry in cdi._CLASSES.items() if tag in _ENTITIES},
    "LogicalRecordRepository": ("CDILogicalRecordRepository", {}),
    "Segment": ("CDISegment", {}),
}

#: The associations whose verb alone would not tell their relationship type
#: from others': those of 1.0 that 1.1 keeps, and the two that take the
#: places of ``DataStore_has_LogicalRecord`` and ``PhysicalDataSet_has_PhysicalRecordSegment``.
_ASSOCIATION_NAMES = {
    **{tag: name for tag, name in cdi._ASSOCIATION_NAMES.items() if tag in _TAGS},
    "LogicalRecordRepository_has_LogicalRecord": "HAS_LOGICAL_RECORD",
    "PhysicalDataSet_has_Segment": "HAS_SEGMENT",
}

#: The relationship type of each association of the 1.1 XSD.
ASSOCIATION_TYPES = cdi.association_types(CDI_GENERATED_ASSOCIATIONS, _ASSOCIATION_NAMES)

#: The DDI-CDI 1.1 tables.
TABLES = cdi.Tables("cdi11", _CLASSES, _ENTITIES, ASSOCIATION_TYPES)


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
    """Stream a DDI-CDI 1.1 file as IR chunks.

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
        ValueError: As :func:`ddigraph.ir.cdi.chunks` raises it, for an
            object or association that is no DDI-CDI 1.1 class or
            association the spec knows.
    """
    yield from cdi.read(
        TABLES,
        path,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chunk_size=chunk_size,
        recover=recover,
        huge_tree=huge_tree,
        resolve=resolve,
        report=report,
        memory_limit=memory_limit,
    )


def _label(tag: str) -> str | None:
    """Return the label of a DDI-CDI 1.1 class, or None for a tag that is no class.

    The emission audit (``scripts/xsd_coverage.py``) calls it, as it calls
    :func:`ddigraph.ir.cdi._label` for 1.0.
    """
    return TABLES.label(tag)


__all__ = ["ASSOCIATION_TYPES", "TABLES", "chunks"]
