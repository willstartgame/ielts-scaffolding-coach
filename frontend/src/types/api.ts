export type CefrLevel = "A1" | "A2" | "B1" | "B2" | "C1" | "C2";

export type ScaffoldingStage = "layer_1" | "layer_2" | "layer_3_complete";

export interface DiagnosticEdit {
  edit_id: string;
  start_char: number;
  end_char: number;
  token_start: number;
  token_end: number;
  original_text: string;
  suggestion: string | null;
  errant_code: string;
  vote_ratio: string | null;
  chinglish_explanation: string | null;
  scaffolding_hint: string | null;
  hint_tier: 1 | 2 | 3;
  resolved: boolean;
}

export interface CefrProfile {
  total_tokens: number;
  matched_tokens: number;
  coverage_ratio: number;
  level_counts: Record<CefrLevel | string, number>;
  unique_level_counts: Record<CefrLevel | string, number>;
  b2_plus_ratio: number;
  advanced_words: string[];
  unknown_words: string[];
  lookup_latency_ms: number;
}

export interface ChinglishInsight {
  edit_id: string;
  errant_code: string;
  pattern_id: string;
  title_zh: string;
  l1_transfer_explanation: string;
  scaffolding_hint: string;
  learner_example: string;
  native_example: string;
  source: string;
  similarity_score: number;
}

export interface AgentTraceEvent {
  step_name: string;
  module_type: "deterministic" | "llm" | "rag";
  summary: string;
  latency_ms: number;
  token_usage: {
    prompt_tokens?: number;
    completion_tokens?: number;
    total_tokens?: number;
    [key: string]: number | undefined;
  } | null;
}

export interface VerificationOutcome {
  target_edit_id: string;
  passed: boolean;
  remaining_error_codes: string[];
  message: string;
}

export interface SessionStateResponse {
  thread_id: string;
  original_essay: string;
  scaffolding_stage: ScaffoldingStage;
  feedback_message: string;
  errors_found: string[];
  diagnostic_edits: DiagnosticEdit[];
  cefr_profile: CefrProfile | null;
  chinglish_insights: ChinglishInsight[];
  agent_trace: AgentTraceEvent[];
  resolved_count: number;
  total_edits: number;
  reference_essay: string | null;
  last_verification: VerificationOutcome | null;
}

export interface RadarAxisMetric {
  category: string;
  label: string;
  count: number;
  ratio: number;
}

export interface CefrTrendPoint {
  record_id: number;
  thread_id: string | null;
  created_at: string;
  label: string;
  word_count: number;
  b2_plus_ratio: number;
  total_edits: number;
  resolved_count: number;
  level_counts: Record<string, number>;
}

export interface EssayHistoryItem {
  id: number;
  thread_id: string | null;
  created_at: string;
  essay_excerpt: string;
  word_count: number;
  total_edits: number;
  resolved_count: number;
  scaffolding_stage: string;
  b2_plus_ratio: number;
  errant_codes: string[];
}

export interface DashboardSummaryResponse {
  user_id: string;
  total_essays: number;
  total_errors: number;
  total_resolved: number;
  resolution_rate: number;
  average_b2_plus_ratio: number;
  errant_code_counts: Record<string, number>;
  radar_metrics: RadarAxisMetric[];
  aggregate_cefr_counts: Record<string, number>;
  cefr_trend: CefrTrendPoint[];
  recent_essays: EssayHistoryItem[];
}
