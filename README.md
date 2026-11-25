# IELTS Scaffolding Coach (雅思寫作鷹架教練)

一個採用 **「確定性診斷 × 生成式 AI 編排」混合神經符號架構 (Hybrid Neuro-Symbolic Architecture)** 的雅思學術寫作輔助平台，專注於解決 EFL 學習者在通用 AI 批改中常見的三大痛點：**過度委派 (Over-Delegation)**、**過度修改 (Over-Correction)** 與 **中式英文母語干擾 (L1 Interference / Chinglish)**。

> **目前開發進度**：`Phase 2 — 確定性診斷引擎（進行中）` — 詳見即時儀表板 [docs/ROADMAP.md](./docs/ROADMAP.md)。

---

## 核心特色與系統架構

- **Edit-level Majority Voting + Python ERRANT**：先由輕量 LLM 進行多次改寫取樣並保留多數共識修改，再交由 ERRANT 標記標準化文法錯誤碼（如 `R:VERB:SVA`），抑制 AI 過度潤飾與立場抹除。
- **Words-CEFR SQLite 詞彙診斷**：毫秒級比對並統計作文詞彙的 A1–C2 難度分布與覆蓋率。
- **ICNALE Chinglish RAG 解題器**：檢索亞洲／台灣大學生寫作語料庫（ICNALE），以白話文剖析中文思維直譯原因。
- **Delegation Fence（委派圍籬）互動機制**：預設隱藏完整改寫答案，透過 LangGraph 狀態機與 Checkpointing 引導學生走過「錯誤高亮 → 句型線索 → 自主修正驗證」三層鷹架。
- **Diagnostic Dashboard**：持久化追蹤個人 ERRANT 弱點雷達圖，並提供可折疊的幕後 **Agent Trace 檢視器**。

---

## 技術棧

- **Backend & Orchestration**：Python 3.11、FastAPI、Uvicorn、Pydantic、LangGraph、LangChain
- **Deterministic NLP**：ERRANT、spaCy (`en_core_web_sm`)、Words-CEFR SQLite
- **Vector DB & Persistence**：ChromaDB（ICNALE RAG）、SQLite（錯誤歷史與 LangGraph Checkpointing）
- **Frontend（規劃 Phase 4）**：React + Vite + TypeScript

---

## 本地快速啟動（Windows PowerShell）

1. **建立並啟用虛擬環境、安裝依賴與 spaCy 模型**：
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m spacy download en_core_web_sm
   ```
2. **啟動 FastAPI 後端**：
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn main:app --reload
   ```
3. **開啟 API 互動文件**：前往 `http://127.0.0.1:8000/docs` 測試 `GET /` 與 `POST /api/v1/submit_essay`。

---

## 專案文件導覽

| 文件 | 內容說明 |
| :--- | :--- |
| [docs/PROJECT_SPEC.md](./docs/PROJECT_SPEC.md) | 專題完整規格、MVP / Stretch Goals / Non-Goals、模型預算策略與 Final Demo 檢核表 |
| [docs/ROADMAP.md](./docs/ROADMAP.md) | 即時開發狀態儀表板、6 階段任務拆解與驗收標準 |
| [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) | 現有程式碼盤點、鎖定技術棧、LangGraph 演進圖與資料契約 |
| [docs/DEVLOG.md](./docs/DEVLOG.md) | 架構決策紀錄 (ADR)、開發難題解法與 ICNALE Baseline 實驗紀錄 |
| [AGENTS.md](./AGENTS.md) | 給 AI Coding Agent 的常駐工作流規範與專案索引 |
