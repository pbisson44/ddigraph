"""Check that a source distribution holds the files a build from it needs.

Usage:
    python scripts/check_sdist.py dist/          # the one ``*.tar.gz`` in dist/
    python scripts/check_sdist.py path/to/ddigraph-0.6.0.tar.gz

CI builds the sdist with ``python -m build --sdist`` and runs this on it;
``scripts/ci_local.sh`` does the same.
"""

from __future__ import annotations

import sys
import tarfile
from pathlib import Path

#: The files every sdist must hold, as path suffixes inside the archive.
REQUIRED = (
    "src/ddigraph/__init__.py",
    "src/ddigraph/cli.py",
    "src/ddigraph/config.py",
    "src/ddigraph/ir/__init__.py",
    "LICENSE",
    "NOTICE",
    "schemas/license.txt",
)


def missing_files(archive: Path) -> list[str]:
    """Return the :data:`REQUIRED` suffixes that no file in ``archive`` ends with."""
    with tarfile.open(archive, "r:gz") as sdist:
        names = sdist.getnames()
    return [suffix for suffix in REQUIRED if not any(name.endswith(suffix) for name in names)]


def main(argv: list[str]) -> int:
    """Check the sdist that ``argv[0]`` names, or the one in that folder."""
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    target = Path(argv[0])
    archives = sorted(target.glob("*.tar.gz")) if target.is_dir() else [target]
    if len(archives) != 1 or not archives[0].is_file():
        print(f"expected one sdist in {target}, found {len(archives)}", file=sys.stderr)
        return 1
    missing = missing_files(archives[0])
    if missing:
        print(f"{archives[0].name} lacks: {', '.join(missing)}", file=sys.stderr)
        return 1
    print(f"{archives[0].name}: all {len(REQUIRED)} required files present")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
