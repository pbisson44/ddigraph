---
description: >-
  Every ddigraph setting, its environment variable and its default.
---

# Configuration Reference

ddigraph uses [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
for configuration management. Every setting can be provided through environment variables,
a `.env` file, CLI flags, or directly in Python code.

## Configuration Precedence

Settings are resolved in the following order (highest priority first):

1. **CLI flags** -- `--neo4j-uri`, `--chunk-size`, etc.
2. **`--tune KEY=VALUE`, then `--config FILE`** -- any `Settings` field, set by name
3. **Environment variables** -- `DDIGRAPH_NEO4J_URI`, `DDIGRAPH_CHUNK_SIZE`, etc.
4. **`.env` file** -- automatically loaded from the working directory
5. **Defaults** -- built-in defaults defined in the `Settings` class

!!! info "Bare `NEO4J_` names"
    The connection settings also read the bare names that Neo4j Aura `.env` files use:
    `NEO4J_URI`, `NEO4J_USER` or `NEO4J_USERNAME`, `NEO4J_PASSWORD` and `NEO4J_DATABASE`.
    When both forms are set, the `DDIGRAPH_` one wins.

    The old `NEO4DDI_` prefix was removed in 0.4.0 and is ignored. The CLI then falls back
    to the defaults, with no visible warning, so rename those variables to `DDIGRAPH_`.

---

## Connection Settings

| Environment Variable | CLI Flag | Type | Default | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_NEO4J_URI` | `--neo4j-uri` | `str` | `bolt://localhost:7687` | Neo4j Bolt URI |
| `DDIGRAPH_NEO4J_USER` | `--neo4j-user` | `str` | `neo4j` | Neo4j username |
| `DDIGRAPH_NEO4J_PASSWORD` | `--neo4j-password` | `SecretStr` | `password` | Neo4j password |
| `DDIGRAPH_NEO4J_DATABASE` | `--neo4j-database` | `str` | `neo4j` | Target database name |

!!! warning "Password handling"
    `DDIGRAPH_NEO4J_PASSWORD` is stored as a `SecretStr` in pydantic. It will never appear in
    `repr()` output or logs. To retrieve the plain-text value in code, call
    `settings.neo4j_password.get_secret_value()`.

---

## Driver Pooling

These settings control the Neo4j driver connection pool. All are optional; when unset, the
Neo4j driver uses its own defaults.

| Environment Variable | CLI Flag | Type | Default | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_MAX_CONNECTION_POOL_SIZE` | `--max-connection-pool-size` | `int` | driver default | Maximum connections in the pool |
| `DDIGRAPH_CONNECTION_TIMEOUT` | `--connection-timeout` | `float` | driver default | Seconds to wait for a new connection |
| `DDIGRAPH_MAX_CONNECTION_LIFETIME` | `--max-connection-lifetime` | `float` | driver default | Seconds before recycling a pooled connection |
| `DDIGRAPH_SESSION_TIMEOUT` | `--session-timeout` | `float` | `None` | Deprecated, no effect (use `--transaction-timeout`) |
| `DDIGRAPH_TRANSACTION_TIMEOUT` | `--transaction-timeout` | `float` | server default | Server-side timeout in seconds for each statement of `ddigraph bootstrap`. A load's transactions use the server's `db.transaction.timeout` |

---

## TLS Options

| Environment Variable | CLI Flag | Type | Default | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_ENCRYPTED` | `--encrypted` / `--no-encrypted` | `bool` | `None` | Turn TLS on for a `bolt://` or `neo4j://` URI |
| `DDIGRAPH_VERIFY_HOSTNAME` | `--verify-hostname` / `--no-verify-hostname` | `bool` | `None` | Check the server hostname in its certificate (`false` skips the check) |
| `DDIGRAPH_TRUSTED_CERTIFICATES` | `--trusted-certificates` | `str` | `None` | Trust policy: `TRUST_SYSTEM_CA_SIGNED_CERTIFICATES`, `TRUST_ALL_CERTIFICATES` or `TRUST_CUSTOM_CA_SIGNED_CERTIFICATES` |
| `DDIGRAPH_TRUSTED_CERTIFICATES_FILE` | `--trusted-certificates-file` | `str` | `None` | PEM file of CA certificates to trust |

`None` means the driver default: no TLS on a `bolt://` or `neo4j://` URI. The last three
settings need `DDIGRAPH_ENCRYPTED=true`. Without it, ddigraph ignores them and logs a
warning. A bad value stops the command before it connects, with a message that starts
`TLS settings:`. From Python, `driver_kwargs()` and `ddigraph.load()` raise `ValueError`
instead.

!!! tip "Neo4j Aura (cloud)"
    For Neo4j Aura, use the `neo4j+s://` URI scheme. It turns TLS on and trusts the
    system CAs:

    ```bash
    export DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
    ```

    Do not pass `--encrypted` or `--trusted-certificates` with a `+s` or `+ssc` URI. The
    scheme sets TLS, and the Neo4j driver refuses those options with it. ddigraph drops
    them and logs a warning.

### Self-Signed Certificates

Keep a `bolt://` or `neo4j://` URI, turn TLS on, and give the CA file that signed the
server certificate. For a self-signed certificate, that file is the certificate itself:

```bash
DDIGRAPH_NEO4J_URI=bolt://neo4j.internal:7687 \
DDIGRAPH_ENCRYPTED=true \
DDIGRAPH_TRUSTED_CERTIFICATES_FILE=/etc/ssl/certs/private-ca.pem \
  ddigraph load /path/to/data.xml --dataset-id demo
```

For a quick test, a `neo4j+ssc://` URI accepts any certificate with no other setting. It
checks nothing, so keep it off untrusted networks.

---

## Ingestion Tuning

| Environment Variable | CLI Flag | Type | Default | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_CHUNK_SIZE` | `--chunk-size` | `int` | `200` | Nodes per chunk; a load writes each chunk in one transaction |
| `DDIGRAPH_MEMORY_LIMIT_MB` | `--memory-limit` | `int` | `256` | Memory a load, export, preview or `store add` may use for sorting, in MB; at least 16. Each sort keeps 16 MB or half of it, whichever is less, and writes the rest to temporary files. See [Large files](../advanced/bulk-import.md#large-files) |
| `DDIGRAPH_ENGINE` | `--engine` | `str` | `auto` | Which code reads a DDI XML file in a load, export, preview or `store add`: `auto` (the Rust engine of `ddigraph-core` where it is installed and the file fits the memory limit, lxml otherwise), `lxml` or `rust`. See [The Rust engine](../advanced/rust-engine.md#which-engine-reads-a-file) |
| `DDIGRAPH_STORE_DIR` | `--store DIR` | `path` | `ddigraph-store` | The folder the store keeps its generations in. See [The Store](../user-guide/store.md) |
| `DDIGRAPH_USE_STORE` | `load --store` | `bool` | `false` | Load through the store: the file becomes its dataset's next generation, and Neo4j gets only the delta from the generation it holds. See [Loading Neo4j through the store](../user-guide/store.md#loading-neo4j-through-the-store) |
| `DDIGRAPH_STRICT_PARSING` | `--strict-parsing` / `--no-strict-parsing` | `bool` | `false` | Raise on XML syntax errors instead of recovering, and refuse a file in which two elements claim one key, before anything is written. See [Node identity](../user-guide/identity.md#conflicts-and-strict-parsing) |
| `DDIGRAPH_XML_HUGE_TREE` | none (`--tune xml_huge_tree=true`) | `bool` | `false` | Raise the XML parser's size limits, for files you trust. See [Very large XML files](#very-large-xml-files) |
| `DDIGRAPH_DRY_RUN` | `--dry-run` / `--validate-only` | `bool` | `false` | Parse and count without writing; never connects to Neo4j |
| `DDIGRAPH_REPLACE` | `--replace` / `--no-replace` | `bool` | `false` | Purge the dataset first, for every format. A node that another dataset also holds is kept. `ddigraph load` reads it; `ddigraph.load()` reads only its `replace` argument. See [Replacing a file](../user-guide/fragments.md#replacing-a-file) |

`--resolve` (`resolve=` in Python) is a load option, not a setting: it has no
environment variable. See [Node identity](../user-guide/identity.md#references-and-versions).

!!! info "Removed in 0.6.0"
    The 0.5 settings for the write queue, writer concurrency, batch metrics, write
    retries and the metrics namespace are gone, with their `DDIGRAPH_*` variables and
    flags. Only the old writers read them. `--tune` and `--config` refuse them as unknown,
    and the environment variables are ignored. [Upgrading to 0.6](../project/upgrading.md#settings)
    lists each one.

!!! note "Boolean environment variables"
    Boolean settings accept truthy/falsy strings: `true`/`false`, `1`/`0`, `yes`/`no`.

!!! warning "Dry-run mode"
    With `DDIGRAPH_DRY_RUN=true`, the purge that `--replace` asks for does not happen, so
    no data is modified.

### Very large XML files

ddigraph reads XML with lxml, which uses libxml2. libxml2 has safety limits. With the
libxml2 that lxml ships today, a document may nest elements at most 256 levels deep, one
text node may hold at most 10 MB, and a name may be at most 50,000 characters long. A file
past a limit fails with an error such as `Excessive depth in document: 256`,
`Text node too long` or `Name too long`.

`DDIGRAPH_XML_HUGE_TREE=true` raises these limits. Nesting may then go 2048 levels deep,
and one text node may hold up to about 1 GB. On Windows, the lxml wheel bundles an older
libxml2 (2.11) that sets no depth limit at all when the setting is on.

The setting is off by default because the limits are a defence. A small file, or a small
upload, can describe a tree so deep or so large that parsing it uses up the memory or the
time of the machine. This is how decompression-bomb style input works, and the limits stop
it early.

Turn it on only when both of these hold:

- A file you trust fails with one of the errors above.
- Nobody else can send files to the process that reads it.

The setting reaches every command that reads DDI XML: `ddigraph load` (Codebook, DDI-L and
DDI-CDI), `ddigraph detect`, `ddigraph validate` (the XSD check and `--shapes`),
`ddigraph preview` and `ddigraph export`. Set it in the environment, or for one load with
`--tune xml_huge_tree=true`. In Python, pass `huge_tree=True` to these functions instead:
`ddigraph.detect`, `ddigraph.preview`, `ddigraph.export`,
`ddigraph.iter_graph`, `validate` and `validate_shapes` in `ddigraph.validation`, and
the converters in `ddigraph.backends`: `to_networkx`, `to_dataframes` and `write_gremlin`.
`ddigraph.load` reads the setting itself.

`ddigraph serve` reads it from the environment like the other settings. There it reaches
`/load`, `/detect`, `/validate`, `/preview` and `/export`. Keep it off on a server that takes
uploads from other people.

A file past a limit fails with `XMLLimitError`, a `ValueError` whose message names the
setting. When the setting is already on, the message says so, since nothing more can be
lifted. The setting never allows a file whose entities expand far beyond its own size.
A load that fails at a limit stops part-way through the file, so what it read before that
point may already be written. A `--replace` load reads the whole file before its purge, so it
fails before it purges anything.

This holds while the parser recovers from syntax errors too, with one catch. libxml2
reports only the first 100 errors of a file. Past them, it can go over a limit without a
report: it may keep a value that is too long, or drop one. So a file with 100 or more
syntax errors fails with `XMLLimitError` as well, even if it hit no limit. ddigraph counts
the errors as it reads, so what it read before the count reached 100 may already have been
written. Fix the errors, or turn the setting on if you trust the file. With the setting on, such a file is read,
and ddigraph logs a warning that parts of the file may be missing.

---

## Retries

A load writes each chunk in one managed write transaction. The Neo4j driver
retries it on transient errors, with its own back-off. There is no ddigraph
setting for it.

---

## Logging and Observability

| Environment Variable | CLI Flag | Type | Default | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_LOG_LEVEL` | `--log-level` | `str` | `INFO` | Python logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |

A load logs one summary record, `Loaded FILE into dataset X: N nodes (S stubs), R
relationships`, with `dataset_id`, `flavor`, `dry_run` and `duration_s` fields. The counts
are also in the `LoadResult` that `ddigraph.load()` returns.

---

## HTTP API

`ddigraph serve` reads these four settings. They have no CLI flag, so set
them in the environment or a `.env` file. See [HTTP API](../user-guide/http-api.md).

| Environment Variable | CLI Flag | Type | Default | Description |
| --- | --- | --- | --- | --- |
| `DDIGRAPH_API_TOKEN` | none | `SecretStr` | `None` | Bearer token. Once set, every endpoint but `/health` needs it. Unset or blank turns `/load`, `/bootstrap` and `/jobs` off (403) |
| `DDIGRAPH_API_PUBLIC_READS` | none | `bool` | `false` | With a token set, let `/detect`, `/preview`, `/validate` and `/export` answer without it, and the `/docs`, `/redoc` and `/openapi.json` pages too |
| `DDIGRAPH_API_RATE_LIMIT` | none | `int` | `60` | Requests a minute the API accepts from one client, by the IP address it connects from (`ddigraph serve` ignores `X-Forwarded-For`). `/health` does not count. Over the limit gets 429. `0` turns the limit off |
| `DDIGRAPH_API_MAX_UPLOAD_MB` | none | `int` | `100` | Largest file the API accepts, in megabytes. Must be above 0 |

The token is a `SecretStr`, like the Neo4j password, so `repr()` does not
show it.

---

## `.env` File Support

pydantic-settings automatically loads a `.env` file from the current working directory. Each
line is `KEY=value`; blank lines and `#` comments are ignored. Create a `.env` file to avoid
exporting variables in every shell session:

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=my-secret-password
DDIGRAPH_NEO4J_DATABASE=neo4j
DDIGRAPH_CHUNK_SIZE=500
DDIGRAPH_LOG_LEVEL=DEBUG
```

!!! warning "Security"
    Never commit `.env` files containing passwords to version control. Add `.env` to your
    `.gitignore` file.

---

## Using the Settings Class in Python

The `Settings` class can be used directly in Python code for programmatic configuration:

```python
from ddigraph.config import Settings

# Load from environment / .env file (default behavior)
settings = Settings()

# Override specific values
settings = Settings(
    neo4j_uri="bolt://production:7687",
    neo4j_password="prod-password",
    chunk_size=1000,
    strict_parsing=True,
)

# Access values
print(settings.neo4j_uri)  # "bolt://production:7687"
print(settings.neo4j_password.get_secret_value())  # "prod-password"
print(settings.chunk_size)  # 1000
```

### Passing Settings to a Load

```python
from neo4j import GraphDatabase

import ddigraph
from ddigraph.config import Settings, driver_kwargs
from ddigraph.lens.neo4j import Neo4jLens

settings = Settings(chunk_size=500)

# Every flavor: DDI Codebook, DDI-L FragmentInstance and DDI-CDI
result = ddigraph.load("survey.xml", dataset_id="my-survey", settings=settings)

# Or build the driver yourself, for the Neo4j lens
driver = GraphDatabase.driver(
    settings.neo4j_uri,
    auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
    # Pool, timeout and TLS settings, in the form the driver accepts
    **driver_kwargs(settings),
)
lens = Neo4jLens(driver, database=settings.neo4j_database)
```

### Checking Credential Sources

```python
from ddigraph.config import resolve_credentials_source

# Determine where connection credentials came from
source = resolve_credentials_source()
print(source)
# Possible outputs:
#   "CLI arguments (--neo4j-*)"  (only with cli_overrides=True)
#   "DDIGRAPH_* variables"
#   "legacy NEO4J_* variables"
#   "defaults (no DDIGRAPH_* or NEO4J_* overrides detected)"
```

---

## Complete Example Configurations

### Local Development

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=password
DDIGRAPH_LOG_LEVEL=DEBUG
```

### High-Throughput Production

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://neo4j-cluster:7687
DDIGRAPH_NEO4J_USER=ingestion_user
DDIGRAPH_NEO4J_PASSWORD=strong-password
DDIGRAPH_CHUNK_SIZE=1000
DDIGRAPH_MAX_CONNECTION_POOL_SIZE=10
DDIGRAPH_TRANSACTION_TIMEOUT=60
DDIGRAPH_LOG_LEVEL=INFO
```

### Neo4j Aura (Cloud)

```bash title=".env"
DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=aura-password
DDIGRAPH_CHUNK_SIZE=200
DDIGRAPH_CONNECTION_TIMEOUT=10
```

### Memory-Constrained Environment

```bash title=".env"
DDIGRAPH_NEO4J_URI=bolt://localhost:7687
DDIGRAPH_NEO4J_USER=neo4j
DDIGRAPH_NEO4J_PASSWORD=password
DDIGRAPH_CHUNK_SIZE=50
DDIGRAPH_MEMORY_LIMIT_MB=32
```

### CI/CD Pipeline

```bash
# Pass everything via environment variables (no .env file)
DDIGRAPH_NEO4J_URI=bolt://ci-neo4j:7687 \
DDIGRAPH_NEO4J_PASSWORD="${NEO4J_CI_PASSWORD}" \
DDIGRAPH_DRY_RUN=true \
  ddigraph load /data/survey.xml --dataset-id ci-test --json
```

---

## All Settings at a Glance

| Setting | Env Variable | CLI Flag | Default |
| --- | --- | --- | --- |
| Neo4j URI | `DDIGRAPH_NEO4J_URI` | `--neo4j-uri` | `bolt://localhost:7687` |
| Neo4j user | `DDIGRAPH_NEO4J_USER` | `--neo4j-user` | `neo4j` |
| Neo4j password | `DDIGRAPH_NEO4J_PASSWORD` | `--neo4j-password` | `password` |
| Neo4j database | `DDIGRAPH_NEO4J_DATABASE` | `--neo4j-database` | `neo4j` |
| Pool size | `DDIGRAPH_MAX_CONNECTION_POOL_SIZE` | `--max-connection-pool-size` | driver default |
| Connect timeout | `DDIGRAPH_CONNECTION_TIMEOUT` | `--connection-timeout` | driver default |
| Connection lifetime | `DDIGRAPH_MAX_CONNECTION_LIFETIME` | `--max-connection-lifetime` | driver default |
| Session timeout (deprecated, no effect) | `DDIGRAPH_SESSION_TIMEOUT` | `--session-timeout` | `None` |
| Transaction timeout (bootstrap) | `DDIGRAPH_TRANSACTION_TIMEOUT` | `--transaction-timeout` | server default |
| Encrypted | `DDIGRAPH_ENCRYPTED` | `--encrypted` | `None` |
| Verify hostname | `DDIGRAPH_VERIFY_HOSTNAME` | `--verify-hostname` | `None` |
| Trusted certs | `DDIGRAPH_TRUSTED_CERTIFICATES` | `--trusted-certificates` | `None` |
| Trusted certs file | `DDIGRAPH_TRUSTED_CERTIFICATES_FILE` | `--trusted-certificates-file` | `None` |
| Chunk size | `DDIGRAPH_CHUNK_SIZE` | `--chunk-size` | `200` |
| Memory limit (MB) | `DDIGRAPH_MEMORY_LIMIT_MB` | `--memory-limit` | `256` |
| Engine | `DDIGRAPH_ENGINE` | `--engine` | `auto` |
| Store folder | `DDIGRAPH_STORE_DIR` | `--store DIR` | `ddigraph-store` |
| Load through the store | `DDIGRAPH_USE_STORE` | `load --store` | `false` |
| Strict parsing | `DDIGRAPH_STRICT_PARSING` | `--strict-parsing` | `false` |
| XML huge tree | `DDIGRAPH_XML_HUGE_TREE` | none | `false` |
| Dry run | `DDIGRAPH_DRY_RUN` | `--dry-run` | `false` |
| Replace | `DDIGRAPH_REPLACE` | `--replace` | `false` |
| Log level | `DDIGRAPH_LOG_LEVEL` | `--log-level` | `INFO` |
| API token | `DDIGRAPH_API_TOKEN` | none | `None` |
| API public reads | `DDIGRAPH_API_PUBLIC_READS` | none | `false` |
| API rate limit (requests a minute) | `DDIGRAPH_API_RATE_LIMIT` | none | `60` |
| API upload limit (MB) | `DDIGRAPH_API_MAX_UPLOAD_MB` | none | `100` |

---

See [CLI Reference](cli.md) for command-specific options and [Performance Tuning](../advanced/tuning.md) for
recommendations on choosing optimal values.
