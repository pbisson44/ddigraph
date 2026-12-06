"""ddigraph's public API is what each public module lists in ``__all__``.

The rule (docs/en/project/quality.md):

- A module whose path has no part starting with ``_`` is public. It lists
  its public names in ``__all__``, and every class or function it defines
  without a leading ``_`` is one of them.
- A name with a leading ``_`` is internal to the ``ddigraph`` package
  (PEP 8's "internal use"). Modules of the package may share it; nothing
  outside may import it. Ruff's ``PLC2701`` enforces that, with tests and
  the schema generators exempt (``pyproject.toml``).
- A module whose name starts with ``_`` (``ir/_rust.py``) is internal as a
  whole, so the names in it need no underscore.

Constants (``UPPER_CASE``), type aliases and a module's ``logger`` are not
checked: a constant or alias in ``__all__`` is optional.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
PACKAGE = SRC / "ddigraph"


def _public_modules() -> list[Path]:
    """Return every module of the package that is not internal, generated code excepted."""
    modules = []
    for path in sorted(PACKAGE.rglob("*.py")):
        parts = path.relative_to(PACKAGE).with_suffix("").parts
        if any(part.startswith("_") and part not in ("__init__", "__main__") for part in parts):
            continue
        if path.name == "__main__.py":
            continue
        modules.append(path)
    return modules


MODULES = _public_modules()


def _id(path: Path) -> str:
    return path.relative_to(SRC).as_posix()


def _all(tree: ast.Module) -> set[str] | None:
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets, expression = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, expression = [node.target], node.value
        else:
            continue
        if any(isinstance(target, ast.Name) and target.id == "__all__" for target in targets):
            value = ast.literal_eval(expression)
            assert isinstance(value, (list, tuple)), "__all__ is a literal list or tuple"
            return {str(name) for name in value}
    return None


def test_the_package_has_public_modules() -> None:
    assert {"ddigraph/__init__.py", "ddigraph/api.py", "ddigraph/cli.py"} <= {
        _id(path) for path in MODULES
    }


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_a_public_module_lists_its_public_names(path: Path) -> None:
    """Every class or function without a leading ``_`` is in ``__all__``."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    exported = _all(tree)
    assert exported is not None, f"{_id(path)} has no __all__"

    defined = [
        node.name
        for node in tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    unlisted = sorted(name for name in defined if not name.startswith("_") and name not in exported)
    assert not unlisted, (
        f"{_id(path)} defines {unlisted} without a leading _: list them in __all__, "
        "or make them internal"
    )


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_all_names_only_what_the_module_has(path: Path) -> None:
    """A name in ``__all__`` that the module neither defines nor imports breaks ``import *``."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    exported = _all(tree) or set()
    bound: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            bound.add(node.name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            bound.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            bound.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
    # A package's __init__ may list its submodules, which import makes attributes.
    if path.name == "__init__.py":
        bound.update(child.stem for child in path.parent.glob("*.py"))
        bound.update(child.name for child in path.parent.iterdir() if child.is_dir())
    missing = sorted(exported - bound)
    assert not missing, f"{_id(path)} lists {missing} in __all__ but has no such name"


def test_the_rule_sees_an_unlisted_function(tmp_path: Path) -> None:
    """The check can fail: a public function missing from ``__all__`` is reported."""
    source = "__all__ = ['listed']\n\ndef listed():\n    pass\n\ndef unlisted():\n    pass\n"
    tree = ast.parse(source)
    exported = _all(tree)
    assert exported == {"listed"}
    defined = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
    assert [name for name in defined if name not in exported] == ["unlisted"]
