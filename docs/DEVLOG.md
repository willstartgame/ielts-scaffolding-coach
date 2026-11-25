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

### ADR-005：解耦 Majority Voting 與確定性 ERRANT，並於測試層強制隔離真實 API 配額
- **日期**：2026-11-25
- **狀態**：已定案 (Accepted)
- **背景與決策**：將 LLM 取樣投票邏輯獨立置於 `services/majority_voting.py`，使 `services/grammar_service.py` 維持 100% 純確定性且可獨立測試；所有模型呼叫統一經過 `services/llm_service.py`（含 `mock`、`gemini`、`openai_compatible` 與 429 指數退避／Fallback）。同時在 `tests/conftest.py` 透過 `autouse` fixture 強制將測試環境鎖定為 `LLM_PROVIDER=mock`，確保即使本機 `.env` 已填入真實金鑰，執行 `pytest` 也不會誤耗外部 API 免費配額。
- **影響**：開發期可在零 API 成本下驗證多數決演算法與 429 Fallback 狀態機；實機連線測試則透過 `scripts/check_llm_connection.py`（單樣本）按需執行。

### ADR-006：SQLite 雙表學習歷程設計、六軸 ERRANT 雷達分類與全端 Delegation Fence UI
- **日期**：2026-11-25
- **狀態**：已定案 (Accepted)
- **背景與決策**：在 `services/db_service.py` 建立 `essay_records`（依 `thread_id` Upsert 並追蹤 `resolved_count` 與 `scaffolding_stage`）與 `errant_events`（正規化紀錄每次 ERRANT 代碼與固定六大弱點軸線：`VERB_SVA`、`NOUN_DET`、`CONJ_DISCOURSE`、`PREP_COLLOC`、`ORTH_SPELL`、`OTHER`），確保即使單筆作文只有少數錯誤也能即時繪製完整的 Diagnostic Radar 圖表。後端端點拆分為 `routers/essays.py` 與 `routers/dashboard.py` 並於 `main.py` 掛載 `CORSMiddleware`。前端採用 React 18 + Vite + TypeScript + Recharts，並將 Delegation Fence 原則落實到介面設計——嚴禁提供一鍵全文改寫或顯示全部解答按鈕，僅在 `scaffolding_stage === "layer_3_complete"` 時顯示解鎖後的參考範文對照。
- **影響**：學習者可跨輪保存進度並從 Diagnostic Dashboard 一鍵跳回尚未完成的 LangGraph Checkpointed session；所有端到端資料契約皆透過 `pytest` 與 `tsc -b && vite build` 雙重把關。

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

### ChromaDB Chinglish RAG 跨句脈絡干擾與混合神經符號重排序
- **日期**：2026-11-25
- **問題現象 (Symptom)**：在複合錯句 `"Although he go to school, but there is many student."` 中，`edit_4`（`student` → `students`，`R:NOUN:NUM`）初版僅向 ChromaDB 取 `top_k=3` 候選並使用 `±45` 字元視窗，結果前段 `"Although he go..."` 的詞面重疊把 `twn_although_but` 排進前 3，卻把正解 `twn_plural_after_many` 擠到第 4 名之外，導致 ERRANT 加權無法生效。
- **根因分析 (Root Cause)**：單句多錯誤情境下，過寬的字元視窗會把鄰近子句詞彙帶入向量查詢；若 HNSW 初篩 `n_results` 過窄（`3`），純向量距離可能漏掉帶有正確 `ERRANT` 標籤的模式。
- **解決方案 (Solution)**：將 `ChinglishRAGService` 查詢視窗收斂為編輯點前後 `±24` 字元、強化查詢中 `edit.errant_code` 權重，並將 HNSW 候選池擴大至 `min(max(top_k, 10), total_docs)` 再進行「Cosine 相似度＋ERRANT 代碼 Metadata 加權（精確匹配 `+0.35`、前綴匹配 `+0.15`）」混合重排序；同時以 `icnale_chinglish_{embedding_mode}` 區隔 `onnx` 與離線 `local_hash` 集合避免向量維度衝突。
- **Demo 展示亮點 (Talking Point)**：單純向量 RAG 容易被相鄰子句詞彙帶偏，加入確定性 ERRANT 代碼做「神經符號混合重排序」後，4 個複合錯誤 100% 各自精準命中對應的台灣中式英文教學模式。

### LangGraph 無狀態呼叫與 SQLite Checkpointer 並存及 Delegation Fence 嚴格遮罩
- **日期**：2026-11-25
- **問題現象 (Symptom)**：若直接將 `SqliteSaver` 綁定在模組級 `core.graph.app` 上，未傳入 `config={"configurable": {"thread_id": ...}}` 的既有單輪呼叫（與 `dev-verify` 冒煙指令）會報錯，且在 Windows 測試下未關閉的 SQLite 連線易造成暫存檔鎖死。此外，若只在提示詞要求 LLM「不要洩漏答案」，狀態字典中的 `suggestion` 仍可能透過 API 回應外洩給前端。
- **根因分析 (Root Cause)**：LangGraph 有狀態 Checkpointer 強制要求 `thread_id`；同時 Delegation Fence 不能僅依賴 LLM 自我約束，必須在資料序列化邊界執行確定性遮罩。
- **解決方案 (Solution)**：保留無狀態的 `core.graph.app = build_workflow(checkpointer=None)` 供單輪相容呼叫，並為 `/api/v1/sessions*` 實作 `checkpointed_workflow()` context manager（管理 `SqliteSaver` 與連線釋放）；於 `services/scaffolding_service.py` 實作 `apply_delegation_fence`，在輸出 API 回應時依 `hint_tier`（1/2/3）與 `resolved` 強制遮罩未解鎖項目的 `suggestion`、`native_example` 與整篇 `reference_essay`。
- **Demo 展示亮點 (Talking Point)**：Delegation Fence 不只是 prompt 話術，而是寫在後端 API 邊界的確定性安全閥——就算打開瀏覽器 Network 面板封包，Layer 1/2 階段也絕對看不到解答與參考範文，直到 ERRANT 驗證學生親手改寫通過才逐項解鎖。

### SQLite 測試庫隔離與句內零寬度（Insertion）錯誤高亮渲染
- **日期**：2026-11-25
- **問題現象 (Symptom)**：導入 `services/db_service.py` 寫入 `data/learning_history.sqlite` 後，不同測試案例若共用預設檔案路徑會造成 Dashboard 統計數字相互汙染；同時在前端句內高亮元件中，缺漏字詞（例如 `M:DET`、`M:PUNCT`）在原文對應的字元範圍為 `start_char === end_char`（零長度 Span），若直接套用一般 `<mark>` 切片將看不見任何可點擊元素。
- **根因分析 (Root Cause)**：既有 `tests/conftest.py` 僅隔離了 ChromaDB 與 LangGraph Checkpointer，未對學習歷程 SQLite 路徑做函式級別（function-scoped）隔離；前端切片邏輯則必須同時處理一般字元區間與零寬度插入點。
- **解決方案 (Solution)**：於 `tests/conftest.py` 透過 `tmp_path` 為每個測試案例設定獨立的 `LEARNING_HISTORY_DB` 環境變數；並在 `frontend/src/components/HighlightedEssay.tsx` 依 `start_char` 排序並區分 `start === end` 情節，於精準字元偏移位置渲染可點擊的 `[+ 缺漏詞]` 行內按鈕（通過 Layer 3 驗證後顯示 `+ {suggestion}`）。
- **Demo 展示亮點 (Talking Point)**：前端句內互動不僅支援替換與冗餘字刪除，連「漏字／漏標點」都能精準定位並觸發三層鷹架，且本地測試全程在記憶體／臨時檔案隔離環境跑完、零汙染與零 API 消耗。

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

- **2026-11-25（Phase 4 完成）**：建立 `services/db_service.py`（SQLite 學習歷程雙表、`classify_errant_category` 六大雷達分類、CEFR 趨勢與 session 進度同步）；擴充 `models/schemas.py` 新增 `user_id` 與 Dashboard 查詢模型；將 API 端點拆分為 `routers/essays.py` 與 `routers/dashboard.py`，並於 `main.py` 掛載 `CORSMiddleware`；於 `frontend/` 建置 **React + Vite + TypeScript + Recharts** 全端應用（`HighlightedEssay`、`ScaffoldingPanel`、`CefrMiniCard`、`AgentTraceDrawer`、`DashboardView`，嚴格落實無一鍵全文改寫之 Delegation Fence）；更新 `tests/conftest.py` 隔離 `LEARNING_HISTORY_DB` 並新增 `tests/test_db_service.py`、`tests/test_dashboard_api.py`（`pytest` 49/49 全數通過、LangGraph 離線冒煙通過、`cd frontend; npm run build` 通過）。
- **2026-11-25（Phase 3C 完成 / Phase 3 收尾）**：安裝 `langgraph-checkpoint-sqlite`（`3.1.3`）；實作 `services/scaffolding_service.py`（三層 Delegation Fence 強制遮罩、片段與整句 ERRANT 改寫驗證、蘇格拉底引導回饋）；升級 `core/graph.py` 支援條件路由（`route_action`、`node_unlock_hint`、`node_verify_revision`、`node_supervisor`）與 `checkpointed_workflow()`（`SqliteSaver`），並保留無狀態 `app` 向後相容；於 `main.py` 新增 `/api/v1/sessions*` 多輪互動端點；新增 `tests/test_delegation_fence.py` 與更新 `tests/conftest.py`（40/40 `pytest` 全數通過，LangGraph 離線冒煙測試通過）。
- **2026-11-25（Phase 3B 完成）**：安裝 `chromadb`（`1.5.9`）並建立 16 筆台灣中式英文種子語料（`data/chinglish_seed_patterns.json`）；實作 `services/rag_service.py`（持久化 ChromaDB、離線 `local_hash` / `onnx` 雙模式集合隔離與 ERRANT 混合重排序）與 `scripts/ingest_icnale.py`（支援未來 ICNALE `*TWN*.txt`/`.tsv` 匯入）；擴充 `models/schemas.py`（`ChinglishInsight`、`DiagnosticEdit` 提示欄位、`ScaffoldingResponse.chinglish_insights`），並以真實 ChromaDB RAG 取代 `core/graph.py` 中的 `node_chinglish_analysis` stub；新增 `tests/test_rag_service.py`（36/36 `pytest` 全數通過，LangGraph 離線冒煙測試 4/4 精準命中）。
- **2026-11-25（Phase 3A 完成）**：安裝 `python-dotenv` 與 `google-genai` 至 `.venv` 並新增 `.env.example`；實作統一 LLM 閘道 `services/llm_service.py`（支援 `mock`、`gemini`、`openai_compatible`、429 指數退避重試／Fallback、Token 與延遲日誌）；實作解耦的 Edit-level Majority Voting（`services/majority_voting.py`）與 `AgentTraceEvent` 遙測欄位；整合至 `core/graph.py`、`main.py` 並新增 `scripts/check_llm_connection.py`；建立 `tests/conftest.py` 配額保護與 `tests/test_llm_service.py`、`tests/test_majority_voting.py`（31/31 `pytest` 全數通過，LangGraph 離線冒煙測試通過）。
- **2026-11-25（Phase 2 完成）**：新增 `.gitignore` 本地資料規則與 `scripts/download_cefr_db.py`，下載並驗證 `data/word_cefr_minified.db`（172,782 詞、248,184 筆詞性分級）；實作 `services/cefr_service.py`（唯讀 CTE 批次查詢，285 詞實測 `2.21 ms`）；擴充 `models/schemas.py`（`CefrProfile`、`ScaffoldingResponse.cefr_profile`）、`core/graph.py`（新增 `node_cefr_analysis`）與 `main.py`；新增 `tests/test_cefr_service.py` 並更新 `tests/test_workflow_api.py`（20/20 `pytest` 全數通過，LangGraph 離線冒煙測試通過）。
- **2026-11-25（Phase 2 Step 1）**：升級 `models/schemas.py` 新增 `DiagnosticEdit` 並擴充 `ScaffoldingResponse.diagnostic_edits`；重構 `services/grammar_service.py` 抽出 `extract_edits` 與 `analyze_grammar_detailed`（修正 `tokenise=True` 標點黏連問題並實作插入／刪除／替換字元 Span 解析）；串接 `core/graph.py`（`AgentState.diagnostic_edits`）與 `main.py`；安裝 `pytest` 至 `.venv` 並新增 `tests/test_grammar_service.py`、`tests/test_workflow_api.py`（13/13 通過，LangGraph 離線冒煙測試通過）。
- **2026-11-25**：完成專案記憶與協作基礎建設（建立 `AGENTS.md`、`docs/PROJECT_SPEC.md`、`docs/ROADMAP.md`、`docs/ARCHITECTURE.md`、`docs/DEVLOG.md`、`.agents/skills/project-sync/`、`.agents/skills/dev-verify/`，並更新 `README.md`）。現有程式碼維持 Phase 2 確定性診斷原型階段，無異動 Python 原始碼。
