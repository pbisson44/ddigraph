"""``neo4j-admin database import full`` of ``export --format neo4j-import``, on live Neo4j 5.

Every test is live: it skips unless ``DOCS_NEO4J_URI`` names a server
(``DOCS_NEO4J_AUTH`` gives ``user/password``, default ``neo4j/password``)
and Docker can run the ``neo4j:5`` image. Each test empties that server and
loads files into it with ``ddigraph.load``, the MERGE path. It imports the
same files' ``neo4j-import`` export into a new database in a throwaway
container, which it removes at the end, and checks that the two databases
hold the same graph: :meth:`Neo4jLens.read` gives the same canonical graph
for each dataset, and every node and relationship has the same labels, type
and properties, the key, identity and content hash included.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from neo4j import Driver, GraphDatabase
from neo4j.exceptions import DriverError, Neo4jError
from test_export_neo4j_import import tricky

import ddigraph
from ddigraph.config import Settings
from ddigraph.conform import canonical
from ddigraph.exporter import IMPORT_OPTIONS, export
from ddigraph.lens.neo4j import Neo4jLens

pytestmark = pytest.mark.live

_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")
_USER, _, _PASSWORD = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
_IMAGE = "neo4j:5"
FIXTURES = Path(__file__).parent / "fixtures"
#: No two fixtures share a key, so one import can hold them all.
ALL = sorted(FIXTURES.glob("*.xml"))

_NODES = "MATCH (n:DDINode) RETURN labels(n) AS labels, properties(n) AS properties"
_EDGES = (
    "MATCH (a:DDINode)-[r]->(b:DDINode)\n"
    "RETURN a.key AS start, type(r) AS type, b.key AS end, properties(r) AS properties"
)


@pytest.fixture(scope="module")
def merged() -> Iterator[Driver]:
    """A driver for the server ``DOCS_NEO4J_URI`` names; the test skips without Docker too."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to compare an import with a load on a live server")
    if shutil.which("docker") is None or _docker_down():
        pytest.skip("Docker cannot run here, so neo4j-admin cannot import")
    with GraphDatabase.driver(_LIVE_URI, auth=(_USER, _PASSWORD)) as driver:
        yield driver


def _docker_down() -> bool:
    return subprocess.run(["docker", "info"], capture_output=True, check=False).returncode != 0


def _docker(*args: str) -> str:
    done = subprocess.run(["docker", *args], capture_output=True, text=True, check=False)
    assert done.returncode == 0, f"docker {args[0]}: {done.stderr}"
    return done.stdout


def _load(driver: Driver, paths: list[Path]) -> None:
    """Empty the server and load each file with ``ddigraph.load``."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    settings = Settings(neo4j_uri=_LIVE_URI, neo4j_user=_USER, neo4j_password=_PASSWORD)
    for path in paths:
        ddigraph.load(path, settings=settings)


def _exported(paths: list[Path], folder: Path) -> list[str]:
    """Export each file into ``folder/<stem>``, readable by the container; return the stems."""
    for path in paths:
        export(path, folder / path.stem, format="neo4j-import")
    for item in [folder, *folder.rglob("*")]:
        item.chmod(0o755 if item.is_dir() else 0o644)
    return [path.stem for path in paths]


@contextmanager
def _imported(folder: Path, command: str) -> Iterator[Driver]:
    """Run ``command`` in a new ``neo4j:5`` container with ``folder`` at /import, then serve."""
    name = f"ddigraph-import-test-{uuid.uuid4().hex[:12]}"
    entry = f"{command} && exec /startup/docker-entrypoint.sh neo4j"
    _docker(
        "create",
        *("--name", name, "-p", "127.0.0.1::7687", "-e", f"NEO4J_AUTH={_USER}/{_PASSWORD}"),
        *(_IMAGE, "sh", "-c", entry),
    )
    try:
        _docker("cp", str(folder), f"{name}:/import")
        _docker("start", name)
        address = _docker("port", name, "7687").split()[0]
        with GraphDatabase.driver(f"bolt://{address}", auth=(_USER, _PASSWORD)) as driver:
            _wait(driver, name)
            yield driver
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, check=False)


def _wait(driver: Driver, name: str) -> None:
    """Wait until the container's database answers; fail with its log if it stops."""
    deadline = time.monotonic() + 180
    while True:
        try:
            driver.execute_query("RETURN 1")
            return
        except (DriverError, Neo4jError, OSError):
            running = _docker("inspect", "-f", "{{.State.Running}}", name).strip() == "true"
            if not running or time.monotonic() > deadline:
                log = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
                pytest.fail(f"the imported database did not start:\n{log.stdout}{log.stderr}")
            time.sleep(1)


def _dump(driver: Driver) -> tuple[list[str], list[str]]:
    """Return every DDINode and every relationship between two, as sorted JSON."""
    nodes = [
        json.dumps([sorted(record["labels"]), record["properties"]], sort_keys=True)
        for record in driver.execute_query(_NODES).records
    ]
    edges = [
        json.dumps(record.data(), sort_keys=True) for record in driver.execute_query(_EDGES).records
    ]
    return sorted(nodes), sorted(edges)


def _same_graph(merged: Driver, imported: Driver, datasets: list[str]) -> None:
    for dataset in datasets:
        by_merge = canonical(Neo4jLens(merged).read(dataset_id=dataset))
        assert canonical(Neo4jLens(imported).read(dataset_id=dataset)) == by_merge, dataset
    assert canonical(Neo4jLens(imported).read()) == canonical(Neo4jLens(merged).read())
    assert _dump(imported) == _dump(merged)


def test_the_script_imports_what_a_load_writes(merged: Driver, tmp_path: Path) -> None:
    """``import.sh`` of a file with values that are hard on CSV.

    The script runs from another folder, by a path with ``=`` and ``,``, which
    ``neo4j-admin`` would read as labels and a second file in a ``--nodes`` path.
    """
    path = tricky(tmp_path)
    datasets = _exported([path], tmp_path / "import" / "run=1,a")
    _load(merged, [path])

    command = "sh '/import/run=1,a/tricky/import.sh' neo4j"
    with _imported(tmp_path / "import", command) as imported:
        _same_graph(merged, imported, datasets)


def test_every_fixture_imports_as_a_load_writes_it(merged: Driver, tmp_path: Path) -> None:
    """One import of every fixture's files, with the options ``import.sh`` uses."""
    datasets = _exported(ALL, tmp_path / "import")
    _load(merged, ALL)
    files = [
        f"--{kind}=/import/{stem}/{kind}.csv"
        for stem in datasets
        for kind in ("nodes", "relationships")
    ]
    command = " ".join(["neo4j-admin database import full", *files, *IMPORT_OPTIONS, "neo4j"])

    with _imported(tmp_path / "import", command) as imported:
        _same_graph(merged, imported, datasets)
