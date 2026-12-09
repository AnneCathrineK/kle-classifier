import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import classify, documents, subjects, suggest
from app.kle.catalog import (
    DEFAULT_EMNEPLAN,
    DEFAULT_HANDLINGSFACETTER,
    SubjectCatalog,
    load_handlingsfacetter,
)
from app.kle.subject_index import INFO_FILE
from app.llm import LLMSettings, create_llm
from app.retrieval import DEFAULT_INDEX_DIR, Retriever

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the KLE data, embedding model and subject index once, when the server starts.

    Endpoints reach them through the dependencies in app/api/deps.py.
    """
    app.state.catalog = None
    if DEFAULT_EMNEPLAN.exists():
        app.state.catalog = SubjectCatalog.from_file(DEFAULT_EMNEPLAN)
    else:
        logger.warning(
            "No KLE data at %s; /api/subjects is unavailable. "
            "Run `python -m scripts.build_kle`.",
            DEFAULT_EMNEPLAN,
        )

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
    app.state.actions = []
    if DEFAULT_HANDLINGSFACETTER.exists():
        app.state.actions = load_handlingsfacetter(DEFAULT_HANDLINGSFACETTER)

    app.state.llm_settings = LLMSettings()
    app.state.llm = create_llm(app.state.llm_settings)
    if app.state.llm is None:
        logger.info("LLM_ENABLED is off; /api/classify returns the top search result.")
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(classify.router)
app.include_router(documents.router)
app.include_router(suggest.router)
app.include_router(subjects.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
