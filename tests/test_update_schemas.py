"""Tests for scripts/update_schemas.py: archive, file and vendored families, and the manifest."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "update_schemas.py"


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("update_schemas_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _family(module: ModuleType, served: Path, pins: dict[str, str]) -> object:
    return module.FileFamily(
        family="test-l4",
        description="test files",
        source=served.as_uri(),
        version="1",
        dest_dir="test-l4",
        files={
            name: module.PinnedFile(f"{served.as_uri()}/{name}", sha) for name, sha in pins.items()
        },
    )


@pytest.fixture
def served(tmp_path: Path) -> Path:
    folder = tmp_path / "served"
    folder.mkdir()
    (folder / "a.xsd").write_bytes(b"<xs:schema/>\n")
    (folder / "xml.xsd").write_bytes(b"<xml/>\n")
    return folder


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_file_family_copies_each_pinned_file_and_records_it(
    served: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _script()
    root = tmp_path / "schemas"
    monkeypatch.setattr(module, "SCHEMAS_ROOT", root)
    pins = {name: _sha(served / name) for name in ("a.xsd", "xml.xsd")}
    family = _family(module, served, pins)

    key, entry = module.sync_one_family(family, tmp_path / "cache", False, None)

    assert key == "test-l4"
    assert entry["files"] == pins
    assert entry["urls"] == {name: f"{served.as_uri()}/{name}" for name in pins}
    assert (root / "test-l4" / "a.xsd").read_bytes() == b"<xs:schema/>\n"
    assert module.check_family_manifest(root / "test-l4", pins, "test-l4") == []
    json.dumps(entry)


def test_a_file_family_writes_lf_line_ends_and_pins_the_download(
    served: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _script()
    root = tmp_path / "schemas"
    monkeypatch.setattr(module, "SCHEMAS_ROOT", root)
    (served / "a.xsd").write_bytes(b"<xs:schema>\r\n</xs:schema>\r\n")
    family = _family(module, served, {"a.xsd": _sha(served / "a.xsd")})

    _, entry = module.sync_one_family(family, tmp_path / "cache", False, None)

    copied = root / "test-l4" / "a.xsd"
    assert copied.read_bytes() == b"<xs:schema>\n</xs:schema>\n"
    assert entry["files"] == {"a.xsd": _sha(copied)}


def test_a_file_whose_checksum_is_not_its_pin_is_refused(
    served: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _script()
    root = tmp_path / "schemas"
    monkeypatch.setattr(module, "SCHEMAS_ROOT", root)
    family = _family(module, served, {"a.xsd": "0" * 64})

    with pytest.raises(SystemExit, match="checksum mismatch"):
        module.sync_one_family(family, tmp_path / "cache", False, None)
    assert not (root / "test-l4").exists()
    assert not (tmp_path / "cache" / "test-l4-1" / "a.xsd").exists()


def test_a_cached_file_with_the_pinned_checksum_is_not_downloaded_again(
    served: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _script()
    monkeypatch.setattr(module, "SCHEMAS_ROOT", tmp_path / "schemas")
    family = _family(module, served, {"a.xsd": _sha(served / "a.xsd")})
    module.sync_one_family(family, tmp_path / "cache", False, None)
    (served / "a.xsd").unlink()

    _, entry = module.sync_one_family(family, tmp_path / "cache", False, None)

    assert list(entry["files"]) == ["a.xsd"]


def test_a_file_family_takes_no_archive_checksum(
    served: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _script()
    monkeypatch.setattr(module, "SCHEMAS_ROOT", tmp_path / "schemas")
    family = _family(module, served, {"a.xsd": _sha(served / "a.xsd")})

    with pytest.raises(SystemExit, match="no archive checksum"):
        module.sync_one_family(family, tmp_path / "cache", False, "f" * 64)


def test_the_bundled_families_include_the_experimental_ones() -> None:
    module = _script()

    assert module.FAMILIES["ddi-l4"].dest_dir == "ddi-l4"
    assert set(module.FAMILIES["ddi-l4"].files) == {"lifecycle40.xsd", "xml.xsd"}
    assert module.FAMILIES["ddi-cdi-1.1"].tag == "v1.1beta"


def test_the_dcat_ap_shapes_are_pinned_files_of_release_3_0_1() -> None:
    module = _script()
    family = module.FAMILIES["dcat-ap"]

    assert family.dest_dir == "dcat-ap"
    assert family.version == "3.0.1"
    assert set(family.files) == {"shapes.ttl", "range.ttl"}
    assert all("/3.0.1/releases/3.0.1/" in pin.url for pin in family.files.values())


def test_an_archive_copy_has_lf_line_ends_and_leaves_binary_files_alone(tmp_path: Path) -> None:
    module = _script()
    source = tmp_path / "source"
    (source / "sub").mkdir(parents=True)
    (source / "a.xsd").write_bytes(b"<xs:schema>\r\n</xs:schema>\r\n")
    (source / "sub" / "b.bin").write_bytes(b"\x00\r\n")

    module.copy_tree(source, tmp_path / "dest")

    assert (tmp_path / "dest" / "a.xsd").read_bytes() == b"<xs:schema>\n</xs:schema>\n"
    assert (tmp_path / "dest" / "sub" / "b.bin").read_bytes() == b"\x00\r\n"


def test_ddi_l_is_vendored_so_a_sync_refuses_it_and_all_skips_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _script()
    monkeypatch.setattr(module, "SCHEMAS_ROOT", tmp_path / "schemas")

    with pytest.raises(SystemExit, match="vendored, not synced"):
        module.sync_one_family(module.FAMILIES["ddi-l"], tmp_path / "cache", False, None)
    assert "ddi-l" in module.ALL_FAMILY_KEYS
    assert "ddi-l" not in module.SYNCED_FAMILY_KEYS
    assert not (tmp_path / "schemas").exists()


def test_the_manifest_is_written_after_each_family(
    served: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _script()
    root = tmp_path / "schemas"
    root.mkdir()
    monkeypatch.setattr(module, "SCHEMAS_ROOT", root)
    monkeypatch.setattr(module, "MANIFEST_PATH", root / "manifest.json")
    good = _family(module, served, {"a.xsd": _sha(served / "a.xsd")})
    bad = module.FileFamily(
        family="z-bad",
        description="unreachable",
        source=served.as_uri(),
        version="1",
        dest_dir="z-bad",
        files={"gone.xsd": module.PinnedFile(f"{served.as_uri()}/gone.xsd", "0" * 64)},
    )
    monkeypatch.setattr(module, "FAMILIES", {"test-l4": good, "z-bad": bad})
    monkeypatch.setattr(module, "SYNCED_FAMILY_KEYS", ["test-l4", "z-bad"])
    monkeypatch.setattr(sys, "argv", ["update_schemas.py", "--cache-dir", str(tmp_path / "c")])

    with pytest.raises(SystemExit, match="Failed to download"):
        module.main()

    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert list(manifest) == ["test-l4"]
    assert module.check_family_manifest(root / "test-l4", manifest["test-l4"]["files"], "x") == []


def test_ddi_c_is_pinned_to_its_release_tag() -> None:
    module = _script()

    assert module.FAMILIES["ddi-c"].tag == "2.6"
    assert module.FAMILIES["ddi-c"].branch is None


def test_the_manifest_lists_files_in_the_same_order_on_every_system(tmp_path: Path) -> None:
    module = _script()
    for name in ("codebook.xsd", "XHTML/x.xsd", "ontology/ddi-cdi.ttl", "ontology/DDICDI.ttl"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"x\n")

    assert list(module._hashes(tmp_path)) == [
        "XHTML/x.xsd",
        "codebook.xsd",
        "ontology/DDICDI.ttl",
        "ontology/ddi-cdi.ttl",
    ]


def test_the_manifest_is_written_with_lf_line_ends(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Python on Windows writes CRLF by default, and git then shows the file modified."""
    module = _script()
    monkeypatch.setattr(module, "MANIFEST_PATH", tmp_path / "manifest.json")

    module.write_manifest({"a": {"files": {"x.xsd": "0" * 64}}})

    data = (tmp_path / "manifest.json").read_bytes()
    assert b"\r" not in data
    assert data.endswith(b"}\n")
