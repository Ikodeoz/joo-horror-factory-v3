"""OpenAI-compatible chat-completions adapter. Secrets stay server-side."""
from __future__ import annotations

import json
import os
from typing import Any

import httpx


class ProviderNotConfigured(RuntimeError):
    pass


class ProviderRequestError(RuntimeError):
    pass


def provider_configured() -> bool:
    return bool(os.getenv("LLM_BASE_URL") and os.getenv("LLM_API_KEY") and os.getenv("LLM_MODEL"))


async def generate_json(prompt: str, *, transport: httpx.AsyncBaseTransport | None = None) -> dict[str, Any]:
    base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
    api_key = os.getenv("LLM_API_KEY", "")
    model = os.getenv("LLM_MODEL", "")
    if not (base_url and api_key and model):
        raise ProviderNotConfigured("Language-model provider is not configured")

    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Return only valid JSON matching the requested contract."},
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=10.0), transport=transport) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or len(content) > 1_500_000:
                raise ValueError("Invalid or oversized model response")
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise ValueError("Model response must be a JSON object")
            return parsed
    except ProviderNotConfigured:
        raise
    except Exception as exc:
        # Do not leak request headers, credentials, or provider response bodies.
        raise ProviderRequestError("Language-model request failed or returned invalid JSON") from exc
