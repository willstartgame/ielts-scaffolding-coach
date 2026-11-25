"""LangGraph state definition, Delegation Fence state machine, and SQLite Checkpointer."""

from contextlib import contextmanager
import logging
import os
from pathlib import Path
import sqlite3
import time
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from models.schemas import AgentTraceEvent, DiagnosticEdit
from services.cefr_service import analyze_cefr
from services.majority_voting import run_majority_voting_diagnostics
from services.rag_service import analyze_chinglish_patterns
from services.scaffolding_service import (
    apply_edits_to_text,
    build_socratic_feedback,
    verify_student_revision,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHECKPOINT_DB = PROJECT_ROOT / "data" / "checkpoints.sqlite"


class AgentState(TypedDict, total=False):
    """Shared state passed across LangGraph diagnostic and scaffolding nodes."""

    original_essay: str
    grammar_errors: list[str]
    diagnostic_edits: list[dict]
    cefr_profile: dict
    chinglish_insights: list[dict]
    agent_trace: list[dict]
    ielts_feedback: str
    action: str
    target_edit_id: str | None
    student_revision: str | None
    reference_essay: str
    last_verification: dict | None


def route_action(state: AgentState) -> str:
    """Route workflow execution based on requested multi-turn action."""
    action = (state.get("action") or "diagnose").strip().lower()
    if action == "request_hint":
        return "node_unlock_hint"
    if action == "verify_revision":
        return "node_verify_revision"
    return "node_grammar_diagnostics"


def node_grammar_diagnostics(state: AgentState) -> dict:
    """Run LLM Edit-level Majority Voting + ERRANT diagnostics on the essay."""
    essay = state["original_essay"]
    mv_result = run_majority_voting_diagnostics(essay)
    edits = mv_result.consensus_edits
    grammar_errors = [edit.errant_code for edit in edits]

    serialized_edits: list[dict] = []
    for edit in edits:
        item = edit.model_dump()
        item["hint_tier"] = 1
        item["resolved"] = False
        serialized_edits.append(item)

    reference_essay = apply_edits_to_text(essay, serialized_edits)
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
        "reference_essay": reference_essay,
        "last_verification": None,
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


def node_unlock_hint(state: AgentState) -> dict:
    """Advance the target edit from Layer 1 to Layer 2 (clue without answer)."""
    t0 = time.perf_counter()
    target_id = state.get("target_edit_id")
    updated_edits: list[dict] = []
    unlocked = False

    for raw_edit in state.get("diagnostic_edits", []):
        item = dict(raw_edit)
        if item.get("edit_id") == target_id:
            if not item.get("resolved", False):
                item["hint_tier"] = max(2, int(item.get("hint_tier", 1)))
            unlocked = True
        updated_edits.append(item)

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    trace_event = AgentTraceEvent(
        step_name="delegation_fence_hint",
        module_type="deterministic",
        summary=f"target={target_id}, unlocked_layer_2={unlocked}",
        latency_ms=latency_ms,
        token_usage=None,
    )
    updated_trace = [*state.get("agent_trace", []), trace_event.model_dump()]
    return {
        "diagnostic_edits": updated_edits,
        "agent_trace": updated_trace,
    }


def node_verify_revision(state: AgentState) -> dict:
    """Verify student's manual revision against ERRANT and unlock Layer 3 on pass."""
    t0 = time.perf_counter()
    essay = state.get("original_essay", "")
    raw_edits = state.get("diagnostic_edits", [])
    target_id = str(state.get("target_edit_id") or "")
    student_revision = str(state.get("student_revision") or "")

    outcome = verify_student_revision(essay, raw_edits, target_id, student_revision)

    updated_edits: list[dict] = []
    for raw_edit in raw_edits:
        item = dict(raw_edit)
        if item.get("edit_id") == target_id and outcome.passed:
            item["hint_tier"] = 3
            item["resolved"] = True
        updated_edits.append(item)

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    trace_event = AgentTraceEvent(
        step_name="delegation_fence_verify",
        module_type="deterministic",
        summary=f"target={target_id}, passed={outcome.passed}",
        latency_ms=latency_ms,
        token_usage=None,
    )
    updated_trace = [*state.get("agent_trace", []), trace_event.model_dump()]
    return {
        "diagnostic_edits": updated_edits,
        "last_verification": outcome.model_dump(),
        "agent_trace": updated_trace,
    }


def node_supervisor(state: AgentState) -> dict:
    """Aggregate upstream diagnostics and emit Delegation-Fenced Socratic feedback."""
    t0 = time.perf_counter()
    action = state.get("action") or "diagnose"
    edits = state.get("diagnostic_edits", [])
    cefr_profile = state.get("cefr_profile", {})
    insights = state.get("chinglish_insights", [])
    target_edit_id = state.get("target_edit_id")
    last_verification = state.get("last_verification")

    feedback = build_socratic_feedback(
        action=action,
        edits=edits,
        cefr_profile=cefr_profile,
        insights=insights,
        target_edit_id=target_edit_id,
        last_verification=last_verification,
    )

    resolved_count = sum(1 for e in edits if e.get("resolved"))
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    trace_event = AgentTraceEvent(
        step_name="socratic_supervisor",
        module_type="deterministic",
        summary=f"action={action}, resolved={resolved_count}/{len(edits)}",
        latency_ms=latency_ms,
        token_usage=None,
    )
    updated_trace = [*state.get("agent_trace", []), trace_event.model_dump()]

    print(f"[node_supervisor] action={action} resolved={resolved_count}/{len(edits)}")
    logger.info("Socratic supervisor completed: action=%s resolved=%d/%d", action, resolved_count, len(edits))
    return {
        "ielts_feedback": feedback,
        "agent_trace": updated_trace,
    }


def build_workflow(checkpointer=None):
    """Build and compile the IELTS Scaffolding Coach LangGraph state machine."""
    workflow = StateGraph(AgentState)
    workflow.add_node("node_grammar_diagnostics", node_grammar_diagnostics)
    workflow.add_node("node_cefr_analysis", node_cefr_analysis)
    workflow.add_node("node_chinglish_analysis", node_chinglish_analysis)
    workflow.add_node("node_unlock_hint", node_unlock_hint)
    workflow.add_node("node_verify_revision", node_verify_revision)
    workflow.add_node("node_supervisor", node_supervisor)

    workflow.add_conditional_edges(
        START,
        route_action,
        {
            "node_grammar_diagnostics": "node_grammar_diagnostics",
            "node_unlock_hint": "node_unlock_hint",
            "node_verify_revision": "node_verify_revision",
        },
    )
    workflow.add_edge("node_grammar_diagnostics", "node_cefr_analysis")
    workflow.add_edge("node_cefr_analysis", "node_chinglish_analysis")
    workflow.add_edge("node_chinglish_analysis", "node_supervisor")
    workflow.add_edge("node_unlock_hint", "node_supervisor")
    workflow.add_edge("node_verify_revision", "node_supervisor")
    workflow.add_edge("node_supervisor", END)

    return workflow.compile(checkpointer=checkpointer)


def resolve_checkpoint_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve SQLite checkpointer database file path."""
    if db_path is not None:
        return Path(db_path)
    if env_db := os.environ.get("LANGGRAPH_CHECKPOINT_DB"):
        return Path(env_db)
    return DEFAULT_CHECKPOINT_DB


@contextmanager
def checkpointed_workflow(db_path: Path | str | None = None):
    """Yield a SqliteSaver-backed LangGraph workflow and close SQLite safely on exit."""
    resolved = resolve_checkpoint_db_path(db_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved), check_same_thread=False)
    try:
        saver = SqliteSaver(conn)
        saver.setup()
        yield build_workflow(checkpointer=saver)
    finally:
        conn.close()


# Stateless compiled graph preserved for single-turn callers and offline smoke checks.
app = build_workflow(checkpointer=None)
