"""Build the curriculum's answer-key page from its modules, in English and French.

Each module of the training curriculum (``docs/<lang>/curriculum/module-*.md``)
carries its own answers: a collapsible ``??? success`` block under each
exercise, and one nested in each quiz question. That is what a learner wants.
An instructor also wants every answer on one page, and a hand-kept copy drifts
from the modules. So the page is generated: ``answer-keys.md`` holds an
introduction, and this script writes the answers between :data:`START` and
:data:`END`.

The answers are copied without their ``<!-- runnable -->`` and
``<!-- output -->`` markers: the module's copy is the one the tests run.

The module parser here is also what ``tests/test_curriculum.py`` checks the
modules' structure with, so the page and the test read modules the same way.

Usage::

    python scripts/generate_answer_keys.py           # rewrite the pages
    python scripts/generate_answer_keys.py --check   # exit 1 if a page would change

Exit codes:
  0 - the pages were written (or, with ``--check``, are current)
  1 - ``--check`` found a page that would change
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"

#: The markers the answers go between, in ``curriculum/answer-keys.md``.
START = "<!-- answer-keys:start -->"
END = "<!-- answer-keys:end -->"

#: A module page's file name: ``module-07-first-database.md``.
MODULE_FILE = re.compile(r"^module-(?P<number>\d{2})-[a-z0-9-]+\.md$")


@dataclass(frozen=True)
class Words:
    """The fixed words of a module page, in one language."""

    title: str
    objectives: str
    prerequisites: str
    time: str
    needs: str
    new: str
    exercises: str
    exercise: str
    answer: str
    quiz: str
    check: str
    colon: str
    self_paced: str
    instructor_led: str
    none: str


#: The words each language's modules use. French puts a space before a colon.
WORDS = {
    "en": Words(
        title="Module",
        objectives="Learning objectives",
        prerequisites="**Prerequisites:**",
        time="**Time:**",
        needs="**Needs:**",
        new="**New in this module:**",
        exercises="Exercises",
        exercise="Exercise",
        answer="Answer",
        quiz="Quiz",
        check="Check yourself",
        colon=":",
        self_paced="self-paced",
        instructor_led="instructor-led",
        none="None",
    ),
    "fr": Words(
        title="Module",
        objectives="Objectifs d'apprentissage",
        prerequisites="**Prérequis :**",
        time="**Durée :**",
        needs="**Besoins :**",
        new="**Nouveau dans ce module :**",
        exercises="Exercices",
        exercise="Exercice",
        answer="Réponse",
        quiz="Quiz",
        check="Vérifiez vos acquis",
        colon=" :",
        self_paced="en autonomie",
        instructor_led="avec instructeur",
        none="Aucun",
    ),
}

#: The markers a copied answer leaves behind, with the blank line after one.
_TEST_MARKER = re.compile(
    r"^[ \t]*<!--\s*(?:runnable(?:\s*:\s*[\w-]+)?|output)\s*-->[ \t]*\n(?:[ \t]*\n)?", re.M
)


@dataclass
class Answer:
    """One exercise's or quiz question's answer."""

    label: str
    objectives: list[str]
    body: str


@dataclass
class Module:
    """What the structure test and the answer-key page need from a module page."""

    path: Path
    number: int
    title: str
    objectives: list[str] = field(default_factory=list)
    prerequisites: str = ""
    self_paced: str = ""
    instructor_led: str = ""
    needs: str = ""
    exercises: list[Answer] = field(default_factory=list)
    quiz: list[Answer] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    has_new: bool = False


def _section(text: str, heading: str) -> str:
    """Return the text under a ``## heading``, up to the next ``## `` heading."""
    match = re.search(rf"^## {re.escape(heading)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1) if match else ""


def _block_body(lines: list[str], start: int, indent: int) -> str:
    """Return the lines nested under the admonition at ``start``, unindented."""
    body: list[str] = []
    for line in lines[start + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line[indent + 4 :] if line.strip() else "")
    while body and not body[-1]:
        body.pop()
    while body and not body[0]:
        body.pop(0)
    return "\n".join(body)


def _tags(text: str) -> list[str]:
    """Return the objectives a label names, such as ``(O1, O3)``."""
    match = re.search(r"\((O\d+(?:,\s*O\d+)*)\)", text)
    return re.findall(r"O\d+", match.group(1)) if match else []


def parse_module(path: Path, lang: str) -> Module:
    """Read the parts of a module page that the structure test and the answer keys use.

    Raises:
        ValueError: If the page has no ``# Module N: Title`` heading.
    """
    words = WORDS[lang]
    text = path.read_text(encoding="utf-8")
    heading = re.search(
        rf"^# {words.title} (?P<number>\d+){re.escape(words.colon)} (?P<title>.+)$", text, re.M
    )
    if heading is None:
        raise ValueError(f"{path}: no '# {words.title} N{words.colon} Title' heading")
    module = Module(path=path, number=int(heading.group("number")), title=heading.group("title"))

    box = re.search(
        rf'^!!! info "{re.escape(words.objectives)}"\n(?P<body>(?:[ \t]+.*\n|\n)+)', text, re.M
    )
    if box:
        module.objectives = re.findall(r"^\s+- \*\*(O\d+)\.\*\*", box.group("body"), re.M)

    if prereq := re.search(rf"^{re.escape(words.prerequisites)} (.+)$", text, re.M):
        module.prerequisites = prereq.group(1).strip()
    time = re.search(
        rf"^{re.escape(words.time)} (?P<self>.+?) {re.escape(words.self_paced)} / "
        rf"(?P<led>.+?) {re.escape(words.instructor_led)}\.$",
        text,
        re.M,
    )
    if time:
        module.self_paced, module.instructor_led = time.group("self"), time.group("led")
    if needs := re.search(rf"^{re.escape(words.needs)} (.+)$", text, re.M):
        module.needs = needs.group(1).strip()
    module.has_new = re.search(rf"^{re.escape(words.new)} ", text, re.M) is not None

    exercises = _section(text, words.exercises).split("\n")
    label: str | None = None
    for index, line in enumerate(exercises):
        if found := re.match(rf"^\*\*({words.exercise} \d+[^*]*?)\.\*\*", line):
            label = found.group(1)
        elif line.startswith(f'??? success "{words.answer}"') and label is not None:
            body = _block_body(exercises, index, 0)
            module.exercises.append(Answer(label, _tags(label), body))
            label = None

    quiz = _section(text, words.quiz).split("\n")
    for index, line in enumerate(quiz):
        if found := re.match(r'^\?\?\?\+ question "(.+)"$', line):
            question = found.group(1)
            for inner in range(index + 1, len(quiz)):
                if quiz[inner].startswith(f'    ??? success "{words.answer}"'):
                    body = _block_body(quiz, inner, 4)
                    module.quiz.append(Answer(question, _tags(question), body))
                    break
                if quiz[inner].startswith("???"):
                    break

    module.checks = re.findall(r"^- \[ \] .*?\((O\d+)\)\s*$", _section(text, words.check), re.M)
    return module


def modules(lang: str) -> list[Module]:
    """Return a language's modules in order."""
    folder = DOCS / lang / "curriculum"
    paths = sorted(path for path in folder.glob("module-*.md") if MODULE_FILE.match(path.name))
    return [parse_module(path, lang) for path in paths]


def render(lang: str) -> str:
    """Return the answer-key text that goes between the markers, for one language."""
    words = WORDS[lang]
    parts: list[str] = []
    for module in modules(lang):
        parts.append(
            f"## [{words.title} {module.number}{words.colon} {module.title}]({module.path.name})"
        )
        if module.exercises:
            parts.append(f"### {words.exercises}")
            for answer in module.exercises:
                parts.append(f"**{answer.label}.**")
                parts.append(_TEST_MARKER.sub("", answer.body + "\n").rstrip())
        if module.quiz:
            parts.append(f"### {words.quiz}")
            for answer in module.quiz:
                parts.append(f"**{answer.label}**")
                parts.append(_TEST_MARKER.sub("", answer.body + "\n").rstrip())
    return "\n\n".join(parts)


def page(lang: str) -> Path:
    """Return a language's answer-key page."""
    return DOCS / lang / "curriculum" / "answer-keys.md"


def updated(lang: str) -> tuple[str, str]:
    """Return a page's current text and its text with fresh answers.

    Raises:
        ValueError: If the page lacks a marker.
    """
    current = page(lang).read_text(encoding="utf-8")
    if START not in current or END not in current:
        raise ValueError(f"{page(lang)}: needs the {START} and {END} markers")
    head, rest = current.split(START, 1)
    _old, tail = rest.split(END, 1)
    return current, f"{head}{START}\n\n{render(lang)}\n\n{END}{tail}"


def main(argv: list[str] | None = None) -> int:
    """Write the answer-key pages, or with ``--check`` report whether they are current."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if a page would change")
    args = parser.parse_args(argv)
    stale = []
    for lang in WORDS:
        current, fresh = updated(lang)
        if current == fresh:
            continue
        if args.check:
            stale.append(str(page(lang).relative_to(REPO_ROOT)))
        else:
            page(lang).write_text(fresh, encoding="utf-8")
    if stale:
        print(
            f"out of date: {', '.join(stale)}. Run python scripts/generate_answer_keys.py",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
