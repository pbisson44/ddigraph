"""The tag names in a DDI-L file cannot change what a load sends to Neo4j.

Neo4j cannot take a label or a relationship type as a parameter, so a writer
puts both into the statement text, and a fragment's element type and a
reference's tag come from the input. An XML name may hold ``-`` and ``.``,
and a crafted one must never change what a statement does.

A load reads the file with :func:`ddigraph.ir.parse` and writes it with the
Neo4j lens, whose statements are generated from the mapping spec. These
tests load hostile files through a recording driver: either the frontend
refuses the file before anything is sent, or every statement sent is one of
the lens's own, so no name from the file reaches a statement.
"""

from __future__ import annotations

import re
import string
import tempfile
from pathlib import Path
from typing import Any, cast

from hypothesis import HealthCheck, given, settings, strategies as st
from neo4j import Driver

from ddigraph import api
from ddigraph.config import Settings
from ddigraph.lens import neo4j as neo4j_lens
from ddigraph.schema._generated import model

#: Every statement a load may send to a database holding nothing yet.
_LENS_STATEMENTS = frozenset(
    {
        *model.NODE_CYPHER.values(),
        *model.STUB_CYPHER.values(),
        *model.RELATIONSHIP_CYPHER.values(),
        neo4j_lens._DATASET_PROVENANCE,
        neo4j_lens._MEMBERSHIP,
        neo4j_lens._STORED_LABELS,
        neo4j_lens._STORED_KEYS,
        neo4j_lens._DROP_MARKER,
    }
)
_SAFE_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class _Result:
    def __iter__(self) -> Any:
        return iter(())

    def consume(self) -> None:
        return None


class _Transaction:
    def __init__(self, log: list[str]) -> None:
        self._log = log

    def run(self, query: str, **_parameters: Any) -> _Result:
        self._log.append(query)
        return _Result()


class _Session:
    def __init__(self, driver: _RecordingDriver) -> None:
        self._driver = driver

    def __enter__(self) -> _Session:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute_write(self, fn: Any, *args: Any) -> Any:
        return fn(_Transaction(self._driver.log), *args)

    def execute_read(self, fn: Any, *args: Any) -> Any:
        return fn(_Transaction(self._driver.log), *args)


class _RecordingDriver:
    """A sync driver over an empty database that records every statement."""

    def __init__(self) -> None:
        self.log: list[str] = []

    def session(self, **_kwargs: object) -> _Session:
        return _Session(self)


def _ident(ddi_id: str) -> str:
    return f"<r:Agency>test.org</r:Agency><r:ID>{ddi_id}</r:ID><r:Version>1</r:Version>"


def _ref(tag: str, ddi_id: str, kind: str) -> str:
    return f"<d:{tag}>{_ident(ddi_id)}<r:TypeOfObject>{kind}</r:TypeOfObject></d:{tag}>"


def _document(element_type: str, ref_tag: str, *, top_level: bool = False) -> str:
    """A fragment of ``element_type`` and a QuestionItem, each referring to the other."""
    top = (
        f"<TopLevelReference>{_ident('a')}<r:TypeOfObject>{element_type}"
        "</r:TypeOfObject></TopLevelReference>"
        if top_level
        else ""
    )
    return (
        '<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
        f'xmlns:d="ddi:datacollection:3_3">{top}'
        f"<Fragment><d:{element_type}>{_ident('a')}{_ref(ref_tag, 'b', 'QuestionItem')}"
        f"</d:{element_type}></Fragment>"
        f"<Fragment><d:QuestionItem>{_ident('b')}{_ref(ref_tag, 'a', element_type)}"
        "</d:QuestionItem></Fragment></FragmentInstance>"
    )


def _load(xml: str) -> tuple[_RecordingDriver, ValueError | None]:
    """Load a document through a recording driver; return it and the refusal, if any."""
    driver = _RecordingDriver()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "survey.xml"
        path.write_text(xml, encoding="utf-8")
        try:
            api._load(
                cast(Driver, driver),
                path,
                settings=Settings(),
                flavor=None,
                dataset_id="survey",
                dataset_name=None,
                dry_run=False,
                replace=False,
                resolve="exact",
            )
        except ValueError as exc:
            return driver, exc
    return driver, None


_NAME_START = string.ascii_letters + "_" + "éßÅ"
_NAME_REST = _NAME_START + string.digits + "-."

#: An XML NCName, the alphabet including ``-`` and ``.``, or a real DDI-L type.
_ncnames = st.one_of(
    st.builds(
        str.__add__,
        st.sampled_from(_NAME_START),
        st.text(alphabet=_NAME_REST, max_size=16),
    ),
    st.sampled_from(["Instrument", "QuestionItem", "Sequence", "StudyUnit"]),
)
_ref_bases = st.one_of(_ncnames, st.sampled_from(["ControlConstruct", "Question"]))


def test_a_plain_file_is_written_with_the_lens_statements() -> None:
    driver, refused = _load(_document("Sequence", "ControlConstructReference", top_level=True))

    assert refused is None
    assert driver.log
    assert set(driver.log) <= _LENS_STATEMENTS


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(element_type=_ncnames, ref_base=_ref_bases, top_level=st.booleans())
def test_tag_names_cannot_change_a_statement(
    element_type: str, ref_base: str, top_level: bool
) -> None:
    driver, refused = _load(_document(element_type, f"{ref_base}Reference", top_level=top_level))

    if refused is not None:
        assert driver.log == [], "a refused file sent a statement"
        return
    assert driver.log, "the QuestionItem is always written"
    for query in driver.log:
        assert query in _LENS_STATEMENTS, query
        if not _SAFE_NAME.match(element_type):
            assert element_type not in query


def test_an_element_type_the_spec_lacks_is_refused_before_anything_is_sent() -> None:
    driver, refused = _load(_document("Seq-uence", "ControlConstructReference"))

    assert refused is not None
    assert driver.log == []
