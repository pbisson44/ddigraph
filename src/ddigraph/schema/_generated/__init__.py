"""Tables generated from the metamodel and the mapping spec.

This package holds the output of ``scripts/generate_schema_definitions.py``:
``cdi``, ``lifecycle`` and ``codebook`` from the metamodel, which
``scripts/build_metamodel.py`` builds from the XSDs in ``schemas/``, and
``model`` from the mapping spec (``src/ddigraph/mm/overlay/*.toml``). Do not
edit these modules by hand: change the XSDs, the spec or the scripts, and
run them again.

This package is private: nothing outside ``ddigraph`` should import it.
"""

__all__: list[str] = []
