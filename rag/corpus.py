"""Load the curated corpus and split it into heading-level chunks.

Corpus format (data/corpus/*.md):

    @doc S01
    title: ...
    url: ...
    scheme: large_cap | flexi_cap | mid_cap | elss | general
    checked: YYYY-MM-DD
    ...
    ## Heading
    One fact paragraph.
    @end
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import CORPUS_DIR


@dataclass
class Source:
    id: str
    title: str
    url: str
    publisher: str
    type: str
    scheme: str
    checked: str


@dataclass
class Chunk:
    id: str
    source: Source
    heading: str
    text: str
    tokens: list[str] = field(default_factory=list)

    @property
    def scheme(self) -> str:
        return self.source.scheme


_DOC_RE = re.compile(r"@doc\s+(\S+)\n(.*?)\n@end", re.S)


def _parse_doc(doc_id: str, body: str) -> tuple[Source, list[tuple[str, str]]]:
    meta: dict[str, str] = {}
    lines = body.splitlines()
    i = 0
    while i < len(lines) and lines[i].strip() and not lines[i].startswith("## "):
        key, _, value = lines[i].partition(":")
        meta[key.strip()] = value.strip()
        i += 1
    source = Source(
        id=doc_id,
        title=meta["title"],
        url=meta["url"],
        publisher=meta.get("publisher", ""),
        type=meta.get("type", ""),
        scheme=meta.get("scheme", "general"),
        checked=meta.get("checked", ""),
    )
    sections: list[tuple[str, str]] = []
    heading, buf = None, []
    for line in lines[i:]:
        if line.startswith("## "):
            if heading is not None:
                sections.append((heading, " ".join(buf).strip()))
            heading, buf = line[3:].strip(), []
        elif line.strip():
            buf.append(line.strip())
    if heading is not None:
        sections.append((heading, " ".join(buf).strip()))
    return source, sections


def load_corpus(corpus_dir: Path = CORPUS_DIR) -> tuple[dict[str, Source], list[Chunk]]:
    sources: dict[str, Source] = {}
    chunks: list[Chunk] = []
    for path in sorted(corpus_dir.glob("*.md")):
        for doc_id, body in _DOC_RE.findall(path.read_text(encoding="utf-8")):
            source, sections = _parse_doc(doc_id, body)
            sources[doc_id] = source
            for n, (heading, text) in enumerate(sections, 1):
                chunks.append(Chunk(id=f"{doc_id}-{n}", source=source, heading=heading, text=text))
    return sources, chunks
