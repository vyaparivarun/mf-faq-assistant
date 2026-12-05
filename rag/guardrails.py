"""Query understanding and safety rules (W1: decide answer vs. refuse).

Everything here is deterministic so the rules are easy to test and explain.
"""
from __future__ import annotations

import re

from .config import OTHER_AMCS, SCHEME_ALIASES

# ---------------------------------------------------------------- PII -------
_PII_PATTERNS = {
    "PAN": re.compile(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b"),
    "Aadhaar": re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "phone number": re.compile(r"(?:\+?91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b"),
    "OTP": re.compile(r"\b(?:otp|one[\s-]?time[\s-]?password)\b\D{0,15}\d{4,8}\b", re.I),
    "account/folio number": re.compile(
        r"\b(?:folio|account|a/c|acct)\s*(?:no\.?|number|#)?\s*[:\-]?\s*\d{5,}", re.I
    ),
    "long account-like number": re.compile(r"\b\d{9,18}\b"),
}


def detect_pii(text: str) -> list[str]:
    """Return the kinds of personal data found in the text (empty if none)."""
    return [kind for kind, rx in _PII_PATTERNS.items() if rx.search(text)]


# ------------------------------------------------------- advice / opinion ---
_ADVICE_RX = re.compile(
    r"\b(should|shall|must) (i|we)\b|\bshould\b.*\b(buy|sell|invest|redeem|switch|hold|exit|stop|start)\b"
    r"|\b(recommend|suggest|advi[cs]e|advisable|opinion)\b"
    r"|\b(best|better|worst|top[- ]?rated|good|great|bad|safe|safer)\b.*\b(fund|scheme|investment|option|choice|time|idea|sip)\b"
    r"|\bis it safe\b|\bvs\.?\b|\bversus\b|\bcompare(d)?\b"
    r"|\b(is|are)\b.*\b(worth|good|safe|better)\b"
    r"|\b(buy|sell|hold)\b\s+(or|now|it|this)\b"
    r"|\bwhich\b.*\b(fund|scheme|one|plan)\b.*\b(choose|pick|invest|go|prefer|should|better|best)\b"
    r"|\bhow much\b.*\b(should|to|can i)\b.*\binvest\b"
    r"|\bmy (portfolio|money|savings|goals?)\b|\ballocate my\b"
    r"|\b(predict|forecast|target|outlook)\b|\bwill\b.*\b(go up|rise|fall|grow|crash|double|give)\b",
    re.I,
)

# ----------------------------------------------------- performance / returns
_PERF_RX = re.compile(
    r"\b(returns?|cagr|xirr|performance|performed|performing|perform|gains? (?:in|over|last)|"
    r"yield|outperform\w*|underperform\w*|beat(?:en|s)? the (?:benchmark|index|market)|"
    r"(?:1|3|5|10)[- ]?(?:y|yr|year)s?\b.*\b(?:return|growth))\b",
    re.I,
)


def is_advice(text: str) -> bool:
    return bool(_ADVICE_RX.search(text))


def is_performance(text: str) -> bool:
    return bool(_PERF_RX.search(text))


# ------------------------------------------------------------- schemes ------
def detect_schemes(text: str) -> list[str]:
    t = text.lower()
    found = []
    for key, aliases in SCHEME_ALIASES.items():
        if any(re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", t) for a in aliases):
            found.append(key)
    return found


def mentions_other_amc(text: str) -> bool:
    t = text.lower()
    return any(re.search(rf"\b{re.escape(a)}\b", t) for a in OTHER_AMCS)


# --------------------------------------------------------------- intents ----
# intent -> (query patterns, heading keywords that answer it)
INTENTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "regular_ter": (r"\b(regular plan|regular)\b.*\b(expense|ter)\b|\b(expense|ter)\b.*\bregular\b|\baudited\b",
                    ("audited expense ratio",)),
    "expense_ratio": (r"\bexpense(s)? ratio\b|\bter\b|\btotal expense\b|\bfees?\b|\bcharges?\b",
                      ("expense ratio",)),
    "exit_load": (r"\bexit[- ]?load\b|\bredemption (charge|fee|penalty)\b|\bpenalty\b", ("exit load",)),
    "entry_load": (r"\bentry[- ]?load\b", ("entry load",)),
    "lock_in_rule": (r"\block[- ]?in\b.*\b(sips?|instal\w*)\b|\b(sips?|instal\w*)\b.*\block[- ]?in\b"
                     r"|\b(redeem|withdraw|sell|exit)\w*\b.*\bbefore\b", ("lock-in rule",)),
    "lock_in": (r"\block[- ]?in\b|\blocked\b|\blockin\b", ("lock-in",)),
    "elss_def": (r"\bwhat (is|are) (an? )?elss\b|\belss\b.*\bmean", ("what is elss",)),
    "sip_def": (r"\bwhat (is|are) (an? )?sips?\b|\bsip\b.*\bmean", ("what is a sip",)),
    "tax": (r"\b80c\b|\btax (benefit|saving|deduction)\b|\bdeduction\b", ("tax benefit", "what is elss")),
    "min_sip": (r"\b(min(imum)?|lowest|least|start)\b.*\bsips?\b|\bsips?\b.*\b(min(imum)?|amount|start|how much)\b",
                ("minimum sip",)),
    "min_lumpsum": (r"\blump ?sum\b|\bone[- ]time\b|\bmin(imum)? (investment|application|purchase|amount)\b"
                    r"|\badditional purchase\b", ("minimum investment",)),
    "min_redemption": (r"\bmin(imum)? (redemption|withdrawal)\b|\bredemption (amount|minimum)\b",
                       ("minimum redemption",)),
    "riskometer": (r"\brisk[- ]?o?[- ]?meter\b|\brisk (level|grade|category|rating)\b|\bhow risky\b",
                   ("riskometer",)),
    "benchmark": (r"\bbenchmark\b|\bindex\b", ("benchmark",)),
    "aum": (r"\baum\b|\bfund size\b|\bassets under management\b|\bcorpus\b", ("aum",)),
    "plans": (r"\bplans?\b|\boptions?\b|\bidcw\b|\bgrowth option\b|\bdirect vs regular\b",
              ("plans and options", "direct plan vs regular")),
    "objective": (r"\bobjective\b|\bgoal of the (fund|scheme)\b", ("investment objective",)),
    "category": (r"\bcategory\b|\btype of (fund|scheme)\b|\bwhat kind\b|\bwhat type\b", ("category",)),
    "allocation": (r"\basset allocation\b", ("asset allocation",)),
    "capital_gains": (r"\bcapital[- ]?gains?\b|\btax statement\b|\bitr\b",
                      ("capital gains statement", "what a capital gains")),
    "statement": (r"\bstatements?\b|\bcas\b|\bconsolidated account\b",
                  ("account statement", "statement types", "consolidated account statement")),
    "nav": (r"\bnav\b|\bnet asset value\b", ("what is nav",)),
    "contact": (r"\bcontact\b|\bcustomer care\b|\btoll[- ]?free\b|\bhelpline\b|\bphone\b",
                ("investor helpline", "investor service")),
    "unsupported": (r"\bfund manager\b|\bmanaged by\b|\bholdings?\b|\btop stocks?\b|\bportfolio of\b",
                    ()),
}

# Intents whose answer depends on which scheme is meant.
SCHEME_SPECIFIC = {"expense_ratio", "regular_ter", "exit_load", "min_sip", "min_lumpsum", "min_redemption",
                   "benchmark", "aum", "objective", "category", "allocation", "entry_load"}
# Of those, the ones that also have a general definition ("What is an exit load?").
DEFINABLE = {"expense_ratio", "exit_load", "entry_load", "benchmark", "category"}

_DEFINITION_RX = re.compile(r"^\s*(what('?s| is| are| does)|define|meaning of|explain|how does|why)\b", re.I)


def detect_intents(text: str) -> list[str]:
    hits = [name for name, (rx, _) in INTENTS.items() if re.search(rx, text, re.I)]
    if "regular_ter" in hits and "expense_ratio" in hits:
        hits.remove("expense_ratio")
    explicit_ter = re.search(r"\bexpense|\bter\b", text, re.I)
    if "expense_ratio" in hits and not explicit_ter and ({"exit_load", "entry_load"} & set(hits)):
        hits.remove("expense_ratio")
    if "lock_in_rule" in hits and "lock_in" in hits:
        hits.remove("lock_in")
    if "sip_def" in hits and "min_sip" in hits:
        hits.remove("min_sip")
    if "capital_gains" in hits and "statement" in hits:
        hits.remove("statement")
    if "min_sip" in hits and "min_lumpsum" in hits and not re.search(r"lump ?sum|one[- ]time", text, re.I):
        hits.remove("min_lumpsum")
    return hits


def is_definition(text: str) -> bool:
    """'What is an exit load?' is a definition; 'What is the exit load?' asks about a specific scheme."""
    return bool(_DEFINITION_RX.search(text)) and not re.search(r"\bthe\b", text, re.I)


def mentions_hdfc(text: str) -> bool:
    return "hdfc" in text.lower()
