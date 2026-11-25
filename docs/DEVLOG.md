# IELTS Scaffolding Coach — 決策、踩坑與實驗日誌 (DevLog)

本文件同時扮演三種角色：**架構決策紀錄 (ADR)**、**開發難題與解法知識庫**，以及 **期末 Final Demo 量化驗證證據區**。

---

## 1. Architecture Decision Records (ADRs)

### ADR-001：採用「確定性診斷 × 生成式 AI」混合架構與 Delegation Fence
- **日期**：2026-11-25
- **狀態**：已定案 (Accepted)
- **背景與決策**：通用 LLM 直接改錯容易導致過度委派（低程度學生句型留存率跌至 14.0%）與過度修改（抹除作者立場標記）。因此決定將「客觀錯誤偵測與分級」交給確定性模組（ERRANT、Words-CEFR）搭配 Edit-level Majority Voting，「引導與解釋」交給 LangGraph Socratic Scaffolding 與 ICNALE RAG，並在 UI 層強制以 Delegation Fence 預設隱藏完整改寫。
- **影響**：後端必須將確定性服務與 LLM 呼叫完全解耦，前端須圍繞「三層漸進解鎖」而非單純對話框設計。

### ADR-002：MVP 嚴格聚焦雅思學術寫作，排除職場 Email 情境
- **日期**：2026-11-25
- **狀態**：已定案 (Accepted)
- **背景與決策**：原研究報告「方向三」同時包含「雅思／學術中式英文寫作」與「職場 Email 語用」。為避免學期 8–10 週範圍失控，MVP 嚴格鎖定提案書的雅思寫作五大核心與 ICNALE Baseline 實驗；將「IELTS 學術立場標記檢核」與「`py-fsrs` 錯題排程」列為 Stretch Goals，並將「職場 Email 語用／禮貌光譜」列為明確 Non-Goal。

### ADR-003：鎖定全端與儲存技術棧基準
- **日期**：2026-11-25
- **狀態**：已定案 (Accepted)
- **背景與決策**：後端維持 `FastAPI + LangGraph + ERRANT + spaCy`；前端鎖定 **React + Vite + TypeScript** 以支援精準的句內高亮點擊、三層漸進解鎖與雷達圖；本地儲存使用 **SQLite**（兼顧弱點歷史與 LangGraph Checkpointing）；RAG 向量庫使用本地 **ChromaDB**；所有 LLM 呼叫統一經由 `services/llm_service.py`（開發期用 Gemini 3.5 Flash-Lite，Demo 支援切換 GPT-6 Luna 等付費備援防 429）。

### ADR-004：建立漸進揭露式專案記憶架構
- **日期**：2026-11-25
- **狀態**：已定案 (Accepted)
- **背景與決策**：採用根目錄 `AGENTS.md`（精簡常駐規則）＋ `docs/` 分層文件（`PROJECT_SPEC.md`、`ROADMAP.md`、`ARCHITECTURE.md`、`DEVLOG.md`）＋ `.agents/skills/`（`project-sync`、`dev-verify`），讓跨對話的 Project Agent 能在低 Context 耗損下快速對焦並自動化同步進度。

---

## 2. Technical Challenges & Solutions（開發難題與解法 — Final Demo 素材）

> 💡 **記錄規範**：每當解掉一個真實的架構、效能、Prompt、API 限流或資料對齊問題，請依以下格式追加，期末可直接整理進 Final Demo 第 3 段。

### [Template] 問題標題
- **日期**：YYYY-MM-DD
- **問題現象 (Symptom)**：...
- **根因分析 (Root Cause)**：...
- **解決方案 (Solution)**：...
- **Demo 展示亮點 (Talking Point)**：...

### ERRANT `parse(tokenise=False)` 預設行為導致標點黏連與錯誤碼誤判
- **日期**：2026-11-25
- **問題現象 (Symptom)**：在句子 `"Although he go to school, but there is many student."` 中，ERRANT 原本將 `student` → `students` 誤判為籠統的 `R:NOUN`，且 `o_str` 變成 `'student.'`（把句尾句點黏進 token），導致前端文字高亮 Span 會連同標點一起畫線。
- **根因分析 (Root Cause)**：`errant.annotator.parse(text)` 預設 `tokenise=False`（僅依空白切分），未執行 spaCy 英文分詞，使標點符號與相鄰單字黏連，進一步干擾 ERRANT 的詞形比對與字元偏移映射。另外測試中亦觀測到 `Because ..., so ...` 句型的冗餘 `so` 會被 `en_core_web_sm` 標為 `ADV`，因此 ERRANT 確定性分類為 `U:ADV`（而非 `but` 的 `U:CONJ`），Phase 3 ICNALE RAG 解釋層須一併對映此兩類中式英文關聯詞碼。
- **解決方案 (Solution)**：在 `services/grammar_service.py` 的 `extract_edits` 中一律改用 `annotator.parse(..., tokenise=True)`，並透過 `_resolve_char_span` 安全換算字元起訖索引（替換／刪除取 `o_toks.start_char..end_char`；句中與句尾插入則分別對應 `orig_doc[o_start].idx` 與 `len(original_text)`），使 `student` 正確分類為 `R:NOUN:NUM` 且 `original_text[start_char:end_char]` 精準對齊原文。
- **Demo 展示亮點 (Talking Point)**：這說明「確定性模組也必須經過邊界單元測試驗證」——只修一個 `tokenise=True` 與插入型 Span 處理，就能確保前端句內高亮在替換、刪除與缺漏插入三種情況下零偏移誤差。

### Words-CEFR SQLite 執行緒安全批次查詢與毫秒級延遲設計
- **日期**：2026-11-25
- **問題現象 (Symptom)**：原始參考範例（`Text-Analizer.ipynb`）使用全域單一 `sqlite3.Connection` 與額外套件 `lemminflect`，不適用於 FastAPI 多執行緒並發請求，且若逐詞查詢 SQLite 會產生大量往返延遲。
- **根因分析 (Root Cause)**：SQLite 連線預設不可跨執行緒共用；同時單篇雅思作文通常含 250+ 詞，若未利用索引做單次批次查詢，效能將受限於 I/O 往返。
- **解決方案 (Solution)**：在 `services/cefr_service.py` 改用每次呼叫開啟並安全關閉的唯讀 URI 連線（`file:{path}?mode=ro`），透過 SQL CTE `VALUES (?, ?)` 批次查詢（每批上限 400 組，避開參數上限），並以既有 `spaCy en_core_web_sm` 進行輕量分詞、縮寫展開與雙階段（原形優先 → Lemma 回退）查詢，免除 `lemminflect` 額外依賴。
- **Demo 展示亮點 (Talking Point)**：在 `tests/test_cefr_service.py` 實測 285 詞雅思段落，SQLite 查詢耗時僅 **`2.21 ms`**（覆蓋率 100%），證明確定性詞彙分級幾乎零延遲且完全不消耗 LLM Token。

---

## 3. Baseline Evaluation & Experiments（量化實測區）

> 💡 **驗證目標（Phase 5）**：從 ICNALE 台灣大學生作文抽樣 `n = 20` 篇，對比「本混合系統」與「單純裸呼叫單一 LLM（Baseline）」。

| 評估指標 | 單一 LLM Baseline | 本混合系統 (Majority Voting + ERRANT) | 差異 / 觀察備註 |
| :--- | :---: | :---: | :--- |
| 平均改寫幅度 (Token Edit Rate %) | *TBD* | *TBD* | 預期混合系統顯著較低（抑制過度修改） |
| 原意與立場標記保留率 (%) | *TBD* | *TBD* | *TBD* |
| ERRANT 可驗證錯誤碼精準度 | *TBD* | *TBD* | *TBD* |
| 平均單篇處理延遲 (s) | *TBD* | *TBD* | *TBD* |
| 平均單篇 Token 消耗 / 成本 | *TBD* | *TBD* | *TBD* |

---

## 4. Known System Limitations（已知限制 — Final Demo 坦誠剖析用）

1. **[Phase 2 現況限制]** 目前 `services/grammar_service.py` 僅使用 `_apply_dummy_corrections` 的有限正則規則產生對照句，無法偵測規則以外的時態、搭配詞或語意錯誤（將於 Phase 3 以 Edit-level Majority Voting 取代）。
2. **[模型評估邊界]** 既有實證研究指出 LLM 對高分段（C1–C2）英文作文的細微品質鑑別力偏低。
3. **[實驗時間邊界]** 單一學期開發週期內能驗證即時改寫抑制與短期同學試用回饋，但尚無法實測跨數月的長期語言留存成效（此點須於 Final Demo 主動說明）。
4. **[免費層限流風險]** 開發期免費層 API（特別是 Groq 8K TPM 或 Gemini Flash 主力模型低 RPD）不適合直接用於現場 Demo，須依賴雙供應商切換機制。

---

## 5. Session Change Log（交接變更日誌）

- **2026-11-25（Phase 2 完成）**：新增 `.gitignore` 本地資料規則與 `scripts/download_cefr_db.py`，下載並驗證 `data/word_cefr_minified.db`（172,782 詞、248,184 筆詞性分級）；實作 `services/cefr_service.py`（唯讀 CTE 批次查詢，285 詞實測 `2.21 ms`）；擴充 `models/schemas.py`（`CefrProfile`、`ScaffoldingResponse.cefr_profile`）、`core/graph.py`（新增 `node_cefr_analysis`）與 `main.py`；新增 `tests/test_cefr_service.py` 並更新 `tests/test_workflow_api.py`（20/20 `pytest` 全數通過，LangGraph 離線冒煙測試通過）。
- **2026-11-25（Phase 2 Step 1）**：升級 `models/schemas.py` 新增 `DiagnosticEdit` 並擴充 `ScaffoldingResponse.diagnostic_edits`；重構 `services/grammar_service.py` 抽出 `extract_edits` 與 `analyze_grammar_detailed`（修正 `tokenise=True` 標點黏連問題並實作插入／刪除／替換字元 Span 解析）；串接 `core/graph.py`（`AgentState.diagnostic_edits`）與 `main.py`；安裝 `pytest` 至 `.venv` 並新增 `tests/test_grammar_service.py`、`tests/test_workflow_api.py`（13/13 通過，LangGraph 離線冒煙測試通過）。
- **2026-11-25**：完成專案記憶與協作基礎建設（建立 `AGENTS.md`、`docs/PROJECT_SPEC.md`、`docs/ROADMAP.md`、`docs/ARCHITECTURE.md`、`docs/DEVLOG.md`、`.agents/skills/project-sync/`、`.agents/skills/dev-verify/`，並更新 `README.md`）。現有程式碼維持 Phase 2 確定性診斷原型階段，無異動 Python 原始碼。
