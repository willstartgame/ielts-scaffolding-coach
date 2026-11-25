"""LangGraph state definition and workflow for IELTS Scaffolding Coach."""

import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from services.cefr_service import analyze_cefr
from services.grammar_service import analyze_grammar_detailed

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    """Shared state passed across LangGraph diagnostic and scaffolding nodes."""

    original_essay: str
    grammar_errors: list[str]
    diagnostic_edits: list[dict]
    cefr_profile: dict
    ielts_feedback: str


def node_grammar_diagnostics(state: AgentState) -> dict:
    """Run deterministic ERRANT grammar diagnostics on the submitted essay."""
    essay = state["original_essay"]
    edits = analyze_grammar_detailed(essay)
    grammar_errors = [edit.errant_code for edit in edits]
    serialized_edits = [edit.model_dump() for edit in edits]
    print(f"[node_grammar_diagnostics] Detected ERRANT errors: {grammar_errors}")
    logger.info("Grammar diagnostics completed with errors: %s", grammar_errors)
    return {
        "grammar_errors": grammar_errors,
        "diagnostic_edits": serialized_edits,
    }


def node_cefr_analysis(state: AgentState) -> dict:
    """Run deterministic Words-CEFR SQLite vocabulary profiling on the essay."""
    essay = state["original_essay"]
    profile = analyze_cefr(essay)
    print(
        "[node_cefr_analysis] "
        f"tokens={profile.total_tokens} b2_plus={profile.b2_plus_ratio:.2%} "
        f"latency={profile.lookup_latency_ms:.2f}ms"
    )
    logger.info(
        "CEFR diagnostics completed: tokens=%d b2_plus=%.4f latency=%.2fms",
        profile.total_tokens,
        profile.b2_plus_ratio,
        profile.lookup_latency_ms,
    )
    return {"cefr_profile": profile.model_dump()}


def node_chinglish_analysis(state: AgentState) -> dict:
    """Simulate Chinglish analysis without mutating workflow state."""
    _ = state["original_essay"]
    print("Chinglish check complete")
    logger.info("Chinglish check complete")
    return {}


def node_supervisor(state: AgentState) -> dict:
    """Aggregate upstream diagnostics and return fixed dummy scaffolding feedback."""
    grammar_errors = state.get("grammar_errors", [])
    print(f"[node_supervisor] Aggregating errors: {grammar_errors}")
    logger.info("Supervisor dummy node executed.")
    return {"ielts_feedback": "這是一段測試用的鷹架引導回饋。"}


workflow = StateGraph(AgentState)
workflow.add_node("node_grammar_diagnostics", node_grammar_diagnostics)
workflow.add_node("node_cefr_analysis", node_cefr_analysis)
workflow.add_node("node_chinglish_analysis", node_chinglish_analysis)
workflow.add_node("node_supervisor", node_supervisor)

workflow.add_edge(START, "node_grammar_diagnostics")
workflow.add_edge("node_grammar_diagnostics", "node_cefr_analysis")
workflow.add_edge("node_cefr_analysis", "node_chinglish_analysis")
workflow.add_edge("node_chinglish_analysis", "node_supervisor")
workflow.add_edge("node_supervisor", END)

app = workflow.compile()
