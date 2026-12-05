"""Streamlit UI for the facts-only Mutual Fund FAQ assistant.

Run:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from rag import answer
from rag.config import GEMINI_MODEL, SCHEMES, get_api_key
from rag.guardrails import detect_pii

DISCLAIMER = "Facts-only. No investment advice."
# (button label, question sent)
EXAMPLES = [
    ("Expense ratio of HDFC Flexi Cap?", "What is the expense ratio of HDFC Flexi Cap Fund?"),
    ("ELSS lock-in period?", "What is the lock-in period of HDFC ELSS Tax Saver Fund?"),
    ("Download capital-gains statement?", "How do I download my capital gains statement?"),
]

st.set_page_config(page_title="MF Facts Assistant", page_icon="📄", layout="centered")

st.title("Mutual Fund Facts Assistant")
st.write(
    "Hi! I answer factual questions about selected **HDFC Mutual Fund** schemes, such as the expense ratio, "
    "exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, and how to download statements. "
    "Every answer comes from an official AMC, SEBI or AMFI page and links to it."
)
st.info(f"**{DISCLAIMER}** Please don't enter PAN, Aadhaar, account numbers, OTPs, email or phone numbers.")

with st.sidebar:
    st.subheader("Scope")
    st.markdown("\n".join(f"- {name}" for name in SCHEMES.values()))
    st.caption("Sources: hdfcfund.com, sebi.gov.in, amfiindia.com, mutualfundssahihai.com")
    if get_api_key():
        st.caption(f"Answer mode: Gemini ({GEMINI_MODEL}) over retrieved sources")
    else:
        st.caption("Answer mode: offline extractive (no API key set)")
    if st.button("Clear chat"):
        st.session_state.messages = []
    st.divider()
    st.caption(
        "Disclaimer: This assistant provides factual information from official public sources only. It does "
        "not provide investment advice, recommendations or return calculations. Mutual fund investments are "
        "subject to market risks; read all scheme related documents carefully."
    )

# Chat history lives only in this browser session; nothing is written to disk.
if "messages" not in st.session_state:
    st.session_state.messages = []

st.write("**Try an example:**")
cols = st.columns(len(EXAMPLES))
clicked = None
for col, (label, question) in zip(cols, EXAMPLES):
    if col.button(label, width="stretch"):
        clicked = question

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

prompt = st.chat_input("Ask a factual question about a scheme…") or clicked
if prompt:
    # Never echo or keep text that contains personal data.
    shown = "_[message hidden: it contained personal information]_" if detect_pii(prompt) else prompt
    st.session_state.messages.append({"role": "user", "content": shown})
    with st.chat_message("user"):
        st.markdown(shown)

    with st.chat_message("assistant"):
        with st.spinner("Checking official sources…"):
            result = answer(prompt)
        reply = result.render_markdown()
        st.markdown(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})

st.caption(DISCLAIMER)
