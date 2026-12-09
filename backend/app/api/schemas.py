"""The response model base class, and the response models used by more than one router.

Models used by a single endpoint stay in that endpoint's router file.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ResponseModel(BaseModel):
    """Base for every response model.

    from_attributes lets a response be built straight from the app's own objects
    (dataclasses such as Suggestion, or models such as Classification), nested lists
    included: `SubjectOut.model_validate(detail)`. Fields the response doesn't declare
    are left out.
    """

    model_config = ConfigDict(from_attributes=True)


class SuggestionOut(ResponseModel):
    """One search result: an emne with its hovedgruppe and gruppe titles."""

    code: str
    main_group: str
    group: str
    title: str
    score: float


class ClassificationOut(ResponseModel):
    """The chosen emne and handlingsfacet, by the LLM or (fallback) the search."""

    code: str
    title: str
    action: str | None
    confidence: Literal["high", "medium", "low"]
    reason: str
    source: Literal["llm", "search"]  # "search": the LLM gave no answer
