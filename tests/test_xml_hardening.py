"""Every parse of user input is hardened, and format detection fails clearly.

Each DDI file is untrusted input. Every parse -- format detection, XSD
validation, and the Codebook, DDI-L and DDI-CDI loaders -- must:

* leave entities unexpanded, so an external entity cannot read a local file
  (XXE);
* refuse an entity "bomb" rather than expand it;
* load no DTD and fetch nothing over the network;
* keep libxml2's size limits unless ``xml_huge_tree`` lifts them, and say
  so when a file hits one, even while recovering from syntax errors;
* refuse a file with 100 syntax errors unless ``xml_huge_tree`` is on:
  libxml2 reports no error past them, so the limits cannot be checked.

Detection reads only the root element. An empty file, a file with no root
element and a root ddigraph does not read raise ``ValueError``. A
``DDIInstance`` is DDI-L, but only a ``FragmentInstance`` can be loaded.
"""

from __future__ import annotations

import gzip
import logging
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from lxml import etree

import ddigraph
from ddigraph import cli, ir
from ddigraph.config import Settings
from ddigraph.graph.view import iter_graph
from ddigraph.ir import _rust
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import Text
from ddigraph.utils.parsing import (
    XMLLimitError,
    checked_events,
    raise_for_limits,
    secure_iterparse,
    secure_parse,
    secure_parser,
)
from ddigraph.validation import validate

#: Longer than libxml2's 10 MB text-node limit.
_HUGE = 11 * 1024 * 1024

#: libxml2 before 2.12, which the lxml wheels for Windows bundle, words its
#: limits differently, drops an over-long value or halts the parse itself
#: instead of keeping it, and sets no depth limit with ``huge_tree``. The
#: file is refused either way; tests check the exact message only on newer
#: versions.
_OLD_LIBXML2 = etree.LIBXML_VERSION < (2, 12)
_NO_HUGE_DEPTH_LIMIT = pytest.mark.skipif(
    _OLD_LIBXML2, reason="libxml2 before 2.12 sets no depth limit with huge_tree"
)


# ---------------------------------------------------------------- documents


@dataclass(frozen=True)
class _Flavor:
    """How to wrap a text payload in one DDI flavor, and read it back."""

    name: str
    root: str
    template: str
    read: Callable[..., list[str | None]]

    def write(self, path: Path, payload: str, doctype: str = "") -> Path:
        """Write a document whose one text field holds ``payload``."""
        path.write_text(doctype + self.template.format(payload=payload), encoding="utf-8")
        return path


def _reader(flavor: str, label: str, name: str) -> Callable[..., list[str | None]]:
    """Return a reader of property ``name`` of each ``label`` node the flavor's frontend emits."""

    def read(path: Path, **kwargs: Any) -> list[str | None]:
        values: list[str | None] = []
        for chunk in ir.parse(path, flavor=flavor, dataset_id="ds", chunk_size=10, **kwargs):
            for node in chunk.nodes:
                if node.label == label and node.unresolved is None:
                    value = node.properties.get(name)
                    values.append(value.value if isinstance(value, Text) else value)  # type: ignore[arg-type]
        return values

    return read


_read_codebook = _reader("codebook", "Variable", "label")
_read_lifecycle = _reader("lifecycle", "QuestionItem", "label")
_read_cdi = _reader("cdi", "CDIConcept", "description")


def _variables(path: Path, seen: list[str], **kwargs: Any) -> None:
    """Add the ID of each Variable ``ir.parse`` emits to ``seen``, as it emits it."""
    for chunk in ir.parse(path, flavor="codebook", dataset_id="ds", chunk_size=10, **kwargs):
        seen.extend(str(n.properties["ddi_id"]) for n in chunk.nodes if n.label == "Variable")


CODEBOOK = _Flavor(
    "codebook",
    "codeBook",
    '<codeBook><dataDscr><var ID="v1"><labl>{payload}</labl></var></dataDscr></codeBook>',
    _read_codebook,
)
LIFECYCLE = _Flavor(
    "lifecycle",
    "FragmentInstance",
    '<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
    'xmlns:d="ddi:datacollection:3_3"><Fragment><d:QuestionItem>'
    "<r:Agency>test.org</r:Agency><r:ID>q1</r:ID><r:Version>1</r:Version>"
    "<r:Label><r:Content>{payload}</r:Content></r:Label>"
    "</d:QuestionItem></Fragment></FragmentInstance>",
    _read_lifecycle,
)
CDI = _Flavor(
    "cdi",
    "Wrapper",
    '<Wrapper xmlns="http://ddi-cdi/1.0"><Concept>'
    "<Identifier><StringValue>c1</StringValue></Identifier>"
    "<Description>{payload}</Description></Concept></Wrapper>",
    _read_cdi,
)
FLAVORS = pytest.mark.parametrize("flavor", [CODEBOOK, LIFECYCLE, CDI], ids=lambda f: f.name)
RECOVER = pytest.mark.parametrize("recover", [True, False], ids=["recover", "strict"])


def _billion_laughs(root: str) -> str:
    """A DOCTYPE whose ``&lol9;`` would expand to a billion ``lol``."""
    entities = "".join(
        f'<!ENTITY lol{i} "{(f"&lol{i - 1};" if i > 1 else "&lol;") * 10}">' for i in range(1, 10)
    )
    return f'<!DOCTYPE {root} [<!ENTITY lol "lol">{entities}]>'


# ---------------------------------------------------------- local HTTP server


@pytest.fixture
def http_hits() -> Iterator[tuple[str, list[str]]]:
    """Serve a DTD and an entity on localhost, recording every request."""
    hits: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            hits.append(self.path)
            body = b'<!ENTITY ext "FETCHED-OVER-HTTP">'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", hits
    finally:
        server.shutdown()
        server.server_close()


# ------------------------------------------------------------- the hardening


@FLAVORS
@RECOVER
def test_external_entity_does_not_read_a_local_file(
    tmp_path: Path, flavor: _Flavor, recover: bool
) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-CONTENT", encoding="utf-8")
    doctype = f'<!DOCTYPE {flavor.root} [<!ENTITY xxe SYSTEM "{secret.as_uri()}">]>'
    path = flavor.write(tmp_path / "xxe.xml", "&xxe;", doctype)

    values = flavor.read(path, recover=recover)

    assert values
    assert all("TOP-SECRET" not in (value or "") for value in values)
    assert detect_ddi_format(path) == flavor.name
    assert "TOP-SECRET" not in repr(validate(path))


@FLAVORS
def test_validate_reports_an_unexpanded_entity(tmp_path: Path, flavor: _Flavor) -> None:
    """The DDI-L schema validator failed with an internal error on such a reference."""
    doctype = f'<!DOCTYPE {flavor.root} [<!ENTITY name "Expanded">]>'
    path = flavor.write(tmp_path / "entity.xml", "&name;", doctype)

    result = validate(path)

    assert not result.valid
    assert [issue.message.split(" is ")[0] for issue in result.issues] == [
        "Entity reference &name;"
    ]


@FLAVORS
@RECOVER
def test_entity_bomb_is_refused(tmp_path: Path, flavor: _Flavor, recover: bool) -> None:
    path = flavor.write(tmp_path / "bomb.xml", "&lol9;", _billion_laughs(flavor.root))

    with pytest.raises(XMLLimitError, match="expand far beyond"):
        flavor.read(path, recover=recover)
    # Only the root is read, so detection is bounded and still answers.
    assert detect_ddi_format(path) == flavor.name


@RECOVER
def test_the_entity_bomb_message_ends_each_sentence_once(tmp_path: Path, recover: bool) -> None:
    """libxml2's message ends with a period, and ddigraph added another.

    It read "...see xmlCtxtSetMaxAmplification.. The file's entities expand...".
    """
    path = CODEBOOK.write(tmp_path / "bomb.xml", "&lol9;", _billion_laughs(CODEBOOK.root))

    with pytest.raises(XMLLimitError) as raised:
        CODEBOOK.read(path, recover=recover)

    message = str(raised.value)
    assert ".." not in message
    assert message.endswith(
        ". The file's entities expand far beyond its own size, so it is not read."
    )


@pytest.mark.parametrize(
    "message",
    [
        "Maximum entity amplification factor exceeded, see xmlCtxtSetMaxAmplification.",
        "Maximum entity amplification factor exceeded, see xmlCtxtSetMaxAmplification.\n",
        "Detected an entity reference loop",
    ],
)
def test_a_limit_message_ends_its_sentence_once(message: str) -> None:
    entry = SimpleNamespace(type=89, line=3, message=message)

    with pytest.raises(XMLLimitError) as raised:
        raise_for_limits([entry], "f.xml")

    assert str(raised.value) == (
        f"f.xml: the XML parser stopped at line 3: {message.strip().removesuffix('.')}. "
        "The file's entities expand far beyond its own size, so it is not read."
    )


@FLAVORS
def test_validate_refuses_an_entity_bomb(tmp_path: Path, flavor: _Flavor) -> None:
    path = flavor.write(tmp_path / "bomb.xml", "&lol9;", _billion_laughs(flavor.root))

    with pytest.raises(XMLLimitError):
        validate(path)


@FLAVORS
@RECOVER
def test_external_dtd_is_not_loaded(tmp_path: Path, flavor: _Flavor, recover: bool) -> None:
    dtd = tmp_path / "external.dtd"
    dtd.write_text('<!ENTITY ext "FROM-THE-DTD">', encoding="utf-8")
    doctype = f'<!DOCTYPE {flavor.root} SYSTEM "{dtd.as_uri()}">'
    path = flavor.write(tmp_path / "dtd.xml", "&ext;", doctype)

    values = flavor.read(path, recover=recover)

    assert values
    assert all("FROM-THE-DTD" not in (value or "") for value in values)
    assert detect_ddi_format(path) == flavor.name
    assert "FROM-THE-DTD" not in repr(validate(path))


@FLAVORS
@RECOVER
@pytest.mark.skipif(
    "http" not in etree.LIBXML_FEATURES,
    reason="this libxml2 cannot fetch over HTTP, so the test could not fail",
)
def test_nothing_is_fetched_over_the_network(
    tmp_path: Path, flavor: _Flavor, recover: bool, http_hits: tuple[str, list[str]]
) -> None:
    base, hits = http_hits
    doctype = (
        f'<!DOCTYPE {flavor.root} SYSTEM "{base}/external.dtd" ['
        f'<!ENTITY % remote SYSTEM "{base}/parameter"> %remote;'
        f'<!ENTITY net SYSTEM "{base}/general">]>'
    )
    path = flavor.write(tmp_path / "net.xml", "&net;&ext;", doctype)

    values = flavor.read(path, recover=recover)
    detect_ddi_format(path)
    validate(path)

    assert hits == []
    assert all("FETCHED" not in (value or "") for value in values)


@FLAVORS
def test_every_parse_of_the_file_gets_the_hardened_options(
    tmp_path: Path, flavor: _Flavor, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The XXE and DTD tests see only what a parse returns; this sees how it was made.

    The libxml2 in lxml 6 cannot fetch over HTTP, so a parse that left
    ``no_network`` off would still fetch nothing.
    """
    path = flavor.write(tmp_path / "f.xml", "x")
    calls: list[dict[str, Any]] = []
    real_iterparse, real_parser = etree.iterparse, etree.XMLParser
    real_pull_parser = etree.XMLPullParser
    monkeypatch.setattr(_rust, "available", lambda: False)  # lxml reads the file

    def iterparse(source: Any, **kwargs: Any) -> Any:
        calls.append(kwargs)
        return real_iterparse(source, **kwargs)

    def parser(**kwargs: Any) -> Any:
        calls.append(kwargs)
        return real_parser(**kwargs)

    def pull_parser(**kwargs: Any) -> Any:
        # The parser behind secure_iterparse (XMLEventReader).
        calls.append(kwargs)
        return real_pull_parser(**kwargs)

    monkeypatch.setattr(etree, "iterparse", iterparse)
    monkeypatch.setattr(etree, "XMLParser", parser)
    monkeypatch.setattr(etree, "XMLPullParser", pull_parser)
    detect_ddi_format(path)
    flavor.read(path, recover=True)
    flavor.read(path, recover=False)
    validate(path)

    assert len(calls) >= 4
    for kwargs in calls:
        assert (kwargs["resolve_entities"], kwargs["load_dtd"], kwargs["no_network"]) == (
            False,
            False,
            True,
        )


def test_a_gzip_file_is_not_decompressed(tmp_path: Path) -> None:
    """libxml2 gunzips a file it opens by name: 19 KB became about 620 MB in memory.

    Detection read the file through Python and refused it, but
    ``validate(path, flavor=...)`` skipped detection.
    """
    path = tmp_path / "bomb.xml"
    path.write_bytes(
        gzip.compress(b"<codeBook><stdyDscr>" + b"<x/>" * 1000 + b"</stdyDscr></codeBook>")
    )

    with pytest.raises(etree.XMLSyntaxError):
        validate(path, flavor="codebook")
    with pytest.raises(etree.XMLSyntaxError):
        secure_parse(path)


@FLAVORS
@RECOVER
def test_an_entity_with_markup_is_refused(tmp_path: Path, flavor: _Flavor, recover: bool) -> None:
    """libxml2 left ``&e;`` unexpanded, but still reported the elements in its text.

    The loaders read them as if the document held them.
    """
    doctype = f'<!DOCTYPE {flavor.root} [<!ENTITY e "<x>INJECTED</x>">]>'
    path = flavor.write(tmp_path / "markup.xml", "&e;", doctype)

    with pytest.raises(ValueError, match="the DTD declares the entity &e; with XML markup"):
        flavor.read(path, recover=recover)
    with pytest.raises(ValueError, match="&e;"):
        detect_ddi_format(path)


def test_an_injected_variable_is_never_read(tmp_path: Path) -> None:
    path = tmp_path / "markup.xml"
    path.write_text(
        "<!DOCTYPE codeBook [<!ENTITY e \"<var ID='INJECTED'><labl>x</labl></var>\">]>"
        '<codeBook><dataDscr><var ID="real"><labl>ok</labl></var>&e;</dataDscr></codeBook>',
        encoding="utf-8",
    )
    seen: list[str] = []

    with pytest.raises(ValueError, match="markup"):
        _variables(path, seen)

    assert seen == []


def test_an_entity_without_markup_is_still_read(tmp_path: Path) -> None:
    path = CODEBOOK.write(
        tmp_path / "plain.xml", "x", '<!DOCTYPE codeBook [<!ENTITY t "plain text">]>'
    )

    assert _read_codebook(path, recover=False) == ["x"]


@pytest.mark.parametrize(
    ("code", "message"),
    [
        (1, "Huge input lookup"),
        (2, "xmlSAX2Characters: huge text node"),
        (1, "Excessive depth in document: 256 use XML_PARSE_HUGE option"),
        (40, "AttValue length too long"),
        (63, "CData section too big found"),
        (45, "Comment too big found"),
        (37, "entity value too long"),
        (89, "Maximum entity amplification factor exceeded"),
        (89, "Detected an entity reference loop"),
    ],
)
def test_the_limits_of_libxml2_2_11_are_limits_too(code: int, message: str) -> None:
    """libxml2 2.11, in the lxml wheels for Windows, has no resource-limit code.

    It reports each limit with a generic code and its own message, so a
    file that hit one loaded as if nothing had happened.
    """
    entry = SimpleNamespace(type=code, line=3, message=message)

    with pytest.raises(XMLLimitError, match="line 3"):
        raise_for_limits([entry], "f.xml")


def test_an_ordinary_error_with_a_limit_code_is_not_a_limit() -> None:
    entry = SimpleNamespace(type=40, line=1, message="AttValue: \" or ' expected")

    raise_for_limits([entry], "f.xml")


def test_hardened_options_cannot_be_overridden(tmp_path: Path) -> None:
    path = CODEBOOK.write(tmp_path / "c.xml", "x")

    with pytest.raises(TypeError):
        secure_iterparse(str(path), resolve_entities=True)
    with pytest.raises(TypeError):
        secure_parser(no_network=False)


# ------------------------------------------------------------ the size limits


@pytest.fixture(scope="module")
def long_name_files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """One document per flavor whose root has an attribute name over 50,000 characters.

    Detection reads the root's start tag, so it needs ``huge_tree`` too.
    """
    folder = tmp_path_factory.mktemp("long")
    files = {}
    for flavor in (CODEBOOK, LIFECYCLE, CDI):
        path = flavor.write(folder / f"{flavor.name}.xml", "x")
        text = path.read_text(encoding="utf-8")
        long = f'<{flavor.root} {"a" * 60_000}="x"'
        path.write_text(text.replace(f"<{flavor.root}", long, 1), encoding="utf-8")
        files[flavor.name] = path
    return files


@FLAVORS
def test_detection_follows_huge_tree_on_every_path(
    long_name_files: dict[str, Path], flavor: _Flavor
) -> None:
    """Each function detects the flavor first; that detection ignored ``huge_tree``."""
    path = long_name_files[flavor.name]
    settings = Settings(neo4j_uri="bolt://127.0.0.1:1")
    lifted = settings.model_copy(update={"xml_huge_tree": True})
    calls: list[Callable[[bool], object]] = [
        lambda huge: ddigraph.detect(path, huge_tree=huge),
        lambda huge: list(iter_graph(path, dataset_id="ds", huge_tree=huge)),
        lambda huge: validate(path, huge_tree=huge),
        lambda huge: ddigraph.load(
            path, dataset_id="ds", dry_run=True, settings=lifted if huge else settings
        ),
    ]
    if flavor is LIFECYCLE:
        # The DDI-L frontend checks the root itself, with the flavor given.
        calls.append(lambda huge: list(ir.parse(path, flavor="lifecycle", huge_tree=huge)))

    for call in calls:
        with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
            call(False)
        call(True)


def test_validate_shapes_detection_follows_huge_tree(long_name_files: dict[str, Path]) -> None:
    pytest.importorskip("pyshacl")
    from ddigraph.validation import validate_shapes

    path = long_name_files["cdi"]

    with pytest.raises(XMLLimitError):
        validate_shapes(path)
    validate_shapes(path, huge_tree=True)


@pytest.mark.parametrize(
    "argv",
    [
        ["detect", "{path}"],
        ["load", "{path}", "--dry-run", "--dataset-id", "ds"],
        ["load", "{path}", "--dry-run", "--dataset-id", "ds", "--validate"],
        ["validate", "{path}"],
        ["preview", "{path}"],
    ],
    ids=["detect", "load", "load-validate", "validate", "preview"],
)
@pytest.mark.parametrize("flavor_name", ["codebook", "lifecycle"])
@pytest.mark.parametrize("huge_tree", [False, True], ids=["default", "env"])
def test_cli_detection_reads_the_environment(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    long_name_files: dict[str, Path],
    argv: list[str],
    flavor_name: str,
    huge_tree: bool,
) -> None:
    monkeypatch.setattr(cli, "_create_driver", lambda _settings: _ClosingDriver())
    if huge_tree:
        monkeypatch.setenv("DDIGRAPH_XML_HUGE_TREE", "true")
    else:
        monkeypatch.delenv("DDIGRAPH_XML_HUGE_TREE", raising=False)
    path = long_name_files[flavor_name]

    try:
        cli.main([arg.format(path=path) for arg in argv])
        code: int | str | None = 0
    except SystemExit as exc:
        code = exc.code
    said = f"{code} {capsys.readouterr().err}"

    if huge_tree:
        # load --validate and validate exit 1 when the file does not conform.
        assert "DDIGRAPH_XML_HUGE_TREE" not in said
    else:
        assert code not in (0, None)
        assert "DDIGRAPH_XML_HUGE_TREE" in said


def test_the_public_functions_keep_the_limits_by_default(
    long_name_files: dict[str, Path], huge_files: dict[str, Path]
) -> None:
    """Every ``huge_tree`` keyword defaults to off: the limits stay unless lifted."""
    pytest.importorskip("pandas")
    from ddigraph.backends.networkx import to_networkx
    from ddigraph.backends.pandas import to_dataframes

    codebook, cdi = huge_files["codebook"], huge_files["cdi"]
    calls: list[Callable[[], object]] = [
        lambda: ddigraph.detect(long_name_files["codebook"]),
        lambda: cli._detect_load_format(str(long_name_files["codebook"])),
        lambda: list(iter_graph(cdi)),
        lambda: to_networkx(cdi),
        lambda: to_dataframes(cdi),
        lambda: secure_parse(codebook),
        lambda: list(checked_events(secure_iterparse(str(codebook), recover=True), codebook)),
        lambda: list(ir.parse(cdi)),
        lambda: list(ir.parse(codebook, dataset_id="ds")),
        lambda: list(ir.parse(huge_files["lifecycle"])),
    ]
    for call in calls:
        with pytest.raises(XMLLimitError):
            call()
    # A bare parser raises lxml's own error at the limit.
    too_long = "too long|huge text node|Huge input lookup"
    with codebook.open("rb") as stream, pytest.raises(etree.XMLSyntaxError, match=too_long):
        etree.parse(stream, secure_parser())


@FLAVORS
def test_iter_graph_honours_recover(tmp_path: Path, flavor: _Flavor) -> None:
    """``iter_graph(recover=False)`` must reach the flavor's parser."""
    path = flavor.write(tmp_path / "broken.xml", "R & D")

    assert list(iter_graph(path, flavor=flavor.name, dataset_id="ds"))
    with pytest.raises(etree.XMLSyntaxError):
        list(iter_graph(path, flavor=flavor.name, dataset_id="ds", recover=False))


@pytest.fixture(scope="module")
def huge_files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """One document per flavor with an 11 MB text node."""
    folder = tmp_path_factory.mktemp("huge")
    return {
        flavor.name: flavor.write(folder / f"{flavor.name}.xml", "a" * _HUGE)
        for flavor in (CODEBOOK, LIFECYCLE, CDI)
    }


@FLAVORS
@RECOVER
def test_huge_text_node_fails_without_huge_tree(
    huge_files: dict[str, Path], flavor: _Flavor, recover: bool
) -> None:
    """A recovering parse used to stop at the limit and drop the rest silently."""
    with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
        flavor.read(huge_files[flavor.name], recover=recover)


@FLAVORS
@RECOVER
def test_huge_text_node_parses_with_huge_tree(
    huge_files: dict[str, Path], flavor: _Flavor, recover: bool
) -> None:
    values = flavor.read(huge_files[flavor.name], recover=recover, huge_tree=True)

    assert [len(value or "") for value in values] == [_HUGE]


@FLAVORS
def test_validate_follows_huge_tree(huge_files: dict[str, Path], flavor: _Flavor) -> None:
    path = huge_files[flavor.name]

    with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
        validate(path)
    assert validate(path, huge_tree=True).flavor == flavor.name


@pytest.mark.parametrize("huge_tree", [False, True], ids=["default", "env"])
def test_cli_validate_reads_the_environment(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    huge_files: dict[str, Path],
    huge_tree: bool,
) -> None:
    """``DDIGRAPH_XML_HUGE_TREE`` reaches ``ddigraph validate``."""
    if huge_tree:
        monkeypatch.setenv("DDIGRAPH_XML_HUGE_TREE", "true")
    else:
        monkeypatch.delenv("DDIGRAPH_XML_HUGE_TREE", raising=False)

    try:
        cli.main(["validate", str(huge_files["codebook"])])
        code: int | str | None = 0
    except SystemExit as exc:
        code = exc.code

    if huge_tree:
        # 0 or 1: the file could be checked.
        assert code in (0, 1)
    else:
        assert code == 2
        assert "DDIGRAPH_XML_HUGE_TREE" in capsys.readouterr().err


@FLAVORS
def test_iter_graph_follows_huge_tree(huge_files: dict[str, Path], flavor: _Flavor) -> None:
    """``iter_graph`` feeds DDI-CDI loads, preview, export and the shapes check."""
    path = huge_files[flavor.name]

    with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
        list(iter_graph(path))
    assert list(iter_graph(path, huge_tree=True))


@FLAVORS
def test_preview_and_export_follow_huge_tree(
    huge_files: dict[str, Path], flavor: _Flavor, tmp_path: Path
) -> None:
    path = huge_files[flavor.name]
    out = tmp_path / "out.json"

    with pytest.raises(XMLLimitError):
        ddigraph.preview(path)
    with pytest.raises(XMLLimitError):
        ddigraph.export(path, out, format="json")
    assert ddigraph.preview(path, huge_tree=True)
    assert ddigraph.export(path, out, format="json", huge_tree=True).nodes


def test_validate_shapes_follows_huge_tree(huge_files: dict[str, Path]) -> None:
    pytest.importorskip("pyshacl")
    from ddigraph.validation import validate_shapes

    path = huge_files["codebook"]

    with pytest.raises(XMLLimitError):
        validate_shapes(path)
    assert validate_shapes(path, huge_tree=True).flavor == "codebook"


@FLAVORS
def test_load_reads_xml_huge_tree(huge_files: dict[str, Path], flavor: _Flavor) -> None:
    """``Settings.xml_huge_tree`` reaches the parse of every flavor's load."""
    path = huge_files[flavor.name]
    settings = Settings(neo4j_uri="bolt://127.0.0.1:1")

    with pytest.raises(XMLLimitError):
        ddigraph.load(path, dataset_id="ds", dry_run=True, settings=settings)
    lifted = settings.model_copy(update={"xml_huge_tree": True})

    result = ddigraph.load(path, dataset_id="ds", dry_run=True, settings=lifted)
    chunks = iter_graph(path, dataset_id="ds", huge_tree=True)
    assert result.nodes_written == sum(len(chunk.nodes) for chunk in chunks) > 1


class _ClosingDriver:
    """A driver with no database: the parse got past the limits once it is used."""

    def close(self) -> None:
        return None

    def __getattr__(self, name: str) -> object:
        raise ValueError(f"no Neo4j in this test (the load used the driver's {name})")


#: CLI commands whose parse used to ignore ``DDIGRAPH_XML_HUGE_TREE``.
_CLI_COMMANDS = pytest.mark.parametrize(
    ("flavor_name", "argv"),
    [
        ("cdi", ["load", "{path}", "--dry-run"]),
        ("codebook", ["preview", "{path}"]),
        ("lifecycle", ["export", "{path}", "-o", "{out}", "--format", "json"]),
        ("codebook", ["validate", "{path}", "--shapes"]),
    ],
    ids=["load-cdi", "preview", "export", "validate-shapes"],
)


@_CLI_COMMANDS
@pytest.mark.parametrize("huge_tree", [False, True], ids=["default", "env"])
def test_cli_commands_read_the_environment(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    huge_files: dict[str, Path],
    flavor_name: str,
    argv: list[str],
    huge_tree: bool,
) -> None:
    if "--shapes" in argv:
        pytest.importorskip("pyshacl")
    monkeypatch.setattr(cli, "_create_driver", lambda _settings: _ClosingDriver())
    if huge_tree:
        monkeypatch.setenv("DDIGRAPH_XML_HUGE_TREE", "true")
    else:
        monkeypatch.delenv("DDIGRAPH_XML_HUGE_TREE", raising=False)
    path, out = huge_files[flavor_name], tmp_path / "out.json"

    try:
        cli.main([arg.format(path=path, out=out) for arg in argv])
        code: int | str | None = 0
    except SystemExit as exc:
        code = exc.code
    said = f"{code} {capsys.readouterr().err}"

    if huge_tree:
        # validate exits 1 when the file does not conform, and a load stops at
        # the database this test lacks: either way the file was read.
        assert code in (0, 1, None) or "no Neo4j in this test" in said
    else:
        assert code not in (0, 1, None)
        assert "DDIGRAPH_XML_HUGE_TREE" in said


#: Deeper than libxml2's limit of 2048 levels with ``huge_tree`` on.
_TOO_DEEP = (
    '<codeBook xmlns="ddi:codebook:2_5">' + "<notes>" * 2100 + "</notes>" * 2100 + "</codeBook>"
)


@_NO_HUGE_DEPTH_LIMIT
@RECOVER
def test_a_limit_huge_tree_does_not_lift_says_so(tmp_path: Path, recover: bool) -> None:
    """The error told users to turn on the setting they had already turned on."""
    path = tmp_path / "deep.xml"
    path.write_text(_TOO_DEEP, encoding="utf-8")

    with pytest.raises(XMLLimitError) as lifted:
        _read_codebook(path, recover=recover, huge_tree=True)
    with pytest.raises(XMLLimitError) as default:
        _read_codebook(path, recover=recover)

    assert "already on" in str(lifted.value)
    assert "set DDIGRAPH_XML_HUGE_TREE" not in str(lifted.value)
    assert "set DDIGRAPH_XML_HUGE_TREE" in str(default.value)


@_NO_HUGE_DEPTH_LIMIT
def test_validate_with_huge_tree_on_says_the_limit_cannot_be_lifted(tmp_path: Path) -> None:
    path = tmp_path / "deep.xml"
    path.write_text(_TOO_DEEP, encoding="utf-8")

    with pytest.raises(XMLLimitError, match="already on"):
        validate(path, huge_tree=True)


def _after_errors(errors: int, payload: str) -> str:
    """A Codebook with ``errors`` recoverable syntax errors, then ``payload``."""
    broken = "".join(f'<var ID="bad{i}"><labl>x &amp y</labl></var>' for i in range(errors))
    return f"<codeBook><dataDscr>{broken}{payload}</dataDscr></codeBook>"


@pytest.mark.parametrize("errors", [0, 99, 100, 150])
def test_entity_bomb_after_many_errors_is_refused(tmp_path: Path, errors: int) -> None:
    """libxml2 logs only 100 errors, so the limit it stopped at went unreported.

    The parse then ended early, without a word, and the variables after the
    bomb were lost.
    """
    payload = (
        '<var ID="before"><labl>b</labl></var>'
        '<var ID="bomb" name="&lol9;"><labl>t</labl></var>'
        '<var ID="after"><labl>a</labl></var>'
    )
    path = tmp_path / "bomb.xml"
    path.write_text(_billion_laughs("codeBook") + _after_errors(errors, payload), encoding="utf-8")

    with pytest.raises(XMLLimitError):
        _read_codebook(path, recover=True)


@pytest.mark.parametrize("errors", [0, 99, 100, 150])
def test_huge_text_after_many_errors_is_refused(tmp_path: Path, errors: int) -> None:
    """After 100 logged errors libxml2 no longer held a text node to its 10 MB limit."""
    payload = f'<var ID="big"><labl>{"a" * _HUGE}</labl></var><var ID="after"/>'
    path = tmp_path / "big.xml"
    path.write_text(_after_errors(errors, payload), encoding="utf-8")

    with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
        _read_codebook(path, recover=True)
    labels = _read_codebook(path, recover=True, huge_tree=True)
    assert len(labels[errors] or "") == _HUGE


@pytest.mark.parametrize(
    "template",
    ['<var ID="v"><labl>x</labl>{big}<txt>y</txt></var>', '<var ID="v"><labl>x</labl>{big}</var>'],
    ids=["before-a-sibling", "after-the-last-child"],
)
def test_huge_tail_after_many_errors_is_refused(tmp_path: Path, template: str) -> None:
    """Text between two elements is a text node too, with the same limit."""
    payload = template.format(big="a" * _HUGE)
    path = tmp_path / "tail.xml"
    path.write_text(_after_errors(120, payload), encoding="utf-8")

    with pytest.raises(XMLLimitError) as caught:
        _read_codebook(path, recover=True)

    if not _OLD_LIBXML2:
        assert "11,534,336 bytes" in str(caught.value)


@_NO_HUGE_DEPTH_LIMIT
def test_a_parse_that_stops_before_the_root_closes_is_refused(tmp_path: Path) -> None:
    """Past 100 errors libxml2 stops at its depth limit without a report.

    The parse then ended with only a warning, and the variables after the
    deep tree were lost.
    """
    deep = "<x>" * 2100 + "</x>" * 2100
    payload = f'<var ID="before"><labl>b</labl></var>{deep}<var ID="after"><labl>a</labl></var>'
    path = tmp_path / "deep.xml"
    path.write_text(_after_errors(150, payload), encoding="utf-8")

    with pytest.raises(XMLLimitError, match="before the end of the document"):
        _read_codebook(path, recover=True, huge_tree=True)


def test_a_huge_namespace_uri_never_reaches_the_consumer(tmp_path: Path) -> None:
    """A namespace declaration is not an attribute in lxml, so it went unchecked."""
    good = "".join(f'<var ID="g{i}"><labl>ok</labl></var>' for i in range(30))
    # No child: a child would inherit the declaration and catch it one element late.
    payload = f'<var ID="t" xmlns:p="urn:{"a" * _HUGE}"/>{good}'
    path = tmp_path / "namespace.xml"
    path.write_text(_after_errors(0, payload), encoding="utf-8")
    seen: list[str] = []

    with pytest.raises(XMLLimitError) as caught:
        _variables(path, seen, recover=True)

    assert "t" not in seen
    if not _OLD_LIBXML2:
        assert "attribute xmlns:p of" in str(caught.value)


@pytest.mark.parametrize("errors", [0, 120])
def test_huge_attribute_never_reaches_the_consumer(tmp_path: Path, errors: int) -> None:
    """A recovering parse kept an 11 MB attribute value and passed it on.

    The limit error came only once the whole file was read, so a load had
    already written the value.
    """
    good = "".join(f'<var ID="g{i}"><labl>ok</labl></var>' for i in range(30))
    payload = f'<var ID="t" name="{"a" * _HUGE}"><labl>t</labl></var>{good}'
    path = tmp_path / "attribute.xml"
    path.write_text(_after_errors(errors, payload), encoding="utf-8")
    seen: list[str] = []

    with pytest.raises(XMLLimitError) as caught:
        _variables(path, seen, recover=True)

    assert "t" not in seen
    if not _OLD_LIBXML2:
        assert "attribute name of 11,534,336 bytes" in str(caught.value)
    names = [
        node.properties["name"]
        for chunk in ir.parse(path, dataset_id="ds", recover=True, huge_tree=True)
        for node in chunk.nodes
        if node.properties.get("ddi_id") == "t"
    ]
    assert names == [Text("a" * _HUGE)]


def test_huge_attribute_leaves_nothing_in_a_networkx_graph(tmp_path: Path) -> None:
    networkx = pytest.importorskip("networkx")
    from ddigraph.backends.networkx import to_networkx

    good = "".join(f'<var ID="g{i}"><labl>ok</labl></var>' for i in range(30))
    payload = f'<var ID="t" name="{"a" * _HUGE}"><labl>t</labl></var>{good}'
    path = tmp_path / "attribute.xml"
    path.write_text(_after_errors(0, payload), encoding="utf-8")
    graph = networkx.MultiDiGraph()

    with pytest.raises(XMLLimitError):
        to_networkx(path, graph=graph, flavor="codebook", dataset_id="ds", chunk_size=10)

    values = [value for _, data in graph.nodes(data=True) for value in data.values()]
    assert not [value for value in values if isinstance(value, str) and len(value) > _HUGE // 2]


def test_many_errors_stop_the_parse_early(tmp_path: Path) -> None:
    """The errors are counted as the parse goes, not only once it ends."""
    good = "".join(f'<var ID="g{i}"><labl>ok</labl></var>' for i in range(2000))
    path = tmp_path / "errors.xml"
    path.write_text(_after_errors(120, good), encoding="utf-8")
    seen: list[str] = []

    with pytest.raises(XMLLimitError, match="may already have been written"):
        _variables(path, seen, recover=True)

    assert len(seen) < 600


@pytest.mark.parametrize(
    "template",
    [
        '<var ID="before"><labl>b</labl></var>{big}<var ID="after"><labl>a</labl></var>',
        '<var ID="t" name="{big}"><labl>t</labl></var><var ID="after"><labl>a</labl></var>',
        '<var ID="t"><labl><![CDATA[{big}]]></labl></var><var ID="after"><labl>a</labl></var>',
        '<var ID="n" {name}="x"><labl>n</labl></var><var ID="after"><labl>a</labl></var>',
    ],
    ids=["text-between-variables", "attribute", "cdata", "long-name"],
)
def test_a_limit_past_100_errors_is_refused(tmp_path: Path, template: str) -> None:
    """Past 100 logged errors libxml2 went over these limits without a report.

    It kept an 11 MB attribute value whole, dropped an 11 MB CDATA section
    and a long name, and the text between two variables was never checked.
    The parse went on, with only a warning.
    """
    payload = template.format(big="a" * _HUGE, name="a" * 60_000)
    path = tmp_path / "limit.xml"
    path.write_text(_after_errors(120, payload), encoding="utf-8")

    with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
        _read_codebook(path, recover=True)


def test_99_errors_are_read(tmp_path: Path) -> None:
    path = tmp_path / "errors.xml"
    path.write_text(_after_errors(99, '<var ID="after"><labl>a</labl></var>'), encoding="utf-8")

    assert _read_codebook(path, recover=True)[-1] == "a"


def test_100_errors_are_refused(tmp_path: Path) -> None:
    """libxml2 keeps 100 errors, so a full log may hide a limit it went past."""
    path = tmp_path / "errors.xml"
    path.write_text(_after_errors(100, '<var ID="after"><labl>a</labl></var>'), encoding="utf-8")

    with pytest.raises(XMLLimitError, match="at least 100 syntax errors, the first at line 1"):
        _read_codebook(path, recover=True)


@FLAVORS
def test_many_errors_are_refused_in_every_flavor(tmp_path: Path, flavor: _Flavor) -> None:
    path = flavor.write(tmp_path / "errors.xml", "x &amp y " * 120)

    with pytest.raises(XMLLimitError, match="at least 100 syntax errors"):
        flavor.read(path, recover=True)
    assert flavor.read(path, recover=True, huge_tree=True)


def _limit_warnings(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """Return the parser's warnings but the one per syntax error it recovered from."""
    return [
        record
        for record in caplog.records
        if record.name == "ddigraph.utils.parsing"
        and record.getMessage() != "Recovered DDI XML parse error"
    ]


def test_many_errors_with_huge_tree_are_read_with_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A file you trust is read, and the log says parts of it may be missing."""
    path = tmp_path / "errors.xml"
    path.write_text(_after_errors(120, '<var ID="after"><labl>a</labl></var>'), encoding="utf-8")

    with caplog.at_level("WARNING", logger="ddigraph.utils.parsing"):
        labels = _read_codebook(path, recover=True, huge_tree=True)

    assert labels[-1] == "a"
    [record] = _limit_warnings(caplog)
    assert "first 100 errors" in record.getMessage()


def test_warnings_do_not_count_as_errors(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """libxml2 caps warnings apart from errors, and a warning hides nothing.

    A namespace with a relative URI is a warning, one per declaration.
    """
    relative = "".join(f'<x xmlns="rel{i}"/>' for i in range(150))
    path = tmp_path / "warnings.xml"
    path.write_text(
        _after_errors(5, relative + '<var ID="after"><labl>a</labl></var>'), encoding="utf-8"
    )

    with caplog.at_level("WARNING", logger="ddigraph.utils.parsing"):
        labels = _read_codebook(path, recover=True)

    assert labels[-1] == "a"
    assert not _limit_warnings(caplog)


def test_fewer_errors_leave_no_warning(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / "few.xml"
    path.write_text(_after_errors(5, ""), encoding="utf-8")

    with caplog.at_level("WARNING", logger="ddigraph.utils.parsing"):
        _read_codebook(path, recover=True)

    assert not _limit_warnings(caplog)


# --------------------------------------------------------- format detection


def test_empty_file_raises(tmp_path: Path) -> None:
    path = tmp_path / "empty.xml"
    path.write_bytes(b"")

    with pytest.raises(ValueError, match="is empty"):
        detect_ddi_format(path)
    with pytest.raises(ValueError, match="is empty"):
        ddigraph.detect(path)


@pytest.mark.parametrize(
    "content",
    ["   \n", '<?xml version="1.0"?>', "<!-- only a comment -->", "@prefix ex: <http://x/> ."],
    ids=["whitespace", "declaration", "comment", "turtle"],
)
def test_file_without_a_root_element_raises(tmp_path: Path, content: str) -> None:
    path = tmp_path / "rootless.xml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match="has no XML root element"):
        detect_ddi_format(path)


def test_long_name_in_the_root_names_the_setting(tmp_path: Path) -> None:
    """A name over libxml2's 50,000-character limit is a size limit too.

    Detection said only "has no XML root element: Name too long".
    """
    path = tmp_path / "long.xml"
    path.write_text("<codeBook " + "a" * 60_000 + '="x"/>', encoding="utf-8")

    with pytest.raises(XMLLimitError, match="DDIGRAPH_XML_HUGE_TREE"):
        detect_ddi_format(path)
    assert detect_ddi_format(path, huge_tree=True) == "codebook"


@pytest.mark.parametrize(("root", "flavor"), [("<Wrapper/>", "cdi"), ("<codebook/>", "codebook")])
def test_roots_detected_by_name_alone(tmp_path: Path, root: str, flavor: str) -> None:
    """A Wrapper root is DDI-CDI without a namespace, and Codebook's root may be lowercase."""
    path = tmp_path / "root.xml"
    path.write_text(root, encoding="utf-8")

    assert detect_ddi_format(path) == flavor


@pytest.mark.parametrize(
    "root", ["<ddi-cdi-mapping-notes/>", '<notes xmlns="urn:x"><ddi-cdi/></notes>']
)
def test_ddi_cdi_in_a_local_name_is_not_cdi(tmp_path: Path, root: str) -> None:
    """Only a DDI-CDI namespace, or a Wrapper root, makes a file DDI-CDI."""
    path = tmp_path / "notes.xml"
    path.write_text(root, encoding="utf-8")

    with pytest.raises(ValueError, match="Cannot tell which DDI flavor"):
        detect_ddi_format(path)


def test_a_recovering_lifecycle_parse_reads_a_root_it_can_fix(tmp_path: Path) -> None:
    """The root check read the root strictly, so a bare ``&`` in it failed every load."""
    path = LIFECYCLE.write(tmp_path / "amp.xml", "label")
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "<FragmentInstance ", '<FragmentInstance a="R&D" '
        ),
        encoding="utf-8",
    )

    assert _read_lifecycle(path, recover=True) == ["label"]
    with pytest.raises(ValueError):
        _read_lifecycle(path, recover=False)


def test_unknown_root_raises_naming_it_and_the_supported_roots(tmp_path: Path) -> None:
    """An unknown root used to be taken for Codebook."""
    path = tmp_path / "other.xml"
    path.write_text("<StudyCatalogue><entry/></StudyCatalogue>", encoding="utf-8")

    with pytest.raises(ValueError) as excinfo:
        detect_ddi_format(path)

    message = str(excinfo.value)
    assert "<StudyCatalogue>" in message
    for root in ("codeBook", "FragmentInstance", "DDI-CDI"):
        assert root in message


def test_unknown_root_with_fragment_children_is_not_lifecycle(tmp_path: Path) -> None:
    """Only a FragmentInstance can be loaded, so other roots are not DDI-L."""
    path = tmp_path / "fragments.xml"
    path.write_text("<Bundle><Fragment><Instrument/></Fragment></Bundle>", encoding="utf-8")

    with pytest.raises(ValueError, match="<Bundle>"):
        detect_ddi_format(path)


def test_cli_detect_reports_an_unknown_root(tmp_path: Path) -> None:
    path = tmp_path / "other.xml"
    path.write_text("<other/>", encoding="utf-8")

    with pytest.raises(SystemExit, match="<other>"):
        cli.main(["detect", str(path)])


def test_cli_load_reports_an_unknown_root_before_connecting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "other.xml"
    path.write_text("<other/>", encoding="utf-8")

    def no_driver(_settings: Settings) -> None:
        raise AssertionError("connected before the format was known")

    monkeypatch.setattr(cli, "_create_driver", no_driver)

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["load", str(path), "--dataset-id", "x"])

    assert excinfo.value.code == 2
    assert "<other>" in capsys.readouterr().err


def test_cli_validate_cannot_check_an_unknown_root(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "other.xml"
    path.write_text("<other/>", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["validate", str(path)])

    assert excinfo.value.code == 2
    assert "<other>" in capsys.readouterr().err


# ------------------------------------------------------------- DDIInstance


_DDI_INSTANCE = """<?xml version="1.0" encoding="UTF-8"?>
<DDIInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3">
    <r:Agency>test.org</r:Agency>
    <r:ID>instance-1</r:ID>
    <r:Version>1.0</r:Version>
</DDIInstance>
"""

_REFUSAL = "only FragmentInstance documents can be loaded"


@pytest.fixture
def ddi_instance(tmp_path: Path) -> Path:
    path = tmp_path / "instance.xml"
    path.write_text(_DDI_INSTANCE, encoding="utf-8")
    return path


def test_ddi_instance_is_detected_as_lifecycle(ddi_instance: Path) -> None:
    """It used to be taken for Codebook, so validate picked the wrong schema."""
    assert detect_ddi_format(ddi_instance) == "lifecycle"
    assert ddigraph.detect(ddi_instance) == "lifecycle"


def test_ddi_instance_validates_against_the_ddi_l_schema(ddi_instance: Path) -> None:
    result = validate(ddi_instance)

    assert result.flavor == "lifecycle"
    assert result.version == "3_3"
    assert result.schema.name == "instance_3_3.xsd"


def test_lifecycle_parser_refuses_a_ddi_instance(ddi_instance: Path) -> None:
    """It used to produce nothing, without a word."""
    with pytest.raises(ValueError, match=_REFUSAL) as excinfo:
        list(ir.parse(ddi_instance))

    assert "<DDIInstance>" in str(excinfo.value)


def test_preview_and_export_path_refuses_a_ddi_instance(ddi_instance: Path) -> None:
    with pytest.raises(ValueError, match=_REFUSAL):
        list(iter_graph(ddi_instance))


class _NoWriteDriver:
    """A driver that fails the test on any use but closing it."""

    def __enter__(self) -> _NoWriteDriver:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def close(self) -> None:
        return None

    def __getattr__(self, name: str) -> object:
        raise AssertionError(f"a DDIInstance load used the driver's {name}")


def test_lifecycle_load_refuses_a_ddi_instance_before_the_purge(
    ddi_instance: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ddigraph import api

    monkeypatch.setattr(api, "_sync_driver", lambda _settings: _NoWriteDriver())

    with pytest.raises(ValueError, match=_REFUSAL):
        ddigraph.load(ddi_instance, replace=True)


def test_cli_load_refuses_a_ddi_instance(
    ddi_instance: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "_create_driver", lambda _settings: _NoWriteDriver())

    with pytest.raises(SystemExit, match=_REFUSAL):
        cli.main(["load", str(ddi_instance), "--replace"])


def test_cli_preview_refuses_a_ddi_instance(ddi_instance: Path) -> None:
    with pytest.raises(SystemExit, match=_REFUSAL):
        cli.main(["preview", str(ddi_instance)])
