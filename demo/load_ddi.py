#!/usr/bin/env python3
"""Load a DDI XML file into Neo4j: detect its flavor, bootstrap, load, count.

Usage:
    python load_ddi.py                     # Load Ireland_LFS_Series.xml
    python load_ddi.py path/to/file.xml    # Load a specific file

Requires a .env file in this folder with Neo4j credentials, or the same
variables in the environment:
    DDIGRAPH_NEO4J_URI=bolt://localhost:7687
    DDIGRAPH_NEO4J_USER=neo4j
    DDIGRAPH_NEO4J_PASSWORD=your-password
"""

from __future__ import annotations

import sys
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings


def main() -> None:
    demo_dir = Path(__file__).resolve().parent
    ddi_path = Path(sys.argv[1]) if len(sys.argv) > 1 else demo_dir / "Ireland_LFS_Series.xml"
    if not ddi_path.exists():
        print(f"Error: File not found: {ddi_path}")
        sys.exit(1)

    env_file = demo_dir / ".env"
    settings = Settings(_env_file=env_file) if env_file.exists() else Settings()

    print(f"File: {ddi_path.name}")
    print(f"Format: {ddigraph.detect(ddi_path)}")

    # Create the key constraint and indexes; running it again changes nothing.
    ddigraph.bootstrap(settings=settings)
    print("Schema ready")

    print("Loading...")
    result = ddigraph.load(
        ddi_path,
        dataset_id=ddi_path.stem,
        dataset_name=ddi_path.stem.replace("_", " ").title(),
        settings=settings,
    )

    print("\nResults:")
    print(f"  Dataset: {result.dataset_id}")
    print(f"  Nodes written: {result.nodes_written} ({result.stubs} stubs)")
    print(f"  Relationships written: {result.relationships_written}")
    print(f"  References resolved: {result.resolved} of {result.references}")
    for reason, count in sorted(result.unresolved.items()):
        print(f"    unresolved, {reason}: {count}")
    if result.conflicts:
        print(f"  Elements dropped for a key already used: {len(result.conflicts)}")

    # Count the dataset's nodes by label: every node it holds has an IN_DATASET edge.
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        records, _, _ = driver.execute_query(
            """
            MATCH (n:DDINode)-[:IN_DATASET]->(:Dataset {dataset_id: $dataset_id})
            UNWIND [label IN labels(n) WHERE NOT label IN ['DDINode', 'Unresolved']] AS label
            RETURN label, count(*) AS count
            ORDER BY count DESC, label
            """,
            dataset_id=result.dataset_id,
            database_=settings.neo4j_database,
        )
    print("\nNodes in the dataset, by label:")
    for record in records:
        print(f"  {record['label']}: {record['count']}")


if __name__ == "__main__":
    main()
