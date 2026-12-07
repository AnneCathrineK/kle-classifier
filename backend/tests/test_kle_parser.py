from pathlib import Path

from app.kle.models import FacetKeyword
from app.kle.parser import parse_emneplan, parse_handlingsfacetter

FIXTURES = Path(__file__).parent / "fixtures"


def test_emneplan_levels_and_parents():
    entries = parse_emneplan(FIXTURES / "emneplan_sample.xml")

    assert [(e.code, e.level, e.parent_code) for e in entries] == [
        ("02", "hovedgruppe", None),
        ("02.34", "gruppe", "02"),
        ("02.34.00", "emne", "02.34"),
        ("02.34.09", "emne", "02.34"),
        ("02.34.02", "emne", "02.34"),
    ]


def test_bracket_tags_are_removed_from_titles_and_keywords():
    entries = {e.code: e for e in parse_emneplan(FIXTURES / "emneplan_sample.xml")}

    # "Byggeanmeldelse [udgår 2027]" and its keyword "Byggeanmeldelse [=Emne] [udgår 2027]"
    assert entries["02.34.09"].title == "Byggeanmeldelse"
    assert entries["02.34.09"].keywords == []


def test_emne_keywords_are_ordered_and_cleaned():
    entries = {e.code: e for e in parse_emneplan(FIXTURES / "emneplan_sample.xml")}
    emne = entries["02.34.02"]

    assert emne.title == "Byggetilladelse"
    # Sorted by <Orden>; the "[=Emne]" title copy and the duplicate are removed.
    assert emne.keywords == [
        "Ansøgning om byggetilladelse",
        "Sommerhuse, byggetilladelse",
    ]
    assert emne.facet_keywords == [
        FacetKeyword(text="Byggetilladelse, konkret", facet="G01")
    ]
    assert emne.guidance == "Emnet dækker sager om byggetilladelse."


def test_entry_without_guidance_or_extra_keywords():
    entries = {e.code: e for e in parse_emneplan(FIXTURES / "emneplan_sample.xml")}
    emne = entries["02.34.00"]

    assert emne.keywords == []
    assert emne.guidance == ""
    assert emne.facet_keywords == []


def test_guidance_html_becomes_plain_text_lines():
    hovedgruppe = parse_emneplan(FIXTURES / "emneplan_sample.xml")[0]

    assert hovedgruppe.guidance == (
        "Første afsnit.\nAndet afsnit med fed tekst.\nPunkt et\nPunkt to"
    )


def test_handlingsfacetter():
    [facet] = parse_handlingsfacetter(FIXTURES / "handlingsfacetter_sample.xml")

    assert facet.code == "G01"
    assert facet.category == "G"
    assert facet.category_title == "Generelle sager"
    assert facet.keywords == ["Konkrete sager"]
    assert facet.guidance == "Bruges til konkrete sager."
