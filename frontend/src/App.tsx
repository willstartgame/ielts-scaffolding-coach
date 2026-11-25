import { useCallback, useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  FilePlus2,
  GraduationCap,
  PenTool,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  getDashboardSummary,
  getSession,
  startSession,
  unlockHint,
  verifyRevision,
} from "./api/client";
import { AgentTraceDrawer } from "./components/AgentTraceDrawer";
import { CefrMiniCard } from "./components/CefrMiniCard";
import { DashboardView } from "./components/DashboardView";
import { HighlightedEssay } from "./components/HighlightedEssay";
import { ScaffoldingPanel } from "./components/ScaffoldingPanel";
import { SAMPLE_DRAFTS } from "./data/sampleDrafts";
import type { DashboardSummaryResponse, SessionStateResponse } from "./types/api";

type ActiveTab = "studio" | "dashboard";

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("studio");
  const [userId, setUserId] = useState("default_learner");
  const [draftText, setDraftText] = useState(SAMPLE_DRAFTS[0].essay);
  const [session, setSession] = useState<SessionStateResponse | null>(null);
  const [selectedEditId, setSelectedEditId] = useState<string | null>(null);
  const [studioError, setStudioError] = useState<string | null>(null);
  const [startingSession, setStartingSession] = useState(false);
  const [busyAction, setBusyAction] = useState<"hint" | "verify" | null>(null);

  const [dashboard, setDashboard] = useState<DashboardSummaryResponse | null>(
    null
  );
  const [dashboardLoading, setDashboardLoading] = useState(false);
  const [dashboardError, setDashboardError] = useState<string | null>(null);

  const normalizedUserId = userId.trim() || "default_learner";

  const refreshDashboard = useCallback(async () => {
    setDashboardLoading(true);
    setDashboardError(null);
    try {
      const data = await getDashboardSummary(normalizedUserId, 20);
      setDashboard(data);
    } catch (err) {
      const message = err instanceof Error ? err.message : "未知錯誤";
      setDashboardError(message);
    } finally {
      setDashboardLoading(false);
    }
  }, [normalizedUserId]);

  useEffect(() => {
    if (activeTab === "dashboard") {
      void refreshDashboard();
    }
  }, [activeTab, refreshDashboard]);

  const syncSelectedEdit = (
    nextSession: SessionStateResponse,
    preferredEditId?: string | null
  ) => {
    const edits = nextSession.diagnostic_edits;
    if (edits.length === 0) {
      setSelectedEditId(null);
      return;
    }
    if (
      preferredEditId &&
      edits.some((item) => item.edit_id === preferredEditId)
    ) {
      setSelectedEditId(preferredEditId);
      return;
    }
    const firstUnresolved = edits.find((item) => !item.resolved);
    setSelectedEditId((firstUnresolved ?? edits[0]).edit_id);
  };

  const handleStartSession = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!draftText.trim()) {
      setStudioError("請先輸入或選擇一篇英文草稿。");
      return;
    }
    setStudioError(null);
    setStartingSession(true);
    try {
      const nextSession = await startSession(draftText, normalizedUserId);
      setSession(nextSession);
      syncSelectedEdit(nextSession);
      void refreshDashboard();
    } catch (err) {
      const message = err instanceof Error ? err.message : "啟動診斷失敗";
      setStudioError(message);
    } finally {
      setStartingSession(false);
    }
  };

  const handleRequestHint = async (editId: string) => {
    if (!session) return;
    setStudioError(null);
    setBusyAction("hint");
    try {
      const nextSession = await unlockHint(session.thread_id, editId);
      setSession(nextSession);
      syncSelectedEdit(nextSession, editId);
    } catch (err) {
      const message = err instanceof Error ? err.message : "請求線索失敗";
      setStudioError(message);
    } finally {
      setBusyAction(null);
    }
  };

  const handleVerifyRevision = async (editId: string, revision: string) => {
    if (!session) return;
    setStudioError(null);
    setBusyAction("verify");
    try {
      const nextSession = await verifyRevision(
        session.thread_id,
        editId,
        revision
      );
      setSession(nextSession);
      syncSelectedEdit(nextSession, editId);
      void refreshDashboard();
    } catch (err) {
      const message = err instanceof Error ? err.message : "驗證修正失敗";
      setStudioError(message);
    } finally {
      setBusyAction(null);
    }
  };

  const handleResumeSession = async (threadId: string) => {
    setStudioError(null);
    setStartingSession(true);
    try {
      const restored = await getSession(threadId);
      setSession(restored);
      setDraftText(restored.original_essay);
      syncSelectedEdit(restored);
      setActiveTab("studio");
    } catch (err) {
      const message = err instanceof Error ? err.message : "恢復練習失敗";
      setDashboardError(message);
    } finally {
      setStartingSession(false);
    }
  };

  const handleStartNewDraft = () => {
    setSession(null);
    setSelectedEditId(null);
    setStudioError(null);
  };

  const selectedEdit = useMemo(() => {
    if (!session || !selectedEditId) return null;
    return (
      session.diagnostic_edits.find((e) => e.edit_id === selectedEditId) ?? null
    );
  }, [session, selectedEditId]);

  const matchedInsight = useMemo(() => {
    if (!session || !selectedEdit) return null;
    return (
      session.chinglish_insights.find(
        (item) => item.edit_id === selectedEdit.edit_id
      ) ?? null
    );
  }, [session, selectedEdit]);

  const resolvedEditIds = useMemo(() => {
    if (!session) return new Set<string>();
    return new Set(
      session.diagnostic_edits.filter((e) => e.resolved).map((e) => e.edit_id)
    );
  }, [session]);

  const draftWordCount = useMemo(() => {
    const trimmed = draftText.trim();
    if (!trimmed) return 0;
    return trimmed.split(/\s+/).length;
  }, [draftText]);

  return (
    <div className="app-shell">
      <header className="top-nav">
        <div className="top-nav__inner">
          <div className="brand-block">
            <div className="brand-icon" aria-hidden="true">
              <GraduationCap size={22} />
            </div>
            <div>
              <h1>IELTS Scaffolding Coach</h1>
              <p>混合神經符號架構 · 嚴格遵守 Delegation Fence 委派圍籬</p>
            </div>
          </div>

          <div className="top-nav__controls">
            <label className="learner-input-group">
              <span>學習者 ID</span>
              <input
                type="text"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                placeholder="default_learner"
                maxLength={64}
              />
            </label>

            <nav className="tab-switcher" aria-label="主導覽切換">
              <button
                type="button"
                className={`tab-btn ${activeTab === "studio" ? "is-active" : ""}`}
                onClick={() => setActiveTab("studio")}
              >
                <PenTool size={15} aria-hidden="true" />
                寫作鷹架工作台
              </button>
              <button
                type="button"
                className={`tab-btn ${
                  activeTab === "dashboard" ? "is-active" : ""
                }`}
                onClick={() => setActiveTab("dashboard")}
              >
                <BarChart3 size={15} aria-hidden="true" />
                Diagnostic Dashboard
              </button>
            </nav>
          </div>
        </div>
      </header>

      <main className="main-container">
        {activeTab === "studio" ? (
          <div className="studio-view">
            {studioError && (
              <div className="verify-feedback verify-feedback--fail" role="alert">
                <p>{studioError}</p>
              </div>
            )}

            {!session ? (
              <section className="composer-card" aria-label="草稿編輯與診斷送出">
                <div className="composer-card__header">
                  <div>
                    <h2>貼上你的雅思寫作草稿</h2>
                    <p className="muted-caption">
                      系統將以 Edit-level Majority Voting + Python ERRANT 精準標記錯誤區間，並透過三層鷹架引導你自主修正（預設隱藏完整改寫）。
                    </p>
                  </div>
                  <div className="fence-badge-pill">
                    <ShieldCheck size={15} aria-hidden="true" />
                    無一鍵代寫・防過度委派
                  </div>
                </div>

                <div className="sample-strip" aria-label="快速載入練習範例草稿">
                  {SAMPLE_DRAFTS.map((sample) => (
                    <button
                      key={sample.id}
                      type="button"
                      className={`sample-chip ${
                        draftText === sample.essay ? "is-selected" : ""
                      }`}
                      onClick={() => setDraftText(sample.essay)}
                    >
                      <strong>{sample.title}</strong>
                      <span>{sample.focus}</span>
                    </button>
                  ))}
                </div>

                <form onSubmit={(e) => void handleStartSession(e)}>
                  <label htmlFor="essay-draft-textarea" className="sr-only">
                    雅思英文草稿輸入框
                  </label>
                  <textarea
                    id="essay-draft-textarea"
                    className="essay-textarea"
                    rows={7}
                    value={draftText}
                    onChange={(e) => setDraftText(e.target.value)}
                    placeholder="Paste your IELTS Task 1 or Task 2 draft here..."
                    lang="en"
                  />
                  <div className="composer-footer">
                    <span className="muted-caption">
                      目前字數：{draftWordCount} words · 學習者：
                      <code>{normalizedUserId}</code>
                    </span>
                    <button
                      type="submit"
                      className="btn btn--primary"
                      disabled={startingSession}
                    >
                      {startingSession
                        ? "正在執行混合診斷..."
                        : "開始 ERRANT 診斷與三層鷹架練習"}
                    </button>
                  </div>
                </form>
              </section>
            ) : (
              <>
                <div className="session-toolbar">
                  <div className="session-toolbar__meta">
                    <span className="session-id-pill">
                      Session <code>{session.thread_id}</code>
                    </span>
                    <span className="muted-caption">
                      已完成驗證 {session.resolved_count} / {session.total_edits} 處錯誤
                    </span>
                  </div>
                  <button
                    type="button"
                    className="btn btn--secondary"
                    onClick={handleStartNewDraft}
                  >
                    <FilePlus2 size={15} aria-hidden="true" />
                    撰寫新草稿
                  </button>
                </div>

                <div className="workspace-grid">
                  <div className="workspace-left">
                    <HighlightedEssay
                      originalEssay={session.original_essay}
                      edits={session.diagnostic_edits}
                      selectedEditId={selectedEditId}
                      onSelectEdit={(id) => setSelectedEditId(id)}
                    />
                    <CefrMiniCard profile={session.cefr_profile} />
                  </div>

                  <ScaffoldingPanel
                    session={session}
                    selectedEdit={selectedEdit}
                    matchedInsight={matchedInsight}
                    busyAction={busyAction}
                    onRequestHint={handleRequestHint}
                    onVerifyRevision={handleVerifyRevision}
                  />
                </div>

                {session.scaffolding_stage === "layer_3_complete" &&
                  session.reference_essay !== null && (
                    <section
                      className="reference-unlock-card"
                      aria-label="已解鎖完整參考對照"
                    >
                      <div className="reference-unlock-card__head">
                        <Sparkles size={18} aria-hidden="true" />
                        <div>
                          <h3>Layer 3 全部通過 · 完整參考改寫對照已解鎖</h3>
                          <p className="muted-caption">
                            你已完成本篇所有關鍵錯誤的自主修正，以下是保留原意與立場的最小必要共識修正版本：
                          </p>
                        </div>
                      </div>
                      <div className="reference-compare-grid">
                        <div className="compare-box">
                          <span className="field-label">原始草稿</span>
                          <p lang="en">{session.original_essay}</p>
                        </div>
                        <div className="compare-box compare-box--clean">
                          <span className="field-label">最小共識參考改寫</span>
                          <p lang="en">{session.reference_essay}</p>
                        </div>
                      </div>
                    </section>
                  )}

                <AgentTraceDrawer
                  trace={session.agent_trace}
                  insights={session.chinglish_insights}
                  resolvedEditIds={resolvedEditIds}
                />
              </>
            )}
          </div>
        ) : (
          <DashboardView
            summary={dashboard}
            loading={dashboardLoading}
            error={dashboardError}
            onRefresh={refreshDashboard}
            onResumeSession={handleResumeSession}
          />
        )}
      </main>
    </div>
  );
}
