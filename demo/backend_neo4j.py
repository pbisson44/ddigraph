#!/usr/bin/env python3
"""List a variable's codes and categories in Neo4j, in each DDI flavor.

The course's sample Labour Force Survey comes in three files, one per DDI
flavor. The script loads each one as its own dataset, then asks the same
question of each: which codes and categories does the variable have? Each
flavor keeps them its own way, so each one has its own Cypher:

- DDI-Codebook: Variable -USES_CATEGORY-> Category. The code is on the
  category.
- DDI-Lifecycle: Variable -USES_CODELIST-> CodeList -CONTAINS-> Code
  -HAS_CATEGORY-> Category. The value is on the code.
- DDI-CDI: InstanceVariable -TAKES_SUBSTANTIVE_VALUES_FROM-> ValueDomain
  -TAKES_VALUES_FROM-> CodeList -HAS_CODE-> Code -DENOTES-> Category, and
  Code -USES-> Notation, which holds the value.

Needs Neo4j 5 (see demo.md) and DDIGRAPH_NEO4J_URI, DDIGRAPH_NEO4J_USER and
DDIGRAPH_NEO4J_PASSWORD, in the environment or a .env file in this folder.
Never point it at a database you care about: it replaces its three demo
datasets. Usage, from the repository root:
    uv run python demo/backend_neo4j.py
    uv run python demo/backend_neo4j.py --flavor cdi --variable SEX
"""

from __future__ import annotations

import argparse
from pathlib import Path

from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings

#: The sample survey, one file per flavor, and the dataset each one loads as.
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
FILES = {
    "codebook": ("DDI-Codebook", "lfs_codebook.xml", "demo-lfs-codebook"),
    "lifecycle": ("DDI-Lifecycle", "lfs_lifecycle.xml", "demo-lfs-lifecycle"),
    "cdi": ("DDI-CDI", "lfs_cdi.xml", "demo-lfs-cdi"),
}

#: One query per flavor. Each starts at the variable in its dataset.
QUERIES = {
    "codebook": """
        MATCH (:Dataset {dataset_id: $dataset})<-[:IN_DATASET]-(v:Variable {name: $name})
        MATCH (v)-[r:USES_CATEGORY]->(cat:Category)
        RETURN cat.code AS code, cat.label AS label
        ORDER BY r.ordinal
    """,
    "lifecycle": """
        MATCH (:Dataset {dataset_id: $dataset})<-[:IN_DATASET]-(v:Variable {name: $name})
        MATCH (v)-[:USES_CODELIST]->(:CodeList)-[r:CONTAINS]->(code:Code)
              -[:HAS_CATEGORY]->(cat:Category)
        RETURN code.value AS code, cat.label AS label
        ORDER BY r.ordinal
    """,
    "cdi": """
        MATCH (:Dataset {dataset_id: $dataset})<-[:IN_DATASET]-
              (v:CDIInstanceVariable {name: $name})
        MATCH (v)-[:TAKES_SUBSTANTIVE_VALUES_FROM]->(:CDIValueDomain)
              -[:TAKES_VALUES_FROM]->(:CDICodeList)-[:HAS_CODE]->(code:CDICode)
        MATCH (code)-[:DENOTES]->(cat:CDICategory)
        MATCH (code)-[:USES]->(notation)
        RETURN notation.value AS code, cat.label AS label
        ORDER BY code
    """,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--flavor", choices=[*FILES, "all"], default="all")
    parser.add_argument("--variable", default="ILOSTAT", help="a variable name (default ILOSTAT)")
    args = parser.parse_args()
    env_file = Path(__file__).resolve().parent / ".env"
    settings = Settings(_env_file=env_file) if env_file.exists() else Settings()
    # Create the key constraint and indexes; running it again changes nothing.
    ddigraph.bootstrap(settings=settings)
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    with GraphDatabase.driver(settings.neo4j_uri, auth=auth) as driver:
        for flavor in FILES if args.flavor == "all" else [args.flavor]:
            title, file, dataset = FILES[flavor]
            ddigraph.load(FIXTURES / file, dataset_id=dataset, replace=True, settings=settings)
            records, _, _ = driver.execute_query(
                QUERIES[flavor],
                dataset=dataset,
                name=args.variable,
                database_=settings.neo4j_database,
            )
            print(f"{title} ({file}): {args.variable}")
            for record in records:
                print(f"  {record['code']}  {record['label']}")


if __name__ == "__main__":
    main()
