"""Facts-only mutual fund FAQ assistant (RAG over official HDFC MF / SEBI / AMFI pages)."""
from .pipeline import Answer, answer

__all__ = ["Answer", "answer"]
