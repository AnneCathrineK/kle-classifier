"""Shared endpoint dependencies: the data loaded at startup (see lifespan in app/main.py).

Endpoints declare e.g. `retriever: RetrieverDep`; when the data isn't loaded they answer
503 with a hint on how to build it. Tests swap in fakes via app.dependency_overrides.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.kle.catalog import SubjectCatalog
from app.retrieval import Retriever


def get_retriever(request: Request) -> Retriever:
    retriever = getattr(request.app.state, "retriever", None)
    if retriever is None:
        raise HTTPException(
            status_code=503,
            detail="Subject index not loaded. Run `python -m scripts.build_index`.",
        )
    return retriever


def get_catalog(request: Request) -> SubjectCatalog:
    catalog = getattr(request.app.state, "catalog", None)
    if catalog is None:
        raise HTTPException(
            status_code=503,
            detail="KLE data not loaded. Run `python -m scripts.build_kle`.",
        )
    return catalog


RetrieverDep = Annotated[Retriever, Depends(get_retriever)]
CatalogDep = Annotated[SubjectCatalog, Depends(get_catalog)]
