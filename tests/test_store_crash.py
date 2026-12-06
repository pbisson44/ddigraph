"""Crash consistency: a process killed while it writes a generation leaves the store sound.

A child process writes a generation, counting every step that changes the
disk: each write to a file, each fsync, folder made, file or folder removed,
and replace, before and after it. At the step Hypothesis picks, it says so
and kills itself: SIGKILL, or TerminateProcess on Windows. The test does not
kill it, because on Windows a venv's ``python.exe`` is a launcher: killing
it can leave the real interpreter alive for a moment, with its files still
open. Then ``HEAD`` must name the last complete
generation, which reads and diffs as before, and a clean rerun must give the
segments a clean run gives. A run kills one or two writers in a row, so a
write that first removes a killed write's folder is killed too. Some runs
kill the dataset's first write, when there is no ``HEAD`` yet.

The default run tries a few kill points; the deep one, marked slow, many.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from functools import cache
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from ddigraph import ir
from ddigraph.conform import Canonical, canonical
from ddigraph.store import MANIFEST, NODES, RELATIONSHIPS, Store

FIXTURES = Path(__file__).parent / "fixtures"
SRC = Path(__file__).resolve().parents[1] / "src"

#: Generation 1 is this file, unless the store starts empty; each child writes the second.
FIRST = FIXTURES / "reusable_fragments.xml"
SECOND = FIXTURES / "codebook_sample.xml"

#: Small enough that both of the child's sorts spill runs.
MEMORY_LIMIT = 4096

#: A write's steps after HEAD's replace: the dataset folder's fsync, which Windows skips.
AFTER_REPLACE = 0 if os.name == "nt" else 2

#: The child: write SECOND as the next generation, and stop for good at the k-th step.
CHILD = """
import os, pathlib, shutil, signal, sys

from ddigraph import ir
from ddigraph.store import Store

root, xml, kill_at, memory_limit = sys.argv[1:]
steps = 0


def step():
    global steps
    steps += 1
    if steps == int(kill_at):
        sys.stdout.write("kill\\n")
        sys.stdout.flush()
        os.kill(os.getpid(), getattr(signal, "SIGKILL", signal.SIGTERM))


def counted(function):
    def run(*args, **kwargs):
        step()
        result = function(*args, **kwargs)
        step()
        return result

    return run


class Counted:
    def __init__(self, handle):
        self._handle = handle

    def write(self, data):
        return counted(self._handle.write)(data)

    def __getattr__(self, name):
        return getattr(self._handle, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._handle.close()


real_open = pathlib.Path.open


def open_(self, mode="r", *args, **kwargs):
    handle = real_open(self, mode, *args, **kwargs)
    return Counted(handle) if "w" in mode else handle


pathlib.Path.open = open_
for name in ("fsync", "replace", "mkdir", "unlink", "rmdir"):
    setattr(os, name, counted(getattr(os, name)))
shutil.rmtree = counted(shutil.rmtree)

chunks = ir.parse(xml, dataset_id="ds", chunk_size=3)
number = Store(pathlib.Path(root)).write("ds", chunks, memory_limit=int(memory_limit))
print(f"done {number} {steps}")
"""


def _child(root: Path, kill_at: int) -> str:
    """Run the child, which kills itself at step ``kill_at`` (never when it is 0).

    Its temporary files go into a ``tmp`` folder beside the store, so what a
    killed child leaves goes with the test's folder.

    Returns:
        ``kill`` when it was killed, otherwise what it printed.
    """
    paths = [str(SRC), *filter(None, os.environ.get("PYTHONPATH", "").split(os.pathsep))]
    temporary = root.parent / "tmp"
    temporary.mkdir(exist_ok=True)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths)}
    env.update(dict.fromkeys(("TMPDIR", "TEMP", "TMP"), str(temporary)))
    with subprocess.Popen(
        [sys.executable, "-c", CHILD, str(root), str(SECOND), str(kill_at), str(MEMORY_LIMIT)],
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    ) as process:
        assert process.stdout is not None
        said = process.stdout.readline().strip()
        process.wait(timeout=60)
    return said


def _first(folder: Path) -> Store:
    """Make a store in ``folder`` whose generation 1 is :data:`FIRST`."""
    store = Store(folder / "store")
    store.write("ds", ir.parse(FIRST, dataset_id="ds"), memory_limit=MEMORY_LIMIT)
    return store


def _store(folder: Path, empty: bool) -> Store:
    """Make a store in ``folder``: an empty one, or one whose generation 1 is :data:`FIRST`."""
    return Store(folder / "store") if empty else _first(folder)


@cache
def _clean(empty: bool) -> tuple[int, tuple[bytes, bytes]]:
    """Return how many steps a child's write takes, and the segments a clean run gives.

    Args:
        empty: Whether the child writes the dataset's first generation.
    """
    with tempfile.TemporaryDirectory() as folder:
        root = _store(Path(folder), empty).root
        number = 1 if empty else 2
        said = _child(root, 0).split()
        assert said[:2] == ["done", str(number)], said
        return int(said[2]), _segments(root, number)


def _segments(root: Path, number: int) -> tuple[bytes, bytes]:
    folder = root / "ds" / f"{number:06d}"
    return (folder / NODES).read_bytes(), (folder / RELATIONSHIPS).read_bytes()


@cache
def _graph(path: Path) -> Canonical:
    return canonical(ir.parse(path, dataset_id="ds"))


def _check(store: Store, kill_points: list[int]) -> None:
    """Kill a writer at each point in turn, checking the store after each, then rerun.

    The store is empty, or holds :data:`FIRST` as generation 1.
    """
    first = _graph(FIRST) if store.head("ds") else _graph(SECOND)
    for kill_at in kill_points:
        head = store.head("ds") or 0
        said = _child(store.root, kill_at)

        now = store.head("ds") or 0
        assert now in (head, head + 1), (said, head, now)
        assert said == "kill" or now == head + 1
        assert [g.number for g in store.generations("ds")] == list(range(1, now + 1))
        assert store.datasets() == (["ds"] if now else [])
        if not now:
            with pytest.raises(ValueError, match="no generation HEAD"):
                store.read("ds")
            continue
        assert (store.root / "ds" / f"{now:06d}" / MANIFEST).is_file()
        graph = first if now == 1 else _graph(SECOND)
        assert canonical(store.read("ds")) == graph
        assert canonical(store.read("ds", 1)) == first
        delta = store.diff("ds", 1, now)
        assert bool(delta.added or delta.removed) == (graph != first)

    head = store.head("ds") or 0
    assert store.write("ds", ir.parse(SECOND, dataset_id="ds"), memory_limit=MEMORY_LIMIT) == (
        head + 1
    )
    assert _segments(store.root, head + 1) == _clean(False)[1]
    left = sorted(path.name for path in (store.root / "ds").iterdir())
    assert left == sorted([*(f"{n:06d}" for n in range(1, head + 2)), "HEAD", "LOCK"]), left
    assert store.gc("ds", keep=1) == list(range(1, head + 1))


def _run(examples: int | None, *, empty: bool) -> None:
    """Kill writers at points Hypothesis picks, in a store that starts empty or not."""
    profile = settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])
    if examples is not None:
        profile = settings(profile, max_examples=examples)
    steps = _clean(empty)[0]

    @profile
    @given(st.lists(st.integers(1, steps + 2), min_size=1, max_size=2))
    def check(kill_points: list[int]) -> None:
        with tempfile.TemporaryDirectory() as folder:
            _check(_store(Path(folder), empty), kill_points)

    check()


def test_the_child_counts_its_steps() -> None:
    steps, (nodes, relationships) = _clean(False)
    first_steps, first_segments = _clean(True)

    assert steps > 100  # both sorts spill, so there are many steps to kill at
    assert first_steps > 100
    assert nodes and relationships
    assert first_segments == (nodes, relationships)


@pytest.mark.parametrize(("back", "head"), [(3, 1), (0, 2)], ids=["before HEAD", "after HEAD"])
def test_a_writer_killed_just_before_or_after_its_head_replace(back: int, head: int) -> None:
    """The last steps: HEAD.tmp's fsync, HEAD's replace, then the dataset folder's fsync.

    ``back`` counts back from the replace's last step: 3 is before HEAD.tmp's fsync.
    """
    steps = _clean(False)[0]
    with tempfile.TemporaryDirectory() as folder:
        store = _first(Path(folder))
        assert _child(store.root, steps - AFTER_REPLACE - back) == "kill"
        assert store.head("ds") == head
        assert (store.root / "ds" / "HEAD.tmp").exists() == (head == 1)
        _check(store, [])


def test_writers_killed_at_steps_hypothesis_picks() -> None:
    _run(2, empty=False)


def test_first_writers_killed_at_steps_hypothesis_picks() -> None:
    _run(2, empty=True)


@pytest.mark.slow
@pytest.mark.parametrize("empty", [False, True], ids=["later write", "first write"])
def test_writers_killed_at_steps_hypothesis_picks_deeply(empty: bool) -> None:
    _run(None, empty=empty)
