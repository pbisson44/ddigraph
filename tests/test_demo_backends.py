"""The demo scripts that need no server give the same answer in each DDI flavor.

``demo/backend_*.py`` ask which codes and categories ILOSTAT has, in the
sample survey's three files. The Neo4j, Gremlin and PostgreSQL runs need a
server and are not run here; ``tests/test_demo_cypher.py`` checks the Cypher.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[1] / "demo"

ANSWER = "\n".join(
    f"{title} ({file}): ILOSTAT\n  1  Employed\n  2  Unemployed\n  3  Not in the labour force"
    for title, file in (
        ("DDI-Codebook", "lfs_codebook.xml"),
        ("DDI-Lifecycle", "lfs_lifecycle.xml"),
        ("DDI-CDI", "lfs_cdi.xml"),
    )
)


@pytest.mark.parametrize(
    ("script", "module", "args"),
    [
        ("backend_networkx.py", "networkx", []),
        ("backend_pandas.py", "pandas", []),
        ("backend_rdf.py", "rdflib", []),
        ("backend_postgresql.py", "duckdb", ["--duckdb"]),
    ],
)
def test_the_demo_prints_the_codes_in_each_flavor(
    script: str, module: str, args: list[str]
) -> None:
    pytest.importorskip(module)
    run = subprocess.run(
        [sys.executable, str(DEMO / script), *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    assert run.stdout.strip() == ANSWER
