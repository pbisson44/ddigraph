"""Arrow Flight over the store: each dataset's generations, read only (the ``arrow`` extra).

:func:`server` serves a :class:`~ddigraph.store.Store` with ``pyarrow.flight``,
and ``ddigraph serve --flight`` runs it:

* ``list_flights`` gives one flight per dataset. Its descriptor is a path of
  one element, the dataset ID. Its ``app_metadata`` is JSON with the
  dataset, HEAD's number and the row counts of HEAD's two segments, and
  ``total_records`` is their sum. It has two endpoints, one per part of
  HEAD, each with a ticket that names HEAD's number.
* ``get_flight_info`` gives the same flight for that descriptor.
* ``do_get`` takes a ticket (:class:`Ticket`): JSON ``{"dataset": ID,
  "generation": N or null, "part": "nodes" or "relationships"}``, where null
  reads HEAD. It streams that part of that generation in the order
  :meth:`~ddigraph.store.Store.read` gives it, one record batch per chunk:
  for the nodes, the Dataset node alone, then one batch per block of the
  segment; for the relationships, one batch per block.

The batches have the schema ``ddigraph export --format arrow`` gives
``nodes.arrow`` or ``relationships.arrow`` (:mod:`ddigraph.exporter`): its
columns first, then every other column the rows have, sorted, each of the type
pyarrow reads from its values. The server reads the part twice, once to find
that schema and once to stream it, so a part read whole is the table the export
writes for the same graph, row for row.

The server only reads the store, and it checks no client: there is no
authentication and no TLS. Keep it on the loopback address, or put it behind a
proxy that adds both. ``serve --flight`` refuses any other address without
``--allow-remote``. A request that fails, such as a ticket for a generation the
store does not hold, gets a ``FlightServerError`` with the reason. pyarrow
comes with the ``arrow`` extra and is imported only when a server is made.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Callable, Iterable, Iterator
from typing import Any, Literal

import msgspec

from ddigraph.exporter import (
    NODE_COLUMNS,
    RELATIONSHIP_COLUMNS,
    _columns,
    _node_row,
    _relationship_row,
)
from ddigraph.store import Store

#: The port ``serve --flight`` listens on by default, the one the Arrow Flight examples use.
DEFAULT_PORT = 8815

#: The parts of a generation, in the order a flight's endpoints give them.
PARTS: tuple[Literal["nodes"], Literal["relationships"]] = ("nodes", "relationships")


class Ticket(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """What ``do_get`` streams: one part of one generation of a dataset.

    Attributes:
        dataset: The dataset ID.
        generation: The generation's number; None reads HEAD.
        part: ``nodes`` or ``relationships``.
    """

    dataset: str
    generation: int | None
    part: Literal["nodes", "relationships"]


def ticket(dataset: str, generation: int | None, part: Literal["nodes", "relationships"]) -> bytes:
    """Return a ticket's bytes: the JSON of a :class:`Ticket`.

    Args:
        dataset: The dataset ID.
        generation: The generation's number; None for HEAD.
        part: ``nodes`` or ``relationships``.
    """
    return msgspec.json.encode(Ticket(dataset, generation, part))


def is_loopback(host: str) -> bool:
    """Return whether an address to listen on can be reached from this machine only.

    Args:
        host: ``localhost``, or an IPv4 or IPv6 address; any other name counts
            as reachable from elsewhere.
    """
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def location(host: str, port: int) -> str:
    """Return the gRPC URI of an address, with an IPv6 address in brackets."""
    return f"grpc://[{host}]:{port}" if ":" in host else f"grpc://{host}:{port}"


def flight_info(store: Store, dataset_id: str) -> Any:
    """Return a dataset's flight, as ``list_flights`` gives it.

    Args:
        store: The store.
        dataset_id: The dataset.

    Returns:
        A ``pyarrow.flight.FlightInfo``.

    Raises:
        ValueError: If the store has no HEAD of the dataset, or it is damaged.
        ImportError: If pyarrow is not installed.
    """
    import pyarrow.flight as flight

    head = store.manifest(dataset_id)
    metadata = {
        "dataset": dataset_id,
        "generation": head.number,
        "nodes": head.nodes.rows,
        "relationships": head.relationships.rows,
    }
    return flight.FlightInfo(
        None,
        flight.FlightDescriptor.for_path(dataset_id),
        [flight.FlightEndpoint(ticket(dataset_id, head.number, part), []) for part in PARTS],
        head.nodes.rows + head.relationships.rows,
        -1,
        ordered=True,
        app_metadata=msgspec.json.encode(metadata),
    )


def batches(store: Store, data: bytes) -> tuple[Any, Iterator[Any]]:
    """Return the schema and the record batches a ticket names.

    The part is read once here, to find its schema, and once more as the
    batches are taken. Both reads are of the generation the ticket named
    when this was called, even if HEAD moves in between.

    Args:
        store: The store.
        data: The ticket's bytes (:func:`ticket`).

    Returns:
        A ``pyarrow.Schema``, and an iterator of ``pyarrow.RecordBatch`` of
        that schema. The iterator raises ValueError if a segment turns out
        to be damaged, and ValueError or OSError if the generation goes
        before it ends.

    Raises:
        ValueError: If the ticket does not decode, or the store has no such
            generation, or it is damaged.
        OSError: If the store cannot be read, as when a dataset's folder is
            a file.
        ImportError: If pyarrow is not installed.
    """
    import pyarrow as pa

    try:
        wanted = msgspec.json.decode(data, type=Ticket)
    except msgspec.DecodeError as exc:
        raise ValueError(f"Not a ticket of this server: {exc}") from exc
    number = store.manifest(wanted.dataset, wanted.generation).number
    first = NODE_COLUMNS if wanted.part == "nodes" else RELATIONSHIP_COLUMNS
    schemas = [_table(first, []).schema]
    seen: dict[str, object] = {}
    for rows in _rows(store, wanted.dataset, number, wanted.part):
        schemas.append(_table(first, rows).schema)
        seen.update(dict.fromkeys(schemas[-1].names))
    # The export's columns: ``first``, then the others, sorted; the type of each is the
    # one pyarrow reads from all its values, which unifying each chunk's type gives.
    found = pa.unify_schemas(schemas, promote_options="permissive")
    schema = pa.schema([found.field(name) for name in _columns(first, [seen])])
    stream = (
        pa.RecordBatch.from_pylist(rows, schema=schema)
        for rows in _rows(store, wanted.dataset, number, wanted.part)
    )
    return schema, stream


def server(store: Store, *, host: str = "127.0.0.1", port: int = DEFAULT_PORT) -> Any:
    """Make a Flight server over a store, listening at once; its ``serve()`` blocks until a stop.

    Args:
        store: The store to serve.
        host: The address to listen on.
        port: The port; 0 picks a free one, which the server's ``port`` gives.

    Returns:
        A ``pyarrow.flight.FlightServerBase``.

    Raises:
        ImportError: If pyarrow is not installed.
        OSError: If the server cannot listen at that address.
    """
    import pyarrow as pa
    import pyarrow.flight

    class StoreServer(pyarrow.flight.FlightServerBase):  # type: ignore[misc]
        """The store's datasets as flights; see :mod:`ddigraph.flight`."""

        def list_flights(self, context: Any, criteria: bytes) -> Iterator[Any]:
            datasets = _answer(store.datasets)
            return _answered(flight_info(store, dataset_id) for dataset_id in datasets)

        def get_flight_info(self, context: Any, descriptor: Any) -> Any:
            return _answer(lambda: flight_info(store, _dataset_of(descriptor)))

        def do_get(self, context: Any, ticket: Any) -> Any:
            schema, stream = _answer(batches, store, ticket.ticket)
            return pyarrow.flight.GeneratorStream(schema, _answered(stream))

    try:
        return StoreServer(location(host, port))
    except pa.ArrowException as exc:
        raise OSError(f"Arrow Flight cannot listen on {location(host, port)}: {exc}") from exc


def _rows(
    store: Store, dataset_id: str, number: int, part: Literal["nodes", "relationships"]
) -> Iterator[list[dict[str, object]]]:
    """Yield a part's rows as the Arrow export makes them, one list per chunk of ``Store.read``.

    The relationships come after every node, so reading them reads the nodes too.
    """
    for chunk in store.read(dataset_id, number):
        if part == "nodes":
            if chunk.relationships:
                return
            yield [_node_row(node) for node in chunk.nodes]
        elif chunk.relationships:
            yield [_relationship_row(rel) for rel in chunk.relationships]


def _dataset_of(descriptor: Any) -> str:
    """Return the dataset ID a flight's descriptor names.

    Raises:
        ValueError: If the descriptor is not a path of one UTF-8 element.
    """
    import pyarrow.flight as flight

    if descriptor.descriptor_type != flight.DescriptorType.PATH or len(descriptor.path) != 1:
        raise ValueError("A flight's descriptor is a path of one element, the dataset ID")
    return str(descriptor.path[0].decode())


def _table(first: tuple[str, ...], rows: list[dict[str, object]]) -> Any:
    """Return rows as the Arrow export builds its table: columns as :func:`_columns` gives them."""
    import pyarrow as pa

    return pa.table({column: [row.get(column) for row in rows] for column in _columns(first, rows)})


def _answer[T](function: Callable[..., T], *args: Any) -> T:
    """Call a function, and give a client its ValueError or OSError as a FlightServerError.

    Without this, a client would get the server's traceback with the reason.
    """
    try:
        return function(*args)
    except (ValueError, OSError) as exc:
        raise _error(exc) from exc


def _answered[T](items: Iterable[T]) -> Iterator[T]:
    """Yield the items, giving a client a ValueError or OSError as :func:`_answer` does."""
    try:
        yield from items
    except (ValueError, OSError) as exc:
        raise _error(exc) from exc


def _error(exc: ValueError | OSError) -> Any:
    """Return the FlightServerError a client gets: an OSError's without the store's path."""
    import pyarrow.flight

    if isinstance(exc, OSError):
        return pyarrow.flight.FlightServerError(f"The store cannot be read: {exc.strerror}")
    return pyarrow.flight.FlightServerError(str(exc))


__all__ = [
    "DEFAULT_PORT",
    "PARTS",
    "Ticket",
    "batches",
    "flight_info",
    "is_loopback",
    "location",
    "server",
    "ticket",
]
