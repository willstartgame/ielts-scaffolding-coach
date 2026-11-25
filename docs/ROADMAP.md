# IELTS Scaffolding Coach — 開發進度與路線圖 (Roadmap)

## Current Status Dashboard

- **Current Phase**: `Phase 5 — 量化基準驗證與進階功能 (Baseline Evaluation & Stretch Goals)`（Phase 4 已完成）
- **Last Updated**: `2026-11-25`
- **Completed Baseline**:
  - 模組化 FastAPI 入口（`main.py`）與 CORS 中介軟體：拆分 `routers/essays.py`（`/api/v1/submit_essay`、`/api/v1/sessions*`）與 `routers/dashboard.py`（`/api/v1/dashboard/summary`、`/api/v1/dashboard/history`）
  - Pydantic I/O Schema（`models/schemas.py`：含 `DiagnosticEdit`、`CefrProfile`、`ChinglishInsight`、`AgentTraceEvent`、`SessionStateResponse`、`VerificationOutcome` 與 Dashboard 統計契約 `RadarAxisMetric`、`CefrTrendPoint`、`EssayHistoryItem`、`DashboardSummaryResponse`）
  - LangGraph 6 節點條件路由狀態機（`core/graph.py`）：整合 Majority Voting + ERRANT、Words-CEFR、ChromaDB Chinglish RAG、三層 Delegation Fence（`node_unlock_hint`、`node_verify_revision`）、Socratic Supervisor 與 `SqliteSaver` 持久化 Checkpointer
  - SQLite 個人學習歷程持久化（`services/db_service.py`：`essay_records` + `errant_events`、六大 ERRANT 弱點雷達分類、CEFR B2+ 趨勢與自主解決率統計）
  - 統一 LLM 閘道（`services/llm_service.py`）、Edit-level Majority Voting（`services/majority_voting.py`）、ChromaDB RAG（`services/rag_service.py` + 16 筆種子語料）、Delegation Fence 控制層（`services/scaffolding_service.py`）、ERRANT 診斷（`services/grammar_service.py`）與 Words-CEFR SQLite（`services/cefr_service.py`）
  - React + Vite + TypeScript 全端網頁介面（`frontend/`）：句內高亮點擊互動（含插入型 Span）、嚴格無一鍵代寫的 Delegation Fence 三層漸進解鎖面板、Words-CEFR 分級卡、Recharts Diagnostic Dashboard（6 軸雷達圖 + CEFR 分級/趨勢圖 + 歷史練習恢復）與可折疊 Agent Trace 檢視器
  - `pytest` 單元與 API 整合測試套件（49 項全數通過，由 `tests/conftest.py` 隔離 LLM 配額、ChromaDB、SQLite Checkpoint 與學習歷程測試庫）與 `frontend` `npm run build` 通過
  - Windows `.venv`（Python 3.11.9）與 Node.js 環境均已就緒
- **Active Focus**: 啟動 Phase 5：準備 ICNALE 台灣大學生作文抽樣（`n=20`）Baseline 對比實驗腳本與評估指標。
- **Blockers / Risks**:
  - 尚未下載／置入官方 `ICNALE` 原始語料檔案至 `data/icnale/`（目前已完成 `chinglish_seed_patterns.json` 與 `scripts/ingest_icnale.py`，將於 Phase 5 Baseline 實驗前下載匯入）。
  - 開發期免費層 API 具 RPM/RPD 限制，實機測試須以 `scripts/check_llm_connection.py --samples 1` 控管配額，自動化測試一律維持 Mock。
- **Immediate Next Tasks (Top 3)**:
  1. 匯入官方 `ICNALE` 台灣作文資料至 `data/icnale/` 並執行 `scripts/ingest_icnale.py` 擴充向量庫。
  2. 撰寫 Phase 5 Baseline 評估腳本（抽樣 `n=20` 對比本混合系統 vs 單一 LLM），將量化結果寫入 `docs/DEVLOG.md`。
  3. 視進度推進 Stretch Goal A（IELTS 學術語域與立場標記檢核）或 Stretch Goal B（`py-fsrs` 錯題複習排程）。

---

## 6 階段開發 Backlog

### Phase 1: Backend & LangGraph Skeleton（第 1 週）— ✅ 已完成
- [x] 建立專案虛擬環境 `.venv` 與安裝基礎套件（`requirements.txt`：`fastapi`, `uvicorn`, `pydantic`, `langchain`, `langgraph`, `errant`, `spacy`）
- [x] 建立 FastAPI 進入點 `main.py`（`GET /` 與 `POST /api/v1/submit_essay`）
- [x] 定義基礎 Request / Response Schema（`models/schemas.py`：`EssaySubmission`, `ScaffoldingResponse`）
- [x] 建立 LangGraph 3 節點線性流程骨架（`core/graph.py`：`node_grammar_diagnostics` → `node_chinglish_analysis` → `node_supervisor`）
- [x] 建立專案記憶與協作架構（`AGENTS.md`、`docs/`、`.agents/skills/`）

> **驗收標準**：`.\.venv\Scripts\python.exe` 可無誤匯入所有模組，且呼叫 `core.graph.app.invoke(...)` 正常回傳結果。

---

### Phase 2: Deterministic Diagnostics Engine（第 1–2 週）— ✅ 已完成
- [x] 安裝 spaCy `en_core_web_sm` 並實作 `services/grammar_service.py` 基礎 ERRANT 對齊與分類邏輯（含 `_apply_dummy_corrections` 測試原型）
- [x] 擴充 `services/grammar_service.py` 與對應 Schema（`DiagnosticEdit`、`ScaffoldingResponse.diagnostic_edits`），抽出解耦的 `extract_edits(original, corrected)` 並輸出精準字元／詞元位置 Span 與編輯細節
- [x] 建立 `tests/` 目錄與 `pytest` 文法診斷及 API 整合測試（`tests/test_grammar_service.py`、`tests/test_workflow_api.py`，涵蓋空字串、中式英文關聯詞、SVA、插入型編輯邊界與端點契約）
- [x] 下載並接入 `Words-CEFR-Dataset` SQLite 資料庫（`scripts/download_cefr_db.py` → `data/word_cefr_minified.db`），實作 `services/cefr_service.py`（A1–C2 分級統計、B2+ 比例與未知／超綱詞彙覆蓋率）
- [x] 補齊 CEFR 詞彙分級單元測試與查詢效能驗證（`tests/test_cefr_service.py`，285 詞文章實測 SQLite 查詢耗時 2.21 ms）

> **驗收標準**：不呼叫任何付費 LLM API，即可針對任意輸入草稿輸出精準的 ERRANT 錯誤結構與 CEFR 詞彙報告，且 `pytest` 全數通過。

---

### Phase 3: LLM Orchestration, Majority Voting & Chinglish RAG（第 3–4 週）— ✅ 已完成
- [x] 實作統一 LLM 閘道 `services/llm_service.py`（支援 `mock` / Gemini 3.5 Flash-Lite / OpenAI-compatible 切換、429 指數退避重試／Fallback、Token 與延遲日誌）與 `.env.example`、`scripts/check_llm_connection.py`
- [x] 實作解耦的 **Edit-level Majority Voting**（`services/majority_voting.py`，`k=3..5` 取樣共識、過濾少數過度改寫並送入 `extract_edits` 與 ERRANT 分類，產出 `vote_ratio` 與 `AgentTraceEvent`）
- [x] 建立本地 **ChromaDB** 向量庫、`services/rag_service.py` 與 `scripts/ingest_icnale.py`（已收錄 16 筆台灣常見中式英文種子語料並支援未來 ICNALE 原始檔一鍵匯入，正式取代 `node_chinglish_analysis` stub）
- [x] 升級 `core/graph.py`、`services/scaffolding_service.py` 與 `main.py` 為完整 **LangGraph Supervisor + 三層 Delegation Fence 狀態機**：
  - 預設隱藏完整改寫與答案；支援 Layer 1（高亮與代碼）→ Layer 2（句型／Chinglish 線索）→ Layer 3（學生親手改寫經 ERRANT 驗證通過才解鎖參考範文）
  - 接入 **SQLite Checkpointer**（`langgraph-checkpoint-sqlite`）與 `/api/v1/sessions*` 支援多輪對話與狀態恢復
  - 產出結構化 **Agent Trace** 紀錄供前端面板展示

> **驗收標準**：端到端輸入中式英文雅思草稿後，後端可完整執行「多數決診斷 → ERRANT 標碼 → ICNALE RAG 解釋 → 三層鷹架互動驗證」，並產出完整 Agent Trace。

---

### Phase 4: Persistence & Full-Stack Web UI（第 5–6 週）— ✅ 已完成
- [x] 建立 SQLite 資料庫層（`services/db_service.py`），持久化儲存使用者歷次作文、ERRANT 錯誤分布與 CEFR 趨勢
- [x] 依職責拆分 `routers/`（`routers/essays.py`、`routers/dashboard.py`）並掛載 CORS，維持 `main.py` 精簡
- [x] 在 `frontend/` 初始化 **React + Vite + TypeScript** 前端專案並串接後端 API：
  - 草稿編輯器與**句內錯誤高亮點擊互動**（支援替換、刪除與零寬度插入點標記）
  - **Delegation Fence 三層漸進解鎖介面**（嚴格確認無一鍵全文改寫按鈕）
  - **Diagnostic Dashboard**：歷次 ERRANT 弱點雷達圖 + 詞彙分級統計與 B2+ 趨勢圖 + 歷史紀錄恢復練習
  - 可折疊的 **幕後 Agent Trace 檢視器**（顯示 Majority Voting 過濾紀錄、ERRANT 標籤、RAG 檢索來源）

> **驗收標準**：使用者可在瀏覽器完成「貼上草稿 → 點擊高亮錯誤 → 經 3 層引導完成自主修正 → 查看雷達圖與 Agent Trace」完整流程，且前端 `npm run build` 通過。

---

### Phase 5: Baseline Evaluation & Stretch Goals（第 7–8 週）— ⏳ 待開始
- [ ] 撰寫評估腳本抽樣 **ICNALE 台灣作文（n=20）**，對比本混合系統 vs 單純裸叫一次 LLM（Baseline）之改寫幅度、錯誤精準度與原意保留度，並將數據寫入 [DEVLOG.md](./DEVLOG.md)
- [ ] 邀請 3–5 位同學進行實機試用，收集質性回饋與 UI 摩擦點並記錄至 [DEVLOG.md](./DEVLOG.md)
- [ ] *(Stretch Goal A)* 實作 IELTS 學術語域與立場標記（Hedges / Boosters / Self-mention）檢核
- [ ] *(Stretch Goal B)* 整合 `py-fsrs`（FSRS-6）建立個人高頻錯誤定期複習排程

> **驗收標準**：產出可放進期末簡報的量化對比數據與試用洞察；若時間充裕至少完成一項 Stretch Goal。

---

### Phase 6: Final Demo Hardening（第 9–10 週）— ⏳ 待開始
- [ ] 執行雙供應商 `429` 限流 Fallback 實測與 Demo 付費金鑰切換演練
- [ ] 在前端實作「一鍵載入真實中式英文範例作文」與「離線／快取備援切換」防呆開關
- [ ] 對照 [PROJECT_SPEC.md](./PROJECT_SPEC.md) 五段式 Final Demo 清單完成簡報圖表與現場操作彩排

> **驗收標準**：離線或 API 限流狀況下仍可流暢展示完整互動流程，且能一鍵展開 Agent Trace 與 Baseline 對比證據。
