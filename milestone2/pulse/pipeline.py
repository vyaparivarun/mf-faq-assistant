"""Run the whole workflow: reviews -> insights -> fee issue -> pulse -> explainer -> action plan."""
from __future__ import annotations

from dataclasses import dataclass

from .actions import build_payload, plan_actions
from .fees import FeeSignal, detect_fee_signals
from .generate import FeeExplainer, FeeIssue, Pulse, build_fee_explainer, build_pulse, identify_fee_issue
from .reviews import Review, is_informative, window
from .themes import Insights, analyse


@dataclass
class RunResult:
    reviews: list[Review]
    insights: Insights
    fee_signal: FeeSignal
    fee_issue: FeeIssue | None
    pulse: Pulse
    explainer: FeeExplainer | None
    payload: dict | None
    plan: list[dict]
    planner: str


def run(all_reviews: list[Review], weeks: int = 12, use_llm: bool = True) -> RunResult:
    reviews = [r for r in window(all_reviews, weeks) if is_informative(r)]
    insights = analyse(reviews, use_llm=use_llm)
    signal = detect_fee_signals(reviews)
    fee = identify_fee_issue(signal, len(reviews), use_llm=use_llm)
    pulse = build_pulse(insights, fee, reviews, use_llm=use_llm)
    explainer = build_fee_explainer(fee, use_llm=use_llm) if fee else None
    payload, plan, planner = None, [], "none"
    if fee and explainer:
        payload = build_payload(pulse, fee, explainer)
        plan, planner = plan_actions(payload, pulse, explainer, use_llm=use_llm)
    return RunResult(reviews, insights, signal, fee, pulse, explainer, payload, plan, planner)
