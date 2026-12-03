"""The mapping spec: it loads, it refuses a broken spec, and it holds the graph model.

``src/ddigraph/mm/overlay/*.toml`` is the graph model of ddigraph 0.6.0.
These tests once also mapped every label, relationship type and property
ddigraph 0.5's tables wrote onto the spec; those tables are gone, and
:data:`OLD_IDENTITY_FIELDS` and :data:`DROPPED` keep what the remaining
checks need of them.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest

from ddigraph.ir import model
from ddigraph.mm import Spec, SpecError, load_spec, spec as spec_module
from ddigraph.mm.spec import SPEC_DIR

SPEC = load_spec()

TRANSLATION_SUFFIXES = (spec_module.TRANSLATIONS_SUFFIX, spec_module.TRANSLATION_LANGS_SUFFIX)

#: The identity fields of ddigraph 0.5's node tables, which the spec replaces
#: with ``key``, ``identity`` and the readable ``ddi_id``.
OLD_IDENTITY_FIELDS = frozenset(
    {
        *("access_condition_id", "access_policy_id", "authorization_id", "category_group_id"),
        *("category_id", "cdi_id", "citation_id", "code_list_id", "code_scheme_id"),
        *("comparison_id", "construct_id", "contributor_id", "coverage_id", "development_id"),
        *("doc_id", "evaluation_id", "event_id", "file_id", "fragment_id", "funding_id"),
        *("group_id", "id", "identifiable_id", "instrument_id", "logical_record_id"),
        *("material_id", "ncube_group_id", "ncube_id", "note_id", "organization_id"),
        *("physical_structure_id", "processing_event_id", "quality_id", "question_flow_id"),
        *("question_grid_id", "question_id", "question_item_id", "representation_id"),
        *("represented_variable_id", "sample_frame_id", "sampling_id", "series_id"),
        *("software_id", "study_id", "universe_id", "var_group_id", "variable_id", "weight_id"),
    }
)

#: Properties ddigraph 0.5's tables gave that the spec does not own, and where each went.
DROPPED: dict[str, str] = {
    "text": "question_text",
    "concept": "the USES_CONCEPT edge",
    "category_ids": "the USES_CATEGORY and GROUPS edges",
    "control_construct_reference": "the USES_CONSTRUCT edge",
    "control_construct_references": "the USES_CONSTRUCT edges",
    "referenced_construct_id": "the USES_CONSTRUCT edge",
    "file_id": "the IN_FILE edge",
    "universe_id": "the IN_UNIVERSE edge",
    "question_id": "the ASKED_AS edge",
    "parent_question_id": "the PART_OF edge",
    "parent_grid_id": "the IN_GRID edge",
    "parent_flow_id": "the IN_FLOW edge",
    "variable_id": "the USES_QUESTION_ITEM edge",
    "variable_ids": "the GROUPS edges",
    "ncube_ids": "the GROUPS edges",
    "code_scheme_id": "the IN_SCHEME edge",
}

_MINIMAL = """
[flavors.lifecycle]
identity = ["urn"]

[flavors.lifecycle.labels]
Variable = {}
"""

#: Two flavors that share the labels Variable and Concept.
_TWO_FLAVORS = """
[flavors.codebook]
identity = ["scoped", "derived"]

[flavors.codebook.labels]
Variable = { role = "variable" }
Concept = { role = "concept" }

[flavors.lifecycle]
identity = ["urn"]

[flavors.lifecycle.labels]
Variable = {}
Concept = {}
"""


def _entry(types: str, start: str, end: str, more: str = "") -> str:
    """Return a ``[[relationships]]`` entry; each argument but ``more`` is a TOML list."""
    return f"\n[[relationships]]\ntypes = {types}\nstart = {start}\nend = {end}\n{more}"


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "spec.toml"
    path.write_text(text, encoding="utf-8")
    return path


def _refused(tmp_path: Path, text: str, match: str) -> None:
    with pytest.raises(SpecError, match=match):
        load_spec(_write(tmp_path, text))


def _owned(flavor: str, label: str) -> set[str]:
    return {prop.name for prop in SPEC.label(flavor, label).properties}


# --- The shipped spec ---------------------------------------------------------


def test_the_shipped_spec_loads() -> None:
    """The default spec is the shipped file, with every flavor's labels."""
    assert load_spec(SPEC_DIR) == SPEC
    counts = Counter(label.flavor for label in SPEC.labels)
    assert counts == {
        "system": 1,
        "codebook": 46,
        "lifecycle": 192,
        "cdi": 33,
        "lifecycle4": 198,
        "cdi11": 33,
    }
    assert len({rel.type for rel in SPEC.relationships}) == 388


def test_each_flavor_has_its_identity_rule() -> None:
    """Decision 2: Codebook is scoped or derived, DDI-L a URN, CDI a URN or scoped."""
    rules = {label.flavor: label.identity for label in SPEC.labels}
    assert rules == {
        "system": ("scoped",),
        "codebook": ("scoped", "derived"),
        "lifecycle": ("urn",),
        "cdi": ("urn", "scoped"),
        "lifecycle4": ("urn",),
        "cdi11": ("urn", "scoped"),
    }
    for label in SPEC.labels:
        assert (label.role is not None) == (label.flavor == "codebook"), label.name


def test_readable_identity_properties_are_owned() -> None:
    """Decision 3: ddi_id, agency, version, urn and dataset_id are readable properties."""
    for label in SPEC.labels:
        owned = {prop.name: prop.required for prop in label.properties}
        if label.flavor == "lifecycle":
            assert {"ddi_id": True, "agency": True, "version": True, "urn": False}.items() <= (
                owned.items()
            )
        elif label.flavor == "codebook":
            assert owned["dataset_id"] and not owned["ddi_id"], label.name
            assert {"agency", "version", "urn"} <= set(owned)
        elif label.flavor == "cdi":
            assert owned["ddi_id"] and not owned["dataset_id"], label.name
            assert {"agency", "version", "urn"} <= set(owned)
    dataset = {prop.name: prop.required for prop in SPEC.label("system", "Dataset").properties}
    assert dataset["dataset_id"] and dataset["key_scheme"]


def test_removed_properties_are_not_owned() -> None:
    """Decision 3: the old identity fields, dataset_ids and Question.text are gone."""
    removed = OLD_IDENTITY_FIELDS | {"dataset_ids"}
    for label in SPEC.labels:
        assert not {prop.name for prop in label.properties} & removed, label.name
    for name in ("Question", "QuestionItem", "QuestionGrid", "QuestionFlow"):
        assert "text" not in _owned("codebook", name)
        assert "question_text" in _owned("codebook", name)


def test_no_text_property_is_indexed() -> None:
    """A range index refuses a value over about 8 KB, and a label or description can be longer.

    A name is text, for its language, but short: it is the one text a label may index.
    """
    indexed = {
        (label.flavor, label.name, prop.name)
        for label in SPEC.labels
        for prop in label.properties
        if prop.type == "text" and prop.name in label.indexes and prop.name != "name"
    }
    assert indexed == set()


def test_multilingual_flavors_keep_translations_of_each_text() -> None:
    """A DDI-L text keeps its other languages in two lists, which no other flavor has."""
    for label in SPEC.labels:
        names = [prop.name for prop in label.properties]
        texts = [prop.name for prop in label.properties if prop.type == "text"]
        companions = [name for name in names if name.endswith(TRANSLATION_SUFFIXES)]
        if label.flavor != "lifecycle":
            assert companions == [], label.name
            continue
        assert "description" in texts, label.name
        assert companions == [name + suffix for name in texts for suffix in TRANSLATION_SUFFIXES], (
            label.name
        )
        assert all(prop.type == "list" for prop in label.properties if prop.name in companions), (
            label.name
        )


def test_the_spec_names_the_suffixes_the_ir_uses() -> None:
    """The spec does not import ddigraph, so it names the suffixes again."""
    assert (spec_module.TRANSLATIONS_SUFFIX, spec_module.TRANSLATION_LANGS_SUFFIX) == (
        model.TRANSLATIONS_SUFFIX,
        model.TRANSLATION_LANGS_SUFFIX,
    )


@pytest.mark.parametrize("suffix", TRANSLATION_SUFFIXES)
def test_a_declared_property_may_not_take_a_translation_suffix(tmp_path: Path, suffix: str) -> None:
    """The spec adds the translation lists, so no overlay declares one."""
    declared = f'Variable = {{ properties = {{ title{suffix} = "list" }} }}'
    _refused(tmp_path, _MINIMAL.replace("Variable = {}", declared), "is reserved")


def test_a_multilingual_flavor_adds_the_lists_after_each_text(tmp_path: Path) -> None:
    """The two lists follow their text property, in every label of the flavor."""
    text = _MINIMAL.replace(
        'identity = ["urn"]',
        'identity = ["urn"]\nmultilingual = true\nproperties = { name = "text" }',
    ).replace("Variable = {}", 'Variable = { properties = { size = "int", title = "text" } }')
    spec = load_spec(_write(tmp_path, text))
    found = [(prop.name, prop.type) for prop in spec.label("lifecycle", "Variable").properties]
    assert found == [
        ("name", "text"),
        ("name_translations", "list"),
        ("name_translation_langs", "list"),
        ("size", "int"),
        ("title", "text"),
        ("title_translations", "list"),
        ("title_translation_langs", "list"),
    ]


def _relationships(rel_type: str) -> list[tuple[tuple[str, ...], tuple[str, ...], bool]]:
    return [(r.start, r.end, r.ordered) for r in SPEC.relationships if r.type == rel_type]


def _resolved(spec: Spec, ends: tuple[str, ...]) -> frozenset[tuple[str, str]]:
    """Return the ``(flavor, label)`` pairs some relationship ends stand for."""
    return frozenset[tuple[str, str]]().union(*(spec.resolve(end) for end in ends))


def test_edges_follow_the_decisions() -> None:
    """Decision 4: IN_GRID, IN_FLOW and GOVERNED_BY run the published way round."""
    item, grid, flow = "codebook.QuestionItem", "codebook.QuestionGrid", "codebook.QuestionFlow"
    assert _relationships("IN_GRID") == [((item,), (grid,), True)]
    assert _relationships("IN_FLOW") == [((item,), (flow,), True)]
    assert _relationships("GOVERNED_BY") == [
        (("system.Dataset",), ("codebook.AccessPolicy",), False)
    ]
    assert _relationships("HAS_ITEM") == []
    assert SPEC.resolve("codebook.Contributor")
    assert not SPEC.resolve("codebook.ContributorRole")


def test_every_node_joins_its_dataset() -> None:
    """Decision 7: IN_DATASET {source, flavor, line} and HAS_ENTRY_POINT replace the old stamps."""
    in_datasets = [r for r in SPEC.relationships if r.type == "IN_DATASET"]
    starts = set().union(*(_resolved(SPEC, in_dataset.start) for in_dataset in in_datasets))
    assert starts == {
        (label.flavor, label.name) for label in SPEC.labels if label.flavor != "system"
    }
    for in_dataset in in_datasets:
        assert in_dataset.end == ("system.Dataset",)
        assert [(p.name, p.type, p.required) for p in in_dataset.properties] == [
            ("source", "str", True),
            ("flavor", "str", True),
            ("line", "int", False),
        ]
    assert _relationships("HAS_ENTRY_POINT") == [
        (("system.Dataset",), ("lifecycle4",), False),
        (("system.Dataset",), ("lifecycle",), False),
    ]


def test_a_type_is_ordered_everywhere_or_nowhere() -> None:
    """The lens merges an edge on its ordinal, so one type has one shape."""
    shapes: dict[str, set[bool]] = {}
    for rel in SPEC.relationships:
        shapes.setdefault(rel.type, set()).add(rel.ordered)
    assert all(len(shape) == 1 for shape in shapes.values())
    ordered = {rel_type for rel_type, shape in shapes.items() if shape == {True}}
    assert ordered == {
        "CONTAINS",
        "ELSE_IF",
        "GROUPS",
        "HAS_CATEGORY",
        "HAS_CONSTRUCT",
        "IN_FLOW",
        "IN_GRID",
        "USES_CATEGORY",
        "USES_VARIABLE",
    }


def test_spec_lookups() -> None:
    """A label is found by flavor and name; an end resolves within its flavor."""
    assert SPEC.label("lifecycle", "Variable").flavor == "lifecycle"
    assert SPEC.label("codebook", "Variable").role == "variable"
    with pytest.raises(KeyError):
        SPEC.label("cdi", "Variable")
    assert SPEC.resolve("codebook.Variable") == {("codebook", "Variable")}
    assert SPEC.resolve("lifecycle.Variable") == {("lifecycle", "Variable")}
    assert SPEC.resolve("system") == {("system", "Dataset")}
    assert len(SPEC.resolve("lifecycle")) == 192
    for end in ("Variable", "Nothing", "cdi.Variable", "lifecycle.", "codebook.Variable.x"):
        assert SPEC.resolve(end) == frozenset(), end


# --- Validation ---------------------------------------------------------------


def test_a_minimal_spec_loads(tmp_path: Path) -> None:
    """A flavor with one label and no relationships is a spec."""
    spec = load_spec(_write(tmp_path, _MINIMAL))
    assert isinstance(spec, Spec)
    assert [(label.flavor, label.name, label.identity) for label in spec.labels] == [
        ("lifecycle", "Variable", ("urn",))
    ]
    assert spec.relationships == ()


def test_a_folder_of_files_is_merged(tmp_path: Path) -> None:
    """The shipped spec is one file per flavor; load_spec merges a folder of them."""
    (tmp_path / "a.toml").write_text(_MINIMAL, encoding="utf-8")
    (tmp_path / "b.toml").write_text(
        '[flavors.cdi]\nidentity = ["urn", "scoped"]\n\n[flavors.cdi.labels]\nConcept = {}\n',
        encoding="utf-8",
    )

    spec = load_spec(tmp_path)

    assert {(label.flavor, label.name) for label in spec.labels} == {
        ("lifecycle", "Variable"),
        ("cdi", "Concept"),
    }


def test_a_flavor_in_two_files_is_refused(tmp_path: Path) -> None:
    (tmp_path / "a.toml").write_text(_MINIMAL, encoding="utf-8")
    (tmp_path / "b.toml").write_text(_MINIMAL, encoding="utf-8")

    with pytest.raises(SpecError, match=r"b\.toml: flavor lifecycle is given in another file too"):
        load_spec(tmp_path)


def test_an_unknown_key_in_one_file_of_a_folder_is_refused(tmp_path: Path) -> None:
    (tmp_path / "a.toml").write_text(_MINIMAL, encoding="utf-8")
    (tmp_path / "b.toml").write_text("[extra]\nx = 1\n", encoding="utf-8")

    with pytest.raises(SpecError, match="unknown field `extra`"):
        load_spec(tmp_path)


def test_an_unknown_key_in_a_flavor_is_refused(tmp_path: Path) -> None:
    """A typo in a flavor's keys, such as ``identiy``, is an error, not ignored."""
    text = _MINIMAL.replace('identity = ["urn"]', 'identity = ["urn"]\nidentiy = ["urn"]')

    _refused(tmp_path, text, r"unknown field `identiy` - at `\$\.flavors\[\.\.\.\]`")


def test_a_file_that_is_not_toml_is_refused(tmp_path: Path) -> None:
    """A syntax error names the file."""
    _refused(tmp_path, "[flavors\n", r"spec\.toml: Expected '\]'")


def test_a_file_that_is_not_utf8_is_refused(tmp_path: Path) -> None:
    """TOML is UTF-8, so other bytes are a spec error that names the file."""
    path = tmp_path / "spec.toml"
    path.write_bytes(_MINIMAL.encode() + b"# caf\xe9\n")
    with pytest.raises(SpecError, match=r"spec\.toml: 'utf-8' codec can't decode"):
        load_spec(path)


def test_a_label_given_twice_is_refused(tmp_path: Path) -> None:
    """A flavor lists each label once (TOML itself refuses a second key)."""
    _refused(tmp_path, _MINIMAL + "Variable = {}\n", r"spec\.toml: Cannot overwrite a value")


@pytest.mark.parametrize(
    ("text", "match"),
    [
        (_MINIMAL + "\n[extra]\nx = 1\n", "unknown field `extra`"),
        ('[flavors.ddi]\nidentity = ["urn"]\n', "Invalid enum value 'ddi'"),
        (_MINIMAL.replace("Variable = {}", "Variable = { colour = 1 }"), "unknown field"),
        (_MINIMAL.replace("Variable = {}", 'Variable = { properties = { a = "date" } }'), "date"),
        (
            _MINIMAL + _entry('["T"]', '["lifecycle"]', '["lifecycle"]', "weight = 1\n"),
            "unknown field `weight`",
        ),
        (_MINIMAL.replace('["urn"]', '["uuid"]'), "uuid"),
    ],
    ids=["top level", "flavor", "label", "property type", "relationship", "identity kind"],
)
def test_unknown_keys_and_values_are_refused(tmp_path: Path, text: str, match: str) -> None:
    """The spec has a fixed shape: a key or value it does not know is an error."""
    _refused(tmp_path, text, match)


@pytest.mark.parametrize(
    ("flavor", "identity"),
    [
        ("lifecycle", '["scoped"]'),
        ("lifecycle", '["urn", "urn"]'),
        ("codebook", '["urn"]'),
        ("codebook", '["derived", "scoped"]'),
        ("codebook", '["scoped"]'),
        ("codebook", '["derived"]'),
        ("cdi", '["derived"]'),
        ("cdi", '["scoped", "urn"]'),
        ("cdi", '["urn"]'),
        ("cdi", '["scoped"]'),
        ("system", '["urn"]'),
        ("cdi", "[]"),
    ],
    ids=[
        "lifecycle scoped",
        "lifecycle urn twice",
        "codebook urn",
        "codebook reversed",
        "codebook scoped only",
        "codebook derived only",
        "cdi derived",
        "cdi reversed",
        "cdi urn only",
        "cdi scoped only",
        "system urn",
        "cdi empty",
    ],
)
def test_an_identity_that_does_not_fit_its_flavor_is_refused(
    tmp_path: Path, flavor: str, identity: str
) -> None:
    """Decision 2 fixes each flavor's identity kinds and the order they are tried."""
    _refused(tmp_path, f"[flavors.{flavor}]\nidentity = {identity}\n", "does not fit")


def test_a_role_is_needed_exactly_when_the_identity_can_be_derived(tmp_path: Path) -> None:
    """A derived identity names its role; a URN has none."""
    codebook = '[flavors.codebook]\nidentity = ["scoped", "derived"]\n\n[flavors.codebook.labels]\n'
    _refused(tmp_path, codebook + "Variable = {}\n", "a role is needed")
    _refused(
        tmp_path,
        _MINIMAL.replace("Variable = {}", 'Variable = { role = "variable" }'),
        "a role is needed",
    )
    spec = load_spec(_write(tmp_path, codebook + 'Variable = { role = "variable" }\n'))
    assert spec.label("codebook", "Variable").role == "variable"


def test_two_labels_with_one_role_are_refused(tmp_path: Path) -> None:
    """Two labels with one role could derive one key."""
    text = (
        '[flavors.codebook]\nidentity = ["scoped", "derived"]\n\n[flavors.codebook.labels]\n'
        'Weight = { role = "note" }\nMethodologyNote = { role = "note" }\n'
    )
    _refused(tmp_path, text, "role note is Weight's too")


@pytest.mark.parametrize(
    "text",
    [
        _MINIMAL.replace("Variable = {}", '"Bad-Label" = {}'),
        _MINIMAL.replace("Variable = {}", "variable = {}"),
        _MINIMAL.replace("Variable = {}", 'Variable = { properties = { Name = "str" } }'),
        '[flavors.codebook]\nidentity = ["scoped", "derived"]\n[flavors.codebook.labels]\n'
        'Variable = { role = "Var" }\n',
        _MINIMAL + _entry('["uses concept"]', '["lifecycle"]', '["lifecycle"]'),
    ],
    ids=["label", "lowercase label", "property", "role", "relationship type"],
)
def test_names_that_are_not_plain_identifiers_are_refused(tmp_path: Path, text: str) -> None:
    """Names go into Cypher, so each must be a plain identifier."""
    _refused(tmp_path, text, "is not a name of the form")


@pytest.mark.parametrize(
    "text",
    [
        _MINIMAL.replace("Variable = {}", f'Variable = {{ properties = {{ {name} = "str" }} }}')
        for name in ("key", "identity", "content_hash", "unresolved_reason", "title_lang")
    ]
    + [
        _MINIMAL
        + _entry('["T"]', '["lifecycle"]', '["lifecycle"]', f'properties = {{ {name} = "int" }}\n')
        for name in ("ordinal", "resolution", "start", "end")
    ],
    ids=[
        "key",
        "identity",
        "content_hash",
        "unresolved_reason",
        "_lang",
        "ordinal",
        "resolution",
        "start",
        "end",
    ],
)
def test_reserved_properties_are_refused(tmp_path: Path, text: str) -> None:
    """A lens writes the system properties, the ends' keys and a text's language itself."""
    _refused(tmp_path, text, "is reserved")


@pytest.mark.parametrize("name", ["DDINode", "Unresolved"])
def test_reserved_labels_are_refused(tmp_path: Path, name: str) -> None:
    """Every node is :DDINode and a stub :Unresolved too, so no label is either."""
    _refused(tmp_path, _MINIMAL.replace("Variable = {}", f"{name} = {{}}"), f"{name} is reserved")


def test_a_label_repeating_its_flavors_property_is_refused(tmp_path: Path) -> None:
    """A label adds properties to its flavor's; it does not redeclare them."""
    text = _MINIMAL.replace(
        "[flavors.lifecycle.labels]",
        '[flavors.lifecycle.properties]\nname = "str"\n\n[flavors.lifecycle.labels]',
    ).replace("Variable = {}", 'Variable = { properties = { name = "text" } }')
    _refused(tmp_path, text, r"its flavor already owns \['name'\]")


@pytest.mark.parametrize(
    "text",
    [
        _MINIMAL.replace('identity = ["urn"]', 'identity = ["urn"]\nrequired = ["urn"]'),
        _MINIMAL.replace("Variable = {}", 'Variable = { required = ["name"] }'),
        _MINIMAL.replace("Variable = {}", 'Variable = { indexes = ["name"] }'),
        _MINIMAL + _entry('["T"]', '["lifecycle"]', '["lifecycle"]', 'required = ["source"]\n'),
    ],
    ids=["flavor required", "label required", "label index", "relationship required"],
)
def test_required_and_indexed_properties_must_be_owned(tmp_path: Path, text: str) -> None:
    """A required property or an index names a property the label owns."""
    _refused(tmp_path, text, "names no property it owns")


@pytest.mark.parametrize(
    ("extra", "start", "end"),
    [
        ("", '["lifecycle.Nothing"]', '["lifecycle"]'),
        ("", '["Variable"]', '["lifecycle"]'),
        ("", '["lifecycle"]', '["codebook"]'),
        ("", '["lifecycle"]', '["codebook.Variable"]'),
        ("", '["lifecycle."]', '["lifecycle"]'),
        ('\n[flavors.cdi]\nidentity = ["urn", "scoped"]\n', '["lifecycle"]', '["cdi"]'),
    ],
    ids=["no such label", "bare label", "no such flavor", "label of no flavor", "dot", "empty"],
)
def test_a_relationship_end_that_names_nothing_is_refused(
    tmp_path: Path, extra: str, start: str, end: str
) -> None:
    """An end is ``flavor.Label``, or a flavor that has labels."""
    _refused(tmp_path, _MINIMAL + extra + _entry('["T"]', start, end), "names no label")


@pytest.mark.parametrize("missing", ["types", "start", "end"])
def test_a_relationship_with_an_empty_list_is_refused(tmp_path: Path, missing: str) -> None:
    """A relationship entry names at least one type, start and end."""
    fields = {"types": '["T"]', "start": '["lifecycle"]', "end": '["lifecycle"]', missing: "[]"}
    _refused(tmp_path, _MINIMAL + _entry(**fields), "must each name something")


def test_a_relationship_given_twice_is_refused(tmp_path: Path) -> None:
    """The same type between the same ends is one relationship."""
    entry = _entry('["T"]', '["lifecycle.Variable"]', '["lifecycle"]')
    _refused(
        tmp_path, _MINIMAL + entry + entry, "T from lifecycle.Variable to lifecycle is given twice"
    )
    both = entry.replace('["T"]', '["T", "T"]')
    _refused(tmp_path, _MINIMAL + both, "is given twice")


def test_relationships_that_join_the_same_labels_are_refused(tmp_path: Path) -> None:
    """Two ends of one type that share a label pair give that edge twice, in any flavor."""
    every = _entry('["USES_CONCEPT"]', '["lifecycle"]', '["lifecycle"]')
    one = _entry('["USES_CONCEPT"]', '["lifecycle.Variable"]', '["lifecycle.Concept"]')
    _refused(
        tmp_path,
        _TWO_FLAVORS + every + one,
        "USES_CONCEPT from lifecycle.Variable to lifecycle.Concept is given twice: "
        "USES_CONCEPT from lifecycle to lifecycle joins some of the same labels",
    )
    inside = _entry('["T"]', '["lifecycle", "lifecycle.Variable"]', '["lifecycle"]')
    _refused(tmp_path, _TWO_FLAVORS + inside, "T from lifecycle.Variable to lifecycle is given")
    codebook = _entry('["USES_CONCEPT"]', '["codebook.Variable"]', '["codebook.Concept"]')
    spec = load_spec(_write(tmp_path, _TWO_FLAVORS + every + codebook))
    assert [(r.start, r.end) for r in spec.relationships] == [
        (("lifecycle",), ("lifecycle",)),
        (("codebook.Variable",), ("codebook.Concept",)),
    ]


@pytest.mark.parametrize("difference", ["ordered = true\n", 'properties = { at = "str" }\n'])
def test_a_type_with_two_shapes_is_refused(tmp_path: Path, difference: str) -> None:
    """A type is ordered, and owns its properties, the same way between any ends."""
    first = _entry('["T"]', '["codebook.Variable"]', '["codebook.Concept"]')
    second = _entry('["T"]', '["lifecycle"]', '["lifecycle"]', difference)
    _refused(tmp_path, _TWO_FLAVORS + first + second, "different ordered or properties")
    same = _entry('["T"]', '["lifecycle"]', '["lifecycle"]')
    spec = load_spec(_write(tmp_path, _TWO_FLAVORS + first + same))
    assert [(r.start, r.end) for r in spec.relationships] == [
        (("codebook.Variable",), ("codebook.Concept",)),
        (("lifecycle",), ("lifecycle",)),
    ]


def test_dropped_properties_went_to_edges_the_spec_has() -> None:
    """Every dropped reference names an edge type in the spec."""
    spec_types = {rel.type for rel in SPEC.relationships}
    for prop, went in DROPPED.items():
        if went.startswith("the "):
            types = set(re.findall(r"[A-Z][A-Z_]+", went))
            assert types and types <= spec_types, prop


def test_the_spec_is_frozen() -> None:
    """The generator and the tests share one spec, so nothing may change it."""
    spec = load_spec()
    label, relationship = spec.labels[0], spec.relationships[0]

    for value in (spec, label, label.properties[0], relationship):
        assert hash(value) is not None
    with pytest.raises(AttributeError):
        label.name = "Other"  # type: ignore[misc]
