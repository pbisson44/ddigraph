"""Tests for ``XMLEventReader``, the reader behind ``secure_iterparse``.

lxml 6.2 changed two things its ``iterparse`` does: it drops the events of a
read that ends in an error, and it closes every open element when the input
ends, even after libxml2 stopped. These tests pin what ddigraph's reader
does instead, whatever the lxml version.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from lxml import etree

from ddigraph.utils.parsing import (
    XMLEventReader,
    XMLLimitError,
    checked_events,
    close_iterparse_context,
    secure_iterparse,
)


def _tags(reader: XMLEventReader) -> list[str]:
    return [elem.tag for _event, elem in reader]


def test_the_events_before_an_error_come_first() -> None:
    """The whole document is one read, so lxml 6.2's iterparse gave nothing."""
    reader = secure_iterparse(io.BytesIO(b"<root><a>x</a><b><c></b></root>"))
    seen: list[str] = []

    with pytest.raises(etree.XMLSyntaxError, match="Opening and ending tag mismatch"):
        for _event, elem in reader:
            seen.append(elem.tag)

    assert seen == ["a"]


def test_a_start_event_before_an_error_is_read() -> None:
    """A reader of the root element gets it, even with an error just after it."""
    reader = secure_iterparse(io.BytesIO(b"<root><a></b></root>"), events=("start",))

    event, elem = next(reader)

    assert (event, elem.tag) == ("start", "root")


def test_a_strict_parse_gets_no_end_event_for_an_element_the_file_never_closed() -> None:
    """At the end of the input lxml 6.2 closes open elements, even when that raises."""
    reader = secure_iterparse(io.BytesIO(b"<root><a>x</a><b>"))
    seen: list[str] = []

    with pytest.raises(etree.XMLSyntaxError):
        for _event, elem in reader:
            seen.append(elem.tag)

    assert seen == ["a"]


def test_a_recovering_parse_closes_a_truncated_file() -> None:
    reader = secure_iterparse(io.BytesIO(b"<root><a>x</a><b>"), recover=True)
    closed_at_end: dict[str, bool] = {}
    root_before_the_end = reader.root

    for _event, elem in reader:
        closed_at_end[elem.tag] = reader.input_ended

    assert closed_at_end == {"a": False, "b": True, "root": True}
    assert root_before_the_end is None
    assert reader.root is not None
    assert reader.root.tag == "root"
    assert reader.error_log


def test_next_and_a_loop_take_from_the_same_events() -> None:
    reader = secure_iterparse(io.BytesIO(b"<root><a/><b/></root>"))

    assert next(reader)[1].tag == "a"
    assert _tags(reader) == ["b", "root"]
    with pytest.raises(StopIteration):
        next(reader)


def test_a_document_longer_than_one_read_is_read_whole() -> None:
    items = "".join(f"<i n='{n}'/>" for n in range(10_000))  # about 110 KB
    reader = secure_iterparse(io.BytesIO(f"<root>{items}</root>".encode()))

    tags = _tags(reader)

    assert len(tags) == 10_001
    assert tags[-1] == "root"


class _CountingStream(io.BytesIO):
    """A stream that records how much each read asked for."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.sizes: list[int | None] = []

    def read(self, size: int | None = -1, /) -> bytes:
        self.sizes.append(size)
        return super().read(size)


def test_the_source_is_read_32_kib_at_a_time() -> None:
    """A large file is streamed, not read into memory whole."""
    items = "".join(f"<i n='{n}'/>" for n in range(10_000))
    stream = _CountingStream(f"<root>{items}</root>".encode())

    _tags(secure_iterparse(stream))

    assert set(stream.sizes) == {32768}
    assert len(stream.sizes) > 2


def test_a_path_is_read_as_bytes_so_the_declared_encoding_counts(tmp_path: Path) -> None:
    path = tmp_path / "latin1.xml"
    path.write_bytes(b'<?xml version="1.0" encoding="ISO-8859-1"?><root>caf\xe9</root>')

    [(_event, root)] = list(secure_iterparse(path))

    assert root.text == "café"


def test_a_file_the_reader_opened_is_closed_when_the_parse_ends(tmp_path: Path) -> None:
    path = tmp_path / "f.xml"
    path.write_bytes(b"<root><a/></root>")
    reader = secure_iterparse(path)

    assert _tags(reader) == ["a", "root"]
    assert reader._source.closed


def test_close_closes_a_file_the_reader_opened(tmp_path: Path) -> None:
    path = tmp_path / "f.xml"
    path.write_bytes(b"<root><a/><b/></root>")
    reader = secure_iterparse(str(path))
    next(reader)

    close_iterparse_context(reader)

    assert reader._source.closed
    with pytest.raises(StopIteration):
        next(reader)


def test_a_stream_the_caller_opened_is_left_open() -> None:
    stream = io.BytesIO(b"<root/>")

    _tags(secure_iterparse(stream))

    assert not stream.closed


def test_the_hardened_options_cannot_be_overridden() -> None:
    with pytest.raises(TypeError):
        XMLEventReader(io.BytesIO(b"<root/>"), no_network=False)


def test_the_reader_keeps_libxml2s_limits_unless_told_otherwise() -> None:
    deep = b"<x>" * 300 + b"</x>" * 300

    with pytest.raises(etree.XMLSyntaxError, match="Excessive depth"):
        list(XMLEventReader(io.BytesIO(deep)))
    assert len(list(XMLEventReader(io.BytesIO(deep), huge_tree=True))) == 300


def _deep_after_errors(errors: int, levels: int) -> bytes:
    """A document with ``errors`` recoverable errors, then ``levels`` nested elements.

    Each error is a bare ``&``. With no ``;`` after it, libxml2 reads no
    further until the input ends, so lxml 6.2 reports every element then.
    """
    broken = "<v>x &amp y</v>" * errors
    return f"<r>{broken}{'<x>' * levels}<y/>{'</x>' * levels}<after/></r>".encode()


def test_a_stop_at_the_depth_limit_after_100_errors_is_refused() -> None:
    """The elements libxml2 left open are closed by lxml 6.2: only their depth shows it."""
    reader = secure_iterparse(io.BytesIO(_deep_after_errors(100, 300)), recover=True)
    seen: list[str] = []

    with pytest.raises(
        XMLLimitError, match=r"at line 1, before the end.*256 levels deep"
    ) as caught:
        for _event, elem in checked_events(reader, "deep.xml"):
            seen.append(elem.tag)

    assert "after" not in seen
    assert "DDIGRAPH_XML_HUGE_TREE=true" in str(caught.value)


def test_a_stop_at_the_huge_tree_depth_limit_after_100_errors_is_refused() -> None:
    reader = secure_iterparse(
        io.BytesIO(_deep_after_errors(100, 2100)), recover=True, huge_tree=True
    )

    with pytest.raises(XMLLimitError, match=r"2048 levels deep.*already on"):
        list(checked_events(reader, "deep.xml", huge_tree=True))


def test_a_tree_one_level_short_of_the_limit_is_not_a_stop() -> None:
    """Without huge_tree the 100 errors raise anyway, but as errors, not as a stop."""
    # <r>, 253 <x> and <y> are 255 levels: <y> has 254 ancestors.
    reader = secure_iterparse(io.BytesIO(_deep_after_errors(100, 253)), recover=True)

    with pytest.raises(XMLLimitError, match="at least 100 syntax errors"):
        list(checked_events(reader, "deep.xml"))


def test_huge_tree_lets_a_tree_go_past_256_levels_after_100_errors(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A trusted file with many errors is read with a warning, deep tree included."""
    reader = secure_iterparse(
        io.BytesIO(_deep_after_errors(100, 300)), recover=True, huge_tree=True
    )

    tags = [elem.tag for _event, elem in checked_events(reader, "deep.xml", huge_tree=True)]

    assert "after" in tags
    assert "reported the first 100 errors" in caplog.text


def test_a_tree_as_deep_as_the_limit_is_read_when_the_log_has_room() -> None:
    """256 levels is legal: only a full log makes an element that deep suspect."""
    # <r>, 254 <x> and <y> are 256 levels: <y> has 255 ancestors, as at a stop.
    reader = secure_iterparse(io.BytesIO(_deep_after_errors(1, 254)), recover=True)
    closed_at_end: dict[str, bool] = {}

    for _event, elem in checked_events(reader, "deep.xml"):
        closed_at_end[elem.tag] = reader.input_ended

    assert closed_at_end == {"v": True, "y": True, "x": True, "after": True, "r": True}
