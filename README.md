# IELTS Scaffolding Coach (雅思寫作鷹架教練)

一個採用 **「確定性診斷 × 生成式 AI 編排」混合神經符號架構 (Hybrid Neuro-Symbolic Architecture)** 的雅思學術寫作輔助平台，專注於解決 EFL 學習者在通用 AI 批改中常見的三大痛點：**過度委派 (Over-Delegation)**、**過度修改 (Over-Correction)** 與 **中式英文母語干擾 (L1 Interference / Chinglish)**。

> **目前開發進度**：`Phase 4 已完成 — 全端 Delegation Fence 原型與弱點追蹤上線（準備進入 Phase 5 量化驗證）` — 詳見即時儀表板 [docs/ROADMAP.md](./docs/ROADMAP.md)。

---

## 核心特色與系統架構

- **Edit-level Majority Voting + Python ERRANT**：先由輕量 LLM 進行多次改寫取樣並保留多數共識修改，再交由 ERRANT 標記標準化文法錯誤碼（如 `R:VERB:SVA`、`R:NOUN:NUM`），抑制 AI 過度潤飾與立場抹除。
- **Words-CEFR SQLite 詞彙診斷**：毫秒級比對並統計作文詞彙的 A1–C2 難度分布與 B2+ 覆蓋率（17.2 萬詞彙，約 2–3 ms 完成查詢）。
- **ICNALE Chinglish RAG 解題器**：整合本地 ChromaDB 與台灣中式英文語料模式，搭配 ERRANT 代碼混合重排序，以白話文剖析中文思維直譯原因。
- **Delegation Fence（委派圍籬）互動機制**：預設隱藏完整改寫答案並於後端 API 邊界強制遮罩，透過 LangGraph 6 節點狀態機與 `SqliteSaver` 引導學生走過「錯誤高亮 → 句型線索 → 自主修正驗證」三層鷹架。
- **Diagnostic Dashboard**：SQLite 持久化追蹤個人六軸 ERRANT 弱點雷達圖與 CEFR 趨勢，並提供可折疊的幕後 **Agent Trace 檢視器**。

---

## 技術棧

- **Backend & Orchestration**：Python 3.11、FastAPI、Uvicorn、Pydantic、LangGraph（`SqliteSaver`）、LangChain
- **Deterministic NLP**：ERRANT、spaCy (`en_core_web_sm`)、Words-CEFR SQLite
- **Vector DB & Persistence**：ChromaDB（ICNALE RAG）、SQLite（個人弱點歷程與 Checkpointing）
- **Frontend**：React 18 + Vite + TypeScript + Recharts

---

## 本地快速啟動（Windows PowerShell）

1. **建立並啟用虛擬環境、安裝依賴與 spaCy 模型**：
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m spacy download en_core_web_sm
   ```
2. **設定環境變數與本地資料庫（可選離線 `mock` 模式，零 API 費用）**：
   ```powershell
   Copy-Item .env.example .env
   .\.venv\Scripts\python.exe scripts/download_cefr_db.py
   .\.venv\Scripts\python.exe scripts/ingest_icnale.py
   ```
3. **啟動 FastAPI 後端與 React 前端**：
   ```powershell
   # 終端機 1：啟動後端 (http://127.0.0.1:8000/docs)
   .\.venv\Scripts\python.exe -m uvicorn main:app --reload

   # 終端機 2：啟動前端 (http://127.0.0.1:5173)
   cd frontend
   npm install
   npm run dev
   ```
4. **執行自動化測試套件（離線 `mock` 隔離，不耗外部配額）**：
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```

---

## 專案文件導覽

| 文件 | 內容說明 |
| :--- | :--- |
| [docs/PROJECT_SPEC.md](./docs/PROJECT_SPEC.md) | 專題完整規格、MVP / Stretch Goals / Non-Goals、模型預算策略與 Final Demo 檢核表 |
| [docs/ROADMAP.md](./docs/ROADMAP.md) | 即時開發狀態儀表板、6 階段任務拆解與驗收標準 |
| [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) | 現有程式碼盤點、鎖定技術棧、LangGraph 演進圖與資料契約 |
| [docs/DEVLOG.md](./docs/DEVLOG.md) | 架構決策紀錄 (ADR)、開發難題解法與 ICNALE Baseline 實驗紀錄 |
| [AGENTS.md](./AGENTS.md) | 給 AI Coding Agent 的常駐工作流規範與專案索引 |
