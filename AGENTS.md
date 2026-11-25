# IELTS Scaffolding Coach — Agent 專案指南

> **一句話定位**：雅思寫作鷹架教練（IELTS Scaffolding Coach）課程專題。採用「確定性診斷 × 生成式 AI 編排」混合神經符號架構（Hybrid Neuro-Symbolic Architecture），核心原則為 **LLM-Powered but Rule-Grounded** 與 **Delegation Fence（委派圍籬）**。

---

## 文件導覽索引（Progressive Disclosure）

本檔案僅保留常駐規則與核心索引；詳細內容請按需讀取以下文件：

| 檔案路徑 | 職責 | 何時必須讀取 / 更新 |
| :--- | :--- | :--- |
| [docs/ROADMAP.md](./docs/ROADMAP.md) | 即時進度儀表板與 6 階段任務清單 | **每次開工必讀**；每次完成功能／修 Bug 後**主動更新** |
| [docs/PROJECT_SPEC.md](./docs/PROJECT_SPEC.md) | 專題提案、MVP、Stretch Goals、Non-Goals、Demo 評分清單 | 規劃新功能或確認範疇邊界前讀取 |
| [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) | 現有程式碼盤點、鎖定技術棧、LangGraph 流程與資料契約 | 修改 API、Schema、LangGraph 節點或新增模組前必讀；變更結構後同步更新 |
| [docs/DEVLOG.md](./docs/DEVLOG.md) | 架構決策紀錄（ADR）、踩坑解法、Baseline 實測數據、Session 日誌 | 做出技術選型、解掉關鍵 Bug 或取得實驗數據後**主動追加** |

---

## 強制 Session 協作紀律

1. **開工對焦（On Start）**：
   - 先讀取 [docs/ROADMAP.md](./docs/ROADMAP.md) 頂部的「Current Status Dashboard」，確認當前 Phase、現有成果與下一項任務。
   - 若任務涉及修改 API、Pydantic Schema、LangGraph 節點或目錄結構，先讀取 [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)。
2. **範疇守衛（Scope Guard）**：
   - 實作任何新功能前，先核對 [docs/PROJECT_SPEC.md](./docs/PROJECT_SPEC.md) 的 **Explicit Non-Goals**。
   - **嚴禁**擅自加入「職場 Email 語用」功能，亦**嚴禁**在主畫面提供違反 Delegation Fence 精神的「一鍵貼上並輸出全文完美改寫」按鈕。
3. **完工自動同步（Auto-Sync on Finish）**：
   - 完成有意義的功能實作、關鍵 Bug 修復或基準實驗後，不待使用者提醒，**主動更新**：
     - [docs/ROADMAP.md](./docs/ROADMAP.md)：勾選完成項目，更新頂部儀表板與 `Immediate Next Tasks`。
     - [docs/DEVLOG.md](./docs/DEVLOG.md)：追加重要 ADR、工程難題與解法（供期末 Final Demo 使用）、實測數據與 Session Log。
     - [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)：若新增了檔案、端點、Schema 欄位或改動 LangGraph 拓撲，立即同步更新。

---

## 開發環境與工程護欄

- **作業系統與 Python 環境（Windows PowerShell）**：
  - 一律使用專案虛擬環境 `.\.venv\Scripts\python.exe`（目前為 Python 3.11.9，已安裝 `fastapi`、`langgraph`、`errant`、`spacy` 與 `en_core_web_sm`）。
  - **禁止**使用全域 `pip install`；新增依賴須更新 `requirements.txt` 並安裝進 `.venv`。
- **模組解耦原則**：
  - 確定性規則模組（如 `ERRANT`、`Words-CEFR` SQLite）必須與 LLM 生成邏輯分離，不可混寫在單一 prompt 或單一函式中。
- **LLM 統一封裝與安全性**：
  - 後續所有 LLM API 呼叫皆須經由統一工廠模組（規劃中的 `services/llm_service.py`）執行，支援環境變數切換供應商／模型（開發用 Gemini 3.5 Flash-Lite，Demo 可切換 GPT-6 Luna 備援）、429 Fallback 與 Token／延遲日誌紀錄。
  - **嚴禁**將任何 API Key 硬編碼於程式碼中，或將 `.env` 提交至版本控制。

---

## 可用 Workspace Skills

遇到以下情境時，請依循對應 Skill 的標準程序執行：
- **開工交接與文件同步**：載入 [project-sync](./.agents/skills/project-sync/SKILL.md)
- **環境檢查、冒煙測試與前後端驗收**：載入 [dev-verify](./.agents/skills/dev-verify/SKILL.md)
