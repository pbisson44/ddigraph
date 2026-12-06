"""``ddigraph.load`` and ``ddigraph.bootstrap`` on a live Neo4j 5.

Every test is live: it skips unless ``DOCS_NEO4J_URI`` names a server
(``DOCS_NEO4J_AUTH`` gives ``user/password``, default ``neo4j/password``).
The module drops every constraint and index but the lookup ones and runs the
bootstrap, and each test deletes every node first, so point it only at a
server you can empty. CI runs it in the ``docs-cypher`` job.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from neo4j import Driver, GraphDatabase
from neo4j.exceptions import ConstraintError

import ddigraph
from ddigraph import cli, ir
from ddigraph.config import Settings
from ddigraph.graph.bootstrap import PREFIX
from ddigraph.ir.model import DATASET_LOCAL_ID
from ddigraph.urn import Scoped, key

pytestmark = pytest.mark.live

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
_USER, _, _PASSWORD = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
FIXTURES = Path(__file__).parent / "fixtures"
_FIXTURES = ["codebook_sample.xml", "fragment_instance.xml", "cdi_sample.xml"]
_NAMESPACES = 'xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" xmlns:l="ddi:logicalproduct:3_3"'
#: The 0.5 schema's two kinds of statement: one of its 271, and an index.
_LEGACY = (
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Concept) REQUIRE n.name IS UNIQUE",
    "CREATE INDEX IF NOT EXISTS FOR (n:Variable) ON (n.name)",
)
_EDGES = (
    "MATCH (s:DDINode)-[r]->(e:DDINode) WHERE type(r) <> 'IN_DATASET'\n"
    "RETURN s.key AS start, type(r) AS type, e.key AS end, r.ordinal AS ordinal"
)
_MEMBERS = "MATCH (n:DDINode)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset}) RETURN n.key AS key"


def _schema(driver: Driver) -> set[str]:
    """Return the name of every constraint and every non-lookup index."""
    constraints = driver.execute_query("SHOW CONSTRAINTS YIELD name").records
    indexes = driver.execute_query("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP'").records
    return {record["name"] for record in [*constraints, *indexes]}


def _drop_schema(driver: Driver) -> None:
    """Drop every constraint and every index but the lookup ones."""
    for record in driver.execute_query("SHOW CONSTRAINTS YIELD name").records:
        driver.execute_query(f"DROP CONSTRAINT `{record['name'].replace('`', '``')}`")
    shown = driver.execute_query("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP'")
    for record in shown.records:
        driver.execute_query(f"DROP INDEX `{record['name'].replace('`', '``')}`")


def _settings(**overrides: Any) -> Settings:
    assert _LIVE_URI is not None
    return Settings(neo4j_uri=_LIVE_URI, neo4j_user=_USER, neo4j_password=_PASSWORD, **overrides)


@pytest.fixture(scope="module")
def driver() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names, with only the bootstrap's schema."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to run the loads on a live server")
    with GraphDatabase.driver(_LIVE_URI, auth=(_USER, _PASSWORD)) as driver:
        _drop_schema(driver)
        ddigraph.bootstrap(settings=_settings())
        yield driver


@pytest.fixture
def db(driver: Driver) -> Driver:
    """The driver, over a database with no nodes."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    return driver


def _edges(driver: Driver) -> set[tuple[str, str, str, int | None]]:
    records = driver.execute_query(_EDGES).records
    return {(r["start"], r["type"], r["end"], r["ordinal"]) for r in records}


def _members(driver: Driver, dataset: str) -> set[str]:
    return {record["key"] for record in driver.execute_query(_MEMBERS, dataset=dataset).records}


def _planned(path: Path, dataset: str) -> tuple[set[str], set[tuple[str, str, str, int | None]]]:
    """Return the member keys and the relationships ``ir.parse`` plans for a file."""
    nodes: set[str] = set()
    edges: set[tuple[str, str, str, int | None]] = set()
    for chunk in ir.parse(path, dataset_id=dataset):
        nodes.update(node.key for node in chunk.nodes if node.label != "Dataset")
        edges.update((rel.start, rel.type, rel.end, rel.ordinal) for rel in chunk.relationships)
    return nodes, edges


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


@pytest.mark.parametrize("fixture", _FIXTURES)
def test_a_load_writes_every_node_and_relationship_the_ir_plans(db: Driver, fixture: str) -> None:
    path = FIXTURES / fixture
    nodes, edges = _planned(path, "ds")

    result = ddigraph.load(path, dataset_id="ds", settings=_settings())

    assert _members(db, "ds") == nodes
    assert _edges(db) == edges
    assert (result.nodes_written, result.relationships_written) == (len(nodes) + 1, len(edges))
    assert result.dry_run is False


def test_an_rdf_file_loads_the_graph_it_holds(db: Driver, tmp_path: Path) -> None:
    pytest.importorskip("rdflib")
    from ddigraph.lens.rdf import RDFLens

    source = FIXTURES / "codebook_sample.xml"
    lens = RDFLens()
    lens.write(ir.parse(source, dataset_id="demo"), dataset_id="demo")
    path = tmp_path / "graph.ttl"
    lens.graph.serialize(destination=str(path), format="turtle")
    nodes, edges = _planned(source, "demo")

    result = ddigraph.load(path, settings=_settings())

    assert (result.flavor, result.dataset_id) == ("rdf", "demo")
    assert _members(db, "demo") == nodes
    assert _edges(db) == edges


def test_a_dry_run_writes_nothing(db: Driver) -> None:
    result = ddigraph.load(FIXTURES / "codebook_sample.xml", dry_run=True, settings=_settings())

    assert result.nodes_written == 52
    assert db.execute_query("MATCH (n) RETURN count(n) AS n").records[0]["n"] == 0


def test_replace_drops_what_the_file_no_longer_holds_and_keeps_other_datasets(
    db: Driver, tmp_path: Path
) -> None:
    ddigraph.load(FIXTURES / "codebook_sample.xml", dataset_id="demo", settings=_settings())
    ddigraph.load(_versioned(tmp_path), dataset_id="frag", settings=_settings())
    demo = _members(db, "demo")
    smaller = tmp_path / "smaller.xml"
    text = _versioned(tmp_path).read_text(encoding="utf-8")
    smaller.write_text(text.split("<Fragment><l:CodeList>")[0] + "</FragmentInstance>", "utf-8")

    ddigraph.load(smaller, dataset_id="frag", settings=_settings())
    merged = _members(db, "frag")
    ddigraph.load(smaller, dataset_id="frag", replace=True, settings=_settings())

    assert len(merged) == 3  # the category, the code list and the stub stay without replace
    assert _members(db, "frag") == _planned(smaller, "frag")[0]
    assert _members(db, "demo") == demo


def test_two_datasets_with_the_same_concept_name_load(db: Driver) -> None:
    """The 0.5 constraint ``Concept.name IS UNIQUE`` made the second load fail."""
    for dataset in ("a", "b"):
        ddigraph.load(FIXTURES / "codebook_sample.xml", dataset_id=dataset, settings=_settings())

    query = "MATCH (c:Concept {name: 'Demographics'}) RETURN count(c) AS n"
    assert db.execute_query(query).records[0]["n"] == 2


def test_strict_parsing_refuses_conflicts_before_the_purge(db: Driver) -> None:
    path = FIXTURES / "codebook_sample.xml"
    ddigraph.load(path, dataset_id="demo", settings=_settings())
    before = _members(db, "demo")

    with pytest.raises(ValueError, match="3 elements claim the key"):
        ddigraph.load(
            path, dataset_id="demo", replace=True, settings=_settings(strict_parsing=True)
        )

    assert _members(db, "demo") == before
    assert len(before) == 51


def test_resolve_decides_whether_a_reference_ends_at_a_stub(db: Driver, tmp_path: Path) -> None:
    path = _versioned(tmp_path)
    stubs = "MATCH (n:Unresolved) RETURN n.identity AS identity, n.unresolved_reason AS reason"
    resolution = "MATCH ()-[r:HAS_CATEGORY]->(c) RETURN r.resolution AS how, c.version AS version"

    exact = ddigraph.load(path, dataset_id="v", settings=_settings())
    exact_stubs = [dict(record) for record in db.execute_query(stubs).records]
    latest = ddigraph.load(
        path, dataset_id="v", replace=True, resolve="latest-declared", settings=_settings()
    )

    assert exact.stubs == 1
    assert exact_stubs == [{"identity": "urn:ddi:a:X:2", "reason": "version_not_in_file"}]
    assert latest.stubs == 0
    assert db.execute_query(stubs).records == []
    [edge] = db.execute_query(resolution).records
    assert (edge["how"], edge["version"]) == ("latest-declared", "1.9")


@pytest.mark.parametrize("entry", ["api", "cli"])
def test_resolve_fail_refuses_a_replace_before_the_purge(
    db: Driver, tmp_path: Path, entry: str
) -> None:
    """The category before the unresolved reference is in a chunk of its own."""
    ddigraph.load(FIXTURES / "fragment_instance.xml", dataset_id="v", settings=_settings())
    before = _members(db, "v")
    nodes = "MATCH (n) RETURN count(n) AS n"
    count = db.execute_query(nodes).records[0]["n"]
    path = _versioned(tmp_path)

    if entry == "api":
        with pytest.raises(ValueError, match="refers to urn:ddi:a:X:2"):
            ddigraph.load(
                path,
                dataset_id="v",
                replace=True,
                resolve="fail",
                settings=_settings(chunk_size=1),
            )
    else:
        options = ["--dataset-id", "v", "--replace", "--resolve", "fail", "--chunk-size", "1"]
        with pytest.raises(SystemExit, match="refers to urn:ddi:a:X:2"):
            cli.main(["load", str(path), *options, *_cli_connection()])

    assert _members(db, "v") == before
    assert db.execute_query(nodes).records[0]["n"] == count


def test_bootstrap_is_idempotent_and_names_everything_ddigraph(driver: Driver) -> None:
    first = ddigraph.bootstrap(settings=_settings())
    schema = _schema(driver)
    second = ddigraph.bootstrap(settings=_settings())

    assert first == second
    assert _schema(driver) == schema
    assert schema and all(name.startswith(PREFIX) for name in schema)


def test_drop_legacy_removes_the_0_5_schema(db: Driver) -> None:
    for statement in _LEGACY:
        db.execute_query(statement)
    lookups = db.execute_query("SHOW INDEXES YIELD name, type WHERE type = 'LOOKUP'").records
    legacy = {name for name in _schema(db) if not name.startswith(PREFIX)}
    assert len(legacy) == 2
    path = FIXTURES / "codebook_sample.xml"
    ddigraph.load(path, dataset_id="a", settings=_settings())
    with pytest.raises(ConstraintError):
        ddigraph.load(path, dataset_id="b", settings=_settings())

    planned = ddigraph.bootstrap(drop_legacy=True, dry_run=True, settings=_settings())
    kept = _schema(db)
    ran = ddigraph.bootstrap(drop_legacy=True, settings=_settings())

    drops = [statement for statement in planned if statement.startswith("DROP ")]
    assert sorted(drops) == sorted(
        f"DROP {'CONSTRAINT' if 'constraint' in name else 'INDEX'} `{name}` IF EXISTS"
        for name in legacy
    )
    assert drops[0].startswith("DROP CONSTRAINT")
    assert kept >= legacy
    assert ran == planned
    assert not {name for name in _schema(db) if not name.startswith(PREFIX)}
    assert db.execute_query("SHOW INDEXES YIELD name, type WHERE type = 'LOOKUP'").records == (
        lookups
    )
    assert ddigraph.load(path, dataset_id="b", settings=_settings()).nodes_written == 52


def _cli_connection() -> list[str]:
    assert _LIVE_URI is not None
    return ["--neo4j-uri", _LIVE_URI, "--neo4j-user", _USER, "--neo4j-password", _PASSWORD]


def test_the_cli_drops_the_legacy_schema_and_loads(
    db: Driver, capsys: pytest.CaptureFixture[str]
) -> None:
    db.execute_query(_LEGACY[0])
    [name] = [name for name in _schema(db) if not name.startswith(PREFIX)]

    cli.main(["bootstrap", "--drop-legacy", "--dry-run", *_cli_connection()])
    dry = capsys.readouterr().out
    still = _schema(db)
    cli.main(["bootstrap", "--drop-legacy", *_cli_connection()])
    real = capsys.readouterr().out
    path = FIXTURES / "fragment_instance.xml"
    cli.main(["load", str(path), "--json", *_cli_connection()])
    loaded = json.loads(capsys.readouterr().out.splitlines()[-1])

    assert f"DROP CONSTRAINT `{name}` IF EXISTS;" in dry
    assert "none ran" in dry
    assert name in still
    assert real.splitlines() == [
        f"DROP CONSTRAINT `{name}` IF EXISTS;",
        "Schema ensured for database 'neo4j'; dropped 1 legacy constraints and indexes",
    ]
    assert name not in _schema(db)
    assert len(_members(db, "fragment_instance")) == loaded["nodes_written"] - 1 == 6


def test_the_async_entry_points_load_and_bootstrap(db: Driver) -> None:
    statements = asyncio.run(ddigraph.abootstrap(settings=_settings()))
    result = asyncio.run(
        ddigraph.aload(FIXTURES / "cdi_sample.xml", dataset_id="c", settings=_settings())
    )

    assert statements == ddigraph.bootstrap(dry_run=True, settings=_settings())
    assert _members(db, "c") == _planned(FIXTURES / "cdi_sample.xml", "c")[0]
    assert result.nodes_written == 9


def test_the_server_jobs_load_and_bootstrap(db: Driver) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from pydantic import SecretStr

    from ddigraph import server

    auth = {"Authorization": "Bearer secret-token"}
    app = server.create_app(_settings(api_token=SecretStr("secret-token")))

    def wait(client: TestClient, job_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + 60
        while True:
            body: dict[str, Any] = client.get(f"/jobs/{job_id}", headers=auth).json()
            if body["status"] in {"succeeded", "failed"}:
                return body
            assert time.monotonic() < deadline, body
            time.sleep(0.05)

    path = FIXTURES / "fragment_instance.xml"
    with TestClient(app) as client:
        boot = client.post("/bootstrap?drop_legacy=true", headers=auth).json()["job_id"]
        upload = {"file": ("survey one.xml", path.read_bytes())}
        load = client.post("/load?resolve=exact", files=upload, headers=auth).json()["job_id"]
        booted, loaded = wait(client, boot), wait(client, load)

    assert booted["status"] == "succeeded", booted
    assert booted["result"]["statements"] == ddigraph.bootstrap(dry_run=True, settings=_settings())
    assert loaded["status"] == "succeeded", loaded
    assert loaded["result"]["dataset_id"] == "survey_one"
    assert _members(db, "survey_one") == _planned(path, "survey_one")[0]
    dataset = key(Scoped("survey_one", DATASET_LOCAL_ID))
    query = "MATCH (d:Dataset {key: $key}) RETURN d.dataset_id AS id"
    assert db.execute_query(query, key=dataset).records[0]["id"] == "survey_one"
