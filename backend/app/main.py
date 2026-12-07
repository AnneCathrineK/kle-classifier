import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints

from app.kle.subject_index import INFO_FILE
from app.retrieval import DEFAULT_INDEX_DIR, Retriever

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the embedding model and subject index once, when the server starts."""
    app.state.retriever = None
    if (DEFAULT_INDEX_DIR / INFO_FILE).exists():
        app.state.retriever = Retriever.from_index(DEFAULT_INDEX_DIR)
        # The model's first call is slow (~1 s); pay that here, not on the first request.
        app.state.retriever.search("opvarmning", k=1)
    else:
        logger.warning(
            "No subject index in %s; /api/suggest is unavailable. "
            "Run `python -m scripts.build_index`.",
            DEFAULT_INDEX_DIR,
        )
    yield


app = FastAPI(lifespan=lifespan)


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


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/hello")
def hello():
    return {"message": "Hello, world!"}


@app.post("/api/suggest")
def suggest(body: SuggestRequest, request: Request) -> SuggestResponse:
    retriever: Retriever | None = getattr(request.app.state, "retriever", None)
    if retriever is None:
        raise HTTPException(
            status_code=503,
            detail="Subject index not loaded. Run `python -m scripts.build_index`.",
        )
    results = retriever.search(body.text, body.k)
    return SuggestResponse(suggestions=[SuggestionOut(**vars(s)) for s in results])
