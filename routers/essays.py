"""FastAPI router for essay submission and 3-layer Delegation Fence sessions."""

import uuid

from fastapi import APIRouter, HTTPException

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
from services.db_service import record_essay_diagnosis, update_session_progress
from services.scaffolding_service import apply_delegation_fence

router = APIRouter(prefix="/api/v1", tags=["essays"])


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


@router.post("/submit_essay", response_model=ScaffoldingResponse)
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
    response = ScaffoldingResponse(
        feedback_message=final_state["ielts_feedback"],
        errors_found=final_state["grammar_errors"],
        diagnostic_edits=final_state.get("diagnostic_edits", []),
        cefr_profile=final_state.get("cefr_profile") or None,
        agent_trace=final_state.get("agent_trace", []),
        chinglish_insights=final_state.get("chinglish_insights", []),
    )
    if submission.original_essay.strip():
        record_essay_diagnosis(
            original_essay=submission.original_essay,
            errant_codes=response.errors_found,
            cefr_profile=response.cefr_profile,
            thread_id=None,
            user_id=submission.user_id,
            resolved_count=0,
            scaffolding_stage="layer_1",
            source_endpoint="submit_essay",
        )
    return response


@router.post("/sessions", response_model=SessionStateResponse)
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

    response = apply_delegation_fence(final_state, thread_id)
    if request.original_essay.strip():
        record_essay_diagnosis(
            original_essay=request.original_essay,
            errant_codes=response.errors_found,
            cefr_profile=response.cefr_profile,
            thread_id=thread_id,
            user_id=request.user_id,
            resolved_count=response.resolved_count,
            scaffolding_stage=response.scaffolding_stage,
            source_endpoint="session",
        )
    return response


@router.get("/sessions/{thread_id}", response_model=SessionStateResponse)
def get_session(thread_id: str) -> SessionStateResponse:
    """Restore an existing Delegation Fence session from the SQLite Checkpointer."""
    with checkpointed_workflow() as graph:
        values = _load_session_state(graph, thread_id)
    return apply_delegation_fence(values, thread_id)


@router.post("/sessions/{thread_id}/hint", response_model=SessionStateResponse)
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
    response = apply_delegation_fence(final_state, thread_id)
    update_session_progress(
        thread_id,
        resolved_count=response.resolved_count,
        scaffolding_stage=response.scaffolding_stage,
    )
    return response


@router.post("/sessions/{thread_id}/verify", response_model=SessionStateResponse)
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
    response = apply_delegation_fence(final_state, thread_id)
    update_session_progress(
        thread_id,
        resolved_count=response.resolved_count,
        scaffolding_stage=response.scaffolding_stage,
    )
    return response
