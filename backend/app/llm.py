"""Language model clients: one interface, a Claude implementation and a fake for tests.

The LLM step is off unless LLM_ENABLED=true is set in the environment or in backend/.env.
Credentials come from ANTHROPIC_API_KEY or an `ant auth login` profile, never from code.
"""

from typing import Protocol

from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    """Read from LLM_ENABLED and LLM_MODEL (environment or .env)."""

    model_config = SettingsConfigDict(
        env_prefix="LLM_", env_file=".env", extra="ignore"
    )

    enabled: bool = False
    model: str = "claude-opus-5-5"


class LLMError(Exception):
    """The model gave no usable answer (refused, or was cut off)."""


class LLMClient(Protocol):
    def complete(self, system: str, prompt: str) -> str:
        """Send one prompt and return the model's text answer."""
        ...


class ClaudeLLM:
    MAX_TOKENS = 16000  # thinking counts towards this; the answer itself is short

    def __init__(self, model: str):
        # Imported here so tests and the LLM-disabled app don't need the SDK set up.
        import anthropic

        self.model = model
        self.client = anthropic.Anthropic(timeout=60.0)

    def complete(self, system: str, prompt: str) -> str:
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=self.MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            # If Claude declines for safety reasons, the API retries on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise LLMError("the model declined to answer")
        if response.stop_reason == "max_tokens":
            raise LLMError("the answer was cut off (max_tokens)")
        return "".join(b.text for b in response.content if b.type == "text")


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
    return ClaudeLLM(settings.model)
