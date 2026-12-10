from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.config import LLMSettings
from app.services.llm import FakeLLM, HuggingFaceLLM, LLMError, create_llm


def test_disabled_by_default(monkeypatch):
    monkeypatch.delenv("LLM_ENABLED", raising=False)
    settings = LLMSettings(_env_file=None)
    assert settings.enabled is False
    assert create_llm(settings) is None


def test_enabled_from_environment(monkeypatch):
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("LLM_MODEL", "google/gemma-4-31B-it")
    monkeypatch.setenv("LLM_PROVIDER", "deepinfra")
    llm = create_llm(LLMSettings(_env_file=None))
    assert isinstance(llm, HuggingFaceLLM)
    assert llm.model == "google/gemma-4-31B-it"
    assert llm.client.provider == "deepinfra"


def test_fake_llm_records_calls():
    llm = FakeLLM(reply='{"code": "02.34.02"}')
    assert llm.complete("system", "prompt") == '{"code": "02.34.02"}'
    assert llm.calls == [("system", "prompt")]


class StubClient:
    """Stands in for InferenceClient; returns a canned chat completion."""

    def __init__(self, content, finish_reason="stop"):
        message = SimpleNamespace(content=content)
        choice = SimpleNamespace(message=message, finish_reason=finish_reason)
        self.response = SimpleNamespace(choices=[choice])
        self.kwargs = None

    def chat_completion(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def hf_with(content, finish_reason="stop"):
    llm = HuggingFaceLLM("google/gemma-4-26B-A4B-it")
    llm.client = StubClient(content, finish_reason)
    return llm, llm.client


def test_hf_sends_system_and_prompt_without_thinking():
    llm, client = hf_with('{"code": "02.34.02"}')
    assert llm.complete("sys", "hej") == '{"code": "02.34.02"}'
    assert client.kwargs["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hej"},
    ]
    assert client.kwargs["extra_body"] == {"reasoning": {"enabled": False}}
    assert client.kwargs["response_format"] == {"type": "json_object"}


def test_hf_strips_inline_thinking():
    llm, _ = hf_with('<think>\nHmm, {maybe}.\n</think>\n\n{"code": "02.34.02"}')
    assert llm.complete("sys", "hej") == '{"code": "02.34.02"}'


def test_hf_raises_when_cut_off():
    llm, _ = hf_with('{"code": "02.3', finish_reason="length")
    with pytest.raises(LLMError):
        llm.complete("sys", "hej")


def test_hf_wraps_api_errors():
    from huggingface_hub.errors import InferenceTimeoutError

    llm, client = hf_with("")

    def fail(**kwargs):
        raise InferenceTimeoutError("too slow")

    client.chat_completion = fail
    with pytest.raises(LLMError):
        llm.complete("sys", "hej")


def test_env_file_is_found_from_any_working_directory():
    env_file = LLMSettings.model_config["env_file"]
    assert env_file.is_absolute() and env_file.name == ".env"
    assert env_file.parent == Path(__file__).resolve().parents[1]  # backend/
