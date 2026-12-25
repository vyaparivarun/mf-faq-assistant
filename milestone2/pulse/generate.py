"""Steps 1d-3: identify the fee confusion, write the weekly pulse (<=250 words) and the fee explainer.

The LLM writes short pieces of text inside a fixed template; code assembles them, inserts the
verbatim quotes and source links, and enforces the word and bullet limits.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from . import llm
from .config import FEE_MAX_BULLETS, PRODUCT, PULSE_MAX_WORDS
from .fees import FeeCard, FeeSignal, load_fee_kb
from .reviews import Review
from .themes import Insights, _clean_quote


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9₹%'’.-]+", re.sub(r"[#*>_`|]", " ", text)))


# ------------------------------------------------------------- fee issue ---
@dataclass
class FeeIssue:
    fee_id: str
    fee_name: str
    mentions: int
    share_of_reviews: float
    confusion: str          # one or two sentences: what users misunderstand
    example_quote: str      # verbatim user words
    example_rating: int


_FEE_SYS = (
    "You analyse app reviews about a fee. In at most 2 neutral sentences, state what users seem to "
    "misunderstand or find unexpected about this fee. Describe only what the reviews say; do not explain "
    'the real rules. Also pick the single review id that best shows the confusion. Return JSON: '
    '{"confusion": "...", "review_id": "..."}'
)


def identify_fee_issue(signal: FeeSignal, n_reviews: int, use_llm: bool = True) -> FeeIssue | None:
    if not signal.top_fee:
        return None
    card = load_fee_kb()[signal.top_fee]
    examples = signal.examples[signal.top_fee]
    by_id = {r.id: r for r in examples}
    out = None
    if use_llm and llm.available():
        body = "\n".join(f"{r.id} ({r.rating}★): {r.text[:350]}" for r in examples[:60])
        out = llm.ask_json(_FEE_SYS, f"FEE: {card.name}\n\nREVIEWS:\n{body}")
    if out and out.get("review_id") in by_id:
        confusion, ex = out["confusion"].strip(), by_id[out["review_id"]]
    else:
        low = [r for r in examples if r.rating <= 3] or examples
        ex = max(low, key=lambda r: (r.thumbs_up, -abs(len(r.text) - 160)))
        texts = [r.text.lower() for r in examples]
        hidden = sum(bool(re.search(r"hidden|not (clearly )?(shown|displayed|visible)|contract note|deduct|"
                                    r"extra|without (telling|showing)|scam|loot", t)) for t in texts)
        high = sum(bool(re.search(r"high|expensive|costly|too much|excessive|zyada|jyada", t)) for t in texts)
        rivals = sum(bool(re.search(r"zerodha|upstox|angel|dhan|other (apps|brokers|platforms)", t)) for t in texts)
        confusion = (f"{len(examples)} low-rated reviews (1-3★) mention {card.name.lower()}: {high} call the "
                     f"charges too high and {hidden} say deductions were hidden or not shown clearly, so users "
                     "appear to read every deduction on a trade as 'brokerage'.")
        if rivals:
            confusion += f" {rivals} compare Groww's charges with other brokers."
    return FeeIssue(card.id, card.name, len(examples), round(100 * len(examples) / max(n_reviews, 1), 1),
                    confusion, _clean_quote(ex.text, 160), ex.rating)


# --------------------------------------------------------------- pulse ---
_PULSE_SYS = (
    "You write a crisp internal weekly product pulse for the Groww product team from review analysis. "
    "Be specific and factual, no hype, no investment advice. Keep each theme summary under 18 words, the "
    "key observation under 40 words, and each action idea under 18 words, starting with a verb. "
    'Return JSON: {"theme_summaries": ["...", "...", "..."], "key_observation": "...", '
    '"actions": ["...", "...", "..."]}'
)

_OFFLINE_ACTIONS = {
    "App bugs, glitches & performance": "Prioritise crash and lag fixes on the most-reported screens; add a status banner during outages.",
    "Charges, fees & deductions": "Show a charge breakdown before order confirmation and link it from the contract note.",
    "Customer support & issue resolution": "Publish support response-time targets and add ticket status tracking in-app.",
    "Payments, withdrawals & KYC": "Show withdrawal and settlement timelines clearly at the point of request.",
    "Ease of use & features": "Protect the simple core flows when adding new features; run usability checks on changes.",
}


def _offline_summary(theme, by_id: dict[str, Review]) -> str:
    """One-line summary from what the theme's reviews actually say (most frequent matched terms)."""
    from collections import Counter

    from .themes import OFFLINE_THEMES

    rx = OFFLINE_THEMES.get(theme.name)
    if not rx:
        return ""
    terms: Counter = Counter()
    for i in theme.review_ids:
        if i in by_id:
            terms.update({m.group(0).lower().strip() for m in re.finditer(rx, by_id[i].text.lower())})
    top = [t for t, _ in terms.most_common(4)]
    tone = "mostly praise" if theme.avg_rating >= 4 else "mostly complaints" if theme.avg_rating < 3 else "mixed"
    return f"{tone}; users most often mention " + ", ".join(f"'{t}'" for t in top) + "." if top else tone + "."


@dataclass
class Pulse:
    markdown: str
    words: int
    week_ending: str
    top_theme_names: list[str]


def build_pulse(ins: Insights, fee: FeeIssue | None, reviews: list[Review], use_llm: bool = True) -> Pulse:
    by_id = {r.id: r for r in reviews}
    top = ins.top_themes
    facts = []
    for t in top:
        sample = "; ".join(by_id[i].text[:160] for i in t.review_ids[:25] if i in by_id)
        facts.append(f"THEME: {t.name} | {t.count} reviews | avg {t.avg_rating}★ | samples: {sample}")
    fee_line = (f"FEE CONFUSION: {fee.fee_name}, {fee.mentions} reviews ({fee.share_of_reviews}%). {fee.confusion}"
                if fee else "FEE CONFUSION: none detected")
    out = None
    if use_llm and llm.available():
        out = llm.ask_json(_PULSE_SYS, "\n".join(facts + [fee_line, f"TOTAL REVIEWS: {ins.n_reviews}"]))
    if out and len(out.get("theme_summaries", [])) >= len(top) and len(out.get("actions", [])) >= 3:
        summaries, observation, actions = out["theme_summaries"], out["key_observation"], out["actions"][:3]
    else:
        summaries = [_offline_summary(t, by_id) for t in top]
        worst = min(top, key=lambda t: t.avg_rating) if top else None
        observation = (f"'{worst.name}' carries the lowest average rating ({worst.avg_rating}★) among top themes."
                       if worst else "")
        if fee:
            observation += (f" {fee.fee_name} is the most-mentioned fee in low ratings ({fee.mentions} reviews);"
                            " users read every deduction on a trade as brokerage.")
        actions = [_OFFLINE_ACTIONS.get(t.name, f"Investigate root causes behind '{t.name}'.") for t in top][:3]
        while len(actions) < 3:
            actions.append("Track these themes week over week to confirm whether fixes reduce mentions.")

    week_ending = ins.period[1]
    lines = [
        f"## {PRODUCT} Weekly Product Pulse - week ending {week_ending}",
        f"_Source: {ins.n_reviews} Google Play reviews, {ins.period[0]} to {ins.period[1]}"
        + (f" (themes from a random sample of {ins.n_labelled})_" if ins.n_labelled < ins.n_reviews else "_"),
        "",
        "**Top themes**",
    ]
    for i, (t, s) in enumerate(zip(top, summaries), 1):
        pct = round(100 * t.count / max(ins.n_labelled, 1))
        lines.append(f"{i}. **{t.name}** ({t.count} reviews, {pct}%, {t.avg_rating}★)" + (f": {s.strip()}" if s.strip() else ""))
    lines += ["", "**What users are saying**"]
    for q in ins.quotes:
        lines.append(f'> "{q.text}" ({q.rating}★, {q.theme})')
    lines += ["", f"**Key observation:** {observation.strip()}", "", "**Action ideas**"]
    lines += [f"{i}. {a.strip()}" for i, a in enumerate(actions, 1)]
    md = "\n".join(lines)

    # Enforce the 250-word cap: shorten quotes first, then summaries, never the structure.
    if word_count(md) > PULSE_MAX_WORDS:
        md = re.sub(r'> "(.{90,}?)"', lambda m: '> "' + _clean_quote(m.group(1), 110) + '"', md)
    if word_count(md) > PULSE_MAX_WORDS:
        md = re.sub(r"(\d\. \*\*.+?\*\* \(.+?\)): .+", r"\1", md)
    return Pulse(md, word_count(md), week_ending, [t.name for t in top])


# ----------------------------------------------------------- explainer ---
_FEE_EXPLAIN_SYS = (
    "You write a support snippet that explains a fee to customers. Use ONLY the FACTS given; do not add "
    f"numbers or rules that are not in the facts. Write at most {FEE_MAX_BULLETS} short bullet points in a "
    "neutral, facts-only tone (no apologies, no marketing, no advice). Address the specific confusion first. "
    'Return JSON: {"title": "...", "bullets": ["...", "..."]}'
)


@dataclass
class FeeExplainer:
    title: str
    bullets: list[str]
    sources: list[str]
    last_checked: str

    def markdown(self) -> str:
        body = "\n".join(f"- {b}" for b in self.bullets)
        links = "\n".join(f"- {s}" for s in self.sources)
        return f"### {self.title}\n\n{body}\n\n**Sources:**\n{links}\n\n_Last checked: {self.last_checked}_"


def build_fee_explainer(fee: FeeIssue, use_llm: bool = True) -> FeeExplainer:
    card: FeeCard = load_fee_kb()[fee.fee_id]
    out = None
    if use_llm and llm.available():
        facts = "\n".join(f"- {f}" for f in card.facts)
        out = llm.ask_json(_FEE_EXPLAIN_SYS,
                           f"FEE: {card.name}\nUSER CONFUSION: {fee.confusion}\nFACTS:\n{facts}", temperature=0)
    bullets = [b.strip() for b in (out or {}).get("bullets", []) if b.strip()] or card.facts
    title = (out or {}).get("title") or f"{card.name} on {PRODUCT}, explained"
    checked = date.fromisoformat(card.checked).strftime("%d %b %Y")
    return FeeExplainer(title.strip(), bullets[:FEE_MAX_BULLETS], card.sources[:2], checked)
