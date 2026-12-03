"""Print ddigraph's quality metrics as a Markdown table.

Usage:
    python scripts/quality_report.py                 # everything it can measure here
    python scripts/quality_report.py --tests         # also collect the test suite
    python scripts/quality_report.py --mutation-only # only mutmut's scores

It reads what other steps leave behind and measures the rest:

- **Coverage**: line and branch rates from ``coverage.xml`` (``pytest --cov
  --cov-report=xml``); skipped when there is none.
- **Complexity**: the functions over a cyclomatic complexity of 10 and of 15,
  counting the ones marked ``noqa: C901`` (``ruff --select C901 --ignore-noqa``).
- **Public API**: the public modules and the names their ``__all__`` lists.
- **XSD coverage**: ``scripts/xsd_coverage.py --json``.
- **Mutation**: each module's score from mutmut's ``mutants/**/*.meta``; skipped
  when mutmut has not run. A mutant a test kills, that times out or that the
  type checker catches counts as detected.
- **Tests**: with ``--tests``, the number pytest collects.

CI's Linux 3.12 job writes the table to its run summary
(docs/en/project/quality.md lists every threshold).
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "ddigraph"

#: mutmut's exit codes (mutmut.stats.status_by_exit_code), as detected or not.
_DETECTED = {1, 3, 24, -24, 36, 37, 152}
_SURVIVED = {0}
_UNTESTED = {5, 33}


def coverage(path: Path) -> list[tuple[str, str]]:
    """Return the line and branch coverage that ``coverage.xml`` reports."""
    if not path.is_file():
        return [("Coverage", f"not measured (no {path.name}; run pytest --cov)")]
    root = ET.parse(path).getroot()  # coverage.py's own output, not user input
    line = float(root.get("line-rate", 0)) * 100
    branch = float(root.get("branch-rate", 0)) * 100
    return [("Line coverage", f"{line:.2f}%"), ("Branch coverage", f"{branch:.2f}%")]


def complexity() -> list[tuple[str, str]]:
    """Return how many functions in ``src/ddigraph`` pass complexity 10 and 15."""
    rows = []
    for limit in (10, 15):
        done = subprocess.run(
            [sys.executable, "-m", "ruff", "check", str(SRC), "--select", "C901",
             "--config", f"lint.mccabe.max-complexity={limit}", "--ignore-noqa",
             "--no-cache", "--output-format", "json", "--exit-zero"],
            capture_output=True, text=True, check=True, cwd=ROOT,
        )  # fmt: skip
        over = [item for item in json.loads(done.stdout) if "_generated" not in item["filename"]]
        rows.append((f"Functions over complexity {limit}", str(len(over))))
    return rows


def public_api() -> list[tuple[str, str]]:
    """Return the number of public modules, and of the names their ``__all__`` lists."""
    modules = names = 0
    for path in SRC.rglob("*.py"):
        parts = path.relative_to(SRC).with_suffix("").parts
        if path.name == "__main__.py" or any(
            part.startswith("_") and part != "__init__" for part in parts
        ):
            continue
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            target = node.targets[0] if isinstance(node, ast.Assign) else None
            if isinstance(node, ast.AnnAssign):
                target = node.target
            value = getattr(node, "value", None)
            if isinstance(target, ast.Name) and target.id == "__all__" and value is not None:
                modules += 1
                names += len(ast.literal_eval(value))
    return [("Public modules", str(modules)), ("Public names (in `__all__`)", str(names))]


def xsd() -> list[tuple[str, str]]:
    """Return the XSD coverage of each flavor."""
    done = subprocess.run(
        [sys.executable, "scripts/xsd_coverage.py", "--json"],
        capture_output=True, text=True, check=True, cwd=ROOT,
    )  # fmt: skip
    report = json.loads(done.stdout)
    return [
        (
            f"XSD coverage, {flavor.replace('_', '-').upper()}",
            f"{entry['covered_count']}/{entry['target_count']} ({entry['coverage_pct']:.0f}%)",
        )
        for flavor, entry in report.items()
    ]


def mutation(folder: Path) -> list[tuple[str, str]]:
    """Return each mutated module's score, from mutmut's ``.meta`` files."""
    metas = sorted(folder.rglob("*.py.meta")) if folder.is_dir() else []
    if not metas:
        return [("Mutation score", "not measured (run make mutation)")]
    rows = []
    totals: dict[str, int] = defaultdict(int)
    for meta in metas:
        codes = json.loads(meta.read_text(encoding="utf-8"))["exit_code_by_key"].values()
        detected = sum(code in _DETECTED for code in codes)
        survived = sum(code in _SURVIVED for code in codes)
        untested = sum(code in _UNTESTED for code in codes)
        checked = detected + survived + untested
        if not checked:
            continue
        totals["detected"] += detected
        totals["checked"] += checked
        module = meta.relative_to(folder).as_posix().removeprefix("src/").removesuffix(".py.meta")
        rows.append(
            (
                f"Mutation score, `{module.replace('/', '.')}`",
                f"{detected / checked:.1%} ({detected}/{checked}; {survived} survived)",
            )
        )
    if totals["checked"]:
        score = totals["detected"] / totals["checked"]
        rows.insert(0, ("Mutation score, all", f"{score:.1%}"))
    return rows


def tests() -> list[tuple[str, str]]:
    """Return how many tests pytest collects with the default options."""
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
        capture_output=True, text=True, check=False, cwd=ROOT,
    )  # fmt: skip
    # With the project's -q, a quiet collection prints "path: count" per file.
    counts = [
        int(line.rsplit(": ", 1)[1])
        for line in done.stdout.splitlines()
        if line.startswith("tests/") and line.rsplit(": ", 1)[-1].isdigit()
    ]
    return [("Tests collected", str(sum(counts)) if counts else "unknown")]


def table(rows: list[tuple[str, str]]) -> str:
    """Return ``rows`` as a two-column Markdown table."""
    lines = ["| Metric | Value |", "| --- | --- |"]
    lines += [f"| {name} | {value} |" for name, value in rows]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    """Print the table for the options in ``argv``."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--coverage", type=Path, default=ROOT / "coverage.xml")
    parser.add_argument("--mutants", type=Path, default=ROOT / "mutants")
    parser.add_argument("--tests", action="store_true", help="also collect the test suite")
    parser.add_argument("--mutation-only", action="store_true", help="only mutmut's scores")
    args = parser.parse_args(argv)

    if args.mutation_only:
        rows = mutation(args.mutants)
    else:
        rows = coverage(args.coverage) + complexity() + public_api() + xsd()
        rows += mutation(args.mutants)
        if args.tests:
            rows += tests()
    print("## Quality metrics\n")
    print(table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
