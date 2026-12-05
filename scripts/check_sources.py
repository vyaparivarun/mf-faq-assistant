"""Check that every source URL in data/sources.csv is still reachable (run before submitting/demoing).

    python scripts/check_sources.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
HEADERS = {"User-Agent": "Mozilla/5.0 (MF-FAQ-assistant source check)"}


def main() -> int:
    bad = 0
    with open(ROOT / "data" / "sources.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                r = requests.get(row["url"], headers=HEADERS, timeout=20, stream=True)
                status = r.status_code
            except requests.RequestException as e:
                status = f"error: {type(e).__name__}"
            ok = status == 200
            bad += not ok
            print(f"{'OK ' if ok else 'BAD'} {row['id']} {status} {row['url']}")
    print(f"\n{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
