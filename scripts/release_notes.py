"""Write a release's notes: its CHANGELOG section, cut to fit a GitHub release.

Usage:
    python scripts/release_notes.py VERSION REPOSITORY > release-notes.md

``REPOSITORY`` is ``owner/name``, for the link to the full notes. The
section runs from the ``## VERSION`` heading up to the next ``## `` version
heading. GitHub refuses a release body over 125,000 characters, and the
0.6.0 section alone is over 110,000, so a longer section is cut at a
paragraph and ends with a link to the whole CHANGELOG at the release's tag.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

#: GitHub's limit on a release body, in characters.
LIMIT = 125_000

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"

#: The line that starts the next version's section.
_NEXT_VERSION = re.compile(r"^## [0-9]", re.MULTILINE)


def section(changelog: str, version: str) -> str:
    """Return the body of ``version``'s section, without its heading, or ``""``."""
    heading = re.search(rf"^## {re.escape(version)}(?=[ \t]|$).*$", changelog, re.MULTILINE)
    if heading is None:
        return ""
    rest = changelog[heading.end() :]
    following = _NEXT_VERSION.search(rest)
    return (rest[: following.start()] if following else rest).strip("\n")


def notes(changelog: str, version: str, repository: str, limit: int = LIMIT) -> str:
    """Return the release notes for ``version``, at most ``limit`` characters long."""
    body = section(changelog, version)
    if not body:
        return "See CHANGELOG.md for details.\n"
    if len(body) + 1 <= limit:
        return body + "\n"
    footer = (
        "\n\n---\n\nThese notes are cut to fit a GitHub release. The full notes are in "
        f"[CHANGELOG.md](https://github.com/{repository}/blob/v{version}/CHANGELOG.md).\n"
    )
    room = limit - len(footer)
    cut = body.rfind("\n\n", 0, room)
    return body[: cut if cut > 0 else room].rstrip() + footer


def main(argv: list[str]) -> int:
    """Print the notes for ``argv[0]`` (the version) of ``argv[1]`` (the repository)."""
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    version, repository = argv
    text = notes(CHANGELOG.read_text(encoding="utf-8"), version, repository)
    if text.startswith("See CHANGELOG.md"):
        print(f"No CHANGELOG section for {version}; releasing without notes.", file=sys.stderr)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
