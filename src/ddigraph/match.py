"""Candidate links between two datasets, scored by Splink on DuckDB (the ``match`` extra).

:func:`candidates` compares the nodes of one label in the HEADs of two
datasets of a :class:`~ddigraph.store.Store`, such as the variables of two
waves of a survey, and returns the pairs that may describe the same thing,
each with a score: Splink's match probability, from 0 to 1.

A candidate is never a fact. It merges nothing and changes no node: the
graph stays as the DDI files say. :func:`write_candidates` writes candidates
to Neo4j as ``CANDIDATE_SAME_AS {score, model, generation, datasets}``
edges, a type the mapping spec does not have, so a lens's read never returns
them and a repair never touches them.

The model is fixed, so two runs with the same seed give the same output,
byte for byte:

* Each node is its ``name`` and the text of its ``label``, trimmed, with runs
  of white space made one space, and in lower case. A stub, which a dataset
  only refers to, is left out, and so is a pair of one node with itself,
  which a node both datasets hold would make.
* Splink compares only the pairs whose names share their first three
  characters, or whose labels share their first five (the blocking rules).
  When these rules give more than :data:`MAX_COMPARISONS` pairs, which
  Splink would need more than about 1.4 GB of memory to score,
  :func:`candidates` refuses to run. Each candidate kept takes about half a
  kilobyte more, so a threshold of 0, which keeps every pair compared, needs
  about half a gigabyte per million pairs.
* Each of the two fields has four levels: equal, a Jaro-Winkler similarity
  of 0.9 or more, of 0.7 or more, and the rest; a missing value is a level
  of its own, which counts for nothing.
* The share of true matches at each level (the m probabilities) is fixed:
  :data:`NAME_M` and :data:`LABEL_M`. The share of other pairs at each level
  (the u probabilities) is learnt from the data, by Splink's random sampling
  with the seed. A level the sample never meets keeps Splink's default.
* The chance that two nodes match before they are compared is one in the
  size of the larger side, at least two: each node is taken to have one
  match on the other side.
* DuckDB runs on one thread, so its sums always add in the same order.

A candidate's ``model`` names Splink's version and a hash of the settings
and the seed, and its ``generation`` the two HEADs it was computed from.
Splink and DuckDB come with the ``match`` extra and are imported only when
:func:`candidates` runs.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections import Counter
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import msgspec

from ddigraph.ir.model import Text
from ddigraph.schema._generated.model import LABELS
from ddigraph.store import Store

if TYPE_CHECKING:
    from neo4j import Driver, ManagedTransaction

#: The label :func:`candidates` compares by default.
LABEL = "Variable"

#: The seed of Splink's random sampling by default.
SEED = 42

#: The lowest score a candidate has by default.
THRESHOLD = 0.5

#: The m probabilities of the name's levels: equal, Jaro-Winkler 0.9 or more, 0.7 or more, rest.
NAME_M = (0.7, 0.15, 0.1, 0.05)

#: The m probabilities of the label's levels, as :data:`NAME_M`.
LABEL_M = (0.6, 0.2, 0.15, 0.05)

#: The most pairs the blocking rules may give: Splink scores ten million in about 1.4 GB.
MAX_COMPARISONS = 10_000_000

#: The edges :func:`write_candidates` removes, or the candidates it writes, per transaction.
BATCH = 10_000

#: The Jaro-Winkler similarities of the levels between equal and the rest.
_SIMILARITIES = (0.9, 0.7)

#: The blocking rules: a pair is compared when the first characters of a field are equal.
_BLOCKS = (("name", 3), ("label", 5))

#: The pairs Splink's random sampling takes at most to learn the u probabilities.
_MAX_PAIRS = 5_000_000

#: Splink makes the input table whose name sorts first the left one.
_TABLES = ("ddigraph_left", "ddigraph_right")

# Replace the candidates of an earlier run: the edges between nodes of the label that a run of
# the same two datasets, in the same order, wrote.
_DROP_CANDIDATES = (
    "MATCH (a:DDINode)-[c:CANDIDATE_SAME_AS]->(:DDINode)\n"
    "WHERE c.datasets = [$left, $right] AND $label IN labels(a)\n"
    "WITH c LIMIT $batch\n"
    "DELETE c\n"
    "RETURN count(c) AS removed"
)
_WRITE_CANDIDATES = (
    "UNWIND $rows AS row\n"
    "MATCH (a:DDINode {key: row.start})\n"
    "MATCH (b:DDINode {key: row.end})\n"
    "CREATE (a)-[:CANDIDATE_SAME_AS {score: row.score, model: row.model,\n"
    "  generation: row.generation, datasets: [$left, $right]}]->(b)\n"
    "RETURN count(*) AS written"
)


class Candidate(msgspec.Struct, frozen=True):
    """Two nodes that may describe the same thing; never a fact.

    Attributes:
        start: The key of the node in the left dataset.
        end: The key of the node in the right dataset.
        score: Splink's match probability, from 0 to 1.
        model: Splink's version and a hash of the settings and the seed.
        generation: The HEADs of the left and right datasets it was computed from.
    """

    start: str
    end: str
    score: float
    model: str
    generation: tuple[int, int]


def candidates(
    store: Store,
    left: str,
    right: str,
    *,
    label: str = LABEL,
    seed: int = SEED,
    threshold: float = THRESHOLD,
) -> list[Candidate]:
    """Score the pairs of nodes of one label in two datasets' HEADs.

    Args:
        store: The store.
        left: One dataset.
        right: Another dataset.
        label: The type label of the nodes to compare.
        seed: The seed of Splink's random sampling.
        threshold: The lowest score to keep, from 0 to less than 1.

    Returns:
        The candidates, sorted by ``start`` then ``end``.

    Raises:
        ValueError: If the two datasets are one, the threshold is out of
            range, the spec has no such label, the store has no HEAD of
            either dataset or is damaged, or the blocking rules give more
            than :data:`MAX_COMPARISONS` pairs.
        ImportError: If Splink or DuckDB is not installed.
    """
    if left == right:
        raise ValueError(f"Compare two datasets, not {left!r} with itself")
    if not 0 <= threshold < 1:
        raise ValueError(f"The threshold is from 0 to less than 1, not {threshold}")
    if not any(label in labels for labels in LABELS.values()):
        raise ValueError(f"The spec has no label {label!r}")
    heads = (store.manifest(left).number, store.manifest(right).number)
    try:
        import duckdb
        import pyarrow as pa
        import splink
        import splink.comparison_library as cl
        from splink import DuckDBAPI, Linker, SettingsCreator, block_on
    except ImportError as exc:
        raise ImportError('Candidate matching needs Splink: pip install "ddigraph[match]"') from exc

    sides = [_records(store, left, heads[0], label), _records(store, right, heads[1], label)]
    if not all(sides):
        return []
    count = _comparisons(sides)
    if count > MAX_COMPARISONS:
        raise ValueError(
            f"The blocking rules would compare {count:,} pairs, more than {MAX_COMPARISONS:,}: "
            "too many names share their first 3 characters, or labels their first 5"
        )
    settings = SettingsCreator(
        link_type="link_only",
        comparisons=[
            cl.JaroWinklerAtThresholds("name", list(_SIMILARITIES)).configure(
                m_probabilities=list(NAME_M)
            ),
            cl.JaroWinklerAtThresholds("label", list(_SIMILARITIES)).configure(
                m_probabilities=list(LABEL_M)
            ),
        ],
        blocking_rules_to_generate_predictions=[
            block_on(f"substr({field}, 1, {length})") for field, length in _BLOCKS
        ],
        probability_two_random_records_match=1 / max(*map(len, sides), 2),
        retain_matching_columns=False,
        linker_uid="ddigraph",
    )
    text = json.dumps(
        {"seed": seed, "settings": settings.create_settings_dict("duckdb")}, sort_keys=True
    )
    model = f"splink-{splink.__version__}+{hashlib.sha256(text.encode()).hexdigest()[:16]}"
    with duckdb.connect(":memory:") as connection:
        connection.execute("SET threads = 1")
        api = DuckDBAPI(connection=connection)
        schema = pa.schema([(column, pa.string()) for column in ("unique_id", "name", "label")])
        tables = [
            api.register(pa.Table.from_pylist(side, schema=schema), table_name=name)
            for side, name in zip(sides, _TABLES, strict=True)
        ]
        linker = Linker(tables, settings, log_level=logging.ERROR)
        linker.training.estimate_u_using_random_sampling(max_pairs=_MAX_PAIRS, seed=seed)
        predictions = linker.inference.predict(
            threshold_match_probability=threshold, warning_mode="never"
        )
        # Only the three columns a candidate needs, as tuples: a dict of every column per pair
        # took 4.4 GB for four million candidates, against 2.5 GB.
        found = (
            predictions.as_duckdbpyrelation()
            .filter("unique_id_l <> unique_id_r")
            .project("unique_id_l, unique_id_r, match_probability")
            .order("unique_id_l, unique_id_r")
            .fetchall()
        )
    return [Candidate(start, end, score, model, heads) for start, end, score in found]


def write_candidates(
    driver: Driver,
    found: Sequence[Candidate],
    *,
    left: str,
    right: str,
    label: str = LABEL,
    database: str | None = None,
) -> tuple[int, int]:
    """Write candidates to Neo4j, replacing those of an earlier run for the same datasets.

    It deletes every ``CANDIDATE_SAME_AS`` edge from a node of ``label``
    whose ``datasets`` is ``[left, right]``, then writes one edge per
    candidate between its two nodes, with its ``score``, ``model``,
    ``generation`` and ``datasets``. So a run of the two datasets the other
    way round, or of another label, keeps them. A candidate whose nodes the
    database does not hold, such as one of a generation it has not loaded, is
    skipped. Each transaction removes or writes at most :data:`BATCH` edges,
    so a large run does not fill the server's memory. A run that stops
    halfway leaves some edges of each run; the next run of the same datasets
    removes them.

    Args:
        driver: The Neo4j driver.
        found: The candidates, as :func:`candidates` gives them.
        left: The left dataset.
        right: The right dataset.
        label: The type label the candidates were computed for.
        database: The Neo4j database; None for the server's default.

    Returns:
        How many edges were removed, and how many written.
    """
    parameters: dict[str, Any] = {"label": label, "left": left, "right": right, "batch": BATCH}
    removed = written = 0
    with driver.session(database=database) as session:
        while True:
            count = session.execute_write(_count, _DROP_CANDIDATES, parameters, "removed")
            removed += count
            if count < BATCH:
                break
        for at in range(0, len(found), BATCH):
            rows = [
                {
                    "start": candidate.start,
                    "end": candidate.end,
                    "score": candidate.score,
                    "model": candidate.model,
                    "generation": list(candidate.generation),
                }
                for candidate in found[at : at + BATCH]
            ]
            written += session.execute_write(
                _count, _WRITE_CANDIDATES, {**parameters, "rows": rows}, "written"
            )
    return removed, written


def _count(tx: ManagedTransaction, statement: str, parameters: dict[str, Any], field: str) -> int:
    """Run one statement in a transaction and return the count it gives."""
    return int(tx.run(statement, parameters).single(strict=True)[field])


def _comparisons(sides: Sequence[list[dict[str, Any]]]) -> int:
    """Count the pairs the blocking rules give: those that share either start, less both."""
    first, second = _BLOCKS
    return _pairs(sides, first) + _pairs(sides, second) - _pairs(sides, first, second)


def _pairs(sides: Sequence[list[dict[str, Any]]], *blocks: tuple[str, int]) -> int:
    """Count the pairs of the two sides whose fields start alike, for every block given."""
    left, right = (
        Counter(
            tuple(record[field][:length] for field, length in blocks)
            for record in side
            if all(record[field] is not None for field, _ in blocks)
        )
        for side in sides
    )
    return sum(count * right[start] for start, count in left.items())


def _records(store: Store, dataset_id: str, number: int, label: str) -> list[dict[str, Any]]:
    """Return the real nodes of a label in a generation, as Splink's input rows."""
    return [
        {
            "unique_id": node.key,
            "name": _clean(node.properties.get("name")),
            "label": _clean(node.properties.get("label")),
        }
        for chunk in store.read(dataset_id, number)
        for node in chunk.nodes
        if node.label == label and node.unresolved is None
    ]


def _clean(value: object) -> str | None:
    """Return a text in lower case, trimmed, with each run of white space one space."""
    if isinstance(value, Text):
        value = value.value
    if not isinstance(value, str):
        return None
    return " ".join(value.split()).lower() or None


__all__ = [
    "BATCH",
    "LABEL",
    "LABEL_M",
    "MAX_COMPARISONS",
    "NAME_M",
    "SEED",
    "THRESHOLD",
    "Candidate",
    "candidates",
    "write_candidates",
]
