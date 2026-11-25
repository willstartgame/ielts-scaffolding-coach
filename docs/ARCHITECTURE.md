# IELTS Scaffolding Coach — 系統架構與資料契約 (Architecture)

本文件清楚區分 **目前已實作的程式碼現況** 與 **目標全端架構設計**，避免未來開發時破壞既有介面或混淆規劃中的模組。

---

## 1. 現有程式碼盤點（Current Implementation Inventory）

| 檔案 | 目前狀態 | 實際功能說明 | 待演進項目 |
| :--- | :--- | :--- | :--- |
| [main.py](../main.py) | ✅ 運作中 | FastAPI 應用入口，提供 `GET /`、`POST /api/v1/submit_essay` 與多輪 Delegation Fence 端點 `/api/v1/sessions*` | Phase 4 將端點拆分至 `routers/` 並掛載 CORS |
| [models/schemas.py](../models/schemas.py) | ✅ 運作中 | 定義 `EssaySubmission`、`DiagnosticEdit`、`CefrProfile`、`ChinglishInsight`、`AgentTraceEvent`、`ScaffoldingResponse`、`SessionStateResponse` 與 `VerificationOutcome` | 視 Phase 4 Dashboard 需求擴充統計查詢模型 |
| [core/graph.py](../core/graph.py) | ✅ 運作中 | LangGraph 6 節點條件路由狀態機（`route_action`、`node_unlock_hint`、`node_verify_revision`、Real `node_supervisor`）與 `checkpointed_workflow`（`SqliteSaver`） | Phase 4 串接前端互動與弱點資料庫 |
| [services/scaffolding_service.py](../services/scaffolding_service.py) | ✅ 運作中 | Delegation Fence 遮罩（`apply_delegation_fence`）、Layer 3 ERRANT 改寫驗證（`verify_student_revision`）與蘇格拉底回饋生成（`build_socratic_feedback`） | 已完成 Phase 3C 實作 |
| [services/grammar_service.py](../services/grammar_service.py) | ✅ 運作中 | 純確定性 `spaCy (en_core_web_sm)` + `ERRANT` 模組，提供 `extract_edits` 計算結構化 `DiagnosticEdit`（`_apply_dummy_corrections` 保留供 `MockLLMProvider` 離線測試使用） | 已與 LLM 呼叫完全解耦 |
| [services/llm_service.py](../services/llm_service.py) | ✅ 運作中 | 統一 LLM 閘道：支援 `mock`、`gemini`（`google-genai`）與 `openai_compatible`、429 指數退避重試／Fallback、`.env` 安全載入與 Token／延遲日誌 | 視 Phase 3C 需要擴充多輪對話訊息介面 |
| [services/majority_voting.py](../services/majority_voting.py) | ✅ 運作中 | Edit-level Majority Voting（`k=1..5` 取樣共識、過濾少數派過度改寫、重疊 Span 仲裁與 `vote_ratio` 標註） | 已接通 `node_grammar_diagnostics` |
| [services/rag_service.py](../services/rag_service.py) | ✅ 運作中 | 持久化 ChromaDB 混合檢索（Cosine 相似度＋ERRANT 代碼 Metadata 加權，支援 `onnx` 與離線 `local_hash` 雙集合隔離） | 已接通 `node_chinglish_analysis` |
| [services/cefr_service.py](../services/cefr_service.py) | ✅ 運作中 | 以唯讀 SQLite CTE 批次查詢 `word_cefr_minified.db`，計算 A1–C2 分布、B2+ 比例與未收錄詞彙 | 已完成確定性實作 |
| [scripts/download_cefr_db.py](../scripts/download_cefr_db.py) | ✅ 運作中 | 自動下載並驗證 `Words-CEFR-Dataset` SQLite 檔案至 `data/word_cefr_minified.db` | 可視需求擴充其他語料下載 |
| [scripts/check_llm_connection.py](../scripts/check_llm_connection.py) | ✅ 運作中 | 使用單一樣本安全檢查 `.env` LLM 連線、延遲與 Token 用量（不印出任何金鑰） | 手動驗收輔助工具 |
| [scripts/ingest_icnale.py](../scripts/ingest_icnale.py) | ✅ 運作中 | 匯入台灣中式英文種子語料（`data/chinglish_seed_patterns.json`）與可選下載之 ICNALE `*TWN*.txt`/`.tsv` 至 ChromaDB | 支援後續完整語料一鍵擴充 |
| [routers/__init__.py](../routers/__init__.py) | ⏳ 預留空套件 | 僅含 docstring，尚未定義子路由 | Phase 4 建立 `essays.py`、`dashboard.py` 等模組 |
| [tests/](../tests/) | ✅ 運作中 | `pytest` 單元與整合測試（含 `conftest.py` 離線防護與 `test_delegation_fence.py` 等 40 項測試） | Phase 4–5 補上 `db_service` 與 Baseline 測試 |

---

## 2. 已鎖定技術棧總表 (Locked Tech Stack)

| 層級 | 選定技術 | 備註與用途 |
| :--- | :--- | :--- |
| **Backend API** | Python 3.11.9, FastAPI, Uvicorn, Pydantic | 異步非阻塞 API 與嚴格型別驗證 |
| **Agent Orchestration** | LangGraph (`StateGraph`), LangChain | 多代理人路由、Delegation Fence 狀態機與 Checkpointing |
| **Deterministic NLP** | Python `errant`, `spacy` (`en_core_web_sm`), `Words-CEFR` SQLite | 客觀文法錯誤碼標記、詞彙 CEFR 分級（與 LLM 解耦） |
| **Frontend UI** | **React + Vite + TypeScript**（位於 `frontend/`） | 句內錯誤高亮互動、三層提示解鎖、弱點雷達圖、可折疊 Agent Trace |
| **Persistence** | **SQLite** | 儲存使用者歷次 ERRANT 錯誤歷史、詞彙統計與 LangGraph Checkpoints |
| **Vector DB (RAG)** | **ChromaDB**（本地持久化） | 索引 ICNALE 台灣學習者與母語者對照語料 |
| **LLM Gateway** | 統一封裝 `services/llm_service.py` | 開發期預設 Gemini 3.5 Flash-Lite；支援 env 切換與 Demo 備援（如 GPT-6 Luna） |

---

## 3. 目錄結構藍圖 (Current vs Planned)

```text
ielts-scaffolding-coach/
├── AGENTS.md                   # [現有] Antigravity 常駐專案規範與索引
├── README.md                   # [現有] 專案首頁與快速啟動說明
├── .env.example                # [現有] 環境變數設定範本（不含真實金鑰）
├── requirements.txt            # [現有] Python 依賴清單
├── main.py                     # [現有] FastAPI 入口
├── core/
│   └── graph.py                # [現有] LangGraph 狀態定義與工作流
├── models/
│   └── schemas.py              # [現有] Pydantic Request/Response 模型
├── routers/
│   ├── __init__.py             # [現有] 預留路由套件
│   ├── essays.py               # [規劃 Phase 4] 草稿送出與多輪鷹架驗證端點
│   └── dashboard.py            # [規劃 Phase 4] 個人弱點統計與歷史查詢端點
├── services/
│   ├── grammar_service.py      # [現有] ERRANT + spaCy 確定性診斷服務
│   ├── cefr_service.py         # [現有] Words-CEFR SQLite 詞彙分級
    ├── llm_service.py          # [現有] 統一 LLM 工廠、Fallback 與 Token 日誌
    ├── majority_voting.py      # [現有] Edit-level Majority Voting 共識投票服務
    ├── rag_service.py          # [現有] ICNALE + ChromaDB 中式英文檢索
    ├── scaffolding_service.py  # [現有] Delegation Fence 遮罩與 Layer 3 改寫驗證
    └── db_service.py           # [規劃 Phase 4] SQLite 個人學習紀錄持久化
├── scripts/
│   ├── download_cefr_db.py     # [現有] Words-CEFR SQLite 下載與 Schema 驗證腳本
│   ├── check_llm_connection.py # [現有] 單樣本 LLM API 連線安全檢查腳本
│   └── ingest_icnale.py        # [現有] 種子語料與 ICNALE 語料庫匯入 ChromaDB 腳本
├── data/
│   ├── chinglish_seed_patterns.json  # [現有] 16 筆台灣中式英文種子對照語料（已納入 git）
│   ├── word_cefr_minified.db         # [本機下載] Words-CEFR SQLite（gitignore）
│   ├── chroma/                       # [本機生成] ChromaDB 向量庫（gitignore）
│   └── icnale/                       # [選填下載] 官網 ICNALE 原始檔目錄（gitignore）
├── tests/                      # [現有] pytest 單元與整合測試
├── frontend/                   # [規劃 Phase 4] React + Vite + TypeScript 網頁前端
├── docs/                       # [現有] 規格、進度、架構與決策日誌
└── .agents/skills/             # [現有] project-sync 與 dev-verify 工作流
```

---

## 4. 系統工作流與 LangGraph 演進圖

### A. 目前架構（Phase 3 完成現況）

```mermaid
flowchart TD
    API["/api/v1/sessions* & /submit_essay"] --> Start((START))
    Start -->|"action=diagnose"| Gram["node_grammar_diagnostics<br/>(Majority Voting + ERRANT)"]
    Start -->|"action=request_hint"| Hint["node_unlock_hint<br/>(Layer 1 -> Layer 2)"]
    Start -->|"action=verify_revision"| Verify["node_verify_revision<br/>(ERRANT Layer 3 驗證)"]

    Gram --> CEFR["node_cefr_analysis<br/>(Words-CEFR SQLite)"]
    CEFR --> Chinglish["node_chinglish_analysis<br/>(ChromaDB Chinglish RAG)"]
    Chinglish --> Sup["node_supervisor<br/>(Socratic Feedback + Trace)"]
    Hint --> Sup
    Verify --> Sup
    Sup --> End((END))
```

### B. 目標架構（Phase 3–4 完整神經符號流程）

```mermaid
flowchart TD
    User["學生於 React UI 提交草稿"] --> API["FastAPI /routers/essays"]
    API --> GraphStart["LangGraph StateGraph<br/>(SQLite Checkpointer)"]

    subgraph Deterministic["確定性與多數決診斷層"]
        MV["Edit-level Majority Voting<br/>(LLM k=3..5 取樣共識)"] --> ERRANT["Python ERRANT + spaCy<br/>(標記標準錯誤碼與 Span)"]
        CEFR["Words-CEFR SQLite<br/>(毫秒級詞彙難度統計)"]
    end

    GraphStart --> MV
    GraphStart --> CEFR
    ERRANT --> RAG["ICNALE Chinglish RAG<br/>(ChromaDB 語料檢索)"]
    CEFR --> Sup["Socratic Supervisor<br/>(Delegation Fence 控制器)"]
    RAG --> Sup

    Sup -->|"Layer 1: 錯誤高亮 + ERRANT 碼"| UI["React Delegation Fence UI<br/>(預設隱藏完整改寫)"]
    UI -->|"學生點擊求提示 (Layer 2)"| Sup
    UI -->|"學生修改送檢 (Layer 3)"| Verify{"修正是否通過<br/>ERRANT / 語意檢核?"}
    Verify -->|"未通過"| Sup
    Verify -->|"通過解鎖參考範文"| DB["SQLite 弱點持久化<br/>+ Agent Trace 輸出"]
    DB --> Dash["Diagnostic Dashboard<br/>(雷達圖 + 幕後 Trace 面板)"]
```

---

## 5. 核心資料契約 (Data Contracts)

### A. 目前已實作契約（Implemented — 不可無故破壞相容性）

- **LangGraph `AgentState`**（定義於 [core/graph.py](../core/graph.py)）：
  - `original_essay: str`, `grammar_errors: list[str]`, `diagnostic_edits: list[dict]`, `cefr_profile: dict`, `chinglish_insights: list[dict]`, `agent_trace: list[dict]`, `ielts_feedback: str`
  - 多輪狀態機欄位：`action: str`（`"diagnose" | "request_hint" | "verify_revision"`）、`target_edit_id: str | None`、`student_revision: str | None`、`reference_essay: str`、`last_verification: dict | None`
- **API Schemas**（定義於 [models/schemas.py](../models/schemas.py)）：
  - `EssaySubmission(original_essay: str)`、`SessionStartRequest(original_essay: str)`、`HintRequest(target_edit_id: str)`、`RevisionVerifyRequest(target_edit_id: str, student_revision: str)`
  - `DiagnosticEdit(edit_id: str, start_char: int, end_char: int, token_start: int, token_end: int, original_text: str, suggestion: str | None, errant_code: str, vote_ratio: str | None, chinglish_explanation: str | None, scaffolding_hint: str | None, hint_tier: Literal[1, 2, 3], resolved: bool)`
  - `CefrProfile(total_tokens: int, matched_tokens: int, coverage_ratio: float, level_counts: dict[str, int], unique_level_counts: dict[str, int], b2_plus_ratio: float, advanced_words: list[str], unknown_words: list[str], lookup_latency_ms: float)`
  - `ChinglishInsight(edit_id: str, errant_code: str, pattern_id: str, title_zh: str, l1_transfer_explanation: str, scaffolding_hint: str, learner_example: str, native_example: str, source: str, similarity_score: float)`
  - `AgentTraceEvent(step_name: str, module_type: Literal["deterministic", "llm", "rag"], summary: str, latency_ms: float, token_usage: dict[str, int] | None)`
  - `VerificationOutcome(target_edit_id: str, passed: bool, remaining_error_codes: list[str], message: str)`
  - `ScaffoldingResponse(...)`（單輪回傳）與 `SessionStateResponse(thread_id: str, original_essay: str, scaffolding_stage: Literal["layer_1", "layer_2", "layer_3_complete"], ..., resolved_count: int, total_edits: int, reference_essay: str | None, last_verification: VerificationOutcome | None)`（多輪 Delegation Fence 遮罩後回傳）

### B. 下一階段規劃草案（Planned Draft — Phase 4 逐步演進）

> [!NOTE]
> 以下型別為規劃參考，尚未寫入程式碼；實際實作時應透過向後相容的欄位擴充或新端點（如 `/api/v1/dashboard`）導入，並於實作後更新上方「目前已實作契約」。

- **使用者弱點歷史查詢參數**：`user_id`、`history_records`（歷次作文 ERRANT 錯誤類別統計與 CEFR B2+ 趨勢）
