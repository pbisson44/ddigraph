"""Generate ``src/ddigraph/schema/_generated/`` from the metamodel and the mapping spec.

This script is the source of truth for ``src/ddigraph/schema/_generated/``.
It reads the metamodel, ``src/ddigraph/mm/model/<flavor>.yaml``, which
``scripts/build_metamodel.py`` builds from the bundled XSDs, and writes
deterministic Python modules that the runtime imports:

* **DDI-CDI 1.0** -- ``_generated/cdi.py``: the classes with an element, the
  ``<Source>_<verb>_<Target>`` associations they hold, and each class's
  superclass.
* **DDI-L 3.x lifecycle** -- ``_generated/lifecycle.py``: the concrete
  identifiables, by kind, and every ``*Reference`` element.
* **DDI-L 4.0 (experimental)** -- ``_generated/lifecycle4.py``: the items
  an ``ItemContainer`` may hold, by kind, and every reference element, with
  the table names of ``lifecycle.py``.
* **DDI-Codebook 2.6** -- ``_generated/codebook.py``: every element whose
  complex type carries the ``GLOBALS`` attribute group, with its type and a
  layout-exclusion flag.
* **The graph model** -- ``_generated/model.py`` (the labels, owned
  properties and relationships of the mapping spec
  ``src/ddigraph/mm/overlay/*.toml``, with the Neo4j DDL, the Cypher the
  Neo4j lens runs, and ``MODEL_HASH``, the hash of the metamodel files) via
  :func:`ddigraph.mm.load_spec`.
* **The package** -- ``_generated/__init__.py``, which says what the
  package holds.

Usage::

    python scripts/generate_schema_definitions.py            # write artefacts
    python scripts/generate_schema_definitions.py --check    # exit non-zero
                                                             # if regeneration
                                                             # would change
                                                             # the committed
                                                             # files

Exit codes:
  0 - generation succeeded (or, with ``--check``, the artefacts are current)
  1 - generation failed, or ``--check`` detected drift
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, filename: str) -> Any:
    """Load a module of ``ddigraph/mm`` by path, without importing ``ddigraph``.

    The package imports the very ``_generated`` modules this script writes,
    so importing it would stop the script from repairing a missing or
    broken one. ``spec.py`` and ``model.py`` need only the standard library
    and msgspec (and PyYAML, for ``msgspec.yaml``).
    """
    found = importlib.util.spec_from_file_location(
        name, REPO_ROOT / "src" / "ddigraph" / "mm" / filename
    )
    assert found is not None and found.loader is not None
    module = importlib.util.module_from_spec(found)
    sys.modules[name] = module  # msgspec resolves the Structs' annotations here
    found.loader.exec_module(module)
    return module


if TYPE_CHECKING:
    from ddigraph.mm.model import (
        EXPERIMENTAL_MODEL_FLAVORS,
        MODEL_DIR,
        MODEL_FLAVORS,
        Attribute,
        Model,
        load_model,
        model_hash,
    )
    from ddigraph.mm.spec import (
        NODE_LABEL,
        STUB_LABEL,
        TRANSLATION_LANGS_SUFFIX,
        TRANSLATIONS_SUFFIX,
        Label,
        Property,
        Relationship,
        Spec,
        SpecError,
        load_spec,
    )
else:
    _spec = _load_module("_ddigraph_mm_spec", "spec.py")
    NODE_LABEL, STUB_LABEL = _spec.NODE_LABEL, _spec.STUB_LABEL
    TRANSLATIONS_SUFFIX = _spec.TRANSLATIONS_SUFFIX
    TRANSLATION_LANGS_SUFFIX = _spec.TRANSLATION_LANGS_SUFFIX
    Label, Property, Spec = _spec.Label, _spec.Property, _spec.Spec
    Relationship = _spec.Relationship
    SpecError, load_spec = _spec.SpecError, _spec.load_spec
    _model = _load_module("_ddigraph_mm_model", "model.py")
    MODEL_DIR, MODEL_FLAVORS = _model.MODEL_DIR, _model.MODEL_FLAVORS
    EXPERIMENTAL_MODEL_FLAVORS = _model.EXPERIMENTAL_MODEL_FLAVORS
    Attribute, Model = _model.Attribute, _model.Model
    load_model, model_hash = _model.load_model, _model.model_hash

GENERATED_DIR = REPO_ROOT / "src" / "ddigraph" / "schema" / "_generated"
MODEL_FILE = GENERATED_DIR / "model.py"

_ASSOCIATION_RE = re.compile(r"^([A-Z]\w*)_(\w+)_([A-Z]\w*)$")
_NON_TARGET_PREFIXES = ("DDI",)


def _verify_assets() -> list[str]:
    """Return human-readable issues with the inputs.

    Empty list means every model file and the generated package are present.
    """
    issues: list[str] = []
    for flavor in (*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS):
        path = MODEL_DIR / f"{flavor}.yaml"
        if not path.exists():
            issues.append(f"missing {flavor} model {path.name}: run scripts/build_metamodel.py")
    if not GENERATED_DIR.exists():
        rel = GENERATED_DIR.relative_to(REPO_ROOT)
        issues.append(f"missing generated package directory: {rel}")
    return issues


def _global_elements(model: Model) -> dict[str, Attribute]:
    """Return a model's global elements: the attributes of its tree_root class."""
    (document,) = (cls for cls in model.classes.values() if cls.tree_root)
    return document.attributes


def _ancestors(model: Model, name: str) -> list[str]:
    """Return a class and its ancestors, nearest first."""
    chain = [name]
    while (parent := model.classes[chain[-1]].is_a) is not None:
        chain.append(parent)
    return chain


def _cdi_tables(
    model: Model,
) -> tuple[list[str], list[tuple[str, str, str, str]], dict[str, str]]:
    """Read the DDI-CDI tables from the CDI model.

    Args:
        model: The ``cdi`` model.

    Returns:
        A triple ``(entities, associations, superclasses)`` where:
        * ``entities`` is a sorted list of the global elements whose name
          does not match the ``<Source>_<verb>_<Target>`` association
          pattern and is not one of the ``DDI*`` framing wrappers.
        * ``associations`` is a sorted list of
          ``(tag, source, verb, target)`` tuples for every association an
          entity's class holds, itself or through a superclass.
        * ``superclasses`` maps a class to the class it extends
          (``InstanceVariable`` -> ``RepresentedVariable``). An
          association declared on a class also holds on its subclasses,
          and may point at any subclass of its target.
    """
    elements = _global_elements(model)
    entities = sorted(
        name
        for name in elements
        if not name.startswith(_NON_TARGET_PREFIXES) and _ASSOCIATION_RE.match(name) is None
    )
    associations: dict[str, tuple[str, str, str, str]] = {}
    for entity in entities:
        if elements[entity].range not in model.classes:
            continue
        for name in _ancestors(model, elements[entity].range):
            for tag in model.classes[name].attributes:
                match = _ASSOCIATION_RE.match(tag)
                if match is not None:
                    source, verb, target = match.groups()
                    associations[tag] = (tag, source, verb, target)
    superclasses = {name: cls.is_a for name, cls in model.classes.items() if cls.is_a is not None}
    return entities, sorted(associations.values()), dict(sorted(superclasses.items()))


#: Each CDI model the generator writes tables for: its title and bundled XSD.
_CDI_SOURCES = {
    "cdi": ("DDI-CDI 1.0", "schemas/ddi-cdi/xml-schema/ddi-cdi.xsd"),
    "cdi11": ("DDI-CDI 1.1 (experimental)", "schemas/ddi-cdi-1.1/xml-schema/ddi-cdi.xsd"),
}


def _render_cdi_module(
    entities: list[str],
    associations: list[tuple[str, str, str, str]],
    superclasses: dict[str, str],
    flavor: str = "cdi",
) -> str:
    """Render the ``_generated/<flavor>.py`` module source from generator output."""
    title, source = _CDI_SOURCES[flavor]
    header = (
        f'"""Generated {title} schema metadata.\n'
        "\n"
        f"Auto-generated from ``{source}`` by\n"
        "``scripts/generate_schema_definitions.py``. Do not edit by hand.\n"
        "\n"
        "Re-run::\n"
        "\n"
        "    python scripts/generate_schema_definitions.py\n"
        "\n"
        "to regenerate after changing the bundled XSDs.\n"
        '"""\n'
        "\n"
        "from typing import NamedTuple\n"
        "\n"
        "\n"
        "class CDIAssociation(NamedTuple):\n"
        '    """One ``<source>_<verb>_<target>`` XSD association element."""\n'
        "\n"
        "    tag: str\n"
        "    source: str\n"
        "    verb: str\n"
        "    target: str\n"
        "\n"
        "\n"
    )

    entities_block = "CDI_GENERATED_ENTITIES: tuple[str, ...] = (\n"
    for name in entities:
        entities_block += f'    "{name}",\n'
    entities_block += ")\n\n\n"

    assoc_block = "CDI_GENERATED_ASSOCIATIONS: tuple[CDIAssociation, ...] = (\n"
    for tag, source, verb, target in associations:
        assoc_block += (
            f'    CDIAssociation(tag="{tag}", source="{source}", '
            f'verb="{verb}", target="{target}"),\n'
        )
    assoc_block += ")\n\n\n"

    super_block = (
        "# Each class mapped to the class its XSD type extends. An association\n"
        "# declared on a class holds on its subclasses too, and may point at any\n"
        "# subclass of its target.\n"
        "CDI_GENERATED_SUPERCLASSES: dict[str, str] = {\n"
    )
    for name, base in superclasses.items():
        super_block += f'    "{name}": "{base}",\n'
    super_block += "}\n\n\n"

    footer = (
        "__all__ = [\n"
        '    "CDI_GENERATED_ASSOCIATIONS",\n'
        '    "CDI_GENERATED_ENTITIES",\n'
        '    "CDI_GENERATED_SUPERCLASSES",\n'
        '    "CDIAssociation",\n'
        "]\n"
    )

    return header + entities_block + assoc_block + super_block + footer


def _ruff_format(source: str) -> str:
    """Pipe ``source`` through ``ruff format`` and return the formatted text.

    Falling through ``ruff format`` makes the generator output stable under
    ``ruff format --check`` so CI does not see spurious drift.
    """
    result = subprocess.run(
        ["ruff", "format", "--stdin-filename", "cdi.py", "-"],
        input=source,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ruff format failed: {result.stderr}")
    return result.stdout


def _generate_cdi(write: bool, flavor: str = "cdi") -> tuple[bool, str]:
    """Generate ``_generated/<flavor>.py`` for a CDI model.

    Args:
        write: When False, only check that the committed file matches what
            the generator would produce and return drift information.
        flavor: ``cdi``, or the experimental ``cdi11``, whose tables have
            the same names.

    Returns:
        ``(changed, message)`` -- ``changed`` is True if the on-disk file
        differs from generator output. ``message`` is a human-readable
        status line.
    """
    entities, associations, superclasses = _cdi_tables(load_model(flavor))
    rendered = _ruff_format(_render_cdi_module(entities, associations, superclasses, flavor))

    target = GENERATED_DIR / f"{flavor}.py"
    existing = target.read_text() if target.exists() else ""
    changed = existing != rendered

    if write and changed:
        target.write_text(rendered)
        return changed, (
            f"wrote {target.relative_to(REPO_ROOT)}: "
            f"{len(entities)} entities, {len(associations)} associations"
        )
    if changed:
        return changed, f"DRIFT: {target.relative_to(REPO_ROOT)} would be regenerated"
    return changed, (
        f"{target.relative_to(REPO_ROOT)} already up to date "
        f"({len(entities)} entities, {len(associations)} associations)"
    )


_KINDS = {
    "maintainable": "Maintainable",
    "versionable": "Versionable",
    "identifiable": "Identifiable",
}


def _lifecycle_tables(model: Model) -> tuple[list[tuple[str, str]], list[str]]:
    """Read the DDI-L tables from the lifecycle model.

    Args:
        model: The ``lifecycle`` model.

    Returns:
        A pair ``(entities, references)`` where ``entities`` is a sorted
        list of ``(name, kind)`` tuples, one per concrete global element
        whose class the model gives a kind, with ``kind`` in
        ``{"Maintainable", "Versionable", "Identifiable"}``, and
        ``references`` is a sorted list of every global element whose
        name ends in ``"Reference"``.
    """
    elements = _global_elements(model)
    entities: list[tuple[str, str]] = []
    for name, element in elements.items():
        cls = model.classes.get(element.range)
        kind = None if cls is None else cls.annotations.get("kind")
        if kind is not None and element.annotations.get("abstract") != "true":
            entities.append((name, _KINDS[kind]))
    references = [name for name in elements if name.endswith("Reference")]
    return sorted(entities), sorted(references)


def _lifecycle4_tables(model: Model) -> tuple[list[tuple[str, str]], list[str]]:
    """Read the DDI-L 4.0 tables from the lifecycle4 model.

    In DDI-L 4.0 the only global element is ``ItemContainer``: the items
    are the slots of its class, and a reference is a slot the model marks
    ``reference`` (its range is ``ReferenceType``, or the class it refers to).

    Args:
        model: The ``lifecycle4`` model.

    Returns:
        A pair ``(entities, references)``, as :func:`_lifecycle_tables`
        returns it: a sorted list of ``(name, kind)`` tuples, one per item
        an ``ItemContainer`` may hold, and a sorted list of the name of
        every slot of any class that is a reference.
    """
    container = model.classes[_global_elements(model)["ItemContainer"].range]
    entities = [
        (name, _KINDS[model.classes[slot.range].annotations["kind"]])
        for name, slot in container.attributes.items()
        if slot.annotations.get("reference") != "true"
    ]
    references = {
        name
        for cls in model.classes.values()
        for name, slot in cls.attributes.items()
        if slot.annotations.get("reference") == "true"
    }
    return sorted(entities), sorted(references)


#: Each DDI-L model the generator writes tables for: its title, its XSDs, and
#: what an entity and a reference of its tables are.
_LIFECYCLE_SOURCES = {
    "lifecycle": (
        "DDI-L 3.x lifecycle",
        "schemas/ddi/v3_3/*.xsd",
        "A concrete DDI-L identifiable element declared in the XSDs.",
        "A ``*Reference`` element name observed in any DDI-L XSD.",
    ),
    "lifecycle4": (
        "DDI-L 4.0 (experimental)",
        "schemas/ddi-l4/lifecycle40.xsd",
        "An item a DDI-L 4.0 ``ItemContainer`` may hold.",
        "A DDI-L 4.0 element that is a reference to an item.",
    ),
}


def _render_lifecycle_module(
    entities: list[tuple[str, str]], references: list[str], flavor: str = "lifecycle"
) -> str:
    """Render the ``_generated/<flavor>.py`` module source for a DDI-L model."""
    title, source, entity, reference = _LIFECYCLE_SOURCES[flavor]
    header = (
        f'"""Generated {title} schema metadata.\n'
        "\n"
        f"Auto-generated from ``{source}`` by\n"
        "``scripts/generate_schema_definitions.py``. Do not edit by hand.\n"
        "\n"
        "Re-run::\n"
        "\n"
        "    python scripts/generate_schema_definitions.py\n"
        "\n"
        "to regenerate after changing the bundled XSDs.\n"
        '"""\n'
        "\n"
        "from typing import Literal, NamedTuple\n"
        "\n"
        'IdentifiableKind = Literal["Maintainable", "Versionable", "Identifiable"]\n'
        "\n"
        "\n"
        "class FragmentEntity(NamedTuple):\n"
        f'    """{entity}"""\n'
        "\n"
        "    name: str\n"
        "    kind: IdentifiableKind\n"
        "\n"
        "\n"
        "class FragmentReference(NamedTuple):\n"
        f'    """{reference}"""\n'
        "\n"
        "    tag: str\n"
        "\n"
        "\n"
    )

    entities_block = "FRAGMENT_GENERATED_ENTITIES: tuple[FragmentEntity, ...] = (\n"
    for name, kind in entities:
        entities_block += f'    FragmentEntity(name="{name}", kind="{kind}"),\n'
    entities_block += ")\n\n\n"

    refs_block = "FRAGMENT_GENERATED_REFERENCES: tuple[FragmentReference, ...] = (\n"
    for tag in references:
        refs_block += f'    FragmentReference(tag="{tag}"),\n'
    refs_block += ")\n\n\n"

    footer = (
        "__all__ = ["
        '"FRAGMENT_GENERATED_ENTITIES", '
        '"FRAGMENT_GENERATED_REFERENCES", '
        '"FragmentEntity", '
        '"FragmentReference", '
        '"IdentifiableKind"'
        "]\n"
    )

    return header + entities_block + refs_block + footer


def _generate_cdi11(write: bool) -> tuple[bool, str]:
    """Generate ``_generated/cdi11.py``, the experimental DDI-CDI 1.1 tables."""
    return _generate_cdi(write, "cdi11")


def _generate_lifecycle4(write: bool) -> tuple[bool, str]:
    """Generate ``_generated/lifecycle4.py``, the experimental DDI-L 4.0 tables."""
    return _generate_lifecycle(write, "lifecycle4")


def _generate_lifecycle(write: bool, flavor: str = "lifecycle") -> tuple[bool, str]:
    """Generate ``_generated/<flavor>.py`` for a DDI-L model.

    Args:
        write: When False, only check that the committed file matches what
            the generator would produce and return drift information.
        flavor: ``lifecycle``, or the experimental ``lifecycle4``, whose
            tables have the same names.

    Returns:
        ``(changed, message)`` -- ``changed`` is True if the on-disk file
        differs from generator output. ``message`` is a human-readable
        status line.
    """
    tables = _lifecycle4_tables if flavor == "lifecycle4" else _lifecycle_tables
    entities, references = tables(load_model(flavor))
    rendered = _ruff_format(_render_lifecycle_module(entities, references, flavor))

    target = GENERATED_DIR / f"{flavor}.py"
    existing = target.read_text() if target.exists() else ""
    changed = existing != rendered

    if write and changed:
        target.write_text(rendered)
        return changed, (
            f"wrote {target.relative_to(REPO_ROOT)}: "
            f"{len(entities)} identifiables, {len(references)} reference types"
        )
    if changed:
        return changed, f"DRIFT: {target.relative_to(REPO_ROOT)} would be regenerated"
    return changed, (
        f"{target.relative_to(REPO_ROOT)} already up to date "
        f"({len(entities)} identifiables, {len(references)} reference types)"
    )


# Layout / table markup inherited from CALS and pure-presentation
# elements whose only role is visual structure inside a codebook.
# These carry GLOBALS in the XSD but are not graph-relevant. The set
# mirrors ``scripts/xsd_coverage.py:DDI_C_LAYOUT_EXCLUDES``, which
# tests/test_codebook_generator.py checks.
_DDI_C_LAYOUT_EXCLUDES: frozenset[str] = frozenset(
    {
        "row",
        "table",
        "tbody",
        "tgroup",
        "thead",
        "colspec",
        "mrow",
        # ``entry`` is listed for parity with ``xsd_coverage.py``; its XSD
        # type extends ``stringType`` via ``xs:simpleContent`` and does
        # not inherit GLOBALS, so it never actually appears in the
        # generated set. Kept here so the two enumerations stay
        # identical.
        "entry",
        "item",
        "dataitem",
        "codebook",
    }
)


def _codebook_tables(model: Model) -> list[tuple[str, str, bool]]:
    """Read the DDI-Codebook table from the codebook model.

    Args:
        model: The ``codebook`` model.

    Returns:
        A sorted list of ``(name_lowercase, complex_type, is_layout)``
        tuples covering every global element whose class the model gives
        the kind ``element``: its complex type carries the ``GLOBALS``
        attribute group, itself or through the type it extends.
    """
    elements: list[tuple[str, str, bool]] = []
    for name, element in _global_elements(model).items():
        cls = model.classes.get(element.range)
        if cls is None or cls.annotations.get("kind") != "element":
            continue
        lower = name.lower()
        elements.append((lower, element.range, lower in _DDI_C_LAYOUT_EXCLUDES))
    return sorted(elements)


def _render_codebook_module(elements: list[tuple[str, str, bool]]) -> str:
    """Render the ``_generated/codebook.py`` module source."""
    header = (
        '"""Generated DDI-Codebook 2.6 schema metadata.\n'
        "\n"
        "Auto-generated from ``schemas/ddi-c/codebook.xsd`` by\n"
        "``scripts/generate_schema_definitions.py``. Do not edit by hand.\n"
        "\n"
        "Re-run::\n"
        "\n"
        "    python scripts/generate_schema_definitions.py\n"
        "\n"
        "to regenerate after changing the bundled XSDs.\n"
        '"""\n'
        "\n"
        "from typing import NamedTuple\n"
        "\n"
        "\n"
        "class CodebookElement(NamedTuple):\n"
        '    """A DDI-Codebook element whose type carries the GLOBALS attributeGroup.\n'
        "\n"
        "    ``tag`` is the lowercase element name as it appears in the\n"
        "    XML payload (the codebook loader dispatches by lowercase).\n"
        "    ``complex_type`` is the XSD complexType name. ``is_layout``\n"
        "    is True for CALS table / presentation markup that the runtime\n"
        "    skips for graph ingestion.\n"
        '    """\n'
        "\n"
        "    tag: str\n"
        "    complex_type: str\n"
        "    is_layout: bool\n"
        "\n"
        "\n"
    )

    block = "CODEBOOK_GENERATED_ELEMENTS: tuple[CodebookElement, ...] = (\n"
    for tag, ctype, is_layout in elements:
        block += (
            f'    CodebookElement(tag="{tag}", complex_type="{ctype}", is_layout={is_layout}),\n'
        )
    block += ")\n\n\n"

    footer = '__all__ = ["CODEBOOK_GENERATED_ELEMENTS", "CodebookElement"]\n'

    return header + block + footer


def _generate_codebook(write: bool) -> tuple[bool, str]:
    """Generate ``_generated/codebook.py``.

    Args:
        write: When False, only check that the committed file matches what
            the generator would produce and return drift information.

    Returns:
        ``(changed, message)`` -- ``changed`` is True if the on-disk file
        differs from generator output. ``message`` is a human-readable
        status line.
    """
    elements = _codebook_tables(load_model("codebook"))
    rendered = _ruff_format(_render_codebook_module(elements))

    target = GENERATED_DIR / "codebook.py"
    existing = target.read_text() if target.exists() else ""
    changed = existing != rendered

    in_scope = sum(1 for _, _, is_layout in elements if not is_layout)
    layout = sum(1 for _, _, is_layout in elements if is_layout)
    if write and changed:
        target.write_text(rendered)
        return changed, (
            f"wrote {target.relative_to(REPO_ROOT)}: "
            f"{in_scope} in-scope elements, {layout} layout-excluded"
        )
    if changed:
        return changed, f"DRIFT: {target.relative_to(REPO_ROOT)} would be regenerated"
    return changed, (
        f"{target.relative_to(REPO_ROOT)} already up to date "
        f"({in_scope} in-scope elements, {layout} layout-excluded)"
    )


# Every node is ``:DDINode`` (NODE_LABEL) plus its label and is merged on
# ``key``; a stub is ``:Unresolved`` (STUB_LABEL) too. One unique constraint
# and three range indexes cover every node.
NODE_INDEXES = ("urn", "ddi_id", "dataset_id")
_LANG = "_lang"
# Cypher lines wrap here, so the generated module stays under 100 columns.
_CYPHER_WIDTH = 80


def _columns(properties: tuple[Property, ...]) -> list[str]:
    """Return the row columns of some properties: a text property has two."""
    columns: list[str] = []
    for prop in properties:
        columns.append(prop.name)
        if prop.type == "text":
            columns.append(prop.name + _LANG)
    return columns


def _clause(keyword: str, items: list[str]) -> list[str]:
    """Return a Cypher clause with comma-separated items, wrapped to short lines."""
    lines = [keyword]
    for index, item in enumerate(items):
        piece = item if index == len(items) - 1 else item + ","
        if len(lines[-1]) + 1 + len(piece) > _CYPHER_WIDTH:
            lines.append("  " + piece)
        else:
            lines[-1] += " " + piece
    return lines


def _node_cypher(label: Label) -> str:
    """Return the statement that writes one label's nodes from ``$rows``.

    It sets every owned property from its row, so a column missing from the
    row removes the property, and it fills a stub of the same key in place.
    A text's translations go with it: it removes those the label does not
    own, as ``ddigraph.lens.memory.replaced`` says.
    """
    columns = ["identity", "content_hash", *_columns(label.properties)]
    owned = {prop.name for prop in label.properties}
    gone = [
        prop.name + suffix
        for prop in label.properties
        if prop.type == "text"
        for suffix in (TRANSLATIONS_SUFFIX, TRANSLATION_LANGS_SUFFIX)
        if prop.name + suffix not in owned
    ]
    items = [f"n:{label.name}", *(f"n.{c} = row.{c}" for c in columns)]
    lines = [
        "UNWIND $rows AS row",
        f"MERGE (n:{NODE_LABEL} {{key: row.key}})",
        *_clause("SET", items),
        *_clause("REMOVE", [f"n:{STUB_LABEL}", "n.unresolved_reason", *(f"n.{c}" for c in gone)]),
    ]
    return "\n".join(lines)


def _stub_cypher(label: str) -> str:
    """Return the statement that creates stubs of one label, leaving real nodes alone."""
    items = [f"n:{label}:{STUB_LABEL}", "n.identity = row.identity"]
    items.append("n.unresolved_reason = row.unresolved_reason")
    lines = [
        "UNWIND $rows AS row",
        f"MERGE (n:{NODE_LABEL} {{key: row.key}})",
        *_clause("ON CREATE SET", items),
    ]
    return "\n".join(lines)


def _relationship_cypher(relationship: Relationship) -> str:
    """Return the statement that writes one type's edges, merged with their ordinal."""
    ordinal = " {ordinal: row.ordinal}" if relationship.ordered else ""
    columns = ["resolution", *_columns(relationship.properties)]
    lines = [
        "UNWIND $rows AS row",
        f"MATCH (a:{NODE_LABEL} {{key: row.start}})",
        f"MATCH (b:{NODE_LABEL} {{key: row.end}})",
        f"MERGE (a)-[r:{relationship.type}{ordinal}]->(b)",
        *_clause("SET", [f"r.{c} = row.{c}" for c in columns]),
    ]
    return "\n".join(lines)


def _ddl(spec: Spec) -> list[str]:
    """Return the constraint and indexes: the node ones, then each label's."""
    statements = [
        f"CREATE CONSTRAINT ddigraph_{NODE_LABEL}_key IF NOT EXISTS\n"
        f"FOR (n:{NODE_LABEL}) REQUIRE n.key IS UNIQUE"
    ]
    indexes = [(NODE_LABEL, name) for name in NODE_INDEXES]
    indexes += sorted({(label.name, name) for label in spec.labels for name in label.indexes})
    for label, name in indexes:
        statements.append(
            f"CREATE RANGE INDEX ddigraph_{label}_{name} IF NOT EXISTS\n"
            f"FOR (n:{label}) ON (n.{name})"
        )
    return statements


def _shared_prefix(labels: list[Label]) -> tuple[Property, ...]:
    """Return the properties every label of a flavor starts with (its flavor's own)."""
    if len(labels) < 2:
        return ()
    prefix = labels[0].properties
    for label in labels[1:]:
        size = 0
        while size < min(len(prefix), len(label.properties)):
            if prefix[size] != label.properties[size]:
                break
            size += 1
        prefix = prefix[:size]
    return prefix


def _property_source(prop: Property) -> str:
    """Return the source of one generated ``Property``."""
    return f"Property({prop.name!r}, {prop.type!r}, {prop.required!r})"


def _string_source(text: str) -> str:
    """Return a multi-line string as implicitly concatenated literals, one per line."""
    lines = text.split("\n")
    pieces = [repr(line + "\n") for line in lines[:-1]] + [repr(lines[-1])]
    return "(\n" + "".join(f"        {piece}\n" for piece in pieces) + "    )"


def _render_model_module(spec: Spec, metamodel_hash: str) -> str:
    """Render the ``_generated/model.py`` module source from the mapping spec.

    Args:
        spec: The mapping spec.
        metamodel_hash: :func:`ddigraph.mm.model.model_hash` of the model
            files the other tables were generated from.
    """
    header = (
        '"""Generated graph model: labels, owned properties, relationships, DDL and Cypher.\n'
        "\n"
        "Auto-generated from ``src/ddigraph/mm/overlay/*.toml`` by\n"
        "``scripts/generate_schema_definitions.py``. Do not edit by hand.\n"
        "\n"
        "Re-run::\n"
        "\n"
        "    python scripts/generate_schema_definitions.py\n"
        "\n"
        "to regenerate after changing the spec.\n"
        "\n"
        f"Every node is ``:{NODE_LABEL}`` plus its label, merged on ``key``. A label\n"
        "is named by its flavor and its name, as a label can belong to two flavors;\n"
        "a relationship end is ``flavor.Label``, or a flavor for all its labels.\n"
        "Each statement reads one parameter, ``$rows``, a list of maps:\n"
        "\n"
        "* :data:`NODE_CYPHER`, per flavor and label: ``key``, ``identity``,\n"
        "  ``content_hash`` and every owned property. A ``text`` property ``p`` is\n"
        f"  two columns, ``p`` (its value) and ``p{_LANG}`` (its language). A column\n"
        "  missing from a row removes its property, other properties are never\n"
        "  touched, and a stub with the same key is filled in place.\n"
        "* :data:`STUB_CYPHER`, per label: ``key``, ``identity`` and\n"
        f"  ``unresolved_reason``. It creates an ``:{STUB_LABEL}`` stub, and leaves\n"
        "  a node that already exists as it is.\n"
        "* :data:`RELATIONSHIP_CYPHER`, per type: the ``start`` and ``end`` keys,\n"
        "  ``ordinal`` for an ordered type, ``resolution`` and every owned property.\n"
        "  Both ends must exist.\n"
        '"""\n'
        "\n"
        "from typing import Literal, NamedTuple\n"
        "\n"
        "\n"
        "class Property(NamedTuple):\n"
        '    """A property a lens owns."""\n'
        "\n"
        "    name: str\n"
        '    type: Literal["str", "int", "float", "bool", "text", "list"]\n'
        "    required: bool\n"
        "\n"
        "\n"
        "class Relationship(NamedTuple):\n"
        '    """A relationship type; an end is ``flavor.Label`` or a flavor."""\n'
        "\n"
        "    type: str\n"
        "    start: tuple[str, ...]\n"
        "    end: tuple[str, ...]\n"
        "    ordered: bool\n"
        "    properties: tuple[Property, ...]\n"
        "\n"
        "\n"
        f"NODE_LABEL = {NODE_LABEL!r}\n"
        f"STUB_LABEL = {STUB_LABEL!r}\n"
        "\n"
        "# The SHA-256 of the metamodel files (src/ddigraph/mm/model/*.yaml) the\n"
        "# generated tables come from: ddigraph.mm.model.model_hash(). A store\n"
        "# manifest records it.\n"
        f"MODEL_HASH: str = {metamodel_hash!r}\n"
        "\n"
    )

    by_flavor: dict[str, list[Label]] = {}
    for label in spec.labels:
        by_flavor.setdefault(label.flavor, []).append(label)

    identity = "".join(
        f"    {flavor!r}: {labels[0].identity!r},\n" for flavor, labels in by_flavor.items()
    )
    names = "".join(
        f"    {flavor!r}: {tuple(label.name for label in labels)!r},\n"
        for flavor, labels in by_flavor.items()
    )
    roles = "".join(
        f"    {(label.flavor, label.name)!r}: {label.role!r},\n"
        for label in spec.labels
        if label.role is not None
    )
    tables = (
        "# The identity kinds of each flavor, in the order they are tried.\n"
        f"IDENTITY: dict[str, tuple[str, ...]] = {{\n{identity}}}\n\n"
        "# The labels of each flavor.\n"
        f"LABELS: dict[str, tuple[str, ...]] = {{\n{names}}}\n\n"
        "# The role a derived identity names, by flavor and label.\n"
        f"ROLES: dict[tuple[str, str], str] = {{\n{roles}}}\n\n"
    )

    shared = ""
    entries = ""
    for flavor, labels in by_flavor.items():
        prefix = _shared_prefix(labels)
        constant = f"_{flavor.upper()}_PROPERTIES"
        if prefix:
            shared += (
                f"{constant}: tuple[Property, ...] = (\n"
                + "".join(f"    {_property_source(prop)},\n" for prop in prefix)
                + ")\n\n"
            )
        for label in labels:
            own = [_property_source(prop) for prop in label.properties[len(prefix) :]]
            parts = [f"*{constant}", *own] if prefix else own
            items = "".join(f"{part}, " for part in parts)  # "()" when empty
            value = constant if prefix and not own else f"({items})"
            entries += f"    {(flavor, label.name)!r}: {value},\n"
    properties = (
        "# The properties every flavor's labels share.\n"
        f"{shared}"
        "# The properties a lens owns, by flavor and label.\n"
        f"NODE_PROPERTIES: dict[tuple[str, str], tuple[Property, ...]] = {{\n{entries}}}\n\n"
    )

    relationships = "".join(
        f"    Relationship({rel.type!r}, {rel.start!r}, {rel.end!r}, {rel.ordered!r}, ("
        + "".join(f"{_property_source(prop)}, " for prop in rel.properties)
        + ")),\n"
        for rel in spec.relationships
    )
    ddl = "".join(f"    {_string_source(statement)},\n" for statement in _ddl(spec))
    node_cypher = "".join(
        f"    {(label.flavor, label.name)!r}: {_string_source(_node_cypher(label))},\n"
        for label in spec.labels
    )
    stub_labels = sorted({label.name for label in spec.labels})
    stub_cypher = "".join(
        f"    {name!r}: {_string_source(_stub_cypher(name))},\n" for name in stub_labels
    )
    first_of_type: dict[str, Relationship] = {}
    for rel in spec.relationships:
        first_of_type.setdefault(rel.type, rel)
    relationship_cypher = "".join(
        f"    {rel_type!r}: {_string_source(_relationship_cypher(rel))},\n"
        for rel_type, rel in sorted(first_of_type.items())
    )
    statements = (
        "# Every relationship type, once per pair of ends it joins.\n"
        f"RELATIONSHIPS: tuple[Relationship, ...] = (\n{relationships})\n\n"
        "# The schema statements, in order: the key constraint, the node indexes,\n"
        "# then each label's indexes. Every name starts with ddigraph_.\n"
        f"DDL: tuple[str, ...] = (\n{ddl})\n\n"
        "# The statement that writes nodes, by flavor and label.\n"
        f"NODE_CYPHER: dict[tuple[str, str], str] = {{\n{node_cypher}}}\n\n"
        "# The statement that writes stubs, by label.\n"
        f"STUB_CYPHER: dict[str, str] = {{\n{stub_cypher}}}\n\n"
        "# The statement that writes edges, by relationship type.\n"
        f"RELATIONSHIP_CYPHER: dict[str, str] = {{\n{relationship_cypher}}}\n\n"
    )

    footer = (
        "__all__ = [\n"
        '    "DDL",\n'
        '    "IDENTITY",\n'
        '    "LABELS",\n'
        '    "MODEL_HASH",\n'
        '    "NODE_CYPHER",\n'
        '    "NODE_LABEL",\n'
        '    "NODE_PROPERTIES",\n'
        '    "RELATIONSHIPS",\n'
        '    "RELATIONSHIP_CYPHER",\n'
        '    "ROLES",\n'
        '    "STUB_CYPHER",\n'
        '    "STUB_LABEL",\n'
        '    "Property",\n'
        '    "Relationship",\n'
        "]\n"
    )

    return header + tables + properties + statements + footer


def _generate_model(write: bool) -> tuple[bool, str]:
    """Generate ``_generated/model.py`` from the mapping spec and the model's hash.

    Args:
        write: When False, only check that the committed file matches what
            the generator would produce and return drift information.

    Returns:
        ``(changed, message)`` -- ``changed`` is True if the on-disk file
        differs from generator output. ``message`` is a human-readable
        status line.
    """
    spec = load_spec()
    rendered = _ruff_format(_render_model_module(spec, model_hash()))

    target = MODEL_FILE
    existing = target.read_text() if target.exists() else ""
    changed = existing != rendered

    counts = (
        f"{len(spec.labels)} labels, "
        f"{len({rel.type for rel in spec.relationships})} relationship types"
    )
    if write and changed:
        target.write_text(rendered)
        return changed, f"wrote {target.relative_to(REPO_ROOT)}: {counts}"
    if changed:
        return changed, f"DRIFT: {target.relative_to(REPO_ROOT)} would be regenerated"
    return changed, f"{target.relative_to(REPO_ROOT)} already up to date ({counts})"


_PACKAGE_DOCSTRING = '''"""Tables generated from the metamodel and the mapping spec.

This package holds the output of ``scripts/generate_schema_definitions.py``:
``cdi``, ``lifecycle`` and ``codebook`` from the metamodel, which
``scripts/build_metamodel.py`` builds from the XSDs in ``schemas/``, and
``model`` from the mapping spec (``src/ddigraph/mm/overlay/*.toml``). Do not
edit these modules by hand: change the XSDs, the spec or the scripts, and
run them again.

This package is private: nothing outside ``ddigraph`` should import it.
"""

__all__: list[str] = []
'''


def _generate_package(write: bool) -> tuple[bool, str]:
    """Generate ``_generated/__init__.py``.

    Args:
        write: When False, only check that the committed file matches what
            the generator would produce and return drift information.

    Returns:
        ``(changed, message)``, as the other generators return it.
    """
    target = GENERATED_DIR / "__init__.py"
    # Named from the package's own folder, so a test that moves REPO_ROOT still reads it.
    name = target.relative_to(GENERATED_DIR.parents[3]).as_posix()
    existing = target.read_text() if target.exists() else ""
    changed = existing != _PACKAGE_DOCSTRING
    if write and changed:
        target.write_text(_PACKAGE_DOCSTRING)
        return changed, f"wrote {name}"
    if changed:
        return changed, f"DRIFT: {name} would be regenerated"
    return changed, f"{name} already up to date"


def generate(check_only: bool = False) -> int:
    """Run the generator (or validate that it would be a no-op).

    Args:
        check_only: When True, do not write any files; instead, return a
            non-zero exit code if regeneration would change the committed
            artefacts. Used by CI and pre-commit.

    Returns:
        Process exit code (0 on success, 1 on failure or drift).
    """
    issues = _verify_assets()
    if issues:
        for issue in issues:
            print(f"ERROR: {issue}", file=sys.stderr)
        return 1

    drift = False
    for emit in (
        _generate_cdi,
        _generate_cdi11,
        _generate_lifecycle,
        _generate_lifecycle4,
        _generate_codebook,
        _generate_model,
        _generate_package,
    ):
        try:
            changed, message = emit(write=not check_only)
        except SpecError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(message)
        if check_only and changed:
            drift = True

    return 1 if drift else 0


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify that the committed _generated/ files are up to date.",
    )
    args = parser.parse_args()
    return generate(check_only=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
