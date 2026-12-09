from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.api.deps import ActionsDep, LLMDep, LLMSettingsDep, RetrieverDep
from app.api.suggest import SuggestionOut
from app.documents import UnreadableFile, UnsupportedFile, extract_text
from app.documents import classify_document as run_classify_document

router = APIRouter(prefix="/api", tags=["documents"])

MAX_BYTES = 10 * 1024 * 1024


class DocumentSuggestionOut(SuggestionOut):
    hits: int  # chunks of the document in which this emne was a top result


class DocumentClassificationOut(BaseModel):
    """The LLM's choice for the document; alternatives are in `suggestions`."""

    code: str
    title: str
    action: str | None
    confidence: Literal["high", "medium", "low"]
    reason: str
    source: Literal["llm", "search"]  # "search": the LLM gave no answer


class DocumentResponse(BaseModel):
    filename: str
    characters: int
    chunks: int
    truncated: bool  # true if only the start of the document was used
    suggestions: list[DocumentSuggestionOut]  # search ranking, best first
    classification: DocumentClassificationOut | None  # null when the LLM step is off


@router.post("/classify-document")
def classify_document(
    file: Annotated[UploadFile, File()],
    retriever: RetrieverDep,
    llm: LLMDep,
    settings: LLMSettingsDep,
    actions: ActionsDep,
    k: Annotated[int, Form(ge=1, le=20)] = 5,
) -> DocumentResponse:
    filename = file.filename or ""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Filen er for stor (højst 10 MB).")
    try:
        text = extract_text(filename, data)
    except UnsupportedFile:
        raise HTTPException(
            415, "Filtypen understøttes ikke. Brug PDF, DOCX eller TXT."
        )
    except UnreadableFile:
        raise HTTPException(422, "Filen kunne ikke læses.")
    if not text.strip():
        raise HTTPException(
            422, "Der blev ikke fundet tekst i filen (fx en scannet PDF)."
        )

    result = run_classify_document(
        text,
        retriever,
        k,
        llm=llm,
        actions=actions,
        timeout=settings.timeout,
        llm_candidates=settings.candidates,
    )
    choice = result.classification
    return DocumentResponse(
        filename=filename,
        characters=result.characters,
        chunks=result.chunks,
        truncated=result.truncated,
        suggestions=[DocumentSuggestionOut(**vars(s)) for s in result.suggestions],
        classification=DocumentClassificationOut(
            **choice.model_dump(exclude={"alternatives"})
        )
        if choice
        else None,
    )
