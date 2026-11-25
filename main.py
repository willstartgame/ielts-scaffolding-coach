"""FastAPI application entry point for the IELTS Scaffolding Coach backend."""

from fastapi import FastAPI

from core.graph import app as workflow_app
from models.schemas import EssaySubmission, ScaffoldingResponse

app = FastAPI(
    title="IELTS Scaffolding Coach API",
    description="雅思寫作鷹架教練後端 API (Phase 3B)",
    version="0.1.0",
)


@app.get("/")
def health_check() -> dict[str, str]:
    """Return a basic health status payload."""
    return {"status": "ok", "message": "IELTS Scaffolding Coach API is running"}


@app.post("/api/v1/submit_essay", response_model=ScaffoldingResponse)
def submit_essay(submission: EssaySubmission) -> ScaffoldingResponse:
    """Run the LangGraph scaffolding workflow on the submitted essay draft."""
    initial_state = {
        "original_essay": submission.original_essay,
        "grammar_errors": [],
        "diagnostic_edits": [],
        "cefr_profile": {},
        "chinglish_insights": [],
        "agent_trace": [],
        "ielts_feedback": "",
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
