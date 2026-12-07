from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.api.deps import RetrieverDep

router = APIRouter(prefix="/api", tags=["suggest"])


class SuggestRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    k: int = Field(default=5, ge=1, le=20)


class SuggestionOut(BaseModel):
    code: str
    main_group: str
    group: str
    title: str
    score: float


class SuggestResponse(BaseModel):
    suggestions: list[SuggestionOut]


@router.post("/suggest")
def suggest(body: SuggestRequest, retriever: RetrieverDep) -> SuggestResponse:
    results = retriever.search(body.text, body.k)
    return SuggestResponse(suggestions=[SuggestionOut(**vars(s)) for s in results])
