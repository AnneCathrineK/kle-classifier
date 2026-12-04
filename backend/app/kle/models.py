from dataclasses import dataclass, field
from typing import Literal

Level = Literal["hovedgruppe", "gruppe", "emne"]


@dataclass(frozen=True)
class FacetKeyword:
    """A keyword that points to an emne combined with a handlingsfacet, e.g. G01."""

    text: str
    facet: str


@dataclass(frozen=True)
class KleEntry:
    """One code in the KLE emneplan: a hovedgruppe (00), gruppe (00.01) or emne (00.01.00)."""

    code: str
    title: str
    level: Level
    parent_code: str | None
    keywords: list[str] = field(default_factory=list)
    guidance: str = ""
    facet_keywords: list[FacetKeyword] = field(default_factory=list)


@dataclass(frozen=True)
class Handlingsfacet:
    """An action facet, e.g. G01, grouped under a category such as G."""

    code: str
    title: str
    category: str
    category_title: str
    keywords: list[str] = field(default_factory=list)
    guidance: str = ""
