"""End-to-end flow: guardrails -> route -> retrieve -> generate -> format with one citation."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache

from . import guardrails as g
from .config import (
    EDUCATION_SOURCE,
    FACTSHEET_INDEX_SOURCE,
    FUND_FACTS_SOURCE,
    SCHEME_PAGE_SOURCE,
    SCHEMES,
    TER_INDUSTRY_SOURCE,
)
from .corpus import Source, load_corpus
from .generator import generate
from .retriever import Retriever

MIN_BM25_NO_INTENT = 4.0  # without a recognised intent we need real keyword overlap

SCHEME_LIST = ", ".join(SCHEMES.values())


@dataclass
class Answer:
    text: str                 # the answer body (<= 3 sentences)
    source: Source            # exactly one citation
    kind: str                 # fact | refusal_advice | refusal_performance | pii | clarify | out_of_scope | not_found
    mode: str = "rule"        # gemini | extractive | rule
    debug: dict = field(default_factory=dict)

    @property
    def last_updated(self) -> str:
        return date.fromisoformat(self.source.checked).strftime("%d %b %Y")

    def render_markdown(self) -> str:
        return (
            f"{self.text}\n\n"
            f"**Source:** [{self.source.title}]({self.source.url})  \n"
            f"_Last updated from sources: {self.last_updated}_"
        )

    def render_plain(self) -> str:
        return f"{self.text}\nSource: {self.source.url}\nLast updated from sources: {self.last_updated}"


@lru_cache(maxsize=1)
def _index() -> tuple[dict[str, Source], Retriever]:
    sources, chunks = load_corpus()
    return sources, Retriever(chunks)


def answer(question: str, use_llm: bool = True) -> Answer:
    sources, retriever = _index()
    q = question.strip()

    # 1. PII: refuse before anything else. The text is not stored or sent to the LLM.
    pii = g.detect_pii(q)
    if pii:
        return Answer(
            "For your safety, please don't share personal details such as PAN, Aadhaar, account or folio "
            "numbers, OTPs, email addresses or phone numbers. I don't need them to answer, and your message "
            "was not saved or sent anywhere. Please ask your question again without them.",
            sources[EDUCATION_SOURCE], "pii", debug={"pii": pii},
        )

    schemes = g.detect_schemes(q)
    intents = g.detect_intents(q)

    # 2. Advice / opinion / comparison -> polite refusal with an educational link.
    if g.is_advice(q):
        return Answer(
            "I can only share factual information about mutual fund schemes, so I can't advise whether to buy, "
            "sell, hold or choose a fund. For decisions like this, you could read AMFI's investor education "
            "guide or speak to a SEBI-registered investment adviser.",
            sources[EDUCATION_SOURCE], "refusal_advice",
        )

    # 3. Performance / returns -> no numbers, link to the official factsheet.
    if g.is_performance(q):
        if len(schemes) == 1:
            src = sources[FUND_FACTS_SOURCE[schemes[0]]]
            name = SCHEMES[schemes[0]]
            text = (f"I don't compute or compare returns. For the official performance of {name}, please see "
                    f"its latest Fund Facts document from HDFC Mutual Fund.")
        else:
            src = sources[FACTSHEET_INDEX_SOURCE]
            text = ("I don't compute or compare returns. Official scheme performance is published in "
                    "HDFC Mutual Fund's monthly factsheets.")
        return Answer(text, src, "refusal_performance")

    # 4. Scope checks.
    if g.mentions_other_amc(q) and not g.mentions_hdfc(q):
        return Answer(
            f"I only cover four HDFC Mutual Fund schemes: {SCHEME_LIST}. For other fund houses, AMFI "
            "publishes the expense ratio of every scheme, and each AMC's own website has its scheme documents.",
            sources[TER_INDUSTRY_SOURCE], "out_of_scope",
        )
    if len(schemes) > 1:
        return Answer(
            "Please ask about one scheme at a time so I can give you a single, clearly sourced fact. "
            f"I cover {SCHEME_LIST}.",
            sources[FACTSHEET_INDEX_SOURCE], "clarify",
        )
    if "unsupported" in intents:
        src = sources[SCHEME_PAGE_SOURCE[schemes[0]]] if schemes else sources[FACTSHEET_INDEX_SOURCE]
        return Answer(
            "That detail is not in my verified sources, because it changes often. Please check the official "
            "page linked below for the latest information.",
            src, "not_found",
        )

    definition = g.is_definition(q)
    specific = set(intents) & g.SCHEME_SPECIFIC
    needs_scheme = bool(specific) and not (definition and specific <= g.DEFINABLE)
    if needs_scheme and not schemes:
        if g.mentions_hdfc(q):
            return Answer(
                f"That scheme is outside my current scope. I cover {SCHEME_LIST}; other HDFC schemes are "
                "listed on HDFC Mutual Fund's factsheets page.",
                sources[FACTSHEET_INDEX_SOURCE], "out_of_scope",
            )
        return Answer(
            f"Which scheme do you mean? I can answer for {SCHEME_LIST}.",
            sources[FACTSHEET_INDEX_SOURCE], "clarify",
        )

    # 5. Retrieve and answer.
    hits = retriever.search(q, schemes, intents, definition=definition)
    top = hits[0] if hits else None
    grounded = top is not None and (top.intent_match or (not intents and top.bm25 >= MIN_BM25_NO_INTENT))
    if not grounded:
        src = sources[SCHEME_PAGE_SOURCE[schemes[0]]] if schemes else sources[FACTSHEET_INDEX_SOURCE]
        return Answer(
            "I couldn't find that fact in my official sources. I answer factual questions such as expense "
            "ratio, exit load, minimum SIP, lock-in, riskometer, benchmark and how to download statements.",
            src, "not_found", debug={"intents": intents, "schemes": schemes},
        )

    text, used, mode = generate(q, hits, use_llm=use_llm)
    return Answer(
        text, used.chunk.source, "fact", mode=mode,
        debug={"intents": intents, "schemes": schemes, "chunks": [(h.chunk.id, round(h.score, 2)) for h in hits]},
    )
