from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import Field

from app.api.deps import ActionsDep, LLMDep, LLMSettingsDep, RetrieverDep
from app.api.schemas import ClassificationOut, ResponseModel, SuggestionOut
from app.services.documents import UnreadableFile, UnsupportedFile, extract_text
from app.services.documents import classify_document as run_classify_document

router = APIRouter(prefix="/api", tags=["documents"])

MAX_BYTES = 10 * 1024 * 1024


class DocumentSuggestionOut(SuggestionOut):
    """A search result for a document, with how often it was found."""

    hits: int = Field(
        description="Chunks of the document in which this emne was a top result."
    )


class DocumentResponse(ResponseModel):
    """Top emner for an uploaded document."""

    filename: str
    characters: int = Field(description="Length of the extracted text.")
    chunks: int = Field(description="Number of chunks the text was searched in.")
    truncated: bool = Field(
        description="True if only the start of the document was used."
    )
    suggestions: list[DocumentSuggestionOut] = Field(
        description="Search ranking, best first."
    )
    classification: ClassificationOut | None = Field(
        description="The LLM's choice (its alternatives are `suggestions`); "
        "null when the LLM step is off."
    )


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
    return DocumentResponse(
        filename=filename,
        characters=result.characters,
        chunks=result.chunks,
        truncated=result.truncated,
        suggestions=result.suggestions,
        classification=result.classification,
    )
