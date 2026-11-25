# IELTS Scaffolding Coach — 系統架構與資料契約 (Architecture)

本文件清楚區分 **目前已實作的程式碼現況** 與 **目標全端架構設計**，避免未來開發時破壞既有介面或混淆規劃中的模組。

---

## 1. 現有程式碼盤點（Current Implementation Inventory）

| 檔案 | 目前狀態 | 實際功能說明 | 待演進項目 |
| :--- | :--- | :--- | :--- |
| [main.py](../main.py) | ✅ 運作中 | FastAPI 應用入口，提供 `GET /` 與 `POST /api/v1/submit_essay`（回傳 `errors_found`、`diagnostic_edits` 與 `cefr_profile`） | 後續將端點拆分至 `routers/` 並掛載 CORS |
| [models/schemas.py](../models/schemas.py) | ✅ 運作中 | 定義 `EssaySubmission`、`DiagnosticEdit`、`CefrProfile` 與 `ScaffoldingResponse` | 擴充鷹架階層與 Trace 欄位 |
| [core/graph.py](../core/graph.py) | 🔄 部分實作 | LangGraph `StateGraph(AgentState)` 4 節點線性流程：`node_grammar_diagnostics` 與 `node_cefr_analysis` 已實作，另兩節點目前為 stub | 升級為 Supervisor + 三層 Delegation Fence + SQLite Checkpointer |
| [services/grammar_service.py](../services/grammar_service.py) | 🔄 原型運作中 | 載入並快取 `spaCy (en_core_web_sm)` + `ERRANT`，以 `tokenise=True` 與 `extract_edits` 計算結構化 `DiagnosticEdit`（含字元／詞元 Span） | 目前依賴 regex `_apply_dummy_corrections` 測試；Phase 3 改接 LLM Majority Voting 至 `extract_edits` |
| [services/cefr_service.py](../services/cefr_service.py) | ✅ 運作中 | 以唯讀 SQLite CTE 批次查詢 `word_cefr_minified.db`，計算 A1–C2 分布、B2+ 比例與未收錄詞彙 | 已完成確定性實作 |
| [scripts/download_cefr_db.py](../scripts/download_cefr_db.py) | ✅ 運作中 | 自動下載並驗證 `Words-CEFR-Dataset` SQLite 檔案至 `data/word_cefr_minified.db` | 可視需求擴充其他語料下載 |
| [routers/__init__.py](../routers/__init__.py) | ⏳ 預留空套件 | 僅含 docstring，尚未定義子路由 | Phase 4 建立 `essays.py`、`dashboard.py` 等模組 |
| [tests/](../tests/) | ✅ 運作中 | `pytest` 單元與整合測試（`test_grammar_service.py`、`test_cefr_service.py`、`test_workflow_api.py`） | 補上後續 Phase 3+ LLM/RAG 整合測試 |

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
│   ├── grammar_service.py      # [現有] ERRANT + spaCy 診斷服務
│   ├── cefr_service.py         # [現有] Words-CEFR SQLite 詞彙分級
│   ├── llm_service.py          # [規劃 Phase 3] 統一 LLM 工廠、Fallback 與 Token 日誌
│   ├── rag_service.py          # [規劃 Phase 3] ICNALE + ChromaDB 中式英文檢索
│   └── db_service.py           # [規劃 Phase 4] SQLite 個人學習紀錄持久化
├── scripts/
│   └── download_cefr_db.py     # [現有] Words-CEFR SQLite 下載與 Schema 驗證腳本
├── data/                       # [部分現有] word_cefr_minified.db（由腳本下載並 gitignore）；ICNALE/ChromaDB 規劃於 Phase 3
├── tests/                      # [現有] pytest 單元與整合測試
├── frontend/                   # [規劃 Phase 4] React + Vite + TypeScript 網頁前端
├── docs/                       # [現有] 規格、進度、架構與決策日誌
└── .agents/skills/             # [現有] project-sync 與 dev-verify 工作流
```

---

## 4. 系統工作流與 LangGraph 演進圖

### A. 目前架構（Phase 2 完成現況）

```mermaid
flowchart LR
    API["POST /api/v1/submit_essay"] --> Start((START))
    Start --> Gram["node_grammar_diagnostics<br/>(ERRANT + dummy regex)"]
    Gram --> CEFR["node_cefr_analysis<br/>(Words-CEFR SQLite)"]
    CEFR --> Chinglish["node_chinglish_analysis<br/>(Stub: print log)"]
    Chinglish --> Sup["node_supervisor<br/>(Stub: fixed Chinese feedback)"]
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
  - `original_essay: str`
  - `grammar_errors: list[str]`
  - `diagnostic_edits: list[dict]`（以 `DiagnosticEdit.model_dump()` 序列化儲存，確保與 Phase 3 SQLite Checkpointer 相容）
  - `cefr_profile: dict`（以 `CefrProfile.model_dump()` 序列化儲存）
  - `ielts_feedback: str`
- **API Schemas**（定義於 [models/schemas.py](../models/schemas.py)）：
  - `EssaySubmission(original_essay: str)`
  - `DiagnosticEdit(edit_id: str, start_char: int, end_char: int, token_start: int, token_end: int, original_text: str, suggestion: str, errant_code: str)`
  - `CefrProfile(total_tokens: int, matched_tokens: int, coverage_ratio: float, level_counts: dict[str, int], unique_level_counts: dict[str, int], b2_plus_ratio: float, advanced_words: list[str], unknown_words: list[str], lookup_latency_ms: float)`
  - `ScaffoldingResponse(feedback_message: str, errors_found: list[str], diagnostic_edits: list[DiagnosticEdit], cefr_profile: CefrProfile | None)`

### B. 下一階段規劃草案（Planned Draft — Phase 2–4 逐步演進）

> [!NOTE]
> 以下型別為規劃參考，尚未寫入程式碼；實際實作時應透過向後相容的欄位擴充或新端點（如 `/api/v1/sessions`）導入，並於實作後更新上方「目前已實作契約」。

- **`DiagnosticEdit` 後續擴充欄位**：`vote_ratio`（例如 `4/5`）、`chinglish_explanation`（選填）、`hint_tier`（`1 | 2 | 3`）、`resolved: bool`
- **`CefrProfile`**：`total_tokens`, `level_counts: dict[str, int]`, `b2_plus_ratio: float`, `unknown_words: list[str]`
- **`AgentTraceEvent`**：`step_name`, `module_type`（`"deterministic" | "llm" | "rag"`）, `summary`, `latency_ms`, `token_usage`
- **多輪互動參數**：`thread_id`（對應 LangGraph SQLite Checkpointer）、`user_id`、`target_edit_id`、`student_revision`
