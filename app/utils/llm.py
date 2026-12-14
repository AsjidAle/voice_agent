"""Client for the local llama.cpp server (OpenAI-compatible /v1/chat/completions).

Everything that uses the LLM must keep working when it is down: callers check `available()`
or catch `LLMUnavailable` and fall back.
"""
import json
import time

import httpx

from app.utils import config


class LLMUnavailable(Exception):
    pass


_last_check = (0.0, False)


def available():
    global _last_check
    at, ok = _last_check
    if time.time() - at < 15:
        return ok
    try:
        ok = httpx.get(config.LLM_URL.rsplit("/v1", 1)[0] + "/health", timeout=1.5).status_code == 200
    except httpx.HTTPError:
        ok = False
    _last_check = (time.time(), ok)
    return ok


def chat(messages, max_tokens=256, temperature=0.1, json_mode=False, timeout=None, priority="live"):
    """-> str. `priority` is informational for now; background jobs pass "background"."""
    body = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "cache_prompt": True,  # llama.cpp: reuse the KV cache for the shared prompt prefix
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post(f"{config.LLM_URL}/chat/completions", json=body, timeout=timeout or config.LLM_TIMEOUT)
        r.raise_for_status()
    except httpx.HTTPError as e:
        raise LLMUnavailable(str(e)) from e
    return r.json()["choices"][0]["message"]["content"].strip()


def chat_json(messages, max_tokens=1024, timeout=None):
    text = chat(messages, max_tokens=max_tokens, json_mode=True, timeout=timeout, priority="background")
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError(f"LLM did not return JSON: {text[:200]}")
    return json.loads(text[start:end + 1])
