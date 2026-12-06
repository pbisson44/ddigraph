#!/usr/bin/env python3
"""List a variable's codes and categories with Gremlin, in each DDI flavor.

The course's sample Labour Force Survey comes in three files, one per DDI
flavor. The script writes each one to a Gremlin server as its own dataset,
then asks the same question of each: which codes and categories does the
variable have? Each flavor keeps them its own way, so each one has its own
traversal:

- DDI-Codebook: Variable -USES_CATEGORY-> Category. The code is on the
  category.
- DDI-Lifecycle: Variable -USES_CODELIST-> CodeList -CONTAINS-> Code
  -HAS_CATEGORY-> Category. The value is on the code.
- DDI-CDI: InstanceVariable -TAKES_SUBSTANTIVE_VALUES_FROM-> ValueDomain
  -TAKES_VALUES_FROM-> CodeList -HAS_CODE-> Code -DENOTES-> Category, and
  Code -USES-> Notation, which holds the value.

A node's label property is the vertex property ddi_label, since some
Gremlin servers keep the name label for themselves.

Needs a Gremlin server (see demo.md) at --gremlin or GREMLIN_URL, by
default ws://localhost:8182/gremlin. A reload updates the vertices in
place. Usage, from the repository root:
    uv run --extra gremlin python demo/backend_gremlin.py
    uv run --extra gremlin python demo/backend_gremlin.py --flavor cdi --variable SEX
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import GraphTraversal, GraphTraversalSource, __

from ddigraph.backends.gremlin import write_gremlin

#: The sample survey, one file per flavor, and the dataset each one loads as.
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
FILES = {
    "codebook": ("DDI-Codebook", "lfs_codebook.xml", "demo-lfs-codebook"),
    "lifecycle": ("DDI-Lifecycle", "lfs_lifecycle.xml", "demo-lfs-lifecycle"),
    "cdi": ("DDI-CDI", "lfs_cdi.xml", "demo-lfs-cdi"),
}


def codes(g: GraphTraversalSource, flavor: str, dataset: str, name: str) -> GraphTraversal:
    """Return the traversal that gives the variable's codes and category labels."""
    members = g.V().has("Dataset", "dataset_id", dataset).in_("IN_DATASET")
    if flavor == "codebook":
        return (
            members.has("Variable", "name", name)
            .outE("USES_CATEGORY")
            .order()
            .by("ordinal")
            .inV()
            .project("code", "label")
            .by("code")
            .by("ddi_label")
        )
    if flavor == "lifecycle":
        return (
            members.has("Variable", "name", name)
            .out("USES_CODELIST")
            .outE("CONTAINS")
            .order()
            .by("ordinal")
            .inV()
            .project("code", "label")
            .by("value")
            .by(__.out("HAS_CATEGORY").values("ddi_label"))
        )
    return (
        members.has("CDIInstanceVariable", "name", name)
        .out("TAKES_SUBSTANTIVE_VALUES_FROM")
        .out("TAKES_VALUES_FROM")
        .out("HAS_CODE")
        .project("code", "label")
        .by(__.out("USES").values("value"))
        .by(__.out("DENOTES").values("ddi_label"))
        # This DDI-CDI file gives its codes no order, so sort them by value.
        .order()
        .by(__.select("code"))
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--flavor", choices=[*FILES, "all"], default="all")
    parser.add_argument("--variable", default="ILOSTAT", help="a variable name (default ILOSTAT)")
    parser.add_argument(
        "--gremlin",
        metavar="URL",
        default=os.environ.get("GREMLIN_URL", "ws://localhost:8182/gremlin"),
        help="the Gremlin server's address",
    )
    args = parser.parse_args()
    connection = DriverRemoteConnection(args.gremlin, "g")
    try:
        g = traversal().with_(connection)
        for flavor in FILES if args.flavor == "all" else [args.flavor]:
            title, file, dataset = FILES[flavor]
            write_gremlin(g, FIXTURES / file, dataset_id=dataset)
            print(f"{title} ({file}): {args.variable}")
            for row in codes(g, flavor, dataset, args.variable).toList():
                print(f"  {row['code']}  {row['label']}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
