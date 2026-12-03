"""The mapping spec: the target graph model, read from the ``overlay`` folder.

The spec says, for every label of every flavor, how a node's identity is
made, which properties a lens owns and which ones are indexed; and, for
every relationship type, which labels it joins and whether it is ordered.
:func:`load_spec` reads and checks it. ``scripts/generate_schema_definitions.py``
turns it into ``ddigraph.schema._generated.model``.

A label can belong to more than one flavor (a Codebook ``Variable`` and a
DDI-L ``Variable`` share the label), so a label is named by its flavor and
its name together. A relationship end is written ``flavor.Label``, such as
``codebook.Variable``, or is a flavor's name, for every label of the flavor.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any, Literal

import msgspec

#: The flavors, in the order the spec lists them. ``system`` holds the
#: Dataset node every load joins.
type Flavor = Literal["system", "codebook", "lifecycle", "cdi", "lifecycle4", "cdi11"]

#: The identity kinds of :mod:`ddigraph.urn`.
type IdentityKind = Literal["urn", "scoped", "derived"]

#: The types a property can have. ``text`` is a string with its language;
#: ``list`` is a list of plain values, in order.
type PropertyType = Literal["str", "int", "float", "bool", "text", "list"]

#: The identity kinds of each flavor, in the order they are tried. A
#: flavor's identity must be exactly this.
IDENTITY_KINDS: dict[str, tuple[IdentityKind, ...]] = {
    "system": ("scoped",),
    "codebook": ("scoped", "derived"),
    "lifecycle": ("urn",),
    "cdi": ("urn", "scoped"),
    # Experimental: DDI-Lifecycle 4.0 and DDI-CDI 1.1, which are not final.
    "lifecycle4": ("urn",),
    "cdi11": ("urn", "scoped"),
}

#: The label every node has, and the label a stub has too.
NODE_LABEL = "DDINode"
STUB_LABEL = "Unresolved"

#: Labels a lens writes itself, so the spec cannot declare them.
RESERVED_LABELS = frozenset({NODE_LABEL, STUB_LABEL})

#: Node properties every lens writes itself, so the spec cannot own them.
RESERVED_NODE_PROPERTIES = frozenset({"key", "identity", "content_hash", "unresolved_reason"})

#: Relationship properties every lens writes itself, and the row columns
#: that hold the keys of an edge's ends.
RESERVED_RELATIONSHIP_PROPERTIES = frozenset({"ordinal", "resolution", "start", "end"})

#: A lens stores a ``text`` property's language beside it, under the
#: property's name with this suffix, so no property may end with it.
LANGUAGE_SUFFIX = "_lang"

#: The suffixes of the two lists that keep the other languages of a text
#: property, in a flavor whose texts keep one text per language
#: (``multilingual``). The spec adds them, so no property may end with them.
#: ``ddigraph.ir.model`` names them too.
TRANSLATIONS_SUFFIX = "_translations"
TRANSLATION_LANGS_SUFFIX = "_translation_langs"

#: The default spec, shipped with the package.
#: The shipped spec: one TOML file per flavor, which :func:`load_spec` merges.
SPEC_DIR = Path(__file__).resolve().parent / "overlay"

# Names are interpolated into Cypher, so each must be a plain identifier.
_LABEL_NAME = re.compile(r"[A-Z][A-Za-z0-9]*")
_TYPE_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
_SNAKE_NAME = re.compile(r"[a-z][a-z0-9_]*")


class SpecError(ValueError):
    """The spec file is not a valid mapping spec."""


class Property(msgspec.Struct, frozen=True):
    """A property a lens owns.

    Attributes:
        name: The property's name.
        type: Its type.
        required: Whether every node or relationship has it.
    """

    name: str
    type: PropertyType
    required: bool = False


class Label(msgspec.Struct, frozen=True):
    """A label of one flavor.

    Attributes:
        name: The label, such as ``Variable``.
        flavor: The flavor whose loads write it.
        identity: The identity kinds tried, in order.
        role: The role a derived identity names, under the node's parent;
            None when the identity is never derived.
        properties: The properties a lens owns, the flavor's first.
        indexes: The properties indexed for this label.
    """

    name: str
    flavor: Flavor
    identity: tuple[IdentityKind, ...]
    role: str | None
    properties: tuple[Property, ...]
    indexes: tuple[str, ...]


class Relationship(msgspec.Struct, frozen=True):
    """A relationship type and the labels it joins.

    Attributes:
        type: The relationship type, such as ``IN_GRID``.
        start: The start ends, each a label as ``flavor.Label`` or a
            flavor's name for every label of the flavor.
        end: The end ends, written the same way.
        ordered: Whether each edge carries an ordinal, part of its identity.
        properties: The properties a lens owns.
    """

    type: str
    start: tuple[str, ...]
    end: tuple[str, ...]
    ordered: bool
    properties: tuple[Property, ...]


class Spec(msgspec.Struct, frozen=True):
    """The whole mapping spec.

    Attributes:
        labels: Every label, by flavor in spec order.
        relationships: One entry per relationship type and pair of ends, in
            spec order. A type can appear more than once, with other ends.
    """

    labels: tuple[Label, ...]
    relationships: tuple[Relationship, ...]

    def label(self, flavor: str, name: str) -> Label:
        """Return one label.

        Args:
            flavor: The label's flavor.
            name: The label's name.

        Returns:
            The label.

        Raises:
            KeyError: If the flavor has no such label.
        """
        for label in self.labels:
            if label.flavor == flavor and label.name == name:
                return label
        raise KeyError((flavor, name))

    def resolve(self, end: str) -> frozenset[tuple[str, str]]:
        """Return the labels a relationship end stands for.

        Args:
            end: A label as ``flavor.Label``, such as ``codebook.Variable``,
                or a flavor's name for every label of the flavor.

        Returns:
            The ``(flavor, label)`` pairs; empty when ``end`` names no label.
        """
        flavor, dot, name = end.partition(".")
        return frozenset(
            (label.flavor, label.name)
            for label in self.labels
            if label.flavor == flavor and (label.name == name or not dot)
        )


class _LabelEntry(msgspec.Struct, forbid_unknown_fields=True):
    role: str | None = None
    properties: dict[str, PropertyType] = {}
    required: list[str] = []
    indexes: list[str] = []


class _FlavorEntry(msgspec.Struct, forbid_unknown_fields=True):
    identity: list[IdentityKind]
    multilingual: bool = False
    properties: dict[str, PropertyType] = {}
    required: list[str] = []
    labels: dict[str, _LabelEntry] = {}


class _RelationshipEntry(msgspec.Struct, forbid_unknown_fields=True):
    types: list[str]
    start: list[str]
    end: list[str]
    ordered: bool = False
    properties: dict[str, PropertyType] = {}
    required: list[str] = []


class _SpecFile(msgspec.Struct, forbid_unknown_fields=True):
    flavors: dict[Flavor, _FlavorEntry]
    relationships: list[_RelationshipEntry] = []


def load_spec(path: str | Path | None = None) -> Spec:
    """Read and check a mapping spec.

    Args:
        path: A TOML file, or a folder whose ``*.toml`` files are merged: their
            flavors (each in one file only) and their relationships. The spec
            shipped with ddigraph when None.

    Returns:
        The spec.

    Raises:
        SpecError: If the file is not valid UTF-8 TOML, has a key the spec
            does not know, or breaks one of the spec's rules: an identity
            other than its flavor's, a missing or shared role, a name that
            is not a plain identifier, a reserved label or property, a
            repeated property, a required property or index the label does
            not own, a relationship end that names no label, or an edge
            given twice or a type given two ways.
    """
    file = Path(path) if path is not None else SPEC_DIR
    try:
        document = msgspec.convert(_read(file), _SpecFile)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, msgspec.ValidationError) as exc:
        raise SpecError(f"{file}: {exc}") from exc
    try:
        bare = Spec(labels=_labels(document), relationships=())
        return Spec(labels=bare.labels, relationships=_relationships(document, bare))
    except SpecError as exc:
        raise SpecError(f"{file}: {exc}") from exc


def _read(path: Path) -> dict[str, Any]:
    """Read one spec file, or merge every ``*.toml`` file of a folder."""
    if not path.is_dir():
        with path.open("rb") as handle:
            return tomllib.load(handle)
    merged: dict[str, Any] = {"flavors": {}, "relationships": []}
    for file in sorted(path.glob("*.toml")):
        with file.open("rb") as handle:
            part = tomllib.load(handle)
        for name, entry in part.pop("flavors", {}).items():
            if name in merged["flavors"]:
                raise SpecError(f"{file}: flavor {name} is given in another file too")
            merged["flavors"][name] = entry
        merged["relationships"].extend(part.pop("relationships", []))
        merged.update(part)  # anything else is an unknown key, which msgspec refuses
    return merged


def _labels(document: _SpecFile) -> tuple[Label, ...]:
    """Build every label, checking each against its flavor."""
    labels: list[Label] = []
    for flavor, entry in document.flavors.items():
        kinds = tuple(entry.identity)
        if kinds != IDENTITY_KINDS[flavor]:
            raise SpecError(
                f"flavor {flavor}: identity {list(kinds)} does not fit; "
                f"a {flavor} identity is {list(IDENTITY_KINDS[flavor])}, tried in that order"
            )
        flavor_properties = _properties(
            f"flavor {flavor}", entry.properties, entry.required, RESERVED_NODE_PROPERTIES
        )
        roles: dict[str, str] = {}
        for name, label in entry.labels.items():
            where = f"label {flavor}.{name}"
            _check_name(where, name, _LABEL_NAME)
            if name in RESERVED_LABELS:
                raise SpecError(
                    f"{where}: {name} is reserved: every node is :{NODE_LABEL}, "
                    f"and a stub :{STUB_LABEL} too"
                )
            if ("derived" in kinds) != (label.role is not None):
                raise SpecError(f"{where}: a role is needed exactly when the identity is derived")
            if label.role is not None:
                _check_name(where, label.role, _SNAKE_NAME)
                if label.role in roles:
                    raise SpecError(f"{where}: role {label.role} is {roles[label.role]}'s too")
                roles[label.role] = name
            repeated = sorted(set(label.properties) & set(entry.properties))
            if repeated:
                raise SpecError(f"{where}: its flavor already owns {repeated}")
            own = _properties(where, label.properties, [], RESERVED_NODE_PROPERTIES)
            properties = flavor_properties + own
            if entry.multilingual:
                properties = _with_translations(properties)
            _check_owned(where, "required", label.required, properties)
            _check_owned(where, "index", label.indexes, properties)
            properties = tuple(
                Property(p.name, p.type, p.required or p.name in label.required) for p in properties
            )
            labels.append(
                Label(
                    name=name,
                    flavor=flavor,
                    identity=kinds,
                    role=label.role,
                    properties=properties,
                    indexes=tuple(label.indexes),
                )
            )
    return tuple(labels)


# A relationship end as written, with the (flavor, label) pairs it stands for.
type _Ends = tuple[str, frozenset[tuple[str, str]]]


def _relationships(document: _SpecFile, spec: Spec) -> tuple[Relationship, ...]:
    """Build every relationship, checking its ends and that no edge is given twice.

    ``spec`` holds the labels the ends resolve to. Two ``(start, end)`` pairs
    of one type that share a start label and an end label give that edge
    twice, so they are refused.
    """
    relationships: list[Relationship] = []
    seen: dict[str, list[tuple[_Ends, _Ends]]] = {}
    shapes: dict[str, tuple[bool, tuple[Property, ...]]] = {}
    for entry in document.relationships:
        where = f"relationship {entry.types}"
        if not (entry.types and entry.start and entry.end):
            raise SpecError(f"{where}: types, start and end must each name something")
        starts = [(name, spec.resolve(name)) for name in entry.start]
        ends = [(name, spec.resolve(name)) for name in entry.end]
        for name, resolved in (*starts, *ends):
            if not resolved:
                raise SpecError(
                    f"{where}: {name!r} names no label; an end is flavor.Label, "
                    "or a flavor that has labels"
                )
        properties = _properties(
            where, entry.properties, entry.required, RESERVED_RELATIONSHIP_PROPERTIES
        )
        for rel_type in entry.types:
            _check_name(where, rel_type, _TYPE_NAME)
            earlier = seen.setdefault(rel_type, [])
            for start in starts:
                for end in ends:
                    for other_start, other_end in earlier:
                        if start[1] & other_start[1] and end[1] & other_end[1]:
                            raise SpecError(
                                f"{rel_type} from {start[0]} to {end[0]} is given twice: "
                                f"{rel_type} from {other_start[0]} to {other_end[0]} "
                                "joins some of the same labels"
                            )
                    earlier.append((start, end))
            shape = (entry.ordered, properties)
            if shapes.setdefault(rel_type, shape) != shape:
                raise SpecError(
                    f"{rel_type} is given twice with different ordered or properties; "
                    "one type has one shape"
                )
            relationships.append(
                Relationship(
                    type=rel_type,
                    start=tuple(entry.start),
                    end=tuple(entry.end),
                    ordered=entry.ordered,
                    properties=properties,
                )
            )
    return tuple(relationships)


def _with_translations(properties: tuple[Property, ...]) -> tuple[Property, ...]:
    """Add, after each text property, the two lists that keep its other languages."""
    found: list[Property] = []
    for prop in properties:
        found.append(prop)
        if prop.type == "text":
            found.append(Property(prop.name + TRANSLATIONS_SUFFIX, "list"))
            found.append(Property(prop.name + TRANSLATION_LANGS_SUFFIX, "list"))
    return tuple(found)


def _properties(
    where: str,
    declared: dict[str, PropertyType],
    required: list[str],
    reserved: frozenset[str],
) -> tuple[Property, ...]:
    """Build declared properties, checking their names and the required ones."""
    for name in declared:
        _check_name(where, name, _SNAKE_NAME)
        if name in reserved or name.endswith(LANGUAGE_SUFFIX):
            raise SpecError(
                f"{where}: {name} is reserved: a lens writes {sorted(reserved)} itself, "
                f"and the language of a text property under its name plus {LANGUAGE_SUFFIX}"
            )
        if name.endswith((TRANSLATIONS_SUFFIX, TRANSLATION_LANGS_SUFFIX)):
            raise SpecError(
                f"{where}: {name} is reserved: a multilingual flavor's text property keeps "
                f"its other languages under its name plus {TRANSLATIONS_SUFFIX} and "
                f"{TRANSLATION_LANGS_SUFFIX}, which the spec adds"
            )
    properties = tuple(Property(name, type_) for name, type_ in declared.items())
    _check_owned(where, "required", required, properties)
    return tuple(Property(p.name, p.type, p.name in required) for p in properties)


def _check_owned(where: str, what: str, names: list[str], owned: tuple[Property, ...]) -> None:
    """Refuse a required property or an index that names no owned property."""
    unknown = sorted(set(names) - {p.name for p in owned})
    if unknown:
        raise SpecError(f"{where}: {what} {unknown} names no property it owns")


def _check_name(where: str, name: str, pattern: re.Pattern[str]) -> None:
    """Refuse a name that is not a plain identifier of the expected form."""
    if not pattern.fullmatch(name):
        raise SpecError(f"{where}: {name!r} is not a name of the form {pattern.pattern}")


__all__ = [
    "IDENTITY_KINDS",
    "LANGUAGE_SUFFIX",
    "NODE_LABEL",
    "RESERVED_LABELS",
    "RESERVED_NODE_PROPERTIES",
    "RESERVED_RELATIONSHIP_PROPERTIES",
    "SPEC_DIR",
    "STUB_LABEL",
    "TRANSLATIONS_SUFFIX",
    "TRANSLATION_LANGS_SUFFIX",
    "Flavor",
    "IdentityKind",
    "Label",
    "Property",
    "PropertyType",
    "Relationship",
    "Spec",
    "SpecError",
    "load_spec",
]
