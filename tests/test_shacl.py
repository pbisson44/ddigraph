"""Tests for SHACL shape generation from the mapping spec.

The important test here is not that shapes are produced but that what the
RDF lens writes *conforms* to them, and that a graph broken the ways the
shapes describe does not. That is what makes the shapes a contract rather
than decoration.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from ddigraph.conform import _generated
from ddigraph.graph.view import iter_graph
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.lens.rdf import (
    KEY,
    UNRESOLVED_REASON,
    USER_ID,
    USER_ID_CLASS,
    USER_ID_TYPE,
    USER_ID_VALUE,
    predicate,
    translations,
)
from ddigraph.rdf import vocabulary as v
from ddigraph.rdf.shacl import (
    FLAVORS,
    LIST_SHAPE,
    SHAPES_NS,
    STABLE_FLAVORS,
    USER_ID_SHAPE,
    shape_iri,
    shapes_graph,
)
from ddigraph.rdf.writer import build_graph
from ddigraph.schema._generated.model import LABELS, NODE_PROPERTIES

rdflib = pytest.importorskip("rdflib")
pyshacl = pytest.importorskip("pyshacl")

FIXTURES = Path(__file__).parent / "fixtures"
ALL_FIXTURES = sorted(FIXTURES.glob("*.xml"))
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CODEBOOK = FIXTURES / "codebook_sample.xml"
THEMIS = FIXTURES / "rdf" / "themis_multilingual.xml"
CDI11_FIXTURES = sorted((FIXTURES / "experimental" / "cdi11").glob("*.xml"))
SH = rdflib.Namespace(v.SH)

#: Shapes built once per scope: building the unscoped graph takes a while.
_SHAPES: dict[str | None, Any] = {}


def _shapes(flavor: str | None) -> Any:
    if flavor not in _SHAPES:
        _SHAPES[flavor] = shapes_graph(flavor=flavor)
    return _SHAPES[flavor]


def _violations(data: Any, flavor: str | None) -> list[tuple[str, str]]:
    """Return ``(focus node, constraint component)`` of each result pyshacl reports."""
    conforms, report, _text = pyshacl.validate(data, shacl_graph=_shapes(flavor))
    found = [
        (
            str(report.value(result, SH.focusNode)),
            str(report.value(result, SH.sourceConstraintComponent)),
        )
        for result in report.subjects(rdflib.RDF.type, SH.ValidationResult)
    ]
    assert conforms == (not found)
    return sorted(found)


def _node(graph: Any, label: str) -> Any:
    """Return a real node of the label, by its project class."""
    for subject in graph.subjects(rdflib.RDF.type, rdflib.URIRef(v.project_class_iri(label))):
        if (subject, rdflib.URIRef(UNRESOLVED_REASON), None) not in graph:
            return subject
    raise AssertionError(f"no {label} node")


# ---------------------------------------------------------------------------
# The contract
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fixture", ALL_FIXTURES, ids=lambda p: p.stem)
def test_every_fixture_conforms_to_its_flavor_and_to_every_flavor(fixture: Path) -> None:
    data = build_graph(iter_graph(fixture))

    assert _violations(data, detect_ddi_format(fixture)) == []
    assert _violations(data, None) == []


@pytest.mark.parametrize("fixture", CDI11_FIXTURES, ids=lambda p: p.stem)
def test_an_experimental_cdi11_fixture_conforms_to_its_flavor_and_to_every_flavor(
    fixture: Path,
) -> None:
    """DDI-CDI 1.1 is never detected, so the file is read as the flavor it is."""
    data = build_graph(iter_graph(fixture, flavor="cdi11"))

    assert _violations(data, "cdi11") == []
    assert _violations(data, None) == []


def test_a_broken_cdi11_node_is_reported() -> None:
    data = build_graph(iter_graph(CDI11_FIXTURES[0], flavor="cdi11"))
    subject = _node(data, "CDIGenericEntity")
    data.remove((subject, rdflib.URIRef(predicate("entity_type", "CDIGenericEntity")), None))

    found = [component for focus, component in _violations(data, "cdi11") if focus == str(subject)]
    assert found == [v.SH + "OrConstraintComponent"]


def test_generated_documents_conform() -> None:
    """``ddigraph.testing``'s documents, Codebook, DDI-L and DDI-CDI in turn."""
    with tempfile.TemporaryDirectory() as folder:
        for name, path in _generated(9, Path(folder)).items():
            data = build_graph(iter_graph(path))
            assert _violations(data, detect_ddi_format(path)) == [], name


def _broken(path: Path, flavor: str | None, change: Callable[[Any], Any]) -> list[str]:
    """Write a fixture to RDF, change one node, and return the constraints it then breaks."""
    data = build_graph(iter_graph(path))
    subject = change(data)
    return sorted(
        component.removeprefix(v.SH)
        for focus, component in _violations(data, flavor)
        if focus == str(subject)
    )


def _set(label: str, name: str, *values: Any) -> Callable[[Any], Any]:
    def change(data: Any) -> Any:
        subject = _node(data, label)
        path = rdflib.URIRef(predicate(name, label))
        data.remove((subject, path, None))
        for value in values:
            data.add((subject, path, value))
        return subject

    return change


def _drop_key(data: Any) -> Any:
    subject = _node(data, "Instrument")
    data.remove((subject, rdflib.URIRef(KEY), None))
    return subject


def _int_key(data: Any) -> Any:
    subject = _node(data, "Instrument")
    data.set((subject, rdflib.URIRef(KEY), rdflib.Literal(5)))
    return subject


@pytest.mark.parametrize(
    ("change", "broken"),
    [
        (_drop_key, "MinCount"),
        (_int_key, "Datatype"),
        (_set("Instrument", "agency"), "Or"),
        (
            _set("Instrument", "name", rdflib.Literal("a"), rdflib.Literal("b")),
            "QualifiedMaxCount",
        ),
        (_set("Instrument", "name", rdflib.Literal(3)), "Or"),
        (
            _set("Instrument", "name", rdflib.Literal("x", lang="en"), rdflib.Literal("y", "EN")),
            "UniqueLang",
        ),
        (_set("CodeList", "code_count", rdflib.Literal(1), rdflib.Literal(2)), "MaxCount"),
        (_set("Instrument", "label", rdflib.Literal(3)), "Or"),
        (_set("CodeList", "code_count", rdflib.Literal("3")), "Datatype"),
    ],
    ids=[
        "no key",
        "int key",
        "no agency",
        "two plain names",
        "int name",
        "two English names",
        "two counts",
        "int label",
        "str count",
    ],
)
def test_a_broken_lifecycle_node_is_reported(change: Callable[[Any], Any], broken: str) -> None:
    assert _broken(LIFECYCLE, "lifecycle", change) == [f"{broken}ConstraintComponent"]


def test_a_text_in_several_languages_conforms() -> None:
    texts = (
        rdflib.Literal("Survey"),
        rdflib.Literal("Survey", lang="en"),
        rdflib.Literal("Enquête", lang="fr"),
    )
    assert _broken(LIFECYCLE, "lifecycle", _set("Instrument", "name", *texts)) == []


def _cell(first: Any, rest: Any | None) -> Callable[[Any], Any]:
    """Return a builder of a one-cell list; ``rest`` None leaves out its ``rdf:rest``."""

    def build(data: Any) -> Any:
        cell = rdflib.BNode()
        data.add((cell, rdflib.RDF.first, first))
        if rest is not None:
            data.add((cell, rdflib.RDF.rest, rest))
        return cell

    return build


@pytest.mark.parametrize(
    "value",
    [
        lambda _data: rdflib.Literal("a"),
        _cell(rdflib.URIRef("urn:x:y"), rdflib.RDF.nil),
        _cell(rdflib.Literal("a"), None),
    ],
    ids=["not a list", "an IRI in the list", "a cell without rdf:rest"],
)
def test_a_list_property_must_be_a_list_of_literals(value: Callable[[Any], Any]) -> None:
    def change(data: Any) -> Any:
        subject = _node(data, "Variable")
        path = rdflib.URIRef(predicate("external_references", "Variable"))
        data.add((subject, path, value(data)))
        return subject

    assert _broken(CODEBOOK, "codebook", change) == ["NodeConstraintComponent"]


def test_a_stub_needs_no_required_property() -> None:
    """A stub carries only what its reference gave; a real node needs the rest."""

    def stub(data: Any) -> Any:
        subject = _set("Instrument", "agency")(data)
        data.add((subject, rdflib.URIRef(UNRESOLVED_REASON), rdflib.Literal("not_in_file")))
        return subject

    assert _broken(LIFECYCLE, "lifecycle", stub) == []


def test_unscoped_shapes_take_either_flavor_of_a_shared_label() -> None:
    """A Codebook Variable has what the DDI-L shape asks, so only its own shape misses it."""
    drop = _set("Variable", "dataset_id")

    assert _broken(CODEBOOK, "codebook", drop) == ["OrConstraintComponent"]
    assert _broken(CODEBOOK, None, drop) == []


# ---------------------------------------------------------------------------
# Shape of the shapes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("flavor", FLAVORS)
def test_each_label_of_the_scope_has_a_shape_on_its_project_class(flavor: str) -> None:
    graph = _shapes(flavor)
    targets = {(str(shape), str(target)) for shape, target in graph.subject_objects(SH.targetClass)}

    expected = {
        (shape_iri(scope, label), v.project_class_iri(label))
        for scope in ("system", flavor)
        for label in LABELS[scope]
    }
    if flavor == "lifecycle":  # the one flavor whose nodes have user IDs
        expected.add((USER_ID_SHAPE, USER_ID_CLASS))
    assert targets == expected


def test_the_experimental_flavors_are_flavors_shapes_take() -> None:
    assert FLAVORS == ("codebook", "lifecycle", "cdi", "lifecycle4", "cdi11")


def test_the_shapes_of_no_flavor_leave_the_experimental_flavors_out() -> None:
    """A DDI-L 3 Loop is checked against its own shape, not the looser lifecycle4 one too."""
    subjects = {str(subject) for subject in _shapes(None).subjects()}
    assert (
        not {
            shape_iri(flavor, label)
            for flavor in ("lifecycle4", "cdi11")
            for label in LABELS[flavor]
        }
        & subjects
    )

    data = build_graph(iter_graph(LIFECYCLE))
    loop = rdflib.URIRef("urn:ddi:test.org:loop1:1.0")
    data.add((loop, rdflib.RDF.type, rdflib.URIRef(v.project_class_iri("Loop"))))
    data.add((loop, rdflib.URIRef(KEY), rdflib.Literal("loop1-key")))
    for name, value in (("ddi_id", "loop1"), ("agency", "test.org"), ("version", "1.0")):
        data.add((loop, rdflib.URIRef(predicate(name, "Loop")), rdflib.Literal(value)))
    data.add((loop, rdflib.URIRef(predicate("condition", "Loop")), rdflib.Literal(42)))

    assert [focus for focus, _component in _violations(data, None)] == [str(loop)]


def test_a_shape_constrains_each_owned_property() -> None:
    graph = _shapes("lifecycle")
    shape = rdflib.URIRef(shape_iri("lifecycle", "CodeList"))
    paths = {
        str(graph.value(constraint, SH.path)): constraint
        for constraint in graph.objects(shape, SH.property)
    }

    properties = {prop.name: prop for prop in NODE_PROPERTIES[("lifecycle", "CodeList")]}
    companions = translations(properties)
    assert companions == {"name_translations", "name_translation_langs"} | {
        f"{name}_{suffix}"
        for name in ("label", "description")
        for suffix in ("translations", "translation_langs")
    }
    user_ids = {"user_ids", "user_id_types"}  # ddigraph:userId resources
    assert user_ids <= properties.keys()
    owned = {
        predicate(name, "CodeList") for name in properties if name not in companions | user_ids
    }
    assert set(paths) == owned | {KEY, UNRESOLVED_REASON, USER_ID}
    texts = {predicate(name, "CodeList") for name in ("name", "label", "description")}
    for path, constraint in paths.items():
        if path == USER_ID:  # any number of them, each a ddigraph:UserID
            assert graph.value(constraint, SH.maxCount) is None
            assert graph.value(constraint, SH["class"]) == rdflib.URIRef(USER_ID_CLASS)
            assert graph.value(constraint, SH.nodeKind) == SH.IRI
        elif path in texts:  # one literal per language, and one plain one at most
            assert graph.value(constraint, SH.maxCount) is None
            assert graph.value(constraint, SH.uniqueLang) == rdflib.Literal(True)
            assert graph.value(constraint, SH.qualifiedMaxCount) == rdflib.Literal(1)
            plain = graph.value(constraint, SH.qualifiedValueShape)
            assert graph.value(plain, SH.datatype) == rdflib.URIRef(v.XSD + "string")
        else:
            assert graph.value(constraint, SH.maxCount) == rdflib.Literal(1)
    count = paths[predicate("code_count", "CodeList")]
    assert graph.value(count, SH.datatype) == rdflib.URIRef(v.XSD + "integer")
    assert graph.value(paths[KEY], SH.minCount) == rdflib.Literal(1)


def test_a_user_id_has_one_value_and_at_most_one_type() -> None:
    graph = _shapes("lifecycle")
    shape = rdflib.URIRef(USER_ID_SHAPE)
    paths = {
        str(graph.value(constraint, SH.path)): constraint
        for constraint in graph.objects(shape, SH.property)
    }

    assert set(paths) == {USER_ID_VALUE, USER_ID_TYPE}
    value, type_ = paths[USER_ID_VALUE], paths[USER_ID_TYPE]
    assert graph.value(value, SH.minCount) == rdflib.Literal(1)
    assert graph.value(type_, SH.minCount) is None
    for constraint in (value, type_):
        assert graph.value(constraint, SH.maxCount) == rdflib.Literal(1)
        assert graph.value(constraint, SH.datatype) == rdflib.URIRef(v.XSD + "string")
    assert (shape, SH.targetClass, rdflib.URIRef(USER_ID_CLASS)) in graph
    assert USER_ID_SHAPE not in {str(subject) for subject in _shapes("codebook").subjects()}


def test_a_user_id_needs_one_value_and_its_class() -> None:
    data = build_graph(iter_graph(THEMIS))
    code_list = rdflib.URIRef("urn:ddi:ca.statcan.themis:11111111-1111-1111-1111-111111111111:1")
    imdb = data.value(code_list, rdflib.URIRef(USER_ID))
    assert _violations(data, "lifecycle") == []

    value = data.value(imdb, rdflib.URIRef(USER_ID_VALUE))
    data.remove((imdb, rdflib.URIRef(USER_ID_VALUE), None))
    assert _violations(data, "lifecycle") == [(str(imdb), SH + "MinCountConstraintComponent")]

    data.add((imdb, rdflib.URIRef(USER_ID_VALUE), value))
    data.add((imdb, rdflib.URIRef(USER_ID_TYPE), rdflib.Literal("Other")))
    data.add((imdb, rdflib.URIRef(USER_ID_TYPE), rdflib.Literal("Another")))
    assert _violations(data, "lifecycle") == [(str(imdb), SH + "MaxCountConstraintComponent")]

    data.remove((imdb, rdflib.URIRef(USER_ID_TYPE), None))
    data.remove((imdb, rdflib.RDF.type, None))
    assert _violations(data, "lifecycle") == [(str(code_list), SH + "ClassConstraintComponent")]


def test_a_list_property_points_at_the_list_shape() -> None:
    graph = _shapes("codebook")
    shape = rdflib.URIRef(shape_iri("codebook", "Variable"))
    path = rdflib.URIRef(predicate("external_references", "Variable"))
    [constraint] = [c for c in graph.objects(shape, SH.property) if graph.value(c, SH.path) == path]

    assert graph.value(constraint, SH.node) == rdflib.URIRef(LIST_SHAPE)


def test_flavor_scoping_narrows_the_shape_set() -> None:
    """Scoping is what lets a codebook graph be checked without DDI-L noise."""
    every = set(_shapes(None).subjects(rdflib.RDF.type, SH.NodeShape))
    for flavor in STABLE_FLAVORS:
        scoped = set(_shapes(flavor).subjects(rdflib.RDF.type, SH.NodeShape))
        assert rdflib.URIRef(shape_iri("system", "Dataset")) in scoped
        assert scoped < every


def test_a_label_two_flavors_share_is_targeted_once_with_either_shape() -> None:
    graph = _shapes(None)
    either = rdflib.URIRef(f"{SHAPES_NS}CategoryShape")

    assert list(graph.subjects(SH.targetClass, rdflib.URIRef(v.project_class_iri("Category")))) == [
        either
    ]
    shapes = set(rdflib.collection.Collection(graph, graph.value(either, SH["or"])))
    assert shapes == {
        rdflib.URIRef(shape_iri(flavor, "Category")) for flavor in ("codebook", "lifecycle")
    }


def test_shapes_describe_every_property_an_export_writes() -> None:
    """A literal or list a node carries is under a predicate some shape constrains."""
    data = build_graph(iter_graph(CODEBOOK))
    graph = _shapes("codebook")
    paths = {graph.value(c, SH.path) for c in graph.objects(None, SH.property)}

    for subject in set(data.subjects(rdflib.URIRef(KEY), None)):
        for path, value in data.predicate_objects(subject):
            if path != rdflib.RDF.type and not isinstance(value, rdflib.URIRef):
                assert path in paths, path


def test_unknown_flavor_is_rejected() -> None:
    """Fail on the argument rather than emitting empty shapes."""
    with pytest.raises(ValueError, match="Unknown flavor"):
        shapes_graph(flavor="sdmx")


def test_shapes_graph_is_valid_rdf() -> None:
    """It must reparse; a shapes file consumers cannot load is useless."""
    serialized = _shapes("cdi").serialize(format="turtle")

    assert len(rdflib.Graph().parse(data=serialized, format="turtle")) > 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_shapes_command_writes_a_file(tmp_path: Path) -> None:
    """``ddigraph shapes`` needs no input document and no database."""
    from ddigraph import cli

    out = tmp_path / "shapes.ttl"
    cli.main(["shapes", "-o", str(out), "--flavor", "cdi"])

    assert out.exists()
    assert len(rdflib.Graph().parse(str(out), format="turtle")) > 0


def test_shapes_command_defaults_to_all_flavors(tmp_path: Path) -> None:
    """Omitting --flavor emits the union."""
    from ddigraph import cli

    out = tmp_path / "all.ttl"
    cli.main(["shapes", "-o", str(out)])

    graph = rdflib.Graph().parse(str(out), format="turtle")
    targets = {str(o) for o in graph.objects(None, SH.targetClass)}

    assert v.project_class_iri("CDIConcept") in targets
    assert v.project_class_iri("Variable") in targets
