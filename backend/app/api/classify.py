from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.api.deps import ActionsDep, LLMDep, LLMSettingsDep, RetrieverDep
from app.api.schemas import ClassificationOut, SuggestionOut
from app.services.classify import classify as run_classify

router = APIRouter(prefix="/api", tags=["classify"])


class ClassifyRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    # Results returned: the choice plus k - 1 alternatives. The LLM sees more
    # candidates than this (LLM_CANDIDATES).
    k: int = Field(default=5, ge=1, le=20)


class ClassifyResponse(ClassificationOut):
    """The recommended emne for a text, with the other candidates."""

    alternatives: list[SuggestionOut] = Field(
        description="The other search results, best first."
    )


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
    return ClassifyResponse.model_validate(result)
