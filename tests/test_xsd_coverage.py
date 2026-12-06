"""Tests for ``scripts/xsd_coverage.py``: the nominal and the structural audit.

The nominal audit counts the XSD elements the IR frontends give a label in
their own tables. The structural audit writes one document per relationship
element of the XSD, parses it, and counts the element when an edge comes out:
a frontend that stops reading an element loses it from the count. The
emission audit has its own tests in ``tests/test_xsd_coverage_emission.py``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from ddigraph.ir import cdi, codebook, lifecycle
from ddigraph.ir._stream import Stream

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import xsd_coverage as xc  # noqa: E402


def _nominal(capsys: pytest.CaptureFixture[str]) -> dict[str, dict[str, object]]:
    xc.run_audit(json_output=True, threshold=0.0)
    report: dict[str, dict[str, object]] = json.loads(capsys.readouterr().out)
    return report


def test_the_frontends_read_every_identifiable_element(capsys: pytest.CaptureFixture[str]) -> None:
    assert xc.run_audit(json_output=True, threshold=100.0) == 0
    report = json.loads(capsys.readouterr().out)
    assert {key: report[key]["coverage_pct"] for key in ("ddi_l", "ddi_c", "ddi_cdi")} == {
        "ddi_l": 100.0,
        "ddi_c": 100.0,
        "ddi_cdi": 100.0,
    }


@pytest.mark.parametrize(
    ("table", "entry", "key", "missing"),
    [
        (codebook._LABELS, "var", "ddi_c", "var"),
        (cdi._CLASSES, "Concept", "ddi_cdi", None),
    ],
    ids=["codebook", "cdi"],
)
def test_the_nominal_audit_follows_the_frontends_tables(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    table: dict[str, object],
    entry: str,
    key: str,
    missing: str | None,
) -> None:
    """A Codebook tag the frontend drops is missing; a CDI class without a label is generic."""
    monkeypatch.delitem(table, entry)
    assert _nominal(capsys)[key]["missing"] == ([missing] if missing else [])


def test_a_spec_label_the_frontend_lacks_is_missing(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lifecycle, "_LABELS", lifecycle._LABELS - {"CodeList"})
    assert _nominal(capsys)["ddi_l"]["missing"] == ["CodeList"]


def test_every_relationship_element_becomes_an_edge() -> None:
    report = xc._structural_coverage()
    assert (report["ddi_l"]["target_count"], report["ddi_l"]["missing"]) == (282, [])
    assert (report["ddi_cdi"]["target_count"], report["ddi_cdi"]["missing"]) == (240, [])


@pytest.mark.parametrize(
    ("key", "tag"),
    [
        ("ddi_l", "CodeListReference"),
        # The root holds it: the Dataset's HAS_ENTRY_POINT.
        ("ddi_l", "TopLevelReference"),
        # Abstract, so no chain from a Fragment reaches it: a Sequence holds it.
        ("ddi_l", "ResponseDomainReference"),
        ("ddi_cdi", "Code_denotes_Category"),
    ],
)
def test_an_element_counts_when_its_edge_comes_out(key: str, tag: str) -> None:
    report = xc.structural_coverage(key, tags=[tag])
    assert (report["covered_count"], report["missing"]) == (1, [])


@pytest.mark.parametrize(
    ("key", "table", "tag"),
    [
        ("ddi_l", lifecycle.REFERENCE_TYPES, "CodeListReference"),
        ("ddi_cdi", cdi.ASSOCIATION_TYPES, "Code_denotes_Category"),
    ],
)
def test_an_element_the_frontend_has_no_type_for_is_missing(
    monkeypatch: pytest.MonkeyPatch, key: str, table: dict[str, str], tag: str
) -> None:
    monkeypatch.delitem(table, tag)
    report = xc.structural_coverage(key, tags=[tag])
    assert (report["coverage_pct"], report["missing"]) == (0.0, [tag])


@pytest.mark.parametrize(
    ("key", "tag"), [("ddi_l", "CodeListReference"), ("ddi_cdi", "Code_denotes_Category")]
)
def test_an_element_whose_edge_the_frontend_drops_is_missing(
    monkeypatch: pytest.MonkeyPatch, key: str, tag: str
) -> None:
    """The audit reads what the frontends emit: their tables still name the type here."""
    # Both frontends hold each reference in a Stream until the file is read.
    monkeypatch.setattr(Stream, "hold", lambda self, *args, **kwargs: None)
    assert tag in {**lifecycle.REFERENCE_TYPES, **cdi.ASSOCIATION_TYPES}
    assert xc.structural_coverage(key, tags=[tag])["missing"] == [tag]


def test_a_parser_with_no_edge_or_an_error_misses_the_element() -> None:
    def nothing(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
        return iter(())

    def broken(path: Path, flavor: str) -> Iterator[tuple[str, str]]:
        raise ValueError("cannot read it")

    for edges in (nothing, broken):
        report = xc.structural_coverage("ddi_l", edges, tags=["CodeListReference"])
        assert report["missing"] == ["CodeListReference"]


def test_the_command_line_fails_below_the_threshold(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    report = {
        "ddi_l": {**xc.structural_coverage("ddi_l", tags=[]), "coverage_pct": 50.0},
        "ddi_c": {"coverage_pct": 100.0},
        "ddi_cdi": {"coverage_pct": 100.0},
    }
    monkeypatch.setattr(xc, "_structural_coverage", lambda: report)
    assert xc.run_structural_audit(json_output=True, threshold=100.0) == 1
    assert "DDI-L structural coverage 50.0%" in capsys.readouterr().err
