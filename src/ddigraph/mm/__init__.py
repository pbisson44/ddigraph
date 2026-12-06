"""The model hub: the one model every generated artefact comes from.

It holds the mapping spec, the TOML files in ``overlay/``, one per flavor. Per label the
spec holds the identity rule, the properties the lenses own (with type and
cardinality) and the indexes; it also holds every relationship type with
its end labels. :func:`load_spec` reads and checks it, and
``scripts/generate_schema_definitions.py`` generates the schema tables, the
per-label Cypher and the DDL from it. The model itself, in ``model/``, is
derived from the official DDI and CDI artefacts.
"""

from ddigraph.mm.spec import Label, Property, Relationship, Spec, SpecError, load_spec

__all__ = ["Label", "Property", "Relationship", "Spec", "SpecError", "load_spec"]
