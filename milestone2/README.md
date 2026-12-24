# Groww Review Pulse

An AI workflow that turns raw **Groww Play Store reviews** into:

1. a **weekly internal product pulse** (≤250 words) for the product team,
2. a **standardised fee explainer** (≤6 bullets, 2 official links, "Last checked") for the support team, about the fee users are most confused by in the reviews,
3. **approval-gated actions**: append the record to a notes doc and create an email draft. Nothing runs until a human approves, and nothing is ever sent.

**Live app:** https://mf-faq-assistant.streamlit.app/Groww_Review_Pulse (second page of the course app; Milestone 1 stays on the home page)

**Code:** this `milestone2/` folder of https://github.com/vyaparivarun/mf-faq-assistant

## How it works

```
data/reviews.csv (last 8–12 weeks of public Play Store reviews, PII masked)
   │
   ▼  Step 1 · Review intelligence  (pulse/themes.py, pulse/fees.py)
   │   • Gemini discovers ≤5 themes from a sample, then labels every review in batches
   │   • themes ranked by volume → top 3
   │   • 3 real quotes: the LLM never writes them; code copies them verbatim from the CSV
   │   • fee lexicon counts which specific fee reviews mention → most-mentioned = fee issue
   │     Gemini summarises what users misunderstand about it
   │
   ▼  Step 2 · Weekly pulse  (pulse/generate.py)
   │   • Gemini writes short theme summaries, a key observation, 3 action ideas (JSON)
   │   • code assembles the fixed template, inserts the quotes, enforces ≤250 words
   │
   ▼  Step 3 · Fee explainer  (RAG over data/fee_kb.md)
   │   • retrieves the official fee card matching the detected fee
   │   • Gemini rewrites ONLY those facts into ≤6 neutral bullets, confusion first
   │   • code adds the card's 2 official source links + "Last checked"
   │
   ▼  Step 4 · MCP actions with approval gate  (pulse/actions.py)
       • Gemini function calling proposes tool calls: append_to_doc, create_email_draft
       • the app shows every action and its full content → [✅ Approve & run] / [✖ Reject]
       • execute() refuses to run anything unless approved=True
       • after approval: Google Doc append + Gmail draft (via Apps Script), or a local doc
         log + .eml draft / Gmail compose link when Google isn't connected
```

## Where MCP approval happens

- **In the app:** tab **④ Approve & log (MCP)**. You see the proposed tool calls, the exact JSON record and the email draft. The **Approve & run** button stays disabled until you tick *"I have reviewed…"*. **Reject** runs nothing. Every decision is written to an audit log.
- **In code:** `pulse/actions.py → execute(call, approved)` returns *"Blocked: this action needs human approval"* unless `approved=True`. This is unit-tested in `tests/test_pipeline.py`.
- **CLI:** `scripts/run_pipeline.py` asks `Approve these actions? [y/N]` in the terminal before doing anything.

The doc record has exactly the fields the brief asks for: `date, top_themes, weekly_pulse, identified_fee_issue, explanation_bullets, source_links`. The email subject is `Weekly Product Pulse + Customer Clarification — Groww, week ending <date>` and the body contains the pulse and the fee snippet. It is a draft only and is never sent.

## Fee issue identified from reviews

_Filled in after the run on the real review data._

## Run it

```bash
git clone https://github.com/vyaparivarun/mf-faq-assistant && cd mf-faq-assistant
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY=your-key          # optional: without it the app runs in offline keyword mode
streamlit run app.py        # open the 'Groww Review Pulse' page in the sidebar
# or standalone: streamlit run milestone2/app.py
```

- **Reviews:** `milestone2/data/reviews.csv` is refreshed by a GitHub Action (`.github/workflows/fetch_reviews.yml` at the repo root) using `google-play-scraper`. It keeps the last 12 weeks, has no reviewer names, and masks phone numbers, emails and PANs. In the app you can also upload any CSV with `date, rating, text` columns, or fetch live.
- **Real Google Doc + Gmail draft (optional, about 5 minutes):** follow the steps at the top of `scripts/google_apps_script.gs`, then add `GOOGLE_WEBHOOK_URL` and `GOOGLE_WEBHOOK_TOKEN` to Streamlit secrets (see `secrets.toml.example`).
- **Tests:** `pytest -q` runs offline on synthetic fixtures. It checks the theme limits, that quotes are real, the 250-word cap, the bullet and source rules, the payload fields and that approval blocks actions.

## Deliverables

| Deliverable | File |
|---|---|
| Working prototype | Streamlit app (link above) |
| Weekly product pulse | `docs/weekly_pulse.md` |
| Notes/Doc snippet with the appended entry | `docs/doc_entry.md` (+ screenshot) |
| Email draft text | `docs/email_draft.md` (+ screenshot) |
| Reviews CSV sample | `data/reviews.csv` |
| Source list | `data/sources.md` |

## Known limits

- Play Store reviews are short and noisy: one-word reviews are dropped, and theme labels come from an LLM, so counts are approximate.
- Fee detection uses a keyword lexicon of Groww fees, so a fee described in very unusual words can be missed.
- Fee facts are a snapshot (checked 24 Dec 2026). Charges change, so re-check `data/fee_kb.md` against groww.in/pricing before reuse.
- Gemini free-tier rate limits can slow a run of about 2,000 reviews. The app falls back to offline mode if the API fails.
- English-language reviews only.
