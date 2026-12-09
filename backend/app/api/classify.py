from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.api.deps import ActionsDep, LLMDep, LLMSettingsDep, RetrieverDep
from app.api.suggest import SuggestionOut
from app.classify import classify as run_classify

router = APIRouter(prefix="/api", tags=["classify"])


class ClassifyRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    # Results returned: the choice plus k - 1 alternatives. The LLM sees more
    # candidates than this (LLM_CANDIDATES).
    k: int = Field(default=5, ge=1, le=20)


class ClassifyResponse(BaseModel):
    code: str
    title: str
    action: str | None
    confidence: Literal["high", "medium", "low"]
    reason: str
    source: Literal["llm", "search"]
    alternatives: list[SuggestionOut]


@router.post("/classify")
def classify(
    body: ClassifyRequest,
    retriever: RetrieverDep,
    llm: LLMDep,
    settings: LLMSettingsDep,
    actions: ActionsDep,
) -> ClassifyResponse:
    result = run_classify(
        body.text,
        retriever,
        llm,
        actions,
        k=body.k,
        timeout=settings.timeout,
        llm_candidates=settings.candidates,
    )
    return ClassifyResponse(
        **result.model_dump(exclude={"alternatives"}),
        alternatives=[SuggestionOut(**vars(s)) for s in result.alternatives],
    )
