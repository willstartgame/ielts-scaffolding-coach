# IELTS Scaffolding Coach — 專題規格書 (Project Specification)

本文件為 **IELTS Scaffolding Coach（雅思寫作鷹架教練）** 課程專題的 Single Source of Truth，整合 Idea Proposal、研究背景（方向三）與課程三階段評分基準。

---

## 1. 問題定義與實證依據 (Problem Statement)

目前 EFL（English as a Foreign Language）學習者在準備雅思學術寫作（IELTS Writing）時，過度依賴通用 LLM（如直接貼給 ChatGPT 改寫）會造成三大結構性失效點：

1. **過度委派 (Over-Delegation) 導致留存率低迷**：
   - 實證研究顯示，當學生將整句生成與文法修正外包給 AI 後，雖能立即產出表面流暢的句子，但因未參與「構思與修正」的認知歷程，低程度學習者在數週後獨立寫作評估中的句型保留率會驟跌至 **14.0%**。
2. **過度修改 (Over-Correction) 掩蓋真實弱點與立場**：
   - 直接提示 LLM 進行文法錯誤修正（GEC）時，模型常為了追求流暢度而大幅改寫原本正確的表達，甚至抹除作者原有的立場標記（Stance Markers，如 Hedges、Boosters、自我指涉），干擾學習者辨識自身真實文法盲點。
3. **母語干擾 (L1 Interference / Chinglish)**：
   - 台灣大學生在英語學術寫作中常出現中式英文直譯（如 *Although ... but ...*、*Because ... so ...*、動詞搭配與主謂一致錯誤；研究指出華語大學生作文中時態與動詞型態誤用約佔所有錯誤詞元的 26%，第三人稱單數主詞動詞一致單項即佔 7%）。商業文法工具偏重表層語法，無法針對中文思維遷移提供深層語境剖析。

---

## 2. 為什麼需要生成式 AI？混合架構職責分工

本系統採用 **「確定性診斷 × 生成式 AI 編排」混合神經符號架構 (Hybrid Neuro-Symbolic Architecture)**，跳脫「單純包一層 ChatGPT API」的 Thin Wrapper 陷阱（*LLM-Powered but Rule-Grounded*）：

| 系統層級 | 核心模組 / 技術 | 職責邊界 |
| :--- | :--- | :--- |
| **確定性規則層 (Deterministic)** | `Python ERRANT` + `spaCy` | 自動對齊原句與共識修正句，輸出標準化文法錯誤碼（如 `R:VERB:SVA`），作為 LLM 解釋的客觀依據。 |
| **確定性規則層 (Deterministic)** | `Words-CEFR SQLite` | 毫秒級（約 3 ms）比對與統計雅思作文詞彙的 A1–C2 難度分級與覆蓋率。 |
| **生成式 AI 取樣診斷** | `Edit-level Majority Voting` | 讓輕量 LLM 進行多次獨立改錯取樣（`k = 3..5`），僅保留多數樣本一致同意的最小必要修改，抑制過度改寫。 |
| **生成式 AI 跨語言解析** | `ICNALE Chinglish RAG` | 檢索 ICNALE 台灣大學生語料與母語者對照資料，以白話文具體剖析「為何此中文直譯在英文語境不自然」。 |
| **生成式 AI 鷹架引導** | `LangGraph Socratic Supervisor` + `Delegation Fence` | 針對任意未知的雅思題目與寫作意圖，執行三層漸進式蘇格拉底對話引導與 Checkpointing 記憶狀態。 |

---

## 3. 專題範疇界定 (Scope Definition)

### A. MVP 核心功能（第 1–6 週必完成）

1. **Edit-level Majority Voting + ERRANT 診斷層**：
   - 使用者提交雅思作文草稿後，後端以輕量 LLM 進行 `k=3..5` 次取樣，執行編輯層多數決以過濾非共識的過度改寫，再交由 ERRANT 標記標準錯誤碼與句內位置（span）。
2. **Words-CEFR SQLite 詞彙分析**：
   - 計算草稿的詞彙 CEFR 分布與高階詞彙覆蓋率，作為輔助診斷指標。
3. **ICNALE Chinglish RAG 解題器**：
   - 整合 ICNALE（亞洲／台灣學習者英語語料庫）建立本地向量檢索庫（ChromaDB），針對特定中式英文錯誤對比「學生寫法」與「母語者思維差異」。
4. **Delegation Fence（委派圍籬）互動介面**：
   - **預設隱藏完整改寫答案**。學生點擊錯誤標記時，LangGraph 啟動三層漸進提示：
     - **Layer 1**：高亮錯誤區間與 ERRANT 錯誤類別。
     - **Layer 2**：給出針對性的句型線索或跨語言思維提示（不直接給答案）。
     - **Layer 3**：學生親手修改並送出驗證，通過檢核後才解鎖參考範文／完整對照（搭配 LangGraph Checkpointing 維持多輪狀態）。
5. **Diagnostic Dashboard（幕後診斷與弱點追蹤面板）**：
   - 將使用者歷次 ERRANT 錯誤分布與詞彙弱點持久化至 SQLite，動態繪製個人能力雷達圖。
   - 提供可折疊的 **Agent Trace 檢視器**，在 Final Demo 時直接呈現確定性模組證據與多代理人決策軌跡。

### B. 量化基準驗證（第 7–8 週必完成）

- 從 **ICNALE 台灣大學生作文資料集** 抽樣（目標 `n = 20` 篇），對比「本混合系統」與「單純裸呼叫一次 LLM（Baseline）」在以下維度的實測差異：
  - 改寫幅度／過度修改抑制率（Edit Rate / Token Change Ratio）
  - 錯誤偵測與 ERRANT 標記精準度
  - 原意與作者立場保留度
  - 平均延遲與 Token 消耗

### C. Stretch Goals（第 7–9 週視進度擴充）

- **Stretch Goal A — IELTS 學術立場標記 (Stance Markers) 檢核**：檢測作文中的 Hedges、Boosters 與自我指涉是否因改寫而流失，確保符合雅思學術寫作語域要求。
- **Stretch Goal B — `py-fsrs` (FSRS-6) 個人常錯文法複習排程**：針對使用者歷次高頻 ERRANT 錯誤類型，運用 FSRS-6 遺忘曲線排程下次複習提示。

### D. Explicit Non-Goals（明確不做項目）

- **職場 Email 語用與禮貌光譜代理人**：原研究文件「方向三」涵蓋職場 Email 情境，本專題明確聚焦於 **IELTS 雅思學術寫作**，不納入職場 Email 功能。
- **繞過鷹架的一鍵全文改寫按鈕**：主介面不得提供「貼上全文 → 直接輸出完美範文」的功能，以免違背 Delegation Fence 核心價值。
- **多租戶雲端 SaaS 架構**：不做複雜的會員註冊、OAuth 權限控管或付費訂閱計費系統（本地單機／單使用者切換即可）。

---

## 4. 模型選型、預算控制與 2026–2027 避坑策略

- **開發期模型策略**：優先使用 **Gemini 3.5 Flash-Lite**（免費層實測配額約 500 RPD / 15 RPM，遠高於主力 Flash 模型的 20 RPD 限制），並將固定系統提示詞置於 Prompt 前綴以最大化 Prompt Caching 效益。
- **Groq 免費層避坑**：Groq 免費方案雖推論極快，但整個 Organization 共享 **8,000 TPM** 上限；單次塞入過長 ICNALE RAG 上下文易立即觸發 `429` 錯誤，故不建議將長 RAG 呼叫綁死於 Groq Free。
- **2026 年底定價變動注意**：
  - Gemini 4 Argon 將於 **2026-12-01** 翻倍漲價；Gemini 3.8 / 3.6 Flash 促銷費率僅至 **2026-12-31**。
- **Demo 日與備援機制**：
  - 透過統一的 `services/llm_service.py` 支援環境變數切換與雙供應商 Fallback。Demo 當天切換至超低價付費模型（如 **GPT-6 Luna** 約 \$0.10/\$0.50 per 1M tokens 或付費版 Flash-Lite），單場 Demo 成本低於台幣 5 元即可消除現場 429 限流風險。
  - 另須注意 Gemini 免費層請求內容可能用於產品改進，Demo 測試資料應避免輸入敏感個資。

---

## 5. 課程三階段評分對應與 Final Demo 展示清單

1. **第一階段：Idea Proposal** — 已完成五題核心構想企劃（痛點、為何用 GenAI、混合技術棧、MVP 流程、創新與驗證規劃）。
2. **第二階段：System Development（8–10 週）** — 採 **Diagnostics-First（確定性診斷優先）** 節奏推進（詳見 [ROADMAP.md](./ROADMAP.md)）。
3. **第三階段：Final Demo 五段式高分展示清單**：
   1. **真實痛點 Live 操作**：現場輸入充滿中式英文直譯的雅思草稿，展示端到端三層 Delegation Fence 引導修正流程。
   2. **展開「幕後診斷追蹤面板」**：即時打開 Agent Trace 檢視器，證明確定性模組（ERRANT、Words-CEFR）與 LLM（Majority Voting 過濾紀錄、Chinglish RAG）的明確分工。
   3. **開發難題與解法**：直接引用 [DEVLOG.md](./DEVLOG.md) 記錄的真實踩坑與架構優化案例。
   4. **坦誠剖析實測限制**：主動說明系統邊界（例如高分段 C1–C2 作文鑑別力天花板、本地規則覆蓋邊界、單學期無法驗證跨月長期留存成效）。
   5. **前沿未來改進方向**：提出下一步演進路線（如導入 CHI 2025 **TeachTune** 模擬多元程度學生進行壓力測試、**Reflect-and-Revise** 評分規準校準，或借鏡台師大 BEA 2026 **RABIT** 理由蒸餾技術）。
