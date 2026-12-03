"""Steps for features/store.feature."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from pytest_bdd import given, parsers, scenarios, then, when

from bdd.bdd_support import FIXTURES
from ddigraph import ir
from ddigraph.ir.model import Text
from ddigraph.store import Delta, Store

scenarios("features/store.feature")

#: The memory a store write may use, in bytes.
MEMORY = 256 * 1024 * 1024


@dataclass
class Stored:
    """A dataset kept in a store, and the generations written so far."""

    store: Store
    path: Path
    dataset: str
    generations: list[int] = field(default_factory=list)

    def write(self) -> None:
        chunks = ir.parse(self.path, dataset_id=self.dataset)
        self.generations.append(self.store.write(self.dataset, chunks, memory_limit=MEMORY))

    def delta(self) -> Delta:
        old, new = self.generations[-2:]
        return self.store.diff(self.dataset, old, new)


@given(
    parsers.parse('a copy of "{name}" stored as dataset "{dataset}"'),
    target_fixture="stored",
)
def stored_copy(name: str, dataset: str, tmp_path: Path) -> Stored:
    # One path for both writes: each node records the file it came from.
    path = tmp_path / f"{dataset}.xml"
    shutil.copy(FIXTURES / name, path)
    stored = Stored(Store(tmp_path / "store"), path, dataset)
    stored.write()
    return stored


@when(parsers.parse('I change the label "{old}" to "{new}" and store it again'))
def change_and_store(stored: Stored, old: str, new: str) -> None:
    text = stored.path.read_text(encoding="utf-8")
    assert f">{old}<" in text
    stored.path.write_text(text.replace(f">{old}<", f">{new}<", 1), encoding="utf-8")
    stored.write()


@then(parsers.parse('the store has {count:d} generations of "{dataset}"'))
def generations(stored: Stored, count: int, dataset: str) -> None:
    assert len(stored.store.generations(dataset)) == count


@then(parsers.parse('the difference holds {count:d} changed node, labelled "{label}"'))
def changed(stored: Stored, count: int, label: str) -> None:
    delta = stored.delta()
    assert len(delta.changed) == count
    assert [node.properties.get("label") for node in delta.changed] == [Text(label)]


@then("the difference adds and removes nothing")
def nothing_else(stored: Stored) -> None:
    delta = stored.delta()
    assert not (delta.added or delta.removed)
    assert not (delta.added_relationships or delta.removed_relationships)
