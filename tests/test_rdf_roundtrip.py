"""Round-trip tests: DDI XML -> RDF file -> ``read_graph`` gives the same IR.

``read_graph`` reads one dataset of a file the RDF lens wrote, through
``RDFLens``; ``tests/test_lens_rdf.py`` tests the layout and what the lens
refuses. These check the file side: formats, datasets, and errors.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ddigraph.conform import canonical
from ddigraph.exporter import export
from ddigraph.graph.view import iter_graph
from ddigraph.lens.rdf import KEY, RDFLens
from ddigraph.rdf.reader import EXTENSION_FORMATS, datasets, read_graph

rdflib = pytest.importorskip("rdflib")

FIXTURES = Path(__file__).parent / "fixtures"
ALL_FIXTURES = sorted(FIXTURES.glob("*.xml"))
LIFECYCLE = FIXTURES / "fragment_instance.xml"
CODEBOOK = FIXTURES / "codebook_sample.xml"


def _two_datasets(tmp_path: Path) -> Path:
    """Write one Turtle file holding the datasets ``a`` (DDI-L) and ``b`` (Codebook)."""
    lens = RDFLens()
    lens.write(iter_graph(LIFECYCLE, dataset_id="a"), dataset_id="a")
    lens.write(iter_graph(CODEBOOK, dataset_id="b"), dataset_id="b")
    out = tmp_path / "two.ttl"
    lens.graph.serialize(out, format="turtle")
    return out


@pytest.mark.parametrize("fixture", ALL_FIXTURES, ids=lambda p: p.stem)
def test_every_fixture_round_trips(fixture: Path, tmp_path: Path) -> None:
    """Nodes, stubs, provenance, ordinals and resolutions all come back."""
    out = tmp_path / "out.ttl"
    export(fixture, out)

    assert canonical(read_graph(out)) == canonical(iter_graph(fixture))


def test_the_first_chunk_starts_with_the_dataset_node(tmp_path: Path) -> None:
    out = tmp_path / "out.ttl"
    export(CODEBOOK, out)

    first = next(iter(read_graph(out))).nodes[0]

    assert (first.label, first.properties["dataset_id"]) == ("Dataset", "codebook_sample")


@pytest.mark.parametrize("suffix", [".ttl", ".nt", ".jsonld", ".rdf"])
def test_format_is_inferred_from_the_extension(suffix: str, tmp_path: Path) -> None:
    out = tmp_path / f"out{suffix}"
    graph = RDFLens()
    graph.write(iter_graph(LIFECYCLE), dataset_id="fragment_instance")
    graph.graph.serialize(out, format=EXTENSION_FORMATS[suffix], encoding="utf-8")

    assert canonical(read_graph(out)) == canonical(iter_graph(LIFECYCLE))


def test_format_overrides_the_extension(tmp_path: Path) -> None:
    out = tmp_path / "out.data"
    export(LIFECYCLE, tmp_path / "out.nt", format="ntriples")
    out.write_bytes((tmp_path / "out.nt").read_bytes())

    assert canonical(read_graph(out, format="nt")) == canonical(iter_graph(LIFECYCLE))


@pytest.mark.parametrize(
    "where", ["http", "file", "relative", "list", "nested", "scoped", "import"]
)
def test_a_json_ld_context_to_fetch_is_refused(where: str, tmp_path: Path) -> None:
    """The context is refused before rdflib fetches it, from the network or a local file."""
    (tmp_path / "context.jsonld").write_text('{"@context": {"@vocab": "urn:x:"}}')
    export(LIFECYCLE, tmp_path / "out.jsonld", format="jsonld")
    graph = json.loads((tmp_path / "out.jsonld").read_text(encoding="utf-8"))
    url = {
        "file": (tmp_path / "context.jsonld").as_uri(),
        "relative": "context.jsonld",
    }.get(where, "http://127.0.0.1:9/context.jsonld")
    context = {
        "list": [{"@vocab": "urn:x:"}, url],
        "nested": [[url]],
        "scoped": {"t": {"@id": "urn:x:t", "@context": url}},
        "import": {"@import": url},
    }.get(where, url)
    out = tmp_path / "in.jsonld"
    out.write_text(json.dumps({"@context": context, "@graph": graph}), encoding="utf-8")

    with pytest.raises(ValueError, match="names a JSON-LD context to fetch"):
        read_graph(out)


@pytest.mark.parametrize("where", ["top-level array", "graph item"])
def test_a_json_ld_context_in_a_list_item_is_refused(where: str, tmp_path: Path) -> None:
    """Each item of a list is checked too: a document array, or an entry of ``@graph``."""
    item = {"@context": "http://127.0.0.1:9/context.jsonld", "@id": "urn:x:a"}
    document: object = [item] if where == "top-level array" else {"@graph": [item]}
    out = tmp_path / "in.jsonld"
    out.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(ValueError, match="names a JSON-LD context to fetch"):
        read_graph(out)


def test_rdf_xml_with_a_doctype_is_refused(tmp_path: Path) -> None:
    """The DOCTYPE is refused before rdflib's RDF/XML parser expands its entities."""
    out = tmp_path / "out.rdf"
    export(LIFECYCLE, out, format="rdfxml")
    entities = '<!DOCTYPE rdf:RDF [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;">]>'
    out.write_text(entities + out.read_text(encoding="utf-8").split("?>", 1)[1])

    with pytest.raises(ValueError, match="has a DOCTYPE"):
        read_graph(out)


def test_rdf_xml_with_a_text_over_10_mb_is_read(tmp_path: Path) -> None:
    """The DOCTYPE check reads the file's start only, so libxml2's 10 MB text limit is not hit."""
    source = tmp_path / "big.xml"
    source.write_text(
        '<codeBook xmlns="ddi:codebook:2_5"><stdyDscr ID="s1"><method><dataColl>'
        f'<sampProc ID="sp">{"x" * 10_500_000}</sampProc></dataColl></method></stdyDscr></codeBook>'
    )
    out = tmp_path / "big.rdf"
    export(source, out, format="rdfxml", huge_tree=True)

    assert canonical(read_graph(out)) == canonical(iter_graph(source, huge_tree=True))


def test_a_file_of_two_datasets_needs_one_named(tmp_path: Path) -> None:
    out = _two_datasets(tmp_path)

    with pytest.raises(ValueError, match=r"holds 2 datasets \['a', 'b'\]"):
        read_graph(out)
    assert canonical(read_graph(out, dataset_id="b")) == canonical(
        iter_graph(CODEBOOK, dataset_id="b")
    )


def test_a_dataset_the_file_lacks_is_refused(tmp_path: Path) -> None:
    out = _two_datasets(tmp_path)

    with pytest.raises(ValueError, match=r"holds no dataset 'c'; it holds \['a', 'b'\]"):
        read_graph(out, dataset_id="c")


def test_datasets_lists_each_dataset_id() -> None:
    lens = RDFLens()
    lens.write(iter_graph(LIFECYCLE, dataset_id="z"), dataset_id="z")
    lens.write(iter_graph(LIFECYCLE, dataset_id="a"), dataset_id="a")

    assert datasets(lens.graph) == ["a", "z"]


def test_foreign_rdf_is_refused_rather_than_misread(tmp_path: Path) -> None:
    """A graph with no ddigraph dataset holds nothing the lens can read."""
    foreign = tmp_path / "foaf.ttl"
    foreign.write_text(
        "@prefix foaf: <http://xmlns.com/foaf/0.1/> .\n"
        '<http://example.net/alice> a foaf:Person ; foaf:name "Alice" .\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="holds 0 datasets"):
        read_graph(foreign)


def test_a_node_whose_key_disagrees_with_its_iri_is_refused(tmp_path: Path) -> None:
    """The reader never guesses: the lens refuses it as the stream is read."""
    lens = RDFLens()
    lens.write(iter_graph(LIFECYCLE), dataset_id="fragment_instance")
    subject = rdflib.URIRef("urn:ddi:test.org:inst1:1.0")
    lens.graph.set((subject, rdflib.URIRef(KEY), rdflib.Literal("0" * 32)))
    out = tmp_path / "out.ttl"
    lens.graph.serialize(out, format="turtle")

    with pytest.raises(ValueError, match="is not the IRI's key"):
        list(read_graph(out))


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="readable file"):
        read_graph(tmp_path / "nope.ttl")
