"""``ddigraph.load`` through the store, without a database.

A fake driver records each transaction a load runs, and answers every read
with nothing: no ``:DDILoad`` marker, and no ``:DDINode``. So these tests
check what a load does before and around Neo4j: what it reads and refuses,
what it writes to the store, and the statements it sends. The deltas
themselves are checked on a live server in ``tests/test_delta_live.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ddigraph import api, ir
from ddigraph.config import Settings
from ddigraph.lens import neo4j as lens_neo4j
from ddigraph.schema._generated import model
from ddigraph.store import Delta, Store

FIXTURES = Path(__file__).parent / "fixtures"
#: Three of its elements claim the key of an earlier one.
CONFLICTING = FIXTURES / "codebook_sample.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"


class _Session:
    def __init__(self, driver: _Driver) -> None:
        self._driver = driver

    def __enter__(self) -> _Session:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute_read(self, work: Callable[..., object], *args: Any) -> list[dict[str, Any]]:
        self._driver.calls.append((work.__name__, args))
        return self._driver.answers.get(args[0], [])

    def execute_write(self, work: Callable[..., object], *args: Any) -> SimpleNamespace:
        self._driver.calls.append((work.__name__, args))
        return SimpleNamespace(nodes_deleted=0, relationships_deleted=0)


class _Driver:
    """A driver whose reads find nothing, unless ``answers`` gives a query's records."""

    def __init__(self, answers: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.answers = answers or {}

    def session(self, **_kwargs: object) -> _Session:
        return _Session(self)

    def names(self) -> list[str]:
        return [name for name, _args in self.calls]


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    options: dict[str, Any] = {"use_store": True, "store_dir": tmp_path / "store"}
    return Settings(neo4j_uri="bolt://127.0.0.1:1", **(options | overrides))


def _load(driver: _Driver, path: str | Path, settings: Settings, **options: Any) -> api.LoadResult:
    arguments: dict[str, Any] = {
        "flavor": None,
        "dataset_id": None,
        "dataset_name": None,
        "dry_run": False,
        "replace": False,
        "resolve": "exact",
    }
    return api._load(driver, path, settings=settings, **(arguments | options))  # type: ignore[arg-type]


def test_each_merge_statement_has_a_create_twin() -> None:
    """``--fresh`` writes with the twins: each MERGE of a row becomes a CREATE."""
    statements = [
        *model.NODE_CYPHER.values(),
        *model.STUB_CYPHER.values(),
        *model.RELATIONSHIP_CYPHER.values(),
        lens_neo4j._MEMBERSHIP,
    ]
    for statement in statements:
        created = lens_neo4j._created(statement)

        assert statement.count("MERGE ") == 1, statement
        assert "MERGE" not in created and "ON CREATE" not in created, created
        assert created == statement.replace("MERGE ", "CREATE ").replace("ON CREATE SET", "SET")


def test_a_load_through_the_store_writes_a_generation_then_the_whole_graph(
    tmp_path: Path,
) -> None:
    """With no marker, the dataset is purged and the generation written; the marker moves last."""
    driver = _Driver()

    result = _load(driver, LIFECYCLE, _settings(tmp_path, chunk_size=3))

    store = Store(tmp_path / "store")
    [generation] = store.generations("fragment_instance")
    assert (result.generation, result.delta_from) == (1, None)
    assert (result.nodes_written, result.relationships_written) == (7, 6)
    assert (generation.nodes.rows, generation.relationships.rows) == (7, 6)
    assert driver.names() == [
        "_records",  # the marker: none
        "_drop_marker",  # the marker goes before the first write
        "_drop_marker",  # the purge: the marker again,
        "_counters",  # then the dataset's members,
        "_counters",  # then its Dataset node
        *["_write"] * 5,  # 7 nodes, 3 to a batch, then 6 relationships
        "_counters",  # the marker moves
    ]
    statement, parameters = driver.calls[-1][1]
    assert statement == lens_neo4j._MOVE_MARKER
    assert parameters == {
        "dataset_id": "fragment_instance",
        "generation": 1,
        "key_scheme": generation.key_scheme,
        "updated": generation.created,
    }


def test_a_delta_drops_the_marker_before_its_first_write(tmp_path: Path) -> None:
    """So a delta stopped part way leaves no marker, and the next load writes the whole graph."""
    settings = _settings(tmp_path)
    _load(_Driver(), LIFECYCLE, settings)
    [first] = Store(tmp_path / "store").generations("fragment_instance")
    marker = {
        "generation": 1,
        "key_scheme": first.key_scheme,
        "updated": SimpleNamespace(to_native=lambda: first.created),
    }
    edited = tmp_path / LIFECYCLE.name
    edited.write_text(LIFECYCLE.read_text(encoding="utf-8").replace("Under 18", "Under 21"))
    driver = _Driver({lens_neo4j._MARKER: [marker]})

    result = _load(driver, edited, settings)

    assert result.delta_from == 1
    names = driver.names()
    assert names[:2] == ["_records", "_drop_marker"] and "_write" in names[2:-1]
    assert driver.calls[-1][1][0] == lens_neo4j._MOVE_MARKER


def test_a_fresh_load_creates_everything_into_an_empty_database(tmp_path: Path) -> None:
    driver = _Driver()

    result = _load(driver, LIFECYCLE, _settings(tmp_path), fresh=True)

    assert (result.generation, result.delta_from, result.nodes_written) == (1, None, 7)
    # No marker read; a marker, if any, goes before the first write.
    assert driver.names() == ["_records", "_drop_marker", "_write", "_write", "_counters"]
    assert driver.calls[0][1][0] == lens_neo4j._ANY_NODE
    statements = [
        statement
        for name, (batch, *_rest) in driver.calls
        if name == "_write"
        for statement, _rows in batch.statements
    ]
    assert statements and all("MERGE" not in statement for statement in statements)
    assert all(
        "CREATE (" in statement for statement in statements if "SET d.source" not in statement
    )


def test_a_fresh_load_is_refused_when_the_database_holds_a_node(tmp_path: Path) -> None:
    driver = _Driver({lens_neo4j._ANY_NODE: [{"key": "x"}]})

    with pytest.raises(ValueError, match="must hold no :DDINode, and it holds some"):
        _load(driver, LIFECYCLE, _settings(tmp_path), fresh=True)

    assert driver.names() == ["_records"]
    assert not (tmp_path / "store").exists()


def test_a_fresh_load_needs_the_store(tmp_path: Path) -> None:
    driver = _Driver()

    with pytest.raises(ValueError, match="A fresh load writes through the store"):
        _load(driver, LIFECYCLE, _settings(tmp_path, use_store=False), fresh=True)

    assert driver.calls == []


def test_a_dry_run_writes_nothing_to_the_store(tmp_path: Path) -> None:
    driver = _Driver()

    result = _load(driver, LIFECYCLE, _settings(tmp_path, dry_run=True))

    assert (result.dry_run, result.generation, result.nodes_written) == (True, None, 7)
    assert driver.calls == []
    assert list(tmp_path.iterdir()) == []


def _refused(tmp_path: Path, driver: _Driver, dataset_id: str) -> None:
    """Check that a refused load wrote nothing to Neo4j, and no generation to the store."""
    assert driver.calls == []
    store = Store(tmp_path / "store")
    assert (store.head(dataset_id), store.generations(dataset_id), store.datasets()) == (
        None,
        [],
        [],
    )


def test_a_strict_load_refuses_conflicts_before_anything_is_written(tmp_path: Path) -> None:
    driver = _Driver()

    with pytest.raises(ValueError, match="3 elements claim the key of an earlier element"):
        _load(driver, CONFLICTING, _settings(tmp_path, strict_parsing=True))

    _refused(tmp_path, driver, "codebook_sample")
    result = _load(driver, CONFLICTING, _settings(tmp_path))
    assert (result.generation, len(result.conflicts)) == (1, 3)


def test_a_strict_load_refuses_an_xml_syntax_error_before_anything_is_written(
    tmp_path: Path,
) -> None:
    broken = tmp_path / "broken.xml"
    broken.write_text(LIFECYCLE.read_text(encoding="utf-8")[:-20], encoding="utf-8")
    driver = _Driver()

    with pytest.raises(SyntaxError):
        _load(driver, broken, _settings(tmp_path, strict_parsing=True))

    _refused(tmp_path, driver, "broken")


def test_a_load_resolve_fail_refuses_before_anything_is_written(tmp_path: Path) -> None:
    driver = _Driver()

    with pytest.raises(ValueError, match="not in the file"):
        _load(driver, FIXTURES / "ir_cdi_valid.xml", _settings(tmp_path), resolve="fail")

    _refused(tmp_path, driver, "ir_cdi_valid")


def test_a_load_of_a_dataset_another_process_writes_is_refused_before_it_reads_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver = _Driver()
    read: list[Path] = []
    parse = ir.parse

    def parsing(path: Path, **options: Any) -> Iterator[ir.GraphChunk]:
        read.append(path)
        yield from parse(path, **options)

    monkeypatch.setattr(ir, "parse", parsing)
    with Store(tmp_path / "store").lock("fragment_instance"):
        with pytest.raises(ValueError, match="Another process is writing dataset"):
            _load(driver, LIFECYCLE, _settings(tmp_path))

    assert read == []
    _refused(tmp_path, driver, "fragment_instance")


def test_the_parse_and_the_store_each_get_half_the_memory_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The file is read once, even under strict parsing, which reads it twice without the store."""
    limits: list[tuple[str, int]] = []
    parse, write = ir.parse, Store.write

    def parsing(*args: Any, **options: Any) -> Iterator[ir.GraphChunk]:
        limits.append(("parse", options["memory_limit"]))
        return parse(*args, **options)

    def writing(self: Store, dataset_id: str, chunks: Any, *, memory_limit: int) -> int:
        limits.append(("store", memory_limit))
        return write(self, dataset_id, chunks, memory_limit=memory_limit)

    monkeypatch.setattr(ir, "parse", parsing)
    monkeypatch.setattr(Store, "write", writing)
    settings = _settings(tmp_path, memory_limit_mb=32, strict_parsing=True)

    _load(_Driver(), LIFECYCLE, settings)

    assert limits == [("parse", 16 * 2**20), ("store", 16 * 2**20)]


def test_provenance_holds_the_absolute_path_however_the_load_spells_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two spellings of one file give the same generation, so their delta is empty."""
    settings = _settings(tmp_path)
    monkeypatch.chdir(FIXTURES.parent)
    _load(_Driver(), Path("fixtures") / ".." / "fixtures" / LIFECYCLE.name, settings)
    monkeypatch.chdir(FIXTURES)
    _load(_Driver(), LIFECYCLE.name, settings)

    store = Store(tmp_path / "store")
    assert store.diff("fragment_instance", 1, 2) == Delta()
    [dataset] = next(store.read("fragment_instance")).nodes
    assert dataset.provenance is not None
    assert dataset.provenance.source == LIFECYCLE.resolve().as_posix()
