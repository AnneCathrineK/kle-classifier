import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import subjects, suggest
from app.kle.catalog import DEFAULT_EMNEPLAN, SubjectCatalog
from app.kle.subject_index import INFO_FILE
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
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(suggest.router)
app.include_router(subjects.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
