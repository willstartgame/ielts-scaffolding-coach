"""Pydantic request and response models for the IELTS Scaffolding Coach API."""

from pydantic import BaseModel, Field

CEFR_LEVELS: tuple[str, ...] = ("A1", "A2", "B1", "B2", "C1", "C2")


def _empty_cefr_counts() -> dict[str, int]:
    return {level: 0 for level in CEFR_LEVELS}


class EssaySubmission(BaseModel):
    """Request payload containing the user's draft English essay."""

    original_essay: str = Field(..., description="使用者輸入的英文作文草稿")


class DiagnosticEdit(BaseModel):
    """Structured ERRANT edit with character and token spans."""

    edit_id: str = Field(..., description="單次診斷內的唯一編輯編號，例如 edit_1")
    start_char: int = Field(..., ge=0, description="原文中的起始字元索引")
    end_char: int = Field(..., ge=0, description="原文中的結束字元索引")
    token_start: int = Field(..., ge=0, description="spaCy 起始詞元索引")
    token_end: int = Field(..., ge=0, description="spaCy 結束詞元索引")
    original_text: str = Field(..., description="原文對應片段（插入類錯誤為空字串）")
    suggestion: str = Field(
        ...,
        description="建議修正文字（刪除類錯誤為空字串；Phase 3 將由 Delegation Fence 控制前端顯示）",
    )
    errant_code: str = Field(..., description="ERRANT 標準錯誤代碼，例如 R:VERB:SVA、U:CONJ")


class CefrProfile(BaseModel):
    """Deterministic vocabulary CEFR difficulty profile from Words-CEFR SQLite."""

    total_tokens: int = Field(0, ge=0, description="納入統計的英文詞彙總數（不含標點與空白）")
    matched_tokens: int = Field(0, ge=0, description="成功比對到 CEFR 分級的詞彙數")
    coverage_ratio: float = Field(0.0, ge=0.0, le=1.0, description="詞彙分級資料庫覆蓋率")
    level_counts: dict[str, int] = Field(
        default_factory=_empty_cefr_counts,
        description="各 CEFR 等級詞次分布（總詞數）",
    )
    unique_level_counts: dict[str, int] = Field(
        default_factory=_empty_cefr_counts,
        description="各 CEFR 等級不重複詞彙數分布",
    )
    b2_plus_ratio: float = Field(
        0.0, ge=0.0, le=1.0, description="高階詞彙（B2/C1/C2）佔已比對詞彙比例"
    )
    advanced_words: list[str] = Field(
        default_factory=list, description="文章中偵測到的 B2 以上不重複高階詞彙"
    )
    unknown_words: list[str] = Field(
        default_factory=list, description="未收錄於 CEFR 資料庫的詞彙列表"
    )
    lookup_latency_ms: float = Field(0.0, ge=0.0, description="SQLite 查詢耗時（毫秒）")


class ScaffoldingResponse(BaseModel):
    """Response payload containing scaffolding guidance and detected error codes."""

    feedback_message: str = Field(..., description="回傳給使用者的鷹架式引導文字")
    errors_found: list[str] = Field(
        default_factory=list,
        description="診斷出的錯誤代碼列表",
    )
    diagnostic_edits: list[DiagnosticEdit] = Field(
        default_factory=list,
        description="結構化 ERRANT 錯誤編輯清單（含字元與詞元位置）",
    )
    cefr_profile: CefrProfile | None = Field(
        default=None,
        description="Words-CEFR 詞彙難度分級統計報告",
    )
