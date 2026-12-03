import os
from pathlib import Path

import pytest

from ddigraph.paths import validate_readable_xml_path


def test_validate_readable_xml_path_rejects_unreadable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Paths without user read permission should be rejected."""

    xml_file = tmp_path / "data.xml"
    xml_file.write_text("<root />")
    xml_file.chmod(0)

    monkeypatch.setattr(os, "access", lambda path, mode: False)

    with pytest.raises(ValueError):
        validate_readable_xml_path(xml_file)


def test_validate_readable_xml_path_accepts_windows_readonly_when_readable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Windows readonly attribute should still be accepted when file is readable."""

    xml_file = tmp_path / "data.xml"
    xml_file.write_text("<root />")
    expected_path = xml_file.resolve()

    monkeypatch.setattr(os, "access", lambda path, mode: True)

    assert validate_readable_xml_path(xml_file) == expected_path


@pytest.mark.parametrize("error", [PermissionError("denied"), OSError("device gone")])
def test_validate_readable_xml_path_refuses_a_file_it_cannot_open(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, error: OSError
) -> None:
    """A file the OS lists as readable can still fail to open: a lock, a vanished device."""
    xml_file = tmp_path / "data.xml"
    xml_file.write_text("<root />")

    def refuse(self: Path, *args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr(Path, "open", refuse)

    with pytest.raises(ValueError, match="must reference a readable file") as caught:
        validate_readable_xml_path(xml_file)
    assert caught.value.__cause__ is error


def test_schemas_root_says_when_no_schemas_are_found(tmp_path: Path) -> None:
    """With neither the packaged copy nor a checkout, the error names what is missing."""
    from ddigraph.resources import _find_first_existing

    with pytest.raises(FileNotFoundError, match="No schema resources found"):
        _find_first_existing(tmp_path / "packaged", tmp_path / "checkout")
    assert _find_first_existing(tmp_path / "missing", tmp_path) == tmp_path
