#!/usr/bin/env bash
# Load the test fixtures into a real Neo4j and check what the loads wrote.
#
# - Bootstraps the schema (dropping any legacy constraints and indexes), then
#   loads the Codebook, DDI-L and CDI fixtures, and an RDF export.
# - Fails if a relationship that ddigraph.ir.parse plans for a file is not
#   in the database after the load. The relationships are counted in the
#   database, not from the stream the load wrote.
# - Fails if a DDI-L --replace deletes nodes of a Codebook dataset.
#
# CI runs it in the docs-cypher job against a neo4j:5 service. To run it
# yourself, point it at a Neo4j you can wipe, with ddigraph installed:
#
#   DDIGRAPH_NEO4J_URI=bolt://localhost:7687 DDIGRAPH_NEO4J_USER=neo4j \
#   DDIGRAPH_NEO4J_PASSWORD=password scripts/live_smoke.sh
#
# Needs ddigraph (with the rdf extra) on PATH. It writes the datasets demo,
# reuse, frag, cdi and rdf_demo, and drops every constraint and index whose
# name does not start with ddigraph_.
set -euo pipefail

: "${DDIGRAPH_NEO4J_URI:?set DDIGRAPH_NEO4J_URI to the Neo4j to load into}"
: "${DDIGRAPH_NEO4J_USER:?set DDIGRAPH_NEO4J_USER}"
: "${DDIGRAPH_NEO4J_PASSWORD:?set DDIGRAPH_NEO4J_PASSWORD}"
export DDIGRAPH_NEO4J_URI DDIGRAPH_NEO4J_USER DDIGRAPH_NEO4J_PASSWORD

cd "$(dirname "$0")/.."
python="${PYTHON:-python}"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT

# check_edges FILE DATASET [SOURCE]: every relationship ddigraph.ir.parse
# plans for SOURCE (default FILE) as DATASET must be in the database.
check_edges() {
  "$python" - "$@" <<'PY'
import os
import sys

from neo4j import GraphDatabase

from ddigraph import ir

file, dataset = sys.argv[1], sys.argv[2]
source = sys.argv[3] if len(sys.argv) > 3 else file
planned = {
    (rel.start, rel.type, rel.end, -1 if rel.ordinal is None else rel.ordinal)
    for chunk in ir.parse(source, dataset_id=dataset)
    for rel in chunk.relationships
}
rows = [dict(zip(("start", "type", "end", "ordinal"), edge, strict=True)) for edge in planned]
query = (
    "UNWIND $rows AS row\n"
    "MATCH (s:DDINode {key: row.start})-[r]->(e:DDINode {key: row.end})\n"
    "WHERE type(r) = row.type AND coalesce(r.ordinal, -1) = row.ordinal\n"
    "RETURN count(DISTINCT row) AS found"
)
env = os.environ
auth = (env["DDIGRAPH_NEO4J_USER"], env["DDIGRAPH_NEO4J_PASSWORD"])
with GraphDatabase.driver(env["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
    found = driver.execute_query(query, rows=rows).records[0]["found"]
print(f"{file}: {found} of {len(planned)} planned relationships are in the database")
if found != len(planned):
    print(f"::error file={file}::{found} of {len(planned)} planned relationships written")
    sys.exit(1)
PY
}

# Prints how many Variable nodes the Codebook dataset 'demo' holds.
demo_variables() {
  "$python" - <<'PY'
import os

from neo4j import GraphDatabase

env = os.environ
auth = (env["DDIGRAPH_NEO4J_USER"], env["DDIGRAPH_NEO4J_PASSWORD"])
with GraphDatabase.driver(env["DDIGRAPH_NEO4J_URI"], auth=auth) as driver:
    query = "MATCH (v:Variable)-[:IN_DATASET]->(:Dataset {dataset_id: 'demo'}) RETURN count(v)"
    print(driver.execute_query(query).records[0][0])
PY
}

ddigraph bootstrap --drop-legacy --dry-run
ddigraph bootstrap --drop-legacy --transaction-timeout 60
# A second run changes nothing.
ddigraph bootstrap

ddigraph load tests/fixtures/codebook_sample.xml --dataset-id demo
ddigraph load tests/fixtures/codebook_sample.xml --dataset-id demo --replace
check_edges tests/fixtures/codebook_sample.xml demo
ddigraph load tests/fixtures/reusable_fragments.xml --dataset-id reuse
check_edges tests/fixtures/reusable_fragments.xml reuse

# A DDI-L --replace deletes only its own --dataset-id.
before=$(demo_variables)
ddigraph load tests/fixtures/fragment_instance.xml --dataset-id frag
ddigraph load tests/fixtures/fragment_instance.xml --dataset-id frag --replace
check_edges tests/fixtures/fragment_instance.xml frag
after=$(demo_variables)
echo "Codebook dataset demo: $after of $before Variable nodes kept"
if ((before == 0 || after != before)); then
  echo "::error file=tests/fixtures/fragment_instance.xml::a DDI-L --replace deleted Codebook nodes"
  exit 1
fi

for fixture in cdi_sample cdi_inherited_endpoints cdi_valid_minimal; do
  ddigraph load "tests/fixtures/$fixture.xml" --dataset-id cdi --replace
  check_edges "tests/fixtures/$fixture.xml" cdi
done

# An RDF export loads into the dataset it names.
ddigraph export tests/fixtures/codebook_sample.xml --dataset-id rdf_demo -o "$scratch/demo.ttl"
ddigraph load "$scratch/demo.ttl" --replace
check_edges "$scratch/demo.ttl" rdf_demo tests/fixtures/codebook_sample.xml

echo "Live smoke test passed."
