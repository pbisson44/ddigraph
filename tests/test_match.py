"""Candidate links: ``ddigraph.match`` and ``ddigraph match``.

The gate: two seeded runs, each in a process of its own, write identical
files, byte for byte. A candidate is never a fact: the Neo4j lens never reads
a ``CANDIDATE_SAME_AS`` edge (``tests/test_match_live.py`` checks the same on
a live server). The tests that run Splink skip without it (the ``match`` extra).
"""

from __future__ import annotations

import builtins
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import msgspec
import pytest

from ddigraph import cli, match, urn
from ddigraph.ir.model import DATASET_LOCAL_ID, GraphChunk, Node, Provenance, Text
from ddigraph.lens import neo4j as neo4j_lens
from ddigraph.match import Candidate, candidates, write_candidates
from ddigraph.schema._generated.model import RELATIONSHIPS
from ddigraph.store import Store

PLENTY = 1 << 24
SRC = Path(__file__).resolve().parent.parent / "src"

#: Two waves of a survey: (local ID, name, label) of each variable.
WAVE_1 = [
    ("V1", "age", "Age of respondent"),
    ("V2", "sex", "Sex of respondent"),
    ("V3", "income", "Total household income"),
    ("V4", "region", "Region of residence"),
    ("V5", "agegrp", "Age group"),
]
WAVE_2 = [
    ("W1", "age", "Age of the respondent"),
    ("W2", "sex", "Sex of respondent"),
    ("W3", "hh_income", "Household income, total"),
    ("W4", "region", "Region of  residence"),
    ("W5", "agegroup", "Age group"),
    ("W6", "weight", "Survey weight"),
]


@pytest.fixture
def splink() -> Any:
    """The splink module; the test skips without it."""
    return pytest.importorskip("splink")


def dataset(dataset_id: str) -> Node:
    """The Dataset node of ``dataset_id``."""
    identity = urn.Scoped(dataset_id, DATASET_LOCAL_ID)
    return Node(
        urn.key(identity),
        "Dataset",
        identity,
        {"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME},
        provenance=Provenance(f"{dataset_id}.xml", "codebook", 1),
    )


def variable(dataset_id: str, local: str, name: str | None, label: str | None) -> Node:
    """A Codebook variable of ``dataset_id``, with a name and a label when given."""
    identity = urn.Scoped(dataset_id, local)
    properties: dict[str, Any] = {"dataset_id": dataset_id}
    if name is not None:
        properties["name"] = Text(name)
    if label is not None:
        properties["label"] = Text(label, "en")
    provenance = Provenance(f"{dataset_id}.xml", "codebook", 3)
    return Node(urn.key(identity), "Variable", identity, properties, provenance=provenance)


def write(
    store: Store, dataset_id: str, rows: Sequence[tuple[str, str | None, str | None]]
) -> None:
    """Write a dataset of variables as its next generation."""
    nodes = [variable(dataset_id, *row) for row in rows]
    chunks = [GraphChunk(nodes=[dataset(dataset_id)]), GraphChunk(nodes=nodes)]
    store.write(dataset_id, chunks, memory_limit=PLENTY)


@pytest.fixture
def store(tmp_path: Path) -> Store:
    """Wave 1 as dataset ``a``, and wave 2 as dataset ``b``, written twice."""
    found = Store(tmp_path / "store")
    write(found, "a", WAVE_1)
    write(found, "b", WAVE_2[:3])
    write(found, "b", WAVE_2)
    return found


def key(dataset_id: str, local: str) -> str:
    return urn.key(urn.Scoped(dataset_id, local))


# -- candidates ------------------------------------------------------------------------------


def test_candidates_pair_the_variables_that_look_alike(splink: Any, store: Store) -> None:
    found = candidates(store, "a", "b", threshold=0.0)
    pairs = {(candidate.start, candidate.end): candidate.score for candidate in found}

    assert found == sorted(found, key=lambda candidate: (candidate.start, candidate.end))
    assert {start for start, _ in pairs} <= {key("a", row[0]) for row in WAVE_1}
    assert {end for _, end in pairs} <= {key("b", row[0]) for row in WAVE_2}
    # Same name and nearly the same label: the best pairs.
    for left, right in [("V1", "W1"), ("V2", "W2"), ("V4", "W4")]:
        assert pairs[key("a", left), key("b", right)] >= 0.5
    # Blocking: income and hh_income share no prefix, so they are never compared.
    assert (key("a", "V3"), key("b", "W3")) not in pairs
    assert all(0 <= score <= 1 for score in pairs.values())
    assert {candidate.generation for candidate in found} == {(1, 2)}
    assert len({candidate.model for candidate in found}) == 1
    assert found[0].model.startswith(f"splink-{splink.__version__}+")
    assert len(found[0].model.rpartition("+")[2]) == 16


def test_the_threshold_keeps_the_scores_at_or_above_it(splink: Any, store: Store) -> None:
    every = candidates(store, "a", "b", threshold=0.0)
    kept = candidates(store, "a", "b", threshold=0.5)

    assert kept == [candidate for candidate in every if candidate.score >= 0.5]
    assert len(kept) < len(every)
    assert kept == candidates(store, "a", "b")


def test_two_runs_give_the_same_candidates_and_a_seed_names_its_model(
    splink: Any, store: Store
) -> None:
    first = candidates(store, "a", "b", threshold=0.0, seed=7)
    assert candidates(store, "a", "b", threshold=0.0, seed=7) == first

    other = candidates(store, "a", "b", threshold=0.0, seed=8)
    assert {candidate.model for candidate in other} != {candidate.model for candidate in first}


def test_labels_that_start_alike_are_compared_though_the_names_do_not(
    splink: Any, tmp_path: Path
) -> None:
    store = Store(tmp_path)
    write(store, "a", [("V1", "inc_tot", "Household income, total"), ("V2", "age", "Age")])
    write(store, "b", [("W1", "hhinc", "Household income"), ("W2", "sex", "Sex")])

    found = candidates(store, "a", "b", threshold=0.0)
    assert [(candidate.start, candidate.end) for candidate in found] == [
        (key("a", "V1"), key("b", "W1"))
    ]


def test_one_field_alone_scores_below_one_half(splink: Any, tmp_path: Path) -> None:
    """The docs' "Reading the scores": names without labels, each with its twin."""
    store = Store(tmp_path)
    names = ["age", "sex", "region", "income", "weight", "tenure", "status", "origin"]
    write(store, "a", [(f"V{i}", name, None) for i, name in enumerate(names)])
    write(store, "b", [(f"W{i}", name, None) for i, name in enumerate(names)])

    twins = {(key("a", f"V{i}"), key("b", f"W{i}")) for i in range(len(names))}
    found = candidates(store, "a", "b", threshold=0.3)
    assert {(candidate.start, candidate.end) for candidate in found} == twins
    assert all(0.3 <= candidate.score < 0.5 for candidate in found)
    assert candidates(store, "a", "b") == []


def test_the_count_of_comparisons_is_what_splink_compares(splink: Any, store: Store) -> None:
    sides = [match._records(store, "a", 1, "Variable"), match._records(store, "b", 2, "Variable")]

    assert match._comparisons(sides) == len(candidates(store, "a", "b", threshold=0.0))


def test_candidates_refuse_more_comparisons_than_the_cap(
    splink: Any, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    count = len(candidates(store, "a", "b", threshold=0.0))
    monkeypatch.setattr(match, "MAX_COMPARISONS", count)
    assert len(candidates(store, "a", "b", threshold=0.0)) == count

    monkeypatch.setattr(match, "MAX_COMPARISONS", count - 1)
    with pytest.raises(ValueError, match=f"would compare {count} pairs, more than {count - 1}: "):
        candidates(store, "a", "b")


def test_the_generation_names_the_two_heads(splink: Any, store: Store) -> None:
    write(store, "a", WAVE_1)

    assert {candidate.generation for candidate in candidates(store, "b", "a")} == {(2, 2)}


def test_a_node_both_datasets_hold_is_never_its_own_candidate(splink: Any, tmp_path: Path) -> None:
    store = Store(tmp_path)
    shared = variable("shared", "S1", "age", "Age of respondent")
    for dataset_id in ("a", "b"):
        nodes = [shared, variable(dataset_id, "X", "age", "Age of respondent")]
        store.write(
            dataset_id,
            [GraphChunk(nodes=[dataset(dataset_id)]), GraphChunk(nodes=nodes)],
            memory_limit=PLENTY,
        )

    found = candidates(store, "a", "b", threshold=0.0)
    assert found
    assert all(candidate.start != candidate.end for candidate in found)


def test_stubs_and_other_labels_are_left_out(splink: Any, tmp_path: Path) -> None:
    store = Store(tmp_path)
    for dataset_id in ("a", "b"):
        identity = urn.Scoped("other", "S")
        provenance = Provenance(f"{dataset_id}.xml", "codebook", 2)
        stub = Node(urn.key(identity), "Variable", identity, provenance=provenance, unresolved="x")
        concept = Node(
            key(dataset_id, "C"),
            "Concept",
            urn.Scoped(dataset_id, "C"),
            {"name": "age"},
            provenance=Provenance("x.xml", "codebook", 2),
        )
        nodes = [stub, concept, variable(dataset_id, "V", "age", "Age")]
        store.write(
            dataset_id,
            [GraphChunk(nodes=[dataset(dataset_id)]), GraphChunk(nodes=nodes)],
            memory_limit=PLENTY,
        )

    found = candidates(store, "a", "b", threshold=0.0)
    assert [(candidate.start, candidate.end) for candidate in found] == [
        (key("a", "V"), key("b", "V"))
    ]


def test_a_side_without_the_label_gives_no_candidate(splink: Any, store: Store) -> None:
    assert candidates(store, "a", "b", label="Question", threshold=0.0) == []


def test_nodes_with_neither_field_give_no_candidate(splink: Any, tmp_path: Path) -> None:
    store = Store(tmp_path)
    write(store, "a", [("V", None, None)])
    write(store, "b", [("W", None, None)])

    assert candidates(store, "a", "b", threshold=0.0) == []


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"right": "a"}, "Compare two datasets, not 'a' with itself"),
        ({"threshold": 1.0}, "from 0 to less than 1, not 1.0"),
        ({"threshold": -0.1}, "from 0 to less than 1, not -0.1"),
        ({"label": "Nothing"}, "The spec has no label 'Nothing'"),
        ({"right": "absent"}, "no generation HEAD of dataset 'absent'"),
    ],
)
def test_candidates_refuse(store: Store, arguments: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        candidates(store, **{"left": "a", "right": "b", **arguments})


def _without(monkeypatch: pytest.MonkeyPatch, *names: str) -> None:
    """Make importing any of these packages fail."""
    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name.partition(".")[0] in names:
            raise ImportError(f"no {name}")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)


def test_without_the_extra_candidates_says_what_to_install(
    store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without(monkeypatch, "splink")
    with pytest.raises(ImportError, match=r'pip install "ddigraph\[match\]"'):
        candidates(store, "a", "b")


@pytest.mark.parametrize(
    ("value", "cleaned"),
    [
        ("  Age   of\trespondent ", "age of respondent"),
        (Text("SEX", "en"), "sex"),
        ("   ", None),
        (None, None),
        (3, None),
    ],
)
def test_clean(value: object, cleaned: str | None) -> None:
    assert match._clean(value) == cleaned


# -- ddigraph match --------------------------------------------------------------------------


def _match(*argv: str) -> None:
    cli.main(["match", *argv])


def test_two_seeded_runs_in_two_processes_write_identical_files(
    splink: Any, store: Store, tmp_path: Path
) -> None:
    """The gate: byte for byte, whatever the process's hash seed."""
    outputs = []
    for hash_seed in ("1", "2"):
        out = tmp_path / f"run-{hash_seed}.jsonl"
        done = subprocess.run(
            [
                sys.executable,
                "-c",
                "from ddigraph.cli import main; main()",
                "match",
                "a",
                "b",
                "--seed",
                "3",
                "--threshold",
                "0",
                "--out",
                str(out),
                "--store",
                str(store.root),
            ],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "PYTHONHASHSEED": hash_seed, "PYTHONPATH": str(SRC)},
        )
        assert done.returncode == 0, done.stderr
        outputs.append(out.read_bytes())

    assert outputs[0] == outputs[1]
    lines = outputs[0].decode().splitlines()
    assert len(lines) > 3
    assert [msgspec.json.decode(line, type=Candidate) for line in lines] == candidates(
        store, "a", "b", seed=3, threshold=0.0
    )


def test_match_writes_one_json_line_per_candidate(
    splink: Any, store: Store, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "new" / "candidates.jsonl"
    _match("a", "b", "--out", str(out), "--store", str(store.root))

    lines = out.read_text(encoding="utf-8").splitlines()
    found = candidates(store, "a", "b")
    assert [json.loads(line) for line in lines] == [
        {
            "start": candidate.start,
            "end": candidate.end,
            "score": candidate.score,
            "model": candidate.model,
            "generation": list(candidate.generation),
        }
        for candidate in found
    ]
    assert all(
        list(json.loads(line)) == ["start", "end", "score", "model", "generation"] for line in lines
    )
    assert capsys.readouterr().out == f"{len(found)} candidates between 'a' and 'b' in {out}\n"


def test_match_takes_the_label_seed_and_threshold(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[dict[str, Any]] = []

    def fake(store: Store, left: str, right: str, **options: Any) -> list[Candidate]:
        seen.append({"root": store.root, "left": left, "right": right, **options})
        return []

    monkeypatch.setattr(match, "candidates", fake)
    out = str(tmp_path / "c.jsonl")
    monkeypatch.setenv("DDIGRAPH_STORE_DIR", str(store.root))
    _match("a", "b", "--out", out)
    _match("a", "b", "--out", out, "--label", "Question", "--seed", "9", "--threshold", "0.25")

    assert seen == [
        {
            "root": store.root,
            "left": "a",
            "right": "b",
            "label": "Variable",
            "seed": 42,
            "threshold": 0.5,
        },
        {
            "root": store.root,
            "left": "a",
            "right": "b",
            "label": "Question",
            "seed": 9,
            "threshold": 0.25,
        },
    ]
    assert (tmp_path / "c.jsonl").read_bytes() == b""


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["a", "a"], "Compare two datasets"),
        (["a", "b", "--threshold", "1"], "from 0 to less than 1"),
        (["a", "absent"], "no generation HEAD of dataset 'absent'"),
    ],
)
def test_match_refuses_with_the_reason(
    splink: Any, store: Store, tmp_path: Path, argv: list[str], message: str
) -> None:
    out = tmp_path / "c.jsonl"
    with pytest.raises(SystemExit, match=message):
        _match(*argv, "--out", str(out), "--store", str(store.root))
    assert not out.exists()


def test_match_without_the_extra_says_what_to_install(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without(monkeypatch, "splink", "duckdb")
    with pytest.raises(SystemExit, match=r"pip install 'ddigraph\[match\]'"):
        _match("a", "b", "--out", str(tmp_path / "c.jsonl"), "--store", str(store.root))


def test_match_needs_an_out_file(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        _match("a", "b")
    assert "--out" in capsys.readouterr().err


# -- Neo4j -----------------------------------------------------------------------------------


class _Result:
    def __init__(self, record: dict[str, int]) -> None:
        self.record = record

    def single(self, strict: bool = False) -> dict[str, int]:
        assert strict
        return self.record


class _Driver:
    """A driver that records each transaction's statement and parameters, with 4 earlier edges."""

    def __init__(self) -> None:
        self.ran: list[tuple[str, dict[str, Any]]] = []
        self.database: str | None = "unset"
        self.closed = False
        self.stale = 4

    def session(self, database: str | None = None) -> _Driver:
        self.database = database
        return self

    def __enter__(self) -> _Driver:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute_write(self, work: Any, *args: Any) -> Any:
        return work(self, *args)

    def run(self, statement: str, parameters: dict[str, Any]) -> _Result:
        self.ran.append((statement, parameters))
        if "DELETE c" in statement:
            removed = min(self.stale, parameters["batch"])
            self.stale -= removed
            return _Result({"removed": removed})
        return _Result({"written": len(parameters["rows"])})

    def close(self) -> None:
        self.closed = True


def test_write_candidates_replaces_the_earlier_run() -> None:
    driver = _Driver()
    found = [Candidate("s1", "e1", 0.9, "splink-5.0.0+0123456789abcdef", (1, 2))]

    assert write_candidates(driver, found, left="a", right="b", database="db") == (4, 1)  # type: ignore[arg-type]
    assert driver.database == "db"
    [(drop, parameters), (create, written)] = driver.ran
    assert parameters == {"label": "Variable", "left": "a", "right": "b", "batch": 10_000}
    assert written == {
        **parameters,
        "rows": [
            {
                "start": "s1",
                "end": "e1",
                "score": 0.9,
                "model": "splink-5.0.0+0123456789abcdef",
                "generation": [1, 2],
            }
        ],
    }
    # An edge names the run's datasets, and a later run deletes by that name, not by where the
    # nodes are now: a node can leave a dataset, be held by both, or be a Dataset node.
    assert "WHERE c.datasets = [$left, $right] AND $label IN labels(a)\n" in drop
    assert "WITH c LIMIT $batch\nDELETE c" in drop
    assert "IN_DATASET" not in drop
    assert "CREATE (a)-[:CANDIDATE_SAME_AS" in create
    assert "datasets: [$left, $right]}]->(b)" in create


def test_write_candidates_removes_and_writes_in_batches(monkeypatch: pytest.MonkeyPatch) -> None:
    """One transaction per batch, so a million edges do not fill the server's memory."""
    monkeypatch.setattr(match, "BATCH", 2)
    driver = _Driver()
    found = [Candidate(f"s{at}", f"e{at}", 0.9, "m", (1, 2)) for at in range(5)]

    assert write_candidates(driver, found, left="a", right="b") == (4, 5)  # type: ignore[arg-type]
    removals = [parameters["batch"] for text, parameters in driver.ran if "DELETE" in text]
    writes = [
        [row["start"] for row in parameters["rows"]]
        for statement, parameters in driver.ran
        if "CREATE" in statement
    ]
    assert removals == [2, 2, 2]  # 2 and 2 edges, then none left
    assert writes == [["s0", "s1"], ["s2", "s3"], ["s4"]]


def test_match_neo4j_writes_the_candidates_too(
    splink: Any,
    store: Store,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    driver = _Driver()
    monkeypatch.setattr(cli, "_create_driver", lambda settings: driver)
    out = tmp_path / "c.jsonl"
    _match(
        "a", "b", "--label", "Variable", "--out", str(out), "--neo4j", "--store", str(store.root)
    )

    [_, (_, parameters)] = driver.ran
    found = candidates(store, "a", "b")
    assert parameters["rows"] == [
        msgspec.json.decode(msgspec.json.encode(candidate)) for candidate in found
    ]
    assert parameters["label"] == "Variable"
    assert driver.closed
    assert capsys.readouterr().out.splitlines()[-1] == (
        f"Neo4j: {len(found)} CANDIDATE_SAME_AS edges written, 4 from an earlier run removed"
    )


def test_the_spec_has_no_candidate_type_so_the_lens_never_reads_one() -> None:
    assert "CANDIDATE_SAME_AS" not in {spec.type for spec in RELATIONSHIPS}
    records: list[Any] = [
        {"start": "s", "type": "CANDIDATE_SAME_AS", "end": "e", "properties": {"score": 0.9}},
        {"start": "s", "type": "HAS_CATEGORY", "end": "e", "properties": {}},
    ]
    assert [rel.type for rel in neo4j_lens._relationships(records)] == ["HAS_CATEGORY"]
