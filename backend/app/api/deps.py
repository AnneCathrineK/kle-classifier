"""Shared endpoint dependencies: the data loaded at startup (see lifespan in app/main.py).

Endpoints declare e.g. `retriever: RetrieverDep`; when the data isn't loaded they answer
503 with a hint on how to build it. Tests swap in fakes via app.dependency_overrides.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.core.config import LLMSettings
from app.kle.catalog import SubjectCatalog
from app.kle.models import Handlingsfacet
from app.services.llm import LLMClient
from app.services.retrieval import Retriever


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


def get_llm(request: Request) -> LLMClient | None:
    """None when LLM_ENABLED is off; /api/classify then falls back to search."""
    return getattr(request.app.state, "llm", None)


def get_llm_settings(request: Request) -> LLMSettings:
    return getattr(request.app.state, "llm_settings", None) or LLMSettings()


def get_actions(request: Request) -> list[Handlingsfacet]:
    """The handlingsfacetter, or an empty list if the KLE data isn't built."""
    return getattr(request.app.state, "actions", None) or []


RetrieverDep = Annotated[Retriever, Depends(get_retriever)]
CatalogDep = Annotated[SubjectCatalog, Depends(get_catalog)]
LLMDep = Annotated[LLMClient | None, Depends(get_llm)]
LLMSettingsDep = Annotated[LLMSettings, Depends(get_llm_settings)]
ActionsDep = Annotated[list[Handlingsfacet], Depends(get_actions)]
