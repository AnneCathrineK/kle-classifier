"""Response models used by more than one router.

Models used by a single endpoint stay in that endpoint's router file.
"""

from typing import Literal

from pydantic import BaseModel


class SuggestionOut(BaseModel):
    """One search result: an emne with its hovedgruppe and gruppe titles."""

    code: str
    main_group: str
    group: str
    title: str
    score: float


class ClassificationOut(BaseModel):
    """The chosen emne and handlingsfacet, by the LLM or (fallback) the search."""

    code: str
    title: str
    action: str | None
    confidence: Literal["high", "medium", "low"]
    reason: str
    source: Literal["llm", "search"]  # "search": the LLM gave no answer
