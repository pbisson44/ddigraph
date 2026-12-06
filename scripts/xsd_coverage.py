"""Real XSD-driven coverage audit for the ddigraph package.

This tool reads the metamodel (``src/ddigraph/mm/model/<flavor>.yaml``, which
``scripts/build_metamodel.py`` builds from the bundled XSD files) to find
which identifiable element declarations exist in each DDI flavor, then
compares that set against the tags the IR frontends (``ddigraph.ir``) give a
label in their own tables.  Unlike a curated target list, the target set is
derived deterministically from the schemas that ship with the package, so
the coverage number reflects real schema conformance.

Scope (what is considered "in-scope for graph nodes"):

* **DDI-L 3.x** — every concrete (non-abstract) element whose XSD type
  extends ``MaintainableType``, ``VersionableType`` or ``IdentifiableType``
  (the model's ``kind`` of its class).
  Abstract substitution-group heads (``ControlConstruct``,
  ``ManagedRepresentation``, ``DevelopmentActivity``, ...) are excluded —
  only their concrete substitutes are counted.
* **DDI-Codebook 2.x** — every global element whose complexType (directly
  or via inheritance) includes the ``GLOBALS`` attribute group, i.e. every
  element that can carry an ``ID`` attribute and be referenced (the model's
  ``kind`` ``element``).  Pure text-only types that do not pull in
  ``GLOBALS`` are excluded.
* **DDI-CDI 1.0** — every top-level concrete entity element declared in
  ``ddi-cdi.xsd``, excluding the ``*_<verb>_*`` association elements
  (which are covered by the relationship-coverage section).

The global elements of a flavor are the attributes of its model's tree_root
class; each says its namespace, whether it is abstract, and the element whose
substitution group it is in.

``--structural`` measures the relationship elements, each DDI-L
``*Reference`` and each DDI-CDI ``<Source>_<verb>_<Target>`` association, by
what the frontends emit: one minimal document per element, holding a
reference to an object the document does not hold, parsed, then checked for
an edge to that object's stub (:func:`structural_coverage`).

``--emission`` measures the same elements by what the IR frontends
(``ddigraph.ir.parse``) emit rather than by what the package registers: for
each element it writes a minimal document holding one instance with an ID,
parses it, and checks that a node with the label the spec gives that
element comes out, carrying the ID in its identity. For DDI-CDI it leaves
out the structured datatypes with no identifier and the two containers
(:data:`DDI_CDI_VALUES`, :data:`DDI_CDI_CONTAINERS`).

Usage::

    python scripts/xsd_coverage.py                # human-readable table
    python scripts/xsd_coverage.py --json         # machine-readable JSON
    python scripts/xsd_coverage.py --threshold 100  # require 100% coverage
    python scripts/xsd_coverage.py --emission --emission-threshold 100

Exit codes:
  0 - coverage meets or exceeds the threshold for every flavor
  1 - one or more flavors fall below the threshold
"""

from __future__ import annotations

import argparse
import functools
import json
import re
import sys
import tempfile
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from lxml import etree  # type: ignore[import-untyped,unused-ignore]

if TYPE_CHECKING:
    from ddigraph.mm.model import Attribute, Model

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"


# ---------------------------------------------------------------------------
# The metamodel
# ---------------------------------------------------------------------------


@functools.cache
def _model(flavor: str) -> Model:
    """Return one flavor's metamodel (``codebook``, ``lifecycle`` or ``cdi``)."""
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from ddigraph.mm.model import load_model

    return load_model(flavor)


def _global_elements(flavor: str) -> dict[str, Attribute]:
    """Return a flavor's global elements: the attributes of its tree_root class."""
    (document,) = (cls for cls in _model(flavor).classes.values() if cls.tree_root)
    return document.attributes


def _kind(flavor: str, element: Attribute) -> str | None:
    """Return the ``kind`` the model gives a global element's class, or None."""
    cls = _model(flavor).classes.get(element.range)
    return None if cls is None else cls.annotations.get("kind")


def _ddi_l_identifiables() -> dict[str, set[str]]:
    """Return the DDI-L 3.3 global elements by kind, and the abstract ones apart."""
    found: dict[str, set[str]] = {
        "maintainables": set(),
        "versionables": set(),
        "identifiables": set(),
        "abstracts": set(),
    }
    for name, element in _global_elements("lifecycle").items():
        if element.annotations.get("abstract") == "true":
            found["abstracts"].add(name)
            continue
        kind = _kind("lifecycle", element)
        if kind is not None:
            found[f"{kind}s"].add(name)
    return found


def _ddi_c_identifiable_elements() -> set[str]:
    """Return codebook elements whose type (or an ancestor) carries ``GLOBALS``.

    Every such element can carry an ``ID`` and be referenced.  We return
    their lowercased names so they can be compared directly with the
    codebook loader's dispatch keys (which are lowercase).
    """
    return {
        name.lower()
        for name, element in _global_elements("codebook").items()
        if _kind("codebook", element) == "element"
    }


# Layout/table markup inherited from CALS + pure-presentation elements
# whose only role is visual structure inside a codebook.  These are not
# independently-identifiable objects in the graph sense and are excluded
# from the DDI-C target set.
DDI_C_LAYOUT_EXCLUDES: set[str] = {
    "row",
    "table",
    "tbody",
    "tgroup",
    "thead",
    "colspec",
    "mrow",
    "entry",
    "item",
    "dataitem",
    "codebook",  # the root envelope itself (container, covered by children)
}


def _ddi_cdi_extract(flavor: str = "cdi") -> tuple[set[str], set[str], set[str]]:
    """Return (concrete_entities, association_elements, abstract_elements).

    Associations are ``<Entity>_<verb>_<Entity>`` elements; everything else non-abstract
    is considered an entity element.

    Args:
        flavor: ``cdi``, or the experimental ``cdi11``.
    """
    entities: set[str] = set()
    associations: set[str] = set()
    abstracts: set[str] = set()

    assoc_re = re.compile(r"^[A-Z]\w+_\w+_[A-Z]\w+$")

    for name, element in _global_elements(flavor).items():
        if element.annotations.get("abstract") == "true":
            abstracts.add(name)
        elif assoc_re.match(name):
            associations.add(name)
        else:
            entities.add(name)
    return entities, associations, abstracts


# ---------------------------------------------------------------------------
# Package coverage
# ---------------------------------------------------------------------------


def _load_package_coverage() -> dict[str, Any]:
    """Load the labels and tags the IR frontends read, from their own tables."""
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))

    from ddigraph.ir import cdi, codebook, lifecycle

    cdi_entities = _ddi_cdi_extract()[0]
    return {
        # A DDI-L element is a node when the spec has its tag as a label.
        "fragment_labels": set(lifecycle._LABELS),
        # A Codebook element is a node when the frontend gives its (lowercase) tag a label.
        "codebook_tag_keys": {
            tag
            for tag in _ddi_c_identifiable_elements()
            if codebook._label(etree.Element(tag)) is not None
        },
        # A CDI element is a node when the frontend gives its class a label; it
        # gives one to the containers that hold the objects too.
        "cdi_tag_map_keys": {tag for tag in cdi_entities if cdi._label(tag)},
    }


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------


def _pct(covered: int, total: int) -> float:
    return round(100.0 * covered / total, 1) if total > 0 else 100.0


def _print_table(
    title: str,
    covered: set[str],
    target: set[str],
    *,
    show_extra: bool = True,
) -> float:
    missing = sorted(target - covered)
    extra = sorted(covered - target)
    n_covered = len(target) - len(missing)
    pct = _pct(n_covered, len(target))

    print(f"\n{'=' * 68}")
    print(f"  {title}")
    print(f"  target={len(target)}  covered={n_covered}  pct={pct:.1f}%")
    print(f"{'=' * 68}")

    if missing:
        print(f"\n  MISSING in package ({len(missing)}):")
        for m in missing:
            print(f"    - {m}")
    else:
        print("\n  All target items covered.")

    if show_extra and extra:
        print(f"\n  Extra in package (not in XSD target) ({len(extra)}):")
        for e in extra:
            print(f"    + {e}")

    return pct


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------


def run_audit(json_output: bool = False, threshold: float = 100.0) -> int:
    pkg = _load_package_coverage()

    # DDI-L: scan the latest version (3.3).  3.1/3.2/3.3 have identical
    # identifiable element sets so coverage against 3.3 implies coverage
    # against 3.1/3.2 as well.
    ddi_l_3_3 = _ddi_l_identifiables()
    ddi_l_in_scope = (
        ddi_l_3_3["maintainables"] | ddi_l_3_3["versionables"] | ddi_l_3_3["identifiables"]
    )
    ddi_l_covered = pkg["fragment_labels"] & ddi_l_in_scope
    pct_ddi_l = _pct(len(ddi_l_covered), len(ddi_l_in_scope))

    # DDI-Codebook
    ddi_c_all = _ddi_c_identifiable_elements()
    ddi_c_scope = ddi_c_all - DDI_C_LAYOUT_EXCLUDES
    ddi_c_covered = pkg["codebook_tag_keys"] & ddi_c_scope
    pct_ddi_c = _pct(len(ddi_c_covered), len(ddi_c_scope))

    # DDI-CDI
    cdi_entities, cdi_assocs, cdi_abs = _ddi_cdi_extract()
    cdi_covered = pkg["cdi_tag_map_keys"] & cdi_entities
    pct_cdi = _pct(len(cdi_covered), len(cdi_entities))

    if json_output:
        report = {
            "ddi_l": {
                "scope_description": (
                    "concrete Maintainable + Versionable + Identifiable elements "
                    "in DDI-L 3.3 (same set as 3.1/3.2)"
                ),
                "target": sorted(ddi_l_in_scope),
                "target_count": len(ddi_l_in_scope),
                "covered": sorted(ddi_l_covered),
                "covered_count": len(ddi_l_covered),
                "missing": sorted(ddi_l_in_scope - pkg["fragment_labels"]),
                "coverage_pct": pct_ddi_l,
                "abstracts_excluded": sorted(ddi_l_3_3["abstracts"]),
            },
            "ddi_c": {
                "scope_description": (
                    "global codebook elements whose complexType carries the GLOBALS "
                    "attribute group (excluding layout markup)"
                ),
                "target": sorted(ddi_c_scope),
                "target_count": len(ddi_c_scope),
                "covered": sorted(ddi_c_covered),
                "covered_count": len(ddi_c_covered),
                "missing": sorted(ddi_c_scope - pkg["codebook_tag_keys"]),
                "coverage_pct": pct_ddi_c,
                "layout_excludes": sorted(DDI_C_LAYOUT_EXCLUDES),
            },
            "ddi_cdi": {
                "scope_description": (
                    "concrete top-level entity elements in ddi-cdi.xsd (associations excluded)"
                ),
                "target": sorted(cdi_entities),
                "target_count": len(cdi_entities),
                "covered": sorted(cdi_covered),
                "covered_count": len(cdi_covered),
                "missing": sorted(cdi_entities - pkg["cdi_tag_map_keys"]),
                "coverage_pct": pct_cdi,
                "associations_found": len(cdi_assocs),
                "abstracts_excluded": sorted(cdi_abs),
            },
        }
        print(json.dumps(report, indent=2))
    else:
        print(f"\n{'=' * 68}")
        print("  ddigraph XSD Coverage Audit (real XSD scan)")
        print(f"{'=' * 68}")

        _print_table(
            "DDI-L 3.x concrete identifiables (Maint + Vers + Ident)",
            pkg["fragment_labels"],
            ddi_l_in_scope,
            show_extra=False,
        )
        _print_table(
            "DDI-Codebook elements with GLOBALS (layout markup excluded)",
            pkg["codebook_tag_keys"],
            ddi_c_scope,
            show_extra=False,
        )
        _print_table(
            "DDI-CDI 1.0 concrete entity elements",
            pkg["cdi_tag_map_keys"],
            cdi_entities,
            show_extra=False,
        )

        print(f"\n{'=' * 68}")
        print("  SUMMARY")
        print(f"{'=' * 68}")
        print(f"  DDI-L 3.x coverage:   {pct_ddi_l:6.1f}%")
        print(f"  DDI-C 2.x coverage:   {pct_ddi_c:6.1f}%")
        print(f"  DDI-CDI 1.0 coverage: {pct_cdi:6.1f}%")
        print(f"{'=' * 68}\n")

    failed = False
    for label, pct in (
        ("DDI-L", pct_ddi_l),
        ("DDI-C", pct_ddi_c),
        ("DDI-CDI", pct_cdi),
    ):
        if pct < threshold:
            print(
                f"FAIL: {label} coverage {pct:.1f}% is below threshold {threshold:.1f}%",
                file=sys.stderr,
            )
            failed = True

    return 1 if failed else 0


# ---------------------------------------------------------------------------
# Structural coverage (relationship dimension)
# ---------------------------------------------------------------------------


def _ddi_l_reference_elements() -> set[str]:
    """Return every ``*Reference``-suffixed global element of DDI-L."""
    return {name for name in _global_elements("lifecycle") if name.endswith("Reference")}


def _ddi_cdi_associations() -> set[str]:
    """Return every ``<Source>_<verb>_<Target>`` association tag in DDI-CDI.

    An association is a child element of the class that declares it, or
    (in principle) a global element.
    """
    assoc_re = re.compile(r"^[A-Z]\w*_\w+_[A-Z]\w*$")
    found = {name for name in _global_elements("cdi") if assoc_re.match(name)}
    for cls in _model("cdi").classes.values():
        found.update(
            name
            for name, attribute in cls.attributes.items()
            if attribute.annotations.get("xml") == "element" and assoc_re.match(name)
        )
    return found


#: The DDI-L element that holds a reference no chain from a ``Fragment`` reaches.
REFERENCE_HOLDER = "Sequence"

#: Parses one document of a flavor and yields ``(type, end key)`` for each
#: relationship it emits. The structural audit takes one as an argument, so
#: the same audit measures any parser; :func:`ir_edges` by default.
type EdgeEmitter = Callable[[Path, str], Iterable[tuple[str, str]]]


def ir_edges(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
    """Emit the relationships of the IR frontends, ``ddigraph.ir.parse``.

    Args:
        path: The document.
        flavor: ``lifecycle`` or ``cdi``.

    Yields:
        Each relationship's type, and the key of its end.
    """
    from ddigraph import ir

    for chunk in ir.parse(path, flavor=flavor, dataset_id="emission", engine="lxml"):
        for relationship in chunk.relationships:
            yield relationship.type, relationship.end


def structural_coverage(
    key: str, edges: EdgeEmitter = ir_edges, tags: Iterable[str] | None = None
) -> dict[str, Any]:
    """Measure which relationship elements of one flavor's XSD a parser turns into edges.

    Each element goes in a document of its own, built as the emission audit
    builds one, with the shortest chain of ancestors the XSD allows: a DDI-L
    ``*Reference`` names the identity :data:`EMISSION_ID` gives, and a DDI-CDI
    ``<Source>_<verb>_<Target>`` association holds a ``ddiReference`` to it,
    in an object of its source class. A DDI-L reference no chain from a
    ``Fragment`` reaches goes in a :data:`REFERENCE_HOLDER`, except the
    ``TopLevelReference``, which a ``FragmentInstance`` holds.
    The element counts when the parser emits an edge that ends at that
    identity's node, a stub, since the document does not hold it.

    Args:
        key: ``ddi_l`` or ``ddi_cdi``.
        edges: The parser to measure; the IR frontends by default.
        tags: Measure only these elements; by default, every one the XSD
            declares.

    Returns:
        The report: ``target`` (the elements measured), ``target_count``,
        ``covered_count``, ``missing`` (the elements with no edge, sorted)
        and ``coverage_pct``.
    """
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from ddigraph import urn

    spec = _EMISSION_FLAVORS[key]
    model = _content_model(spec.flavor)
    targets = _emission_targets(key)
    if tags is None:
        declared = _ddi_l_reference_elements() if key == "ddi_l" else _ddi_cdi_associations()
        tags = sorted(declared)
    measured = list(tags)
    end = urn.key(urn.Urn("emission", EMISSION_ID, "1"))

    missing: list[str] = []
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "structural.xml"
        for tag in measured:
            if key == "ddi_cdi":
                # An association is declared in its source class's type, not globally.
                chain = [*_ancestor_chain(model, spec.root, tag.split("_", 1)[0]), tag]
            else:
                chain = _ancestor_chain(model, spec.root, tag)
                if chain == [tag] and tag != "TopLevelReference":
                    # No chain from a Fragment reaches an abstract reference, or one whose
                    # holder the content model does not follow; the frontend reads a
                    # reference anywhere in a node. A TopLevelReference stays at the root.
                    chain = [*_ancestor_chain(model, spec.root, REFERENCE_HOLDER), tag]
            document = _emission_document(spec.flavor, model, chain, targets, reference=True)
            path.write_bytes(document)
            try:
                emitted = any(found == end for _type, found in edges(path, spec.flavor))
            except Exception:  # noqa: BLE001 - a parser that fails on one document fails that element
                emitted = False
            if not emitted:
                missing.append(tag)

    covered = len(measured) - len(missing)
    return {
        "scope_description": (
            "XSD-declared *Reference elements that the DDI-L frontend turns into edges"
            if key == "ddi_l"
            else "XSD-declared <Source>_<verb>_<Target> associations that the DDI-CDI "
            "frontend turns into edges"
        ),
        "target": measured,
        "target_count": len(measured),
        "covered_count": covered,
        "missing": sorted(missing),
        "coverage_pct": _pct(covered, len(measured)),
    }


@functools.cache
def _structural_coverage() -> dict[str, dict[str, Any]]:
    """Compute relationship structural coverage per flavor.

    DDI-Codebook expresses relationships by containment and ID attributes,
    not reference elements, so it has no target and counts as 100%.

    Returns:
        One :func:`structural_coverage` report per flavor, keyed ``ddi_l``,
        ``ddi_c`` and ``ddi_cdi``.
    """
    return {
        "ddi_l": structural_coverage("ddi_l"),
        "ddi_c": {
            "scope_description": (
                "DDI-Codebook expresses relationships via positional "
                "containment, not reference tags; structural relationship "
                "coverage is not applicable to this flavor"
            ),
            "target": [],
            "target_count": 0,
            "covered_count": 0,
            "missing": [],
            "coverage_pct": 100.0,
        },
        "ddi_cdi": structural_coverage("ddi_cdi"),
    }


def _print_structural_table(label: str, report: dict[str, Any]) -> None:
    """Print one flavor's structural coverage as a human-readable table."""
    target = report["target_count"]
    covered = report["covered_count"]
    pct = report["coverage_pct"]
    missing = report["missing"]

    print(f"\n{'=' * 68}")
    print(f"  {label}")
    print(f"  {report['scope_description']}")
    print(f"  target={target}  covered={covered}  pct={pct:.1f}%")
    print(f"{'=' * 68}")
    if not target:
        print("\n  Not applicable for this flavor.")
        return
    if missing:
        sample = missing[:20]
        print(f"\n  MISSING from runtime ({len(missing)}; first 20 shown):")
        for m in sample:
            print(f"    - {m}")
        if len(missing) > len(sample):
            print(f"    ... and {len(missing) - len(sample)} more")
    else:
        print("\n  All XSD-declared relationships covered.")


def run_structural_audit(json_output: bool = False, threshold: float = 0.0) -> int:
    """Report relationship structural coverage per flavor.

    Args:
        json_output: When True, emit a machine-readable JSON report.
        threshold: Minimum acceptable coverage percentage per flavor.
            Defaults to 0.0 (advisory only). CI runs the structural check
            at 100.0; the override file absorbs documented exceptions.

    Returns:
        Process exit code (0 if every flavor meets the threshold).
    """
    report = _structural_coverage()

    if json_output:
        print(json.dumps(report, indent=2))
    else:
        print(f"\n{'=' * 68}")
        print("  ddigraph XSD Structural Coverage (relationship dimension)")
        print(f"{'=' * 68}")
        _print_structural_table("DDI-L 3.x *Reference coverage", report["ddi_l"])
        _print_structural_table("DDI-Codebook 2.x", report["ddi_c"])
        _print_structural_table("DDI-CDI 1.0 association coverage", report["ddi_cdi"])
        print(f"\n{'=' * 68}")
        print("  SUMMARY")
        print(f"{'=' * 68}")
        for key, label in (
            ("ddi_l", "DDI-L *Reference"),
            ("ddi_c", "DDI-Codebook"),
            ("ddi_cdi", "DDI-CDI association"),
        ):
            print(f"  {label:30s}{report[key]['coverage_pct']:6.1f}%")
        print(f"{'=' * 68}\n")

    failed = False
    for key, label in (
        ("ddi_l", "DDI-L"),
        ("ddi_cdi", "DDI-CDI"),
    ):
        pct = float(report[key]["coverage_pct"])
        if pct < threshold:
            print(
                f"FAIL: {label} structural coverage {pct:.1f}% is below threshold {threshold:.1f}%",
                file=sys.stderr,
            )
            failed = True

    return 1 if failed else 0


# ---------------------------------------------------------------------------
# Emission coverage (what the parsers emit)
# ---------------------------------------------------------------------------

#: Parses one document of a flavor (``codebook``, ``lifecycle`` or ``cdi``)
#: and yields ``(label, identity)`` for each node it emits, with the
#: node's identity as text. The emission audit takes one as an argument,
#: so the same audit measures any parser; :func:`ir_emitter` by default.
type Emitter = Callable[[Path, str], Iterable[tuple[str, str]]]

#: The ID the measured element carries. Its ancestors get
#: ``emission-ancestor-<n>``, which never contains it.
EMISSION_ID = "emission-target"

#: Codebook elements whose node has a label of its own in the spec. Every
#: other in-scope Codebook element becomes a ``DDIGenericIdentifiable``.
CODEBOOK_LABELS: dict[str, str] = {
    "catgry": "Category",
    "catgryGrp": "CategoryGroup",
    "citation": "Citation",
    "docDscr": "DocumentDescription",
    "exPostEvaluation": "ExPostEvaluation",
    "fileDscr": "DataFile",
    "nCube": "NCube",
    "nCubeGrp": "NCubeGroup",
    "otherMat": "OtherMaterial",
    "qualityStatement": "QualityStatement",
    "sampleFrame": "SampleFrame",
    "stdyDscr": "Study",
    "studyAuthorization": "StudyAuthorization",
    "studyDevelopment": "StudyDevelopment",
    "var": "Variable",
    "varGrp": "VarGroup",
}

#: DDI-CDI structured datatypes with no ``identifier``: values an object
#: holds, never nodes of their own, so outside the emission scope. Each is
#: an XSD element only so that a document may hold one alone.
DDI_CDI_VALUES = frozenset(
    {
        "AccessInformation",
        "AccessLocation",
        "Address",
        "AgentInRole",
        "AssociationReference",
        "BibliographicName",
        "CombinedDate",
        "Command",
        "CommandCode",
        "CommandFile",
        "ContactInformation",
        "ControlledVocabularyEntry",
        "CorrespondenceDefinition",
        "DateRange",
        "ElectronicMessageSystem",
        "Email",
        "EmbargoInformation",
        "FundingInformation",
        "GeoRole",
        "Identifier",
        "IndividualName",
        "InternationalIdentifier",
        "InternationalRegistrationDataIdentifier",
        "InternationalString",
        "LabelForDisplay",
        "LanguageString",
        "LicenseInformation",
        "ModelIdentification",
        "NonDdiIdentifier",
        "NonIsoDate",
        "ObjectAttributeSelector",
        "ObjectName",
        "OrganizationName",
        "PairedControlledVocabularyEntry",
        "PrivateImage",
        "ProvenanceInformation",
        "RationaleDefinition",
        "Reference",
        "Selector",
        "SpatialCoordinate",
        "SpatialPoint",
        "SpecializationRole",
        "Statistic",
        "StructureSpecification",
        "Telephone",
        "TextPositionSelector",
        "TimeRole",
        "TypedString",
        "WebLink",
    }
)

#: DDI-CDI roots that hold the objects; neither is a node.
DDI_CDI_CONTAINERS = frozenset({"Wrapper", "DDICDIModels"})

_REUSABLE_NS = "ddi:reusable:3_3"


class _EmissionFlavor(NamedTuple):
    """How the emission audit builds documents of one flavor."""

    label: str
    flavor: str
    root: str
    scope: str


_EMISSION_FLAVORS: dict[str, _EmissionFlavor] = {
    "ddi_l": _EmissionFlavor(
        "DDI-L",
        "lifecycle",
        "Fragment",
        "concrete Maintainable + Versionable + Identifiable elements in DDI-L 3.3",
    ),
    "ddi_c": _EmissionFlavor(
        "DDI-C",
        "codebook",
        "codeBook",
        "global codebook elements whose complexType carries GLOBALS (layout markup excluded)",
    ),
    "ddi_cdi": _EmissionFlavor(
        "DDI-CDI",
        "cdi",
        "Wrapper",
        "concrete top-level elements in ddi-cdi.xsd (associations, datatypes with no "
        "identifier and the two containers excluded)",
    ),
}


#: The experimental flavors' emission scopes. The default audit leaves them
#: out; :func:`emission_coverage` measures one when given its key.
_EXPERIMENTAL_EMISSION_FLAVORS: dict[str, _EmissionFlavor] = {
    "ddi_l4": _EmissionFlavor(
        "DDI-L 4.0",
        "lifecycle4",
        "ItemContainer",
        "every item a DDI-L 4.0 ItemContainer may hold (its concrete Maintainables and "
        "Versionables)",
    ),
    "ddi_cdi11": _EmissionFlavor(
        "DDI-CDI 1.1",
        "cdi11",
        "Wrapper",
        "concrete top-level elements in the DDI-CDI 1.1 ddi-cdi.xsd (associations, "
        "datatypes with no identifier and the two containers excluded)",
    ),
}


def _cdi_values(flavor: str) -> set[str]:
    """Return a CDI model's global elements whose class holds no identifier.

    For DDI-CDI 1.0 they are :data:`DDI_CDI_VALUES` and the containers.
    """
    model = _model(flavor)

    def identified(name: str) -> bool:
        while name in model.classes:
            if "identifier" in model.classes[name].attributes:
                return True
            name = model.classes[name].is_a or ""
        return False

    return {
        name
        for name, element in _global_elements(flavor).items()
        if "_" not in name and not identified(element.range)
    }


class _ContentModel(NamedTuple):
    """Which elements each element of a schema may hold."""

    children: dict[str, list[str]]
    namespaces: dict[str, str]
    abstract: set[str]


@functools.cache
def _content_model(flavor: str) -> _ContentModel:
    """Map each global element of a flavor's model to the global elements it may hold.

    An element may hold the global elements its class refers to (its slots
    annotated ``global``), itself or through the classes it extends (a
    restriction declares all its children), and every member of the
    substitution group of one of those. A local element is not followed, even
    when a global element has its name.

    Args:
        flavor: ``codebook``, ``lifecycle`` or ``cdi``.

    Returns:
        Each element's children in name order, the namespace that declares
        each element, and the abstract elements, which no document holds.
    """
    model = _model(flavor)
    elements = _global_elements(flavor)
    substitutes: dict[str, list[str]] = {}
    for name, element in elements.items():
        head = element.annotations.get("substitutes")
        if head is not None:
            substitutes.setdefault(head, []).append(name)

    def particles(class_name: str | None) -> Iterator[str]:
        cls = model.classes.get(class_name or "")
        if cls is None:
            return
        for name, attribute in cls.attributes.items():
            if attribute.annotations.get("global") == "true" and name in elements:
                yield name
        if cls.annotations.get("derivation") != "restriction":
            yield from particles(cls.is_a)

    def substitution(name: str) -> Iterator[str]:
        yield name
        for member in substitutes.get(name, []):
            yield from substitution(member)

    children = {
        name: sorted(
            {member for particle in particles(element.range) for member in substitution(particle)}
        )
        for name, element in elements.items()
    }
    namespaces = {name: element.annotations["namespace"] for name, element in elements.items()}
    abstract = {name for name, element in elements.items() if element.annotations.get("abstract")}
    return _ContentModel(children, namespaces, abstract)


def _emission_targets(key: str) -> set[str]:
    """Return the elements the nominal audit counts for one flavor, by their XSD names.

    Args:
        key: ``ddi_l``, ``ddi_c`` or ``ddi_cdi``, or an experimental key of
            :data:`_EXPERIMENTAL_EMISSION_FLAVORS`.

    Returns:
        The element names, as the XSD writes them.
    """
    if key == "ddi_cdi11":
        return _ddi_cdi_extract("cdi11")[0] - _cdi_values("cdi11") - DDI_CDI_CONTAINERS
    if key == "ddi_l4":
        return _ddi_l4_items()
    if key == "ddi_l":
        found = _ddi_l_identifiables()
        return found["maintainables"] | found["versionables"] | found["identifiables"]
    if key == "ddi_c":
        # The nominal audit lowercases Codebook names; documents need the XSD's.
        names = {name.lower(): name for name in _global_elements("codebook")}
        return {names[tag] for tag in _ddi_c_identifiable_elements() - DDI_C_LAYOUT_EXCLUDES}
    return _ddi_cdi_extract()[0] - DDI_CDI_VALUES - DDI_CDI_CONTAINERS


def _ddi_l4_items() -> set[str]:
    """Return the items of DDI-L 4.0: the slots of ``ItemContainer``'s class that are no reference.

    ``ItemContainer`` is the model's only global element, so an item is a
    local element of it, and its chain is ``ItemContainer`` and the item.
    """
    container = _model("lifecycle4").classes[_global_elements("lifecycle4")["ItemContainer"].range]
    return {
        name
        for name, slot in container.attributes.items()
        if slot.annotations.get("reference") != "true"
    }


def _ancestor_chain(model: _ContentModel, root: str, element: str) -> list[str]:
    """Return the shortest chain of concrete elements from ``root`` down to ``element``.

    Args:
        model: The flavor's content model.
        root: The element every chain starts from.
        element: The element the chain ends at.

    Returns:
        The chain, ``root`` first. An element no chain reaches is the root of
        its own document, as any global XSD element may be: ``[element]``.
    """
    chains = deque([[root]])
    seen = {root}
    while chains:
        chain = chains.popleft()
        if chain[-1] == element:
            return chain
        for child in model.children.get(chain[-1], []):
            if child not in seen and child not in model.abstract:
                seen.add(child)
                chains.append([*chain, child])
    return [element]


def _write_cdi_identifier(parent: etree._Element, id_: str) -> None:
    """Give ``parent`` the three parts of a DDI-CDI identifier for ``id_``."""
    namespace = etree.QName(parent).namespace
    for tag, text in (
        ("dataIdentifier", id_),
        ("registrationAuthorityIdentifier", "emission"),
        ("versionIdentifier", "1"),
    ):
        etree.SubElement(parent, f"{{{namespace}}}{tag}").text = text


def _write_id(flavor: str, node: etree._Element, id_: str) -> None:
    """Give ``node`` the ID ``id_``, as the flavor's XSD writes one."""
    if flavor == "codebook":
        node.set("ID", id_)
    elif flavor == "lifecycle":
        for tag, text in (("Agency", "emission"), ("ID", id_), ("Version", "1")):
            etree.SubElement(node, f"{{{_REUSABLE_NS}}}{tag}").text = text
    elif flavor == "lifecycle4":
        namespace = etree.QName(node).namespace
        text = f"urn:ddi:emission:{id_}:1"
        for tag, value in (("URN", text), ("Agency", "emission"), ("ID", id_), ("Version", "1")):
            etree.SubElement(node, f"{{{namespace}}}{tag}").text = value
    else:
        namespace = etree.QName(node).namespace
        identifier = etree.SubElement(node, f"{{{namespace}}}identifier")
        _write_cdi_identifier(etree.SubElement(identifier, f"{{{namespace}}}ddiIdentifier"), id_)


def _write_reference(flavor: str, node: etree._Element, id_: str) -> None:
    """Make ``node`` a reference to the identity ``id_`` gives, as the flavor's XSD writes one."""
    if flavor == "lifecycle":
        _write_id(flavor, node, id_)
        etree.SubElement(node, f"{{{_REUSABLE_NS}}}TypeOfObject").text = "Identifiable"
    elif flavor == "lifecycle4":
        _write_id(flavor, node, id_)
        namespace = etree.QName(node).namespace
        etree.SubElement(node, f"{{{namespace}}}TypeOfObject").text = "Identifiable"
    else:
        namespace = etree.QName(node).namespace
        _write_cdi_identifier(etree.SubElement(node, f"{{{namespace}}}ddiReference"), id_)


def _emission_document(
    flavor: str,
    model: _ContentModel,
    chain: list[str],
    targets: set[str],
    *,
    reference: bool = False,
) -> bytes:
    """Write a document of ``chain``, nested, whose last element has :data:`EMISSION_ID`.

    Args:
        flavor: ``codebook``, ``lifecycle`` or ``cdi``.
        model: The flavor's content model, for each element's namespace.
        chain: The elements, outermost first.
        targets: The flavor's in-scope elements. Each one between the root
            and the last element gets an ID too, so the parser can read it.
        reference: Make the last element a reference to the identity
            :data:`EMISSION_ID` gives, instead of giving it that identity.

    Returns:
        The document. A DDI-L chain is wrapped in a ``FragmentInstance``.
    """
    names = ["FragmentInstance", *chain] if flavor == "lifecycle" else chain
    root = etree.Element(
        f"{{{model.namespaces[names[0]]}}}{names[0]}", nsmap={None: model.namespaces[names[0]]}
    )
    node = root
    for position, name in enumerate(names[1:], start=1):
        # An element declared inside a type is in its parent's namespace.
        namespace = model.namespaces.get(name, etree.QName(node).namespace)
        node = etree.SubElement(node, f"{{{namespace}}}{name}")
        if position < len(names) - 1 and name in targets:
            _write_id(flavor, node, f"emission-ancestor-{position}")
    if reference:
        _write_reference(flavor, node, EMISSION_ID)
    else:
        _write_id(flavor, node, EMISSION_ID)
    return bytes(etree.tostring(root, xml_declaration=True, encoding="UTF-8"))


def _expected_label(flavor: str, element: str) -> str | None:
    """Return the label the spec gives ``element``'s node, or None for none."""
    from ddigraph.ir import cdi, cdi11
    from ddigraph.schema._generated.model import LABELS

    if flavor == "codebook":
        label: str | None = CODEBOOK_LABELS.get(element, "DDIGenericIdentifiable")
    elif flavor in ("lifecycle", "lifecycle4"):
        label = element
    elif flavor == "cdi11":
        label = cdi11._label(element)
    else:
        label = cdi._label(element)
    return label if label in LABELS[flavor] else None


def ir_emitter(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
    """Emit through the IR frontends, ``ddigraph.ir.parse``; stubs are not emitted.

    Args:
        path: The document.
        flavor: ``codebook``, ``lifecycle`` or ``cdi``.

    Yields:
        Each node's label, and its identity's text form.
    """
    from ddigraph import ir, urn

    for chunk in ir.parse(path, flavor=flavor, dataset_id="emission", engine="lxml"):
        for node in chunk.nodes:
            if node.unresolved is None:
                yield node.label, urn.text(node.identity)


def emission_coverage(
    key: str, emitter: Emitter = ir_emitter, elements: Iterable[str] | None = None
) -> dict[str, Any]:
    """Measure what a parser emits for each in-scope element of one flavor.

    Each element goes in a document of its own, with the shortest chain of
    ancestors the XSD allows from the flavor's root, and carries
    :data:`EMISSION_ID`. It counts as emitted when the parser emits a node
    with the label the schema gives it whose identity holds that ID.

    Args:
        key: ``ddi_l``, ``ddi_c`` or ``ddi_cdi``, or an experimental key of
            :data:`_EXPERIMENTAL_EMISSION_FLAVORS`.
        emitter: The parser to measure; the IR frontends by default.
        elements: Measure only these elements, by XSD name; by default,
            every element in the flavor's emission scope.

    Returns:
        The report: ``target_count``, ``emitted_count``, ``coverage_pct``, and
        ``missing``, which maps each element not emitted to why: ``no label``
        (the spec gives it none), ``dropped`` (no node holds the ID),
        ``wrong label`` or ``error``, followed by its ancestor chain.
    """
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))

    spec = {**_EMISSION_FLAVORS, **_EXPERIMENTAL_EMISSION_FLAVORS}[key]
    model = _content_model(spec.flavor)
    targets = _emission_targets(key)
    measured = sorted(targets) if elements is None else list(elements)

    missing: dict[str, str] = {}
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "emission.xml"
        for element in measured:
            if key == "ddi_l4":
                chain = [spec.root, element]
            else:
                chain = _ancestor_chain(model, spec.root, element)
            path.write_bytes(_emission_document(spec.flavor, model, chain, targets))
            expected = _expected_label(spec.flavor, element)
            try:
                labels = {
                    label
                    for label, identity in emitter(path, spec.flavor)
                    if EMISSION_ID in identity
                }
            except Exception as error:  # noqa: BLE001 - a parser that fails on one document fails that element
                reason = f"error: {type(error).__name__}: {error}"
            else:
                if expected is None:
                    reason = "no label"
                elif expected in labels:
                    continue
                elif labels:
                    reason = f"wrong label {', '.join(sorted(labels))} (the spec says {expected})"
                else:
                    reason = "dropped"
            missing[element] = f"{reason}, in {'/'.join(chain)}"

    emitted = len(measured) - len(missing)
    return {
        "scope_description": spec.scope,
        "target_count": len(measured),
        "emitted_count": emitted,
        "coverage_pct": _pct(emitted, len(measured)),
        "missing": missing,
    }


def _print_emission_table(title: str, report: dict[str, Any]) -> None:
    """Print one flavor's emission coverage as a human-readable table."""
    print(f"\n{'=' * 68}")
    print(f"  {title}")
    print(f"  {report['scope_description']}")
    print(
        f"  target={report['target_count']}  emitted={report['emitted_count']}"
        f"  pct={report['coverage_pct']:.1f}%"
    )
    print(f"{'=' * 68}")
    if report["missing"]:
        print(f"\n  NOT EMITTED ({len(report['missing'])}):")
        for element, reason in report["missing"].items():
            print(f"    - {element}: {reason}")
    else:
        print("\n  Every element is emitted.")


def run_emission_audit(
    json_output: bool = False,
    threshold: float = 0.0,
    emitter: Emitter = ir_emitter,
    experimental: bool = False,
) -> int:
    """Report emission coverage per flavor.

    Args:
        json_output: When True, emit a machine-readable JSON report.
        threshold: Minimum acceptable coverage percentage per flavor.
            Defaults to 0.0 (advisory only).
        emitter: The parser to measure; the IR frontends by default.
        experimental: Measure the experimental flavors of
            :data:`_EXPERIMENTAL_EMISSION_FLAVORS` too, after the stable ones.

    Returns:
        Process exit code (0 if every flavor meets the threshold).
    """
    flavors = {**_EMISSION_FLAVORS, **(_EXPERIMENTAL_EMISSION_FLAVORS if experimental else {})}
    report = {key: emission_coverage(key, emitter) for key in flavors}

    if json_output:
        print(json.dumps(report, indent=2))
    else:
        print(f"\n{'=' * 68}")
        print("  ddigraph XSD Emission Coverage (what the parsers emit)")
        print(f"{'=' * 68}")
        for key, spec in flavors.items():
            _print_emission_table(f"{spec.label} emission", report[key])
        print(f"\n{'=' * 68}")
        print("  SUMMARY")
        print(f"{'=' * 68}")
        for key, spec in flavors.items():
            print(f"  {spec.label + ' emission':30s}{report[key]['coverage_pct']:6.1f}%")
        print(f"{'=' * 68}\n")

    failed = False
    for key, spec in flavors.items():
        pct = float(report[key]["coverage_pct"])
        if pct < threshold:
            print(
                f"FAIL: {spec.label} emission coverage {pct:.1f}% is below threshold "
                f"{threshold:.1f}%",
                file=sys.stderr,
            )
            failed = True

    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--threshold", type=float, default=100.0, help="Minimum coverage (default 100)."
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--structural",
        action="store_true",
        help=(
            "Measure relationship coverage by what the IR frontends emit: one "
            "minimal document per XSD-declared reference or association, parsed, "
            "then checked for the edge. Lists each element with no edge."
        ),
    )
    parser.add_argument(
        "--structural-threshold",
        type=float,
        default=0.0,
        help=(
            "Minimum structural coverage percentage (default 0.0, advisory; CI runs it at 100.0)."
        ),
    )
    modes.add_argument(
        "--emission",
        action="store_true",
        help=(
            "Measure element coverage by what the IR frontends emit: one minimal "
            "document per element, parsed, then checked for a node with the "
            "element's label and ID. Lists each element not emitted and why."
        ),
    )
    parser.add_argument(
        "--emission-threshold",
        type=float,
        default=0.0,
        help="Minimum emission coverage percentage (default 0.0, advisory).",
    )
    parser.add_argument(
        "--experimental",
        action="store_true",
        help=(
            "With --emission, measure the experimental flavors too: DDI-L 4.0 "
            "(lifecycle4) and DDI-CDI 1.1 (cdi11)."
        ),
    )
    args = parser.parse_args()
    if args.experimental and not args.emission:
        parser.error("--experimental needs --emission")
    if args.structural:
        return run_structural_audit(json_output=args.json, threshold=args.structural_threshold)
    if args.emission:
        return run_emission_audit(
            json_output=args.json,
            threshold=args.emission_threshold,
            experimental=args.experimental,
        )
    return run_audit(json_output=args.json, threshold=args.threshold)


if __name__ == "__main__":
    raise SystemExit(main())
