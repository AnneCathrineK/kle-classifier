"""Parse the KLE XML files from api.kle-online.dk into flat lists of entries.

Reads local files only; downloading is done by scripts/build_kle.py.
"""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from app.kle.models import FacetKeyword, Handlingsfacet, KleEntry, Level

# Titles and keywords carry editorial notes in square brackets, e.g. "Byggetilladelse [=Emne]",
# "Jobrotation [udgår 2027]", "Dagpenge [jobcenter-fagsystemsag]". We drop them all.
# The closing bracket is optional because the source data has an "[=Emne" typo.
_TAG = re.compile(r"\s*\[[^\]]*\]?")


def parse_emneplan(path: Path) -> list[KleEntry]:
    """All hovedgrupper, grupper and emner, parents before their children."""
    root = ET.parse(path).getroot()
    entries: list[KleEntry] = []

    for hg in root.iterfind("Hovedgruppe"):
        hg_code = _text(hg, "HovedgruppeNr")
        entries.append(_entry(hg, "Hovedgruppe", "hovedgruppe", parent_code=None))

        for gruppe in hg.iterfind("Gruppe"):
            gruppe_code = _text(gruppe, "GruppeNr")
            entries.append(_entry(gruppe, "Gruppe", "gruppe", parent_code=hg_code))

            for emne in gruppe.iterfind("Emne"):
                entries.append(_entry(emne, "Emne", "emne", parent_code=gruppe_code))

    return entries


def parse_handlingsfacetter(path: Path) -> list[Handlingsfacet]:
    root = ET.parse(path).getroot()
    facets: list[Handlingsfacet] = []

    for kategori in root.iterfind("HandlingsfacetKategori"):
        category = _text(kategori, "HandlingsfacetKategoriNr")
        category_title = _text(kategori, "HandlingsfacetKategoriTitel")

        for facet in kategori.iterfind("Handlingsfacet"):
            title = _text(facet, "HandlingsfacetTitel")
            facets.append(
                Handlingsfacet(
                    code=_text(facet, "HandlingsfacetNr"),
                    title=title,
                    category=category,
                    category_title=category_title,
                    keywords=_keywords(facet, "HandlingsfacetStikord", title),
                    guidance=_guidance(facet, "HandlingsfacetVejledning"),
                )
            )

    return facets


def _entry(
    el: ET.Element, prefix: str, level: Level, parent_code: str | None
) -> KleEntry:
    """Build an entry from an element whose children are named <prefix>Nr, <prefix>Titel, ..."""
    title = _strip_tags(_text(el, f"{prefix}Titel"))
    return KleEntry(
        code=_text(el, f"{prefix}Nr"),
        title=title,
        level=level,
        parent_code=parent_code,
        keywords=_keywords(el, f"{prefix}Stikord", title),
        guidance=_guidance(el, f"{prefix}Vejledning"),
        facet_keywords=[
            FacetKeyword(text=_text(kw, "Tekst"), facet=_text(kw, "HandlingsfacetNr"))
            for kw in _ordered(el.findall("EmneOgHandlingsfacetStikord"))
        ],
    )


def _keywords(el: ET.Element, tag: str, title: str) -> list[str]:
    """Keywords in their official order, without tags, the title copy or duplicates."""
    seen = {title}
    keywords = []
    for kw in _ordered(el.findall(tag)):
        text = _strip_tags(_text(kw, "Tekst"))
        if text and text not in seen:
            seen.add(text)
            keywords.append(text)
    return keywords


def _strip_tags(text: str) -> str:
    return _TAG.sub("", text).strip()


def _ordered(elements: list[ET.Element]) -> list[ET.Element]:
    return sorted(elements, key=lambda kw: int(kw.findtext("Orden") or 0))


def _guidance(el: ET.Element, tag: str) -> str:
    """Guidance is HTML (<p>, <ul>, ...) inside the XML; flatten it to plain text lines."""
    node = el.find(f"{tag}/VejledningTekst")
    if node is None:
        return ""
    parts: list[str] = []
    _collect_text(node, parts)
    lines = (" ".join(line.split()) for line in "".join(parts).splitlines())
    return "\n".join(line for line in lines if line)


_BLOCK_TAGS = {"p", "li", "br", "ul", "ol", "div", "h1", "h2", "h3", "h4", "tr"}


def _collect_text(el: ET.Element, parts: list[str]) -> None:
    """Like itertext(), but block elements start on a new line so paragraphs don't run together."""
    if el.tag in _BLOCK_TAGS:
        parts.append("\n")
    if el.text:
        parts.append(el.text)
    for child in el:
        _collect_text(child, parts)
        if child.tail:
            parts.append(child.tail)


def _text(el: ET.Element, tag: str) -> str:
    return (el.findtext(tag) or "").strip()
