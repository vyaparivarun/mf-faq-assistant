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
- **CLI:** `scripts/run_pipeline.py` asks `Approve these actions? [y/N]` in the terminal before doing anything. Answering `n` prints "Blocked" for both actions.
- **Real MCP run (24–25 Dec 2026):** after the human approved, the two tool calls ran through the **Google Docs MCP server** (`update_doc` appended the entry to the *Groww Weekly Product Pulse - Log* Google Doc) and the **Gmail MCP server** (`create_draft` created the draft). Both are in vyaparivarun@gmail.com. See `docs/doc_entry.md` and `docs/email_draft.md`.

The doc record has exactly the fields the brief asks for: `date, top_themes, weekly_pulse, identified_fee_issue, explanation_bullets, source_links`. The email subject is `Weekly Product Pulse + Customer Clarification — Groww, week ending <date>` and the body contains the pulse and the fee snippet. It is a draft only and is never sent.

## Fee issue identified from reviews

**Brokerage, and the other charges deducted on a stock trade.** The run used 10,207 public Google Play reviews from 1 Oct to 23 Dec 2026 (12 weeks), of which 2,969 had 4+ words.

- Among low-rated reviews (1–3★), brokerage was the most-mentioned specific fee, in **52 reviews**. MTF interest came next with 16, then auto square-off with 7 and DP charges with 2.
- Of those 52, **28 call the charges too high** and **14 say deductions were hidden or not shown clearly**. 5 compare Groww with other brokers.
- What users get wrong: they read *every* deduction on a trade (brokerage + DP charge on selling + STT/stamp duty/exchange fees + GST) as "brokerage". They see the total only in the contract note.
  > "Whenever I sell stocks, the per-order charges and other deductions are not clearly displayed." (3★)
- So the explainer (`docs/fee_explainer.md`) separates brokerage (₹20 or 0.1%, min ₹5) from the DP charge on sells, the statutory charges and GST, and points users to the contract note. It cites groww.in/pricing and Groww's help page on contract-note charges.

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
| Fee explainer | `docs/fee_explainer.md` |
| Notes/Doc snippet with the appended entry | `docs/doc_entry.md` (Google Doc) + `logs/product_pulse_log.md` (in-app log) |
| Email draft text | `docs/email_draft.md` (Gmail draft, not sent) |
| Screenshots | `docs/screenshot_1_insights.png` … `docs/screenshot_5_approved.png` |
| Reviews CSV sample | `data/reviews.csv` |
| Source list (6 URLs) | `data/sources.md` |

## Known limits

- Play Store reviews are short and noisy: one-word reviews are dropped, and theme labels come from an LLM, so counts are approximate.
- Fee detection uses a keyword lexicon of Groww fees, so a fee described in very unusual words can be missed.
- Fee facts are a snapshot (checked 24 Dec 2026). Charges change, so re-check `data/fee_kb.md` against groww.in/pricing before reuse.
- Because of Gemini free-tier rate limits, Gemini labels a random sample of up to 900 reviews; percentages refer to that sample. The app retries on rate limits and falls back to offline keyword mode if the API fails.
- The committed deliverables (`docs/`) were generated in offline keyword mode, because the build environment can't reach the Gemini API. The live app uses Gemini, so theme names and wording there will be more specific.
- English-language reviews only.
