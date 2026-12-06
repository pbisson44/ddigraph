# Performance Tuning

A load has few settings to tune, because every flavor goes through one path. ddigraph reads the
file as a stream of chunks, and the Neo4j lens writes each chunk in one transaction. This page
covers the settings that change how that runs.

## Quick Reference

| Setting | Default | What it sets |
| ----------- | --------- | -------------- |
| `chunk_size` | 200 | Nodes per chunk; each chunk is one write transaction |
| `memory_limit_mb` | 256 | Memory the parse may use for sorting; see [Large files](bulk-import.md#large-files) |
| `max_connection_pool_size` | driver default | Connections the driver keeps open |
| `connection_timeout` | driver default | Seconds to wait for a new connection |
| `max_connection_lifetime` | driver default | Seconds before a pooled connection is recycled |
| `transaction_timeout` | server default | Seconds each `ddigraph bootstrap` statement may run |
| `xml_huge_tree` | `false` | Lift libxml2's size limits, for files you trust |

Each one is a `DDIGRAPH_*` variable, a `--tune key=value` pair, or a key in a `--config` file.
Most also have a flag of their own, such as `--chunk-size`.

!!! note "Settings removed in 0.6.0"
    0.6.0 removed the queue, concurrency, retry and batch metrics settings of the old writers,
    with their variables and flags. `--tune` and `--config` now refuse them as unknown, so drop
    them from your scripts and `.env` files. The [changelog](../project/changelog.md) lists each
    one, under "Upgrading to 0.6.0".

## Chunk Size (`DDIGRAPH_CHUNK_SIZE`)

The chunk size is the number of nodes a load reads before it writes. In every DDI XML flavor, a
chunk also ends when it holds that many relationships. Each chunk is one managed write
transaction, with its nodes, their dataset edges and its relationships. An RDF load does not
use the chunk size: it reads the whole file, then writes 200 nodes per transaction.

```bash
# Larger chunks: fewer transactions, more memory per transaction
export DDIGRAPH_CHUNK_SIZE=1000

# Smaller chunks: less memory, more round trips
ddigraph load questionnaire.xml --chunk-size 100
```

The chunk size does not change the graph. Every relationship comes after both of its ends, so a
chunk never needs a node from a later one. A load at chunk size 5 writes the same graph as one
at 5,000.

**Recommendation**: keep the default of 200 unless a load is slow or runs out of memory. Try 500
to 1,000 for large files on a local server, and 100 or less when memory is tight.

## Retries

The Neo4j driver retries a chunk's transaction on a transient error, such as a lost leader in a
cluster or a deadlock. A chunk that still fails stops the load. The chunks before it stay
written, so run the load again with `--replace` to start that dataset clean.

## Driver Pooling

### Connection Pool Size

A load writes its chunks one after another, through one session, so it needs only a few
connections. Raise the pool size when your own code shares the driver:

```bash
export DDIGRAPH_MAX_CONNECTION_POOL_SIZE=10
```

### Timeouts

| Setting | Purpose | Recommendation |
| --------- | --------- | ---------------- |
| `connection_timeout` | Time to establish connection | 5-30s |
| `max_connection_lifetime` | Recycle idle connections | 300-3600s |
| `transaction_timeout` | Server-side limit per bootstrap statement | 30-120s |

```bash
# Fast failure on connection issues
export DDIGRAPH_CONNECTION_TIMEOUT=5

# Allow a long index build during bootstrap
export DDIGRAPH_TRANSACTION_TIMEOUT=60
```

`--transaction-timeout` applies to `ddigraph bootstrap` only, where each schema statement is one
transaction. A load's transactions use the server's `db.transaction.timeout`. If a chunk runs
into it, lower the chunk size or raise that setting on the server.

## Dry Run and Replace

### Validation Mode

Read and check the file, and count what a load would write, without writing:

```bash
# Validate before production ingestion
ddigraph load file.xml --dataset-id demo --dry-run

# Or via environment
DDIGRAPH_DRY_RUN=true ddigraph load file.xml --dataset-id demo
```

A dry run of a file on its own needs no database: every edge ends at a node of the same file.

### Replace Mode

`--replace` deletes the `--dataset-id` dataset before the load, for every format: Codebook,
DDI-L, DDI-CDI and RDF. The dataset ID defaults to the file name without its extension. A node
that another dataset also holds is kept for it. The purge deletes in batches, so a large dataset
does not need one huge transaction.

The load reads the whole file once before it purges anything. So a file that ddigraph refuses,
such as a `<DDIInstance>` or one past a size limit, stops the command before the purge, and
leaves the database as it was. `--strict-parsing` and `--resolve fail` read the file first the
same way, with or without `--replace`.

```bash
# Re-ingest a dataset from scratch
ddigraph load file.xml --dataset-id demo --replace

# Replace is skipped during dry-run
ddigraph load file.xml --dataset-id demo --dry-run --replace  # No purge occurs
```

## Monitoring

`ddigraph load --json` prints the whole result, including `duration_s`. The log has one record
per load:

```text
Loaded FILE into dataset X: N nodes (S stubs), R relationships
```

It carries `dataset_id`, `flavor`, `dry_run` and `duration_s` as fields, which a JSON log handler
can pass on to your observability system. Run with `--log-level DEBUG` to see more.

## Worked Examples

### Large File on a Local Server

```bash
export DDIGRAPH_NEO4J_URI=bolt://localhost:7687
export DDIGRAPH_CHUNK_SIZE=1000
ddigraph bootstrap
ddigraph load large_codebook.xml --dataset-id survey2024 --json
```

### AuraDB Cloud Instance

```bash
# The +s scheme turns TLS on; do not set DDIGRAPH_ENCRYPTED with it
export DDIGRAPH_NEO4J_URI=neo4j+s://xxxx.databases.neo4j.io
export DDIGRAPH_CONNECTION_TIMEOUT=10
export DDIGRAPH_CHUNK_SIZE=200  # Smaller chunks for cloud latency
ddigraph bootstrap
ddigraph load file.xml --dataset-id demo
```

### Memory-Constrained Environment

```bash
export DDIGRAPH_CHUNK_SIZE=50
ddigraph load file.xml --dataset-id demo
```

## Troubleshooting

### Slow Ingestion

1. Run `ddigraph bootstrap` first. Without the key constraint, every write scans the database.
2. Increase `chunk_size` to reduce transaction overhead.
3. Check Neo4j server resources.

### Memory Issues

1. Decrease `chunk_size` to reduce in-flight data.
2. A DDI-L or DDI-CDI file holds its references until it has been read whole, so its memory
   grows with the number of objects and references, not the chunk size.

### Connection Errors

1. Increase `connection_timeout` for slow networks.
2. Verify TLS settings for cloud instances.

### Transaction Timeouts

1. Decrease `chunk_size` to reduce per-transaction work.
2. Raise `db.transaction.timeout` on the server.

See [Architecture](../user-guide/architecture.md) for design context and [CLI Reference](../reference/cli.md) for all options.
