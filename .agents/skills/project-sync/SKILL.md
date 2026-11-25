---
name: project-sync
description: >-
  Use this skill at the start of any coding session to onboard onto the IELTS Scaffolding Coach
  project progress and architecture, and at the end of any feature, bug fix, or experiment to
  synchronize docs/ROADMAP.md, docs/DEVLOG.md, and docs/ARCHITECTURE.md.
---

# Project Sync SOP (開工對焦與完工交接)

使用此 Skill 確保所有 Project Agent 遵循一致的記憶讀寫流程，避免進度脫節或偏離專題範疇。

---

## 1. 開工對焦流程 (Session Start Checklist)

開始撰寫程式碼或修改架構前，依序執行：

1. **讀取即時進度**：開啟 [docs/ROADMAP.md](../../../docs/ROADMAP.md)，檢視頂部 `Current Status Dashboard`（確認 `Current Phase`、`Blockers` 與 `Immediate Next Tasks`）。
2. **檢查工作區狀態**：執行 `git status --short` 確認是否有尚未提交或進行中的修改。
3. **確認技術邊界**：
   - 若任務涉及修改 API、Schema、LangGraph 節點或資料層，讀取 [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md)。
   - 若任務涉及新功能設計或 UI 流程，核對 [docs/PROJECT_SPEC.md](../../../docs/PROJECT_SPEC.md) 的 `MVP` 與 `Explicit Non-Goals`（切勿加入職場 Email 功能或一鍵全文改寫按鈕）。

---

## 2. 完工交接流程 (Session End / Handoff Checklist)

每當完成一個有意義的功能、修掉關鍵 Bug 或取得實驗數據後，**不待使用者提醒，主動執行**：

1. **先跑驗收測試**：依照 [dev-verify](../dev-verify/SKILL.md) 執行對應的環境與冒煙／單元測試，確認無誤後才更新進度。
2. **更新進度儀表板**：編輯 [docs/ROADMAP.md](../../../docs/ROADMAP.md)：
   - 將已完成項目改為 `[x]`。
   - 更新頂部 `Current Phase`、`Last Updated`、`Active Focus` 與 `Immediate Next Tasks (Top 3)`。
3. **追加日誌與 Demo 素材**：編輯 [docs/DEVLOG.md](../../../docs/DEVLOG.md)：
   - 若做了重要技術決策，新增一筆 `ADR-00X`。
   - 若解決了棘手技術問題，依模板寫入 `Technical Challenges & Solutions`。
   - 若跑出 Baseline 對比或試用數據，填入 `Baseline Evaluation & Experiments`。
   - 在 `Session Change Log` 頂端補上一行當日變更摘要。
4. **同步架構契約**：若新增／更名了檔案、端點、Schema 欄位或改動 LangGraph 流程，同步更新 [docs/ARCHITECTURE.md](../../../docs/ARCHITECTURE.md)。
5. **檢查規則預算**：確認根目錄 [AGENTS.md](../../../AGENTS.md) 仍維持精簡索引（遠低於 24 KB 上限），詳細內容放在 `docs/` 而非塞進 `AGENTS.md`。
