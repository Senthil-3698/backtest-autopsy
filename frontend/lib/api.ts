// Typed client for the Backtest Autopsy API (proxied through Next.js at /api).

export type Kind = "trades" | "ohlcv" | "returns" | "signals";
export type DatasetKind = Kind | "trials" | "membership";
export type SeverityKey = "critical" | "high" | "moderate" | "low" | "none_detected" | "unable_to_assess";

export interface Finding {
  check_id: string;
  title: string;
  category: string;
  dimension: string;
  severity: SeverityKey;
  severity_label: string;
  technical: string;
  plain_english: string;
  evidence: Record<string, unknown>;
  significance: string;
  limitations: string;
  /** Narrows "No issue detected" when the check saw only part of what it asks about; absent on older stored results. */
  scope?: string;
  threshold_basis?: ThresholdBasis | null;
}

export interface AccessKey {
  key: string;
  analyses: number;
  datasets: number;
}

export type BasisKind = "published" | "informed" | "judgement";

export interface ThresholdBasis {
  basis: BasisKind;
  rule: string;
  rationale: string;
  references: { id: string; citation: string }[];
}

export interface CalibrationRegistry {
  version: string;
  counts: Record<BasisKind, number>;
  thresholds: { check_id: string; rule: string; basis: BasisKind; references: string[]; rationale: string }[];
  references: { id: string; citation: string; finding: string; url: string }[];
  cases: { id: string; title: string; reference: string; published: Record<string, unknown>; engine: Record<string, unknown>; severity: string; reproduced: boolean | null; note: string }[];
  limitations: string;
}

export interface Point {
  t: string;
  v: number | null;
}

export interface Hist {
  counts: number[];
  edges: number[];
}

export interface Dimension {
  dimension: string;
  label: string;
  score: number | null;
  checks: number;
  assessed: number;
  coverage: number;
  worst: SeverityKey | null;
}

export interface Scores {
  dimensions: Dimension[];
  composite: number | null;
  coverage: number;
  outcome_label: string;
  outcome_reason: string;
  /** Set when a risk the score does not cover could not be checked; absent on older stored results. */
  notice?: string | null;
  /** Whether the supplied evidence can support a conclusion at all; absent on older stored results. */
  evidence?: { sufficient: boolean; headline: string | null; reasons: string[] };
  counts: Record<SeverityKey, number>;
  methodology: string;
}

export type Num = number | null | undefined;
export type Dict = Record<string, unknown>;

export interface AuditResult {
  meta: {
    engine_version: string;
    workflow: string;
    verification_level: string;
    generated_at: string;
    dataset_fingerprint_sha256: string | null;
    config_hash_sha256: string;
    config: Dict;
    seed: number;
    disclaimer: string;
    analysis_id?: string;
    synthetic?: boolean;
    dataset_name?: string;
    column_mapping?: Record<string, string | null>;
    result_reused?: { note: string; original_generated_at?: string };
    ingestion?: { warnings: string[]; source_format?: string | null; source_label?: string | null; source_rows?: number | null };
  };
  data_quality: {
    kind: string;
    rows_received: number;
    rows_usable: number;
    rows_excluded: number;
    issue_counts: Record<string, number>;
    issues: { row: number | null; field: string | null; code: string; message: string; blocking: boolean }[];
    issues_truncated: boolean;
    missing_by_field: Record<string, number>;
    derived_fields: string[];
    assumptions: string[];
    score: number;
  };
  performance?: { basis: string; initial_capital: number; timeseries: Record<string, Num | string | boolean>; trades: Record<string, Num> | null; buy_and_hold?: Record<string, Num>; annualisation?: { stable: boolean; reasons: string[]; note: string | null } };
  strategy?: { name: string; kind?: "per_symbol" | "ranking"; description: string; params: Record<string, number>; allow_short: boolean; position_fraction: number; execution: string; open_position: Dict | null; notes: string[]; symbols?: string[]; open_positions_at_end?: number };
  portfolio?: {
    n_symbols: number; allocation: string; calendar_bars: number; end_of_data_valuation: string; excluded_symbols: Record<string, string>;
    delisting_stress?: { available: boolean; reason?: string; affected_symbols?: string[]; note?: string; scenarios?: { assumed_return: number | null; source: string; total_return: Num; cagr: Num; sharpe: Num; max_drawdown: Num }[] };
    sleeves: { symbol: string; first_bar: string; last_bar: string; bars: number; ends_early: boolean; starts_late: boolean; n_trades: number; net_pnl: number; contribution: number; total_return: Num; sharpe: Num; max_drawdown: Num; exposure: number; open_at_end: boolean; delisting_return?: number | null; delisting_pnl?: number }[];
  };
  ranking?: RankingResult;
  risk?: { tails: Record<string, Num | boolean>; trade_concentration: Dict | null; period_concentration: Record<string, Num | string>; benchmark: Record<string, Num> | null; benchmark_source?: string; open_loss?: { drawdown_including_open: Num; closed_max_drawdown: Num; observed_by?: { label: string; scope: string } } };
  costs?: { available: boolean; reason?: string; mode?: string; scenarios?: Record<string, Num | string>[]; break_even_extra_bps_per_side?: Num; assumption?: string; square_root_impact_bps_median?: number; square_root_impact_bps_p95?: number; impact_note?: string };
  live_check?: {
    available: boolean; reason?: string; tolerance_minutes: number; from?: string; to?: string; backtest_trades?: number; live_trades?: number;
    matched?: number; missed?: number; extra?: number; expected_net?: number; live_net?: number; size_scale?: number | null; live_outside_window?: number;
    gap?: Record<"missed_trades" | "extra_trades" | "price_differences" | "size_differences" | "cost_differences", number>;
    median_entry_slippage_bps?: Num; median_exit_slippage_bps?: Num; clock_offset_hours?: number | null; file: Record<string, number | string | null>;
  };
  robustness?: {
    subperiods?: Record<string, Num | string>[];
    split_sample?: Dict;
    change_point?: { available: boolean; reason?: string; p_value?: number; last_before?: string; mean_before?: number; mean_after?: number; note?: string };
    rolling_trades?: { available: boolean; reason?: string; window?: number; n_windows?: number; share_positive_expectancy?: number; windows_without_losses?: number; note?: string } & Record<string, Num | boolean | string>;
    since_change?: {
      available: boolean; last_changed: string; reason?: string; trades_before?: number; trades_after?: number;
      before?: Record<"start" | "end", string> & Record<"sharpe" | "total_return" | "max_drawdown", Num>;
      after?: Record<"start" | "end", string> & Record<"sharpe" | "total_return" | "max_drawdown", Num>;
    } | null;
    regimes?: { available: boolean; reason?: string; volatility_regimes?: Record<string, Num | string>[]; trend_regimes?: Record<string, Num | string>[] };
    rolling_consistency?: Record<string, Num | boolean>;
    bootstrap_sharpe?: Record<string, Num | boolean | string>;
    monte_carlo?: Dict;
    price_perturbation?: Dict;
    execution_delay?: Record<string, Num>;
    parameter_grid?: { available: boolean; reason?: string; n_variants?: number; varying_params?: string[]; results?: Record<string, Num | string>[]; source?: string; heatmap?: { x: string; y: string | null; cells: { x: number; y: number | null; sharpe: number | null; n?: number }[]; chosen?: Record<string, number>; aggregation?: string } };
    parameter_stability?: Dict | null;
    walk_forward?: Dict | null;
  };
  ml?: MlResult;
  membership?: MembershipResult;
  overfitting?: { psr: Num; min_track_record_length: Num; min_track_record_context?: { informative: boolean | null; note: string | null }; dsr: Record<string, Num> | null; pbo: Dict | null; pbo_reason: string | null; trial_grid?: TrialGridResult | null };
  verification?: { metric: string; claimed: Num; recalculated: Num; difference: Num; status: string }[];
  findings: Finding[];
  scores: Scores;
  unable_to_assess: { check_id: string; title: string; reason: string }[];
  limitations: string[];
  charts: {
    equity?: Point[];
    benchmark_equity?: Point[];
    benchmark_label?: string;
    drawdown?: Point[];
    rolling_sharpe?: Point[];
    rolling_volatility?: Point[];
    rolling_expectancy?: Point[];
    rolling_profit_factor?: Point[];
    return_histogram?: Hist;
    trade_pnl_histogram?: Hist;
    monthly_returns?: { year: number; month: number; return: number }[];
    cost_curve?: { bps: number; net_profit: Num; sharpe: Num; cagr: Num }[];
    walk_forward?: { fold: number; is_sharpe: number; oos_sharpe: number }[];
    pbo_lambda_histogram?: Hist;
    ic_by_year?: { year: number; n: number; rank_ic: number | null }[];
    cumulative_ic?: Point[];
  };
}

export interface CvProbe {
  available: boolean;
  reason?: string;
  k?: number;
  label_span?: number;
  embargo?: number;
  baseline?: string;
  n_features?: number;
  n?: number;
  unit?: "rows" | "dates";
  n_dates?: number;
  score?: string;
  sampling?: string;
  inflation?: number | null;
  cpcv?: { available: boolean; reason?: string; n_groups?: number; n_test_groups?: number; n_splits?: number; n_paths?: number; path_coverage?: number;
    path_rank_ic?: (number | null)[]; mean?: number; min?: number; max?: number; share_at_or_below_zero?: number; shuffled_above_every_path?: boolean; shuffled_minus_best_path?: number };
  schemes?: Record<"shuffled" | "contiguous" | "purged", { rank_ic: number | null; fold_rank_ic: number[]; folds: number }>;
  excluding_flagged?: CvProbe & { excluded?: string[] };
}

export interface MlResult {
  membership?: MembershipResult;
  panel?: boolean;
  n_symbols?: number;
  n_dates?: number;
  n_rows: number;
  n_features: number;
  features: string[];
  start: string;
  end: string;
  label_span_source: string;
  label_overlap: { mean_span: number; max_span: number; mean_concurrency: number; average_uniqueness: number; effective_n: number };
  skill: {
    available: boolean; reason?: string; scope?: string; out_of_sample?: boolean; n?: number; effective_n?: number; rank_ic?: number; pearson_ic?: number | null; hit_rate?: number | null;
    t_stat?: number | null; p_value?: number | null; naive?: { t_stat: number | null; p_value: number | null };
    bootstrap?: { available: boolean; reason?: string; lower?: number; upper?: number; mean_block_length?: number; n_boot?: number; share_at_or_below_zero?: number };
    panel?: boolean; unit?: string; n_rows?: number; mean_assets_per_date?: number; ic_std?: number; icir?: number | null; positive_ic_share?: number; newey_west_lag?: number;
    quantile_spread?: { available: boolean; reason?: string; n_quantiles?: number; n_dates?: number; mean_spread?: number; t_stat?: number | null; p_value?: number | null; hit_rate?: number; mean_label_by_quantile?: number[]; note?: string };
  };
  split: { available: boolean; reason?: string; panel?: boolean; unit?: string; train_ic?: number | null; test_ic?: number | null; n_train?: number; n_test?: number; test_after_train?: boolean; retention?: number | null };
  cv_probe: CvProbe;
  feature_screen: { feature: string; rank_corr_with_label: number | null }[];
}

export interface AnalysisSummary {
  id: string;
  name: string;
  workflow: string;
  status: "queued" | "running" | "completed" | "failed";
  stage: string;
  progress: number;
  outcome_label: string | null;
  composite_score: number | null;
  coverage: number | null;
  n_concerns: number | null;
  data_quality_score: number | null;
  created_at: string;
  finished_at: string | null;
  error: string | null;
  dataset_id: string;
  synthetic: boolean;
  feedback_sent: boolean;
}

export interface AnalysisDetail extends AnalysisSummary {
  result: AuditResult | null;
  request: Dict;
}

export interface Preview {
  columns: string[];
  rows: Record<string, string>[];
  n_rows: number;
  detected_kind: Kind;
  kind_scores: Record<Kind, number>;
  mapping: Record<string, string | null>;
  confidence: Record<string, number>;
  fields: Record<Kind, string[]>;
  required: Record<Kind, string[]>;
  delimiter: string;
  source_format?: string | null;
  source_label?: string | null;
  encoding: string;
  warnings: string[];
}

export interface TrialGridSummary {
  layout: "wide" | "long";
  n_variants: number;
  n_observations: number;
  start: string | null;
  end: string | null;
  percent_input: boolean;
  excluded_variants: Record<string, string>;
}

export interface TrialGridUpload {
  dataset: DatasetInfo;
  summary: TrialGridSummary;
  report: { rows_received: number; rows_usable: number; rows_excluded: number; issue_counts: Record<string, number>; assumptions: string[] };
  all_variants: string[];
}

export interface TrialGridResult {
  n_variants: number;
  n_observations: number;
  grid_periods_per_year: number;
  trial_sharpe_variance: number;
  trial_sharpe_annualised: { min: number; median: number; max: number };
  fraction_positive_sharpe: number;
  best_full_sample_variant: string;
  selected?: { name: string; found: boolean; rank_percentile?: number; is_best?: boolean };
  closest_variant?: { name: string; correlation: number };
  overlap_fraction?: number;
  dsr_comparable: boolean;
  dsr_reason: string | null;
}

export interface Comparison {
  analyses: {
    id: string; name: string; workflow: string; created_at: string | null; synthetic: boolean;
    outcome_label: string | null; outcome_reason: string | null; composite: number | null; coverage: number | null;
    dimensions: Record<string, number | null>; metrics: Record<string, number | null>;
    dataset_sha256: string | null; config_hash: string | null; engine_version: string | null; seed: number | null; verification_level: string | null;
    growth: Point[];
  }[];
  metrics: { key: string; label: string; format: "pct" | "num" | "bps" | "int" }[];
  dimensions: { key: string; label: string }[];
  checks: { check_id: string; title: string; dimension: string | null; severity: Record<string, SeverityKey | null> }[];
  notes: string[];
  growth_basis: string;
}

export interface DatasetInfo {
  id: string;
  name: string;
  kind: DatasetKind;
  sha256: string;
  size_bytes: number;
  n_rows: number;
  n_columns: number;
  synthetic: boolean;
  created_at: string;
  expires_at: string;
  file_available: boolean;
}

export interface Sample {
  id: string;
  title: string;
  description: string;
  expected_story: string;
  kind: Kind;
  filename: string;
  synthetic: true;
  has_membership?: boolean;
}

export interface MembershipReport {
  rows_received: number; rows_usable: number; rows_excluded: number; issue_counts: Record<string, number>; periods_merged: number;
  n_symbols: number; n_periods: number; first_start: string; last_change: string; columns: Record<string, string | null>; convention: string;
}

export interface DelistingStress {
  available: boolean; reason?: string; affected_symbols?: string[]; note?: string;
  scenarios?: { assumed_return: number | null; source: string; total_return: Num; cagr: Num; sharpe: Num; max_drawdown: Num }[];
}

export interface RankingResult {
  n_symbols: number; calendar_bars: number; excluded_symbols: Record<string, string>; construction: string; schedule: string;
  n_decisions: number; n_rebalances: number; n_invested_rebalances: number; positions_per_rebalance: number; membership_enforced: boolean;
  median_eligible: number | null; mean_traded_share_per_rebalance: number | null; mean_cost_per_rebalance: number | null;
  unfilled_orders: number; delisting_conversions: number; rebalances_truncated: number; end_of_data_valuation: string;
  rebalances: { decision_date: string; fill_date: string; n_eligible: number; invested: boolean; long: string[]; short: string[]; traded_share_of_equity: number | null; cost: number; missed_orders: number }[];
  contributions: { symbol: string; first_bar: string; last_bar: string; bars: number; ends_early: boolean; starts_late: boolean; times_selected: number; exposure: number;
    n_trades: number; net_pnl: number; contribution: number; delisting_return: number | null; delisting_pnl: number; open_at_end: boolean }[];
  score_ic: { available: boolean; reason?: string; n_periods: number; mean_ic?: number; sd_ic?: number; t_stat?: number | null; share_positive?: number; series?: { date: string; ic: number }[]; method?: string };
  delisting_stress: DelistingStress;
  membership_effect?: { members_only: { total_return: Num; cagr: Num; sharpe: Num }; file_universe: { total_return: Num; cagr: Num; sharpe: Num }; note: string };
}

export interface MembershipResult {
  file: MembershipReport;
  note?: string;
  enforced?: boolean;
  coverage?: { available: boolean; reason?: string; n_members?: number; n_leavers?: number; n_stayers?: number; coverage_all?: number | null; coverage_leavers?: number | null;
    coverage_stayers?: number | null; ratio?: number | null; members_never_in_data?: number; leavers_never_in_data?: string[]; stayers_never_in_data?: number };
  outside?: { available: boolean; reason?: string; what?: string; n?: number; n_outside?: number; share_outside?: number; n_unknown_symbol?: number; unknown_symbols?: string[];
    top_outside_symbols?: { symbol: string; count: number }[] };
  skill_members_only?: { rank_ic?: number; p_value?: number | null; n?: number; scope?: string; available?: boolean; reason?: string };
}

export interface StrategyInfo {
  name: string;
  kind: "per_symbol" | "ranking";
  description: string;
  defaults: Record<string, number>;
  integer_params: string[];
}

export interface Stats {
  total_audits: number;
  completed_audits: number;
  datasets: number;
  strategies_analyzed: number;
  average_data_quality: number | null;
  major_findings: number;
  outcomes: Record<string, number>;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function errorMessage(status: number, statusText: string, body: string): string {
  try {
    const j = JSON.parse(body);
    if (typeof j.detail === "string") return j.detail;
    if (Array.isArray(j.detail)) return j.detail.map((d: { loc?: string[]; msg: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`).join("; ");
  } catch {
    // Non-JSON error body: usually the host's proxy page while the server wakes up or restarts.
    if (status === 502 || status === 503 || status === 504) return "The server is starting up or busy. Please try again in a minute.";
  }
  return `${status} ${statusText}`;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { credentials: "same-origin", ...init });
  if (!res.ok) throw new ApiError(res.status, errorMessage(res.status, res.statusText, await res.text()));
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Multipart upload. XMLHttpRequest is used because fetch cannot report how much has been sent. */
function sendForm<T>(path: string, fd: FormData, onProgress?: (sent: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", path);
    if (onProgress) x.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(e.loaded / e.total); };
    x.onload = () => {
      if (x.status < 200 || x.status >= 300) return reject(new ApiError(x.status, errorMessage(x.status, x.statusText, x.responseText)));
      try {
        resolve(JSON.parse(x.responseText) as T);
      } catch {
        reject(new ApiError(x.status, "The server sent an unreadable reply. Please try again."));
      }
    };
    x.onerror = () => reject(new ApiError(0, "The upload was interrupted. Check your connection and try again."));
    x.send(fd);
  });
}

const json = (body: unknown): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  meta: () => call<{ max_upload_mb: number; max_rows: number; retention_days: number; result_retention_days: number; processing: string; engine_version: string; demo_mode?: boolean }>("/api/v1/meta"),
  stats: () => call<Stats>("/api/v1/stats"),
  samples: () => call<Sample[]>("/api/v1/samples"),
  runSample: (id: string) => call<AnalysisSummary>(`/api/v1/samples/${id}/run`, { method: "POST" }),
  strategies: () => call<StrategyInfo[]>("/api/v1/strategies"),
  calibration: () => call<CalibrationRegistry>("/api/v1/calibration"),
  revealKey: () => call<AccessKey>("/api/v1/access-key/reveal", { method: "POST" }),
  useKey: (key: string) => call<{ analyses: number; datasets: number }>("/api/v1/access-key/use", json({ key })),
  rotateKey: () => call<AccessKey>("/api/v1/access-key/rotate", { method: "POST" }),
  upload: (file: File, kind?: Kind, onProgress?: (sent: number) => void) => {
    const fd = new FormData();
    fd.append("file", file);
    if (kind) fd.append("kind", kind);
    return sendForm<{ dataset: DatasetInfo; preview: Preview }>("/api/v1/datasets", fd, onProgress);
  },
  uploadTrialGrid: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return sendForm<TrialGridUpload>("/api/v1/trial-grids", fd);
  },
  compare: (ids: string[]) => call<Comparison>(`/api/v1/compare?ids=${ids.map(encodeURIComponent).join(",")}`),
  datasets: () => call<DatasetInfo[]>("/api/v1/datasets"),
  deleteDataset: (id: string) => call<void>(`/api/v1/datasets/${id}`, { method: "DELETE" }),
  validate: (id: string, kind: Kind, mapping: Record<string, string | null>, percent?: boolean | null) =>
    call<{ mapping: Record<string, string | null>; report: AuditResult["data_quality"] & { span: { start: string | null; end: string | null } } }>(`/api/v1/datasets/${id}/validate`, json({ kind, mapping, percent })),
  uploadMembership: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return sendForm<{ dataset: DatasetInfo; report: MembershipReport }>("/api/v1/membership-files", fd);
  },
  createAnalysis: (body: Dict) => call<AnalysisSummary>("/api/v1/analyses", json(body)),
  analyses: () => call<AnalysisSummary[]>("/api/v1/analyses"),
  analysis: (id: string) => call<AnalysisDetail>(`/api/v1/analyses/${id}`),
  deleteAnalysis: (id: string) => call<void>(`/api/v1/analyses/${id}`, { method: "DELETE" }),
  sendFeedback: (id: string, useful: boolean, message: string) => call<void>(`/api/v1/analyses/${id}/feedback`, json({ useful, message })),
  share: (id: string) => call<{ token: string; url: string; expires_at: string; note: string }>(`/api/v1/analyses/${id}/share`, { method: "POST" }),
  revokeShare: (id: string) => call<void>(`/api/v1/analyses/${id}/share`, { method: "DELETE" }),
  shared: (token: string) => call<{ id: string; name: string; workflow: string; result: AuditResult }>(`/api/v1/shared/${token}`),
  deleteAll: () => call<void>("/api/v1/me", { method: "DELETE" }),
};
