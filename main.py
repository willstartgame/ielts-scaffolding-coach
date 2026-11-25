"""FastAPI application entry point for the IELTS Scaffolding Coach backend."""

import uuid

from fastapi import FastAPI, HTTPException

from core.graph import app as workflow_app
from core.graph import checkpointed_workflow
from models.schemas import (
    EssaySubmission,
    HintRequest,
    RevisionVerifyRequest,
    ScaffoldingResponse,
    SessionStartRequest,
    SessionStateResponse,
)
from services.scaffolding_service import apply_delegation_fence

app = FastAPI(
    title="IELTS Scaffolding Coach API",
    description="雅思寫作鷹架教練後端 API (Phase 3C)",
    version="0.2.0",
)


def _load_session_state(graph, thread_id: str) -> dict:
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = graph.get_state(config)
    values = getattr(snapshot, "values", None) or {}
    if not values:
        raise HTTPException(
            status_code=404,
            detail=f"Session '{thread_id}' not found.",
        )
    return values


def _assert_edit_exists(state: dict, target_edit_id: str) -> None:
    edit_ids = {str(e.get("edit_id", "")) for e in state.get("diagnostic_edits", [])}
    if target_edit_id not in edit_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Edit '{target_edit_id}' not found in this session.",
        )


@app.get("/")
def health_check() -> dict[str, str]:
    """Return a basic health status payload."""
    return {"status": "ok", "message": "IELTS Scaffolding Coach API is running"}


@app.post("/api/v1/submit_essay", response_model=ScaffoldingResponse)
def submit_essay(submission: EssaySubmission) -> ScaffoldingResponse:
    """Run the stateless single-turn LangGraph workflow on the submitted essay."""
    initial_state = {
        "original_essay": submission.original_essay,
        "grammar_errors": [],
        "diagnostic_edits": [],
        "cefr_profile": {},
        "chinglish_insights": [],
        "agent_trace": [],
        "ielts_feedback": "",
        "action": "diagnose",
    }
    final_state = workflow_app.invoke(initial_state)
    return ScaffoldingResponse(
        feedback_message=final_state["ielts_feedback"],
        errors_found=final_state["grammar_errors"],
        diagnostic_edits=final_state.get("diagnostic_edits", []),
        cefr_profile=final_state.get("cefr_profile") or None,
        agent_trace=final_state.get("agent_trace", []),
        chinglish_insights=final_state.get("chinglish_insights", []),
    )


@app.post("/api/v1/sessions", response_model=SessionStateResponse)
def start_session(request: SessionStartRequest) -> SessionStateResponse:
    """Start a persistent Delegation Fence session (Layer 1 initial diagnostics)."""
    thread_id = uuid.uuid4().hex[:12]
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "original_essay": request.original_essay,
        "grammar_errors": [],
        "diagnostic_edits": [],
        "cefr_profile": {},
        "chinglish_insights": [],
        "agent_trace": [],
        "ielts_feedback": "",
        "action": "diagnose",
        "target_edit_id": None,
        "student_revision": None,
        "reference_essay": "",
        "last_verification": None,
    }
    with checkpointed_workflow() as graph:
        final_state = graph.invoke(initial_state, config=config)
    return apply_delegation_fence(final_state, thread_id)


@app.get("/api/v1/sessions/{thread_id}", response_model=SessionStateResponse)
def get_session(thread_id: str) -> SessionStateResponse:
    """Restore an existing Delegation Fence session from the SQLite Checkpointer."""
    with checkpointed_workflow() as graph:
        values = _load_session_state(graph, thread_id)
    return apply_delegation_fence(values, thread_id)


@app.post("/api/v1/sessions/{thread_id}/hint", response_model=SessionStateResponse)
def unlock_hint(thread_id: str, request: HintRequest) -> SessionStateResponse:
    """Unlock Layer 2 cross-lingual scaffolding clues for a specific edit."""
    config = {"configurable": {"thread_id": thread_id}}
    with checkpointed_workflow() as graph:
        values = _load_session_state(graph, thread_id)
        _assert_edit_exists(values, request.target_edit_id)
        final_state = graph.invoke(
            {
                "action": "request_hint",
                "target_edit_id": request.target_edit_id,
            },
            config=config,
        )
    return apply_delegation_fence(final_state, thread_id)


@app.post("/api/v1/sessions/{thread_id}/verify", response_model=SessionStateResponse)
def verify_revision(
    thread_id: str, request: RevisionVerifyRequest
) -> SessionStateResponse:
    """Verify student's manual edit (Layer 3) and unlock answer/reference on pass."""
    config = {"configurable": {"thread_id": thread_id}}
    with checkpointed_workflow() as graph:
        values = _load_session_state(graph, thread_id)
        _assert_edit_exists(values, request.target_edit_id)
        final_state = graph.invoke(
            {
                "action": "verify_revision",
                "target_edit_id": request.target_edit_id,
                "student_revision": request.student_revision,
            },
            config=config,
        )
    return apply_delegation_fence(final_state, thread_id)
