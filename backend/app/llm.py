"""Language model clients: one interface, a Hugging Face implementation and a fake for tests.

The LLM step is off unless LLM_ENABLED=true is set in the environment or in backend/.env.
Credentials come from HF_TOKEN or an `hf auth login` token, never from code.
"""

import re
from typing import Protocol

from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    """Read from the LLM_* variables (environment or .env), e.g. LLM_ENABLED, LLM_MODEL."""

    model_config = SettingsConfigDict(
        env_prefix="LLM_", env_file=".env", extra="ignore"
    )

    enabled: bool = False
    # Best Danish score among small models on Inference Providers (EuroEval, 2026-04);
    # a mixture of experts with 4B active parameters, so it answers quickly.
    model: str = "google/gemma-4-26B-A4B-it"
    provider: str = "auto"  # or a specific one, e.g. "deepinfra"
    timeout: float = 10.0  # seconds before /api/classify falls back to search
    # Search results the LLM chooses among. Measured on data/eval_set.csv (2026-12-09):
    # 5 → 10/20 correct, 15 → 13/20, 30 → 15/20, at about the same speed.
    candidates: int = 30


class LLMError(Exception):
    """The model gave no usable answer (API error or cut off)."""


THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)


class LLMClient(Protocol):
    def complete(self, system: str, prompt: str) -> str:
        """Send one prompt and return the model's text answer."""
        ...


class HuggingFaceLLM:
    """A chat model served by Hugging Face Inference Providers (billed to HF credits).

    Asks for JSON output: every prompt in this app wants a JSON answer.
    """

    MAX_TOKENS = 1000  # the answer is one short JSON object; thinking is off

    def __init__(self, model: str, provider: str = "auto", timeout: float = 10.0):
        # Imported here so tests and the LLM-disabled app don't need it set up.
        from huggingface_hub import InferenceClient
        from huggingface_hub.errors import HfHubHTTPError, InferenceTimeoutError

        self.model = model
        self._api_errors = (HfHubHTTPError, InferenceTimeoutError)
        # Token from HF_TOKEN or `hf auth login`. The client doesn't retry, so a slow
        # answer can't arrive after the caller has given up.
        self.client = InferenceClient(model, provider=provider, timeout=timeout)

    def complete(self, system: str, prompt: str) -> str:
        try:
            response = self.client.chat_completion(
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=self.MAX_TOKENS,
                # Low: the same text should get the same classification.
                temperature=0.2,
                # Some models (e.g. Qwen3.5) think by default, which is slow and not
                # needed to pick among a few candidates. The router ignores the
                # chat_template_kwargs switch from model cards; this one works.
                extra_body={"reasoning": {"enabled": False}},
                # Without it some models (e.g. Qwen3.5) stop just before the closing brace.
                response_format={"type": "json_object"},
            )
        except self._api_errors as e:  # HTTP errors (incl. no credits) and timeouts
            raise LLMError(f"API call failed: {e}") from e
        choice = response.choices[0]
        if choice.finish_reason == "length":
            raise LLMError("the answer was cut off (max_tokens)")
        # In case a provider ignores the switch and returns the reasoning inline.
        return THINK_BLOCK.sub("", choice.message.content or "").strip()


class FakeLLM:
    """Returns a fixed reply and records every call, for tests."""

    def __init__(self, reply: str = ""):
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, prompt: str) -> str:
        self.calls.append((system, prompt))
        return self.reply


def create_llm(settings: LLMSettings | None = None) -> LLMClient | None:
    """The configured client, or None when the LLM step is disabled."""
    settings = settings or LLMSettings()
    if not settings.enabled:
        return None
    return HuggingFaceLLM(settings.model, settings.provider, settings.timeout)
