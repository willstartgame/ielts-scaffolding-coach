import { useEffect, useState } from "react";
import {
  CheckCircle2,
  KeyRound,
  Lightbulb,
  Lock,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import type {
  ChinglishInsight,
  DiagnosticEdit,
  SessionStateResponse,
} from "../types/api";

interface ScaffoldingPanelProps {
  session: SessionStateResponse;
  selectedEdit: DiagnosticEdit | null;
  matchedInsight: ChinglishInsight | null;
  busyAction: "hint" | "verify" | null;
  onRequestHint: (editId: string) => Promise<void>;
  onVerifyRevision: (editId: string, revision: string) => Promise<void>;
}

export function ScaffoldingPanel({
  session,
  selectedEdit,
  matchedInsight,
  busyAction,
  onRequestHint,
  onVerifyRevision,
}: ScaffoldingPanelProps) {
  const [draftRevisions, setDraftRevisions] = useState<Record<string, string>>({});

  useEffect(() => {
    setDraftRevisions({});
  }, [session.thread_id]);

  const currentRevision = selectedEdit
    ? (draftRevisions[selectedEdit.edit_id] ?? "")
    : "";

  const handleRevisionChange = (value: string) => {
    if (!selectedEdit) return;
    setDraftRevisions((prev) => ({
      ...prev,
      [selectedEdit.edit_id]: value,
    }));
  };

  const handleSubmitVerify = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedEdit) return;
    await onVerifyRevision(selectedEdit.edit_id, currentRevision);
  };

  const isLayer3Complete = session.scaffolding_stage === "layer_3_complete";
  const isDeletionEdit = selectedEdit?.errant_code.startsWith("U:") ?? false;
  const activeVerification =
    session.last_verification &&
    selectedEdit &&
    session.last_verification.target_edit_id === selectedEdit.edit_id
      ? session.last_verification
      : null;

  return (
    <aside className="scaffolding-panel" aria-label="Delegation Fence 三層鷹架互動面板">
      <div className="scaffolding-panel__top">
        <div className="stage-stepper" aria-label="三層漸進解鎖進度">
          <div
            className={`stage-step ${
              session.scaffolding_stage === "layer_1" ? "is-active" : "is-done"
            }`}
          >
            <span className="stage-step__num">1</span>
            <span>定位錯誤</span>
          </div>
          <div
            className={`stage-step ${
              session.scaffolding_stage === "layer_2"
                ? "is-active"
                : isLayer3Complete
                  ? "is-done"
                  : ""
            }`}
          >
            <span className="stage-step__num">2</span>
            <span>思維線索</span>
          </div>
          <div className={`stage-step ${isLayer3Complete ? "is-active is-done" : ""}`}>
            <span className="stage-step__num">3</span>
            <span>自主驗證解鎖</span>
          </div>
        </div>

        <div
          className={`fence-banner ${
            isLayer3Complete ? "fence-banner--unlocked" : "fence-banner--locked"
          }`}
        >
          {isLayer3Complete ? (
            <>
              <Sparkles size={16} aria-hidden="true" />
              <span>
                Delegation Fence 已全部完成（{session.resolved_count}/
                {session.total_edits}），完整參考對照已解鎖。
              </span>
            </>
          ) : (
            <>
              <Lock size={16} aria-hidden="true" />
              <span>
                Delegation Fence 保護中：目前完成 {session.resolved_count}/
                {session.total_edits} 處；所有錯誤通過自主驗證前，完整解答與參考範文皆維持隱藏。
              </span>
            </>
          )}
        </div>
      </div>

      <div className="supervisor-bubble">
        <span className="supervisor-bubble__label">Socratic Coach</span>
        <p>{session.feedback_message}</p>
      </div>

      {!selectedEdit ? (
        <div className="empty-edit-box">
          {session.total_edits === 0 ? (
            <p>
              本篇草稿未偵測到共識文法錯誤，無須修正即可直接檢視下方的詞彙與參考資訊。
            </p>
          ) : (
            <p>請點擊左側任一高亮錯誤區間，開始三層漸進引導修正。</p>
          )}
        </div>
      ) : (
        <div className="edit-inspector">
          <div className="edit-inspector__head">
            <div className="edit-badges">
              <span className="badge badge--id">{selectedEdit.edit_id}</span>
              <code className="badge badge--code">{selectedEdit.errant_code}</code>
              {selectedEdit.vote_ratio && (
                <span className="badge badge--vote">
                  多數決 {selectedEdit.vote_ratio}
                </span>
              )}
            </div>
            <span
              className={`tier-status ${
                selectedEdit.resolved
                  ? "tier-status--3"
                  : selectedEdit.hint_tier === 2
                    ? "tier-status--2"
                    : "tier-status--1"
              }`}
            >
              {selectedEdit.resolved
                ? "Layer 3 已解鎖"
                : selectedEdit.hint_tier === 2
                  ? "Layer 2 線索中"
                  : "Layer 1 待解鎖"}
            </span>
          </div>

          <div className="target-fragment-box">
            <span className="field-label">待修正原文片段</span>
            <div className="target-fragment-value" lang="en">
              {selectedEdit.original_text ? (
                <mark>{selectedEdit.original_text}</mark>
              ) : (
                <span className="muted-caption">（此處為缺漏插入點，原文無字元）</span>
              )}
            </div>
          </div>

          {/* Layer 1 -> Layer 2 unlock trigger */}
          {!selectedEdit.resolved && selectedEdit.hint_tier === 1 && (
            <div className="layer-action-box">
              <p className="muted-caption">
                Layer 1 僅標出錯誤範圍與 ERRANT 代碼。若需要中式英文思維剖析與寫作提示，可解鎖 Layer 2 線索（仍不直接洩漏答案）。
              </p>
              <button
                type="button"
                className="btn btn--secondary"
                disabled={busyAction !== null}
                onClick={() => void onRequestHint(selectedEdit.edit_id)}
              >
                <Lightbulb size={16} aria-hidden="true" />
                {busyAction === "hint" ? "正在解鎖線索..." : "請求 Layer 2 跨語言線索"}
              </button>
            </div>
          )}

          {/* Layer 2 clue & ICNALE Chinglish RAG explanation */}
          {selectedEdit.hint_tier >= 2 && (
            <div className="clue-card">
              <div className="clue-card__title">
                <Lightbulb size={16} aria-hidden="true" />
                <span>Layer 2 蘇格拉底線索與 Chinglish 解析</span>
              </div>
              {selectedEdit.scaffolding_hint && (
                <p className="clue-card__hint">{selectedEdit.scaffolding_hint}</p>
              )}
              {selectedEdit.chinglish_explanation && (
                <p className="clue-card__explain">
                  {selectedEdit.chinglish_explanation}
                </p>
              )}
              {matchedInsight && (
                <div className="rag-meta-box">
                  <div className="rag-meta-box__row">
                    <strong>{matchedInsight.title_zh}</strong>
                    <span className="muted-caption">
                      來源：{matchedInsight.source} · 相似度{" "}
                      {(matchedInsight.similarity_score * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="rag-meta-box__example" lang="en">
                    常見誤寫：<span>{matchedInsight.learner_example}</span>
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Layer 3 manual verification form (locked until ERRANT passes) */}
          {!selectedEdit.resolved ? (
            <form className="verify-form" onSubmit={(e) => void handleSubmitVerify(e)}>
              <label htmlFor="manual-revision-input" className="field-label">
                Layer 3 親手修正並送出 ERRANT 驗證
              </label>
              <input
                id="manual-revision-input"
                type="text"
                className="text-input"
                value={currentRevision}
                onChange={(e) => handleRevisionChange(e.target.value)}
                placeholder={
                  isDeletionEdit
                    ? "此為冗餘詞（U:*），留空直接點擊驗證即可代表刪除"
                    : "輸入修正後的單字／片語，或整句改寫..."
                }
                disabled={busyAction !== null}
              />
              <p className="helper-note">
                {isDeletionEdit
                  ? "提示：針對冗餘詞（U:*）錯誤，保持輸入框空白並送出驗證即表示「刪除此多餘字詞」。"
                  : "提示：可僅輸入此區間的修正詞彙（如 goes、students），或直接貼上修正後的完整句子。"}
              </p>

              <button
                type="submit"
                className="btn btn--primary"
                disabled={busyAction !== null}
              >
                <Send size={15} aria-hidden="true" />
                {busyAction === "verify"
                  ? "ERRANT 驗證中..."
                  : "送出修正並由 ERRANT 驗證"}
              </button>
            </form>
          ) : (
            <div className="unlocked-card">
              <div className="unlocked-card__title">
                <KeyRound size={16} aria-hidden="true" />
                <span>Layer 3 已通過驗證・正解與母語對照已解鎖</span>
              </div>
              <div className="unlocked-card__row">
                <span className="field-label">建議修正</span>
                <code className="unlocked-answer" lang="en">
                  {selectedEdit.suggestion === ""
                    ? "（刪除此冗餘詞）"
                    : selectedEdit.suggestion}
                </code>
              </div>
              {matchedInsight?.native_example && (
                <div className="unlocked-card__row">
                  <span className="field-label">母語者自然對照例句</span>
                  <p className="native-example" lang="en">
                    {matchedInsight.native_example}
                  </p>
                </div>
              )}
            </div>
          )}

          {activeVerification && (
            <div
              className={`verify-feedback ${
                activeVerification.passed
                  ? "verify-feedback--pass"
                  : "verify-feedback--fail"
              }`}
              role="status"
            >
              {activeVerification.passed ? (
                <CheckCircle2 size={16} aria-hidden="true" />
              ) : (
                <ShieldAlert size={16} aria-hidden="true" />
              )}
              <div>
                <p>{activeVerification.message}</p>
                {!activeVerification.passed &&
                  activeVerification.remaining_error_codes.length > 0 && (
                    <p className="verify-feedback__codes">
                      仍偵測到：
                      {activeVerification.remaining_error_codes.join(", ")}
                    </p>
                  )}
              </div>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
