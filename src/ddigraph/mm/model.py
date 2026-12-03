"""The metamodel: what the official DDI models hold, in a LinkML subset.

``scripts/build_metamodel.py`` reads the bundled XSDs (and the CDI OWL) and
writes one YAML file per flavor into ``ddigraph/mm/model/``. The mapping spec
(``mm/overlay/*.toml``) maps from this model onto the graph: labels, owned
properties and identity. The code generator and ``scripts/xsd_coverage.py``
read the model, so the XSDs are walked in one place only.

The YAML is a subset of LinkML 1.x, so ``linkml-lint``, ``gen-shacl`` and
``gen-owl`` can read it (``scripts/check_metamodel.py``):

* a class has ``is_a``, ``abstract``, ``tree_root``, ``description``,
  ``class_uri``, ``attributes`` and ``annotations``;
* an attribute has ``range``, ``required``, ``multivalued``, ``description``
  and ``annotations``;
* an enum has ``permissible_values``.

A class is an XSD complex type (a DDI-CDI type loses its ``XsdType`` suffix,
so it has its OWL class's name), with ``is_a`` its base type. Its attributes
are its own child elements and XML attributes (not one a restriction
prohibits); a range is a class, an enum (an XSD simple type that lists its
values) or a LinkML type. An XML attribute named like a child element of the
same class is ``<name>_attribute`` (only Codebook's ``var/@qstn``). One more
class, ``Document``, is the tree_root: its attributes are the global
elements, as any of them may be a document's root. When two files declare the
same name, the first in sorted order wins; a reference to a global element
is still resolved by its namespace, so a slot has the type of the element
the XSD names.

ddigraph's own facts go in ``annotations``, as text. For a class:

* ``element``: the global elements of this type, space-separated;
* ``namespace``: the target namespace of the file that declares it;
* ``kind``: ``maintainable``, ``versionable`` or ``identifiable`` for
  DDI-L (the type extends ``MaintainableType``, ``VersionableType`` or
  ``IdentifiableType``), ``entity`` for a CDI class of the ontology,
  ``element`` for a Codebook type that carries the ``GLOBALS`` attributes
  (itself or through the type it extends);
* ``derivation``: ``restriction`` when the type restricts its base, so it
  declares all its child elements itself.

For an attribute: ``xml`` (``element`` or ``attribute``); ``global``
(``"true"`` when the child element is a global element, an XSD ``ref``, so
the members of its substitution group may stand in for it; a local element
has none, even when a global element has its name); and ``reference``
(``"true"`` when the slot holds a reference to another object: a
``ReferenceType`` of DDI-L 3, or of DDI-L 4 when it may point to any item,
whose range is ``ReferenceType``; a DDI-L 4 reference to given classes or a
CDI association, whose range is the class referred to; or an ``IDREF``). An
attribute of ``Document`` also says the element's ``namespace``, whether it
is ``abstract``, and the head of the substitution group it is in
(``substitutes``): the nearest head the model has, as a head of another
namespace than the element the model keeps under that name is skipped.

Reading YAML needs PyYAML, a dev dependency. Only the build scripts and the
tests read the model; the runtime reads the tables generated from it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import msgspec

__all__ = [
    "EXPERIMENTAL_MODEL_FLAVORS",
    "MODEL_DIR",
    "MODEL_FLAVORS",
    "Attribute",
    "Enum",
    "Model",
    "ModelClass",
    "PermissibleValue",
    "dump_model",
    "load_model",
    "model_hash",
]

MODEL_DIR = Path(__file__).resolve().parent / "model"
"""The folder that holds one ``<flavor>.yaml`` per flavor."""

MODEL_FLAVORS = ("codebook", "lifecycle", "cdi")
"""The stable flavors whose model the build writes, in a fixed order."""

EXPERIMENTAL_MODEL_FLAVORS = ("lifecycle4", "cdi11")
"""The experimental flavors (DDI-Lifecycle 4.0, DDI-CDI 1.1) whose model the build writes too."""


class Attribute(msgspec.Struct, frozen=True, forbid_unknown_fields=True, omit_defaults=True):
    """A slot of a class: a child element or an XML attribute."""

    range: str = "string"
    required: bool = False
    multivalued: bool = False
    description: str | None = None
    annotations: dict[str, str] = {}


class ModelClass(msgspec.Struct, frozen=True, forbid_unknown_fields=True, omit_defaults=True):
    """A class of the official model: an XSD complex type or a CDI OWL class."""

    is_a: str | None = None
    abstract: bool = False
    tree_root: bool = False
    description: str | None = None
    class_uri: str | None = None
    attributes: dict[str, Attribute] = {}
    annotations: dict[str, str] = {}


class PermissibleValue(msgspec.Struct, frozen=True, forbid_unknown_fields=True, omit_defaults=True):
    """One value of an enum."""

    description: str | None = None


class Enum(msgspec.Struct, frozen=True, forbid_unknown_fields=True, omit_defaults=True):
    """An XSD simple type restricted to a list of values."""

    description: str | None = None
    permissible_values: dict[str, PermissibleValue] = {}


class Model(msgspec.Struct, frozen=True, forbid_unknown_fields=True, omit_defaults=True):
    """One flavor's model, as LinkML reads it."""

    id: str
    name: str
    prefixes: dict[str, str]
    default_prefix: str
    default_range: str
    imports: list[str]
    description: str | None = None
    version: str | None = None
    classes: dict[str, ModelClass] = {}
    enums: dict[str, Enum] = {}


def load_model(flavor: str, *, model_dir: Path | None = None) -> Model:
    """Read one flavor's model.

    Args:
        flavor: A name in ``MODEL_FLAVORS`` (or an experimental flavor's).
        model_dir: The folder to read from; ``MODEL_DIR`` by default.

    Returns:
        The model.

    Raises:
        FileNotFoundError: If the flavor has no model file.
        msgspec.ValidationError: If the file is not this LinkML subset.
    """
    path = (model_dir or MODEL_DIR) / f"{flavor}.yaml"
    return msgspec.yaml.decode(path.read_bytes(), type=Model)


def dump_model(model: Model) -> str:
    """Return a model as YAML text, the same bytes for the same model.

    The builder sorts classes, attributes, enums and values by name before it
    calls this, so the text depends on the model only.
    """
    return msgspec.yaml.encode(model).decode("utf-8")


def model_hash(*, model_dir: Path | None = None) -> str:
    """Return the SHA-256 of every model file, stable flavors first, as hex.

    The generator writes it into the generated tables as ``MODEL_HASH``, and
    each store manifest records it, so a store says which model wrote it.
    The experimental flavors' files count too, since tables are generated
    from them as well.
    """
    digest = hashlib.sha256()
    for flavor in (*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS):
        data = ((model_dir or MODEL_DIR) / f"{flavor}.yaml").read_bytes()
        digest.update(f"{flavor}\n{len(data)}\n".encode())
        digest.update(data)
    return digest.hexdigest()
