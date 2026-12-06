#!/usr/bin/env python3
r"""Audit the DDI graph that ddigraph loaded into Neo4j.

Counts the nodes and relationships, maps each (Type)-[EDGE]->(Type) pattern,
lists each dataset's entry points, and flags what may be wrong: orphan
nodes, unreachable sequences and question constructs, code questions with
no code list, and code lists with no categories.

It needs only the neo4j driver. With ddigraph installed, it reads the
connection from a ``.env`` file beside it or from the environment
(``DDIGRAPH_NEO4J_*``, or the ``NEO4J_*`` names an Aura ``.env`` uses).

Usage:
    python audit_graph.py                       # connection from .env or the environment
    python audit_graph.py --json > audit.json
    python audit_graph.py --uri "neo4j+s://xxxx.databases.neo4j.io" \
        --user neo4j --password "secret"        # no ddigraph needed
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase, Session

# The queries match ddigraph 0.6's graph. Every node has the DDINode label
# beside its type label, and a stub has Unresolved too, so a node's type is
# its first label other than those two. Every node also has an IN_DATASET
# edge to its Dataset node, so the structural queries leave IN_DATASET out.
# A node's identity is its DDI-L URN, else its ID in its file, else its key.

NODE_COUNTS = """
MATCH (n:DDINode)
UNWIND labels(n) AS label
WITH label WHERE NOT label IN ['DDINode', 'Unresolved']
RETURN label, count(*) AS count
ORDER BY count DESC, label
"""

TOTALS = """
MATCH (n:DDINode) WHERE NOT n:Dataset
RETURN count(n) AS nodes, count(CASE WHEN n:Unresolved THEN 1 END) AS stubs
"""

DATASETS = """
MATCH (n:DDINode)-[:IN_DATASET]->(d:Dataset)
RETURN d.dataset_id AS dataset, count(n) AS nodes
ORDER BY dataset
"""

RELATIONSHIP_COUNTS = """
MATCH ()-[r]->()
WHERE type(r) <> 'IN_DATASET'
RETURN type(r) AS type, count(*) AS count
ORDER BY count DESC, type
"""

RELATIONSHIP_MAPPING = """
MATCH (a:DDINode)-[r]->(b:DDINode)
WHERE type(r) <> 'IN_DATASET'
WITH [label IN labels(a) WHERE NOT label IN ['DDINode', 'Unresolved']][0] AS start_label,
     type(r) AS rel_type,
     [label IN labels(b) WHERE NOT label IN ['DDINode', 'Unresolved']][0] AS end_label
RETURN start_label, rel_type, end_label, count(*) AS count
ORDER BY count DESC, start_label, rel_type, end_label
"""

ENTRY_POINTS = """
MATCH (d:Dataset)-[:HAS_ENTRY_POINT]->(n)
RETURN d.dataset_id AS dataset,
       [label IN labels(n) WHERE NOT label IN ['DDINode', 'Unresolved']][0] AS label,
       coalesce(n.urn, n.ddi_id, n.key) AS id, n.name AS name, n.title AS title
ORDER BY dataset, label, id
"""

ORPHANS = """
MATCH (n:DDINode)
WHERE NOT n:Dataset
  AND NOT EXISTS { MATCH (n)-[r]-() WHERE type(r) <> 'IN_DATASET' }
RETURN [label IN labels(n) WHERE NOT label IN ['DDINode', 'Unresolved']][0] AS label,
       coalesce(n.urn, n.ddi_id, n.key) AS id, n.name AS name
LIMIT 100
"""

# A sequence or question construct that no control construct holds, and that
# is no entry point of its dataset. A control construct scheme lists its
# constructs with HAS_CONSTRUCT too, so its edges do not count. The same
# check as the AI readiness page's.
UNREACHABLE = """
MATCH (c)
WHERE (c:Sequence OR c:QuestionConstruct) AND NOT c:Unresolved
  AND NOT EXISTS {
    MATCH (parent)-[:HAS_CONSTRUCT|THEN|ELSE|ELSE_IF|WHILE|UNTIL]->(c)
    WHERE NOT parent:ControlConstructScheme
  }
  AND NOT (:Dataset)-[:HAS_ENTRY_POINT]->(c)
RETURN CASE WHEN c:Sequence THEN 'Sequence' ELSE 'QuestionConstruct' END AS label,
       coalesce(c.urn, c.ddi_id, c.key) AS id, c.name AS name
LIMIT 50
"""

SAMPLE_PATHS = """
MATCH path = (:Dataset)-[:HAS_ENTRY_POINT]->(entry)-[*1..3]->()
WHERE NONE(r IN relationships(path) WHERE type(r) = 'IN_DATASET')
RETURN [n IN nodes(path)[1..] |
        [label IN labels(n) WHERE NOT label IN ['DDINode', 'Unresolved']][0]] AS node_labels,
       [r IN relationships(path)[1..] | type(r)] AS rel_types
LIMIT $limit
"""

QUESTIONS_WITHOUT_CODE_LISTS = """
MATCH (q:QuestionItem)
WHERE q.response_type = 'code' AND NOT q:Unresolved
  AND NOT (q)-[:USES_CODELIST]->()
RETURN coalesce(q.urn, q.ddi_id, q.key) AS id, q.name AS name,
       substring(q.question_text, 0, 100) AS text_preview
LIMIT 50
"""

# A code with an ID of its own is a node between the code list and its
# category; CONTAINS*0..1 covers that case and the one without.
CODE_LISTS_WITHOUT_CATEGORIES = """
MATCH (cl:CodeList)
WHERE NOT cl:Unresolved
  AND NOT EXISTS { MATCH (cl)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(:Category) }
RETURN coalesce(cl.urn, cl.ddi_id, cl.key) AS id, cl.name AS name
LIMIT 50
"""

VARIABLES_BY_TYPE = """
MATCH (v:Variable)
WHERE NOT v:Unresolved
RETURN coalesce(v.representation_type, 'unknown') AS type, count(*) AS count
ORDER BY count DESC, type
"""

# An instrument hangs off the data collection, or off one of its collection
# events.
DATA_COLLECTIONS = """
MATCH (dc:DataCollection)
WHERE NOT dc:Unresolved
OPTIONAL MATCH (dc)-[:CONTAINS*0..1]->()-[:USES_INSTRUMENT]->(i:Instrument)
RETURN coalesce(dc.urn, dc.ddi_id, dc.key) AS id, dc.name AS name,
       count(DISTINCT i) AS instrument_count
ORDER BY id
LIMIT 20
"""

STUDY_STRUCTURE = """
MATCH (s:StudyUnit)
WHERE NOT s:Unresolved
OPTIONAL MATCH (s)-[:HAS_DATA_COLLECTION]->(dc:DataCollection)
OPTIONAL MATCH (s)-[:USES_RESOURCE_PACKAGE]->(rp:ResourcePackage)
RETURN coalesce(s.urn, s.ddi_id, s.key) AS id, s.title AS title,
       count(DISTINCT dc) AS data_collections,
       count(DISTINCT rp) AS resource_packages
ORDER BY id
"""


def _rows(session: Session, query: str, **parameters: Any) -> list[dict[str, Any]]:
    return [record.data() for record in session.run(query, **parameters)]


def _path(record: dict[str, Any]) -> str:
    labels, rels = record["node_labels"], record["rel_types"]
    text = str(labels[0])
    for index, rel in enumerate(rels):
        text += f" -[{rel}]-> {labels[index + 1]}"
    return text


def run_audit(session: Session, sample_paths: int = 5) -> dict[str, Any]:
    """Run every query, and return the results by section."""
    totals = _rows(session, TOTALS)[0]
    return {
        "totals": {
            "nodes": totals["nodes"],
            "stubs": totals["stubs"],
            "relationships": sum(row["count"] for row in _rows(session, RELATIONSHIP_COUNTS)),
        },
        "datasets": _rows(session, DATASETS),
        "node_counts": {row["label"]: row["count"] for row in _rows(session, NODE_COUNTS)},
        "relationship_counts": {
            row["type"]: row["count"] for row in _rows(session, RELATIONSHIP_COUNTS)
        },
        "relationship_mapping": _rows(session, RELATIONSHIP_MAPPING),
        "entry_points": _rows(session, ENTRY_POINTS),
        "study_structure": _rows(session, STUDY_STRUCTURE),
        "data_collections": _rows(session, DATA_COLLECTIONS),
        "variables_by_type": {
            row["type"]: row["count"] for row in _rows(session, VARIABLES_BY_TYPE)
        },
        "sample_paths": [_path(row) for row in _rows(session, SAMPLE_PATHS, limit=sample_paths)],
        "orphan_nodes": _rows(session, ORPHANS),
        "unreachable_constructs": _rows(session, UNREACHABLE),
        "questions_without_code_lists": _rows(session, QUESTIONS_WITHOUT_CODE_LISTS),
        "code_lists_without_categories": _rows(session, CODE_LISTS_WITHOUT_CATEGORIES),
    }


def _section(
    title: str, data: dict[str, Any] | list[Any], line: Callable[[Any], str] | None = None
) -> None:
    print(f"\n{'=' * 60}\n {title}\n{'=' * 60}")
    if not data:
        print("  (none)")
    elif isinstance(data, dict):
        for key, value in data.items():
            print(f"  {key}: {value}")
    else:
        for item in data:
            print(f"  {line(item) if line else item}")


def print_audit(audit: dict[str, Any]) -> None:
    """Print the audit for a person to read."""
    _section("Datasets", audit["datasets"], lambda d: f"{d['dataset']}: {d['nodes']} nodes")
    _section("Node counts", audit["node_counts"])
    _section("Relationship counts", audit["relationship_counts"])
    _section(
        "Relationship mapping (Start)-[TYPE]->(End)",
        audit["relationship_mapping"],
        lambda r: f"({r['start_label']})-[{r['rel_type']}]->({r['end_label']}): {r['count']}",
    )
    _section(
        "Entry points",
        audit["entry_points"],
        lambda e: f"{e['dataset']}: {e['label']} {e['id']} ({e['title'] or e['name'] or ''})",
    )
    _section(
        "Study structure",
        audit["study_structure"],
        lambda s: (
            f"{s['title'] or s['id']}: {s['data_collections']} data collections, "
            f"{s['resource_packages']} resource packages"
        ),
    )
    _section(
        "Data collections",
        audit["data_collections"],
        lambda d: f"{d['name'] or d['id']}: {d['instrument_count']} instruments",
    )
    _section("Variables by representation", audit["variables_by_type"])
    _section("Sample paths from the entry points", audit["sample_paths"])

    _section(
        "Possible issue: orphan nodes (no edge but IN_DATASET)",
        audit["orphan_nodes"],
        lambda n: f"{n['label']}: {n['id']} ({n['name'] or ''})",
    )
    _section(
        "Possible issue: unreachable sequences and question constructs",
        audit["unreachable_constructs"],
        lambda n: f"{n['label']}: {n['id']} ({n['name'] or ''})",
    )
    _section(
        "Possible issue: code questions with no code list",
        audit["questions_without_code_lists"],
        lambda q: f"{q['name'] or q['id']}: {q['text_preview'] or ''}",
    )
    _section(
        "Possible issue: code lists with no categories",
        audit["code_lists_without_categories"],
        lambda c: f"{c['id']} ({c['name'] or ''})",
    )

    totals = audit["totals"]
    issues = sum(
        len(audit[key])
        for key in (
            "orphan_nodes",
            "unreachable_constructs",
            "questions_without_code_lists",
            "code_lists_without_categories",
        )
    )
    print(f"\n{'=' * 60}\n SUMMARY\n{'=' * 60}")
    print(f"  DDI nodes: {totals['nodes']} ({totals['stubs']} stubs)")
    print(f"  Relationships (without IN_DATASET): {totals['relationships']}")
    print(f"  Datasets: {len(audit['datasets'])}")
    print(f"  Relationship patterns: {len(audit['relationship_mapping'])}")
    print(f"  Entry points: {len(audit['entry_points'])}")
    print(f"  Possible issues: {issues}")


def _connection(args: argparse.Namespace) -> tuple[str, tuple[str, str], str, dict[str, Any]]:
    """Return the URI, auth, database and driver options to connect with."""
    if args.uri and args.user and args.password:
        return args.uri, (args.user, args.password), args.database or "neo4j", {}
    try:
        from ddigraph.config import Settings, driver_kwargs
    except ImportError:
        sys.exit("Give --uri, --user and --password, or install ddigraph to read .env")
    env_file = Path(__file__).resolve().parent / ".env"
    settings = Settings(_env_file=env_file) if env_file.exists() else Settings()
    auth = (
        args.user or settings.neo4j_user,
        args.password or settings.neo4j_password.get_secret_value(),
    )
    database = args.database or settings.neo4j_database
    # TLS options apply to the URI they came with, not to one given here.
    options = {} if args.uri else driver_kwargs(settings)
    return args.uri or settings.neo4j_uri, auth, database, options


def main() -> None:
    """Audit the graph, and print the result or write it as JSON."""
    parser = argparse.ArgumentParser(description="Audit the DDI graph in Neo4j")
    parser.add_argument("--uri", help="Neo4j URI (default: from .env or the environment)")
    parser.add_argument("--user", help="Neo4j user (default: from .env or the environment)")
    parser.add_argument("--password", help="Neo4j password (default: from .env or the environment)")
    parser.add_argument("--database", help="Database (default: from .env, else neo4j)")
    parser.add_argument("--json", action="store_true", help="Write the audit as JSON")
    args = parser.parse_args()

    uri, auth, database, options = _connection(args)
    with GraphDatabase.driver(uri, auth=auth, **options) as driver:
        driver.verify_connectivity()
        with driver.session(database=database) as session:
            audit = run_audit(session)
    if args.json:
        print(json.dumps(audit, indent=2, default=str))
    else:
        print_audit(audit)


if __name__ == "__main__":
    main()
