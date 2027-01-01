import { Brain, CandlestickChart, FileSpreadsheet, LineChart, type LucideIcon } from "lucide-react";
import type { Kind } from "./api";

export const KINDS: { kind: Kind; label: string; icon: LucideIcon; help: string; tests: string }[] = [
  { kind: "trades", label: "Trade history", icon: FileSpreadsheet, help: "One row per closed trade: entry/exit time, prices, quantity, side, P&L, costs.", tests: "P&L reconciliation, cost survival, trade-order Monte Carlo, profit concentration" },
  { kind: "ohlcv", label: "OHLCV price bars + strategy", icon: CandlestickChart, help: "One row per bar: date, open, high, low, close, optional volume and adjusted close. Add a symbol column for a portfolio: up to 50 symbols as equal-capital sleeves, or up to 500 for a cross-sectional ranking strategy.", tests: "Full reproduction with next-bar fills, parameter grid, walk-forward, PBO" },
  { kind: "returns", label: "Return series", icon: LineChart, help: "One row per period: date and strategy return (decimal or %), optional benchmark return.", tests: "Recalculated metrics, tail risk, bootstrap intervals, regimes against a benchmark" },
  { kind: "signals", label: "ML signals", icon: Brain, help: "One row per date, or per date and symbol for a cross-sectional panel: realised label (e.g. forward return), optional prediction, label end date, train/test marker, features.", tests: "Out-of-sample rank IC, label overlap, purged cross-validation, feature leakage" },
];
export const KIND_LABEL = Object.fromEntries(KINDS.map((k) => [k.kind, k.label])) as Record<Kind, string>;

export const FIELD_LABEL: Record<string, string> = {
  trade_id: "Trade ID", symbol: "Symbol", entry_time: "Entry time", exit_time: "Exit time", entry_price: "Entry price", exit_price: "Exit price", quantity: "Quantity",
  direction: "Direction / side", gross_pnl: "Gross P&L", net_pnl: "Net P&L", commission: "Commission", slippage: "Slippage", strategy: "Strategy name", adverse_excursion: "Worst point of each trade (MAE)",
  timestamp: "Date / time", open: "Open", high: "High", low: "Low", close: "Close", adj_close: "Adjusted close", delisting_return: "Delisting return (last bar)", volume: "Volume", return: "Return", benchmark: "Benchmark return",
  label: "Label (realised target)", prediction: "Model prediction", label_end: "Label end date", split: "Train / test marker",
};

export type Tri = "unknown" | "yes" | "no";
export type Weighting = "equal" | "inverse_volatility" | "rank";

/** Form state. Numbers stay as text until the audit is built so a half-typed value is never coerced. */
export interface Cfg {
  name: string; capital: string; rf: string; ppy: string; comm: string; slip: string; fixed: string; varLevel: string; window: string; sims: string; seed: string;
  nTrials: string; trialVar: string; lastChanged: string; split: string; synthetic: Tri; delisted: Tri; adjusted: Tri; claimed: Record<string, string>; strat: string; params: Record<string, string>; grid: Record<string, string>;
  allowShort: boolean; weighting: Weighting; volLookback: string; fraction: string; selectedTrial: string; horizon: string; folds: string;
}

export const DEFAULT_CFG: Cfg = {
  name: "", capital: "100000", rf: "0", ppy: "", comm: "0", slip: "0", fixed: "0", varLevel: "0.95", window: "63", sims: "1000", seed: "20261221",
  nTrials: "", trialVar: "", lastChanged: "", split: "0.7", synthetic: "unknown", delisted: "unknown", adjusted: "unknown", claimed: {}, strat: "sma_crossover", params: {}, grid: {},
  allowShort: false, weighting: "equal", volLookback: "63", fraction: "1", selectedTrial: "", horizon: "1", folds: "5",
};

export function numOrNull(s: string): number | null {
  if (s.trim() === "") return null;
  const v = Number(s);
  return Number.isFinite(v) ? v : null;
}
const tri = (t: Tri) => (t === "unknown" ? null : t === "yes");
const values = (s: string) => s.split(/[,\s]+/).filter((x) => x !== "").map(Number).filter(Number.isFinite);

export function gridSize(grid: Record<string, string>): number {
  const n = Object.values(grid).map((v) => values(v).length).filter((x) => x > 0).reduce((a, b) => a * b, 1);
  return n > 1 ? n : 0;
}

/** The `config` object of POST /api/v1/analyses. */
export function buildConfig(c: Cfg, kind: Kind, opts: { isRanking: boolean; hasTrialGrid: boolean }): Record<string, unknown> {
  const isMl = kind === "signals";
  const PERCENT = ["total_return", "cagr", "max_drawdown", "win_rate"];
  const out: Record<string, unknown> = {
    initial_capital: numOrNull(c.capital) ?? 100000,
    risk_free_rate: (numOrNull(c.rf) ?? 0) / 100,
    periods_per_year: numOrNull(c.ppy),
    costs: { commission_bps: numOrNull(c.comm) ?? 0, slippage_bps: numOrNull(c.slip) ?? 0, fixed_per_trade: numOrNull(c.fixed) ?? 0 },
    var_level: numOrNull(c.varLevel) ?? 0.95,
    rolling_window: Math.round(numOrNull(c.window) ?? 63),
    n_simulations: Math.round(numOrNull(c.sims) ?? 1000),
    seed: Math.round(numOrNull(c.seed) ?? 0),
    n_trials_tested: numOrNull(c.nTrials),
    selected_trial: kind !== "ohlcv" && opts.hasTrialGrid && c.selectedTrial ? c.selectedTrial : null,
    trial_sharpe_variance: numOrNull(c.trialVar),
    last_changed: isMl || !c.lastChanged ? null : c.lastChanged,
    split_fraction: numOrNull(c.split) ?? 0.7,
    declared_synthetic: tri(c.synthetic),
    universe_includes_delisted: tri(c.delisted),
    prices_adjusted: tri(c.adjusted),
    claimed: Object.fromEntries(Object.entries(c.claimed).map(([k, v]) => {
      const x = numOrNull(v);
      return [k, x == null ? null : PERCENT.includes(k) ? x / 100 : x];
    })),
  };
  if (isMl) {
    out.label_horizon = Math.round(numOrNull(c.horizon) ?? 1);
    out.cv_folds = Math.round(numOrNull(c.folds) ?? 5);
    out.selected_trial = null;
    out.claimed = {};
  }
  if (kind === "ohlcv") {
    const g = Object.fromEntries(Object.entries(c.grid).map(([k, v]) => [k, values(v)] as const).filter(([, v]) => v.length > 0));
    out.strategy = {
      name: c.strat,
      params: Object.fromEntries(Object.entries(c.params).map(([k, v]) => [k, Number(v)])),
      allow_short: c.allowShort,
      position_fraction: numOrNull(c.fraction) ?? 1,
      param_grid: Object.keys(g).length ? g : null,
      ...(opts.isRanking ? { weighting: c.weighting, vol_lookback: Math.round(numOrNull(c.volLookback) ?? 63) } : {}),
    };
  }
  return out;
}
