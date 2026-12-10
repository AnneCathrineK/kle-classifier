import json

import pytest

from app.core.config import LLMSettings
from app.evaluation import classify as evaluation
from app.services.llm import FakeLLM

TEXT = "Ansøgning om byggetilladelse til carport"


@pytest.fixture
def use_llm(monkeypatch, retriever):
    """Run the suggester on the tiny index with a fake LLM giving `reply`."""

    def install(reply: str) -> None:
        pipeline = evaluation.Pipeline(
            retriever=retriever,
            llm=FakeLLM(reply),
            actions=[],
            settings=LLMSettings(_env_file=None),
        )
        monkeypatch.setattr(evaluation, "_pipeline", lambda: pipeline)

    return install


def test_llm_choice_comes_first_then_search_order(use_llm, retriever):
    ranked = [s.code for s in retriever.search(TEXT, 3)]
    use_llm(json.dumps({"code": ranked[2], "confidence": "high", "reason": "Ok."}))

    codes = evaluation.suggest(TEXT, 3)

    assert codes == [ranked[2], ranked[0], ranked[1]]


def test_fallback_keeps_search_order_and_is_reported(use_llm, retriever, capsys):
    use_llm("not json")

    codes = evaluation.suggest(TEXT, 3)

    assert codes == [s.code for s in retriever.search(TEXT, 3)]
    assert "LLM fallback" in capsys.readouterr().err


def test_refuses_to_run_with_the_llm_off(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "false")  # overrides backend/.env
    evaluation._pipeline.cache_clear()

    with pytest.raises(SystemExit, match="LLM_ENABLED is off"):
        evaluation._pipeline()
