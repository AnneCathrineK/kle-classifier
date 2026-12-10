"""Language model client: an interface and its Hugging Face implementation.

The LLM step is off unless LLM_ENABLED=true is set in the environment or in backend/.env.
Credentials come from HF_TOKEN or an `hf auth login` token, never from code.
"""

import re
from typing import Protocol

from app.core.config import LLMSettings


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

        self.client = InferenceClient(model, provider=provider, timeout=timeout)

    def complete(self, system: str, prompt: str) -> str:
        try:
            response = self.client.chat_completion(
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=self.MAX_TOKENS,
                temperature=0.2,  # Low: the same text should get the same classification.
                extra_body={"reasoning": {"enabled": False}},
                response_format={"type": "json_object"},
            )
        except self._api_errors as e:  # HTTP errors (incl. no credits) and timeouts
            raise LLMError(f"API call failed: {e}") from e
        choice = response.choices[0]
        if choice.finish_reason == "length":
            raise LLMError("the answer was cut off (max_tokens)")
        # In case a provider ignores the switch and returns the reasoning inline.
        return THINK_BLOCK.sub("", choice.message.content or "").strip()


def create_llm(settings: LLMSettings | None = None) -> LLMClient | None:
    """The configured client, or None when the LLM step is disabled."""
    settings = settings or LLMSettings()
    if not settings.enabled:
        return None
    return HuggingFaceLLM(settings.model, settings.provider, settings.timeout)
