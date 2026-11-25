"""Pydantic request and response models for the IELTS Scaffolding Coach API."""

from typing import Literal

from pydantic import BaseModel, Field

CEFR_LEVELS: tuple[str, ...] = ("A1", "A2", "B1", "B2", "C1", "C2")


def _empty_cefr_counts() -> dict[str, int]:
    return {level: 0 for level in CEFR_LEVELS}


class EssaySubmission(BaseModel):
    """Request payload containing the user's draft English essay."""

    original_essay: str = Field(..., description="使用者輸入的英文作文草稿")
    user_id: str = Field(
        default="default_learner",
        min_length=1,
        max_length=64,
        description="本地學習者識別碼",
    )


class DiagnosticEdit(BaseModel):
    """Structured ERRANT edit with character and token spans."""

    edit_id: str = Field(..., description="單次診斷內的唯一編輯編號，例如 edit_1")
    start_char: int = Field(..., ge=0, description="原文中的起始字元索引")
    end_char: int = Field(..., ge=0, description="原文中的結束字元索引")
    token_start: int = Field(..., ge=0, description="spaCy 起始詞元索引")
    token_end: int = Field(..., ge=0, description="spaCy 結束詞元索引")
    original_text: str = Field(..., description="原文對應片段（插入類錯誤為空字串）")
    suggestion: str | None = Field(
        default=None,
        description="建議修正文字（未通過 Layer 3 驗證前由 Delegation Fence 隱藏為 None）",
    )
    errant_code: str = Field(..., description="ERRANT 標準錯誤代碼，例如 R:VERB:SVA、U:CONJ")
    vote_ratio: str | None = Field(
        default=None,
        description="多數決共識票數比例，例如 3/3 或 2/3",
    )
    chinglish_explanation: str | None = Field(
        default=None,
        description="ICNALE RAG 檢索之中式英文成因剖析",
    )
    scaffolding_hint: str | None = Field(
        default=None,
        description="Layer 2 鷹架提示（不直接揭露答案）",
    )
    hint_tier: Literal[1, 2, 3] = Field(
        default=1,
        description="Delegation Fence 提示層級 (1=高亮代碼, 2=跨語言線索, 3=已驗證解鎖)",
    )
    resolved: bool = Field(
        default=False,
        description="學生是否已通過該處改寫驗證",
    )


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


class ChinglishInsight(BaseModel):
    """Cross-lingual L1-transfer explanation retrieved via ICNALE ChromaDB RAG."""

    edit_id: str = Field(..., description="對應的 DiagnosticEdit 識別碼")
    errant_code: str = Field(..., description="對應的 ERRANT 錯誤代碼")
    pattern_id: str = Field(..., description="命中的中式英文語料模式 ID")
    title_zh: str = Field(..., description="中式英文錯誤類型標題")
    l1_transfer_explanation: str = Field(..., description="中文思維遷移成因解析")
    scaffolding_hint: str = Field(..., description="Layer 2 漸進式提示（不直接給答案）")
    learner_example: str = Field(..., description="學習者常見錯誤例句")
    native_example: str = Field(..., description="母語者自然對照例句")
    source: str = Field(..., description="語料來源標記，例如 ICNALE-TWN-Seed")
    similarity_score: float = Field(..., ge=0.0, le=1.0, description="混合檢索相似度分數")


class AgentTraceEvent(BaseModel):
    """Structured telemetry event emitted by diagnostic and agent nodes."""

    step_name: str = Field(..., description="節點或診斷步驟名稱")
    module_type: Literal["deterministic", "llm", "rag"] = Field(
        ..., description="模組類型"
    )
    summary: str = Field(..., description="該步驟執行摘要")
    latency_ms: float = Field(0.0, ge=0.0, description="耗時（毫秒）")
    token_usage: dict[str, int] | None = Field(
        default=None,
        description="Token 消耗統計（確定性模組為 None）",
    )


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
    agent_trace: list[AgentTraceEvent] = Field(
        default_factory=list,
        description="幕後診斷與多代理人執行軌跡",
    )
    chinglish_insights: list[ChinglishInsight] = Field(
        default_factory=list,
        description="ICNALE Chinglish RAG 跨語言診斷解析",
    )


class SessionStartRequest(BaseModel):
    """Request payload to start a checkpointed 3-layer Delegation Fence session."""

    original_essay: str = Field(..., description="學生提交的原始雅思作文草稿")
    user_id: str = Field(
        default="default_learner",
        min_length=1,
        max_length=64,
        description="本地學習者識別碼",
    )


class HintRequest(BaseModel):
    """Request payload to unlock Layer 2 cross-lingual scaffolding hint for an edit."""

    target_edit_id: str = Field(..., description="欲解鎖提示的錯誤編輯 ID，例如 edit_1")


class RevisionVerifyRequest(BaseModel):
    """Request payload containing the student's manual revision for Layer 3 check."""

    target_edit_id: str = Field(..., description="欲驗證修正的錯誤編輯 ID，例如 edit_1")
    student_revision: str = Field(
        ...,
        description="學生親手修正的片段（刪除類可為空字串）或完整改寫句",
    )


class VerificationOutcome(BaseModel):
    """Deterministic ERRANT verification result for a student's revision attempt."""

    target_edit_id: str = Field(..., description="受檢核的錯誤編輯 ID")
    passed: bool = Field(..., description="是否通過該錯誤處的修正檢核")
    remaining_error_codes: list[str] = Field(
        default_factory=list,
        description="改寫句中仍殘留的 ERRANT 錯誤代碼",
    )
    message: str = Field(..., description="給學生的驗證回饋訊息")


class SessionStateResponse(BaseModel):
    """Delegation-fenced session state returned by stateful multi-turn endpoints."""

    thread_id: str = Field(..., description="LangGraph Checkpointer 對話執行緒 ID")
    original_essay: str = Field(..., description="原始作文草稿")
    scaffolding_stage: Literal["layer_1", "layer_2", "layer_3_complete"] = Field(
        ...,
        description="目前 Delegation Fence 所在階段",
    )
    feedback_message: str = Field(..., description="蘇格拉底式鷹架引導訊息")
    errors_found: list[str] = Field(default_factory=list)
    diagnostic_edits: list[DiagnosticEdit] = Field(default_factory=list)
    cefr_profile: CefrProfile | None = None
    chinglish_insights: list[ChinglishInsight] = Field(default_factory=list)
    agent_trace: list[AgentTraceEvent] = Field(default_factory=list)
    resolved_count: int = Field(0, ge=0, description="已完成驗證修正的錯誤數量")
    total_edits: int = Field(0, ge=0, description="診斷出的總錯誤數量")
    reference_essay: str | None = Field(
        default=None,
        description="完整參考改寫句（僅在所有錯誤皆通過 Layer 3 驗證後解鎖）",
    )
    last_verification: VerificationOutcome | None = Field(
        default=None,
        description="最近一次學生改寫驗證結果",
    )


class RadarAxisMetric(BaseModel):
    """Single ERRANT weakness axis aggregated for the diagnostic radar chart."""

    category: str = Field(..., description="標準化 ERRANT 六大弱點分類鍵值")
    label: str = Field(..., description="雷達圖軸線顯示名稱")
    count: int = Field(0, ge=0, description="該分類累計錯誤次數")
    ratio: float = Field(0.0, ge=0.0, le=1.0, description="佔總錯誤次數比例")


class CefrTrendPoint(BaseModel):
    """Per-essay CEFR and error-resolution snapshot for longitudinal trend charts."""

    record_id: int = Field(..., description="學習紀錄主鍵 ID")
    thread_id: str | None = Field(default=None, description="對應的鷹架 session ID")
    created_at: str = Field(..., description="UTC ISO 建立時間")
    label: str = Field(..., description="時間序標籤，例如 #1、#2")
    word_count: int = Field(0, ge=0, description="作文總詞彙數")
    b2_plus_ratio: float = Field(0.0, ge=0.0, le=1.0, description="B2+ 高階詞彙比例")
    total_edits: int = Field(0, ge=0, description="偵測出的錯誤總數")
    resolved_count: int = Field(0, ge=0, description="自主修正通過數")
    level_counts: dict[str, int] = Field(
        default_factory=_empty_cefr_counts,
        description="該篇作文 A1–C2 詞彙分布",
    )


class EssayHistoryItem(BaseModel):
    """Summary row for a persisted essay diagnosis record."""

    id: int = Field(..., description="學習紀錄主鍵 ID")
    thread_id: str | None = Field(default=None, description="鷹架練習執行緒 ID")
    created_at: str = Field(..., description="UTC ISO 建立時間")
    essay_excerpt: str = Field(..., description="作文草稿摘要")
    word_count: int = Field(0, ge=0, description="總詞彙數")
    total_edits: int = Field(0, ge=0, description="偵測出的錯誤總數")
    resolved_count: int = Field(0, ge=0, description="自主修正通過數")
    scaffolding_stage: str = Field(..., description="目前 Delegation Fence 階段")
    b2_plus_ratio: float = Field(0.0, ge=0.0, le=1.0, description="B2+ 高階詞彙比例")
    errant_codes: list[str] = Field(
        default_factory=list,
        description="該篇偵測到的 ERRANT 錯誤代碼列表",
    )


class DashboardSummaryResponse(BaseModel):
    """Aggregated ERRANT weakness radar, CEFR stats, and recent essay history."""

    user_id: str = Field(..., description="本地學習者識別碼")
    total_essays: int = Field(0, ge=0, description="累計提交作文篇數")
    total_errors: int = Field(0, ge=0, description="累計偵測錯誤總數")
    total_resolved: int = Field(0, ge=0, description="累計自主驗證修正數")
    resolution_rate: float = Field(0.0, ge=0.0, le=1.0, description="錯誤自主解決率")
    average_b2_plus_ratio: float = Field(0.0, ge=0.0, le=1.0, description="平均 B2+ 詞彙比例")
    errant_code_counts: dict[str, int] = Field(
        default_factory=dict,
        description="各 ERRANT 原始錯誤代碼累計次數",
    )
    radar_metrics: list[RadarAxisMetric] = Field(
        default_factory=list,
        description="六大 ERRANT 弱點維度雷達圖統計",
    )
    aggregate_cefr_counts: dict[str, int] = Field(
        default_factory=_empty_cefr_counts,
        description="歷次作文累計 A1–C2 詞彙分布",
    )
    cefr_trend: list[CefrTrendPoint] = Field(
        default_factory=list,
        description="最近作文之 CEFR 與自主修正趨勢",
    )
    recent_essays: list[EssayHistoryItem] = Field(
        default_factory=list,
        description="最近提交作文紀錄清單（由新到舊）",
    )
