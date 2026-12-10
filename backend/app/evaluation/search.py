"""The app's embedding search as a suggester.

    python -m scripts.evaluate --suggester app.evaluation.search:suggest

Needs data/index/ (run `python -m scripts.build_index` first).
"""

from functools import cache

from app.core.config import INDEX_DIR
from app.services.retrieval import Retriever


@cache
def _retriever() -> Retriever:
    return Retriever.from_index(INDEX_DIR)


def suggest(text: str, k: int) -> list[str]:
    return [s.code for s in _retriever().search(text, k)]
