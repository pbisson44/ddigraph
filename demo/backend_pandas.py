#!/usr/bin/env python3
"""List a variable's codes and categories with pandas, in each DDI flavor.

The course's sample Labour Force Survey comes in three files, one per DDI
flavor. Each flavor keeps a variable's codes its own way, so each one is a
different chain of joins on the relationships table:

- DDI-Codebook: Variable -USES_CATEGORY-> Category. The code is on the
  category.
- DDI-Lifecycle: Variable -USES_CODELIST-> CodeList -CONTAINS-> Code
  -HAS_CATEGORY-> Category. The value is on the code.
- DDI-CDI: InstanceVariable -TAKES_SUBSTANTIVE_VALUES_FROM-> ValueDomain
  -TAKES_VALUES_FROM-> CodeList -HAS_CODE-> Code -DENOTES-> Category, and
  Code -USES-> Notation, which holds the value.

No server is needed. Usage, from the repository root:
    uv run --extra pandas python demo/backend_pandas.py
    uv run --extra pandas python demo/backend_pandas.py --flavor cdi --variable SEX
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from ddigraph.backends.pandas import GraphFrames, to_dataframes

#: The sample survey, one file per flavor.
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
FILES = {
    "codebook": ("DDI-Codebook", "lfs_codebook.xml"),
    "lifecycle": ("DDI-Lifecycle", "lfs_lifecycle.xml"),
    "cdi": ("DDI-CDI", "lfs_cdi.xml"),
}


def hop(
    frames: GraphFrames, path: pd.DataFrame, column: str, edge_type: str, to: str
) -> pd.DataFrame:
    """Add a column ``to``: the node an edge of this type leads to from ``column``.

    The edge's ordinal goes in ``<to>_order``.
    """
    edges = frames.relationships
    edges = edges.loc[edges["type"] == edge_type, ["start", "end", "ordinal"]]
    edges = edges.rename(columns={"start": column, "end": to, "ordinal": f"{to}_order"})
    return path.merge(edges, on=column)


#: Each flavor's chain of edges from the variable: (from column, edge type, new column).
PATHS = {
    "codebook": [("variable", "USES_CATEGORY", "category")],
    "lifecycle": [
        ("variable", "USES_CODELIST", "code_list"),
        ("code_list", "CONTAINS", "code"),
        ("code", "HAS_CATEGORY", "category"),
    ],
    "cdi": [
        ("variable", "TAKES_SUBSTANTIVE_VALUES_FROM", "domain"),
        ("domain", "TAKES_VALUES_FROM", "code_list"),
        ("code_list", "HAS_CODE", "code"),
        ("code", "USES", "notation"),
        ("code", "DENOTES", "category"),
    ],
}

#: Where each flavor keeps the code: (column, property), and the column that orders the codes.
#: This DDI-CDI file gives its codes no order, so they are sorted by value.
CODES = {
    "codebook": ("category", "code", "category_order"),
    "lifecycle": ("code", "value", "code_order"),
    "cdi": ("notation", "value", "code"),
}


def codes(frames: GraphFrames, flavor: str, name: str) -> pd.DataFrame:
    """Return the variable's codes and category labels, in columns code and label."""
    label = "CDIInstanceVariable" if flavor == "cdi" else "Variable"
    variables = frames.of(label)
    path = pd.DataFrame({"variable": variables.loc[variables["name"] == name, "key"]})
    if path.empty:
        raise SystemExit(f"No {label} named {name}")
    for column, edge_type, to in PATHS[flavor]:
        path = hop(frames, path, column, edge_type, to)
    nodes = frames.nodes.set_index("key")
    holder, prop, order = CODES[flavor]
    path["code"] = nodes.loc[path[holder], prop].to_numpy()
    path["label"] = nodes.loc[path["category"], "label"].to_numpy()
    return path.sort_values(order)[["code", "label"]].reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--flavor", choices=[*FILES, "all"], default="all")
    parser.add_argument("--variable", default="ILOSTAT", help="a variable name (default ILOSTAT)")
    args = parser.parse_args()
    for flavor in FILES if args.flavor == "all" else [args.flavor]:
        title, file = FILES[flavor]
        frames = to_dataframes(FIXTURES / file)
        print(f"{title} ({file}): {args.variable}")
        for code, label in codes(frames, flavor, args.variable).itertuples(index=False):
            print(f"  {code}  {label}")


if __name__ == "__main__":
    main()
