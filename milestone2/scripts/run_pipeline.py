"""Command-line run of the whole workflow, with a terminal approval prompt before any action.

    python scripts/run_pipeline.py              # Gemini if GEMINI_API_KEY is set, else offline mode
    python scripts/run_pipeline.py --offline

Writes outputs/weekly_pulse.md, outputs/fee_explainer.md, outputs/pulse_record.json and
outputs/email_draft.txt, then asks "Approve? [y/N]" before appending the doc entry / creating the draft.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pulse.actions import execute  # noqa: E402
from pulse.config import OUTPUTS, REVIEWS_CSV  # noqa: E402
from pulse.pipeline import run  # noqa: E402
from pulse.reviews import parse_csv  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--weeks", type=int, default=12)
    ap.add_argument("--yes", action="store_true", help="approve without prompting (for demos)")
    args = ap.parse_args()

    res = run(parse_csv(REVIEWS_CSV.read_bytes()), weeks=args.weeks, use_llm=not args.offline)
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / "weekly_pulse.md").write_text(res.pulse.markdown + "\n", encoding="utf-8")
    if res.explainer:
        (OUTPUTS / "fee_explainer.md").write_text(res.explainer.markdown() + "\n", encoding="utf-8")
    if res.payload:
        (OUTPUTS / "pulse_record.json").write_text(json.dumps(res.payload, indent=2, ensure_ascii=False),
                                                   encoding="utf-8")
    draft = next((c for c in res.plan if c["name"] == "create_email_draft"), None)
    if draft:
        (OUTPUTS / "email_draft.txt").write_text(f"Subject: {draft['args']['subject']}\n\n{draft['args']['body']}",
                                                 encoding="utf-8")

    print(res.pulse.markdown, f"\n\n[{res.pulse.words} words | mode: {res.insights.mode}]\n")
    if res.explainer:
        print(res.explainer.markdown(), "\n")
    print("Proposed actions:", ", ".join(c["name"] for c in res.plan), f"(planner: {res.planner})")
    ok = args.yes or input("Approve these actions? [y/N] ").strip().lower() == "y"
    for call in res.plan:
        out = execute(call, approved=ok)
        print(f"- {call['name']}: {'done' if out.get('ok') else out.get('error')}")


if __name__ == "__main__":
    main()
