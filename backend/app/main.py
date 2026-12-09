import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import classify, documents, subjects, suggest
from app.core.config import (
    EMNEPLAN_FILE,
    HANDLINGSFACETTER_FILE,
    INDEX_DIR,
    AppSettings,
    LLMSettings,
)
from app.kle.catalog import SubjectCatalog, load_handlingsfacetter
from app.kle.subject_index import INFO_FILE, is_stale
from app.services.llm import create_llm
from app.services.retrieval import Retriever

# uvicorn configures only its own loggers; without a handler here, the app's info messages
# are dropped and its warnings are printed bare. Third-party loggers stay at WARNING.
logging.basicConfig(
    level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logging.getLogger("app").setLevel(AppSettings().log_level.upper())

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the KLE data, embedding model and subject index once, when the server starts.

    Endpoints reach them through the dependencies in app/api/deps.py.
    """
    app.state.catalog = None
    if EMNEPLAN_FILE.exists():
        app.state.catalog = SubjectCatalog.from_file(EMNEPLAN_FILE)
    else:
        logger.warning(
            "No KLE data at %s; /api/subjects is unavailable. "
            "Run `python -m scripts.build_kle`.",
            EMNEPLAN_FILE,
        )

    app.state.retriever = None
    if (INDEX_DIR / INFO_FILE).exists():
        if EMNEPLAN_FILE.exists() and is_stale(INDEX_DIR, EMNEPLAN_FILE):
            logger.warning(
                "The subject index was built from another version of %s, so suggestions "
                "may include removed codes or miss new ones. "
                "Run `python -m scripts.build_index`.",
                EMNEPLAN_FILE.name,
            )
        app.state.retriever = Retriever.from_index(INDEX_DIR)
        # The model's first call is slow (~1 s); pay that here, not on the first request.
        app.state.retriever.search("opvarmning", k=1)
    else:
        logger.warning(
            "No subject index in %s; /api/suggest is unavailable. "
            "Run `python -m scripts.build_index`.",
            INDEX_DIR,
        )
    app.state.actions = []
    if HANDLINGSFACETTER_FILE.exists():
        app.state.actions = load_handlingsfacetter(HANDLINGSFACETTER_FILE)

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
