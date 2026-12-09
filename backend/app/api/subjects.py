from fastapi import APIRouter, HTTPException

from app.api.deps import CatalogDep
from app.api.schemas import ResponseModel

router = APIRouter(prefix="/api", tags=["subjects"])


class CrumbOut(ResponseModel):
    code: str
    title: str


class SubjectOut(ResponseModel):
    code: str
    title: str
    breadcrumb: list[CrumbOut]
    description: str


@router.get("/subjects/{code}")
def subject(code: str, catalog: CatalogDep) -> SubjectOut:
    detail = catalog.get(code)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Ukendt KLE-kode: {code}")
    return SubjectOut.model_validate(detail)
