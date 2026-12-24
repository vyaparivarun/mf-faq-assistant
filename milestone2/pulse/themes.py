"""Step 1 - Review intelligence: cluster reviews into <=5 themes, rank them, pick real quotes.

LLM mode (Gemini): discover up to 5 themes from a sample, then label every review in batches.
Offline mode: a keyword taxonomy, so the app still works (and tests run) without an API key.
Quotes are always copied verbatim from the CSV by code; the LLM only picks review ids.
"""
from __future__ import annotations

import random
import re
from collections import Counter
from dataclasses import dataclass, field

from . import llm
from .config import LLM_LABEL_CAP, MAX_THEMES, N_QUOTES, TOP_THEMES
from .reviews import Review

OFFLINE_THEMES: dict[str, str] = {
    "App bugs, glitches & performance":
        r"crash|lag|slow|glitch|bug|not working|doesn'?t work|error|hang|freez|stuck|loading|server|down\b|update|otp|log ?in|logout",
    "Charges, fees & deductions":
        r"charge|fee|brokerage|\bdp\b|deduct|hidden|\bgst\b|stamp|exit load|interest|commission|expensive|costly",
    "Customer support & issue resolution":
        r"support|customer care|customer service|response|respond|ticket|complain|resolve|no reply|helpline|call ?back|chat",
    "Payments, withdrawals & KYC":
        r"withdraw|kyc|bank|upi|mandate|payment|refund|money|fund(s)? (add|transfer)|autopay|sip (debit|failed)|pledge|settle",
    "Ease of use & features":
        r"easy|simple|user ?friendly|best app|good app|nice app|interface|\bui\b|feature|chart|smooth|great|love|beginner",
}


@dataclass
class Theme:
    name: str
    description: str
    review_ids: list[str] = field(default_factory=list)
    avg_rating: float = 0.0

    @property
    def count(self) -> int:
        return len(self.review_ids)


@dataclass
class Quote:
    review_id: str
    theme: str
    rating: int
    date: str
    text: str


@dataclass
class Insights:
    themes: list[Theme]            # all themes (<=5), sorted by size
    top_themes: list[Theme]        # top 3
    quotes: list[Quote]            # 3 real quotes
    n_reviews: int                 # reviews in the window
    n_labelled: int                # reviews actually labelled (all, or a random sample in Gemini mode)
    period: tuple[str, str]
    mode: str                      # "gemini" or "offline"


# ------------------------------------------------------------------ offline
def _offline_labels(reviews: list[Review]) -> dict[str, str]:
    labels = {}
    for r in reviews:
        t = r.text.lower()
        scores = {name: len(re.findall(rx, t)) for name, rx in OFFLINE_THEMES.items()}
        best = max(scores, key=scores.get)
        if scores[best] > 0:
            labels[r.id] = best
    return labels


# ---------------------------------------------------------------------- llm
_DISCOVER_SYS = (
    "You are a product analyst. Group app-store reviews of the Groww investing app into at most "
    f"{MAX_THEMES} distinct themes that a product team can act on. Themes must be specific (e.g. "
    "'Unexpected charges on selling stocks', not 'Issues'). Return JSON: "
    '{"themes": [{"name": "...", "description": "one sentence"}]}'
)
_LABEL_SYS = (
    "Assign each review to exactly one of the given themes by its number, or 0 if none fits. "
    'Return JSON: {"labels": {"<review_id>": <theme number>}}'
)


def _llm_labels(reviews: list[Review]) -> tuple[list[tuple[str, str]], dict[str, str]] | None:
    rnd = random.Random(7)
    sample = rnd.sample(reviews, min(len(reviews), 250))
    listing = "\n".join(f"- ({r.rating}★) {r.text[:300]}" for r in sample)
    found = llm.ask_json(_DISCOVER_SYS, f"REVIEWS:\n{listing}")
    if not found or not found.get("themes"):
        return None
    themes = [(t["name"].strip(), t.get("description", "").strip()) for t in found["themes"][:MAX_THEMES]]
    menu = "\n".join(f"{i}. {n}: {d}" for i, (n, d) in enumerate(themes, 1))
    labels: dict[str, str] = {}
    pool = reviews if len(reviews) <= LLM_LABEL_CAP else rnd.sample(reviews, LLM_LABEL_CAP)
    for start in range(0, len(pool), 120):
        batch = pool[start:start + 120]
        body = "\n".join(f"{r.id}: {r.text[:300]}" for r in batch)
        out = llm.ask_json(_LABEL_SYS, f"THEMES:\n{menu}\n\nREVIEWS:\n{body}", temperature=0)
        if not out:
            return None
        for rid, num in (out.get("labels") or {}).items():
            try:
                n = int(num)
            except (TypeError, ValueError):
                continue
            if 1 <= n <= len(themes):
                labels[rid] = themes[n - 1][0]
    return themes, labels, len(pool)


# ------------------------------------------------------------------- quotes
def _clean_quote(text: str, limit: int = 220) -> str:
    """Trim at a sentence boundary without changing the user's words."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[:end + 1] if end > 80 else cut.rsplit(" ", 1)[0]) + " …"


def _pick_quotes(top: list[Theme], by_id: dict[str, Review]) -> list[Quote]:
    quotes = []
    for theme in top[:N_QUOTES]:
        members = [by_id[i] for i in theme.review_ids if i in by_id]
        # Prefer substantive, upvoted reviews: they are representative and readable.
        members = [m for m in members if 8 <= len(m.text.split()) <= 80] or members
        best = max(members, key=lambda r: (r.thumbs_up, len(r.text.split()) >= 12, -abs(len(r.text) - 160)))
        quotes.append(Quote(best.id, theme.name, best.rating, best.date.isoformat(), _clean_quote(best.text, 150)))
    return quotes


def analyse(reviews: list[Review], use_llm: bool = True) -> Insights:
    by_id = {r.id: r for r in reviews}
    mode = "offline"
    result = _llm_labels(reviews) if (use_llm and llm.available()) else None
    if result:
        theme_defs, labels, n_labelled = result
        mode = "gemini"
    else:
        theme_defs = [(n, "") for n in OFFLINE_THEMES]
        labels = _offline_labels(reviews)
        n_labelled = len(reviews)

    themes = {n: Theme(n, d) for n, d in theme_defs}
    for rid, name in labels.items():
        if name in themes and rid in by_id:
            themes[name].review_ids.append(rid)
    for t in themes.values():
        if t.review_ids:
            t.avg_rating = round(sum(by_id[i].rating for i in t.review_ids) / t.count, 2)
    ranked = sorted((t for t in themes.values() if t.count), key=lambda t: t.count, reverse=True)
    dates = sorted(r.date for r in reviews)
    return Insights(
        themes=ranked,
        top_themes=ranked[:TOP_THEMES],
        quotes=_pick_quotes(ranked[:TOP_THEMES], by_id),
        n_reviews=len(reviews),
        n_labelled=n_labelled,
        period=(dates[0].isoformat(), dates[-1].isoformat()) if dates else ("", ""),
        mode=mode,
    )


def rating_mix(reviews: list[Review]) -> Counter:
    return Counter(r.rating for r in reviews)
