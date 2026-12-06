import logging
import warnings
from pathlib import Path

import pytest

from ddigraph.config import Settings, resolve_credentials_source


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("true", True),
        ("false", False),
    ],
)
def test_verify_hostname_env_mapping(
    monkeypatch: pytest.MonkeyPatch, value: str, expected: bool
) -> None:
    monkeypatch.setenv("DDIGRAPH_VERIFY_HOSTNAME", value)

    settings = Settings()

    assert settings.verify_hostname is expected


def test_neo4ddi_env_emits_deprecation_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    """``NEO4DDI_*`` env vars were dropped in 0.4.0; setting one warns.

    The legacy prefix was retired alongside the broader env-var
    consolidation. The warning lists every offending variable so users
    know exactly what to rename.
    """
    monkeypatch.setenv("NEO4DDI_NEO4J_URI", "bolt://legacy:7687")
    monkeypatch.setenv("NEO4DDI_NEO4J_USER", "legacy-user")

    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        Settings()

    deprecations = [w for w in captured if issubclass(w.category, DeprecationWarning)]
    assert deprecations, "expected a DeprecationWarning when NEO4DDI_* is set"
    message = str(deprecations[0].message)
    assert "NEO4DDI_NEO4J_URI" in message
    assert "NEO4DDI_NEO4J_USER" in message
    assert "DDIGRAPH_*" in message


def test_resolve_credentials_source_recognises_canonical_and_legacy() -> None:
    """``resolve_credentials_source`` only mentions DDIGRAPH_* and NEO4J_*."""
    assert resolve_credentials_source({"DDIGRAPH_NEO4J_URI": "x"}) == "DDIGRAPH_* variables"
    assert resolve_credentials_source({"NEO4J_URI": "x"}) == "legacy NEO4J_* variables"
    assert "defaults" in resolve_credentials_source({})


def test_resolve_credentials_source_names_the_dotenv_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, dotenv: None
) -> None:
    """``Settings`` reads ``.env`` too, but only the environment was looked at.

    So with the connection in ``.env`` and none in the shell, a load said
    its credentials came from the defaults. The shell still wins over the
    file, as it does in ``Settings``.
    """
    monkeypatch.chdir(tmp_path)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "NEO4J_URI=neo4j+s://abcd1234.databases.neo4j.io\nNEO4J_USERNAME=neo4j\nNEO4J_PASSWORD=x\n",
        encoding="utf-8",
    )
    assert resolve_credentials_source() == "legacy NEO4J_* variables in .env"

    env_file.write_text("DDIGRAPH_NEO4J_URI=bolt://dotenv:7687\n", encoding="utf-8")
    assert resolve_credentials_source() == "DDIGRAPH_* variables in .env"

    monkeypatch.setenv("NEO4J_URI", "bolt://shell:7687")
    assert Settings().neo4j_uri == "bolt://shell:7687"
    assert resolve_credentials_source() == "legacy NEO4J_* variables"

    env_file.write_text("DDIGRAPH_LOG_LEVEL=DEBUG\n", encoding="utf-8")
    monkeypatch.delenv("NEO4J_URI")
    assert resolve_credentials_source() == "defaults (no DDIGRAPH_* or NEO4J_* overrides detected)"


def test_neo4j_username_alias_is_recognised(monkeypatch: pytest.MonkeyPatch) -> None:
    """Aura credential files ship ``NEO4J_USERNAME``; it must populate ``neo4j_user``."""
    monkeypatch.setenv("NEO4J_USERNAME", "aura-neo4j")

    settings = Settings()

    assert settings.neo4j_user == "aura-neo4j"


def test_resolve_credentials_source_no_longer_returns_neo4ddi_branch() -> None:
    """Setting only NEO4DDI_* hits the ``defaults`` branch since the alias is gone."""
    assert (
        resolve_credentials_source({"NEO4DDI_NEO4J_URI": "x"})
        == "defaults (no DDIGRAPH_* or NEO4J_* overrides detected)"
    )


@pytest.mark.parametrize(
    ("field", "ddigraph_var", "legacy_var"),
    [
        ("neo4j_uri", "DDIGRAPH_NEO4J_URI", "NEO4J_URI"),
        ("neo4j_user", "DDIGRAPH_NEO4J_USER", "NEO4J_USER"),
        ("neo4j_database", "DDIGRAPH_NEO4J_DATABASE", "NEO4J_DATABASE"),
    ],
)
def test_ddigraph_prefix_wins_over_bare_neo4j_name(
    monkeypatch: pytest.MonkeyPatch, field: str, ddigraph_var: str, legacy_var: str
) -> None:
    """``DDIGRAPH_*`` must beat the bare ``NEO4J_*`` name when both are set.

    ``AliasChoices`` is first-match-wins, so ordering the bare industry
    names first silently inverted the documented precedence: a stale
    ``NEO4J_URI`` left in a shell or ``.env`` would override an explicit
    ``DDIGRAPH_NEO4J_URI`` and send writes to the wrong database. The
    earlier tests only ever set one prefix at a time, so nothing caught it.
    """
    monkeypatch.setenv(ddigraph_var, "canonical")
    monkeypatch.setenv(legacy_var, "legacy")

    assert getattr(Settings(), field) == "canonical"


def test_ddigraph_password_wins_over_bare_neo4j_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``SecretStr`` needs unwrapping, so the password gets its own check."""
    monkeypatch.setenv("DDIGRAPH_NEO4J_PASSWORD", "canonical")
    monkeypatch.setenv("NEO4J_PASSWORD", "legacy")

    assert Settings().neo4j_password.get_secret_value() == "canonical"


def test_bare_neo4j_names_still_apply_when_canonical_absent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reordering the aliases must not break Aura-style bare ``NEO4J_*`` files."""
    monkeypatch.setenv("NEO4J_URI", "bolt://aura:7687")
    monkeypatch.setenv("NEO4J_USERNAME", "aura-neo4j")

    settings = Settings()

    assert settings.neo4j_uri == "bolt://aura:7687"
    assert settings.neo4j_user == "aura-neo4j"


def test_session_timeout_still_parses_but_warns(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Neo4j driver has no session timeout.

    Sending one made every Codebook load fail with ``ConfigurationError``.
    The field stays so old flags and env files parse, and setting it says
    it does nothing.
    """
    with pytest.warns(DeprecationWarning, match="no effect; use transaction_timeout") as record:
        assert Settings(session_timeout=30).session_timeout == 30
    # It names the line that built the settings, not pydantic's ``__init__``.
    assert record[0].filename == __file__

    monkeypatch.setenv("DDIGRAPH_SESSION_TIMEOUT", "12")
    with pytest.warns(DeprecationWarning, match="session_timeout"):
        assert Settings().session_timeout == 12


def test_unset_session_timeout_does_not_warn() -> None:
    """Only callers that set it hear about it."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        Settings()


def test_driver_kwargs_never_include_session_timeout() -> None:
    """Pool settings pass through; the dead session timeout does not."""
    from ddigraph.config import driver_kwargs

    with pytest.warns(DeprecationWarning):
        settings = Settings(
            max_connection_pool_size=5,
            connection_timeout=2.0,
            max_connection_lifetime=60.0,
            session_timeout=9.0,
        )

    assert driver_kwargs(settings) == {
        "max_connection_pool_size": 5,
        "connection_timeout": 2.0,
        "max_connection_lifetime": 60.0,
    }


def test_driver_kwargs_reject_unknown_trust_policy() -> None:
    """A typo in the policy must not reach the driver as a string."""
    from ddigraph.config import driver_kwargs

    settings = Settings(encrypted=True, trusted_certificates="TRUST_EVERYONE")

    with pytest.raises(ValueError, match="TRUST_ALL_CERTIFICATES"):
        driver_kwargs(settings)


_TRUST_VARS = ("DDIGRAPH_TRUSTED_CERTIFICATES", "DDIGRAPH_TRUSTED_CERTIFICATES_FILE")
_TLS_SWITCHES = ("DDIGRAPH_ENCRYPTED", "DDIGRAPH_VERIFY_HOSTNAME")


@pytest.mark.parametrize("source", ["environment", "dotenv"])
def test_blank_tls_values_count_as_unset(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    source: str,
    dotenv: None,
) -> None:
    """A blank TLS value is no value.

    A ``.env`` template line or an unset compose ``${VAR}`` arrives as
    ``""``. Read as a value, it made every TLS connection fail ("Unknown
    trusted_certificates value ''", "not a readable file: .") and every
    plain one log "Ignoring trusted_certificates...". A blank
    ``DDIGRAPH_ENCRYPTED`` or ``DDIGRAPH_VERIFY_HOSTNAME`` failed validation.
    """
    import neo4j

    from ddigraph.config import driver_kwargs

    monkeypatch.chdir(tmp_path)
    if source == "environment":
        monkeypatch.setenv(_TRUST_VARS[0], "")
        monkeypatch.setenv(_TRUST_VARS[1], "  ")
        for name in _TLS_SWITCHES:
            monkeypatch.setenv(name, "")
    else:
        for name in _TRUST_VARS + _TLS_SWITCHES:
            monkeypatch.delenv(name, raising=False)
        lines = "".join(f"{name}=\n" for name in _TRUST_VARS + _TLS_SWITCHES)
        (tmp_path / ".env").write_text(lines, encoding="utf-8")

    settings = Settings()
    assert (settings.trusted_certificates, settings.trusted_certificates_file) == (None, None)
    assert (settings.encrypted, settings.verify_hostname) == (None, None)

    with caplog.at_level(logging.WARNING, logger="ddigraph.config"):
        plain = driver_kwargs(settings)
        encrypted = driver_kwargs(Settings(encrypted=True))
    assert plain == {}
    assert encrypted == {"encrypted": True}
    assert not caplog.records

    for kwargs in (plain, encrypted):
        # Building a driver checks its options without opening a connection.
        neo4j.GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "x"), **kwargs).close()


def test_explicit_plaintext_does_not_warn(caplog: pytest.LogCaptureFixture) -> None:
    """``encrypted=False`` alone asks for plain text; nothing is ignored."""
    from ddigraph.config import driver_kwargs

    with caplog.at_level(logging.WARNING, logger="ddigraph.config"):
        assert driver_kwargs(Settings(encrypted=False)) == {"encrypted": False}
    assert not caplog.records


def test_https_uri_drops_tls_options(caplog: pytest.LogCaptureFixture) -> None:
    """An ``https://`` URI sets TLS itself, as ``+s`` does, so TLS options are dropped."""
    from ddigraph.config import driver_kwargs

    settings = Settings(neo4j_uri="https://db:7473", encrypted=True)

    with caplog.at_level(logging.WARNING, logger="ddigraph.config"):
        assert driver_kwargs(settings) == {}
    assert "https:// URI sets TLS itself" in caplog.text


@pytest.mark.parametrize("policy", [None, "TRUST_SYSTEM_CA_SIGNED_CERTIFICATES"])
def test_no_verify_hostname_context_trusts_the_system_cas(policy: str | None) -> None:
    """The ``ssl_context`` replaces the driver's, so it loads the system CAs too.

    Without them every server certificate fails verification.
    """
    import ssl

    from ddigraph.config import driver_kwargs

    settings = Settings(encrypted=True, verify_hostname=False, trusted_certificates=policy)

    context = driver_kwargs(settings)["ssl_context"]

    assert context.cert_store_stats() == ssl.create_default_context().cert_store_stats()


def test_api_settings_defaults() -> None:
    """No token means the HTTP API's write endpoints are off; uploads cap at 100 MB."""
    settings = Settings()

    assert settings.api_token is None
    assert settings.api_max_upload_mb == 100


def test_api_settings_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both read their ``DDIGRAPH_*`` variable, and the token stays out of ``repr``."""
    monkeypatch.setenv("DDIGRAPH_API_TOKEN", "s3cret-token")
    monkeypatch.setenv("DDIGRAPH_API_MAX_UPLOAD_MB", "25")

    settings = Settings()

    assert settings.api_token is not None
    assert settings.api_token.get_secret_value() == "s3cret-token"
    assert settings.api_max_upload_mb == 25
    assert "s3cret-token" not in repr(settings)


@pytest.mark.parametrize("source", ["environment", "dotenv"])
def test_blank_api_token_counts_as_unset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, source: str, dotenv: None
) -> None:
    """``DDIGRAPH_API_TOKEN=`` is no token, not an empty one anyone could send."""
    monkeypatch.chdir(tmp_path)
    if source == "environment":
        monkeypatch.setenv("DDIGRAPH_API_TOKEN", "  ")
    else:
        monkeypatch.delenv("DDIGRAPH_API_TOKEN", raising=False)
        (tmp_path / ".env").write_text("DDIGRAPH_API_TOKEN=\n", encoding="utf-8")

    assert Settings().api_token is None


@pytest.mark.parametrize("value", ["", "0", "-5"])
def test_api_max_upload_mb_must_be_positive(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    """A blank, zero or negative upload limit is an error, as for every numeric setting."""
    import pydantic

    monkeypatch.setenv("DDIGRAPH_API_MAX_UPLOAD_MB", value)

    with pytest.raises(pydantic.ValidationError, match="api_max_upload_mb"):
        Settings()


def test_memory_limit_and_store_dir_defaults() -> None:
    """A load sorts in 256 MB, and the store lives in ``ddigraph-store``."""
    settings = Settings()

    assert settings.memory_limit_mb == 256
    assert settings.store_dir == Path("ddigraph-store")


def test_memory_limit_and_store_dir_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Both read their ``DDIGRAPH_*`` variable."""
    monkeypatch.setenv("DDIGRAPH_MEMORY_LIMIT_MB", "64")
    monkeypatch.setenv("DDIGRAPH_STORE_DIR", str(tmp_path / "store"))

    settings = Settings()

    assert settings.memory_limit_mb == 64
    assert settings.store_dir == tmp_path / "store"


def test_store_dir_expands_a_leading_tilde(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, dotenv: None
) -> None:
    """A ``.env`` file, unlike a shell, leaves ``~`` as it is."""
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))  # Windows
    monkeypatch.delenv("DDIGRAPH_STORE_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("DDIGRAPH_STORE_DIR=~/ddi-store\n", encoding="utf-8")

    assert Settings().store_dir == home / "ddi-store"
    assert Settings(store_dir=Path("~/flag")).store_dir == home / "flag"


def test_use_store_is_off_unless_the_environment_turns_it_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Settings().use_store is False

    monkeypatch.setenv("DDIGRAPH_USE_STORE", "true")

    assert Settings().use_store is True


@pytest.mark.parametrize("value", ["15", "0", "-1"])
def test_memory_limit_must_be_at_least_16_mb(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    """Below 16 MB the sort would spill on almost every item."""
    import pydantic

    monkeypatch.setenv("DDIGRAPH_MEMORY_LIMIT_MB", value)

    with pytest.raises(pydantic.ValidationError, match="memory_limit_mb"):
        Settings()


def test_the_engine_is_auto_unless_the_environment_names_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DDIGRAPH_ENGINE", raising=False)
    assert Settings().engine == "auto"

    monkeypatch.setenv("DDIGRAPH_ENGINE", "rust")
    assert Settings().engine == "rust"

    monkeypatch.setenv("DDIGRAPH_ENGINE", "lxml")
    assert Settings().engine == "lxml"


def test_an_unknown_engine_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    import pydantic

    monkeypatch.setenv("DDIGRAPH_ENGINE", "java")

    with pytest.raises(pydantic.ValidationError, match="engine"):
        Settings()
