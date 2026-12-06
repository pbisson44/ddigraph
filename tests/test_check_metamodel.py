"""Tests for ``scripts/check_metamodel.py``: the commands it builds and its exit code.

The check itself needs uv and the network, so these tests put a fake ``uvx``
first on PATH. It records each command it is given, with the lint
configuration, and fails the one ``FAKE_UVX_FAIL`` names.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from ddigraph.mm.model import EXPERIMENTAL_MODEL_FLAVORS, MODEL_DIR, MODEL_FLAVORS

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import check_metamodel  # noqa: E402

_FAKE = """\
import json, os, sys
args = sys.argv[1:]
config = args[args.index("--config") + 1] if "--config" in args else None
with open(os.environ["FAKE_UVX_LOG"], "a", encoding="utf-8") as log:
    text = open(config, encoding="utf-8").read() if config else None
    log.write(json.dumps({"args": args, "config": text}) + "\\n")
failing = os.environ.get("FAKE_UVX_FAIL")
if failing == args[2] + " " + os.path.basename(args[-1]):
    print("the fake uvx failed", file=sys.stderr)
    sys.exit(3)
"""


@pytest.fixture
def fake_uvx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Put a fake ``uvx`` first on PATH; return the log it writes."""
    folder = tmp_path / "bin"
    folder.mkdir()
    script = folder / "fake_uvx.py"
    script.write_text(_FAKE, encoding="utf-8")
    if os.name == "nt":
        (folder / "uvx.cmd").write_text(f'@"{sys.executable}" -I "{script}" %*\n')
    else:
        launcher = folder / "uvx"
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" -I "{script}" "$@"\n')
        launcher.chmod(0o755)
    log = tmp_path / "uvx.log"
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("FAKE_UVX_LOG", str(log))
    monkeypatch.delenv("FAKE_UVX_FAIL", raising=False)
    return log


def _calls(log: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def test_the_check_lints_and_generates_each_model_file(
    fake_uvx: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert check_metamodel.main([]) == 0

    calls = _calls(fake_uvx)
    models = [str(MODEL_DIR / f"{flavor}.yaml") for flavor in MODEL_FLAVORS]
    models += [str(MODEL_DIR / f"{flavor}.yaml") for flavor in EXPERIMENTAL_MODEL_FLAVORS]
    expected: list[list[str]] = []
    for model in models:
        expected.append(["--from", "linkml==1.12.1", "linkml-lint", "--config", "CONFIG", model])
        for tool in ("gen-yaml", "gen-shacl", "gen-owl"):
            expected.append(["--from", "linkml==1.12.1", tool, model])
    args = [list(call["args"]) for call in calls]  # type: ignore[call-overload]
    for found in args:
        if "--config" in found:
            found[found.index("--config") + 1] = "CONFIG"
    assert args == expected
    configs = {call["config"] for call in calls if call["config"] is not None}
    assert configs == {check_metamodel.LINT_CONFIG}
    out = capsys.readouterr().out
    assert "ok      gen-owl cdi11.yaml" in out
    assert out.endswith("20 of 20 commands passed\n")


def test_the_lint_turns_off_only_the_rules_the_model_breaks_by_design() -> None:
    yaml = pytest.importorskip("yaml")
    config = yaml.safe_load(check_metamodel.LINT_CONFIG)

    assert config["extends"] == "recommended"
    assert config["rules"] == {
        name: {"level": "disabled"}
        for name in ("recommended", "standard_naming", "canonical_prefixes")
    }


def test_a_failing_command_fails_the_check_and_the_rest_still_run(
    fake_uvx: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FAKE_UVX_FAIL", "gen-shacl lifecycle.yaml")

    assert check_metamodel.main([]) == 1

    assert len(_calls(fake_uvx)) == 20
    out = capsys.readouterr().out
    assert "FAILED  gen-shacl lifecycle.yaml (exit 3)\nthe fake uvx failed" in out
    assert out.endswith("19 of 20 commands passed\n")


def test_without_uvx_the_check_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))

    assert check_metamodel.main([]) == 2
    assert "uvx is not on PATH" in capsys.readouterr().err
