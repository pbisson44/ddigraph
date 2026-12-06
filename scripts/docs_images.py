r"""Take the docs' pictures: the same graph in each backend's own viewer.

The training curriculum (``docs/<lang>/curriculum/``) and the backend demos
page (``docs/<lang>/backends/demos.md``) show a graph as a reader sees it
after a load: in Neo4j Browser, in gremlin-visualizer over Gremlin Server, and
drawn by NetworkX with matplotlib. The curriculum also shows the page
``ddigraph preview --format html`` writes, and the demos page shows each table
backend's query with its result. This script loads the sample files into a
Neo4j and a Gremlin Server, runs each picture's query in its viewer, gives
each node type its colour and caption, and saves a PNG for each picture in
``docs/en/curriculum/images/`` or, for a ``demo-`` picture,
``docs/en/backends/images/``, with the same file in ``docs/fr/`` (both sites
must hold the same files). ``demo/demo.md`` shows the English demo pictures.
It is run by hand when a picture should change, like ``make
check-metamodel``; nothing in CI needs it.

It needs Playwright and matplotlib, which are not project dependencies, and
servers that it may fill. Use throwaway ones, never your own database: a
Neo4j 5 with no password, so Browser connects at once, a Gremlin Server, and
gremlin-visualizer (https://github.com/prabushitha/gremlin-visualizer), the
open-source viewer the Gremlin pictures show, since Gremlin Server has none:

    docker run -d --rm --name ddigraph-shots -p 7475:7474 -p 7688:7687 \
        -e NEO4J_AUTH=none -e NEO4J_server_bolt_advertised__address=localhost:7688 neo4j:5
    docker run -d --rm --name ddigraph-gremlin -p 8182:8182 tinkerpop/gremlin-server:3.8.2
    docker run -d --rm --name ddigraph-gviz -p 3000:3000 -p 3001:3001 \
        prabushitha/gremlin-visualizer:latest
    uv run --with playwright --with matplotlib --with scipy python scripts/docs_images.py \
        --gremlin-host "$(docker inspect -f \
            '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' ddigraph-gremlin)"
    docker stop ddigraph-shots ddigraph-gremlin ddigraph-gviz

Every graph picture comes out at one size, with a legend strip under the
graph that names each colour, so a reader can switch between the Neo4j,
Gremlin and NetworkX tabs without the page moving, and read each picture
alone. ``--gremlin-host`` is Gremlin Server's address as the viewer's
container sees it. ``--chromium`` names a Chromium to use instead of Playwright's own (for
example ``/opt/pw-browsers/chromium``), ``--only`` takes one picture, and ``--set`` takes
the curriculum's pictures or the demos'. The demos' table pictures run their SQL on
the PostgreSQL that ``--postgres`` names, or on DuckDB in memory without it.

Exit codes:
  0 - every picture was written
  1 - a picture failed; the error says which
"""

from __future__ import annotations

import argparse
import itertools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "tests" / "fixtures"
DEMO = REPO_ROOT / "demo"
LANGUAGES = ("en", "fr")


def _folders(name: str) -> dict[str, Path]:
    """Return the folder of a picture, by language: the demos' or the curriculum's."""
    part = ("backends", "images") if name.startswith("demo-") else ("curriculum", "images")
    return {lang: REPO_ROOT.joinpath("docs", lang, *part) for lang in LANGUAGES}


#: The graph area of every graph picture, in pixels: Neo4j Browser's result
#: frame at a 1300 x 820 window and a device scale factor of 1.5.
GRAPH_SIZE = (1314, 927)

#: vis-network's default group colours (fill, border), which gremlin-visualizer
#: gives each vertex label in the order the labels first appear in a result.
VIS_GROUPS = (
    ("#97C2FC", "#2B7CE9"),
    ("#FFFF00", "#FFA500"),
    ("#FB7E81", "#FA0A10"),
    ("#7BE141", "#41A906"),
    ("#EB7DF4", "#E129F0"),
    ("#AD85E4", "#7C29F0"),
    ("#FFA807", "#C37F00"),
    ("#6E6EFD", "#4220FB"),
    ("#FFC0CB", "#FD5A77"),
    ("#C2FABC", "#74D66A"),
)

#: Neo4j Browser's palette; each type gets one, so a picture reads at a glance.
BLUE, CYAN, ORANGE, GREEN, PINK, YELLOW, PURPLE = (
    "#4C8EDA",
    "#57C7E3",
    "#F79767",
    "#8DCC93",
    "#ECB5C9",
    "#FFC454",
    "#C990C0",
)


@dataclass(frozen=True)
class Style:
    """How one node type is drawn: its colour and the property shown as its caption."""

    color: str
    caption: str = "label"


@dataclass(frozen=True)
class Graph:
    """A picture of a query's result in Neo4j Browser."""

    name: str
    cypher: str
    styles: dict[str, Style] = field(default_factory=dict)
    view: str = "Graph"
    #: Browser's layout: a chain or a tree reads best "Hierarchical", top to bottom.
    layout: str = "Force-based"


@dataclass(frozen=True)
class Gremlin:
    """A picture of a traversal's result in gremlin-visualizer."""

    name: str
    gremlin: str
    styles: dict[str, Style]


@dataclass(frozen=True)
class NetworkX:
    """A picture of part of a dataset's NetworkX graph, drawn with matplotlib."""

    name: str
    dataset: str
    select: Callable[[Any], set[str]]
    styles: dict[str, Style]
    #: ``"spring"`` finds a clear spring layout; ``"tree"`` draws a tree from its root, down;
    #: ``"rows"`` puts each node on its type's row, as ``rows`` gives them.
    layout: str = "spring"
    #: For ``"rows"``: the node types on each row, from the top; none puts each
    #: node on the row of its depth.
    rows: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class Preview:
    """A picture of the page ``ddigraph preview --format html`` writes for a file."""

    name: str
    source: str


@dataclass(frozen=True)
class Table:
    """A picture of a demo's query and its result, for a backend without a graph viewer.

    ``backend`` names the script ``demo/backend_<backend>.py``.
    """

    name: str
    backend: str
    flavor: str


Shot = Graph | Gremlin | NetworkX | Preview | Table


#: Module 16's new variable WORK, as its Exercise 4 adds it to the survey.
WORK_VARIABLE = """<Fragment><l:Variable isUniversallyUnique="true">
<r:URN>urn:ddi:example.nso:var-work:1</r:URN>
<r:Agency>example.nso</r:Agency><r:ID>var-work</r:ID><r:Version>1</r:Version>
<l:VariableName><r:String xml:lang="en">WORK</r:String></l:VariableName>
<r:Label><r:Content xml:lang="en">Worked last week</r:Content></r:Label>
<r:UniverseReference><r:URN>urn:ddi:example.nso:universe-persons15:1</r:URN>\
<r:TypeOfObject>Universe</r:TypeOfObject></r:UniverseReference>
<r:ConceptReference><r:URN>urn:ddi:example.nso:concept-labour:1</r:URN>\
<r:TypeOfObject>Concept</r:TypeOfObject></r:ConceptReference>
<r:QuestionReference><r:URN>urn:ddi:example.nso:q-work:1</r:URN>\
<r:TypeOfObject>QuestionItem</r:TypeOfObject></r:QuestionReference>
<l:VariableRepresentation><r:CodeRepresentation><r:CodeListReference>\
<r:URN>urn:ddi:example.nso:cl-yesno:1</r:URN>
<r:TypeOfObject>CodeList</r:TypeOfObject></r:CodeListReference></r:CodeRepresentation>\
</l:VariableRepresentation>
</l:Variable></Fragment>"""


def _survey_plus(text: str) -> str:
    """Module 16's survey: the DDI-L sample with the variable ``WORK`` added."""
    return text.replace("</FragmentInstance>", WORK_VARIABLE + "</FragmentInstance>")


def _own_agency(text: str) -> str:
    """Module 17's copy of the survey, under an agency of its own, as its section 2 makes it."""
    return text.replace("example.nso", "m17.example.nso")


@dataclass(frozen=True)
class Dataset:
    """A file the pictures read, loaded under the dataset ID its module uses."""

    fixture: str
    edit: Callable[[str], str] | None = None


#: The datasets the pictures read, by the dataset ID the modules load them under.
DATASETS = {
    "m07-codebook": Dataset("lfs_codebook.xml"),
    "m09-survey": Dataset("lfs_lifecycle.xml"),
    "m16-survey": Dataset("lfs_lifecycle.xml", _survey_plus),
    "m17-survey": Dataset("lfs_lifecycle.xml", _own_agency),
    # The backend demos' datasets, as demo/backend_*.py load them.
    "demo-lfs-codebook": Dataset("lfs_codebook.xml"),
    "demo-lfs-lifecycle": Dataset("lfs_lifecycle.xml"),
    "demo-lfs-cdi": Dataset("lfs_cdi.xml"),
}


def _dataset_file(dataset_id: str, folder: Path) -> Path:
    """Return the file a dataset is read from, written to ``folder`` if it is an edited copy."""
    dataset = DATASETS[dataset_id]
    path = FIXTURES / dataset.fixture
    if dataset.edit is None:
        return path
    copy = folder / f"{dataset_id}.xml"
    copy.write_text(dataset.edit(path.read_text(encoding="utf-8")), encoding="utf-8")
    return copy


def _types(graph: Any, node: str) -> list[str]:
    """Return a NetworkX node's type labels."""
    labels: list[str] = graph.nodes[node]["node_labels"]
    return labels


def _out(graph: Any, node: str, *kinds: str) -> list[str]:
    """Return the ends of a NetworkX node's outgoing edges of these types."""
    return [end for _, end, key in graph.out_edges(node, keys=True) if key[0] in kinds]


def _named(graph: Any, label: str, *names: str) -> set[str]:
    """Return the nodes with this type label and one of these names."""
    return {
        node
        for node in graph
        if label in _types(graph, node) and graph.nodes[node].get("name") in names
    }


#: The variables Module 7's picture shows.
M07_VARIABLES = ("SEX", "ILOSTAT", "HOURS")


def _variables_and_neighbours(graph: Any) -> set[str]:
    """Module 7's picture: SEX, ILOSTAT and HOURS, and every node they point at but the Dataset."""
    variables = _named(graph, "Variable", *M07_VARIABLES)
    ends = {end for _, end, _ in graph.out_edges(variables, keys=True)}
    return variables | {end for end in ends if "Dataset" not in _types(graph, end)}


#: The code list Module 9's picture shows: Yes or no.
YES_NO = "urn:ddi:example.nso:cl-yesno:1"


def _code_list_categories(graph: Any) -> set[str]:
    """Module 9's picture: Yes or no, its codes and categories, and the questions that use it."""
    (code_list,) = (node for node in graph if graph.nodes[node].get("urn") == YES_NO)
    codes = set(_out(graph, code_list, "CONTAINS"))
    categories = {end for node in codes for end in _out(graph, node, "HAS_CATEGORY")}
    questions = {
        start
        for start, _, key in graph.in_edges(code_list, keys=True)
        if key[0] == "USES_CODELIST" and "QuestionItem" in _types(graph, start)
    }
    return {code_list} | codes | categories | questions


#: The concepts Module 17's picture shows.
M17_CONCEPTS = ("Demographic characteristics", "Labour market status")


def _asked_variables(graph: Any) -> set[str]:
    """Module 17's picture: each variable with a question and one of two concepts, and those."""
    keep: set[str] = set()
    for node in graph:
        if "Variable" not in _types(graph, node):
            continue
        questions = set(_out(graph, node, "REFERENCES_QUESTION"))
        concepts = {
            end
            for end in _out(graph, node, "USES_CONCEPT")
            if graph.nodes[end].get("label") in M17_CONCEPTS
        }
        if questions and concepts:
            keep |= {node} | questions | concepts
    return keep


def _survey_trace(graph: Any) -> set[str]:
    """Module 16's picture: ILOSTAT, its questions, their code lists, codes and categories."""
    variables = _named(graph, "Variable", "ILOSTAT")
    sources = variables | {
        end for node in variables for end in _out(graph, node, "REFERENCES_QUESTION")
    }
    lists = {end for node in sources for end in _out(graph, node, "USES_CODELIST")}
    codes = {end for node in lists for end in _out(graph, node, "CONTAINS")}
    categories = {end for node in codes for end in _out(graph, node, "HAS_CATEGORY")}
    return sources | lists | codes | categories


CODEBOOK_STYLES = {
    "Variable": Style(BLUE, "name"),
    "Concept": Style(CYAN),
    "Category": Style(ORANGE),
    "Universe": Style(GREEN),
    "Question": Style(PINK, "question_text"),
    "DataFile": Style(YELLOW, "name"),
}
CODE_LIST_STYLES = {
    "QuestionItem": Style(PINK, "name"),
    "CodeList": Style(PURPLE),
    "Code": Style(YELLOW, "value"),
    "Category": Style(ORANGE),
}
SURVEY_STYLES = {
    "Variable": Style(BLUE, "name"),
    "QuestionItem": Style(PINK, "name"),
    "CodeList": Style(PURPLE),
    "Code": Style(YELLOW, "value"),
    "Category": Style(ORANGE),
}
QUESTION_STYLES = {
    "Variable": Style(BLUE, "name"),
    "Concept": Style(CYAN),
    "QuestionItem": Style(PINK, "name"),
}

#: The demos' backends with no graph viewer: a picture shows the query and its result.
TABLE_BACKENDS = {"pandas": "pandas", "postgresql": "PostgreSQL", "rdf": "RDF and SPARQL"}

#: Each picture, named as its module's ``<!-- image: name | ... -->`` line names it.
#: A ``gremlin-`` or ``networkx-`` picture is the ``neo4j-`` one in that backend.
SHOTS: list[Shot] = [
    Preview("preview-html-page", "lfs_lifecycle.xml"),
    Graph(
        "neo4j-codebook-graph",
        "MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'}) "
        "WHERE v.name IN ['SEX', 'ILOSTAT', 'HOURS'] "
        "MATCH p = (v)-[r]->(x) WHERE type(r) <> 'IN_DATASET' RETURN p",
        CODEBOOK_STYLES,
    ),
    Gremlin(
        "gremlin-codebook-graph",
        "g.V().has('Dataset','dataset_id','m07-codebook').in('IN_DATASET').hasLabel('Variable')"
        ".has('name', within('SEX','ILOSTAT','HOURS'))"
        ".union(identity(), out().not(hasLabel('Dataset'))).dedup()",
        CODEBOOK_STYLES,
    ),
    NetworkX(
        "networkx-codebook-graph",
        "m07-codebook",
        _variables_and_neighbours,
        CODEBOOK_STYLES,
        "rows",
        (("Category", "Concept"), ("Variable",), ("Question", "Universe", "DataFile")),
    ),
    Graph(
        "neo4j-label-counts",
        "MATCH (n)-[:IN_DATASET]->(:Dataset {dataset_id: 'm07-codebook'}) "
        "UNWIND labels(n) AS label WITH label WHERE label <> 'DDINode' "
        "RETURN label, count(*) AS nodes ORDER BY nodes DESC, label LIMIT 5",
        view="Table",
    ),
    Graph(
        "neo4j-code-list-categories",
        "MATCH p = (q:QuestionItem)-[:USES_CODELIST]->"
        "(cl:CodeList {urn: 'urn:ddi:example.nso:cl-yesno:1'})"
        "-[:CONTAINS*0..1]->()-[:HAS_CATEGORY]->(cat:Category) RETURN p",
        CODE_LIST_STYLES,
    ),
    Gremlin(
        "gremlin-code-list-categories",
        "g.V().has('CodeList','urn','urn:ddi:example.nso:cl-yesno:1').union(identity(), "
        "out('CONTAINS'), out('HAS_CATEGORY'), out('CONTAINS').out('HAS_CATEGORY'), "
        "in('USES_CODELIST').hasLabel('QuestionItem')).dedup()",
        CODE_LIST_STYLES,
    ),
    NetworkX(
        "networkx-code-list-categories", "m09-survey", _code_list_categories, CODE_LIST_STYLES
    ),
    Graph(
        "neo4j-question-variables-concepts",
        "MATCH (q:QuestionItem)-[:IN_DATASET]->(:Dataset {dataset_id: 'm17-survey'}) "
        "MATCH path = (q)<-[:REFERENCES_QUESTION]-(v:Variable)-[:USES_CONCEPT]->(c:Concept) "
        "WHERE c.label IN ['Demographic characteristics', 'Labour market status'] "
        "OPTIONAL MATCH asked = (q)-[:USES_CONCEPT]->(c) RETURN path, asked",
        QUESTION_STYLES,
    ),
    Gremlin(
        "gremlin-question-variables-concepts",
        "g.V().has('Dataset','dataset_id','m17-survey').in('IN_DATASET').hasLabel('Variable')"
        ".where(out('USES_CONCEPT').has('ddi_label',within('Demographic characteristics',"
        "'Labour market status'))).union(identity(),out('REFERENCES_QUESTION','USES_CONCEPT'))"
        ".dedup()",
        QUESTION_STYLES,
    ),
    NetworkX(
        "networkx-question-variables-concepts", "m17-survey", _asked_variables, QUESTION_STYLES
    ),
    Graph(
        "neo4j-capstone-survey",
        "MATCH (v:Variable {name: 'ILOSTAT'})-[:IN_DATASET]->(:Dataset {dataset_id: 'm16-survey'}) "
        "MATCH p = (v)-[:REFERENCES_QUESTION*0..1]->()-[:USES_CODELIST]->(:CodeList)"
        "-[:CONTAINS]->(:Code)-[:HAS_CATEGORY]->(:Category) RETURN p",
        SURVEY_STYLES,
        layout="Hierarchical",
    ),
    Gremlin(
        "gremlin-capstone-survey",
        "g.V().has('Dataset','dataset_id','m16-survey').in('IN_DATASET')"
        ".has('Variable','name','ILOSTAT').union(identity(), out('REFERENCES_QUESTION'), "
        "out('USES_CODELIST'), out('REFERENCES_QUESTION').out('USES_CODELIST')).dedup()"
        ".union(identity(), out('CONTAINS'), out('CONTAINS').out('HAS_CATEGORY')).dedup()",
        SURVEY_STYLES,
    ),
    NetworkX(
        "networkx-capstone-survey",
        "m16-survey",
        _survey_trace,
        SURVEY_STYLES,
        "rows",
    ),
]


#: The variable the backend demos ask about, and in each flavor: its dataset, its
#: type label, and the chains of edges from it to the nodes its pictures show.
DEMO_VARIABLE = "ILOSTAT"
_TO_LIST = ["TAKES_SUBSTANTIVE_VALUES_FROM", "TAKES_VALUES_FROM"]
DEMO_FLAVORS: dict[str, tuple[str, str, list[list[str]]]] = {
    "codebook": (
        "demo-lfs-codebook",
        "Variable",
        [["USES_CATEGORY"]],
    ),
    "lifecycle": (
        "demo-lfs-lifecycle",
        "Variable",
        [["USES_CODELIST", "CONTAINS", "HAS_CATEGORY"]],
    ),
    "cdi": (
        "demo-lfs-cdi",
        "CDIInstanceVariable",
        [[*_TO_LIST, "HAS_CODE", "DENOTES"], [*_TO_LIST, "HAS_CODE", "USES"]],
    ),
}

#: The demos' colours: a type has the same colour in every flavor.
BEIGE = "#D9C8AE"
DEMO_STYLES = {
    "Variable": Style(BLUE, "name"),
    "CDIInstanceVariable": Style(BLUE, "name"),
    "CDIValueDomain": Style(GREEN),
    "CodeList": Style(PURPLE),
    "CDICodeList": Style(PURPLE, "name"),
    "Code": Style(YELLOW, "value"),
    "CDICode": Style(YELLOW, "ddi_id"),
    "CDIGenericEntity": Style(BEIGE, "value"),
    "Category": Style(ORANGE),
    "CDICategory": Style(ORANGE),
}


def _demo_cypher(flavor: str) -> str:
    """Return the Cypher of a demo's Neo4j picture: the chains' nodes, and every edge among them."""
    dataset, label, chains = DEMO_FLAVORS[flavor]
    paths = [
        f"MATCH p{index} = (v)" + "".join(f"-[:{kind}]->()" for kind in chain)
        for index, chain in enumerate(chains)
    ]
    found = " + ".join(f"collect(nodes(p{index}))" for index in range(len(chains)))
    return (
        f"MATCH (v:{label} {{name: '{DEMO_VARIABLE}'}})"
        f"-[:IN_DATASET]->(:Dataset {{dataset_id: '{dataset}'}}) "
        + " ".join(paths)
        + f" WITH {found} AS paths UNWIND paths AS path UNWIND path AS a"
        " WITH collect(DISTINCT a) AS keep"
        " UNWIND keep AS a MATCH p = (a)-[r]->(b) WHERE b IN keep RETURN p"
    )


def _demo_gremlin(flavor: str) -> str:
    """Return the traversal of a demo's Gremlin picture: the variable and each chain's nodes."""
    dataset, label, chains = DEMO_FLAVORS[flavor]
    steps = list(
        dict.fromkeys(
            ".".join(f"out('{kind}')" for kind in chain[: end + 1])
            for chain in chains
            for end in range(len(chain))
        )
    )
    return (
        f"g.V().has('Dataset','dataset_id','{dataset}').in('IN_DATASET')"
        f".has('{label}','name','{DEMO_VARIABLE}')"
        f".union(identity(), {', '.join(steps)}).dedup()"
    )


def _demo_select(flavor: str) -> Callable[[Any], set[str]]:
    """Return the selector of a demo's NetworkX picture: the variable and each chain's nodes."""
    _, label, chains = DEMO_FLAVORS[flavor]

    def select(graph: Any) -> set[str]:
        (start,) = (
            node
            for node in graph
            if label in _types(graph, node) and graph.nodes[node].get("name") == DEMO_VARIABLE
        )
        keep = {start}
        for chain in chains:
            frontier = {start}
            for kind in chain:
                frontier = {end for node in frontier for end in _out(graph, node, kind)}
                keep |= frontier
        return keep

    return select


def _demo_shots(flavor: str, dataset: str) -> list[Shot]:
    """Return one flavor's demo pictures: each backend's."""
    return [
        Graph(f"demo-neo4j-{flavor}", _demo_cypher(flavor), DEMO_STYLES),
        Gremlin(f"demo-gremlin-{flavor}", _demo_gremlin(flavor), DEMO_STYLES),
        NetworkX(f"demo-networkx-{flavor}", dataset, _demo_select(flavor), DEMO_STYLES, "tree"),
        *(Table(f"demo-{backend}-{flavor}", backend, flavor) for backend in TABLE_BACKENDS),
    ]


#: The demos' pictures: each backend, in each flavor.
SHOTS += [
    shot
    for flavor, (dataset, _, _) in DEMO_FLAVORS.items()
    for shot in _demo_shots(flavor, dataset)
]


def _ddigraph() -> list[str]:
    """The command that runs ddigraph's CLI with this interpreter."""
    return [sys.executable, "-c", "from ddigraph.cli import main; main()"]


def load(bolt: str) -> None:
    """Load the pictures' datasets into the Neo4j at ``bolt``, replacing any earlier copy.

    Raises:
        subprocess.CalledProcessError: If ``ddigraph`` fails.
    """
    env = dict(os.environ, DDIGRAPH_NEO4J_URI=bolt)
    env.setdefault("DDIGRAPH_NEO4J_USER", "neo4j")
    env.setdefault("DDIGRAPH_NEO4J_PASSWORD", "unused")
    ddigraph = _ddigraph()
    subprocess.run([*ddigraph, "bootstrap"], check=True, env=env, cwd=REPO_ROOT)
    with tempfile.TemporaryDirectory() as folder:
        for dataset_id in DATASETS:
            path = _dataset_file(dataset_id, Path(folder))
            subprocess.run(
                [*ddigraph, "load", str(path), "--dataset-id", dataset_id, "--replace"],
                check=True,
                env=env,
                cwd=REPO_ROOT,
            )


def load_gremlin(url: str) -> None:
    """Write the pictures' datasets to the Gremlin Server at ``url``; a write is an upsert."""
    from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
    from gremlin_python.process.anonymous_traversal import traversal

    from ddigraph.backends.gremlin import write_gremlin

    connection = DriverRemoteConnection(url, "g")
    try:
        g = traversal().with_(connection)
        with tempfile.TemporaryDirectory() as folder:
            for dataset_id in DATASETS:
                write_gremlin(g, _dataset_file(dataset_id, Path(folder)), dataset_id=dataset_id)
    finally:
        connection.close()


def _dismiss(page: Any) -> None:
    """Close Browser's tips, which pop up over the first frames."""
    while page.get_by_role("button", name="Dismiss").count():
        page.get_by_role("button", name="Dismiss").first.click()
        time.sleep(0.4)


def _run(page: Any, cypher: str) -> None:
    """Type a query into Browser's editor and run it."""
    editor = page.locator("[data-testid='main-editor'] .cm-content")
    editor.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.insert_text(cypher)
    page.keyboard.press("Escape")  # the autocomplete list
    page.get_by_test_id("run-button").click()
    time.sleep(4)
    _dismiss(page)
    # Empty the editor, so a long query does not push the result frame off the page.
    editor.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.press("Escape")
    time.sleep(1)


#: The node size Browser draws, in pixels, from the sizes its style panel offers.
BROWSER_NODE_SIZE = 60


def _style(page: Any, frame: Any, label: str, style: Style) -> bool:
    """Give one label its colour, a large size and its caption, from its chip.

    A large node leaves room for a caption; a larger one crowds out the edges' types.

    Returns:
        Whether the result holds the label, so that it has a chip.
    """
    chip = frame.get_by_text(re.compile(rf"^{re.escape(label)} \(\d+\)$"))
    if not chip.count():
        return False
    chip.first.click()
    time.sleep(0.4)
    page.get_by_label(f"select-color-{style.color}").click()
    page.get_by_label(f"select-size-{BROWSER_NODE_SIZE}px").click()
    page.get_by_text(style.caption, exact=True).last.click()
    page.keyboard.press("Escape")
    time.sleep(0.3)
    return True


def _priority_item(page: Any, label: str) -> Any:
    """Return a label's row in the styling-priority list, not the same word in the query."""
    column = page.get_by_text("DDINode", exact=True).first.bounding_box()["x"]
    matches = page.get_by_text(label, exact=True)
    for index in range(matches.count()):
        box = matches.nth(index).bounding_box()
        if box and abs(box["x"] - column) < 3:
            return matches.nth(index)
    raise RuntimeError(f"{label} is not in Browser's styling priority list")


def _above_ddinode(page: Any, label: str, attempts: int = 4) -> None:
    """Drag a label above ``DDINode`` in the styling priority, so its colour wins.

    Every ddigraph node also carries ``DDINode``, which Browser styles first.

    Raises:
        RuntimeError: If the label is still below ``DDINode`` after the attempts.
    """
    for _ in range(attempts):
        item = _priority_item(page, label)
        item.scroll_into_view_if_needed()
        time.sleep(0.3)
        box = item.bounding_box()
        top = page.get_by_text("DDINode", exact=True).first.bounding_box()
        if box["y"] < top["y"]:
            return
        handle_x = box["x"] - 28
        page.mouse.move(handle_x, box["y"] + box["height"] / 2)
        page.mouse.down()
        y = box["y"]
        while y > top["y"] - 5:
            y -= 15
            page.mouse.move(handle_x, y)
            time.sleep(0.03)
        time.sleep(1.0)
        top = page.get_by_text("DDINode", exact=True).first.bounding_box()
        page.mouse.move(handle_x, top["y"] - 4, steps=10)
        time.sleep(0.4)
        page.mouse.up()
        time.sleep(0.6)
    raise RuntimeError(f"could not move {label} above DDINode in Browser's styling priority")


def _ink_box(png: bytes, masks: list[tuple[float, float, float, float]]) -> Any:
    """Return the box around what is drawn on a screenshot, and its size, or None.

    ``masks`` are boxes to leave out, such as buttons drawn over the graph.
    """
    import io

    from PIL import Image, ImageChops, ImageDraw  # type: ignore[import-not-found,unused-ignore]

    with Image.open(io.BytesIO(png)) as image:
        picture = image.convert("RGB")
    background = picture.getpixel((2, 2))
    draw = ImageDraw.Draw(picture)
    for box in masks:
        draw.rectangle(box, fill=background)
    ink = ImageChops.difference(picture, Image.new("RGB", picture.size, background)).convert("L")
    box = ink.point(lambda value: 255 if value > 30 else 0).getbbox()
    return None if box is None else (*box, picture.width, picture.height)


def _fill(page: Any, frame: Any, share: float = 0.8, steps: int = 8) -> None:
    """Zoom Browser's graph in until it fills ``share`` of the frame, so its text is readable.

    "Zoom to fit" leaves a small graph small. Each step zooms in, and a step
    that makes the graph touch the frame's edge is taken back.
    """
    canvas = frame.locator("canvas").first
    for _ in range(steps):
        origin = canvas.bounding_box()
        scale = 1.5  # the page's device scale factor
        masks = []
        # The buttons drawn over the graph, with the toolbar around them.
        for name in ("Zoom in", "Toggle graph details panel", "Select gesture"):
            box = frame.get_by_label(name).first.bounding_box()
            if box:
                left = (box["x"] - origin["x"] - 160) * scale
                top = (box["y"] - origin["y"] - 12) * scale
                right = (box["x"] - origin["x"] + box["width"] + 200) * scale
                bottom = (box["y"] - origin["y"] + box["height"] + 12) * scale
                masks.append((left, top, right, bottom))
        found = _ink_box(canvas.screenshot(), masks)
        if found is None:
            return
        left, top, right, bottom, width, height = found
        if (
            left < 0.02 * width
            or top < 0.02 * height
            or right > 0.98 * width
            or bottom > 0.98 * height
        ):
            frame.get_by_label("Zoom out").click()
            time.sleep(0.8)
            return
        if right - left > share * width or bottom - top > share * height:
            return
        frame.get_by_label("Zoom in").click()
        time.sleep(0.8)


def graph(page: Any, shot: Graph, out: Path) -> None:
    """Run a picture's query in Browser, style it, and save the result frame.

    A graph hides Browser's details panel, so the graph gets the whole frame,
    and gets the legend strip the other viewers' pictures get. A table is
    taken in a narrow window, so that its columns fill the frame.
    """
    if shot.view != "Graph":
        page.set_viewport_size({"width": 900, "height": 560})
    _run(page, shot.cypher)
    frame = page.get_by_test_id("frame").first
    if shot.view != "Graph":
        frame.get_by_text(shot.view, exact=True).click()
        time.sleep(1)
    present = []
    if shot.styles:
        # Browser remembers a hidden details panel from the last frame; its chips are in it.
        if not page.get_by_label("Update styling priority").count():
            frame.get_by_label("Toggle graph details panel").click()
            time.sleep(1)
        present = [
            label for label, style in shot.styles.items() if _style(page, frame, label, style)
        ]
        page.get_by_label("Update styling priority").click()
        time.sleep(0.8)
        for label in present:
            _above_ddinode(page, label)
        page.get_by_label("Update styling priority").click()
        time.sleep(0.8)
        frame.get_by_label("Toggle graph details panel").click()
        time.sleep(1)
        frame.get_by_label("Select layout").click()
        time.sleep(0.5)
        page.get_by_text(f"{shot.layout} layout", exact=True).click()
        time.sleep(2)
        frame.get_by_label("Zoom to fit").click()
        time.sleep(2)
        _fill(page, frame)
    page.mouse.move(5, 5)  # no tooltip in the picture
    time.sleep(0.5)
    frame.screenshot(path=str(out))
    if shot.view != "Graph":
        page.set_viewport_size({"width": 1300, "height": 820})
    if present:
        _finish(out, _legend(shot.styles, present))


def _label_order(url: str, traversal: str) -> list[str]:
    """Return the vertex labels a traversal's result holds, in the order they first appear."""
    from gremlin_python.driver.client import Client

    client = Client(url, "g")
    try:
        labels = client.submit(f"{traversal}.label()").all().result()
    finally:
        client.close()
    return list(dict.fromkeys(labels))


def _check_colours(path: Path, colours: list[str]) -> None:
    """Fail unless each colour fills a node in a picture, as the legend will say it does.

    Raises:
        RuntimeError: If a colour is missing, so the viewer coloured the labels
            in another order than the legend assumes.
    """
    from PIL import Image  # type: ignore[import-not-found,unused-ignore]

    with Image.open(path) as image:
        counts = {
            "#{:02X}{:02X}{:02X}".format(*rgb): n
            for n, rgb in image.convert("RGB").getcolors(maxcolors=1 << 24) or []
        }
    missing = [colour for colour in colours if counts.get(colour.upper(), 0) < 200]
    if missing:
        raise RuntimeError(f"{path.name}: no node is filled with {', '.join(missing)}")


#: The width of the box the viewer's nodes are placed in, in its own units, by
#: the NetworkX picture's layout; its height keeps the NetworkX pictures' shape.
#: A tree's or rows' short edges between levels need a wider box, so that each
#: edge is longer than the type written along it.
VIEWER_WIDTH = {"spring": 760, "tree": 940, "rows": 940}

#: JavaScript that finds gremlin-visualizer's Redux store, which holds its
#: vis-network, through React's root.
VIEWER_STORE = """(() => {
    let fiber = document.getElementById("root")._reactRootContainer._internalRoot.current;
    while (fiber && !(fiber.memoizedProps && fiber.memoizedProps.store)) fiber = fiber.child;
    return fiber.memoizedProps.store;
})()"""

#: JavaScript that turns the viewer's physics off, as its own switch does,
#: moves each node to its place, by its ``key``, and fits the view. Each edge's
#: type is written along it, a little smaller, and each caption wrapped; both
#: on white, as the NetworkX pictures draw them, so that neighbours' text does
#: not run together and no edge runs through text. A type on an upright edge,
#: which may be too short for it, is written level beside it instead. It
#: returns the keys it has no place for.
PLACE_NODES = f"""(places) => {{
    const store = {VIEWER_STORE};
    const graph = store.getState().graph;
    store.dispatch({{type: "SET_IS_PHYSICS_ENABLED", payload: false}});
    graph.network.setOptions({{
        physics: false,
        edges: {{
            smooth: {{type: "continuous"}},
            font: {{align: "middle", size: 9, background: "#ffffff"}},
        }},
        nodes: {{widthConstraint: {{maximum: 90}}, font: {{background: "#ffffff"}}}},
    }});
    const missing = [];
    const where = {{}};
    for (const node of graph.nodes) {{
        const place = places[node.properties.key];
        if (place) graph.network.moveNode(node.id, place[0], place[1]);
        else missing.push(node.properties.key);
        where[node.id] = place;
    }}
    const level = [];
    for (const edge of graph.edges) {{
        const start = where[edge.from], end = where[edge.to];
        if (start && end && Math.abs(end[0] - start[0]) < 0.2 * Math.abs(end[1] - start[1]))
            level.push({{id: edge.id, font: {{align: "horizontal"}}}});
    }}
    graph.edgeHolder.update(level);
    if (graph.nodes.length !== Object.keys(places).length) missing.push("count");
    graph.network.fit();
    return missing;
}}"""


def _viewer_places(name: str) -> dict[str, list[float]]:
    """Return each node's place in a Gremlin picture, by its key, in the viewer's units.

    The places are those of the NetworkX picture of the same name, with
    ``networkx`` for ``gremlin``, in a box as wide as :data:`VIEWER_WIDTH`
    says for its layout, and the shape of :data:`GRAPH_SIZE`. The viewer's y
    axis points down.

    Raises:
        RuntimeError: If no NetworkX picture has the name.
    """
    import numpy

    twin = name.replace("gremlin", "networkx")
    shot = next((shot for shot in SHOTS if isinstance(shot, NetworkX) and shot.name == twin), None)
    if shot is None:
        raise RuntimeError(f"{name}: no NetworkX picture {twin} to place its nodes")
    layout = _drawing(shot).layout
    points = numpy.array(list(layout.values()))
    middle = (points.max(axis=0) + points.min(axis=0)) / 2
    span = numpy.maximum((points.max(axis=0) - points.min(axis=0)) / 2, 1e-9)
    # A small graph gets a smaller box, so its text is larger next to it, as
    # the NetworkX pictures keep a small graph to the middle.
    width = VIEWER_WIDTH[shot.layout] * (1 if len(layout) > 5 else 0.6)
    half = numpy.array([width / 2, width / 2 * GRAPH_SIZE[1] / GRAPH_SIZE[0]])
    places = {}
    for node, point in layout.items():
        x, y = (point - middle) / span * half
        places[node] = [float(x), float(-y)]
    return places


def gremlin(
    browser: Any, shot: Gremlin, out: Path, viewer: str, host: str, labels: list[str]
) -> None:
    """Run a picture's traversal in gremlin-visualizer, caption each type, and save the graph.

    The viewer colours each vertex label itself, from vis-network's default
    groups in the order the labels first appear; the legend names those
    colours, after a check that each fills a node. A ddigraph ``label``
    property is ``ddi_label`` in Gremlin, as Module 22 explains. ``labels`` is
    :func:`_label_order`'s answer, asked before Playwright starts: gremlinpython
    cannot run its event loop inside Playwright's.

    The viewer's physics places nodes at random, so edges cross and types
    pile up. Its physics is turned off, as its own switch does, and each node
    moved to its place in the matching NetworkX picture, as a reader could by
    dragging it: so both tabs draw the graph alike.

    Raises:
        RuntimeError: If the viewer has more labels than colours, or its
            nodes are not the NetworkX picture's.
    """
    if len(labels) > len(VIS_GROUPS):
        raise RuntimeError(f"{shot.name}: more labels than the viewer's default colours")
    places = _viewer_places(shot.name)
    page = browser.new_page(viewport={"width": 1300, "height": 900}, device_scale_factor=2.5)
    page.goto(viewer, wait_until="networkidle")
    fields = page.locator("input#standard-basic")
    fields.nth(0).fill(host)
    fields.nth(1).fill("8182")
    page.get_by_text("Settings", exact=True).click()
    time.sleep(0.5)
    for label, style in shot.styles.items():
        page.get_by_text("Add Node Label").click()
        time.sleep(0.2)
        count = fields.count()
        fields.nth(count - 2).fill(label)
        fields.nth(count - 1).fill("ddi_label" if style.caption == "label" else style.caption)
    fields.nth(2).fill(shot.gremlin)
    page.get_by_role("button", name="Execute").click()
    page.wait_for_function(f"() => ({VIEWER_STORE}).getState().graph.nodes.length >= {len(places)}")
    time.sleep(2)  # the edges arrive with their nodes
    missing = page.evaluate(PLACE_NODES, places)
    if missing:
        raise RuntimeError(f"{shot.name}: the viewer's nodes are not the NetworkX picture's")
    time.sleep(1)
    page.mouse.move(5, 5)
    page.locator("canvas").first.screenshot(path=str(out))
    page.close()
    _check_colours(out, [VIS_GROUPS[index][0] for index in range(len(labels))])
    _crop(out)
    _finish(out, [(VIS_GROUPS[index][0], label) for index, label in enumerate(labels)])


def _crop(path: Path, margin: int = 60) -> None:
    """Crop a picture to what is drawn on it, with a margin; the viewer does not zoom in."""
    # Pillow comes with matplotlib, which ``uv run --with matplotlib`` adds.
    from PIL import Image, ImageChops  # type: ignore[import-not-found,unused-ignore]

    with Image.open(path) as image:
        picture = image.convert("RGB")
    # Drop the canvas's thin border, then find what is darker than near-white.
    picture = picture.crop((6, 6, picture.width - 6, picture.height - 6))
    ink = ImageChops.difference(picture, Image.new("RGB", picture.size, "white")).convert("L")
    box = ink.point(lambda value: 255 if value > 24 else 0).getbbox()
    if box:
        left, top, right, bottom = box
        picture = picture.crop(
            (
                max(0, left - margin),
                max(0, top - margin),
                min(picture.width, right + margin),
                min(picture.height, bottom + margin),
            )
        )
    picture.save(path)


def _legend(styles: dict[str, Style], present: list[str]) -> list[tuple[str, str]]:
    """Return a picture's legend: each colour, with the types it marks, in the styles' order."""
    names: dict[str, list[str]] = {}
    for label in styles:
        if label in present:
            names.setdefault(styles[label].color, []).append(label)
    return [(colour, ", ".join(labels)) for colour, labels in names.items()]


def _finish(path: Path, legend: list[tuple[str, str]]) -> None:
    """Fit a graph picture to :data:`GRAPH_SIZE`, and add a strip under it that names each colour.

    Every graph picture then has the same size, so switching between a tab
    group's pictures does not move the page, and each one reads alone.
    """
    # Pillow and the font come with matplotlib, which ``uv run --with matplotlib`` adds.
    from matplotlib import font_manager  # type: ignore[import-not-found,unused-ignore]
    from PIL import Image, ImageDraw, ImageFont  # type: ignore[import-not-found,unused-ignore]

    width, height = GRAPH_SIZE
    with Image.open(path) as image:
        picture = image.convert("RGB")
    scale = min(width / picture.width, height / picture.height)
    if abs(scale - 1) > 0.001:
        size = (round(picture.width * scale), round(picture.height * scale))
        picture = picture.resize(size, Image.Resampling.LANCZOS)
    font = ImageFont.truetype(font_manager.findfont("DejaVu Sans"), 26)
    measure = ImageDraw.Draw(picture)
    radius, inner, outer, margin, row = 14, 12, 40, 40, 52
    items = [
        (colour, name, 2 * radius + inner + measure.textlength(name, font=font))
        for colour, name in legend
    ]
    rows: list[list[tuple[str, str, float]]] = [[]]
    for item in items:
        used = sum(entry[2] for entry in rows[-1]) + outer * len(rows[-1])
        if rows[-1] and used + item[2] > width - 2 * margin:
            rows.append([])
        rows[-1].append(item)
    strip = row * len(rows) + 28
    canvas = Image.new("RGB", (width, height + strip), "white")
    canvas.paste(picture, ((width - picture.width) // 2, (height - picture.height) // 2))
    draw = ImageDraw.Draw(canvas)
    draw.line([(0, height), (width, height)], fill="#D5D8DC", width=2)
    for number, entries in enumerate(rows):
        x = (width - sum(entry[2] for entry in entries) - outer * (len(entries) - 1)) / 2
        y = height + 14 + row * number + row / 2
        for colour, name, span in entries:
            draw.ellipse(
                [x, y - radius, x + 2 * radius, y + radius], fill=colour, outline="#5F6368", width=2
            )
            draw.text((x + 2 * radius + inner, y), name, font=font, fill="#202124", anchor="lm")
            x += span + outer
    canvas.save(path, optimize=True)


def _gap(point: Any, start: Any, end: Any) -> float:
    """Return the distance from ``point`` to the segment from ``start`` to ``end``."""
    along = end - start
    share = max(0.0, min(1.0, float((point - start) @ along / (along @ along))))
    return float(((start + share * along - point) ** 2).sum() ** 0.5)


def _crosses(a: Any, b: Any, c: Any, d: Any) -> bool:
    """Say whether the segment ``a``-``b`` crosses the segment ``c``-``d``."""

    def side(p: Any, q: Any, r: Any) -> float:
        return float((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]))

    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def _segment_gap(a: Any, b: Any, c: Any, d: Any) -> float:
    """Return the distance between the segment ``a``-``b`` and the segment ``c``-``d``."""
    if _crosses(a, b, c, d):
        return 0.0
    return min(_gap(a, c, d), _gap(b, c, d), _gap(c, a, b), _gap(d, a, b))


def _spring_clashes(pixels: dict[str, Any], edges: list[Any], radius: float, char: float) -> int:
    """Count the edge types drawn over another type or a node, in a spring layout.

    A type is drawn along the middle of its edge, so it covers a stretch of the
    edge as long as the type, as thick as its lines of text.
    """
    line = 1.3 * EDGE_FONT * DPI / 72
    stretches = []
    for a, b, kind in edges:
        lines = kind.split("\n")
        start, end = pixels[a], pixels[b]
        length = max(float(((end - start) ** 2).sum() ** 0.5), 1e-9)
        half = (max(map(len, lines)) * char + 8) / 2
        middle, along = (start + end) / 2, (end - start) / length
        stretches.append((middle - along * half, middle + along * half, len(lines) * line / 2))
    count = 0
    for index, (start, end, thick) in enumerate(stretches):
        count += sum(_gap(centre, start, end) < radius + thick for centre in pixels.values())
        count += sum(
            _segment_gap(start, end, other_start, other_end) < thick + other_thick
            for other_start, other_end, other_thick in stretches[index + 1 :]
        )
    return count


#: How :func:`networkx` draws: node size (points squared), and font sizes (points).
NODE_SIZE, NODE_FONT, EDGE_FONT, DPI, MARGIN = 3200, 10, 9, 150, 0.12
#: How a tree or rows picture with more than six nodes draws: node size, fonts,
#: and where along an edge its type sits, from its start (0) to its end (1).
ROW_NODE_SIZE, ROW_NODE_FONT, ROW_EDGE_FONT, ROW_LABEL_POS = 1700, 8, 8, 0.6


def _clear_layout(nx: Any, drawn: Any, size: int, tries: int = 300) -> dict[str, Any]:
    """Return the spring layout that draws a graph most clearly at :data:`GRAPH_SIZE`.

    A graph in separate parts draws each part side by side, in a share of the
    width as large as its share of the nodes, with a gap between them. Each
    part gets its own search, by :func:`_spring_search`. The layout is in the
    picture's pixels.

    Raises:
        RuntimeError: If no candidate for a part keeps its edges clear of its
            nodes, and the nodes apart.
    """
    import numpy

    width = GRAPH_SIZE[0] * (1 - 2 * MARGIN)
    height = GRAPH_SIZE[1] * (1 - 2 * MARGIN)
    radius = (size**0.5) / 2 * DPI / 72
    parts = sorted(
        nx.weakly_connected_components(drawn), key=lambda part: (-len(part), sorted(part))
    )
    gutter = 2 * radius + 48 if len(parts) > 1 else 0.0
    share = (width - gutter * (len(parts) - 1)) / len(drawn)
    layout: dict[str, Any] = {}
    left = -width / 2
    for part in parts:
        span = share * len(part)
        half = numpy.array([span / 2, height / 2])
        # A new graph, not a subgraph view: a view of under half the nodes
        # lists them in a set's order, which changes from run to run.
        piece = nx.DiGraph()
        piece.add_nodes_from(node for node in drawn if node in part)
        piece.add_edges_from((a, b, data) for a, b, data in drawn.edges(data=True) if a in part)
        pixels = _spring_search(nx, piece, size, half, tries)
        layout.update(
            {node: point + numpy.array([left + span / 2, 0.0]) for node, point in pixels.items()}
        )
        left += span + gutter
    return layout


def _spring_candidates(nx: Any, drawn: Any, tries: int) -> Any:
    """Yield candidate layouts of a connected graph, in a fixed order.

    Spring layouts from ``tries`` seeds at three spreads, then Kamada-Kawai
    layouts started from the nodes on a circle, in up to ``tries`` orders.
    Springs alone rarely find a layout with no crossings, so a planar graph
    also starts from a layout with none: as it is, eased by Kamada-Kawai, and
    eased by a few spring steps.
    """
    for spread in (1.2, 1.6, 2.0):
        for seed in range(tries):
            yield nx.spring_layout(drawn, seed=seed, k=spread)
    nodes = list(drawn)
    orders = itertools.islice(itertools.permutations(nodes[1:]), tries)
    circle = nx.circular_layout(nodes)
    for order in orders:
        start = dict(zip([nodes[0], *order], circle.values(), strict=True))
        yield nx.kamada_kawai_layout(drawn, pos=start)
    if nx.is_planar(drawn):
        planar = nx.planar_layout(drawn.to_undirected())
        yield planar
        yield nx.kamada_kawai_layout(drawn, pos=planar)
        for steps in (1, 2, 3, 5, 8, 12, 20, 30, 50):
            for spread in (0.5, 1.0, 1.5, 2.0):
                yield nx.spring_layout(drawn, pos=planar, iterations=steps, k=spread, seed=0)


def _spring_search(nx: Any, drawn: Any, size: int, half: Any, tries: int) -> dict[str, Any]:
    """Return the spring layout of a connected graph that draws it most clearly.

    Each candidate is judged in pixels, in a box ``half`` wide and high on each
    side of the middle. It must keep every edge clear of the nodes it does not
    join, since a line through a node reads as a link to it, and keep the
    nodes apart. Then the fewest crossing edges plus edge types drawn over
    another type or a node win, as :func:`_spring_clashes` counts them, then
    the fewest crossings, then the widest gap between an edge and a node.
    Each candidate is centred and stretched to fill the box. The seeds are
    fixed, so the picture is the same on every run. ``size`` is the nodes'
    size, in points squared.

    Raises:
        RuntimeError: If no candidate keeps the edges clear of the nodes, and
            the nodes apart.
    """
    import numpy

    radius = (size**0.5) / 2 * DPI / 72
    char = 0.68 * EDGE_FONT * DPI / 72  # a type is in capitals
    edges = [(a, b, _wrap_types(kind)) for a, b, kind in drawn.edges(data="type")]
    best: tuple[tuple[int, int, float], dict[str, Any]] | None = None
    for layout in _spring_candidates(nx, drawn, tries):
        points = numpy.array([layout[node] for node in drawn])
        middle = (points.max(axis=0) + points.min(axis=0)) / 2
        span = numpy.maximum((points.max(axis=0) - points.min(axis=0)) / 2, 1e-9)
        pixels = {node: (layout[node] - middle) / span * half for node in drawn}
        gaps = [
            _gap(pixels[node], pixels[a], pixels[b])
            for a, b, _ in edges
            for node in drawn
            if node not in (a, b)
        ]
        clearance = min(gaps, default=float("inf"))
        apart = min(
            (
                float(((pixels[a] - pixels[b]) ** 2).sum() ** 0.5)
                for a, b in itertools.combinations(list(drawn), 2)
            ),
            default=float("inf"),
        )
        if clearance < radius + 8 or apart < 2 * radius + 24:
            continue
        crossings = sum(
            _crosses(pixels[a], pixels[b], pixels[c], pixels[d])
            for index, (a, b, _) in enumerate(edges)
            for c, d, _ in edges[index + 1 :]
            if not {a, b} & {c, d}
        )
        clashes = _spring_clashes(pixels, edges, radius, char)
        score = (crossings + clashes, crossings, -clearance)
        if best is None or score < best[0]:
            best = (score, pixels)
    if best is None:
        raise RuntimeError("no spring layout keeps the edges clear of the nodes, and them apart")
    return best[1]


def _tree_layout(drawn: Any) -> dict[str, Any]:
    """Return a tree's layout, its root at the top: each level a row, each leaf a column.

    The tree is the breadth-first tree from the node no edge leads to; a
    parent sits above the middle of its children. A node's children are in
    the order of their edges' types, then of the edges' ordinals, then of their
    captions: so codes keep their list's order, and a code's category and
    notation keep one order under every code.
    """
    import numpy

    root = min(drawn, key=lambda node: (drawn.in_degree(node), node))
    depth = {root: 0}
    children: dict[str, list[str]] = {root: []}
    queue = [root]
    for node in queue:
        edges = sorted(
            drawn.out_edges(node, data=True),
            key=lambda edge: (edge[2]["type"], edge[2]["ordinal"], drawn.nodes[edge[1]]["caption"]),
        )
        for _, child, _ in edges:
            if child not in depth:
                depth[child] = depth[node] + 1
                children[node].append(child)
                children[child] = []
                queue.append(child)
    column: dict[str, float] = {}

    def place(node: str) -> None:
        for child in children[node]:
            place(child)
        if children[node]:
            column[node] = sum(column[child] for child in children[node]) / len(children[node])
        else:
            column[node] = float(len([leaf for leaf in column if not children[leaf]]))

    place(root)
    return {node: numpy.array([column[node], -depth[node]]) for node in drawn}


def _clashes(boxes: list[Any], nodes: list[Any], radius: float) -> int:
    """Count the edge types drawn over another type, or over a node or its caption.

    ``boxes`` are the types' boxes, and ``nodes`` each node's centre and
    caption box, all as ``(left, top, right, bottom)`` in pixels.
    """

    def overlap(a: Any, b: Any) -> bool:
        return bool(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])

    count = sum(
        overlap(box, other) for index, box in enumerate(boxes) for other in boxes[index + 1 :]
    )
    for box in boxes:
        for centre, caption in nodes:
            nearest = (min(max(centre[0], box[0]), box[2]), min(max(centre[1], box[1]), box[3]))
            near = (nearest[0] - centre[0]) ** 2 + (nearest[1] - centre[1]) ** 2 < radius**2
            count += near or overlap(box, caption)
    return count


#: Where along an edge its type may sit, tried in this order, from its start (0) to its end (1).
LABEL_SPOTS = (0.6, 0.45, 0.75, 0.3)


def _rows_judge(
    drawn: Any, layout: dict[str, Any], size: int
) -> tuple[tuple[int, int, float], dict[tuple[str, str], float]] | None:
    """Judge a rows layout in the picture's pixels, as :func:`_rows_layout` says.

    Each edge's type takes the first of :data:`LABEL_SPOTS` that clashes least
    with the types already placed, the nodes and their captions.

    Returns:
        The layout's score, lowest best, and where each edge's type sits; or
        None if an edge runs through a node.
    """
    import numpy

    half = numpy.array([GRAPH_SIZE[0] * (1 - 2 * MARGIN) / 2, GRAPH_SIZE[1] * (1 - 2 * MARGIN) / 2])
    radius = (size**0.5) / 2 * DPI / 72
    char, line = 0.68 * ROW_EDGE_FONT * DPI / 72, 1.3 * ROW_EDGE_FONT * DPI / 72
    letter, row = 0.6 * ROW_NODE_FONT * DPI / 72, 1.25 * ROW_NODE_FONT * DPI / 72
    span = numpy.abs(numpy.array(list(layout.values()))).max(axis=0)
    pixels = {node: layout[node] / numpy.maximum(span, 1e-9) * half for node in drawn}
    edges = list(drawn.edges(data="type"))
    clearance = min(
        (
            _gap(pixels[node], pixels[a], pixels[b])
            for a, b, _ in edges
            for node in drawn
            if node not in (a, b)
        ),
        default=float("inf"),
    )
    if clearance < radius + 8:
        return None
    crossings = sum(
        _crosses(pixels[a], pixels[b], pixels[c], pixels[d])
        for index, (a, b, _) in enumerate(edges)
        for c, d, _ in edges[index + 1 :]
        if not {a, b} & {c, d}
    )
    nodes = []
    for node in drawn:
        lines = _wrap_caption(drawn.nodes[node]["caption"]).split("\n")
        x, y = pixels[node]
        width, height = max(map(len, lines)) * letter / 2, len(lines) * row / 2
        nodes.append((pixels[node], (x - width, y - height, x + width, y + height)))
    boxes: list[Any] = []
    spots: dict[tuple[str, str], float] = {}
    clashes = 0
    for a, b, kind in edges:
        lines = _wrap_types(kind).split("\n")
        width, height = max(map(len, lines)) * char / 2 + 4, len(lines) * line / 2 + 2
        options = []
        for spot in LABEL_SPOTS:
            x, y = pixels[a] + spot * (pixels[b] - pixels[a])
            box = (x - width, y - height, x + width, y + height)
            options.append(
                (_clashes([*boxes, box], nodes, radius) - _clashes(boxes, nodes, radius), spot, box)
            )
        added, spot, box = min(options, key=lambda option: option[0])
        clashes += added
        boxes.append(box)
        spots[(a, b)] = spot
    return (clashes, crossings, -clearance), spots


def _rows_place(drawn: Any, order: list[list[str]]) -> dict[str, Any]:
    """Place each row's nodes, in order: the longest row evenly, the others near their neighbours.

    A node of a shorter row sits below or above the middle of its neighbours,
    as near as its row's order and the longest row's spacing allow.
    """
    import numpy

    widest = max(len(row) for row in order)
    step = 2 / widest
    x = {
        node: (index - (len(row) - 1) / 2) * step for row in order for index, node in enumerate(row)
    }
    for _ in range(4):
        for row in order:
            if len(row) == widest:
                continue
            want = [
                float(numpy.mean([x[other] for other in _neighbours(drawn, node)] or [0.0]))
                for node in row
            ]
            spots = list(want)
            for index in range(1, len(spots)):
                spots[index] = max(spots[index], spots[index - 1] + step)
            shift = float(numpy.mean(want) - numpy.mean(spots))
            shift = min(max(shift, -1 + step / 2 - spots[0]), 1 - step / 2 - spots[-1])
            for node, spot in zip(row, spots, strict=True):
                x[node] = spot + shift
    return {
        node: numpy.array([x[node], 1 - 2 * level / (len(order) - 1)])
        for level, row in enumerate(order)
        for node in row
    }


def _rows_sorted(drawn: Any, rows: tuple[tuple[str, ...], ...]) -> list[list[str]]:
    """Return each row's nodes, grouped by where their neighbours are, then by caption.

    With no ``rows``, a node's row is its depth: the longest path to it from a
    node no edge leads to. Then no edge skips a row.

    Raises:
        RuntimeError: If a node's type has no row.
    """
    import networkx as nx
    import numpy

    by_caption = sorted(drawn, key=lambda node: drawn.nodes[node]["caption"])
    if rows:
        order = [
            [node for node in by_caption if drawn.nodes[node]["kind"] in kinds] for kinds in rows
        ]
    else:
        depth: dict[str, int] = {}
        for node in nx.topological_sort(drawn):
            depth[node] = max((depth[parent] + 1 for parent in drawn.predecessors(node)), default=0)
        order = [
            [node for node in by_caption if depth[node] == level]
            for level in range(max(depth.values()) + 1)
        ]
    placed = {node for row in order for node in row}
    if placed != set(drawn):
        raise RuntimeError(f"no row for {sorted(set(drawn) - placed)}")
    rank = {node: index for row in order for index, node in enumerate(row)}
    # Down the rows by the row above, then back up by the row below.
    sweeps = [(level, level - 1) for level in range(1, len(order))]
    sweeps += [(level, level + 1) for level in range(len(order) - 2, -1, -1)]
    for level, beside in sweeps:
        where = _rows_place(drawn, order)
        near = set(order[beside])
        order[level].sort(
            key=lambda node: (
                numpy.mean(
                    [where[other][0] for other in _neighbours(drawn, node) if other in near]
                    or [where[node][0]]
                ),
                rank[node],
            )
        )
    return order


def _swap_while_better(order: list[list[str]], judge: Callable[[Any], Any]) -> Any:
    """Swap two nodes of a row while that improves the order's score; return the score."""
    import itertools

    score = judge(order)
    improved = True
    while improved:
        improved = False
        for row in order:
            for i, j in itertools.combinations(range(len(row)), 2):
                row[i], row[j] = row[j], row[i]
                trial = judge(order)
                if _better(trial, score):
                    score, improved = trial, True
                else:
                    row[i], row[j] = row[j], row[i]
    return score


def _better(trial: Any, score: Any) -> bool:
    """Say whether a judged order beats another; None is an order that cannot be drawn."""
    return trial is not None and (score is None or trial[0] < score[0])


def _rows_layout(
    drawn: Any, rows: tuple[tuple[str, ...], ...], size: int
) -> tuple[dict[str, Any], dict[tuple[str, str], float]]:
    """Return a layout with each node on its type's row, in the orders that draw most clearly.

    :func:`_rows_place` places each order. Every order of the rows is tried
    when there are few; otherwise the search starts from the order
    :func:`_rows_sorted` gives, and from fixed random ones, and swaps two nodes
    of a row while that helps. An edge must stay clear of the nodes it does
    not join, since a line through a node reads as a link to it. Then the
    fewest edge types drawn over another type or a node win, then the fewest
    crossing edges, then the orders nearest the sorted one, so codes keep
    their order, then the widest gap between an edge and a node.

    Returns:
        The layout, and where along each edge its type sits.

    Raises:
        RuntimeError: If no order keeps the edges clear of the nodes.
    """
    import itertools
    import math
    import random

    members = _rows_sorted(drawn, rows)
    rank = {node: index for row in members for index, node in enumerate(row)}

    def judge(order: list[list[str]]) -> Any:
        found = _rows_judge(drawn, _rows_place(drawn, order), size)
        if found is None:
            return None
        (clashes, crossings, gap), spots = found
        disorder = sum(
            rank[row[i]] > rank[row[j]]
            for row in order
            for i, j in itertools.combinations(range(len(row)), 2)
        )
        return (clashes + crossings, disorder, gap), spots

    best: tuple[Any, list[list[str]]] | None = None
    if math.prod(math.factorial(len(row)) for row in members) <= 6000:
        for permutation in itertools.product(*(itertools.permutations(row) for row in members)):
            order = [list(row) for row in permutation]
            score = judge(order)
            if _better(score, best[0] if best else None):
                best = (score, order)
    else:
        rng = random.Random(0)
        starts = [[list(row) for row in members]]
        starts += [[rng.sample(row, len(row)) for row in members] for _ in range(40)]
        for order in starts:
            score = _swap_while_better(order, judge)
            if _better(score, best[0] if best else None):
                best = (score, [list(row) for row in order])
    if best is None:
        raise RuntimeError("no order of the rows keeps the edges clear of the nodes")
    return _rows_place(drawn, best[1]), best[0][1]


def _neighbours(drawn: Any, node: str) -> list[str]:
    """Return a node's neighbours in a directed graph, either way."""
    return [*drawn.successors(node), *drawn.predecessors(node)]


def _wrap_types(kind: str) -> str:
    """Wrap each relationship type of an edge, one per line, as :func:`_wrap_type` does."""
    return "\n".join(_wrap_type(part) for part in kind.split("\n"))


def _wrap_caption(caption: str) -> str:
    """Wrap a node's caption to fit its circle, at word breaks."""
    return textwrap.fill(caption, 11, break_long_words=False)


def _wrap_type(kind: str, width: int = 16) -> str:
    """Break a long relationship type at the underscore nearest its middle."""
    if len(kind) <= width or "_" not in kind:
        return kind
    breaks = [index for index, char in enumerate(kind) if char == "_"]
    middle = min(breaks, key=lambda index: abs(index - len(kind) / 2))
    return f"{kind[: middle + 1]}\n{kind[middle + 1 :]}"


@dataclass
class _Drawing:
    """A NetworkX picture's graph and layout, before matplotlib draws it."""

    graph: Any  # the dataset's whole graph
    nodes: set[str]  # the picture's nodes
    drawn: Any  # the picture's graph, each node with its colour, caption and type
    layout: dict[str, Any]  # each node's place
    spots: dict[Any, float]  # where along each edge its type sits
    size: int  # the nodes' size, in points squared
    font: int  # the nodes' font size, in points
    level: bool  # whether edge types read level, as in a tree or rows


def _drawing(shot: NetworkX) -> _Drawing:
    """Return a NetworkX picture's graph and the layout that draws it most clearly."""
    import networkx as nx

    from ddigraph.backends.networkx import to_networkx

    with tempfile.TemporaryDirectory() as folder:
        # The dataset id the other backends load it with: a Codebook key holds it.
        graph = to_networkx(_dataset_file(shot.dataset, Path(folder)), dataset_id=shot.dataset)
    nodes = shot.select(graph)
    drawn = nx.DiGraph()
    for node in sorted(nodes):  # a fixed order, so a seed gives the same layout
        kind = next((label for label in _types(graph, node) if label in shot.styles), None)
        style = shot.styles[kind] if kind else Style("#CCCCCC")
        caption = str(graph.nodes[node].get(style.caption, kind or ""))
        drawn.add_node(node, color=style.color, caption=caption, kind=kind or "")
    for start, end, key in sorted(graph.edges(nodes, keys=True)):
        if end in nodes:
            types = drawn.edges[start, end]["type"] + "\n" if drawn.has_edge(start, end) else ""
            drawn.add_edge(start, end, type=types + key[0], ordinal=key[1] or 0)
    # A bigger graph gets smaller nodes, to leave each edge room for its type.
    size, font = (NODE_SIZE, NODE_FONT) if len(drawn) <= 6 else (2300, 9)
    # A tree's or rows' edges are steep, so their types read best level, and
    # near the lower node, where neighbouring edges are farthest apart.
    level = shot.layout in ("tree", "rows")
    if level and len(drawn) > 6:
        # Smaller nodes leave each row's edges room for their types.
        size, font = ROW_NODE_SIZE, ROW_NODE_FONT
    spots = {edge: ROW_LABEL_POS if level else 0.5 for edge in drawn.edges}
    if shot.layout == "tree":
        layout = _tree_layout(drawn)
    elif shot.layout == "rows":
        layout, spots = _rows_layout(drawn, shot.rows, size)
    else:
        layout = _clear_layout(nx, drawn, size)
    return _Drawing(graph, nodes, drawn, layout, spots, size, font, level)


def networkx(shot: NetworkX, out: Path) -> None:
    """Draw part of a dataset's NetworkX graph with matplotlib, coloured and captioned by type."""
    # Not project dependencies: run with ``uv run --with matplotlib --with scipy``, which
    # Kamada-Kawai layouts need.
    import matplotlib  # type: ignore[import-not-found,unused-ignore]

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # type: ignore[import-not-found,unused-ignore]
    import networkx as nx

    picture = _drawing(shot)
    graph, nodes, drawn, layout = picture.graph, picture.nodes, picture.drawn, picture.layout
    spots, size, font, level = picture.spots, picture.size, picture.font, picture.level
    figure, axes = plt.subplots(figsize=(GRAPH_SIZE[0] / DPI, GRAPH_SIZE[1] / DPI), dpi=DPI)
    nx.draw_networkx(
        drawn,
        layout,
        ax=axes,
        labels={node: _wrap_caption(drawn.nodes[node]["caption"]) for node in drawn},
        node_color=[drawn.nodes[node]["color"] for node in drawn],
        edgecolors="#5F6368",
        node_size=size,
        font_size=font,
        edge_color="#A5ABB6",
        arrowsize=16,
        width=1.4,
    )
    for spot in sorted(set(spots.values())):
        nx.draw_networkx_edge_labels(
            drawn,
            layout,
            ax=axes,
            edge_labels={
                edge: _wrap_types(kind)
                for edge, kind in nx.get_edge_attributes(drawn, "type").items()
                if spots[edge] == spot
            },
            rotate=not level,
            label_pos=spot,
            font_size=ROW_EDGE_FONT if level else EDGE_FONT,
            bbox={"boxstyle": "round,pad=0.15", "facecolor": "white", "edgecolor": "none"},
        )
    axes.set_axis_off()
    # A small graph keeps to the middle, as the other viewers draw it.
    axes.margins(MARGIN if len(drawn) > 5 else 0.4)
    figure.tight_layout(pad=0.4)
    figure.savefig(out, facecolor="white")
    plt.close(figure)
    present = {label for node in nodes for label in _types(graph, node) if label in shot.styles}
    _finish(out, _legend(shot.styles, sorted(present)))


def preview(browser: Any, shot: Preview, out: Path) -> None:
    """Render a file's HTML preview and save the page."""
    with tempfile.TemporaryDirectory() as folder:
        html = Path(folder) / "preview.html"
        subprocess.run(
            [
                *_ddigraph(),
                "preview",
                str(FIXTURES / shot.source),
                "--format",
                "html",
                "-o",
                str(html),
            ],
            check=True,
            cwd=REPO_ROOT,
        )
        # Narrow and sharp, so the text stays readable at the page's width; the
        # Mermaid source at the end is left out, since Module 3 draws it.
        page = browser.new_page(viewport={"width": 860, "height": 800}, device_scale_factor=2)
        page.goto(html.as_uri())
        time.sleep(1)
        end = page.get_by_text("Diagram source", exact=True).bounding_box()
        size = page.evaluate("() => [document.documentElement.scrollWidth]")
        page.screenshot(
            path=str(out),
            full_page=True,
            clip={"x": 0, "y": 0, "width": size[0], "height": end["y"] - 8},
        )
        page.close()


def _demo_module(backend: str) -> Any:
    """Import ``demo/backend_<backend>.py``, so a picture shows the script's own query."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        f"demo_backend_{backend}", DEMO / f"backend_{backend}.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import demo/backend_{backend}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _table_parts(
    shot: Table, postgres: str | None
) -> tuple[str, str, list[str], list[tuple[Any, ...]]]:
    """Run a demo's query for one flavor, and return its language, code, header and rows."""
    module = _demo_module(shot.backend)
    _, file, *dataset = module.FILES[shot.flavor]
    path = FIXTURES / file
    if shot.backend == "pandas":
        from ddigraph.backends.pandas import to_dataframes

        found = module.codes(to_dataframes(path), shot.flavor, DEMO_VARIABLE)
        holder, prop, _ = module.CODES[shot.flavor]
        # The loop in codes(), one hop to a line.
        lines = [
            f'path = hop(frames, path, "{start}", "{kind}", "{end}")'
            for start, kind, end in module.PATHS[shot.flavor]
        ]
        lines += [
            f'path["code"] = nodes.loc[path["{holder}"], "{prop}"]',
            'path["label"] = nodes.loc[path["category"], "label"]',
        ]
        rows = [(index, *row) for index, row in enumerate(found.itertuples(index=False))]
        return "python", "\n".join(lines), ["", "code", "label"], rows
    if shot.backend == "rdf":
        rows = module.codes(path, shot.flavor, DEMO_VARIABLE)
        return "sparql", module.QUERIES[shot.flavor].strip(), ["code", "label"], rows
    from ddigraph import ir
    from ddigraph.lens.sql import SQLLens

    connection = module.connect(argparse.Namespace(duckdb=postgres is None, postgres=postgres))
    lens = SQLLens(connection)
    lens.purge(dataset[0])
    lens.write(ir.parse(path, dataset_id=dataset[0]), dataset_id=dataset[0])
    rows = module.rows(connection, module.QUERIES[shot.flavor], (dataset[0], DEMO_VARIABLE))
    return "postgresql", module.QUERIES[shot.flavor].strip(), ["code", "label"], rows


#: A table picture's page; ``{min_height}`` keeps a backend's three pictures one size.
TABLE_PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
body {{ margin: 0; background: white; color: #202124; font-family: "DejaVu Sans", sans-serif; }}
#card {{ width: 920px; min-height: {min_height}px; padding: 22px 28px; box-sizing: border-box; }}
h1 {{ font-size: 18px; margin: 0 0 12px; font-weight: 600; }}
h2 {{ font-size: 15px; margin: 18px 0 8px; font-weight: 600; color: #5F6368; }}
pre {{ font-family: "DejaVu Sans Mono", monospace; font-size: 13.5px; line-height: 1.45;
  margin: 0; padding: 12px 14px; background: #F6F8FA; border: 1px solid #D5D8DC;
  border-radius: 6px; white-space: pre-wrap; }}
table {{ border-collapse: collapse; font-size: 15px; }}
th {{ text-align: left; padding: 6px 18px 6px 10px; border-bottom: 2px solid #5F6368; }}
td {{ padding: 6px 18px 6px 10px; border-bottom: 1px solid #E3E5E8; }}
</style></head><body><div id="card"><h1>{title}</h1>{code}<h2>Result</h2>{table}</div></body></html>
"""


def _table_page(shot: Table, postgres: str | None, min_height: int = 0) -> str:
    """Return the HTML of a table picture: the backend and file, the query, and its rows."""
    from html import escape

    from pygments import highlight  # type: ignore[import-untyped,unused-ignore]
    from pygments.formatters import HtmlFormatter  # type: ignore[import-untyped,unused-ignore]
    from pygments.lexers import get_lexer_by_name  # type: ignore[import-untyped,unused-ignore]

    language, code, header, rows = _table_parts(shot, postgres)
    title, file, *_ = _demo_module(shot.backend).FILES[shot.flavor]
    formatter = HtmlFormatter(noclasses=True, nobackground=True, style="friendly")
    cells = "".join(f"<th>{escape(name)}</th>" for name in header)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>"
        for row in rows
    )
    return TABLE_PAGE.format(
        min_height=min_height,
        title=escape(f"{TABLE_BACKENDS[shot.backend]}: {title} ({file})"),
        code=highlight(code, get_lexer_by_name(language), formatter),
        table=f"<table><tr>{cells}</tr>{body}</table>",
    )


def table(browser: Any, shot: Table, out: Path, postgres: str | None) -> None:
    """Save a demo's query and result as a picture, as tall as its backend's tallest one.

    So the three flavor tabs of a backend do not move the page.
    """
    page = browser.new_page(viewport={"width": 920, "height": 600}, device_scale_factor=2)
    heights = []
    for flavor in DEMO_FLAVORS:
        page.set_content(_table_page(Table(shot.name, shot.backend, flavor), postgres))
        heights.append(page.locator("#card").bounding_box()["height"])
    page.set_content(_table_page(shot, postgres, min_height=round(max(heights))))
    page.locator("#card").screenshot(path=str(out))
    page.close()


def _browser_page(browser: Any, url: str, bolt: str) -> Any:
    """Open Neo4j Browser on the Neo4j at ``bolt``, connected, with its tips closed."""
    page = browser.new_page(viewport={"width": 1300, "height": 820}, device_scale_factor=1.5)
    page.goto(f"{url}?dbms={bolt}&preselectAuthMethod=NO_AUTH", wait_until="networkidle")
    page.get_by_role("button", name="Connect", exact=True).click()
    page.get_by_test_id("connection-status-indicator-success").wait_for()
    time.sleep(1)
    _dismiss(page)
    return page


def main(argv: list[str] | None = None) -> int:
    """Load the datasets, take every picture, and copy it to both languages."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--bolt", default="bolt://localhost:7688")
    parser.add_argument("--browser", default="http://localhost:7475/browser/")
    parser.add_argument("--gremlin", default="ws://localhost:8182/gremlin")
    parser.add_argument("--viewer", default="http://localhost:3000")
    parser.add_argument("--gremlin-host", default="localhost")
    parser.add_argument("--chromium", help="a Chromium to use instead of Playwright's own")
    parser.add_argument("--only", help="take only this picture, by name")
    parser.add_argument("--set", choices=("all", "curriculum", "demos"), default="all")
    parser.add_argument("--postgres", help="a PostgreSQL address for the demos' SQL pictures")
    args = parser.parse_args(argv)

    # Not a project dependency: run with ``uv run --with playwright``.
    from playwright.sync_api import sync_playwright  # type: ignore[import-not-found,unused-ignore]

    shots = [
        shot
        for shot in SHOTS
        if args.only in (None, shot.name)
        and args.set in ("all", "demos" if shot.name.startswith("demo-") else "curriculum")
    ]
    if any(isinstance(shot, Graph) for shot in shots):
        load(args.bolt)
    if any(isinstance(shot, Gremlin) for shot in shots):
        load_gremlin(args.gremlin)
    orders = {
        shot.name: _label_order(args.gremlin, shot.gremlin)
        for shot in shots
        if isinstance(shot, Gremlin)
    }
    for shot in shots:
        for folder in _folders(shot.name).values():
            folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = None
        page = None
        for shot in shots:
            folders = _folders(shot.name)
            out = folders["en"] / f"{shot.name}.png"
            if isinstance(shot, NetworkX):
                networkx(shot, out)
            else:
                browser = browser or playwright.chromium.launch(executable_path=args.chromium)
                if isinstance(shot, Graph):
                    page = page or _browser_page(browser, args.browser, args.bolt)
                    graph(page, shot, out)
                elif isinstance(shot, Gremlin):
                    gremlin(browser, shot, out, args.viewer, args.gremlin_host, orders[shot.name])
                elif isinstance(shot, Table):
                    table(browser, shot, out, args.postgres)
                else:
                    preview(browser, shot, out)
            shutil.copyfile(out, folders["fr"] / out.name)
            print(f"wrote {out.relative_to(REPO_ROOT)} and its French copy")
        if browser:
            browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
