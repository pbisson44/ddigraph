"""The training curriculum keeps its shape: objectives, tags, times and both languages.

Each module of ``docs/<lang>/curriculum/`` opens with numbered objectives
(O1, O2, ...). It tags each exercise and quiz question with the objectives it
practises, and ends with one "Check yourself" line per objective. The overview
page repeats each module's times and prerequisites. These tests keep all of
that true, in English and in French, and keep the generated answer-key page
current. ``tests/test_docs_examples.py`` runs the code and checks its output.
"""

from __future__ import annotations

import filecmp
import re
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import generate_answer_keys as keys

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"
LANGS = tuple(keys.WORDS)

#: Fewer would not practise each objective; the quiz checks them again.
MIN_EXERCISES = 2
MIN_QUESTIONS = 3


MODULES: dict[str, list[keys.Module]] = {lang: keys.modules(lang) for lang in LANGS}
_FRENCH = {module.path.name: module for module in MODULES["fr"]}
# Paired by file name, so one module can be checked while others are written.
PAIRS = [(en, _FRENCH[en.path.name]) for en in MODULES["en"] if en.path.name in _FRENCH]


def test_there_is_a_curriculum() -> None:
    assert len(MODULES["en"]) >= 20


def test_both_languages_have_the_same_modules() -> None:
    assert [m.path.name for m in MODULES["en"]] == [m.path.name for m in MODULES["fr"]]


@pytest.mark.parametrize(
    "module",
    [module for lang in LANGS for module in MODULES[lang]],
    ids=lambda module: f"{module.path.parent.parent.name}/{module.path.name}",
)
def test_a_module_has_its_parts(module: keys.Module) -> None:
    """Objectives, prerequisites, time, needs, exercises, quiz and Check yourself."""
    named = keys.MODULE_FILE.match(module.path.name)
    assert named is not None
    assert module.number == int(named.group("number")), "the heading's number is the file's"
    assert module.objectives == [f"O{n}" for n in range(1, len(module.objectives) + 1)]
    assert len(module.objectives) >= 2
    assert module.prerequisites, "a **Prerequisites:** line"
    assert module.self_paced and module.instructor_led, "a **Time:** line"
    assert module.needs, "a **Needs:** line, which says whether a server is needed"
    assert module.has_new, "a **New in this module:** line"
    assert len(module.exercises) >= MIN_EXERCISES
    assert len(module.quiz) >= MIN_QUESTIONS
    assert module.checks == module.objectives, "one Check yourself line per objective, in order"


@pytest.mark.parametrize(
    "module",
    [module for lang in LANGS for module in MODULES[lang]],
    ids=lambda module: f"{module.path.parent.parent.name}/{module.path.name}",
)
def test_each_objective_is_practised_and_each_tag_names_one(module: keys.Module) -> None:
    tagged = [tag for answer in [*module.exercises, *module.quiz] for tag in answer.objectives]
    untagged = [answer.label for answer in module.exercises if not answer.objectives]

    assert not untagged, "each exercise names the objectives it practises"
    assert set(tagged) <= set(module.objectives), "a tag names an objective of the module"
    assert set(module.objectives) <= set(tagged), "each objective has an exercise or a question"
    assert all(answer.body.strip() for answer in [*module.exercises, *module.quiz])


@pytest.mark.parametrize(("en", "fr"), PAIRS, ids=lambda module: module.path.name)
def test_the_french_module_matches_the_english_one(en: keys.Module, fr: keys.Module) -> None:
    assert (en.number, len(en.objectives)) == (fr.number, len(fr.objectives))
    assert [a.objectives for a in en.exercises] == [a.objectives for a in fr.exercises]
    assert [a.objectives for a in en.quiz] == [a.objectives for a in fr.quiz]
    assert (en.self_paced, en.instructor_led) == (fr.self_paced, fr.instructor_led)
    assert _numbers(en.prerequisites) == _numbers(fr.prerequisites)


# The code, without its comments, which are translated.
_RUNNABLE = re.compile(
    r"^(?P<indent>[ \t]*)<!--\s*runnable(?:\s*:\s*[\w-]+)?\s*-->[ \t]*\n(?:[ \t]*\n)*"
    r"(?P=indent)```(?:python|bash)\n(?P<source>.*?)\n(?P=indent)```",
    re.DOTALL | re.MULTILINE,
)


def _code(path: Path) -> list[str]:
    blocks = []
    for match in _RUNNABLE.finditer(path.read_text(encoding="utf-8")):
        lines = []
        for line in match.group("source").split("\n"):
            if line.strip().startswith("#"):
                continue
            lines.append(re.sub(r"\s+#\s.*$", "", line).rstrip())
        blocks.append("\n".join(line for line in lines if line.strip()))
    return blocks


@pytest.mark.parametrize(("en", "fr"), PAIRS, ids=lambda module: module.path.name)
def test_both_languages_run_the_same_code(en: keys.Module, fr: keys.Module) -> None:
    """The prose and the comments are translated; the code is not."""
    assert _code(en.path) == _code(fr.path)


def _numbers(text: str) -> list[int]:
    """Return the module numbers a prerequisite names, with ranges expanded."""
    text = re.sub(r"\]\([^)]*\)", "]", text)  # a link's target holds digits too
    numbers: list[int] = []
    for low, high in re.findall(r"(\d+)(?:\s*[-\u2013]\s*(\d+))?", text):
        numbers.extend(range(int(low), int(high or low) + 1))
    return sorted(numbers)


# A row of the overview's table: | 7 | [Title](module-07-...md) | 30 min | 45 min | ... |
_ROW = re.compile(
    r"^\| (?P<number>\d+) \| \[[^\]]+\]\((?P<file>module-\d{2}-[a-z0-9-]+\.md)\) \| "
    r"(?P<self>[^|]+?) \| (?P<led>[^|]+?) \| (?P<prereq>[^|]+?) \|",
    re.MULTILINE,
)


@pytest.mark.parametrize("lang", LANGS)
def test_the_overview_lists_each_module_with_its_times_and_prerequisites(lang: str) -> None:
    text = (DOCS / lang / "curriculum" / "index.md").read_text(encoding="utf-8")
    rows = {row.group("file"): row for row in _ROW.finditer(text)}

    assert list(rows) == [module.path.name for module in MODULES[lang]]
    for module in MODULES[lang]:
        row = rows[module.path.name]
        assert int(row.group("number")) == module.number
        assert (row.group("self"), row.group("led")) == (module.self_paced, module.instructor_led)
        assert _numbers(row.group("prereq")) == _numbers(module.prerequisites), module.path.name


@pytest.mark.parametrize("lang", LANGS)
def test_the_answer_keys_are_current(lang: str) -> None:
    current, fresh = keys.updated(lang)

    assert current == fresh, "run python scripts/generate_answer_keys.py"


_IMAGE = re.compile(r"!\[[^\]]*\]\((?P<path>[^)\s]+)")


def test_each_image_is_used_exists_and_is_the_same_in_both_languages() -> None:
    folders = {lang: DOCS / lang / "curriculum" for lang in LANGS}
    used: dict[str, set[str]] = {}
    for lang, folder in folders.items():
        used[lang] = set()
        for page in folder.rglob("*.md"):
            for match in _IMAGE.finditer(page.read_text(encoding="utf-8")):
                target = (page.parent / match.group("path")).resolve()
                assert target.is_file(), f"{page}: {match.group('path')} does not exist"
                used[lang].add(target.relative_to(folder.resolve()).as_posix())
    files = {
        lang: {
            path.relative_to(folder).as_posix()
            for path in folder.rglob("*")
            if path.suffix in {".png", ".svg", ".jpg", ".webp"}
        }
        for lang, folder in folders.items()
    }

    assert files["en"] == used["en"], "each image is shown on a page"
    assert used["en"] == used["fr"], "both languages show the same images"
    for name in files["en"]:
        assert filecmp.cmp(folders["en"] / name, folders["fr"] / name, shallow=False), name


@pytest.mark.parametrize("config", ["zensical.toml", "zensical.fr.toml"])
def test_the_old_learn_pages_redirect_to_pages_that_exist(config: str) -> None:
    project = tomllib.loads((REPO_ROOT / config).read_text(encoding="utf-8"))["project"]
    docs_dir = REPO_ROOT / project["docs_dir"]
    redirects = project["plugins"]["redirects"]["redirect_maps"]

    assert set(redirects) >= {"learn/index.md", "learn/01-metadata-as-a-graph.md"}
    for source, target in redirects.items():
        assert not (docs_dir / source).exists(), f"{source} still exists, so it cannot redirect"
        assert (docs_dir / target).is_file(), f"{source} redirects to {target}, which is missing"
