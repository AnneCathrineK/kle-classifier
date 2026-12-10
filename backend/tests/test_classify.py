import json
import time
from pathlib import Path

import pytest

from app.api.deps import get_actions, get_llm, get_llm_settings
from app.core.config import LLMSettings
from app.kle.parser import parse_handlingsfacetter
from app.main import app
from app.services.classify import classify
from app.services.llm import LLMError
from tests.fakes import FakeLLM

FIXTURES = Path(__file__).parent / "fixtures"
TEXT = "Ansøgning om byggetilladelse til carport"


@pytest.fixture
def actions():
    return parse_handlingsfacetter(FIXTURES / "handlingsfacetter_sample.xml")  # G01


def reply(**fields):
    answer = {
        "code": "02.34.00",
        "action": "G01",
        "confidence": "high",
        "reason": "Ok.",
    }
    return json.dumps(answer | fields)


class SlowLLM:
    def complete(self, system, prompt):
        time.sleep(1)
        return reply()


class FailingLLM:
    def complete(self, system, prompt):
        raise LLMError("boom")


class BrokenLLM:
    """Like the client without a token: fails with a non-LLMError."""

    def complete(self, system, prompt):
        raise ValueError("You must provide an api_key")


def test_uses_the_llm_choice(retriever, actions):
    llm = FakeLLM(reply())
    result = classify(TEXT, retriever, llm, actions)

    assert (result.code, result.action, result.confidence) == (
        "02.34.00",
        "G01",
        "high",
    )
    assert result.action_title == "Generelle sager"
    chosen = next(s for s in retriever.search(TEXT, 3) if s.code == "02.34.00")
    assert (result.main_group, result.group) == (chosen.main_group, chosen.group)
    assert result.source == "llm"
    assert result.reason == "Ok."
    assert "02.34.00" not in [a.code for a in result.alternatives]
    assert len(result.alternatives) == 2
    system, prompt = llm.calls[0]
    assert "G01" in system and TEXT in prompt


def test_unknown_action_becomes_none(retriever, actions):
    result = classify(TEXT, retriever, FakeLLM(reply(action="X99")), actions)
    assert (result.code, result.action, result.source) == ("02.34.00", None, "llm")
    assert result.action_title is None


def test_llm_sees_more_candidates_than_are_returned(retriever, actions):
    ranked = [c.code for c in retriever.search(TEXT, 3)]
    llm = FakeLLM(reply(code=ranked[2]))  # ranked below k
    result = classify(TEXT, retriever, llm, actions, k=2, llm_candidates=3)

    _, prompt = llm.calls[0]
    assert all(code in prompt for code in ranked)
    assert (result.code, result.source) == (ranked[2], "llm")
    assert [a.code for a in result.alternatives] == ranked[:1]  # k results in total


def test_returns_k_results_when_the_llm_picks_a_top_candidate(retriever, actions):
    ranked = [c.code for c in retriever.search(TEXT, 3)]
    llm = FakeLLM(reply(code=ranked[1]))
    result = classify(TEXT, retriever, llm, actions, k=2, llm_candidates=3)
    assert [a.code for a in result.alternatives] == [ranked[0]]


def test_without_llm_returns_k_results(retriever, actions):
    result = classify(TEXT, retriever, None, actions, k=2, llm_candidates=3)
    assert len(result.alternatives) == 1


def test_accepts_a_code_with_the_candidate_title(retriever, actions):
    llm = FakeLLM(reply(code="02.34.00 Byggetilladelse (Byggeri > Byggesager)"))
    result = classify(TEXT, retriever, llm, actions)
    assert (result.code, result.source) == ("02.34.00", "llm")


def test_accepts_json_inside_a_code_fence(retriever, actions):
    llm = FakeLLM("```json\n" + reply() + "\n```")
    assert classify(TEXT, retriever, llm, actions).source == "llm"


@pytest.mark.parametrize(
    "llm",
    [
        None,  # LLM disabled
        FakeLLM(reply(code="99.99.99")),  # not a candidate
        FakeLLM("Jeg er ikke sikker."),  # not JSON
        FakeLLM(reply(confidence="very")),  # invalid field
        FailingLLM(),
        BrokenLLM(),
    ],
)
def test_falls_back_to_the_top_search_result(retriever, actions, llm):
    top = retriever.search(TEXT, 1)[0]
    result = classify(TEXT, retriever, llm, actions)

    assert (result.code, result.action, result.confidence) == (top.code, None, "low")
    assert result.source == "search"
    assert top.code not in [a.code for a in result.alternatives]


def test_slow_llm_times_out_and_falls_back(retriever, actions):
    start = time.perf_counter()
    result = classify(TEXT, retriever, SlowLLM(), actions, timeout=0.1)

    assert time.perf_counter() - start < 0.5
    assert result.source == "search"


@pytest.fixture
def classify_client(client, actions):
    def use(llm):
        app.dependency_overrides[get_llm] = lambda: llm
        app.dependency_overrides[get_actions] = lambda: actions
        app.dependency_overrides[get_llm_settings] = lambda: LLMSettings(
            _env_file=None, timeout=0.1
        )
        return client

    return use


def test_classify_endpoint(classify_client):
    response = classify_client(FakeLLM(reply())).post(
        "/api/classify", json={"text": TEXT}
    )

    assert response.status_code == 200
    body = response.json()
    assert {k: body[k] for k in ("code", "action", "confidence", "source")} == {
        "code": "02.34.00",
        "action": "G01",
        "confidence": "high",
        "source": "llm",
    }
    assert body["title"]
    assert set(body["alternatives"][0]) == {
        "code",
        "main_group",
        "group",
        "title",
        "score",
    }


def test_classify_endpoint_falls_back_when_llm_is_slow(classify_client):
    response = classify_client(SlowLLM()).post("/api/classify", json={"text": TEXT})

    assert response.status_code == 200
    assert response.json()["source"] == "search"


def test_classify_endpoint_rejects_blank_text(classify_client):
    assert (
        classify_client(None).post("/api/classify", json={"text": " "}).status_code
        == 422
    )


def test_classify_without_index_returns_503(client_without_data):
    response = client_without_data.post("/api/classify", json={"text": TEXT})
    assert response.status_code == 503
