#!/usr/bin/env python3
"""Generate the served vocabulary document, and the CDI class table it uses.

Every exported triple carries IRIs under
``https://pbisson44.github.io/ddigraph/ns/1.0/``. A namespace that does not
dereference is the problem this release exists to fix, only moved one level
up: a consumer who follows the IRI has to land on something that says what
the term means.

The document is generated rather than hand-written for the same reason the
SHACL shapes are. A hand-maintained copy of a 270-class vocabulary drifts
from the code the first time a label is added, and nothing would notice --
which is exactly how this repo ended up with a documented predicate mapping
table no code implemented.

It also writes ``src/ddigraph/rdf/_cdi_classes.py``: the DDI-CDI class of
each CDI label, the ``owl:Class`` of the bundled ontologies
(``schemas/ddi-cdi/ontology``, and ``schemas/ddi-cdi-1.1/ontology`` for a
label of the experimental ``cdi11`` flavor; 1.1 keeps the 1.0 namespace)
whose local name is the label without its ``CDI`` prefix. The RDF lens types
a CDI node with it, and the runtime reads that table, never the ontologies.
Reading the ontologies needs ``rdflib``.

Usage::

    python scripts/generate_vocabulary.py            # write the files
    python scripts/generate_vocabulary.py --check    # fail if one is stale
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from ddigraph.ir.model import USER_ID_TYPES, USER_IDS  # noqa: E402
from ddigraph.lens.memory import MEMBERSHIP_TYPE  # noqa: E402
from ddigraph.lens.rdf import TERMS, predicate, translations  # noqa: E402
from ddigraph.rdf import vocabulary as vocab  # noqa: E402
from ddigraph.schema._generated.model import LABELS, NODE_PROPERTIES, RELATIONSHIPS  # noqa: E402

#: Written under each language tree so the site serves it beside the page
#: that links to it. The document itself is language-neutral -- it is RDF --
#: but the two trees build independently (zensical.toml, zensical.fr.toml)
#: and neither reads the other's files, so a single copy would leave the
#: French page pointing at a 404. Both copies are generated and both are
#: drift-checked, so duplicating them costs nothing to maintain.
OUTPUTS = (
    REPO_ROOT / "docs" / "en" / "ns" / "vocabulary.ttl",
    REPO_ROOT / "docs" / "fr" / "ns" / "vocabulary.ttl",
)

#: The bundled DDI-CDI ontologies, 1.0 and the 1.1 beta (which keeps the 1.0
#: namespace), one Turtle file per package.
CDI_ONTOLOGIES = (
    REPO_ROOT / "schemas" / "ddi-cdi" / "ontology",
    REPO_ROOT / "schemas" / "ddi-cdi-1.1" / "ontology",
)

#: The table of each CDI label's class, which ``ddigraph.rdf.vocabulary`` imports.
CDI_MODULE = REPO_ROOT / "src" / "ddigraph" / "rdf" / "_cdi_classes.py"

#: Each term the RDF lens defines (``ddigraph.lens.rdf.TERMS``), by local
#: name: its OWL kind and what it means. A term the lens adds without an entry
#: here stops the script, so the document never lags the lens.
LENS_TERMS: dict[str, tuple[str, str]] = {
    "key": (
        "owl:DatatypeProperty",
        "A node's key: the BLAKE3-128 hash of its identity, as 32 hex characters.",
    ),
    "unresolvedReason": (
        "owl:DatatypeProperty",
        "On a stub node, which stands in for a reference ddigraph could not resolve: why.",
    ),
    "name": ("owl:DatatypeProperty", "A DDI name; dcterms:title holds a title."),
    "ordinal": (
        "owl:DatatypeProperty",
        "On the rdf:Statement of an ordered relationship: its position, from 0.",
    ),
    "resolution": (
        "owl:DatatypeProperty",
        "On the rdf:Statement of a reference: how its end was resolved.",
    ),
    "Membership": ("owl:Class", "A node's membership in one dataset, with where it came from."),
    "member": ("owl:ObjectProperty", "The node a membership is of."),
    "dataset": ("owl:DatatypeProperty", "The ID of the dataset a membership is in."),
    "source": ("owl:DatatypeProperty", "The file or URI a node was read from."),
    "flavor": (
        "owl:DatatypeProperty",
        "The DDI flavor of that source: codebook, lifecycle, cdi or rdf.",
    ),
    "line": ("owl:DatatypeProperty", "The line of the source element a node was read from."),
    "UserID": ("owl:Class", "One of a DDI-L item's own r:UserID elements."),
    "userId": ("owl:ObjectProperty", "A user ID of the node: a ddigraph:UserID."),
    "userIdType": (
        "owl:DatatypeProperty",
        "The typeOfUserID of a user ID, such as IMDB; absent when it has none.",
    ),
    "userIdValue": ("owl:DatatypeProperty", "The value of a user ID."),
}

_PREFIX_LINES = [
    f"@prefix {prefix}: <{iri}> ."
    for prefix, iri in sorted(
        {
            "ddigraph": vocab.DDIGRAPH,
            "dcterms": vocab.DCTERMS,
            "disco": vocab.DISCO,
            "foaf": vocab.FOAF,
            "owl": vocab.OWL,
            "prov": vocab.PROV,
            "rdf": vocab.RDF,
            "rdfs": vocab.RDFS,
            "skos": vocab.SKOS,
            "xkos": vocab.XKOS,
        }.items()
    )
]


def _term(iri: str) -> str:
    """Return the local name of a project-namespace IRI."""
    return iri.removeprefix(vocab.DDIGRAPH)


def _is_project(iri: str) -> bool:
    """Return True when an IRI belongs to this project's namespace."""
    return iri.startswith(vocab.DDIGRAPH)


def _labels() -> list[str]:
    """Return every label of the spec, of every flavor, once."""
    return sorted({label for labels in LABELS.values() for label in labels})


def cdi_classes() -> tuple[str, dict[str, str]]:
    """Read the class of each CDI label, of cdi and cdi11, from the bundled DDI-CDI ontologies.

    Returns:
        The ontology's ``cdi`` namespace, and CDI label -> the IRI of the
        ``owl:Class`` whose local name is the label without its ``CDI``
        prefix. A label with no such class has no entry.
    """
    from rdflib import Graph, URIRef
    from rdflib.namespace import OWL, RDF

    ontology = Graph()
    for folder in CDI_ONTOLOGIES:
        for path in sorted(folder.glob("*.ttl")):
            ontology.parse(path, format="turtle")
    namespace = str(dict(ontology.namespaces())["cdi"])
    table = {
        label: namespace + label.removeprefix("CDI")
        for label in sorted({*LABELS["cdi"], *LABELS["cdi11"]})
        if (URIRef(namespace + label.removeprefix("CDI")), RDF.type, OWL.Class) in ontology
    }
    return namespace, table


def render_cdi_module(namespace: str, table: dict[str, str]) -> str:
    """Return the Python module that holds the table :func:`cdi_classes` read."""
    entries = [
        f'    "{label}": CDI + "{iri.removeprefix(namespace)}",' for label, iri in table.items()
    ]
    return "\n".join(
        [
            '"""The DDI-CDI class of each CDI label, from the bundled ontologies.',
            "",
            "GENERATED FILE -- do not edit by hand.",
            "Regenerate with: python scripts/generate_vocabulary.py",
            "",
            "A label's class is the ``owl:Class`` of ``schemas/ddi-cdi/ontology``, or",
            "of ``schemas/ddi-cdi-1.1/ontology`` (which keeps the 1.0 namespace), whose",
            "local name is the label without its ``CDI`` prefix. A label with no such",
            "class, such as ``CDIGenericEntity``, has no entry.",
            '"""',
            "",
            "#: The namespace of the DDI-CDI 1.0 ontology.",
            f'CDI = "{namespace}"',
            "",
            "#: CDI label -> its DDI-CDI class.",
            "CDI_CLASSES: dict[str, str] = {",
            *entries,
            "}",
            "",
            '__all__ = ["CDI", "CDI_CLASSES"]',
            "",
        ]
    )


def _classes(cdi: dict[str, str]) -> list[str]:
    """Emit one ``owl:Class`` per graph label.

    Every node carries its project class regardless of alignment (see
    ``class_iris``), so every label gets a term. Where a published class
    exists the project term is a *subclass* of it, not an equivalent one:
    the alignment is many-to-one, and ``Question`` and ``QuestionItem`` are
    both ``disco:Question`` without being each other. A CDI label's term is
    also a subclass of its DDI-CDI class (``cdi``), which every element the
    label holds is, or is a subclass of.
    """
    blocks: list[str] = []
    for label in _labels():
        lines = [
            f"ddigraph:{_term(vocab.project_class_iri(label))} a owl:Class ;",
            f'    rdfs:label "{label}"@en ;',
        ]
        for parent in (vocab.standard_class_iri(label), cdi.get(label)):
            if parent:
                lines.append(f"    rdfs:subClassOf <{parent}> ;")
        lines[-1] = lines[-1].removesuffix(" ;") + " ."
        blocks.append("\n".join(lines))
    return blocks


def _object_properties() -> list[str]:
    """Emit one ``owl:ObjectProperty`` per relationship type of the spec.

    The RDF lens writes each relationship under its project predicate. Where
    a published predicate exists, the project term is declared a
    subproperty of it, so a consumer who knows ``disco:question`` can follow
    the chain to the DDI relationships that mean it. Saying anything about
    ``disco:question`` itself would be asserting facts about someone else's
    vocabulary, so only project terms are defined.

    Where the graph edge and the published predicate run in opposite
    directions -- SKOS models membership member-first, the graph models it
    container-first -- the relation is ``owl:inverseOf``, not
    ``rdfs:subPropertyOf``. Getting that backwards would tell a reasoner the
    scheme is in the concept. ``IN_DATASET`` is left out: the lens writes a
    membership (``ddigraph:Membership``) instead.
    """
    terms: dict[str, str] = {}
    for spec in RELATIONSHIPS:
        if spec.type != MEMBERSHIP_TYPE:
            terms.setdefault(vocab.project_predicate_iri(spec.type), spec.type)
    blocks: list[str] = []
    for project, rel_type in sorted(terms.items()):
        standard = vocab.predicate_iri(rel_type)
        lines = [
            f"ddigraph:{_term(project)} a owl:ObjectProperty ;",
            f'    rdfs:label "{rel_type}"@en ;',
        ]
        if not _is_project(standard):
            inverted = vocab.is_inverted_predicate(rel_type)
            relation = "owl:inverseOf" if inverted else "rdfs:subPropertyOf"
            lines.append(f"    {relation} <{standard}> ;")
        lines[-1] = lines[-1].removesuffix(" ;") + " ."
        blocks.append("\n".join(lines))
    return blocks


def _datatype_properties() -> list[str]:
    """Emit one ``owl:DatatypeProperty`` per project predicate of an owned property.

    A property with a published equivalent (``dcterms:identifier`` for
    ``urn``, and the SKOS labelling predicates) resolves to that term instead
    and so mints nothing. The lists that hold a text's translations have no
    predicate: their texts are under the text's own. Nor do the lists of a
    node's user IDs, which are ddigraph:UserID resources. The lens's own
    terms are defined apart.
    """
    seen: dict[str, str] = {}
    for (_flavor, label), owned in NODE_PROPERTIES.items():
        companions = translations({prop.name: prop for prop in owned})
        for prop in owned:
            if prop.name not in companions and prop.name not in (USER_IDS, USER_ID_TYPES):
                seen.setdefault(predicate(prop.name, label), prop.name)
    for spec in RELATIONSHIPS:
        if spec.type != MEMBERSHIP_TYPE:
            for prop in spec.properties:
                seen.setdefault(predicate(prop.name), prop.name)
    return [
        "\n".join(
            [
                f"ddigraph:{_term(iri)} a owl:DatatypeProperty ;",
                f'    rdfs:label "{name}"@en .',
            ]
        )
        for iri, name in sorted(seen.items())
        if _is_project(iri) and iri not in TERMS
    ]


def _lens_terms() -> list[str]:
    """Emit each term the RDF lens defines, with its kind and meaning.

    Raises:
        SystemExit: If the lens defines a term :data:`LENS_TERMS` lacks.
    """
    missing = sorted(_term(iri) for iri in TERMS if _term(iri) not in LENS_TERMS)
    if missing:
        raise SystemExit(f"Describe the RDF lens terms {missing} in LENS_TERMS")
    blocks: list[str] = []
    for iri in sorted(TERMS):
        kind, comment = LENS_TERMS[_term(iri)]
        blocks.append(
            "\n".join(
                [
                    f"ddigraph:{_term(iri)} a {kind} ;",
                    f'    rdfs:label "{_term(iri)}"@en ;',
                    f'    rdfs:comment "{comment}"@en .',
                ]
            )
        )
    return blocks


def render(cdi_namespace: str, cdi: dict[str, str]) -> str:
    """Return the full Turtle document.

    Args:
        cdi_namespace: The DDI-CDI 1.0 namespace, from :func:`cdi_classes`.
        cdi: CDI label -> its DDI-CDI class, from :func:`cdi_classes`.
    """
    classes = _classes(cdi)
    object_properties = _object_properties()
    datatype_properties = _datatype_properties()
    lens_terms = _lens_terms()

    header = "\n".join(
        [
            "# The ddigraph DDI vocabulary.",
            "#",
            "# GENERATED FILE -- do not edit by hand.",
            "# Regenerate with: python scripts/generate_vocabulary.py",
            "#",
            "# Terms are derived from the mapping spec, the same model that generates",
            "# the Neo4j schema and the SHACL shapes, and from the RDF lens, so this",
            "# document cannot describe a vocabulary the exporter does not emit.",
            "",
            *_PREFIX_LINES,
            "",
            f"<{vocab.DDIGRAPH}>",
            "    a owl:Ontology ;",
            '    dcterms:title "The ddigraph DDI vocabulary"@en ;',
            "    dcterms:description "
            '"Classes and predicates for DDI metadata exported by ddigraph. '
            "Terms with a published equivalent in DISCO, XKOS, SKOS or DDI-CDI are declared "
            'as subclasses or subproperties of it rather than redefined."@en ;',
            f'    owl:versionInfo "{vocab.VOCABULARY_VERSION}" ;',
            f"    rdfs:seeAlso <{vocab.DISCO}> , <{vocab.XKOS}> , <{vocab.SKOS}> ,",
            f"        <{cdi_namespace}> .",
        ]
    )

    sections = [
        (f"Classes ({len(classes)})", classes),
        (f"Object properties ({len(object_properties)})", object_properties),
        (f"Datatype properties ({len(datatype_properties)})", datatype_properties),
        (f"Terms of the RDF lens ({len(lens_terms)})", lens_terms),
    ]

    parts = [header]
    for title, blocks in sections:
        parts.append(f"\n\n{'#' * 70}\n# {title}\n{'#' * 70}\n")
        parts.append("\n\n".join(blocks))

    return "\n".join(parts).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    """Write or verify the vocabulary document and the CDI class table."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if a committed file is out of date; write nothing",
    )
    args = parser.parse_args(argv)

    namespace, cdi = cdi_classes()
    document = render(namespace, cdi)
    outputs = {path: document for path in OUTPUTS} | {CDI_MODULE: render_cdi_module(namespace, cdi)}

    if args.check:
        stale = [
            path
            for path, text in outputs.items()
            if not path.exists() or path.read_text(encoding="utf-8") != text
        ]
        if stale:
            names = ", ".join(str(path.relative_to(REPO_ROOT)) for path in stale)
            print(
                f"{names} out of date. Run: python scripts/generate_vocabulary.py",
                file=sys.stderr,
            )
            return 1
        print("vocabulary.ttl and _cdi_classes.py already up to date")
        return 0

    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
