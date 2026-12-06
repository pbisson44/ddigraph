"""Version safety.

Resolution never crosses agencies, and latest-declared picks the highest
version by value.

A reference names an agency, an ID and a version. ``exact`` ends at that
identity, real or a stub. ``latest-declared`` ends at the same agency and ID,
at the highest version the file declares for them, compared with
:func:`ddigraph.urn.version_key`, so ``10`` is above ``9``; only when the file
declares none does it end at the stub ``exact`` gives. Besides the corpus,
the documents here declare one ID in several versions in two agencies, and
refer to it in versions of either agency, declared or not.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

from corpus import PROFILES, Document, documents, fixtures, read, written
from hypothesis import given, settings, strategies as st

from ddigraph import urn
from ddigraph.ir.model import GraphChunk, Node

_AGENCIES = ("a.org", "b.org")
_versions = st.from_regex(r"[0-9]{1,2}(\.[0-9]{1,2}){0,2}", fullmatch=True)
_pairs = st.tuples(st.sampled_from(_AGENCIES), _versions)

_LIFECYCLE = (
    '<FragmentInstance xmlns="ddi:instance:3_3" xmlns:r="ddi:reusable:3_3" '
    'xmlns:l="ddi:logicalproduct:3_3">{}</FragmentInstance>'
)
_CDI = '<Wrapper xmlns="http://ddialliance.org/Specification/DDI-CDI/1.0/XMLSchema/">{}</Wrapper>'


def _lifecycle_id(agency: str, id_: str, version: str) -> str:
    return f"<r:Agency>{agency}</r:Agency><r:ID>{id_}</r:ID><r:Version>{version}</r:Version>"


def _cdi_id(agency: str, id_: str, version: str) -> str:
    return (
        f"<dataIdentifier>{id_}</dataIdentifier>"
        f"<registrationAuthorityIdentifier>{agency}</registrationAuthorityIdentifier>"
        f"<versionIdentifier>{escape(version)}</versionIdentifier>"
    )


def _versioned_document(
    flavor: str, declared: list[tuple[str, str]], named: list[tuple[str, str]]
) -> str:
    """Write a document that declares Category X in each ``declared`` and names each ``named``."""
    if flavor == "lifecycle":
        categories = "".join(
            f"<Fragment><l:Category>{_lifecycle_id(agency, 'X', version)}</l:Category></Fragment>"
            for agency, version in declared
        )
        codes = "".join(
            f"<l:Code><r:CategoryReference>{_lifecycle_id(agency, 'X', version)}"
            "<r:TypeOfObject>Category</r:TypeOfObject></r:CategoryReference></l:Code>"
            for agency, version in named
        )
        code_list = f"<l:CodeList>{_lifecycle_id('a.org', 'cl', '1')}{codes}</l:CodeList>"
        return _LIFECYCLE.format(f"{categories}<Fragment>{code_list}</Fragment>")
    categories = "".join(
        f"<Category><identifier><ddiIdentifier>{_cdi_id(agency, 'X', version)}"
        "</ddiIdentifier></identifier></Category>"
        for agency, version in declared
    )
    codes = "".join(
        f"<Code><identifier><ddiIdentifier>{_cdi_id('a.org', f'code{at}', '1')}"
        "</ddiIdentifier></identifier><Code_denotes_Category><ddiReference>"
        f"{_cdi_id(agency, 'X', version)}</ddiReference><validType>Category</validType>"
        "</Code_denotes_Category></Code>"
        for at, (agency, version) in enumerate(named)
    )
    return _CDI.format(categories + codes)


def _nodes(chunks: list[GraphChunk]) -> dict[str, Node]:
    return {node.key: node for chunk in chunks for node in chunk.nodes}


def _ends(chunks: list[GraphChunk]) -> list[tuple[tuple[str, str, int | None], Node]]:
    """Return each reference edge that ends at a DDI URN: its start, type, ordinal and end."""
    nodes = _nodes(chunks)
    return [
        ((rel.start, rel.type, rel.ordinal), nodes[rel.end])
        for chunk in chunks
        for rel in chunk.relationships
        if rel.resolution is not None and isinstance(nodes[rel.end].identity, urn.Urn)
    ]


def _named(chunks: list[GraphChunk]) -> Counter[tuple[tuple[str, str, int | None], str, str]]:
    """Count the reference edges by their start, type and ordinal and their end's agency and ID."""
    found: Counter[tuple[tuple[str, str, int | None], str, str]] = Counter()
    for edge, end in _ends(chunks):
        assert isinstance(end.identity, urn.Urn)
        found[edge, end.identity.agency, end.identity.id] += 1
    return found


def _check(path: Path) -> None:
    exact, _report = read(path, resolve="exact")
    latest, _report = read(path, resolve="latest-declared")
    declared: dict[tuple[str, str], list[str]] = {}
    for node in _nodes(latest).values():
        if node.unresolved is None and isinstance(node.identity, urn.Urn):
            identity = node.identity
            declared.setdefault((identity.agency, identity.id), []).append(identity.version)

    assert _named(latest) == _named(exact), "a resolution changed the agency or ID named"
    for _edge, end in _ends(latest):
        assert isinstance(end.identity, urn.Urn)
        versions = declared.get((end.identity.agency, end.identity.id))
        if versions is None:
            assert end.unresolved is not None
        else:
            highest = max(urn.version_key(version) for version in versions)
            assert urn.version_key(end.identity.version) == highest, (end.identity, versions)


@fixtures
def test_a_fixture_resolves_within_its_agency_to_the_highest_version(path: Path) -> None:
    _check(path)


def test_ten_is_above_nine_and_the_other_agency_is_never_taken() -> None:
    declared = [("a.org", "9"), ("a.org", "10"), ("b.org", "99")]
    for flavor in ("lifecycle", "cdi"):
        with written(_versioned_document(flavor, declared, [("a.org", "1")])) as [path]:
            [(_edge, end)] = _ends(read(path, resolve="latest-declared")[0])
            assert end.identity == urn.Urn("a.org", "X", "10"), flavor
            _check(path)


@PROFILES
def test_a_generated_document_resolves_within_its_agency_to_the_highest_version(
    profile: settings,
) -> None:
    @profile
    @given(documents)
    def check(document: Document) -> None:
        with written(document.text) as [path]:
            _check(path)

    check()


@PROFILES
def test_many_versions_of_one_id_in_two_agencies_resolve_safely(profile: settings) -> None:
    @profile
    @given(
        st.sampled_from(["lifecycle", "cdi"]),
        st.lists(_pairs, min_size=1, max_size=6, unique=True),
        st.lists(_pairs, min_size=1, max_size=4),
    )
    def check(flavor: str, declared: list[tuple[str, str]], named: list[tuple[str, str]]) -> None:
        with written(_versioned_document(flavor, declared, named)) as [path]:
            exact = _ends(read(path, resolve="exact")[0])
            assert Counter(end.identity for _edge, end in exact) == Counter(
                urn.Urn(agency, "X", version) for agency, version in named
            )
            _check(path)

    check()
