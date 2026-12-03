"""Hypothesis strategies that generate small, valid DDI documents.

One strategy per flavor, for property-based tests of the frontends and
lenses:

* :func:`codebooks` -- DDI-Codebook 2.6.
* :func:`fragment_instances` -- a DDI-Lifecycle 3.3 ``FragmentInstance``.
* :func:`cdi_wrappers` -- a DDI-CDI 1.0 ``Wrapper``.

Each draws a whole document as a string, which validates against the
bundled XSD of its flavor. Today's Codebook and DDI-L parsers read them
without error. The CDI documents are in the dialect of the CDI XSD: an
object's ``identifier`` holds a ``ddiIdentifier`` (or a
``nonDdiIdentifier``), its label is a ``displayLabel`` whose
``languageSpecificString`` names its ``language``, and an association
holds a ``ddiReference``. Today's CDI parser reads another dialect, so
:mod:`ddigraph.ir.cdi` reads them.

The documents cover what identity and reference resolution must handle:
IDs with odd characters, references nested inside other elements, ordered
references, and labels in more than one language. Codebook and CDI
elements may lack an ID; DDI-L ones cannot, since its schema requires
one. The DDI-L and CDI documents instead hold references to IDs and
versions they lack, in one or two agencies, and list their elements in a
random order, so some references point forward.

Importing this package needs Hypothesis, which is not a core dependency.
"""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

from hypothesis import strategies as st

#: Languages for ``xml:lang``; None writes a label without one.
_LANGUAGES = (None, "en", "fr", "de-CH", "zh-Hant")

#: Label text: letters, digits, punctuation, symbols and spaces in any
#: script, with no surrounding whitespace, since the parsers strip it.
_texts = (
    st.text(
        st.characters(codec="utf-8", categories=("L", "N", "P", "S", "Zs")),
        min_size=1,
        max_size=12,
    )
    .map(str.strip)
    .filter(bool)
)

#: Codebook IDs are ``xs:ID`` values, so NCNames: never a colon or a space,
#: but dots, dashes, a middle dot, a combining mark and other scripts.
_codebook_ids = st.builds(
    str.__add__, st.sampled_from("abXY_éΩ中"), st.text("abXY_éΩ中019.-·\u0301", max_size=6)
)

#: DDI-L IDs follow ``r:BaseIDType``: ``*``, ``@`` and ``$`` before the dot;
#: after it, uppercase letters, ``z``, digits and punctuation that includes
#: ``:``, ``%``, ``/``, ``&`` and ``<``.
_lifecycle_ids = st.builds(
    str.__add__,
    st.text("abZ09*@$-_", min_size=1, max_size=4),
    st.just("")
    | st.text("AZz09$%&'()*+,-./:;<=>?@[\\]^_", min_size=1, max_size=4).map(
        lambda part: f".{part}"
    ),
)
_agencies = st.from_regex(r"[a-zA-Z0-9-]{1,8}(\.[a-zA-Z0-9-]{1,8}){0,2}", fullmatch=True)
_versions = st.from_regex(r"[0-9]{1,2}(\.[0-9]{1,2}){0,2}", fullmatch=True)

#: CDI IDs are element text, so anything: colons, percent signs, spaces,
#: markup characters and any script.
_cdi_ids = _texts | st.text(":% /#&<'\"aZ0é中\U0001f600", max_size=8).map(str.strip).filter(bool)

_LIFECYCLE_NAMESPACES = (
    'xmlns:ddi="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
    'xmlns:d="ddi:datacollection:3_3" xmlns:l="ddi:logicalproduct:3_3"'
)
_CDI_NAMESPACE = "http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/"

#: A DDI-L identity: agency, ID and version.
type _Triple = tuple[str, str, str]


def _labels(draw: st.DrawFn, tag: str) -> str:
    """Draw one to three ``tag`` elements, each in another language or none."""
    languages = draw(st.lists(st.sampled_from(_LANGUAGES), min_size=1, max_size=3, unique=True))
    labels = ""
    for lang in languages:
        attribute = "" if lang is None else f" xml:lang={quoteattr(lang)}"
        labels += f"<{tag}{attribute}>{escape(draw(_texts))}</{tag}>"
    return labels


def _id_attribute(value: str | None) -> str:
    """Return an ``ID`` attribute, or nothing for an element without an ID."""
    return "" if value is None else f" ID={quoteattr(value)}"


@st.composite
def codebooks(draw: st.DrawFn) -> str:
    """Draw a DDI-Codebook 2.6 document.

    A study with one to four variables, each with or without a question.
    A variable, its question, its categories and its category group each
    may lack an ID. Variables and
    categories have labels in one to three languages, at most one of them
    without ``xml:lang``. A variable group lists the variables that have an
    ID, and a category group inside each variable lists that variable's
    categories that have one, both in a random order. Every ID is unique,
    as ``xs:ID`` requires, and every reference resolves, as ``xs:IDREFS``
    requires.

    Args:
        draw: Supplied by Hypothesis.

    Returns:
        The document, as a string.
    """
    category_counts = draw(st.lists(st.integers(0, 3), min_size=1, max_size=4))
    slots = 3 * len(category_counts) + sum(category_counts) + 1
    ids = draw(st.lists(_codebook_ids, min_size=slots, max_size=slots, unique=True))

    def maybe_id() -> str | None:
        return ids.pop() if draw(st.booleans()) else None

    variables: list[str] = []
    variable_ids: list[str] = []
    for position, count in enumerate(category_counts, start=1):
        variable_id = maybe_id()
        if variable_id is not None:
            variable_ids.append(variable_id)
        question = ""
        if draw(st.booleans()):
            literal = escape(draw(_texts))
            question = f"<qstn{_id_attribute(maybe_id())}><qstnLit>{literal}</qstnLit></qstn>"
        category_ids: list[str] = []
        categories = ""
        for value in range(1, count + 1):
            category_id = maybe_id()
            if category_id is not None:
                category_ids.append(category_id)
            labels = _labels(draw, "labl")
            categories += (
                f"<catgry{_id_attribute(category_id)}><catValu>{value}</catValu>{labels}</catgry>"
            )
        group = ""
        if category_ids:
            order = " ".join(draw(st.permutations(category_ids)))
            group = f"<catgryGrp{_id_attribute(maybe_id())} catgry={quoteattr(order)}/>"
        variables.append(
            f'<var{_id_attribute(variable_id)} name="V{position}">'
            f"{_labels(draw, 'labl')}{question}{group}{categories}</var>"
        )
    var_group = ""
    if variable_ids:
        order = " ".join(draw(st.permutations(variable_ids)))
        var_group = f"<varGrp{_id_attribute(ids.pop())} var={quoteattr(order)}/>"
    title = escape(draw(_texts))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<codeBook xmlns="ddi:codebook:2_6" version="2.6">'
        f"<stdyDscr><citation><titlStmt><titl>{title}</titl></titlStmt></citation></stdyDscr>"
        f"<dataDscr>{var_group}{''.join(variables)}</dataDscr></codeBook>\n"
    )


def _identification(triple: _Triple) -> str:
    """Write the ``Agency``, ``ID`` and ``Version`` of a DDI-L element."""
    agency, id_, version = triple
    return (
        f"<r:Agency>{agency}</r:Agency><r:ID>{escape(id_)}</r:ID><r:Version>{version}</r:Version>"
    )


def _reference(tag: str, target: _Triple, type_of_object: str) -> str:
    """Write a DDI-L reference to ``target``."""
    kind = f"<r:TypeOfObject>{type_of_object}</r:TypeOfObject>"
    return f"<{tag}>{_identification(target)}{kind}</{tag}>"


@st.composite
def fragment_instances(draw: st.DrawFn) -> str:
    """Draw a DDI-Lifecycle 3.3 ``FragmentInstance``.

    A top-level Sequence of one or two QuestionConstructs, in a random
    order, which point at a QuestionItem. The QuestionItem uses a CodeList
    through its ``CodeDomain``, and each ``Code`` of the CodeList points at
    a Category. One code may point at a Category the document lacks: an ID
    it does not declare, or a version of a declared ID that it does not
    declare. Agencies, IDs and versions are drawn from what the schema
    allows. The fragments come in a random order, so references may point
    forward, and the codes need not follow their Categories' order.

    Args:
        draw: Supplied by Hypothesis.

    Returns:
        The document, as a string.
    """
    agencies = draw(st.lists(_agencies, min_size=1, max_size=2, unique=True))
    category_count = draw(st.integers(1, 3))
    construct_count = draw(st.integers(1, 2))
    slots = 2 * category_count + construct_count + 5
    ids = draw(st.lists(_lifecycle_ids, min_size=slots, max_size=slots, unique=True))

    def identify() -> _Triple:
        return draw(st.sampled_from(agencies)), ids.pop(), draw(_versions)

    categories = [identify() for _ in range(category_count)]
    code_list, question, sequence = identify(), identify(), identify()
    constructs = [identify() for _ in range(construct_count)]
    targets = list(categories)
    if draw(st.booleans()):
        if draw(st.booleans()):
            agency, id_, version = draw(st.sampled_from(categories))
            targets.append((agency, id_, f"{version}.1"))
        else:
            targets.append(identify())

    codes = "".join(
        f"<l:Code>{_identification(identify())}"
        f"{_reference('r:CategoryReference', target, 'Category')}"
        f"<r:Value>{value}</r:Value></l:Code>"
        for value, target in enumerate(targets, start=1)
    )
    fragments = [
        *(
            f"<l:Category>{_identification(category)}"
            f"<r:Label>{_labels(draw, 'r:Content')}</r:Label></l:Category>"
            for category in categories
        ),
        f"<l:CodeList>{_identification(code_list)}"
        f"<r:Label>{_labels(draw, 'r:Content')}</r:Label>{codes}</l:CodeList>",
        f"<d:QuestionItem>{_identification(question)}"
        f"<d:QuestionItemName>{_labels(draw, 'r:String')}</d:QuestionItemName>"
        f"<d:QuestionText><d:LiteralText><d:Text>{escape(draw(_texts))}</d:Text>"
        "</d:LiteralText></d:QuestionText>"
        f"<d:CodeDomain>{_reference('r:CodeListReference', code_list, 'CodeList')}"
        "</d:CodeDomain></d:QuestionItem>",
        *(
            f"<d:QuestionConstruct>{_identification(construct)}"
            f"{_reference('r:QuestionReference', question, 'QuestionItem')}"
            "</d:QuestionConstruct>"
            for construct in constructs
        ),
        f"<d:Sequence>{_identification(sequence)}"
        f"<r:Label>{_labels(draw, 'r:Content')}</r:Label>"
        + "".join(
            _reference("d:ControlConstructReference", construct, "QuestionConstruct")
            for construct in draw(st.permutations(constructs))
        )
        + "</d:Sequence>",
    ]
    body = "".join(
        f"<ddi:Fragment>{fragment}</ddi:Fragment>" for fragment in draw(st.permutations(fragments))
    )
    top = _reference("ddi:TopLevelReference", sequence, "Sequence")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"<ddi:FragmentInstance {_LIFECYCLE_NAMESPACES}>{top}{body}</ddi:FragmentInstance>\n"
    )


def _cdi_identification(triple: _Triple) -> str:
    """Write the content of a DDI-CDI ``ddiIdentifier`` or ``ddiReference``."""
    agency, id_, version = triple
    return (
        f"<dataIdentifier>{escape(id_)}</dataIdentifier>"
        f"<registrationAuthorityIdentifier>{escape(agency)}</registrationAuthorityIdentifier>"
        f"<versionIdentifier>{escape(version)}</versionIdentifier>"
    )


def _cdi_identifier(triple: _Triple) -> str:
    """Write the ``identifier`` of a DDI-CDI object with a DDI identifier."""
    return f"<identifier><ddiIdentifier>{_cdi_identification(triple)}</ddiIdentifier></identifier>"


def _cdi_reference(tag: str, target: _Triple, valid_type: str) -> str:
    """Write a DDI-CDI association to the object whose identifier is ``target``."""
    return (
        f"<{tag}><ddiReference>{_cdi_identification(target)}</ddiReference>"
        f"<validType>{valid_type}</validType></{tag}>"
    )


def _cdi_label(draw: st.DrawFn) -> str:
    """Draw a ``displayLabel`` in one to three languages, at most one of them without one."""
    languages = draw(st.lists(st.sampled_from(_LANGUAGES), min_size=1, max_size=3, unique=True))
    strings = "".join(
        f"<languageSpecificString><content>{escape(draw(_texts))}</content>"
        f"{'' if lang is None else f'<language>{lang}</language>'}</languageSpecificString>"
        for lang in languages
    )
    return f"<displayLabel>{strings}</displayLabel>"


def _cdi_name(draw: st.DrawFn) -> str:
    return f"<name><name>{escape(draw(_texts))}</name></name>"


@st.composite
def cdi_wrappers(draw: st.DrawFn) -> str:
    """Draw a DDI-CDI 1.0 ``Wrapper``.

    One to three Categories, a Code that denotes each and uses a Notation of
    its own, and a CodeList that has the codes in a random order. Each of
    these has a DDI identifier: an agency, an ID and a version. IDs are any
    text without surrounding whitespace, colons, percent signs and markup
    characters included. One Code may denote a Category the document lacks:
    an ID it does not declare, or a version of a declared ID that it does
    not declare. The document may hold a Concept with a non-DDI identifier,
    or with no identifier at all. The objects come in a random order.

    Args:
        draw: Supplied by Hypothesis.

    Returns:
        The document, as a string.
    """
    agencies = draw(st.lists(_agencies, min_size=1, max_size=2, unique=True))
    category_count = draw(st.integers(1, 3))
    slots = 3 * category_count + 3
    ids = draw(st.lists(_cdi_ids, min_size=slots, max_size=slots, unique=True))

    def identify() -> _Triple:
        return draw(st.sampled_from(agencies)), ids.pop(), draw(_versions)

    categories = [identify() for _ in range(category_count)]
    codes = [identify() for _ in range(category_count)]
    notations = [identify() for _ in range(category_count)]
    denoted = list(categories)
    if draw(st.booleans()):
        position = draw(st.integers(0, category_count - 1))
        if draw(st.booleans()):
            agency, id_, version = categories[position]
            denoted[position] = (agency, id_, f"{version}.1")
        else:
            denoted[position] = identify()
    objects = [
        *(
            f"<Category>{_cdi_label(draw)}{_cdi_identifier(category)}{_cdi_name(draw)}</Category>"
            for category in categories
        ),
        *(
            f"<Code>{_cdi_identifier(code)}"
            f"{_cdi_reference('Code_denotes_Category', target, 'Category')}"
            f"{_cdi_reference('Code_uses_Notation', notation, 'Notation')}</Code>"
            for code, target, notation in zip(codes, denoted, notations, strict=True)
        ),
        *(
            f"<Notation><content><content>{value}</content></content>"
            f"{_cdi_identifier(notation)}</Notation>"
            for value, notation in enumerate(notations, start=1)
        ),
        f"<CodeList>{_cdi_identifier(identify())}{_cdi_name(draw)}"
        "<allowsDuplicates>false</allowsDuplicates>"
        + "".join(
            _cdi_reference("CodeList_has_Code", code, "Code")
            for code in draw(st.permutations(codes))
        )
        + "</CodeList>",
    ]
    concept = draw(st.sampled_from([None, "none", "local"]))
    if concept is not None:
        identifier = ""
        if concept == "local":
            identifier = (
                "<identifier><nonDdiIdentifier><type>local</type>"
                f"<value>{escape(ids.pop())}</value></nonDdiIdentifier></identifier>"
            )
        objects.append(f"<Concept>{_cdi_label(draw)}{identifier}{_cdi_name(draw)}</Concept>")
    body = "".join(draw(st.permutations(objects)))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<Wrapper xmlns="{_CDI_NAMESPACE}">{body}</Wrapper>\n'
    )


__all__ = ["cdi_wrappers", "codebooks", "fragment_instances"]
