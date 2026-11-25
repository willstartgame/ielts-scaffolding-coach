"""LangGraph state definition and workflow for IELTS Scaffolding Coach."""

import logging
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from models.schemas import AgentTraceEvent, DiagnosticEdit
from services.cefr_service import analyze_cefr
from services.majority_voting import run_majority_voting_diagnostics
from services.rag_service import analyze_chinglish_patterns

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    """Shared state passed across LangGraph diagnostic and scaffolding nodes."""

    original_essay: str
    grammar_errors: list[str]
    diagnostic_edits: list[dict]
    cefr_profile: dict
    chinglish_insights: list[dict]
    agent_trace: list[dict]
    ielts_feedback: str


def node_grammar_diagnostics(state: AgentState) -> dict:
    """Run LLM Edit-level Majority Voting + ERRANT diagnostics on the essay."""
    essay = state["original_essay"]
    mv_result = run_majority_voting_diagnostics(essay)
    edits = mv_result.consensus_edits
    grammar_errors = [edit.errant_code for edit in edits]
    serialized_edits = [edit.model_dump() for edit in edits]

    trace_event = AgentTraceEvent(
        step_name="majority_voting_errant",
        module_type="llm",
        summary=(
            f"provider={mv_result.provider} ({mv_result.model}), "
            f"samples={mv_result.total_samples}, "
            f"consensus={len(edits)}/{mv_result.raw_candidate_edits}, "
            f"filtered={mv_result.filtered_out_edits}"
        ),
        latency_ms=mv_result.total_latency_ms,
        token_usage=mv_result.token_usage,
    )
    updated_trace = [*state.get("agent_trace", []), trace_event.model_dump()]

    print(
        f"[node_grammar_diagnostics] provider={mv_result.provider} "
        f"k={mv_result.total_samples} errors={grammar_errors}"
    )
    logger.info("Grammar diagnostics completed with errors: %s", grammar_errors)
    return {
        "grammar_errors": grammar_errors,
        "diagnostic_edits": serialized_edits,
        "agent_trace": updated_trace,
    }


def node_cefr_analysis(state: AgentState) -> dict:
    """Run deterministic Words-CEFR SQLite vocabulary profiling on the essay."""
    essay = state["original_essay"]
    profile = analyze_cefr(essay)
    trace_event = AgentTraceEvent(
        step_name="cefr_analysis",
        module_type="deterministic",
        summary=(
            f"tokens={profile.total_tokens}, matched={profile.matched_tokens}, "
            f"b2_plus={profile.b2_plus_ratio:.2%}"
        ),
        latency_ms=profile.lookup_latency_ms,
        token_usage=None,
    )
    updated_trace = [*state.get("agent_trace", []), trace_event.model_dump()]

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
    return {
        "cefr_profile": profile.model_dump(),
        "agent_trace": updated_trace,
    }


def node_chinglish_analysis(state: AgentState) -> dict:
    """Retrieve Taiwanese Chinglish L1-transfer insights via ChromaDB RAG."""
    essay = state["original_essay"]
    raw_edits = state.get("diagnostic_edits", [])
    edits = [DiagnosticEdit.model_validate(item) for item in raw_edits]

    insights, latency_ms = analyze_chinglish_patterns(essay, edits)
    insight_by_edit = {insight.edit_id: insight for insight in insights}

    enriched_edits: list[dict] = []
    for edit_dict in raw_edits:
        updated = dict(edit_dict)
        matched = insight_by_edit.get(updated.get("edit_id", ""))
        if matched is not None:
            updated["chinglish_explanation"] = matched.l1_transfer_explanation
            updated["scaffolding_hint"] = matched.scaffolding_hint
        enriched_edits.append(updated)

    trace_event = AgentTraceEvent(
        step_name="icnale_chinglish_rag",
        module_type="rag",
        summary=f"matched={len(insights)}/{len(edits)} edits via ChromaDB",
        latency_ms=latency_ms,
        token_usage=None,
    )
    updated_trace = [*state.get("agent_trace", []), trace_event.model_dump()]

    print(
        f"[node_chinglish_analysis] matched={len(insights)}/{len(edits)} "
        f"latency={latency_ms:.2f}ms"
    )
    logger.info(
        "Chinglish RAG completed: matched=%d/%d latency=%.2fms",
        len(insights),
        len(edits),
        latency_ms,
    )
    return {
        "diagnostic_edits": enriched_edits,
        "chinglish_insights": [insight.model_dump() for insight in insights],
        "agent_trace": updated_trace,
    }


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
