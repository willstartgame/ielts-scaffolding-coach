import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, ArrowUpRight, RefreshCw } from "lucide-react";
import type { CefrLevel, DashboardSummaryResponse } from "../types/api";

const CEFR_LEVELS: CefrLevel[] = ["A1", "A2", "B1", "B2", "C1", "C2"];

interface DashboardViewProps {
  summary: DashboardSummaryResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh: () => Promise<void>;
  onResumeSession: (threadId: string) => Promise<void>;
}

function formatStageLabel(stage: string): string {
  if (stage === "layer_3_complete") return "Layer 3 完成";
  if (stage === "layer_2") return "Layer 2 引導中";
  return "Layer 1 初始診斷";
}

function formatDateTime(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString("zh-TW", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function DashboardView({
  summary,
  loading,
  error,
  onRefresh,
  onResumeSession,
}: DashboardViewProps) {
  if (loading && !summary) {
    return (
      <div className="dashboard-state-card">
        <p>正在載入學習診斷紀錄與 ERRANT 統計...</p>
      </div>
    );
  }

  if (error && !summary) {
    return (
      <div className="dashboard-state-card dashboard-state-card--error">
        <p>無法載入 Diagnostic Dashboard：{error}</p>
        <button
          type="button"
          className="btn btn--secondary"
          onClick={() => void onRefresh()}
        >
          重試
        </button>
      </div>
    );
  }

  if (!summary) {
    return null;
  }

  const cefrBarData = CEFR_LEVELS.map((level) => ({
    level,
    count: Number(summary.aggregate_cefr_counts[level] ?? 0),
  }));

  const trendData = summary.cefr_trend.map((point) => ({
    label: point.label,
    b2PlusPct: Number((point.b2_plus_ratio * 100).toFixed(1)),
    resolvedRatioPct:
      point.total_edits > 0
        ? Number(((point.resolved_count / point.total_edits) * 100).toFixed(1))
        : 100,
    wordCount: point.word_count,
  }));

  const radarData = summary.radar_metrics.map((axis) => ({
    label: axis.label,
    count: axis.count,
    ratioPct: Number((axis.ratio * 100).toFixed(1)),
  }));

  const errantEntries = Object.entries(summary.errant_code_counts);

  return (
    <div className="dashboard-view">
      <div className="dashboard-header-bar">
        <div>
          <h2>Diagnostic Dashboard｜個人學習診斷追蹤</h2>
          <p className="muted-caption">
            學習者：<code>{summary.user_id}</code> · 資料來源：SQLite 持久化歷史庫
          </p>
        </div>
        <button
          type="button"
          className="btn btn--secondary"
          onClick={() => void onRefresh()}
          disabled={loading}
        >
          <RefreshCw size={15} aria-hidden="true" />
          {loading ? "更新中..." : "重新整理統計"}
        </button>
      </div>

      {error && (
        <div className="verify-feedback verify-feedback--fail" role="alert">
          <p>更新失敗：{error}</p>
        </div>
      )}

      <div className="kpi-grid">
        <article className="kpi-card">
          <span className="kpi-card__label">累計練習作文</span>
          <strong className="kpi-card__value">{summary.total_essays} 篇</strong>
        </article>
        <article className="kpi-card">
          <span className="kpi-card__label">累計 ERRANT 錯誤</span>
          <strong className="kpi-card__value">{summary.total_errors} 處</strong>
        </article>
        <article className="kpi-card">
          <span className="kpi-card__label">自主修正通過率</span>
          <strong className="kpi-card__value">
            {(summary.resolution_rate * 100).toFixed(1)}%
          </strong>
          <span className="muted-caption">
            已自主驗證 {summary.total_resolved} / {summary.total_errors}
          </span>
        </article>
        <article className="kpi-card">
          <span className="kpi-card__label">平均 B2+ 詞彙比</span>
          <strong className="kpi-card__value">
            {(summary.average_b2_plus_ratio * 100).toFixed(1)}%
          </strong>
        </article>
      </div>

      {summary.total_essays === 0 ? (
        <div className="dashboard-state-card">
          <Activity size={24} aria-hidden="true" />
          <h3>尚無歷史寫作紀錄</h3>
          <p className="muted-caption">
            請先切換回「寫作鷹架工作台」提交一篇雅思草稿並進行自主修正，系統會自動累積 ERRANT 弱點雷達圖與 CEFR 趨勢。
          </p>
        </div>
      ) : (
        <>
          <div className="charts-grid">
            <section className="chart-card">
              <div className="chart-card__head">
                <h3>歷次 ERRANT 弱點雷達圖</h3>
                <span className="muted-caption">六大文法與中式英文維度累計分布</span>
              </div>
              <div className="chart-canvas">
                <ResponsiveContainer width="100%" height={300}>
                  <RadarChart data={radarData} outerRadius="72%">
                    <PolarGrid stroke="#d6d0c4" />
                    <PolarAngleAxis
                      dataKey="label"
                      tick={{ fill: "#2a3342", fontSize: 12 }}
                    />
                    <PolarRadiusAxis
                      allowDecimals={false}
                      tick={{ fill: "#697386", fontSize: 11 }}
                    />
                    <Radar
                      name="累計錯誤次數"
                      dataKey="count"
                      stroke="#1f4e79"
                      fill="#1f4e79"
                      fillOpacity={0.28}
                    />
                    <Tooltip
                      formatter={(value) => [`${String(value ?? 0)} 次`, "錯誤次數"]}
                    />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
              {errantEntries.length > 0 && (
                <div className="errant-code-pills">
                  {errantEntries.map(([code, count]) => (
                    <span key={code} className="errant-pill">
                      <code>{code}</code>
                      <strong>{count}</strong>
                    </span>
                  ))}
                </div>
              )}
            </section>

            <section className="chart-card">
              <div className="chart-card__head">
                <h3>CEFR 詞彙分級統計與高階詞彙趨勢</h3>
                <span className="muted-caption">Words-CEFR SQLite 累計分布</span>
              </div>
              <div className="chart-canvas chart-canvas--split">
                <div className="subchart-box">
                  <h4>累計 A1–C2 詞次</h4>
                  <ResponsiveContainer width="100%" height={155}>
                    <BarChart data={cefrBarData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e5e0d5" />
                      <XAxis dataKey="level" tick={{ fontSize: 12 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip
                        formatter={(value) => [`${String(value ?? 0)} 詞`, "累計出現"]}
                      />
                      <Bar dataKey="count" fill="#2c6e63" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="subchart-box">
                  <h4>各篇 B2+ 詞彙比例 (%) 趨勢</h4>
                  <ResponsiveContainer width="100%" height={155}>
                    <LineChart data={trendData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e5e0d5" />
                      <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip
                        formatter={(value) => [`${String(value ?? 0)}%`, "B2+ 比例"]}
                      />
                      <Line
                        type="monotone"
                        dataKey="b2PlusPct"
                        stroke="#b45309"
                        strokeWidth={2.5}
                        dot={{ r: 4 }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>
          </div>

          <section className="history-card">
            <div className="chart-card__head">
              <h3>近期寫作診斷紀錄</h3>
              <span className="muted-caption">
                點擊「繼續鷹架練習」可從 LangGraph SQLite Checkpointer 恢復現場
              </span>
            </div>
            <div className="table-scroll">
              <table className="history-table">
                <thead>
                  <tr>
                    <th>時間</th>
                    <th>草稿摘要</th>
                    <th>詞數</th>
                    <th>ERRANT 標籤</th>
                    <th>修正進度</th>
                    <th>B2+ 比例</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.recent_essays.map((item) => (
                    <tr key={item.id}>
                      <td className="nowrap">{formatDateTime(item.created_at)}</td>
                      <td className="excerpt-cell" lang="en">
                        {item.essay_excerpt}
                      </td>
                      <td className="nowrap">{item.word_count}</td>
                      <td>
                        <div className="table-codes">
                          {item.errant_codes.length === 0 ? (
                            <span className="muted-caption">無錯誤</span>
                          ) : (
                            item.errant_codes.slice(0, 5).map((code, idx) => (
                              <code key={`${item.id}-${code}-${idx}`}>{code}</code>
                            ))
                          )}
                        </div>
                      </td>
                      <td className="nowrap">
                        <span className="stage-chip">
                          {formatStageLabel(item.scaffolding_stage)} ·{" "}
                          {item.resolved_count}/{item.total_edits}
                        </span>
                      </td>
                      <td className="nowrap">
                        {(item.b2_plus_ratio * 100).toFixed(1)}%
                      </td>
                      <td className="nowrap">
                        {item.thread_id ? (
                          <button
                            type="button"
                            className="btn btn--inline"
                            onClick={() => void onResumeSession(item.thread_id!)}
                          >
                            繼續鷹架練習
                            <ArrowUpRight size={14} aria-hidden="true" />
                          </button>
                        ) : (
                          <span className="muted-caption">單輪紀錄</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
