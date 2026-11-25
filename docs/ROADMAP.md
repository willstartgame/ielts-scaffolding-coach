# IELTS Scaffolding Coach — 開發進度與路線圖 (Roadmap)

## Current Status Dashboard

- **Current Phase**: `Phase 3 — LLM 編排、Majority Voting 與 Chinglish RAG（準備開始）`（Phase 2 已完成）
- **Last Updated**: `2026-11-25`
- **Completed Baseline**:
  - FastAPI 應用程式入口（`main.py`）與健康檢查／送出草稿端點（回傳錯誤碼、結構化編輯位置與 CEFR 詞彙報告）
  - Pydantic I/O Schema（`models/schemas.py`：`EssaySubmission`、`DiagnosticEdit`、`CefrProfile`、`ScaffoldingResponse`）
  - LangGraph 4 節點工作流（`core/graph.py`：`node_grammar_diagnostics` 與 `node_cefr_analysis` 已實作，`node_chinglish_analysis` 與 `node_supervisor` 待 Phase 3 實作）
  - ERRANT + spaCy (`en_core_web_sm`) 結構化診斷服務（`services/grammar_service.py`：提供解耦的 `extract_edits(original, corrected)` 與 `analyze_grammar_detailed(text)`）
  - Words-CEFR SQLite 詞彙分級服務（`services/cefr_service.py` + `scripts/download_cefr_db.py`，285 詞文章實測 SQLite 查詢耗時 `2.21 ms`）
  - `pytest` 單元與 API 整合測試套件（`tests/test_grammar_service.py`、`tests/test_cefr_service.py`、`tests/test_workflow_api.py`，20 項全數通過）
  - Windows `.venv`（Python 3.11.9）已就緒且套件可正常匯入
- **Active Focus**: 啟動 Phase 3：設計統一 LLM 閘道（`services/llm_service.py`）與 Edit-level Majority Voting 取代假修正原型。
- **Blockers / Risks**:
  - 尚未下載／置入 `ICNALE` 語料庫檔案與建立本地 ChromaDB 向量索引（將於 Phase 3 進行）。
  - 目前 `services/grammar_service.py` 仍使用 `_apply_dummy_corrections` 測試原型，將於 Phase 3 以 Edit-level Majority Voting 取代。
- **Immediate Next Tasks (Top 3)**:
  1. 實作統一 LLM 閘道 `services/llm_service.py`（支援 Gemini 3.5 Flash-Lite、備援模型切換、429 重試／Fallback、Prompt Caching 與 Token／延遲日誌）。
  2. 實作 Edit-level Majority Voting（`k=3..5` 取樣共識）並串接 `extract_edits`，正式取代 `_apply_dummy_corrections`。
  3. 準備 ICNALE 台灣學生語料庫與 ChromaDB 本地向量庫，實作 `services/rag_service.py` 與三層 Delegation Fence 狀態機。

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

### Phase 3: LLM Orchestration, Majority Voting & Chinglish RAG（第 3–4 週）— ⏳ 待開始
- [ ] 實作統一 LLM 閘道 `services/llm_service.py`（支援 Gemini 3.5 Flash-Lite 與 GPT-6 Luna 等備援切換、429 重試／Fallback、Prompt Caching 前綴優化、Token 與延遲日誌）
- [ ] 實作 **Edit-level Majority Voting**（`k=3..5` 取樣，保留多數共識編輯並送入 ERRANT 分類），正式取代 `_apply_dummy_corrections`
- [ ] 下載並前處理 **ICNALE 台灣學生語料庫**，建立本地 **ChromaDB** 向量庫與 `services/rag_service.py`（取代 `node_chinglish_analysis` stub）
- [ ] 升級 `core/graph.py` 為完整 **LangGraph Supervisor + 三層 Delegation Fence 狀態機**：
  - 預設隱藏完整改寫；支援 Layer 1（高亮與代碼）→ Layer 2（句型／Chinglish 線索）→ Layer 3（學生親手改寫驗證）
  - 接入 **SQLite Checkpointer** 支援多輪對話與狀態恢復
  - 產出結構化 **Agent Trace** 紀錄供前端面板展示

> **驗收標準**：端到端輸入中式英文雅思草稿後，後端可完整執行「多數決診斷 → ERRANT 標碼 → ICNALE RAG 解釋 → 三層鷹架互動驗證」，並產出完整 Agent Trace。

---

### Phase 4: Persistence & Full-Stack Web UI（第 5–6 週）— ⏳ 待開始
- [ ] 建立 SQLite 資料庫層（`services/db_service.py` 或類似模組），持久化儲存使用者歷次作文、ERRANT 錯誤分布與 CEFR 趨勢
- [ ] 依職責拆分 `routers/`（如 `routers/essays.py`、`routers/dashboard.py`），維持 `main.py` 精簡
- [ ] 在 `frontend/` 初始化 **React + Vite + TypeScript** 前端專案並串接後端 API：
  - 草稿編輯器與**句內錯誤高亮點擊互動**
  - **Delegation Fence 三層漸進解鎖介面**（確認無直接全文改寫按鈕）
  - **Diagnostic Dashboard**：歷次 ERRANT 弱點雷達圖 + 詞彙分級統計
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
