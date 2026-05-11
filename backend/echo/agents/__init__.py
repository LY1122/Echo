"""Agent layer — each module is one specialized agent.

Onboarding Agent is documented in the architecture but deferred for the 1-day
MVP (`docs/final_report.md` § Designed but Deferred).
"""
from .generation import generate_today
from .graph_agent import diaries_for_label, export_full_graph_html, summarize_label
from .memory import ingest_diary, ingest_profile_into_graph
from .retrieval import retrieve

__all__ = [
    "diaries_for_label",
    "export_full_graph_html",
    "generate_today",
    "ingest_diary",
    "ingest_profile_into_graph",
    "retrieve",
    "summarize_label",
]
