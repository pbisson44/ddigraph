#!/usr/bin/env python3
"""List a variable's codes and categories with RDF and SPARQL, in each DDI flavor.

The course's sample Labour Force Survey comes in three files, one per DDI
flavor. Each flavor keeps a variable's codes its own way, so each one has
its own SPARQL query. A category is a skos:Concept with a skos:prefLabel in
all three.

- DDI-Codebook: the variable ddigraph:usesCategory each category, and the
  code is the category's skos:notation.
- DDI-Lifecycle: the variable ddigraph:usesCodelist a code list, which
  ddigraph:contains codes. A code holds its ddigraph:value and
  ddigraph:hasCategory its category.
- DDI-CDI: the variable ddigraph:takesSubstantiveValuesFrom a value domain,
  which ddigraph:takesValuesFrom a code list. The list ddigraph:hasCode
  codes; a code ddigraph:denotes its category and ddigraph:uses a notation,
  which holds the ddigraph:value.

No server is needed: the graph is an rdflib Graph in memory. Usage, from
the repository root:
    uv run --extra rdf python demo/backend_rdf.py
    uv run --extra rdf python demo/backend_rdf.py --flavor cdi --variable SEX
"""

from __future__ import annotations

import argparse
from pathlib import Path

from rdflib import Literal

from ddigraph import ir
from ddigraph.lens.rdf import RDFLens

#: The sample survey, one file per flavor.
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
FILES = {
    "codebook": ("DDI-Codebook", "lfs_codebook.xml"),
    "lifecycle": ("DDI-Lifecycle", "lfs_lifecycle.xml"),
    "cdi": ("DDI-CDI", "lfs_cdi.xml"),
}

PREFIXES = """
PREFIX ddigraph: <https://pbisson44.github.io/ddigraph/ns/1.0/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
"""

#: One query per flavor. ?wanted is bound to the variable's name. The
#: FILTER compares text only, so a name with a language tag, such as
#: "ILOSTAT"@en, matches too.
QUERIES = {
    "codebook": """
SELECT ?code ?label WHERE {
  ?variable a ddigraph:Variable ; ddigraph:name ?name ; ddigraph:usesCategory ?category .
  FILTER(str(?name) = ?wanted)
  ?category skos:notation ?code ; skos:prefLabel ?label .
}
ORDER BY ?code
""",
    "lifecycle": """
SELECT ?code ?label WHERE {
  ?variable a ddigraph:Variable ; ddigraph:name ?name ; ddigraph:usesCodelist ?list .
  FILTER(str(?name) = ?wanted)
  ?list ddigraph:contains ?item .
  ?item ddigraph:value ?code ; ddigraph:hasCategory ?category .
  ?category skos:prefLabel ?label .
}
ORDER BY ?code
""",
    "cdi": """
SELECT ?code ?label WHERE {
  ?variable a ddigraph:CDIInstanceVariable ; ddigraph:name ?name ;
            ddigraph:takesSubstantiveValuesFrom ?domain .
  FILTER(str(?name) = ?wanted)
  ?domain ddigraph:takesValuesFrom ?list .
  ?list ddigraph:hasCode ?item .
  ?item ddigraph:uses ?notation ; ddigraph:denotes ?category .
  ?notation ddigraph:value ?code .
  ?category skos:prefLabel ?label .
}
ORDER BY ?code
""",
}


def codes(path: Path, flavor: str, name: str) -> list[tuple[str, str]]:
    """Return the variable's (code, category label) pairs."""
    lens = RDFLens()
    lens.write(ir.parse(path, dataset_id=path.stem), dataset_id=path.stem)
    rows = lens.graph.query(PREFIXES + QUERIES[flavor], initBindings={"wanted": Literal(name)})
    return [(str(row.code), str(row.label)) for row in rows]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--flavor", choices=[*FILES, "all"], default="all")
    parser.add_argument("--variable", default="ILOSTAT", help="a variable name (default ILOSTAT)")
    args = parser.parse_args()
    for flavor in FILES if args.flavor == "all" else [args.flavor]:
        title, file = FILES[flavor]
        print(f"{title} ({file}): {args.variable}")
        for code, label in codes(FIXTURES / file, flavor, args.variable):
            print(f"  {code}  {label}")


if __name__ == "__main__":
    main()
