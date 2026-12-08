"""Language model clients: one interface, a Claude implementation and a fake for tests.

The LLM step is off unless LLM_ENABLED=true is set in the environment or in backend/.env.
Credentials come from ANTHROPIC_API_KEY or an `ant auth login` profile, never from code.
"""

from typing import Protocol

from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    """Read from LLM_ENABLED, LLM_MODEL and LLM_TIMEOUT (environment or .env)."""

    model_config = SettingsConfigDict(
        env_prefix="LLM_", env_file=".env", extra="ignore"
    )

    enabled: bool = False
    model: str = "claude-opus-5-5"
    timeout: float = 10.0  # seconds before /api/classify falls back to search


class LLMError(Exception):
    """The model gave no usable answer (API error, refusal, or cut off)."""


class LLMClient(Protocol):
    def complete(self, system: str, prompt: str) -> str:
        """Send one prompt and return the model's text answer."""
        ...


class ClaudeLLM:
    MAX_TOKENS = 16000  # thinking counts towards this; the answer itself is short

    def __init__(self, model: str, timeout: float = 10.0):
        # Imported here so tests and the LLM-disabled app don't need the SDK set up.
        import anthropic

        self.model = model
        self._api_error = anthropic.APIError
        # No retries: a retry would only arrive after the caller has given up.
        self.client = anthropic.Anthropic(timeout=timeout, max_retries=0)

    def complete(self, system: str, prompt: str) -> str:
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=self.MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                # Picking among a few candidates needs little thinking; keeps it fast.
                output_config={"effort": "low"},
                # If Claude declines for safety reasons, the API retries on a fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except self._api_error as e:  # also covers timeouts and connection errors
            raise LLMError(f"API call failed: {e}") from e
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
    return ClaudeLLM(settings.model, settings.timeout)
