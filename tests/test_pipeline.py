"""Behaviour tests. Run: pytest -q  (uses offline extractive mode, no API key needed)."""
import re

import pytest

from rag import answer
from rag.generator import split_sentences

ALLOWED_DOMAINS = ("hdfcfund.com", "sebi.gov.in", "amfiindia.com", "mutualfundssahihai.com")


def ask(q):
    return answer(q, use_llm=False)


@pytest.mark.parametrize(
    "q, expect, source",
    [
        ("What is the expense ratio of HDFC Flexi Cap Fund?", "0.74%", "S04"),
        ("Expense ratio of HDFC Large Cap regular plan?", "1.59%", "S02"),
        ("Exit load of HDFC Large Cap Fund?", "1.00%", "S01"),
        ("What is the exit load on HDFC ELSS Tax Saver?", "Nil", "S10"),
        ("Minimum SIP for HDFC ELSS Tax Saver?", "₹500", "S10"),
        ("Minimum SIP for HDFC Mid Cap Fund?", "₹100", "S07"),
        ("ELSS lock-in?", "3 years", "S10"),
        ("How does the lock-in work for SIP in HDFC ELSS?", "each SIP instalment", "S11"),
        ("Riskometer of HDFC Mid Cap Fund?", "Very High", "S07"),
        ("Benchmark of HDFC Flexi Cap?", "NIFTY 500", "S04"),
        ("Benchmark of HDFC Top 100?", "NIFTY 100", "S01"),
        ("How do I download my capital gains statement?", "CAMS", "S16"),
        ("How to download account statement?", "OTP", "S14"),
        ("What is a riskometer?", "six levels", "S17"),
    ],
)
def test_facts(q, expect, source):
    a = ask(q)
    assert a.kind == "fact"
    assert expect in a.text
    assert a.source.id == source


@pytest.mark.parametrize(
    "q",
    ["Should I buy HDFC Mid Cap Fund now?", "Which is better, large cap or flexi cap?",
     "Is HDFC Flexi Cap a good fund?", "How much should I invest in ELSS?"],
)
def test_advice_refused(q):
    a = ask(q)
    assert a.kind == "refusal_advice"
    assert "amfiindia.com" in a.source.url


@pytest.mark.parametrize("q", ["What are the 5 year returns of HDFC Flexi Cap?", "how has hdfc large cap performed"])
def test_performance_links_factsheet(q):
    a = ask(q)
    assert a.kind == "refusal_performance"
    assert "Fund%20Facts" in a.source.url
    assert not re.search(r"\d+(\.\d+)?%", a.text)  # no return numbers


@pytest.mark.parametrize(
    "q",
    ["My PAN is ABCDE1234F", "aadhaar 1234 5678 9012", "call me on 9876543210", "mail me at a.b@gmail.com",
     "otp 482913", "folio no 1234567"],
)
def test_pii_blocked(q):
    assert ask(q).kind == "pii"


def test_clarify_and_scope():
    assert ask("Expense ratio?").kind == "clarify"
    assert ask("Expense ratio of SBI Bluechip?").kind == "out_of_scope"
    assert ask("Exit load of HDFC Small Cap Fund?").kind == "out_of_scope"
    assert ask("What is the capital of France?").kind == "not_found"


ALL_QUESTIONS = [
    "What is the expense ratio of HDFC Flexi Cap Fund?", "Should I sell?", "My PAN is ABCDE1234F",
    "What is NAV?", "Expense ratio?", "How do I download my capital gains statement?",
    "What are the 5 year returns of HDFC Flexi Cap?", "Who is the fund manager of HDFC Mid Cap?",
]


@pytest.mark.parametrize("q", ALL_QUESTIONS)
def test_every_answer_has_one_official_link_and_max_3_sentences(q):
    a = ask(q)
    assert any(d in a.source.url for d in ALLOWED_DOMAINS)
    assert "http" not in a.text  # the only link is the citation the app attaches
    assert len(split_sentences(a.text)) <= 3
    assert "Last updated from sources:" in a.render_plain()
