from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.api.deps import CatalogDep

router = APIRouter(prefix="/api", tags=["subjects"])


class CrumbOut(BaseModel):
    code: str
    title: str


class SubjectOut(BaseModel):
    code: str
    title: str
    breadcrumb: list[CrumbOut]
    description: str


@router.get("/subjects/{code}")
def subject(code: str, catalog: CatalogDep) -> SubjectOut:
    detail = catalog.get(code)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Ukendt KLE-kode: {code}")
    return SubjectOut(
        code=detail.code,
        title=detail.title,
        breadcrumb=[CrumbOut(code=c.code, title=c.title) for c in detail.breadcrumb],
        description=detail.description,
    )
