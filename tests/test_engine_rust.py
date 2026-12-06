"""``ddigraph_core``, the Python module of the Rust engine (the ``ddigraph-core`` distribution).

Skipped when ddigraph-core is not installed: build it with ``pip install ./rust``,
as CI's ``rust`` job does. The tests that read a file need a flavor the engine
reads, DDI-CDI, and skip while it reads none. The engine's parity with the lxml
engine is tested in ``tests/test_engine_rust_cdi.py`` and by
``python -m ddigraph.conform run --engine rust``.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import subprocess
import sys
import sysconfig
import textwrap
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from ddigraph import ir
from ddigraph.utils.parsing import XMLLimitError

core = pytest.importorskip("ddigraph_core")

FIXTURES = Path(__file__).parent / "fixtures"
CDI = FIXTURES / "cdi_sample.xml"
#: A DDI-CDI file with a reference that ``resolve="fail"`` refuses.
CDI_UNRESOLVED = FIXTURES / "ir_cdi_valid.xml"
CODEBOOK = FIXTURES / "codebook_sample.xml"
RUST = Path(__file__).resolve().parents[1] / "rust"

OPTIONS: dict[str, Any] = {
    "dataset_id": "d",
    "dataset_name": None,
    "chunk_size": 200,
    "resolve": "exact",
    "huge_tree": False,
    "memory_limit": 256 * 2**20,
}


def _reads_cdi() -> bool:
    try:
        core.parse(str(CDI), "cdi", **OPTIONS)
    except core.UnsupportedFlavorError:
        return False
    return True


needs_cdi = pytest.mark.skipif(not _reads_cdi(), reason="the engine does not read DDI-CDI yet")


def test_the_version_is_the_workspace_version() -> None:
    cargo = tomllib.loads((RUST / "Cargo.toml").read_text(encoding="utf-8"))

    assert core.__version__ == cargo["workspace"]["package"]["version"]
    assert importlib.metadata.version("ddigraph-core") == core.__version__


def test_the_distribution_carries_the_license() -> None:
    """MIT needs its notice in every copy: rust/LICENSE is the repository's LICENSE."""
    shipped = importlib.metadata.distribution("ddigraph-core").read_text("licenses/LICENSE")

    assert shipped == (RUST.parent / "LICENSE").read_text(encoding="utf-8")


def test_each_key_is_the_golden_one() -> None:
    golden = json.loads((FIXTURES / "urn_golden.json").read_text(encoding="utf-8"))

    assert [core.key(vector["text"]) for vector in golden["identities"]] == [
        vector["key"] for vector in golden["identities"]
    ]


def test_a_flavor_name_the_engine_does_not_know_is_a_value_error() -> None:
    assert issubclass(core.UnsupportedFlavorError, ValueError)
    message = (
        r'^unknown flavor "rdf"; the rust engine reads codebook, lifecycle, lifecycle4, cdi '
        r"and cdi11$"
    )
    with pytest.raises(core.UnsupportedFlavorError, match=message):
        core.parse(str(CDI), "rdf", **OPTIONS)
    # Every flavor ddigraph reads, Codebook included, is read.
    chunks, _ = core.parse(str(CODEBOOK), "codebook", **OPTIONS)
    assert chunks


def test_an_unknown_resolve_is_a_value_error() -> None:
    with pytest.raises(ValueError, match="Unknown resolve"):
        core.parse(str(CDI), "cdi", **{**OPTIONS, "resolve": "newest"})


@needs_cdi
def test_a_missing_file_is_a_file_not_found_error(tmp_path: Path) -> None:
    missing = tmp_path / "missing.xml"

    with pytest.raises(FileNotFoundError, match=r"missing\.xml"):
        core.parse(str(missing), "cdi", **OPTIONS)


@needs_cdi
def test_a_syntax_error_is_a_value_error(tmp_path: Path) -> None:
    broken = tmp_path / "broken.xml"
    text = CDI.read_text(encoding="utf-8")
    broken.write_text(text.replace("Labour Force Concepts", "Labour & Force", 1), encoding="utf-8")

    with pytest.raises(ValueError) as raised:
        core.parse(str(broken), "cdi", **OPTIONS)

    assert type(raised.value) is ValueError
    assert not str(raised.value).startswith("XMLLimitError: ")


@needs_cdi
def test_a_safety_limit_is_marked_for_the_caller(tmp_path: Path) -> None:
    text = CDI.read_text(encoding="utf-8")
    at = text.index("</ObjectName>")
    deep = tmp_path / "deep.xml"
    deep.write_text(text[:at] + "<x>" * 300 + "</x>" * 300 + text[at:], encoding="utf-8")

    with pytest.raises(ValueError, match=r"^XMLLimitError: "):
        core.parse(str(deep), "cdi", **OPTIONS)
    with pytest.raises(XMLLimitError):
        list(ir.parse(deep, flavor="cdi", dataset_id="d", engine="rust"))


@needs_cdi
def test_a_refused_file_is_a_value_error() -> None:
    with pytest.raises(ValueError) as raised:
        core.parse(str(CDI_UNRESOLVED), "cdi", **{**OPTIONS, "resolve": "fail"})

    assert type(raised.value) is ValueError
    assert not str(raised.value).startswith("XMLLimitError: ")


#: Run in a child process, so a held GIL hangs the child, not the test run.
_FIFO_READ = """
import os, sys, threading
import ddigraph_core

fifo, source = sys.argv[1], sys.argv[2]
done = []
options = dict(dataset_id="d", dataset_name=None, chunk_size=200, resolve="exact",
               huge_tree=False, memory_limit=2**28)
reader = threading.Thread(target=lambda: done.append(ddigraph_core.parse(fifo, "cdi", **options)))
reader.start()
# The engine blocks reading the pipe until this thread writes the file into it,
# which it can do only while the engine does not hold the GIL.
with open(fifo, "wb") as pipe:
    pipe.write(open(source, "rb").read())
reader.join()
print(len(done[0][0]))
"""


@needs_cdi
@pytest.mark.skipif(sys.platform == "win32", reason="needs a named pipe (not on Windows)")
def test_the_gil_is_released_while_the_file_is_read(tmp_path: Path) -> None:
    fifo = tmp_path / "pipe.xml"
    if sys.platform != "win32":  # os.mkfifo is Unix only: the check tells mypy so
        os.mkfifo(fifo)

    done = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(_FIFO_READ), str(fifo), str(CDI)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert done.returncode == 0, done.stderr
    assert int(done.stdout) >= 1


@pytest.mark.skipif(
    not sysconfig.get_config_var("Py_GIL_DISABLED"), reason="needs a free-threaded Python"
)
def test_the_module_runs_without_the_gil() -> None:
    """Importing the module leaves the GIL off: it declares that it needs none."""
    env = {name: value for name, value in os.environ.items() if name != "PYTHON_GIL"}
    code = "import sys, ddigraph_core; print(sys._is_gil_enabled())"
    done = subprocess.run(
        [sys.executable, "-W", "error", "-c", code],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "False"


@needs_cdi
def test_threads_that_read_at_once_get_what_one_read_gets() -> None:
    """The module holds no state a read changes: 8 threads reading at once get one answer."""
    expected = core.parse(str(CDI), "cdi", **OPTIONS)

    with ThreadPoolExecutor(max_workers=8) as pool:
        found = list(pool.map(lambda _: core.parse(str(CDI), "cdi", **OPTIONS), range(64)))

    assert found == [expected] * 64
