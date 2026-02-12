from __future__ import annotations

import logging
from typing import Any

import requests

from src.config import settings

logger = logging.getLogger(__name__)


def run_chat_completion(
    *,
    api_key: str | None,
    system_prompt: str,
    user_prompt: str,
    model_id: str = "gpt-4o-mini",
    temperature: float = 0.7,
    max_tokens: int = 1800,
) -> str | None:
    if not api_key:
        return None

    payload: dict[str, Any] = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=45,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        logger.warning("llm_request_failed: %s", exc)
        return None


def resolve_openai_api_key(credential_secret: str | None = None) -> str | None:
    return credential_secret or settings.openai_api_key
