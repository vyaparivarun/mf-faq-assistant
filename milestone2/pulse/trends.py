"""Deterministic 'deep insights' computed from the reviews and theme labels (no LLM needed)."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

import pandas as pd

from .reviews import Review
from .themes import Insights


def week_start(d):
    return d - timedelta(days=d.weekday())


def weekly_health(reviews: list[Review]) -> pd.DataFrame:
    """Per week: number of reviews, average rating, share of 1-2★ reviews."""
    rows = defaultdict(list)
    for r in reviews:
        rows[week_start(r.date)].append(r.rating)
    data = [{"Week": w, "Reviews": len(v), "Avg rating": round(sum(v) / len(v), 2),
             "Negative %": round(100 * sum(x <= 2 for x in v) / len(v), 1)} for w, v in sorted(rows.items())]
    return pd.DataFrame(data).set_index("Week") if data else pd.DataFrame()


def theme_weekly(ins: Insights, reviews: list[Review]) -> pd.DataFrame:
    """Per week: share (%) of labelled reviews in each top theme."""
    date_of = {r.id: r.date for r in reviews}
    labelled = {i for t in ins.themes for i in t.review_ids}
    totals = defaultdict(int)
    for i in labelled:
        if i in date_of:
            totals[week_start(date_of[i])] += 1
    table = defaultdict(dict)
    for t in ins.top_themes:
        counts = defaultdict(int)
        for i in t.review_ids:
            if i in date_of:
                counts[week_start(date_of[i])] += 1
        for w, n in totals.items():
            table[w][t.name] = round(100 * counts.get(w, 0) / n, 1) if n else 0.0
    return pd.DataFrame.from_dict(table, orient="index").sort_index() if table else pd.DataFrame()


def movers(ins: Insights, reviews: list[Review], recent_weeks: int = 4) -> pd.DataFrame:
    """Each theme's share in the last N weeks vs the weeks before: what is rising or falling."""
    if not reviews:
        return pd.DataFrame()
    cutoff = max(r.date for r in reviews) - timedelta(weeks=recent_weeks)
    date_of = {r.id: r.date for r in reviews}
    labelled = [i for t in ins.themes for i in t.review_ids if i in date_of]
    recent_total = sum(date_of[i] > cutoff for i in labelled) or 1
    earlier_total = (len(labelled) - sum(date_of[i] > cutoff for i in labelled)) or 1
    rows = []
    for t in ins.themes:
        ids = [i for i in t.review_ids if i in date_of]
        rec = 100 * sum(date_of[i] > cutoff for i in ids) / recent_total
        ear = 100 * sum(date_of[i] <= cutoff for i in ids) / earlier_total
        rows.append({"Theme": t.name, f"Last {recent_weeks} wks %": round(rec, 1), "Before %": round(ear, 1),
                     "Change (pts)": round(rec - ear, 1)})
    return pd.DataFrame(rows).sort_values("Change (pts)", ascending=False)


def rating_mix(reviews: list[Review]) -> pd.DataFrame:
    counts = {f"{s}★": sum(r.rating == s for r in reviews) for s in range(5, 0, -1)}
    return pd.DataFrame({"Reviews": counts})
