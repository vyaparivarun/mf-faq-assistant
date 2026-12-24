"""Thin Gemini wrapper: JSON in, JSON out, with model fallback. Returns None when unavailable."""
from __future__ import annotations

import json
import re
import time
from typing import Any

from .config import FALLBACK_MODELS, GEMINI_MODEL, secret


def available() -> bool:
    return bool(secret("GEMINI_API_KEY") or secret("GOOGLE_API_KEY"))


def _client():
    from google import genai

    return genai.Client(api_key=secret("GEMINI_API_KEY") or secret("GOOGLE_API_KEY"))


def _models() -> list[str]:
    return [GEMINI_MODEL] + [m for m in FALLBACK_MODELS if m != GEMINI_MODEL]


def ask_json(system: str, prompt: str, temperature: float = 0.2) -> Any | None:
    """Ask Gemini for a JSON answer. Tries each fallback model once; None if all fail."""
    if not available():
        return None
    from google.genai import types

    client = _client()
    config = types.GenerateContentConfig(system_instruction=system, temperature=temperature,
                                         response_mime_type="application/json")
    for model in _models():
        for attempt in range(3):
            try:
                resp = client.models.generate_content(model=model, contents=prompt, config=config)
                text = re.sub(r"^```(?:json)?|```$", "", (resp.text or "").strip()).strip()
                return json.loads(text)
            except Exception as e:  # rate limit -> wait and retry; model missing / bad JSON -> next model
                if ("429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)) and attempt < 2:
                    time.sleep(10 * (attempt + 1))
                    continue
                break
    return None


def plan_tool_calls(system: str, prompt: str, tools: list[dict]) -> list[dict] | None:
    """Function calling: ask Gemini which tools to call (never executed here).

    Returns [{"name": ..., "args": {...}}] or None if the LLM is unavailable.
    """
    if not available():
        return None
    from google.genai import types

    decls = [types.FunctionDeclaration(name=t["name"], description=t["description"],
                                       parameters=t["parameters"]) for t in tools]
    client = _client()
    for model in _models():
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system, temperature=0,
                    tools=[types.Tool(function_declarations=decls)],
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    tool_config=types.ToolConfig(
                        function_calling_config=types.FunctionCallingConfig(mode="ANY")),
                ),
            )
            calls = resp.function_calls or []
            if calls:
                return [{"name": c.name, "args": dict(c.args or {})} for c in calls]
        except Exception:
            continue
    return None
