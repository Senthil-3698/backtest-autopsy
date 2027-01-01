"""The Autopsy orchestrator: runs every applicable module and assembles one result document.

Entry points:
- ``run_trade_audit``     Workflow A (trade history), optional bars and benchmark
- ``run_returns_audit``   Workflow C (return series), optional benchmark column
- ``run_strategy_audit``  Workflow B (OHLCV + built-in strategy, fully reproduced)

The output is a JSON-serialisable dict. Every finding states its evidence and limitations, and
every module that could not run says why.
"""

from __future__ import annotations

import itertools
import math
from datetime import datetime, timezone
from collections.abc import Callable
from typing import Any, cast

import numpy as np
import pandas as pd

from autopsy_engine import ENGINE_VERSION, bias, calibration, costs, livecheck, openloss, sincechange, overfitting, risk, robustness, scoring, validation
from autopsy_engine.fingerprint import config_hash
from autopsy_engine.metrics import timeseries as ts
from autopsy_engine.metrics import trades as tm
from autopsy_engine.schemas import AnalysisConfig, Finding, clean_number
from autopsy_engine.strategies import STRATEGIES, generate_targets, portfolio, ranking, resolve_params, simulate
from autopsy_engine.strategies.simulator import SimulationResult

MAX_CHART_POINTS = 1500
MAX_GRID = 400
MAX_PORTFOLIO_GRID_RUNS = 8000  # grid points x symbols; each is one full simulation
MAX_RANKING_GRID = 100  # ranking strategies: each grid point is one simulation of the whole universe

DISCLAIMER = (
    "Backtest Autopsy is an analytical and educational research tool. Historical and simulated results do not "
    "guarantee future performance. Integrity assessments describe the quality of the supplied backtest evidence, "
    "not the likelihood of future profitability. Nothing in this report is investment advice."
)


# ------------------------------------------------------------------ helpers

def _json(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): _json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_json(v) for v in x]
    if isinstance(x, (pd.Timestamp, datetime)):
        return x.isoformat()
    if isinstance(x, np.ndarray):
        return [_json(v) for v in x.tolist()]
    if isinstance(x, (pd.Series, pd.DataFrame)):
        raise TypeError("pandas objects must be converted before serialisation")
    return clean_number(x)


def _downsample(s: pd.Series, n: int = MAX_CHART_POINTS) -> list[dict[str, Any]]:
    s = s.dropna()
    if len(s) > n:
        step = int(math.ceil(len(s) / n))
        keep = s.iloc[::step]
        if keep.index[-1] != s.index[-1]:
            keep = pd.concat([keep, s.iloc[[-1]]])
        s = keep
    return [{"t": i.isoformat() if isinstance(i, pd.Timestamp) else str(i), "v": clean_number(float(v))} for i, v in s.items()]


def _hist(r: np.ndarray, bins: int = 40) -> dict[str, list[float]]:
    if r.size < 2:
        return {"counts": [], "edges": []}
    c, e = np.histogram(r, bins=bins)
    return {"counts": c.tolist(), "edges": e.tolist()}


def _monthly_table(returns: pd.Series) -> list[dict[str, Any]]:
    idx = pd.DatetimeIndex(returns.index)
    m = (1 + returns).groupby([idx.year, idx.month]).prod() - 1
    keys = cast("list[tuple[int, int]]", list(m.index))
    return [{"year": int(y), "month": int(mo), "return": float(v)} for (y, mo), v in zip(keys, m.to_numpy(dtype=float))]


def _ppy(index: pd.Index, cfg: AnalysisConfig) -> tuple[float, str, bool]:
    if cfg.periods_per_year:
        return float(cfg.periods_per_year), "user-specified", False
    return ts.infer_periods_per_year(pd.DatetimeIndex(index))


def _series_block(returns: pd.Series, cfg: AnalysisConfig, ppy: float, freq_desc: str, irregular: bool) -> dict[str, Any]:
    r = returns.to_numpy(dtype=float)
    years = ts.elapsed_years(pd.DatetimeIndex(returns.index)) if len(returns) > 1 else None
    # elapsed time between first and last return understates by one period; add it back
    if years:
        years += 1.0 / ppy
    perf = ts.summary(r, ppy, cfg.risk_free_rate, years)
    perf["frequency"] = freq_desc
    perf["irregular_sampling"] = irregular
    perf["start"] = returns.index[0].isoformat() if len(returns) else None
    perf["end"] = returns.index[-1].isoformat() if len(returns) else None
    return perf


def _common(returns: pd.Series, cfg: AnalysisConfig, ppy: float, benchmark: pd.Series | None, market_close: pd.Series | None) -> dict[str, Any]:
    r = returns.to_numpy(dtype=float)
    out: dict[str, Any] = {}
    out["tails"] = risk.tail_summary(r, cfg.var_level)
    out["period_concentration"] = risk.period_concentration(returns)
    out["benchmark"] = risk.benchmark_relation(returns, benchmark, ppy, cfg.risk_free_rate) if benchmark is not None else None
    out["subperiods"] = robustness.subperiod_table(returns, ppy, cfg.risk_free_rate)
    out["split_sample"] = robustness.split_sample(returns, ppy, cfg.risk_free_rate, cfg.split_fraction)
    out["change_point"] = robustness.change_point(returns)
    out["regimes"] = robustness.regime_table(returns, market_close, benchmark, ppy, cfg.rolling_window)
    out["rolling_consistency"] = robustness.rolling_consistency(returns, cfg.rolling_window, ppy)
    out["bootstrap_sharpe"] = robustness.bootstrap_ci(r, lambda x: ts.sharpe_ratio(x, ppy, cfg.risk_free_rate), n_boot=cfg.n_simulations, seed=cfg.seed)
    out["psr"] = overfitting.probabilistic_sharpe_ratio(r - ts.per_period_rate(cfg.risk_free_rate, ppy))
    out["min_trl"] = overfitting.min_track_record_length(r - ts.per_period_rate(cfg.risk_free_rate, ppy))
    return out


def _charts(returns: pd.Series, equity: pd.Series, cfg: AnalysisConfig, ppy: float, benchmark: pd.Series | None) -> dict[str, Any]:
    dd = equity / equity.cummax() - 1.0
    ch: dict[str, Any] = {
        "equity": _downsample(equity),
        "drawdown": _downsample(dd),
        "rolling_sharpe": _downsample(risk.rolling_sharpe(returns, cfg.rolling_window, ppy, cfg.risk_free_rate)),
        "rolling_volatility": _downsample(risk.rolling_volatility(returns, cfg.rolling_window, ppy)),
        "return_histogram": _hist(returns.to_numpy()),
        "monthly_returns": _monthly_table(returns),
    }
    if benchmark is not None:
        b = benchmark.reindex(returns.index).fillna(0.0)
        ch["benchmark_equity"] = _downsample(float(equity.iloc[0]) * (1 + b).cumprod())
    return ch


def _meta(workflow: str, cfg: AnalysisConfig, fingerprint: str | None, verification_level: str) -> dict[str, Any]:
    c = cfg.model_dump(mode="json")
    return {
        "engine_version": ENGINE_VERSION,
        "workflow": workflow,
        "verification_level": verification_level,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_fingerprint_sha256": fingerprint,
        "config_hash_sha256": config_hash(c),
        "config": c,
        "seed": cfg.seed,
        "disclaimer": DISCLAIMER,
    }


def _finish(result: dict[str, Any], findings: list[Finding]) -> dict[str, Any]:
    result["findings"] = [f.model_dump(mode="json") | {"severity_label": f.label, "threshold_basis": calibration.basis_for(f.check_id)} for f in findings]
    result["calibration_version"] = calibration.CALIBRATION_VERSION
    result["scores"] = scoring.score(findings)
    perf = result.get("performance")
    if perf:
        series = perf["timeseries"]
        # Trade count matters only where returns come from closed trades; elsewhere every bar is marked to market.
        n_trades = (perf.get("trades") or {}).get("n_trades") if result["meta"]["workflow"] == "trade_audit" else None
        perf["annualisation"] = ts.annualisation_caveat(int(series["observations"]), float(series["years"]), n_trades)
        result["overfitting"]["min_track_record_context"] = overfitting.min_track_record_context(
            result["overfitting"]["min_track_record_length"], int(series["observations"]))
    result["unable_to_assess"] = [{"check_id": f.check_id, "title": f.title, "reason": f.technical} for f in findings if f.severity.value == "unable_to_assess"]
    out: dict[str, Any] = _json(result)
    return out


# ------------------------------------------------------------------ Workflow A: trades

def realized_equity(trades: pd.DataFrame, pnl: pd.Series, capital: float) -> pd.Series:
    """Daily equity from realised P&L booked on exit dates (no intra-trade mark-to-market)."""
    start = trades["entry_time"].min().normalize()
    end = trades["exit_time"].max().normalize()
    weekend = (trades["exit_time"].dt.day_of_week >= 5).mean() > 0.02
    days = pd.date_range(start, end, freq="D" if weekend else "B")
    if len(days) < 2:
        days = pd.date_range(start, start + pd.Timedelta(days=1), freq="D")
    daily = pnl.groupby(trades["exit_time"].dt.normalize()).sum()
    # map weekend exits to next business day when using a business calendar
    daily.index = days[np.clip(days.searchsorted(daily.index), 0, len(days) - 1)]
    daily = daily.groupby(level=0).sum().reindex(days, fill_value=0.0)
    return capital + daily.cumsum()


def _equity_metrics_builder(trades: pd.DataFrame, capital: float, ppy: float, rf: float) -> Callable[[pd.Series], dict[str, float | None]]:
    def build(pnl: pd.Series) -> dict[str, float | None]:
        eq = realized_equity(trades, pnl, capital)
        eq = pd.concat([pd.Series([capital], index=[eq.index[0] - pd.Timedelta(days=1)]), eq])
        r = eq.pct_change().dropna().clip(lower=-1.0)
        a = r.to_numpy()
        years = ts.elapsed_years(r.index) + 1.0 / ppy
        wins, losses = pnl[pnl > 0].sum(), pnl[pnl < 0].sum()
        return {
            "net_profit": float(pnl.sum()),
            "total_return": float(eq.iloc[-1] / capital - 1.0),
            "cagr": ts.cagr(a, years),
            "sharpe": ts.sharpe_ratio(a, ppy, rf),
            "max_drawdown": ts.max_drawdown(a),
            "profit_factor": float(wins / abs(losses)) if losses < 0 else None,
        }
    return build


def _since_change(returns: pd.Series, cfg: AnalysisConfig, ppy: float) -> dict[str, Any] | None:
    if cfg.last_changed is None:
        return None
    a, b = sincechange.split_returns(returns, cfg.last_changed)
    return sincechange.analyse(a, b, cfg.last_changed, ppy, cfg.risk_free_rate)


def _since_change_trades(trades: pd.DataFrame, cfg: AnalysisConfig, ppy: float) -> dict[str, Any] | None:
    """Split by when each trade was opened, so one opened before the change never counts as after it."""
    if cfg.last_changed is None:
        return None
    opened = trades["entry_time"].dt.normalize()
    later = opened > pd.Timestamp(cfg.last_changed, tz=opened.dt.tz)

    def returns_of(part: pd.DataFrame) -> pd.Series:
        if part.empty:
            return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
        eq = realized_equity(part, part["net_pnl"], cfg.initial_capital)
        eq = pd.concat([pd.Series([cfg.initial_capital], index=[eq.index[0] - pd.Timedelta(days=1)]), eq])
        out: pd.Series = eq.pct_change().dropna().clip(lower=-1.0)
        return out

    before, after = trades[~later], trades[later]
    return sincechange.analyse(returns_of(before), returns_of(after), cfg.last_changed, ppy, cfg.risk_free_rate,
                               trades=(len(before), len(after)))


def run_trade_audit(trades: pd.DataFrame, dq: dict[str, Any], cfg: AnalysisConfig, fingerprint: str | None = None,
                    bars: pd.DataFrame | None = None, benchmark: pd.Series | None = None, grid: Any | None = None,
                    platform: dict[str, float] | None = None,
                    live: tuple[pd.DataFrame, dict[str, Any], str | None] | None = None) -> dict[str, Any]:
    deposit = (platform or {}).get("initial_deposit")
    from_report = bool(deposit) and cfg.initial_capital == AnalysisConfig.model_fields["initial_capital"].default
    if from_report:
        # The report names the account it was tested on; the untouched default capital would understate
        # every return and drawdown.
        cfg = cfg.model_copy(update={"initial_capital": float(deposit or 0.0)})
    result: dict[str, Any] = {"meta": _meta("trade_audit", cfg, fingerprint, "recalculated_from_trades"), "data_quality": dq}
    findings: list[Finding] = [bias.check_data_quality(dq)]
    if len(trades) == 0:
        findings.append(bias.check_sample_size(0, 0, None, None))
        result["limitations"] = ["No usable trades: no analysis performed."]
        return _finish(result, findings)
    findings.append(bias.check_pnl_reconciliation(dq, len(trades)))
    capital = cfg.initial_capital
    eq = realized_equity(trades, trades["net_pnl"], capital)
    eq = pd.concat([pd.Series([capital], index=[eq.index[0] - pd.Timedelta(days=1)]), eq])
    returns = eq.pct_change().dropna().clip(lower=-1.0)
    ppy, desc, irregular = (float(cfg.periods_per_year), "user-specified", False) if cfg.periods_per_year else ts.infer_periods_per_year(returns.index)
    perf_ts = _series_block(returns, cfg, ppy, desc + " (calendar of realised P&L)", irregular)
    tstats = tm.trade_statistics(trades)
    tstats["exposure_fraction"] = tm.exposure_fraction(trades, trades["entry_time"].min(), trades["exit_time"].max())
    tstats["max_concurrent_positions"] = tm.max_concurrent_positions(trades)
    tstats["total_commission"] = float(trades["commission"].sum())
    tstats["total_slippage"] = float(trades["slippage"].sum())
    if "entry_notional" in trades:
        years = max(ts.elapsed_years(returns.index), 1e-9)
        tstats["turnover_annual"] = float((trades["entry_notional"].abs().sum() + trades["exit_notional"].abs().sum()) / 2 / capital / years)
    result["performance"] = {
        "basis": "Equity built from realised net P&L booked on exit dates on the "
                 + ("report's starting deposit" if from_report else "stated initial capital") + ". Open-trade fluctuations are not marked to market, so drawdowns and volatility are understated relative to a daily mark-to-market record.",
        "initial_capital": capital,
        "timeseries": perf_ts,
        "trades": tstats,
    }
    common = _common(returns, cfg, ppy, benchmark, bars["close"] if bars is not None else None)
    conc = risk.pnl_concentration(trades)
    hidden = openloss.analyse(trades, capital, platform)
    result["risk"] = {"tails": common["tails"], "trade_concentration": conc, "period_concentration": common["period_concentration"], "benchmark": common["benchmark"],
                      "open_loss": hidden}
    builder = _equity_metrics_builder(trades, capital, ppy, cfg.risk_free_rate)
    cost = costs.trade_cost_stress(trades, builder)
    result["costs"] = cost
    mc = robustness.monte_carlo_trades(trades["net_pnl"].to_numpy(), capital, cfg.n_simulations, cfg.seed)
    pert = robustness.price_perturbation_trades(trades, 5.0, min(cfg.n_simulations, 1000), cfg.seed + 1)
    rolling = robustness.rolling_trades(trades)
    rolling_charts = {"rolling_expectancy": _downsample(rolling.pop("expectancy")), "rolling_profit_factor": _downsample(rolling.pop("profit_factor"))} if rolling["available"] else {}
    result["robustness"] = {k: common[k] for k in ("subperiods", "split_sample", "change_point", "regimes", "rolling_consistency", "bootstrap_sharpe")} | {
        "monte_carlo": mc, "price_perturbation": pert, "rolling_trades": rolling}
    go = _grid_overfitting(returns, ppy, cfg, grid)
    dsr = None
    if go["n_trials"] and go["var_sr"] is not None:
        dsr = overfitting.deflated_sharpe_ratio(returns.to_numpy(), go["n_trials"], go["var_sr"])
    pbo_reason = go["pbo_reason"] if grid is not None else "PBO requires the return series of every variant tested; upload a trial grid exported from your backtester."
    result["overfitting"] = {"psr": common["psr"], "min_track_record_length": common["min_trl"], "dsr": dsr, "pbo": go["pbo"],
                             "pbo_reason": None if go["pbo"] else pbo_reason, "trial_grid": go["grid"]}
    result["robustness"] |= go["robustness"]
    since = _since_change_trades(trades, cfg, ppy)
    result["robustness"]["since_change"] = since
    recalc = {"total_return": perf_ts["total_return"], "cagr": perf_ts["cagr"], "sharpe": perf_ts["sharpe"], "sortino": perf_ts["sortino"],
              "max_drawdown": perf_ts["max_drawdown"], "win_rate": tstats["win_rate"], "profit_factor": tstats["profit_factor"], "n_trades": tstats["n_trades"]}
    cf, rows = bias.check_claims(cfg.claimed, recalc)
    result["verification"] = rows
    findings += [
        cf,
        bias.check_sample_size(len(returns), tstats["n_trades"], common["psr"], common["min_trl"]),
        bias.check_bootstrap_sharpe(common["bootstrap_sharpe"]),
        bias.check_dsr(returns.to_numpy(), go["n_trials"], go["var_sr"], dsr, go["source"]),
        bias.check_tail_risk(common["tails"], perf_ts["excess_kurtosis"], perf_ts["skewness"]),
        bias.check_drawdown(perf_ts["max_drawdown"], perf_ts["max_drawdown_recovery_periods"], perf_ts["currently_in_drawdown"], perf_ts["cagr"],
                            closed_only=True),
        bias.check_open_loss(hidden),
        bias.check_averaging_down(openloss.averaging_down(trades)),
        bias.check_loss_sizing(openloss.loss_sizing(trades)),
        bias.check_trade_concentration(conc),
        bias.check_cost_sensitivity(cost, (tstats["total_commission"] + tstats["total_slippage"]) > 0),
        bias.check_costs_declared(tstats["total_commission"] + tstats["total_slippage"], tstats["n_trades"]),
        bias.check_fills_vs_bars(trades, bars),
        bias.check_overlap(tstats["max_concurrent_positions"], int(trades["symbol"].nunique())),
        bias.check_lookahead_unverifiable(bars is not None),
        bias.check_survivorship(cfg.universe_includes_delisted, int(trades["symbol"].nunique())),
        bias.check_corporate_actions(cfg.prices_adjusted, False, 0, "trades"),
        bias.check_benchmark(common["benchmark"]),
        bias.check_regime(common["period_concentration"], common["regimes"]),
        bias.check_split_sample(common["split_sample"], common["change_point"]),
        bias.check_since_change(since),
        bias.check_walk_forward(go["robustness"].get("walk_forward")),
        bias.check_pbo(go["pbo"], pbo_reason),
        bias.check_param_stability(go["robustness"].get("parameter_stability")),
    ] + ([bias.check_grid_selection(go["grid"])] if go["grid"] else [])
    if live is not None:
        live_trades, live_dq, live_sha = live
        if live_sha is not None and live_sha == fingerprint:
            compared: dict[str, Any] = {"available": False, "reason": "The live account file is the same file as the backtest."}
        else:
            compared = livecheck.analyse(trades, live_trades, cfg.live_match_minutes)
        result["live_check"] = compared | {"file": {k: live_dq[k] for k in ("rows_received", "rows_usable", "rows_excluded")} | {"sha256": live_sha}}
        findings.append(bias.check_live(compared))
    ch = _charts(returns, eq, cfg, ppy, benchmark) | _wf_chart(go["robustness"].get("walk_forward")) | rolling_charts
    ch["trade_pnl_histogram"] = _hist(trades["net_pnl"].to_numpy())
    ch["cost_curve"] = [{"bps": r["extra_bps_per_side"], "net_profit": r["net_profit"], "sharpe": r["sharpe"], "cagr": r["cagr"]} for r in cost.get("scenarios", []) if r.get("extra_bps_per_side") is not None]
    result["charts"] = ch
    result["limitations"] = [
        result["performance"]["basis"],
        "Signal logic is not available, so look-ahead bias in signal generation cannot be tested.",
        "Out-of-sample validity cannot be established without knowing when the strategy was designed, or the results of other variants tried.",
        "Contract multipliers, financing, borrow fees and taxes are not modelled.",
    ] + ([] if live is not None else ["No live account file was supplied, so whether a real account follows this backtest was not tested."])
    return _finish(result, findings)


# ------------------------------------------------------------------ uploaded trial grids

def _wf_chart(wf: dict[str, Any] | None) -> dict[str, Any]:
    if not wf or not wf.get("available"):
        return {}
    return {"walk_forward": [{"fold": f["fold"], "is_sharpe": f["is_sharpe"], "oos_sharpe": f["oos_sharpe"]} for f in wf["folds"]]}


def _grid_overfitting(returns: pd.Series, ppy: float, cfg: AnalysisConfig, grid: Any | None) -> dict[str, Any]:
    """PBO / DSR inputs from an uploaded trial grid, falling back to user-declared N and variance.

    N for DSR is the larger of the declared trial count and the number of grid variants (the grid
    proves at least that many were tried); the variance is measured from the grid when the grid's
    sampling frequency matches the audited series.
    """
    out: dict[str, Any] = {"grid": None, "robustness": {}, "pbo": None, "pbo_reason": "No trial grid supplied.", "n_trials": cfg.n_trials_tested,
                           "var_sr": cfg.trial_sharpe_variance, "source": "user-declared"}
    if grid is None:
        return out
    from autopsy_engine import trials

    g = trials.grid_overfitting(grid.returns, returns, cfg.pbo_blocks, cfg.seed, cfg.selected_trial, ppy, cfg.walk_forward_folds)
    g["validation"] = grid.report.to_dict() | {"summary": grid.summary()}
    out["grid"], out["pbo"], out["pbo_reason"] = g, g["pbo"], g["pbo_reason"]
    pg = g.pop("parameter_grid")
    out["robustness"] = {
        "walk_forward": g.pop("walk_forward") | {"source": "uploaded trial grid"},
        "parameter_grid": pg,
        "parameter_stability": g.pop("parameter_stability") or {"available": False, "reason": pg.get("reason", "")},
    }
    if g["dsr_comparable"]:
        out["n_trials"] = max(cfg.n_trials_tested or 0, g["n_variants"])
        out["var_sr"] = g["trial_sharpe_variance"]
        out["source"] = "uploaded trial grid" + (" (N raised to the declared count)" if (cfg.n_trials_tested or 0) > g["n_variants"] else "")
    return out


# ------------------------------------------------------------------ Workflow C: returns

def run_returns_audit(df: pd.DataFrame, dq: dict[str, Any], cfg: AnalysisConfig, fingerprint: str | None = None,
                      grid: Any | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"meta": _meta("returns_audit", cfg, fingerprint, "recalculated_from_returns"), "data_quality": dq}
    findings: list[Finding] = [bias.check_data_quality(dq)]
    returns = df["return"].astype(float)
    if len(returns) < 2:
        findings.append(bias.check_sample_size(len(returns), None, None, None))
        result["limitations"] = ["Fewer than two usable returns: no analysis performed."]
        return _finish(result, findings)
    benchmark = df["benchmark"].astype(float) if "benchmark" in df else None
    ppy, desc, irregular = _ppy(returns.index, cfg)
    perf = _series_block(returns, cfg, ppy, desc, irregular)
    eq = pd.Series(ts.equity_curve(returns.to_numpy(), cfg.initial_capital)[1:], index=returns.index)
    eq = pd.concat([pd.Series([cfg.initial_capital], index=[returns.index[0] - (returns.index[1] - returns.index[0])]), eq])
    result["performance"] = {"basis": "Supplied periodic returns, compounded on the stated initial capital.", "initial_capital": cfg.initial_capital, "timeseries": perf, "trades": None}
    common = _common(returns, cfg, ppy, benchmark, None)
    result["risk"] = {"tails": common["tails"], "trade_concentration": None, "period_concentration": common["period_concentration"], "benchmark": common["benchmark"]}
    result["costs"] = {"available": False, "reason": "A return series carries no trade sizes or turnover, so cost stress testing in basis points is not possible. Upload trades or use the OHLCV workflow."}
    result["robustness"] = {k: common[k] for k in ("subperiods", "split_sample", "change_point", "regimes", "rolling_consistency", "bootstrap_sharpe")}
    go = _grid_overfitting(returns, ppy, cfg, grid)
    pbo, pbo_reason, n_trials, var_sr, src = go["pbo"], go["pbo_reason"], go["n_trials"], go["var_sr"], go["source"]
    dsr = None
    if n_trials and var_sr is not None:
        dsr = overfitting.deflated_sharpe_ratio(returns.to_numpy(), n_trials, var_sr)
    result["overfitting"] = {"psr": common["psr"], "min_track_record_length": common["min_trl"], "dsr": dsr, "pbo": pbo, "pbo_reason": None if pbo else pbo_reason, "trial_grid": go["grid"]}
    result["robustness"] |= go["robustness"]
    since = _since_change(returns, cfg, ppy)
    result["robustness"]["since_change"] = since
    recalc = {k: perf.get(k) for k in ("total_return", "cagr", "sharpe", "sortino", "max_drawdown")}
    cf, rows = bias.check_claims(cfg.claimed, recalc)
    result["verification"] = rows
    findings += [
        cf,
        bias.check_sample_size(len(returns), None, common["psr"], common["min_trl"]),
        bias.check_bootstrap_sharpe(common["bootstrap_sharpe"]),
        bias.check_dsr(returns.to_numpy(), n_trials, var_sr, dsr, src),
        bias.check_tail_risk(common["tails"], perf["excess_kurtosis"], perf["skewness"]),
        bias.check_drawdown(perf["max_drawdown"], perf["max_drawdown_recovery_periods"], perf["currently_in_drawdown"], perf["cagr"]),
        bias.check_cost_sensitivity(result["costs"], False),
        bias.check_lookahead_unverifiable(False),
        bias.check_survivorship(cfg.universe_includes_delisted, 1),
        bias.check_corporate_actions(cfg.prices_adjusted, False, 0, "returns"),
        bias.check_benchmark(common["benchmark"]),
        bias.check_regime(common["period_concentration"], common["regimes"]),
        bias.check_split_sample(common["split_sample"], common["change_point"]),
        bias.check_since_change(since),
        bias.check_walk_forward(go["robustness"].get("walk_forward")),
        bias.check_pbo(pbo, pbo_reason),
        bias.check_param_stability(go["robustness"].get("parameter_stability")),
    ] + ([bias.check_grid_selection(go["grid"])] if go["grid"] else [])
    result["charts"] = _charts(returns, eq, cfg, ppy, benchmark) | _wf_chart(go["robustness"].get("walk_forward"))
    result["limitations"] = [
        "Returns are taken as supplied; how they were generated (signals, fills, costs) cannot be verified.",
        "Transaction-cost sensitivity cannot be tested without trades or turnover.",
        "Look-ahead and leakage cannot be tested without signal logic.",
    ]
    return _finish(result, findings)


# ------------------------------------------------------------------ Workflow B: strategy

def _grid_points(name: str, grid: dict[str, list[float]], base: dict[str, float]) -> list[dict[str, float]]:
    keys = list(grid)
    pts = []
    for combo in itertools.product(*[grid[k] for k in keys]):
        p = {**base, **dict(zip(keys, combo))}
        try:
            pts.append(resolve_params(name, p))
        except ValueError:
            continue  # invalid combination (e.g. fast >= slow) is skipped and counted
    return pts


def run_strategy_audit(bars: pd.DataFrame, dq: dict[str, Any], cfg: AnalysisConfig, fingerprint: str | None = None,
                       benchmark: pd.Series | None = None, members: Any = None) -> dict[str, Any]:
    if cfg.strategy is None:
        raise ValueError("strategy configuration is required for the OHLCV workflow")
    sc = cfg.strategy
    params = resolve_params(sc.name, sc.params)
    result: dict[str, Any] = {"meta": _meta("strategy_audit", cfg, fingerprint, "fully_reproduced"), "data_quality": dq}
    findings: list[Finding] = [bias.check_data_quality(dq)]
    is_rank = STRATEGIES[sc.name].kind == "ranking"
    if is_rank and not ("symbol" in bars and bars["symbol"].nunique() > 1):
        raise ValueError(f"{sc.name} is a cross-sectional ranking strategy and needs a multi-symbol OHLCV file (a symbol column)")
    n_sym = int(bars["symbol"].nunique()) if "symbol" in bars else 1
    if not is_rank and n_sym > validation.MAX_PORTFOLIO_SYMBOLS:
        raise ValueError(f"{sc.name} runs one simulation per symbol; the limit is {validation.MAX_PORTFOLIO_SYMBOLS} symbols (this file has {n_sym}). "
                         f"Ranking strategies accept up to {validation.MAX_OHLCV_SYMBOLS}.")
    panel = portfolio.split_panel(bars) if "symbol" in bars and bars["symbol"].nunique() > 1 else None
    index = panel.calendar if panel is not None else bars.index
    if len(index) < 50:
        findings.append(bias.check_sample_size(len(index), None, None, None))
        result["limitations"] = ["Fewer than 50 usable bars: no strategy simulation performed."]
        return _finish(result, findings)
    ppy, desc, irregular = _ppy(index, cfg)

    single_dl = float(bars["delisting_return"].iloc[-1]) if panel is None and "delisting_return" in bars and pd.notna(bars["delisting_return"].iloc[-1]) else None

    def make_targets(p: dict[str, float]) -> Any:
        if is_rank and panel is not None:
            return ranking.plan(panel, sc.name, p, sc.allow_short, sc.position_fraction, members, sc.weighting, sc.vol_lookback)
        if panel is None:
            return generate_targets(sc.name, bars, p, sc.allow_short)
        return {s: generate_targets(sc.name, b, p, sc.allow_short) for s, b in panel.bars.items()}

    def run(tg: Any, cc: Any = None, delay: bool = False) -> SimulationResult:
        """Simulate targets (one array, or one per symbol); ``delay`` adds one extra bar."""
        cc = cc if cc is not None else cfg.costs
        lag = (lambda a: np.concatenate(([0.0], a[:-1]))) if delay else (lambda a: a)
        if is_rank and panel is not None:
            return ranking.simulate_ranking(panel, tg, cc, cfg.initial_capital, ppy, extra_delay=1 if delay else 0).sim
        if panel is None:
            return portfolio.with_delisting(simulate(bars, lag(tg), cc, cfg.initial_capital, sc.position_fraction, ppy), float(bars["close"].iloc[-1]), single_dl)
        return portfolio.simulate_portfolio(panel, {k: lag(v) for k, v in tg.items()}, cc, cfg.initial_capital, sc.position_fraction, ppy).sim

    target = make_targets(params)
    sleeves: list[dict[str, Any]] = []
    rsim: ranking.RankingSimulation | None = None
    if panel is None:
        sim = run(target)
    elif is_rank:
        rsim = ranking.simulate_ranking(panel, target, cfg.costs, cfg.initial_capital, ppy)
        sim, sleeves = rsim.sim, rsim.contributions
    else:
        psim = portfolio.simulate_portfolio(panel, target, cfg.costs, cfg.initial_capital, sc.position_fraction, ppy)
        sim, sleeves = psim.sim, psim.sleeves
    returns = sim.returns
    perf = _series_block(returns, cfg, ppy, desc, irregular)
    perf["exposure_fraction"] = sim.exposure
    perf["turnover_annual"] = sim.turnover_annual
    tstats: dict[str, Any] = tm.trade_statistics(sim.trades) if len(sim.trades) else {"n_trades": 0}
    tstats["total_commission"] = sim.total_commission
    tstats["total_slippage"] = sim.total_slippage
    market = portfolio.buy_and_hold(panel, cfg.initial_capital) if panel is not None else bars["close"]
    bh = market.pct_change().dropna()
    result["strategy"] = {"name": sc.name, "kind": STRATEGIES[sc.name].kind, "description": STRATEGIES[sc.name].description, "params": params, "allow_short": sc.allow_short,
                          "position_fraction": sc.position_fraction, "execution": "signal at bar close, fill at next bar open", "open_position": sim.open_position, "notes": sim.notes}
    if panel is not None:
        result["strategy"]["symbols"] = panel.symbols
        result["strategy"]["open_positions_at_end"] = sum(1 for x in sleeves if x["open_at_end"])
    result["performance"] = {"basis": "Fully simulated by the Backtest Autopsy engine, marked to market at each bar close.", "initial_capital": cfg.initial_capital,
                             "timeseries": perf, "trades": tstats, "buy_and_hold": ts.summary(bh.to_numpy(), ppy, cfg.risk_free_rate, perf["years"])}
    bench = benchmark if benchmark is not None else bh
    common = _common(returns, cfg, ppy, bench, market)
    conc = risk.pnl_concentration(sim.trades if panel is not None else sim.trades.assign(symbol="SIM")) if len(sim.trades) else {}
    result["risk"] = {"tails": common["tails"], "trade_concentration": conc, "period_concentration": common["period_concentration"], "benchmark": common["benchmark"],
                      "benchmark_source": "user benchmark" if benchmark is not None else ("equal-capital buy-and-hold of the same symbols" if panel is not None else "buy-and-hold of the same instrument")}
    if rsim is not None and panel is not None:
        result["ranking"] = _ranking_block(panel, target, rsim, cfg, ppy, perf, members, params)
    elif panel is not None:
        result["portfolio"] = {"n_symbols": len(panel.symbols), "allocation": "equal capital per symbol at the start; sleeves are not rebalanced and do not share cash",
                               "calendar_bars": len(panel.calendar), "sleeves": sleeves, "excluded_symbols": panel.excluded,
                               "delisting_stress": portfolio.delisting_stress(panel, target, cfg.costs, cfg.initial_capital, sc.position_fraction, ppy, perf["years"], cfg.risk_free_rate),
                               "end_of_data_valuation": ("A sleeve whose data ends early is frozen at its last close with no exit cost. "
                                                         + ("Supplied delisting returns are applied to positions still open at a symbol's last bar." if panel.delisting
                                                            else "No delisting returns were supplied, so none are applied."))}

    # cost stress by full re-simulation
    scen = []
    for b in [None] + costs.DEFAULT_GRID_BPS:
        if b is None:
            cc = cfg.costs.model_copy(update={"commission_bps": 0.0, "slippage_bps": 0.0, "fixed_per_trade": 0.0})
            label = "zero_cost"
        else:
            cc = cfg.costs.model_copy(update={"slippage_bps": cfg.costs.slippage_bps + b})
            label = "as_configured" if b == 0 else f"+{b:g} bps"
        s2 = run(target, cc)
        a = s2.returns.to_numpy()
        pnl = s2.trades["net_pnl"] if len(s2.trades) else pd.Series(dtype=float)
        scen.append({"scenario": label, "extra_bps_per_side": b, "net_profit": float(s2.equity.iloc[-1] - cfg.initial_capital), "total_return": ts.total_return(a),
                     "cagr": ts.cagr(a, perf["years"]), "sharpe": ts.sharpe_ratio(a, ppy, cfg.risk_free_rate), "max_drawdown": ts.max_drawdown(a),
                     "profit_factor": float(pnl[pnl > 0].sum() / abs(pnl[pnl < 0].sum())) if (pnl < 0).any() else None})

    def np_at(x: float) -> float:
        cc = cfg.costs.model_copy(update={"slippage_bps": cfg.costs.slippage_bps + x})
        return float(run(target, cc).equity.iloc[-1] - cfg.initial_capital)
    be = costs.bisect_break_even(np_at, 0.0, 500.0, tol=0.05) if sim.n_fills else None
    cost = {"available": sim.n_fills > 0, "mode": "full_resimulation", "scenarios": scen, "break_even_extra_bps_per_side": be,
            "assumption": "Extra cost applied as additional per-side slippage on every fill, on top of configured costs. Not a market-impact model."}
    if not sim.n_fills:
        cost["reason"] = "The strategy never traded."
    if "volume" in bars and sim.n_fills and len(sim.trades):
        parts = []
        for sym, sym_bars in (panel.bars.items() if panel is not None else [("SIM", bars)]):
            st_ = sim.trades[sim.trades["symbol"] == sym] if panel is not None else sim.trades
            if not len(st_):
                continue
            adv = (sym_bars["close"] * sym_bars["volume"]).rolling(20).mean().shift(1)
            dvol = sym_bars["close"].pct_change().rolling(20).std().shift(1)
            ent = st_["entry_time"]
            parts.append(costs.square_root_impact_bps(st_["entry_notional"].to_numpy(), adv.reindex(ent).to_numpy(), dvol.reindex(ent).to_numpy()))
        if parts:
            imp = np.concatenate(parts)
            imp = imp[np.isfinite(imp)]
            if imp.size:
                cost["square_root_impact_bps_median"] = float(np.median(imp))
                cost["square_root_impact_bps_p95"] = float(np.quantile(imp, 0.95))
                cost["impact_note"] = "Square-root impact (Y=1) from 20-bar ADV and volatility, for the simulated order sizes. Indicative only."
    result["costs"] = cost

    # parameter grid: sensitivity, walk-forward, PBO, DSR
    grid_res: dict[str, Any] = {"available": False, "reason": "No parameter grid supplied."}
    wf = pbo = dsr = ps = None
    n_trials = cfg.n_trials_tested
    var_sr = cfg.trial_sharpe_variance
    src = "user-declared"
    if sc.param_grid:
        pts = _grid_points(sc.name, sc.param_grid, params)
        if len(pts) > MAX_GRID:
            raise ValueError(f"parameter grid has {len(pts)} valid combinations; the limit is {MAX_GRID}")
        if is_rank and len(pts) > MAX_RANKING_GRID:
            raise ValueError(f"parameter grid has {len(pts)} valid combinations; the limit for ranking strategies is {MAX_RANKING_GRID}")
        if panel is not None and not is_rank and len(pts) * len(panel.symbols) > MAX_PORTFOLIO_GRID_RUNS:
            raise ValueError(f"parameter grid of {len(pts)} combinations x {len(panel.symbols)} symbols needs {len(pts) * len(panel.symbols)} simulations; "
                             f"the limit is {MAX_PORTFOLIO_GRID_RUNS}. Use a smaller grid or fewer symbols.")
        if params not in pts:
            pts.append(params)
        cols, rows_m = {}, []
        for p in pts:
            s2 = run(target if p == params else make_targets(p))
            key = ",".join(f"{k}={v:g}" for k, v in p.items())
            cols[key] = s2.returns
            a = s2.returns.to_numpy()
            rows_m.append({**p, "variant": key, "sharpe": ts.sharpe_ratio(a, ppy, cfg.risk_free_rate), "total_return": ts.total_return(a), "max_drawdown": ts.max_drawdown(a), "n_trades": int(len(s2.trades))})
        gm = pd.DataFrame(cols)
        varying = [k for k in sc.param_grid if len(set(sc.param_grid[k])) > 1]
        ps = robustness.parameter_stability(rows_m, varying, params)
        wf = robustness.walk_forward(gm, cfg.walk_forward_folds, ppy)
        try:
            pbo = overfitting.pbo_cscv(gm.to_numpy(), cfg.pbo_blocks, seed=cfg.seed)
        except ValueError as e:
            pbo = None
            grid_res["pbo_error"] = str(e)
        srs = [overfitting._moments(gm[c].to_numpy())[0] for c in gm.columns if gm[c].std() > 0]
        if len(srs) >= 2:
            n_trials = max(n_trials or 0, len(pts))
            var_sr = float(np.var(srs, ddof=1)) if var_sr is None else var_sr
            src = "parameter grid" + (" + user-declared" if cfg.n_trials_tested else "")
        grid_res = {"available": True, "n_variants": len(pts), "varying_params": varying, "results": rows_m}
        hm = robustness.heatmap_cells(rows_m, varying)
        if hm:
            hm["chosen"] = {k: float(v) for k, v in params.items()}
            grid_res["heatmap"] = hm
    if n_trials and var_sr is not None:
        dsr = overfitting.deflated_sharpe_ratio(returns.to_numpy(), n_trials, var_sr)

    # execution perturbation: one-bar extra delay
    sd = run(target, delay=True)
    delay = {"sharpe_base": perf["sharpe"], "sharpe_one_bar_delay": ts.sharpe_ratio(sd.returns.to_numpy(), ppy, cfg.risk_free_rate),
             "total_return_one_bar_delay": ts.total_return(sd.returns.to_numpy())}
    mc = robustness.monte_carlo_trades(sim.trades["net_pnl"].to_numpy(), cfg.initial_capital, cfg.n_simulations, cfg.seed) if len(sim.trades) else {"available": False, "reason": "no trades"}
    result["robustness"] = {k: common[k] for k in ("subperiods", "split_sample", "change_point", "regimes", "rolling_consistency", "bootstrap_sharpe")} | {
        "monte_carlo": mc, "execution_delay": delay, "parameter_grid": grid_res, "parameter_stability": ps,
        "walk_forward": {k: v for k, v in (wf or {}).items() if k != "oos_returns"} or None}
    since = _since_change(returns, cfg, ppy)
    result["robustness"]["since_change"] = since
    result["overfitting"] = {"psr": common["psr"], "min_track_record_length": common["min_trl"], "dsr": dsr, "pbo": pbo,
                             "pbo_reason": None if pbo else grid_res.get("pbo_error", "No parameter grid supplied.")}
    recalc = {"total_return": perf["total_return"], "cagr": perf["cagr"], "sharpe": perf["sharpe"], "sortino": perf["sortino"], "max_drawdown": perf["max_drawdown"],
              "win_rate": tstats.get("win_rate"), "profit_factor": tstats.get("profit_factor"), "n_trades": tstats.get("n_trades")}
    cf, rows = bias.check_claims(cfg.claimed, recalc)
    result["verification"] = rows
    extreme = int(dq.get("issue_counts", {}).get("extreme_move", 0))
    findings += [
        bias.check_reproducible_engine(),
        cf,
        bias.check_sample_size(len(returns), tstats.get("n_trades"), common["psr"], common["min_trl"]),
        bias.check_bootstrap_sharpe(common["bootstrap_sharpe"]),
        bias.check_dsr(returns.to_numpy(), n_trials, var_sr, dsr, src),
        bias.check_tail_risk(common["tails"], perf["excess_kurtosis"], perf["skewness"]),
        bias.check_drawdown(perf["max_drawdown"], perf["max_drawdown_recovery_periods"], perf["currently_in_drawdown"], perf["cagr"]),
        bias.check_trade_concentration(conc),
        bias.check_cost_sensitivity(cost, (cfg.costs.commission_bps + cfg.costs.slippage_bps + cfg.costs.fixed_per_trade) > 0),
        bias.check_costs_declared(sim.total_commission + sim.total_slippage, int(tstats.get("n_trades", 0))),
        bias.check_simulated_execution(sim.zero_volume_fills, sim.n_fills, "volume" in bars),
        bias.check_lookahead_strategy(),
        bias.check_leakage_strategy(),
        bias.check_survivorship(cfg.universe_includes_delisted, len(panel.symbols) if panel is not None else 1),
        bias.check_corporate_actions(cfg.prices_adjusted, "adj_close" in bars, extreme, "ohlcv"),
        bias.check_benchmark(common["benchmark"]),
        bias.check_regime(common["period_concentration"], common["regimes"]),
        bias.check_since_change(since),
        bias.check_walk_forward(wf),
        bias.check_pbo(pbo, result["overfitting"]["pbo_reason"] or ""),
        bias.check_param_stability(ps),
    ] + ([bias.check_universe_history(sleeves, cfg.universe_includes_delisted, (result.get("portfolio") or result.get("ranking") or {})["delisting_stress"])]
         if panel is not None else [])
    if rsim is not None and panel is not None:
        findings += [bias.check_ranking_breadth(target.n_eligible.tolist(), target.needed, len(panel.symbols)),
                     bias.check_ranking_signal(result["ranking"]["score_ic"], perf["total_return"])]
    if members is not None and panel is not None and rsim is not None:
        from autopsy_engine import membership as mship

        cov = mship.coverage(members, bars["symbol"].to_numpy(), bars.index.to_numpy(), panel.calendar)
        r_i, c_i = np.nonzero(target.weights != 0)
        entries = mship.outside_membership(members, np.asarray(panel.symbols, dtype=object)[c_i], panel.calendar[target.decisions[r_i]].to_numpy(), "selections")
        result["membership"] = {"file": members.report, "coverage": cov, "outside": entries, "enforced": True}
        findings += [bias.check_membership_coverage(cov), bias.check_universe_lookahead(entries)]
    elif members is not None and panel is not None:
        from autopsy_engine import membership as mship

        cov = mship.coverage(members, bars["symbol"].to_numpy(), bars.index.to_numpy(), panel.calendar)
        t = sim.trades
        entries = mship.outside_membership(members, t["symbol"].to_numpy() if len(t) else np.array([], dtype=object),
                                       pd.DatetimeIndex(t["entry_time"]).to_numpy() if len(t) else np.array([], dtype="datetime64[ns]"), "trade entries")
        result["membership"] = {"file": members.report, "coverage": cov, "outside": entries}
        findings += [bias.check_membership_coverage(cov), bias.check_universe_lookahead(entries)]
    elif members is not None:
        result["membership"] = {"file": members.report, "note": "A membership file applies to multi-symbol files only; this file has one symbol."}
    ch = _charts(returns, sim.equity, cfg, ppy, bench)
    ch["benchmark_label"] = "Buy & hold" if benchmark is None else "Benchmark"
    ch["cost_curve"] = [{"bps": r["extra_bps_per_side"], "net_profit": r["net_profit"], "sharpe": r["sharpe"], "cagr": r["cagr"]} for r in scen if r["extra_bps_per_side"] is not None]
    if len(sim.trades):
        ch["trade_pnl_histogram"] = _hist(sim.trades["net_pnl"].to_numpy())
    if wf and wf.get("available"):
        ch["walk_forward"] = [{"fold": f["fold"], "is_sharpe": f["is_sharpe"], "oos_sharpe": f["oos_sharpe"]} for f in wf["folds"]]
    if pbo:
        ch["pbo_lambda_histogram"] = _hist(np.array(pbo["lambda"]), 20)
    result["charts"] = ch
    result["limitations"] = [
        ("Cross-sectional ranking portfolio rebalanced on a calendar schedule with shared cash and fractional units; no leverage beyond the configured gross exposure, "
         "no financing or borrow costs, no taxes; the universe on each date is the symbols in the file" + (" restricted to index members." if members is not None else ".")
         if is_rank else
         "Equal-capital portfolio of independent single-symbol sleeves (no rebalancing, no shared cash, no cross-sectional signals) with fractional units, "
         "no leverage, no financing or borrow costs, no taxes." if panel is not None else
         "Single-instrument simulation with fractional units, no leverage, no financing or borrow costs, no taxes."),
        "Fills at next bar open with flat slippage; opening gaps and queue position are not modelled.",
        "Corporate actions are handled only as well as the supplied prices are adjusted.",
    ]
    return _finish(result, findings)


def _schedule_text(k: int) -> str:
    if k == 1:
        return "decision at the close of the last bar of each month"
    names = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    months = [names[i] for i in range(12) if (i + 1) % k == 0] if 12 % k == 0 else []
    return (f"decision at the close of the last bar of every {k}th month"
            + (f" ({', '.join(months)})" if months else " (counted from January of year 0, so the months shift from year to year)"))


_WEIGHTING_TEXT = {
    "equal": "with equal weights",
    "inverse_volatility": "weighted by inverse volatility (1 / standard deviation of each symbol's daily log returns over the last {lb} bars, "
                          "so calmer stocks get more capital; a symbol without that history is not eligible)",
    "rank": "weighted linearly by rank (the best of N gets N parts, the next N - 1, down to 1 for the last)",
}


def _ranking_block(panel: Any, pl: ranking.RankingPlan, rs: ranking.RankingSimulation, cfg: AnalysisConfig, ppy: float,
                   perf: dict[str, Any], members: Any, params: dict[str, float]) -> dict[str, Any]:
    reb = rs.rebalances
    invested = [r for r in reb if r["invested"]]
    shares = [r["traded_share_of_equity"] for r in invested if r["traded_share_of_equity"] is not None]
    out: dict[str, Any] = {
        "n_symbols": len(panel.symbols), "calendar_bars": len(panel.calendar), "excluded_symbols": panel.excluded,
        "construction": ("Each rebalance date ranks the eligible symbols by score at the close and holds the top N (and shorts the bottom N, if enabled) "
                         f"{_WEIGHTING_TEXT[cfg.strategy.weighting if cfg.strategy else 'equal'].format(lb=cfg.strategy.vol_lookback if cfg.strategy else 63)} "
                         "from the next bar's open; weights drift between rebalances; cash is shared."),
        "weighting": cfg.strategy.weighting if cfg.strategy else "equal",
        "schedule": _schedule_text(int(params["rebalance_months"])),
        "n_decisions": int(pl.decisions.size), "n_rebalances": len(reb), "n_invested_rebalances": len(invested),
        "positions_per_rebalance": pl.needed, "membership_enforced": pl.membership_enforced,
        "median_eligible": float(np.median(pl.n_eligible)) if pl.n_eligible.size else None,
        "mean_traded_share_per_rebalance": float(np.mean(shares)) if shares else None,
        "mean_cost_per_rebalance": float(np.mean([r["cost"] for r in invested])) if invested else None,
        "unfilled_orders": rs.unfilled_orders, "delisting_conversions": rs.delisting_conversions,
        "rebalances": [{**r, "long": r["long"][:25], "short": r["short"][:25]} for r in reb[-240:]],
        "rebalances_truncated": max(len(reb) - 240, 0),
        "contributions": rs.contributions,
        "score_ic": ranking.score_ic(panel, pl),
        "delisting_stress": ranking.delisting_stress(panel, pl, rs, cfg.costs, cfg.initial_capital, ppy, perf["years"], cfg.risk_free_rate),
        "end_of_data_valuation": ("A position held when its symbol's data ends is converted to cash on the next calendar bar at the last close"
                                  + (", adjusted by the supplied delisting return." if panel.delisting else "; no delisting returns were supplied, so none are applied.")),
    }
    if members is not None:
        # what the same strategy shows when it may pick any symbol in the file (ignoring membership)
        sc = cfg.strategy
        assert sc is not None
        free = ranking.plan(panel, sc.name, params, sc.allow_short, sc.position_fraction, None, sc.weighting, sc.vol_lookback)
        a = ranking.simulate_ranking(panel, free, cfg.costs, cfg.initial_capital, ppy).sim.returns.to_numpy()
        out["membership_effect"] = {
            "members_only": {"total_return": perf["total_return"], "cagr": perf["cagr"], "sharpe": perf["sharpe"]},
            "file_universe": {"total_return": ts.total_return(a), "cagr": ts.cagr(a, perf["years"]), "sharpe": ts.sharpe_ratio(a, ppy, cfg.risk_free_rate)},
            "note": "The audited result picks only index members on each date. 'File universe' re-runs the same rules letting it pick any symbol in the file.",
        }
    return out


# ------------------------------------------------------------------ Workflow D: ML signals

def run_ml_audit(df: pd.DataFrame, dq: dict[str, Any], cfg: AnalysisConfig, fingerprint: str | None = None, members: Any = None) -> dict[str, Any]:
    """Audit model predictions against realised labels, and the feature set for leakage. A file
    with a symbol column is a cross-sectional panel (one row per date and symbol)."""
    from autopsy_engine import ml, ml_panel

    result: dict[str, Any] = {"meta": _meta("ml_signal_audit", cfg, fingerprint, "recalculated_from_predictions_and_labels"), "data_quality": dq}
    findings: list[Finding] = [bias.check_data_quality(dq)]
    if len(df) < ml.MIN_ROWS_SKILL:
        result["limitations"] = [f"Fewer than {ml.MIN_ROWS_SKILL} usable rows: no ML-signal analysis performed."]
        findings.append(bias.check_sample_size(len(df), None, None, None))
        return _finish(result, findings)
    panel = "symbol" in df
    idx = pd.DatetimeIndex(df.index)
    has_end = "label_end" in df and bool(df["label_end"].notna().any())
    fcols = [c for c in df.columns if str(c).startswith("feature::")]
    names = [str(c).split("::", 1)[1] for c in fcols]
    complete = df.dropna(subset=fcols) if fcols else df
    X = complete[fcols].to_numpy(dtype=float) if fcols else np.empty((len(complete), 0))
    y = complete["label"].to_numpy(dtype=float)
    probe_note: str | None = None
    if panel:
        dates, _ = ml_panel.date_codes(df)
        codes_all = np.searchsorted(dates.to_numpy(), idx.to_numpy())
        spans = ml_panel.date_spans(df, dates, codes_all, cfg.label_horizon)
        ov = ml.average_uniqueness(spans)
        sk = ml_panel.panel_skill(df, ov["average_uniqueness"], ov["max_span"], cfg.n_simulations, cfg.seed)
        sp = ml_panel.panel_split_decay(df)
        c_codes = np.searchsorted(dates.to_numpy(), pd.DatetimeIndex(complete.index).to_numpy())
        screen = ml_panel.panel_feature_screen(X, y, c_codes, names) if fcols else []
        mask, kept = ml_panel.probe_sample(complete["symbol"].to_numpy(), cfg.seed, cfg.ml_probe_max_rows)
        if not mask.all():
            probe_note = (f"The leakage probe used {kept} of {complete['symbol'].nunique()} symbols ({int(mask.sum())} rows, whole histories, seed {cfg.seed}) "
                          f"to stay within {cfg.ml_probe_max_rows:,} rows.")
        Xp, yp = X[mask], y[mask]
        _, pc = np.unique(c_codes[mask], return_inverse=True)

        def probe(cols: list[int] | None = None) -> dict[str, Any]:
            return ml.cv_leakage_probe(Xp if cols is None else Xp[:, cols], yp, ov["max_span"], cfg.cv_folds, cfg.seed, codes=pc)
    else:
        spans = ml.label_spans(idx, df["label_end"] if has_end else None, cfg.label_horizon)
        ov = ml.average_uniqueness(spans)
        sk = ml.prediction_skill(df, ov["effective_n"], ov["max_span"], cfg.n_simulations, cfg.seed)
        sp = ml.split_decay(df)
        screen = ml.feature_screen(X, y, names) if fcols else []

        def probe(cols: list[int] | None = None) -> dict[str, Any]:
            return ml.cv_leakage_probe(X if cols is None else X[:, cols], y, ov["max_span"], cfg.cv_folds, cfg.seed)
    cv = probe()
    if probe_note:
        cv["sampling"] = probe_note
    # A feature that mirrors the label dominates the k-NN distance and can mask leakage between
    # neighbouring rows, so the probe is repeated without the features the screen flags.
    flagged = {d["feature"] for d in screen if abs(d["rank_corr_with_label"] or 0.0) >= ml.MIRROR_RHO}
    if cv.get("available") and flagged and len(flagged) < len(names):
        cv["excluding_flagged"] = probe([j for j, nm in enumerate(names) if nm not in flagged])
        cv["excluding_flagged"]["excluded"] = sorted(flagged)
    unit = "date(s)" if panel else "row(s)"
    result["ml"] = {
        "panel": panel, "n_rows": int(len(df)), "n_features": len(names), "features": names,
        "start": str(idx.min()), "end": str(idx.max()),
        "label_span_source": "label-end column" if has_end else f"configured horizon of {cfg.label_horizon} {unit}",
        "label_overlap": ov, "skill": sk, "split": sp, "cv_probe": cv, "feature_screen": screen[:50],
    }
    if panel:
        result["ml"]["n_symbols"] = int(df["symbol"].nunique())
        result["ml"]["n_dates"] = int(len(spans))
    findings += [
        bias.check_ml_skill(sk),
        bias.check_ml_overlap(ov, unit="dates" if panel else "rows"),
        bias.check_ml_split(sp),
        bias.check_ml_cv_leakage(cv),
        bias.check_ml_feature_leakage(screen),
        bias.check_ml_lookahead(),
    ]
    if members is not None and panel:
        from autopsy_engine import membership as mship

        syms = df["symbol"].to_numpy()
        cov = mship.coverage(members, syms, idx, dates)
        outside = mship.outside_membership(members, syms, idx, "rows")
        mem: dict[str, Any] = {"file": members.report, "coverage": cov, "outside": outside}
        if outside.get("n_outside") and sk.get("available"):
            keep = members.is_member(syms, idx)
            sub = ml_panel.panel_skill(df[keep], ov["average_uniqueness"], ov["max_span"], cfg.n_simulations, cfg.seed)
            mem["skill_members_only"] = ({"rank_ic": sub["rank_ic"], "p_value": sub["p_value"], "n": sub["n"], "scope": sub["scope"]}
                                         if sub.get("available") else {"available": False, "reason": sub.get("reason")})
        result["ml"]["membership"] = mem
        findings += [bias.check_membership_coverage(cov), bias.check_universe_lookahead(outside)]
    elif members is not None:
        result["ml"]["membership"] = {"file": members.report, "note": "A membership file applies to cross-sectional panels (files with a symbol column) only."}
    result["charts"] = {"ic_by_year": sk.get("by_year", []) if sk.get("available") else []}
    if panel and sk.get("available"):
        series = sk.pop("ic_series")
        cum = np.cumsum([p["v"] for p in series])
        result["charts"]["cumulative_ic"] = [{"t": p["t"], "v": float(c)} for p, c in zip(series, cum)]
    result["limitations"] = [
        "Predictions are audited as supplied; the model, its training procedure and its hyperparameter search are not visible.",
        "Leakage probes use a transparent k-nearest-neighbour baseline on the supplied features, not the user's model.",
        ("Cross-sectional panel: skill is the mean of per-date rank ICs; the universe on each date is the set of symbols in the file, "
         "which may itself carry survivorship bias." if panel else "One row per date (a single series). Add a symbol column for a cross-sectional panel."),
        "No trading P&L is computed: labels may be classes or multi-period returns, so a strategy return would need sizing and cost assumptions.",
    ] + ([probe_note] if probe_note else [])
    return _finish(result, findings)


# ------------------------------------------------------------------ pipeline from raw bytes

def load_live(raw: bytes) -> tuple[pd.DataFrame, dict[str, Any], str]:
    """Read a live account's trade history the same way as a backtest trade file."""
    from autopsy_engine import ingestion
    from autopsy_engine.fingerprint import sha256_bytes

    ing = ingestion.ingest(raw, "trades")
    clean, rep = validation.validate_trades(ing.frame, ing.mapping)
    return clean, rep.to_dict(), sha256_bytes(raw)


def run_pipeline(raw: bytes, kind: str | None, mapping: dict[str, str | None] | None, config: dict[str, Any] | AnalysisConfig,
                 benchmark_raw: bytes | None = None, trials_raw: bytes | None = None, membership_raw: bytes | None = None,
                 live_raw: bytes | None = None) -> dict[str, Any]:
    """Ingest, validate and audit one uploaded file. ``mapping`` overrides the auto-mapping.

    ``trials_raw``: optional trial-grid CSV (see ``trials.py``) for PBO / DSR on trade and
    returns audits. Ignored for OHLCV audits, which build their own grid by re-simulation.
    ``membership_raw``: optional point-in-time membership file (see ``membership.py``) for
    multi-symbol OHLCV audits and ML-signal panels.
    """
    from autopsy_engine import ingestion
    from autopsy_engine.fingerprint import sha256_bytes

    cfg = config if isinstance(config, AnalysisConfig) else AnalysisConfig.model_validate(config)
    ing = ingestion.ingest(raw, kind)  # type: ignore[arg-type]
    m = {**ing.mapping, **(mapping or {})}
    fp = sha256_bytes(raw)
    bench = None
    if benchmark_raw:
        b_ing = ingestion.ingest(benchmark_raw, "returns")
        bdf, _ = validation.validate_returns(b_ing.frame, b_ing.mapping)
        bench = bdf["return"]
    grid = None
    if trials_raw and ing.kind in ("trades", "returns"):
        from autopsy_engine import trials

        grid = trials.parse_trial_matrix(trials_raw)
    elif trials_raw:
        ing.warnings.append(f"A trial-grid file was supplied but is not used for {ing.kind} audits"
                            + (" (the grid is rebuilt by re-simulation)." if ing.kind == "ohlcv" else "."))
    members = None
    if membership_raw and ing.kind in ("ohlcv", "signals"):
        from autopsy_engine import membership

        members = membership.parse_membership(membership_raw)
    elif membership_raw:
        ing.warnings.append(f"A membership file was supplied but is not used for {ing.kind} audits.")
    if ing.kind == "trades":
        clean, rep = validation.validate_trades(ing.frame, m)
        out = run_trade_audit(clean, rep.to_dict(), cfg, fp, benchmark=bench, grid=grid, platform=ing.platform_stats,
                              live=load_live(live_raw) if live_raw else None)
    elif ing.kind == "ohlcv":
        clean, rep = validation.validate_ohlcv(ing.frame, m)
        out = run_strategy_audit(clean, rep.to_dict(), cfg, fp, benchmark=bench, members=members)
    elif ing.kind == "signals":
        clean, rep = validation.validate_signals(ing.frame, m)
        out = run_ml_audit(clean, rep.to_dict(), cfg, fp, members=members)
    else:
        clean, rep = validation.validate_returns(ing.frame, m)
        if bench is not None:
            clean = clean.assign(benchmark=bench.reindex(clean.index))
        out = run_returns_audit(clean, rep.to_dict(), cfg, fp, grid=grid)
    out["meta"]["column_mapping"] = m
    out["meta"]["ingestion"] = {"delimiter": ing.delimiter, "encoding": ing.encoding, "detected_kind": ing.kind, "kind_scores": ing.kind_scores, "warnings": ing.warnings,
                              "source_format": ing.source_format, "source_label": ing.source_label, "source_rows": ing.source_rows}
    return out
