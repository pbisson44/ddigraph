"""Arrow Flight over the store: ``ddigraph.flight`` and ``ddigraph serve --flight``.

The gate: every generation of a store, read through a Flight client in the same
process and decoded back into the IR, equals ``Store.read``, row for row and
batch for chunk. The tests that need pyarrow skip without it (the ``arrow``
extra).
"""

from __future__ import annotations

import builtins
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
from test_export_neo4j_import import tricky

import ddigraph.store as store_module
from ddigraph import cli, flight, ir, urn
from ddigraph.exporter import RELATIONSHIP_COLUMNS, export
from ddigraph.ir.model import Node, Provenance, Relationship, Text, Value
from ddigraph.lens.memory import flavor_of, node_properties, relationship_properties
from ddigraph.store import Store

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.xml"))
PLENTY = 1 << 24


@pytest.fixture
def fl() -> Any:
    """The pyarrow.flight module; the test skips without it."""
    return pytest.importorskip("pyarrow.flight")


@pytest.fixture
def store(tmp_path: Path) -> Store:
    """Each fixture as a dataset of two generations: the fixture, then the next one's graph.

    Blocks of 7 rows, so most parts span several blocks.
    """
    found = Store(tmp_path / "store")
    with mock.patch.object(store_module, "BLOCK_ROWS", 7):
        for path, then in zip(FIXTURES, [*FIXTURES[1:], FIXTURES[0]], strict=True):
            found.write(path.stem, ir.parse(path, dataset_id=path.stem), memory_limit=PLENTY)
            found.write(path.stem, ir.parse(then, dataset_id=path.stem), memory_limit=PLENTY)
    return found


@pytest.fixture
def client(fl: Any, store: Store) -> Iterator[Any]:
    """A client of a server over :func:`store`, on a free port of this machine."""
    server = flight.server(store, port=0)
    try:
        with fl.connect(f"grpc://127.0.0.1:{server.port}") as connected:
            yield connected
    finally:
        server.shutdown()


def _properties(row: dict[str, Any], owned: dict[str, Any]) -> dict[str, Value]:
    """Read the properties back from a row: a text ``p`` is ``p`` and ``p_lang``."""
    found: dict[str, Value] = {}
    for name, spec in owned.items():
        if row.get(name) is not None:
            text = spec.type == "text"
            found[name] = Text(row[name], row.get(f"{name}_lang")) if text else row[name]
    return found


def _node(row: dict[str, Any]) -> Node:
    """Decode a row of a nodes batch into the IR node it came from."""
    source = row["source"]
    provenance = None if source is None else Provenance(source, row["flavor"], row["line"])
    owned = node_properties(row["node_label"], flavor_of(row["node_label"], provenance))
    return Node(
        row["key"],
        row["node_label"],
        urn.parse(row["identity"]),
        _properties(row, owned),
        provenance=provenance,
        unresolved=row["unresolved"],
    )


def _relationship(row: dict[str, Any]) -> Relationship:
    """Decode a row of a relationships batch into the IR relationship it came from."""
    return Relationship(
        row["type"],
        row["start"],
        row["end"],
        _properties(row, relationship_properties(row["type"])),
        ordinal=row["ordinal"],
        resolution=row["resolution"],
    )


def _get(fl: Any, client: Any, dataset: str, generation: int | None, part: Any) -> list[Any]:
    """Return the record batches of one ticket."""
    reader = client.do_get(fl.Ticket(flight.ticket(dataset, generation, part)))
    return [chunk.data for chunk in reader]


# -- the gate --------------------------------------------------------------------------------


def test_every_generation_read_through_flight_is_the_store_s_row_for_row(
    fl: Any, client: Any, store: Store
) -> None:
    datasets = store.datasets()
    assert len(datasets) == len(FIXTURES)
    for dataset in datasets:
        assert [generation.number for generation in store.generations(dataset)] == [1, 2]
        for number in (1, 2):
            chunks = list(store.read(dataset, number))
            nodes = [chunk.nodes for chunk in chunks if chunk.nodes]
            edges = [chunk.relationships for chunk in chunks if chunk.relationships]
            got_nodes = _get(fl, client, dataset, number, "nodes")
            got_edges = _get(fl, client, dataset, number, "relationships")

            # One batch per chunk of Store.read: the Dataset node, then one per block.
            assert [batch.num_rows for batch in got_nodes] == [len(rows) for rows in nodes]
            assert [batch.num_rows for batch in got_edges] == [len(rows) for rows in edges]
            assert [_node(row) for batch in got_nodes for row in batch.to_pylist()] == [
                node for rows in nodes for node in rows
            ]
            assert [_relationship(row) for batch in got_edges for row in batch.to_pylist()] == [
                rel for rows in edges for rel in rows
            ]


def test_a_ticket_without_a_generation_reads_head(fl: Any, client: Any, store: Store) -> None:
    dataset = store.datasets()[0]

    head = _get(fl, client, dataset, None, "nodes")
    assert [row for batch in head for row in batch.to_pylist()] == [
        row for batch in _get(fl, client, dataset, 2, "nodes") for row in batch.to_pylist()
    ]
    assert head != _get(fl, client, dataset, 1, "nodes")


@pytest.mark.parametrize("fixture", [*FIXTURES, None], ids=lambda p: p.stem if p else "tricky")
def test_a_part_read_whole_is_the_arrow_export_s_table(
    fl: Any, fixture: Path | None, tmp_path: Path
) -> None:
    """The same schema as ``export --format arrow``, column for column and type for type."""
    import pyarrow as pa

    path = fixture or tricky(tmp_path)
    store = Store(tmp_path / "store")
    with mock.patch.object(store_module, "BLOCK_ROWS", 3):
        store.write("d", ir.parse(path, dataset_id="d"), memory_limit=PLENTY)
    export(path, tmp_path / "arrow", format="arrow", dataset_id="d")
    for part in flight.PARTS:
        schema, batches = flight.batches(store, flight.ticket("d", None, part))
        with pa.OSFile(str(tmp_path / "arrow" / f"{part}.arrow"), "rb") as source:
            exported = pa.ipc.open_file(source).read_all()

        assert schema == exported.schema
        assert pa.Table.from_batches(list(batches), schema=schema).equals(exported)


def test_an_empty_part_has_the_export_s_columns_and_no_row(fl: Any, tmp_path: Path) -> None:
    import pyarrow as pa

    path = Path(__file__).parent / "fixtures" / "cdi_valid_minimal.xml"
    store = Store(tmp_path)
    store.write("d", ir.parse(path, dataset_id="d"), memory_limit=PLENTY)

    schema, batches = flight.batches(store, flight.ticket("d", 1, "relationships"))
    assert schema.names == list(RELATIONSHIP_COLUMNS)
    assert all(field.type == pa.null() for field in schema)
    assert list(batches) == []


# -- list_flights and get_flight_info --------------------------------------------------------


def test_list_flights_gives_each_dataset_with_head_and_its_counts(
    fl: Any, client: Any, store: Store
) -> None:
    infos = list(client.list_flights())

    assert [info.descriptor.path for info in infos] == [
        [dataset.encode()] for dataset in store.datasets()
    ]
    for info in infos:
        dataset = info.descriptor.path[0].decode()
        head = store.manifest(dataset)
        assert json.loads(info.app_metadata) == {
            "dataset": dataset,
            "generation": 2,
            "nodes": head.nodes.rows,
            "relationships": head.relationships.rows,
        }
        assert info.total_records == head.nodes.rows + head.relationships.rows
        assert info.ordered
        assert [json.loads(endpoint.ticket.ticket) for endpoint in info.endpoints] == [
            {"dataset": dataset, "generation": 2, "part": "nodes"},
            {"dataset": dataset, "generation": 2, "part": "relationships"},
        ]
        assert all(endpoint.locations == [] for endpoint in info.endpoints)
        assert client.get_flight_info(info.descriptor) == info


def test_an_empty_store_lists_no_flight(fl: Any, tmp_path: Path) -> None:
    server = flight.server(Store(tmp_path / "none"), port=0)
    try:
        with fl.connect(f"grpc://127.0.0.1:{server.port}") as client:
            assert list(client.list_flights()) == []
    finally:
        server.shutdown()


@pytest.mark.parametrize(
    ("descriptor", "message"),
    [
        (lambda fl: fl.FlightDescriptor.for_command(b"x"), "a path of one element"),
        (lambda fl: fl.FlightDescriptor.for_path("a", "b"), "a path of one element"),
        (lambda fl: fl.FlightDescriptor.for_path("absent"), "no generation HEAD of dataset"),
    ],
    ids=["command", "two-elements", "absent"],
)
def test_get_flight_info_refuses_another_descriptor(
    fl: Any, client: Any, descriptor: Any, message: str
) -> None:
    with pytest.raises(fl.FlightServerError, match=message) as raised:
        client.get_flight_info(descriptor(fl))
    assert "Traceback" not in str(raised.value)


# -- do_get's refusals -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"codebook_sample", "Not a ticket of this server"),
        (b'{"dataset": "codebook_sample", "generation": 1}', "Not a ticket of this server"),
        (
            b'{"dataset": "codebook_sample", "generation": true, "part": "nodes"}',
            "Not a ticket of this server",
        ),
        (
            b'{"dataset": "codebook_sample", "generation": 1, "part": "edges"}',
            "Not a ticket of this server",
        ),
        (
            b'{"dataset": "codebook_sample", "generation": 1, "part": "nodes", "x": 1}',
            "Not a ticket of this server",
        ),
        (
            b'{"dataset": "codebook_sample", "generation": 3, "part": "nodes"}',
            "no generation 3 of dataset 'codebook_sample'",
        ),
        (
            b'{"dataset": "codebook_sample", "generation": 0, "part": "nodes"}',
            "no generation 0 of dataset 'codebook_sample'",
        ),
        (b'{"dataset": "", "generation": null, "part": "nodes"}', "non-empty"),
    ],
)
def test_do_get_refuses_a_ticket_with_the_reason_and_no_traceback(
    fl: Any, client: Any, data: bytes, message: str
) -> None:
    with pytest.raises(fl.FlightServerError, match=message) as raised:
        client.do_get(fl.Ticket(data)).read_all()
    assert "Traceback" not in str(raised.value)


def test_a_damaged_segment_is_refused(fl: Any, client: Any, store: Store) -> None:
    dataset = store.datasets()[0]
    segment = store.root / dataset / "000002" / "nodes.seg"
    data = bytearray(segment.read_bytes())
    data[-1] ^= 0xFF
    segment.write_bytes(bytes(data))

    with pytest.raises(fl.FlightServerError, match="does not match its manifest"):
        client.do_get(fl.Ticket(flight.ticket(dataset, None, "nodes"))).read_all()


def test_a_store_that_cannot_be_read_is_refused_without_its_path(
    fl: Any, client: Any, store: Store
) -> None:
    """A file where a dataset's folder would be: the client gets no path and no traceback."""
    (store.root / "readme").write_text("not a dataset")

    with pytest.raises(fl.FlightServerError) as raised:
        client.do_get(fl.Ticket(flight.ticket("readme", None, "nodes"))).read_all()
    with pytest.raises(fl.FlightServerError) as described:
        client.get_flight_info(fl.FlightDescriptor.for_path(b"readme"))

    for error in (raised, described):
        assert "Traceback" not in str(error.value)
        assert str(store.root) not in str(error.value)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ValueError("the store is damaged"), "the store is damaged"),
        (  # a gc removed the generation while it streamed
            FileNotFoundError(2, "No such file or directory", "/store/a/000001/nodes.seg"),
            "^The store cannot be read: No such file or directory",
        ),
    ],
)
def test_an_error_while_streaming_reaches_the_client_as_a_flight_error(
    fl: Any, error: Exception, message: str
) -> None:
    def failing() -> Iterator[int]:
        yield 1
        raise error

    answered = flight._answered(failing())
    assert next(answered) == 1
    with pytest.raises(fl.FlightServerError, match=message) as raised:
        next(answered)
    assert "/store/" not in str(raised.value)


def test_a_server_that_cannot_listen_says_where(fl: Any, tmp_path: Path) -> None:
    first = flight.server(Store(tmp_path), port=0)
    try:
        with pytest.raises(
            OSError, match=re.escape(f"cannot listen on grpc://127.0.0.1:{first.port}")
        ):
            flight.server(Store(tmp_path), port=first.port)
    finally:
        first.shutdown()


# -- the pieces that need no pyarrow ---------------------------------------------------------


@pytest.mark.parametrize(
    ("host", "loopback"),
    [
        ("127.0.0.1", True),
        ("127.3.2.1", True),
        ("::1", True),
        ("localhost", True),
        ("0.0.0.0", False),
        ("::", False),
        ("192.168.1.20", False),
        ("example.org", False),
        ("", False),
    ],
)
def test_is_loopback(host: str, loopback: bool) -> None:
    assert flight.is_loopback(host) is loopback


def test_location_puts_an_ipv6_address_in_brackets() -> None:
    assert flight.location("127.0.0.1", 8815) == "grpc://127.0.0.1:8815"
    assert flight.location("::1", 8815) == "grpc://[::1]:8815"
    assert flight.location("localhost", 1) == "grpc://localhost:1"


def test_a_ticket_is_compact_json_in_a_fixed_order() -> None:
    assert flight.ticket("d", None, "nodes") == b'{"dataset":"d","generation":null,"part":"nodes"}'
    assert flight.ticket("d", 3, "relationships") == (
        b'{"dataset":"d","generation":3,"part":"relationships"}'
    )


# -- ddigraph serve --flight -----------------------------------------------------------------


class _Server:
    """A server that stops at once, as Ctrl-C stops a real one."""

    port = 8815

    def __init__(self) -> None:
        self.served = False

    def serve(self) -> None:
        self.served = True
        raise KeyboardInterrupt


def test_serve_flight_serves_the_store_and_stops_quietly_on_ctrl_c(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    made: list[tuple[Store, str, int]] = []
    fake = _Server()

    def server(store: Store, *, host: str, port: int) -> _Server:
        made.append((store, host, port))
        return fake

    monkeypatch.setattr(flight, "server", server)
    cli.main(["serve", "--flight", "--store", str(tmp_path)])

    [(store, host, port)] = made
    assert (store.root, host, port) == (tmp_path, "127.0.0.1", flight.DEFAULT_PORT)
    assert fake.served
    assert capsys.readouterr().out == (
        f"Serving the store in {tmp_path} with Arrow Flight on grpc://127.0.0.1:8815; "
        "stop it with Ctrl-C\n"
    )


def test_serve_flight_takes_the_store_setting_a_host_and_a_port(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made: list[tuple[Path, str, int]] = []

    def server(store: Store, *, host: str, port: int) -> _Server:
        made.append((store.root, host, port))
        return _Server()

    monkeypatch.setattr(flight, "server", server)
    monkeypatch.setenv("DDIGRAPH_STORE_DIR", str(tmp_path))
    cli.main(["serve", "--flight", "--host", "::1", "--port", "9000"])
    cli.main(["serve", "--flight", "--host", "0.0.0.0", "--allow-remote", "--port", "0"])

    assert made == [(tmp_path, "::1", 9000), (tmp_path, "0.0.0.0", 0)]


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.20", "example.org"])
def test_serve_flight_refuses_a_remote_host_without_allow_remote(
    host: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(flight, "server", mock.Mock(side_effect=AssertionError("served")))

    with pytest.raises(SystemExit, match=re.escape(f"--host {host} lets other machines")):
        cli.main(["serve", "--flight", "--host", host])


def test_serve_flight_without_pyarrow_says_what_to_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "pyarrow" or name.startswith("pyarrow."):
            raise ImportError("no pyarrow")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(SystemExit, match=r"pip install 'ddigraph\[arrow\]'"):
        cli.main(["serve", "--flight", "--store", str(tmp_path)])


def test_serve_flight_says_why_it_cannot_listen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    refusal = OSError("Arrow Flight cannot listen on grpc://127.0.0.1:1: in use")
    monkeypatch.setattr(flight, "server", mock.Mock(side_effect=refusal))

    with pytest.raises(SystemExit, match=re.escape("cannot listen on grpc://127.0.0.1:1")):
        cli.main(["serve", "--flight", "--port", "1", "--store", str(tmp_path)])


def test_serve_without_flight_still_runs_the_http_api_on_8000(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = mock.Mock()
    monkeypatch.setitem(sys.modules, "ddigraph.server", mock.Mock(run=run))
    cli.main(["serve", "--allow-remote"])

    assert run.call_args.kwargs == {"host": "127.0.0.1", "port": 8000}
