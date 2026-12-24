"""Settings shared by the pipeline and the app."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVIEWS_CSV = ROOT / "data" / "reviews.csv"
FEE_KB = ROOT / "data" / "fee_kb.md"
LOCAL_DOC_LOG = ROOT / "logs" / "product_pulse_log.md"
OUTPUTS = ROOT / "outputs"

PRODUCT = "Groww"
PLAY_STORE_URL = "https://play.google.com/store/apps/details?id=com.nextbillion.groww"

WEEKS_MIN, WEEKS_MAX = 8, 12      # review window required by the brief
MAX_THEMES = 5
TOP_THEMES = 3
N_QUOTES = 3
PULSE_MAX_WORDS = 250
FEE_MAX_BULLETS = 6
LLM_LABEL_CAP = 900   # Gemini labels a random sample this size (free-tier rate limits)
COMPLAINT_MAX_RATING = 3  # fee confusion is counted in reviews rated 1-3 stars

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"]


def secret(name: str) -> str | None:
    """Read a setting from the environment or Streamlit secrets."""
    val = os.getenv(name)
    if val:
        return val
    try:
        import streamlit as st

        return st.secrets.get(name)  # type: ignore[no-any-return]
    except Exception:
        return None
