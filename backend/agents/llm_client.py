"""Shared optional OpenAI-compatible LLM client for backend agents (never exposes secrets to frontend)."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional
import httpx

from backend.config import get_llm_credentials


def llm_is_configured() -> bool:
    return bool(get_llm_credentials()["configured"])


def call_llm_chat(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 400,
    temperature: float = 0.3,
    timeout: float = 10.0,
) -> Optional[Dict[str, Any]]:
    """
    Call configured OpenAI-compatible chat completions endpoint.
    Returns {"text": str, "model": str} on success, or None when unconfigured or unavailable.
    """
    creds = get_llm_credentials()
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not creds["configured"] or not api_key:
        return None
    base = str(creds["base_url"]).rstrip("/")
    try:
        resp = httpx.post(
            f"{base}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": creds["model"],
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": max_tokens,
                "temperature": temperature,
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        text = str(data["choices"][0]["message"]["content"]).strip()
        if not text:
            return None
        return {"text": text, "model": str(creds["model"])}
    except Exception:
        return None


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Best-effort extraction of a JSON object from an LLM response."""
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 3:
            cleaned = "\n".join(lines[1:-1]).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None
