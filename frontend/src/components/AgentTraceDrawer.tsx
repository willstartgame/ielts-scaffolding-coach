import { useState } from "react";
import { ChevronDown, ChevronUp, Cpu, Database, Sparkles } from "lucide-react";
import type { AgentTraceEvent, ChinglishInsight } from "../types/api";

interface AgentTraceDrawerProps {
  trace: AgentTraceEvent[];
  insights: ChinglishInsight[];
  resolvedEditIds: Set<string>;
}

const MODULE_META: Record<
  AgentTraceEvent["module_type"],
  { label: string; badgeClass: string }
> = {
  llm: { label: "LLM 多數決", badgeClass: "trace-badge--llm" },
  deterministic: { label: "確定性規則", badgeClass: "trace-badge--det" },
  rag: { label: "ChromaDB RAG", badgeClass: "trace-badge--rag" },
};

export function AgentTraceDrawer({
  trace,
  insights,
  resolvedEditIds,
}: AgentTraceDrawerProps) {
  const [expanded, setExpanded] = useState(false);

  const totalLatencyMs = trace.reduce(
    (sum, item) => sum + Number(item.latency_ms || 0),
    0
  );
  const totalTokens = trace.reduce(
    (sum, item) => sum + Number(item.token_usage?.total_tokens || 0),
    0
  );

  return (
    <section className="trace-drawer" aria-label="幕後 Agent Trace 檢視器">
      <button
        type="button"
        className="trace-drawer__toggle"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
      >
        <div className="trace-drawer__headline">
          <Cpu size={17} aria-hidden="true" />
          <span>幕後診斷與 Agent Trace 檢視器</span>
          <span className="trace-summary-pill">{trace.length} 個節點事件</span>
          <span className="trace-summary-pill">
            總延遲 {totalLatencyMs.toFixed(1)} ms
          </span>
          <span className="trace-summary-pill">{totalTokens} tokens</span>
        </div>
        <span className="trace-drawer__chevron">
          {expanded ? "收合" : "展開證據"}
          {expanded ? (
            <ChevronUp size={16} aria-hidden="true" />
          ) : (
            <ChevronDown size={16} aria-hidden="true" />
          )}
        </span>
      </button>

      {expanded && (
        <div className="trace-drawer__body">
          <p className="muted-caption trace-drawer__desc">
            清楚區分確定性規則引擎（ERRANT、Words-CEFR、Delegation Fence）與生成式模組（Edit-level Majority Voting、ICNALE Chinglish RAG）之執行軌跡。
          </p>

          <ol className="trace-timeline">
            {trace.map((event, idx) => {
              const meta = MODULE_META[event.module_type];
              return (
                <li key={`${event.step_name}-${idx}`} className="trace-item">
                  <div className="trace-item__top">
                    <div className="trace-item__title">
                      <span className={`trace-badge ${meta.badgeClass}`}>
                        {meta.label}
                      </span>
                      <code>{event.step_name}</code>
                    </div>
                    <span className="trace-item__latency">
                      {event.latency_ms.toFixed(2)} ms
                    </span>
                  </div>
                  <p className="trace-item__summary">{event.summary}</p>
                  {event.token_usage && (
                    <div className="trace-item__tokens">
                      <Sparkles size={13} aria-hidden="true" />
                      <span>
                        Prompt: {event.token_usage.prompt_tokens ?? 0} ·
                        Completion: {event.token_usage.completion_tokens ?? 0} ·
                        Total: {event.token_usage.total_tokens ?? 0}
                      </span>
                    </div>
                  )}
                </li>
              );
            })}
          </ol>

          {insights.length > 0 && (
            <div className="rag-sources-panel">
              <div className="rag-sources-panel__head">
                <Database size={15} aria-hidden="true" />
                <h4>ICNALE ChromaDB RAG 檢索來源紀錄</h4>
              </div>
              <div className="rag-sources-grid">
                {insights.map((insight) => {
                  const isUnlocked = resolvedEditIds.has(insight.edit_id);
                  return (
                    <div key={`${insight.edit_id}-${insight.pattern_id}`} className="rag-source-card">
                      <div className="rag-source-card__top">
                        <code>{insight.edit_id}</code>
                        <code>{insight.errant_code}</code>
                        <span className="muted-caption">
                          {(insight.similarity_score * 100).toFixed(0)}%
                        </span>
                      </div>
                      <p className="rag-source-card__title">{insight.title_zh}</p>
                      <p className="muted-caption">
                        Pattern: <code>{insight.pattern_id}</code> · {insight.source}
                      </p>
                      <p className="muted-caption">
                        母語者範例：
                        {isUnlocked && insight.native_example
                          ? insight.native_example
                          : "（需通過該處 Layer 3 驗證後解鎖）"}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
