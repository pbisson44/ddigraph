"""Tests for :mod:`ddigraph.lens.memory`: the rules every in-memory lens shares.

:class:`LawTests` checks the lens laws (``tests/lens_laws.py``) and rules 1
to 7 of :mod:`ddigraph.lens.memory` on one lens. ``TestMemoryLens`` runs it
on the reference lens; ``tests/test_lens_networkx.py``, ``test_lens_pandas.py``
and ``test_lens_rdf.py`` run it on theirs, each saying how to make the lens
and how a user sets a property in its backend.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

import msgspec
import pytest
from hypothesis import HealthCheck, given, settings
from lens_laws import assert_get_put, assert_isolation, assert_put_get

from ddigraph import ir, testing, urn
from ddigraph.conform import Canonical, canonical, diff
from ddigraph.ir.model import GraphChunk, Node, Provenance, Relationship, Text
from ddigraph.lens import Lens, WriteResult, memory
from ddigraph.lens.memory import MemoryLens
from ddigraph.schema._generated.model import LABELS

FIXTURES = Path(__file__).parent / "fixtures"
CODEBOOK = FIXTURES / "codebook_sample.xml"
LIFECYCLE = FIXTURES / "fragment_instance.xml"

#: Hypothesis's ci profile, unless HYPOTHESIS_PROFILE names another.
PROFILE = settings.get_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))

#: Document strategies, by flavor.
STRATEGIES = {
    "codebook": testing.codebooks,
    "lifecycle": testing.fragment_instances,
    "cdi": testing.cdi_wrappers,
}

#: A FragmentInstance that shares q1, cl1 and cat1 with ``fragment_instance.xml``.
SHARING = """<?xml version="1.0" encoding="UTF-8"?>
<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3"
                  xmlns:d="ddi:datacollection:3_3" xmlns:l="ddi:logicalproduct:3_3">
  <Fragment>
    <d:QuestionItem id="q1" agency="test.org" version="1.0">
      <r:URN>urn:ddi:test.org:q1:1.0</r:URN>
      <r:Agency>test.org</r:Agency><r:ID>q1</r:ID><r:Version>1.0</r:Version>
      <r:Label><r:Content>Question 1</r:Content></r:Label>
      <d:QuestionItemName><r:String>Q1</r:String></d:QuestionItemName>
      <d:QuestionText><d:LiteralText>
        <d:Text>What is your age?</d:Text>
      </d:LiteralText></d:QuestionText>
      <d:CodeDomain><r:CodeListReference>
        <r:Agency>test.org</r:Agency><r:ID>cl1</r:ID><r:Version>1.0</r:Version>
        <r:TypeOfObject>CodeList</r:TypeOfObject>
      </r:CodeListReference></d:CodeDomain>
    </d:QuestionItem>
  </Fragment>
  <Fragment>
    <l:CodeList id="cl1" agency="test.org" version="1.0">
      <r:URN>urn:ddi:test.org:cl1:1.0</r:URN>
      <r:Agency>test.org</r:Agency><r:ID>cl1</r:ID><r:Version>1.0</r:Version>
      <r:Label><r:Content>Age Groups</r:Content></r:Label>
      <l:Code><r:CategoryReference>
        <r:Agency>test.org</r:Agency><r:ID>cat1</r:ID><r:Version>1.0</r:Version>
        <r:TypeOfObject>Category</r:TypeOfObject>
      </r:CategoryReference></l:Code>
    </l:CodeList>
  </Fragment>
  <Fragment>
    <l:Category id="cat1" agency="test.org" version="1.0">
      <r:Agency>test.org</r:Agency><r:ID>cat1</r:ID><r:Version>1.0</r:Version>
      <r:Label><r:Content>Under 18</r:Content></r:Label>
    </l:Category>
  </Fragment>
  <Fragment>
    <d:QuestionItem id="q2" agency="test.org" version="1.0">
      <r:Agency>test.org</r:Agency><r:ID>q2</r:ID><r:Version>1.0</r:Version>
      <d:CodeDomain><r:CodeListReference>
        <r:Agency>test.org</r:Agency><r:ID>cl1</r:ID><r:Version>1.0</r:Version>
        <r:TypeOfObject>CodeList</r:TypeOfObject>
      </r:CodeListReference></d:CodeDomain>
    </d:QuestionItem>
  </Fragment>
</FragmentInstance>
"""


#: A DDI-CDI Wrapper whose Category is ``fragment_instance.xml``'s cat1, by its URN.
CDI_SHARING = """<?xml version="1.0" encoding="UTF-8"?>
<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">
  <Category>
    <identifier><ddiIdentifier>
      <dataIdentifier>cat1</dataIdentifier>
      <registrationAuthorityIdentifier>test.org</registrationAuthorityIdentifier>
      <versionIdentifier>1.0</versionIdentifier>
    </ddiIdentifier></identifier>
    <name><name>Under 18</name></name>
  </Category>
</Wrapper>
"""

#: A DDI-CDI Wrapper whose Concept refers to that cat1 without holding it, so cat1 is a stub.
CDI_REFERRING = """<?xml version="1.0" encoding="UTF-8"?>
<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">
  <Concept>
    <identifier><ddiIdentifier>
      <dataIdentifier>k</dataIdentifier>
      <registrationAuthorityIdentifier>test.org</registrationAuthorityIdentifier>
      <versionIdentifier>1.0</versionIdentifier>
    </ddiIdentifier></identifier>
    <Concept_uses_Concept><ddiReference>
      <dataIdentifier>cat1</dataIdentifier>
      <registrationAuthorityIdentifier>test.org</registrationAuthorityIdentifier>
      <versionIdentifier>1.0</versionIdentifier>
    </ddiReference></Concept_uses_Concept>
  </Concept>
</Wrapper>
"""


def node(
    label: str,
    local_id: str,
    /,
    *,
    flavor: str = "codebook",
    source: str = "hand.xml",
    line: int | None = None,
    unresolved: str | None = None,
    **properties: Any,
) -> Node:
    """A node with a scoped identity, as a frontend would give it."""
    identity = urn.Scoped("d", local_id)
    return Node(
        key=urn.key(identity),
        label=label,
        identity=identity,
        properties=properties,
        provenance=Provenance(source, flavor, line),
        unresolved=unresolved,
    )


def dataset(dataset_id: str, source: str = "hand.xml") -> Node:
    """The Dataset node of a dataset."""
    identity = urn.Scoped(dataset_id, ":dataset")
    return Node(
        key=urn.key(identity),
        label="Dataset",
        identity=identity,
        properties={"dataset_id": dataset_id, "key_scheme": urn.KEY_SCHEME},
        provenance=Provenance(source, "codebook"),
    )


def rel(type_: str, start: Node, end: Node, **fields: Any) -> Relationship:
    """A relationship between two nodes."""
    return Relationship(type=type_, start=start.key, end=end.key, **fields)


def keys(chunks: list[GraphChunk]) -> set[str]:
    return {item.key for chunk in chunks for item in chunk.nodes if item.label != "Dataset"}


def labels(form: Canonical) -> dict[str, str]:
    return {item.key: item.label for item in form.nodes}


class LawTests:
    """The lens laws and rules 1 to 7, for the lens :meth:`make` makes."""

    def make(self) -> Lens:
        """Return a new, empty lens."""
        raise NotImplementedError

    def set_user_property(self, lens: Any, key: str, name: str, value: str) -> None:
        """Set a property on a node in the backend, as a user would."""
        raise NotImplementedError

    def user_property(self, lens: Any, key: str, name: str) -> object:
        """Return a property a user set on a node."""
        raise NotImplementedError

    def set_user_edge_property(self, lens: Any, rel: Relationship, name: str, value: str) -> None:
        """Set a property on a relationship in the backend, as a user would."""
        raise NotImplementedError

    def user_edge_property(self, lens: Any, rel: Relationship, name: str) -> object:
        """Return a property a user set on a relationship."""
        raise NotImplementedError

    def holds(self, lens: Any, item: Node) -> bool:
        """Return whether the backend still holds anything of a node, an edge to it included."""
        raise NotImplementedError

    # -- rule 8: the laws ---------------------------------------------------------------------

    @pytest.mark.parametrize("size", [1, 200])
    @pytest.mark.parametrize("path", sorted(FIXTURES.glob("*.xml")), ids=lambda path: path.name)
    def test_put_get_and_get_put_hold_for_each_fixture(self, path: Path, size: int) -> None:
        lens = self.make()
        assert_put_get(lens, ir.parse(path, dataset_id=path.stem, chunk_size=size), path.stem)
        assert_get_put(lens, path.stem)

    @pytest.mark.parametrize("flavor", STRATEGIES)
    def test_put_get_and_get_put_hold_for_generated_documents(self, flavor: str) -> None:
        @settings(PROFILE, deadline=None, suppress_health_check=[HealthCheck.too_slow])
        @given(STRATEGIES[flavor]())
        def check(document: str) -> None:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / f"{flavor}.xml"
                path.write_text(document, encoding="utf-8")
                stream = list(ir.parse(path, dataset_id=path.stem, chunk_size=3))
            lens = self.make()
            assert_put_get(lens, stream, path.stem)
            assert_get_put(lens, path.stem)

        check()

    def test_isolation_holds_for_two_codebook_datasets(self) -> None:
        first = list(ir.parse(CODEBOOK, dataset_id="first"))
        second = list(ir.parse(CODEBOOK, dataset_id="second"))
        assert_isolation(self.make(), ("first", first), ("second", second))

    def test_isolation_keeps_the_fragment_two_lifecycle_datasets_share(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "second.xml"
        path.write_text(SHARING, encoding="utf-8")
        first = list(ir.parse(LIFECYCLE, dataset_id="first"))
        second = list(ir.parse(path, dataset_id="second"))
        shared = keys(first) & keys(second)
        assert len(shared) == 3  # q1, cl1 and cat1
        lens = self.make()

        assert_isolation(lens, ("first", first), ("second", second))

        form = canonical(lens.read(dataset_id="second"))
        assert shared <= {item.key for item in form.nodes}
        among = [(r.type, r.ordinal) for r in form.relationships if {r.start, r.end} <= shared]
        assert sorted(among) == [("HAS_CATEGORY", 0), ("USES_CODELIST", None)]

    def test_a_node_a_lifecycle_and_a_cdi_dataset_share_has_a_label_of_each(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "cdi.xml"
        path.write_text(CDI_SHARING, encoding="utf-8")
        life = list(ir.parse(LIFECYCLE, dataset_id="life"))
        cdi = list(ir.parse(path, dataset_id="cdi"))
        (shared,) = keys(life) & keys(cdi)
        lens = self.make()
        lens.write(life, dataset_id="life")
        lens.write(cdi, dataset_id="cdi")

        by_life = canonical(lens.read(dataset_id="life"))

        assert labels(by_life) == labels(canonical(life))  # cat1 is a Category here
        assert by_life.relationships == canonical(life).relationships
        category = next(item for item in by_life.nodes if item.key == shared)
        assert category.properties == {  # one set of properties: CDI set the ones it owns
            "ddi_id": "cat1",
            "agency": "test.org",
            "version": "1.0",
            "urn": "urn:ddi:test.org:cat1:1.0",
            "name": Text("Under 18"),
            "category_label": Text("Under 18"),
        }
        assert diff(canonical(cdi), canonical(lens.read(dataset_id="cdi"))) == []
        everything = canonical(lens.read())
        assert labels(everything) == labels(canonical(life)) | labels(canonical(cdi))  # "cdi" first

    def test_a_cdi_stub_adds_its_label_to_a_lifecycle_node(self, tmp_path: Path) -> None:
        path = tmp_path / "cdi.xml"
        path.write_text(CDI_REFERRING, encoding="utf-8")
        life = list(ir.parse(LIFECYCLE, dataset_id="life"))
        cdi = list(ir.parse(path, dataset_id="cdi"))
        (shared,) = keys(life) & keys(cdi)
        lens = self.make()
        lens.write(life, dataset_id="life")
        lens.write(cdi, dataset_id="cdi")

        by_cdi = canonical(lens.read(dataset_id="cdi"))

        assert diff(canonical(life), canonical(lens.read(dataset_id="life"))) == []
        concept = next(item for item in by_cdi.nodes if item.key == shared)
        assert (concept.label, concept.unresolved) == ("CDIConcept", None)  # the node is real
        assert by_cdi.relationships == canonical(cdi).relationships
        assert labels(canonical(lens.read()))[shared] == "CDIConcept"

    # -- rules 1 and 2: membership and reads ----------------------------------------------------

    @pytest.mark.parametrize("label", ["Variable", "Dataset"])
    def test_a_node_without_provenance_is_refused(self, label: str) -> None:
        given = dataset("a") if label == "Dataset" else node(label, "v")
        orphan = msgspec.structs.replace(given, provenance=None)
        with pytest.raises(ValueError, match="needs its provenance"):
            self.make().write([GraphChunk(nodes=[orphan])], dataset_id="a")

    def test_reads_give_each_node_the_provenance_of_its_membership(self) -> None:
        lens = self.make()
        in_a = node("Concept", "shared", source="a.xml", line=3)
        in_b = node("Concept", "shared", source="b.xml", flavor="codebook")
        lens.write([GraphChunk(nodes=[dataset("b", "b.xml"), in_b])], dataset_id="b")
        lens.write([GraphChunk(nodes=[dataset("a", "a.xml"), in_a])], dataset_id="a")

        def provenance(form: Canonical, key: str) -> Provenance | None:
            return next(item.provenance for item in form.nodes if item.key == key)

        by_a = canonical(lens.read(dataset_id="a"))
        by_b = canonical(lens.read(dataset_id="b"))
        assert [item.label for item in by_a.nodes].count("Dataset") == 1
        assert provenance(by_a, in_a.key) == in_a.provenance
        assert provenance(by_b, in_a.key) == in_b.provenance
        assert provenance(by_b, dataset("b").key) == Provenance("b.xml", "codebook")

        everything = list(lens.read())
        assert [item.label for item in everything[0].nodes[:2]] == ["Dataset", "Dataset"]
        whole = canonical(everything)
        assert provenance(whole, in_a.key) == in_a.provenance  # "a" is the lowest dataset
        assert whole.relationships == ()  # a membership is no relationship
        assert canonical(lens.read(dataset_id="c")).nodes == ()

    def test_a_reload_replaces_the_provenance_of_each_node(self) -> None:
        lens = self.make()
        old, new = Provenance("old.xml", "codebook", 7), Provenance("new.xml", "codebook")
        for provenance in (old, new):
            home = msgspec.structs.replace(dataset("a"), provenance=provenance)
            variable = msgspec.structs.replace(node("Variable", "v"), provenance=provenance)
            lens.write([GraphChunk([home, variable])], dataset_id="a")

        form = canonical(lens.read(dataset_id="a"))

        assert [item.provenance for item in form.nodes] == [new, new]

    # -- rule 3: nodes by key -------------------------------------------------------------------

    def test_a_real_node_fills_a_stub_in_place(self) -> None:
        lens = self.make()
        variable = node("Variable", "v", name=Text("age"))
        stub = node("Universe", "c", unresolved="not_in_file")
        uses = rel("USES_CONCEPT", variable, stub, resolution="exact")
        lens.write([GraphChunk([dataset("a"), variable, stub], [uses])], dataset_id="a")
        real = node("Concept", "c", label=Text("Age"))

        lens.write([GraphChunk([dataset("b"), real])], dataset_id="b")

        form = canonical(lens.read(dataset_id="a"))
        filled = next(item for item in form.nodes if item.key == real.key)
        assert (filled.label, filled.unresolved, filled.properties) == (
            "Concept",
            None,
            {"label": Text("Age")},
        )
        assert form.relationships == (uses,)

    def test_a_stub_never_changes_an_existing_node(self) -> None:
        lens = self.make()
        real = node("Concept", "c", label=Text("Age"))
        lens.write([GraphChunk([dataset("a"), real])], dataset_id="a")

        lens.write(
            [GraphChunk([dataset("b"), node("Universe", "c", unresolved="not_in_file")])],
            dataset_id="b",
        )

        for name in ("a", "b"):
            kept = next(i for c in lens.read(dataset_id=name) for i in c.nodes if i.key == real.key)
            assert (kept.label, kept.unresolved, kept.properties) == (
                "Concept",
                None,
                real.properties,
            )

    def test_a_reload_drops_a_removed_property_and_keeps_a_users(self) -> None:
        lens = self.make()
        first = node("Variable", "v", name=Text("age"), label=Text("Age", "en"))
        lens.write([GraphChunk([dataset("a"), first])], dataset_id="a")
        self.set_user_property(lens, first.key, "embedding", "kept")

        lens.write(
            [GraphChunk([dataset("a"), node("Variable", "v", name=Text("years"))])], dataset_id="a"
        )

        read = next(i for c in lens.read(dataset_id="a") for i in c.nodes if i.key == first.key)
        assert read.properties == {"name": Text("years")}
        assert self.user_property(lens, first.key, "embedding") == "kept"

    def test_a_text_s_translations_go_with_it(self) -> None:
        """A CDI file that sets a DDI-L Category's label removes the label's translations."""
        lens = self.make()
        texts: dict[str, Any] = {
            "label": Text("Yes", "en"),
            "label_translations": ["Oui"],
            "label_translation_langs": ["fr"],
        }
        life = node("Category", "c", flavor="lifecycle", **texts)
        lens.write([GraphChunk([dataset("life"), life])], dataset_id="life")
        cdi = node("CDICategory", "c", flavor="cdi", label=Text("Y"))
        lens.write([GraphChunk([dataset("cdi"), cdi])], dataset_id="cdi")

        read = next(i for c in lens.read(dataset_id="life") for i in c.nodes if i.key == life.key)
        assert read.properties == {"label": Text("Y")}

        # The other way round, CDI reads the label alone, as its label owns no translations.
        lens = self.make()
        lens.write([GraphChunk([dataset("cdi"), cdi])], dataset_id="cdi")
        lens.write([GraphChunk([dataset("life"), life])], dataset_id="life")
        for dataset_id, expected in (("cdi", {"label": texts["label"]}), ("life", texts)):
            read = next(
                i for c in lens.read(dataset_id=dataset_id) for i in c.nodes if i.key == life.key
            )
            assert read.properties == expected

    # -- rule 4: relationships ------------------------------------------------------------------

    def test_writing_a_relationship_again_updates_it_and_keeps_a_users_property(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # No stream relationship type owns a property yet, so USES_CATEGORY gets two.
        owned = memory.relationship_properties("IN_DATASET")
        monkeypatch.setitem(memory._RELATIONSHIP_PROPERTIES, "USES_CATEGORY", owned)
        lens = self.make()
        variable, category, home = node("Variable", "v"), node("Category", "c"), dataset("a")
        properties = {"source": "a.xml", "flavor": "x"}
        first = rel("USES_CATEGORY", variable, category, ordinal=0, properties=properties)
        second = rel("USES_CATEGORY", variable, category, ordinal=1, resolution="exact")
        lens.write([GraphChunk([home, variable, category], [first, second])], dataset_id="a")
        self.set_user_edge_property(lens, first, "weight", "kept")

        again = msgspec.structs.replace(
            first, properties={"source": "b.xml"}, resolution="latest-declared"
        )
        lens.write([GraphChunk([home, variable, category], [again])], dataset_id="a")

        form = canonical(lens.read(dataset_id="a"))
        assert form.relationships == (again, second)
        assert self.user_edge_property(lens, first, "weight") == "kept"

    def test_a_relationship_to_no_node_is_refused(self) -> None:
        lens = self.make()
        variable = node("Variable", "v")
        dangling = rel("USES_CONCEPT", variable, node("Concept", "nowhere"))
        with pytest.raises(ValueError, match="no node"):
            lens.write([GraphChunk([dataset("a"), variable], [dangling])], dataset_id="a")

    # -- rule 5: purge --------------------------------------------------------------------------

    def test_purge_deletes_what_only_the_dataset_holds_and_counts_it(self) -> None:
        lens = self.make()
        shared, only_a, only_b = node("Concept", "s"), node("Variable", "a"), node("Variable", "b")
        uses_a = rel("USES_CONCEPT", only_a, shared)
        uses_b = rel("USES_CONCEPT", only_b, shared)
        lens.write([GraphChunk([dataset("a"), shared, only_a], [uses_a])], dataset_id="a")
        lens.write([GraphChunk([dataset("b"), shared, only_b], [uses_b])], dataset_id="b")

        assert lens.purge("a") == 2

        form = canonical(lens.read())
        assert {item.key for item in form.nodes} == {dataset("b").key, shared.key, only_b.key}
        assert form.relationships == (uses_b,)
        assert lens.purge("a") == 0
        assert lens.purge("b") == 3
        assert canonical(lens.read()).nodes == ()

    def test_purge_leaves_no_edge_to_a_node_it_deletes(self) -> None:
        lens = self.make()
        kept, gone = node("Variable", "k"), node("Concept", "g")
        uses = rel("USES_CONCEPT", kept, gone)
        lens.write([GraphChunk([dataset("a"), kept, gone], [uses])], dataset_id="a")
        lens.write([GraphChunk([dataset("b"), kept])], dataset_id="b")

        assert lens.purge("a") == 2

        assert canonical(lens.read()).relationships == ()
        assert self.holds(lens, kept)
        assert not self.holds(lens, gone)

    # -- rule 6: values -------------------------------------------------------------------------

    def test_values_keep_their_type(self) -> None:
        stream = [
            GraphChunk(
                [
                    dataset("a"),
                    node(
                        "Variable",
                        "v",
                        name=Text("age"),
                        label=Text("Age", "en"),
                        description=Text("No language"),
                        external_references=["b", "a", "c"],
                    ),
                    node("Category", "c", external_references=[2, 1]),
                    node("Category", "d", external_references=[2.0, 0.5]),
                    node("Category", "e", external_references=[True, False]),
                    node("Sequence", "s", flavor="lifecycle", construct_count=3),
                    node("Sequence", "t", flavor="lifecycle"),
                ]
            )
        ]
        assert_put_get(self.make(), stream, "a")

    def test_a_language_tag_keeps_its_case_and_subtags(self) -> None:
        texts = [Text("Age", "en-US"), Text("Âge", "fr-CA"), Text("年龄", "zh-Hant-TW")]
        variables = [node("Variable", f"v{at}", label=text) for at, text in enumerate(texts)]
        assert_put_get(self.make(), [GraphChunk([dataset("a"), *variables])], "a")

    @pytest.mark.parametrize("lang", ["", "en_US", "en\n", "toolongtag"])
    def test_a_language_that_is_no_language_tag_is_refused(self, lang: str) -> None:
        given = node("Variable", "v", label=Text("Age", lang))
        with pytest.raises(ValueError, match="which is no language tag"):
            self.make().write([GraphChunk([dataset("a"), given])], dataset_id="a")

    # -- rule 7: dry run ------------------------------------------------------------------------

    def test_a_dry_run_counts_and_changes_nothing(self) -> None:
        lens = self.make()
        lens.write(
            [GraphChunk([dataset("a"), node("Variable", "v", name=Text("age"))])], dataset_id="a"
        )
        before = canonical(lens.read())
        variable = node("Variable", "v", name=Text("years"))
        stub = node("Concept", "c", unresolved="not_in_file")
        stream = [GraphChunk([dataset("b"), variable, stub], [rel("USES_CONCEPT", variable, stub)])]

        result = lens.write(stream, dataset_id="b", dry_run=True)

        assert result == WriteResult(nodes=3, relationships=1, stubs=1, dry_run=True)
        assert canonical(lens.read()) == before
        assert lens.write(stream, dataset_id="b") == WriteResult(nodes=3, relationships=1, stubs=1)
        assert canonical(lens.read()) != before

    def test_a_dry_run_still_refuses_a_bad_stream(self) -> None:
        orphan = msgspec.structs.replace(node("Variable", "v"), provenance=None)
        with pytest.raises(ValueError, match="needs its provenance"):
            self.make().write([GraphChunk(nodes=[orphan])], dataset_id="a", dry_run=True)


class TestMemoryLens(LawTests):
    def make(self) -> MemoryLens:
        return MemoryLens()

    def set_user_property(self, lens: Any, key: str, name: str, value: str) -> None:
        stored = msgspec.msgpack.decode(lens.nodes[key], type=Node)
        stored.properties[name] = value
        lens.nodes[key] = msgspec.msgpack.encode(stored)

    def user_property(self, lens: Any, key: str, name: str) -> object:
        return msgspec.msgpack.decode(lens.nodes[key], type=Node).properties.get(name)

    def set_user_edge_property(self, lens: Any, rel: Relationship, name: str, value: str) -> None:
        edge = memory.edge_id(rel)
        stored = msgspec.msgpack.decode(lens.relationships[edge], type=Relationship)
        stored.properties[name] = value
        lens.relationships[edge] = msgspec.msgpack.encode(stored)

    def user_edge_property(self, lens: Any, rel: Relationship, name: str) -> object:
        edge = memory.edge_id(rel)
        stored = msgspec.msgpack.decode(lens.relationships[edge], type=Relationship)
        return stored.properties.get(name)

    def holds(self, lens: Any, item: Node) -> bool:
        stored = [*lens.nodes, *lens.labels, *lens.memberships, *lens.relationships]
        return any(item.key in str(entry) for entry in stored)


# -- the reference lens's own storage ---------------------------------------------------------


def test_the_memory_lens_stores_messagepack_and_needs_no_ddl() -> None:
    lens = MemoryLens()
    variable, home = node("Variable", "v", name=Text("age")), dataset("a")
    lens.write([GraphChunk([home, variable])], dataset_id="a")

    assert lens.ddl() == []
    assert isinstance(lens, Lens)
    assert msgspec.msgpack.decode(lens.nodes[variable.key], type=Node) == msgspec.structs.replace(
        variable, provenance=None
    )
    assert msgspec.msgpack.decode(lens.nodes[home.key], type=Node) == home  # its own provenance
    assert lens.labels == {home.key: ["Dataset"], variable.key: ["Variable"]}
    assert list(lens.memberships) == [variable.key]
    assert msgspec.msgpack.decode(lens.memberships[variable.key]["a"]) == {
        "source": "hand.xml",
        "flavor": "codebook",
        "line": None,
    }


# -- the shared checks --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"key": "0" * 32}, "the key is not the key of"),
        ({"label": "Nothing"}, "no codebook label 'Nothing'"),
        ({"properties": {"color": "red"}}, "does not own a property 'color'"),
        ({"properties": {"label": "Age"}}, "label is a text property"),
        ({"properties": {"ddi_id": Text("age")}}, "ddi_id is a str property"),
        ({"properties": {"name": "age"}}, "name is a text property"),
        ({"properties": {"name_translations": ["a"]}}, "does not own a property 'name_trans"),
        ({"properties": {"external_references": ("a",)}}, "external_references is a list"),
        ({"properties": {"external_references": [None]}}, "external_references is a list"),
        ({"properties": {"external_references": [float("nan")]}}, "is a list"),
        ({"properties": {"external_references": [2**63]}}, "is a list"),
        ({"properties": {"external_references": []}}, "is a list"),
        ({"properties": {"external_references": [Text("a")]}}, "is a list"),
        ({"properties": {"external_references": ["a", 1]}}, "is a list"),
        ({"properties": {"external_references": [1, 1.5]}}, "is a list"),
        ({"properties": {"external_references": [True, 1]}}, "is a list"),
    ],
)
def test_a_node_that_breaks_the_rules_is_refused(change: dict[str, Any], message: str) -> None:
    bad = msgspec.structs.replace(node("Variable", "v"), **change)
    with pytest.raises(ValueError, match=message):
        MemoryLens().write([GraphChunk([bad])], dataset_id="a")


@pytest.mark.parametrize(
    ("translations", "message"),
    [
        ({"label_translations": ["Oui"]}, "do not pair up"),
        ({"label_translations": ["Oui"], "label_translation_langs": ["en"]}, "one text per"),
        ({"label_translations": ["Ja"], "label_translation_langs": ["no tag"]}, "no language tag"),
    ],
    ids=["unpaired", "language-twice", "no-tag"],
)
def test_a_text_s_broken_translations_are_refused(
    translations: dict[str, Any], message: str
) -> None:
    """A DDI-L text keeps one text per language, the primary one first (rule 6)."""
    bad = node("Category", "c", flavor="lifecycle", label=Text("Yes", "en"), **translations)
    with pytest.raises(ValueError, match=message):
        MemoryLens().write([GraphChunk([bad])], dataset_id="a")


def test_broken_user_ids_are_refused() -> None:
    """A node's user IDs pair up, sorted by type then value, each once (rule 6)."""
    bad = node("Category", "c", flavor="lifecycle", user_ids=["2", "1"], user_id_types=["", ""])
    with pytest.raises(ValueError, match="not sorted by type, then value"):
        MemoryLens().write([GraphChunk([bad])], dataset_id="a")


def test_a_node_s_user_ids_are_kept() -> None:
    ids: dict[str, Any] = {"user_ids": ["100", "CL5"], "user_id_types": ["IMDB", "SSME"]}
    lens = MemoryLens()
    lens.write([GraphChunk([node("CodeList", "c", flavor="lifecycle", **ids)])], dataset_id="a")
    assert [item.properties for item in canonical(lens.read()).nodes] == [ids]


def test_a_text_s_translations_are_kept() -> None:
    texts: dict[str, Any] = {
        "label": Text("Yes", "en"),
        "label_translations": ["Oui"],
        "label_translation_langs": ["fr"],
    }
    lens = MemoryLens()
    lens.write([GraphChunk([node("Category", "c", flavor="lifecycle", **texts)])], dataset_id="a")
    assert [item.properties for item in canonical(lens.read()).nodes] == [texts]


@pytest.mark.parametrize(
    ("value", "kind"), [(True, "int"), (1.0, "int"), (2**63, "int"), ("1", "int")]
)
def test_an_int_property_takes_only_an_int(value: object, kind: str) -> None:
    bad = node("Sequence", "s", flavor="lifecycle", construct_count=value)
    with pytest.raises(ValueError, match=f"construct_count is a {kind} property"):
        MemoryLens().write([GraphChunk([bad])], dataset_id="a")


def test_an_int_takes_the_signed_64_bit_range() -> None:
    lowest = node("Sequence", "s", flavor="lifecycle", construct_count=-(2**63))
    highest = node("Sequence", "t", flavor="lifecycle", construct_count=2**63 - 1)
    lens = MemoryLens()
    lens.write([GraphChunk([lowest, highest])], dataset_id="a")
    assert {item.properties["construct_count"] for item in canonical(lens.read()).nodes} == {
        -(2**63),
        2**63 - 1,
    }


def test_a_node_is_read_with_its_one_label_of_the_flavor_read() -> None:
    codebook, cdi = Provenance("a.xml", "codebook"), Provenance("b.xml", "cdi")
    assert memory.label_in(["CDICategory", "Category"], codebook, "c") == "Category"
    assert memory.label_in(["CDICategory", "Category"], cdi, "c") == "CDICategory"
    assert memory.label_in(["Dataset"], codebook, "d") == "Dataset"  # its flavor is system
    with pytest.raises(ValueError, match="0 cdi labels"):
        memory.label_in(["Category"], cdi, "c")
    with pytest.raises(ValueError, match="2 codebook labels"):
        memory.label_in(["Category", "Concept"], codebook, "c")
    with pytest.raises(ValueError, match="0 rdf labels"):
        memory.label_in(["Category"], Provenance("c.ttl", "rdf"), "c")


@pytest.mark.parametrize(("one", "other"), [("lifecycle", "lifecycle4"), ("cdi", "cdi11")])
def test_a_node_two_versions_name_apart_is_refused_when_one_name_is_a_label_of_both(
    one: str, other: str
) -> None:
    """A node's second write is refused when exactly one of its two names is a shared label.

    As the lifecycle4 and cdi11 pages say: one name is a label both versions have, and the
    other is a label only its own version has.
    """
    shared = set(LABELS[one]) & set(LABELS[other])
    for first, second in ((one, other), (other, one)):
        for label in LABELS[second]:
            written = node(label, "x", flavor=second)
            for stored in LABELS[first]:
                if (stored in shared) != (label in shared):
                    with pytest.raises(ValueError, match=f"a {first} dataset holds the node too"):
                        memory.type_labels([stored], written, [first])
                else:
                    memory.type_labels([stored], written, [first])
    if one == "cdi":  # the four labels the cdi11 page names
        assert set(LABELS[one]) ^ set(LABELS[other]) == {
            "CDIDataStore",
            "CDIPhysicalRecordSegment",
            "CDILogicalRecordRepository",
            "CDISegment",
        }


def test_a_dataset_node_must_name_the_dataset_written() -> None:
    with pytest.raises(ValueError, match="the Dataset node of 'a', written to 'b'"):
        MemoryLens().write([GraphChunk([dataset("a")])], dataset_id="b")


def test_a_relationship_that_breaks_the_rules_is_refused() -> None:
    variable, concept = node("Variable", "v"), node("Concept", "c")
    for bad, message in [
        (rel("NO_SUCH_TYPE", variable, concept), "no relationship type 'NO_SUCH_TYPE'"),
        (rel("USES_CONCEPT", variable, concept, properties={"w": 1}), "does not own"),
        (rel("IN_DATASET", variable, concept), "no stream relationship type 'IN_DATASET'"),
        (rel("USES_CONCEPT", variable, concept, ordinal=0), "takes no ordinal"),
        (rel("USES_CATEGORY", variable, concept), "needs an ordinal"),
    ]:
        with pytest.raises(ValueError, match=message):
            MemoryLens().write([GraphChunk([variable, concept], [bad])], dataset_id="a")


def test_a_relationship_may_end_at_a_node_an_earlier_write_stored() -> None:
    lens = MemoryLens()
    variable, concept = node("Variable", "v"), node("Concept", "c")
    lens.write([GraphChunk([concept])], dataset_id="a")

    lens.write([GraphChunk([variable], [rel("USES_CONCEPT", variable, concept)])], dataset_id="a")

    assert len(canonical(lens.read(dataset_id="a")).relationships) == 1


def test_reads_put_the_dataset_nodes_first_and_each_edge_with_its_later_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(memory, "READ_CHUNK_SIZE", 2)
    lens = MemoryLens()
    nodes = sorted((node("Concept", name) for name in "abcde"), key=lambda item: item.key)
    first, *_, last = nodes
    edges = [rel("USES_CONCEPT", last, first), rel("USES_CONCEPT", first, nodes[1])]
    lens.write([GraphChunk([*nodes, dataset("a")], edges)], dataset_id="a")

    chunks = list(lens.read(dataset_id="a"))

    assert [[item.key for item in chunk.nodes] for chunk in chunks] == [
        [dataset("a").key, first.key],
        [nodes[1].key, nodes[2].key],
        [nodes[3].key, last.key],
    ]
    assert [len(chunk.relationships) for chunk in chunks] == [0, 1, 1]
    assert chunks[2].relationships == [edges[0]]


def test_a_read_leaves_out_what_the_spec_does_not_own() -> None:
    lens = MemoryLens()
    variable = node("Variable", "v", name=Text("age"))
    lens.write([GraphChunk([dataset("a"), variable])], dataset_id="a")
    stored = msgspec.msgpack.decode(lens.nodes[variable.key], type=Node)
    stored.properties["embedding"] = "user"
    lens.nodes[variable.key] = msgspec.msgpack.encode(stored)

    read = next(i for c in lens.read(dataset_id="a") for i in c.nodes if i.key == variable.key)

    assert read.properties == {"name": Text("age")}


def test_a_failing_stream_keeps_what_came_before() -> None:
    lens = MemoryLens()
    orphan = msgspec.structs.replace(node("Variable", "late"), provenance=None)
    with pytest.raises(ValueError):
        lens.write([GraphChunk([dataset("a")]), GraphChunk([orphan])], dataset_id="a")
    assert [item.label for item in canonical(lens.read()).nodes] == ["Dataset"]


def test_the_read_order_sorts_unordered_edges_first() -> None:
    edges = [("a", "R", "b", 1), ("a", "R", "b", None), ("a", "R", "b", 0), ("a", "Q", "c", None)]
    assert sorted(edges, key=memory.edge_order) == [
        ("a", "Q", "c", None),
        ("a", "R", "b", None),
        ("a", "R", "b", 0),
        ("a", "R", "b", 1),
    ]


def test_the_rules_cover_every_relationship_type_of_the_spec() -> None:
    from ddigraph.schema._generated.model import RELATIONSHIPS

    for spec in RELATIONSHIPS:
        assert {prop.name for prop in spec.properties} <= set(
            memory.relationship_properties(spec.type)
        )
