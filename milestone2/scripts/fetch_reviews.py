"""Fetch the last 12 weeks of public Groww Play Store reviews into data/reviews.csv.

    python scripts/fetch_reviews.py --weeks 12 --max 3000

Runs automatically in GitHub Actions (.github/workflows/fetch_reviews.yml).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pulse.playstore import fetch, to_csv  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=int, default=12)
    ap.add_argument("--max", type=int, default=12000)
    args = ap.parse_args()
    rows = fetch(args.weeks, args.max)
    out = ROOT / "data" / "reviews.csv"
    out.write_text(to_csv(rows), encoding="utf-8")
    dates = sorted(r["date"] for r in rows)
    print(f"Saved {len(rows)} reviews ({dates[0] if dates else '-'} to {dates[-1] if dates else '-'}) to {out}")


if __name__ == "__main__":
    main()
