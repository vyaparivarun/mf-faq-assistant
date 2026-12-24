"""Offline tests (no API key). The reviews here are SYNTHETIC test fixtures, not real user data."""
import re
from datetime import date, timedelta

from pulse.actions import TOOLS, execute
from pulse.generate import word_count
from pulse.pipeline import run
from pulse.reviews import Review, mask_pii, window

TEMPLATES = [
    (1, "DP charges deducted every time I sell shares, nobody told me about this charge"),
    (2, "Why is there a DP charge of 20 rupees on selling? Hidden charges everywhere"),
    (1, "App crashes during market hours and the order page is very slow to load"),
    (2, "App is stuck on loading screen after the latest update, please fix this bug"),
    (1, "Customer support never replies to my ticket, very poor response from customer care"),
    (5, "Very easy and simple app for beginners, smooth interface and great features"),
    (2, "Withdrawal money not received in bank account for 3 days, payment stuck"),
    (1, "Brokerage charged even on small orders, minimum brokerage is too high"),
]


def fixture(n_weeks=14):
    out, end = [], date(2026, 12, 20)
    for d in range(n_weeks * 7):
        for k, (rating, text) in enumerate(TEMPLATES):
            if (d + k) % 3 == 0:
                out.append(Review(f"T{d}-{k}", end - timedelta(days=d), rating, d % 5, text))
    return out


def test_window_limits_to_12_weeks():
    w = window(fixture(), 12)
    assert (max(r.date for r in w) - min(r.date for r in w)).days < 12 * 7


def test_pii_masked():
    assert "[phone]" in mask_pii("call 9876543210")
    assert "[PAN]" in mask_pii("pan ABCDE1234F")
    assert "[email]" in mask_pii("a.b@gmail.com")


def test_full_run_offline():
    res = run(fixture(), weeks=12, use_llm=False)
    ins = res.insights
    assert 1 <= len(ins.themes) <= 5
    assert len(ins.top_themes) == 3
    assert len(ins.quotes) == 3
    texts = {r.text for r in res.reviews}
    for q in ins.quotes:  # quotes are real (verbatim prefix of a review)
        assert any(t.startswith(q.text.rstrip(" …")) for t in texts)
    assert res.fee_issue and res.fee_issue.fee_id == "dp_charges"
    assert res.pulse.words <= 250
    ex = res.explainer
    assert 1 <= len(ex.bullets) <= 6 and len(ex.sources) == 2
    assert all(s.startswith("https://") for s in ex.sources)
    assert "Last checked:" in ex.markdown()
    p = res.payload
    assert set(p) == {"date", "top_themes", "weekly_pulse", "identified_fee_issue",
                      "explanation_bullets", "source_links"}
    assert [c["name"] for c in res.plan] == ["append_to_doc", "create_email_draft"]
    assert res.plan[1]["args"]["subject"].startswith("Weekly Product Pulse + Customer Clarification —")


def test_actions_blocked_without_approval():
    res = run(fixture(), weeks=12, use_llm=False)
    for call in res.plan:
        assert execute(call, approved=False)["ok"] is False


def test_tool_schemas_match_brief():
    doc = next(t for t in TOOLS if t["name"] == "append_to_doc")
    assert set(doc["parameters"]["required"]) == {"date", "top_themes", "weekly_pulse", "identified_fee_issue",
                                                  "explanation_bullets", "source_links"}


def test_word_count():
    assert word_count("**Top** themes: 1. Bugs (20 reviews, 10%)") == 7
