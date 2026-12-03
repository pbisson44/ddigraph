"""Tests for ``scripts/check_sdist.py``, the sdist contents check CI runs."""

from __future__ import annotations

import io
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import check_sdist


def _sdist(folder: Path, names: list[str]) -> Path:
    """Write a gzipped tar holding an empty file at each of ``names``."""
    archive = folder / "ddigraph-0.0.0.tar.gz"
    with tarfile.open(archive, "w:gz") as sdist:
        for name in names:
            sdist.addfile(tarfile.TarInfo(f"ddigraph-0.0.0/{name}"), io.BytesIO(b""))
    return archive


def test_a_complete_sdist_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _sdist(tmp_path, list(check_sdist.REQUIRED))

    assert check_sdist.main([str(tmp_path)]) == 0
    assert "all 7 required files present" in capsys.readouterr().out


def test_a_missing_file_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    archive = _sdist(tmp_path, [name for name in check_sdist.REQUIRED if name != "NOTICE"])

    assert check_sdist.missing_files(archive) == ["NOTICE"]
    assert check_sdist.main([str(archive)]) == 1
    assert "lacks: NOTICE" in capsys.readouterr().err


def test_a_folder_must_hold_exactly_one_sdist(tmp_path: Path) -> None:
    assert check_sdist.main([str(tmp_path)]) == 1
    assert check_sdist.main([]) == 2
