from types import SimpleNamespace

import pytest

from app.llm import ClaudeLLM, FakeLLM, LLMError, LLMSettings, create_llm


def test_disabled_by_default(monkeypatch):
    monkeypatch.delenv("LLM_ENABLED", raising=False)
    settings = LLMSettings(_env_file=None)
    assert settings.enabled is False
    assert create_llm(settings) is None


def test_enabled_from_environment(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODEL", "claude-sonnet-5-5")
    llm = create_llm(LLMSettings(_env_file=None))
    assert isinstance(llm, ClaudeLLM)
    assert llm.model == "claude-sonnet-5-5"


def test_fake_llm_records_calls():
    llm = FakeLLM(reply='{"code": "02.34.02"}')
    assert llm.complete("system", "prompt") == '{"code": "02.34.02"}'
    assert llm.calls == [("system", "prompt")]


class StubMessages:
    """Stands in for client.beta.messages; returns a canned response."""

    def __init__(self, response):
        self.response = response
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def claude_with(stop_reason, *blocks):
    llm = ClaudeLLM("claude-opus-5-5")
    messages = StubMessages(
        SimpleNamespace(stop_reason=stop_reason, content=list(blocks))
    )
    llm.client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return llm, messages


def test_claude_returns_text_and_skips_thinking():
    llm, messages = claude_with(
        "end_turn",
        SimpleNamespace(type="thinking", thinking=""),
        SimpleNamespace(type="text", text='{"code": "02.34.02"}'),
    )
    assert llm.complete("sys", "hej") == '{"code": "02.34.02"}'
    assert messages.kwargs["system"] == "sys"
    assert messages.kwargs["messages"] == [{"role": "user", "content": "hej"}]


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_claude_raises_without_a_usable_answer(stop_reason):
    llm, _ = claude_with(stop_reason)
    with pytest.raises(LLMError):
        llm.complete("sys", "hej")
