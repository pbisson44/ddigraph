"""DCAT-AP records of DDI studies, for data catalogues.

DCAT-AP is the application profile of W3C DCAT that European data portals
harvest. :func:`build_catalogue` reads one or more DDI files, Codebook, DDI-L
or DDI-CDI, through :func:`ddigraph.ir.parse`, and writes one DCAT-AP 3.0.1
catalogue: a ``dcat:Catalog``, a ``dcat:Dataset`` for each study, a
``dcat:Distribution`` for each data file, and the agents, periods, places and
concepts they point to. :func:`validate_record` checks a record against the
SHACL shapes that SEMIC publishes with DCAT-AP 3.0.1 (``shapes.ttl`` for
cardinality, ``range.ttl`` for the class of each value), which ddigraph
bundles in ``schemas/dcat-ap``.

A record is not what ``ddigraph export`` writes. An export is the whole graph
in the ddigraph vocabulary, and reads back exactly; a record describes each
study for a catalogue, in DCAT-AP terms only, and does not read back.

**What the DDI gives.** A dataset is a Codebook ``Study``, a DDI-L
``StudyUnit`` or a DDI-CDI data set (``CDIDataSet``). A file with none of
them still gives one dataset, named after the file. From the graph come the
title and description in every language the DDI has, the DDI URN as
``dct:identifier``, and for Codebook the creators (citation authors and
contributors), the geographic and temporal coverage and the access
conditions. A Codebook data file (``fileDscr``) or a DDI-L physical instance
of a study unit becomes a distribution, its format and media type guessed
from the file name's extension.

**What the settings give.** DDI does not describe the catalogue, and the
graph keeps no keywords, themes, contact point or licence. Those come from a
TOML settings file (:class:`RecordSettings`, :func:`load_settings`): the
catalogue, defaults for every dataset (``[dataset]``), and overrides for one
dataset by its name (``[datasets."name"]``). A value the DDI has wins over a
default, and an override wins over both.

**Controlled vocabularies.** DCAT-AP asks for EU vocabularies on several
properties. A setting takes the code of an entry (``"SOCI"`` for a theme,
``"PUBLIC"`` for access rights, ``"CC_BY_4_0"`` for a licence) or a full IRI.
Each value is typed in the record (a licence is a ``dct:LicenseDocument``,
a theme a ``skos:Concept`` with its label), because ``range.ttl`` checks the
class of each value and a record is validated on its own.

``rdflib`` and ``pyshacl`` are imported inside the functions that need them.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable, Mapping, Sequence, Set as AbstractSet
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote, urlsplit

import blake3
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ddigraph import ir
from ddigraph.ir.detect import normalize_dataset_id
from ddigraph.ir.model import GraphChunk, Node, Text, Value
from ddigraph.logging import get_logger
from ddigraph.paths import default_dataset_id, validate_readable_xml_path
from ddigraph.urn import text as identity_text

if TYPE_CHECKING:
    from rdflib import Graph
    from rdflib.term import BNode, Node as Term, URIRef

    from ddigraph.validation import ShapesResult

logger = get_logger(__name__)

#: The DCAT-AP release the records follow and the bundled shapes check.
DCAT_AP_VERSION = "3.0.1"

DCAT = "http://www.w3.org/ns/dcat#"
DCTERMS = "http://purl.org/dc/terms/"
DCATAP = "http://data.europa.eu/r5r/"
FOAF = "http://xmlns.com/foaf/0.1/"
VCARD = "http://www.w3.org/2006/vcard/ns#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
ELI = "http://data.europa.eu/eli/ontology#"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
XSD = "http://www.w3.org/2001/XMLSchema#"

#: The EU Publications Office authority tables (Named Authority Lists).
EU_AUTHORITY = "http://publications.europa.eu/resource/authority/"

#: IANA media types, as the W3C DCAT 3 examples write them.
IANA_MEDIA_TYPES = "https://www.iana.org/assignments/media-types/"

#: The ADMS publisher type vocabulary.
ADMS_PUBLISHER_TYPE = "http://purl.org/adms/publishertype/"

#: Prefixes bound on every record.
PREFIXES: dict[str, str] = {
    "dcat": DCAT,
    "dcterms": DCTERMS,
    "dcatap": DCATAP,
    "foaf": FOAF,
    "vcard": VCARD,
    "skos": SKOS,
    "eli": ELI,
    "xsd": XSD,
}

#: The EU data themes (``dcat:theme``), by code, with their English labels.
DATA_THEMES: dict[str, str] = {
    "AGRI": "Agriculture, fisheries, forestry and food",
    "ECON": "Economy and finance",
    "EDUC": "Education, culture and sport",
    "ENER": "Energy",
    "ENVI": "Environment",
    "GOVE": "Government and public sector",
    "HEAL": "Health",
    "INTR": "International issues",
    "JUST": "Justice, legal system and public safety",
    "OP_DATPRO": "Provisional data",
    "REGI": "Regions and cities",
    "SOCI": "Population and society",
    "TECH": "Science and technology",
    "TRAN": "Transport",
}

#: ADMS publisher types (the ``dct:type`` of an agent), by code, with their labels.
PUBLISHER_TYPES: dict[str, str] = {
    "Company": "Company",
    "LocalAuthority": "Local authority",
    "NationalAuthority": "National authority",
    "RegionalAuthority": "Regional authority",
}

#: ISO 639-1 codes -> the code of the EU language table, for the common ones.
#: Any other language is given as its three-letter EU code or as an IRI.
LANGUAGES: dict[str, str] = {
    "da": "DAN",
    "de": "DEU",
    "en": "ENG",
    "es": "SPA",
    "fi": "FIN",
    "fr": "FRA",
    "it": "ITA",
    "nl": "NLD",
    "pl": "POL",
    "pt": "POR",
    "sv": "SWE",
}

#: File name extension -> (EU file type code, IANA media type).
FILE_TYPES: dict[str, tuple[str, str]] = {
    "csv": ("CSV", "text/csv"),
    "json": ("JSON", "application/json"),
    "ods": ("ODS", "application/vnd.oasis.opendocument.spreadsheet"),
    "pdf": ("PDF", "application/pdf"),
    "tsv": ("TSV", "text/tab-separated-values"),
    "txt": ("TXT", "text/plain"),
    "xls": ("XLS", "application/vnd.ms-excel"),
    "xlsx": ("XLSX", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "xml": ("XML", "application/xml"),
    "zip": ("ZIP", "application/zip"),
}

#: Codebook coverage elements that name a place, and those that give a period.
_PLACE_COVERAGE = frozenset({"geogCover", "geographicCoverage", "nation"})
_TIME_COVERAGE = frozenset({"timePrd", "temporalCoverage"})

#: The labels that are a dataset, by flavor.
_STUDY_LABELS = frozenset({"Study", "StudyUnit", "CDIDataSet"})

#: The other labels a record reads: a Codebook file's study-level elements.
_KEPT_LABELS = frozenset({"AccessCondition", "Citation", "Contributor", "Coverage", "DataFile"})

_CODE = re.compile(r"^[A-Za-z0-9_-]+$")

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

#: Text in one language (a plain string) or several (``{en = "...", fr = "..."}``).
LangText = str | dict[str, str]


def _absolute_iri(value: str) -> str:
    """Return ``value`` if it is an absolute IRI, with a scheme.

    Raises:
        ValueError: If it has no scheme or holds a space.
    """
    if not urlsplit(value).scheme or any(c.isspace() for c in value):
        raise ValueError(f"not an absolute IRI: {value!r}")
    return value


class _Settings(BaseModel):
    """Base of every settings table: unknown keys are refused, values frozen."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ConceptSettings(_Settings):
    """A concept of a controlled vocabulary, given by its IRI and label.

    Attributes:
        iri: The concept's IRI.
        label: Its label, written as its ``skos:prefLabel``.
    """

    iri: str
    label: LangText

    @field_validator("iri")
    @classmethod
    def _check_iri(cls, value: str) -> str:
        return _absolute_iri(value)


class AgentSettings(_Settings):
    """An agent: a publisher.

    Attributes:
        name: Its name (``foaf:name``).
        iri: Its IRI; a blank node when absent.
        type: An ADMS publisher type: a code of :data:`PUBLISHER_TYPES`, or a concept.
    """

    name: LangText
    iri: str | None = None
    type: str | ConceptSettings | None = None

    @field_validator("iri")
    @classmethod
    def _check_iri(cls, value: str | None) -> str | None:
        return None if value is None else _absolute_iri(value)

    @field_validator("type")
    @classmethod
    def _check_type(cls, value: str | ConceptSettings | None) -> str | ConceptSettings | None:
        if isinstance(value, str) and value not in PUBLISHER_TYPES:
            known = ", ".join(sorted(PUBLISHER_TYPES))
            raise ValueError(f"unknown publisher type {value!r}: use one of {known}, or a table")
        return value


class ContactSettings(_Settings):
    """A contact point (``vcard:Kind``).

    Attributes:
        name: The name to write to (``vcard:fn``).
        email: An e-mail address (``vcard:hasEmail``).
        url: A contact page (``vcard:hasURL``).
    """

    name: str
    email: str | None = None
    url: str | None = None

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str | None) -> str | None:
        return None if value is None else _absolute_iri(value)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str | None) -> str | None:
        if value is not None and ("@" not in value or any(c.isspace() for c in value)):
            raise ValueError(f"not an e-mail address: {value!r}")
        return value


class DatasetSettings(_Settings):
    """What a dataset and its distributions take from the settings.

    Every field is optional. ``[dataset]`` gives defaults for every dataset;
    ``[datasets."name"]`` overrides them for one. A title, description or
    temporal coverage the DDI has wins over a default but not an override.

    Attributes:
        iri: The dataset's IRI. Only an override may set it.
        iri_base: A prefix: the dataset's IRI is it followed by the dataset's
            name, and a distribution's that IRI followed by ``/distribution/``
            and the file's name. Without it, the DDI URN, else the node's
            ddigraph identity.
        title: Title, when the DDI has none.
        description: Description, when the DDI has none. DCAT-AP requires one.
        identifier: An identifier (``dct:identifier``) beside the DDI URN.
        keywords: Keywords, in one language or by language.
        themes: EU data themes (codes of :data:`DATA_THEMES`) or concepts.
        publisher: The publisher; the catalogue's publisher when absent.
        contact_point: The contact point.
        landing_page: The dataset's web page (``dcat:landingPage``).
        pages: Pages that document the dataset (``foaf:page``).
        language: The languages of the data: ISO 639-1 codes, EU codes or IRIs.
        access_rights: An EU access-right code (``PUBLIC``, ``RESTRICTED``,
            ``NON_PUBLIC``) or an IRI.
        accrual_periodicity: An EU frequency code (``QUARTERLY``) or an IRI.
        spatial: Places, as IRIs (EU countries, Geonames...). They replace
            the place names of the DDI.
        temporal_start: First day of the temporal coverage.
        temporal_end: Last day of the temporal coverage.
        applicable_legislation: IRIs of legislation, such as the ELI of the
            high-value datasets regulation.
        license: The distributions' licence: an EU licence code
            (``CC_BY_4_0``) or an IRI.
        availability: The distributions' planned availability, as a concept.
        access_url: Where a data file with no web address of its own is
            reached. The landing page when absent; with neither, the file is
            left out of the record.
    """

    iri: str | None = None
    iri_base: str | None = None
    title: LangText | None = None
    description: LangText | None = None
    identifier: str | None = None
    keywords: list[str] | dict[str, list[str]] = Field(default_factory=list)
    themes: list[str | ConceptSettings] = Field(default_factory=list)
    publisher: AgentSettings | None = None
    contact_point: ContactSettings | None = None
    landing_page: str | None = None
    pages: list[str] = Field(default_factory=list)
    language: list[str] = Field(default_factory=list)
    access_rights: str | None = None
    accrual_periodicity: str | None = None
    spatial: list[str] = Field(default_factory=list)
    temporal_start: date | None = None
    temporal_end: date | None = None
    applicable_legislation: list[str] = Field(default_factory=list)
    license: str | None = None
    availability: ConceptSettings | None = None
    access_url: str | None = None

    @field_validator("iri", "iri_base", "landing_page", "access_url")
    @classmethod
    def _check_iri(cls, value: str | None) -> str | None:
        return None if value is None else _absolute_iri(value)

    @field_validator("pages", "spatial", "applicable_legislation")
    @classmethod
    def _check_iris(cls, values: list[str]) -> list[str]:
        return [_absolute_iri(value) for value in values]

    @field_validator("themes")
    @classmethod
    def _check_themes(cls, values: list[str | ConceptSettings]) -> list[str | ConceptSettings]:
        for value in values:
            if isinstance(value, str) and value not in DATA_THEMES:
                known = ", ".join(sorted(DATA_THEMES))
                raise ValueError(f"unknown data theme {value!r}: use one of {known}, or a table")
        return values

    @field_validator("language")
    @classmethod
    def _check_languages(cls, values: list[str]) -> list[str]:
        for value in values:
            _language_iri(value)
        return values

    @field_validator("access_rights", "accrual_periodicity", "license")
    @classmethod
    def _check_code(cls, value: str | None) -> str | None:
        if value is not None and not _CODE.match(value):
            _absolute_iri(value)
        return value


class CatalogueSettings(_Settings):
    """The catalogue: what DCAT-AP asks of a ``dcat:Catalog``.

    Attributes:
        iri: The catalogue's IRI.
        title: Its title. Mandatory.
        description: Its description. Mandatory.
        publisher: Its publisher. Mandatory.
        homepage: Its web page.
        language: The languages of its metadata, as for a dataset.
        license: The licence of the catalogue's metadata, as for a distribution.
        issued: When it was first published.
        modified: When it last changed.
    """

    iri: str
    title: LangText
    description: LangText
    publisher: AgentSettings
    homepage: str | None = None
    language: list[str] = Field(default_factory=list)
    license: str | None = None
    issued: date | None = None
    modified: date | None = None

    @field_validator("iri", "homepage")
    @classmethod
    def _check_iri(cls, value: str | None) -> str | None:
        return None if value is None else _absolute_iri(value)

    @field_validator("language")
    @classmethod
    def _check_languages(cls, values: list[str]) -> list[str]:
        for value in values:
            _language_iri(value)
        return values

    @field_validator("license")
    @classmethod
    def _check_license(cls, value: str | None) -> str | None:
        if value is not None and not _CODE.match(value):
            _absolute_iri(value)
        return value


class RecordSettings(_Settings):
    """A settings file: the catalogue, dataset defaults and per-dataset overrides.

    Attributes:
        catalogue: The ``[catalogue]`` table.
        dataset: The ``[dataset]`` table: defaults for every dataset.
        datasets: The ``[datasets."name"]`` tables, by dataset name: a file's
            name without its extension, followed by ``/`` and the study's DDI
            ID when the file holds more than one study.
    """

    catalogue: CatalogueSettings
    dataset: DatasetSettings = Field(default_factory=DatasetSettings)
    datasets: dict[str, DatasetSettings] = Field(default_factory=dict)

    def for_dataset(self, name: str) -> DatasetSettings:
        """Return the settings of one dataset: its override over the defaults.

        Args:
            name: The dataset's name.

        Returns:
            The defaults, with each field the override sets replaced.
        """
        override = self.datasets.get(name)
        if override is None:
            return self.dataset
        return self.dataset.model_copy(
            update={field: getattr(override, field) for field in override.model_fields_set}
        )


def load_settings(path: str | Path) -> RecordSettings:
    """Read a TOML settings file.

    Args:
        path: The file.

    Returns:
        The settings.

    Raises:
        ValueError: If the file is not valid TOML, or a value is missing,
            unknown or malformed; the message names each one.
        OSError: If the file cannot be read.
    """
    raw = Path(path).read_text(encoding="utf-8")
    try:
        data = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"{path}: not valid TOML: {exc}") from exc
    try:
        return RecordSettings.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise ValueError(f"{path}: {problems}") from exc


# ---------------------------------------------------------------------------
# What the DDI says
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DataFile:
    """A data file of a study, as the DDI describes it.

    Attributes:
        identity: The node's ddigraph identity, in its text form.
        name: The file name, if the DDI gives one.
        uri: The file's address, if the DDI gives one.
        titles: Its labels.
    """

    identity: str
    name: str | None
    uri: str | None
    titles: tuple[Text, ...]


@dataclass(frozen=True, slots=True)
class Study:
    """One dataset as the DDI describes it, before any setting applies.

    Attributes:
        name: The dataset's name: the key of its settings and the end of its IRI.
        source: The file it was read from.
        flavor: The file's DDI flavor.
        identity: The study node's ddigraph identity, in its text form.
        urn: Its DDI URN, if it has one.
        titles: Its titles, in every language the DDI has.
        descriptions: Its descriptions (an abstract, for Codebook).
        creators: Names of its creators.
        places: Names of the places it covers.
        start: First day of the period it covers, as the DDI writes it.
        end: Last day of that period.
        rights: Its access conditions.
        files: Its data files.
    """

    name: str
    source: str
    flavor: str
    identity: str
    urn: str | None = None
    titles: tuple[Text, ...] = ()
    descriptions: tuple[Text, ...] = ()
    creators: tuple[str, ...] = ()
    places: tuple[Text, ...] = ()
    start: str | None = None
    end: str | None = None
    rights: tuple[Text, ...] = ()
    files: tuple[DataFile, ...] = ()


def _texts(properties: Mapping[str, Value], name: str) -> tuple[Text, ...]:
    """Return a text property with its DDI-L translations, one Text per language."""
    first = properties.get(name)
    found: list[Text] = []
    if isinstance(first, Text) and first.value.strip():
        found.append(first)
    values = properties.get(f"{name}_translations")
    langs = properties.get(f"{name}_translation_langs")
    if isinstance(values, list) and isinstance(langs, list):
        for value, lang in zip(values, langs, strict=False):
            if isinstance(value, str) and value.strip():
                found.append(Text(value, lang if isinstance(lang, str) and lang else None))
    return tuple(found)


def _string(properties: Mapping[str, Value], name: str) -> str | None:
    """Return a property as a stripped string, or None when absent or empty."""
    value = properties.get(name)
    if isinstance(value, Text):
        value = value.value
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _unique[T](items: Iterable[T]) -> tuple[T, ...]:
    """Return the items without repeats, in first-seen order."""
    return tuple(dict.fromkeys(items))


def _data_file(node: Node) -> DataFile:
    props = node.properties
    titles = _texts(props, "label") or _texts(props, "name")
    return DataFile(
        identity=identity_text(node.identity),
        name=_string(props, "name"),
        uri=_string(props, "uri"),
        titles=titles,
    )


class _Seen:
    """The nodes and links of an IR stream that a record uses."""

    def __init__(self) -> None:
        self.root: Node | None = None
        self.studies: list[Node] = []
        self.kept: dict[str, list[Node]] = {}
        self.physical: dict[str, Node] = {}
        self.links: dict[str, list[str]] = {}

    def add(self, chunk: GraphChunk) -> None:
        for node in chunk.nodes:
            if node.unresolved is not None:
                continue
            if node.label == "Dataset" and self.root is None:
                self.root = node
            elif node.label in _STUDY_LABELS:
                self.studies.append(node)
            elif node.label == "PhysicalInstance":
                self.physical[node.key] = node
            elif node.label in _KEPT_LABELS:
                self.kept.setdefault(node.label, []).append(node)
        for rel in chunk.relationships:
            if rel.type == "HAS_PHYSICAL_INSTANCE":
                self.links.setdefault(rel.start, []).append(rel.end)


def read_studies(chunks: Iterable[GraphChunk], *, source: str, dataset_id: str) -> list[Study]:
    """Read the datasets an IR stream describes.

    Only the nodes a record uses are kept, so memory stays small however large
    the file.

    Args:
        chunks: The stream, such as :func:`ddigraph.ir.parse` yields.
        source: The file the stream was read from, for the report.
        dataset_id: The stream's dataset ID: the name of its one dataset, or
            the start of each name when it has several.

    Returns:
        One :class:`Study` per Codebook ``Study``, DDI-L ``StudyUnit`` and
        DDI-CDI data set, in stream order; one named after the file when
        there is none; none for an empty stream.
    """
    seen = _Seen()
    for chunk in chunks:
        seen.add(chunk)
    root, studies, kept = seen.root, seen.studies, seen.kept
    if root is None:
        return []

    flavor = root.provenance.flavor if root.provenance else ""
    files = tuple(_data_file(node) for node in kept.get("DataFile", []))
    if not studies:
        name = _string(root.properties, "name")
        study = Study(
            name=dataset_id,
            source=source,
            flavor=flavor,
            identity=identity_text(root.identity),
            titles=(Text(name),) if name else (),
            files=files,
        )
        return [_with_codebook_extras(study, kept)]

    found: list[Study] = []
    for node in studies:
        props = node.properties
        name = dataset_id
        if len(studies) > 1:
            name = f"{dataset_id}/{_string(props, 'ddi_id') or node.key}"
        study = Study(
            name=name,
            source=source,
            flavor=flavor,
            identity=identity_text(node.identity),
            urn=_string(props, "urn"),
            titles=_texts(props, "title") or _texts(props, "label") or _texts(props, "name"),
            descriptions=_texts(props, "abstract") or _texts(props, "description"),
        )
        if node.label == "StudyUnit":
            keys = seen.links.get(node.key, [])
            instances = tuple(_data_file(seen.physical[k]) for k in keys if k in seen.physical)
            study = replace(study, files=instances)
        elif node.label == "Study":
            study = _with_codebook_extras(replace(study, files=files), kept)
        found.append(study)
    return found


def _with_codebook_extras(study: Study, kept: Mapping[str, list[Node]]) -> Study:
    """Add what a Codebook file says of its one study beyond the Study node."""
    creators: list[str] = []
    for node in kept.get("Citation", []):
        author = _string(node.properties, "authors")
        if author:
            creators.append(author)
    for node in kept.get("Contributor", []):
        name = _string(node.properties, "name")
        if name:
            creators.append(name)
    places: list[Text] = []
    start: str | None = None
    end: str | None = None
    for node in kept.get("Coverage", []):
        kind = _string(node.properties, "coverage_type")
        if kind in _PLACE_COVERAGE:
            places.extend(_texts(node.properties, "description"))
        elif kind in _TIME_COVERAGE:
            start = start or _string(node.properties, "start_date")
            end = end or _string(node.properties, "end_date")
    rights = [
        text
        for node in kept.get("AccessCondition", [])
        for text in _texts(node.properties, "description")
    ]
    return replace(
        study,
        creators=_unique(creators),
        places=_unique(places),
        start=start,
        end=end,
        rights=_unique(rights),
    )


# ---------------------------------------------------------------------------
# The record
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class DatasetReport:
    """What the record says of one dataset.

    Attributes:
        name: The dataset's name, the key of its settings.
        iri: Its IRI in the record.
        source: The file it was read from.
        title: Its first title, or its name when it has none.
        distributions: How many distributions it has.
        missing: The recommended DCAT-AP properties it has no value for,
            its distributions' included.
        missing_mandatory: The mandatory ones it has no value for: its
            description, the one the DDI may lack and no setting gave. The
            record does not conform until it has one.
        skipped_files: Data files left out because no access URL was found.
    """

    name: str
    iri: str
    source: str
    title: str
    distributions: int
    missing: tuple[str, ...] = ()
    missing_mandatory: tuple[str, ...] = ()
    skipped_files: tuple[str, ...] = ()


@dataclass(slots=True)
class Record:
    """A DCAT-AP record and what it holds.

    Attributes:
        graph: The record, an ``rdflib.Graph``.
        datasets: One report per dataset, in input order.
        unmatched: ``[datasets."name"]`` tables that named no dataset.
    """

    graph: Graph
    datasets: list[DatasetReport]
    unmatched: tuple[str, ...] = ()


def _language_iri(value: str) -> str:
    """Return the EU language IRI of an ISO 639-1 code, an EU code, or an IRI.

    Raises:
        ValueError: If ``value`` is none of these.
    """
    if value.lower() in LANGUAGES:
        return f"{EU_AUTHORITY}language/{LANGUAGES[value.lower()]}"
    if re.fullmatch(r"[A-Za-z]{3}", value):
        return f"{EU_AUTHORITY}language/{value.upper()}"
    if urlsplit(value).scheme:
        return _absolute_iri(value)
    raise ValueError(f"unknown language {value!r}: use an ISO 639-1 code, an EU code or an IRI")


def _authority_iri(table: str, value: str) -> str:
    """Return the IRI of a code of an EU authority table, or ``value`` if it is an IRI."""
    if _CODE.match(value):
        return f"{EU_AUTHORITY}{table}/{value}"
    return value


class _Writer:
    """Write a record into one graph, with stable blank nodes."""

    def __init__(self) -> None:
        from rdflib import Graph

        self.graph = Graph()
        for prefix, namespace in PREFIXES.items():
            self.graph.bind(prefix, namespace)

    # -- terms ---------------------------------------------------------------

    @staticmethod
    def iri(value: str) -> URIRef:
        from rdflib import URIRef

        return URIRef(value)

    @staticmethod
    def blank(*parts: str) -> BNode:
        """Return a blank node named after its content, so a record is stable."""
        from rdflib import BNode

        digest = blake3.blake3("\x1f".join(parts).encode("utf-8")).hexdigest(length=12)
        return BNode(f"{parts[0]}{digest}")

    def add(self, subject: URIRef | BNode, predicate: str, obj: Term) -> None:
        self.graph.add((subject, self.iri(predicate), obj))

    def a(self, subject: URIRef | BNode, *classes: str) -> None:
        for cls in classes:
            self.add(subject, RDF_TYPE, self.iri(cls))

    def text(self, subject: URIRef | BNode, predicate: str, texts: Iterable[Text]) -> None:
        from rdflib import Literal

        for text in texts:
            self.add(subject, predicate, Literal(text.value.strip(), lang=text.lang or None))

    def date(self, subject: URIRef | BNode, predicate: str, value: date | str) -> None:
        from rdflib import Literal

        self.add(subject, predicate, Literal(str(value), datatype=self.iri(_date_type(value))))

    # -- shared nodes ------------------------------------------------------

    def concept(self, iri: str, labels: Iterable[Text], scheme: str | None = None) -> URIRef:
        node = self.iri(iri)
        self.a(node, SKOS + "Concept")
        self.text(node, SKOS + "prefLabel", labels)
        if scheme is not None:
            self.add(node, SKOS + "inScheme", self.iri(scheme))
        return node

    def typed(self, iri: str, cls: str) -> URIRef:
        node = self.iri(iri)
        self.a(node, cls)
        return node

    def agent(self, settings: AgentSettings) -> URIRef | BNode:
        names = _lang_texts(settings.name)
        node: URIRef | BNode
        if settings.iri is not None:
            node = self.iri(settings.iri)
        else:
            node = self.blank("agent", *(f"{t.lang}:{t.value}" for t in names))
        self.a(node, FOAF + "Agent")
        self.text(node, FOAF + "name", names)
        kind = settings.type
        if isinstance(kind, str):
            concept = self.concept(ADMS_PUBLISHER_TYPE + kind, [Text(PUBLISHER_TYPES[kind], "en")])
            self.add(node, DCTERMS + "type", concept)
        elif kind is not None:
            self.add(node, DCTERMS + "type", self.concept(kind.iri, _lang_texts(kind.label)))
        return node

    def creator(self, name: str) -> BNode:
        node = self.blank("creator", name)
        self.a(node, FOAF + "Agent")
        self.text(node, FOAF + "name", [Text(name)])
        return node

    def contact(self, settings: ContactSettings) -> BNode:
        node = self.blank("contact", settings.name, settings.email or "", settings.url or "")
        self.a(node, VCARD + "Kind")
        self.text(node, VCARD + "fn", [Text(settings.name)])
        if settings.email:
            self.add(node, VCARD + "hasEmail", self.iri(f"mailto:{settings.email}"))
        if settings.url:
            self.add(node, VCARD + "hasURL", self.iri(settings.url))
        return node

    def license(self, value: str) -> URIRef:
        return self.typed(_authority_iri("licence", value), DCTERMS + "LicenseDocument")

    def languages(self, subject: URIRef | BNode, values: Iterable[str]) -> None:
        for value in values:
            node = self.typed(_language_iri(value), DCTERMS + "LinguisticSystem")
            self.add(subject, DCTERMS + "language", node)


def _date_type(value: date | str) -> str:
    """Return the XSD datatype of a date: a ``date``, or a year or year-month string."""
    text = str(value)
    if re.fullmatch(r"\d{4}", text):
        return XSD + "gYear"
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return XSD + "gYearMonth"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return XSD + "date"
    return XSD + "dateTime"


def _ddi_date(value: str | None) -> str | None:
    """Return a DDI date if it is an ISO year, year-month or date, else None."""
    if value is None:
        return None
    value = value.strip()
    return value if re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", value) else None


def _lang_texts(value: LangText) -> list[Text]:
    """Return a setting's text as Texts: one untagged, or one per language."""
    if isinstance(value, str):
        return [Text(value)]
    return [Text(text, lang) for lang, text in value.items()]


def _keywords(value: list[str] | dict[str, list[str]]) -> list[Text]:
    if isinstance(value, list):
        return [Text(word) for word in value]
    return [Text(word, lang) for lang, words in value.items() for word in words]


def _file_type(name: str | None) -> tuple[str, str] | None:
    """Return the EU file type and IANA media type of a file name's extension."""
    if not name or "." not in name:
        return None
    return FILE_TYPES.get(name.rsplit(".", 1)[1].lower())


def _segment(value: str) -> str:
    """Return ``value`` percent-encoded for one or more IRI path segments."""
    return quote(value, safe="/")


def _dataset_iri(study: Study, settings: DatasetSettings) -> str:
    if settings.iri is not None:
        return settings.iri
    if settings.iri_base is not None:
        return settings.iri_base + _segment(study.name)
    return study.urn or study.identity


def build_record(studies: Sequence[Study], settings: RecordSettings) -> Record:
    """Write studies and settings as one DCAT-AP catalogue.

    Args:
        studies: The datasets, as :func:`read_studies` returns them.
        settings: The catalogue, dataset defaults and overrides.

    Returns:
        Record: The graph, and a report for each dataset.

    Raises:
        ValueError: If two studies share a name or an IRI.
        ImportError: If ``rdflib`` is not installed.
    """
    try:
        import rdflib  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "DCAT-AP records need rdflib, which is an optional extra. "
            'Install it with: pip install "ddigraph[rdf]"'
        ) from exc

    names = [study.name for study in studies]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ValueError(f"Two inputs give a dataset of the same name: {', '.join(repeated)}")

    writer = _Writer()
    catalogue = _write_catalogue(writer, settings.catalogue)
    reports: list[DatasetReport] = []
    iris: set[str] = set()
    for study in studies:
        report = _write_dataset(writer, catalogue, study, settings)
        if report.iri in iris:
            raise ValueError(f"Two datasets have the IRI {report.iri}")
        iris.add(report.iri)
        reports.append(report)
    unmatched = tuple(sorted(set(settings.datasets) - set(names)))
    logger.info(
        "Built DCAT-AP record",
        extra={"datasets": len(reports), "triples": len(writer.graph)},
    )
    return Record(graph=writer.graph, datasets=reports, unmatched=unmatched)


def _write_catalogue(writer: _Writer, settings: CatalogueSettings) -> URIRef:
    node = writer.iri(settings.iri)
    writer.a(node, DCAT + "Catalog")
    writer.text(node, DCTERMS + "title", _lang_texts(settings.title))
    writer.text(node, DCTERMS + "description", _lang_texts(settings.description))
    writer.add(node, DCTERMS + "publisher", writer.agent(settings.publisher))
    if settings.homepage:
        homepage = writer.typed(settings.homepage, FOAF + "Document")
        writer.add(node, FOAF + "homepage", homepage)
    writer.languages(node, settings.language)
    if settings.license:
        writer.add(node, DCTERMS + "license", writer.license(settings.license))
    if settings.issued:
        writer.date(node, DCTERMS + "issued", settings.issued)
    if settings.modified:
        writer.date(node, DCTERMS + "modified", settings.modified)
    return node


def _write_dataset(
    writer: _Writer, catalogue: URIRef, study: Study, record: RecordSettings
) -> DatasetReport:
    settings = record.for_dataset(study.name)
    override = record.datasets.get(study.name)
    overridden = override.model_fields_set if override is not None else frozenset[str]()

    iri = _dataset_iri(study, settings)
    node = writer.iri(iri)
    writer.a(node, DCAT + "Dataset")
    writer.add(catalogue, DCAT + "dataset", node)

    titles = list(study.titles)
    if settings.title is not None and ("title" in overridden or not titles):
        titles = _lang_texts(settings.title)
    if not titles:
        titles = [Text(study.name)]
    writer.text(node, DCTERMS + "title", titles)

    descriptions = list(study.descriptions)
    if settings.description is not None and ("description" in overridden or not descriptions):
        descriptions = _lang_texts(settings.description)
    writer.text(node, DCTERMS + "description", descriptions)

    from rdflib import Literal

    for identifier in _unique(x for x in (study.urn, settings.identifier) if x):
        writer.add(node, DCTERMS + "identifier", Literal(identifier))

    missing = [
        *_write_subject(writer, catalogue, node, settings),
        *_write_parties(writer, node, study, settings, record.catalogue.publisher),
        *_write_coverage(writer, node, study, settings, overridden),
    ]
    _write_terms(writer, node, settings)
    count, skipped, file_missing = _write_distributions(writer, node, iri, study, settings)
    if count == 0:
        missing.append("distribution")
    missing.extend(f"distribution {name}" for name in file_missing)

    return DatasetReport(
        name=study.name,
        iri=iri,
        source=study.source,
        title=titles[0].value,
        distributions=count,
        missing=tuple(sorted(missing)),
        missing_mandatory=() if descriptions else ("description",),
        skipped_files=skipped,
    )


def _write_subject(
    writer: _Writer, catalogue: URIRef, node: URIRef, settings: DatasetSettings
) -> list[str]:
    """Write the keywords and themes; return the recommended ones missing."""
    missing: list[str] = []
    keywords = _keywords(settings.keywords)
    writer.text(node, DCAT + "keyword", keywords)
    if not keywords:
        missing.append("keyword")
    for theme in settings.themes:
        if isinstance(theme, str):
            scheme = f"{EU_AUTHORITY}data-theme"
            writer.typed(scheme, SKOS + "ConceptScheme")
            writer.text(writer.iri(scheme), DCTERMS + "title", [Text("Data theme", "en")])
            writer.add(catalogue, DCAT + "themeTaxonomy", writer.iri(scheme))
            concept = writer.concept(f"{scheme}/{theme}", [Text(DATA_THEMES[theme], "en")], scheme)
        else:
            concept = writer.concept(theme.iri, _lang_texts(theme.label))
        writer.add(node, DCAT + "theme", concept)
    if not settings.themes:
        missing.append("theme")
    return missing


def _write_parties(
    writer: _Writer,
    node: URIRef,
    study: Study,
    settings: DatasetSettings,
    publisher: AgentSettings,
) -> list[str]:
    """Write the publisher, creators and contact point; return those missing."""
    writer.add(node, DCTERMS + "publisher", writer.agent(settings.publisher or publisher))
    for name in study.creators:
        writer.add(node, DCTERMS + "creator", writer.creator(name))
    if settings.contact_point is None:
        return ["contact point"]
    writer.add(node, DCAT + "contactPoint", writer.contact(settings.contact_point))
    return []


def _write_terms(writer: _Writer, node: URIRef, settings: DatasetSettings) -> None:
    """Write the pages, languages, access rights, frequency and legislation."""
    if settings.landing_page:
        page = writer.typed(settings.landing_page, FOAF + "Document")
        writer.add(node, DCAT + "landingPage", page)
    for page_iri in settings.pages:
        writer.add(node, FOAF + "page", writer.typed(page_iri, FOAF + "Document"))
    writer.languages(node, settings.language)
    if settings.access_rights:
        rights = _authority_iri("access-right", settings.access_rights)
        statement = writer.typed(rights, DCTERMS + "RightsStatement")
        writer.add(node, DCTERMS + "accessRights", statement)
    if settings.accrual_periodicity:
        frequency = _authority_iri("frequency", settings.accrual_periodicity)
        writer.add(
            node, DCTERMS + "accrualPeriodicity", writer.typed(frequency, DCTERMS + "Frequency")
        )
    for legislation in settings.applicable_legislation:
        law = writer.typed(legislation, ELI + "LegalResource")
        writer.add(node, DCATAP + "applicableLegislation", law)


def _write_coverage(
    writer: _Writer,
    node: URIRef,
    study: Study,
    settings: DatasetSettings,
    overridden: AbstractSet[str],
) -> list[str]:
    """Write the spatial and temporal coverage; return those missing."""
    missing: list[str] = []
    if settings.spatial:
        for place in settings.spatial:
            writer.add(node, DCTERMS + "spatial", writer.typed(place, DCTERMS + "Location"))
    elif study.places:
        for place_text in study.places:
            location = writer.blank("place", place_text.value, place_text.lang or "")
            writer.a(location, DCTERMS + "Location")
            writer.text(location, SKOS + "prefLabel", [place_text])
            writer.add(node, DCTERMS + "spatial", location)
    else:
        missing.append("spatial coverage")

    start = _ddi_date(study.start)
    end = _ddi_date(study.end)
    if settings.temporal_start and ("temporal_start" in overridden or start is None):
        start = settings.temporal_start.isoformat()
    if settings.temporal_end and ("temporal_end" in overridden or end is None):
        end = settings.temporal_end.isoformat()
    if not (start or end):
        missing.append("temporal coverage")
        return missing
    period = writer.blank("period", str(node), start or "", end or "")
    writer.a(period, DCTERMS + "PeriodOfTime")
    if start:
        writer.date(period, DCAT + "startDate", start)
    if end:
        writer.date(period, DCAT + "endDate", end)
    writer.add(node, DCTERMS + "temporal", period)
    return missing


def _web_address(uri: str | None) -> str | None:
    """Return ``uri`` if a catalogue's reader could open it, else ``None``.

    A local file (``file:``) cannot be fetched from a data portal, so it gives
    way to the settings' ``access_url``. A Windows path (``C:/data/x.csv``)
    parses as a one-letter scheme, and is local too.
    """
    if not uri:
        return None
    scheme = urlsplit(uri).scheme
    if not scheme or scheme == "file" or len(scheme) == 1:
        return None
    return uri


def _write_distributions(
    writer: _Writer, dataset: URIRef, iri: str, study: Study, settings: DatasetSettings
) -> tuple[int, tuple[str, ...], tuple[str, ...]]:
    """Write a distribution per data file that has an access URL.

    Returns:
        How many were written, the files left out, and the recommended
        distribution properties missing from at least one written.
    """
    from rdflib import Literal

    count = 0
    skipped: list[str] = []
    missing: set[str] = set()
    fallback = settings.access_url or settings.landing_page
    segments: set[str] = set()
    for index, file in enumerate(study.files, start=1):
        own = _web_address(file.uri)
        access = own or fallback
        label = file.name or (file.titles[0].value if file.titles else file.identity)
        if access is None:
            skipped.append(label)
            continue
        if settings.iri_base is not None or settings.iri is not None:
            # Two files of the same name, in different folders, must not
            # share an IRI, which would merge them into one distribution.
            # The first keeps the name; a later one adds its position.
            segment = file.name or str(index)
            while segment in segments:
                segment = f"{segment}-{index}"
            segments.add(segment)
            node = writer.iri(f"{iri}/distribution/{_segment(segment)}")
        else:
            node = writer.iri(file.identity)
        writer.a(node, DCAT + "Distribution")
        writer.add(dataset, DCAT + "distribution", node)
        writer.add(node, DCAT + "accessURL", writer.iri(access))
        if own and urlsplit(own).scheme in ("http", "https", "ftp"):
            writer.add(node, DCAT + "downloadURL", writer.iri(own))
        writer.text(node, DCTERMS + "title", file.titles or [Text(label)])
        kind = _file_type(file.name or file.uri)
        if kind is not None:
            code, media = kind
            fmt = writer.typed(f"{EU_AUTHORITY}file-type/{code}", DCTERMS + "MediaTypeOrExtent")
            writer.add(node, DCTERMS + "format", fmt)
            writer.add(
                node,
                DCAT + "mediaType",
                writer.typed(IANA_MEDIA_TYPES + media, DCTERMS + "MediaType"),
            )
        else:
            missing.add("format")
        if settings.license:
            writer.add(node, DCTERMS + "license", writer.license(settings.license))
        else:
            missing.add("licence")
        if settings.availability is not None:
            concept = writer.concept(
                settings.availability.iri, _lang_texts(settings.availability.label)
            )
            writer.add(node, DCATAP + "availability", concept)
        else:
            missing.add("availability")
        if study.rights:
            statement = writer.blank("rights", *(t.value for t in study.rights))
            writer.a(statement, DCTERMS + "RightsStatement")
            for text in study.rights:
                writer.add(statement, RDFS_LABEL, Literal(text.value, lang=text.lang or None))
            writer.add(node, DCTERMS + "rights", statement)
        count += 1
    return count, tuple(skipped), tuple(sorted(missing))


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


def build_catalogue(
    sources: Sequence[str | Path],
    settings: RecordSettings,
    *,
    flavor: str | None = None,
    chunk_size: int = 200,
    huge_tree: bool = False,
    memory_limit: int = 256 * 2**20,
    engine: ir.Engine = "auto",
) -> Record:
    """Read DDI files and write one DCAT-AP catalogue of their studies.

    Args:
        sources: DDI Codebook, DDI-L FragmentInstance or DDI-CDI files. Each
            file's datasets are named after the file, without its extension.
        settings: The catalogue, dataset defaults and overrides
            (:func:`load_settings`).
        flavor: Force a DDI flavor instead of sniffing each file.
        chunk_size: Nodes per streamed chunk.
        huge_tree: Lift libxml2's size limits, for files you trust.
        memory_limit: The bytes each parse may use for sorting.
        engine: Which code reads the files (see :func:`ddigraph.ir.parse`).

    Returns:
        Record: The graph, and a report for each dataset.

    Raises:
        ValueError: If a file is not readable or cannot be read as DDI, or two
            datasets share a name or an IRI.
        ImportError: If ``rdflib`` is not installed.
    """
    studies: list[Study] = []
    for source in sources:
        validate_readable_xml_path(source)
        dataset_id = normalize_dataset_id(default_dataset_id(source))
        chunks = ir.parse(
            source,
            flavor=flavor,
            dataset_id=dataset_id,
            chunk_size=chunk_size,
            huge_tree=huge_tree,
            memory_limit=memory_limit,
            engine=engine,
        )
        studies.extend(read_studies(chunks, source=str(source), dataset_id=dataset_id))
    return build_record(studies, settings)


def shapes_paths() -> tuple[Path, Path]:
    """Return the bundled DCAT-AP shapes: ``shapes.ttl`` and ``range.ttl``.

    Raises:
        FileNotFoundError: If they are not bundled.
    """
    from ddigraph.resources import schema_bundle_root

    folder = schema_bundle_root() / "dcat-ap"
    paths = (folder / "shapes.ttl", folder / "range.ttl")
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(f"The DCAT-AP shapes are not bundled: {path} is missing")
    return paths


def validate_record(graph: Graph, *, max_issues: int = 0) -> ShapesResult:
    """Check a record against the DCAT-AP 3.0.1 shapes, cardinality and range.

    Args:
        graph: The record, such as :attr:`Record.graph`.
        max_issues: Keep at most this many results. ``0`` keeps all of them.

    Returns:
        ShapesResult: Whether it conforms, and each result, sorted. Its
        ``flavor`` is ``"dcat-ap"``.

    Raises:
        ImportError: If the ``[shacl]`` extra is not installed.
    """
    try:
        import pyshacl  # it imports rdflib
        from rdflib import Graph
    except ImportError as exc:
        raise ImportError(
            "Validating a DCAT-AP record needs rdflib and pyshacl, which are optional. "
            'Install them with: pip install "ddigraph[shacl]"'
        ) from exc

    from ddigraph.validation import ShapesResult, _shape_violations

    shapes = Graph()
    for path in shapes_paths():
        shapes.parse(path, format="turtle")
    conforms, report, _text = pyshacl.validate(graph, shacl_graph=shapes)
    issues = sorted(
        _shape_violations(report),
        key=lambda issue: (issue.focus_node, issue.path or "", issue.constraint),
    )
    total = len(issues)
    if max_issues:
        issues = issues[:max_issues]
    return ShapesResult(
        valid=bool(conforms), flavor="dcat-ap", triples=len(graph), total=total, issues=issues
    )


__all__ = [
    "DATA_THEMES",
    "DCAT_AP_VERSION",
    "FILE_TYPES",
    "LANGUAGES",
    "PREFIXES",
    "PUBLISHER_TYPES",
    "AgentSettings",
    "CatalogueSettings",
    "ConceptSettings",
    "ContactSettings",
    "DataFile",
    "DatasetReport",
    "DatasetSettings",
    "LangText",
    "Record",
    "RecordSettings",
    "Study",
    "build_catalogue",
    "build_record",
    "load_settings",
    "read_studies",
    "shapes_paths",
    "validate_record",
]
