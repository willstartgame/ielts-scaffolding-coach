---
name: dev-verify
description: >-
  Use this skill when checking the local Windows .venv Python environment, running ERRANT and
  LangGraph offline smoke tests, launching the FastAPI development server, or running backend and
  frontend verification checks.
---

# Development Verification Runbook (Windows PowerShell)

本專案位於 Windows 環境，Python 虛擬環境位於專案根目錄 `.venv/`。所有驗證指令皆應使用 `.\.venv\Scripts\python.exe`。

---

## 1. Python 環境與 spaCy 模型檢查

確認核心套件與 `en_core_web_sm` 模型可正常載入：

```powershell
.\.venv\Scripts\python.exe -c "import fastapi, langgraph, errant, spacy; nlp = spacy.load('en_core_web_sm'); print('Core imports + en_core_web_sm OK')"
```

若出現 `en_core_web_sm` 缺失錯誤，執行：

```powershell
.\.venv\Scripts\python.exe -m spacy download en_core_web_sm
```

---

## 2. LangGraph + ERRANT 離線冒煙測試

不啟動伺服器、不呼叫外部 LLM API，直接驗證工作流與 ERRANT 錯誤分類是否正常運作：

```powershell
.\.venv\Scripts\python.exe -c "from core.graph import app; res = app.invoke({'original_essay': 'Although he go to school, but there is many student.', 'grammar_errors': [], 'ielts_feedback': ''}); print(res); assert len(res['grammar_errors']) > 0, 'Expected non-empty ERRANT errors'"
```

預期應印出包含多個 ERRANT 錯誤碼（`grammar_errors` 非空）與 `ielts_feedback` 的字典，且指令以 exit code `0` 結束。

---

## 3. FastAPI 開發伺服器與端點測試

啟動後端 API 伺服器：

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

在另一個 PowerShell 視窗測試健康檢查與草稿送出端點：

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/" -Method Get
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/submit_essay" -Method Post -ContentType "application/json" -Body '{"original_essay": "Although he go to school, but there is many student."}'
```

---

## 4. 後續階段標準驗收指令（Phase 2+ / Phase 4+）

- **Phase 2+ 後端單元測試**（建立 `tests/` 後啟用）：
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Phase 4+ 前端建置與型別檢查**（建立 `frontend/` 後啟用）：
  ```powershell
  cd frontend; npm run build
  ```
