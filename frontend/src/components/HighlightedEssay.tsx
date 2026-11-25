import { CheckCircle2, HelpCircle, Lock } from "lucide-react";
import type { ReactNode } from "react";
import type { DiagnosticEdit } from "../types/api";

interface HighlightedEssayProps {
  originalEssay: string;
  edits: DiagnosticEdit[];
  selectedEditId: string | null;
  onSelectEdit: (editId: string) => void;
}

function getTierClass(edit: DiagnosticEdit, isSelected: boolean): string {
  const base = edit.resolved
    ? "essay-mark essay-mark--resolved"
    : edit.hint_tier === 2
      ? "essay-mark essay-mark--layer2"
      : "essay-mark essay-mark--layer1";
  return isSelected ? `${base} essay-mark--selected` : base;
}

function getTierIcon(edit: DiagnosticEdit) {
  if (edit.resolved) {
    return <CheckCircle2 size={13} aria-hidden="true" />;
  }
  if (edit.hint_tier === 2) {
    return <HelpCircle size={13} aria-hidden="true" />;
  }
  return <Lock size={13} aria-hidden="true" />;
}

export function HighlightedEssay({
  originalEssay,
  edits,
  selectedEditId,
  onSelectEdit,
}: HighlightedEssayProps) {
  const sortedEdits = [...edits].sort(
    (a, b) => a.start_char - b.start_char || a.end_char - b.end_char
  );

  const nodes: ReactNode[] = [];
  let cursor = 0;

  sortedEdits.forEach((edit) => {
    const start = Math.max(0, Math.min(originalEssay.length, edit.start_char));
    const end = Math.max(start, Math.min(originalEssay.length, edit.end_char));
    const isSelected = edit.edit_id === selectedEditId;

    // Skip overlapping spans gracefully if any edge case ever produces one.
    if (start < cursor) {
      return;
    }

    if (start > cursor) {
      nodes.push(
        <span key={`plain-${cursor}-${start}`}>
          {originalEssay.slice(cursor, start)}
        </span>
      );
    }

    if (start === end) {
      // Zero-width insertion marker (e.g., missing article or punctuation).
      nodes.push(
        <button
          key={edit.edit_id}
          type="button"
          className={`${getTierClass(edit, isSelected)} essay-mark--insertion`}
          onClick={() => onSelectEdit(edit.edit_id)}
          title={`${edit.edit_id} · ${edit.errant_code}`}
        >
          {edit.resolved && edit.suggestion ? `+ ${edit.suggestion}` : "+ 缺漏詞"}
        </button>
      );
    } else {
      const fragment = originalEssay.slice(start, end);
      nodes.push(
        <button
          key={edit.edit_id}
          type="button"
          className={getTierClass(edit, isSelected)}
          onClick={() => onSelectEdit(edit.edit_id)}
          title={`${edit.edit_id} · ${edit.errant_code}`}
        >
          <span>{fragment}</span>
          {edit.resolved && edit.suggestion !== null && (
            <span className="essay-mark__fix">
              {edit.suggestion === "" ? "✕刪除" : `→ ${edit.suggestion}`}
            </span>
          )}
          <span className="essay-mark__code">{edit.errant_code}</span>
        </button>
      );
    }

    cursor = end;
  });

  if (cursor < originalEssay.length) {
    nodes.push(
      <span key={`plain-tail-${cursor}`}>
        {originalEssay.slice(cursor)}
      </span>
    );
  }

  return (
    <div className="essay-highlight-card">
      <div className="essay-highlight-card__header">
        <div>
          <h3>句內錯誤高亮互動區</h3>
          <p className="muted-caption">
            點擊任一標記區間以檢視 ERRANT 標籤並依三層鷹架自行修正
          </p>
        </div>
        <div className="legend-row" aria-label="標記狀態圖例">
          <span className="legend-pill legend-pill--layer1">Layer 1 待定位</span>
          <span className="legend-pill legend-pill--layer2">Layer 2 已啟用線索</span>
          <span className="legend-pill legend-pill--resolved">Layer 3 已驗證</span>
        </div>
      </div>

      <div className="essay-highlight-body" lang="en">
        {originalEssay.trim() ? nodes : <span className="muted-caption">（無草稿內容）</span>}
      </div>

      {sortedEdits.length > 0 && (
        <div className="edit-jump-bar" aria-label="錯誤區間快速跳轉">
          {sortedEdits.map((edit) => {
            const isSelected = edit.edit_id === selectedEditId;
            return (
              <button
                key={`pill-${edit.edit_id}`}
                type="button"
                onClick={() => onSelectEdit(edit.edit_id)}
                className={`jump-pill ${
                  edit.resolved
                    ? "jump-pill--resolved"
                    : edit.hint_tier === 2
                      ? "jump-pill--layer2"
                      : "jump-pill--layer1"
                } ${isSelected ? "is-selected" : ""}`}
              >
                {getTierIcon(edit)}
                <span>{edit.edit_id}</span>
                <code>{edit.errant_code}</code>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
