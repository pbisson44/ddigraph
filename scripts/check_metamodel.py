"""Cross-check the metamodel, ``src/ddigraph/mm/model/<flavor>.yaml``, with LinkML's own tools.

ddigraph reads the model with its own loader (:mod:`ddigraph.mm.model`), so
this asks LinkML whether the files are the LinkML they claim to be. For each
of the five model files it runs, through ``uvx`` and a pinned LinkML:

* ``linkml-lint``, with the rules the model breaks by design turned off
  (:data:`LINT_CONFIG`); a warning of any other rule fails the check;
* ``gen-yaml``, ``gen-shacl`` and ``gen-owl``, whose output it drops: each
  must read the model and finish without an error.

It needs uv and the network (``uvx`` installs LinkML the first time), so it
is run by hand or with ``make check-metamodel``, not as a test. It takes a few minutes.

Usage::

    python scripts/check_metamodel.py

Exit codes:
  0 - every command passed
  1 - a command failed; its output is printed
  2 - ``uvx`` is not on PATH
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ddigraph.mm.model import EXPERIMENTAL_MODEL_FLAVORS, MODEL_DIR, MODEL_FLAVORS

#: The LinkML release ``uvx`` runs.
LINKML = "linkml==1.12.1"

#: The generators each model file must pass.
GENERATORS = ("gen-yaml", "gen-shacl", "gen-owl")

#: The ``linkml-lint`` configuration: LinkML's recommended rules, less three the
#: model breaks by design.
LINT_CONFIG = """\
extends: recommended
rules:
  # The XSDs describe few of their types and elements, so most have no description.
  recommended:
    level: disabled
  # Names are the XSDs' own: Code_denotes_Category, camelCase slots.
  standard_naming:
    level: disabled
  # The prefix lifecycle is the model's own, not the registered lifecycle vocabulary.
  canonical_prefixes:
    level: disabled
"""

#: How much of a failed command's output to print, from its end.
_SHOWN = 4000


def commands(uvx: str, config: Path, model_dir: Path = MODEL_DIR) -> list[list[str]]:
    """Return every command the check runs, in order: the lint, then the generators, per file.

    Args:
        uvx: The ``uvx`` executable.
        config: The ``linkml-lint`` configuration file.
        model_dir: The folder of the model files.

    Returns:
        The commands, as argument lists.
    """
    found: list[list[str]] = []
    for flavor in (*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS):
        model = str(model_dir / f"{flavor}.yaml")
        found.append([uvx, "--from", LINKML, "linkml-lint", "--config", str(config), model])
        found.extend([uvx, "--from", LINKML, tool, model] for tool in GENERATORS)
    return found


def main(argv: list[str] | None = None) -> int:
    """Run every command, print one line for each, and return the exit code."""
    parser = argparse.ArgumentParser(
        description="Cross-check the metamodel with LinkML's linter and generators (uvx)."
    )
    parser.parse_args(argv)
    uvx = shutil.which("uvx")
    if uvx is None:
        print("error: uvx is not on PATH; install uv (https://docs.astral.sh/uv/)", file=sys.stderr)
        return 2
    failed = 0
    with tempfile.TemporaryDirectory() as folder:
        config = Path(folder) / "linkml-lint.yaml"
        config.write_text(LINT_CONFIG, encoding="utf-8")
        todo = commands(uvx, config)
        for command in todo:
            result = subprocess.run(
                command, capture_output=True, encoding="utf-8", errors="replace", check=False
            )
            shown = f"{command[3]} {Path(command[-1]).name}"
            if result.returncode == 0:
                print(f"ok      {shown}")
                continue
            failed += 1
            print(f"FAILED  {shown} (exit {result.returncode})")
            print((result.stdout + result.stderr)[-_SHOWN:])
    print(f"{len(todo) - failed} of {len(todo)} commands passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
