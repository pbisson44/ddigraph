"""Execute the code examples in the documentation.

Documented code drifts silently. This repo already had three examples that
could not run: ``docs/en/backends/networkx.md`` called ``nx.info(G)``,
removed in NetworkX 3.x while ``pyproject.toml`` requires ``>=3.6.1``, and
``docs/en/backends/rdf.md`` documented a ``DDIFragmentParser()`` /
``.parse(path)`` API that has never existed. Nothing caught any of it,
because nothing ran the examples.

This runs them. A fenced block opts in by carrying a ``<!-- runnable -->``
comment on the line before it, which keeps illustrative fragments out while
making the executable ones genuinely executable. A block inside a tab or an
admonition, such as an exercise's ``??? success`` solution, takes the
marker at its own indent; the indent is removed before it runs.

Blocks run in a temporary directory that holds the files a reader would
have: ``survey.xml``, ``codebook.xml`` and ``cdi.xml`` for the
getting-started and reference pages, and ``tests/fixtures/`` for the Learn
course, which tells the reader to work from a clone. An example therefore
names a real path, never a test-harness variable such as ``$FIXTURE`` that
a reader cannot resolve.

French pages are covered too: the prose differs but the code must not.

An example may need an optional extra. ``rdflib``, ``pyshacl`` and
``networkx`` are in ``[dev]`` so their examples genuinely run in CI; a block
needing anything heavier is skipped with a reason rather than failing, which
is what stops the docs from dictating the dev install.

An example may need a server: ``<!-- runnable: neo4j -->``, ``postgres`` or
``gremlin`` runs the block only when ``DOCS_NEO4J_URI``, ``DOCS_POSTGRES_URI``
or ``GREMLIN_URL`` names one, as in CI's Docs Cypher job (``-m live``);
``<!-- runnable: duckpgq -->`` runs it only when DuckDB can load duckpgq.

An example's output can be checked too. ``<!-- output -->`` before a ``text``
or ``mermaid`` block makes it the expected stdout of the runnable block above
it, at the same indent. Trailing spaces and blank lines at the end are
ignored, and ``...`` matches any text: a line of its own matches any number
of lines, as for a value that changes on each run.
"""

from __future__ import annotations

import functools
import importlib
import importlib.metadata
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from test_extras_lazy_imports import _OPTIONAL_DEPS as _OPTIONAL

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"
FIXTURES = REPO_ROOT / "tests" / "fixtures"

#: What a ``<!-- runnable: ... -->`` marker can ask for, and the variable that
#: names the server for it. duckpgq is probed instead (see ``_duckpgq_loads``).
_SERVERS = {"neo4j": "DOCS_NEO4J_URI", "postgres": "DOCS_POSTGRES_URI", "gremlin": "GREMLIN_URL"}
_NEEDS = (*_SERVERS, "duckpgq")

# A block opts in with a preceding ``<!-- runnable -->`` marker, or
# ``<!-- runnable: neo4j -->`` and so on for one that needs a server. The
# marker and both fences share one indent, so a block nested in an admonition
# matches and a match cannot run on past its own closing fence.
_RUNNABLE = re.compile(
    r"^(?P<indent>[ \t]*)<!--\s*runnable(?:\s*:\s*(?P<needs>[\w-]+))?\s*-->[ \t]*\n(?:[ \t]*\n)*"
    r"(?P=indent)```(?P<language>python|bash)\n(?P<source>.*?)\n(?P=indent)```",
    re.DOTALL | re.MULTILINE,
)
# A marker on a line of its own, whether or not a block follows it.
_MARKER = re.compile(r"^[ \t]*<!--\s*runnable(?:\s*:\s*[\w-]+)?\s*-->[ \t]*$", re.MULTILINE)

# The expected output of the runnable block above it, at the same indent.
_OUTPUT = re.compile(
    r"^(?P<indent>[ \t]*)<!--\s*output\s*-->[ \t]*\n(?:[ \t]*\n)*"
    r"(?P=indent)```(?:text|mermaid)\n(?P<expected>.*?)\n?(?P=indent)```",
    re.DOTALL | re.MULTILINE,
)
_OUTPUT_MARKER = re.compile(r"^[ \t]*<!--\s*output\s*-->[ \t]*$", re.MULTILINE)


def _unindent(source: str, indent: str) -> str:
    """Remove the fence's indent from each line of a nested block."""
    return "\n".join(line.removeprefix(indent) for line in source.split("\n"))


def _page_blocks(text: str) -> list[tuple[str, str, str, str | None]]:
    """Return ``(language, source, needs, expected output)`` for a page's runnable blocks.

    An output block belongs to the nearest runnable block above it at the
    same indent.

    Raises:
        ValueError: If an output block has no runnable block above it at its
            indent, or a block has two.
    """
    runnable = [(match.start(), match.group("indent"), match) for match in _RUNNABLE.finditer(text)]
    expected: dict[int, str] = {}
    for output in _OUTPUT.finditer(text):
        above = [
            start
            for start, indent, _match in runnable
            if start < output.start() and indent == output.group("indent")
        ]
        if not above:
            raise ValueError(f"an output block at offset {output.start()} has no runnable block")
        if above[-1] in expected:
            raise ValueError(f"a runnable block at offset {above[-1]} has two output blocks")
        expected[above[-1]] = _unindent(output.group("expected"), output.group("indent"))
    return [
        (
            match.group("language"),
            _unindent(match.group("source"), indent),
            match.group("needs") or "",
            expected.get(start),
        )
        for start, indent, match in runnable
    ]


def _blocks() -> list[tuple[str, str, str, str, str | None]]:
    """Return ``(page, language, source, needs, expected)`` for every opted-in block."""
    found: list[tuple[str, str, str, str, str | None]] = []
    for page in sorted(DOCS.rglob("*.md")):
        name = str(page.relative_to(REPO_ROOT))
        for block in _page_blocks(page.read_text(encoding="utf-8")):
            found.append((name, *block))
    return found


BLOCKS = _blocks()


def _matches(expected: str, actual: str, *, windows: bool = os.name == "nt") -> bool:
    """Return whether output matches its documented form, with ``...`` for anything.

    A line that is only ``...`` stands for any number of lines, none
    included; ``...`` inside a line stands for any text on that line.
    Trailing spaces, and blank lines at the end, are ignored.

    A page shows POSIX paths, such as ``.../tests/fixtures/x.xml``, and
    Windows prints its own, with backslashes. So on Windows a ``/`` in the
    page matches either separator. Every other character, a backslash
    included, still has to match itself.
    """
    separator = r"[/\\]" if windows else "/"

    def lines(text: str) -> list[str]:
        rows = [line.rstrip() for line in text.split("\n")]
        while rows and not rows[-1]:
            rows.pop()
        return rows

    pattern = []
    for line in lines(expected):
        if line.strip() == "...":
            pattern.append(r"(?:[^\n]*\n)*?")
        else:
            parts = (re.escape(part).replace("/", separator) for part in line.split("..."))
            pattern.append(".*".join(parts) + r"\n")
    text = "".join(f"{line}\n" for line in lines(actual))
    return re.fullmatch("".join(pattern), text) is not None


def test_documentation_contains_runnable_examples() -> None:
    """Guard the guard: a broken marker would silently disable this file."""
    assert BLOCKS, (
        "no runnable examples found -- check the <!-- runnable --> markers "
        "still match the pattern in _RUNNABLE"
    )


def test_every_runnable_marker_opens_a_block() -> None:
    """A marker before a ```` ```py ```` fence, or at the wrong indent, runs nothing."""
    missed = []
    for page in sorted(DOCS.rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        markers, read = len(_MARKER.findall(text)), len(_RUNNABLE.findall(text))
        if markers != read:
            missed.append(f"{page.relative_to(REPO_ROOT)}: {markers} markers, {read} blocks")

    assert not missed, (
        "put each <!-- runnable --> marker right above a ```python or ```bash fence, "
        f"at the fence's indent: {missed}"
    )


def test_every_runnable_marker_names_a_known_need() -> None:
    unknown = sorted({needs for _page, _lang, _src, needs, _out in BLOCKS} - {"", *_NEEDS})

    assert not unknown, f"<!-- runnable: ... --> takes one of {_NEEDS}, not {unknown}"


def test_every_output_marker_belongs_to_a_block() -> None:
    """An output block checks the runnable block above it, at the same indent."""
    problems = []
    for page in sorted(DOCS.rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        markers, read = len(_OUTPUT_MARKER.findall(text)), len(_OUTPUT.findall(text))
        if markers != read:
            problems.append(f"{page.relative_to(REPO_ROOT)}: {markers} markers, {read} blocks")
        try:
            _page_blocks(text)
        except ValueError as exc:
            problems.append(f"{page.relative_to(REPO_ROOT)}: {exc}")

    assert not problems, (
        "put each <!-- output --> marker right above a ```text or ```mermaid fence, after "
        f"the runnable block it checks and at its indent: {problems}"
    )


def test_an_output_block_checks_the_block_above_it_at_its_indent() -> None:
    text = (
        "<!-- runnable -->\n"
        "```python\nprint(1)\n```\n\n"
        "Expected output:\n\n"
        "<!-- output -->\n"
        "```text\n1\n```\n\n"
        '??? success "Answer"\n'
        "    <!-- runnable: neo4j -->\n"
        "    ```bash\n    echo 2\n    ```\n\n"
        "    <!-- output -->\n"
        "    ```text\n    2\n    ```\n"
    )

    assert _page_blocks(text) == [
        ("python", "print(1)", "", "1"),
        ("bash", "echo 2", "neo4j", "2"),
    ]
    with pytest.raises(ValueError, match="has no runnable block"):
        _page_blocks("<!-- output -->\n```text\n1\n```\n")
    with pytest.raises(ValueError, match="two output blocks"):
        _page_blocks(text.replace('??? success "Answer"\n', "<!-- output -->\n```text\n1\n```\n"))


@pytest.mark.parametrize(
    ("expected", "actual", "matches"),
    [
        ("Nodes: 7\nEdges: 6", "Nodes: 7\nEdges: 6\n", True),
        ("Nodes: 7  \n\n", "Nodes: 7", True),
        ("Nodes: 7", "Nodes: 8", False),
        ("Nodes: 7", "Nodes: 7\nEdges: 6", False),
        ("first\n...\nlast", "first\nlast", True),
        ("first\n...\nlast", "first\na\nb\nlast", True),
        ("first\n...\nlast", "first\na\nb", False),
        ("Loaded in ... s", "Loaded in 0.42 s", True),
        ("4f0c9a5e-...", "4f0c9a5e-1234", True),
        ("a (b) [c]", "a (b) [c]", True),
    ],
)
def test_output_matching(expected: str, actual: str, matches: bool) -> None:
    assert _matches(expected, actual, windows=False) is matches


_PAGE_PATH = "File: .../tests/fixtures/x.xml"
_WINDOWS_PATH = "File: C:\\Temp\\d1\\tests\\fixtures\\x.xml"


@pytest.mark.parametrize(
    ("expected", "actual", "windows", "matches"),
    [
        # A page shows a POSIX path; Windows prints its own
        (_PAGE_PATH, _WINDOWS_PATH, True, True),
        (_PAGE_PATH, _WINDOWS_PATH, False, False),
        ("readable: tests/fixtures/x.xml", "readable: tests\\fixtures\\x.xml", True, True),
        # Any other backslash still has to match itself
        ('{"text": "a\\nb"}', '{"text": "a\\nb"}', True, True),
        ('{"text": "a\\nb"}', '{"text": "a/nb"}', True, False),
        (_PAGE_PATH, "File: C:\\Temp\\tests\\fixtures\\y.xml", True, False),
    ],
    ids=[
        "windows-path",
        "posix-strict",
        "relative",
        "both-backslash",
        "backslash-stays",
        "other-file",
    ],
)
def test_output_matching_reads_a_windows_path_as_the_page_s_posix_one(
    expected: str, actual: str, windows: bool, matches: bool
) -> None:
    """On Windows, 30 curriculum examples printed paths with backslashes."""
    assert _matches(expected, actual, windows=windows) is matches


def test_runnable_reads_a_block_nested_in_an_admonition() -> None:
    """An exercise solution sits inside ``??? success``; it runs unindented."""
    text = (
        '??? success "Solution"\n'
        "    <!-- runnable -->\n"
        "    ```python\n"
        "    for n in range(2):\n"
        "        print(n)\n"
        "\n"
        "    print('done')\n"
        "    ```\n"
        "\n"
        "```python\n"
        "print('not marked')\n"
        "```\n"
    )
    matches = list(_RUNNABLE.finditer(text))
    assert len(matches) == 1
    assert _unindent(matches[0].group("source"), matches[0].group("indent")) == (
        "for n in range(2):\n    print(n)\n\nprint('done')"
    )
    assert len(_MARKER.findall(text)) == 1


def _required_third_party(source: str) -> set[str]:
    """Return the non-stdlib, non-ddigraph packages an example imports.

    Examples may legitimately need an optional extra -- the NetworkX page
    imports ``networkx``. Rather than force every extra into ``[dev]``, a
    block whose dependency is absent is skipped with a reason, so the rest
    still run.
    """
    import ast
    import sys

    try:
        tree = ast.parse(source)
    except SyntaxError:  # a bash block; handled by its own import lines
        return set()

    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
            # A lens module imports its extra lazily, inside its methods.
            if node.module == "ddigraph.lens.oxigraph":
                roots.add("pyoxigraph")

    return {root for root in roots if root != "ddigraph" and root not in sys.stdlib_module_names}


def _block_params() -> list[Any]:
    """The examples as test parameters.

    One that needs a server is a ``live`` test, and one in the training
    curriculum a ``curriculum`` test: the curriculum's examples, about 700, run once,
    in CI's docs-cypher job, not on every Python version.
    """
    params = []
    for index, (page, language, source, needs, expected) in enumerate(BLOCKS):
        marks = [pytest.mark.live] if needs in _SERVERS else []
        if "/curriculum/" in page:
            marks.append(pytest.mark.curriculum)
        prefix = f"{needs}:" if needs else ""
        params.append(
            pytest.param(
                page, language, source, needs, expected, marks=marks, id=f"{prefix}{page}#{index}"
            )
        )
    return params


@functools.cache
def _duckpgq_loads() -> bool:
    """Return whether DuckDB here can install and load the duckpgq extension."""
    try:
        import duckdb

        duckdb.connect().execute("INSTALL duckpgq FROM community; LOAD duckpgq")
    except Exception:  # any failure means the extension is not available
        return False
    return True


@pytest.mark.parametrize(("page", "language", "source", "needs", "expected"), _block_params())
def test_documented_example_runs(
    page: str, language: str, source: str, needs: str, expected: str | None, tmp_path: Path
) -> None:
    """Every opted-in example must execute without error, and print what the page says."""
    if needs in _SERVERS and not os.environ.get(_SERVERS[needs]):
        pytest.skip(f"{page} example needs {needs}: set {_SERVERS[needs]}")
    for package in sorted(_required_third_party(source)):
        pytest.importorskip(package, reason=f"{page} example needs the {package} extra")
    if needs == "duckpgq" and not _duckpgq_loads():
        pytest.skip(f"{page} example needs DuckDB's duckpgq extension, which does not load here")

    if language == "python":
        script = tmp_path / "example.py"
        command = [sys.executable, str(script)]
    else:
        bash = _bash()
        if bash is None:
            pytest.skip("no bash that can run the examples (Windows needs Git Bash on PATH)")
        script = tmp_path / "example.sh"
        # Relative to ``cwd``: a Windows path loses its backslashes in bash.
        command = [bash, "-euo", "pipefail", script.name]
    script.write_text(source, encoding="utf-8")
    _stage_inputs(tmp_path)

    result = subprocess.run(
        command,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=180,
        env=_env(needs),
    )

    if result.returncode != 0 and (missing := _missing_extra(result.stderr)):
        pytest.skip(f"{page} example needs {missing}, which is not installed")
    assert result.returncode == 0, (
        f"{page} example failed\n"
        f"--- source ---\n{source}\n"
        f"--- stdout ---\n{result.stdout}\n"
        f"--- stderr ---\n{result.stderr}"
    )
    if expected is not None:
        assert _matches(expected, result.stdout), (
            f"{page} example printed something else than its output block\n"
            f"--- source ---\n{source}\n"
            f"--- expected ---\n{expected}\n"
            f"--- stdout ---\n{result.stdout}"
        )


#: What ddigraph says when an extra is missing, as ``pip install "ddigraph[match]"``; the
#: CLI quotes it with ``'``.
_EXTRA_HINT = re.compile(r"""pip install ["']ddigraph\[(\w+)\]["']""")

#: What Python says when a module is missing.
_NO_MODULE = re.compile(r"No module named '([\w.]+)'")


def _missing_extra(stderr: str) -> str | None:
    """Return the extra or optional package an example failed for, if it is missing here.

    An example that imports a ddigraph module, or runs a command, may need an
    extra that ``_required_third_party`` cannot see: ``ddigraph.match`` imports
    Splink only when called. Such an example skips, but only when the extra is
    really missing, so a bug that merely prints the hint still fails.
    """
    if hint := _EXTRA_HINT.search(stderr):
        extras = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        for requirement in extras["project"]["optional-dependencies"].get(hint.group(1), []):
            name = re.split(r"[\[<>=!~; ]", requirement, maxsplit=1)[0]
            try:
                importlib.metadata.distribution(name)
            except importlib.metadata.PackageNotFoundError:
                return f"the {hint.group(1)} extra"
    for name in _NO_MODULE.findall(stderr):
        root = str(name).split(".")[0]
        if root in _OPTIONAL:
            try:
                importlib.import_module(root)
            except ImportError:
                return root
    return None


_IMPORT = re.compile(r"^\s*from (ddigraph[\w.]*) import ([^\n(]+)$", re.M)


def _documented_imports() -> list[tuple[str, str, str]]:
    """Return ``(page, module, name)`` for every documented ddigraph import."""
    found: list[tuple[str, str, str]] = []
    for page in sorted(DOCS.rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        for module, names in _IMPORT.findall(text):
            for raw in names.split(","):
                name = raw.strip().split(" as ")[0].strip()
                if name:
                    found.append((str(page.relative_to(REPO_ROOT)), module, name))
    return found


IMPORTS = _documented_imports()


@pytest.mark.parametrize(
    ("page", "module", "name"),
    IMPORTS,
    ids=[f"{module}.{name}" for _page, module, name in IMPORTS],
)
def test_documented_import_resolves(page: str, module: str, name: str) -> None:
    """Every ``from ddigraph... import X`` in the docs must actually exist.

    This is broader than running the examples: it also covers blocks that
    need a database and so cannot be executed here. It caught three dead
    references -- ``CDILoader``, which has never existed, and a
    ``ddigraph.settings`` module that is called ``ddigraph.config`` -- both
    of which had been sitting in the getting-started pages.
    """
    import importlib

    imported = importlib.import_module(module)
    if hasattr(imported, name):
        return
    # A submodule is a legitimate import target but is not an attribute of
    # its package until it has been imported.
    importlib.import_module(f"{module}.{name}")


def test_docs_do_not_use_the_parser_api_that_never_existed() -> None:
    """``DDIFragmentParser()`` takes a path; there is no ``.parse()``.

    Twenty-five occurrences of this idiom were documented across seven
    pages in both languages. The real class takes the path in ``__init__``
    and exposes ``parse_batches()``; ``iter_graph`` is the supported way to
    stream any flavor.
    """
    offenders = [
        str(page.relative_to(REPO_ROOT))
        for page in DOCS.rglob("*.md")
        if "DDIFragmentParser()" in page.read_text(encoding="utf-8")
    ]

    assert not offenders, f"non-existent parser API documented in: {offenders}"


# A fenced block nested in a tab or admonition is indented, and so is its
# closing fence. Capturing the indent and requiring the same indent on the
# close is what stops the match running past it to the next fence at column
# zero, swallowing the prose in between.
_PY_BLOCK = re.compile(
    r"^(?P<indent>[ \t]*)```python\n(?P<source>.*?)\n(?P=indent)```",
    re.DOTALL | re.MULTILINE,
)


def _non_runnable_python_blocks() -> list[tuple[str, str]]:
    """Return ``(page, source)`` for Python blocks the suite does not execute."""
    found: list[tuple[str, str]] = []
    for page in sorted(DOCS.rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        # Raw, still-indented sources: the same text ``_PY_BLOCK`` captures.
        runnable = {match.group("source") for match in _RUNNABLE.finditer(text)}
        for match in _PY_BLOCK.finditer(text):
            source = match.group("source")
            if source not in runnable:
                found.append((str(page.relative_to(REPO_ROOT)), source))
    return found


NON_RUNNABLE = _non_runnable_python_blocks()


@pytest.mark.parametrize(
    ("page", "source"),
    NON_RUNNABLE,
    ids=[f"{page}#{index}" for index, (page, _src) in enumerate(NON_RUNNABLE)],
)
def test_non_runnable_python_at_least_parses(page: str, source: str) -> None:
    """A block that cannot be executed must still be valid Python.

    Plenty of examples legitimately cannot run here -- they need a database,
    a Gremlin server, or an API key. Executing them is not an option, but
    *parsing* them is, and it catches the failure that matters most to a
    reader: code that cannot possibly work when pasted.

    It found one. ``backends/gremlin.md`` had a nested ``for`` with no
    indented body, in both languages, so the example raised
    ``IndentationError`` before reaching the API it was demonstrating -- and
    it used ``fragment.element_type`` / ``.fragment_id``, which no object in
    the package has.

    Blocks nested inside tabs or admonitions arrive indented; dedent before
    parsing or every one of them fails on column alone.
    """
    import ast
    import textwrap

    try:
        ast.parse(textwrap.dedent(source))
    except SyntaxError as exc:
        pytest.fail(f"{page} has a Python block that does not parse: {exc}\n\n{source}")


def test_docs_do_not_name_a_class_that_never_existed() -> None:
    """``CDILoader`` is not a thing and never has been.

    It sat in the glossary and the architecture page in both languages,
    describing how ddigraph "loads DDI-CDI files". The real entry points
    are ``parse_cdi_batches()`` and, since 0.5.0, ``iter_graph()``. The
    import test above cannot catch this: the name appeared in prose and in
    a heading, never in an ``import`` line.
    """
    offenders = [
        str(page.relative_to(REPO_ROOT))
        for page in DOCS.rglob("*.md")
        if "CDILoader" in page.read_text(encoding="utf-8")
    ]

    assert not offenders, f"non-existent class documented in: {offenders}"


_REPO_PATH = re.compile(r"(?<![\w/])((?:demo|scripts|src|tests|audit|hooks)/[\w./-]+\.\w+)")

# ``(page suffix, path)`` pairs that name a file which does not exist, on
# purpose. Keyed by page as well as path so the exemption stays narrow: a new
# reference to ``demo/load_rdf.py`` from any other page still fails.
_INTENTIONALLY_ABSENT: frozenset[tuple[str, str]] = frozenset(
    {
        # Historical: "before 0.5.0 this needed demo/load_rdf.py". The point
        # of the sentence is that the file is gone.
        ("advanced/rdf-case-study.md", "demo/load_rdf.py"),
        # A file the reader is being told to create, not one that ships.
        ("project/contributing.md", "demo/load_mybackend.py"),
    }
)


def test_documented_repo_paths_exist() -> None:
    """Every repo file a doc page points at must actually be there.

    Deleting a file is easy; finding the pages that named it is not.
    ``demo/load_rdf.py`` and ``demo/export_files.py`` went away in 0.5.0 and
    left eleven references behind across both languages -- including two
    GitHub links a reader would click and a ``python demo/export_files.py``
    command they would run.

    The changelog is exempt: describing what a release removed means naming
    files that no longer exist, and that entry stays correct forever.
    """
    offenders: dict[str, list[str]] = {}
    for page in sorted(DOCS.rglob("*.md")):
        if page.name == "changelog.md":
            continue
        # ``docs/en/advanced/rdf-case-study.md`` -> ``advanced/rdf-case-study.md``
        suffix = page.relative_to(DOCS).as_posix().split("/", 1)[1]
        referenced = set(_REPO_PATH.findall(page.read_text(encoding="utf-8")))
        gone = sorted(
            ref
            for ref in referenced
            if not (REPO_ROOT / ref).exists() and (suffix, ref) not in _INTENTIONALLY_ABSENT
        )
        if gone:
            offenders[str(page.relative_to(REPO_ROOT))] = gone

    assert not offenders, f"docs point at files that do not exist: {offenders}"


def _bash() -> str | None:
    r"""Return a bash that shares this interpreter's environment, if any.

    Resolved through ``PATH`` rather than left to ``subprocess``: on Windows
    a bare ``"bash"`` finds ``System32\bash.exe`` -- the WSL launcher -- before
    ``PATH`` is searched, and WSL cannot see the venv's ``ddigraph``. If the
    WSL launcher is still all ``PATH`` offers, there is no usable bash.
    """
    import shutil

    bash = shutil.which("bash")
    if bash is None:
        return None
    if sys.platform == "win32" and Path(bash).parent.name.lower() == "system32":
        return None
    return bash


# The sample files the docs name, keyed by the name they use.
_READER_FILES = {
    "survey.xml": "fragment_instance.xml",
    "codebook.xml": "codebook_sample.xml",
    "cdi.xml": "cdi_sample.xml",
}


def _repo_fixtures() -> list[Path]:
    """The fixtures the docs read by their path in the repository.

    The curriculum tells the reader to work from a clone, so its examples
    name ``tests/fixtures/...``: every sample file at the top of the folder.
    """
    return sorted(path for path in FIXTURES.iterdir() if path.suffix in {".xml", ".ttl"})


def _stage_inputs(workdir: Path) -> None:
    """Put the files the docs refer to where a reader would have them."""
    import shutil

    for name, fixture in _READER_FILES.items():
        shutil.copyfile(FIXTURES / fixture, workdir / name)
    clone = workdir / "tests" / "fixtures"
    clone.mkdir(parents=True)
    for path in _repo_fixtures():
        shutil.copyfile(path, clone / path.name)
    # The DCAT-AP guide's samples: a settings file and two small studies.
    shutil.copytree(FIXTURES / "dcat_ap", clone / "dcat_ap")


def _env(needs: str = "") -> dict[str, str]:
    """Environment for an example: the repo on the path, and a database only if it needs one."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    # Bash examples type ``ddigraph`` and ``python`` the way a reader would,
    # so the interpreter running the tests has to be the one they find --
    # otherwise a shell example silently tests the system Python instead.
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env.get("PATH", "")])
    if needs == "neo4j":
        # The variables a reader sets in Module 2 of the curriculum.
        user, _, password = env.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
        env["DDIGRAPH_NEO4J_URI"] = env["DOCS_NEO4J_URI"]
        env["DDIGRAPH_NEO4J_USER"] = user
        env["DDIGRAPH_NEO4J_PASSWORD"] = password
    else:
        # Examples must not reach a database; anything that tries should fail
        # loudly here rather than hang against a default localhost URI.
        env["DDIGRAPH_NEO4J_URI"] = "bolt://127.0.0.1:1"
    return env
