"""Synthetic DDI files of any size, and a runner that measures how ddigraph reads them.

:func:`generate` writes a valid file of about ``n`` identifiable elements,
in any flavor, from a seed. ``python -m ddigraph.bench run`` reads such
files with :func:`ddigraph.ir.parse`, each in a fresh process, with the lxml
engine, the rust one or both (``--engine``). It checks the lxml engine's time
and peak memory against ``benchmarks/budgets.toml``, and compares the rust
engine's with them; see :mod:`ddigraph.bench.__main__`.

Every file holds references, some of them unresolved, and DDI-L and
DDI-CDI files hold some elements in two versions:

* **Codebook**: a study and one data file, then variable groups and
  variables. Each variable has a location in the file, a label, a question
  and four categories, two of them without an ID. Each group lists 50
  variables; one in five also lists a category, a reference the frontend
  cannot resolve (``wrong_label``). Codebook ``IDREF`` values must name an
  ID of the file, so no reference is missing.
* **DDI-L**: blocks of eight Categories, a CodeList whose Codes refer to
  them, a QuestionItem that uses the CodeList, a QuestionConstruct that
  asks it and a Sequence. Every fifth Category also has a version 2. One
  Code in twenty refers to a version the file lacks, and one in twenty to
  an ID it lacks. The fragments of a block come in a shuffled order, so
  some references point forward.
* **DDI-CDI**: blocks of eight Categories, eight Notations, eight Codes
  that denote the Categories and use the Notations, and a CodeList that has
  the Codes, with versions and missing ends as in DDI-L.

The generator writes as it goes, so it uses the same memory for any ``n``.
This package is shipped but :mod:`ddigraph` does not import it.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

#: The flavors :func:`generate` writes.
FLAVORS = ("codebook", "lifecycle", "cdi")

#: Categories per DDI-L and DDI-CDI block, and per Codebook variable.
_CATEGORIES = 8
_VARIABLE_CATEGORIES = 4

#: Variables per Codebook variable group.
_GROUP = 50

_LIFECYCLE_NAMESPACES = (
    'xmlns:ddi="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
    'xmlns:d="ddi:datacollection:3_3" xmlns:l="ddi:logicalproduct:3_3"'
)
_CDI_NAMESPACE = "http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/"
_AGENCIES = ("example.org", "example.net")
_WORDS = (
    "age income region household employment education health housing travel "
    "language status period count total share rate"
).split()


def generate(flavor: str, n: int, *, seed: int, path: Path) -> Path:
    """Write a valid synthetic DDI file of about ``n`` identifiable elements.

    The same flavor, ``n`` and seed always give the same bytes.

    Args:
        flavor: ``codebook``, ``lifecycle`` or ``cdi``.
        n: About how many identifiable elements the file holds; at least 1.
        seed: The seed of the file's text and order.
        path: Where to write it; its folder must exist.

    Returns:
        ``path``.

    Raises:
        ValueError: If ``flavor`` is unknown or ``n`` is below 1.
    """
    writers: dict[str, Callable[[TextIO, int, random.Random], None]] = {
        "codebook": _codebook,
        "lifecycle": _lifecycle,
        "cdi": _cdi,
    }
    if flavor not in writers:
        raise ValueError(f"Unknown flavor {flavor!r}; expected one of {', '.join(FLAVORS)}")
    if n < 1:
        raise ValueError(f"n must be at least 1, not {n}")
    with path.open("w", encoding="utf-8", newline="\n") as out:
        writers[flavor](out, n, random.Random(seed))
    return path


def _text(rng: random.Random) -> str:
    """Return a short phrase."""
    return " ".join(rng.choice(_WORDS) for _ in range(rng.randint(1, 4))).capitalize()


def _blocks(n: int, size: int) -> range:
    """Return the blocks of ``size`` elements that make about ``n`` elements."""
    return range(max(1, round(n / size)))


# -- Codebook -------------------------------------------------------------------------------


def _codebook(out: TextIO, n: int, rng: random.Random) -> None:
    # A variable is seven elements: itself, its location, its question and
    # four categories; a group comes every 50 variables.
    variables = max(1, round(n / 7))
    out.write(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<codeBook xmlns="ddi:codebook:2_6" version="2.6" ID="CB">\n'
        f"<stdyDscr><citation><titlStmt><titl>{_text(rng)}</titl></titlStmt></citation>"
        "</stdyDscr>\n"
        '<fileDscr ID="F1"><fileTxt><fileName>data.csv</fileName></fileTxt></fileDscr>\n'
        "<dataDscr>\n"
    )
    for group in range(0, variables, _GROUP):
        members = [f"V{at}" for at in range(group, min(group + _GROUP, variables))]
        if group // _GROUP % 5 == 0:
            members.append(f"C{group}-0")  # a category: a reference of the wrong label
        out.write(f'<varGrp ID="G{group}" var="{" ".join(members)}"/>\n')
    for at in range(variables):
        # The even categories have an ID; the odd ones are Derived from their variable.
        ids = [
            f' ID="C{at}-{value}"' if value % 2 == 0 else ""
            for value in range(_VARIABLE_CATEGORIES)
        ]
        categories = "".join(
            f"<catgry{id_}><catValu>{value}</catValu><labl>{_text(rng)}</labl></catgry>"
            for value, id_ in enumerate(ids)
        )
        out.write(
            f'<var ID="V{at}" name="v{at}"><location fileid="F1"/>'
            f'<labl xml:lang="en">{_text(rng)}</labl>'
            f'<qstn ID="Q{at}"><qstnLit>{_text(rng)}?</qstnLit></qstn>{categories}</var>\n'
        )
    out.write("</dataDscr>\n</codeBook>\n")


# -- DDI-Lifecycle ----------------------------------------------------------------------------


def _identification(agency: str, id_: str, version: str) -> str:
    return f"<r:Agency>{agency}</r:Agency><r:ID>{id_}</r:ID><r:Version>{version}</r:Version>"


def _reference(tag: str, agency: str, id_: str, version: str, kind: str) -> str:
    identification = _identification(agency, id_, version)
    return f"<{tag}>{identification}<r:TypeOfObject>{kind}</r:TypeOfObject></{tag}>"


def _target(block: int, at: int, rng: random.Random) -> tuple[str, str]:
    """Return the ID and version a Code refers to: mostly a Category of its block."""
    roll = rng.random()
    if roll < 0.05:
        return f"missing-{block}-{at}", "1"
    if roll < 0.10:
        return f"cat-{block}-{at}", "9"
    return f"cat-{block}-{at}", "2" if at % 5 == 0 and rng.random() < 0.5 else "1"


def _lifecycle(out: TextIO, n: int, rng: random.Random) -> None:
    # A block is eight Categories, two second versions, a CodeList, eight
    # Codes, a QuestionItem, a QuestionConstruct and a Sequence.
    agency = _AGENCIES[0]
    out.write(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"<ddi:FragmentInstance {_LIFECYCLE_NAMESPACES}>"
        f"{_reference('ddi:TopLevelReference', agency, 'seq-0', '1', 'Sequence')}\n"
    )
    for block in _blocks(n, 2 * _CATEGORIES + 6):
        agency = _AGENCIES[block % 2]
        out.writelines(
            f"<ddi:Fragment>{fragment}</ddi:Fragment>\n"
            for fragment in _fragments(block, agency, rng)
        )
    out.write("</ddi:FragmentInstance>\n")


def _fragments(block: int, agency: str, rng: random.Random) -> list[str]:
    """Return one DDI-L block's fragments, shuffled."""
    fragments = []
    for at in range(_CATEGORIES):
        for version in ("1", "2") if at % 5 == 0 else ("1",):
            fragments.append(
                f"<l:Category>{_identification(agency, f'cat-{block}-{at}', version)}"
                f'<r:Label><r:Content xml:lang="en">{_text(rng)}</r:Content></r:Label>'
                "</l:Category>"
            )
    codes = "".join(
        f"<l:Code>{_identification(agency, f'code-{block}-{at}', '1')}"
        f"{_reference('r:CategoryReference', agency, *_target(block, at, rng), 'Category')}"
        f"<r:Value>{at}</r:Value></l:Code>"
        for at in range(_CATEGORIES)
    )
    question = _identification(agency, f"qi-{block}", "1")
    fragments += [
        f"<l:CodeList>{_identification(agency, f'cl-{block}', '1')}"
        f'<r:Label><r:Content xml:lang="en">{_text(rng)}</r:Content></r:Label>{codes}'
        "</l:CodeList>",
        f"<d:QuestionItem>{question}"
        f'<d:QuestionItemName><r:String xml:lang="en">{_text(rng)}</r:String>'
        "</d:QuestionItemName>"
        f"<d:QuestionText><d:LiteralText><d:Text>{_text(rng)}?</d:Text></d:LiteralText>"
        "</d:QuestionText><d:CodeDomain>"
        f"{_reference('r:CodeListReference', agency, f'cl-{block}', '1', 'CodeList')}"
        "</d:CodeDomain></d:QuestionItem>",
        f"<d:QuestionConstruct>{_identification(agency, f'qc-{block}', '1')}"
        f"{_reference('r:QuestionReference', agency, f'qi-{block}', '1', 'QuestionItem')}"
        "</d:QuestionConstruct>",
        f"<d:Sequence>{_identification(agency, f'seq-{block}', '1')}"
        f'<r:Label><r:Content xml:lang="en">{_text(rng)}</r:Content></r:Label>'
        + _reference("d:ControlConstructReference", agency, f"qc-{block}", "1", "QuestionConstruct")
        + "</d:Sequence>",
    ]
    rng.shuffle(fragments)
    return fragments


# -- DDI-CDI ------------------------------------------------------------------------------------


def _cdi_identification(agency: str, id_: str, version: str) -> str:
    return (
        f"<dataIdentifier>{id_}</dataIdentifier>"
        f"<registrationAuthorityIdentifier>{agency}</registrationAuthorityIdentifier>"
        f"<versionIdentifier>{version}</versionIdentifier>"
    )


def _cdi_identifier(agency: str, id_: str, version: str) -> str:
    identification = _cdi_identification(agency, id_, version)
    return f"<identifier><ddiIdentifier>{identification}</ddiIdentifier></identifier>"


def _cdi_reference(tag: str, agency: str, id_: str, version: str, valid_type: str) -> str:
    identification = _cdi_identification(agency, id_, version)
    kind = f"<validType>{valid_type}</validType>"
    return f"<{tag}><ddiReference>{identification}</ddiReference>{kind}</{tag}>"


def _cdi_label(rng: random.Random) -> str:
    return (
        "<displayLabel><languageSpecificString>"
        f"<content>{_text(rng)}</content><language>en</language>"
        "</languageSpecificString></displayLabel>"
    )


def _cdi(out: TextIO, n: int, rng: random.Random) -> None:
    # A block is eight Categories, two second versions, eight Notations,
    # eight Codes and a CodeList.
    out.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<Wrapper xmlns="{_CDI_NAMESPACE}">\n')
    for block in _blocks(n, 3 * _CATEGORIES + 3):
        out.writelines(f"{item}\n" for item in _objects(block, _AGENCIES[block % 2], rng))
    out.write("</Wrapper>\n")


def _objects(block: int, agency: str, rng: random.Random) -> list[str]:
    """Return one DDI-CDI block's objects, shuffled."""
    objects = []
    for at in range(_CATEGORIES):
        for version in ("1", "2") if at % 5 == 0 else ("1",):
            objects.append(
                f"<Category>{_cdi_label(rng)}"
                f"{_cdi_identifier(agency, f'cat-{block}-{at}', version)}"
                f"<name><name>{_text(rng)}</name></name></Category>"
            )
        objects.append(
            f"<Notation><content><content>{at}</content></content>"
            f"{_cdi_identifier(agency, f'not-{block}-{at}', '1')}</Notation>"
        )
        target = _target(block, at, rng)
        objects.append(
            f"<Code>{_cdi_identifier(agency, f'code-{block}-{at}', '1')}"
            f"{_cdi_reference('Code_denotes_Category', agency, *target, 'Category')}"
            f"{_cdi_reference('Code_uses_Notation', agency, f'not-{block}-{at}', '1', 'Notation')}"
            "</Code>"
        )
    objects.append(
        f"<CodeList>{_cdi_identifier(agency, f'cl-{block}', '1')}"
        f"<name><name>{_text(rng)}</name></name><allowsDuplicates>false</allowsDuplicates>"
        + "".join(
            _cdi_reference("CodeList_has_Code", agency, f"code-{block}-{at}", "1", "Code")
            for at in range(_CATEGORIES)
        )
        + "</CodeList>"
    )
    rng.shuffle(objects)
    return objects


__all__ = ["FLAVORS", "generate"]
