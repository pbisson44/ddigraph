"""Lenses: each backend as a view of the canonical IR.

A lens writes an IR stream to its backend and reads it back. Its laws, which
``tests/invariants`` checks for every lens:

* **GetPut:** writing what was read changes nothing.
* **PutGet:** reading what was written gives back an equal stream
  (``ddigraph.conform.canonical`` of each is equal).
* **Isolation:** purging one dataset leaves every other dataset's nodes,
  and the nodes it shares with them, as they were.

The Oxigraph lens (``ddigraph.lens.oxigraph``) keeps PutGet for a language
tag in the case BCP 47 recommends, such as ``en`` or ``en-US``. Oxigraph
holds every tag in lower case, so another case, such as ``EN``, reads back
in that recommended case, and it refuses a tag that is not well-formed
BCP 47, such as ``en-a``, which ``xs:language`` allows.

The mapping spec (``ddigraph.mm``) decides, per label, the identity rule
and the properties a lens owns. A reload sets every owned property and
never touches the others, such as embeddings a user added.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Protocol, runtime_checkable

import msgspec

from ddigraph.ir.model import GraphChunk


class WriteResult(msgspec.Struct):
    """What one write did.

    Attributes:
        nodes: Nodes written (created or updated), stubs included.
        relationships: Relationships written.
        stubs: Stub nodes among ``nodes``.
        dry_run: Whether nothing was written.
    """

    nodes: int = 0
    relationships: int = 0
    stubs: int = 0
    dry_run: bool = False


@runtime_checkable
class Lens(Protocol):
    """A backend that stores the IR and can give it back."""

    def ddl(self) -> list[str]:
        """Return the statements that prepare the backend, such as constraints.

        Returns:
            The statements, in order; empty for a backend that needs none.
        """
        ...

    def write(
        self, chunks: Iterable[GraphChunk], *, dataset_id: str, dry_run: bool = False
    ) -> WriteResult:
        """Write a stream, adding each node to the dataset.

        Args:
            chunks: The stream, as a frontend yields it.
            dataset_id: The dataset every node joins.
            dry_run: Count what would be written, and write nothing.

        Returns:
            What was written.
        """
        ...

    def purge(self, dataset_id: str) -> int:
        """Remove a dataset, keeping the nodes another dataset also holds.

        Args:
            dataset_id: The dataset to remove.

        Returns:
            The number of nodes deleted.
        """
        ...

    def read(self, *, dataset_id: str | None = None) -> Iterator[GraphChunk]:
        """Read the stored graph back as an IR stream.

        Args:
            dataset_id: Read only this dataset's nodes and the
                relationships between them; None reads everything.

        Yields:
            Chunks whose nodes and relationships follow the IR rules.
        """
        ...


__all__ = ["Lens", "WriteResult"]
