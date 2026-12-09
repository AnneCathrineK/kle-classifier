"""Classify a text: retrieval finds candidate emner, the LLM picks one plus a handlingsfacet.

The LLM's answer is only trusted if the code is one of the candidates. Whenever the LLM is
disabled, too slow, fails or answers something invalid, the top search result is used
instead, so the user always gets an answer within the timeout.
"""

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.kle.models import Handlingsfacet
from app.llm import LLMClient, LLMError
from app.prompts import build_prompt, build_system
from app.retrieval import Retriever, Suggestion

logger = logging.getLogger(__name__)

Confidence = Literal["high", "medium", "low"]

# Shared by all requests. A timed-out call keeps its thread until the SDK's own timeout.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="llm")


class LLMAnswer(BaseModel):
    """The JSON the prompt asks for."""

    code: str
    action: str | None = None
    confidence: Confidence = "low"
    reason: str = ""


class Classification(BaseModel):
    code: str
    title: str
    action: str | None
    confidence: Confidence
    reason: str
    source: Literal["llm", "search"]  # "search": fallback to the top search result
    alternatives: list[Suggestion]  # the other candidates, best first


def classify(
    text: str,
    retriever: Retriever,
    llm: LLMClient | None,
    actions: list[Handlingsfacet],
    k: int = 5,
    timeout: float = 10.0,
) -> Classification:
    candidates = retriever.search(text, k)
    if llm is not None:
        answer = _ask(llm, text, candidates, actions, timeout)
        chosen = next((c for c in candidates if answer and c.code == answer.code), None)
        if chosen is not None:
            action_codes = {a.code for a in actions}
            return _result(
                chosen,
                candidates,
                action=answer.action if answer.action in action_codes else None,
                confidence=answer.confidence,
                reason=answer.reason,
                source="llm",
            )
        if answer is not None:
            logger.warning("LLM chose %r, which is not a candidate", answer.code)
    return _result(
        candidates[0],
        candidates,
        action=None,
        confidence="low",
        reason="Bedste match fra søgningen; sprogmodellen gav ikke et svar.",
        source="search",
    )


def _ask(
    llm: LLMClient,
    text: str,
    candidates: list[Suggestion],
    actions: list[Handlingsfacet],
    timeout: float,
) -> LLMAnswer | None:
    """The LLM's parsed answer, or None if it fails, is too slow or isn't valid JSON."""
    future = _executor.submit(
        llm.complete, build_system(actions), build_prompt(text, candidates)
    )
    try:
        reply = future.result(timeout=timeout)
    except FutureTimeout:
        logger.warning("LLM gave no answer within %.1f s", timeout)
        return None
    except LLMError as e:
        logger.warning("LLM failed: %s", e)
        return None
    except Exception:
        # E.g. no credentials: the SDK raises TypeError before sending anything.
        logger.exception("LLM call raised an unexpected error")
        return None
    try:
        # Tolerate text or a code fence around the JSON object.
        return LLMAnswer.model_validate(
            json.loads(reply[reply.find("{") : reply.rfind("}") + 1])
        )
    except (ValueError, ValidationError):
        logger.warning("LLM reply is not valid JSON: %r", reply[:200])
        return None


def _result(
    chosen: Suggestion,
    candidates: list[Suggestion],
    action: str | None,
    confidence: Confidence,
    reason: str,
    source: Literal["llm", "search"],
) -> Classification:
    return Classification(
        code=chosen.code,
        title=chosen.title,
        action=action,
        confidence=confidence,
        reason=reason,
        source=source,
        alternatives=[c for c in candidates if c.code != chosen.code],
    )
