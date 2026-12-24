"""Fetch recent public Google Play reviews for Groww (used by the app and scripts/fetch_reviews.py)."""
from __future__ import annotations

import csv
import hashlib
import io
from datetime import datetime, timedelta, timezone

APP_ID = "com.nextbillion.groww"
FIELDS = ["review_id", "date", "rating", "thumbs_up", "app_version", "text"]


def fetch(weeks: int = 12, max_reviews: int = 3000) -> list[dict]:
    """Newest-first public reviews from the last `weeks` weeks. Reviewer names are not kept."""
    from google_play_scraper import Sort, reviews

    cutoff = datetime.now(timezone.utc) - timedelta(weeks=weeks)
    rows: list[dict] = []
    token = None
    while len(rows) < max_reviews:
        batch, token = reviews(APP_ID, lang="en", country="in", sort=Sort.NEWEST, count=200,
                               continuation_token=token)
        if not batch:
            break
        stop = False
        for r in batch:
            at = r["at"].replace(tzinfo=timezone.utc)
            if at < cutoff:
                stop = True
                break
            text = " ".join((r.get("content") or "").split())
            if not text:
                continue
            rows.append({
                "review_id": "R" + hashlib.sha1(r["reviewId"].encode()).hexdigest()[:10],
                "date": at.date().isoformat(),
                "rating": r["score"],
                "thumbs_up": r.get("thumbsUpCount", 0),
                "app_version": r.get("reviewCreatedVersion") or "",
                "text": text,
            })
        if stop or token is None:
            break
    return rows[:max_reviews]


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
