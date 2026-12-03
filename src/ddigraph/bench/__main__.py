"""Measure how ddigraph reads large files: ``python -m ddigraph.bench run``.

``run`` writes a file of each size and flavor with :func:`ddigraph.bench.generate`,
then reads each with :func:`ddigraph.ir.parse` in a fresh process, which another
fresh process watches. The watcher records the reader's wall time and its peak
resident memory, ``resource.getrusage(RUSAGE_CHILDREN).ru_maxrss``, so each
peak is one reader's alone. The watcher imports only the standard library,
since a child's peak counts the pages it starts with: its parent's. The
numbers are checked against a budgets file, ``benchmarks/budgets.toml`` by
default, which must exist, and the command exits with 1 if one fails::

    python -m ddigraph.bench run --sizes 50000 100000 200000 400000 --out results.json

``--engine`` names the engines that read each file: ``lxml``, the default,
``rust``, which needs ``ddigraph-core``, or both. Each read is a run of its own,
and the lxml one comes first. With both, each rust run also records its
``speedup``, the lxml run's time over its own, and its ``peak_ratio``, its peak
over the lxml run's. The budgets hold for the lxml engine, so only its runs
are checked. A flavor that an older build of ``ddigraph-core`` does not read
(``UnsupportedFlavorError``) is skipped with a note, under ``skipped`` in
``--out``; it is not a failure. ``parse --engine rust`` reads one file with the
rust engine, as ``run`` does.

``--before 0.5.1`` also reads the same files with ddigraph 0.5.1 from PyPI,
installed into a throwaway venv with uv, through its own load path in dry-run
mode. 0.5.1 cannot load a DDI-CDI file, so for CDI it drains ``iter_graph``.
Those numbers are recorded for comparison, not checked.

``resource`` is Unix only, so ``run`` refuses to run on Windows.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ddigraph.bench import FLAVORS, generate

if TYPE_CHECKING:
    from ddigraph.ir import Engine

#: The sizes ``run`` measures by default, the ones its budgets name.
SIZES = (50_000, 100_000, 200_000, 400_000)

#: The engines ``run`` and ``parse`` can read with, in the order ``run`` reads.
ENGINES = ("lxml", "rust")

#: Runs the program its arguments name, and prints its wall time, peak and output as JSON.
_MEASURE = """
import json, resource, subprocess, sys, time

start = time.perf_counter()
done = subprocess.run(sys.argv[1:], check=True, capture_output=True, text=True)
seconds = time.perf_counter() - start
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
print(json.dumps({"seconds": seconds, "peak": peak, "output": done.stdout}))
"""

#: Reads a file with ddigraph 0.5.1's load path in dry-run mode.
_BEFORE = """
import sys
from pathlib import Path

import ddigraph
from ddigraph.config import Settings

path, flavor = Path(sys.argv[1]), sys.argv[2]
if flavor == "cdi":
    for _chunk in ddigraph.iter_graph(path):
        pass
else:
    settings = Settings(neo4j_uri="bolt://127.0.0.1:1", dry_run=True)
    ddigraph.load(path, dataset_id="bench", dry_run=True, settings=settings)
print("{}")
"""


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: The arguments; ``sys.argv[1:]`` when None.

    Returns:
        The exit code: 1 when a budget is not met, 0 otherwise.
    """
    parser = argparse.ArgumentParser(prog="python -m ddigraph.bench", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Measure every flavor and size, and check the budgets")
    run.add_argument("--flavor", nargs="+", choices=FLAVORS, default=list(FLAVORS))
    run.add_argument("--sizes", nargs="+", type=int, default=list(SIZES), metavar="N")
    run.add_argument(
        "--engine",
        nargs="+",
        choices=ENGINES,
        default=["lxml"],
        help="The engines that read each file (default: lxml); rust needs ddigraph-core",
    )
    run.add_argument(
        "--memory-limit",
        type=int,
        metavar="MB",
        help="The parse's memory limit (default: the budgets file's, or 256)",
    )
    run.add_argument("--out", type=Path, help="Write the results to this JSON file")
    run.add_argument(
        "--before", metavar="VERSION", help="Also measure this ddigraph release from PyPI"
    )
    run.add_argument("--budgets", type=Path, default=Path("benchmarks/budgets.toml"))
    run.add_argument("--seed", type=int, default=0)
    run.add_argument("--work", type=Path, help="Keep the generated files in this folder")
    read = commands.add_parser("parse", help="Read a file with ddigraph.ir.parse; print counts")
    read.add_argument("path", type=Path)
    read.add_argument("--flavor", choices=FLAVORS, required=True)
    read.add_argument("--memory-limit", type=int, default=256, metavar="MB")
    read.add_argument("--engine", choices=ENGINES, default="lxml")
    args = parser.parse_args(argv)
    if args.command == "parse":
        print(json.dumps(_parse(args.path, args.flavor, args.memory_limit, args.engine)))
        return 0
    return _run(args)


def _parse(path: Path, flavor: str, memory_limit: int, engine: Engine) -> dict[str, Any]:
    """Read a file with :func:`ddigraph.ir.parse`, and count what it holds.

    Returns:
        The counts of nodes, stubs and relationships; or ``{"unsupported":
        why}`` when the rust engine does not read the flavor, as with an
        older build of ``ddigraph-core``.
    """
    from ddigraph import ir

    unsupported: tuple[type[Exception], ...] = ()
    if engine == "rust":
        from ddigraph.ir import _rust

        unsupported = (_rust.core().UnsupportedFlavorError,)
    counts = {"nodes": 0, "stubs": 0, "relationships": 0}
    limit = memory_limit * 2**20
    stream = ir.parse(path, flavor=flavor, dataset_id="bench", memory_limit=limit, engine=engine)
    try:
        for chunk in stream:
            counts["stubs"] += sum(node.unresolved is not None for node in chunk.nodes)
            counts["nodes"] += len(chunk.nodes)
            counts["relationships"] += len(chunk.relationships)
    except unsupported as exc:
        return {"unsupported": str(exc)}
    counts["nodes"] -= counts["stubs"]
    return counts


def _watched(program: Sequence[str]) -> dict[str, Any]:
    """Run ``program`` under a fresh watcher; return its time, its peak and what it printed.

    Raises:
        subprocess.CalledProcessError: If it fails.
    """
    import resource  # noqa: F401 -- Unix only: the watcher needs it

    watcher = [sys.executable, "-I", "-c", _MEASURE, *program]
    done = subprocess.run(watcher, check=True, capture_output=True, text=True)
    found = json.loads(done.stdout)
    # ru_maxrss is in kilobytes on Linux and in bytes on macOS.
    peak_mb = found["peak"] / (2**20 if sys.platform == "darwin" else 2**10)
    measured: dict[str, Any] = {"seconds": round(found["seconds"], 3), "peak_mb": round(peak_mb, 1)}
    measured.update(json.loads(found["output"]))
    return measured


def _venv(version: str, folder: Path) -> Path:
    """Install ddigraph ``version`` from PyPI into a venv in ``folder``; return its Python.

    Raises:
        RuntimeError: If uv is not installed.
    """
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("--before needs uv, to install ddigraph from PyPI")
    venv = folder / f"ddigraph-{version}"
    python = venv / ("Scripts" if os.name == "nt" else "bin") / "python"
    if not python.is_file():
        subprocess.run([uv, "venv", "--quiet", "--python", sys.executable, str(venv)], check=True)
    install = [uv, "pip", "install", "--quiet", "--python", str(python), f"ddigraph=={version}"]
    subprocess.run(install, check=True)
    return python


def _run(args: argparse.Namespace) -> int:  # noqa: C901 - known debt, see the quality page
    """Measure, check the budgets, print a table, and write the results.

    Raises:
        SystemExit: On Windows, if the budgets file is not found, or if the
            rust engine is asked for without ``ddigraph-core``.
    """
    if os.name == "nt":
        raise SystemExit("python -m ddigraph.bench run needs the resource module: Unix only")
    if not args.budgets.is_file():
        raise SystemExit(f"python -m ddigraph.bench run: budgets file not found: {args.budgets}")
    engines = [engine for engine in ENGINES if engine in args.engine]
    if "rust" in engines:
        from ddigraph.ir import _rust

        if not _rust.available():
            raise SystemExit(
                "python -m ddigraph.bench run --engine rust needs ddigraph-core's compiled "
                "engine: pip install --force-reinstall ./rust from a checkout"
            )
    budgets = tomllib.loads(args.budgets.read_text("utf-8"))
    memory_limit = args.memory_limit or budgets.get("memory_limit_mb", 256)
    work = args.work or Path(tempfile.mkdtemp(prefix="ddigraph-bench-"))
    work.mkdir(parents=True, exist_ok=True)
    runs: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    try:
        before = _venv(args.before, work) if args.before else None
        for flavor in args.flavor:
            for size in sorted(args.sizes):
                path = work / f"{flavor}-{size}-{args.seed}.xml"
                if not path.is_file():
                    generate(flavor, size, seed=args.seed, path=path)
                lxml: dict[str, Any] | None = None
                for engine in engines:
                    read = [sys.executable, "-m", "ddigraph.bench", "parse", str(path)]
                    read += ["--flavor", flavor, "--memory-limit", str(memory_limit)]
                    read += ["--engine", engine]
                    found = {"build": "current", "engine": engine, "flavor": flavor, "size": size}
                    found.update(_watched(read))
                    if "unsupported" in found:  # an older build of ddigraph-core
                        why = found["unsupported"]
                        skipped.append(
                            {"engine": engine, "flavor": flavor, "size": size, "reason": why}
                        )
                        print(f"skipped {engine} {flavor} {size}: {why}", flush=True)
                        continue
                    if engine == "lxml":
                        lxml = found
                    elif lxml is not None:
                        found["speedup"] = round(lxml["seconds"] / found["seconds"], 2)
                        found["peak_ratio"] = round(found["peak_mb"] / lxml["peak_mb"], 2)
                    runs.append(found)
                    print(_row(found), flush=True)
                if before is not None:
                    old = [str(before), "-I", "-c", _BEFORE, str(path), flavor]
                    build = f"ddigraph {args.before}"
                    found = {"build": build, "engine": "lxml", "flavor": flavor, "size": size}
                    runs.append({**found, **_watched(old)})
                    print(_row(runs[-1]), flush=True)
    finally:
        if args.work is None:
            shutil.rmtree(work, ignore_errors=True)
    # The budgets hold for the lxml engine, the reference.
    checks = check(
        [run for run in runs if run["build"] == "current" and run["engine"] == "lxml"], budgets
    )
    for found in checks:
        print(f"{'ok  ' if found['passed'] else 'FAIL'} {found['check']}: {found['detail']}")
    if args.out:
        results = {
            "memory_limit_mb": memory_limit,
            "seed": args.seed,
            "python": platform.python_version(),
            "machine": platform.machine(),
            "engines": engines,
            "runs": runs,
            "skipped": skipped,
            "checks": checks,
        }
        args.out.write_text(json.dumps(results, indent=2) + "\n", "utf-8")
    return 0 if all(found["passed"] for found in checks) else 1


def _row(run: dict[str, Any]) -> str:
    nodes = run.get("nodes", "")
    row = (
        f"{run['build']:>16} {run['engine']:>4} {run['flavor']:>9} {run['size']:>8} "
        f"{nodes!s:>8} nodes {run['seconds']:>8.2f} s {run['peak_mb']:>7.1f} MB"
    )
    if "speedup" in run:
        row += f" {run['speedup']:>6.2f}x as fast, {run['peak_ratio']:.2f}x the peak"
    return row


def check(runs: Sequence[dict[str, Any]], budgets: dict[str, Any]) -> list[dict[str, Any]]:
    """Check one build's runs against the budgets.

    Args:
        runs: Each run's ``flavor``, ``size``, ``seconds`` and ``peak_mb``.
        budgets: The budgets file's tables: ``peak`` (``size``, ``max_mb``),
            ``flat`` (``factor``, ``max_ratio``) and ``scaling``
            (``max_ratio``); a missing table is not checked.

    Returns:
        One check per flavor and budget that the runs cover: its name, what
        was measured, and whether it passed.
    """
    found: list[dict[str, Any]] = []
    by_size: dict[str, dict[int, dict[str, Any]]] = {}
    for run in runs:
        by_size.setdefault(run["flavor"], {})[run["size"]] = run
    peak, flat, scaling = (budgets.get(name, {}) for name in ("peak", "flat", "scaling"))
    for flavor, sized in by_size.items():
        if peak and peak["size"] in sized:
            measured = sized[peak["size"]]["peak_mb"]
            detail = f"{flavor} at {peak['size']}: {measured} MB, at most {peak['max_mb']}"
            found.append(_found("peak", detail, measured <= peak["max_mb"]))
        for size, run in sorted(sized.items()):
            if flat and size * flat["factor"] in sized:
                ratio = sized[size * flat["factor"]]["peak_mb"] / run["peak_mb"]
                detail = (
                    f"{flavor} peak({size * flat['factor']}) / peak({size}) = {ratio:.3f}, "
                    f"at most {flat['max_ratio']}"
                )
                found.append(_found("flat", detail, ratio <= flat["max_ratio"]))
            if scaling and size * 2 in sized:
                ratio = sized[size * 2]["seconds"] / run["seconds"]
                detail = (
                    f"{flavor} t({size * 2}) / t({size}) = {ratio:.3f}, "
                    f"at most {scaling['max_ratio']}"
                )
                found.append(_found("scaling", detail, ratio <= scaling["max_ratio"]))
    return found


def _found(name: str, detail: str, passed: bool) -> dict[str, Any]:
    return {"check": name, "detail": detail, "passed": passed}


__all__ = ["ENGINES", "SIZES", "check", "main"]

if __name__ == "__main__":
    sys.exit(main())
