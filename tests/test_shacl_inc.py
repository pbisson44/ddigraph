"""Incremental SHACL validation (experimental): each delta's results equal a full run.

:class:`ddigraph.rdf.shacl_inc.IncrementalReport` revalidates only the nodes a
store delta touches. The walk here keeps one dataset in a
:class:`~ddigraph.store.Store`, edits its IR at random, writes each
generation through the RDF lens, and compares the report after each delta
with a full pyshacl run on the graph after it, set for set.

The IR lets a delta remove a required property, turn a node into a stub and
fill a stub, but not give a value of the wrong type or a second value. So the
walk also breaks the RDF graph itself, on nodes the delta names, until a
later delta writes them again: most deltas would otherwise leave the graph
valid. The default suite walks a few deltas. The gate, 500 deltas over the
fixtures and generated documents, is ``pytest -m slow tests/test_shacl_inc.py``.
"""

from __future__ import annotations

import random
import tempfile
from collections import Counter
from pathlib import Path

import msgspec
import pytest

pytest.importorskip("pyshacl", reason="incremental SHACL needs the [shacl] extra")

from hypothesis import HealthCheck, given, settings, strategies as st
from rdflib import RDF, RDFS, BNode, Graph, Literal, URIRef
from rdflib.term import Node as Term

import ddigraph.rdf.shacl_inc as shacl_inc
from ddigraph import bench, ir, testing, urn
from ddigraph.ir.detect import detect_ddi_format
from ddigraph.ir.model import (
    USER_ID_TYPES,
    USER_IDS,
    GraphChunk,
    Node,
    Provenance,
    Relationship,
    Text,
    Value,
    translation_names,
    user_id_properties,
)
from ddigraph.lens.memory import DATASET_LABEL, edge_id, edge_order, flavor_of, node_properties
from ddigraph.lens.rdf import (
    KEY,
    SOURCE,
    USER_ID,
    USER_ID_VALUE,
    RDFLens,
    predicate,
    translations,
    user_id_iri,
)
from ddigraph.rdf.shacl_inc import IncrementalReport, ShapeResult, shape_results
from ddigraph.rdf.vocabulary import project_class_iri
from ddigraph.schema._generated.model import Property
from ddigraph.store import Change, Store

FIXTURES = Path(__file__).parent / "fixtures"
DATASET = "survey"
PLENTY = 1 << 26
SEED = 2026
SH = "http://www.w3.org/ns/shacl#"

type Row = tuple[Change, Node | Relationship]

#: A break of the graph: its kind, the node, the predicate and the value it puts there.
type Break = tuple[str, URIRef, URIRef, Term | None]


def _iri(node: Node) -> URIRef:
    return URIRef(urn.text(node.identity))


def _owned(node: Node) -> dict[str, Property]:
    """Return what a node owns, but the lists an edit of another sets too.

    An edit of a text drops its translations, and one of ``user_ids`` sets
    ``user_id_types`` in step.
    """
    owned = node_properties(node.label, flavor_of(node.label, node.provenance))
    companions = translations(owned) | {USER_ID_TYPES}
    return {name: prop for name, prop in owned.items() if name not in companions}


def _without(properties: dict[str, Value], name: str) -> dict[str, Value]:
    """Return the properties without a property and the lists that go with it."""
    gone = {name, *translation_names(name)} | ({USER_ID_TYPES} if name == USER_IDS else set())
    return {key: value for key, value in properties.items() if key not in gone}


def _parse(path: Path) -> list[GraphChunk]:
    return list(ir.parse(path, dataset_id=DATASET))


class Walk:
    """Generations of one dataset in a store, each written through the RDF lens.

    :meth:`step` edits the IR at random, writes a generation, and returns the
    delta from the last one with the graph of the new one. The graph is
    written afresh each time, then broken as earlier steps broke it: a break
    is made on a node the delta names, and lasts until a later delta writes
    that node again. So the graph changes only where the delta says, which is
    what :meth:`IncrementalReport.apply` asks of its arguments.
    """

    def __init__(self, chunks: list[GraphChunk], folder: Path, rng: random.Random) -> None:
        self.rng = rng
        self.store = Store(folder)
        self.nodes = {node.key: node for chunk in chunks for node in chunk.nodes}
        self.rels = {edge_id(rel): rel for chunk in chunks for rel in chunk.relationships}
        self.original = dict(self.nodes)
        self.original_rels = dict(self.rels)
        self.breaks: dict[URIRef, Break] = {}
        self.counts: Counter[str] = Counter()
        self.generation = self._write()

    def graph(self) -> Graph:
        """Write the current generation to a new RDF lens, and break it as it is broken."""
        lens = RDFLens()
        lens.write(self.store.read(DATASET, self.generation), dataset_id=DATASET)
        for broken in self.breaks.values():
            _break(lens.graph, broken)
        return lens.graph

    def step(self, breaks: float = 0.5) -> tuple[list[Row], Graph]:
        """Edit, write and return the delta and the graph after it.

        Args:
            breaks: The chance that the step also breaks a node it names.
        """
        old = self.generation
        rows: list[Row] = []
        while not rows:  # edits can cancel out
            for _ in range(self.rng.randint(1, 3)):
                self._edit()
            self.generation = self._write()
            rows = list(self.store.changes(DATASET, old, self.generation))
        named = {_iri(row) for _kind, row in rows if isinstance(row, Node)}
        for iri in named:
            self.breaks.pop(iri, None)
        graph = self.graph()
        ends = {
            _iri(self.nodes[key])
            for _kind, row in rows
            if isinstance(row, Relationship)
            for key in (row.start, row.end)
            if key in self.nodes
        }
        here = sorted(
            ({iri for iri in named if (iri, URIRef(KEY), None) in graph} | ends)
            - self.breaks.keys()
        )
        for node in self.rng.sample(here, k=min(2, len(here))):
            if self.rng.random() < breaks:
                # apply finds the end of a relationship row by its key, so keep that one
                broken = self._choose_break(graph, node, keep_key=node not in named)
                if broken is not None:
                    self.breaks[node] = broken
                    self.counts[f"break {broken[0]}"] += 1
                    _break(graph, broken)
        return rows, graph

    # -- edits of the IR -----------------------------------------------------------------------

    def _edit(self) -> None:
        edits = [
            self._change,
            self._drop_required,
            self._stub,
            self._fill,
            self._restore,
            self._remove,
            self._add,
            self._unlink,
            self._link,
            self._dataset,
            self._list,
        ]
        for edit in self.rng.sample(edits, len(edits)):
            if edit():
                self.counts[edit.__name__.strip("_")] += 1
                return

    def _real(self) -> list[Node]:
        return [
            node
            for _key, node in sorted(self.nodes.items())
            if node.label != DATASET_LABEL and node.unresolved is None and _owned(node)
        ]

    def _put(self, node: Node, **changes: object) -> None:
        self.nodes[node.key] = msgspec.structs.replace(node, **changes)

    def _values(self, prop: Property) -> dict[str, Value]:
        """Return a new value of an owned property, with the user ID types beside user IDs."""
        if prop.name == USER_IDS:
            types = ["", "IMDB", "SSME"]
            count = self.rng.randint(1, 3)
            return user_id_properties(
                (self.rng.choice(types), self.rng.choice(["1", "CL5", "CAT:1"]))
                for _ in range(count)
            )
        return {prop.name: self._value(prop)}

    def _value(self, prop: Property) -> Value:
        word = self.rng.choice(["edited", "changed", "new"])
        if prop.type == "text":
            return Text(word, self.rng.choice([None, "en", "fr-CA"]))
        if prop.type == "int":
            return self.rng.randint(-5, 99)
        if prop.type == "float":
            return self.rng.random()
        if prop.type == "bool":
            return self.rng.random() < 0.5
        if prop.type == "list":
            return [word] * self.rng.randint(1, 3)
        return word

    def _change(self) -> bool:
        """Give an owned property a new value of its type, or drop an optional one."""
        nodes = self._real()
        if not nodes:
            return False
        node = self.rng.choice(nodes)
        owned = _owned(node)
        name = self.rng.choice(sorted(owned))
        properties = _without(dict(node.properties), name)
        if name not in node.properties or owned[name].required or self.rng.random() >= 0.3:
            properties |= self._values(owned[name])
        self._put(node, properties=properties)
        return True

    def _drop_required(self) -> bool:
        """Remove a required property: the node no longer conforms."""
        found = [
            (node, name)
            for node in self._real()
            for name, prop in sorted(_owned(node).items())
            if prop.required and name in node.properties
        ]
        if not found:
            return False
        node, name = self.rng.choice(found)
        self._put(node, properties=_without(dict(node.properties), name))
        return True

    def _stub(self) -> bool:
        """Turn a node into a stub, which needs none of its required properties."""
        nodes = self._real()
        if not nodes:
            return False
        self._put(self.rng.choice(nodes), properties={}, unresolved="missing")
        return True

    def _fill(self) -> bool:
        """Fill a stub, with the properties it had, or with none."""
        stubs = [node for _key, node in sorted(self.nodes.items()) if node.unresolved is not None]
        if not stubs:
            return False
        node = self.rng.choice(stubs)
        was = self.original[node.key]
        properties = dict(was.properties) if was.unresolved is None else {}
        self._put(node, properties=properties if self.rng.random() < 0.7 else {}, unresolved=None)
        return True

    def _restore(self) -> bool:
        """Put a node back as the document has it."""
        edited = [node for key, node in sorted(self.nodes.items()) if node != self.original[key]]
        if not edited:
            return False
        node = self.rng.choice(edited)
        self.nodes[node.key] = self.original[node.key]
        return True

    def _remove(self) -> bool:
        """Remove a node and its relationships."""
        nodes = [node for _key, node in sorted(self.nodes.items()) if node.label != DATASET_LABEL]
        if not nodes:
            return False
        key = self.rng.choice(nodes).key
        del self.nodes[key]
        self.rels = {
            edge: rel for edge, rel in self.rels.items() if key not in (rel.start, rel.end)
        }
        return True

    def _add(self) -> bool:
        """Add back a node the walk removed, as the document has it."""
        gone = sorted(self.original.keys() - self.nodes.keys())
        if not gone:
            return False
        key = self.rng.choice(gone)
        self.nodes[key] = self.original[key]
        return True

    def _unlink(self) -> bool:
        """Remove a relationship."""
        if not self.rels:
            return False
        del self.rels[self.rng.choice(sorted(self.rels, key=edge_order))]
        return True

    def _link(self) -> bool:
        """Add back a relationship the walk removed, when both its ends are there."""
        gone = [
            edge
            for edge, rel in self.original_rels.items()
            if edge not in self.rels and rel.start in self.nodes and rel.end in self.nodes
        ]
        if not gone:
            return False
        edge = self.rng.choice(sorted(gone, key=edge_order))
        self.rels[edge] = self.original_rels[edge]
        return True

    def _list(self) -> bool:
        """Give a node a list value, an ``rdf:List`` in the graph."""
        found = [
            (node, name)
            for node in self._real()
            for name, prop in sorted(_owned(node).items())
            if prop.type == "list"
        ]
        if not found:
            return False
        node, name = self.rng.choice(found)
        self._put(node, properties={**node.properties, **self._values(_owned(node)[name])})
        return True

    def _dataset(self) -> bool:
        """Change the Dataset node: its name, or the line of its provenance."""
        node = next(node for node in self.nodes.values() if node.label == DATASET_LABEL)
        if self.rng.random() < 0.5:
            self._put(
                node, properties={**node.properties, "name": self._value(_owned(node)["name"])}
            )
        else:
            assert node.provenance is not None
            line = self.rng.choice([None, self.rng.randint(1, 99)])
            self._put(
                node, provenance=Provenance(node.provenance.source, node.provenance.flavor, line)
            )
        return True

    def _write(self) -> int:
        nodes = [node for _key, node in sorted(self.nodes.items())]
        rels = [
            rel for _edge, rel in sorted(self.rels.items(), key=lambda item: edge_order(item[0]))
        ]
        return self.store.write(DATASET, [GraphChunk(nodes, rels)], memory_limit=PLENTY)

    # -- breaks of the graph -------------------------------------------------------------------

    def _choose_break(self, graph: Graph, node: URIRef, *, keep_key: bool) -> Break | None:
        """Choose a break of a node: drop or retype a value, add a second one, or break a list.

        A node with user IDs may instead lose the value or the type of one.
        """
        user_ids = sorted(graph.objects(node, URIRef(USER_ID)), key=str)
        if user_ids and self.rng.random() < 0.3:
            path = self.rng.choice([URIRef(USER_ID_VALUE), RDF.type])
            return ("user id", node, path, self.rng.choice(user_ids))
        values = [
            (p, o)
            for p, o in sorted(graph.predicate_objects(node))
            if isinstance(p, URIRef)
            and p != RDF.type
            and isinstance(o, Literal | BNode)
            and not (keep_key and p == URIRef(KEY))
        ]
        if not values:
            return None
        lists = [(p, o) for p, o in values if isinstance(o, BNode)]
        # a list is rare: break one when there is one, most often in its cells
        p, o = self.rng.choice(lists if lists and self.rng.random() < 0.7 else values)
        kinds = ["drop", "retype", "second"]
        if isinstance(o, BNode):
            kinds += ["cell"] * 3
        kind = self.rng.choice(kinds)
        if kind == "drop":
            return (kind, node, p, None)
        if kind == "cell":
            return (kind, node, p, URIRef("urn:example:not-a-literal"))
        if kind == "retype":
            numeric = isinstance(o, Literal) and not isinstance(o.toPython(), str)
            return (kind, node, p, Literal("x") if numeric else Literal(42))
        return (kind, node, p, _another(o))


def _another(value: Term) -> Term:
    """Return a second value beside a value: a literal beside a list, or one of the same type."""
    if isinstance(value, BNode):
        return Literal(7)  # a list's predicate with a literal beside it
    assert isinstance(value, Literal)
    python = value.toPython()
    if isinstance(python, bool):
        return Literal(not python)
    if isinstance(python, int | float):
        return Literal(python + 1)
    return Literal(f"{value} again", lang=value.language)


def _break(graph: Graph, broken: Break) -> None:
    """Make a break in a graph."""
    kind, node, path, value = broken
    if kind == "user id":  # the user ID loses its value or its type
        graph.remove((value, path, None))
    if kind in ("drop", "retype"):
        graph.remove((node, path, None))
    if kind in ("retype", "second"):
        assert value is not None
        graph.add((node, path, value))
    if kind == "cell":
        head = graph.value(node, path)
        assert isinstance(head, BNode) and value is not None
        graph.set((head, RDF.first, value))


def _walk(
    chunks: list[GraphChunk], flavor: str | None, steps: int, rng: random.Random
) -> Counter[str]:
    """Walk some deltas; after each, the report must equal a full run. Return what happened."""
    with tempfile.TemporaryDirectory() as folder:
        walk = Walk(chunks, Path(folder), rng)
        start = walk.graph()
        report = IncrementalReport(start, flavor=flavor)
        assert report.results == shape_results(start, report.shapes)
        counts = Counter[str]()
        for number in range(steps):
            before = report.results
            rows, graph = walk.step()
            after = report.apply(rows, graph)
            full = shape_results(graph, report.shapes)
            assert after == full, (
                f"delta {number + 1}: only incremental {sorted(after - full)}, "
                f"only full {sorted(full - after)}; edits {walk.counts}"
            )
            counts["deltas"] += 1
            counts["made invalid"] += bool(after - before)
            counts["made valid again"] += bool(before - after)
            counts["results"] += len(after)
        return counts + walk.counts


def _shapes_flavor(path: Path, number: int) -> str | None:
    """Scope the shapes to the file's flavor, or, for every third source, to none."""
    return None if number % 3 == 2 else detect_ddi_format(str(path))


# -- a few deltas, in the default suite ------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "flavor"),
    [
        ("fragment_instance.xml", "lifecycle"),
        ("codebook_sample.xml", "codebook"),
        ("ir_cdi_valid.xml", None),
    ],
)
def test_a_few_random_deltas_agree_with_a_full_run(name: str, flavor: str | None) -> None:
    counts = _walk(_parse(FIXTURES / name), flavor, 3, random.Random(f"{SEED}:{name}"))

    assert counts["deltas"] == 3


_DOCUMENTS = st.one_of(testing.codebooks(), testing.fragment_instances(), testing.cdi_wrappers())


@settings(
    max_examples=2,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(document=_DOCUMENTS, seed=st.integers(0, 2**32))
def test_deltas_of_generated_documents_agree_with_a_full_run(document: str, seed: int) -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "document.xml"
        path.write_text(document, encoding="utf-8")
        chunks = _parse(path)

    _walk(chunks, None, 2, random.Random(seed))


# -- the gate: 500 deltas --------------------------------------------------------------------


def _sources(folder: Path) -> list[Path]:
    """The fixtures, and a generated document of each flavor."""
    generated = [
        bench.generate(flavor, 60, seed=SEED, path=folder / f"generated-{flavor}.xml")
        for flavor in bench.FLAVORS
    ]
    return [*sorted(FIXTURES.glob("*.xml")), *generated]


@pytest.mark.slow
def test_500_random_deltas_agree_with_a_full_run(tmp_path: Path) -> None:
    """The gate: 500 seeded deltas over the fixtures and generated documents.

    It also checks that the walk is not vacuous: deltas made nodes invalid
    and valid again, and every edit and every break happened.
    """
    sources = _sources(tmp_path)
    per_source, extra = divmod(500, len(sources))
    counts = Counter[str]()
    for number, path in enumerate(sources):
        steps = per_source + (number < extra)
        rng = random.Random(f"{SEED}:{path.name}")
        counts += _walk(_parse(path), _shapes_flavor(path, number), steps, rng)

    print(dict(sorted(counts.items())))
    assert counts["deltas"] == 500
    edits = ("change", "drop_required", "stub", "fill", "restore", "remove", "add", "unlink")
    for name in ("made invalid", "made valid again", *edits, "link", "dataset", "list"):
        assert counts[name] > 0, name
    for kind in ("drop", "retype", "second", "cell", "user id"):
        assert counts[f"break {kind}"] > 0, kind


# -- what apply revalidates ------------------------------------------------------------------


@pytest.fixture
def lifecycle(tmp_path: Path) -> Walk:
    """A walk over the DDI-L fixture, which the tests edit by hand."""
    return Walk(_parse(FIXTURES / "fragment_instance.xml"), tmp_path, random.Random(SEED))


def _node(walk: Walk, label: str) -> Node:
    return next(node for node in walk.nodes.values() if node.label == label)


def _rewrite(walk: Walk, label: str, **changes: object) -> URIRef:
    """Change the node of a label in the IR, write a generation, and return the node's IRI."""
    node = _node(walk, label)
    walk._put(node, **changes)
    walk.generation = walk._write()
    return _iri(node)


def _results(walk: Walk, report: IncrementalReport) -> frozenset[ShapeResult]:
    """Apply the delta from the generation before to the last one; check it against a full run."""
    graph = walk.graph()
    results = report.apply(walk.store.changes(DATASET, walk.generation - 1), graph)
    assert results == shape_results(graph, report.shapes)
    return results


def test_a_text_value_of_the_wrong_type_is_found(lifecycle: Walk) -> None:
    """What pyshacl's focus_nodes option misses: a nested sh:or that checks a literal."""
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    edited = {**_node(lifecycle, "QuestionItem").properties, "name": Text("edited")}
    question = _rewrite(lifecycle, "QuestionItem", properties=edited)
    path = URIRef(predicate("question_text", "QuestionItem"))
    lifecycle.breaks[question] = ("retype", question, path, Literal(42))

    results = _results(lifecycle, report)

    assert [(r.focus_node, r.path, r.constraint) for r in results] == [
        (str(question), str(path), SH + "OrConstraintComponent")
    ]


def test_a_property_shape_is_named_by_its_blank_node(lifecycle: Walk) -> None:
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    question = _rewrite(lifecycle, "QuestionItem", properties={})
    lifecycle.breaks[question] = ("drop", question, URIRef(KEY), None)

    results = _results(lifecycle, report)

    by_constraint = {result.constraint.removeprefix(SH): result for result in results}
    assert by_constraint.keys() == {"MinCountConstraintComponent", "OrConstraintComponent"}
    assert by_constraint["MinCountConstraintComponent"].source_shape.startswith("_:")
    assert by_constraint["MinCountConstraintComponent"].path == KEY
    assert by_constraint["OrConstraintComponent"].source_shape.endswith("/QuestionItemShape")
    assert by_constraint["OrConstraintComponent"].path is None
    assert {result.severity for result in results} == {SH + "Violation"}


def test_two_failed_or_of_one_shape_are_one_result(lifecycle: Walk) -> None:
    """The report gives two missing required properties alike, so nothing tells them apart."""
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    question = _node(lifecycle, "QuestionItem")
    kept = {k: v for k, v in question.properties.items() if k not in ("agency", "version")}
    _rewrite(lifecycle, "QuestionItem", properties=kept)

    results = _results(lifecycle, report)

    assert [result.constraint.removeprefix(SH) for result in results] == ["OrConstraintComponent"]


def test_a_list_is_checked_with_its_cells(tmp_path: Path) -> None:
    """The list shape walks the cells, blank nodes that only the list's node reaches."""
    walk = Walk(_parse(FIXTURES / "codebook_sample.xml"), tmp_path, random.Random(SEED))
    report = IncrementalReport(walk.graph(), flavor="codebook")
    references = {**_node(walk, "Variable").properties, "external_references": ["a", "b"]}
    _rewrite(walk, "Variable", properties=references)

    assert _results(walk, report) == frozenset()


def test_a_nested_result_is_part_of_the_one_that_holds_it(tmp_path: Path) -> None:
    """A list value that fails the list shape is one result of its node, not one of the value."""
    walk = Walk(_parse(FIXTURES / "codebook_sample.xml"), tmp_path, random.Random(SEED))
    report = IncrementalReport(walk.graph(), flavor="codebook")
    variable = _node(walk, "Variable")
    references = {**variable.properties, "external_references": ["a", "b"]}
    node = _rewrite(walk, "Variable", properties=references)
    path = URIRef(predicate("external_references", "Variable"))
    walk.breaks[node] = ("second", node, path, Literal(7))

    results = _results(walk, report)

    assert sorted((r.focus_node, r.path, r.constraint.removeprefix(SH)) for r in results) == [
        (str(node), str(path), "MaxCountConstraintComponent"),
        (str(node), str(path), "NodeConstraintComponent"),
    ]


def test_a_node_made_valid_again_loses_its_results(lifecycle: Walk) -> None:
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    original = _node(lifecycle, "QuestionItem").properties
    _rewrite(lifecycle, "QuestionItem", properties={})
    assert _results(lifecycle, report)

    _rewrite(lifecycle, "QuestionItem", properties=original)

    assert _results(lifecycle, report) == frozenset()


def test_a_removed_node_takes_its_results_with_it(lifecycle: Walk) -> None:
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    _rewrite(lifecycle, "QuestionItem", properties={})
    assert _results(lifecycle, report)
    key = _node(lifecycle, "QuestionItem").key
    del lifecycle.nodes[key]
    lifecycle.rels = {edge: rel for edge, rel in lifecycle.rels.items() if key not in edge}
    lifecycle.generation = lifecycle._write()

    assert _results(lifecycle, report) == frozenset()


def test_a_node_s_user_ids_are_revalidated_with_it(lifecycle: Walk) -> None:
    """A user ID's results go with its node's, even once the node no longer has it."""
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    node = _node(lifecycle, "QuestionItem")
    ids = user_id_properties([("IMDB", "100"), ("", "Q1")])
    question = _rewrite(lifecycle, "QuestionItem", properties={**node.properties, **ids})
    imdb, plain = (URIRef(user_id_iri(node.key, *pair)) for pair in [("IMDB", "100"), ("", "Q1")])
    lifecycle.breaks[question] = ("user id", question, URIRef(USER_ID_VALUE), imdb)

    [lost] = _results(lifecycle, report)
    assert (lost.focus_node, lost.path) == (str(imdb), USER_ID_VALUE)

    _rewrite(lifecycle, "QuestionItem", properties=node.properties)  # the user ID is gone
    del lifecycle.breaks[question]

    assert _results(lifecycle, report) == frozenset()

    _rewrite(lifecycle, "QuestionItem", properties={**node.properties, **ids})
    lifecycle.breaks[question] = ("user id", question, RDF.type, plain)

    [untyped] = _results(lifecycle, report)
    assert (untyped.focus_node, untyped.path) == (str(question), USER_ID)
    assert untyped.constraint == SH + "ClassConstraintComponent"


def test_a_stub_needs_no_required_property_and_a_filled_one_does(lifecycle: Walk) -> None:
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    _rewrite(lifecycle, "Category", properties={}, unresolved="missing")
    assert _results(lifecycle, report) == frozenset()

    _rewrite(lifecycle, "Category", unresolved=None)

    assert [result.path for result in _results(lifecycle, report)] == [None]


def test_a_relationship_revalidates_both_ends(lifecycle: Walk) -> None:
    """A relationship row names its ends by key; the graph after gives their IRIs."""
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    rel = lifecycle.rels.pop(sorted(lifecycle.rels, key=edge_order)[0])
    lifecycle.generation = lifecycle._write()
    ends = [_iri(lifecycle.nodes[key]) for key in (rel.start, rel.end)]
    for end in ends:  # each end is named by the relationship row alone
        lifecycle.breaks[end] = ("second", end, URIRef(KEY), Literal("another key"))

    results = _results(lifecycle, report)

    assert sorted((r.focus_node, r.constraint) for r in results) == sorted(
        (str(end), SH + "MaxCountConstraintComponent") for end in ends
    )


def test_a_class_target_follows_the_subclasses_the_graph_holds(lifecycle: Walk) -> None:
    """A node of a subclass of a label's class falls under the label's shape too."""
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    question = _rewrite(
        lifecycle,
        "QuestionItem",
        properties=_without(dict(_node(lifecycle, "QuestionItem").properties), "name")
        | {"name": Text("x")},
    )
    graph = lifecycle.graph()
    subclass = (
        URIRef(project_class_iri("QuestionItem")),
        RDFS.subClassOf,
        URIRef(project_class_iri(DATASET_LABEL)),
    )
    graph.add(subclass)  # so the question must have a Dataset's provenance too

    results = report.apply(lifecycle.store.changes(DATASET, 1, 2), graph)

    assert str(question) in {result.focus_node for result in results}
    assert results == shape_results(graph, report.shapes)


def test_the_dataset_node_is_revalidated_with_every_delta(lifecycle: Walk) -> None:
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")
    node = _node(lifecycle, DATASET_LABEL)
    edge = next(edge for edge in sorted(lifecycle.rels, key=edge_order) if node.key not in edge)
    del lifecycle.rels[edge]  # a delta that does not name the Dataset node
    lifecycle.generation = lifecycle._write()
    dataset = _iri(node)
    lifecycle.breaks[dataset] = ("drop", dataset, URIRef(SOURCE), None)

    assert [result.focus_node for result in _results(lifecycle, report)] == [str(dataset)]


def test_a_delta_from_nothing_validates_every_node(lifecycle: Walk) -> None:
    report = IncrementalReport(Graph(), flavor="lifecycle")
    assert report.results == frozenset()
    _rewrite(lifecycle, "QuestionItem", properties={})
    graph = lifecycle.graph()

    results = report.apply(lifecycle.store.changes(DATASET, 0), graph)

    assert results
    assert results == shape_results(graph, report.shapes)


def test_an_empty_delta_runs_nothing(lifecycle: Walk, monkeypatch: pytest.MonkeyPatch) -> None:
    report = IncrementalReport(lifecycle.graph(), flavor="lifecycle")

    def refuse(*_args: object) -> frozenset[ShapeResult]:
        raise AssertionError("no row, so nothing to revalidate")

    monkeypatch.setattr(shacl_inc, "shape_results", refuse)

    assert report.apply([], lifecycle.graph()) is report.results


def test_an_unknown_flavor_is_refused() -> None:
    with pytest.raises(ValueError, match="Unknown flavor"):
        IncrementalReport(Graph(), flavor="ddi4")


def test_without_pyshacl_the_report_says_which_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "pyshacl", None)

    with pytest.raises(ImportError, match=r"ddigraph\[shacl\]"):
        shape_results(Graph(), Graph())
