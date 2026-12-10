"""The response model base class, and the response models used by more than one router.

Models used by a single endpoint stay in that endpoint's router file. Class docstrings and
Field descriptions go into the OpenAPI document, and from there into the frontend's
generated types (`npm run generate-api`), so write them for the frontend reader.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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

    code: str = Field(description='Emne code, e.g. "02.34.02".')
    main_group: str = Field(description='Hovedgruppe title, e.g. "Byggeri".')
    group: str = Field(description="Gruppe title.")
    title: str = Field(description='Emne title, e.g. "Byggetilladelse".')
    score: float = Field(description="Cosine similarity; higher is better.")


class ClassificationOut(ResponseModel):
    """The chosen emne and handlingsfacet, by the LLM or (fallback) the search."""

    code: str
    main_group: str = Field(description='Hovedgruppe title, e.g. "Byggeri".')
    group: str = Field(description="Gruppe title.")
    title: str
    action: str | None = Field(description='Handlingsfacet code, e.g. "G01".')
    action_title: str | None = Field(
        description='Handlingsfacet title, e.g. "Generelle sager"; null with action.'
    )
    confidence: Literal["high", "medium", "low"]
    reason: str = Field(description="Short explanation in Danish.")
    source: Literal["llm", "search"] = Field(
        description='"search": the LLM gave no answer; this is the top search result.'
    )
