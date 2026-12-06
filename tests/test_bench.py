"""Tests for ``ddigraph.bench``: the synthetic files, the runner and the budget check.

The generator's files must be valid against the bundled XSDs, the same for a
seed, and about the size asked for, with references, versions and unresolved
ones. The runner is run end to end on small sizes; the budget check, at the
sizes of ``benchmarks/budgets.toml``, is marked ``bench`` and runs only when
asked for (``pytest -m bench tests/test_bench.py``). The runner reads peak
memory with ``resource``, which Windows lacks, so those tests skip there.
``--engine rust`` is run with a fake ``ddigraph_core`` that reads through lxml,
and with the real one when it is installed. ``scripts/build_core_pgo.sh``, which
reads bench files, is run with fake tools.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from test_ir_engine import UnsupportedFlavorError, fake_core

import ddigraph
from ddigraph import ir, urn
from ddigraph.bench import FLAVORS, generate
from ddigraph.bench.__main__ import _watched, check, main
from ddigraph.ir.model import ParseReport
from ddigraph.validation import validate

BUDGETS = Path(__file__).resolve().parents[1] / "benchmarks" / "budgets.toml"

needs_resource = pytest.mark.skipif(sys.platform == "win32", reason="resource is Unix only")


@pytest.mark.parametrize("flavor", FLAVORS)
def test_a_file_of_1000_elements_is_valid_against_the_xsd(flavor: str, tmp_path: Path) -> None:
    path = generate(flavor, 1000, seed=7, path=tmp_path / "file.xml")
    result = validate(path)
    assert result.valid, result.issues[:5]
    assert result.flavor == flavor


@pytest.mark.parametrize("flavor", FLAVORS)
def test_a_seed_gives_the_same_file_and_another_seed_another(flavor: str, tmp_path: Path) -> None:
    first, again, other = (
        generate(flavor, 300, seed=seed, path=tmp_path / f"{at}.xml").read_bytes()
        for at, seed in enumerate((1, 1, 2))
    )
    assert first == again
    assert first != other


@pytest.mark.parametrize("flavor", FLAVORS)
@pytest.mark.parametrize("size", [1, 2000])
def test_a_file_holds_about_n_elements_with_references_versions_and_unresolved_ones(
    flavor: str, size: int, tmp_path: Path
) -> None:
    path = generate(flavor, size, seed=0, path=tmp_path / "file.xml")
    report = ParseReport()
    nodes = [
        node for chunk in ir.parse(path, dataset_id="d", report=report) for node in chunk.nodes
    ]
    real = [node for node in nodes if node.unresolved is None and node.label != "Dataset"]
    if size > 1:
        assert 0.9 * size <= len(real) <= 1.1 * size
        assert report.resolved > 0 and sum(report.unresolved.values()) > 0
        # Most references resolve: a few name a missing element or version.
        assert sum(report.unresolved.values()) < 0.15 * report.references
    if flavor != "codebook":  # Codebook identities have no version
        versions = {node.identity.version for node in real if isinstance(node.identity, urn.Urn)}
        assert versions == {"1", "2"} if size > 1 else versions <= {"1", "2"}
    assert report.conflicts == []


def test_the_generator_refuses_what_it_cannot_write(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown flavor 'sdmx'"):
        generate("sdmx", 10, seed=0, path=tmp_path / "file.xml")
    with pytest.raises(ValueError, match="n must be at least 1, not 0"):
        generate("cdi", 0, seed=0, path=tmp_path / "file.xml")


def test_ddigraph_does_not_import_the_bench() -> None:
    code = "import sys, ddigraph, ddigraph.ir; print('ddigraph.bench' in sys.modules)"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "False"
    assert "bench" not in ddigraph.__all__


def _runs(peaks: dict[int, float], seconds: dict[int, float]) -> list[dict[str, Any]]:
    return [
        {"flavor": "cdi", "size": size, "peak_mb": peak, "seconds": seconds[size]}
        for size, peak in peaks.items()
    ]


def test_the_budget_check_passes_and_fails_each_budget() -> None:
    budgets = tomllib.loads(BUDGETS.read_text("utf-8"))
    good = _runs({100: 140.0, 200: 141.0, 400: 150.0}, {100: 1.0, 200: 2.3, 400: 4.6})
    budgets["peak"]["size"] = 400
    assert [(found["check"], found["passed"]) for found in check(good, budgets)] == [
        ("peak", True),
        ("flat", True),
        ("scaling", True),
        ("scaling", True),
    ]

    bad = _runs({100: 140.0, 200: 141.0, 400: 460.0}, {100: 1.0, 200: 2.5, 400: 4.6})
    failed = [found["detail"] for found in check(bad, budgets) if not found["passed"]]
    assert failed == [
        "cdi at 400: 460.0 MB, at most 450",
        "cdi peak(400) / peak(100) = 3.286, at most 1.1",
        "cdi t(200) / t(100) = 2.500, at most 2.4",
    ]
    # A budget whose sizes were not measured is not checked.
    assert check(_runs({100: 1.0}, {100: 1.0}), budgets) == []
    assert check(good, {}) == []


def test_the_budgets_file_holds_the_phase_2_gate() -> None:
    budgets = tomllib.loads(BUDGETS.read_text("utf-8"))
    assert budgets == {
        "memory_limit_mb": 256,
        "peak": {"size": 400_000, "max_mb": 450},
        "flat": {"factor": 4, "max_ratio": 1.10},
        "scaling": {"max_ratio": 2.4},
    }


def test_parse_prints_what_the_file_holds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = generate("lifecycle", 200, seed=0, path=tmp_path / "file.xml")
    assert main(["parse", str(path), "--flavor", "lifecycle", "--memory-limit", "16"]) == 0
    counts = json.loads(capsys.readouterr().out)
    report = ParseReport()
    chunks = list(ir.parse(path, dataset_id="bench", report=report))
    stubs = sum(node.unresolved is not None for chunk in chunks for node in chunk.nodes)
    assert counts == {
        "nodes": sum(len(chunk.nodes) for chunk in chunks) - stubs,
        "stubs": stubs,
        "relationships": sum(len(chunk.relationships) for chunk in chunks),
    }


def test_parse_reads_with_a_256_mb_limit_and_the_lxml_engine_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = generate("codebook", 20, seed=0, path=tmp_path / "file.xml")
    calls: list[tuple[int | None, str | None]] = []
    parse = ir.parse

    def recording(*args: Any, **kwargs: Any) -> Any:
        calls.append((kwargs.get("memory_limit"), kwargs.get("engine")))
        return parse(*args, **kwargs)

    monkeypatch.setattr(ir, "parse", recording)
    assert main(["parse", str(path), "--flavor", "codebook"]) == 0
    assert calls == [(256 * 2**20, "lxml")]
    assert json.loads(capsys.readouterr().out)["nodes"] > 0


def test_parse_reads_with_the_engine_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = generate("cdi", 200, seed=0, path=tmp_path / "file.xml")
    assert main(["parse", str(path), "--flavor", "cdi"]) == 0
    with_lxml = json.loads(capsys.readouterr().out)

    calls = fake_core(monkeypatch)
    assert main(["parse", str(path), "--flavor", "cdi", "--engine", "rust"]) == 0
    assert json.loads(capsys.readouterr().out) == with_lxml
    assert [(call["flavor"], call["memory_limit"]) for call in calls] == [("cdi", 256 * 2**20)]


def test_parse_says_when_the_rust_engine_does_not_read_the_flavor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An older build of ddigraph-core: the flavor is skipped, which is no failure."""

    def older(*_args: Any, **_options: Any) -> Any:
        raise UnsupportedFlavorError("the rust engine does not read codebook files yet")

    fake_core(monkeypatch, older)
    path = generate("codebook", 20, seed=0, path=tmp_path / "file.xml")
    assert main(["parse", str(path), "--flavor", "codebook", "--engine", "rust"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "unsupported": "the rust engine does not read codebook files yet"
    }


def test_parse_needs_a_flavor(tmp_path: Path) -> None:
    path = generate("codebook", 20, seed=0, path=tmp_path / "file.xml")
    with pytest.raises(SystemExit) as raised:
        main(["parse", str(path)])
    assert raised.value.code == 2


@needs_resource
def test_run_takes_the_memory_limit_from_the_budgets_file_and_prints_a_row_per_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "results.json"
    budgets = tmp_path / "budgets.toml"
    budgets.write_text("memory_limit_mb = 64\n[peak]\nsize = 100\nmax_mb = 1000\n")
    argv = ["run", "--flavor", "cdi", "codebook", "--sizes", "100", "--out", str(out)]
    assert main([*argv, "--budgets", str(budgets)]) == 0

    assert json.loads(out.read_text("utf-8"))["memory_limit_mb"] == 64
    rows = re.findall(r"current +lxml +(\w+) +100 +\d+ nodes", capsys.readouterr().out)
    assert rows == ["cdi", "codebook"]


@needs_resource
def test_run_measures_each_file_in_a_fresh_process_and_checks_the_budgets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "results.json"
    budgets = tmp_path / "budgets.toml"
    budgets.write_text(BUDGETS.read_text("utf-8").replace("size = 400000", "size = 400"))
    argv = ["run", "--flavor", "codebook", "--sizes", "200", "400", "--out", str(out)]
    code = main([*argv, "--budgets", str(budgets), "--work", str(tmp_path / "work")])

    results = json.loads(out.read_text("utf-8"))
    assert [(run["build"], run["engine"], run["size"]) for run in results["runs"]] == [
        ("current", "lxml", 200),
        ("current", "lxml", 400),
    ]
    assert results["engines"] == ["lxml"]
    assert results["skipped"] == []
    for run in results["runs"]:
        assert run["seconds"] > 0
        # A reader imports ddigraph and lxml, so it holds tens of MB; the watcher, much less.
        assert run["peak_mb"] > 30
        assert run["nodes"] > 0 and run["relationships"] > 0
    assert results["memory_limit_mb"] == 256
    assert {found["check"] for found in results["checks"]} == {"peak", "scaling"}
    assert code == (0 if all(found["passed"] for found in results["checks"]) else 1)
    assert (tmp_path / "work" / "codebook-400-0.xml").is_file()
    printed = capsys.readouterr().out
    assert "codebook" in printed and "ok   peak" in printed


#: A fake ``ddigraph_core`` for a reader process: it reads through lxml, and holds
#: 64 MB while it reads, so its peak is clearly above the lxml engine's. Like an
#: older build, it does not read Codebook.
_FAKE_CORE = """
import msgspec

from ddigraph import ir
from ddigraph.ir.model import ParseReport


class UnsupportedFlavorError(ValueError):
    pass


def parse(path, flavor, **options):
    if flavor == "codebook":
        raise UnsupportedFlavorError("the rust engine does not read codebook files yet")
    held = bytearray(64 * 2**20)
    report = ParseReport()
    chunks = list(ir.parse(path, flavor=flavor, report=report, engine="lxml", **options))
    del held
    return [msgspec.msgpack.encode(chunk) for chunk in chunks], msgspec.msgpack.encode(report)
"""


def _fake_core_for_readers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Put :data:`_FAKE_CORE` first on the path of this process and of the readers."""
    folder = tmp_path / "fake"
    folder.mkdir()
    (folder / "ddigraph_core.py").write_text(_FAKE_CORE, encoding="utf-8")
    # Recorded as it is now, then cleared: the fake that bench imports to check
    # for the engine leaves sys.modules with this test.
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)
    del sys.modules["ddigraph_core"]
    monkeypatch.syspath_prepend(str(folder))
    paths = [str(folder), *filter(None, os.environ.get("PYTHONPATH", "").split(os.pathsep))]
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(paths))


@needs_resource
def test_run_reads_with_each_engine_lxml_first_and_checks_the_lxml_runs_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fake_core_for_readers(tmp_path, monkeypatch)
    out = tmp_path / "results.json"
    budgets = tmp_path / "budgets.toml"
    budgets.write_text("[peak]\nsize = 100\nmax_mb = 1000\n")
    argv = ["run", "--engine", "rust", "lxml", "--flavor", "codebook", "cdi", "--sizes", "100"]
    assert main([*argv, "--budgets", str(budgets), "--out", str(out)]) == 0

    results = json.loads(out.read_text("utf-8"))
    assert results["engines"] == ["lxml", "rust"]
    runs = {(run["engine"], run["flavor"]): run for run in results["runs"]}
    assert list(runs) == [("lxml", "codebook"), ("lxml", "cdi"), ("rust", "cdi")]
    # A flavor the engine does not read is skipped with a note, and is no failure.
    assert results["skipped"] == [
        {
            "engine": "rust",
            "flavor": "codebook",
            "size": 100,
            "reason": "the rust engine does not read codebook files yet",
        }
    ]
    lxml, rust = runs["lxml", "cdi"], runs["rust", "cdi"]
    assert rust["nodes"] == lxml["nodes"] > 0
    assert rust["peak_ratio"] == round(rust["peak_mb"] / lxml["peak_mb"], 2) > 1
    assert rust["speedup"] == round(lxml["seconds"] / rust["seconds"], 2)
    assert not {"speedup", "peak_ratio"} & {*lxml, *runs["lxml", "codebook"]}
    # The budgets hold for lxml: the rust run, 64 MB above it, is not checked.
    assert [found["detail"] for found in results["checks"]] == [
        f"codebook at 100: {runs['lxml', 'codebook']['peak_mb']} MB, at most 1000",
        f"cdi at 100: {lxml['peak_mb']} MB, at most 1000",
    ]
    printed = capsys.readouterr().out.splitlines()
    assert "skipped rust codebook 100: the rust engine does not read codebook files yet" in printed
    [row] = [line for line in printed if "x as fast" in line]
    assert re.match(r" +current rust +cdi +100 .* MB +[\d.]+x as fast, [\d.]+x the peak$", row)

    # Alone, the rust engine has no lxml run to compare with, and nothing is checked.
    argv = ["run", "--engine", "rust", "--flavor", "cdi", "--sizes", "100"]
    assert main([*argv, "--budgets", str(budgets), "--out", str(out)]) == 0
    [alone] = json.loads(out.read_text("utf-8"))["runs"]
    assert alone["engine"] == "rust" and not {"speedup", "peak_ratio"} & alone.keys()


@needs_resource
def test_run_with_the_real_rust_engine_compares_it_with_lxml(tmp_path: Path) -> None:
    """Needs ddigraph-core, built from ``rust/``; skips without it."""
    pytest.importorskip("ddigraph_core")
    out = tmp_path / "results.json"
    budgets = tmp_path / "budgets.toml"
    budgets.write_text("")
    argv = ["run", "--engine", "lxml", "rust", "--flavor", "cdi", "--sizes", "2000"]
    assert main([*argv, "--budgets", str(budgets), "--out", str(out)]) == 0

    lxml, rust = json.loads(out.read_text("utf-8"))["runs"]
    assert (lxml["engine"], rust["engine"]) == ("lxml", "rust")
    assert rust["nodes"] == lxml["nodes"] > 0
    assert rust["relationships"] == lxml["relationships"]
    assert rust["speedup"] == round(lxml["seconds"] / rust["seconds"], 2)
    assert rust["peak_ratio"] == round(rust["peak_mb"] / lxml["peak_mb"], 2)


@needs_resource
def test_run_with_the_rust_engine_needs_ddigraph_core(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)
    argv = ["run", "--engine", "rust", "--flavor", "cdi", "--sizes", "10"]
    with pytest.raises(SystemExit, match=r"--engine rust needs ddigraph-core's compiled engine"):
        main([*argv, "--budgets", str(BUDGETS), "--work", str(tmp_path / "work")])
    assert not (tmp_path / "work").exists()


@needs_resource
def test_the_watcher_counts_the_child_alone() -> None:
    """A child's peak counts the pages its parent had, so the watcher must hold few."""
    small = _watched([sys.executable, "-I", "-c", "print('{}')"])
    large = _watched([sys.executable, "-c", "b = bytearray(200 * 2**20); print('{}')"])
    assert small["peak_mb"] < 40 < 200 < large["peak_mb"]
    assert small["seconds"] < large["seconds"] + 5


@needs_resource
def test_run_exits_with_1_when_a_budget_fails(tmp_path: Path) -> None:
    budgets = tmp_path / "budgets.toml"
    budgets.write_text("[peak]\nsize = 100\nmax_mb = 1\n")
    argv = ["run", "--flavor", "cdi", "--sizes", "100", "--budgets", str(budgets)]
    assert main(argv) == 1


@needs_resource
def test_run_refuses_a_budgets_file_it_cannot_find(tmp_path: Path) -> None:
    """Run from another folder, the default file is not there: nothing would be checked."""
    missing = tmp_path / "budgets.toml"
    argv = ["run", "--flavor", "cdi", "--sizes", "10", "--budgets", str(missing)]
    with pytest.raises(SystemExit, match=r"budgets file not found: .*budgets\.toml"):
        main([*argv, "--work", str(tmp_path / "work")])
    assert not (tmp_path / "work").exists()


@pytest.mark.bench
@needs_resource
def test_the_phase_2_gate(tmp_path: Path) -> None:
    """Every flavor at the gate's sizes: bounded memory and scaling (several minutes)."""
    out = tmp_path / "results.json"
    assert main(["run", "--budgets", str(BUDGETS), "--out", str(out)]) == 0, out.read_text()


@pytest.mark.bench
@needs_resource
def test_run_measures_ddigraph_0_5_1_beside(tmp_path: Path) -> None:
    """Needs uv and PyPI, to install ddigraph 0.5.1 into a venv of its own."""
    out = tmp_path / "results.json"
    main(
        [
            "run",
            "--sizes",
            "1000",
            "--before",
            "0.5.1",
            "--budgets",
            str(BUDGETS),
            "--out",
            str(out),
        ]
    )
    builds = [run["build"] for run in json.loads(out.read_text("utf-8"))["runs"]]
    assert builds == ["current", "ddigraph 0.5.1"] * len(FLAVORS)


def _tool(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)


@pytest.mark.skipif(sys.platform == "win32", reason="the PGO script is a bash script")
def test_the_pgo_script_takes_a_python_given_by_a_relative_path(tmp_path: Path) -> None:
    """The script runs maturin from rust/, so it must make a relative PYTHON absolute."""
    sysroot = tmp_path / "sysroot"
    _tool(sysroot / "lib" / "rustlib" / "bin" / "llvm-profdata", "exit 0")
    _tool(tmp_path / "tools" / "rustc", f"echo '{sysroot}'")
    # This maturin notes whether the interpreter it is given exists, then fails.
    _tool(
        tmp_path / "tools" / "uvx",
        'while [ "$#" -gt 0 ] && [ "$1" != "-i" ]; do shift; done\n'
        '[ -x "$2" ] && echo "$2" > "$NOTE"\n'
        "exit 1",
    )
    _tool(tmp_path / "bin" / "python", "exit 0")
    note = tmp_path / "note"
    env = {
        **os.environ,
        "PATH": f"{tmp_path / 'tools'}{os.pathsep}{os.environ['PATH']}",
        "PYTHON": "bin/python",
        "NOTE": str(note),
        "TMPDIR": str(tmp_path),
    }
    script = Path(__file__).resolve().parents[1] / "scripts" / "build_core_pgo.sh"

    done = subprocess.run(
        ["bash", str(script), "out"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert done.returncode == 1
    assert done.stdout == "1. The instrumented wheel\n"
    given = Path(note.read_text("utf-8").strip())
    assert given.is_absolute()
    assert given.samefile(tmp_path / "bin" / "python")
