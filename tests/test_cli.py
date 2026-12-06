import argparse
import dataclasses
import errno
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
from neo4j import GraphDatabase
from test_ir_engine import fake_core

from ddigraph import api, cli
from ddigraph.config import Settings
from ddigraph.graph import bootstrap

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_parser_requires_subcommand() -> None:
    parser = cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_resolve_xml_path_requires_readable_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.xml"

    with pytest.raises(argparse.ArgumentTypeError) as excinfo:
        cli._resolve_xml_path(str(missing))

    assert "readable file" in str(excinfo.value)


def test_resolve_dataset_id_rejects_blank_values() -> None:
    with pytest.raises(argparse.ArgumentTypeError) as excinfo:
        cli._resolve_dataset_id("   ")

    assert "dataset_id must be a non-empty string" in str(excinfo.value)


def test_resolve_dataset_id_strips_whitespace() -> None:
    assert cli._resolve_dataset_id("  demo  ") == "demo"


def test_load_parser_parses_arguments(tmp_path: Path) -> None:
    xml_path = tmp_path / "codebook.xml"
    xml_path.touch()

    parser = cli.build_parser()
    args = parser.parse_args(
        [
            "load",
            str(xml_path),
            "--dataset-id",
            "demo",
            "--dataset-name",
            "Demo",
            "--replace",
            "--neo4j-uri",
            "bolt://db:7687",
            "--chunk-size",
            "4",
            "--resolve",
            "fail",
            "--dry-run",
        ]
    )

    assert args.command == "load"
    assert args.xml_path == str(xml_path.resolve())
    assert args.dataset_id == "demo"
    assert args.dataset_name == "Demo"
    assert args.replace is True
    assert args.neo4j_uri == "bolt://db:7687"
    assert args.chunk_size == 4
    assert args.resolve == "fail"
    assert args.dry_run is True
    assert args.handler is cli._load_command


def test_driver_receives_connection_tuning(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class DummyDriver:
        def close(self) -> None:  # pragma: no cover - trivial
            pass

    def fake_driver(uri: str, auth: object, **kwargs: object) -> DummyDriver:
        captured["uri"] = uri
        captured["auth"] = auth
        captured["kwargs"] = kwargs
        return DummyDriver()

    monkeypatch.setattr(GraphDatabase, "driver", staticmethod(fake_driver))

    parser = cli.build_parser()
    args = parser.parse_args(
        [
            "bootstrap",
            "--neo4j-uri",
            "bolt://db:7687",
            "--neo4j-user",
            "tester",
            "--neo4j-password",
            "secret",
            "--max-connection-pool-size",
            "7",
            "--connection-timeout",
            "3.5",
            "--max-connection-lifetime",
            "120",
            "--transaction-timeout",
            "2.5",
        ]
    )

    settings = cli._settings_from_args(args)
    driver = cli._create_driver(settings)

    assert isinstance(driver, DummyDriver)
    assert captured["uri"] == "bolt://db:7687"
    assert captured["auth"] == ("tester", "secret")
    assert captured["kwargs"] == {
        "max_connection_pool_size": 7,
        "connection_timeout": 3.5,
        "max_connection_lifetime": 120.0,
    }
    assert settings.transaction_timeout == 2.5


def _capture_driver_kwargs(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Patch the sync driver factory and return the kwargs it receives."""
    captured: dict[str, Any] = {}

    class DummyDriver:
        def close(self) -> None:  # pragma: no cover - trivial
            pass

    def fake_driver(uri: str, auth: object, **kwargs: object) -> DummyDriver:
        captured["uri"] = uri
        captured["auth"] = auth
        captured["kwargs"] = kwargs
        return DummyDriver()

    monkeypatch.setattr(GraphDatabase, "driver", staticmethod(fake_driver))
    return captured


# A throwaway self-signed CA certificate (public part only), so the custom-CA
# tests can load a real PEM file without network access or a CA bundle.
_TEST_CA_PEM = """-----BEGIN CERTIFICATE-----
MIIBjjCCATOgAwIBAgIUKCQH7z3+HkAtjjvoSB/axBzxoaswCgYIKoZIzj0EAwIw
GzEZMBcGA1UEAwwQZGRpZ3JhcGggdGVzdCBDQTAgFw0yNjEwMTUwMDE3NDlaGA8y
MTI2MDkyMTAwMTc0OVowGzEZMBcGA1UEAwwQZGRpZ3JhcGggdGVzdCBDQTBZMBMG
ByqGSM49AgEGCCqGSM49AwEHA0IABMgRSe26h8OJU35MfsciWGnfptyrbxohmRKk
WWcG9y+99FL6rcCTptfR8l4hqnAiopupoggUjR/sUkkKNYOPB46jUzBRMB0GA1Ud
DgQWBBTcFbDUkWaqVboQvjAPhckUH+/jhzAfBgNVHSMEGDAWgBTcFbDUkWaqVboQ
vjAPhckUH+/jhzAPBgNVHRMBAf8EBTADAQH/MAoGCCqGSM49BAMCA0kAMEYCIQCa
z1RmGvxp/1yAmTflc1gghJ+xptLBFtdX9HnDjv5tcAIhAKr27HMIRS+OtolywVqp
JjrFThsNMUfRs1KLdkyu8t0N
-----END CERTIFICATE-----
"""


@pytest.fixture
def ca_file(tmp_path: Path) -> Path:
    """A PEM file holding one CA certificate."""
    path = tmp_path / "private-ca.pem"
    path.write_text(_TEST_CA_PEM)
    return path


def _tls_kwargs(argv: list[str]) -> dict[str, Any]:
    """Return the driver kwargs ``bootstrap`` would use for ``argv``."""
    args = cli.build_parser().parse_args(["bootstrap", *argv])
    return cli._driver_kwargs(cli._settings_from_args(args))


def test_trusted_certificates_file_becomes_a_custom_ca_trust_store(
    monkeypatch: pytest.MonkeyPatch, ca_file: Path
) -> None:
    """The driver has no ``trusted_certificates_file`` option.

    Passing it through raised ``ConfigurationError: Unexpected config keys``.
    """
    import neo4j

    captured = _capture_driver_kwargs(monkeypatch)
    args = cli.build_parser().parse_args(
        [
            "bootstrap",
            "--neo4j-uri",
            "bolt://db:7687",
            "--encrypted",
            "--trusted-certificates-file",
            str(ca_file),
        ]
    )

    cli._create_driver(cli._settings_from_args(args))

    kwargs = captured["kwargs"]
    assert set(kwargs) == {"encrypted", "trusted_certificates"}
    assert kwargs["encrypted"] is True
    assert isinstance(kwargs["trusted_certificates"], neo4j.TrustCustomCAs)
    assert kwargs["trusted_certificates"].certs == (str(ca_file),)


@pytest.mark.parametrize(
    ("policy", "expected"),
    [
        ("TRUST_ALL_CERTIFICATES", "TrustAll"),
        ("TRUST_SYSTEM_CA_SIGNED_CERTIFICATES", "TrustSystemCAs"),
        ("trust_all_certificates", "TrustAll"),
    ],
)
def test_trust_policy_names_become_driver_trust_objects(policy: str, expected: str) -> None:
    """The driver wants a trust object; a string made it raise."""
    import neo4j

    kwargs = _tls_kwargs(
        ["--neo4j-uri", "bolt://db:7687", "--encrypted", "--trusted-certificates", policy]
    )

    assert isinstance(kwargs["trusted_certificates"], getattr(neo4j, expected))


def test_custom_ca_policy_takes_its_file(ca_file: Path) -> None:
    """``TRUST_CUSTOM_CA_SIGNED_CERTIFICATES`` pairs with the file."""
    import neo4j

    kwargs = _tls_kwargs(
        [
            "--neo4j-uri",
            "bolt://db:7687",
            "--encrypted",
            "--trusted-certificates",
            "TRUST_CUSTOM_CA_SIGNED_CERTIFICATES",
            "--trusted-certificates-file",
            str(ca_file),
        ]
    )

    assert isinstance(kwargs["trusted_certificates"], neo4j.TrustCustomCAs)


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--trusted-certificates", "TRUST_NOBODY"], "Unknown trusted_certificates value"),
        (["--trusted-certificates", "TRUST_CUSTOM_CA_SIGNED_CERTIFICATES"], "needs"),
        (["--trusted-certificates-file", "/no/such/ca.pem"], "not a readable file"),
        (
            ["--trusted-certificates", "TRUST_ALL_CERTIFICATES", "--verify-hostname"],
            "verify_hostname needs certificate checks",
        ),
    ],
)
def test_unusable_tls_settings_exit_with_a_plain_message(argv: list[str], message: str) -> None:
    """Bad TLS values stop the command with a message, not a traceback."""
    with pytest.raises(SystemExit, match=message):
        _tls_kwargs(["--neo4j-uri", "bolt://db:7687", "--encrypted", *argv])


def test_trust_policy_and_file_must_agree(ca_file: Path) -> None:
    """A file trusts only its CAs, so a different policy contradicts it."""
    with pytest.raises(SystemExit, match="contradicts trusted_certificates_file"):
        _tls_kwargs(
            [
                "--neo4j-uri",
                "bolt://db:7687",
                "--encrypted",
                "--trusted-certificates",
                "TRUST_ALL_CERTIFICATES",
                "--trusted-certificates-file",
                str(ca_file),
            ]
        )


def test_verify_hostname_is_not_passed_as_a_driver_option() -> None:
    """``--verify-hostname`` is the driver's default; the key is unknown to it."""
    kwargs = _tls_kwargs(["--neo4j-uri", "bolt://db:7687", "--encrypted", "--verify-hostname"])

    assert kwargs == {"encrypted": True}


@pytest.mark.parametrize("policy", [None, "TRUST_ALL_CERTIFICATES", "custom"])
def test_no_verify_hostname_builds_an_ssl_context(policy: str | None, ca_file: Path) -> None:
    """The driver has no hostname switch, so an ``ssl_context`` carries it.

    The context must keep the trust policy: dropping the hostname check
    must not also drop certificate verification.
    """
    import ssl

    trust: list[str] = []
    if policy == "custom":
        trust = ["--trusted-certificates-file", str(ca_file)]
    elif policy is not None:
        trust = ["--trusted-certificates", policy]

    kwargs = _tls_kwargs(
        ["--neo4j-uri", "bolt://db:7687", "--encrypted", "--no-verify-hostname", *trust]
    )

    context = kwargs["ssl_context"]
    assert set(kwargs) == {"encrypted", "ssl_context"}
    assert context.check_hostname is False
    assert context.minimum_version >= ssl.TLSVersion.TLSv1_2
    if policy == "TRUST_ALL_CERTIFICATES":
        assert context.verify_mode == ssl.CERT_NONE
    else:
        assert context.verify_mode == ssl.CERT_REQUIRED
    if policy == "custom":
        assert context.cert_store_stats()["x509_ca"] == 1


@pytest.mark.parametrize("uri", ["neo4j+s://db:7687", "bolt+ssc://db:7687"])
def test_tls_options_are_dropped_for_secure_schemes(
    uri: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The +s and +ssc schemes set TLS; the driver refuses TLS options with them.

    ``ddigraph bootstrap --encrypted`` against ``neo4j+s://`` raised
    ``ConfigurationError`` inside the driver.
    """
    with caplog.at_level("WARNING", logger="ddigraph.config"):
        kwargs = _tls_kwargs(
            [
                "--neo4j-uri",
                uri,
                "--encrypted",
                "--trusted-certificates",
                "TRUST_ALL_CERTIFICATES",
            ]
        )

    assert kwargs == {}
    assert "Ignoring encrypted, trusted_certificates" in caplog.text


def test_trust_options_without_encryption_are_dropped_with_a_warning(
    caplog: pytest.LogCaptureFixture, ca_file: Path
) -> None:
    """Without ``--encrypted`` the driver does not use TLS at all."""
    with caplog.at_level("WARNING", logger="ddigraph.config"):
        kwargs = _tls_kwargs(
            ["--neo4j-uri", "bolt://db:7687", "--trusted-certificates-file", str(ca_file)]
        )

    assert kwargs == {}
    assert "TLS is off" in caplog.text


def test_tls_settings_from_the_environment_are_forwarded(
    monkeypatch: pytest.MonkeyPatch, ca_file: Path
) -> None:
    """``DDIGRAPH_ENCRYPTED`` and friends used to be dropped.

    Only flags, ``--tune`` and ``--config`` reached the driver, so the
    documented env-only self-signed setup connected in plain text. The
    retired ``NEO4DDI_*`` prefix stays ignored.
    """
    import neo4j

    captured = _capture_driver_kwargs(monkeypatch)
    monkeypatch.setenv("DDIGRAPH_ENCRYPTED", "true")
    monkeypatch.setenv("DDIGRAPH_TRUSTED_CERTIFICATES_FILE", str(ca_file))
    monkeypatch.setenv("NEO4DDI_TRUSTED_CERTIFICATES", "TRUST_ALL_CERTIFICATES")

    args = cli.build_parser().parse_args(["bootstrap", "--neo4j-uri", "bolt://db:7687"])
    with pytest.warns(DeprecationWarning, match="NEO4DDI"):
        settings = cli._settings_from_args(args)
    cli._create_driver(settings)

    kwargs = captured["kwargs"]
    assert kwargs["encrypted"] is True
    assert isinstance(kwargs["trusted_certificates"], neo4j.TrustCustomCAs)
    assert kwargs["trusted_certificates"].certs == (str(ca_file),)


def test_no_tls_settings_send_no_tls_options(monkeypatch: pytest.MonkeyPatch) -> None:
    """With nothing set, the driver keeps its own defaults."""
    captured = _capture_driver_kwargs(monkeypatch)
    args = cli.build_parser().parse_args(["bootstrap", "--neo4j-uri", "bolt://db:7687"])

    cli._create_driver(cli._settings_from_args(args))

    assert captured["kwargs"] == {}


@pytest.mark.parametrize(
    "argv",
    [
        ["--neo4j-uri", "bolt://db:7687", "--encrypted"],
        ["--neo4j-uri", "bolt://db:7687", "--no-encrypted"],
        ["--neo4j-uri", "bolt://db:7687", "--encrypted", "--verify-hostname"],
        ["--neo4j-uri", "bolt://db:7687", "--encrypted", "--no-verify-hostname"],
        [
            "--neo4j-uri",
            "neo4j://db:7687",
            "--encrypted",
            "--trusted-certificates",
            "TRUST_ALL_CERTIFICATES",
        ],
        [
            "--neo4j-uri",
            "neo4j://db:7687",
            "--encrypted",
            "--trusted-certificates",
            "TRUST_SYSTEM_CA_SIGNED_CERTIFICATES",
        ],
        ["--neo4j-uri", "bolt://db:7687", "--encrypted", "--trusted-certificates-file", "CA"],
        [
            "--neo4j-uri",
            "bolt://db:7687",
            "--encrypted",
            "--no-verify-hostname",
            "--trusted-certificates-file",
            "CA",
        ],
        ["--neo4j-uri", "neo4j+s://db:7687", "--encrypted", "--verify-hostname"],
        [
            "--neo4j-uri",
            "neo4j+ssc://db:7687",
            "--trusted-certificates",
            "TRUST_ALL_CERTIFICATES",
        ],
    ],
)
def test_real_drivers_accept_every_tls_option(argv: list[str], ca_file: Path) -> None:
    """Build a real driver; it does not connect until used.

    The old tests patched the driver out, so they could not see that it
    rejected three of the four TLS settings.
    """
    argv = [str(ca_file) if item == "CA" else item for item in argv]
    args = cli.build_parser().parse_args(["bootstrap", *argv])
    settings = cli._settings_from_args(args)

    driver = cli._create_driver(settings)
    driver.close()


def test_explicit_plaintext_connections_respected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class DummyDriver:
        def close(self) -> None:  # pragma: no cover - trivial
            pass

    def fake_driver(uri: str, auth: object, **kwargs: object) -> DummyDriver:
        captured["uri"] = uri
        captured["auth"] = auth
        captured["kwargs"] = kwargs
        return DummyDriver()

    monkeypatch.setattr(GraphDatabase, "driver", staticmethod(fake_driver))

    parser = cli.build_parser()
    args = parser.parse_args(["bootstrap", "--neo4j-uri", "bolt://db:7687", "--no-encrypted"])

    settings = cli._settings_from_args(args)
    driver = cli._create_driver(settings)

    assert isinstance(driver, DummyDriver)
    assert captured["kwargs"] == {"encrypted": False}
    assert "encrypted" in settings.model_fields_set


class _NoQuerySession:
    def __enter__(self) -> "_NoQuerySession":
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute_read(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("a query was sent")

    def execute_write(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError("a query was sent")


class _NoQueryDriver:
    """A driver whose sessions refuse every query; it records that it was closed."""

    def __init__(self) -> None:
        self.closed = False

    def session(self, **_kwargs: object) -> _NoQuerySession:
        return _NoQuerySession()

    def close(self) -> None:
        self.closed = True


def _no_driver(_settings: Settings) -> None:
    raise AssertionError("the command connected")


@pytest.fixture
def no_queries(monkeypatch: pytest.MonkeyPatch) -> _NoQueryDriver:
    """Make ``cli._create_driver`` return a driver that refuses every query."""
    driver = _NoQueryDriver()
    monkeypatch.setattr(cli, "_create_driver", lambda _settings: driver)
    return driver


@pytest.fixture
def recorded_loads(
    monkeypatch: pytest.MonkeyPatch, no_queries: _NoQueryDriver
) -> list[dict[str, Any]]:
    """Replace ``api._load`` with a recorder that returns a fixed result."""
    calls: list[dict[str, Any]] = []

    def fake_load(driver: object, path: str, **kwargs: Any) -> api.LoadResult:
        calls.append({"driver": driver, "path": path, **kwargs})
        return api.LoadResult(
            flavor=kwargs["flavor"],
            target=kwargs["settings"].neo4j_uri,
            dataset_id=kwargs["dataset_id"] or "default",
            nodes_written=5,
            relationships_written=4,
            stubs=1,
            references=3,
            resolved=2,
            unresolved={"not_in_file": 1},
            conflicts=[],
            duration_s=0.1,
            dry_run=kwargs["dry_run"],
        )

    monkeypatch.setattr(api, "_load", fake_load)
    return calls


def test_main_load_passes_every_option(
    recorded_loads: list[dict[str, Any]],
    no_queries: _NoQueryDriver,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = FIXTURES_DIR / "fragment_instance.xml"

    cli.main(
        [
            "load",
            str(path),
            "--dataset-id",
            "demo",
            "--dataset-name",
            "Demo Dataset",
            "--neo4j-uri",
            "bolt://db:7777",
            "--chunk-size",
            "123",
            "--strict-parsing",
            "--replace",
            "--resolve",
            "latest-declared",
            "--log-level",
            "DEBUG",
            "--validate-only",
        ]
    )

    [call] = recorded_loads
    settings = call.pop("settings")
    assert call == {
        "driver": no_queries,
        "path": str(path),
        "flavor": "lifecycle",
        "dataset_id": "demo",
        "dataset_name": "Demo Dataset",
        "dry_run": True,
        "replace": True,
        "resolve": "latest-declared",
        "fresh": False,
    }
    assert (settings.neo4j_uri, settings.chunk_size, settings.strict_parsing) == (
        "bolt://db:7777",
        123,
        True,
    )
    assert settings.log_level == "DEBUG"
    assert no_queries.closed is True
    out = capsys.readouterr().out
    assert "format: lifecycle" in out
    assert api.DRY_RUN_MESSAGE in out
    assert (
        "Ingestion complete: dataset_id=demo, nodes_written=5, relationships_written=4, "
        "stubs=1, references=3, resolved=2, unresolved=1, conflicts=0"
    ) in out


def test_main_load_defaults_to_exact_resolution_and_no_replace(
    recorded_loads: list[dict[str, Any]],
) -> None:
    cli.main(["load", str(FIXTURES_DIR / "cdi_sample.xml")])

    [call] = recorded_loads
    assert (call["flavor"], call["resolve"], call["replace"], call["dry_run"]) == (
        "cdi",
        "exact",
        False,
        False,
    )
    assert call["dataset_id"] is None


def test_main_load_store_writes_through_the_store_in_the_folder_given(
    recorded_loads: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``--store`` alone uses ``store_dir``; ``--store DIR`` names the folder too."""
    monkeypatch.setenv("DDIGRAPH_STORE_DIR", str(tmp_path / "env"))
    path = str(FIXTURES_DIR / "cdi_sample.xml")

    cli.main(["load", path])
    cli.main(["load", path, "--store"])
    cli.main(["load", path, "--store", str(tmp_path / "flag"), "--fresh"])
    cli.main(["load", "--store=" + str(tmp_path / "equals"), path])

    assert [
        (call["settings"].use_store, call["settings"].store_dir, call["fresh"])
        for call in recorded_loads
    ] == [
        (False, tmp_path / "env", False),
        (True, tmp_path / "env", False),
        (True, tmp_path / "flag", True),
        (True, tmp_path / "equals", False),
    ]
    assert "Store:" not in capsys.readouterr().out


def test_main_load_through_the_store_also_prints_the_generation_and_the_delta(
    monkeypatch: pytest.MonkeyPatch, no_queries: _NoQueryDriver, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_load(_driver: object, _path: str, **kwargs: Any) -> api.LoadResult:
        return api.LoadResult(
            *("cdi", "bolt://db:7687", "survey", 5, 4, 1, 3, 2, {}, [], 0.1, False),
            nodes_removed=6,
            relationships_removed=7,
            generation=3,
            delta_from=2,
        )

    monkeypatch.setattr(api, "_load", fake_load)

    cli.main(["load", str(FIXTURES_DIR / "cdi_sample.xml"), "--store"])

    out = capsys.readouterr().out
    assert out.endswith(
        "Ingestion complete: dataset_id=survey, nodes_written=5, relationships_written=4, "
        "stubs=1, references=3, resolved=2, unresolved=0, conflicts=0\n"
        "Store: generation=3, delta_from=2, nodes_removed=6, relationships_removed=7\n"
    )


def test_main_load_fresh_needs_the_store(no_queries: _NoQueryDriver) -> None:
    with pytest.raises(SystemExit, match="A fresh load writes through the store"):
        cli.main(["load", str(FIXTURES_DIR / "cdi_sample.xml"), "--fresh"])


@pytest.mark.parametrize("via", ["flag", "environment"])
@pytest.mark.parametrize("fixture", ["cdi_sample.xml", "codebook_sample.xml"])
def test_replace_is_accepted_for_every_format(
    recorded_loads: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    fixture: str,
    via: str,
) -> None:
    """``--replace`` used to be refused for DDI-CDI and RDF, which had no purge."""
    argv = ["load", str(FIXTURES_DIR / fixture)]
    if via == "flag":
        argv.append("--replace")
    else:
        monkeypatch.setenv("DDIGRAPH_REPLACE", "true")

    cli.main(argv)

    assert [call["replace"] for call in recorded_loads] == [True]


def test_a_codebook_load_needs_no_dataset_id(
    no_queries: _NoQueryDriver, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["load", str(FIXTURES_DIR / "codebook_sample.xml"), "--dry-run"])

    assert "Ingestion complete: dataset_id=codebook_sample, nodes_written=52" in (
        capsys.readouterr().out
    )


def test_load_json_prints_the_load_result(
    no_queries: _NoQueryDriver, capsys: pytest.CaptureFixture[str]
) -> None:
    import json

    cli.main(["load", str(FIXTURES_DIR / "fragment_instance.xml"), "--dry-run", "--json"])

    result = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert set(result) == {field.name for field in dataclasses.fields(api.LoadResult)}
    assert (result["flavor"], result["dataset_id"], result["dry_run"]) == (
        "lifecycle",
        "fragment_instance",
        True,
    )
    assert result["nodes_written"] == 7
    assert result["relationships_written"] == 6


def test_a_refused_load_exits_with_its_message(no_queries: _NoQueryDriver) -> None:
    path = FIXTURES_DIR / "codebook_sample.xml"

    with pytest.raises(SystemExit, match="3 elements claim the key of an earlier element"):
        cli.main(["load", str(path), "--strict-parsing", "--replace"])

    assert no_queries.closed is True


def test_the_driver_is_closed_when_the_load_raises(
    monkeypatch: pytest.MonkeyPatch, no_queries: _NoQueryDriver
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("load failed")

    monkeypatch.setattr(api, "_load", broken)

    with pytest.raises(RuntimeError, match="load failed"):
        cli.main(["load", str(FIXTURES_DIR / "cdi_sample.xml")])

    assert no_queries.closed is True


def test_the_load_handler_detects_the_format_when_called_directly(
    recorded_loads: list[dict[str, Any]],
) -> None:
    args = argparse.Namespace(
        command="load",
        xml_path=str(FIXTURES_DIR / "cdi_sample.xml"),
        format="auto",
        json_output=False,
    )

    cli._load_command(args, Settings())

    [call] = recorded_loads
    assert (call["flavor"], call["dataset_id"], call["resolve"]) == ("cdi", None, "exact")


def test_a_strict_load_of_a_file_with_a_syntax_error_is_one_line(
    tmp_path: Path, no_queries: _NoQueryDriver
) -> None:
    """The ``XMLSyntaxError`` of lxml is a ``SyntaxError``, so it ended in a traceback."""
    path = tmp_path / "broken.xml"
    text = (FIXTURES_DIR / "codebook_sample.xml").read_text(encoding="utf-8")
    path.write_text(
        text.replace("<labl>Income</labl>", "<labl>Income & wealth</labl>"), encoding="utf-8"
    )

    with pytest.raises(SystemExit) as raised:
        cli.main(["load", str(path), "--dry-run", "--strict-parsing"])

    message = str(raised.value.code)
    assert message.startswith(f"{path.resolve()}: not well-formed XML: ")
    assert message.endswith(", line 71, column 27")
    assert "\n" not in message
    assert no_queries.closed is True


@pytest.mark.parametrize("source", ["flag", "environment", "dotenv"])
def test_a_setting_out_of_range_is_a_usage_error(
    source: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    dotenv: None,
) -> None:
    """Pydantic's ``ValidationError`` reached the user as a traceback."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "_create_driver", _no_driver)
    argv = ["load", str(FIXTURES_DIR / "codebook_sample.xml"), "--dry-run"]
    if source == "flag":
        argv += ["--memory-limit", "8"]
    elif source == "environment":
        monkeypatch.setenv("DDIGRAPH_MEMORY_LIMIT_MB", "8")
    else:
        (tmp_path / ".env").write_text("DDIGRAPH_MEMORY_LIMIT_MB=8\n", encoding="utf-8")

    with pytest.raises(SystemExit) as raised:
        cli.main(argv)

    assert raised.value.code == 2
    assert capsys.readouterr().err.splitlines()[-1] == (
        "ddigraph: error: setting memory_limit_mb: Input should be greater than or equal to 16"
    )


def test_the_load_names_a_dotenv_file_as_the_credentials_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    no_queries: _NoQueryDriver,
    dotenv: None,
) -> None:
    """With the connection in ``.env`` and none in the shell, the load said "defaults"."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "NEO4J_URI=neo4j+s://abcd1234.databases.neo4j.io\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=x\n",
        encoding="utf-8",
    )

    cli.main(["load", str(FIXTURES_DIR / "fragment_instance.xml"), "--dry-run"])

    assert (
        "Pre-ingestion: connecting to Neo4j at neo4j+s://abcd1234.databases.neo4j.io "
        "(database 'neo4j'); credentials from legacy NEO4J_* variables in .env;"
    ) in capsys.readouterr().out


@pytest.mark.parametrize(
    "argv",
    [["version"], ["preview", str(FIXTURES_DIR / "codebook_sample.xml"), "--format", "html"]],
    ids=["one-line", "long"],
)
def test_a_reader_that_closed_the_pipe_ends_the_command_quietly(
    argv: list[str], tmp_path: Path
) -> None:
    """``ddigraph ... | head -n 1`` printed a ``BrokenPipeError`` traceback.

    The pipe's reader is gone before the command writes, as once ``head``
    has its line, so every write to stdout fails.
    """
    read_end, write_end = os.pipe()
    os.close(read_end)
    try:
        ran = subprocess.run(
            [sys.executable, "-c", "from ddigraph.cli import main; main()", *argv],
            stdout=write_end,
            stderr=subprocess.PIPE,
            cwd=tmp_path,
            text=True,
            check=False,
            timeout=300,
        )
    finally:
        os.close(write_end)

    assert ran.returncode == 1
    assert "Traceback" not in ran.stderr
    assert "BrokenPipeError" not in ran.stderr
    assert "Broken pipe" not in ran.stderr


@pytest.mark.parametrize(
    ("platform", "error", "closed"),
    [
        ("linux", BrokenPipeError(errno.EPIPE, "Broken pipe"), True),
        ("win32", BrokenPipeError(errno.EPIPE, "Broken pipe"), True),
        # Windows reports a write to a pipe with no reader as EINVAL, with no file
        ("win32", OSError(errno.EINVAL, "Invalid argument"), True),
        ("win32", OSError(errno.EINVAL, "Invalid argument", "C:\\bad?name.xml"), False),
        ("linux", OSError(errno.EINVAL, "Invalid argument"), False),
        ("win32", OSError(errno.EACCES, "Permission denied"), False),
    ],
    ids=["posix", "windows-epipe", "windows-einval", "windows-bad-path", "linux-einval", "other"],
)
def test_only_a_write_to_a_closed_pipe_counts_as_one(
    platform: str, error: OSError, closed: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On Windows, ``| head -n 1`` printed an ``OSError: [Errno 22]`` traceback, and exited 120."""
    monkeypatch.setattr(sys, "platform", platform)

    assert cli._closed_pipe(error) is closed


def test_main_reraises_an_error_that_is_not_a_closed_pipe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = OSError(errno.EINVAL, "Invalid argument", "C:\\bad?name.xml")

    def fail(argv: object) -> None:
        raise error

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(cli, "_main", fail)

    with pytest.raises(OSError) as excinfo:
        cli.main([])
    assert excinfo.value is error


def test_an_undetectable_load_format_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "other.xml"
    path.write_text("<html/>")
    monkeypatch.setattr(cli, "_create_driver", _no_driver)

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["load", str(path)])

    assert excinfo.value.code == 2
    assert "Cannot tell which DDI flavor" in capsys.readouterr().err


def test_main_applies_connection_overrides_to_bootstrap(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, object] = {}
    driver = _NoQueryDriver()

    def fake_driver_factory(settings: Settings) -> _NoQueryDriver:
        calls["driver_settings"] = settings
        return driver

    def fake_bootstrap(given: object, **kwargs: object) -> list[str]:
        calls["driver"] = given
        calls.update(kwargs)
        return ["CREATE ..."]

    monkeypatch.setattr(cli, "_create_driver", fake_driver_factory)
    monkeypatch.setattr(bootstrap, "bootstrap_schema", fake_bootstrap)
    monkeypatch.setattr(cli, "configure_logging", lambda settings: calls.update(log=settings))

    cli.main(
        [
            "bootstrap",
            "--neo4j-uri",
            "bolt://db:9999",
            "--neo4j-user",
            "custom",
            "--neo4j-password",
            "secret",
            "--neo4j-database",
            "example",
            "--transaction-timeout",
            "4",
        ]
    )

    settings = cast(Settings, calls["driver_settings"])
    assert calls["log"] is settings
    assert (settings.neo4j_uri, settings.neo4j_user) == ("bolt://db:9999", "custom")
    assert settings.neo4j_password.get_secret_value() == "secret"
    assert calls["driver"] is driver
    assert (calls["database"], calls["transaction_timeout"]) == ("example", 4.0)
    assert (calls["drop_legacy"], calls["dry_run"]) == (False, False)
    assert driver.closed is True


def _bootstrap_output(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *argv: str
) -> tuple[dict[str, object], list[str]]:
    """Run ``ddigraph bootstrap`` with a fake ``bootstrap_schema``; return its options, output."""
    seen: dict[str, object] = {}

    def fake_bootstrap(_driver: object, **kwargs: object) -> list[str]:
        seen.update(kwargs)
        drops = ["DROP CONSTRAINT `constraint_1` IF EXISTS"] if kwargs["drop_legacy"] else []
        return [*drops, "CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS\nFOR (n:DDINode)"]

    monkeypatch.setattr(cli, "_create_driver", lambda _settings: _NoQueryDriver())
    monkeypatch.setattr(bootstrap, "bootstrap_schema", fake_bootstrap)
    cli.main(["bootstrap", *argv])
    return seen, capsys.readouterr().out.splitlines()


def test_bootstrap_prints_a_summary(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen, out = _bootstrap_output(monkeypatch, capsys)

    assert (seen["drop_legacy"], seen["dry_run"]) == (False, False)
    assert out == ["Schema ensured for database 'neo4j'"]


def test_bootstrap_drop_legacy_prints_the_drops_it_ran(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen, out = _bootstrap_output(monkeypatch, capsys, "--drop-legacy")

    assert (seen["drop_legacy"], seen["dry_run"]) == (True, False)
    assert out == [
        "DROP CONSTRAINT `constraint_1` IF EXISTS;",
        "Schema ensured for database 'neo4j'; dropped 1 legacy constraints and indexes",
    ]


def test_bootstrap_dry_run_prints_every_statement_and_runs_none(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen, out = _bootstrap_output(monkeypatch, capsys, "--drop-legacy", "--dry-run")

    assert (seen["drop_legacy"], seen["dry_run"]) == (True, True)
    assert out == [
        "DROP CONSTRAINT `constraint_1` IF EXISTS;",
        "CREATE CONSTRAINT ddigraph_DDINode_key IF NOT EXISTS",
        "FOR (n:DDINode);",
        "Dry run: 2 statements (1 drops) would run on database 'neo4j'; none ran",
    ]


def test_bootstrap_options_and_the_removed_ones() -> None:
    parser = cli.build_parser()

    args = parser.parse_args(["bootstrap"])
    assert (args.drop_legacy, args.dry_run, args.handler) == (False, False, cli._bootstrap_command)
    for removed in ("--include-cdi", "--include-fragments", "--no-include-fragments"):
        with pytest.raises(SystemExit):
            parser.parse_args(["bootstrap", removed])


class _Transaction:
    def run(self, query: str) -> "_Transaction":
        return self

    def consume(self) -> None:
        return None


class _BootstrapRecordingDriver:
    """Sync driver stand-in recording the timeout on each schema transaction."""

    def __init__(self) -> None:
        self.timeouts: list[float | None] = []

    def session(self, **_kwargs: object) -> "_BootstrapRecordingDriver":
        return self

    def __enter__(self) -> "_BootstrapRecordingDriver":
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute_write(self, fn: Any, *args: object, **kwargs: object) -> None:
        assert not kwargs, "execute_write keywords go to the function, not the transaction"
        self.timeouts.append(getattr(fn, "timeout", None))
        fn(_Transaction(), *args)

    def close(self) -> None:
        return None


@pytest.mark.parametrize("via", ["flag", "environment"])
def test_bootstrap_sends_the_transaction_timeout(monkeypatch: pytest.MonkeyPatch, via: str) -> None:
    driver = _BootstrapRecordingDriver()
    monkeypatch.setattr(cli, "_create_driver", lambda _settings: driver)
    argv = ["bootstrap"]
    if via == "flag":
        argv += ["--transaction-timeout", "11"]
    else:
        monkeypatch.setenv("DDIGRAPH_TRANSACTION_TIMEOUT", "11")

    cli.main(argv)

    assert driver.timeouts
    assert set(driver.timeouts) == {11.0}


def test_version_subcommand_prints_package_version(capsys: pytest.CaptureFixture[str]) -> None:
    """``ddigraph version`` writes the installed __version__ to stdout."""
    import ddigraph

    parser = cli.build_parser()
    args = parser.parse_args(["version"])
    settings = Settings()
    args.handler(args, settings)
    out = capsys.readouterr().out.strip()
    assert out == ddigraph.__version__


@pytest.mark.parametrize("removed", ["ensure-schema", "ensure-fragment-schema"])
def test_removed_schema_subcommands_are_rejected(removed: str) -> None:
    """The 0.4.x deprecation shims are gone as of 0.5.0; ``bootstrap`` replaced both."""
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args([removed])


def test_subcommand_surface_is_the_documented_verbs() -> None:
    """Pin the verb list so a removal or addition is a deliberate edit."""
    parser = cli.build_parser()
    subparsers = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]

    assert len(subparsers) == 1
    assert set(subparsers[0].choices) == {
        "load",
        "detect",
        "bootstrap",
        "version",
        "export",
        "shapes",
        "dcat-ap",
        "preview",
        "validate",
        "serve",
        "store",
        "repair",
        "match",
    }
    [store] = [
        action
        for action in subparsers[0].choices["store"]._actions
        if isinstance(action, argparse._SubParsersAction)
    ]
    assert set(store.choices) == {"add", "list", "show", "diff", "changes", "stubs", "gc"}


@pytest.mark.parametrize("command", ["export", "preview"])
def test_export_and_preview_sort_in_the_memory_limit(
    command: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--memory-limit`` (or ``DDIGRAPH_MEMORY_LIMIT_MB``) bounds the parse's sorts, in MB."""
    import ddigraph.exporter
    import ddigraph.previewer

    module = ddigraph.exporter if command == "export" else ddigraph.previewer
    limits: list[int] = []
    real = getattr(module, command)

    def recording(*args: Any, memory_limit: int, **kwargs: Any) -> Any:
        limits.append(memory_limit)
        return real(*args, memory_limit=memory_limit, **kwargs)

    monkeypatch.setattr(module, command, recording)
    source = str(FIXTURES_DIR / "cdi_sample.xml")
    output = ["-o", str(tmp_path / "out.json")] + (
        ["--format", "json"] if command == "export" else []
    )
    monkeypatch.setenv("DDIGRAPH_MEMORY_LIMIT_MB", "48")

    cli.main([command, source, *output])
    cli.main([command, source, *output, "--memory-limit", "32"])

    assert limits == [48 * 2**20, 32 * 2**20]


def test_export_needs_no_connection_options() -> None:
    """``export`` writes a file; it must not require or accept a database.

    Offering ``--neo4j-uri`` on a command that never opens a connection
    would imply the export goes through Neo4j, which is exactly the
    misunderstanding this release is trying to clear up.
    """
    parser = cli.build_parser()

    args = parser.parse_args(["export", "tests/fixtures/codebook_sample.xml", "-o", "out.ttl"])
    assert args.format == "turtle"
    assert not hasattr(args, "neo4j_uri")

    with pytest.raises(SystemExit):
        parser.parse_args(
            [
                "export",
                "tests/fixtures/codebook_sample.xml",
                "-o",
                "out.ttl",
                "--neo4j-uri",
                "bolt://db:7687",
            ]
        )


def test_export_rejects_an_unknown_format() -> None:
    """Choices are checked by argparse before any parsing work happens."""
    parser = cli.build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(
            ["export", "tests/fixtures/codebook_sample.xml", "-o", "o.ttl", "--format", "yaml"]
        )


def test_load_format_accepts_cdi_and_rdf() -> None:
    """Every format ``load`` handles, CDI and RDF included, is a ``--format`` choice."""
    parser = cli.build_parser()

    for fmt in ("auto", "codebook", "lifecycle", "cdi", "rdf"):
        args = parser.parse_args(["load", "tests/fixtures/cdi_sample.xml", "--format", fmt])
        assert args.format == fmt


def test_load_resolve_takes_the_three_modes() -> None:
    parser = cli.build_parser()
    path = "tests/fixtures/cdi_sample.xml"

    assert parser.parse_args(["load", path]).resolve == "exact"
    for mode in ("exact", "latest-declared", "fail"):
        assert parser.parse_args(["load", path, "--resolve", mode]).resolve == mode
    with pytest.raises(SystemExit):
        parser.parse_args(["load", path, "--resolve", "newest"])


@pytest.mark.parametrize(
    "removed",
    [
        ["--queue-maxsize", "4"],
        ["--writer-concurrency", "2"],
        ["--batch-metrics"],
        ["--write-retry-attempts", "5"],
        ["--write-retry-base-delay", "1.5"],
        ["--write-retry-jitter", "0.75"],
        ["--metrics-namespace", "custom"],
    ],
)
def test_the_old_writer_flags_are_gone(removed: list[str]) -> None:
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["load", "tests/fixtures/cdi_sample.xml", *removed])


def test_export_has_no_base_uri() -> None:
    """Every IRI is the node's identity URN now."""
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(
            ["export", "tests/fixtures/cdi_sample.xml", "-o", "o.ttl", "--base-uri", "http://x/"]
        )


@pytest.mark.parametrize(("export_format", "suffix"), [("turtle", ".ttl"), ("rdfxml", ".rdf")])
def test_main_load_detects_rdf_by_extension(
    no_queries: _NoQueryDriver,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    export_format: str,
    suffix: str,
) -> None:
    """``ddigraph load survey.ttl`` with no ``--format`` reads the dataset the file names."""
    pytest.importorskip("rdflib")
    from ddigraph.exporter import export

    path = tmp_path / f"out{suffix}"
    export(FIXTURES_DIR / "cdi_sample.xml", path, format=export_format)

    cli.main(["load", str(path), "--dry-run"])

    out = capsys.readouterr().out
    assert "format: rdf" in out
    assert "dataset_id=cdi_sample, nodes_written=9, relationships_written=3" in out


def _load_help() -> str:
    """Return ``ddigraph load --help`` with whitespace collapsed."""
    parser = cli.build_parser()
    subparsers = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    return " ".join(subparsers.choices["load"].format_help().split())


def test_replace_help_states_the_dataset_scope() -> None:
    help_text = _load_help()

    assert "Delete the --dataset-id dataset before loading, for every format" in help_text
    assert "A node that another dataset also holds is kept for it" in help_text
    assert "for DDI XML, the file name without its extension" in help_text


def test_transaction_timeout_help_says_it_is_for_bootstrap() -> None:
    assert "for each statement of a bootstrap" in _load_help()


def test_session_timeout_is_deprecated_and_not_sent(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The driver has no session timeout; the setting only parses now."""
    captured = _capture_driver_kwargs(monkeypatch)
    monkeypatch.setattr(cli, "configure_logging", lambda _settings: None)
    monkeypatch.setattr(cli, "_bootstrap_command", lambda _args, _settings: None)
    parser = cli.build_parser()
    help_text = _load_help()

    with pytest.warns(DeprecationWarning, match="session_timeout"):
        settings = cli._settings_from_args(
            parser.parse_args(["bootstrap", "--session-timeout", "8"])
        )
    cli._create_driver(settings)

    with caplog.at_level("WARNING", logger="ddigraph.cli"):
        with pytest.warns(DeprecationWarning):
            cli.main(["bootstrap", "--session-timeout", "8"])

    assert "Deprecated" in help_text
    assert settings.session_timeout == 8.0
    assert "session_timeout" not in captured["kwargs"]
    assert "--session-timeout is deprecated and has no effect" in caplog.text


@pytest.mark.parametrize(
    ("name", "content", "format_args"),
    [
        ("graph.ttl", "@prefix ex: <http://example.org/> .\n", []),
        (
            "graph.xml",
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"/>\n',
            ["--format", "rdf"],
        ),
    ],
)
def test_load_validate_refuses_rdf_input_with_a_plain_message(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    name: str,
    content: str,
    format_args: list[str],
) -> None:
    """``--validate`` is an XSD check, and RDF has no XSD.

    It parsed Turtle as XML and crashed with an lxml traceback. RDF/XML in
    a ``.xml`` file is only RDF because ``--format rdf`` says so.
    """
    path = tmp_path / name
    path.write_text(content)
    monkeypatch.setattr(cli, "_create_driver", _no_driver)

    with pytest.raises(SystemExit, match="ddigraph validate"):
        cli.main(["load", str(path), *format_args, "--dry-run", "--validate"])


def test_load_validate_still_checks_ddi_xml_against_its_xsd(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The RDF refusal must not catch DDI XML loaded with the default format."""
    monkeypatch.setattr(cli, "_create_driver", _no_driver)

    with pytest.raises(SystemExit, match="does not conform"):
        cli.main(["load", str(FIXTURES_DIR / "cdi_sample.xml"), "--dry-run", "--validate"])


@pytest.mark.parametrize(
    ("argv", "host", "port"),
    [
        (["serve"], "127.0.0.1", 8000),
        (["serve", "--host", "0.0.0.0", "--port", "9001"], "0.0.0.0", 9001),
    ],
)
def test_serve_runs_the_http_api(
    monkeypatch: pytest.MonkeyPatch, argv: list[str], host: str, port: int
) -> None:
    """``ddigraph serve`` hands the settings, host and port to ``ddigraph.server.run``."""
    import sys
    import types

    calls: list[tuple[Settings, str, int]] = []

    def run(settings: Settings, *, host: str, port: int) -> None:
        calls.append((settings, host, port))

    server = types.ModuleType("ddigraph.server")
    server.run = run  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ddigraph.server", server)
    monkeypatch.setenv("DDIGRAPH_API_MAX_UPLOAD_MB", "7")

    cli.main(argv)

    ((settings, seen_host, seen_port),) = calls
    assert (seen_host, seen_port) == (host, port)
    assert settings.api_max_upload_mb == 7


@pytest.mark.parametrize("fails_in", ["import", "run"])
def test_serve_without_the_api_extra_says_what_to_install(
    monkeypatch: pytest.MonkeyPatch, fails_in: str
) -> None:
    """A missing FastAPI or Uvicorn gives an install hint, not a traceback.

    ``ddigraph.server`` imports them lazily, so ``run`` raises the ImportError.
    """
    import sys
    import types

    server: types.ModuleType | None = None
    if fails_in == "run":

        def run(settings: Settings, *, host: str, port: int) -> None:
            raise ImportError("No module named 'uvicorn'")

        server = types.ModuleType("ddigraph.server")
        server.run = run  # type: ignore[attr-defined]
    # ``None`` in ``sys.modules`` makes the import raise ImportError.
    monkeypatch.setitem(sys.modules, "ddigraph.server", server)

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["serve"])

    assert excinfo.value.code == "The HTTP API needs the api extra: pip install 'ddigraph[api]'"


def _help(command: str) -> str:
    """Return ``ddigraph <command> --help`` with whitespace collapsed."""
    parser = cli.build_parser()
    subparsers = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    return " ".join(subparsers.choices[command].format_help().split())


@pytest.mark.parametrize("command", ["export", "preview"])
def test_dataset_id_help_is_for_every_flavor(command: str) -> None:
    help_text = _help(command)

    assert "for codebook input" not in help_text
    assert "Dataset identifier (default: the file name without its extension)" in help_text


def test_export_dataset_name_help_is_for_every_flavor() -> None:
    assert "Human-readable name for the dataset" in _help("export")


def test_validate_rdf_names_the_flavor_rule(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """With no --flavor, RDF input is checked against the shapes of all three flavors."""
    pytest.importorskip("pyshacl")
    from ddigraph.exporter import export

    path = tmp_path / "survey.ttl"
    export(FIXTURES_DIR / "fragment_instance.xml", path, format="turtle")

    cli.main(["validate", str(path)])

    out = " ".join(capsys.readouterr().out.split())
    assert "RDF does not record its flavor" not in out
    assert (
        "Note: validate does not read the flavor from an RDF file, so the shapes of all three "
        "flavors were used; a type two flavors share, such as Category, need only match one of "
        "them. Pass --flavor for the full set."
    ) in out


def _engine_argv(command: str, tmp_path: Path) -> list[str]:
    """Return the arguments of a command that parses the CDI fixture."""
    path = str(FIXTURES_DIR / "cdi_sample.xml")
    return {
        "load": ["load", path, "--dry-run"],
        "export": ["export", path, "-o", str(tmp_path / "out.json"), "--format", "json"],
        "preview": ["preview", path],
        "store add": ["store", "add", path, "--store", str(tmp_path / "store")],
    }[command]


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("via", ["flag", "environment"])
@pytest.mark.parametrize("command", ["load", "export", "preview", "store add"])
def test_each_command_that_parses_a_file_reads_it_with_the_engine_named(
    command: str,
    via: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``--engine rust`` or ``DDIGRAPH_ENGINE=rust``; lxml with ``DDIGRAPH_ENGINE=lxml``."""
    calls = fake_core(monkeypatch)
    monkeypatch.setenv("DDIGRAPH_ENGINE", "lxml")
    cli.main(_engine_argv(command, tmp_path))
    expected = capsys.readouterr().out
    assert calls == []

    if via == "flag":
        argv = [*_engine_argv(command, tmp_path), "--engine", "rust"]
    else:
        monkeypatch.setenv("DDIGRAPH_ENGINE", "rust")
        argv = _engine_argv(command, tmp_path)
    cli.main(argv)

    assert [call["path"] for call in calls] == [str(FIXTURES_DIR / "cdi_sample.xml")]
    if command != "store add":  # a second generation has another number
        assert capsys.readouterr().out == expected


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("command", ["load", "export", "preview", "store add"])
def test_the_rust_engine_without_ddigraph_core_is_one_line(
    command: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)

    with pytest.raises(SystemExit) as raised:
        cli.main([*_engine_argv(command, tmp_path), "--engine", "rust"])

    message = str(raised.value.code)
    assert message.startswith("The rust engine needs ddigraph-core")
    assert "\n" not in message


@pytest.mark.usefixtures("no_queries")
@pytest.mark.parametrize("command", ["load", "export", "preview", "store add"])
def test_each_command_reads_with_the_installed_rust_engine_by_default(
    command: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = fake_core(monkeypatch)
    monkeypatch.delenv("DDIGRAPH_ENGINE", raising=False)

    cli.main(_engine_argv(command, tmp_path))

    assert [call["path"] for call in calls] == [str(FIXTURES_DIR / "cdi_sample.xml")]


@pytest.mark.parametrize("command", ["load", "export", "preview", "store add"])
def test_the_engine_flag_takes_auto_lxml_or_rust(command: str, tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as raised:
        cli.main([*_engine_argv(command, tmp_path), "--engine", "java"])
    assert raised.value.code == 2
