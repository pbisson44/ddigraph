"""Validate a DDI file against the XSD its flavor and version call for.

The package has always shipped the official DDI schemas -- 154 XSD files
across DDI-Codebook 2.6, DDI-Lifecycle 3.1/3.2/3.3 and DDI-CDI 1.0 -- but
only the build-time codegen ever read them. Nothing let a user ask the
question a data archivist asks first: *is this file even valid DDI?*

This does. It needs no new dependency: ``lxml`` is already required, and
its ``XMLSchema`` covers XSD 1.0, which is what the DDI schemas are
written in.

Validation is **opt-in**, and deliberately so. Published DDI is often
imperfect -- archives ship files that parse fine and load fine but do not
strictly validate -- and refusing to read them would make the package less
useful, not more. ``ddigraph load`` therefore keeps its forgiving
behaviour unless you ask for strictness with ``--validate``.

``validate(..., engine="rust")`` asks the Rust engine's validating
automaton instead, which checks the file in the pass that reads it. It is
experimental: lxml's ``XMLSchema`` stays the default and the reference, and
it decides whenever the automaton cannot.

Two of the bundled schemas, as published, do not compile everywhere, so
ddigraph repairs them in memory: see :func:`_repair_cdi11_types` and
:func:`_repair_lifecycle4_decimals`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from ddigraph.logging import get_logger
from ddigraph.resources import schema_bundle_root

if TYPE_CHECKING:
    from lxml import etree as _etree

logger = get_logger(__name__)

#: XSD namespace, used when walking a schema document.
XS = "{http://www.w3.org/2001/XMLSchema}"

#: Entry-point schema per ``(flavor, version)``. ``None`` means the flavor
#: has a single shipped version.
_ENTRY_POINTS: dict[tuple[str, str | None], str] = {
    ("codebook", None): "ddi-c/codebook.xsd",
    ("lifecycle", "3_1"): "ddi/v3_1/instance_3_1.xsd",
    ("lifecycle", "3_2"): "ddi/v3_2/instance_3_2.xsd",
    ("lifecycle", "3_3"): "ddi/v3_3/instance_3_3.xsd",
    ("cdi", None): "ddi-cdi/xml-schema/ddi-cdi.xsd",
    # Experimental: DDI-Lifecycle 4.0 public review and DDI-CDI 1.1 beta.
    ("lifecycle4", None): "ddi-l4/lifecycle40.xsd",
    ("cdi11", None): "ddi-cdi-1.1/xml-schema/ddi-cdi.xsd",
}

#: DDI-L declares its version in the namespace: ``ddi:instance:3_3``.
_LIFECYCLE_VERSION = re.compile(r"ddi:[a-z]+:(3_\d)")

#: Version used when a DDI-L file declares none we recognise. 3.3 is the
#: current release and a superset of the earlier two for our purposes.
DEFAULT_LIFECYCLE_VERSION = "3_3"


@dataclass(slots=True, frozen=True)
class ValidationIssue:
    """One schema violation.

    Attributes:
        line: 1-indexed line in the source document, or 0 if unknown.
        column: Column, or 0 if unknown.
        message: The parser's description of the violation.
    """

    line: int
    column: int
    message: str

    def __str__(self) -> str:
        return f"line {self.line}: {self.message}" if self.line else self.message


@dataclass(slots=True)
class ValidationResult:
    """Outcome of validating one file.

    Attributes:
        valid: True when the document satisfies the schema.
        flavor: The DDI flavor validated against.
        version: The flavor's version, where it has more than one.
        schema: Path of the entry-point XSD used.
        issues: Every violation found, in document order. The Rust engine
            gives the first one only.
        engine: The engine that decided: ``lxml`` or ``rust`` (experimental).
        unsupported: Why the Rust engine could not decide, when it was asked
            to and lxml decided instead; None otherwise.
    """

    valid: bool
    flavor: str
    schema: Path
    version: str | None = None
    issues: list[ValidationIssue] = field(default_factory=list)
    engine: str = "lxml"
    unsupported: str | None = None

    def __bool__(self) -> bool:
        return self.valid


class SchemaUnavailableError(RuntimeError):
    """Raised when no bundled schema covers a flavor or version."""


class GraphParseError(ValueError):
    """Raised when an RDF file cannot be parsed, so there is no graph to check."""


def _lifecycle_version(root: _etree._Element) -> str:
    """Return the DDI-L version a document declares, from its namespaces."""
    for uri in root.nsmap.values():
        if not uri:
            continue
        found = _LIFECYCLE_VERSION.search(uri)
        if found:
            return found.group(1)
    return DEFAULT_LIFECYCLE_VERSION


def schema_path(flavor: str, version: str | None = None) -> Path:
    """Return the entry-point XSD for a flavor.

    Args:
        flavor: ``"codebook"``, ``"lifecycle"`` or ``"cdi"``, or the
            experimental ``"lifecycle4"`` or ``"cdi11"``.
        version: DDI-L version such as ``"3_3"``. Ignored for the others.

    Returns:
        Path to the schema inside the bundle.

    Raises:
        SchemaUnavailableError: If no bundled schema matches.
    """
    key = (flavor, version if flavor == "lifecycle" else None)
    relative = _ENTRY_POINTS.get(key)
    if relative is None:
        known = sorted({name for name, _ in _ENTRY_POINTS})
        raise SchemaUnavailableError(
            f"No bundled schema for flavor {flavor!r} version {version!r}. "
            f"Known flavors: {', '.join(known)}"
        )

    path = schema_bundle_root() / relative
    if not path.is_file():
        raise SchemaUnavailableError(f"Bundled schema is missing from this install: {path}")
    return path


#: The types the DDI-CDI 1.1 beta schema names on an element but never defines.
_CDI11_UNDEFINED_TYPES = frozenset({"", "conformsToXsdType"})


def _repair_cdi11_types(tree: _etree._ElementTree) -> int:
    """Drop the types the DDI-CDI 1.1 beta schema names on an element but never defines.

    The beta gives ``Activity/start`` and ``Activity/end`` an empty type, and
    ``PhysicalDataSet/standard`` the type ``conformsToXsdType``, which it never
    declares, so no XSD processor compiles it. An element with no type takes
    any content (``xs:anyType``). Only the tree in memory changes; the file
    stays the one ``schemas/manifest.json`` pins.

    Args:
        tree: Parsed schema document, modified in place.

    Returns:
        How many types were dropped.
    """
    dropped = 0
    for element in tree.iter(f"{XS}element"):
        if element.get("type") in _CDI11_UNDEFINED_TYPES:
            del element.attrib["type"]
            dropped += 1
    return dropped


#: The bounds of the DDI-L 4.0 schema's ``decimal`` type: +-(2**96 - 1), 29 digits.
_LIFECYCLE4_DECIMAL_BOUNDS = frozenset(
    {"-79228162514264337593543950335", "79228162514264337593543950335"}
)


def _repair_lifecycle4_decimals(tree: _etree._ElementTree) -> int:
    """Drop the 29-digit bounds of the DDI-L 4.0 schema's ``decimal`` type.

    The type allows a .NET decimal: ``totalDigits`` 29, ``fractionDigits``
    28, and ``minInclusive`` and ``maxInclusive`` of +-(2**96 - 1). libxml2
    on Linux reads those bounds, but the one in lxml's Windows wheels does
    not, so no DDI-L 4.0 file could be validated there. The two bounds go on
    every system, so every system validates alike; ``totalDigits`` still
    holds, and only a value between 2**96 and 10**29 - 1 now passes. As for
    DDI-CDI 1.1, only the tree in memory changes; the file stays the one
    ``schemas/manifest.json`` pins.

    Args:
        tree: Parsed schema document, modified in place.

    Returns:
        How many bounds were dropped.
    """
    dropped = 0
    for facet in [*tree.iter(f"{XS}minInclusive"), *tree.iter(f"{XS}maxInclusive")]:
        if facet.get("value") in _LIFECYCLE4_DECIMAL_BOUNDS:
            parent = facet.getparent()
            assert parent is not None
            parent.remove(facet)
            dropped += 1
    return dropped


@lru_cache(maxsize=8)
def _compiled_schema(path: Path, flavor: str) -> _etree.XMLSchema:
    """Compile a schema, cached: compiling costs up to a second.

    The schemas are the bundled ones, but they are parsed with the same
    hardened parser as user input all the same, so nothing reaches the
    network.
    """
    from lxml import etree

    from ddigraph.utils.parsing import secure_parser

    tree = etree.parse(str(path), secure_parser())

    if flavor == "cdi11":
        dropped = _repair_cdi11_types(tree)
        logger.debug(
            "Dropped the undefined element types of the upstream schema",
            extra={"schema": str(path), "count": dropped},
        )
    elif flavor == "lifecycle4":
        dropped = _repair_lifecycle4_decimals(tree)
        logger.debug(
            "Dropped the 29-digit decimal bounds of the upstream schema",
            extra={"schema": str(path), "count": dropped},
        )

    return etree.XMLSchema(tree)


def validate(
    source: str | Path,
    *,
    flavor: str | None = None,
    max_issues: int = 0,
    huge_tree: bool = False,
    engine: str = "lxml",
) -> ValidationResult:
    """Validate a DDI file against the appropriate bundled XSD.

    The document is parsed as every loader parses it: no DTD, no network
    access, and entity references in element text left unexpanded. Such a
    reference to an entity the document declares (anything beyond ``&amp;``
    and the other four built-ins, or a character reference) is reported
    invalid, one issue per reference, without a schema check: the schema
    validator cannot read a reference left unexpanded. libxml2 always
    expands an entity the document declares when an attribute value uses
    it, within its amplification limit, so that value is checked as
    expanded.

    ``engine="rust"`` asks the Rust engine's validating automaton
    (the ``ddigraph-core`` distribution) instead. It is experimental: lxml's
    ``XMLSchema`` is the default and the reference. The automaton reads the
    file in one pass and stops at its first error, so ``issues`` holds that
    one only. It holds DDI-Codebook 2.6, DDI-Lifecycle 3.1 to 3.3 and DDI-CDI 1.0.
    When it cannot decide (another version or flavor, XHTML content,
    ``xsi:type``, a file it cannot read...), lxml validates the file, and
    ``unsupported`` says why.

    Args:
        source: Path to a DDI XML file.
        flavor: Force a flavor instead of detecting it from the document.
        max_issues: Keep at most this many issues. ``0`` keeps all of them;
            a badly mismatched file can produce thousands.
        huge_tree: Lift libxml2's size limits, for files you trust
            (``Settings.xml_huge_tree``).
        engine: ``lxml`` (the default) or ``rust`` (experimental).

    Returns:
        ValidationResult: Outcome, including every violation found.

    Raises:
        SchemaUnavailableError: If no bundled schema covers the flavor.
        ValueError: If the flavor cannot be detected (see
            :func:`ddigraph.ir.detect.detect_ddi_format`), or ``engine`` is
            neither ``lxml`` nor ``rust``.
        ImportError: If ``engine="rust"`` and ``ddigraph-core`` is not installed.
        ddigraph.utils.parsing.XMLLimitError: If the document is past a
            size limit that ``huge_tree`` lifts.
    """
    from lxml import etree

    from ddigraph.ir.detect import detect_ddi_format
    from ddigraph.utils.parsing import secure_parse

    if engine not in {"lxml", "rust"}:
        raise ValueError(f"Unknown engine {engine!r}: use lxml or rust")
    path = Path(source)
    resolved_flavor = flavor or detect_ddi_format(str(path), huge_tree=huge_tree)

    unsupported = None
    if engine == "rust":
        decided, unsupported = _validate_rust(path, resolved_flavor, huge_tree=huge_tree)
        if decided is not None:
            return decided

    document = secure_parse(path, huge_tree=huge_tree)
    root = document.getroot()

    version = _lifecycle_version(root) if resolved_flavor == "lifecycle" else None
    xsd = schema_path(resolved_flavor, version)
    schema = _compiled_schema(xsd, resolved_flavor)

    issues = [
        ValidationIssue(
            line=entity.sourceline or 0,
            column=0,
            message=(
                f"Entity reference {entity.text} is not expanded: ddigraph does not expand "
                "entities in element text, so the document is not checked against the schema"
            ),
        )
        for entity in root.iter(etree.Entity)
    ]
    if issues:
        valid = False
    else:
        valid = bool(schema.validate(document))
        issues = [
            ValidationIssue(line=entry.line or 0, column=entry.column or 0, message=entry.message)
            for entry in schema.error_log
        ]
    total = len(issues)
    if max_issues:
        issues = issues[:max_issues]

    logger.info(
        "Validated against XSD",
        extra={
            "path": str(path),
            "flavor": resolved_flavor,
            "version": version,
            "valid": valid,
            "issues": total,
            "engine": "lxml",
        },
    )

    return ValidationResult(
        valid=valid,
        flavor=resolved_flavor,
        schema=xsd,
        version=version,
        issues=issues,
        unsupported=unsupported,
    )


def _root_versions(path: Path, *, huge_tree: bool) -> tuple[str, str | None]:
    """Return the DDI-L version a file's root declares, and the one its namespace ends with.

    The first is read as :func:`_lifecycle_version` reads it; the second is
    None when the root's namespace is no DDI-L one. Only the root's start
    tag is read.
    """
    from ddigraph.utils.parsing import close_iterparse_context, secure_iterparse

    declared = None
    with open(path, "rb") as stream:
        context = secure_iterparse(stream, events=("start-ns", "start"), huge_tree=huge_tree)
        try:
            for event, item in context:
                if event == "start":
                    own = _LIFECYCLE_VERSION.search(_namespace(item.tag))
                    return declared or DEFAULT_LIFECYCLE_VERSION, own.group(1) if own else None
                found = _LIFECYCLE_VERSION.search(item[1] or "")
                if found and declared is None:
                    declared = found.group(1)
        finally:
            close_iterparse_context(context)
    return declared or DEFAULT_LIFECYCLE_VERSION, None  # pragma: no cover - lxml raises first


def _namespace(tag: str) -> str:
    """Return the namespace of a tag in Clark notation, empty for none."""
    return tag[1:].partition("}")[0] if tag.startswith("{") else ""


def _validate_rust(
    path: Path, flavor: str, *, huge_tree: bool
) -> tuple[ValidationResult | None, str | None]:
    """Validate with the Rust engine's automaton: the result, or None and why it cannot decide.

    It cannot decide for a DDI-L version but 3.1 to 3.3, a file it cannot
    read (lxml then reads it, or raises its own error), or what it reports
    unsupported.
    """
    from ddigraph.ir import _rust
    from ddigraph.utils.parsing import XMLLimitError

    version = None
    if flavor == "lifecycle":
        version, own = _root_versions(path, huge_tree=huge_tree)
        if version not in {"3_1", "3_2", "3_3"}:
            return None, f"the Rust engine holds DDI-L 3.1 to 3.3, not {version}"
        if own not in {None, version}:
            # The engine reads the version of the root's namespace.
            return None, f"the root's namespace is DDI-L {own}, but the file declares {version}"
    try:
        status, line, message = _rust.validate(path, flavor=flavor, huge_tree=huge_tree)
    except XMLLimitError:
        raise
    except ValueError as exc:
        return None, f"the Rust engine cannot read the file: {exc}"
    if status == "unsupported":
        return None, message
    valid = status == "valid"
    issues = [] if valid else [ValidationIssue(line=line, column=0, message=message)]
    logger.info(
        "Validated against XSD",
        extra={
            "path": str(path),
            "flavor": flavor,
            "version": version,
            "valid": valid,
            "issues": len(issues),
            "engine": "rust",
        },
    )
    result = ValidationResult(
        valid=valid,
        flavor=flavor,
        schema=schema_path(flavor, version),
        version=version,
        issues=issues,
        engine="rust",
    )
    return result, None


# ---------------------------------------------------------------------------
# SHACL: is the *graph* the shape ddigraph claims to produce?
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class ShapeViolation:
    """One SHACL result.

    Attributes:
        focus_node: The subject that failed, as an IRI or blank-node id.
        path: The property the constraint is about, if it has one.
        constraint: The SHACL constraint component, e.g. ``MinCountConstraintComponent``.
        message: The validator's description of the failure.
        severity: ``Violation``, ``Warning`` or ``Info``.
        value: The offending value, where the constraint names one.
    """

    focus_node: str
    path: str | None
    constraint: str
    message: str
    severity: str = "Violation"
    value: str | None = None

    def __str__(self) -> str:
        where = f"{self.focus_node} {self.path}" if self.path else self.focus_node
        return f"{where}: {self.message}"


@dataclass(slots=True)
class ShapesResult:
    """Outcome of checking one graph against the SHACL shapes.

    Attributes:
        valid: True when the graph conforms.
        flavor: The flavor the shapes were scoped to, or ``None`` for all three.
        triples: Size of the data graph that was checked.
        total: How many results the validator reported, before truncation.
        issues: The results kept, sorted so a report is stable between runs.
    """

    valid: bool
    flavor: str | None
    triples: int
    total: int = 0
    issues: list[ShapeViolation] = field(default_factory=list)

    def __bool__(self) -> bool:
        return self.valid


def is_rdf_path(path: str | Path) -> bool:
    """Return True when a path names an RDF serialisation rather than DDI XML.

    Decided by extension, not by sniffing: Turtle and JSON-LD do not parse as
    XML, so sniffing would treat the serialisations of one graph differently.
    ``.xml`` is claimed by RDF/XML too, but DDI XML is the overwhelmingly
    common case, so it stays with the XML parsers.
    """
    from ddigraph.rdf.reader import EXTENSION_FORMATS

    suffix = Path(path).suffix.lower()
    return suffix in EXTENSION_FORMATS and suffix != ".xml"


def validate_shapes(
    source: str | Path,
    *,
    flavor: str | None = None,
    max_issues: int = 0,
    huge_tree: bool = False,
) -> ShapesResult:
    """Check a graph against the SHACL shapes of what the RDF lens writes.

    The shapes come from the mapping spec (:func:`ddigraph.rdf.shacl.shapes_graph`).
    An RDF file (``.ttl``, ``.nt``, ``.jsonld``, ``.rdf``...) is checked as
    it is. A DDI XML file is first written to an RDF lens, as ``ddigraph
    export`` does (:func:`ddigraph.rdf.writer.build_graph`), so this answers
    "does what ddigraph makes of this file have the promised shape?" -- the
    question XSD validation cannot ask.

    Args:
        source: An RDF file, or a DDI XML file to write to RDF first.
        flavor: Scope the shapes to one flavor. For DDI XML it defaults to
            the detected flavor; for RDF, to the shapes of all three.
        max_issues: Keep at most this many results. ``0`` keeps all of them.
        huge_tree: Lift libxml2's size limits when reading DDI XML, for files
            you trust (``Settings.xml_huge_tree``). RDF files are read by
            rdflib, which has no such setting.

    Returns:
        ShapesResult: Outcome, including every result kept.

    Raises:
        ImportError: If the ``[shacl]`` extra (``rdflib`` and ``pyshacl``)
            is not installed.
        GraphParseError: If an RDF file is not valid in its serialisation.
        ValueError: If the DDI flavor cannot be detected, or the DDI-L root
            is not ``FragmentInstance``.
        ddigraph.utils.parsing.XMLLimitError: If a DDI XML file is past a
            size limit that ``huge_tree`` lifts.
    """
    try:
        import pyshacl  # it imports rdflib
    except ImportError as exc:
        raise ImportError(
            "SHACL validation needs rdflib and pyshacl, which are optional. "
            'Install them with: pip install "ddigraph[shacl]"'
        ) from exc

    from ddigraph.rdf.shacl import shapes_graph

    path = Path(source)
    if is_rdf_path(path):
        from ddigraph.rdf.reader import EXTENSION_FORMATS, _parse

        rdf_format = EXTENSION_FORMATS[path.suffix.lower()]
        try:
            data = _parse(path, rdf_format)
        # rdflib's parsers raise unrelated exception types (BadSyntax,
        # SAXParseException, JSONDecodeError...), so catch broadly and
        # report them as one thing: this file is not valid RDF.
        except Exception as exc:
            raise GraphParseError(f"Not valid {rdf_format}: {exc}") from exc
    else:
        from ddigraph.graph.view import iter_graph
        from ddigraph.ir.detect import detect_ddi_format
        from ddigraph.rdf.writer import build_graph

        flavor = flavor or detect_ddi_format(str(path), huge_tree=huge_tree)
        data = build_graph(iter_graph(path, flavor=flavor, huge_tree=huge_tree))

    conforms, report, _text = pyshacl.validate(data, shacl_graph=shapes_graph(flavor=flavor))
    issues = sorted(
        _shape_violations(report),
        key=lambda issue: (issue.focus_node, issue.path or "", issue.constraint),
    )
    total = len(issues)
    if max_issues:
        issues = issues[:max_issues]

    logger.info(
        "Validated against SHACL shapes",
        extra={
            "path": str(path),
            "flavor": flavor,
            "valid": bool(conforms),
            "issues": total,
        },
    )

    return ShapesResult(
        valid=bool(conforms),
        flavor=flavor,
        triples=len(data),
        total=total,
        issues=issues,
    )


def _shape_violations(report: object) -> list[ShapeViolation]:
    """Read ``sh:ValidationResult`` nodes out of a pyshacl report graph.

    The report graph, not pyshacl's text rendering, is the stable interface:
    the text format changes between pyshacl releases.
    """
    from rdflib import RDF, Graph, Namespace, URIRef
    from rdflib.term import Node

    assert isinstance(report, Graph)
    sh = Namespace(SH_NAMESPACE)

    def one(subject: Node, predicate: URIRef) -> str | None:
        value = report.value(subject, predicate)
        return None if value is None else str(value)

    violations: list[ShapeViolation] = []
    for result in report.subjects(RDF.type, sh.ValidationResult):
        constraint = one(result, sh.sourceConstraintComponent) or ""
        severity = one(result, sh.resultSeverity) or f"{SH_NAMESPACE}Violation"
        violations.append(
            ShapeViolation(
                focus_node=one(result, sh.focusNode) or "",
                path=one(result, sh.resultPath),
                constraint=constraint.removeprefix(SH_NAMESPACE),
                message=one(result, sh.resultMessage) or "",
                severity=severity.removeprefix(SH_NAMESPACE),
                value=one(result, sh.value),
            )
        )
    return violations


#: The SHACL namespace, for reading reports.
SH_NAMESPACE = "http://www.w3.org/ns/shacl#"


__all__ = [
    "DEFAULT_LIFECYCLE_VERSION",
    "GraphParseError",
    "SchemaUnavailableError",
    "ShapeViolation",
    "ShapesResult",
    "ValidationIssue",
    "ValidationResult",
    "is_rdf_path",
    "schema_path",
    "validate",
    "validate_shapes",
]
