"""``scripts/nsjail_config.py``: an nsjail config that reads one DDI file with ddigraph_core.

The checks of the config's content need no nsjail. The run under nsjail skips
unless ``nsjail`` is on PATH and can start a jail, which needs user namespaces,
and ddigraph-core is installed (``pip install ./rust``).
"""

from __future__ import annotations

import codecs
import importlib
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import msgspec
import pytest

from ddigraph.ir import _rust

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import nsjail_config  # noqa: E402

SAMPLE = Path(__file__).parent / "fixtures" / "cdi_sample.xml"
HAS_CORE = _rust.available()
OPTIONS: dict[str, Any] = {
    "flavor": "cdi",
    "dataset_id": "study",
    "dataset_name": "Study",
    "chunk_size": 2,
}

_MOUNT = re.compile(r"mount \{\n(.*?)\n\}", re.DOTALL)
_STRING = r'"((?:[^"\\]|\\.)*)"'


def _nsjail() -> str | None:
    """Return nsjail's path if it is on PATH and can start a jail."""
    nsjail = shutil.which("nsjail")
    if nsjail is None:
        return None
    try:
        done = subprocess.run(
            [nsjail, "-Mo", "-q", "--chroot", "/", "--", sys.executable, "-c", "pass"],
            capture_output=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return nsjail if done.returncode == 0 else None


def _unquote(text: str) -> str:
    """Read back a string of the config."""
    return codecs.escape_decode(text.encode("utf-8"))[0].decode("utf-8")


def _mounts(text: str) -> list[dict[str, str]]:
    """Return each mount of the config: its fields, as written."""
    return [
        dict(line.strip().split(": ", 1) for line in block.splitlines())
        for block in _MOUNT.findall(text)
    ]


def _arguments(text: str) -> tuple[str, list[str]]:
    """Return the program the config runs, and its arguments."""
    block = text[text.index("exec_bin {") :]
    (path,) = re.findall(rf"path: {_STRING}", block)
    return _unquote(path), [_unquote(arg) for arg in re.findall(rf"arg: {_STRING}", block)]


@pytest.fixture
def stub_core(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty ``ddigraph_core`` package, first on ``sys.path``; return its folder."""
    site = tmp_path / "site"
    (site / "ddigraph_core").mkdir(parents=True)
    (site / "ddigraph_core" / "__init__.py").write_text("", encoding="utf-8")
    # Recorded as it is now, then cleared: the stub that the config imports
    # leaves sys.modules with this test.
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)
    del sys.modules["ddigraph_core"]
    monkeypatch.syspath_prepend(str(site))
    return site.resolve()


def test_the_jail_has_the_file_and_the_interpreter_read_only_and_no_network(
    stub_core: Path,
) -> None:
    text = nsjail_config.config(
        SAMPLE, memory_mb=300, cpu_seconds=7, output_mb=20, time_limit=9, **OPTIONS
    )
    mounts = _mounts(text)
    interpreter = [Path(sys.base_prefix).resolve(), Path(sys.executable).resolve().parent]
    msgspec_folder = Path(msgspec.__file__).resolve().parent
    # Installed into the interpreter itself, not a venv, msgspec comes with its mount.
    msgspec_mounts = (
        []
        if any(msgspec_folder.is_relative_to(folder) for folder in interpreter)
        else [str(msgspec_folder)]
    )

    assert "\nclone_newnet: true\n" in text
    assert "\niface_no_lo: true\n" in text
    assert "\nkeep_env: false\n" in text
    for line in ("rlimit_as: 300", "rlimit_cpu: 7", "rlimit_fsize: 20", "time_limit: 9"):
        assert f"\n{line}\n" in text
    for limit in ("as", "cpu", "fsize"):
        assert f"\nrlimit_{limit}_type: VALUE\n" in text
    assert all(mount["is_bind"] == "true" and mount["rw"] == "false" for mount in mounts)
    assert all(mount["src"] == mount["dst"] for mount in mounts)
    assert [_unquote(mount["src"][1:-1]) for mount in mounts if "mandatory" not in mount] == [
        str(SAMPLE.resolve()),
        str(Path(sys.base_prefix).resolve()),
        *(
            [str(Path(sys.executable).resolve().parent)]
            if not Path(sys.executable).resolve().is_relative_to(Path(sys.base_prefix).resolve())
            else []
        ),
        # The package folders only, not the rest of their site-packages.
        str(stub_core / "ddigraph_core"),
        *msgspec_mounts,
        # Python reads it to start when it was built without getrandom.
        "/dev/urandom",
    ]
    assert [mount["src"] for mount in mounts if mount.get("mandatory") == "false"] == [
        f'"{library}"' for library in nsjail_config.SYSTEM
    ]


def test_the_jail_runs_the_interpreter_on_the_file(stub_core: Path) -> None:
    text = nsjail_config.config(SAMPLE, huge_tree=True, resolve="fail", **OPTIONS)

    program, arguments = _arguments(text)

    assert program == str(Path(sys.executable).resolve())
    assert arguments[:2] == ["-I", "-c"]
    code = arguments[2]
    compile(code, "<jail>", "exec")
    assert (
        f"sys.path[:0] = {[str(stub_core), str(Path(msgspec.__file__).resolve().parents[1])]!r}"
        in code
    )
    assert f"ddigraph_core.parse({str(SAMPLE.resolve())!r}, 'cdi', dataset_id='study'" in code
    assert "dataset_name='Study', chunk_size=2, resolve='fail', huge_tree=True" in code


def test_each_string_is_escaped_as_protobuf_reads_it() -> None:
    text = 'a "quoted" C:\\new\\path\nand a tab\t, é'

    quoted = nsjail_config._quote(text)

    assert re.fullmatch(_STRING, quoted)
    assert "\n" not in quoted
    assert _unquote(quoted[1:-1]) == text


def test_a_control_character_is_escaped_and_a_space_is_not() -> None:
    assert nsjail_config._quote("\x1f ") == '"\\037 "'


def test_without_ddigraph_core_there_is_no_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "ddigraph_core", None)

    with pytest.raises(ImportError, match="ddigraph_core is not installed"):
        nsjail_config.config(SAMPLE, **OPTIONS)


def test_the_command_writes_the_config(
    stub_core: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "jail.cfg"
    arguments = [str(SAMPLE), "--flavor", "cdi", "--dataset-id", "study", "--chunk-size", "2"]

    assert nsjail_config.main([*arguments, "--dataset-name", "Study", "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == nsjail_config.config(SAMPLE, **OPTIONS)
    assert nsjail_config.main([*arguments, "--memory-mb", "64"]) == 0
    assert "\nrlimit_as: 64\n" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        nsjail_config.main([str(tmp_path / "missing.xml"), "--flavor", "cdi", "--dataset-id", "s"])
    assert "missing.xml" in capsys.readouterr().err


@pytest.mark.skipif(not HAS_CORE, reason="needs ddigraph-core")
def test_the_jailed_code_gives_what_ddigraph_core_gives() -> None:
    """Run outside the jail, the code writes the chunks and the report ddigraph_core gives."""
    ddigraph_core = importlib.import_module("ddigraph_core")

    _program, arguments = _arguments(nsjail_config.config(SAMPLE, **OPTIONS))

    done = subprocess.run([sys.executable, *arguments], capture_output=True, check=True)

    found = msgspec.msgpack.decode(done.stdout, type=tuple[list[bytes], bytes])
    expected = ddigraph_core.parse(
        str(SAMPLE.resolve()), resolve="exact", huge_tree=False, memory_limit=2**30, **OPTIONS
    )
    assert found == expected


@pytest.mark.skipif(
    not HAS_CORE or _nsjail() is None, reason="needs ddigraph-core and a working nsjail"
)
def test_it_reads_the_file_under_nsjail(tmp_path: Path) -> None:
    ddigraph_core = importlib.import_module("ddigraph_core")

    jail = tmp_path / "jail.cfg"
    jail.write_text(nsjail_config.config(SAMPLE, **OPTIONS), encoding="utf-8")

    done = subprocess.run(
        [str(_nsjail()), "--quiet", "--config", str(jail)],
        capture_output=True,
        timeout=180,
        check=False,
    )

    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    found = msgspec.msgpack.decode(done.stdout, type=tuple[list[bytes], bytes])
    expected = ddigraph_core.parse(
        str(SAMPLE.resolve()), resolve="exact", huge_tree=False, memory_limit=2**30, **OPTIONS
    )
    assert found == expected
