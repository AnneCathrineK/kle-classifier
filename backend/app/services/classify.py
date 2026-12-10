"""Classify a text: retrieval finds candidate emner, the LLM picks one plus a handlingsfacet.

The LLM's answer is only trusted if the code is one of the candidates. Whenever the LLM is
disabled, too slow, fails or answers something invalid, the top search result is used
instead, so the user always gets an answer within the timeout.
"""

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Literal

from pydantic import BaseModel, ValidationError, field_validator

from app.kle.models import Handlingsfacet
from app.services.llm import LLMClient, LLMError
from app.services.prompts import build_prompt, build_system
from app.services.retrieval import Retriever, Suggestion

logger = logging.getLogger(__name__)

Confidence = Literal["high", "medium", "low"]
EMNE_CODE = re.compile(r"\d\d\.\d\d\.\d\d")

# Shared by all requests. A timed-out call keeps its thread until the SDK's own timeout.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="llm")


class LLMAnswer(BaseModel):
    """The JSON the prompt asks for."""

    code: str
    action: str | None = None
    confidence: Confidence = "low"
    reason: str = ""

    @field_validator("code")
    @classmethod
    def strip_title(cls, code: str) -> str:
        # Models sometimes copy the whole candidate line: "15.20.24 Fleksjob (...)".
        match = EMNE_CODE.search(code)
        return match.group() if match else code


class Classification(BaseModel):
    code: str
    main_group: str
    group: str
    title: str
    action: str | None
    action_title: str | None  # the handlingsfacet's title, e.g. "Generelle sager"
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
    llm_candidates: int = 30,
) -> Classification:
    """The best emne plus up to k - 1 alternatives (search order).

    The LLM chooses among the top `llm_candidates` search results: the right code is often
    ranked well below k, and a longer list barely slows the model down.
    """
    candidates = retriever.search(text, max(k, llm_candidates) if llm else k)
    return choose(text, candidates, llm, actions, k, timeout)


def choose(
    text: str,
    candidates: list[Suggestion],
    llm: LLMClient | None,
    actions: list[Handlingsfacet],
    k: int = 5,
    timeout: float = 10.0,
) -> Classification:
    """Let the LLM pick among ranked candidates; the top candidate if it can't.

    Returns the choice plus the best k - 1 other candidates as alternatives.
    """
    if llm is not None:
        answer = _ask(llm, text, candidates, actions, timeout)
        chosen = next((c for c in candidates if answer and c.code == answer.code), None)
        if chosen is not None:
            action = next((a for a in actions if a.code == answer.action), None)
            return _result(
                chosen,
                candidates[:k],
                action=action,
                confidence=answer.confidence,
                reason=answer.reason,
                source="llm",
            )
        if answer is not None:
            logger.warning("LLM chose %r, which is not a candidate", answer.code)
    return _result(
        candidates[0],
        candidates[:k],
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
    shown: list[Suggestion],
    action: Handlingsfacet | None,
    confidence: Confidence,
    reason: str,
    source: Literal["llm", "search"],
) -> Classification:
    """`chosen` plus the best of `shown` as alternatives, k results in total."""
    alternatives = [c for c in shown if c.code != chosen.code][: len(shown) - 1]
    return Classification(
        code=chosen.code,
        main_group=chosen.main_group,
        group=chosen.group,
        title=chosen.title,
        action=action.code if action else None,
        action_title=action.title if action else None,
        confidence=confidence,
        reason=reason,
        source=source,
        alternatives=alternatives,
    )
