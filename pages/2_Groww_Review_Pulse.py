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

st.set_page_config(page_title="Groww Review Pulse", page_icon="📊", layout="wide")
ss = st.session_state
ss.setdefault("result", None)
ss.setdefault("decision", None)     # None | "approved" | "rejected"
ss.setdefault("action_results", [])
ss.setdefault("audit", [])

st.title("Groww Review Pulse")
st.caption("Raw Play Store reviews → weekly product pulse + fee explainer → approval-gated actions "
           "(Google Doc log + Gmail draft)")

# ------------------------------------------------------------------ sidebar --
with st.sidebar:
    st.subheader("1. Reviews input")
    source = st.radio("Source", ["Bundled CSV (last 12 weeks)", "Upload a CSV", "Fetch live from Play Store"])
    weeks = st.slider("Review window (weeks)", 8, 12, 12)
    uploaded = st.file_uploader("CSV with date, rating, text columns", type="csv") if source == "Upload a CSV" else None
    st.divider()
    st.caption(f"Analysis: {'Gemini (' + GEMINI_MODEL + ')' if llm.available() else 'offline keyword mode (no API key)'}")
    st.caption("Actions: " + ("Google Doc + Gmail draft (Apps Script connected)" if secret("GOOGLE_WEBHOOK_URL")
                              else "local doc log + email draft file (no Google connection set)"))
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


if st.button("▶ Run analysis", type="primary"):
    reviews = load_reviews()
    if not reviews:
        st.error("No reviews loaded. Upload a CSV or pick another source.")
    else:
        with st.spinner("Clustering themes, detecting fee confusion, writing outputs…"):
            ss.result = run(reviews, weeks=weeks)
        ss.decision, ss.action_results = None, []
        ss.audit.append(f"Analysis run on {len(ss.result.reviews)} reviews")

res = ss.result
if res is None:
    st.info("Pick a review source in the sidebar and click **Run analysis**.")
    st.stop()

ins = res.insights
tab1, tab2, tab3, tab4 = st.tabs(["① Review intelligence", "② Weekly pulse", "③ Fee explainer",
                                  "④ Approve & log (MCP)"])

# ---------------------------------------------------------------- step 1 --
with tab1:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Reviews analysed", ins.n_reviews)
    c2.metric("Period", f"{ins.period[0]} → {ins.period[1]}")
    c3.metric("Themes found", f"{len(ins.themes)} (max 5)")
    c4.metric("Mode", ins.mode)

    st.subheader("Themes")
    df = pd.DataFrame([{"Theme": t.name, "Reviews": t.count, "Share %": round(100 * t.count / ins.n_reviews, 1),
                        "Avg rating": t.avg_rating, "Top 3": "✅" if i < 3 else ""}
                       for i, t in enumerate(ins.themes)])
    st.dataframe(df, hide_index=True, width="stretch")
    st.bar_chart(df.set_index("Theme")["Reviews"], horizontal=True)

    st.subheader("3 real user quotes (verbatim, PII masked)")
    for q in ins.quotes:
        st.markdown(f'> "{q.text}"  \n> — {q.rating}★, {q.date} · _{q.theme}_')

    st.subheader("Recurring fee confusion")
    if res.fee_issue:
        f = res.fee_issue
        st.warning(f"**{f.fee_name}**: {f.mentions} reviews ({f.share_of_reviews}% of analysed reviews).  \n{f.confusion}")
        st.markdown(f'> "{f.example_quote}" — {f.example_rating}★')
        names = {k: v.name for k, v in load_fee_kb().items()}
        counts = pd.DataFrame([{"Fee": names.get(k, k), "Reviews mentioning": v}
                               for k, v in res.fee_signal.counts.most_common()])
        st.caption(f"Fee mentions detected ({res.fee_signal.generic_count} reviews mention charges/fees in general):")
        st.dataframe(counts, hide_index=True, width="stretch")
    else:
        st.info("No specific fee confusion detected in this window.")

# ---------------------------------------------------------------- step 2 --
with tab2:
    st.markdown(res.pulse.markdown)
    st.caption(f"{res.pulse.words} words (limit 250)")
    st.download_button("Download pulse (.md)", res.pulse.markdown, file_name="weekly_pulse.md")

# ---------------------------------------------------------------- step 3 --
with tab3:
    if res.explainer:
        st.markdown(res.explainer.markdown())
        st.caption(f"{len(res.explainer.bullets)} bullets (limit 6) · grounded only in the official fee card")
        st.download_button("Download explainer (.md)", res.explainer.markdown(), file_name="fee_explainer.md")
    else:
        st.info("No fee issue identified, so no explainer was generated.")

# ---------------------------------------------------------------- step 4 --
with tab4:
    if not res.plan:
        st.info("Nothing to log: outputs are incomplete.")
        st.stop()
    st.markdown(f"The workflow proposes **{len(res.plan)} actions** (planner: _{res.planner}_). "
                "**Nothing runs until you approve.**")
    for i, call in enumerate(res.plan, 1):
        with st.expander(f"Action {i}: `{call['name']}`", expanded=True):
            if call["name"] == "create_email_draft":
                st.markdown(f"**Subject:** {call['args']['subject']}")
                st.text(call["args"]["body"])
                st.caption("Draft only. It will not be sent.")
            else:
                st.json(call["args"])

    if ss.decision is None:
        reviewed = st.checkbox("I have reviewed the pulse, the fee explanation and the actions above.")
        a, b, _ = st.columns([1, 1, 4])
        if a.button("✅ Approve & run", type="primary", disabled=not reviewed):
            ss.decision = "approved"
            ss.action_results = [(call, execute(call, approved=True)) for call in res.plan]
            ss.audit.append("Approved: " + ", ".join(c["name"] for c in res.plan))
            st.rerun()
        if b.button("✖ Reject"):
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
                    st.markdown(f"✉️ Draft ready: [open in Gmail compose]({out['gmail_compose_url']})")
                    st.download_button("Download draft (.eml)", out["eml"], file_name="weekly_pulse_draft.eml")

    with st.expander("Audit log"):
        st.write(ss.audit)
        if res.payload:
            st.download_button("Download record (JSON)", json.dumps(res.payload, indent=2, ensure_ascii=False),
                               file_name="pulse_record.json")
