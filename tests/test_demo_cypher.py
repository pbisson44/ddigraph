"""The demo scripts' Cypher matches the graph ddigraph writes.

0.6 retired labels and properties the demo's audit scripts still queried
(``EntryPoint``, ``fragment_id``), so they printed nothing or nulls, and one
script's Cypher did not parse. The docs were guarded and ``demo/`` was not.

Now every Cypher string in ``demo/*.py`` passes the docs' checks from
``test_docs_lint``: its labels and relationship types are ones the spec
gives, it reaches a code list's categories through the codes, and it uses no
retired 0.6 name. ``load_sdmx_lfs.py`` may also use the SDMX overlay it
writes itself. With ``DOCS_NEO4J_URI`` set, each statement is planned with
``EXPLAIN``, as the docs' blocks are; CI's docs-cypher job sets it.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from test_docs_lint import (
    _RETIRED_IN_0_6,
    _cypher_names,
    _schema_names,
    code_list_shortcuts,
    neo4j_session,  # noqa: F401  (the live-server fixture)
    statements,
    strip_literals,
)

DEMO = Path(__file__).resolve().parents[1] / "demo"

#: A string that holds Cypher: a clause that reads or writes the graph.
_CLAUSE = re.compile(r"\b(?:MATCH|MERGE|CREATE)\b")

#: What ``load_sdmx_lfs.py`` adds beside the DDI graph (docs/en/advanced/interoperability.md).
_SDMX_RELATIONSHIPS = frozenset(
    {
        "CONTAINS_CODELIST",
        "ENUMERATED_BY",
        "EQUIVALENT_TO",
        "HAS_ATTRIBUTE",
        "HAS_DIMENSION",
        "HAS_MEASURE",
        "MAPS_TO_SDMX",
    }
)


class Snippet(NamedTuple):
    """One string of Cypher in a demo script."""

    script: str
    line: int
    source: str


def _docstrings(tree: ast.Module) -> set[int]:
    """Return the ``id`` of each docstring constant in ``tree``."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                found.add(id(body[0].value))
    return found


def snippets() -> list[Snippet]:
    """Return every Cypher string in ``demo/*.py``.

    Docstrings and the pieces of an f-string are prose, not statements.
    """
    found: list[Snippet] = []
    for script in sorted(DEMO.glob("*.py")):
        tree = ast.parse(script.read_text(encoding="utf-8"))
        skip = _docstrings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                skip.update(id(part) for part in node.values)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in skip
                and _CLAUSE.search(node.value)
            ):
                found.append(Snippet(script.name, node.lineno, node.value))
    return found


SNIPPETS = snippets()


def _id(snippet: Snippet) -> str:
    return f"{snippet.script}:{snippet.line}"


def test_the_demo_holds_cypher() -> None:
    """Each Neo4j script is found, so a change in how they hold Cypher cannot empty this."""
    scripts = {snippet.script for snippet in SNIPPETS}
    assert {"audit_graph.py", "audit_other_nodes.py", "load_ddi.py", "load_sdmx_lfs.py"} <= scripts


@pytest.mark.parametrize("snippet", SNIPPETS, ids=_id)
def test_demo_cypher_names_exist_in_the_schema(snippet: Snippet) -> None:
    """A label or relationship type nothing writes makes a query return nothing."""
    labels, rel_types = _cypher_names(strip_literals(snippet.source))
    known_labels, known_types = _schema_names()
    if snippet.script == "load_sdmx_lfs.py":
        labels = {label for label in labels if not label.startswith("SDMX")}
        rel_types -= _SDMX_RELATIONSHIPS

    unknown_types = sorted(rel_types - known_types)
    assert not labels - known_labels, f"unknown labels: {sorted(labels - known_labels)}"
    assert not unknown_types, f"unknown relationship types: {unknown_types}"


@pytest.mark.parametrize("snippet", SNIPPETS, ids=_id)
def test_demo_code_lists_go_through_their_codes(snippet: Snippet) -> None:
    """DDI 3.2 and 3.3 hang a category off a code, not off its code list."""
    assert not code_list_shortcuts(snippet.source)


@pytest.mark.parametrize("snippet", SNIPPETS, ids=_id)
def test_demo_cypher_uses_no_retired_name(snippet: Snippet) -> None:
    """A name 0.6 retired reads as nothing, or as null."""
    used = sorted(name for name in _RETIRED_IN_0_6 if name in snippet.source)
    assert not used, [f"{name}: {_RETIRED_IN_0_6[name]}" for name in used]


def test_the_demo_guide_uses_no_retired_name() -> None:
    """The guide's commands and prose describe the 0.6 graph and CLI too."""
    guide = (DEMO / "demo.md").read_text(encoding="utf-8")
    used = sorted(name for name in _RETIRED_IN_0_6 if name in guide)
    assert not used, [f"{name}: {_RETIRED_IN_0_6[name]}" for name in used]


def test_the_retired_check_reads_what_the_old_audit_had() -> None:
    """The 0.5 audit's queries fail these checks, so the checks can fail."""
    old = "MATCH (n) WHERE n:EntryPoint RETURN n.fragment_id AS id"
    assert {"EntryPoint", "fragment_id"} <= {name for name in _RETIRED_IN_0_6 if name in old}
    assert code_list_shortcuts("MATCH (cl:CodeList) WHERE NOT (cl)-[:HAS_CATEGORY]->() RETURN cl")


@pytest.mark.parametrize("snippet", SNIPPETS, ids=_id)
def test_demo_cypher_plans_on_a_live_server(snippet: Snippet, neo4j_session: Any) -> None:  # noqa: F811
    """Every statement must be one Neo4j accepts, as the script sends or prints it."""
    for statement in statements(snippet.source):
        neo4j_session.run(f"EXPLAIN {statement}").consume()
