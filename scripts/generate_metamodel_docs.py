"""Write the table of the metamodel reference page, ``docs/{en,fr}/reference/metamodel.md``.

The table gives, for each model file of ``src/ddigraph/mm/model/``, its
standard and version, how many classes and enums it holds, how many of the
classes are identifiable, and its size. It goes between the two markers
:data:`START` and :data:`END` of each page; the rest of the page is prose.

A class is identifiable when its objects carry an identity ddigraph reads:
a DDI-Lifecycle maintainable, versionable or identifiable, a Codebook type
with the ``GLOBALS`` attributes (``kind`` in the model), or a DDI-CDI class
with an ``identifier``, its own or one it inherits.

Usage::

    python scripts/generate_metamodel_docs.py           # write the tables
    python scripts/generate_metamodel_docs.py --check   # exit 1 if a page would change

Exit codes:
  0 - the pages were written (or, with ``--check``, are current)
  1 - ``--check`` found a page that would change
"""

from __future__ import annotations

import argparse
import sys
from functools import cache
from pathlib import Path

from ddigraph.mm.model import (
    EXPERIMENTAL_MODEL_FLAVORS,
    MODEL_DIR,
    MODEL_FLAVORS,
    Model,
    load_model,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

#: The page of each language.
PAGES = {
    "en": REPO_ROOT / "docs" / "en" / "reference" / "metamodel.md",
    "fr": REPO_ROOT / "docs" / "fr" / "reference" / "metamodel.md",
}

#: The markers the table goes between.
START = "<!-- metamodel-table:start -->"
END = "<!-- metamodel-table:end -->"

#: The standard each flavor's model describes.
STANDARDS = {
    "codebook": "DDI-Codebook",
    "lifecycle": "DDI-Lifecycle",
    "cdi": "DDI-CDI",
    "lifecycle4": "DDI-Lifecycle",
    "cdi11": "DDI-CDI",
}

#: The table's header, and how an experimental flavor is marked, per language.
_HEADERS = {
    "en": ("Flavor", "Standard", "Version", "Classes", "Enums", "Identifiable classes", "Size"),
    "fr": (
        "Variante",
        "Standard",
        "Version",
        "Classes",
        "Énumérations",
        "Classes identifiables",
        "Taille",
    ),
}
_EXPERIMENTAL = {"en": "experimental", "fr": "expérimentale"}
_KB = {"en": "KB", "fr": "Ko"}

#: The ``kind`` annotations of an identifiable DDI-Lifecycle class or Codebook type.
_KINDS = frozenset({"maintainable", "versionable", "identifiable", "element"})


def identifiable(model: Model) -> int:
    """Return how many classes of a model are identifiable (see the module docstring)."""

    def has_identifier(name: str) -> bool:
        while name in model.classes:
            if "identifier" in model.classes[name].attributes:
                return True
            name = model.classes[name].is_a or ""
        return False

    return sum(
        1
        for name, cls in model.classes.items()
        if not cls.tree_root and (cls.annotations.get("kind") in _KINDS or has_identifier(name))
    )


def table(language: str, model_dir: Path = MODEL_DIR) -> str:
    """Return the table of one language, as Markdown.

    Args:
        language: ``en`` or ``fr``.
        model_dir: The folder of the model files.

    Returns:
        The table's lines, a header and a row per model file, each ending in a newline.
    """
    header = _HEADERS[language]
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for flavor, *counts, size in _facts(model_dir):
        name = f"`{flavor}`"
        if flavor in EXPERIMENTAL_MODEL_FLAVORS:
            name += f" ({_EXPERIMENTAL[language]})"
        cells = [name, STANDARDS[flavor], *counts, f"{size} {_KB[language]}"]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


@cache
def _facts(model_dir: Path) -> tuple[tuple[str, ...], ...]:
    """Read each model file once: its flavor, version, counts and size in KB, as text."""
    facts = []
    for flavor in (*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS):
        model = load_model(flavor, model_dir=model_dir)
        size = round((model_dir / f"{flavor}.yaml").stat().st_size / 1024)
        counts = (len(model.classes), len(model.enums), identifiable(model))
        facts.append((flavor, str(model.version), *map(str, counts), str(size)))
    return tuple(facts)


def render(page: str, language: str, model_dir: Path = MODEL_DIR) -> str:
    """Return a page with its table between the markers replaced.

    Raises:
        ValueError: If the page lacks a marker, or has them out of order.
    """
    start, end = page.find(START), page.find(END)
    if start < 0 or end < start:
        raise ValueError(f"the page needs {START} and then {END}, each on a line of its own")
    head = page[: start + len(START)]
    return f"{head}\n\n{table(language, model_dir)}\n{page[end:]}"


def main(argv: list[str] | None = None) -> int:
    """Write the tables, or check that they are current."""
    parser = argparse.ArgumentParser(description="Write the metamodel reference page's table.")
    parser.add_argument(
        "--check", action="store_true", help="Exit 1 if a page would change; write nothing."
    )
    args = parser.parse_args(argv)
    stale = False
    for language, path in PAGES.items():
        page = path.read_text(encoding="utf-8")
        rendered = render(page, language)
        relative = path.relative_to(REPO_ROOT).as_posix()
        if rendered == page:
            print(f"{relative} already up to date")
        elif args.check:
            stale = True
            print(f"DRIFT: {relative} would change; run scripts/generate_metamodel_docs.py")
        else:
            path.write_text(rendered, encoding="utf-8", newline="\n")
            print(f"wrote {relative}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
