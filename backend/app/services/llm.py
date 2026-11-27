"""Provider-agnostic LLM client.

Two providers are supported out of the box:

* ``gemini`` – Google Gemini REST API (default, uses ``GEMINI_API_KEY``).
* ``openai`` – any OpenAI-compatible Chat Completions API (OpenAI, OpenRouter,
  Ollama, LM Studio, vLLM…) via ``OPENAI_BASE_URL`` + ``OPENAI_API_KEY``.

The active provider and model are user settings stored in ``app_settings``
(keys ``llm_provider`` / ``llm_model``) so they can be changed from the UI.
Adding a provider = adding one subclass of ``LLMProvider`` + one entry in
``PROVIDERS``.
"""

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AppSetting

log = logging.getLogger(__name__)

DEFAULT_PROVIDER = "gemini"
DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "openai": "gpt-4o-mini"}
TIMEOUT = httpx.Timeout(120.0, connect=10.0)


class LLMError(RuntimeError):
    """Raised when the LLM call fails or the provider is not configured."""


class LLMProvider(ABC):
    """Base class for an LLM backend."""

    name: str

    @abstractmethod
    async def generate(self, model: str, system: str, prompt: str, json_mode: bool) -> str:
        """Generate a completion and return the raw text.

        Args:
            model: Model identifier for this provider.
            system: System instruction.
            prompt: User prompt.
            json_mode: Ask the model to answer with a JSON object only.
        """

    @abstractmethod
    async def list_models(self) -> list[str]:
        """Return the model identifiers available for this provider."""


class GeminiProvider(LLMProvider):
    """Google Gemini via the public ``generativelanguage`` REST API."""

    name = "gemini"
    base = "https://generativelanguage.googleapis.com/v1beta"

    def _headers(self) -> dict[str, str]:
        """Return auth headers or raise if no key is configured."""
        key = get_settings().gemini_api_key
        if not key:
            raise LLMError("GEMINI_API_KEY is not set in backend/.env")
        return {"x-goog-api-key": key}

    async def generate(self, model: str, system: str, prompt: str, json_mode: bool) -> str:
        """Call ``models/{model}:generateContent`` and join the text parts."""
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.6},
        }
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base}/models/{model}:generateContent", json=body, headers=self._headers()
            )
        if r.status_code != 200:
            raise LLMError(f"Gemini error {r.status_code}: {r.text[:300]}")
        data = r.json()
        try:
            parts = data["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError) as exc:
            raise LLMError(f"Unexpected Gemini response: {str(data)[:300]}") from exc
        return "".join(p.get("text", "") for p in parts)

    async def list_models(self) -> list[str]:
        """List models that support ``generateContent``."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(
                f"{self.base}/models", params={"pageSize": 200}, headers=self._headers()
            )
        if r.status_code != 200:
            raise LLMError(f"Gemini error {r.status_code}: {r.text[:300]}")
        return sorted(
            m["name"].removeprefix("models/")
            for m in r.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        )


class OpenAICompatibleProvider(LLMProvider):
    """Any server implementing the OpenAI Chat Completions API."""

    name = "openai"

    def _client_args(self) -> tuple[str, dict[str, str]]:
        """Return ``(base_url, headers)`` for the configured server."""
        s = get_settings()
        headers = {"Authorization": f"Bearer {s.openai_api_key}"} if s.openai_api_key else {}
        return s.openai_base_url.rstrip("/"), headers

    async def generate(self, model: str, system: str, prompt: str, json_mode: bool) -> str:
        """Call ``/chat/completions`` and return the first choice's content."""
        base, headers = self._client_args()
        body: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.6,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(f"{base}/chat/completions", json=body, headers=headers)
        if r.status_code != 200:
            raise LLMError(f"LLM error {r.status_code}: {r.text[:300]}")
        return r.json()["choices"][0]["message"]["content"] or ""

    async def list_models(self) -> list[str]:
        """Call ``/models`` and return the model ids."""
        base, headers = self._client_args()
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(f"{base}/models", headers=headers)
        if r.status_code != 200:
            raise LLMError(f"LLM error {r.status_code}: {r.text[:300]}")
        return sorted(m["id"] for m in r.json().get("data", []))


PROVIDERS: dict[str, LLMProvider] = {
    p.name: p for p in (GeminiProvider(), OpenAICompatibleProvider())
}


def current_choice(db: Session) -> tuple[str, str]:
    """Return the ``(provider, model)`` currently selected by the user."""
    prov_row = db.get(AppSetting, "llm_provider")
    provider = prov_row.value if prov_row and prov_row.value in PROVIDERS else DEFAULT_PROVIDER
    model_row = db.get(AppSetting, "llm_model")
    model = model_row.value if model_row and model_row.value else DEFAULT_MODELS[provider]
    return provider, model


def _extract_json(text: str) -> Any:
    """Parse JSON from a model answer, tolerating ```json fences or extra prose."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


async def complete(db: Session, system: str, prompt: str) -> str:
    """Generate free text with the user's selected provider/model."""
    provider, model = current_choice(db)
    return await PROVIDERS[provider].generate(model, system, prompt, json_mode=False)


async def complete_json(db: Session, system: str, prompt: str) -> Any:
    """Generate and parse a JSON answer with the user's selected provider/model.

    Raises:
        LLMError: if the provider fails or the answer is not valid JSON.
    """
    provider, model = current_choice(db)
    raw = await PROVIDERS[provider].generate(model, system, prompt, json_mode=True)
    try:
        return _extract_json(raw)
    except (json.JSONDecodeError, ValueError) as exc:
        log.warning("LLM returned invalid JSON: %s", raw[:500])
        raise LLMError("The model did not return valid JSON") from exc
