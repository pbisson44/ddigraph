"""Tests for ``ddigraph store``: add, list, show, diff, changes, stubs and gc."""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import msgspec
import pytest
from test_store_stubs import holding, referring

from ddigraph import cli, ir
from ddigraph.conform import canonical
from ddigraph.ir.model import Node, Relationship, Text
from ddigraph.schema._generated.model import MODEL_HASH
from ddigraph.store import Store, merkle

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"
REUSABLE = FIXTURES / "reusable_fragments.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"


def _run(capsys: pytest.CaptureFixture[str], *argv: str | Path) -> str:
    capsys.readouterr()
    cli.main([str(arg) for arg in argv])
    return capsys.readouterr().out


def _tree(root: Path) -> dict[str, tuple[bytes, int] | None]:
    """Every file under ``root``, with its bytes and modification time, and every folder."""
    return {
        path.relative_to(root).as_posix(): (
            (path.read_bytes(), path.stat().st_mtime_ns) if path.is_file() else None
        )
        for path in root.rglob("*")
    }


@pytest.fixture
def store(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    """A store holding two generations of ``codebook``: the Codebook fixture, then another."""
    root = tmp_path / "store"
    _run(capsys, "store", "add", CODEBOOK, "--dataset-id", "codebook", "--store", root)
    _run(capsys, "store", "add", REUSABLE, "--dataset-id", "codebook", "--store", root)
    return root


def test_add_writes_a_generation_and_prints_its_number_and_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "store"

    out = _run(capsys, "store", "add", LIFECYCLE, "--store", root)

    assert out == "Generation 1 of dataset 'fragment_instance': 7 nodes, 6 relationships\n"
    assert Store(root).head("fragment_instance") == 1
    expected = ir.parse(LIFECYCLE, dataset_id="fragment_instance")
    assert canonical(Store(root).read("fragment_instance")) == canonical(expected)


def test_add_passes_its_options_and_half_the_memory_limit_to_each_sort(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []
    real_parse, real_write = ir.parse, Store.write

    def parse(path: Path, **kwargs: Any) -> Iterator[ir.GraphChunk]:
        calls.append({"path": path, **kwargs, "report": type(kwargs["report"]).__name__})
        return real_parse(path, **kwargs)

    def write(self: Store, dataset_id: str, chunks: Any, *, memory_limit: int) -> int:
        calls.append({"root": self.root, "dataset_id": dataset_id, "memory_limit": memory_limit})
        return real_write(self, dataset_id, chunks, memory_limit=memory_limit)

    monkeypatch.setattr(ir, "parse", parse)
    monkeypatch.setattr(Store, "write", write)
    monkeypatch.setenv("DDIGRAPH_STORE_DIR", str(tmp_path / "from-env"))

    _run(
        capsys,
        *("store", "add", CODEBOOK, "--dataset-id", " cb ", "--flavor", "codebook"),
        *("--resolve", "latest-declared", "--memory-limit", "64", "--dataset-name", "Survey"),
    )

    half = 32 * 2**20
    assert calls == [
        {
            "path": str(CODEBOOK.resolve()),
            "flavor": "codebook",
            "dataset_id": "cb",
            "dataset_name": "Survey",
            "chunk_size": 200,
            "recover": True,
            "huge_tree": False,
            "resolve": "latest-declared",
            "report": "ParseReport",
            "memory_limit": half,
            "engine": "auto",
        },
        {"root": tmp_path / "from-env", "dataset_id": "cb", "memory_limit": half},
    ]


def test_add_of_a_file_the_frontend_refuses_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "store"
    _run(capsys, "store", "add", LIFECYCLE, "--store", root)
    before = _tree(root)

    other = tmp_path / "fragment_instance.xml"
    other.write_text("<html/>", encoding="utf-8")
    with pytest.raises(SystemExit, match="html"):
        _run(capsys, "store", "add", other, "--store", root)
    with pytest.raises(SystemExit, match="not in the file"):
        _run(
            capsys,
            *("store", "add", FIXTURES / "ir_cdi_valid.xml", "--resolve", "fail"),
            *("--dataset-id", "fragment_instance", "--store", root),
        )

    assert _tree(root) == before


def test_a_refused_add_to_a_new_store_leaves_only_the_lock_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit, match="not in the file"):
        _run(
            capsys,
            *("store", "add", FIXTURES / "ir_cdi_valid.xml", "--resolve", "fail"),
            *("--store", tmp_path / "store"),
        )

    assert list(_tree(tmp_path)) == ["store", "store/ir_cdi_valid", "store/ir_cdi_valid/LOCK"]
    assert _run(capsys, "store", "list", "--store", tmp_path / "store") == (
        f"No datasets in {tmp_path / 'store'}\n"
    )


def test_add_of_a_file_whose_name_is_too_long_for_a_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    name = (  # 98 characters, which take 294 bytes once encoded: too long for a file name
        "STATISTICS_CANADA_LABOUR_FORCE_SURVEY_PUBLIC_USE_MICRODATA_FILE"
        "_JANUARY_2024_ENGLISH_VERSION_FINAL"
    )
    path = tmp_path / f"{name}.xml"
    path.write_bytes(LIFECYCLE.read_bytes())

    out = _run(capsys, "store", "add", path, "--store", tmp_path / "store")

    assert out == f"Generation 1 of dataset {name!r}: 7 nodes, 6 relationships\n"
    assert _run(capsys, "store", "list", "--store", tmp_path / "store") == (
        f"{name}: HEAD 1, 1 generations\n"
    )
    shown = json.loads(_run(capsys, "store", "show", name, "--store", tmp_path / "store"))
    assert shown["dataset_id"] == name


def test_add_names_the_dataset_as_load_does(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The file name's trailing no-break space is stripped, as load strips it."""
    path = tmp_path / "survey\u00a0.xml"
    path.write_bytes(LIFECYCLE.read_bytes())

    out = _run(capsys, "store", "add", path, "--store", tmp_path / "store")

    assert out == "Generation 1 of dataset 'survey': 7 nodes, 6 relationships\n"


def test_add_strict_parsing_refuses_what_a_strict_load_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Conflicting keys, and an XML syntax error, are refused before a generation is written."""
    root = tmp_path / "store"
    broken = tmp_path / "broken.xml"
    text = LIFECYCLE.read_text(encoding="utf-8").rstrip()
    broken.write_text(text[: text.rindex("</")], encoding="utf-8")  # no closing root tag

    with pytest.raises(SystemExit, match="3 elements claim the key of an earlier element"):
        _run(capsys, "store", "add", CODEBOOK, "--strict-parsing", "--store", root)
    # One line naming the file and the line, not lxml's traceback. A Windows
    # path holds backslashes, so it is escaped before it goes in the regex.
    one_line = rf"^{re.escape(str(broken))}: not well-formed XML: .*, line \d+"
    with pytest.raises(SystemExit, match=one_line):
        _run(capsys, "store", "add", broken, "--strict-parsing", "--store", root)

    assert Store(root).datasets() == []
    assert _run(capsys, "store", "add", LIFECYCLE, "--strict-parsing", "--store", root) == (
        "Generation 1 of dataset 'fragment_instance': 7 nodes, 6 relationships\n"
    )
    assert _run(capsys, "store", "add", CODEBOOK, "--no-strict-parsing", "--store", root) == (
        "Generation 1 of dataset 'codebook_sample': 52 nodes, 20 relationships\n"
    )
    assert _run(capsys, "store", "add", broken, "--store", root).startswith("Generation 1 of")


def test_add_names_the_dataset_node_with_dataset_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "store"

    _run(capsys, "store", "add", LIFECYCLE, "--dataset-name", "Labour survey", "--store", root)

    [dataset] = next(Store(root).read("fragment_instance")).nodes
    assert dataset.properties["name"] == Text("Labour survey")


def test_add_of_a_dataset_another_process_writes_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "store"

    with (
        Store(root).lock("fragment_instance"),
        pytest.raises(SystemExit, match="Another process is writing dataset 'fragment_instance'"),
    ):
        _run(capsys, "store", "add", LIFECYCLE, "--store", root)
    with (
        Store(root).lock("codebook"),
        pytest.raises(SystemExit, match="Another process is writing dataset 'codebook'"),
    ):
        _run(capsys, "store", "gc", "codebook", "--keep", "0", "--store", root)


def test_list_prints_each_dataset_with_its_head(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _run(capsys, "store", "add", LIFECYCLE, "--dataset-id", "Ä/b", "--store", store)

    out = _run(capsys, "store", "list", "--store", store)

    assert out == "codebook: HEAD 2, 2 generations\nÄ/b: HEAD 1, 1 generations\n"


def test_list_skips_a_folder_whose_head_is_not_the_stores(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Such as git's, in a store kept in git, or one that names no generation the folder has."""
    for name, head in ((".git", "ref: refs/heads/main\n"), ("notes", "7\n")):
        (store / name).mkdir()
        (store / name / "HEAD").write_text(head, encoding="ascii")

    assert _run(capsys, "store", "list", "--store", store) == "codebook: HEAD 2, 2 generations\n"


def test_list_of_a_damaged_manifest_stops_with_a_message(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (store / "codebook" / "000001" / "MANIFEST.json").write_text("{", encoding="utf-8")

    with pytest.raises(SystemExit, match=r"MANIFEST\.json is no manifest: the store is damaged"):
        _run(capsys, "store", "list", "--store", store)


def test_list_of_an_empty_store_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DDIGRAPH_STORE_DIR", raising=False)

    assert _run(capsys, "store", "list") == "No datasets in ddigraph-store\n"
    assert list(tmp_path.iterdir()) == []


def test_show_prints_a_generations_manifest(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    head = json.loads(_run(capsys, "store", "show", "codebook", "--store", store))
    first = json.loads(
        _run(capsys, "store", "show", "codebook", "--generation", "1", "--store", store)
    )

    for shown, number in ((head, 2), (first, 1)):
        manifest = json.loads((store / "codebook" / f"{number:06d}" / "MANIFEST.json").read_text())
        assert len(manifest.pop("buckets")) == 4096  # left out: MANIFEST.json holds them
        assert shown == manifest
        assert shown["root"] == merkle.root(Store(store).buckets("codebook", number))
    assert (head["number"], first["number"]) == (2, 1)
    assert head["model_hash"] == MODEL_HASH


def test_show_as_of_a_time_prints_the_generation_then_current(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    created = [generation.created for generation in Store(store).generations("codebook")]

    def shown(when: str) -> int:
        out = _run(capsys, "store", "show", "codebook", "--as-of", when, "--store", store)
        number: int = json.loads(out)["number"]
        return number

    assert shown(created[0].isoformat()) == 1
    assert shown((created[1] - timedelta(microseconds=1)).isoformat()) == 1
    with pytest.raises(SystemExit, match="no generation of dataset 'codebook' created at or"):
        shown((created[0] - timedelta(seconds=1)).isoformat())
    with pytest.raises(SystemExit):
        _run(capsys, "store", "show", "codebook", "--as-of", "yesterday", "--store", store)
    with pytest.raises(SystemExit):
        _run(
            capsys,
            *("store", "show", "codebook", "--as-of", created[0].isoformat()),
            *("--generation", "1", "--store", store),
        )


@pytest.fixture
def five_hours_behind_utc() -> Iterator[None]:
    """Make the local time zone UTC-5, so a naive time read as local time is 5 hours late."""
    if not hasattr(time, "tzset"):
        pytest.skip("only POSIX can change the local time zone of a running process")
    before = os.environ.get("TZ")
    os.environ["TZ"] = "EST5"
    time.tzset()
    yield
    if before is None:
        del os.environ["TZ"]
    else:
        os.environ["TZ"] = before
    time.tzset()


@pytest.mark.usefixtures("five_hours_behind_utc")
def test_show_as_of_a_time_with_no_offset_takes_it_as_utc(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    created = [g.created.replace(tzinfo=None) for g in Store(store).generations("codebook")]

    def shown(when: str) -> int:
        out = _run(capsys, "store", "show", "codebook", "--as-of", when, "--store", store)
        number: int = json.loads(out)["number"]
        return number

    assert shown(created[0].isoformat()) == 1
    assert shown(created[1].isoformat()) == 2
    with pytest.raises(SystemExit, match="no generation of dataset 'codebook' created at or"):
        shown((created[0] - timedelta(microseconds=1)).isoformat())


def test_show_json_prints_the_graph_as_export_json_does(
    store: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for path, generation in ((CODEBOOK, "1"), (REUSABLE, "2")):
        exported = tmp_path / f"{path.stem}.json"
        _run(capsys, "export", path, "--format", "json", "-o", exported, "--dataset-id", "codebook")
        out = _run(
            capsys,
            *("store", "show", "codebook", "--generation", generation, "--json", "--store", store),
        )

        assert json.loads(out) == json.loads(exported.read_text(encoding="utf-8"))


def test_show_json_of_a_graph_with_no_relationships(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    minimal = FIXTURES / "cdi_valid_minimal.xml"
    exported = tmp_path / "minimal.json"
    _run(capsys, "store", "add", minimal, "--store", tmp_path / "store")
    _run(capsys, "export", minimal, "--format", "json", "-o", exported)

    out = _run(
        capsys, "store", "show", "cdi_valid_minimal", "--json", "--store", tmp_path / "store"
    )

    assert json.loads(out) == json.loads(exported.read_text(encoding="utf-8"))


def test_show_json_of_a_damaged_segment_stops_with_a_message(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    nodes = store / "codebook" / "000001" / "nodes.seg"
    nodes.write_bytes(nodes.read_bytes().replace(b"codebook_sample.xml", b"codebook_sampl3.xml"))

    with pytest.raises(SystemExit, match=r"nodes\.seg does not match its manifest"):
        _run(capsys, "store", "show", "codebook", "--generation", "1", "--json", "--store", store)

    assert capsys.readouterr().out.endswith("\n")


def test_show_of_a_generation_the_store_lacks(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit, match="no generation 3 of dataset 'codebook'"):
        _run(capsys, "store", "show", "codebook", "--generation", "3", "--store", store)
    with pytest.raises(SystemExit, match="no generation HEAD of dataset 'absent'"):
        _run(capsys, "store", "show", "absent", "--store", store)


def test_diff_prints_the_counts_or_the_rows(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    delta = Store(store).diff("codebook", 1, 2)

    out = _run(capsys, "store", "diff", "codebook", "1", "2", "--store", store)
    rows = json.loads(
        _run(capsys, "store", "diff", "codebook", "1", "2", "--json", "--store", store)
    )

    assert out == (
        f"Nodes: {len(delta.added)} added, {len(delta.removed)} removed, "
        f"{len(delta.changed)} changed\n"
        f"Relationships: {len(delta.added_relationships)} added, "
        f"{len(delta.removed_relationships)} removed\n"
    )
    assert delta.added and delta.removed and delta.changed
    assert [row["key"] for row in rows["added"]] == [node.key for node in delta.added]
    assert [row["key"] for row in rows["removed"]] == [node.key for node in delta.removed]
    assert [row["key"] for row in rows["changed"]] == [node.key for node in delta.changed]
    for name in ("added_relationships", "removed_relationships"):
        edges = getattr(delta, name)
        assert [(row["start"], row["type"], row["end"], row["ordinal"]) for row in rows[name]] == [
            (rel.start, rel.type, rel.end, rel.ordinal) for rel in edges
        ]
    assert _run(capsys, "store", "diff", "codebook", "2", "2", "--store", store) == (
        "Nodes: 0 added, 0 removed, 0 changed\nRelationships: 0 added, 0 removed\n"
    )
    with pytest.raises(SystemExit, match="no generation 9"):
        _run(capsys, "store", "diff", "codebook", "1", "9", "--store", store)


def _decoded(line: str) -> tuple[str, Node | Relationship]:
    """A line of ``store changes --json``, decoded back into its row."""
    found = json.loads(line)
    row = json.dumps(found["row"])
    if found["change"].endswith("relationship"):
        return found["change"], msgspec.json.decode(row, type=Relationship)
    return found["change"], msgspec.json.decode(row, type=Node)


def test_changes_prints_the_counts_or_one_row_per_line_then_the_generation_and_root(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _run(capsys, "store", "add", LIFECYCLE, "--dataset-id", "codebook", "--store", store)
    rows = list(Store(store).diff_rows("codebook", 1, 3))
    counts = _run(capsys, "store", "diff", "codebook", "1", "3", "--store", store)

    out = _run(capsys, "store", "changes", "codebook", "--since", "1", "--store", store)
    lines = _run(
        capsys, "store", "changes", "codebook", "--since", "1", "--json", "--store", store
    ).splitlines()
    to = _run(
        capsys,
        "store",
        "changes",
        "codebook",
        "--since",
        "1",
        "--to",
        "2",
        "--json",
        "--store",
        store,
    )

    assert out == counts
    assert [_decoded(line) for line in lines[:-1]] == rows
    assert {change for change, _row in rows} == {
        "added",
        "removed",
        "changed",
        "removed_relationship",
        "added_relationship",
    }
    assert json.loads(lines[-1]) == {
        "generation": 3,
        "root": Store(store).manifest("codebook").root,
    }
    assert [_decoded(line) for line in to.splitlines()[:-1]] == list(
        Store(store).diff_rows("codebook", 1, 2)
    )
    assert json.loads(to.splitlines()[-1])["generation"] == 2


def test_changes_since_0_gives_the_whole_generation_as_added_rows(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = _run(
        capsys,
        "store",
        "changes",
        "codebook",
        "--since",
        "0",
        "--to",
        "1",
        "--json",
        "--store",
        store,
    ).splitlines()

    rows = [_decoded(line) for line in lines[:-1]]
    assert rows[0][1].label == "Dataset"  # type: ignore[union-attr]
    assert {change for change, _row in rows} == {"added", "added_relationship"}
    nodes = [row for _change, row in rows if isinstance(row, Node)]
    rels = [row for _change, row in rows if isinstance(row, Relationship)]
    assert canonical([ir.GraphChunk(nodes, rels)]) == canonical(Store(store).read("codebook", 1))
    assert json.loads(lines[-1]) == {
        "generation": 1,
        "root": Store(store).manifest("codebook", 1).root,
    }
    out = _run(capsys, "store", "changes", "codebook", "--since", "0", "--store", store)
    assert out.startswith(f"Nodes: {Store(store).manifest('codebook').nodes.rows} added, 0 removed")


def test_changes_of_a_generation_the_store_lacks(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for argv in (("--since", "9"), ("--since", "1", "--to", "9")):
        with pytest.raises(SystemExit, match="no generation 9 of dataset 'codebook'"):
            _run(capsys, "store", "changes", "codebook", *argv, "--store", store)
    with pytest.raises(SystemExit):
        _run(capsys, "store", "changes", "codebook", "--store", store)  # --since is required


def test_stubs_prints_each_open_stub_and_who_holds_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "store"
    Store(root).write("a", referring(), memory_limit=1 << 24)
    [stub] = Store(root).stubs("a")
    assert stub.held_by == ()
    lonely = _run(capsys, "store", "stubs", "a", "--store", root)
    Store(root).write("b", holding(), memory_limit=1 << 24)

    out = _run(capsys, "store", "stubs", "a", "--store", root)
    found = json.loads(_run(capsys, "store", "stubs", "a", "--json", "--store", root))

    assert lonely == f"Concept {stub.identity} (not_in_file): held by no other dataset\n"
    assert out == f"Concept {stub.identity} (not_in_file): held by b\n"
    assert found == [
        {
            "key": stub.key,
            "label": "Concept",
            "identity": stub.identity,
            "reason": "not_in_file",
            "held_by": ["b"],
        }
    ]
    assert _run(capsys, "store", "stubs", "b", "--store", root) == "Dataset 'b' has no open stubs\n"
    assert _run(capsys, "store", "stubs", "b", "--json", "--store", root) == "[]\n"
    with pytest.raises(SystemExit, match="no generation HEAD of dataset 'absent'"):
        _run(capsys, "store", "stubs", "absent", "--store", root)


def test_gc_removes_all_but_the_newest_generations(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(capsys, "store", "gc", "codebook", "--keep", "1", "--store", store) == (
        "Removed generation folders 1 of dataset 'codebook'\n"
    )
    assert _run(capsys, "store", "gc", "codebook", "--keep", "1", "--store", store) == (
        "Nothing to remove from dataset 'codebook'\n"
    )
    assert [g.number for g in Store(store).generations("codebook")] == [2]
    assert _run(capsys, "store", "list", "--store", store) == "codebook: HEAD 2, 1 generations\n"
    with pytest.raises(SystemExit, match="keep must be 0 or more"):
        _run(capsys, "store", "gc", "codebook", "--keep", "-1", "--store", store)
    with pytest.raises(SystemExit):
        _run(capsys, "store", "gc", "codebook", "--store", store)  # --keep is required


def test_only_add_and_gc_write(store: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = _tree(store)

    _run(capsys, "store", "list", "--store", store)
    _run(capsys, "store", "show", "codebook", "--store", store)
    _run(capsys, "store", "show", "codebook", "--json", "--generation", "1", "--store", store)
    _run(capsys, "store", "diff", "codebook", "1", "2", "--json", "--store", store)
    _run(capsys, "store", "changes", "codebook", "--since", "1", "--json", "--store", store)
    _run(capsys, "store", "changes", "codebook", "--since", "0", "--store", store)
    _run(capsys, "store", "stubs", "codebook", "--store", store)
    for argv in (
        ("show", "absent"),
        ("diff", "absent", "1", "2"),
        ("changes", "absent", "--since", "0"),
        ("stubs", "absent"),
    ):
        with pytest.raises(SystemExit):
            _run(capsys, "store", *argv, "--store", store)

    assert _tree(store) == before
    assert sorted(path.name for path in store.iterdir()) == ["codebook"]


def test_the_store_option_and_setting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DDIGRAPH_STORE_DIR", str(tmp_path / "env"))
    parser = cli.build_parser()

    from_env = cli._settings_from_args(parser.parse_args(["store", "list"]))
    from_flag = cli._settings_from_args(
        parser.parse_args(["store", "list", "--store", str(tmp_path / "flag")])
    )

    assert from_env.store_dir == tmp_path / "env"
    assert from_flag.store_dir == tmp_path / "flag"
