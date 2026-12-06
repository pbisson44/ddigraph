"""DCAT-AP records of DDI studies (``ddigraph.rdf.dcat_ap`` and ``ddigraph dcat-ap``).

The records are checked against the SHACL shapes SEMIC publishes with DCAT-AP
3.0.1, which ddigraph bundles: a record either conforms to the official
profile or says why not.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import orjson
import pytest

from ddigraph import cli, ir
from ddigraph.ir.model import Text
from ddigraph.rdf import dcat_ap
from ddigraph.rdf.dcat_ap import (
    DatasetSettings,
    RecordSettings,
    Study,
    build_catalogue,
    build_record,
    load_settings,
    read_studies,
    validate_record,
)

pytest.importorskip("rdflib")
pytest.importorskip("pyshacl")

from rdflib import Literal, Namespace, URIRef

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SAMPLES = FIXTURES / "dcat_ap"
SETTINGS = SAMPLES / "catalogue.toml"
CODEBOOK = FIXTURES / "lfs_codebook.xml"
LIFECYCLE = SAMPLES / "study_unit.xml"
CDI = SAMPLES / "cdi_dataset.xml"

DCAT = Namespace(dcat_ap.DCAT)
DCT = Namespace(dcat_ap.DCTERMS)
FOAF = Namespace(dcat_ap.FOAF)
SKOS = Namespace(dcat_ap.SKOS)
EU = dcat_ap.EU_AUTHORITY
BASE = "https://data.example.org/dataset/"


def _studies(path: Path) -> list[Study]:
    name = path.stem
    return read_studies(ir.parse(path, dataset_id=name), source=str(path), dataset_id=name)


def _settings(**dataset: object) -> RecordSettings:
    """The fixture's settings, with the given dataset defaults replaced."""
    base = load_settings(SETTINGS)
    return base.model_copy(update={"dataset": base.dataset.model_copy(update=dataset)})


# -- reading the DDI ---------------------------------------------------------


def test_a_codebook_file_gives_its_study_with_creators_coverage_and_files() -> None:
    (study,) = _studies(CODEBOOK)

    assert study.name == "lfs_codebook"
    assert study.flavor == "codebook"
    assert study.titles == (Text("Labour Force Survey, third quarter 2025"),)
    assert study.descriptions[0].value.startswith("A quarterly household survey")
    assert study.creators == ("National Statistics Office",)
    assert study.places == (Text("National"),)
    assert [(f.name, f.uri) for f in study.files] == [("lfs_2025q3.csv", None)]


def test_a_study_unit_gives_every_language_its_urn_and_its_physical_instances() -> None:
    (study,) = _studies(LIFECYCLE)

    assert study.urn == "urn:ddi:example.nso:hss-2025:1"
    assert study.titles == (
        Text("Household Spending Survey, 2025", "en"),
        Text("Enquête sur les dépenses des ménages, 2025", "fr"),
    )
    assert {text.lang for text in study.descriptions} == {"en", "fr"}
    assert [file.titles for file in study.files] == [(Text("Public use microdata file", "en"),)]


def test_a_cdi_data_set_is_a_dataset_even_without_a_description() -> None:
    (study,) = _studies(CDI)

    assert study.flavor == "cdi"
    assert study.titles == (Text("Labour Force Survey microdata, 2025"),)
    assert study.descriptions == ()
    assert study.files == ()


def test_a_file_without_a_study_gives_one_dataset_named_after_it() -> None:
    path = FIXTURES / "lfs_lifecycle.xml"

    (study,) = _studies(path)

    assert study.name == "lfs_lifecycle"
    assert study.titles == ()


def test_an_empty_stream_gives_no_dataset() -> None:
    assert read_studies([], source="none.xml", dataset_id="none") == []


# -- the record ----------------------------------------------------------------


def test_the_three_flavors_make_one_catalogue_that_conforms_to_dcat_ap() -> None:
    record = build_catalogue([CODEBOOK, LIFECYCLE, CDI], load_settings(SETTINGS))

    result = validate_record(record.graph)

    assert result.valid, [str(issue) for issue in result.issues]
    assert result.flavor == "dcat-ap"
    catalogue = URIRef("https://data.example.org/catalogue")
    datasets = set(record.graph.objects(catalogue, DCAT.dataset))
    assert datasets == {
        URIRef(BASE + name) for name in ("lfs_codebook", "study_unit", "cdi_dataset")
    }
    assert [report.missing_mandatory for report in record.datasets] == [(), (), ()]


def test_a_dataset_takes_the_ddi_and_then_the_settings() -> None:
    record = build_catalogue([CODEBOOK], load_settings(SETTINGS))
    graph = record.graph
    dataset = URIRef(BASE + "lfs_codebook")

    assert graph.value(dataset, DCT.title) == Literal("Labour Force Survey, third quarter 2025")
    assert set(graph.objects(dataset, DCAT.keyword)) == {
        Literal(word, lang="en") for word in ("labour force", "employment", "unemployment")
    }
    assert set(graph.objects(dataset, DCAT.theme)) == {
        URIRef(f"{EU}data-theme/SOCI"),
        URIRef(f"{EU}data-theme/ECON"),
    }
    assert graph.value(dataset, DCT.accrualPeriodicity) == URIRef(f"{EU}frequency/QUARTERLY")
    period = graph.value(dataset, DCT.temporal)
    assert str(graph.value(period, DCAT.startDate)) == "2025-07-01"
    creator = graph.value(dataset, DCT.creator)
    assert graph.value(creator, FOAF.name) == Literal("National Statistics Office")
    place = graph.value(dataset, DCT.spatial)
    assert graph.value(place, SKOS.prefLabel) == Literal("National")
    (report,) = record.datasets
    assert report.missing == ()


def test_each_data_file_is_a_distribution_with_its_format_and_licence() -> None:
    record = build_catalogue([CODEBOOK], load_settings(SETTINGS))
    graph = record.graph

    distribution = URIRef(BASE + "lfs_codebook/distribution/lfs_2025q3.csv")
    assert (URIRef(BASE + "lfs_codebook"), DCAT.distribution, distribution) in graph
    assert graph.value(distribution, DCAT.accessURL) == URIRef("https://data.example.org/microdata")
    assert graph.value(distribution, DCAT.downloadURL) is None
    assert graph.value(distribution, DCT["format"]) == URIRef(f"{EU}file-type/CSV")
    assert graph.value(distribution, DCAT.mediaType) == URIRef(
        dcat_ap.IANA_MEDIA_TYPES + "text/csv"
    )
    assert graph.value(distribution, DCT.license) == URIRef(f"{EU}licence/CC_BY_4_0")


def test_a_file_with_a_web_address_is_downloaded_from_it() -> None:
    record = build_catalogue([FIXTURES / "codebook_sample.xml"], load_settings(SETTINGS))
    distribution = next(record.graph.subjects(DCAT.accessURL, None))

    assert record.graph.value(distribution, DCAT.downloadURL) == URIRef(
        "https://example.com/data.csv"
    )
    rights = record.graph.value(distribution, DCT.rights)
    assert "Public use file" in {str(label) for label in record.graph.objects(rights, None)}


def _with_files(*files: tuple[str | None, str | None]) -> Study:
    """The Codebook fixture's study, with these (name, uri) data files."""
    (study,) = _studies(CODEBOOK)
    data = tuple(
        dcat_ap.DataFile(identity=f"urn:test:file:{n}", name=name, uri=uri, titles=())
        for n, (name, uri) in enumerate(files, start=1)
    )
    return dataclasses.replace(study, files=data)


def test_files_of_the_same_name_stay_separate_distributions() -> None:
    study = _with_files(
        ("survey.csv", "https://data.example.org/2024/survey.csv"),
        ("survey.csv", "https://data.example.org/2025/survey.csv"),
    )

    record = build_record([study], load_settings(SETTINGS))

    dataset = URIRef(BASE + "lfs_codebook")
    nodes = sorted(record.graph.objects(dataset, DCAT.distribution), key=str)
    assert nodes == [
        URIRef(BASE + "lfs_codebook/distribution/survey.csv"),
        URIRef(BASE + "lfs_codebook/distribution/survey.csv-2"),
    ]
    assert [len(list(record.graph.objects(node, DCAT.accessURL))) for node in nodes] == [1, 1]
    assert record.datasets[0].distributions == 2


@pytest.mark.parametrize("local", ["file:///srv/data/lfs.csv", "C:\\data\\lfs.csv"])
def test_a_local_file_path_gives_way_to_the_settings_access_url(local: str) -> None:
    record = build_record([_with_files(("lfs.csv", local))], load_settings(SETTINGS))

    (distribution,) = record.graph.subjects(DCAT.accessURL, None)
    assert record.graph.value(distribution, DCAT.accessURL) == URIRef(
        "https://data.example.org/microdata"
    )
    assert record.graph.value(distribution, DCAT.downloadURL) is None


def test_a_file_with_no_access_url_is_left_out_and_reported() -> None:
    settings = _settings(access_url=None, landing_page=None)

    record = build_catalogue([CODEBOOK], settings)

    (report,) = record.datasets
    assert report.distributions == 0
    assert report.skipped_files == ("lfs_2025q3.csv",)
    assert "distribution" in report.missing


def test_a_missing_description_is_reported_and_breaks_conformance() -> None:
    settings = load_settings(SETTINGS)
    settings = settings.model_copy(update={"datasets": {}})

    record = build_catalogue([CDI], settings)
    result = validate_record(record.graph)

    assert record.datasets[0].missing_mandatory == ("description",)
    assert not result.valid
    assert [issue.path for issue in result.issues] == [str(DCT.description)]


def test_an_override_beats_the_ddi_but_a_default_does_not() -> None:
    base = load_settings(SETTINGS)
    override = DatasetSettings(title="Overridden title")
    by_default = _settings(title="Default title")
    overridden = base.model_copy(update={"datasets": {"lfs_codebook": override}})

    default_title = build_catalogue([CODEBOOK], by_default).datasets[0].title
    override_title = build_catalogue([CODEBOOK], overridden).datasets[0].title

    assert default_title == "Labour Force Survey, third quarter 2025"
    assert override_title == "Overridden title"


def test_without_an_iri_base_a_dataset_is_named_by_its_ddi_urn() -> None:
    record = build_catalogue([LIFECYCLE], _settings(iri_base=None))

    assert record.datasets[0].iri == "urn:ddi:example.nso:hss-2025:1"
    assert validate_record(record.graph).valid


def test_codes_become_eu_vocabulary_iris_typed_for_the_range_shapes() -> None:
    graph = build_catalogue([CODEBOOK], load_settings(SETTINGS)).graph
    rdf_type = URIRef(dcat_ap.RDF_TYPE)

    assert (URIRef(f"{EU}language/ENG"), rdf_type, DCT.LinguisticSystem) in graph
    assert (URIRef(f"{EU}access-right/PUBLIC"), rdf_type, DCT.RightsStatement) in graph
    assert (URIRef(f"{EU}licence/CC_BY_4_0"), rdf_type, DCT.LicenseDocument) in graph
    theme = URIRef(f"{EU}data-theme/SOCI")
    assert graph.value(theme, SKOS.prefLabel) == Literal("Population and society", lang="en")
    publisher_type = URIRef(dcat_ap.ADMS_PUBLISHER_TYPE + "NationalAuthority")
    assert graph.value(publisher_type, SKOS.prefLabel) == Literal("National authority", lang="en")


def test_a_record_is_the_same_every_time() -> None:
    first = build_catalogue([CODEBOOK, LIFECYCLE], load_settings(SETTINGS)).graph
    second = build_catalogue([CODEBOOK, LIFECYCLE], load_settings(SETTINGS)).graph

    assert set(first) == set(second)


def test_two_datasets_of_one_name_are_refused() -> None:
    (study,) = _studies(CODEBOOK)

    with pytest.raises(ValueError, match="same name: lfs_codebook"):
        build_record([study, study], load_settings(SETTINGS))


def test_settings_for_no_dataset_are_reported() -> None:
    record = build_catalogue([CODEBOOK], load_settings(SETTINGS))

    assert record.unmatched == ("cdi_dataset",)


# -- the settings ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("toml", "message"),
    [
        ("[catalogue]\niri = 'https://x.org/c'\n", "catalogue.title: Field required"),
        ("[catalogue]\nnope = 1\n", "catalogue.nope: Extra inputs are not permitted"),
        ("[dataset]\nthemes = ['NOPE']\n", "unknown data theme 'NOPE'"),
        ("[dataset]\nlanding_page = 'example.org'\n", "not an absolute IRI"),
        ("[dataset]\nlanguage = ['english']\n", "unknown language 'english'"),
        ("[dataset.contact_point]\nname = 'x'\nemail = 'nobody'\n", "not an e-mail address"),
        ("[catalogue\n", "not valid TOML"),
    ],
)
def test_bad_settings_are_refused_with_the_field_named(
    tmp_path: Path, toml: str, message: str
) -> None:
    path = tmp_path / "bad.toml"
    path.write_text(toml, encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        load_settings(path)


def test_a_language_is_an_iso_code_an_eu_code_or_an_iri() -> None:
    settings = DatasetSettings(language=["fr", "IKU", "http://example.org/lang/x"])

    assert settings.language == ["fr", "IKU", "http://example.org/lang/x"]


# -- the command -----------------------------------------------------------------


def test_the_command_writes_the_record_and_reports_each_dataset(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "record.ttl"

    cli.main(["dcat-ap", str(CODEBOOK), str(CDI), "-c", str(SETTINGS), "-o", str(output)])

    printed = capsys.readouterr().out
    assert output.read_text(encoding="utf-8").startswith("@prefix")
    assert "lfs_codebook: Labour Force Survey, third quarter 2025" in printed
    assert "cdi_dataset" in printed


def test_the_command_exits_1_when_validate_finds_the_record_does_not_conform(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = tmp_path / "catalogue.toml"
    text = SETTINGS.read_text(encoding="utf-8")
    settings.write_text(text.split("[datasets.cdi_dataset]")[0], encoding="utf-8")
    output = tmp_path / "record.jsonld"

    with pytest.raises(SystemExit) as stopped:
        cli.main(
            [
                *("dcat-ap", str(CDI), "-c", str(settings), "-o", str(output)),
                *("--validate", "--format", "jsonld", "--json"),
            ]
        )

    assert stopped.value.code == 1
    payload = orjson.loads(capsys.readouterr().out)
    assert payload["valid"] is False
    assert payload["datasets"][0]["missing_mandatory"] == ["description"]
    assert output.is_file()


def test_the_command_says_conforms_when_it_does(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "record.ttl"

    cli.main(["dcat-ap", str(CODEBOOK), "-c", str(SETTINGS), "-o", str(output), "--validate"])

    assert "Conforms to DCAT-AP 3.0.1" in capsys.readouterr().out


def test_the_command_refuses_bad_settings(tmp_path: Path) -> None:
    settings = tmp_path / "catalogue.toml"
    settings.write_text("[catalogue]\n", encoding="utf-8")

    with pytest.raises(SystemExit, match=r"catalogue\.iri: Field required"):
        cli.main(["dcat-ap", str(CODEBOOK), "-c", str(settings), "-o", str(tmp_path / "x.ttl")])


def test_the_bundled_shapes_are_found() -> None:
    shapes, ranges = dcat_ap.shapes_paths()

    assert shapes.name == "shapes.ttl"
    assert ranges.name == "range.ttl"
