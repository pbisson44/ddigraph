"""Tests for the metamodel format, ddigraph.mm.model."""

from __future__ import annotations

from pathlib import Path

import msgspec
import pytest

pytest.importorskip("yaml")

from ddigraph.mm.model import (
    EXPERIMENTAL_MODEL_FLAVORS,
    MODEL_FLAVORS,
    Attribute,
    Enum,
    Model,
    ModelClass,
    PermissibleValue,
    dump_model,
    load_model,
    model_hash,
)


def _model(name: str) -> Model:
    return Model(
        id=f"https://w3id.org/ddigraph/model/{name}",
        name=name,
        prefixes={"linkml": "https://w3id.org/linkml/"},
        default_prefix="linkml",
        default_range="string",
        imports=["linkml:types"],
        classes={
            "Document": ModelClass(
                tree_root=True, attributes={"StudyUnit": Attribute(range="StudyUnit")}
            ),
            "Identifiable": ModelClass(abstract=True),
            "StudyUnit": ModelClass(
                is_a="Identifiable",
                attributes={"Citation": Attribute(range="Citation", multivalued=True)},
                annotations={"element": "StudyUnit", "kind": "maintainable"},
            ),
        },
        enums={"Kind": Enum(permissible_values={"a": PermissibleValue()})},
    )


def _write_models(folder: Path) -> None:
    folder.mkdir(exist_ok=True)
    for flavor in (*MODEL_FLAVORS, *EXPERIMENTAL_MODEL_FLAVORS):
        (folder / f"{flavor}.yaml").write_text(dump_model(_model(flavor)), encoding="utf-8")


def test_a_model_dumped_and_loaded_is_equal(tmp_path: Path) -> None:
    _write_models(tmp_path)

    assert load_model("lifecycle", model_dir=tmp_path) == _model("lifecycle")


def test_a_dump_leaves_out_defaults_and_keeps_what_linkml_needs() -> None:
    text = dump_model(_model("cdi"))

    assert "imports:\n- linkml:types\n" in text
    assert "default_range: string\n" in text
    assert "required" not in text
    assert "abstract: true\n" in text
    assert "tree_root: true\n" in text


def test_a_model_file_with_an_unknown_key_is_refused(tmp_path: Path) -> None:
    _write_models(tmp_path)
    path = tmp_path / "codebook.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "slots: {}\n", encoding="utf-8")

    with pytest.raises(msgspec.ValidationError):
        load_model("codebook", model_dir=tmp_path)


@pytest.mark.parametrize("flavor", ["cdi", "lifecycle4"])
def test_the_model_hash_changes_with_any_model_file(tmp_path: Path, flavor: str) -> None:
    _write_models(tmp_path)
    before = model_hash(model_dir=tmp_path)
    assert model_hash(model_dir=tmp_path) == before

    path = tmp_path / f"{flavor}.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    assert model_hash(model_dir=tmp_path) != before


#: Each part of a model, and where it sits in ``_model``'s builtins.
_PARTS: dict[type[msgspec.Struct], str] = {
    Model: "",
    ModelClass: "classes.StudyUnit",
    Attribute: "classes.StudyUnit.attributes.Citation",
    Enum: "enums.Kind",
    PermissibleValue: "enums.Kind.permissible_values.a",
}


@pytest.mark.parametrize(
    ("struct", "where"), _PARTS.items(), ids=lambda x: getattr(x, "__name__", x)
)
def test_every_part_of_a_model_refuses_an_unknown_key(
    struct: type[msgspec.Struct], where: str
) -> None:
    data = msgspec.to_builtins(_model("codebook"))
    part = data
    for name in filter(None, where.split(".")):
        part = part[name]
    part["slot_uri"] = "linkml:unknown"

    with pytest.raises(msgspec.ValidationError, match="slot_uri"):
        msgspec.convert(data, Model)


@pytest.mark.parametrize("struct", _PARTS, ids=lambda struct: struct.__name__)
def test_every_part_of_a_model_is_frozen(struct: type[msgspec.Struct]) -> None:
    part = _model("codebook") if struct is Model else struct()

    with pytest.raises(AttributeError):
        part.description = "changed"  # type: ignore[attr-defined]


def test_a_description_is_kept() -> None:
    model = Model(
        id="https://w3id.org/ddigraph/model/d",
        name="d",
        prefixes={"linkml": "https://w3id.org/linkml/"},
        default_prefix="linkml",
        default_range="string",
        imports=["linkml:types"],
        description="A model.",
        classes={
            "C": ModelClass(attributes={"a": Attribute(description="An attribute.")}),
        },
        enums={"E": Enum(description="An enum.", permissible_values={"v": PermissibleValue()})},
    )

    assert msgspec.yaml.decode(dump_model(model), type=Model) == model
    assert "description: An attribute." in dump_model(model)
    assert "description: An enum." in dump_model(model)
    assert "description: A model." in dump_model(model)
