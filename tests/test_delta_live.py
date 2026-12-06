"""``ddigraph load --store`` on a live Neo4j 5: a delta gives the graph a replace gives.

Every test empties the server ``DOCS_NEO4J_URI`` names (``DOCS_NEO4J_AUTH``
gives ``user/password``, default ``neo4j/password``), so point it only at a
server you can empty. A dump is every ``:DDINode`` with its labels and
properties, and every relationship between them with its type and
properties, ``IN_DATASET`` included; the ``:DDILoad`` marker is checked on
its own. A load through the store resolves its path, so each test loads a
file under its resolved path, and the replace it is compared with names the
same path.
"""

from __future__ import annotations

import contextlib
import os
import re
import tempfile
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from hypothesis import HealthCheck, example, given, settings, strategies as st
from neo4j import Driver, GraphDatabase
from neo4j.exceptions import ServiceUnavailable

import ddigraph
from ddigraph import api, cli, testing
from ddigraph.config import Settings
from ddigraph.graph.bootstrap import bootstrap_schema
from ddigraph.lens.neo4j import Marker, Neo4jLens
from ddigraph.store import Store

pytestmark = pytest.mark.live

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
_USER, _, _PASSWORD = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
FIXTURES = Path(__file__).parent / "fixtures"
LIFECYCLE = (FIXTURES / "fragment_instance.xml").read_text(encoding="utf-8")
CODEBOOK = (FIXTURES / "codebook_sample.xml").read_text(encoding="utf-8")
REUSABLE = (FIXTURES / "reusable_fragments.xml").read_text(encoding="utf-8")
CDI = (FIXTURES / "ir_cdi_valid.xml").read_text(encoding="utf-8")
#: A DDI-L Category with the URN of one of CDI's categories, so the node keeps its key.
CDI_CATEGORY_IN_LIFECYCLE = """<?xml version="1.0" encoding="UTF-8"?>
<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3"
    xmlns:l="ddi:logicalproduct:3_3">
    <Fragment>
        <l:Category id="cat-employed" agency="example.org" version="1">
            <r:URN>urn:ddi:example.org:cat-employed:1</r:URN>
            <r:Agency>example.org</r:Agency>
            <r:ID>cat-employed</r:ID>
            <r:Version>1</r:Version>
            <r:Label><r:Content>Employed</r:Content></r:Label>
        </l:Category>
    </Fragment>
</FragmentInstance>
"""

_NODES = "MATCH (n:DDINode) RETURN n.key AS key, labels(n) AS labels, properties(n) AS properties"
_EDGES = (
    "MATCH (a:DDINode)-[r]->(b:DDINode)\n"
    "RETURN a.key AS start, type(r) AS type, b.key AS end, properties(r) AS properties"
)
_MARKERS = "MATCH (m:DDILoad) RETURN properties(m) AS marker"

#: The live runs of a generated check: a few examples by default, the loaded profile when slow.
_FEW = settings(max_examples=4, deadline=None, suppress_health_check=[HealthCheck.too_slow])
_DEEP = settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])
_PROFILES = pytest.mark.parametrize(
    "profile",
    [pytest.param(_FEW, id="few"), pytest.param(_DEEP, id="deep", marks=pytest.mark.slow)],
)


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with only the lens's schema."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to a Neo4j 5 server it may empty")
    with GraphDatabase.driver(_LIVE_URI, auth=(_USER, _PASSWORD)) as driver:
        bootstrap_schema(driver, drop_legacy=True)
        yield driver


def _empty(driver: Driver) -> None:
    driver.execute_query("MATCH (n) DETACH DELETE n")


def _dump(driver: Driver) -> tuple[list[Any], list[Any]]:
    """Return every :DDINode and every relationship between them, sorted."""
    nodes = driver.execute_query(_NODES).records
    edges = driver.execute_query(_EDGES).records
    return (
        sorted(((r["key"], sorted(r["labels"]), r["properties"]) for r in nodes), key=repr),
        sorted(((r["start"], r["type"], r["end"], r["properties"]) for r in edges), key=repr),
    )


def _markers(driver: Driver) -> list[dict[str, Any]]:
    return [record["marker"] for record in driver.execute_query(_MARKERS).records]


def _settings(store: Path | None, **overrides: Any) -> Settings:
    assert _LIVE_URI is not None
    options: dict[str, Any] = {"use_store": store is not None, "chunk_size": 4}
    if store is not None:
        options["store_dir"] = store
    return Settings(
        neo4j_uri=_LIVE_URI,
        neo4j_user=_USER,
        neo4j_password=_PASSWORD,
        **(options | overrides),
    )


def _load(
    driver: Any, path: Path, store: Path | None, dataset_id: str | None = "survey", **options: Any
) -> api.LoadResult:
    """Load a file through ``driver``: with the store in ``store``, or without one."""
    settings = _settings(store, **options.pop("settings", {}))
    arguments: dict[str, Any] = {
        "flavor": None,
        "dataset_id": dataset_id,
        "dataset_name": None,
        "dry_run": False,
        "replace": False,
        "resolve": "exact",
    }
    return api._load(driver, path, settings=settings, **(arguments | options))


def _replaced(driver: Driver, path: Path, text: str, dataset_id: str = "survey") -> Any:
    """Return the dump a ``--replace`` of ``text`` gives, from an empty database."""
    _empty(driver)
    path.write_text(text, encoding="utf-8")
    _load(driver, path, None, dataset_id, replace=True)
    return _dump(driver)


# -- the files -------------------------------------------------------------------------------


def _without(text: str, ddi_id: str) -> str:
    """Return a DDI-L file without the fragment of the element ``ddi_id``."""
    fragment = re.compile(rf'\s*<Fragment>\s*<\w+:\w+ id="{ddi_id}".*?</Fragment>', re.DOTALL)
    found, count = fragment.subn("", text)
    assert count == 1, ddi_id
    return found


def _codes(*categories: str) -> str:
    """Return the DDI-L fixture whose code list refers to these categories, in this order."""
    code = (
        "<l:Code><r:CategoryReference><r:Agency>test.org</r:Agency><r:ID>{}</r:ID>"
        "<r:Version>1.0</r:Version><r:TypeOfObject>Category</r:TypeOfObject>"
        "</r:CategoryReference></l:Code>"
    )
    codes = re.compile(r"<l:Code>.*?</l:Code>", re.DOTALL)
    return codes.sub("".join(code.format(category) for category in categories), LIFECYCLE, 1)


def _twice(text: str, ddi_id: str) -> str:
    """Return a DDI-L file whose first reference to the construct ``ddi_id`` comes twice."""
    reference = re.compile(
        rf"\s*<d:ControlConstructReference>\s*<r:Agency>[^<]*</r:Agency>\s*<r:ID>{ddi_id}</r:ID>"
        r".*?</d:ControlConstructReference>",
        re.DOTALL,
    )
    found = reference.search(text)
    assert found is not None, ddi_id
    return text[: found.end()] + found.group() + text[found.end() :]


#: Pairs of files a dataset is loaded from, one after the other.
CASES = {
    "an edit": (
        LIFECYCLE,
        LIFECYCLE.replace("Under 18", "Under 21").replace("What is your age?", "How old?"),
    ),
    "an element removed": (LIFECYCLE, _without(LIFECYCLE, "inst1")),
    "a referenced element removed, so a stub": (LIFECYCLE, _without(LIFECYCLE, "cat1")),
    "a stub filled in": (_without(LIFECYCLE, "cat1"), LIFECYCLE),
    "ordered references reordered": (_codes("cat1", "cat2"), _codes("cat2", "cat1")),
    "a repeated ordered reference dropped": (_twice(LIFECYCLE, "qc1"), LIFECYCLE),
    "a line added at the top": (LIFECYCLE, LIFECYCLE.replace("<!--", "<!-- a line -->\n<!--", 1)),
    "another Codebook file": (CODEBOOK, REUSABLE),
    "another flavor": (CODEBOOK, LIFECYCLE),
    "another flavor, with the same URNs": (CDI, CDI_CATEGORY_IN_LIFECYCLE),
}


# -- a delta equals a replace ----------------------------------------------------------------


@pytest.mark.parametrize("case", CASES)
def test_a_delta_gives_the_graph_a_replace_gives(case: str, driver: Driver, tmp_path: Path) -> None:
    first, second = CASES[case]
    path = tmp_path.resolve() / "survey.xml"
    expected = _replaced(driver, path, second)
    _empty(driver)
    store = tmp_path / "store"
    path.write_text(first, encoding="utf-8")
    _load(driver, path, store)

    path.write_text(second, encoding="utf-8")
    result = _load(driver, path, store)

    assert (result.generation, result.delta_from) == (2, 1)
    assert _dump(driver) == expected
    generation = Store(store).generations("survey")[-1]
    [marker] = _markers(driver)
    assert marker == {
        "dataset_id": "survey",
        "generation": 2,
        "key_scheme": generation.key_scheme,
        "updated": marker["updated"],
    }
    assert marker["updated"].to_native() == generation.created
    delta = Store(store).diff("survey", 1, 2)
    assert (result.nodes_written, result.nodes_removed) == (
        len(delta.added) + len(delta.changed),
        len(delta.removed),
    )
    assert (result.relationships_written, result.relationships_removed) == (
        len(delta.added_relationships),
        len(delta.removed_relationships),
    )


def test_a_reload_of_the_same_file_writes_nothing(
    driver: Driver, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _empty(driver)
    path = tmp_path.resolve() / "survey.xml"
    path.write_text(CODEBOOK, encoding="utf-8")
    _load(driver, path, tmp_path / "store")
    before = _dump(driver)

    with caplog.at_level("INFO", logger="ddigraph"):
        result = _load(driver, path, tmp_path / "store")

    assert (result.nodes_written, result.relationships_written, result.delta_from) == (0, 0, 1)
    assert (result.nodes_removed, result.relationships_removed) == (0, 0)
    assert _dump(driver) == before
    [wrote] = [record for record in caplog.records if record.msg.startswith("Wrote generation")]
    fields = vars(wrote)
    assert (fields["dataset_id"], fields["generation"], fields["delta_from"]) == ("survey", 2, 1)


_TEXTS = {
    "codebook": testing.codebooks(),
    "lifecycle": testing.fragment_instances(),
    "cdi": testing.cdi_wrappers(),
}


@_PROFILES
@pytest.mark.parametrize("flavor", _TEXTS)
def test_a_delta_between_generated_documents_gives_the_graph_a_replace_gives(
    profile: settings, flavor: str, driver: Driver
) -> None:
    @profile
    @given(_TEXTS[flavor], _TEXTS[flavor])
    def check(first: str, second: str) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "survey.xml"
            expected = _replaced(driver, path, second)
            _empty(driver)
            path.write_text(first, encoding="utf-8")
            _load(driver, path, Path(folder) / "store")
            path.write_text(second, encoding="utf-8")
            assert _load(driver, path, Path(folder) / "store").delta_from == 1
            assert _dump(driver) == expected

    check()


#: Another dataset beside "survey": its file, and survey's two files.
_SHARED = {
    "the same file": (LIFECYCLE, LIFECYCLE, _without(LIFECYCLE, "cat1")),
    "shared fragments, one removed": (
        _without(LIFECYCLE, "inst1"),
        LIFECYCLE,
        _without(_without(LIFECYCLE, "inst1"), "seq1"),
    ),
    "a Codebook beside": (CODEBOOK, LIFECYCLE, _without(LIFECYCLE, "q1")),
}


@pytest.mark.parametrize("case", _SHARED)
def test_a_delta_keeps_what_another_dataset_holds_as_a_replace_does(
    case: str, driver: Driver, tmp_path: Path
) -> None:
    """A node or relationship another dataset holds stays, as a purge would keep it."""
    other, first, second = _SHARED[case]
    folder = tmp_path.resolve()
    (folder / "other.xml").write_text(other, encoding="utf-8")
    path = folder / "survey.xml"
    _empty(driver)
    _load(driver, folder / "other.xml", None, "other")
    path.write_text(first, encoding="utf-8")
    _load(driver, path, None)
    path.write_text(second, encoding="utf-8")
    _load(driver, path, None, replace=True)
    expected = _dump(driver)
    _empty(driver)
    _load(driver, folder / "other.xml", None, "other")
    path.write_text(first, encoding="utf-8")
    _load(driver, path, tmp_path / "store")

    path.write_text(second, encoding="utf-8")
    assert _load(driver, path, tmp_path / "store").delta_from == 1

    assert _dump(driver) == expected


# -- a stopped load converges ----------------------------------------------------------------


class _StoppedError(Exception):
    """The fault a test injects."""


class _FaultySession:
    def __init__(self, owner: _FaultyDriver, session: Any) -> None:
        self._owner = owner
        self._session = session

    def __enter__(self) -> _FaultySession:
        self._session.__enter__()
        return self

    def __exit__(self, *exc: object) -> None:
        self._session.__exit__(*exc)

    def execute_read(self, *args: Any) -> Any:
        return self._session.execute_read(*args)

    def execute_write(self, *args: Any) -> Any:
        self._owner.writes += 1
        if self._owner.writes == self._owner.stop_at and not self._owner.after:
            raise ServiceUnavailable("stopped before the transaction")
        result = self._session.execute_write(*args)
        if self._owner.writes == self._owner.stop_at:
            raise _StoppedError("stopped after the transaction committed")
        return result


class _FaultyDriver:
    """A driver whose ``stop_at``-th write transaction fails, before or after it commits."""

    def __init__(self, driver: Driver, stop_at: int = 0, *, after: bool = False) -> None:
        self._driver = driver
        self.stop_at = stop_at
        self.after = after
        self.writes = 0

    def session(self, **kwargs: Any) -> _FaultySession:
        return _FaultySession(self, self._driver.session(**kwargs))


def _writes(driver: Driver, run: Callable[[Any], object]) -> int:
    """Return how many write transactions a run takes."""
    counting = _FaultyDriver(driver)
    run(counting)
    return counting.writes


@_PROFILES
@pytest.mark.parametrize(
    ("first", "rerun"),
    [(True, REUSABLE), (False, REUSABLE), (False, CODEBOOK)],
    ids=["first load", "delta", "delta, then the file before"],
)
def test_a_load_a_fault_stops_converges_when_run_again(
    profile: settings, first: bool, rerun: str, driver: Driver, tmp_path: Path
) -> None:
    """Hypothesis picks the write at which the driver fails, before or after it commits.

    The load that stops is of ``after``; the one run again is of ``rerun``,
    which gives the graph a replace of ``rerun`` gives. The file keeps one
    path, so the replace's provenance is the load's; each example has a
    store of its own. The explicit example stops after the last batch
    commits, before the marker moves.
    """
    before, after = CODEBOOK, REUSABLE
    path = tmp_path.resolve() / "survey.xml"
    expected = _replaced(driver, path, rerun)

    def prepare(store: Path) -> None:
        """Empty the database, then load ``before`` when the load to stop is a delta."""
        _empty(driver)
        if not first:
            path.write_text(before, encoding="utf-8")
            _load(driver, path, store)
        path.write_text(after, encoding="utf-8")

    prepare(tmp_path / "count")
    steps = _writes(driver, lambda faulty: _load(faulty, path, tmp_path / "count"))

    @profile
    @given(st.integers(1, steps), st.booleans(), st.booleans())
    @example(stop_at=steps - 1, committed=True, twice=False)
    def check(stop_at: int, committed: bool, twice: bool) -> None:
        with tempfile.TemporaryDirectory() as folder:
            store = Path(folder) / "store"
            prepare(store)
            with pytest.raises((ServiceUnavailable, _StoppedError)):
                _load(_FaultyDriver(driver, stop_at, after=committed), path, store)
            if twice:  # stopped again, if its delta still reaches that write
                with contextlib.suppress(ServiceUnavailable, _StoppedError):
                    _load(_FaultyDriver(driver, stop_at, after=committed), path, store)
            path.write_text(rerun, encoding="utf-8")

            result = _load(driver, path, store)

            assert _dump(driver) == expected
            [marker] = _markers(driver)
            assert marker["generation"] == result.generation == Store(store).head("survey")

    check()


# -- the marker, gc and the store ------------------------------------------------------------


def _two_loads(driver: Driver, tmp_path: Path, **second: Any) -> tuple[Path, api.LoadResult]:
    """Load CODEBOOK through the store, then REUSABLE with ``second``'s options."""
    _empty(driver)
    path = tmp_path.resolve() / "survey.xml"
    path.write_text(CODEBOOK, encoding="utf-8")
    _load(driver, path, tmp_path / "store")
    path.write_text(REUSABLE, encoding="utf-8")
    return path, _load(driver, path, second.pop("store", tmp_path / "store"), **second)


def test_a_marker_whose_generation_gc_removed_gives_a_whole_write(
    driver: Driver, tmp_path: Path
) -> None:
    """``store gc`` may remove the generation the marker names; the next load writes it whole."""
    path = tmp_path.resolve() / "survey.xml"
    expected = _replaced(driver, path, REUSABLE)
    _empty(driver)
    store = Store(tmp_path / "store")
    path.write_text(CODEBOOK, encoding="utf-8")
    _load(driver, path, store.root)
    path.write_text(REUSABLE, encoding="utf-8")
    cli.main(["store", "add", str(path), "--dataset-id", "survey", "--store", str(store.root)])
    assert store.gc("survey", keep=1) == [1]

    result = _load(driver, path, store.root)

    assert (result.generation, result.delta_from) == (3, None)
    assert _dump(driver) == expected
    assert [marker["generation"] for marker in _markers(driver)] == [3]


def test_a_marker_another_store_wrote_gives_a_whole_write(driver: Driver, tmp_path: Path) -> None:
    """Generation 1 of another store is another generation: its created time differs."""
    expected = _replaced(driver, tmp_path.resolve() / "survey.xml", REUSABLE)

    _path, result = _two_loads(driver, tmp_path, store=tmp_path / "another")

    assert (result.generation, result.delta_from) == (1, None)
    assert _dump(driver) == expected


def test_a_load_with_replace_writes_the_whole_generation(driver: Driver, tmp_path: Path) -> None:
    expected = _replaced(driver, tmp_path.resolve() / "survey.xml", REUSABLE)

    _path, result = _two_loads(driver, tmp_path, replace=True)

    assert (result.generation, result.delta_from) == (2, None)
    assert _dump(driver) == expected


@pytest.mark.parametrize("replace", [False, True], ids=["plain", "replace"])
def test_a_load_without_the_store_drops_the_marker(
    replace: bool, driver: Driver, tmp_path: Path
) -> None:
    """Otherwise the next delta would be applied to a graph its marker does not describe.

    The load without the store writes an edit of the file the store holds as
    generation 1, so the delta from 1 to the reload, 2, is empty, and would
    leave the edit in place.
    """
    path = tmp_path.resolve() / "survey.xml"
    expected = _replaced(driver, path, LIFECYCLE)
    _empty(driver)
    _load(driver, path, tmp_path / "store")
    path.write_text(LIFECYCLE.replace("Under 18", "Under 21"), encoding="utf-8")
    _load(driver, path, None, replace=replace)
    assert _markers(driver) == []
    path.write_text(LIFECYCLE, encoding="utf-8")

    result = _load(driver, path, tmp_path / "store")

    assert (result.generation, result.delta_from) == (2, None)
    assert _dump(driver) == expected


def test_a_marker_of_another_key_scheme_gives_a_whole_write(driver: Driver, tmp_path: Path) -> None:
    """Keys of another scheme name other nodes, so the delta would be applied to the wrong ones."""
    path = tmp_path.resolve() / "survey.xml"
    expected = _replaced(driver, path, CODEBOOK)
    _empty(driver)
    _load(driver, path, tmp_path / "store")
    lens = Neo4jLens(driver)
    marker = lens.marker("survey")
    assert marker is not None
    lens.move_marker("survey", marker._replace(key_scheme="other"))

    result = _load(driver, path, tmp_path / "store")

    assert (result.generation, result.delta_from) == (2, None)
    assert _dump(driver) == expected


def test_the_lens_reads_the_marker_it_moved(driver: Driver) -> None:
    _empty(driver)
    lens = Neo4jLens(driver)
    assert lens.marker("survey") is None and lens.empty()
    marker = Marker(4, "b3-128/1", datetime(2026, 11, 7, 12, 1, 2, 345678, tzinfo=UTC))

    lens.move_marker("survey", marker)
    lens.move_marker("survey", marker._replace(generation=5))

    assert lens.marker("survey") == marker._replace(generation=5)
    assert lens.marker("other") is None and lens.empty()
    driver.execute_query("CREATE (:DDILoad {dataset_id: 'survey', generation: 9})")
    assert lens.marker("survey") is None  # two markers: neither is trusted


# -- --fresh and dry runs --------------------------------------------------------------------


def test_a_fresh_load_gives_the_graph_a_merge_gives(driver: Driver, tmp_path: Path) -> None:
    path = tmp_path.resolve() / "survey.xml"
    expected = _replaced(driver, path, CODEBOOK)
    _empty(driver)

    result = _load(driver, path, tmp_path / "store", fresh=True)

    assert (result.generation, result.delta_from) == (1, None)
    assert _dump(driver) == expected
    assert [marker["generation"] for marker in _markers(driver)] == [1]
    with pytest.raises(ValueError, match="must hold no :DDINode"):
        _load(driver, path, tmp_path / "store", fresh=True)
    assert Store(tmp_path / "store").head("survey") == 1
    assert _load(driver, path, tmp_path / "store").delta_from == 1


def test_a_fresh_load_a_fault_stops_is_finished_by_a_load_without_fresh(
    driver: Driver, tmp_path: Path
) -> None:
    path = tmp_path.resolve() / "survey.xml"
    expected = _replaced(driver, path, CODEBOOK)
    _empty(driver)

    with pytest.raises(ServiceUnavailable):
        _load(_FaultyDriver(driver, 3), path, tmp_path / "store", fresh=True)
    with pytest.raises(ValueError, match="must hold no :DDINode"):
        _load(driver, path, tmp_path / "store", fresh=True)
    result = _load(driver, path, tmp_path / "store")

    assert (result.generation, result.delta_from) == (2, None)
    assert _dump(driver) == expected


def test_a_dry_run_through_the_store_writes_nothing(driver: Driver, tmp_path: Path) -> None:
    _empty(driver)
    path = tmp_path.resolve() / "survey.xml"
    path.write_text(CODEBOOK, encoding="utf-8")

    result = _load(driver, path, tmp_path / "store", dry_run=True)

    assert (result.dry_run, result.generation) == (True, None)
    assert not (tmp_path / "store").exists()
    assert _dump(driver) == ([], [])


def test_the_cli_loads_through_the_store(
    driver: Driver, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _empty(driver)
    path = tmp_path.resolve() / "survey.xml"
    path.write_text(CODEBOOK, encoding="utf-8")
    assert _LIVE_URI is not None
    connection = ["--neo4j-uri", _LIVE_URI, "--neo4j-user", _USER, "--neo4j-password", _PASSWORD]
    store = str(tmp_path / "store")

    cli.main(["load", str(path), *connection, "--store", store, "--fresh"])
    path.write_text(REUSABLE, encoding="utf-8")
    cli.main(["load", str(path), *connection, "--store", store])

    lines = capsys.readouterr().out.splitlines()
    assert lines[-1].startswith("Store: generation=2, delta_from=1, nodes_removed=")
    assert [marker["generation"] for marker in _markers(driver)] == [2]


def test_an_rdf_file_loads_through_the_store(driver: Driver, tmp_path: Path) -> None:
    """An RDF file names its dataset and its provenance, and goes through the store as XML does."""
    pytest.importorskip("rdflib")
    ttl = tmp_path.resolve() / "survey.ttl"
    ddigraph.export(FIXTURES / "fragment_instance.xml", ttl, format="turtle", dataset_id="survey")
    _empty(driver)
    _load(driver, ttl, None, None)
    expected = _dump(driver)
    _empty(driver)

    first = _load(driver, ttl, tmp_path / "store", None)
    second = _load(driver, ttl, tmp_path / "store", None)

    assert (first.generation, first.delta_from, first.nodes_written) == (1, None, 7)
    assert (second.generation, second.delta_from, second.nodes_written) == (2, 1, 0)
    assert _dump(driver) == expected
