#!/usr/bin/env python3
"""List a variable's codes and categories with NetworkX, in each DDI flavor.

The course's sample Labour Force Survey comes in three files, one per DDI
flavor. Each flavor keeps a variable's codes its own way:

- DDI-Codebook: Variable -USES_CATEGORY-> Category. The code is on the
  category.
- DDI-Lifecycle: Variable -USES_CODELIST-> CodeList -CONTAINS-> Code
  -HAS_CATEGORY-> Category. The value is on the code.
- DDI-CDI: InstanceVariable -TAKES_SUBSTANTIVE_VALUES_FROM-> ValueDomain
  -TAKES_VALUES_FROM-> CodeList -HAS_CODE-> Code -DENOTES-> Category, and
  Code -USES-> Notation, which holds the value.

No server is needed. Usage, from the repository root:
    uv run --extra networkx python demo/backend_networkx.py
    uv run --extra networkx python demo/backend_networkx.py --flavor cdi --variable SEX
"""

from __future__ import annotations

import argparse
from pathlib import Path

import networkx as nx

from ddigraph.backends.networkx import to_networkx

#: The sample survey, one file per flavor.
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
FILES = {
    "codebook": ("DDI-Codebook", "lfs_codebook.xml"),
    "lifecycle": ("DDI-Lifecycle", "lfs_lifecycle.xml"),
    "cdi": ("DDI-CDI", "lfs_cdi.xml"),
}


def targets(graph: nx.MultiDiGraph, start: str, edge_type: str) -> list[str]:
    """Return the nodes that one type of edge leads to, in the edges' order."""
    found = [
        (ordinal or 0, end)
        for _, end, (kind, ordinal) in graph.out_edges(start, keys=True)
        if kind == edge_type
    ]
    return [end for _, end in sorted(found)]


def variable(graph: nx.MultiDiGraph, label: str, name: str) -> str:
    """Return the key of the variable with this label and name."""
    for key, data in graph.nodes(data=True):
        if label in data["node_labels"] and data.get("name") == name:
            return key
    raise SystemExit(f"No {label} named {name}")


def codes(graph: nx.MultiDiGraph, flavor: str, name: str) -> list[tuple[str, str]]:
    """Return the variable's (code, category label) pairs."""
    node = graph.nodes
    if flavor == "codebook":
        start = variable(graph, "Variable", name)
        return [
            (node[cat]["code"], node[cat]["label"])
            for cat in targets(graph, start, "USES_CATEGORY")
        ]
    if flavor == "lifecycle":
        start = variable(graph, "Variable", name)
        return [
            (node[code]["value"], node[cat]["label"])
            for code_list in targets(graph, start, "USES_CODELIST")
            for code in targets(graph, code_list, "CONTAINS")
            for cat in targets(graph, code, "HAS_CATEGORY")
        ]
    start = variable(graph, "CDIInstanceVariable", name)
    rows = [
        (node[notation]["value"], node[cat]["label"])
        for domain in targets(graph, start, "TAKES_SUBSTANTIVE_VALUES_FROM")
        for code_list in targets(graph, domain, "TAKES_VALUES_FROM")
        for code in targets(graph, code_list, "HAS_CODE")
        for notation in targets(graph, code, "USES")
        for cat in targets(graph, code, "DENOTES")
    ]
    # This DDI-CDI file gives its codes no order, so sort them by value.
    return sorted(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--flavor", choices=[*FILES, "all"], default="all")
    parser.add_argument("--variable", default="ILOSTAT", help="a variable name (default ILOSTAT)")
    args = parser.parse_args()
    for flavor in FILES if args.flavor == "all" else [args.flavor]:
        title, file = FILES[flavor]
        graph = to_networkx(FIXTURES / file)
        print(f"{title} ({file}): {args.variable}")
        for code, label in codes(graph, flavor, args.variable):
            print(f"  {code}  {label}")


if __name__ == "__main__":
    main()
