"""Tests for the HTTP API in :mod:`ddigraph.server` (the ``api`` extra).

Nothing here touches a database: ``/health`` is pointed at a closed port or a
fake driver, and ``ddigraph.load`` / ``ddigraph.bootstrap`` are replaced. A
test that runs jobs uses ``TestClient`` as a context manager, so the app's
lifespan starts the job worker.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import socket
import sys
import tempfile
import threading
import time
from collections.abc import Iterator, MutableMapping
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from hypothesis import example, given, strategies as st

pytest.importorskip("fastapi", reason="the HTTP API needs the [api] extra")

from fastapi.testclient import TestClient
from pydantic import SecretStr
from test_ir_engine import fake_core

import ddigraph
from ddigraph import server
from ddigraph.api import LoadResult
from ddigraph.config import Settings
from ddigraph.ir.model import Conflict, Provenance

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CDI = FIXTURES / "cdi_sample.xml"
CDI_VALID = FIXTURES / "cdi_valid_minimal.xml"

TOKEN = "s3cret-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def _settings(**overrides: Any) -> Settings:
    """Settings that never reach a real Neo4j and ignore the DDIGRAPH_API_* variables."""
    # The rate limit is off unless a test turns it on, so tests that poll a
    # job are not refused; the rate-limit tests set it themselves.
    values: dict[str, Any] = {
        "neo4j_uri": "bolt://127.0.0.1:1",
        "api_token": None,
        "api_public_reads": False,
        "api_rate_limit": 0,
    }
    values.update(overrides)
    return Settings(**values)


def _client(**overrides: Any) -> TestClient:
    return TestClient(server.create_app(_settings(**overrides)))


def _upload(path: Path, name: str | None = None) -> dict[str, tuple[str, bytes]]:
    return {"file": (name or path.name, path.read_bytes())}


@pytest.fixture
def scratch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Send every temporary directory here, so a test can see what is left."""
    root = tmp_path / "tmp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


# --------------------------------------------------------------------- health


def test_health_reports_unreachable_neo4j() -> None:
    response = _client().get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": ddigraph.__version__,
        "neo4j": "unreachable",
    }


def test_health_reports_ok_when_neo4j_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, Any, dict[str, Any]]] = []

    class FakeDriver:
        async def verify_connectivity(self) -> None:
            calls.append(("verify", None, {}))

        async def close(self) -> None:
            calls.append(("close", None, {}))

    def fake_driver(uri: str, *, auth: Any, **kwargs: Any) -> FakeDriver:
        calls.append((uri, auth, kwargs))
        return FakeDriver()

    monkeypatch.setattr(server, "AsyncGraphDatabase", SimpleNamespace(driver=fake_driver))
    client = _client(neo4j_uri="bolt://db:7687", neo4j_user="u", neo4j_password=SecretStr("p"))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["neo4j"] == "ok"
    assert calls[0] == (
        "bolt://db:7687",
        ("u", "p"),
        {"connection_timeout": server.HEALTH_TIMEOUT_S},
    )
    assert [name for name, _, _ in calls[1:]] == ["verify", "close"]


def test_health_gives_up_when_neo4j_does_not_answer_in_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closed: list[bool] = []

    class SlowDriver:
        async def verify_connectivity(self) -> None:
            await asyncio.sleep(1)

        async def close(self) -> None:
            closed.append(True)

    monkeypatch.setattr(
        server, "AsyncGraphDatabase", SimpleNamespace(driver=lambda *a, **k: SlowDriver())
    )
    monkeypatch.setattr(server, "HEALTH_TIMEOUT_S", 0.01)

    response = _client().get("/health")

    assert response.json()["neo4j"] == "unreachable"
    assert closed == [True]


def test_health_logs_why_neo4j_is_unreachable(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="ddigraph.server")

    _client().get("/health")

    [record] = [r for r in caplog.records if r.getMessage() == "Neo4j health check failed"]
    assert "ServiceUnavailable" in vars(record)["error"]


def test_health_answers_when_settings_cannot_build_a_driver() -> None:
    # A TLS setting the driver cannot honour raises ValueError in driver_kwargs.
    client = _client(encrypted=True, trusted_certificates="NOT_A_POLICY")

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["neo4j"] == "unreachable"


# ----------------------------------------------------------- read endpoints


@pytest.mark.parametrize(
    ("path", "flavor"),
    [(CODEBOOK, "codebook"), (LIFECYCLE, "lifecycle"), (CDI, "cdi")],
)
def test_detect(path: Path, flavor: str) -> None:
    response = _client().post("/detect", files=_upload(path))

    assert response.status_code == 200
    assert response.json() == {"format": flavor}


@pytest.mark.parametrize(
    ("fmt", "media_type", "marker"),
    [
        ("text", "text/plain", "Nodes: "),
        ("mermaid", "text/plain", "graph LR"),
        ("html", "text/html", "<!DOCTYPE html>"),
    ],
)
def test_preview_formats(fmt: str, media_type: str, marker: str) -> None:
    response = _client().post(f"/preview?format={fmt}", files=_upload(LIFECYCLE))

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(media_type)
    assert marker in response.text


def test_preview_passes_options_and_defaults_dataset_id_to_the_file_stem(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[dict[str, Any]] = []

    def fake_preview(path: Path, **kwargs: Any) -> str:
        seen.append(kwargs)
        return "ok\n"

    monkeypatch.setattr(ddigraph, "preview", fake_preview)
    client = _client(chunk_size=17, memory_limit_mb=16)

    client.post("/preview", files=_upload(CODEBOOK, "Labour Force.xml"))
    client.post(
        "/preview?format=mermaid&limit=3&flavor=codebook&dataset_id=lfs",
        files=_upload(CODEBOOK),
    )

    assert seen == [
        {
            "format": "text",
            "limit": 0,
            "flavor": None,
            "dataset_id": "Labour_Force",
            "chunk_size": 17,
            "huge_tree": False,
            "memory_limit": 16 * 2**20,
            "engine": "auto",
        },
        {
            "format": "mermaid",
            "limit": 3,
            "flavor": "codebook",
            "dataset_id": "lfs",
            "chunk_size": 17,
            "huge_tree": False,
            "memory_limit": 16 * 2**20,
            "engine": "auto",
        },
    ]


def test_validate_reports_a_valid_file() -> None:
    response = _client().post("/validate", files=_upload(CDI_VALID))

    assert response.status_code == 200
    assert response.json() == {
        "valid": True,
        "flavor": "cdi",
        "version": None,
        "schema": "ddi-cdi.xsd",
        "issues": [],
    }


def test_validate_answers_200_for_an_invalid_file() -> None:
    response = _client().post("/validate?max_issues=2", files=_upload(LIFECYCLE))

    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert body["flavor"] == "lifecycle"
    assert body["version"] == "3_3"
    assert len(body["issues"]) == 2
    assert set(body["issues"][0]) == {"line", "column", "message"}


def test_validate_answers_400_for_bytes_that_do_not_match_the_encoding() -> None:
    """Bytes that do not match the declared encoding make lxml raise a plain OSError."""
    body = b'<?xml version="1.0" encoding="UTF-8"?>\n<codeBook>\xff\xfe</codeBook>\n'

    response = _client().post("/validate", files={"file": ("bad.xml", body)})

    assert response.status_code == 400
    # libxml2 words it "Invalid bytes in character encoding" (2.12 and later)
    # or "Input is not proper UTF-8, indicate encoding" (2.11, on Windows).
    assert "encoding" in response.json()["detail"]


def test_validate_keeps_20_issues_by_default_like_the_cli() -> None:
    client = _client()

    default = client.post("/validate", files=_upload(LIFECYCLE)).json()
    every = client.post("/validate?max_issues=0", files=_upload(LIFECYCLE)).json()

    assert len(default["issues"]) == 20
    assert len(every["issues"]) > 20


def test_export_turtle_parses_as_rdf() -> None:
    rdflib = pytest.importorskip("rdflib")

    response = _client().post("/export", files=_upload(LIFECYCLE))

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/turtle")
    graph = rdflib.Graph().parse(data=response.text, format="turtle")
    assert len(graph) > 0


@pytest.mark.parametrize(
    ("fmt", "media_type"),
    [
        ("ntriples", "application/n-triples"),
        ("jsonld", "application/ld+json"),
        ("rdfxml", "application/rdf+xml"),
        ("json", "application/json"),
    ],
)
def test_export_media_types(fmt: str, media_type: str) -> None:
    pytest.importorskip("rdflib")

    response = _client().post(f"/export?format={fmt}", files=_upload(CDI))

    assert response.status_code == 200
    assert response.headers["content-type"] == media_type
    assert response.content


def test_export_passes_options_through(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str, dict[str, Any]]] = []

    def fake_export(path: Path, out: Path, **kwargs: Any) -> SimpleNamespace:
        seen.append((out.name, kwargs))
        out.write_bytes(b"<urn:a> <urn:b> <urn:c> .\n")
        return SimpleNamespace(path=out)

    monkeypatch.setattr(ddigraph, "export", fake_export)
    params = {"format": "ntriples", "flavor": "codebook", "dataset_id": "lfs"}

    client = _client(chunk_size=17, memory_limit_mb=16, engine="rust")
    response = client.post("/export", params=params, files=_upload(LIFECYCLE))

    assert response.text == "<urn:a> <urn:b> <urn:c> .\n"
    options = {"chunk_size": 17, "huge_tree": False, "memory_limit": 16 * 2**20, "engine": "rust"}
    assert seen == [("export.nt", {**params, **options})]


@pytest.mark.parametrize("route", ["/preview", "/export?format=json"])
def test_the_routes_read_the_file_with_the_engine_the_settings_name(
    route: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = fake_core(monkeypatch)
    assert _client(engine="lxml").post(route, files=_upload(CDI)).status_code == 200
    assert calls == []

    response = _client(engine="rust").post(route, files=_upload(CDI))

    assert response.status_code == 200
    assert [call["flavor"] for call in calls] == ["cdi"]


def test_the_rust_engine_without_ddigraph_core_is_a_bad_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)

    response = _client(engine="rust").post("/preview", files=_upload(CDI))

    assert response.status_code == 400
    assert "pip install --force-reinstall ./rust" in response.json()["detail"]


def test_export_uses_the_file_stem_as_codebook_dataset_id() -> None:
    response = _client().post("/export?format=json", files=_upload(CODEBOOK, "survey.xml"))

    nodes = json.loads(response.content)["nodes"]
    dataset_ids = {node["properties"].get("dataset_id") for node in nodes}
    assert "survey" in dataset_ids
    assert "upload" not in dataset_ids


@pytest.mark.parametrize("format", ["csv", "arrow", "neo4j-import"])
def test_a_format_that_writes_a_directory_is_refused(format: str) -> None:
    response = _client().post(f"/export?format={format}", files=_upload(CODEBOOK))

    assert response.status_code == 400
    assert response.json()["detail"] == (
        f"{format} writes a directory of files; use the ddigraph export command for it"
    )


@pytest.mark.parametrize(
    ("endpoint", "path", "expected"),
    [
        ("/detect", None, "has no XML root element"),
        ("/preview?format=pdf", CODEBOOK, "Unknown preview format 'pdf'"),
        ("/preview?flavor=nope", CODEBOOK, "Unknown flavor 'nope'"),
        ("/validate?flavor=nope", CODEBOOK, "No bundled schema for flavor 'nope'"),
        ("/export?format=pdf", CODEBOOK, "Unknown export format 'pdf'"),
    ],
)
def test_ddigraph_errors_are_400_with_the_message(
    endpoint: str, path: Path | None, expected: str
) -> None:
    files = _upload(path) if path else {"file": ("broken.xml", b"not xml at all")}

    response = _client().post(endpoint, files=files)

    assert response.status_code == 400
    assert expected in response.json()["detail"]
    assert "Traceback" not in response.text


def test_missing_extra_is_400(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_rdflib(*args: Any, **kwargs: Any) -> None:
        raise ImportError('pip install "ddigraph[rdf]"')

    monkeypatch.setattr(ddigraph, "export", no_rdflib)

    response = _client().post("/export", files=_upload(CODEBOOK))

    assert response.status_code == 400
    assert response.json() == {"detail": 'pip install "ddigraph[rdf]"'}


#: Elements nested past libxml2's default depth limit of 256.
DEEP_CODEBOOK = (
    '<codeBook xmlns="ddi:codebook:2_5">' + "<notes>" * 300 + "</notes>" * 300 + "</codeBook>"
).encode()

#: A root whose attribute name is past libxml2's default name limit of 50 000.
LONG_NAME_ROOT = ('<codeBook xmlns="ddi:codebook:2_5" ' + "a" * 60_000 + '="x"/>').encode()


@pytest.mark.parametrize(
    ("endpoint", "body"),
    [
        ("/validate", DEEP_CODEBOOK),
        ("/detect", LONG_NAME_ROOT),
        ("/preview", DEEP_CODEBOOK),
        ("/export?format=json", DEEP_CODEBOOK),
    ],
    ids=["validate", "detect", "preview", "export"],
)
def test_xml_huge_tree_reaches_the_parser(endpoint: str, body: bytes) -> None:
    files = {"file": ("big.xml", body)}

    default = _client().post(endpoint, files=files)
    lifted = _client(xml_huge_tree=True).post(endpoint, files=files)

    assert default.status_code == 400
    assert "DDIGRAPH_XML_HUGE_TREE" in default.json()["detail"]
    assert lifted.status_code == 200


# ------------------------------------------------------------------ uploads


def test_create_app_reads_its_settings_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, scratch: Path
) -> None:
    monkeypatch.setenv("DDIGRAPH_API_MAX_UPLOAD_MB", "1")
    client = TestClient(server.create_app())

    response = client.post("/detect", files={"file": ("big.xml", b" " * (1024 * 1024 + 1))})

    assert response.status_code == 413


def test_upload_over_the_limit_is_413(scratch: Path) -> None:
    client = _client(api_max_upload_mb=1)
    one_mb = 1024 * 1024

    too_big = client.post("/detect", files={"file": ("big.xml", b" " * (one_mb + 1))})
    at_limit = client.post("/detect", files={"file": ("big.xml", b" " * one_mb)})

    assert too_big.status_code == 413
    assert "DDIGRAPH_API_MAX_UPLOAD_MB" in too_big.json()["detail"]
    # Exactly the limit gets through to the parser, which rejects the blanks.
    assert at_limit.status_code == 400
    assert list(scratch.iterdir()) == []


def test_upload_is_saved_under_a_safe_name_and_deleted(
    scratch: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[tuple[Path, bool]] = []

    def fake_detect(path: Path, **kwargs: Any) -> str:
        saved.append((path, path.is_file()))
        return "codebook"

    monkeypatch.setattr(ddigraph, "detect", fake_detect)
    client = _client()

    client.post("/detect", files=_upload(CODEBOOK, "../../etc/survey.TTL"))
    client.post("/detect", files=_upload(CODEBOOK, "survey.x m;l"))

    assert [(path.name, existed) for path, existed in saved] == [
        ("upload.TTL", True),
        ("upload", True),
    ]
    assert all(path.parent.parent == scratch for path, _ in saved)
    assert list(scratch.iterdir()) == []


def test_upload_is_deleted_after_an_error(scratch: Path) -> None:
    response = _client().post("/validate", files={"file": ("x.xml", b"<unclosed>")})

    assert response.status_code == 400
    assert list(scratch.iterdir()) == []


# -------------------------------------------------------- write endpoints


def _load_result(dataset_id: str | None, *, dry_run: bool = False) -> LoadResult:
    kept = Provenance("survey.xml", "codebook", 3)
    return LoadResult(
        flavor="codebook",
        target="bolt://127.0.0.1:1",
        dataset_id=str(dataset_id),
        nodes_written=3,
        relationships_written=2,
        stubs=1,
        references=2,
        resolved=1,
        unresolved={"not_in_file": 1},
        conflicts=[Conflict("k" * 32, "Variable", kept, Provenance("survey.xml", "codebook", 9))],
        duration_s=0.5,
        dry_run=dry_run,
    )


@pytest.fixture
def fake_writes(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, Any, dict[str, Any]]]:
    """Replace ``ddigraph.load`` and ``ddigraph.bootstrap`` with recorders."""
    calls: list[tuple[str, Any, dict[str, Any]]] = []

    def fake_load(path: Path, **kwargs: Any) -> LoadResult:
        calls.append(("load", (path.name, path.is_file()), kwargs))
        return _load_result(kwargs["dataset_id"], dry_run=kwargs["dry_run"])

    def fake_bootstrap(**kwargs: Any) -> list[str]:
        calls.append(("bootstrap", None, kwargs))
        return ["DROP INDEX `old` IF EXISTS"] if kwargs["drop_legacy"] else ["CREATE ..."]

    monkeypatch.setattr(ddigraph, "load", fake_load)
    monkeypatch.setattr(ddigraph, "bootstrap", fake_bootstrap)
    return calls


@pytest.fixture
def gate(monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    """Make ``ddigraph.load`` wait in its thread until the test releases it.

    ``started`` is set once a load runs, and ``paths`` lists the files the
    loads saw, with whether each one still existed. A load that is never
    released raises after 5 s, so a test that blocks the event loop fails
    instead of hanging.
    """
    state = SimpleNamespace(started=threading.Event(), release=threading.Event(), paths=[])

    def slow_load(path: Path, **kwargs: Any) -> LoadResult:
        state.paths.append((path, path.is_file()))
        state.started.set()
        if not state.release.wait(timeout=5):
            raise RuntimeError("the test never released the load")
        return _load_result(kwargs["dataset_id"])

    monkeypatch.setattr(ddigraph, "load", slow_load)
    yield state
    state.release.set()


def _jobs_client(**overrides: Any) -> TestClient:
    """A client, with the token unless told otherwise, to use as a context manager."""
    return TestClient(server.create_app(_settings(**{"api_token": SecretStr(TOKEN), **overrides})))


def _wait(client: TestClient, job_id: str, timeout: float = 10.0) -> dict[str, Any]:
    """Poll ``/jobs/{job_id}`` until the job has finished, and return it."""
    deadline = time.monotonic() + timeout
    while True:
        body: dict[str, Any] = client.get(f"/jobs/{job_id}", headers=AUTH).json()
        if body["status"] in {"succeeded", "failed"}:
            return body
        assert time.monotonic() < deadline, body
        time.sleep(0.01)


def _write(client: TestClient, endpoint: str, headers: dict[str, str]) -> Any:
    if endpoint == "/load":
        return client.post(endpoint, files=_upload(CODEBOOK), headers=headers)
    if endpoint.startswith("/jobs/"):
        return client.get(endpoint, headers=headers)
    return client.post(endpoint, headers=headers)


@pytest.mark.parametrize("endpoint", ["/load", "/bootstrap", "/jobs/0123"])
def test_write_endpoints_are_off_without_a_configured_token(
    endpoint: str, fake_writes: list[Any]
) -> None:
    response = _write(_client(), endpoint, AUTH)

    assert response.status_code == 403
    assert response.json() == {
        "detail": "Set DDIGRAPH_API_TOKEN to enable /load, /bootstrap and /jobs"
    }
    assert fake_writes == []


@pytest.mark.parametrize("endpoint", ["/load", "/bootstrap", "/jobs/0123"])
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer wrong"},
        {"Authorization": f"Basic {TOKEN}"},
        {"Authorization": "Bearer"},
    ],
    ids=["missing", "wrong", "not-bearer", "empty"],
)
def test_write_endpoints_refuse_a_wrong_token(
    endpoint: str, headers: dict[str, str], fake_writes: list[Any]
) -> None:
    response = _write(_client(api_token=SecretStr(TOKEN)), endpoint, headers)

    assert response.status_code == 401
    assert response.json()["detail"] == "Missing or wrong bearer token"
    assert response.headers["www-authenticate"] == "Bearer"
    assert fake_writes == []


@pytest.mark.parametrize("endpoint", ["/load", "/bootstrap", "/jobs/0123"])
@pytest.mark.parametrize("header", ["Bearer", "Bearer "])
def test_an_empty_token_set_in_code_keeps_write_endpoints_off(
    endpoint: str, header: str, fake_writes: list[Any]
) -> None:
    # Settings reads a blank DDIGRAPH_API_TOKEN as unset, but not a SecretStr("").
    response = _write(_client(api_token=SecretStr("")), endpoint, {"Authorization": header})

    assert response.status_code == 403
    assert fake_writes == []


@pytest.mark.parametrize(
    ("token", "header"),
    [
        (TOKEN, f"Bearer  {TOKEN}"),
        (TOKEN, f"bearer {TOKEN}"),
        ("café-token", "Bearer café-token"),
    ],
    ids=["two-spaces", "lowercase-scheme", "non-ascii-as-utf-8"],
)
def test_bootstrap_accepts_the_token_sent_in_any_valid_form(
    token: str, header: str, fake_writes: list[Any]
) -> None:
    with TestClient(server.create_app(_settings(api_token=SecretStr(token)))) as client:
        response = client.post("/bootstrap", headers={b"Authorization": header.encode()})
        job = client.get(
            f"/jobs/{response.json()['job_id']}", headers={b"Authorization": header.encode()}
        )

    assert response.status_code == 202
    assert job.status_code == 200


def test_load_passes_options_through(fake_writes: list[Any]) -> None:
    settings = _settings(api_token=SecretStr(TOKEN))

    with TestClient(server.create_app(settings)) as client:
        response = client.post(
            "/load?dataset_id=lfs&replace=true&dry_run=true&resolve=latest-declared",
            files=_upload(CODEBOOK, "survey.xml"),
            headers=AUTH,
        )
        job = _wait(client, response.json()["job_id"])

    assert response.status_code == 202
    assert job["status"] == "succeeded"
    assert job["result"] == {
        "flavor": "codebook",
        "target": "bolt://127.0.0.1:1",
        "dataset_id": "lfs",
        "nodes_written": 3,
        "relationships_written": 2,
        "stubs": 1,
        "references": 2,
        "resolved": 1,
        "unresolved": {"not_in_file": 1},
        "conflicts": [
            {
                "key": "k" * 32,
                "label": "Variable",
                "kept": {"source": "survey.xml", "flavor": "codebook", "line": 3},
                "dropped": {"source": "survey.xml", "flavor": "codebook", "line": 9},
            }
        ],
        "duration_s": 0.5,
        "dry_run": True,
        "nodes_removed": 0,
        "relationships_removed": 0,
        "generation": None,
        "delta_from": None,
    }
    [(name, saved, kwargs)] = fake_writes
    assert name == "load"
    assert saved == ("upload.xml", True)
    assert kwargs == {
        "dataset_id": "lfs",
        "replace": True,
        "dry_run": True,
        "resolve": "latest-declared",
        "settings": settings,
    }


def test_a_load_job_reads_the_file_with_the_engine_the_settings_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = fake_core(monkeypatch)

    with _jobs_client(engine="rust") as client:
        response = client.post("/load?dry_run=true", files=_upload(CDI), headers=AUTH)
        job = _wait(client, response.json()["job_id"])

    assert (job["status"], job["result"]["nodes_written"]) == ("succeeded", 9)
    assert [call["flavor"] for call in calls] == ["cdi"]


def test_load_refuses_an_unknown_resolve(fake_writes: list[Any]) -> None:
    with _jobs_client() as client:
        response = client.post("/load?resolve=newest", files=_upload(CODEBOOK), headers=AUTH)

    assert response.status_code == 422
    assert fake_writes == []


def test_an_rdf_load_reads_the_dataset_the_file_names(fake_writes: list[Any]) -> None:
    with _jobs_client() as client:
        for query in ("", "?dataset_id=lfs"):
            response = client.post(f"/load{query}", files=_upload(CDI, "graph.ttl"), headers=AUTH)
            _wait(client, response.json()["job_id"])

    assert [(saved, kwargs["dataset_id"]) for _, saved, kwargs in fake_writes] == [
        (("upload.ttl", True), None),
        (("upload.ttl", True), "lfs"),
    ]


def test_load_defaults_dataset_id_to_the_file_stem(fake_writes: list[Any]) -> None:
    with _jobs_client() as client:
        response = client.post("/load", files=_upload(CODEBOOK, "Labour Force.xml"), headers=AUTH)
        _wait(client, response.json()["job_id"])

    [(_, _, kwargs)] = fake_writes
    assert kwargs["dataset_id"] == "Labour_Force"
    assert kwargs["replace"] is False
    assert kwargs["dry_run"] is False
    assert kwargs["resolve"] == "exact"


def test_bootstrap_passes_options_through(fake_writes: list[Any]) -> None:
    settings = _settings(api_token=SecretStr(TOKEN))

    with TestClient(server.create_app(settings)) as client:
        default = client.post("/bootstrap", headers=AUTH)
        custom = client.post("/bootstrap?drop_legacy=true&dry_run=true", headers=AUTH)
        jobs = [_wait(client, r.json()["job_id"]) for r in (default, custom)]

    assert default.status_code == custom.status_code == 202
    assert [job["kind"] for job in jobs] == ["bootstrap", "bootstrap"]
    assert [job["result"] for job in jobs] == [
        {"drop_legacy": False, "dry_run": False, "statements": ["CREATE ..."]},
        {"drop_legacy": True, "dry_run": True, "statements": ["DROP INDEX `old` IF EXISTS"]},
    ]
    assert [kwargs for _, _, kwargs in fake_writes] == [
        {"drop_legacy": False, "dry_run": False, "settings": settings},
        {"drop_legacy": True, "dry_run": True, "settings": settings},
    ]


# --------------------------------------------------------------------- jobs


def test_a_load_job_goes_from_queued_to_succeeded(gate: SimpleNamespace) -> None:
    with _jobs_client() as client:
        response = client.post("/load", files=_upload(CODEBOOK, "survey.xml"), headers=AUTH)
        job_id = response.json()["job_id"]
        assert gate.started.wait(timeout=5)
        running = client.get(f"/jobs/{job_id}", headers=AUTH).json()
        gate.release.set()
        done = _wait(client, job_id)

    assert response.status_code == 202
    assert response.json() == {"job_id": job_id, "status": "queued"}
    assert response.headers["location"] == f"http://testserver/jobs/{job_id}"
    assert running["status"] == "running"
    assert running["started_at"] is not None
    assert running["finished_at"] is None
    assert running["result"] is None
    assert done["job_id"] == job_id
    assert done["kind"] == "load"
    assert done["status"] == "succeeded"
    assert done["error"] is None
    assert done["result"]["dataset_id"] == "survey"
    created, started, finished = (
        datetime.fromisoformat(done[key]) for key in ("created_at", "started_at", "finished_at")
    )
    assert created.tzinfo is not None
    assert created <= started <= finished


def test_a_load_runs_in_a_thread_and_health_answers_meanwhile(gate: SimpleNamespace) -> None:
    with _jobs_client() as client:
        job_id = client.post("/load", files=_upload(CODEBOOK), headers=AUTH).json()["job_id"]
        assert gate.started.wait(timeout=5)
        # If the load ran on the event loop, these would wait until it gave
        # up after 5 s, and the job would then have failed.
        health = client.get("/health")
        detect = client.post("/detect", files=_upload(CODEBOOK), headers=AUTH)
        running = client.get(f"/jobs/{job_id}", headers=AUTH).json()["status"]
        gate.release.set()
        done = _wait(client, job_id)

    assert health.status_code == 200
    assert detect.json() == {"format": "codebook"}
    assert running == "running"
    assert done["status"] == "succeeded"


def test_jobs_run_one_at_a_time_in_order(gate: SimpleNamespace) -> None:
    with _jobs_client() as client:
        first = client.post("/load?dataset_id=a", files=_upload(CODEBOOK), headers=AUTH)
        second = client.post("/load?dataset_id=b", files=_upload(CODEBOOK), headers=AUTH)
        first_id, second_id = first.json()["job_id"], second.json()["job_id"]
        assert gate.started.wait(timeout=5)
        waiting = client.get(f"/jobs/{second_id}", headers=AUTH).json()["status"]
        gate.release.set()
        jobs = [_wait(client, job_id) for job_id in (first_id, second_id)]

    assert waiting == "queued"
    assert [job["result"]["dataset_id"] for job in jobs] == ["a", "b"]
    assert jobs[0]["finished_at"] <= jobs[1]["started_at"]


def test_a_job_that_fails_on_its_input_reports_the_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def bad_input(path: Path, **kwargs: Any) -> LoadResult:
        raise ValueError("dataset_id must not be blank")

    monkeypatch.setattr(ddigraph, "load", bad_input)

    with _jobs_client() as client:
        response = client.post("/load", files=_upload(CODEBOOK), headers=AUTH)
        job = _wait(client, response.json()["job_id"])

    assert response.status_code == 202
    assert job["status"] == "failed"
    assert job["error"] == "dataset_id must not be blank"
    assert job["result"] is None
    assert job["finished_at"] is not None


def test_a_real_load_that_strict_parsing_refuses_fails_with_the_message() -> None:
    # ddigraph.load refuses the file before anything is purged or written.
    with _jobs_client(strict_parsing=True) as client:
        response = client.post("/load?replace=true", files=_upload(CODEBOOK), headers=AUTH)
        job = _wait(client, response.json()["job_id"])

    assert job["status"] == "failed"
    assert "3 elements claim the key of an earlier element" in job["error"]


def test_an_unexpected_job_error_is_generic_and_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken(**kwargs: Any) -> None:
        raise RuntimeError("password=hunter2 in a stack trace")

    monkeypatch.setattr(ddigraph, "bootstrap", broken)

    with _jobs_client() as client:
        job = _wait(client, client.post("/bootstrap", headers=AUTH).json()["job_id"])

    assert job["status"] == "failed"
    assert job["error"] == server.UNEXPECTED_ERROR
    assert "hunter2" not in json.dumps(job)
    [record] = [r for r in caplog.records if r.getMessage() == "Job failed"]
    assert vars(record)["job_id"] == job["job_id"]
    assert record.exc_info is not None


def test_an_unknown_job_is_404(fake_writes: list[Any]) -> None:
    with _jobs_client() as client:
        response = client.get("/jobs/not-a-job", headers=AUTH)

    assert response.status_code == 404
    assert "No job 'not-a-job'" in response.json()["detail"]


def test_the_server_keeps_the_last_100_finished_jobs(
    fake_writes: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    # The jobs are posted faster than a slow runner finishes them, and past
    # MAX_PENDING_JOBS waiting jobs /bootstrap answers 503: lift that cap, which
    # test_a_full_job_queue_refuses_new_jobs_before_copying_the_upload covers.
    monkeypatch.setattr(server, "MAX_PENDING_JOBS", server.MAX_JOBS + 1)
    with _jobs_client() as client:
        ids = [
            client.post("/bootstrap", headers=AUTH).json()["job_id"]
            for _ in range(server.MAX_JOBS + 1)
        ]
        _wait(client, ids[-1])
        forgotten = client.get(f"/jobs/{ids[0]}", headers=AUTH)
        kept = client.get(f"/jobs/{ids[1]}", headers=AUTH)

    assert server.MAX_JOBS == 100
    assert forgotten.status_code == 404
    assert kept.json()["status"] == "succeeded"


def test_a_job_queue_forgets_only_finished_jobs() -> None:
    async def scenario() -> None:
        queue = server.JobQueue(max_jobs=1)
        await queue.start()
        release = threading.Event()
        jobs = [queue.submit("load", lambda: {"released": release.wait(timeout=5)})]
        jobs += [queue.submit("load", dict) for _ in range(3)]
        await asyncio.sleep(0.05)
        assert [job.status for job in jobs] == ["running", "queued", "queued", "queued"]
        assert all(queue.get(job.id) is job for job in jobs)
        release.set()
        while jobs[-1].finished_at is None:
            await asyncio.sleep(0.01)
        await queue.stop()
        assert [queue.get(job.id) for job in jobs] == [None, None, None, jobs[-1]]
        assert jobs[0].result == {"released": True}

    asyncio.run(scenario())


def test_a_full_job_queue_refuses_new_jobs_before_copying_the_upload(
    scratch: Path, gate: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each waiting load keeps its upload on disk, so the queue has a cap."""
    monkeypatch.setattr(server, "MAX_PENDING_JOBS", 2)
    with _jobs_client() as client:
        first = client.post("/load?dataset_id=a", files=_upload(CODEBOOK), headers=AUTH)
        second = client.post("/load?dataset_id=b", files=_upload(CODEBOOK), headers=AUTH)
        assert gate.started.wait(timeout=5)
        uploads = sorted(path.name for path in scratch.rglob("upload.xml"))
        refused = client.post("/load?dataset_id=c", files=_upload(CODEBOOK), headers=AUTH)
        refused_bootstrap = client.post("/bootstrap", headers=AUTH)
        after = sorted(path.name for path in scratch.rglob("upload.xml"))
        gate.release.set()
        for response in (first, second):
            _wait(client, response.json()["job_id"])
        accepted = client.post("/load?dataset_id=d", files=_upload(CODEBOOK), headers=AUTH)
        _wait(client, accepted.json()["job_id"])

    assert [first.status_code, second.status_code] == [202, 202]
    assert refused.status_code == 503
    assert refused.headers["Retry-After"] == str(server.QUEUE_FULL_RETRY_AFTER)
    assert "queue is full (2 jobs" in refused.json()["detail"]
    assert refused_bootstrap.status_code == 503
    assert after == uploads
    assert accepted.status_code == 202


def test_load_without_the_lifespan_says_how_to_run_the_app(scratch: Path) -> None:
    client = TestClient(server.create_app(_settings(api_token=SecretStr(TOKEN))))

    with pytest.raises(RuntimeError, match="lifespan"):
        client.post("/load", files=_upload(CODEBOOK), headers=AUTH)

    assert list(scratch.iterdir()) == []


# ------------------------------------------------------- job temporary files


def test_a_load_job_keeps_its_upload_until_it_ends(scratch: Path, gate: SimpleNamespace) -> None:
    with _jobs_client() as client:
        response = client.post("/load", files=_upload(CODEBOOK, "survey.xml"), headers=AUTH)
        assert gate.started.wait(timeout=5)
        # The request has answered; the upload is still there for the job.
        during = sorted(path.name for path in scratch.rglob("*"))
        gate.release.set()
        _wait(client, response.json()["job_id"])

    [(path, existed)] = gate.paths
    assert existed
    assert path.name == "upload.xml"
    assert path.parent.parent == scratch
    assert during == [path.parent.name, "upload.xml"]
    assert list(scratch.iterdir()) == []


def test_a_failed_load_job_deletes_its_upload(
    scratch: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(path: Path, **kwargs: Any) -> LoadResult:
        raise RuntimeError("boom")

    monkeypatch.setattr(ddigraph, "load", broken)

    with _jobs_client() as client:
        response = client.post("/load", files=_upload(CODEBOOK), headers=AUTH)
        job = _wait(client, response.json()["job_id"])

    assert job["status"] == "failed"
    assert list(scratch.iterdir()) == []


def test_a_load_over_the_upload_limit_is_413_and_queues_nothing(
    scratch: Path, fake_writes: list[Any]
) -> None:
    with _jobs_client(api_max_upload_mb=1) as client:
        response = client.post(
            "/load", files={"file": ("big.xml", b" " * (1024 * 1024 + 1))}, headers=AUTH
        )

    assert response.status_code == 413
    assert fake_writes == []
    assert list(scratch.iterdir()) == []


def test_stopping_the_server_fails_unfinished_jobs_and_deletes_their_uploads(
    scratch: Path, gate: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    stop = server.JobQueue.stop

    async def stop_then_release(self: server.JobQueue) -> None:
        # The event loop waits for the load's thread before it closes, so
        # let the load return once the queue has stopped.
        await stop(self)
        gate.release.set()

    monkeypatch.setattr(server.JobQueue, "stop", stop_then_release)
    app = server.create_app(_settings(api_token=SecretStr(TOKEN)))
    with TestClient(app) as client:
        running = client.post("/load", files=_upload(CODEBOOK), headers=AUTH).json()["job_id"]
        queued = client.post("/load", files=_upload(CODEBOOK), headers=AUTH).json()["job_id"]
        assert gate.started.wait(timeout=5)

    jobs = [app.state.jobs.get(job_id) for job_id in (running, queued)]
    assert [job.status for job in jobs] == ["failed", "failed"]
    assert [job.error for job in jobs] == [server.STOPPED_ERROR] * 2
    assert list(scratch.iterdir()) == []


# --------------------------------------------------------------------- auth

READ_ENDPOINTS = ["/detect", "/preview", "/validate", "/export"]


def _call(client: TestClient, endpoint: str, headers: dict[str, str]) -> int:
    """Send the request an endpoint expects and return the status code."""
    if endpoint == "/health" or endpoint.startswith("/jobs/"):
        response = client.get(endpoint, headers=headers)
    elif endpoint == "/bootstrap":
        response = client.post(endpoint, headers=headers)
    else:
        response = client.post(endpoint, files=_upload(CODEBOOK), headers=headers)
    code: int = response.status_code
    return code


@pytest.mark.parametrize(
    ("token", "public_reads", "headers", "expected"),
    [
        # /health, a read endpoint, a write endpoint, /jobs (404: past the auth check)
        (None, False, {}, (200, 200, 403, 403)),
        (None, True, {}, (200, 200, 403, 403)),
        (None, False, AUTH, (200, 200, 403, 403)),
        (TOKEN, False, {}, (200, 401, 401, 401)),
        (TOKEN, False, {"Authorization": "Bearer wrong"}, (200, 401, 401, 401)),
        (TOKEN, False, AUTH, (200, 200, 202, 404)),
        (TOKEN, True, {}, (200, 200, 401, 401)),
        (TOKEN, True, {"Authorization": "Bearer wrong"}, (200, 200, 401, 401)),
        (TOKEN, True, AUTH, (200, 200, 202, 404)),
    ],
    ids=[
        "no-token",
        "no-token-public-reads",
        "no-token-header-sent",
        "token-missing",
        "token-wrong",
        "token-right",
        "public-reads-missing",
        "public-reads-wrong",
        "public-reads-right",
    ],
)
def test_auth_matrix(
    token: str | None,
    public_reads: bool,
    headers: dict[str, str],
    expected: tuple[int, int, int, int],
    fake_writes: list[Any],
) -> None:
    secret = SecretStr(token) if token else None
    with _jobs_client(api_token=secret, api_public_reads=public_reads) as client:
        codes = tuple(
            _call(client, endpoint, headers)
            for endpoint in ("/health", "/detect", "/bootstrap", "/jobs/0123")
        )

    assert codes == expected


@pytest.mark.parametrize("endpoint", READ_ENDPOINTS)
def test_every_read_endpoint_needs_the_token_once_one_is_set(endpoint: str) -> None:
    client = _client(api_token=SecretStr(TOKEN))

    refused = _call(client, endpoint, {})
    allowed = _call(client, endpoint, AUTH)

    assert refused == 401
    assert allowed == 200


@pytest.mark.parametrize("endpoint", READ_ENDPOINTS)
def test_public_reads_open_every_read_endpoint(endpoint: str) -> None:
    client = _client(api_token=SecretStr(TOKEN), api_public_reads=True)

    assert _call(client, endpoint, {}) == 200


def test_public_reads_are_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DDIGRAPH_API_TOKEN", TOKEN)
    monkeypatch.setenv("DDIGRAPH_API_PUBLIC_READS", "true")
    client = TestClient(server.create_app())

    assert _call(client, "/detect", {}) == 200
    assert _call(client, "/jobs/0123", {}) == 401


API_PAGES = ["/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"]


@pytest.mark.parametrize("page", API_PAGES)
def test_api_pages_follow_the_read_endpoint_rules(page: str) -> None:
    locked = _client(api_token=SecretStr(TOKEN))
    public = _client(api_token=SecretStr(TOKEN), api_public_reads=True)

    assert locked.get(page).status_code == 401
    assert locked.get(page, headers=AUTH).status_code == 200
    assert public.get(page).status_code == 200
    assert _client().get(page).status_code == 200


def test_an_unknown_path_needs_the_token_before_it_answers_404() -> None:
    client = _client(api_token=SecretStr(TOKEN))

    assert client.get("/nowhere").status_code == 401
    assert client.get("/nowhere", headers=AUTH).status_code == 404
    assert _client().get("/nowhere").status_code == 404


# --------------------------------------------------------------- rate limit


def test_rate_limit_answers_429_with_retry_after() -> None:
    client = _client(api_rate_limit=2)

    codes = [_call(client, "/detect", {}) for _ in range(3)]
    refused = client.post("/detect", files=_upload(CODEBOOK))

    assert codes == [200, 200, 429]
    assert refused.status_code == 429
    # Two requests a minute: one more every 30 s.
    assert 1 <= int(refused.headers["retry-after"]) <= 30
    assert refused.json()["detail"].startswith(
        "Rate limit reached (2 requests a minute per client). Try again in "
    )


def test_rate_limit_counts_requests_with_a_wrong_token() -> None:
    client = _client(api_token=SecretStr(TOKEN), api_rate_limit=2)
    wrong = {"Authorization": "Bearer guess"}

    codes = [_call(client, "/jobs/0123", wrong) for _ in range(3)]

    assert codes == [401, 401, 429]


def test_health_is_not_rate_limited() -> None:
    client = _client(api_rate_limit=1)

    health = [_call(client, "/health", {}) for _ in range(5)]
    reads = [_call(client, "/detect", {}) for _ in range(2)]

    assert health == [200] * 5
    assert reads == [200, 429]
    assert _call(client, "/health", {}) == 200


@pytest.mark.parametrize("page", API_PAGES)
def test_api_pages_count_toward_the_rate_limit(page: str) -> None:
    client = _client(api_rate_limit=1)

    assert [client.get(page).status_code for _ in range(2)] == [200, 429]


def test_rate_limit_zero_turns_it_off(fake_writes: list[Any]) -> None:
    with _jobs_client(api_rate_limit=0) as client:
        codes = {_call(client, "/jobs/0123", AUTH) for _ in range(70)}

    assert codes == {404}


def test_rate_limit_defaults_to_60_a_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DDIGRAPH_API_RATE_LIMIT", raising=False)
    client = TestClient(server.create_app(Settings(api_token=None)))

    codes = [_call(client, "/jobs/0123", {}) for _ in range(61)]

    assert codes == [403] * 60 + [429]


def test_rate_limiter_refills_each_client_on_its_own() -> None:
    now = [0.0]
    limiter = server.RateLimiter(2, clock=lambda: now[0])

    assert [limiter.take("a"), limiter.take("a")] == [0.0, 0.0]
    assert limiter.take("a") == pytest.approx(30.0)
    assert limiter.take("b") == 0.0
    now[0] = 15.0
    assert limiter.take("a") == pytest.approx(15.0)
    now[0] = 30.0
    assert limiter.take("a") == 0.0
    assert limiter.take("a") == pytest.approx(30.0)


def test_rate_limiter_never_saves_more_than_one_minute_of_requests() -> None:
    now = [0.0]
    limiter = server.RateLimiter(3, clock=lambda: now[0])

    limiter.take("a")
    now[0] = 3600.0

    assert [limiter.take("a") for _ in range(4)][-1] > 0


def test_rate_limiter_forgets_clients_with_a_full_bucket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server, "MAX_TRACKED_CLIENTS", 3)
    now = [0.0]
    limiter = server.RateLimiter(60, clock=lambda: now[0])
    for client in ("a", "b", "c"):
        limiter.take(client)
    now[0] = 1.0  # a second refills one request: every bucket is full again

    limiter.take("d")

    assert set(limiter._buckets) == {"d"}


def test_rate_limiter_keeps_clients_that_are_still_limited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a full bucket may be forgotten; the clock does not start at 0 here."""
    monkeypatch.setattr(server, "MAX_TRACKED_CLIENTS", 2)
    now = [100.0]
    limiter = server.RateLimiter(1, clock=lambda: now[0])
    assert limiter.take("a") == 0
    now[0] = 100.5
    limiter.take("b")
    now[0] = 101.0

    limiter.take("c")

    assert "a" in limiter._buckets
    assert limiter.take("a") > 0


def test_the_rate_limit_counts_a_client_by_its_host_not_its_port() -> None:
    """A new connection gets a new port, so a per-port bucket would never fill."""
    import httpx2 as httpx

    app = server.create_app(_settings(api_rate_limit=1))

    async def get(host: str, port: int) -> int:
        transport = httpx.ASGITransport(app=app, client=(host, port))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            return (await http.get("/openapi.json")).status_code

    async def scenario() -> list[int]:
        return [
            await get("10.0.0.1", 1111),
            await get("10.0.0.1", 2222),
            await get("10.0.0.2", 1111),
        ]

    assert asyncio.run(scenario()) == [200, 429, 200]


@pytest.mark.parametrize(
    ("path", "root_path", "routed"),
    [
        ("/load", "", "/load"),
        ("/api/load", "/api", "/load"),
        ("/api", "/api", ""),
        ("/load", "/api", "/load"),
        ("/apix/load", "/api", "/apix/load"),
    ],
)
def test_route_path_strips_only_the_mount_prefix(path: str, root_path: str, routed: str) -> None:
    """The gate decides who may call a path, so it must see the path the router sees."""
    assert server._route_path(cast(Any, {"path": path, "root_path": root_path})) == routed


@pytest.mark.parametrize(
    ("path", "access"),
    [
        ("/health", "open"),
        ("/load", "write"),
        ("/load/", "write"),
        ("/bootstrap", "write"),
        ("/bootstrap/", "write"),
        ("/jobs", "write"),
        ("/jobs/abc", "write"),
        ("/detect", "read"),
        ("/docs", "read"),
        ("/nowhere", "read"),
    ],
)
def test_the_gate_classifies_each_path(path: str, access: str) -> None:
    """The FastAPI dependencies check the token too, so only this test sees a wrong class."""
    assert server._access(path) == access


def test_the_documented_limits_match_the_code() -> None:
    """docs/*/user-guide/http-api.md state these numbers."""
    assert server.MAX_PENDING_JOBS == 10
    assert server.FORM_OVERHEAD_BYTES == 64 * 1024
    assert server.MAX_JOBS == 100


@given(
    per_minute=st.integers(min_value=1, max_value=120),
    gaps=st.lists(st.floats(min_value=0, max_value=30), max_size=200),
)
# Once the clock is not a whole number, (now + 60) - now can come out a hair
# under 60, so an exact Retry-After refilled a hair under one request.
@example(per_minute=1, gaps=[0.0] * 8 + [1.1143974929719276, 0.0])
def test_rate_limiter_never_lets_through_more_than_the_bucket_allows(
    per_minute: int, gaps: list[float]
) -> None:
    now = [0.0]
    limiter = server.RateLimiter(per_minute, clock=lambda: now[0])
    allowed = 0
    for gap in gaps:
        now[0] += gap
        wait = limiter.take("a")
        allowed += wait == 0
        if wait > 0:
            # Waiting the Retry-After the server sends is enough for the next request.
            now[0] += math.ceil(wait)
            assert limiter.take("a") == 0
            allowed += 1

    # A full bucket to start with, plus what the elapsed time refills.
    assert allowed <= per_minute + now[0] * per_minute / 60 + 1e-6


def test_rate_limiter_zero_never_refuses() -> None:
    limiter = server.RateLimiter(0)

    assert {limiter.take("a") for _ in range(1000)} == {0.0}


# ---------------------------------------------------- refusals before the body


class _BodyCounter:
    """Wrap an ASGI app and count the request body bytes it reads."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self.read = 0

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        async def counting() -> Any:
            message = await receive()
            self.read += len(message.get("body", b""))
            return message

        await self.app(scope, counting, send)


#: Three times the 1 MB upload limit the tests below set.
THREE_MB = b" " * (3 * 1024 * 1024)


@pytest.mark.parametrize(
    ("endpoint", "token", "headers", "expected"),
    [
        ("/load", TOKEN, {"Authorization": "Bearer wrong"}, 401),
        ("/load", None, AUTH, 403),
        ("/load", TOKEN, AUTH, 413),
        ("/detect", TOKEN, {}, 401),
        ("/detect", None, {}, 413),
    ],
    ids=["wrong-token", "writes-off", "load-too-large", "read-no-token", "read-too-large"],
)
def test_a_refused_upload_is_answered_before_its_body_is_read(
    endpoint: str, token: str | None, headers: dict[str, str], expected: int, scratch: Path
) -> None:
    secret = SecretStr(token) if token else None
    counter = _BodyCounter(server.create_app(_settings(api_token=secret, api_max_upload_mb=1)))

    response = TestClient(counter).post(
        endpoint, files={"file": ("big.xml", THREE_MB)}, headers=headers
    )

    assert response.status_code == expected
    assert response.json()["detail"]
    assert counter.read == 0
    assert list(scratch.iterdir()) == []


def test_a_request_over_the_rate_limit_is_answered_before_its_body_is_read() -> None:
    counter = _BodyCounter(server.create_app(_settings(api_rate_limit=1)))
    client = TestClient(counter)
    client.get("/nowhere")

    response = client.post("/detect", files={"file": ("big.xml", THREE_MB)})

    assert response.status_code == 429
    assert counter.read == 0


def test_a_body_without_a_content_length_is_cut_off_past_the_limit(scratch: Path) -> None:
    app = server.create_app(_settings(api_max_upload_mb=1))
    head = b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.xml"\r\n\r\n'
    chunks = [head] + [b" " * 65536] * 48 + [b"\r\n--x--\r\n"]
    pulled: list[bytes] = []
    sent: list[MutableMapping[str, Any]] = []
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/detect",
        "raw_path": b"/detect",
        "root_path": "",
        "query_string": b"",
        "headers": [(b"content-type", b"multipart/form-data; boundary=x")],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }

    async def receive() -> dict[str, Any]:
        if len(pulled) == len(chunks):
            return {"type": "http.disconnect"}
        pulled.append(chunks[len(pulled)])
        return {"type": "http.request", "body": pulled[-1], "more_body": len(pulled) < 50}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    asyncio.run(app(scope, receive, send))

    assert sent[0]["status"] == 413
    assert "DDIGRAPH_API_MAX_UPLOAD_MB" in json.loads(sent[1]["body"])["detail"]
    # Reading stops with the chunk that passes the limit.
    assert sum(map(len, pulled)) <= 1024 * 1024 + server.FORM_OVERHEAD_BYTES + 65536
    assert list(scratch.iterdir()) == []


def test_the_gate_holds_when_the_app_is_mounted_under_a_prefix() -> None:
    from starlette.applications import Starlette
    from starlette.routing import Mount

    api = server.create_app(_settings(api_rate_limit=1))
    counter = _BodyCounter(Starlette(routes=[Mount("/api", app=api)]))
    client = TestClient(counter)

    health = [client.get("/api/health").status_code for _ in range(3)]
    load = client.post("/api/load", files={"file": ("big.xml", THREE_MB)})

    assert health == [200, 200, 200]
    assert load.status_code == 403
    assert counter.read == 0


# ---------------------------------------------------------------- startup


def test_run_serves_the_app_with_uvicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    import uvicorn
    from fastapi import FastAPI

    served: list[tuple[Any, dict[str, Any]]] = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: served.append((app, kwargs)))

    server.run(_settings(), host="127.0.0.1", port=8123)

    [(app, kwargs)] = served
    assert isinstance(app, FastAPI)
    assert kwargs == {"host": "127.0.0.1", "port": 8123, "proxy_headers": False}


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


def test_a_local_client_cannot_dodge_the_rate_limit_with_x_forwarded_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """By default uvicorn trusts X-Forwarded-For from 127.0.0.1; ``run`` turns that off."""
    import httpx2 as httpx
    import uvicorn

    servers: list[uvicorn.Server] = []

    def serve_in_a_thread(app: Any, **kwargs: Any) -> None:
        servers.append(uvicorn.Server(uvicorn.Config(app, log_level="warning", **kwargs)))
        threading.Thread(target=servers[0].run, daemon=True).start()

    monkeypatch.setattr(uvicorn, "run", serve_in_a_thread)
    port = _free_port()
    server.run(_settings(api_rate_limit=2), host="127.0.0.1", port=port)
    [served] = servers
    try:
        deadline = time.monotonic() + 10
        while not served.started:
            assert time.monotonic() < deadline, "uvicorn did not start"
            time.sleep(0.01)
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as http:
            codes = [
                http.post(
                    "/detect",
                    files=_upload(CODEBOOK),
                    headers={"X-Forwarded-For": f"10.0.0.{n}"},
                ).status_code
                for n in range(4)
            ]
    finally:
        served.should_exit = True

    assert codes == [200, 200, 429, 429]


@pytest.mark.parametrize(
    "modules",
    [("fastapi",), ("uvicorn",), ("python_multipart", "multipart")],
    ids=["fastapi", "uvicorn", "python-multipart"],
)
def test_missing_api_extra_names_the_install_command(
    modules: tuple[str, ...], monkeypatch: pytest.MonkeyPatch
) -> None:
    for module in modules:
        monkeypatch.setitem(sys.modules, module, None)

    with pytest.raises(ImportError, match=r'pip install "ddigraph\[api\]"'):
        server.run(_settings(), host="127.0.0.1", port=8123)
