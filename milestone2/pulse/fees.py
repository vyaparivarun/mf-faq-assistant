"""Fee signal detection in reviews + the fee knowledge base used to ground the explainer."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .config import COMPLAINT_MAX_RATING, FEE_KB
from .reviews import Review

# Specific fee types users mention. Order matters only for ties.
FEE_PATTERNS: dict[str, str] = {
    "dp_charges": r"\bdp\b|\bd\.p\.?\b|depository|demat charge|sell(ing)? charge|charges? (on|for|while|when) sell",
    "brokerage": r"brokerage|hidden charges?|contract note|charges? (are|is) not (shown|displayed|visible)|\b20 ?(rs|rupees|₹)? ?(per|/) ?order|commission on (stock|share|trade)",
    "statutory_charges": r"\bstt\b|stamp duty|transaction charges?|exchange charges?|turnover (fee|charge)",
    "mtf_interest": r"\bmtf\b|margin trad|interest (rate|charged|on)",
    "auto_square_off": r"square[ -]?off|squared off",
    "upi_mandate": r"mandate.{0,40}(charge|brokerage|fee|1 ?%)|(charge|brokerage|fee).{0,40}mandate",
    "exit_load": r"exit[ -]?load",
}
# Generic money-confusion words: counted as fee-related, but don't name a specific fee.
GENERIC_FEE = r"hidden charges?|extra charges?|charges?|fees?|deduct\w*|cut (my )?money|charged"


@dataclass
class FeeCard:
    id: str
    name: str
    checked: str
    sources: list[str]
    facts: list[str]


def load_fee_kb() -> dict[str, FeeCard]:
    cards: dict[str, FeeCard] = {}
    for fid, body in re.findall(r"@fee\s+(\S+)\n(.*?)\n@end", FEE_KB.read_text(encoding="utf-8"), re.S):
        meta: dict[str, str] = {}
        sources, facts = [], []
        for line in body.splitlines():
            if line.startswith("- "):
                facts.append(line[2:].strip())
            elif line.startswith("source:"):
                sources.append(line.split(":", 1)[1].strip())
            elif ":" in line and not line.startswith("facts"):
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        cards[fid] = FeeCard(fid, meta["name"], meta["checked"], sources, facts)
    return cards


@dataclass
class FeeSignal:
    counts: Counter           # fee id -> number of reviews mentioning it
    generic_count: int        # reviews mentioning charges/fees in general
    top_fee: str | None       # the most-mentioned specific fee
    examples: dict[str, list[Review]]


def detect_fee_signals(reviews: list[Review]) -> FeeSignal:
    counts: Counter = Counter()
    examples: dict[str, list[Review]] = {}
    generic = 0
    for r in reviews:
        if r.rating > COMPLAINT_MAX_RATING:  # praise like "brokerage is low" is not confusion
            continue
        t = r.text.lower()
        hit = False
        for fid, rx in FEE_PATTERNS.items():
            if re.search(rx, t):
                counts[fid] += 1
                examples.setdefault(fid, []).append(r)
                hit = True
        if hit or re.search(GENERIC_FEE, t):
            generic += 1
    top = counts.most_common(1)[0][0] if counts else None
    return FeeSignal(counts, generic, top, examples)
