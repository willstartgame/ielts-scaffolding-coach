"""Pydantic request and response models for the IELTS Scaffolding Coach API."""

from pydantic import BaseModel, Field


class EssaySubmission(BaseModel):
    """Request payload containing the user's draft English essay."""

    original_essay: str = Field(..., description="使用者輸入的英文作文草稿")


class ScaffoldingResponse(BaseModel):
    """Response payload containing scaffolding guidance and detected error codes."""

    feedback_message: str = Field(..., description="回傳給使用者的鷹架式引導文字")
    errors_found: list[str] = Field(
        default_factory=list,
        description="診斷出的錯誤代碼列表",
    )
