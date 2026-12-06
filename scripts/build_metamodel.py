"""Build the metamodel, ``src/ddigraph/mm/model/<flavor>.yaml``, from the bundled XSDs.

This is the one script that walks the XSDs (and the CDI OWL). It writes one
LinkML file per flavor (see :mod:`ddigraph.mm.model` for the format), which
``scripts/generate_schema_definitions.py`` and ``scripts/xsd_coverage.py`` read:

* **codebook**: DDI-Codebook 2.6, ``schemas/ddi-c``;
* **lifecycle**: DDI-Lifecycle 3.3, ``schemas/ddi/v3_3``;
* **cdi**: DDI-CDI 1.0, ``schemas/ddi-cdi``, with each class's ``class_uri``
  from the ``owl:Class`` of that name in its ontology;
* **lifecycle4** and **cdi11**: DDI-Lifecycle 4.0 (public review) and
  DDI-CDI 1.1 (beta), experimental.

Every ``*.xsd`` file of a flavor's folder is read but ``xml.xsd`` and the
XHTML modules, in sorted order. When two files declare the same name, the
first one wins. A reference to a global element, or to the head of its
substitution group, is resolved by namespace and name, so it finds the
element it names even when another namespace declares that name first.

**What a validator needs.** The model also records, as annotations, what the
Rust engine's validating automaton needs (``scripts/generate_rust_tables.py``
compiles them; it never reads the XSDs). Each is text:

* On a class (a complex type):

  * ``content``: its own particle, in the grammar below. For an extension
    it is what the type adds to its base's (the generator puts the base's
    first); for a restriction it is the whole particle. Absent when the
    type declares none.
  * ``mixed``: ``"true"`` when its content is mixed.
  * ``simple``: for simple content, the type of its text, as a *simple
    type* (below), the base's facets included.
  * ``prohibited``: the XML attributes a restriction prohibits,
    space-separated. A type has its base's attributes but those, and its
    own.
  * ``any_attribute``: its attribute wildcard, as ``process namespaces``
    (below).

* On a slot: ``type``, its type when the range does not say it exactly (a
  simple type, an anonymous complex type as JSON
  ``{"complex": {...}}`` with the keys of a class's annotations plus
  ``is_a``, ``derivation``, ``elements`` and ``attributes``, or ``unread``
  for a type the model does not hold); ``namespace``, a child element's
  namespace when it is not its class's, or a qualified XML attribute's;
  ``fixed``, its fixed value; and ``default``, a child element's default value.
* On an attribute of ``Document`` (a global element): ``type`` as for a
  slot, ``head``, the head of its substitution group as ``{namespace}name``,
  and ``fixed``, ``default`` and ``block`` as the XSD says them.
* On ``Document`` itself: ``shadowed``, the global elements the model does
  not keep, as another namespace declares their name first, each
  ``{namespace}name`` or ``{namespace}name>{namespace}head``; ``versions``,
  the other versions whose XSDs are the model's but for the version in
  their namespaces (DDI-L 3.1 and 3.2); ``simple_types``, the named simple
  types a ``type`` names (``#<name>``), as a JSON object;
  ``attributes``, the global attributes (those of ``xml.xsd``) as a JSON
  object of ``{namespace}name`` to simple type; and ``unread``, the
  namespaces the XSDs import whose schemas the model does not read (XHTML).

A particle is a term and its occurrences: none for ``{1,1}``, ``?``, ``*``,
``+``, or ``{min,max}`` (``{2,}`` has no maximum). A term is a child
element (its slot's name), a sequence ``(a,b)``, a choice ``(a|b)``, an all
group ``&(a,b)``, or a wildcard ``any[process namespaces]``. ``process`` is
``strict``, ``lax`` or ``skip``, or ``unread`` for a group of a schema the
model does not read (XHTML's ``BlkNoForm.mix``): its elements match, and the
validator cannot check them. ``namespaces`` is ``##any``,
``##other=<namespace>``, or a list of namespaces where ``##local`` means
none. A particle with ``maxOccurs="0"`` is left out, and a group reference
is written as the group's particle.

A simple type is ``xs:<name>`` for an XSD built-in type, ``#<name>`` for a
named simple type of the flavor (``Document``'s ``simple_types``),
``unread`` for one of a schema the model does not read, or JSON:
``{"base": <simple type>, <facet>: <value>...}`` for a restriction, with
``enumeration`` and ``pattern`` as lists and the length and digit facets as
numbers, and ``enum`` naming the model's enum that holds the values;
``{"list": <simple type>}``; or ``{"union": [<simple type>...]}``.

Usage::

    python scripts/build_metamodel.py            # write the model files
    python scripts/build_metamodel.py --check    # exit 1 if a file would change

Exit codes:
  0 - the files were written (or, with ``--check``, are current)
  1 - ``--check`` found a file that would change
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from lxml import etree  # type: ignore[import-untyped,unused-ignore]

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = REPO_ROOT / "schemas"


def _load_model_module() -> Any:
    """Load ``ddigraph/mm/model.py`` by path, without importing ``ddigraph``.

    The package imports the generated tables, which are built from this
    script's output, so the script must not depend on them.
    """
    name = "_ddigraph_mm_model"
    found = importlib.util.spec_from_file_location(
        name, REPO_ROOT / "src" / "ddigraph" / "mm" / "model.py"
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
        Enum,
        Model,
        ModelClass,
        PermissibleValue,
        dump_model,
    )
else:
    _model = _load_model_module()
    MODEL_DIR, MODEL_FLAVORS = _model.MODEL_DIR, _model.MODEL_FLAVORS
    EXPERIMENTAL_MODEL_FLAVORS = _model.EXPERIMENTAL_MODEL_FLAVORS
    Attribute, Enum, Model, ModelClass = (
        _model.Attribute,
        _model.Enum,
        _model.Model,
        _model.ModelClass,
    )
    PermissibleValue, dump_model = _model.PermissibleValue, _model.dump_model

XS = "{http://www.w3.org/2001/XMLSchema}"
_XS_NS = XS[1:-1]

#: The namespace of ``xml:lang`` and the other attributes of ``xml.xsd``.
_XML_NS = "http://www.w3.org/XML/1998/namespace"

#: The facets a simple type's annotation records, and whether each is a number.
_FACETS = {
    **dict.fromkeys(("length", "minLength", "maxLength", "totalDigits", "fractionDigits"), True),
    **dict.fromkeys(
        ("minInclusive", "maxInclusive", "minExclusive", "maxExclusive", "whiteSpace"), False
    ),
}

#: The tree_root class: its attributes are the global elements.
DOCUMENT = "Document"

#: The XSD built-in types that are not a string, by their LinkML type.
_XSD_TYPES = {
    "anyURI": "uri",
    "boolean": "boolean",
    "date": "date",
    "dateTime": "datetime",
    "decimal": "decimal",
    "double": "double",
    "float": "float",
    "time": "time",
    **dict.fromkeys(
        (
            "integer int long short byte nonNegativeInteger positiveInteger nonPositiveInteger "
            "negativeInteger unsignedLong unsignedInt unsignedShort unsignedByte"
        ).split(),
        "integer",
    ),
}

#: The XSD type a slot of each LinkML range has, unless its ``type`` annotation says otherwise.
RANGE_TYPES = {
    "string": "xs:string",
    "boolean": "xs:boolean",
    "date": "xs:date",
    "datetime": "xs:dateTime",
    "decimal": "xs:decimal",
    "double": "xs:double",
    "float": "xs:float",
    "time": "xs:time",
    "uri": "xs:anyURI",
}

#: The types ``linkml:types`` defines; no class or enum may take one's name.
_LINKML_TYPES = frozenset(
    "string integer boolean float double decimal time date datetime date_or_datetime "
    "uriorcurie curie uri ncname objectidentifier nodeidentifier jsonpointer jsonpath "
    "sparqlpath".split()
)


class Flavor(NamedTuple):
    """Where one flavor's model comes from.

    Attributes:
        schema_dir: The folder of XSD files.
        family: The family's key in ``schemas/manifest.json``, for the version.
        kinds: For DDI-Lifecycle, the base types that make a class
            ``maintainable``, ``versionable`` and ``identifiable``.
        reference_type: For DDI-Lifecycle, the type every reference element's
            type is or extends (in DDI-Lifecycle 4.0, the reference to any item).
        ontology: For DDI-CDI, the folder of the OWL ontology.
        versions: Other versions of the flavor, as (version, folder of XSDs),
            whose XSDs the model also describes when they are its own but for
            the version in their names and their documentation (DDI-L 3.1
            and 3.2, as bundled): ``Document``'s ``versions`` annotation
            lists those.
    """

    schema_dir: Path
    family: str
    kinds: tuple[str, str, str] | None = None
    reference_type: str | None = None
    ontology: Path | None = None
    versions: tuple[tuple[str, Path], ...] = ()


FLAVORS: dict[str, Flavor] = {
    "codebook": Flavor(SCHEMAS_DIR / "ddi-c", "ddi-c"),
    "lifecycle": Flavor(
        SCHEMAS_DIR / "ddi" / "v3_3",
        "ddi-l",
        ("MaintainableType", "VersionableType", "IdentifiableType"),
        reference_type="ReferenceType",
        versions=(("3_1", SCHEMAS_DIR / "ddi" / "v3_1"), ("3_2", SCHEMAS_DIR / "ddi" / "v3_2")),
    ),
    "cdi": Flavor(
        SCHEMAS_DIR / "ddi-cdi" / "xml-schema",
        "ddi-cdi",
        ontology=SCHEMAS_DIR / "ddi-cdi" / "ontology",
    ),
    "lifecycle4": Flavor(
        SCHEMAS_DIR / "ddi-l4",
        "ddi-l4",
        ("Maintainable", "Versionable", "IdentifiableType"),
        reference_type="ReferenceType",
    ),
    "cdi11": Flavor(
        SCHEMAS_DIR / "ddi-cdi-1.1" / "xml-schema",
        "ddi-cdi-1.1",
        ontology=SCHEMAS_DIR / "ddi-cdi-1.1" / "ontology",
    ),
}
"""The flavors whose model this script writes; their names are in ``mm.model``."""


def xsd_files(schema_dir: Path) -> list[Path]:
    """Return the XSD files of a folder, sorted, without ``xml.xsd`` and the XHTML modules."""
    return sorted(
        path
        for path in schema_dir.glob("*.xsd")
        if path.name != "xml.xsd" and "xhtml" not in path.name
    )


def _local(qname: str | None) -> str:
    """Return the local part of a qualified name."""
    return (qname or "").rpartition(":")[2]


def _class_name(type_name: str) -> str:
    """Return the class (or enum) name of an XSD type: a CDI ``XsdType`` loses its suffix."""
    return type_name.removesuffix("XsdType")


def _occurs(node: etree._Element) -> tuple[int, float]:
    """Return a particle's ``minOccurs`` and ``maxOccurs``."""
    high = node.get("maxOccurs", "1")
    return int(node.get("minOccurs", "1")), float("inf") if high == "unbounded" else int(high)


def _occurs_text(low: int, high: float) -> str:
    """Return the suffix of a particle that occurs ``low`` to ``high`` times."""
    short = {(1, 1): "", (0, 1): "?", (0, float("inf")): "*", (1, float("inf")): "+"}
    if (low, high) in short:
        return short[(low, high)]
    return f"{{{low},{'' if high == float('inf') else int(high)}}}"


def _target_namespace(node: etree._Element) -> str:
    """Return the target namespace of the schema that declares ``node``."""
    return node.getroottree().getroot().get("targetNamespace", "")


def _text(value: Any) -> str:
    """Return a simple or complex type as annotation text: ``xs:<name>`` as it is, else JSON."""
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _value(text: str) -> Any:
    """Return a ``type`` annotation's text as the value :func:`_text` made it from."""
    return json.loads(text) if text.startswith("{") else text


def _clark(namespace: str, name: str) -> str:
    """Return a name in Clark notation, ``{namespace}name``."""
    return f"{{{namespace}}}{name}"


def _settled(attribute: Attribute) -> Attribute:
    """Return a slot without a ``type`` its range already says.

    That is the range's class, or the XSD type of its LinkML range
    (:data:`RANGE_TYPES`).
    """
    annotations = dict(attribute.annotations)
    kind = annotations.get("type")
    if kind is not None and kind in {attribute.range, RANGE_TYPES.get(attribute.range)}:
        del annotations["type"]
    if annotations == attribute.annotations:
        return attribute
    return Attribute(
        range=attribute.range,
        required=attribute.required,
        multivalued=attribute.multivalued,
        description=attribute.description,
        annotations=dict(sorted(annotations.items())),
    )


class _Schema:
    """The top-level declarations of a flavor's XSD files; the first of a name wins.

    Global elements are also kept by namespace and name (``declared``), as
    Dublin Core and DDI declare some of the same names.
    """

    def __init__(self, files: list[Path]) -> None:
        self.types: dict[str, etree._Element] = {}
        self.simple_types: dict[str, etree._Element] = {}
        self.groups: dict[str, etree._Element] = {}
        self.attribute_groups: dict[str, etree._Element] = {}
        self.elements: dict[str, etree._Element] = {}
        self.declared: dict[tuple[str, str], etree._Element] = {}
        self.namespaces: dict[etree._Element, str] = {}
        self.global_attributes: dict[tuple[str, str], etree._Element] = {}
        self.imports: set[str] = set()
        tables = {
            f"{XS}complexType": self.types,
            f"{XS}simpleType": self.simple_types,
            f"{XS}group": self.groups,
            f"{XS}attributeGroup": self.attribute_groups,
            f"{XS}element": self.elements,
        }
        self.read: set[str] = set()
        for path in files:
            root = etree.parse(str(path)).getroot()
            namespace = root.get("targetNamespace", "")
            self.read.add(namespace)
            for node in root:
                name = node.get("name")
                table = tables.get(node.tag) if isinstance(node.tag, str) else None
                if name and table is self.elements:
                    self.declared.setdefault((namespace, name), node)
                if name and table is not None and name not in table:
                    table[name] = node
                    self.namespaces[node] = namespace
                if node.tag == f"{XS}attribute" and name:
                    self.global_attributes.setdefault((namespace, name), node)
                if node.tag == f"{XS}import":
                    self.imports.add(node.get("namespace", ""))
        # The attributes of xml.xsd (xml:lang...), which every flavor imports.
        xml_xsd = files[0].parent / "xml.xsd" if files else None
        if xml_xsd is not None and xml_xsd.is_file():
            for node in etree.parse(str(xml_xsd)).getroot().iter(f"{XS}attribute"):
                parent = node.getparent()
                if node.get("name") and parent is not None and parent.tag == f"{XS}schema":
                    self.global_attributes.setdefault((_XML_NS, node.get("name", "")), node)

    def is_xsd(self, node: etree._Element, qname: str) -> bool:
        """Return whether ``qname``, read at ``node``, names an XSD built-in type."""
        prefix = qname.rpartition(":")[0] or None
        return node.nsmap.get(prefix) == _XS_NS

    def kept(self, table: dict[str, etree._Element], node: etree._Element, qname: str) -> bool:
        """Return whether ``qname``, read at ``node``, names the declaration ``table`` keeps.

        False for a name of another namespace than the first declaration of
        that name, which the model does not hold.
        """
        prefix, _, name = qname.rpartition(":")
        found = table.get(name)
        namespace = node.nsmap.get(prefix or None) or ""
        return found is not None and self.namespaces[found] == namespace

    def global_element(self, node: etree._Element, qname: str) -> etree._Element | None:
        """Return the global element a qualified name, read at ``node``, names, or None.

        None when no file the flavor reads declares it.
        """
        prefix, _, name = qname.rpartition(":")
        return self.declared.get((node.nsmap.get(prefix or None) or "", name))

    def element_type(self, node: etree._Element | None) -> tuple[etree._Element, str] | None:
        """Return a global element's type: the declaration that names it, and its name.

        An element with no type of its own has its substitution group head's.
        """
        seen: set[etree._Element] = set()
        while node is not None and node not in seen:
            seen.add(node)
            if node.get("type"):
                return node, node.get("type", "")
            head = node.get("substitutionGroup")
            node = self.global_element(node, head) if head else None
        return None


class _Builder:
    """Turns one flavor's XSD declarations into a :class:`Model`."""

    def __init__(self, name: str, flavor: Flavor) -> None:
        self.name = name
        self.flavor = flavor
        self.schema = _Schema(xsd_files(flavor.schema_dir))
        self.enums: dict[str, Enum] = {}
        self.parents: dict[str, str] = {}
        for type_name, node in self.schema.types.items():
            base = self._derivation(node)[0]
            if base is not None and _local(base) in self.schema.types:
                self.parents[_class_name(type_name)] = _class_name(_local(base))
        self.elements: dict[str, list[str]] = {}  # global elements, by their type's name
        for element, node in self.schema.elements.items():
            typed = self.schema.element_type(node)
            if typed is not None:
                self.elements.setdefault(_local(typed[1]), []).append(element)
        self.class_uris = self._class_uris()
        self.globals = self._codebook_globals()
        #: Whether :meth:`_simple` adds the enums it finds to the model; not in
        #: an anonymous complex type, which only a ``type`` annotation describes.
        self.registering = True
        #: The named simple types a ``type`` annotation names (``#<name>``).
        self.named: set[str] = set()

    # -- ranges -------------------------------------------------------------------

    def _range(self, node: etree._Element, qname: str | None, site: str) -> tuple[str, bool]:
        """Return the range a type name gives, and whether its values are a list.

        Args:
            node: The declaration that names the type, to read its prefix.
            qname: The type's qualified name; None for no type.
            site: The name of the class or group that declares the slot.

        Returns:
            A class, an enum or a LinkML type, and whether the type is a list.
        """
        if not qname:
            return "string", False
        name = _local(qname)
        if self.schema.is_xsd(node, qname):
            return _XSD_TYPES.get(name, "string"), name in {"IDREFS", "NMTOKENS", "ENTITIES"}
        if name in self.schema.types:
            return _class_name(name), False
        if name in self.schema.simple_types:
            return self._simple(self.schema.simple_types[name], _class_name(name))
        return "string", False  # a type of a schema this flavor does not read (XHTML, xml.xsd)

    def _simple(self, node: etree._Element, name: str) -> tuple[str, bool]:
        """Return the range of a simple type: an enum when it lists its values."""
        restriction = node.find(f"{XS}restriction")
        if restriction is not None:
            values = [value.get("value", "") for value in restriction.iter(f"{XS}enumeration")]
            if values:
                if self.registering:
                    self.enums[name] = Enum(
                        permissible_values={value: PermissibleValue() for value in sorted(values)}
                    )
                return name, False
            inline = restriction.find(f"{XS}simpleType")
            if inline is not None:
                return self._simple(inline, name)
            return self._range(restriction, restriction.get("base"), name)
        listed = node.find(f"{XS}list")
        if listed is not None:
            inline = listed.find(f"{XS}simpleType")
            item = self._simple(inline, name) if inline is not None else None
            return (item or self._range(listed, listed.get("itemType"), name))[0], True
        return "string", False  # a union

    def _ancestors(self, name: str) -> list[str]:
        """Return a class and its ancestors, nearest first."""
        chain = [name]
        while chain[-1] in self.parents and self.parents[chain[-1]] not in chain:
            chain.append(self.parents[chain[-1]])
        return chain

    def _target(self, node: etree._Element) -> str | None:
        """Return the class a reference with an inline type points to, or None.

        A DDI-Lifecycle 4.0 reference lists the classes it may point to in a
        ``TypeOfObject`` enumeration and a DDI-CDI association in a
        ``validType`` one; the range is the most specific class they share.
        """
        allowed = [
            _class_name(value.get("value", ""))
            for child in node.iter(f"{XS}element")
            if child.get("name") in {"TypeOfObject", "validType"}
            for value in child.iter(f"{XS}enumeration")
        ]
        if not allowed:
            return None
        shared = self._ancestors(allowed[0])
        for name in allowed[1:]:
            shared = [ancestor for ancestor in shared if ancestor in self._ancestors(name)]
        return shared[0] if shared else None

    # -- what a validator needs ----------------------------------------------------

    def _stype(self, node: etree._Element) -> Any:
        """Return an ``xs:simpleType`` as a simple type (see the module): text or a dict."""
        restriction = node.find(f"{XS}restriction")
        if restriction is not None:
            inline = restriction.find(f"{XS}simpleType")
            base = (
                self._stype(inline)
                if inline is not None
                else self._named_stype(restriction, restriction.get("base", ""))
            )
            return self._facets(restriction, base)
        listed = node.find(f"{XS}list")
        if listed is not None:
            inline = listed.find(f"{XS}simpleType")
            item = (
                self._stype(inline)
                if inline is not None
                else self._named_stype(listed, listed.get("itemType", ""))
            )
            return {"list": item}
        union = node.find(f"{XS}union")
        if union is None:
            raise ValueError(f"{self.name}: a simple type is no restriction, list or union")
        members = [
            self._named_stype(union, member) for member in union.get("memberTypes", "").split()
        ]
        members += [self._stype(inline) for inline in union.findall(f"{XS}simpleType")]
        return {"union": members}

    def _named_stype(self, node: etree._Element, qname: str) -> Any:
        """Return the simple type a qualified name, read at ``node``, names.

        ``#<name>`` for a named simple type of the flavor, which ``Document``'s
        ``simple_types`` annotation describes; ``unread`` for one of a schema
        the flavor does not read.
        """
        if self.schema.is_xsd(node, qname):
            return f"xs:{_local(qname)}"
        if self.schema.kept(self.schema.simple_types, node, qname):
            self.named.add(_local(qname))
            return f"#{_class_name(_local(qname))}"
        return "unread"

    @staticmethod
    def _facets(restriction: etree._Element, base: Any) -> Any:
        """Return a restriction's base with the facets it adds, or the base alone if none."""
        facets: dict[str, Any] = {}
        for child in restriction:
            tag = etree.QName(child).localname if isinstance(child.tag, str) else ""
            value = child.get("value", "")
            if tag in {"enumeration", "pattern"}:
                facets.setdefault(tag, []).append(value)
            elif tag in _FACETS:
                facets[tag] = int(value) if _FACETS[tag] else value
        if "enumeration" in facets:
            facets["enumeration"] = sorted(set(facets["enumeration"]))
        return {"base": base, **facets} if facets else base

    def _type_text(self, node: etree._Element, qname: str) -> str:
        """Return the type a qualified name, read at ``node``, names, as a ``type`` annotation.

        A class name for a complex type the model holds, ``unread`` for one
        it does not (another namespace's of the same name, or an unread
        schema's), else a simple type.
        """
        if self.schema.is_xsd(node, qname):
            return f"xs:{_local(qname)}"
        if self.schema.kept(self.schema.types, node, qname):
            return _class_name(_local(qname))
        if _local(qname) in self.schema.types:
            return "unread"
        return _text(self._named_stype(node, qname))

    def _declared_type(self, node: etree._Element, site: str = "") -> str:
        """Return the type of an element declaration as a ``type`` annotation.

        Its ``type``, its anonymous type, its substitution group head's type
        (a global element), or ``xs:anyType``.
        """
        complex_type = node.find(f"{XS}complexType")
        if complex_type is not None:
            return _text({"complex": self._anonymous(complex_type, node.get("name", ""))})
        simple = node.find(f"{XS}simpleType")
        if simple is not None:
            return _text(self._enumerated(self._stype(simple), f"{site}_{node.get('name')}"))
        if node.get("type"):
            return self._type_text(node, node.get("type", ""))
        head = node.get("substitutionGroup")
        found = self.schema.global_element(node, head) if head else None
        return self._declared_type(found) if found is not None else "xs:anyType"

    def _particle(self, node: etree._Element, namespace: str) -> str | None:
        """Return a particle in the grammar of the module, or None for one that never occurs.

        ``namespace`` is that of the type it is the content of, which a local
        element is in unless its name says otherwise.
        """
        low, high = _occurs(node)
        if high == 0:
            return None
        tag = etree.QName(node).localname
        if tag == "element" and node.get("ref"):
            ref = node.get("ref", "")
            prefix, _, term = ref.rpartition(":")
            if not self.schema.kept(self.schema.elements, node, ref):
                term = _clark(node.nsmap.get(prefix or None) or "", term)
        elif tag == "element":
            form = node.get("form") or node.getroottree().getroot().get("elementFormDefault")
            own = _target_namespace(node) if form == "qualified" else ""
            term = node.get("name", "")
            if own != namespace:
                term = _clark(own, term)
        elif tag == "any":
            namespaces = node.get("namespace", "##any").split()
            target = _target_namespace(node)
            if namespaces == ["##other"]:
                tokens = [f"##other={target}"]
            else:
                tokens = [
                    (target or "##local") if token == "##targetNamespace" else token
                    for token in namespaces
                ]
            term = f"any[{node.get('processContents', 'strict')} {' '.join(tokens)}]"
        elif tag == "group":
            group = self.schema.groups.get(_local(node.get("ref")))
            if group is None or not self.schema.kept(self.schema.groups, node, node.get("ref", "")):
                prefix = _local(node.get("ref")) and node.get("ref", "").rpartition(":")[0]
                term = f"any[unread {node.nsmap.get(prefix or None) or '##local'}]"
            else:
                model = next(
                    child
                    for child in group
                    if child.tag in {f"{XS}sequence", f"{XS}choice", f"{XS}all"}
                )
                inner = self._particle(model, namespace)
                if inner is None:
                    return None
                term = inner if not _occurs_text(low, high) else f"({inner})"
        else:
            parts = [
                part
                for child in node
                if isinstance(child.tag, str)
                and child.tag
                in {f"{XS}{t}" for t in ("element", "any", "group", "sequence", "choice", "all")}
                and (part := self._particle(child, namespace)) is not None
            ]
            if tag == "choice" and not parts:
                raise ValueError(f"{self.name}: an empty choice")
            joined = ("|" if tag == "choice" else ",").join(parts)
            term = f"&({joined})" if tag == "all" else f"({joined})"
        return term + _occurs_text(low, high)

    def _own_particle(self, content: etree._Element) -> str | None:
        """Return the particle a complex type's own content declares, or None."""
        for child in content:
            if child.tag in {f"{XS}sequence", f"{XS}choice", f"{XS}all", f"{XS}group"}:
                particle = self._particle(child, _target_namespace(content))
                return "()" if particle is None else particle
        return None

    def _content_simple(self, node: etree._Element) -> Any:
        """Return the simple type of a complex type's simple content, its base's facets in."""
        holder = node.find(f"{XS}simpleContent")
        assert holder is not None
        derived = holder.find(f"{XS}extension")
        if derived is None:
            derived = holder.find(f"{XS}restriction")
        assert derived is not None
        qname = derived.get("base", "")
        if self.schema.is_xsd(derived, qname):
            base: Any = f"xs:{_local(qname)}"
        elif self.schema.kept(self.schema.types, derived, qname):
            found = self.schema.types[_local(qname)]
            base = (
                self._content_simple(found)
                if found.find(f"{XS}simpleContent") is not None
                else "xs:anySimpleType"  # a mixed base with emptiable content (DCMI's)
            )
        elif _local(qname) in self.schema.types:
            base = "unread"
        else:
            base = self._named_stype(derived, qname)
        if derived.tag == f"{XS}extension":
            return base
        inline = derived.find(f"{XS}simpleType")
        return self._facets(derived, self._stype(inline) if inline is not None else base)

    def _wildcards(self, content: etree._Element) -> list[str]:
        """Return the attribute wildcards a type's content declares, its attribute groups' in."""
        found = []
        for child in content:
            if child.tag == f"{XS}anyAttribute":
                namespaces = child.get("namespace", "##any").split()
                target = _target_namespace(child)
                if namespaces == ["##other"]:
                    tokens = [f"##other={target}"]
                else:
                    tokens = [
                        (target or "##local") if token == "##targetNamespace" else token
                        for token in namespaces
                    ]
                found.append(f"{child.get('processContents', 'strict')} {' '.join(tokens)}")
            elif child.tag == f"{XS}attributeGroup" and child.get("ref"):
                group = self.schema.attribute_groups.get(_local(child.get("ref")))
                if group is None:
                    raise ValueError(f"{self.name}: attribute group {child.get('ref')} is unread")
                found += self._wildcards(group)
        return found

    def _prohibited(self, content: etree._Element) -> list[str]:
        """Return the XML attributes a type's content prohibits."""
        return sorted(
            _local(child.get("ref")) or child.get("name", "")
            for child in content.iter(f"{XS}attribute")
            if child.get("use") == "prohibited"
        )

    def _validation(self, node: etree._Element, name: str) -> dict[str, str]:
        """Return the class annotations a validator needs of a complex type (see the module)."""
        annotations: dict[str, str] = {}
        _base, content, _restricts = self._derivation(node)
        if node.find(f"{XS}simpleContent") is not None:
            annotations["simple"] = _text(self._content_simple(node))
        else:
            particle = self._own_particle(content)
            if particle is not None:
                annotations["content"] = particle
            holder = node.find(f"{XS}complexContent")
            mixed = holder.get("mixed") if holder is not None else None
            if (mixed or node.get("mixed")) == "true":
                annotations["mixed"] = "true"
        prohibited = self._prohibited(content)
        if prohibited:
            annotations["prohibited"] = " ".join(prohibited)
        wildcards = self._wildcards(content)
        if len(wildcards) > 1:
            raise ValueError(f"{self.name}: {name} has more than one attribute wildcard")
        if wildcards:
            annotations["any_attribute"] = wildcards[0]
        return annotations

    def _unread_base(self, node: etree._Element, base: str) -> bool:
        """Return whether a complex type's base, read at ``node``, is one the model does not hold.

        That is a complex type of another namespace than the one the model
        keeps under its name, or of a schema the flavor does not read.
        """
        if self.schema.is_xsd(node, base) or self.schema.kept(self.schema.types, node, base):
            return False
        if self.schema.kept(self.schema.simple_types, node, base):
            return False
        prefix = base.rpartition(":")[0]
        return (
            _local(base) in self.schema.types
            or (node.nsmap.get(prefix or None) or "") not in self.schema.read
        )

    def _anonymous(self, node: etree._Element, site: str) -> dict[str, Any]:
        """Return an anonymous complex type as the JSON of a ``type`` annotation."""
        base, content, restricts = self._derivation(node)
        found: dict[str, Any] = {"namespace": _target_namespace(node)}
        if base is not None and self.schema.kept(self.schema.types, content, base):
            found["is_a"] = _class_name(_local(base))
            found["derivation"] = "restriction" if restricts else "extension"
        elif base is not None and self._unread_base(content, base):
            found["is_a"] = "unread"
        found.update(self._validation(node, site))
        registering, self.registering = self.registering, False
        try:
            slots = list(self._slots(content, site, True, False))
        finally:
            self.registering = registering
        for slot, attribute in slots:
            entry: dict[str, Any] = {
                key: _value(value) if key == "type" else value
                for key, value in attribute.annotations.items()
                if key in {"type", "namespace", "fixed", "default"}
            }
            if attribute.annotations["xml"] == "element":
                if attribute.annotations.get("global") == "true":
                    entry["global"] = True
                found.setdefault("elements", {})[slot] = entry
            else:
                if attribute.required:
                    entry["required"] = True
                found.setdefault("attributes", {})[slot] = entry
        return found

    # -- classes ------------------------------------------------------------------

    def _derivation(self, node: etree._Element) -> tuple[str | None, etree._Element, bool]:
        """Return a complex type's base, the node of its own content, and whether it restricts."""
        for content in ("complexContent", "simpleContent"):
            holder = node.find(f"{XS}{content}")
            if holder is None:
                continue
            for how in ("extension", "restriction"):
                derived = holder.find(f"{XS}{how}")
                if derived is not None:
                    return derived.get("base"), derived, how == "restriction"
        return None, node, False

    def _slots(
        self, parent: etree._Element, site: str, required: bool, multiple: bool
    ) -> Iterator[tuple[str, Attribute]]:
        """Yield the slots a content model declares: child elements, then XML attributes.

        Args:
            parent: A complex type's content, a model group or an attribute group.
            site: The name of the class or group that declares them.
            required: Whether every enclosing group occurs at least once.
            multiple: Whether an enclosing group repeats.
        """
        choice = parent.tag == f"{XS}choice"
        for child in parent:
            if not isinstance(child.tag, str) or not child.tag.startswith(XS):
                continue  # a comment
            tag = etree.QName(child).localname
            low, high = _occurs(child)
            here = required and not choice and low >= 1
            many = multiple or high > 1
            if tag in {"sequence", "choice", "all"}:
                yield from self._slots(child, site, here, many)
            elif tag == "group" and child.get("ref"):
                group = self.schema.groups.get(_local(child.get("ref")))
                if group is not None:  # an XHTML group holds no DDI element
                    for model in group:
                        if model.tag in {f"{XS}sequence", f"{XS}choice", f"{XS}all"}:
                            yield from self._slots(model, _local(child.get("ref")), here, many)
            elif tag == "element":
                yield self._element(child, site, here, many)
            elif tag == "attributeGroup" and child.get("ref"):
                group = self.schema.attribute_groups.get(_local(child.get("ref")))
                if group is not None:
                    yield from self._slots(group, _local(child.get("ref")), False, False)
            elif tag == "attribute" and child.get("use") != "prohibited":
                yield self._attribute(child, site)  # a restriction removes a prohibited one

    def _element(
        self, node: etree._Element, site: str, required: bool, multiple: bool
    ) -> tuple[str, Attribute]:
        """Return the slot of a child element: a global one (a ``ref``), or a local one."""
        annotations = {"xml": "element"}
        if node.get("ref"):
            name = _local(node.get("ref"))
            annotations["global"] = "true"
            typed = self.schema.element_type(self.schema.global_element(node, node.get("ref", "")))
            range_, listed = self._range(*typed, site) if typed else ("string", False)
        else:
            annotations["type"] = self._declared_type(node, site)
            for key in ("fixed", "default"):
                if node.get(key) is not None:
                    annotations[key] = node.get(key, "")
            name = node.get("name", "")
            inline = node.find(f"{XS}complexType")
            simple = node.find(f"{XS}simpleType")
            if inline is not None:
                target = self._target(inline)
                if target is None:
                    raise ValueError(
                        f"{self.name}: {site}/{name} has an inline type it cannot read"
                    )
                range_, listed = target, False
                annotations["reference"] = "true"
            elif simple is not None:
                range_, listed = self._simple(simple, f"{site}_{name}")
            else:
                range_, listed = self._range(node, node.get("type"), site)
        if self._is_reference(range_):
            annotations["reference"] = "true"
        attribute = Attribute(
            range=range_,
            required=required,
            multivalued=multiple or listed,
            annotations=annotations,
        )
        return name, attribute

    def _attribute(self, node: etree._Element, site: str) -> tuple[str, Attribute]:
        """Return the slot of an XML attribute."""
        name = _local(node.get("ref")) or node.get("name", "")
        simple = node.find(f"{XS}simpleType")
        if simple is not None:
            range_, listed = self._simple(simple, f"{site}_{name}")
        elif node.get("ref"):
            range_, listed = "string", False  # xml:lang, from a schema no flavor reads
        else:
            range_, listed = self._range(node, node.get("type"), site)
        annotations = {"xml": "attribute"}
        if self.schema.is_xsd(node, node.get("type", "")) and _local(node.get("type")) in {
            "IDREF",
            "IDREFS",
        }:
            annotations["reference"] = "true"
        declaration = node
        if node.get("ref"):
            prefix = node.get("ref", "").rpartition(":")[0]
            namespace = _XML_NS if prefix == "xml" else node.nsmap.get(prefix or None) or ""
            annotations["namespace"] = namespace
            declaration = self.schema.global_attributes.get((namespace, name), node)
        elif (node.get("form") or node.getroottree().getroot().get("attributeFormDefault")) == (
            "qualified"
        ):
            annotations["namespace"] = _target_namespace(node)
        annotations["type"] = self._attribute_type(declaration, site)
        fixed = node.get("fixed", declaration.get("fixed"))
        if fixed is not None:
            annotations["fixed"] = fixed
        attribute = Attribute(
            range=range_,
            required=node.get("use") == "required",
            multivalued=listed,
            annotations=annotations,
        )
        return name, attribute

    def _enumerated(self, stype: Any, enum: str) -> Any:
        """Return a simple type with its enumeration as the model's enum of that name, if any.

        The enum holds the values: ``{"base": ..., "enum": <name>}``.
        """
        found = self.enums.get(enum)
        if (
            self.registering
            and found is not None
            and isinstance(stype, dict)
            and stype.get("enumeration") == list(found.permissible_values)
        ):
            stype = {key: value for key, value in stype.items() if key != "enumeration"}
            stype["enum"] = enum
        return stype

    def _attribute_type(self, node: etree._Element, site: str = "") -> str:
        """Return the type of an attribute declaration as a ``type`` annotation."""
        simple = node.find(f"{XS}simpleType")
        if simple is not None:
            return _text(self._enumerated(self._stype(simple), f"{site}_{node.get('name')}"))
        if node.get("type"):
            return _text(self._named_stype(node, node.get("type", "")))
        return "xs:anySimpleType"

    def _is_reference(self, range_: str) -> bool:
        """Return whether a class is the flavor's reference type or extends it (DDI-Lifecycle)."""
        return self.flavor.reference_type in self._ancestors(range_)

    def _class(self, type_name: str, node: etree._Element) -> ModelClass:
        """Return the class of one complex type."""
        name = _class_name(type_name)
        base, content, restricts = self._derivation(node)
        attributes: dict[str, Attribute] = {}
        for slot, attribute in self._slots(content, name, True, False):
            previous = attributes.get(slot)
            if previous is not None and previous.annotations["xml"] != attribute.annotations["xml"]:
                slot = f"{slot}_attribute"  # Codebook's var/@qstn, after its qstn elements
                previous = attributes.get(slot)
            if previous is not None and (previous.range, previous.annotations) != (
                attribute.range,
                attribute.annotations,
            ):
                raise ValueError(f"{self.name}: {name}.{slot} is declared twice, differently")
            if previous is not None:  # the same element twice: a list, required if either is
                attribute = Attribute(
                    range=attribute.range,
                    required=previous.required or attribute.required,
                    multivalued=True,
                    annotations=attribute.annotations,
                )
            attributes[slot] = attribute
        namespace = self.schema.namespaces[node]
        attributes = {slot: _settled(attribute) for slot, attribute in attributes.items()}
        annotations = {"namespace": namespace, **self._validation(node, name)}
        if base is not None and self._unread_base(content, base):
            annotations["content"] = "unread"  # its base is of another namespace
        if type_name in self.elements:
            annotations["element"] = " ".join(sorted(self.elements[type_name]))
        if restricts:
            annotations["derivation"] = "restriction"
        kind = self._kind(name, type_name)
        if kind:
            annotations["kind"] = kind
        return ModelClass(
            is_a=self.parents.get(name),
            abstract=node.get("abstract") == "true",
            class_uri=self.class_uris.get(name),
            attributes=dict(sorted(attributes.items())),
            annotations=dict(sorted(annotations.items())),
        )

    def _kind(self, name: str, type_name: str) -> str | None:
        """Return what a class is to ddigraph: the ``kind`` annotation, or None."""
        if self.flavor.kinds is not None:
            ancestors = self._ancestors(name)
            for base, kind in zip(
                self.flavor.kinds, ("maintainable", "versionable", "identifiable"), strict=True
            ):
                if base in ancestors:
                    return kind
            return None
        if self.flavor.ontology is not None:
            return "entity" if name in self.class_uris else None
        return "element" if type_name in self.globals else None

    def _codebook_globals(self) -> set[str]:
        """Return the Codebook types that carry the ``GLOBALS`` attribute group.

        A type carries it when it, or the base it extends, refers to it; a
        restriction does not pass it on.
        """
        carries = {
            name
            for name, node in self.schema.types.items()
            if any(group.get("ref") == "GLOBALS" for group in node.iter(f"{XS}attributeGroup"))
        }
        extends: dict[str, str] = {}
        for name, node in self.schema.types.items():
            extension = next(node.iter(f"{XS}extension"), None)
            if extension is not None and extension.get("base"):
                extends[name] = _local(extension.get("base"))
        changed = True
        while changed:
            changed = False
            for name, base in extends.items():
                if base in carries and name not in carries:
                    carries.add(name)
                    changed = True
        return carries

    def _class_uris(self) -> dict[str, str]:
        """Return the IRI of each ``owl:Class`` of the flavor's ontology, by its local name."""
        if self.flavor.ontology is None:
            return {}
        import rdflib
        from rdflib.namespace import OWL, RDF

        graph = rdflib.Graph()
        for path in sorted(self.flavor.ontology.glob("*.ttl")):
            graph.parse(path, format="turtle")
        uris: dict[str, str] = {}
        for iri in sorted(str(subject) for subject in graph.subjects(RDF.type, OWL.Class)):
            uris.setdefault(re.split(r"[/#]", iri)[-1], iri)
        return uris

    def _head(self, node: etree._Element) -> str | None:
        """Return the nearest head of a global element's substitution group that the model has.

        The model keeps one element per name. When the head is an element of
        another namespace than the one it keeps under that name (DCMI Terms'
        ``format`` in Codebook, whose ``format`` is DDI's), the head's own
        head is tried, and so on.
        """
        seen: set[etree._Element] = set()
        while (head := node.get("substitutionGroup")) and node not in seen:
            seen.add(node)
            found = self.schema.global_element(node, head)
            if found is None:
                return None
            if found is self.schema.elements.get(_local(head)):
                return _local(head)
            node = found
        return None

    def _document(self) -> ModelClass:
        """Return the tree_root class: one attribute per global element.

        Any global element may be the root of a document. Each attribute says
        the element's namespace, whether it is abstract, and the element whose
        substitution group it is in (see :meth:`_head`).
        """
        attributes: dict[str, Attribute] = {}
        for name, node in self.schema.elements.items():
            annotations = {"xml": "element", "namespace": self.schema.namespaces[node]}
            if node.get("abstract") == "true":
                annotations["abstract"] = "true"
            head = self._head(node)
            if head is not None:
                annotations["substitutes"] = head
            typed = self.schema.element_type(node)
            range_ = self._range(*typed, DOCUMENT)[0] if typed else "string"
            if self._is_reference(range_):
                annotations["reference"] = "true"
            annotations.update(self._global(node, range_))
            attributes[name] = Attribute(
                range=range_, annotations=dict(sorted(annotations.items()))
            )
        return ModelClass(
            tree_root=True,
            attributes=dict(sorted(attributes.items())),
            annotations=self._document_annotations(),
        )

    def _same(self, version: str, folder: Path) -> bool:
        """Return whether another version's XSDs are the model's but for their version.

        Its files must be the flavor's, the version in their names aside, and
        each must hold the same declarations, once the version in the text is
        the model's and the documentation is gone.
        """
        own_version = self.flavor.schema_dir.name.removeprefix("v")
        own = xsd_files(self.flavor.schema_dir)
        other = xsd_files(folder)
        if [path.name.replace(own_version, version) for path in own] != [p.name for p in other]:
            return False

        def canonical(path: Path, written: str) -> bytes:
            root = etree.parse(str(path)).getroot()
            for node in list(root.iter(f"{XS}annotation", etree.Comment)):
                parent = node.getparent()
                if parent is not None:
                    parent.remove(node)
            text = etree.tostring(root, method="c14n")
            return text.replace(written.encode(), b"VERSION")

        return all(
            canonical(mine, own_version) == canonical(theirs, version)
            for mine, theirs in zip(own, other, strict=True)
        )

    def _global(self, node: etree._Element, range_: str) -> dict[str, str]:
        """Return what a validator needs of a global element: ``type``, ``head``, ``fixed``..."""
        annotations: dict[str, str] = {}
        kind = self._declared_type(node)
        if kind != range_ and not (kind == "xs:string" and range_ == "string"):
            annotations["type"] = kind
        head = node.get("substitutionGroup")
        if head and self.schema.global_element(node, head) is not self.schema.elements.get(
            self._head(node) or ""
        ):
            prefix, _, local = head.rpartition(":")
            annotations["head"] = _clark(node.nsmap.get(prefix or None) or "", local)
        for name in ("fixed", "default", "block"):
            if node.get(name) is not None:
                annotations[name] = node.get(name, "")
        return annotations

    def _document_annotations(self) -> dict[str, str]:
        """Return the annotations of ``Document``: ``shadowed``, ``attributes`` and ``unread``."""
        shadowed = []
        for (namespace, name), node in self.schema.declared.items():
            if self.schema.elements.get(name) is node:
                continue
            entry = _clark(namespace, name)
            head = node.get("substitutionGroup")
            if head:
                prefix, _, local = head.rpartition(":")
                entry += ">" + _clark(node.nsmap.get(prefix or None) or "", local)
            shadowed.append(entry)
        global_attributes = {
            _clark(namespace, name): _value(self._attribute_type(node))
            for (namespace, name), node in sorted(self.schema.global_attributes.items())
        }
        unread = sorted(self.schema.imports - self.schema.read - {_XML_NS})
        annotations = {}
        same = [version for version, folder in self.flavor.versions if self._same(version, folder)]
        if same:
            annotations["versions"] = " ".join(same)
        simple_types: dict[str, Any] = {}
        while self.named - set(simple_types):
            for name in sorted(self.named - set(simple_types)):
                simple_types[name] = self._enumerated(
                    self._stype(self.schema.simple_types[name]), _class_name(name)
                )
        if simple_types:
            annotations["simple_types"] = _text(
                {_class_name(name): value for name, value in simple_types.items()}
            )
        if shadowed:
            annotations["shadowed"] = " ".join(sorted(shadowed))
        if global_attributes:
            annotations["attributes"] = _text(global_attributes)
        if unread:
            annotations["unread"] = " ".join(unread)
        return annotations

    def build(self) -> Model:
        """Return the flavor's model."""
        classes = {
            _class_name(name): self._class(name, node) for name, node in self.schema.types.items()
        }
        if DOCUMENT in classes:
            raise ValueError(f"{self.name}: a type is named {DOCUMENT}")
        classes[DOCUMENT] = self._document()
        clashes = (set(classes) & set(self.enums)) | (
            (set(classes) | set(self.enums)) & _LINKML_TYPES
        )
        if clashes:
            raise ValueError(f"{self.name}: names used twice: {sorted(clashes)}")
        manifest = json.loads((SCHEMAS_DIR / "manifest.json").read_text(encoding="utf-8"))
        uri = f"https://w3id.org/ddigraph/model/{self.name}"
        return Model(
            id=uri,
            name=self.name,
            prefixes={"linkml": "https://w3id.org/linkml/", self.name: f"{uri}/"},
            default_prefix=self.name,
            default_range="string",
            imports=["linkml:types"],
            version=manifest[self.flavor.family]["version"],
            classes=dict(sorted(classes.items())),
            enums=dict(sorted(self.enums.items())),
        )


def build_model(name: str) -> Model:
    """Return one flavor's model, built from its XSDs (and ontology).

    Args:
        name: A key of :data:`FLAVORS`.

    Returns:
        The model.
    """
    return _Builder(name, FLAVORS[name]).build()


def main(argv: list[str] | None = None) -> int:
    """Write the model files, or check that they are current."""
    parser = argparse.ArgumentParser(description="Build the metamodel from the bundled XSDs.")
    parser.add_argument(
        "--check", action="store_true", help="Exit 1 if a model file would change; write nothing."
    )
    args = parser.parse_args(argv)
    stale: list[str] = []
    for name in (*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS):
        target = MODEL_DIR / f"{name}.yaml"
        text = dump_model(build_model(name))
        relative = (
            target.relative_to(REPO_ROOT) if target.is_relative_to(REPO_ROOT) else target
        ).as_posix()
        if target.exists() and target.read_text(encoding="utf-8") == text:
            print(f"{relative} already up to date ({len(text.encode()):,} bytes)")
            continue
        stale.append(relative)
        if args.check:
            print(f"DRIFT: {relative} would change", file=sys.stderr)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {relative} ({len(text.encode()):,} bytes)")
    return 1 if args.check and stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
