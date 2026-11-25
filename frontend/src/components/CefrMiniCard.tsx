import { BookOpen } from "lucide-react";
import type { CefrLevel, CefrProfile } from "../types/api";

const CEFR_ORDER: CefrLevel[] = ["A1", "A2", "B1", "B2", "C1", "C2"];

interface CefrMiniCardProps {
  profile: CefrProfile | null;
}

export function CefrMiniCard({ profile }: CefrMiniCardProps) {
  if (!profile) {
    return null;
  }

  const maxCount = Math.max(
    1,
    ...CEFR_ORDER.map((lvl) => Number(profile.level_counts[lvl] ?? 0))
  );

  return (
    <section className="cefr-mini-card" aria-label="Words-CEFR 詞彙難度報告">
      <div className="cefr-mini-card__header">
        <div className="cefr-mini-card__title">
          <BookOpen size={16} aria-hidden="true" />
          <h3>Words-CEFR 確定性詞彙分級</h3>
        </div>
        <span className="latency-chip">
          SQLite {profile.lookup_latency_ms.toFixed(2)} ms
        </span>
      </div>

      <div className="cefr-stats-grid">
        <div className="mini-stat">
          <span className="mini-stat__label">B2+ 高階詞彙比</span>
          <strong className="mini-stat__value">
            {(profile.b2_plus_ratio * 100).toFixed(1)}%
          </strong>
        </div>
        <div className="mini-stat">
          <span className="mini-stat__label">總詞數 / 覆蓋率</span>
          <strong className="mini-stat__value">
            {profile.total_tokens} 詞 · {(profile.coverage_ratio * 100).toFixed(0)}%
          </strong>
        </div>
      </div>

      <div className="cefr-bars">
        {CEFR_ORDER.map((level) => {
          const count = Number(profile.level_counts[level] ?? 0);
          const pct = Math.round((count / maxCount) * 100);
          const isAdvanced = level === "B2" || level === "C1" || level === "C2";
          return (
            <div key={level} className="cefr-bar-row">
              <span className={`cefr-level-tag ${isAdvanced ? "is-advanced" : ""}`}>
                {level}
              </span>
              <div className="cefr-bar-track">
                <div
                  className={`cefr-bar-fill ${isAdvanced ? "is-advanced" : ""}`}
                  style={{ width: `${count > 0 ? Math.max(8, pct) : 0}%` }}
                />
              </div>
              <span className="cefr-bar-count">{count}</span>
            </div>
          );
        })}
      </div>

      {profile.advanced_words.length > 0 && (
        <div className="advanced-words-box">
          <span className="field-label">偵測到 B2+ 學術詞彙</span>
          <div className="word-chip-list">
            {profile.advanced_words.slice(0, 14).map((word) => (
              <span key={word} className="word-chip" lang="en">
                {word}
              </span>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
