"""Load, clean and window the reviews CSV."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, timedelta

from .config import WEEKS_MAX

# PII is masked before any text is shown, quoted or sent to the LLM.
_PII = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[email]"),
    (re.compile(r"(?:\+?91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b"), "[phone]"),
    (re.compile(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b"), "[PAN]"),
    (re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"), "[number]"),
    (re.compile(r"\b\d{9,18}\b"), "[number]"),
]


def mask_pii(text: str) -> str:
    for rx, repl in _PII:
        text = rx.sub(repl, text)
    return text


@dataclass
class Review:
    id: str
    date: date
    rating: int
    thumbs_up: int
    text: str


def parse_csv(data: str | bytes) -> list[Review]:
    if isinstance(data, bytes):
        data = data.decode("utf-8-sig")
    out: list[Review] = []
    for i, row in enumerate(csv.DictReader(io.StringIO(data))):
        row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        text = row.get("text") or row.get("content") or row.get("review") or ""
        raw_date = row.get("date") or row.get("at") or ""
        if not text or not raw_date:
            continue
        try:
            d = date.fromisoformat(raw_date[:10])
        except ValueError:
            continue
        out.append(Review(
            id=row.get("review_id") or f"R{i:05d}",
            date=d,
            rating=int(float(row.get("rating") or row.get("score") or 0)),
            thumbs_up=int(float(row.get("thumbs_up") or row.get("thumbsupcount") or 0)),
            text=mask_pii(" ".join(text.split())),
        ))
    return out


def window(reviews: list[Review], weeks: int = WEEKS_MAX) -> list[Review]:
    """Keep reviews from the last `weeks` weeks, measured back from the newest review."""
    if not reviews:
        return []
    end = max(r.date for r in reviews)
    start = end - timedelta(weeks=weeks)
    return [r for r in reviews if r.date > start]


def is_informative(r: Review) -> bool:
    """Drop one-word reviews ('good', 'nice app') that carry no theme signal."""
    return len(r.text.split()) >= 4
