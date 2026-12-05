"""Small-corpus retrieval: BM25 over heading-level chunks, plus scheme and intent boosts.

The corpus is ~70 chunks, so a dependency-free BM25 is fast and fully explainable.
Scheme filtering stops facts from one scheme leaking into another scheme's answer.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .corpus import Chunk
from .guardrails import INTENTS

_STOP = set(
    "a an the of for in on to is are was be what whats which how do does i my me can it its this that "
    "and or with by from at as about please tell much any there".split()
)

# Normalise common variants so the user's wording meets the corpus wording.
_SYNONYMS = [
    (r"\bter\b", "expense ratio"),
    (r"\brisk[- ]?o[- ]?meter\b", "riskometer"),
    (r"\block[- ]in\b|\blockin\b", "lock-in lockin"),
    (r"\bfund size\b", "aum"),
    (r"\blump ?sum\b|\bone[- ]time\b", "lumpsum minimum investment"),
    (r"\bcas\b", "consolidated account statement"),
    (r"\bcapital[- ]gains?\b", "capital gains statement"),
]


def tokenize(text: str) -> list[str]:
    t = text.lower().replace("lock-in", "lockin")
    return [w for w in re.findall(r"[a-z0-9₹]+", t) if w not in _STOP]


def expand_query(q: str) -> str:
    out = q
    for rx, extra in _SYNONYMS:
        if re.search(rx, q, re.I):
            out += " " + extra
    return out


@dataclass
class Hit:
    chunk: Chunk
    score: float
    bm25: float
    intent_match: bool


class Retriever:
    def __init__(self, chunks: list[Chunk], k1: float = 1.4, b: float = 0.6):
        self.chunks = chunks
        self.k1, self.b = k1, b
        for c in chunks:
            c.tokens = tokenize(f"{c.heading} {c.heading} {c.text}")
        self.avgdl = sum(len(c.tokens) for c in chunks) / max(len(chunks), 1)
        df: Counter[str] = Counter()
        for c in chunks:
            df.update(set(c.tokens))
        n = len(chunks)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def _bm25(self, q_tokens: list[str], c: Chunk) -> float:
        tf = Counter(c.tokens)
        dl = len(c.tokens)
        s = 0.0
        for w in q_tokens:
            if w not in tf:
                continue
            f = tf[w]
            s += self.idf.get(w, 0.0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s

    def search(
        self,
        query: str,
        schemes: list[str],
        intents: list[str],
        definition: bool = False,
        k: int = 3,
    ) -> list[Hit]:
        q_tokens = tokenize(expand_query(query))
        heading_keys = [kw for it in intents for kw in INTENTS[it][1]]
        hits: list[Hit] = []
        for c in self.chunks:
            # Never mix schemes: a scheme-tagged chunk is eligible only if that scheme was asked about.
            if c.scheme != "general" and c.scheme not in schemes:
                continue
            bm = self._bm25(q_tokens, c)
            heading = c.heading.lower()
            intent_match = any(kw in heading for kw in heading_keys)
            score = bm
            if intent_match:
                score += 8.0
            if schemes and c.scheme in schemes:
                score += 3.0
            if definition and c.scheme == "general":
                score += 4.0
            if c.source.type == "scheme_page":
                score += 0.5  # prefer the live scheme page over older PDFs for current facts
            hits.append(Hit(c, score, bm, intent_match))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:k]
