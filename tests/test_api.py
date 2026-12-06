"""Tests for the CRUD-simple ``ddigraph`` public API.

``ddigraph.load`` reads a file with ``ddigraph.ir.parse`` (an RDF file with
``ddigraph.rdf.reader.read_graph``) and writes it with the Neo4j lens;
``ddigraph.bootstrap`` runs the lens's DDL. These tests need no server: a
dry run, a refused load and a dry-run bootstrap send no query, which the
stand-in driver below checks. ``tests/test_load_live.py`` runs the writes on
a live Neo4j.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import threading
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from lxml import etree
from neo4j import Driver
from pydantic import SecretStr
from test_ir_engine import fake_core

import ddigraph
import ddigraph.api as api
from ddigraph import ir
from ddigraph.api import LoadResult, _default_dataset_id, _resolve_settings
from ddigraph.config import Settings
from ddigraph.ir.model import ParseReport, Provenance
from ddigraph.lens.memory import MemoryLens
from ddigraph.schema._generated import model

_FIXTURES = Path(__file__).resolve().parent / "fixtures"
_FLAVORS = {
    "codebook_sample.xml": "codebook",
    "fragment_instance.xml": "lifecycle",
    "cdi_sample.xml": "cdi",
}
#: A port nothing listens on: a test that connects fails with ServiceUnavailable.
_NO_NEO4J = "bolt://127.0.0.1:1"
_NAMESPACES = 'xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" xmlns:l="ddi:logicalproduct:3_3"'


class _NoQuerySession:
    def __enter__(self) -> _NoQuerySession:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute_read(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("a query was sent")

    def execute_write(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("a query was sent")


class _NoQueryDriver:
    """A driver whose sessions refuse every query, so a test sees one sent."""

    def __enter__(self) -> _NoQueryDriver:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def session(self, **_kwargs: object) -> _NoQuerySession:
        return _NoQuerySession()


class _RecordingSession:
    def __init__(self, driver: _RecordingDriver) -> None:
        self._driver = driver

    def __enter__(self) -> _RecordingSession:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute_read(self, work: Callable[..., object], *args: object) -> list[str]:
        self._driver.calls.append((work.__name__, args))
        return list(self._driver.names)

    def execute_write(self, work: Callable[..., object], *args: object) -> SimpleNamespace:
        self._driver.calls.append((work.__name__, args))
        return SimpleNamespace(nodes_deleted=0, relationships_deleted=0)


class _RecordingDriver:
    """A driver that records the database of each session and each transaction function.

    A read returns ``names``: the constraints and indexes a ``SHOW`` lists.
    A write deletes nothing, so a purge stops after one batch.
    """

    def __init__(self, names: tuple[str, ...] = ()) -> None:
        self.names = names
        self.databases: list[str | None] = []
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def __enter__(self) -> _RecordingDriver:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def session(self, **kwargs: object) -> _RecordingSession:
        self.databases.append(cast("str | None", kwargs.get("database")))
        return _RecordingSession(self)

    def dataset_rows(self) -> list[dict[str, Any]]:
        """Return the Dataset node rows the recorded writes set."""
        return [
            row
            for name, args in self.calls
            if name == "_write"
            for statement, rows in cast(Any, args[0]).statements
            if "SET n:Dataset" in statement
            for row in rows
        ]


@pytest.fixture
def no_queries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every driver ``ddigraph.load`` and ``ddigraph.bootstrap`` build refuse queries."""
    monkeypatch.setattr(api, "_sync_driver", lambda _settings: _NoQueryDriver())


def _dry_run(path: Path, **options: Any) -> LoadResult:
    return ddigraph.load(path, dry_run=True, settings=Settings(neo4j_uri=_NO_NEO4J), **options)


def _versioned(tmp_path: Path) -> Path:
    """A DDI-L file: Category X 1.9, and a CodeList that names X version 2."""
    category = (
        "<l:Category><r:Agency>a</r:Agency><r:ID>X</r:ID><r:Version>1.9</r:Version></l:Category>"
    )
    reference = (
        "<r:CategoryReference><r:Agency>a</r:Agency><r:ID>X</r:ID><r:Version>2</r:Version>"
        "<r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference>"
    )
    code_list = (
        "<l:CodeList><r:Agency>a</r:Agency><r:ID>cl</r:ID><r:Version>1</r:Version>"
        f"<l:Code>{reference}</l:Code></l:CodeList>"
    )
    path = tmp_path / "versioned.xml"
    path.write_text(
        f"<FragmentInstance {_NAMESPACES}><Fragment>{category}</Fragment>"
        f"<Fragment>{code_list}</Fragment></FragmentInstance>",
        encoding="utf-8",
    )
    return path


def _unresolvable(tmp_path: Path) -> Path:
    """A DDI-L file of six categories, then a code list that names a missing one."""
    categories = "".join(
        f"<Fragment><l:Category><r:Agency>a</r:Agency><r:ID>C{n}</r:ID>"
        "<r:Version>1</r:Version></l:Category></Fragment>"
        for n in range(6)
    )
    reference = (
        "<r:CategoryReference><r:Agency>a</r:Agency><r:ID>MISSING</r:ID>"
        "<r:Version>2</r:Version><r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference>"
    )
    code_list = (
        "<Fragment><l:CodeList><r:Agency>a</r:Agency><r:ID>cl</r:ID><r:Version>1</r:Version>"
        f"<l:Code>{reference}</l:Code></l:CodeList></Fragment>"
    )
    path = tmp_path / "unresolvable.xml"
    path.write_text(
        f"<FragmentInstance {_NAMESPACES}>{categories}{code_list}</FragmentInstance>",
        encoding="utf-8",
    )
    return path


def _late_conflict(tmp_path: Path) -> Path:
    """A DDI-L file of five categories, one per line, whose last one repeats C3.

    It holds no reference, so ``resolve="fail"`` has nothing to refuse.
    """
    categories = "\n".join(
        f"<Fragment><l:Category><r:Agency>a</r:Agency><r:ID>C{n}</r:ID>"
        "<r:Version>1</r:Version></l:Category></Fragment>"
        for n in (0, 1, 2, 3, 3)
    )
    path = tmp_path / "late_conflict.xml"
    path.write_text(
        f"<FragmentInstance {_NAMESPACES}>\n{categories}\n</FragmentInstance>", encoding="utf-8"
    )
    return path


def test_public_surface_is_importable() -> None:
    """The CRUD entry points are accessible directly from ``ddigraph``."""
    assert callable(ddigraph.load)
    assert callable(ddigraph.aload)
    assert callable(ddigraph.detect)
    assert callable(ddigraph.bootstrap)
    assert callable(ddigraph.abootstrap)
    assert ddigraph.LoadResult is LoadResult


def test_load_result_reports_what_the_lens_and_the_parse_report_give() -> None:
    assert [field.name for field in dataclasses.fields(LoadResult)] == [
        "flavor",
        "target",
        "dataset_id",
        "nodes_written",
        "relationships_written",
        "stubs",
        "references",
        "resolved",
        "unresolved",
        "conflicts",
        "duration_s",
        "dry_run",
        "nodes_removed",
        "relationships_removed",
        "generation",
        "delta_from",
    ]


def test_a_load_result_removed_nothing_and_has_no_generation_by_default() -> None:
    result = LoadResult(
        flavor="codebook",
        target="bolt://localhost:7687",
        dataset_id="d",
        nodes_written=1,
        relationships_written=0,
        stubs=0,
        references=0,
        resolved=0,
        unresolved={},
        conflicts=[],
        duration_s=0.0,
        dry_run=False,
    )

    assert (result.nodes_removed, result.relationships_removed) == (0, 0)
    assert (result.generation, result.delta_from) == (None, None)


def test_default_dataset_id_uses_file_stem() -> None:
    """A missing ``dataset_id`` is synthesised from the file stem."""
    assert _default_dataset_id("survey.xml") == "survey"
    assert _default_dataset_id("/path/to/Labour Force Survey.xml") == "Labour_Force_Survey"
    assert _default_dataset_id("/path/to/.xml") == "default"


def test_resolve_settings_honors_target_override() -> None:
    """A non-None ``target`` overrides the settings' ``neo4j_uri``."""
    base = Settings(neo4j_uri="bolt://default:7687")
    resolved, uri = _resolve_settings("bolt://override:7687", base)
    assert uri == "bolt://override:7687"
    assert resolved.neo4j_uri == "bolt://override:7687"
    # The original Settings is left untouched (model_copy is non-mutating).
    assert base.neo4j_uri == "bolt://default:7687"


def test_resolve_settings_falls_back_to_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """With no target and no settings, env vars drive the URI."""
    monkeypatch.setenv("DDIGRAPH_NEO4J_URI", "bolt://from-env:7687")
    monkeypatch.setenv("DDIGRAPH_NEO4J_USER", "envuser")
    monkeypatch.setenv("DDIGRAPH_NEO4J_PASSWORD", "envpass")
    resolved, uri = _resolve_settings(None, None)
    assert uri == "bolt://from-env:7687"
    assert resolved.neo4j_user == "envuser"


def test_detect_returns_typed_literal() -> None:
    """``detect`` narrows the raw string to a typed ``FlavorName``."""
    for fixture, flavor in _FLAVORS.items():
        assert ddigraph.detect(_FIXTURES / fixture) == flavor


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("source", ["argument", "settings", "environment"])
@pytest.mark.parametrize("fixture", sorted(_FLAVORS))
def test_a_dry_run_sends_no_query(
    monkeypatch: pytest.MonkeyPatch, fixture: str, source: str
) -> None:
    """Whichever switch asks for it, a dry run sends nothing, a replace's purge included."""
    dry_run = source == "argument"
    settings = Settings(dry_run=source == "settings")
    if source == "environment":
        monkeypatch.setenv("DDIGRAPH_DRY_RUN", "true")
        settings = Settings()

    result = ddigraph.load(_FIXTURES / fixture, dry_run=dry_run, replace=True, settings=settings)

    assert result.dry_run is True
    assert result.flavor == _FLAVORS[fixture]
    assert result.nodes_written > 0


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("fixture", sorted(_FLAVORS))
def test_the_counts_are_the_lens_counts_and_the_parse_report(fixture: str) -> None:
    path = _FIXTURES / fixture
    report = ParseReport()
    expected = MemoryLens().write(
        ir.parse(path, dataset_id="ds", report=report), dataset_id="ds", dry_run=True
    )

    result = _dry_run(path, dataset_id="ds")

    assert (result.nodes_written, result.relationships_written, result.stubs) == (
        expected.nodes,
        expected.relationships,
        expected.stubs,
    )
    assert (result.references, result.resolved, result.unresolved) == (
        report.references,
        report.resolved,
        report.unresolved,
    )
    assert result.conflicts == report.conflicts
    assert result.target == _NO_NEO4J


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("fixture", sorted(_FLAVORS))
def test_the_dataset_id_defaults_to_the_file_stem_for_every_flavor(fixture: str) -> None:
    assert _dry_run(_FIXTURES / fixture).dataset_id == Path(fixture).stem


@pytest.mark.usefixtures("no_queries")
def test_the_dataset_id_is_stripped_and_a_blank_one_refused() -> None:
    path = _FIXTURES / "fragment_instance.xml"

    assert _dry_run(path, dataset_id="  survey  ").dataset_id == "survey"
    assert _dry_run(path, dataset_id="").dataset_id == "fragment_instance"
    with pytest.raises(ValueError, match="non-empty"):
        _dry_run(path, dataset_id="   ")


@pytest.mark.usefixtures("no_queries")
def test_conflicts_are_reported_and_the_first_element_kept(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``codebook_sample.xml`` repeats three IDs; without strict parsing it still loads."""
    with caplog.at_level(logging.WARNING, logger="ddigraph.api"):
        result = _dry_run(_FIXTURES / "codebook_sample.xml", dataset_id="ds")

    assert sorted(conflict.label for conflict in result.conflicts) == [
        "Category",
        "QuestionItem",
        "Universe",
    ]
    for conflict in result.conflicts:
        assert conflict.kept is not None and conflict.dropped is not None
        assert (conflict.kept.line or 0) < (conflict.dropped.line or 0)
    assert "3 elements of" in caplog.text


def test_strict_parsing_refuses_conflicts_before_anything_is_purged() -> None:
    """The file is read once without writing; a purge would hit the closed port first."""
    settings = Settings(neo4j_uri=_NO_NEO4J, strict_parsing=True)

    with pytest.raises(ValueError, match="3 elements claim the key") as refused:
        ddigraph.load(
            _FIXTURES / "codebook_sample.xml", dataset_id="ds", replace=True, settings=settings
        )

    assert "QuestionItem" in str(refused.value)
    assert "line 64 (the one at line 35 is kept)" in str(refused.value)


def test_strict_parsing_names_ten_conflicts_and_counts_the_rest(tmp_path: Path) -> None:
    variables = "".join(f'<var ID="v{n % 2}" name="X{n}"/>' for n in range(14))
    path = tmp_path / "repeated.xml"
    path.write_text(f"<codeBook><dataDscr>{variables}</dataDscr></codeBook>", encoding="utf-8")

    with pytest.raises(ValueError, match=r"12 elements claim .* \(and 2 more\)\.") as refused:
        ddigraph.load(path, settings=Settings(neo4j_uri=_NO_NEO4J, strict_parsing=True))

    assert str(refused.value).count("Variable ") == 10


def test_strict_parsing_reads_the_whole_file_before_the_purge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The conflict is in the last chunk; neither the purge nor a write runs before it."""
    driver = _RecordingDriver()
    monkeypatch.setattr(api, "_sync_driver", lambda _settings: driver)
    path = _late_conflict(tmp_path)
    report = ParseReport()
    chunks = iter(ir.parse(path, dataset_id="ds", chunk_size=1, report=report, engine="lxml"))
    next(chunks)
    assert report.conflicts == []
    assert len(list(chunks)) > 1 and len(report.conflicts) == 1

    with pytest.raises(ValueError, match="1 elements claim the key") as refused:
        ddigraph.load(
            path,
            dataset_id="ds",
            replace=True,
            settings=Settings(chunk_size=1, strict_parsing=True),
        )

    assert "Category" in str(refused.value)
    assert "line 6 (the one at line 5 is kept)" in str(refused.value)
    assert driver.calls == []


@pytest.mark.usefixtures("no_queries")
def test_resolve_fail_without_strict_parsing_keeps_the_first_of_a_conflict(
    tmp_path: Path,
) -> None:
    """``fail`` refuses unresolved references only; a conflict is reported, as by ``exact``."""
    path = _late_conflict(tmp_path)

    result = _dry_run(path, resolve="fail")

    kept, dropped = (Provenance(path.as_posix(), "lifecycle", line) for line in (5, 6))
    assert [(conflict.label, conflict.kept, conflict.dropped) for conflict in result.conflicts] == [
        ("Category", kept, dropped)
    ]
    assert result.conflicts == _dry_run(path).conflicts
    assert result.nodes_written == 5  # the Dataset node and four categories


@pytest.mark.usefixtures("no_queries")
def test_strict_parsing_loads_a_file_without_conflicts() -> None:
    settings = Settings(strict_parsing=True)
    result = ddigraph.load(_FIXTURES / "fragment_instance.xml", dry_run=True, settings=settings)

    assert result.conflicts == []
    assert result.nodes_written > 0


@pytest.mark.parametrize("strict", [False, True])
def test_strict_parsing_raises_on_a_syntax_error_before_anything_is_purged(
    tmp_path: Path, strict: bool
) -> None:
    path = tmp_path / "broken.xml"
    path.write_text('<codeBook><dataDscr><var ID="v1"><labl>Open', encoding="utf-8")
    settings = Settings(neo4j_uri=_NO_NEO4J, strict_parsing=strict)

    if strict:
        with pytest.raises(etree.XMLSyntaxError):
            ddigraph.load(path, replace=True, settings=settings)
    else:
        assert ddigraph.load(path, dry_run=True, settings=settings).nodes_written > 0


def test_a_ddi_instance_is_refused_before_anything_is_purged(tmp_path: Path) -> None:
    """The first chunk is read before the purge, and it checks the root."""
    path = tmp_path / "instance.xml"
    path.write_text('<DDIInstance xmlns="ddi:instance:3_3"/>', encoding="utf-8")

    with pytest.raises(ValueError, match="FragmentInstance"):
        ddigraph.load(path, replace=True, settings=Settings(neo4j_uri=_NO_NEO4J))


@pytest.mark.usefixtures("no_queries")
def test_a_replace_in_a_dry_run_skips_the_purge(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="ddigraph.api"):
        _dry_run(_FIXTURES / "cdi_sample.xml", replace=True)

    assert "skipping purge step" in caplog.text


@pytest.mark.usefixtures("no_queries")
def test_resolve_reaches_the_parser(tmp_path: Path) -> None:
    path = _versioned(tmp_path)

    exact = _dry_run(path)
    latest = _dry_run(path, resolve="latest-declared")

    assert (exact.stubs, exact.resolved, exact.unresolved) == (1, 0, {"version_not_in_file": 1})
    assert (latest.stubs, latest.resolved, latest.unresolved) == (0, 1, {})
    with pytest.raises(ValueError, match="refers to urn:ddi:a:X:2"):
        _dry_run(path, resolve="fail")
    with pytest.raises(ValueError, match="Unknown resolve"):
        _dry_run(path, resolve="newest")


@pytest.mark.parametrize("replace", [False, True])
def test_resolve_fail_refuses_the_file_before_anything_is_purged_or_written(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, replace: bool
) -> None:
    """The reference is in the last chunk; the six categories before it stay unwritten."""
    driver = _RecordingDriver()
    monkeypatch.setattr(api, "_sync_driver", lambda _settings: driver)

    with pytest.raises(ValueError, match="refers to urn:ddi:a:MISSING:2"):
        ddigraph.load(
            _unresolvable(tmp_path),
            dataset_id="ds",
            replace=replace,
            resolve="fail",
            settings=Settings(chunk_size=2),
        )

    assert driver.calls == []


def test_a_replace_refuses_a_file_before_the_purge_wherever_the_spec_does(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The element the spec has no label for is in the last chunk; nothing runs before it."""
    driver = _RecordingDriver()
    monkeypatch.setattr(api, "_sync_driver", lambda _settings: driver)
    path = _late_conflict(tmp_path)
    unknown = "<Fragment><l:CustomThing><r:Agency>a</r:Agency><r:ID>X</r:ID></l:CustomThing>"
    end = "</Fragment></FragmentInstance>"
    path.write_text(path.read_text().replace("</FragmentInstance>", unknown + end))

    with pytest.raises(ValueError, match="<CustomThing> is not a DDI-L element"):
        ddigraph.load(path, dataset_id="ds", replace=True, settings=Settings(chunk_size=2))

    assert driver.calls == []


def _run(entry: str, path: Path, **options: Any) -> LoadResult:
    if entry == "aload":
        return asyncio.run(ddigraph.aload(path, **options))
    return ddigraph.load(path, **options)


@pytest.mark.parametrize("entry", ["load", "aload"])
def test_load_and_aload_pass_on_every_option(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, entry: str
) -> None:
    """The target, the dataset, the chunk size, the database and ``resolve`` reach the write."""
    driver = _RecordingDriver()
    threads: list[threading.Thread] = []

    def build(_settings: Settings) -> _RecordingDriver:
        threads.append(threading.current_thread())
        return driver

    monkeypatch.setattr(api, "_sync_driver", build)
    path = _versioned(tmp_path)
    chunks = list(ir.parse(path, dataset_id="ds", chunk_size=1, resolve="latest-declared"))
    assert len(list(ir.parse(path, dataset_id="ds"))) == 1 < len(chunks)

    result = _run(
        entry,
        path,
        target="bolt://other:7687",
        dataset_id="ds",
        dataset_name="Survey",
        replace=True,
        resolve="latest-declared",
        settings=Settings(chunk_size=1, neo4j_database="graphs"),
    )

    assert (result.target, result.dataset_id, result.stubs, result.dry_run) == (
        "bolt://other:7687",
        "ds",
        0,
        False,
    )
    # The purge drops the dataset's :DDILoad marker, then its members, then its Dataset node;
    # the write drops the marker again before its first chunk.
    assert [name for name, _args in driver.calls] == [
        "_drop_marker",
        "_counters",
        "_counters",
        "_drop_marker",
        *["_write"] * len(chunks),
    ]
    assert driver.calls[3][1] == ("ds",)
    assert driver.databases == ["graphs", "graphs"]  # the purge's session, then the write's
    assert [row.get("name") for row in driver.dataset_rows()] == ["Survey"]
    assert (threads[0] is threading.main_thread()) == (entry == "load")


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("entry", ["load", "aload"])
@pytest.mark.parametrize("strict", [False, True])
def test_the_memory_limit_reaches_every_parse(
    monkeypatch: pytest.MonkeyPatch, entry: str, strict: bool
) -> None:
    """``settings.memory_limit_mb`` is the parse's sorting memory, in bytes, on each read."""
    limits: list[int] = []
    parse = ir.parse

    def recording(*args: Any, **options: Any) -> Any:
        limits.append(options["memory_limit"])
        return parse(*args, **options)

    monkeypatch.setattr(ir, "parse", recording)
    settings = Settings(neo4j_uri=_NO_NEO4J, memory_limit_mb=32, strict_parsing=strict)
    _run(entry, _FIXTURES / "fragment_instance.xml", dry_run=True, settings=settings)

    assert limits == [32 * 2**20] * (2 if strict else 1)


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("entry", ["load", "aload"])
@pytest.mark.parametrize("strict", [False, True])
def test_the_engine_reads_every_parse(
    monkeypatch: pytest.MonkeyPatch, entry: str, strict: bool
) -> None:
    """``settings.engine`` reads the file, on each read, and loads what lxml would."""
    calls = fake_core(monkeypatch)
    path = _FIXTURES / "fragment_instance.xml"
    lxml = Settings(neo4j_uri=_NO_NEO4J, engine="lxml")
    expected = _run(entry, path, dry_run=True, settings=lxml)
    assert calls == []

    settings = Settings(neo4j_uri=_NO_NEO4J, engine="rust", strict_parsing=strict)
    result = _run(entry, path, dry_run=True, settings=settings)

    assert [call["path"] for call in calls] == [str(path)] * (2 if strict else 1)
    assert (result.nodes_written, result.relationships_written) == (
        expected.nodes_written,
        expected.relationships_written,
    )


def test_export_and_preview_pass_on_the_memory_limit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    limits: list[int] = []
    parse = ir.parse

    def recording(*args: Any, **options: Any) -> Any:
        limits.append(options["memory_limit"])
        return parse(*args, **options)

    monkeypatch.setattr(ir, "parse", recording)
    source = _FIXTURES / "fragment_instance.xml"
    ddigraph.export(source, tmp_path / "out.json", format="json", memory_limit=2**20)
    ddigraph.preview(source, memory_limit=2**21)
    ddigraph.export(source, tmp_path / "default.json", format="json")
    ddigraph.preview(source)

    assert limits == [2**20, 2**21, 256 * 2**20, 256 * 2**20]


def test_export_and_preview_refuse_a_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.xml"
    with pytest.raises(ValueError, match="must reference a readable file"):
        ddigraph.export(missing, tmp_path / "out.json", format="json")
    with pytest.raises(ValueError, match="must reference a readable file"):
        ddigraph.preview(missing)


@pytest.mark.usefixtures("no_queries")
def test_an_rdf_file_loads_into_the_dataset_it_names(tmp_path: Path) -> None:
    pytest.importorskip("rdflib")
    from ddigraph.lens.rdf import RDFLens

    lens = RDFLens()
    written = lens.write(
        ir.parse(_FIXTURES / "codebook_sample.xml", dataset_id="demo"), dataset_id="demo"
    )
    path = tmp_path / "graph.ttl"
    lens.graph.serialize(destination=str(path), format="turtle")

    result = _dry_run(path)

    assert (result.flavor, result.dataset_id) == ("rdf", "demo")
    assert (result.nodes_written, result.relationships_written) == (
        written.nodes,
        written.relationships,
    )
    assert _dry_run(path, dataset_id=" demo ").dataset_id == "demo"
    with pytest.raises(ValueError, match="holds no dataset 'other'"):
        _dry_run(path, dataset_id="other")
    with pytest.raises(ValueError, match="Unknown resolve 'bogus'"):
        _dry_run(path, resolve="bogus")


@pytest.mark.usefixtures("no_queries")
def test_aload_runs_load_in_a_worker_thread() -> None:
    path = _FIXTURES / "fragment_instance.xml"

    result = asyncio.run(ddigraph.aload(path, dry_run=True, settings=Settings()))

    expected = _dry_run(path)
    assert dataclasses.replace(result, duration_s=0, target="") == dataclasses.replace(
        expected, duration_s=0, target=""
    )


@pytest.mark.usefixtures("no_queries")
def test_a_dry_run_bootstrap_returns_the_ddl_and_runs_nothing() -> None:
    assert ddigraph.bootstrap(dry_run=True, settings=Settings()) == list(model.DDL)
    assert asyncio.run(ddigraph.abootstrap(dry_run=True, settings=Settings())) == list(model.DDL)


@pytest.mark.parametrize("dry_run", [True, False])
def test_abootstrap_passes_on_every_option(monkeypatch: pytest.MonkeyPatch, dry_run: bool) -> None:
    driver = _RecordingDriver(names=("concept_name", "ddigraph_key"))
    targets: list[str] = []

    def build(settings: Settings) -> _RecordingDriver:
        targets.append(settings.neo4j_uri)
        return driver

    monkeypatch.setattr(api, "_sync_driver", build)

    statements = asyncio.run(
        ddigraph.abootstrap(
            target="bolt://other:7687",
            drop_legacy=True,
            dry_run=dry_run,
            settings=Settings(neo4j_database="graphs"),
        )
    )

    drops = ["DROP CONSTRAINT `concept_name` IF EXISTS", "DROP INDEX `concept_name` IF EXISTS"]
    assert statements == [*drops, *model.DDL]
    ran = [] if dry_run else ["run"] * len(statements)
    assert [name for name, _args in driver.calls] == ["_names", "_names", *ran]
    assert set(driver.databases) == {"graphs"}
    assert targets == ["bolt://other:7687"]


def test_bootstrap_passes_the_database_and_the_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []

    def fake(driver: object, **kwargs: object) -> list[str]:
        calls.append(kwargs)
        return ["DDL"]

    monkeypatch.setattr(api, "_sync_driver", lambda _settings: _NoQueryDriver())
    monkeypatch.setattr(api, "bootstrap_schema", fake)
    settings = Settings(neo4j_database="graphs", transaction_timeout=7.5)

    assert ddigraph.bootstrap(drop_legacy=True, settings=settings) == ["DDL"]
    assert calls == [
        {
            "database": "graphs",
            "drop_legacy": True,
            "dry_run": False,
            "transaction_timeout": 7.5,
        }
    ]


def test_the_driver_applies_tls_settings() -> None:
    """TLS and pool settings, from ``Settings`` or the environment, reach the driver.

    Building a driver does not connect, so no server is needed.
    """
    settings = Settings(
        neo4j_uri=_NO_NEO4J, encrypted=True, trusted_certificates="TRUST_ALL_CERTIFICATES"
    )

    driver = api._sync_driver(settings)
    try:
        assert driver.encrypted is True
    finally:
        driver.close()


def test_the_driver_logs_in_with_the_configured_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    def fake_driver(uri: str, **kwargs: object) -> None:
        calls.append(kwargs)

    monkeypatch.setattr(api, "GraphDatabase", SimpleNamespace(driver=fake_driver))

    api._sync_driver(Settings(neo4j_user="alice", neo4j_password=SecretStr("s3cret")))

    assert [call["auth"] for call in calls] == [("alice", "s3cret")]


def test_load_goes_through_the_driver_it_builds(monkeypatch: pytest.MonkeyPatch) -> None:
    """``load`` hands ``_load`` the driver built from its settings, and closes it."""
    seen: list[object] = []
    closed: list[bool] = []

    class _Driver(_NoQueryDriver):
        def __exit__(self, *_exc: object) -> None:
            closed.append(True)

    driver = _Driver()
    monkeypatch.setattr(api, "_sync_driver", lambda settings: driver)

    sentinel = cast(LoadResult, object())

    def fake_load(given: Driver, path: object, **kwargs: Any) -> LoadResult:
        seen.append(given)
        seen.append(kwargs["settings"].neo4j_uri)
        return sentinel

    monkeypatch.setattr(api, "_load", fake_load)

    assert ddigraph.load("x.xml", target="bolt://other:7687") is sentinel
    assert seen == [driver, "bolt://other:7687"]
    assert closed == [True]
