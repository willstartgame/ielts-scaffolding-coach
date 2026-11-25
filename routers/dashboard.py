"""FastAPI router for Diagnostic Dashboard summaries and essay history."""

from fastapi import APIRouter, Query

from models.schemas import DashboardSummaryResponse, EssayHistoryItem
from services.db_service import get_dashboard_summary, list_essay_history

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def read_dashboard_summary(
    user_id: str = Query(default="default_learner", min_length=1, max_length=64),
    limit: int = Query(default=20, ge=1, le=100),
) -> DashboardSummaryResponse:
    """Return aggregated ERRANT radar metrics, CEFR trends, and recent essays."""
    return get_dashboard_summary(user_id=user_id, limit=limit)


@router.get("/history", response_model=list[EssayHistoryItem])
def read_dashboard_history(
    user_id: str = Query(default="default_learner", min_length=1, max_length=64),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[EssayHistoryItem]:
    """Return the learner's persisted essay diagnosis history (newest first)."""
    return list_essay_history(user_id=user_id, limit=limit)
