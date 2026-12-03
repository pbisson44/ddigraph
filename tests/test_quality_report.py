"""Tests for ``scripts/quality_report.py``, the quality metrics table."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import quality_report


def test_coverage_reads_both_rates(tmp_path: Path) -> None:
    report = tmp_path / "coverage.xml"
    report.write_text('<coverage line-rate="0.9812" branch-rate="0.9533"/>', encoding="utf-8")

    assert quality_report.coverage(report) == [
        ("Line coverage", "98.12%"),
        ("Branch coverage", "95.33%"),
    ]
    assert "not measured" in quality_report.coverage(tmp_path / "missing.xml")[0][1]


def test_mutation_scores_each_module_and_the_whole(tmp_path: Path) -> None:
    meta = tmp_path / "src" / "ddigraph" / "urn.py.meta"
    meta.parent.mkdir(parents=True)
    # 1 and 36 (timeout) are detected, 0 survived, 33 had no test, None was not checked.
    codes = {"a": 1, "b": 1, "c": 36, "d": 0, "e": 33, "f": None}
    meta.write_text(json.dumps({"exit_code_by_key": codes}), encoding="utf-8")

    rows = dict(quality_report.mutation(tmp_path))

    assert rows["Mutation score, all"] == "60.0%"
    assert rows["Mutation score, `ddigraph.urn`"] == "60.0% (3/5; 1 survived)"


def test_mutation_without_a_run_says_so(tmp_path: Path) -> None:
    assert quality_report.mutation(tmp_path / "mutants") == [
        ("Mutation score", "not measured (run make mutation)")
    ]


def test_the_table_is_markdown() -> None:
    assert quality_report.table([("A", "1")]) == "| Metric | Value |\n| --- | --- |\n| A | 1 |\n"


def test_the_public_api_counts_the_package() -> None:
    modules, names = quality_report.public_api()
    assert int(modules[1]) > 50
    assert int(names[1]) > int(modules[1])


def test_tests_sums_each_file_s_count(monkeypatch: pytest.MonkeyPatch) -> None:
    """A quiet collection prints a count per file; the metric is their sum."""
    output = "tests/test_a.py: 3\ntests/bdd/test_b.py: 4\n\nnoise: x\n"

    def collect(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["pytest"], 0, stdout=output, stderr="")

    monkeypatch.setattr(subprocess, "run", collect)
    assert quality_report.tests() == [("Tests collected", "7")]
