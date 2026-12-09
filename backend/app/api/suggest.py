from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.api.deps import RetrieverDep
from app.api.schemas import ResponseModel, SuggestionOut

router = APIRouter(prefix="/api", tags=["suggest"])


class SuggestRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    k: int = Field(default=5, ge=1, le=20)


class SuggestResponse(ResponseModel):
    """The k best emner for a text."""

    suggestions: list[SuggestionOut] = Field(description="Best first.")


@router.post("/suggest")
def suggest(body: SuggestRequest, retriever: RetrieverDep) -> SuggestResponse:
    results = retriever.search(body.text, body.k)
    return SuggestResponse(suggestions=results)
