"""Lint what the doc tests cannot run: Cypher, shell and retired names.

``test_docs_examples`` executes the Python and bash blocks that opt in.
Everything else used to be unchecked, and that is where the 0.5.1 docs
review found its bugs: Cypher that used ``--`` comments, a ``size()``
pattern expression Neo4j 5 removed, relationship types no loader writes,
and names left over from before the package was renamed. These tests are
cheap and need no database. ``test_cypher_plans_on_a_live_server`` also
runs every block through ``EXPLAIN`` when ``DOCS_NEO4J_URI`` names a Neo4j
server. ``EXPLAIN`` plans a statement without running it, so it catches
syntax Neo4j rejects -- two statements pasted without a ``;``, a removed
function -- and writes nothing::

    docker run --rm -p 7687:7687 -e NEO4J_AUTH=neo4j/password neo4j:5
    DOCS_NEO4J_URI=bolt://localhost:7687 pytest tests/test_docs_lint.py

This file writes nothing, but the same variable runs the live tests of a
plain ``pytest`` too, and they empty that server: every node, constraint
and index. Point it only at a throwaway server.

A Cypher block that shows a pattern ddigraph does not create -- an SDMX
``Dimension`` a reader loads themselves, say -- opts out of the schema
check with a ``<!-- cypher: illustrative -->`` comment on the line before
it. The syntax checks still apply. ``<!-- cypher: skip-explain -->`` marks a
block that is not a statement at all, such as a sketch of bare patterns;
both words may share one comment.

The Cypher checks read only a fence opened with exactly ```` ```cypher ````.
``test_every_cypher_fence_is_checked`` fails on any other spelling the docs
build would still render as Cypher, so no block can slip past them.
"""

from __future__ import annotations

import os
import re
import textwrap
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS = REPO_ROOT / "docs"

# A fenced block nested in a tab or admonition is indented, and so is its
# closing fence; requiring the same indent on both stops a match running on
# to the next fence at column zero.
_CYPHER_BLOCK = re.compile(
    # A marker comment, then any blank lines (the Markdown lint wants one).
    r"(?P<marker><!--[^\n]*-->\n(?:[ \t]*\n)*)?"
    r"^(?P<indent>[ \t]*)```cypher\n(?P<source>.*?)\n(?P=indent)```",
    re.DOTALL | re.MULTILINE,
)

# Every fence opening the docs build renders as Cypher: ```cypher title="x",
# ```Cypher, ``` { .cypher }, ````cypher and ~~~cypher. The lookahead keeps
# ```cypher-shell out.
_CYPHER_FENCE_OPEN = re.compile(
    r"^[ \t]*(?:`{3,}|~{3,})[ \t]*\{?[ \t]*\.?cypher(?![\w-])",
    re.MULTILINE | re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class CypherBlock:
    """One fenced Cypher block and where it came from."""

    page: str
    line: int
    source: str
    markers: str

    @property
    def illustrative(self) -> bool:
        """True when the block opts out of the schema check."""
        return "cypher:" in self.markers and "illustrative" in self.markers

    @property
    def skip_explain(self) -> bool:
        """True when the block is not a statement Neo4j can plan."""
        return "cypher:" in self.markers and "skip-explain" in self.markers


def cypher_blocks() -> list[CypherBlock]:
    """Return every fenced Cypher block in the English and French docs."""
    found: list[CypherBlock] = []
    for page in sorted(DOCS.rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        for match in _CYPHER_BLOCK.finditer(text):
            found.append(
                CypherBlock(
                    page=str(page.relative_to(REPO_ROOT)),
                    line=text.count("\n", 0, match.start("source")) + 1,
                    source=textwrap.dedent(match.group("source")),
                    markers=match.group("marker") or "",
                )
            )
    return found


BLOCKS = cypher_blocks()
# Each check runs over the blocks it applies to, so none of them skips.
_CHECKED = [block for block in BLOCKS if not block.illustrative]
_STATEMENTS = [block for block in BLOCKS if not block.skip_explain]


def _block_id(block: CypherBlock) -> str:
    """Name a test case after the page and line of its block."""
    return f"{block.page}:{block.line}"


# Strings, comments and backtick-quoted names, read left to right by one
# pattern. Whichever starts first wins, so ``//`` inside a string (an IRI)
# is not a comment, and a quote inside a comment or a backtick name does not
# open a string.
_LITERAL = re.compile(
    r"`[^`]*`|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|//[^\n]*|/\*.*?\*/",
    re.DOTALL,
)
_SEMICOLON = re.compile(r";[ \t]*(?:\n|$)")


def _blank_literal(match: re.Match[str]) -> str:
    """Return what one ``_LITERAL`` token becomes in stripped Cypher."""
    token = match.group()
    if token.startswith("`"):
        return token  # a quoted name is still a name the schema check reads
    if token.startswith("//"):
        return ""
    if token.startswith("/*"):
        return " "  # ``a/* x */b`` is two tokens
    return "''"


def strip_literals(source: str) -> str:
    """Remove comments, strings and parameters, which may contain anything."""
    return re.sub(r"\$\w+", "$p", _LITERAL.sub(_blank_literal, source))


def test_docs_contain_cypher() -> None:
    """Guard the guard: a broken pattern would silently check nothing."""
    assert len(BLOCKS) > 20


def test_every_cypher_fence_is_checked() -> None:
    """A fence ``_CYPHER_BLOCK`` cannot read would skip every Cypher check."""
    parsed: dict[str, int] = {}
    for block in BLOCKS:
        parsed[block.page] = parsed.get(block.page, 0) + 1

    missed = []
    for page in sorted(DOCS.rglob("*.md")):
        relative = str(page.relative_to(REPO_ROOT))
        opened = len(_CYPHER_FENCE_OPEN.findall(page.read_text(encoding="utf-8")))
        if opened != parsed.get(relative, 0):
            missed.append(f"{relative}: {opened} fences, {parsed.get(relative, 0)} read")

    assert not missed, f"open each Cypher block with a bare ```cypher line: {missed}"


def test_strip_literals_reads_strings_and_comments_in_order() -> None:
    """``//`` in a string is not a comment; a quote in a comment is not a string."""
    stripped = strip_literals("RETURN 'https://x.org/'\nMATCH ()-[:BOGUS_REL]->() RETURN 'y'")
    assert "BOGUS_REL" in stripped
    assert "x.org" not in stripped
    stripped = strip_literals("MATCH (n) // it's a comment\nRETURN n.label = 'Bogus' AS hit")
    assert "Bogus" not in stripped
    assert "RETURN n.label" in stripped
    assert strip_literals("/* (n:Bogus) */ MATCH (n:`My Label`) RETURN $id") == (
        "  MATCH (n:`My Label`) RETURN $p"
    )


@pytest.mark.parametrize("block", BLOCKS, ids=_block_id)
def test_cypher_uses_cypher_comments(block: CypherBlock) -> None:
    """``--`` is SQL. In Cypher it reads as the start of a relationship."""
    offenders = [line for line in block.source.splitlines() if line.lstrip().startswith("--")]
    assert not offenders, f"use // for Cypher comments: {offenders}"


@pytest.mark.parametrize("block", BLOCKS, ids=_block_id)
def test_cypher_avoids_removed_syntax(block: CypherBlock) -> None:
    """Neo4j 5 dropped pattern expressions in ``size()``; GDS is a plugin."""
    source = strip_literals(block.source)
    assert not re.search(r"\bsize\s*\(\s*\(", source), "use COUNT { pattern } instead of size()"
    assert "db.index.vector.createNodeIndex" not in source, "use CREATE VECTOR INDEX"
    assert "gds." not in source, "use the native vector.similarity.cosine(), not GDS"


# A label or type in a label expression: ``!`` negates, ``(`` groups, and
# backticks quote. A Cypher keyword is never a label, and neither is a
# function call after a spaced ``|``: ``[x IN xs WHERE x:A | CASE ...]`` and
# ``[x IN xs WHERE x:A | Foo(x)]`` project, they do not add a label.
_KEYWORDS = r"(?:ALL|AND|ANY|CASE|COLLECT|COUNT|EXISTS|FALSE|IN|IS|NONE|NOT|NULL|OR|TRUE|XOR)\b"
_LABEL_ATOM = rf"[!(]*(?!{_KEYWORDS})`?[A-Z]\w*`?\)*"
_LABEL_EXPR = rf"{_LABEL_ATOM}(?::{_LABEL_ATOM}|\s*[|&]\s*(?![A-Z]\w*\s*\(){_LABEL_ATOM})*"
# ``(n:Label``, ``(n: Label``, ``(:A:B``, ``WHERE n:A|B``, ``x:Label`` in a
# list predicate. One match takes a whole ``:A:B:C`` chain or ``A|B&!C``
# expression, since matches cannot overlap. Outside a node pattern a colon
# must touch the label: a map literal such as ``{id: 'x'}`` has a space
# after it. Labels start upper case, so ``{id:row.id}`` is not one either.
# The GQL ``(n IS Label)`` form is not read.
_LABEL = re.compile(rf"(?:\(\s*`?\w*`?\s*:\s*|(?<=[\w`\s]):)({_LABEL_EXPR})")
# ``[r:A]``, ``[:A|B]``, ``[r:A | B]``, ``[:!A]``, ``[:`A`]``. Types may be
# any case, so a ``[:hasCategory]`` slip from the RDF side is caught.
_REL_ATOM = r"[!(]*`?\w+`?\)*"
_REL = re.compile(rf"\[\s*`?\w*`?\s*:\s*({_REL_ATOM}(?:\s*[|&]\s*:?{_REL_ATOM})*)")
# A relationship bracket follows ``-``. Blanking it before reading labels
# keeps the labels inside a pattern comprehension's ``[...]``.
_REL_BRACKET = re.compile(r"(?<=-)\s*\[[^\]]*\]")


def _cypher_names(source: str) -> tuple[set[str], set[str]]:
    """Return the node labels and relationship types a Cypher source names.

    Args:
        source: Cypher text, with its strings, comments and parameters.

    Returns:
        ``(labels, relationship_types)``.
    """
    code = strip_literals(source)
    types = {name for group in _REL.findall(code) for name in re.split(r"\W+", group) if name}
    groups = _LABEL.findall(_REL_BRACKET.sub("[]", code))
    labels = {name for group in groups for name in re.split(r"\W+", group) if name}
    return labels, types


def test_cypher_names_reads_every_label_expression() -> None:
    """Each form below once let a bogus name past the schema check."""
    for source in (
        "MATCH (n:Variable:Bogus) RETURN n",
        "MATCH (n:Question:Variable:Bogus) RETURN n",
        "MATCH (n:Variable|Bogus) RETURN n",
        "MATCH (n:Variable | Bogus) RETURN n",
        "MATCH (n:Variable&Bogus) RETURN n",
        "MATCH (n:(Variable|Question)&!Bogus) RETURN n",
        "MATCH (n:!Bogus) RETURN n",
        "MATCH (n:`Bogus`) RETURN n",
        "MATCH (n: Bogus) RETURN n",
        "MATCH (n) WHERE n:Variable OR n:Bogus RETURN n",
        "MATCH (q) RETURN [(c:Bogus)<-[:USES_CODELIST]-(q) | c.label]",
        "MATCH (q) RETURN [x IN [q] WHERE x:Bogus | x.name]",
        "MATCH (v:Variable) USING INDEX v:Bogus(id) WHERE v.id = 1 RETURN v",
    ):
        labels, _types = _cypher_names(source)
        assert "Bogus" in labels, source
    for source in (
        "MATCH ()-[r:HAS_CATEGORY|BOGUS]->() RETURN r",
        "MATCH ()-[r:HAS_CATEGORY | BOGUS]->() RETURN r",
        "MATCH ()-[:!BOGUS]->() RETURN 1",
        "MATCH ()-[:`BOGUS`]->() RETURN 1",
        "MATCH ()- [r:BOGUS*1..3] ->() RETURN r",
        "MATCH (q) RETURN [(q)-[:BOGUS]->(c) | c.label]",
    ):
        _labels, types = _cypher_names(source)
        assert "BOGUS" in types, source
    assert _cypher_names("MATCH ()-[:hasCategory]->() RETURN 1")[1] == {"hasCategory"}


def test_cypher_names_ignores_what_is_not_a_name() -> None:
    """Map keys, keywords, functions and strings must not read as labels."""
    for source in (
        "MATCH (v:Variable {id: 'x'}) RETURN v",
        "MATCH (v:Variable {id:row.id}) RETURN v",
        "RETURN [x IN xs | CASE WHEN x THEN 1 END]",
        "MATCH (v) RETURN [x IN [v] WHERE x:Variable | CASE WHEN x:Question THEN 1 END]",
        "MATCH (v:Variable) RETURN [x IN [v] WHERE x:Variable | COUNT { (x)--() }]",
        "MATCH (v:Variable) RETURN [x IN [v] WHERE x:Variable | Coalesce(x.name, '')]",
        "MATCH (v:Variable) RETURN {total:COUNT { (v)--() }}, v.x IS :: STRING",
        "MATCH (v:Variable) WHERE v.iri = 'https://x.org/a:Bogus' RETURN v // :Bogus",
    ):
        labels, types = _cypher_names(source)
        assert labels <= {"Variable", "Question"}, (source, labels)
        assert not types, (source, types)


def _schema_names() -> tuple[frozenset[str], frozenset[str]]:
    """Return every label and relationship type a lens writes, as the mapping spec gives them.

    That is each flavor's type labels, plus ``DDINode``, which every node has,
    and ``Unresolved``, which a stub has.
    """
    from ddigraph.schema._generated.model import LABELS, NODE_LABEL, RELATIONSHIPS, STUB_LABEL

    labels = {label for flavor in LABELS.values() for label in flavor} | {NODE_LABEL, STUB_LABEL}
    types = {spec.type for spec in RELATIONSHIPS}
    return frozenset(labels), frozenset(types)


_LABELS, _REL_TYPES = _schema_names()


def test_schema_names_are_the_ones_the_spec_gives() -> None:
    """The allow-lists hold the spec's names, and nothing a lens never writes."""
    from ddigraph.schema._generated.model import LABELS

    assert "CDIGenericEntity" in _LABELS, "the label of a CDI entity with no curated label"
    assert "CDIStep" not in _LABELS, "a CDI association-map class, never a label"
    cdi_labels = {label for label in _LABELS if label.startswith("CDI")}
    assert cdi_labels == set(LABELS["cdi"]) | set(LABELS["cdi11"])
    assert {"IN_GRID", "IN_FLOW", "HAS_ENTRY_POINT", "IN_DATASET"} <= _REL_TYPES
    assert "HAS_ITEM" not in _REL_TYPES, "retired: grid and flow items are IN_GRID and IN_FLOW"
    assert "EntryPoint" not in _LABELS, "retired: a Dataset node HAS_ENTRY_POINT its roots"
    assert {"DDINode", "Unresolved"} <= _LABELS, "every node, and every stub"
    assert {"ELSE_IF", "WHILE", "UNTIL"} <= _REL_TYPES, "Lifecycle control-flow edges"


@pytest.mark.parametrize("block", _CHECKED, ids=_block_id)
def test_cypher_names_exist_in_the_schema(block: CypherBlock) -> None:
    """A label or relationship type nothing writes makes a query return nothing."""
    labels, rel_types = _cypher_names(block.source)

    unknown_types = sorted(rel_types - _REL_TYPES)
    assert not unknown_types, f"unknown relationship types: {unknown_types}"
    assert not labels - _LABELS, f"unknown labels: {sorted(labels - _LABELS)}"


# ``| `XReference` | `REL` |`` rows in the tables that say they mirror
# ``ddigraph.ir.lifecycle.REFERENCE_TYPES``.
#: A ``CodeList`` node, bound to a name or not, followed straight by a
#: ``HAS_CATEGORY`` edge.
_CODE_LIST_NODE = re.compile(r"\(\s*(\w*)\s*:\s*CodeList\b[^)]*\)")
_HAS_CATEGORY_NEXT = re.compile(r"\s*-\s*\[\s*\w*\s*:\s*HAS_CATEGORY\b")


def code_list_shortcuts(source: str) -> list[str]:
    """Return each pattern that reads a code list's categories without its codes.

    A ``Code`` with an identity of its own is a node, and DDI 3.2 and 3.3
    require one, so the categories hang off the codes:
    ``(CodeList)-[:CONTAINS]->(Code)-[:HAS_CATEGORY]->(Category)``. Only a
    Code with no ID, as in DDI 3.1, leaves the edge on its CodeList.
    ``-[:CONTAINS*0..1]->()`` covers both.
    """
    found: list[str] = []
    names = {match.group(1) for match in _CODE_LIST_NODE.finditer(source) if match.group(1)}
    starts = [match.end() for match in _CODE_LIST_NODE.finditer(source)]
    starts += [
        match.end()
        for name in names
        for match in re.finditer(rf"\(\s*{re.escape(name)}\s*\)", source)
    ]
    for end in starts:
        if _HAS_CATEGORY_NEXT.match(source, end):
            line = source.count("\n", 0, end) + 1
            found.append(f"line {line}: {source.splitlines()[line - 1].strip()}")
    return found


def test_code_list_shortcuts_are_recognised() -> None:
    assert code_list_shortcuts("MATCH (cl:CodeList)-[:HAS_CATEGORY]->(c)")
    assert code_list_shortcuts("MATCH (:CodeList {urn: $u})\n  -[h:HAS_CATEGORY]->(c)")
    assert code_list_shortcuts(
        "MATCH (q)-[:USES_CODELIST]->(cl:CodeList)\nMATCH (cl)-[:HAS_CATEGORY]->(c)"
    )
    assert not code_list_shortcuts(
        "MATCH (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category)"
    )
    assert not code_list_shortcuts("MATCH (code:Code)-[:HAS_CATEGORY]->(c)")


@pytest.mark.parametrize("block", BLOCKS, ids=_block_id)
def test_code_list_categories_go_through_the_codes(block: CypherBlock) -> None:
    """A recipe that skips the Code nodes finds no categories in a DDI 3.2 or 3.3 file."""
    shortcuts = code_list_shortcuts(block.source)
    assert not shortcuts, (
        f"{block.page}:{block.line} reads a CodeList's categories without its codes: "
        f"{shortcuts}. Use (cl:CodeList)-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat)."
    )


_REFERENCE_ROW = re.compile(r"^\|\s*`(?P<tag>[\w/]+Reference)`\s*\|\s*`(?P<rel>\w+)`\s*\|", re.M)
# The DDI-L frontend maps this one in code: an ElseIf branch's
# ThenConstructReference becomes ELSE_IF (``ir/lifecycle.py``).
_REFERENCES_IN_CODE = {"ElseIf/ThenConstructReference": "ELSE_IF"}
_REFERENCE_TABLES = [
    DOCS / language / "user-guide" / f"{page}.md"
    for language in ("en", "fr")
    for page in ("relationships", "fragments")
]


def test_reference_tables_match_the_lifecycle_loader() -> None:
    """A reference row the loader does not map documents an edge no load writes."""
    from ddigraph.ir.lifecycle import REFERENCE_TYPES

    mapping = {**REFERENCE_TYPES, **_REFERENCES_IN_CODE}
    wrong = []
    for page in _REFERENCE_TABLES:
        text = page.read_text(encoding="utf-8")
        rows = list(_REFERENCE_ROW.finditer(text))
        relative = page.relative_to(REPO_ROOT).as_posix()
        assert rows, f"{relative} has no reference table rows; check _REFERENCE_ROW"
        for row in rows:
            expected = mapping.get(row["tag"])
            if expected != row["rel"]:
                line = text.count("\n", 0, row.start()) + 1
                wrong.append(
                    f"{relative}:{line}: {row['tag']} -> {row['rel']}, "
                    f"loader: {expected or 'not mapped'}"
                )

    assert not wrong, f"reference rows that disagree with the loader: {wrong}"


# Names that once were right and no longer are. The FAQ's migration section
# is the one place the old package name belongs.
_RETIRED = {
    "neo4ddi": "the package and repository are called ddigraph",
    "ensure-schema": "the command is ddigraph bootstrap",
    # Catches $FIXTURE, ${CODEBOOK_FIXTURE}, os.environ["CDI_FIXTURE"], getenv().
    "FIXTURE": "a test-harness variable; name a real file",
    "neo4j:latest": "pin the image; latest is no longer 5.x",
    "gds.similarity": "needs the GDS plugin; use vector.similarity.cosine",
    "createNodeIndex": "deprecated; use CREATE VECTOR INDEX",
    "SPARQLWrapper": "the rdf extra installs rdflib only",
}
#: The 0.5 graph and API names that 0.6 replaced. The upgrade guide names each
#: one, to say what replaces it; no other page may.
_RETIRED_IN_0_6 = {
    "fragment_id": "a DDI-L node is its urn, or ddi_id, agency and version",
    "variable_id": "a node's ID in its file is ddi_id",
    "cdi_id": "a DDI-CDI node's ID is ddi_id",
    "{id:": "match a node on ddi_id, dataset_id or key",
    "q.text": "question text is question_text",
    "dataset_ids": "dataset membership is the IN_DATASET edge",
    "HAS_ITEM": "grid and flow items are IN_GRID and IN_FLOW",
    "EntryPoint": "a Dataset node HAS_ENTRY_POINT its roots",
    "DDISchema": "the mapping spec is ddigraph.mm.load_spec()",
    "DDILoader": "ddigraph.load() loads every flavor",
    "DDIFragmentLoader": "ddigraph.load() loads every flavor",
    "GraphChunkWriter": "write the IR with ddigraph.lens.neo4j.Neo4jLens",
    "Neo4jGraphAdapter": "write the IR with ddigraph.lens.neo4j.Neo4jLens",
    "GraphWriteAdapter": "a backend is a lens (ddigraph.lens.Lens)",
    "AsyncFragmentGraphWriter": "write the IR with ddigraph.lens.neo4j.Neo4jLens",
    "ensure_schema": "the schema is ddigraph.bootstrap() or bootstrap_schema()",
    "node_key": "a node's key is node.key",
    "node_type": "NetworkX type labels are node_labels",
    "flatten_lists": "copy the NetworkX graph with plain values for GraphML",
    "--base-uri": "an RDF subject is the node's identity",
    "--include-cdi": "one schema serves every flavor",
    "--include-fragments": "one schema serves every flavor",
    "queue_maxsize": "removed with the 0.5 writers",
    "writer_concurrency": "removed with the 0.5 writers",
    "batch_metrics": "removed with the 0.5 writers",
    "write_retry": "the Neo4j driver retries each chunk's transaction",
    "metrics_namespace": "removed with ddigraph.metrics",
}
_RETIRED |= _RETIRED_IN_0_6
_RETIRED_ALLOWED = {("neo4ddi", "project/faq.md")} | {
    (name, "project/upgrading.md") for name in _RETIRED_IN_0_6
}


def _pages() -> list[Path]:
    pages = sorted(DOCS.rglob("*.md"))
    return [*pages, REPO_ROOT / "README.md"]


def _uses_retired(text: str, retired: str) -> bool:
    """Return whether ``text`` uses the retired name as a whole name.

    A name that starts or ends with a letter or digit must not run on into
    another one there: ``EntryPoint`` is retired, but the RDF predicate
    ``ddigraph:hasEntryPoint`` is not. An underscore ends a name, so
    ``FIXTURE`` still catches ``${CODEBOOK_FIXTURE}``.
    """
    before = r"(?<![A-Za-z0-9])" if retired[0].isalnum() else ""
    after = r"(?![A-Za-z0-9])" if retired[-1].isalnum() else ""
    return re.search(before + re.escape(retired) + after, text) is not None


@pytest.mark.parametrize(
    ("text", "retired", "found"),
    [
        # The RDF predicate is a name of its own, not the retired label.
        ("?dataset ddigraph:hasEntryPoint ?root .", "EntryPoint", False),
        ("MATCH (d:Dataset)-[:HAS_ENTRY_POINT]->(e:EntryPoint)", "EntryPoint", True),
        ("Each root is an EntryPoint node.", "EntryPoint", True),
        ("`EntryPoint`", "EntryPoint", True),
        # Its comment in _RETIRED: FIXTURE catches ${CODEBOOK_FIXTURE} too.
        ("xmllint ${CODEBOOK_FIXTURE}", "FIXTURE", True),
        ('os.environ["CDI_FIXTURE"]', "FIXTURE", True),
        ("print(q.text)", "q.text", True),
        ("MATCH (v {id: 'v1'})", "{id:", True),
        ("ddigraph export survey.xml --base-uri http://x/", "--base-uri", True),
    ],
)
def test_a_retired_name_is_found_only_as_a_whole_name(text: str, retired: str, found: bool) -> None:
    assert _uses_retired(text, retired) is found


@pytest.mark.parametrize("retired", sorted(_RETIRED))
def test_docs_do_not_use_retired_names(retired: str) -> None:
    """Grep for names that once were right, so they cannot creep back."""
    offenders = []
    for page in _pages():
        relative = page.relative_to(REPO_ROOT).as_posix()
        if any(name == retired and relative.endswith(suffix) for name, suffix in _RETIRED_ALLOWED):
            continue
        if _uses_retired(page.read_text(encoding="utf-8"), retired):
            offenders.append(relative)

    assert not offenders, f"{retired!r} ({_RETIRED[retired]}) found in: {offenders}"


# ``config.py`` ignores ``NEO4DDI_*`` since 0.4.0. Its DeprecationWarning
# never reaches a CLI user, who silently connects to the defaults instead.
# So a sentence may name the old prefix only to say it is gone. This has no
# FAQ exemption: the migration guide is where the claim did the most harm.
_STILL_WORKS = re.compile(
    r"still|recogni[sz]|backward|legacy|deprecated|toujours|reconna[iî]|reconnu"
    r"|compatibilit|obsol[eè]t|h[ée]rit",
    re.IGNORECASE,
)
_IS_GONE = re.compile(
    r"removed|ignored|no longer|retir[ée]|supprim[ée]|ignor[ée]|n'est plus|ne sont plus",
    re.IGNORECASE,
)


def _sentences(text: str) -> Iterator[str]:
    """Yield each sentence of a page, with line breaks and indents folded."""
    for paragraph in re.split(r"\n[ \t]*\n", text):
        folded = " ".join(paragraph.split())
        yield from re.split(r"(?<=[.!?])\s+", folded)


def _claims_the_old_prefix_works(sentence: str) -> bool:
    """True when a sentence names ``NEO4DDI_`` as working and not as gone."""
    return (
        "NEO4DDI_" in sentence
        and bool(_STILL_WORKS.search(sentence))
        and not _IS_GONE.search(sentence)
    )


def test_old_prefix_claims_are_recognised() -> None:
    """The phrasings the 0.5.1 review found, and the fixes it asked for."""
    for claim in (
        "The `DDIGRAPH_` prefix is now preferred, but `NEO4DDI_` is still recognized:",
        "ddigraph also recognizes the `NEO4DDI_` and bare `NEO4J_` prefixes.",
        '#   "legacy NEO4DDI_* variables"',
        "de `NEO4DDI_*` à `DDIGRAPH_*` (l'ancien préfixe fonctionne toujours mais est obsolète)",
    ):
        assert _claims_the_old_prefix_works(claim), claim
    for fix in (
        "The `NEO4DDI_` prefix was removed in 0.4.0 and is ignored; rename every variable:",
        "de `NEO4DDI_*` à `DDIGRAPH_*` (l'ancien préfixe est ignoré depuis la version 0.4.0)",
        "export NEO4DDI_NEO4J_URI=bolt://localhost:7687",
        "Bare `NEO4J_` names are still recognized.",
    ):
        assert not _claims_the_old_prefix_works(fix), fix


def test_docs_do_not_say_the_old_prefix_still_works() -> None:
    """A reader who keeps ``NEO4DDI_*`` gets the defaults and no visible warning."""
    offenders = [
        f"{page.relative_to(REPO_ROOT).as_posix()}: {sentence}"
        for page in _pages()
        if page.name != "changelog.md"  # release notes describe their own release
        for sentence in _sentences(page.read_text(encoding="utf-8"))
        if _claims_the_old_prefix_works(sentence)
    ]

    assert not offenders, f"NEO4DDI_ was removed in 0.4.0 and is ignored: {offenders}"


_DEMO_PATH = re.compile(r"demo/[\w*.-]+\.py")


def test_demo_scripts_the_docs_name_exist() -> None:
    """0.5.1 removed most ``demo/load_*.py`` scripts; the docs kept citing them."""
    missing = []
    for page in _pages():
        for path in _DEMO_PATH.findall(page.read_text(encoding="utf-8")):
            if not (REPO_ROOT / path).is_file():
                missing.append(f"{page.relative_to(REPO_ROOT).as_posix()}: {path}")

    assert not missing, f"docs name demo scripts that do not exist: {missing}"


_LIVE_URI = os.environ.get("DOCS_NEO4J_URI")


def statements(source: str) -> list[str]:
    """Split a block into the statements Neo4j Browser would run.

    A ``;`` ends a statement only at the end of a line, and only outside a
    string or comment.
    """
    masked = _LITERAL.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), source)
    parts: list[str] = []
    start = 0
    for match in _SEMICOLON.finditer(masked):
        parts.append(source[start : match.start()])
        start = match.end()
    parts.append(source[start:])
    return [part.strip() for part in parts if strip_literals(part).strip()]


def test_statements_split_on_semicolons_only() -> None:
    """A block without ``;`` is one statement, so EXPLAIN rejects a paste-up."""
    assert statements("MATCH (n) RETURN n;\n\n// two\nMATCH (m) RETURN m;") == [
        "MATCH (n) RETURN n",
        "// two\nMATCH (m) RETURN m",
    ]
    assert len(statements("MATCH (n) RETURN n\nMATCH (m) RETURN m")) == 1


def test_statements_ignore_semicolons_in_comments_and_strings() -> None:
    """A ``;`` that ends a comment or sits in a string ends no statement."""
    assert len(statements("MATCH (n) RETURN 'x' // a;\nMATCH (m) RETURN m")) == 1
    assert statements("RETURN 'a;\nb' AS s;\nRETURN 1") == ["RETURN 'a;\nb' AS s", "RETURN 1"]
    assert statements("MATCH (n) RETURN n; // first\nRETURN 2;") == [
        "MATCH (n) RETURN n",
        "RETURN 2",
    ]


@pytest.fixture(scope="module")
def neo4j_session() -> Iterator[Any]:
    """A session on the server ``DOCS_NEO4J_URI`` names."""
    if not _LIVE_URI:
        pytest.skip("set DOCS_NEO4J_URI to plan the docs' Cypher on a live server")
    from neo4j import GraphDatabase

    user, _, password = os.environ.get("DOCS_NEO4J_AUTH", "neo4j/password").partition("/")
    with (
        GraphDatabase.driver(_LIVE_URI, auth=(user, password)) as driver,
        driver.session() as session,
    ):
        yield session


@pytest.mark.parametrize("block", _STATEMENTS, ids=_block_id)
def test_cypher_plans_on_a_live_server(block: CypherBlock, neo4j_session: Any) -> None:
    """Every statement must be one Neo4j accepts, exactly as printed."""
    for statement in statements(block.source):
        neo4j_session.run(f"EXPLAIN {statement}").consume()


# Code is not a link, so fenced blocks and inline code are left out.
_CODE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1|`[^`\n]+`", re.MULTILINE | re.DOTALL)
# ``[text](target)``, ``[text](target "title")``, ``[text](<target>)``,
# ``![alt](image)``.
_INLINE_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)")
# ``[ref]: target``, but not a ``[^1]:`` footnote.
_LINK_DEFINITION = re.compile(r"^ {0,3}\[(?!\^)[^\]]+\]:\s*<?([^\s>]+)", re.MULTILINE)


def _link_targets(markdown: str) -> list[str]:
    """Return every inline and reference-definition link target."""
    text = _CODE.sub("", markdown)
    return [*_INLINE_LINK.findall(text), *_LINK_DEFINITION.findall(text)]


def test_link_targets_cover_every_link_form() -> None:
    """Titled links and reference definitions once slipped past this check."""
    assert _link_targets(
        '[a](LICENSE "License") [b](<https://x.org>) ![c](docs/c.png)\n'
        "[d]: docs/en/index.md\n[^1]: a footnote\n`[e](inline.md)`\n"
        "```markdown\n[f](fenced.md)\n```\n"
    ) == ["LICENSE", "https://x.org", "docs/c.png", "docs/en/index.md"]


def test_readme_links_are_absolute() -> None:
    """PyPI renders the README on pypi.org, where a relative link is a 404."""
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    relative = [
        target
        for target in _link_targets(text)
        if not target.startswith(("http://", "https://", "mailto:", "#"))
    ]

    assert not relative, f"README.md links that break on PyPI: {relative}"
