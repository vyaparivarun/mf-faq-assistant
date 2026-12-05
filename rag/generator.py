"""Answer generation (W2: instruction style, concise phrasing, citation wording).

Two modes:
* Gemini mode  - the LLM rewrites the retrieved fact into <=3 sentences and names the chunk it used.
* Extractive   - no API key / API error: the top chunk's own sentences are returned (max 3).

In both modes the citation link is attached by code, never typed by the model, so it
always points at a page that is in the corpus.
"""
from __future__ import annotations

import json
import re

from .config import GEMINI_MODEL, MAX_SENTENCES, get_api_key
from .retriever import Hit

SYSTEM_PROMPT = """You are a facts-only FAQ assistant for mutual fund schemes of HDFC Mutual Fund.
Rules:
1. Answer ONLY from the CONTEXT passages. If the exact fact is not in the context, reply with answer "NOT_FOUND".
2. Answer the exact fact asked (e.g. the expense ratio, the exit load, the minimum SIP) in at most 3 short sentences.
3. Always name the scheme and keep numbers, dates and units exactly as written in the context.
4. Never give advice, opinions, recommendations, predictions, or comparisons of returns. Never compute returns.
5. Do not include any URL or the words "source"/"context" in the answer; the app adds the citation.
6. Plain text only. No markdown, no bullet points.
Return JSON: {"answer": "<text>", "source_id": "<the chunk id you used, e.g. S04-5>"}"""

_ABBREV_END = re.compile(r"(?:^|[\s(])(?:rs|p\.a|ltd|no|e\.g|i\.e|re|mr|ms|approx|viz)\.$", re.I)


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z₹(\"'0-9])", text.strip())
    merged: list[str] = []
    for p in parts:
        if merged and _ABBREV_END.search(merged[-1]):
            merged[-1] += " " + p
        else:
            merged.append(p)
    return [s.strip() for s in merged if s.strip()]


def clamp_sentences(text: str, n: int = MAX_SENTENCES) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    # The model must not add its own links: drop any sentence that contains one.
    kept = [s for s in split_sentences(text) if not re.search(r"https?://|\bwww\.", s, re.I)]
    return " ".join(kept[:n])


def extractive_answer(hits: list[Hit]) -> tuple[str, Hit]:
    top = hits[0]
    sentences = split_sentences(top.chunk.text)
    # Multi-part question ("riskometer and benchmark"): add the first sentence of other matching
    # sections, but only from the same source so the single citation still covers every claim.
    extras = [h for h in hits[1:] if h.intent_match and h.chunk.source.id == top.chunk.source.id]
    if extras:
        sentences = sentences[:1] + [split_sentences(h.chunk.text)[0] for h in extras]
    return clamp_sentences(" ".join(sentences)), top


def _format_context(hits: list[Hit]) -> str:
    return "\n\n".join(
        f"[{h.chunk.id}] ({h.chunk.source.title}) {h.chunk.heading}: {h.chunk.text}" for h in hits
    )


def gemini_answer(question: str, hits: list[Hit]) -> tuple[str, Hit] | None:
    """Returns (answer, hit used) or None if the LLM is unavailable/failed."""
    key = get_api_key()
    if not key:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key)
        resp = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=f"CONTEXT:\n{_format_context(hits)}\n\nQUESTION: {question}",
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.0,
                response_mime_type="application/json",
            ),
        )
        data = json.loads(resp.text)
        answer = str(data.get("answer", "")).strip()
        if not answer or answer.upper().startswith("NOT_FOUND"):
            return None
        used = next((h for h in hits if h.chunk.id == data.get("source_id")), hits[0])
        return clamp_sentences(answer), used
    except Exception:
        return None  # fall back to extractive mode


def generate(question: str, hits: list[Hit], use_llm: bool = True) -> tuple[str, Hit, str]:
    """Returns (answer_text, hit_used, mode)."""
    if use_llm:
        out = gemini_answer(question, hits)
        if out:
            return out[0], out[1], "gemini"
    ans, hit = extractive_answer(hits)
    return ans, hit, "extractive"
