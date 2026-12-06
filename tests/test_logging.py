import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from hypothesis import given, strategies as st
from lxml import etree

import ddigraph
from ddigraph import cli, ir
from ddigraph.config import Settings
from ddigraph.logging import (
    DEFAULT_FORMAT,
    ContextAdapter,
    ExtrasFormatter,
    configure_logging,
    get_logger,
)
from ddigraph.utils.parsing import secure_iterparse

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"

# A port nothing listens on, so a test that tries to connect fails fast.
NO_NEO4J = "bolt://127.0.0.1:1"


@pytest.fixture
def logging_mocks(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[dict[str, Any], list[str | None], MagicMock]:
    basic_config_calls: dict[str, Any] = {}
    logger_mock = MagicMock()
    logger_names: list[str | None] = []

    def fake_basicConfig(**kwargs: Any) -> None:
        basic_config_calls.update(kwargs)

    def fake_getLogger(name: str | None = None) -> MagicMock:
        logger_names.append(name)
        return logger_mock

    monkeypatch.setattr(logging, "basicConfig", fake_basicConfig)
    monkeypatch.setattr(logging, "getLogger", fake_getLogger)
    return basic_config_calls, logger_names, logger_mock


class _Collector(logging.Handler):
    """Keep every record a logger hands it."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def collector() -> Any:
    """Attach a :class:`_Collector` to a fresh logger with no other handler."""
    name = "ddigraph.tests.logging"
    base = logging.getLogger(name)
    handler = _Collector()
    base.addHandler(handler)
    base.setLevel(logging.DEBUG)
    base.propagate = False
    yield name, handler
    base.removeHandler(handler)
    base.propagate = True
    base.setLevel(logging.NOTSET)


def _record(**extra: Any) -> logging.LogRecord:
    record = logging.LogRecord("ddigraph.x", logging.INFO, __file__, 1, "Loaded %s", ("a",), None)
    record.__dict__.update(extra)
    return record


# ----------------------------------------------------------------- configure


def test_configure_logging_uses_settings(
    logging_mocks: tuple[dict[str, Any], list[str | None], MagicMock],
) -> None:
    calls, logger_names, logger_mock = logging_mocks

    settings = Settings(log_level="WARNING")

    configure_logging(settings)

    expected_level = logging.getLevelName(settings.log_level)
    assert set(calls) == {"level", "handlers"}
    assert calls["level"] == expected_level
    assert "ddigraph.logging" in logger_names
    logger_mock.debug.assert_called_once_with(
        "Logging configured",
        extra={"level": expected_level},
    )


def test_configure_logging_installs_the_extras_formatter(
    logging_mocks: tuple[dict[str, Any], list[str | None], MagicMock],
) -> None:
    calls, _, _ = logging_mocks

    configure_logging(Settings())

    [handler] = calls["handlers"]
    assert isinstance(handler, logging.StreamHandler)
    assert isinstance(handler.formatter, ExtrasFormatter)
    assert handler.formatter._fmt == DEFAULT_FORMAT


def test_configure_logging_prints_the_extra_fields_of_a_call() -> None:
    # A fresh interpreter, because the test run's root logger already has handlers.
    code = (
        "from ddigraph.config import Settings\n"
        "from ddigraph.logging import configure_logging, get_logger\n"
        "configure_logging(Settings(log_level='INFO'))\n"
        "get_logger('ddigraph.demo').info('Loaded', extra={'dataset_id': 'demo', 'nodes': 3})\n"
    )

    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, timeout=60
    )

    assert result.stderr.rstrip().endswith("INFO [ddigraph.demo] Loaded dataset_id=demo nodes=3")


# -------------------------------------------------------------------- adapter


def test_get_logger_returns_adapter_with_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base_logger = MagicMock()
    captured_names: list[str | None] = []

    def fake_getLogger(name: str | None = None) -> MagicMock:
        captured_names.append(name)
        return base_logger

    monkeypatch.setattr(logging, "getLogger", fake_getLogger)

    adapter = get_logger("ddigraph.some.module", {"request_id": "abc123"})

    assert isinstance(adapter, ContextAdapter)
    assert isinstance(adapter, logging.LoggerAdapter)
    assert adapter.logger is base_logger
    assert adapter.extra == {"request_id": "abc123"}
    assert captured_names[-1] == "ddigraph.some.module"


def test_a_record_keeps_the_extra_fields_of_the_call(collector: Any) -> None:
    name, handler = collector

    get_logger(name).info("Loaded", extra={"dataset_id": "demo", "nodes": 3})

    [record] = handler.records
    assert record.dataset_id == "demo"
    assert record.nodes == 3


def test_the_call_extra_is_merged_over_the_adapter_extra(collector: Any) -> None:
    name, handler = collector
    logger = get_logger(name, {"request_id": "r1", "dataset_id": "adapter"})

    logger.info("Loaded", extra={"dataset_id": "call"})
    logger.info("Again")

    first, second = handler.records
    assert (first.request_id, first.dataset_id) == ("r1", "call")
    assert (second.request_id, second.dataset_id) == ("r1", "adapter")
    # The call did not change the adapter's own fields.
    assert logger.extra == {"request_id": "r1", "dataset_id": "adapter"}


@pytest.mark.parametrize("key", ["message", "asctime", "name", "lineno"])
def test_an_extra_key_that_names_a_record_attribute_is_prefixed(key: str, collector: Any) -> None:
    name, handler = collector

    # The stdlib raises KeyError for these keys; the adapter must not.
    get_logger(name).warning("Recovered parse error", extra={key: "from-the-call"})

    [record] = handler.records
    assert getattr(record, f"extra_{key}") == "from-the-call"
    assert record.getMessage() == "Recovered parse error"
    assert record.name == name


# ------------------------------------------------------------------ formatter


def test_formatter_prints_extra_fields_sorted_after_the_message() -> None:
    formatter = ExtrasFormatter("%(levelname)s %(message)s")

    line = formatter.format(_record(nodes=3, dataset_id="demo", dry_run=False))

    assert line == "INFO Loaded a dataset_id=demo dry_run=False nodes=3"


def test_formatter_without_extra_fields_matches_the_stdlib_formatter() -> None:
    record = _record()

    assert ExtrasFormatter(DEFAULT_FORMAT).format(record) == logging.Formatter(
        DEFAULT_FORMAT
    ).format(record)


def test_formatter_does_not_repeat_standard_attributes() -> None:
    line = ExtrasFormatter(DEFAULT_FORMAT).format(_record(dataset_id="demo"))

    assert line.endswith("[ddigraph.x] Loaded a dataset_id=demo")
    for attribute in ("levelname=", "name=", "msg=", "args=", "lineno=", "message="):
        assert attribute not in line


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        ("two words", '"two words"'),
        ("", '""'),
        ('say "hi"', '"say \\"hi\\""'),
        ("a=b", '"a=b"'),
        ("line\nbreak", '"line\\nbreak"'),
        ("tab\there", '"tab\\there"'),
        ("nul\x00", '"nul\\u0000"'),
        ("café\u2028", '"caf\\u00e9\\u2028"'),
        ("café", "café"),
        ("café au lait", '"café au lait"'),
        ({"Variable": 3}, "\"{'Variable': 3}\""),
        (None, "None"),
    ],
)
def test_formatter_quotes_values_that_would_break_the_line(value: object, shown: str) -> None:
    line = ExtrasFormatter("%(message)s").format(_record(field=value))

    assert line == f"Loaded a field={shown}"


@given(st.text())
def test_formatter_keeps_any_text_value_on_one_line(value: str) -> None:
    line = ExtrasFormatter("%(message)s").format(_record(field=value))

    rendered = line.removeprefix("Loaded a field=")
    assert line.isprintable()
    # A bare value is the text itself; a quoted one is a JSON string of it.
    assert rendered == value or json.loads(rendered) == value


def test_formatter_puts_the_extra_fields_before_the_traceback() -> None:
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        exc_info = sys.exc_info()
    record = logging.LogRecord("x", logging.ERROR, __file__, 1, "Failed", None, exc_info)
    record.dataset_id = "demo"

    first, *rest = ExtrasFormatter("%(message)s").format(record).splitlines()

    assert first == "Failed dataset_id=demo"
    assert rest[0] == "Traceback (most recent call last):"


# ---------------------------------------------- extras from real code paths


def test_load_extra_reaches_the_handler(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="ddigraph.api")

    ddigraph.load(CODEBOOK, dataset_id="demo", dry_run=True, settings=Settings(neo4j_uri=NO_NEO4J))

    [warning] = [r for r in caplog.records if r.getMessage() == ddigraph.api.DRY_RUN_MESSAGE]
    [loaded] = [r for r in caplog.records if r.getMessage().startswith("Loaded ")]
    assert vars(warning)["dataset_id"] == "demo"
    assert warning.levelno == logging.WARNING
    assert loaded.getMessage() == (
        f"Loaded {CODEBOOK} into dataset demo: 52 nodes (0 stubs), 20 relationships"
    )
    fields = vars(loaded)
    assert (fields["dataset_id"], fields["flavor"], fields["dry_run"]) == ("demo", "codebook", True)


#: One broken file per flavor: a tag left open, so a recovering parse reads past errors.
_BROKEN = {
    "codebook": '<codeBook xmlns="ddi:codebook:2_5"><dataDscr><var ID="V1" name="v1"/>'
    "</dataDscr>\n<oops></codeBook>\n",
    "lifecycle": '<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3">'
    "<Fragment><r:Category><r:Agency>a</r:Agency><r:ID>c</r:ID><r:Version>1</r:Version>"
    "</r:Category></Fragment>\n<oops></FragmentInstance>\n",
    "cdi": '<Wrapper xmlns="http://ddi-cdi/1.0"><Concept>'
    "<Identifier><StringValue>c1</StringValue></Identifier></Concept>\n<oops></Wrapper>\n",
}


@pytest.mark.parametrize("flavor", sorted(_BROKEN))
def test_each_xml_error_a_recovering_parse_reads_past_is_logged_once(
    caplog: pytest.LogCaptureFixture, tmp_path: Path, flavor: str
) -> None:
    # The parser's own message travels as ``parse_error``: ``message`` names a
    # standard record attribute, which the stdlib refuses in ``extra``.
    broken = tmp_path / "broken.xml"
    broken.write_text(_BROKEN[flavor])
    with broken.open("rb") as handle:
        context = secure_iterparse(handle, events=("end",), recover=True)
        for _ in context:
            pass
    expected = [(error.line, error.column, error.message) for error in context.error_log]
    caplog.set_level(logging.WARNING, logger="ddigraph.utils.parsing")

    list(ir.parse(broken, dataset_id="demo"))

    recovered = [r for r in caplog.records if r.getMessage() == "Recovered DDI XML parse error"]
    assert expected
    assert [(r.line, r.column, r.parse_error) for r in recovered] == expected  # type: ignore[attr-defined]
    assert {vars(record)["dataset_id"] for record in recovered} == {"demo"}
    assert all("extra_message" not in vars(record) for record in recovered)


@pytest.mark.parametrize("resolve", ["exact", "fail"])
def test_a_load_logs_each_recovered_error_once(
    caplog: pytest.LogCaptureFixture, tmp_path: Path, resolve: str
) -> None:
    # ``fail`` reads the file twice: once to refuse before writing, once to write.
    broken = tmp_path / "broken.xml"
    broken.write_text(_BROKEN["codebook"])
    caplog.set_level(logging.WARNING, logger="ddigraph.utils.parsing")
    list(ir.parse(broken, dataset_id="demo"))
    once = [r.getMessage() for r in caplog.records]
    caplog.clear()

    ddigraph.load(
        broken,
        dataset_id="demo",
        dry_run=True,
        resolve=resolve,  # type: ignore[arg-type]
        settings=Settings(neo4j_uri="bolt://127.0.0.1:1"),
    )

    recovered = [r for r in caplog.records if r.getMessage() == "Recovered DDI XML parse error"]
    assert len(recovered) == len(once) == 2


def test_a_strict_parse_logs_no_recovered_error(
    caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    valid = tmp_path / "valid.xml"
    valid.write_text('<codeBook><dataDscr><var ID="V1" name="v1"/></dataDscr></codeBook>')
    broken = tmp_path / "broken.xml"
    broken.write_text(_BROKEN["codebook"])
    caplog.set_level(logging.WARNING)

    list(ir.parse(valid, dataset_id="demo"))
    with pytest.raises(etree.XMLSyntaxError):
        list(ir.parse(broken, dataset_id="demo", recover=False))

    assert "Recovered DDI XML parse error" not in caplog.text


def test_graph_extra_reaches_the_handler(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="ddigraph.graph.view")

    list(ddigraph.iter_graph(LIFECYCLE, chunk_size=7))

    [record] = [r for r in caplog.records if r.getMessage() == "Streaming graph view"]
    fields = vars(record)
    assert (fields["flavor"], fields["chunk_size"], fields["path"]) == (
        "lifecycle",
        7,
        str(LIFECYCLE),
    )


def test_rdf_extra_reaches_the_handler(caplog: pytest.LogCaptureFixture) -> None:
    pytest.importorskip("rdflib")
    from ddigraph.rdf.writer import build_graph

    caplog.set_level(logging.INFO, logger="ddigraph.rdf.writer")

    graph = build_graph(ddigraph.iter_graph(LIFECYCLE))

    [record] = [r for r in caplog.records if r.getMessage() == "Built RDF graph"]
    assert vars(record)["triples"] == len(graph) > 0
    assert vars(record)["nodes"] > 0


def test_cli_extra_reaches_the_handler(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level(logging.INFO, logger="ddigraph.cli")

    cli.main(["load", str(CODEBOOK), "--dataset-id", "demo", "--dry-run", "--neo4j-uri", NO_NEO4J])

    [record] = [r for r in caplog.records if r.getMessage() == "Ingestion complete"]
    assert (vars(record)["dataset_id"], vars(record)["nodes_written"]) == ("demo", 52)
    capsys.readouterr()
