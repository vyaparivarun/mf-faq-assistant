"""Central configuration: scope, scheme aliases, links and model settings."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT / "data" / "corpus"

AMC_NAME = "HDFC Mutual Fund"
PRODUCT_CONTEXT = "Groww"  # the product this milestone is built for

# The four schemes in scope. Keys match the `scheme:` field in the corpus files.
SCHEMES = {
    "large_cap": "HDFC Large Cap Fund",
    "flexi_cap": "HDFC Flexi Cap Fund",
    "mid_cap": "HDFC Mid Cap Fund",
    "elss": "HDFC ELSS Tax Saver Fund",
}

# Phrases users type for each scheme (lower-case). Old names are included because
# users still search by them (HDFC Top 100 -> Large Cap, HDFC Equity -> Flexi Cap).
SCHEME_ALIASES = {
    "large_cap": ["large cap", "largecap", "large-cap", "top 100", "top100"],
    "flexi_cap": ["flexi cap", "flexicap", "flexi-cap", "flexi", "hdfc equity fund"],
    "mid_cap": ["mid cap", "midcap", "mid-cap", "mid cap opportunities"],
    "elss": ["elss", "tax saver", "taxsaver", "tax-saver", "tax saving fund", "tax saving scheme"],
}

# Other AMCs: questions about these are out of scope for this corpus.
OTHER_AMCS = [
    "sbi", "icici", "axis", "nippon", "kotak", "aditya birla", "absl", "dsp", "uti",
    "mirae", "parag parikh", "ppfas", "quant", "tata", "franklin", "motilal", "edelweiss",
    "canara", "bandhan", "hsbc", "invesco", "sundaram", "whiteoak", "groww mutual",
    "navi", "baroda", "lic mf", "pgim", "union mutual", "zerodha fund",
]

# Source ids used for special responses (see data/corpus/*.md).
EDUCATION_SOURCE = "S20"      # AMFI investor education booklet (used in refusals)
FACTSHEET_INDEX_SOURCE = "S13"  # HDFC MF factsheets page
TER_INDUSTRY_SOURCE = "S19"   # AMFI TER page (covers every AMC)
FUND_FACTS_SOURCE = {"large_cap": "S03", "flexi_cap": "S06", "mid_cap": "S09", "elss": "S12"}
SCHEME_PAGE_SOURCE = {"large_cap": "S01", "flexi_cap": "S04", "mid_cap": "S07", "elss": "S10"}

MAX_SENTENCES = 3
TOP_K = 3

# LLM settings. Without a key the app runs in offline "extractive" mode.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def get_api_key() -> str | None:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if key:
        return key
    try:  # Streamlit Cloud secrets
        import streamlit as st

        return st.secrets.get("GEMINI_API_KEY")  # type: ignore[no-any-return]
    except Exception:
        return None
