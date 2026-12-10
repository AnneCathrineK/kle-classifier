from fastapi import APIRouter, HTTPException
from pydantic import Field

from app.api.deps import CatalogDep
from app.api.schemas import ResponseModel

router = APIRouter(prefix="/api", tags=["subjects"])


class HierarchyLevelOut(ResponseModel):
    """One level of the hierarchy."""

    code: str
    title: str


class SubjectOut(ResponseModel):
    """One KLE code (any level) with its place in the hierarchy."""

    code: str
    title: str
    hierarchy: list[HierarchyLevelOut] = Field(
        description="Hovedgruppe first, the code itself last."
    )
    description: str = Field(
        description="KL's guidance; plain text with line breaks, may be empty."
    )


@router.get("/subjects/{code}")
def subject(code: str, catalog: CatalogDep) -> SubjectOut:
    detail = catalog.get(code)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Ukendt KLE-kode: {code}")
    return SubjectOut.model_validate(detail)
