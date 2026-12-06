"""Containment.

Hostile input (XXE, billion laughs, an external DTD, oversize text) is refused or
contained by ``ir.parse``, which reads no other file and opens no socket.

Each flavor gets each attack: an external entity naming a local file or a
URL (XXE), an external parameter entity, an external DTD, an entity bomb
(billion laughs) and a text node over libxml2's 10 MB limit. A bomb and an
oversize text are refused (``ValueError`` or an XML syntax error); the
others may be read, but nothing of what they point at reaches the stream.
While a file is read, Python's ``open`` may open only that file and the
parse's own temporary files, which are gone once it ends, and no socket
may connect. libxml2 opens files and sockets itself, so a local
HTTP server checks that it fetches nothing, and each local file and URL
is or declares an entity the document uses where the stream keeps it:
whatever libxml2 read of it would reach the stream.
"""

from __future__ import annotations

import builtins
import io
import os
import socket
import tempfile
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import msgspec
import pytest
from lxml import etree

from ddigraph import ir

#: A language tag, so that ``xml:lang`` keeps it too.
_SECRET = "x-contain-secret"

#: Root tag and a document, by flavor: ``{text}`` is in a text field the stream keeps, and
#: ``{attribute}`` in an attribute it keeps. libxml2 leaves an entity it does not resolve in
#: text, but expands an entity that a DTD it read declares in an attribute.
_DOCUMENTS = {
    "codebook": (
        "codeBook",
        '<codeBook xmlns="ddi:codebook:2_6"><dataDscr>'
        '<var ID="v1" name="{attribute}"><labl>{text}</labl></var></dataDscr></codeBook>',
    ),
    "lifecycle": (
        "FragmentInstance",
        '<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
        'xmlns:d="ddi:datacollection:3_3"><Fragment><d:QuestionItem>'
        "<r:Agency>a.org</r:Agency><r:ID>q1</r:ID><r:Version>1</r:Version>"
        "<r:Label><r:Content>{text}</r:Content></r:Label><d:QuestionText><d:LiteralText>"
        "<d:Text xml:lang='{attribute}'>t</d:Text></d:LiteralText></d:QuestionText>"
        "</d:QuestionItem></Fragment></FragmentInstance>",
    ),
    "cdi": (
        "Wrapper",
        '<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">'
        "<Concept><identifier><uri>k</uri></identifier><name><name>{text}</name></name>"
        "<LabelForDisplay xml:lang='{attribute}'>t</LabelForDisplay></Concept></Wrapper>",
    ),
}


def _bomb(root: str) -> str:
    """A DOCTYPE whose ``&lol9;`` would expand to a billion ``lol``."""
    entities = "".join(
        f'<!ENTITY lol{i} "{(f"&lol{i - 1};" if i > 1 else "&lol;") * 10}">' for i in range(1, 10)
    )
    return f'<!DOCTYPE {root} [<!ENTITY lol "lol">{entities}]>'


#: Attack -> (DOCTYPE, text, attribute, whether it must be refused); ``{root}``,
#: ``{secret}`` (a text file), ``{dtd}`` (a DTD file that declares ``y``) and ``{url}`` are
#: filled in. An external entity in an attribute is not well-formed, so ``&x;`` is in text only.
_ATTACKS: dict[str, tuple[str, str, str, bool]] = {
    "xxe-file": ('<!DOCTYPE {root} [<!ENTITY x SYSTEM "{secret}">]>', "&x;", "en", False),
    "xxe-http": ('<!DOCTYPE {root} [<!ENTITY x SYSTEM "{url}/entity">]>', "&x;", "en", False),
    "parameter-entity": (
        '<!DOCTYPE {root} [<!ENTITY % x SYSTEM "{url}/parameter"> %x;]>',
        "&y;",
        "&y;",
        False,
    ),
    "external-dtd": ('<!DOCTYPE {root} SYSTEM "{url}/dtd">', "&y;", "&y;", False),
    "external-dtd-file": ('<!DOCTYPE {root} SYSTEM "{dtd}">', "&y;", "&y;", False),
    "billion-laughs": ("{bomb}", "&lol9;", "en", True),
    "oversize-text": ("", "x" * (11 * 1024 * 1024), "en", True),
}


@pytest.fixture(scope="module")
def server() -> Iterator[tuple[str, list[str]]]:
    """Serve an entity and a DTD on localhost that would put the secret in the stream."""
    hits: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            hits.append(self.path)
            body = f'<!ENTITY y "{_SECRET}">{_SECRET}'.encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            return None

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}", hits
    finally:
        httpd.shutdown()
        httpd.server_close()


@contextmanager
def _watched() -> Iterator[tuple[list[str], list[object]]]:
    """Record every file Python opens, and refuse and record every socket connection."""
    opened: list[str] = []
    connected: list[object] = []

    def recording(real: Callable[..., Any]) -> Callable[..., Any]:
        def open_(file: Any, *args: Any, **kwargs: Any) -> Any:
            opened.append(f"fd {file}" if isinstance(file, int) else os.fspath(file))
            return real(file, *args, **kwargs)

        return open_

    def refuse(address: object) -> None:
        connected.append(address)
        raise OSError(f"ir.parse connected to {address}")

    with pytest.MonkeyPatch.context() as patch:
        for module in (builtins, io, os):
            patch.setattr(module, "open", recording(module.open))
        patch.setattr(socket.socket, "connect", lambda _socket, address: refuse(address))
        patch.setattr(socket.socket, "connect_ex", lambda _socket, address: refuse(address))
        patch.setattr(socket, "create_connection", lambda address, *_args, **_kw: refuse(address))
        yield opened, connected


@pytest.mark.parametrize("recover", [True, False], ids=["recover", "strict"])
@pytest.mark.parametrize("attack", sorted(_ATTACKS))
@pytest.mark.parametrize("flavor", sorted(_DOCUMENTS))
def test_hostile_input_is_refused_or_contained(
    flavor: str,
    attack: str,
    recover: bool,
    tmp_path: Path,
    server: tuple[str, list[str]],
) -> None:
    url, hits = server
    secret = tmp_path / "secret.txt"
    secret.write_text(_SECRET, encoding="utf-8")
    dtd = tmp_path / "secret.dtd"
    dtd.write_text(f'<!ENTITY y "{_SECRET}">', encoding="utf-8")
    root, template = _DOCUMENTS[flavor]
    doctype, text, attribute, refused = _ATTACKS[attack]
    path = tmp_path / f"{flavor}.xml"
    doctype = doctype.format(
        root=root, secret=secret.as_uri(), dtd=dtd.as_uri(), url=url, bomb=_bomb(root)
    )
    path.write_text(doctype + template.format(text=text, attribute=attribute), encoding="utf-8")
    hits.clear()
    scratch = tmp_path / "scratch"
    scratch.mkdir()

    with _watched() as (opened, connected), pytest.MonkeyPatch.context() as patch:
        patch.setattr(tempfile, "tempdir", str(scratch))
        try:
            stream = msgspec.json.encode(list(ir.parse(path, dataset_id="x", recover=recover)))
        except (ValueError, etree.XMLSyntaxError):
            stream = None

    assert {name for name in opened if not Path(name).is_relative_to(scratch)} <= {str(path)}, (
        opened
    )
    assert list(scratch.iterdir()) == []
    assert connected == []
    assert hits == []
    if refused:
        assert stream is None, f"{attack} was read"
    else:
        assert stream is None or _SECRET.encode() not in stream


@pytest.mark.parametrize("slot", ["text", "attribute"])
@pytest.mark.parametrize("flavor", sorted(_DOCUMENTS))
def test_the_secret_would_reach_the_stream(flavor: str, slot: str, tmp_path: Path) -> None:
    """Each document keeps both its slots, so a secret an attack put there would show."""
    values = {"text": "t", "attribute": "en", slot: _SECRET}
    path = tmp_path / f"{flavor}.xml"
    path.write_text(_DOCUMENTS[flavor][1].format(**values), encoding="utf-8")

    assert _SECRET.encode() in msgspec.json.encode(list(ir.parse(path, dataset_id="x")))
