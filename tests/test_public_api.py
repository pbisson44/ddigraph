"""Naming-convention guard: enforce public/private boundary across the package.

Step H.1 of the simplification plan promises that ``ddigraph``'s public
surface is unambiguous: every public module declares ``__all__``, no name
in any ``__all__`` starts with ``_``, and no private module (``_*.py``)
is referenced from documentation or demo code. These tests pin those
invariants so a future refactor cannot silently expand the public surface.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src" / "ddigraph"


def _iter_public_modules() -> list[str]:
    """Return importable dotted names for every public ``ddigraph`` module.

    A module is "public" when no path segment starts with ``_`` (other than
    ``__init__.py``). ``__pycache__`` directories are skipped.
    """
    public: list[str] = []
    for path in sorted(_SRC.rglob("*.py")):
        rel = path.relative_to(_SRC.parent)
        parts = rel.parts
        if any(part.startswith("__pycache__") for part in parts):
            continue
        if any(
            part.startswith("_") and part != "__init__.py" and not part.startswith("__")
            for part in parts
        ):
            continue
        # Trim trailing ``__init__.py`` to recover the package import path.
        if parts[-1] == "__init__.py":
            mod = ".".join(parts[:-1])
        else:
            mod = ".".join((*parts[:-1], parts[-1].removesuffix(".py")))
        public.append(mod)
    return public


@pytest.mark.parametrize("module_name", _iter_public_modules())
def test_public_module_declares_dunder_all(module_name: str) -> None:
    """Every public module must declare ``__all__``.

    Implicit module surfaces (no ``__all__``) make every imported name
    public by accident. Naming the surface keeps refactors honest.
    """
    module = importlib.import_module(module_name)
    assert hasattr(module, "__all__"), (
        f"public module {module_name!r} is missing an ``__all__`` declaration"
    )
    assert isinstance(module.__all__, (list, tuple)), (
        f"{module_name}.__all__ must be a list or tuple, got {type(module.__all__).__name__}"
    )


@pytest.mark.parametrize("module_name", _iter_public_modules())
def test_no_private_names_in_dunder_all(module_name: str) -> None:
    """Items in ``__all__`` may not start with ``_``.

    A leading underscore signals "internal"; exporting it via ``__all__``
    contradicts that convention.
    """
    module = importlib.import_module(module_name)
    # Dunder names (e.g. ``__version__``) are intentionally exposed and
    # convey package metadata; only single-underscore private names are
    # disallowed in ``__all__``.
    private = [
        name for name in module.__all__ if name.startswith("_") and not name.startswith("__")
    ]
    assert not private, f"{module_name}.__all__ exports private name(s): {private}"


@pytest.mark.parametrize("module_name", _iter_public_modules())
def test_every_name_in_dunder_all_exists(module_name: str) -> None:
    """A stale ``__all__`` entry makes ``from module import *`` raise."""
    module = importlib.import_module(module_name)
    missing = [name for name in module.__all__ if not hasattr(module, name)]
    assert not missing, f"{module_name}.__all__ names what it does not define: {missing}"


def test_no_exported_name_shadows_a_submodule() -> None:
    """A re-exported function must not share a name with a submodule.

    ``from ddigraph.x import x`` rebinds ``ddigraph.x`` from the module to
    the function, so ``import ddigraph.x`` then ``ddigraph.x.helper(...)``
    raises ``AttributeError`` for anything else in that module. It nearly
    happened to ``preview``, which is why the module is ``previewer`` --
    matching ``exporter`` / ``export``, the same pairing one level up.
    """
    import ddigraph

    submodules = {
        path.stem
        for path in _SRC.iterdir()
        if path.suffix == ".py" and not path.stem.startswith("_")
    } | {path.name for path in _SRC.iterdir() if path.is_dir() and not path.name.startswith("_")}

    clashes = sorted(submodules & set(ddigraph.__all__))

    assert not clashes, (
        f"ddigraph.__all__ exports name(s) that also name a submodule: {clashes}. "
        "The export shadows the module, so ``import ddigraph.<name>`` stops "
        "reaching anything else the module defines."
    )


def test_private_modules_are_not_referenced_from_docs_or_demos() -> None:
    """User-facing documentation and demos must not import private modules.

    ``ddigraph.schema._generated`` is the internal seam between the
    generator and the runtime; external code (docs examples, demo scripts)
    should use the public API (``ddigraph``, ``ddigraph.ir``,
    ``ddigraph.lens``, ``ddigraph.mm``) instead.

    The ``docs/<lang>/project/`` subtree is exempt: those are
    maintainer-facing design / contributor documents (e.g.
    ``contributing.md``) whose whole purpose is to describe the private
    internals by name. The guard targets *user-facing* guides
    (getting-started, user-guide, backends, advanced) where naming a
    private module would mislead an end user into importing it.
    """
    forbidden_substrings = ("ddigraph.schema._generated",)
    offenders: list[str] = []
    for tree in (_REPO_ROOT / "docs", _REPO_ROOT / "demo"):
        if not tree.exists():
            continue
        for path in tree.rglob("*"):
            if not path.is_file() or path.suffix not in (".py", ".md"):
                continue
            # Maintainer/project docs may discuss internals by name.
            if "project" in path.relative_to(_REPO_ROOT).parts:
                continue
            text = path.read_text(errors="ignore")
            for needle in forbidden_substrings:
                if needle in text:
                    offenders.append(f"{path.relative_to(_REPO_ROOT)}: imports {needle}")
    assert not offenders, "docs/demo reference private modules: " + "; ".join(offenders)


def test_top_level_dunder_all_includes_crud_surface() -> None:
    """``ddigraph.__all__`` must keep exposing the CRUD API entry points."""
    import ddigraph

    crud = {"load", "aload", "detect", "bootstrap", "abootstrap", "LoadResult"}
    missing = crud - set(ddigraph.__all__)
    assert not missing, f"top-level __all__ dropped CRUD entry points: {missing}"


def test_detect_ddi_format_is_the_ir_one() -> None:
    """``ddigraph.detect_ddi_format`` is the one :func:`ddigraph.ir.parse` uses."""
    import ddigraph
    from ddigraph.ir import detect

    assert "detect_ddi_format" in ddigraph.__all__
    assert ddigraph.detect_ddi_format is detect.detect_ddi_format


def test_the_0_5_parser_names_are_gone() -> None:
    """0.6.0 removed the old parsers and tables, and the power-user names they gave."""
    import ddigraph

    removed = {
        "CDIBatch",
        "CDIBatchStream",
        "DDIBatch",
        "DDIFragmentParser",
        "DDISchema",
        "Fragment",
        "FragmentReference",
        "is_cdi_format",
        "parse_cdi_batches",
        "parse_ddi_batches",
    }
    assert removed.isdisjoint(ddigraph.__all__)
    assert [name for name in sorted(removed) if hasattr(ddigraph, name)] == []
