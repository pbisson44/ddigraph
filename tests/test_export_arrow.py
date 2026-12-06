"""``ddigraph export --format arrow``: the CSV export's two tables as Arrow IPC files.

The tests that read Arrow skip without pyarrow (the ``arrow`` extra).
"""

from __future__ import annotations

import builtins
import csv
from pathlib import Path
from typing import Any

import pytest
from test_export_neo4j_import import tricky

from ddigraph import cli
from ddigraph.exporter import NODE_COLUMNS, RELATIONSHIP_COLUMNS, export

FIXTURES = Path(__file__).parent / "fixtures"
ALL = sorted(FIXTURES.glob("*.xml"))


@pytest.fixture
def pa() -> Any:
    """The pyarrow module; the test skips without it."""
    return pytest.importorskip("pyarrow")


def _read(pa: Any, path: Path) -> Any:
    """Return the table of an Arrow IPC file, read into memory and the file closed."""
    with pa.OSFile(str(path), "rb") as source:
        return pa.ipc.open_file(source).read_all()


def _csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or ()), list(reader)


def _cell(value: object) -> str:
    """Return a value as the CSV export writes it: None empty, a list joined with ``|``."""
    if value is None:
        return ""
    if isinstance(value, list):
        return "|".join(str(item) for item in value)
    return str(value)


@pytest.mark.parametrize("fixture", [*ALL, None], ids=lambda p: p.stem if p else "tricky")
def test_the_tables_hold_the_rows_of_the_csv_export(
    pa: Any, fixture: Path | None, tmp_path: Path
) -> None:
    path = fixture or tricky(tmp_path)
    by_csv = export(path, tmp_path / "csv", format="csv")
    by_arrow = export(path, tmp_path / "arrow", format="arrow")

    assert (by_arrow.format, by_arrow.path) == ("arrow", tmp_path / "arrow")
    assert (by_arrow.nodes, by_arrow.relationships) == (by_csv.nodes, by_csv.relationships)
    for name in ("nodes", "relationships"):
        columns, rows = _csv_rows(tmp_path / "csv" / f"{name}.csv")
        table = _read(pa, tmp_path / "arrow" / f"{name}.arrow")
        assert table.column_names == columns
        assert [
            {key: _cell(value) for key, value in row.items()} for row in table.to_pylist()
        ] == rows


def test_a_list_stays_a_list_and_a_number_a_number(pa: Any, tmp_path: Path) -> None:
    export(tricky(tmp_path), tmp_path / "out", format="arrow")
    nodes = _read(pa, tmp_path / "out" / "nodes.arrow")
    relationships = _read(pa, tmp_path / "out" / "relationships.arrow")

    assert tuple(nodes.column_names[: len(NODE_COLUMNS)]) == NODE_COLUMNS
    assert tuple(relationships.column_names[: len(RELATIONSHIP_COLUMNS)]) == RELATIONSHIP_COLUMNS
    assert nodes.schema.field("line").type == pa.int64()
    assert nodes.schema.field("fielded_languages").type == pa.list_(pa.string())
    assert relationships.schema.field("ordinal").type == pa.int64()
    assert ["fr", "en"] in nodes.column("fielded_languages").to_pylist()


def test_the_export_makes_the_folder_and_its_parents(pa: Any, tmp_path: Path) -> None:
    folder = tmp_path / "new" / "arrow"
    export(FIXTURES / "cdi_sample.xml", folder, format="arrow")
    export(FIXTURES / "cdi_sample.xml", folder, format="arrow")

    assert sorted(path.name for path in folder.iterdir()) == ["nodes.arrow", "relationships.arrow"]


def test_the_cli_writes_the_two_files(
    pa: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["export", str(FIXTURES / "cdi_sample.xml"), "--format", "arrow", "-o", str(tmp_path)])

    assert capsys.readouterr().out.splitlines()[1] == "Format: arrow"
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "nodes.arrow",
        "relationships.arrow",
    ]


def test_missing_pyarrow_gives_an_actionable_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The format needs an extra; say which one, and write nothing."""
    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "pyarrow" or name.startswith("pyarrow."):
            raise ImportError("no pyarrow")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(ImportError, match=r'pip install "ddigraph\[arrow\]"'):
        export(FIXTURES / "cdi_sample.xml", tmp_path / "out", format="arrow")
    assert not (tmp_path / "out").exists()
