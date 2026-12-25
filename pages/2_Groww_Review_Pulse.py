"""Milestone 2 page: Groww Review Pulse (code lives in milestone2/)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "milestone2"))


import json

import pandas as pd
import streamlit as st

from pulse import llm
from pulse.actions import execute
from pulse.config import GEMINI_MODEL, PLAY_STORE_URL, REVIEWS_CSV, secret
from pulse.fees import load_fee_kb
from pulse.pipeline import run
from pulse.reviews import parse_csv
from pulse.trends import movers, rating_mix, theme_weekly, weekly_health

st.set_page_config(page_title="Groww Review Pulse", page_icon="📊", layout="wide")

# --- light styling: cards, readable quotes, mobile-friendly spacing --------------------------
st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1200px;}
.card {border: 1px solid rgba(128,128,128,.25); border-radius: 12px; padding: 14px 16px; margin-bottom: 12px;}
.card h4 {margin: 0 0 6px 0; font-size: 1rem;}
.muted {opacity: .7; font-size: .85rem;}
.quote {border-left: 4px solid #00b386; padding: 8px 12px; margin: 8px 0; border-radius: 6px;
        background: rgba(0,179,134,.06); overflow-wrap: anywhere;}
.step {display:inline-block; padding: 4px 10px; border-radius: 999px; margin: 2px 4px 2px 0;
       background: rgba(0,179,134,.12); font-size: .85rem;}
@media (max-width: 640px) {
  .block-container {padding-left: .8rem; padding-right: .8rem; padding-top: 1rem;}
  h1 {font-size: 1.6rem !important;}
  [data-testid="stMetricValue"] {font-size: 1.3rem;}
  .stTabs [data-baseweb="tab"] {padding: 6px 8px; font-size: .85rem;}
}
</style>
""", unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("result", None)
ss.setdefault("decision", None)     # None | "approved" | "rejected"
ss.setdefault("action_results", [])
ss.setdefault("audit", [])

st.title("📊 Groww Review Pulse")
st.markdown("Turns real **Google Play reviews** into a weekly note for the product team and a clear fee "
            "explanation for support. **Nothing is saved or drafted until you approve.**")
st.markdown('<span class="step">① Read reviews</span><span class="step">② Find themes & fee confusion</span>'
            '<span class="step">③ Write pulse + explainer</span><span class="step">④ You approve → Doc + email draft</span>',
            unsafe_allow_html=True)

# ------------------------------------------------------------------ sidebar --
with st.sidebar:
    st.subheader("Reviews input")
    source = st.radio("Source", ["Bundled CSV (last 12 weeks)", "Upload a CSV", "Fetch live from Play Store"])
    weeks = st.slider("Review window (weeks)", 8, 12, 12)
    uploaded = st.file_uploader("CSV with date, rating, text columns", type="csv") if source == "Upload a CSV" else None
    st.divider()
    st.caption(f"🧠 Analysis: {'Gemini (' + GEMINI_MODEL + ')' if llm.available() else 'offline keyword mode'}")
    st.caption("🔌 Actions: " + ("Google Doc + Gmail draft" if secret("GOOGLE_WEBHOOK_URL")
                                 else "local doc log + email draft file"))
    st.caption(f"[Groww on Google Play]({PLAY_STORE_URL})")


@st.cache_data(show_spinner=False, ttl=3600)
def live_csv(w: int) -> str:
    from pulse.playstore import fetch, to_csv

    return to_csv(fetch(weeks=w, max_reviews=3000))


def load_reviews():
    if source == "Upload a CSV":
        return parse_csv(uploaded.getvalue()) if uploaded else []
    if source == "Fetch live from Play Store":
        with st.spinner("Fetching public reviews from Google Play…"):
            return parse_csv(live_csv(weeks))
    return parse_csv(REVIEWS_CSV.read_bytes()) if REVIEWS_CSV.exists() else []


if st.button("▶ Run analysis", type="primary", width="stretch"):
    reviews = load_reviews()
    if not reviews:
        st.error("No reviews loaded. Upload a CSV or pick another source in the sidebar (☰ on mobile).")
    else:
        with st.spinner("Reading reviews, clustering themes, writing outputs… (up to a minute with Gemini)"):
            ss.result = run(reviews, weeks=weeks)
        ss.decision, ss.action_results = None, []
        ss.audit.append(f"Analysis run on {len(ss.result.reviews)} reviews")

res = ss.result
if res is None:
    st.info("👆 Click **Run analysis** to start. It uses the bundled 12-week review file by default "
            "(change the source in the sidebar).")
    st.stop()

ins = res.insights
reviews = res.reviews
neg_share = round(100 * sum(r.rating <= 2 for r in reviews) / max(len(reviews), 1))
avg = round(sum(r.rating for r in reviews) / max(len(reviews), 1), 2)

tab0, tab1, tab2, tab3, tab4 = st.tabs(["🏠 Overview", "🔎 Insights", "📝 Weekly pulse", "💸 Fee explainer",
                                        "✅ Approve & log"])

# --------------------------------------------------------------- overview --
with tab0:
    c1, c2 = st.columns(2)
    c1.metric("Reviews analysed", f"{ins.n_reviews:,}", help="Reviews with 4+ words in the window")
    c2.metric("Average rating", f"{avg}★")
    c3, c4 = st.columns(2)
    c3.metric("Negative (1–2★)", f"{neg_share}%")
    c4.metric("Fee complaints", res.fee_issue.mentions if res.fee_issue else 0,
              help="Low-rated reviews naming the top fee")
    st.caption(f"Period: {ins.period[0]} → {ins.period[1]} · analysis mode: {ins.mode}")

    st.markdown("#### What matters this week")
    worst = min(ins.top_themes, key=lambda t: t.avg_rating) if ins.top_themes else None
    mv = movers(ins, reviews)
    rising = mv.iloc[0] if not mv.empty and mv.iloc[0]["Change (pts)"] > 0 else None
    bullets = []
    if worst:
        bullets.append(f"😟 **Biggest pain:** {worst.name} — {worst.count} reviews averaging **{worst.avg_rating}★**.")
    if rising is not None:
        bullets.append(f"📈 **Rising:** {rising['Theme']} is up **{rising['Change (pts)']} pts** in the last 4 weeks.")
    if res.fee_issue:
        bullets.append(f"💸 **Fee confusion:** {res.fee_issue.fee_name} ({res.fee_issue.mentions} low-rated reviews).")
    best = max(ins.top_themes, key=lambda t: t.avg_rating) if ins.top_themes else None
    if best:
        bullets.append(f"💚 **What users love:** {best.name} ({best.avg_rating}★) — protect it.")
    st.markdown("\n".join(f"- {b}" for b in bullets))

    st.markdown("#### Rating trend by week")
    wh = weekly_health(reviews)
    if not wh.empty:
        st.line_chart(wh[["Avg rating"]], height=220)
        st.caption("Share of negative (1–2★) reviews by week:")
        st.bar_chart(wh[["Negative %"]], height=200, color="#e5484d")

# --------------------------------------------------------------- insights --
with tab1:
    st.markdown("#### Themes (max 5)")
    for i, t in enumerate(ins.themes):
        pct = round(100 * t.count / max(ins.n_labelled, 1), 1)
        tag = "⭐ Top 3" if i < 3 else ""
        mood = "🟢" if t.avg_rating >= 4 else "🔴" if t.avg_rating < 3 else "🟡"
        st.markdown(f'<div class="card"><h4>{mood} {t.name} <span class="muted">{tag}</span></h4>'
                    f'<span class="muted">{t.count} reviews · {pct}% · avg {t.avg_rating}★</span></div>',
                    unsafe_allow_html=True)
        st.progress(min(pct / 100 * 2, 1.0))

    st.markdown("#### What's rising or falling (last 4 weeks vs before)")
    if not mv.empty:
        st.dataframe(mv, hide_index=True, width="stretch")
    tw = theme_weekly(ins, reviews)
    if not tw.empty:
        st.caption("Weekly share of each top theme (%):")
        st.line_chart(tw, height=240)

    st.markdown("#### Rating mix")
    st.bar_chart(rating_mix(reviews), height=200, horizontal=True)

    st.markdown("#### 3 real user quotes")
    for q in ins.quotes:
        st.markdown(f'<div class="quote">“{q.text}”<br><span class="muted">{q.rating}★ · {q.date} · {q.theme}</span></div>',
                    unsafe_allow_html=True)

    st.markdown("#### 💸 Fee confusion spotlight")
    if res.fee_issue:
        f = res.fee_issue
        st.warning(f"**{f.fee_name}** — {f.confusion}")
        st.markdown(f'<div class="quote">“{f.example_quote}”<br><span class="muted">{f.example_rating}★</span></div>',
                    unsafe_allow_html=True)
        names = {k: v.name for k, v in load_fee_kb().items()}
        counts = pd.DataFrame([{"Fee": names.get(k, k), "Low-rated reviews": v}
                               for k, v in res.fee_signal.counts.most_common()])
        if not counts.empty:
            st.bar_chart(counts.set_index("Fee"), height=220, horizontal=True)
    else:
        st.info("No specific fee confusion detected in this window.")

# ---------------------------------------------------------------- step 2 --
with tab2:
    st.markdown(f'<div class="card">', unsafe_allow_html=True)
    st.markdown(res.pulse.markdown)
    st.markdown("</div>", unsafe_allow_html=True)
    st.caption(f"{res.pulse.words} words (limit 250)")
    st.download_button("⬇ Download pulse (.md)", res.pulse.markdown, file_name="weekly_pulse.md", width="stretch")

# ---------------------------------------------------------------- step 3 --
with tab3:
    if res.explainer:
        st.markdown(res.explainer.markdown())
        st.caption(f"{len(res.explainer.bullets)} bullets (limit 6) · uses only Groww's official fee facts")
        st.code("\n".join(f"• {b}" for b in res.explainer.bullets), language=None)
        st.caption("☝ Copy-ready support snippet (use the copy icon).")
        st.download_button("⬇ Download explainer (.md)", res.explainer.markdown(), file_name="fee_explainer.md",
                           width="stretch")
    else:
        st.info("No fee issue identified, so no explainer was generated.")

# ---------------------------------------------------------------- step 4 --
with tab4:
    if not res.plan:
        st.info("Nothing to log: outputs are incomplete.")
        st.stop()
    st.markdown(f"The workflow wants to run **{len(res.plan)} actions** (planner: _{res.planner}_). "
                "**Nothing happens until you approve.**")
    for i, call in enumerate(res.plan, 1):
        label = "📄 Add entry to notes doc" if call["name"] == "append_to_doc" else "✉️ Create email draft (not sent)"
        with st.expander(f"Action {i}: {label}  ·  `{call['name']}`", expanded=(i == 2)):
            if call["name"] == "create_email_draft":
                st.markdown(f"**Subject:** {call['args']['subject']}")
                st.text(call["args"]["body"])
            else:
                st.json(call["args"], expanded=False)

    if ss.decision is None:
        reviewed = st.checkbox("I have reviewed the pulse, the fee explanation and both actions.")
        a, b = st.columns(2)
        if a.button("✅ Approve & run", type="primary", disabled=not reviewed, width="stretch"):
            ss.decision = "approved"
            ss.action_results = [(call, execute(call, approved=True)) for call in res.plan]
            ss.audit.append("Approved: " + ", ".join(c["name"] for c in res.plan))
            st.rerun()
        if b.button("✖ Reject", width="stretch"):
            ss.decision = "rejected"
            ss.audit.append("Rejected: no actions run")
            st.rerun()
    elif ss.decision == "rejected":
        st.error("Rejected. No document was changed and no draft was created.")
        if st.button("Review again"):
            ss.decision = None
            st.rerun()
    else:
        st.success("Approved. Results:")
        for call, out in ss.action_results:
            if not out.get("ok"):
                st.error(f"`{call['name']}` failed: {out.get('error')}")
                continue
            if call["name"] == "append_to_doc":
                if out.get("doc_url"):
                    st.markdown(f"📄 Appended to Google Doc: [open]({out['doc_url']})")
                else:
                    st.markdown(f"📄 Appended to `{out['target']}`:")
                    st.code(out["entry"], language="markdown")
            else:
                if out.get("drafts_url"):
                    st.markdown(f"✉️ Gmail draft created: [open drafts]({out['drafts_url']})")
                else:
                    st.link_button("✉️ Open draft in Gmail", out["gmail_compose_url"], width="stretch")
                    st.download_button("⬇ Download draft (.eml)", out["eml"], file_name="weekly_pulse_draft.eml",
                                       width="stretch")

    with st.expander("Audit log"):
        st.write(ss.audit)
        if res.payload:
            st.download_button("⬇ Download record (JSON)", json.dumps(res.payload, indent=2, ensure_ascii=False),
                               file_name="pulse_record.json")
