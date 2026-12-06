"""Configuration management for ddigraph."""

from __future__ import annotations

import logging
import os
import warnings
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import pydantic
import pydantic_settings
from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, DotEnvSettingsSource, SettingsConfigDict

if TYPE_CHECKING:
    import ssl

    from neo4j import TrustAll, TrustCustomCAs, TrustSystemCAs

# ``ddigraph.logging`` imports this module, so a plain stdlib logger is used.
_logger = logging.getLogger(__name__)

# ``model_post_init`` runs under pydantic's own ``__init__`` frames; skipping
# them points a settings warning at the line that built the ``Settings``.
_PYDANTIC_DIRS: tuple[str, ...] = tuple(
    os.path.dirname(module.__file__ or "") for module in (pydantic, pydantic_settings)
)

#: Values accepted by ``trusted_certificates``. They are the 4.x driver's
#: constants: since 5.0 the driver wants a ``neo4j.TrustAll``,
#: ``neo4j.TrustSystemCAs`` or ``neo4j.TrustCustomCAs`` object, which a flag
#: or an environment variable cannot hold, so :func:`driver_kwargs` maps them.
TRUST_POLICIES: tuple[str, ...] = (
    "TRUST_ALL_CERTIFICATES",
    "TRUST_SYSTEM_CA_SIGNED_CERTIFICATES",
    "TRUST_CUSTOM_CA_SIGNED_CERTIFICATES",
)

_TLS_FIELDS: tuple[str, ...] = (
    "encrypted",
    "verify_hostname",
    "trusted_certificates",
    "trusted_certificates_file",
)


class Settings(BaseSettings):
    """Runtime configuration loaded from environment or .env files.

    Connection settings accept the canonical ``DDIGRAPH_*`` names or the bare
    ``NEO4J_*`` industry names that Neo4j Aura ``.env`` files ship. When both
    are set the ``DDIGRAPH_*`` value wins. The ``NEO4DDI_*`` prefix was removed
    in 0.4.0 and is ignored; setting it raises a ``DeprecationWarning``.
    """

    model_config = SettingsConfigDict(
        env_prefix="DDIGRAPH_",
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    # ``AliasChoices`` is first-match-wins, so the canonical ``DDIGRAPH_*``
    # name must lead. Listing the bare ``NEO4J_*`` industry names first
    # silently inverted the documented precedence: a stale ``NEO4J_URI``
    # in a shell or ``.env`` would beat an explicit ``DDIGRAPH_NEO4J_URI``
    # and redirect writes to the wrong database.
    neo4j_uri: str = Field(
        default="bolt://localhost:7687",
        validation_alias=AliasChoices("DDIGRAPH_NEO4J_URI", "NEO4J_URI"),
    )
    neo4j_user: str = Field(
        default="neo4j",
        validation_alias=AliasChoices("DDIGRAPH_NEO4J_USER", "NEO4J_USER", "NEO4J_USERNAME"),
    )
    neo4j_password: SecretStr = Field(
        default=SecretStr("password"),
        repr=False,
        validation_alias=AliasChoices("DDIGRAPH_NEO4J_PASSWORD", "NEO4J_PASSWORD"),
    )
    neo4j_database: str = Field(
        default="neo4j",
        validation_alias=AliasChoices("DDIGRAPH_NEO4J_DATABASE", "NEO4J_DATABASE"),
    )
    max_connection_pool_size: int | None = Field(
        default=None,
        gt=0,
        description="Maximum number of connections the driver maintains in its pool",
    )
    connection_timeout: float | None = Field(
        default=None,
        gt=0,
        description="Seconds to wait for establishing a new connection before timing out",
    )
    max_connection_lifetime: float | None = Field(
        default=None,
        gt=0,
        description="Seconds a connection is kept alive in the pool before being recycled",
    )
    # Kept so existing flags, env files and ``--config`` tables still parse.
    # The Neo4j driver has no session timeout: passing one to ``session()``
    # raised ``ConfigurationError`` before any I/O, so nothing sends it now.
    session_timeout: float | None = Field(
        default=None,
        gt=0,
        description="Deprecated and ignored; use transaction_timeout",
    )
    transaction_timeout: float | None = Field(
        default=None,
        gt=0,
        description="Server-side timeout in seconds for each statement of a bootstrap",
    )
    encrypted: bool | None = Field(
        default=None,
        description=("Whether to require encrypted Neo4j driver connections (TLS)"),
    )
    verify_hostname: bool | None = Field(
        default=None,
        description="Whether to verify the Neo4j server hostname in TLS certificates",
    )
    trusted_certificates: str | None = Field(
        default=None,
        description=(
            "Trusted certificates policy (e.g., TRUST_ALL_CERTIFICATES or system CA selection)"
        ),
    )
    trusted_certificates_file: str | None = Field(
        default=None,
        description="PEM file containing certificates trusted by the Neo4j driver",
    )

    # HTTP API (``ddigraph serve``, the ``api`` extra)
    api_token: SecretStr | None = Field(
        default=None,
        repr=False,
        description=(
            "Bearer token the HTTP API requires on every endpoint but /health (the read "
            "endpoints answer without it when api_public_reads is on); unset disables /load, "
            "/bootstrap and /jobs"
        ),
    )
    api_max_upload_mb: int = Field(
        default=100,
        gt=0,
        description="Largest file the HTTP API accepts, in megabytes",
    )
    api_public_reads: bool = Field(
        default=False,
        description=(
            "Let the HTTP API's read endpoints answer without the bearer token when one is set"
        ),
    )
    api_rate_limit: int = Field(
        default=60,
        ge=0,
        description="Requests per minute the HTTP API accepts from one client; 0 turns it off",
    )

    @field_validator(
        "encrypted",
        "verify_hostname",
        "trusted_certificates",
        "trusted_certificates_file",
        "api_token",
        mode="before",
    )
    @classmethod
    def _blank_value_is_unset(cls, value: object) -> object:
        """Read a blank TLS value or API token as no value.

        A ``.env`` template line such as ``DDIGRAPH_TRUSTED_CERTIFICATES=``, or
        a compose ``${VAR}`` that is not set, arrives as ``""``. Read as a
        value, it fails every TLS connection and warns on every plain one; a
        blank ``DDIGRAPH_ENCRYPTED`` or ``DDIGRAPH_VERIFY_HOSTNAME`` failed
        validation and stopped every command. A blank ``DDIGRAPH_API_TOKEN``
        would be a token anyone could send.
        A blank environment variable still wins over a ``.env`` value, as any
        environment variable does. ``env_ignore_empty`` is not used because it
        would also turn a blank ``DDIGRAPH_NEO4J_PASSWORD`` into the default
        password.

        Args:
            value: The raw value from the environment, a ``.env`` file or a
                keyword argument.

        Returns:
            None for a blank or whitespace-only string, otherwise ``value``.
        """
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("store_dir")
    @classmethod
    def _store_dir_expands_home(cls, value: Path) -> Path:
        """Expand a leading ``~``, which a ``.env`` file or a quoted value leaves as it is.

        Args:
            value: The folder, from the environment, a ``.env`` file, ``--store``
                or a keyword argument.

        Returns:
            The folder, with ``~`` as the home folder.
        """
        return value.expanduser()

    # Ingestion tuning
    chunk_size: int = Field(
        default=200,
        gt=0,
        description="Nodes per chunk a load reads and writes, one write transaction per chunk",
    )
    memory_limit_mb: int = Field(
        default=256,
        ge=16,
        description="Memory a load may use for sorting, in MB",
    )
    store_dir: Path = Field(
        default=Path("ddigraph-store"),
        description="Folder the store keeps its generations in",
    )
    use_store: bool = Field(
        default=False,
        description=(
            "Write each load through the store: the file becomes its dataset's next generation, "
            "and Neo4j gets the delta from the generation it holds"
        ),
    )
    strict_parsing: bool = Field(
        default=False,
        description=(
            "Raise XML syntax errors instead of attempting recovery, and refuse a file in which "
            "two elements claim one key before anything is written; when false, ingestion logs "
            "recoverable parse issues and keeps the first element with each key"
        ),
    )
    engine: Literal["auto", "lxml", "rust"] = Field(
        default="auto",
        description=(
            "Which code reads a DDI XML file: lxml, the Python frontends; rust, the compiled "
            "engine of ddigraph-core; or auto, rust where it is installed and the file fits "
            "memory_limit_mb, and lxml otherwise or for a file rust refuses (ddigraph.ir.Engine)"
        ),
    )
    xml_huge_tree: bool = Field(
        default=False,
        description=(
            "Lift libxml2's size limits (deep trees, very long text, long names) for files you "
            "trust, and read a file with 100 or more syntax errors, past which the limits cannot "
            "be checked; off by default because the limits stop decompression-bomb style input"
        ),
    )
    dry_run: bool = Field(
        default=False,
        description="Parse and check a load without writing to the graph; useful for validation",
    )
    replace: bool = Field(
        default=False,
        description=(
            "Delete a dataset's nodes and relationships before loading it again (the CLI's "
            "--replace; ddigraph.load reads only its own argument)"
        ),
    )

    # Observability
    log_level: str = Field(default="INFO", description="Python logging level")

    def model_post_init(self, _ctx: object) -> None:
        """Warn about settings that are accepted but no longer have an effect.

        Covers legacy ``NEO4DDI_*`` environment variables and
        ``session_timeout``.
        """
        if self.session_timeout is not None:
            warnings.warn(
                "session_timeout (--session-timeout, DDIGRAPH_SESSION_TIMEOUT) is "
                "deprecated and has no effect; use transaction_timeout instead.",
                DeprecationWarning,
                skip_file_prefixes=_PYDANTIC_DIRS,
            )
        legacy = sorted(name for name in os.environ if name.startswith("NEO4DDI_"))
        if not legacy:
            return
        warnings.warn(
            "``NEO4DDI_*`` environment variables are deprecated and ignored "
            f"as of 0.4.0; rename to ``DDIGRAPH_*``. Affected: {legacy}. "
            "The recognition shim was removed; legacy callers must update.",
            DeprecationWarning,
            skip_file_prefixes=_PYDANTIC_DIRS,
        )


def driver_kwargs(settings: Settings) -> dict[str, Any]:
    """Translate settings into keyword arguments for ``GraphDatabase.driver``.

    Pool and connection timeouts pass straight through. The TLS settings
    need translating, because the driver accepts none of them as written:

    * ``trusted_certificates`` names a policy (see :data:`TRUST_POLICIES`);
      the driver wants a ``neo4j.TrustAll``, ``TrustSystemCAs`` or
      ``TrustCustomCAs`` object.
    * ``trusted_certificates_file`` is not a driver option. It becomes
      ``trusted_certificates=neo4j.TrustCustomCAs(path)``.
    * ``verify_hostname`` is not a driver option either. ``True`` is already
      what the driver does; ``False`` is applied through an
      ``ssl.SSLContext`` that keeps the chosen trust policy.
    * A ``+s`` or ``+ssc`` URI sets TLS itself, and the driver refuses every
      TLS option with it, so they are dropped with a warning.
    * Without ``encrypted=True`` the driver does not use TLS, so the other
      three are dropped with a warning.

    Args:
        settings: The settings to translate. TLS values from the
            environment or a ``.env`` file count as much as explicit ones.

    Returns:
        Keyword arguments to pass after ``uri`` and ``auth``.

    Raises:
        ValueError: If the TLS settings cannot be honoured: an unknown trust
            policy, a policy that contradicts ``trusted_certificates_file``,
            a certificate file that cannot be read, or ``verify_hostname``
            with ``TRUST_ALL_CERTIFICATES``.
    """
    kwargs: dict[str, Any] = {}
    if settings.max_connection_pool_size is not None:
        kwargs["max_connection_pool_size"] = settings.max_connection_pool_size
    if settings.connection_timeout is not None:
        kwargs["connection_timeout"] = settings.connection_timeout
    if settings.max_connection_lifetime is not None:
        kwargs["max_connection_lifetime"] = settings.max_connection_lifetime
    kwargs.update(_tls_kwargs(settings))
    return kwargs


def _tls_kwargs(settings: Settings) -> dict[str, Any]:
    """Return the driver's TLS keyword arguments for ``settings``.

    See :func:`driver_kwargs` for the rules.
    """
    requested = [name for name in _TLS_FIELDS if getattr(settings, name) is not None]
    if not requested:
        return {}

    scheme = settings.neo4j_uri.partition("://")[0].lower()
    if scheme.endswith(("+s", "+ssc")) or scheme == "https":
        _logger.warning(
            "Ignoring %s: a %s:// URI sets TLS itself, and the Neo4j driver refuses "
            "TLS options with it. Use +ssc to accept a self-signed certificate, or a "
            "bolt:// or neo4j:// URI to set these options yourself.",
            ", ".join(requested),
            scheme,
        )
        return {}

    if not settings.encrypted:
        ignored = [name for name in requested if name != "encrypted"]
        if ignored:
            _logger.warning(
                "Ignoring %s: TLS is off. Set encrypted (--encrypted, "
                "DDIGRAPH_ENCRYPTED=true) to use them.",
                ", ".join(ignored),
            )
        return {} if settings.encrypted is None else {"encrypted": False}

    from neo4j import TrustAll

    trust = _trust_store(settings.trusted_certificates, settings.trusted_certificates_file)
    kwargs: dict[str, Any] = {"encrypted": True}
    if settings.verify_hostname is False:
        kwargs["ssl_context"] = _ssl_context_without_hostname_check(trust)
        return kwargs
    if settings.verify_hostname and isinstance(trust, TrustAll):
        raise ValueError(
            "verify_hostname needs certificate checks, which "
            "trusted_certificates=TRUST_ALL_CERTIFICATES turns off; drop one of them."
        )
    if trust is not None:
        kwargs["trusted_certificates"] = trust
    return kwargs


def _trust_store(
    policy: str | None, ca_file: str | None
) -> TrustAll | TrustSystemCAs | TrustCustomCAs | None:
    """Map a trust policy name and certificate file to a driver trust object.

    Args:
        policy: A :data:`TRUST_POLICIES` name, in any case, or None.
        ca_file: Path to a PEM file of trusted CA certificates, or None.

    Returns:
        The trust object, or None when neither setting is given.

    Raises:
        ValueError: If the policy is unknown, contradicts ``ca_file``, or
            needs a file that was not given or cannot be read.
    """
    from neo4j import TrustAll, TrustCustomCAs, TrustSystemCAs

    name = policy.strip().upper() if policy is not None else None
    if name is not None and name not in TRUST_POLICIES:
        raise ValueError(
            f"Unknown trusted_certificates value {policy!r}; use one of "
            f"{', '.join(TRUST_POLICIES)}, or set trusted_certificates_file."
        )
    if ca_file is not None:
        if name not in (None, "TRUST_CUSTOM_CA_SIGNED_CERTIFICATES"):
            raise ValueError(
                f"trusted_certificates={name} contradicts trusted_certificates_file, "
                "which trusts only the CAs in that file; drop one of them."
            )
        path = Path(ca_file).expanduser()
        if not path.is_file():
            raise ValueError(f"trusted_certificates_file is not a readable file: {path}")
        return TrustCustomCAs(str(path))
    if name == "TRUST_CUSTOM_CA_SIGNED_CERTIFICATES":
        raise ValueError(
            "trusted_certificates=TRUST_CUSTOM_CA_SIGNED_CERTIFICATES needs "
            "trusted_certificates_file to name the CA file."
        )
    if name == "TRUST_ALL_CERTIFICATES":
        return TrustAll()
    if name == "TRUST_SYSTEM_CA_SIGNED_CERTIFICATES":
        return TrustSystemCAs()
    return None


def _ssl_context_without_hostname_check(
    trust: TrustAll | TrustSystemCAs | TrustCustomCAs | None,
) -> ssl.SSLContext:
    """Build the context the driver would build, minus the hostname check.

    The driver has no switch for hostname checks alone; an ``ssl_context``
    replaces its own, so this one mirrors it: TLS 1.2 or later, and the
    same certificate checks for the same trust policy.

    Args:
        trust: The trust object from :func:`_trust_store`; None means the
            system CAs, as in the driver.

    Returns:
        A client context that verifies certificates but not hostnames.

    Raises:
        ValueError: If a custom CA file holds no usable certificate.
    """
    import ssl

    from neo4j import TrustAll, TrustCustomCAs

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = False
    if isinstance(trust, TrustAll):
        context.verify_mode = ssl.CERT_NONE
    elif isinstance(trust, TrustCustomCAs):
        for cert in trust.certs:
            try:
                context.load_verify_locations(cert)
            except (OSError, ssl.SSLError) as exc:
                raise ValueError(
                    f"trusted_certificates_file holds no usable certificate: {cert} ({exc})"
                ) from exc
    else:
        context.load_default_certs()
    return context


def resolve_credentials_source(
    env: Mapping[str, str] | None = None, *, cli_overrides: bool = False
) -> str:
    """Describe which source supplied connection credentials.

    Args:
        env: Optional environment mapping; defaults to :data:`os.environ`.
        cli_overrides: True when credentials were provided via CLI flags,
            which take precedence over environment variables.

    Returns:
        A human-readable description of which environment variables supplied
        the connection credentials. Recognises the canonical ``DDIGRAPH_*``
        prefix and the legacy ``NEO4J_*`` industry prefix. When CLI
        arguments supply the credentials, that is surfaced explicitly.
        When the environment holds none of them, the ``.env`` file that
        ``Settings`` reads is looked at too, and named.

    Note:
        The legacy ``NEO4DDI_*`` prefix was retired in 0.4.0. If any
        ``NEO4DDI_*`` variables are still set in the environment they are
        ignored by ``Settings`` and a ``DeprecationWarning`` is emitted.
    """
    env_vars = os.environ if env is None else env
    ddigraph_vars = {"DDIGRAPH_NEO4J_URI", "DDIGRAPH_NEO4J_USER", "DDIGRAPH_NEO4J_PASSWORD"}
    legacy_vars = {"NEO4J_URI", "NEO4J_USER", "NEO4J_USERNAME", "NEO4J_PASSWORD"}

    if cli_overrides:
        return "CLI arguments (--neo4j-*)"

    # The environment wins over .env in Settings, so it is looked at first.
    if any(var in env_vars for var in ddigraph_vars):
        return "DDIGRAPH_* variables"
    if any(var in env_vars for var in legacy_vars):
        return "legacy NEO4J_* variables"
    # The names in the .env file Settings reads, found as Settings finds it.
    dotenv_vars = {name.upper() for name in DotEnvSettingsSource(Settings).env_vars}
    if dotenv_vars & ddigraph_vars:
        return "DDIGRAPH_* variables in .env"
    if dotenv_vars & legacy_vars:
        return "legacy NEO4J_* variables in .env"
    return "defaults (no DDIGRAPH_* or NEO4J_* overrides detected)"


__all__ = ["TRUST_POLICIES", "Settings", "driver_kwargs", "resolve_credentials_source"]
