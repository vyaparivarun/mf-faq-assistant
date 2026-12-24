# Mutual Fund Facts Assistant (Facts-only Q&A)

A small RAG assistant that answers **factual** questions about selected mutual fund schemes, such as the expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark and how to download statements. It uses **only official public pages** from the AMC, SEBI and AMFI. Every answer is at most 3 sentences, carries **one source link**, and ends with "Last updated from sources: <date>". It gives **no advice**.

> Facts-only. No investment advice.

**Live app:** https://mf-faq-assistant.streamlit.app

> **Milestone 2 (Groww Review Pulse)** is the second page of the same app,
> https://mf-faq-assistant.streamlit.app/Groww_Review_Pulse. Its code and README are in [`milestone2/`](milestone2/README.md).

## Scope

| | |
|---|---|
| **Product context** | Groww (milestone product) |
| **AMC** | HDFC Mutual Fund |
| **Schemes (4)** | HDFC Large Cap Fund (large-cap), HDFC Flexi Cap Fund (flexi-cap), HDFC Mid Cap Fund (mid-cap), HDFC ELSS Tax Saver Fund (ELSS) |
| **Corpus** | 21 official pages: 4 scheme pages, 4 KIMs, 4 Fund Facts, the HDFC MF factsheets, statement and capital-gains guides, 2 SEBI riskometer circular pages, and 3 AMFI investor-education/TER pages. See [`docs/sources.md`](docs/sources.md) / [`data/sources.csv`](data/sources.csv) |
| **Facts covered** | Expense ratio (current and audited, Direct and Regular), exit load, entry load, minimum SIP, minimum lumpsum, minimum redemption, lock-in (including the SIP-instalment rule), riskometer, benchmark, AUM, plans and options, objective, 80C benefit, account statement, capital-gains statement, CAS, helpline, and definitions (TER, exit load, ELSS, SIP, NAV, riskometer, Direct vs Regular) |

## How it works

```
question ─► 1. PII check ──► block (PAN / Aadhaar / phone / email / OTP / folio / account no.)
          ─► 2. advice / comparison? ──► polite refusal + AMFI education link
          ─► 3. returns / performance? ──► no numbers, link the scheme's official Fund Facts
          ─► 4. scope: other AMC / other HDFC scheme / two schemes / scheme missing ──► out-of-scope or clarify
          ─► 5. detect scheme + fact asked (intent)
          ─► 6. retrieve: BM25 over 80 heading-level chunks, filtered to that scheme (+ general docs),
                boosted when the chunk heading matches the fact asked
          ─► 7. grounded? (heading match, or strong keyword match) else "not in my sources"
          ─► 8. generate: Gemini rewrites the fact in ≤3 sentences from the top 3 chunks
                (falls back to returning the chunk's own sentences if no key or API error)
          ─► 9. code attaches exactly one citation (the chunk's page) + "Last updated from sources"
```

Design choices, mapped to the skills being tested:

- **W1, thinking like a model.** Deterministic routing decides whether to answer or refuse *before* any retrieval. The assistant identifies the exact fact (intent) and the scheme. It asks a clarifying question when a scheme-specific fact has no scheme ("Expense ratio?"). It also separates definitions ("What is an exit load?") from scheme facts ("What is the exit load?").
- **W2, prompting.** [`rag/generator.py`](rag/generator.py) has a short rule-list system prompt: context-only, ≤3 sentences, name the scheme, keep numbers verbatim, no advice, no URLs. The model returns JSON with the chunk id it used. The link is added by code, so the model can't invent or misquote URLs. Refusals are fixed, polite templates.
- **W3, RAG.** The corpus is a small set of curated fact snapshots of each official page, one fact per `##` section. Each section becomes one chunk and keeps its page URL and check date. Retrieval filters by scheme, so one scheme's numbers never leak into another scheme's answer.

## Setup

```bash
git clone <your-repo> && cd mf-faq-assistant
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Optional, but recommended: free Gemini key from https://aistudio.google.com/apikey
export GEMINI_API_KEY=your-key                          # Windows: set GEMINI_API_KEY=your-key

streamlit run app.py
```

Without a key the app still works in **offline extractive mode**: it returns the matching official sentences verbatim. The sidebar shows which mode is active.

**Deploy (free):** push to GitHub → [share.streamlit.io](https://share.streamlit.io) → New app → `app.py`. Then add `GEMINI_API_KEY = "..."` under *Advanced settings → Secrets*.

**Useful commands**

```bash
pytest -q                                   # 35 behaviour tests (facts, refusals, PII, citations, ≤3 sentences)
python scripts/make_deliverables.py         # regenerate sources.csv, docs/sources.md, docs/sample_qa.md
python scripts/check_sources.py             # verify every source URL still resolves
```

## Project layout

```
app.py                    Streamlit UI (welcome line, 3 examples, disclaimer, chat)
rag/config.py             scope, scheme aliases, special source ids, model name
rag/corpus.py             loads data/corpus/*.md into heading-level chunks
rag/guardrails.py         PII, advice, performance, scheme and intent detection
rag/retriever.py          BM25 + scheme filter + intent boost
rag/generator.py          Gemini prompt, extractive fallback, ≤3-sentence clamp
rag/pipeline.py           routing and the final Answer (text + 1 source + last updated)
data/corpus/*.md          curated fact snapshots of the 21 official pages
data/sources.csv          source list (deliverable)
docs/sample_qa.md         10 sample queries with answers + links (deliverable)
docs/disclaimer.md        disclaimer snippet used in the UI (deliverable)
tests/test_pipeline.py    behaviour tests
```

## Privacy

- No login and no forms. The app never asks for PAN, Aadhaar, account or folio numbers, OTPs, email or phone numbers.
- Messages containing those patterns are blocked **before** retrieval or any LLM call. They are shown in the chat as "[message hidden]" and are not kept.
- Chat history lives only in the browser session (`st.session_state`). Nothing is written to disk or logged.

## Known limits

- **Snapshot data.** Facts were captured from the official pages on **05 Dec 2026**. TER, AUM and riskometer change monthly, so run `check_sources.py` and update `data/corpus/*.md` before a demo. The "Last updated" line shows the capture date.
- **Curated, not crawled.** The HDFC scheme pages are JavaScript-rendered and the KIM/SID PDFs are long, so the corpus stores a concise fact snapshot of each page rather than raw scraped text. Each snapshot sentence restates a value shown on the linked page.
- **Two kinds of TER.** The scheme page shows the latest TER, while the KIM shows the audited TER for the last financial year. Both are kept and labelled. Regular-plan TER is answered from the KIM, and the Mid Cap KIM figure is for FY 2024-25.
- **Narrow scope.** It covers 4 HDFC schemes only. Other schemes and AMCs get an out-of-scope reply with an official link. Fund managers and holdings are deliberately excluded because they change often, and the sources disagreed.
- **One scheme per question.** "Large Cap vs Flexi Cap" is treated as a comparison and politely declined, so that every answer has a single source.
- **Rule-based routing.** Keyword and regex rules can miss unusual phrasings, such as advice asked very indirectly. The LLM prompt adds a second layer, but it is not a perfect classifier.
- **English only.**
- **SIP details.** The corpus has no SIP frequencies or instalment dates.

## Disclaimer

This assistant provides factual information from official public sources only. It does not provide investment advice, recommendations or return calculations. Mutual fund investments are subject to market risks; read all scheme related documents carefully.
