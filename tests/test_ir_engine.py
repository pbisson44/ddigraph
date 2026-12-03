"""``ddigraph.ir.parse(..., engine=...)``: the lxml engine, or the Rust one of ddigraph-core.

These tests need no ddigraph-core: a fake ``ddigraph_core`` module stands in for
it and answers with what the lxml engine gives, as MessagePack. The real
engine's parity is tested in ``tests/test_engine_rust*.py``. :func:`fake_core`
also serves the tests that each entry point (the CLI, ``ddigraph.load``, the
HTTP routes, conform) passes the engine on.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any

import msgspec
import pytest

from ddigraph import ir
from ddigraph.ir import _rust
from ddigraph.ir.model import ParseReport
from ddigraph.utils.parsing import XMLLimitError

CDI = Path(__file__).parent / "fixtures" / "cdi_sample.xml"


class UnsupportedFlavorError(ValueError):
    """What the fake raises for a flavor it does not read, as ``ddigraph_core`` does."""


def answer_as_lxml(path: str, flavor: str, **options: Any) -> tuple[list[bytes], bytes]:
    """Answer as the engine must: the lxml engine's chunks and report, encoded."""
    report = ParseReport()
    chunks = ir.parse(
        path,
        flavor=flavor,
        dataset_id=options["dataset_id"],
        dataset_name=options["dataset_name"],
        chunk_size=options["chunk_size"],
        resolve=options["resolve"],
        huge_tree=options["huge_tree"],
        report=report,
        engine="lxml",
    )
    return [msgspec.msgpack.encode(chunk) for chunk in chunks], msgspec.msgpack.encode(report)


def fake_core(monkeypatch: pytest.MonkeyPatch, parse: Any = answer_as_lxml) -> list[dict[str, Any]]:
    """Install a fake ``ddigraph_core`` whose ``parse`` is ``parse``; return its calls.

    By default it answers as the lxml engine does (:func:`answer_as_lxml`).
    """
    calls: list[dict[str, Any]] = []
    module = types.ModuleType("ddigraph_core")

    def recording(path: str, flavor: str, **options: Any) -> Any:
        calls.append({"path": path, "flavor": flavor, **options})
        return parse(path, flavor, **options)

    module.parse = recording  # type: ignore[attr-defined]
    module.UnsupportedFlavorError = UnsupportedFlavorError  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ddigraph_core", module)
    return calls


def test_the_rust_engine_gives_what_ddigraph_core_encodes(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_core(monkeypatch)
    expected_report = ParseReport()
    expected = list(
        ir.parse(CDI, dataset_id="d", chunk_size=3, report=expected_report, engine="lxml")
    )

    report = ParseReport()
    stream = ir.parse(CDI, dataset_id="d", chunk_size=3, report=report, engine="rust")
    assert calls == []  # the file is read when the stream is
    assert list(stream) == expected
    assert report == expected_report
    assert calls == [
        {
            "path": str(CDI),
            "flavor": "cdi",
            "dataset_id": "d",
            "dataset_name": None,
            "chunk_size": 3,
            "resolve": "exact",
            "huge_tree": False,
            "memory_limit": 256 * 2**20,
        }
    ]


def test_the_report_adds_to_the_one_it_is_given(monkeypatch: pytest.MonkeyPatch) -> None:
    found = ParseReport(references=2, resolved=1, unresolved={"not_in_file": 1})
    fake_core(monkeypatch, lambda *_args, **_options: ([], msgspec.msgpack.encode(found)))
    report = ParseReport(references=1, resolved=1, unresolved={"not_in_file": 2})

    assert list(ir.parse(CDI, dataset_id="d", report=report, engine="rust")) == []
    assert report == ParseReport(references=3, resolved=2, unresolved={"not_in_file": 3})


def test_a_safety_limit_is_an_xml_limit_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_options: Any) -> Any:
        raise ValueError("XMLLimitError: cdi_sample.xml:3: a text node is over 10 MB")

    fake_core(monkeypatch, refuse)
    with pytest.raises(XMLLimitError, match=r"^cdi_sample\.xml:3: a text node is over 10 MB$"):
        list(ir.parse(CDI, dataset_id="d", engine="rust"))


def test_another_value_error_stays_one(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_options: Any) -> Any:
        raise ValueError("the rust engine does not read cdi files yet")

    fake_core(monkeypatch, refuse)
    with pytest.raises(ValueError, match="does not read cdi files yet") as raised:
        list(ir.parse(CDI, dataset_id="d", engine="rust"))
    assert not isinstance(raised.value, XMLLimitError)


def test_a_missing_ddigraph_core_is_refused_when_parse_is_called(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)
    with pytest.raises(ImportError, match=r"compiled engine.*pip install --force-reinstall ./rust"):
        ir.parse(CDI, dataset_id="d", engine="rust")


def test_an_unknown_engine_is_refused() -> None:
    with pytest.raises(ValueError, match="Unknown engine 'java'"):
        ir.parse(CDI, dataset_id="d", engine="java")  # type: ignore[arg-type]


# --- engine="auto", the default: rust where it is installed and fits, lxml otherwise -----------


def _lxml(report: ParseReport | None = None, **options: Any) -> list[ir.GraphChunk]:
    return list(ir.parse(CDI, dataset_id="d", report=report, engine="lxml", **options))


def test_auto_reads_with_the_installed_engine_when_the_file_fits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = fake_core(monkeypatch)
    expected = _lxml()

    assert list(ir.parse(CDI, dataset_id="d")) == expected
    assert [call["path"] for call in calls] == [str(CDI)]


def test_auto_reads_with_lxml_without_the_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    """As on ddigraph-core's stand-in, whose import raises ModuleNotFoundError."""
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)

    assert list(ir.parse(CDI, dataset_id="d")) == _lxml()


def test_auto_reads_a_file_whose_peak_passes_the_memory_limit_with_lxml(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = fake_core(monkeypatch)
    peak = CDI.stat().st_size * _rust.PEAK["cdi"]

    assert list(ir.parse(CDI, dataset_id="d", memory_limit=peak - 1)) == _lxml()
    assert calls == []
    assert list(ir.parse(CDI, dataset_id="d", memory_limit=peak)) == _lxml()
    assert len(calls) == 1


def test_auto_reads_a_file_the_engine_refuses_with_lxml_and_one_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*_args: Any, **_options: Any) -> Any:
        raise ValueError("cdi_sample.xml:3:7: not well-formed (invalid token)")

    calls = fake_core(monkeypatch, refuse)
    expected_report = ParseReport()
    expected = _lxml(expected_report)

    report = ParseReport()
    assert list(ir.parse(CDI, dataset_id="d", report=report)) == expected
    assert report == expected_report
    assert len(calls) == 1


def test_auto_raises_a_safety_limit_as_lxml_would(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_options: Any) -> Any:
        raise ValueError("XMLLimitError: cdi_sample.xml:3: a text node is over 10 MB")

    fake_core(monkeypatch, refuse)
    with pytest.raises(XMLLimitError, match="a text node is over 10 MB"):
        list(ir.parse(CDI, dataset_id="d"))


def test_auto_leaves_a_missing_file_to_lxml(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = fake_core(monkeypatch)
    stream = ir.parse(tmp_path / "missing.xml", flavor="cdi", dataset_id="d")

    with pytest.raises(FileNotFoundError):
        list(stream)
    assert calls == []


# --- the functions that parse a file pass the engine on ---------------------------------------


def _read(entry: str, tmp_path: Path, **options: Any) -> object:
    """Run one of the functions that parse a file, on the CDI fixture; return what it gives."""
    import ddigraph
    from ddigraph.backends import graph_chunks

    if entry == "iter_graph":
        return list(ddigraph.iter_graph(CDI, **options))
    if entry == "graph_chunks":
        return list(graph_chunks(CDI, **options))
    if entry == "export":
        result = ddigraph.export(CDI, tmp_path / "out.json", format="json", **options)
        return result.path.read_bytes()
    return ddigraph.preview(CDI, **options)


@pytest.mark.parametrize("entry", ["iter_graph", "graph_chunks", "export", "preview"])
def test_each_function_that_parses_a_file_passes_the_engine_on(
    entry: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = fake_core(monkeypatch)
    expected = _read(entry, tmp_path, engine="lxml")
    assert calls == []

    assert _read(entry, tmp_path, engine="rust") == expected
    assert [(call["path"], call["flavor"]) for call in calls] == [(str(CDI), "cdi")]
