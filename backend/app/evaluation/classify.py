"""The /api/classify pipeline (search, then the LLM's choice) as a suggester.

    python -m scripts.evaluate --suggester app.evaluation.classify:suggest

The first code is the LLM's choice, so top-1 accuracy measures the LLM; the rest are the
search order, so recall@k barely differs from app.evaluation.search. Uses the LLM_*
settings like the app (model, LLM_CANDIDATES, LLM_TIMEOUT).

Needs LLM_ENABLED=true and Hugging Face credits: every example is one LLM call, plus one
warm-up call. An example where the LLM gave no usable answer falls back to the search
order, as in the app; each one is reported on stderr, since it scores as search.
"""

import sys
from dataclasses import dataclass
from functools import cache

from app.core.config import HANDLINGSFACETTER_FILE, INDEX_DIR, LLMSettings
from app.kle.catalog import load_handlingsfacetter
from app.kle.models import Handlingsfacet
from app.services.classify import classify
from app.services.llm import LLMClient, create_llm
from app.services.retrieval import Retriever


@dataclass(frozen=True)
class Pipeline:
    retriever: Retriever
    llm: LLMClient
    actions: list[Handlingsfacet]
    settings: LLMSettings


@cache
def _pipeline() -> Pipeline:
    settings = LLMSettings()
    llm = create_llm(settings)
    if llm is None:
        # Every answer would be the search fallback: that is app.evaluation.search.
        raise SystemExit(
            "LLM_ENABLED is off, so this would only measure search. Set "
            "LLM_ENABLED=true (environment or backend/.env), or evaluate "
            "app.evaluation.search:suggest."
        )
    return Pipeline(
        retriever=Retriever.from_index(INDEX_DIR),
        llm=llm,
        actions=load_handlingsfacetter(HANDLINGSFACETTER_FILE),
        settings=settings,
    )


def suggest(text: str, k: int) -> list[str]:
    p = _pipeline()
    result = classify(
        text,
        p.retriever,
        p.llm,
        p.actions,
        k=k,
        timeout=p.settings.timeout,
        llm_candidates=p.settings.candidates,
    )
    if result.source == "search":
        print(f"LLM fallback (scored as search): {text[:60]!r}", file=sys.stderr)
    return [result.code, *(s.code for s in result.alternatives)]
