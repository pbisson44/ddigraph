"""The served vocabulary document must describe the vocabulary we emit.

Every exported triple carries IRIs under the project namespace, and the
namespace is only meaningful if following it lands on a document that says
what the terms mean. A hand-maintained copy of a 249-class vocabulary drifts
the first time a label is added and nothing notices -- which is exactly how
this repo came to have a documented predicate mapping table that no code
implemented. So the document is generated, and these tests hold the
committed copy to the generator.
"""

from __future__ import annotations

import functools
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "generate_vocabulary.py"
COPIES = (
    REPO_ROOT / "docs" / "en" / "ns" / "vocabulary.ttl",
    REPO_ROOT / "docs" / "fr" / "ns" / "vocabulary.ttl",
)


def test_committed_document_is_up_to_date() -> None:
    """``--check`` is the gate; this is what runs it in CI."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )

    assert result.returncode == 0, (
        f"vocabulary.ttl is stale. Run: python scripts/generate_vocabulary.py\n{result.stderr}"
    )


@pytest.mark.parametrize("path", COPIES, ids=lambda p: p.parent.parent.name)
def test_both_language_trees_carry_the_document(path: Path) -> None:
    """Each language tree is built independently, sharing no static files.

    A single copy leaves whichever page it is missing from linking to a 404.
    """
    assert path.exists(), f"{path.relative_to(REPO_ROOT)} is missing"


def test_the_two_copies_are_identical() -> None:
    """It is RDF; there is nothing to translate."""
    first, second = (path.read_text(encoding="utf-8") for path in COPIES)

    assert first == second


def test_the_namespace_iri_resolves_to_a_real_page() -> None:
    """``vocabulary.py`` claims the IRI dereferences. Hold it to that.

    The namespace is ``.../ddigraph/ns/<version>/`` and the docs site is
    published at ``.../ddigraph/``, so the page has to be
    ``docs/<lang>/ns/<version>.md`` -- the site serves that at the directory
    URL the IRI names. Bumping ``VOCABULARY_VERSION`` without moving the
    page would leave every exported triple pointing at a 404.
    """
    from ddigraph.rdf.vocabulary import DDIGRAPH, VOCABULARY_VERSION

    assert DDIGRAPH == f"https://pbisson44.github.io/ddigraph/ns/{VOCABULARY_VERSION}/"

    for language in ("en", "fr"):
        page = REPO_ROOT / "docs" / language / "ns" / f"{VOCABULARY_VERSION}.md"
        assert page.exists(), (
            f"{page.relative_to(REPO_ROOT)} is missing, so {DDIGRAPH} does not resolve"
        )


def test_document_parses_as_turtle() -> None:
    """A namespace document that does not parse is worse than none."""
    rdflib = pytest.importorskip("rdflib")

    graph = rdflib.Graph().parse(str(COPIES[0]), format="turtle")

    assert len(graph) > 1000


@functools.cache
def _defined() -> set[str]:
    rdflib = pytest.importorskip("rdflib")
    graph = rdflib.Graph().parse(str(COPIES[0]), format="turtle")
    return {str(subject) for subject in graph.subjects()}


def test_every_spec_label_and_relationship_type_is_defined() -> None:
    """Any label or relationship the RDF lens can write must be findable in the document.

    This is the property that makes the namespace worth publishing: a
    consumer who meets ``ddigraph:SomeLabel`` in exported data can look it
    up and find out what it is. ``IN_DATASET`` is a membership resource,
    not a predicate.
    """
    from ddigraph.rdf.vocabulary import project_class_iri, project_predicate_iri
    from ddigraph.schema._generated.model import LABELS, RELATIONSHIPS

    defined = _defined()
    classes = {project_class_iri(label) for labels in LABELS.values() for label in labels}
    predicates = {project_predicate_iri(spec.type) for spec in RELATIONSHIPS}
    predicates.discard(project_predicate_iri("IN_DATASET"))

    assert not sorted(classes - defined)
    assert not sorted(predicates - defined)
    assert project_predicate_iri("IN_DATASET") not in defined


@pytest.mark.parametrize(
    "fixture", sorted((REPO_ROOT / "tests" / "fixtures").glob("*.xml")), ids=lambda p: p.stem
)
def test_every_project_term_an_export_holds_is_defined(fixture: Path) -> None:
    """Each class and predicate under the namespace in a real export, the lens terms included."""
    rdflib = pytest.importorskip("rdflib")

    from ddigraph.graph.view import iter_graph
    from ddigraph.rdf.vocabulary import DDIGRAPH
    from ddigraph.rdf.writer import build_graph

    graph = build_graph(iter_graph(fixture))
    used = {str(p) for _s, p, _o in graph} | {str(o) for o in graph.objects(None, rdflib.RDF.type)}

    assert not sorted(iri for iri in used if iri.startswith(DDIGRAPH) and iri not in _defined())


def test_the_lens_terms_are_defined_with_their_kind() -> None:
    rdflib = pytest.importorskip("rdflib")

    from ddigraph.lens.rdf import MEMBER, MEMBERSHIP, TERMS, USER_ID, USER_ID_CLASS

    graph = rdflib.Graph().parse(str(COPIES[0]), format="turtle")
    owl = rdflib.Namespace("http://www.w3.org/2002/07/owl#")
    kinds = {
        str(term): {str(kind) for kind in graph.objects(rdflib.URIRef(term), rdflib.RDF.type)}
        for term in TERMS
    }

    assert kinds.pop(MEMBERSHIP) == kinds.pop(USER_ID_CLASS) == {str(owl.Class)}
    assert kinds.pop(MEMBER) == kinds.pop(USER_ID) == {str(owl.ObjectProperty)}
    assert set(map(frozenset, kinds.values())) == {frozenset({str(owl.DatatypeProperty)})}
    for term in TERMS:
        assert graph.value(rdflib.URIRef(term), rdflib.RDFS.comment), term


def test_a_lens_term_without_a_description_stops_the_script(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib.util

    from ddigraph.rdf.vocabulary import DDIGRAPH

    spec = importlib.util.spec_from_file_location("generate_vocabulary", SCRIPT)
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    monkeypatch.setattr(script, "TERMS", (*script.TERMS, DDIGRAPH + "novel"))

    with pytest.raises(SystemExit, match=r"\['novel'\]"):
        script.render("", {})


def test_document_asserts_nothing_about_other_vocabularies() -> None:
    """Statements about DISCO or SKOS terms belong in their documents.

    Publishing ``disco:Question a owl:Class`` from here would be asserting
    facts about someone else's vocabulary, and a consumer merging both
    documents would get our version of their term.
    """
    rdflib = pytest.importorskip("rdflib")

    from ddigraph.rdf.vocabulary import DDIGRAPH

    graph = rdflib.Graph().parse(str(COPIES[0]), format="turtle")

    foreign = sorted(
        str(subject)
        for subject in set(graph.subjects())
        if isinstance(subject, rdflib.URIRef) and not str(subject).startswith(DDIGRAPH)
    )

    assert not foreign, f"document makes claims about foreign terms: {foreign}"


def test_inverted_predicates_are_declared_inverse_not_subproperty() -> None:
    """Direction is the one thing a reasoner cannot recover on its own.

    The graph models a code list container-first; SKOS models it
    member-first. Declaring ``ddigraph:hasCategory`` a subproperty of
    ``skos:inScheme`` would tell a reasoner the scheme is in the concept.
    """
    rdflib = pytest.importorskip("rdflib")

    from ddigraph.rdf.vocabulary import DDIGRAPH, is_inverted_predicate, project_predicate_iri
    from ddigraph.schema._generated.model import RELATIONSHIPS

    graph = rdflib.Graph().parse(str(COPIES[0]), format="turtle")
    owl = rdflib.Namespace("http://www.w3.org/2002/07/owl#")

    inverted = sorted({rel.type for rel in RELATIONSHIPS if is_inverted_predicate(rel.type)})
    assert inverted, "guard the guard: the inverted set must not be empty"

    for rel_type in inverted:
        subject = rdflib.URIRef(project_predicate_iri(rel_type))
        assert (subject, owl.inverseOf, None) in graph, f"{rel_type} is not declared inverse"
        assert (subject, rdflib.RDFS.subPropertyOf, None) not in graph, (
            f"{rel_type} is declared a subproperty of the predicate it inverts"
        )

    assert DDIGRAPH  # the namespace the assertions above are scoped to


def test_a_cdi_label_is_declared_a_subclass_of_its_cdi_class() -> None:
    rdflib = pytest.importorskip("rdflib")

    from ddigraph.rdf.vocabulary import CDI, class_iris, project_class_iri
    from ddigraph.schema._generated.model import LABELS

    graph = rdflib.Graph().parse(str(COPIES[0]), format="turtle")
    declared = 0
    for label in LABELS["cdi"]:
        subject = rdflib.URIRef(project_class_iri(label))
        parents = {str(iri) for iri in graph.objects(subject, rdflib.RDFS.subClassOf)}
        official = {iri for iri in class_iris(label) if iri.startswith(CDI)}
        assert {iri for iri in parents if iri.startswith(CDI)} == official, label
        declared += len(official)

    assert declared == len(LABELS["cdi"]) - 1  # all but CDIGenericEntity


def test_a_stale_cdi_table_fails_the_check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("generate_vocabulary", SCRIPT)
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    committed = script.CDI_MODULE.read_text(encoding="utf-8")
    monkeypatch.setattr(script, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(script, "OUTPUTS", (tmp_path / "vocabulary.ttl",))
    monkeypatch.setattr(script, "CDI_MODULE", tmp_path / "_cdi_classes.py")

    assert script.main([]) == 0
    assert script.CDI_MODULE.read_text(encoding="utf-8") == committed
    assert script.main(["--check"]) == 0
    script.CDI_MODULE.write_text(committed.replace("CDI_CLASSES", "CDI_CLASS"), encoding="utf-8")
    assert script.main(["--check"]) == 1


def test_the_pre_commit_hook_runs_when_an_ontology_the_script_reads_changes() -> None:
    import importlib.util
    import re

    yaml = pytest.importorskip("yaml")
    config = yaml.safe_load((REPO_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hooks = [hook for repo in config["repos"] for hook in repo["hooks"]]
    (files,) = [hook["files"] for hook in hooks if hook["id"] == "vocabulary-document-up-to-date"]
    spec = importlib.util.spec_from_file_location("generate_vocabulary", SCRIPT)
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)

    for folder in script.CDI_ONTOLOGIES:
        for path in folder.glob("*.ttl"):
            assert re.search(files, path.relative_to(REPO_ROOT).as_posix()), path
