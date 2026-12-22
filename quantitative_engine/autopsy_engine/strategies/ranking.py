"""Rebalanced cross-sectional ranking portfolios (TECHNICAL_METHODOLOGY.md, section 15).

Construction:

- A causal score per symbol and bar comes from that symbol's own bars up to and including the
  close (``library.STRATEGIES[name].score``). The portfolio calendar is the union of all symbols'
  timestamps; a symbol's score exists only on dates it has a bar.
- Rebalance decisions are taken at the close of the last calendar bar of a month, every
  ``rebalance_months`` months, anchored to the calendar (1 = month ends, 3 = March, June,
  September and December, 12 = December).
- Eligible on a decision date d: the symbol has a bar on d, a finite score on d and, when a
  point-in-time membership file is supplied, is an index member on d. Eligible symbols are sorted
  by score (highest first; ties broken by symbol name). Long-only, the top ``top_n`` share
  ``position_fraction`` of equity; with shorting, the top ``top_n`` share ``+position_fraction / 2``
  and the bottom ``top_n`` share ``-position_fraction / 2``. Within a leg the split is
  ``equal`` (1/N each), ``inverse_volatility`` (proportional to 1 / sigma_i, sigma_i the sample
  standard deviation of the symbol's own daily log returns over ``vol_lookback`` bars up to the
  decision close; a symbol without a finite, positive sigma is not eligible) or ``rank`` (linear in
  rank: the best of N gets N / (N (N + 1) / 2), the next N - 1, ..., the last 1; on the short leg the
  worst-scored symbol gets the largest short). Fewer eligible symbols than needed means the
  portfolio holds cash until the next rebalance.
- Orders fill at the open of the bar after the decision (one more bar with ``extra_delay``).
  Target units are ``w x equity_at_open / (open x (1 + slippage) x (1 + commission))`` so costs are paid
  from the portfolio's own equity; each fill pays slippage (price moved against the order),
  commission on the fill notional and the fixed fee. A symbol with no bar at the fill time cannot
  be traded and keeps its units; the miss is counted. Weights drift between rebalances.
- When a held symbol's data ends before the calendar does, its position is converted to cash on
  the next calendar bar at last close x (1 + delisting return) when the file supplies one, else at
  the last close, without costs; that is disclosed in every report.
- Equity is marked at each bar close (last close carried forward for symbols with no bar).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from autopsy_engine.metrics import timeseries as ts
from autopsy_engine.schemas import CostConfig
from autopsy_engine.strategies.library import STRATEGIES
from autopsy_engine.strategies.portfolio import DELISTING_STRESS, Panel, _tail_gap
from autopsy_engine.strategies.simulator import SimulationResult

MIN_IC_ELIGIBLE = 5  # eligible symbols needed on a decision date for its rank IC
MIN_IC_PERIODS = 6  # rebalance periods needed for the score's mean rank IC


@dataclass
class RankingPlan:
    """Decisions only (no prices after the decision date are used)."""

    decisions: np.ndarray  # calendar indices of decision dates
    weights: np.ndarray  # (n_decisions, n_symbols) target weights
    n_eligible: np.ndarray  # per decision
    needed: int
    scores: np.ndarray  # (n_calendar, n_symbols) score on dates with a bar, NaN elsewhere
    eligible: np.ndarray  # (n_decisions, n_symbols) bool
    membership_enforced: bool


def decision_dates(calendar: pd.DatetimeIndex, rebalance_months: int) -> np.ndarray:
    """Calendar indices of the last bar of each month whose month number (counted from year 0)
    is a multiple of ``rebalance_months``; the final bar is excluded (nothing can fill after it)."""
    ym = np.asarray(calendar.year, dtype=np.int64) * 12 + np.asarray(calendar.month, dtype=np.int64) - 1
    last_of_month = np.r_[ym[1:] != ym[:-1], False]
    return np.flatnonzero(last_of_month & (ym % int(rebalance_months) == int(rebalance_months) - 1))


def _span_indices(panel: Panel) -> tuple[np.ndarray, np.ndarray]:
    """Calendar positions of each symbol's first and last bar."""
    cal = panel.calendar
    first = cal.get_indexer(pd.DatetimeIndex([panel.bars[s].index[0] for s in panel.symbols]))
    last = cal.get_indexer(pd.DatetimeIndex([panel.bars[s].index[-1] for s in panel.symbols]))
    return first.astype(np.int64), last.astype(np.int64)


def _matrix(panel: Panel, col: str) -> np.ndarray:
    return np.column_stack([panel.bars[s][col].reindex(panel.calendar).to_numpy(dtype=float) for s in panel.symbols])


WEIGHTINGS = ("equal", "inverse_volatility", "rank")


def trailing_volatility(panel: Panel, lookback: int) -> np.ndarray:
    """(n_calendar, n_symbols) sample std (ddof=1) of each symbol's own daily log returns over the
    last ``lookback`` returns up to and including each bar; NaN where the window is incomplete or on
    dates without a bar. Causal: uses closes up to the bar it is reported on."""
    cols = []
    for s in panel.symbols:
        c = panel.bars[s]["close"].astype(float)
        lr = np.log(c / c.shift(1))
        cols.append(lr.rolling(int(lookback), min_periods=int(lookback)).std(ddof=1).reindex(panel.calendar).to_numpy(dtype=float))
    return np.column_stack(cols)


def leg_weights(n: int, weighting: str, inv_vol: np.ndarray | None = None) -> np.ndarray:
    """Weights summing to 1 for ``n`` selected symbols listed best-first."""
    if weighting == "equal":
        return np.full(n, 1.0 / n)
    if weighting == "rank":
        raw = np.arange(n, 0, -1, dtype=float)
        return np.asarray(raw / raw.sum(), dtype=float)
    if weighting == "inverse_volatility":
        if inv_vol is None or inv_vol.shape != (n,):
            raise ValueError("inverse-volatility weights need one volatility per selected symbol")
        return np.asarray(inv_vol / inv_vol.sum(), dtype=float)
    raise ValueError(f"unknown weighting '{weighting}'")


def plan(panel: Panel, name: str, params: dict[str, float], allow_short: bool, position_fraction: float,
         members: Any = None, weighting: str = "equal", vol_lookback: int = 63) -> RankingPlan:
    spec = STRATEGIES[name]
    if spec.kind != "ranking" or spec.score is None:
        raise ValueError(f"{name} is not a ranking strategy")
    cal, syms = panel.calendar, panel.symbols
    scores = np.column_stack([spec.score(panel.bars[s], params).reindex(cal).to_numpy(dtype=float) for s in syms])
    has_bar = np.isfinite(_matrix(panel, "close"))
    dec = decision_dates(cal, int(params["rebalance_months"]))
    elig = np.isfinite(scores[dec]) & has_bar[dec]
    sigma = None
    if weighting == "inverse_volatility":
        sigma = trailing_volatility(panel, vol_lookback)[dec]
        elig &= np.isfinite(sigma) & (sigma > 0)
    if members is not None and dec.size:
        r, c = np.nonzero(elig)
        ok = members.is_member(np.asarray(syms, dtype=object)[c], cal[dec[r]])
        elig[r[~ok], c[~ok]] = False
    top = int(params["top_n"])
    needed = 2 * top if allow_short else top
    w = np.zeros((dec.size, len(syms)))
    n_el = elig.sum(axis=1)
    sym_rank = np.arange(len(syms))
    for i in range(dec.size):
        if n_el[i] < needed:
            continue
        cand = np.flatnonzero(elig[i])
        order = cand[np.lexsort((sym_rank[cand], -scores[dec[i], cand]))]
        longs = order[:top]
        shorts = order[-top:][::-1]  # worst-scored first, so rank weighting shorts it hardest

        def split(sel: np.ndarray) -> np.ndarray:
            return leg_weights(sel.size, weighting, None if sigma is None else 1.0 / sigma[i, sel])

        if allow_short:
            w[i, longs] = position_fraction / 2 * split(longs)
            w[i, shorts] = -position_fraction / 2 * split(shorts)
        else:
            w[i, longs] = position_fraction * split(longs)
    return RankingPlan(dec, w, n_el, needed, scores, elig, members is not None)


@dataclass
class RankingSimulation:
    sim: SimulationResult
    contributions: list[dict[str, Any]]
    rebalances: list[dict[str, Any]]
    unfilled_orders: int = 0
    delisting_conversions: int = 0
    notes: list[str] = field(default_factory=list)


def simulate_ranking(panel: Panel, pl: RankingPlan, costs: CostConfig, initial_capital: float,
                     periods_per_year: float, extra_delay: int = 0) -> RankingSimulation:
    cal, syms = panel.calendar, panel.symbols
    n, m = len(cal), len(syms)
    O, C = _matrix(panel, "open"), _matrix(panel, "close")
    V = _matrix(panel, "volume") if all("volume" in panel.bars[s] for s in syms) else None
    Cf = pd.DataFrame(C).ffill().to_numpy()
    first_idx, last_idx = _span_indices(panel)
    dl = np.array([panel.delisting.get(s, np.nan) for s in syms], dtype=float)
    slip, comm, fixed = costs.slippage_bps / 1e4, costs.commission_bps / 1e4, costs.fixed_per_trade

    exec_at: dict[int, int] = {}
    for i, d in enumerate(pl.decisions):
        t = int(d) + 1 + int(extra_delay)
        if t < n:
            exec_at[t] = i  # decision dates are distinct, so each fill bar has one decision

    cash = float(initial_capital)
    units = np.zeros(m)
    equity = np.empty(n)
    held = np.zeros(n)
    equity[0] = cash
    # per-symbol accumulators over the whole run
    s_gross, s_comm, s_slip = np.zeros(m), np.zeros(m), np.zeros(m)
    selected_count = np.zeros(m, dtype=int)
    bars_held = np.zeros(m, dtype=int)
    dl_pnl = np.zeros(m)
    # current episode per symbol
    ep: dict[int, dict[str, float]] = {}
    trades: list[dict[str, Any]] = []
    rebal: list[dict[str, Any]] = []
    tot_comm = tot_slip = notional = 0.0
    n_fills = zero_vol = unfilled = conversions = 0

    def close_episode(j: int, t: int) -> None:
        e = ep.pop(j)
        gross = e["gross"]
        net = gross - e["comm"] - e["slip"]
        trades.append({
            "trade_id": f"{syms[j]}-{int(e['n'])}", "symbol": syms[j], "entry_time": cal[int(e["t0"])], "exit_time": cal[t],
            "entry_price": e["inc_val"] / e["inc_q"], "exit_price": e["dec_val"] / e["dec_q"] if e["dec_q"] > 0 else float("nan"),
            "quantity": e["peak"], "direction": "long" if e["dir"] > 0 else "short", "gross_pnl": gross,
            "commission": e["comm"], "slippage": e["slip"], "net_pnl": net, "entry_notional": e["inc_val"],
            "bars_held": t - int(e["t0"]), "return_pct": net / e["inc_val"] if e["inc_val"] > 0 else float("nan"),
        })

    n_ep = np.zeros(m, dtype=int)

    def trade(j: int, t: int, qty: float, px_raw: float, fee_share: float, with_costs: bool = True) -> None:
        """Book a signed fill of symbol j at bar t into the symbol's current episode."""
        nonlocal cash, tot_comm, tot_slip, notional, n_fills, zero_vol
        side = 1.0 if qty > 0 else -1.0
        px = px_raw * (1.0 + side * slip) if with_costs else px_raw
        fee = (abs(qty) * px * comm + fixed * fee_share) if with_costs else 0.0
        sl = abs(qty) * px_raw * slip if with_costs else 0.0
        cash -= qty * px_raw + sl + fee
        if j not in ep:
            n_ep[j] += 1
            ep[j] = {"t0": t, "dir": side, "gross": 0.0, "comm": 0.0, "slip": 0.0, "inc_q": 0.0, "inc_val": 0.0,
                     "dec_q": 0.0, "dec_val": 0.0, "peak": 0.0, "n": float(n_ep[j])}
        e = ep[j]
        e["gross"] -= qty * px_raw
        e["comm"] += fee
        e["slip"] += sl
        if side == e["dir"]:
            e["inc_q"] += abs(qty)
            e["inc_val"] += abs(qty) * px
        else:
            e["dec_q"] += abs(qty)
            e["dec_val"] += abs(qty) * px
        s_gross[j] -= qty * px_raw
        s_comm[j] += fee
        s_slip[j] += sl
        if with_costs:
            tot_comm += fee
            tot_slip += sl
            notional += abs(qty) * px
            n_fills += 1
            if V is not None and V[t, j] == 0:
                zero_vol += 1

    alive = True
    for t in range(1, n):
        if not alive:
            equity[t] = equity[t - 1]
            held[t] = held[t - 1]
            continue
        # 1) positions in symbols whose data ended at t-1 become cash (no costs)
        gone = np.flatnonzero((units != 0.0) & (last_idx == t - 1))
        for jg in gone:
            j = int(jg)
            r = 0.0 if np.isnan(dl[j]) else float(dl[j])
            px = Cf[t - 1, j] * (1.0 + r)
            dl_pnl[j] += units[j] * Cf[t - 1, j] * r
            q = -units[j]
            trade(j, t, q, px, 0.0, with_costs=False)
            units[j] = 0.0
            close_episode(j, t)
            conversions += 1
        # 2) rebalance orders decided at the close of bar exec_at[t]'s decision date
        if t in exec_at:
            i = exec_at[t]
            w = pl.weights[i]
            mark = np.where(np.isfinite(O[t]), O[t], Cf[t - 1])
            mark = np.where(np.isfinite(mark), mark, 0.0)
            eq_open = cash + float(np.sum(units * mark))
            tradeable = np.isfinite(O[t]) & (t <= last_idx) & (t >= first_idx)
            want = np.zeros(m)
            if eq_open > 0:
                with np.errstate(invalid="ignore", divide="ignore"):
                    want = np.where(tradeable, w * eq_open / (O[t] * (1.0 + slip) * (1.0 + comm)), units)
            want = np.where(np.isfinite(want), want, units)
            missed = int(np.sum(~tradeable & (np.abs(w) > 0) & (units == 0.0))) + int(np.sum(~tradeable & (units != 0.0) & (w == 0.0)))
            unfilled += missed
            before_n, before_c = notional, tot_comm + tot_slip
            dust = 1e-9 * max(eq_open, 1.0)
            for jj in np.flatnonzero(tradeable):
                j = int(jj)
                q = want[j] - units[j]
                if abs(q) * O[t, j] <= dust:
                    continue
                if units[j] != 0.0 and np.sign(want[j]) != np.sign(units[j]):
                    # close the current episode first; one order, so the fixed fee is split by quantity
                    q_close = -units[j]
                    share = abs(q_close) / abs(q)
                    trade(j, t, q_close, O[t, j], share)
                    n_fills -= 1  # counted once below
                    units[j] = 0.0
                    close_episode(j, t)
                    q -= q_close
                    if abs(q) * O[t, j] <= dust:
                        n_fills += 1
                        continue
                    trade(j, t, q, O[t, j], 1.0 - share)
                else:
                    trade(j, t, q, O[t, j], 1.0)
                units[j] += q
                if abs(units[j]) * O[t, j] <= dust:
                    units[j] = 0.0
                if units[j] == 0.0 and j in ep:
                    close_episode(j, t)
                elif j in ep:
                    ep[j]["peak"] = max(ep[j]["peak"], abs(units[j]))
            selected_count[np.abs(w) > 0] += 1
            d = int(pl.decisions[i])
            rebal.append({
                "decision_date": str(cal[d]), "fill_date": str(cal[t]), "n_eligible": int(pl.n_eligible[i]),
                "invested": bool(np.any(w != 0)), "long": [syms[k] for k in np.flatnonzero(w > 0)], "short": [syms[k] for k in np.flatnonzero(w < 0)],
                "traded_share_of_equity": float((notional - before_n) / eq_open) if eq_open > 0 else None,
                "cost": float((tot_comm + tot_slip) - before_c), "missed_orders": missed,
            })
        val = np.where(np.isfinite(Cf[t]), Cf[t], 0.0)
        equity[t] = cash + float(np.sum(units * val))
        held[t] = float(np.sum(units != 0.0))
        bars_held += units != 0.0
        if equity[t] <= 0:
            alive = False  # account wiped out: stop trading, record the loss honestly

    eq = pd.Series(equity, index=cal, name="equity")
    rets = eq.pct_change().iloc[1:]
    rets = rets.where(np.isfinite(rets), -1.0)
    tdf = pd.DataFrame(trades)
    if len(tdf):
        tdf = tdf.sort_values("exit_time", kind="stable").reset_index(drop=True)
    years = max((cal[-1] - cal[0]).total_seconds() / (365.25 * 86400), 1e-9)
    avg_eq = float(np.mean(equity))
    last_val = np.where(np.isfinite(Cf[-1]), Cf[-1], 0.0)
    contrib = []
    for k, s in enumerate(syms):
        net = float(s_gross[k] - s_comm[k] - s_slip[k] + units[k] * last_val[k])
        n_after = int(n - 1 - last_idx[k])
        n_before = int(first_idx[k])
        contrib.append({
            "symbol": s, "first_bar": str(cal[first_idx[k]]), "last_bar": str(cal[last_idx[k]]), "bars": int(len(panel.bars[s])),
            "ends_early": _tail_gap(n_after, n), "starts_late": _tail_gap(n_before, n), "bars_after_end": n_after,
            "times_selected": int(selected_count[k]), "exposure": float(bars_held[k] / max(n - 1, 1)),
            "n_trades": int((tdf["symbol"] == s).sum()) if len(tdf) else 0, "net_pnl": net, "contribution": net / initial_capital,
            "delisting_return": None if np.isnan(dl[k]) else float(dl[k]), "delisting_pnl": float(dl_pnl[k]),
            "open_at_end": bool(units[k] != 0.0),
        })
    notes = [f"Ranking portfolio over {m} symbols: {len(rebal)} rebalances executed; orders fill at the open of the bar after each decision"
             + (f" plus {extra_delay} bar(s)" if extra_delay else "") + "."]
    open_syms = [c["symbol"] for c in contrib if c["open_at_end"]]
    if open_syms:
        notes.append(f"{len(open_syms)} position(s) are open at the end of the data; they are marked to market and excluded from closed-trade statistics.")
    if conversions:
        notes.append(f"{conversions} position(s) were held when their symbol's data ended and were converted to cash at the last close"
                     + (" adjusted by the supplied delisting return." if panel.delisting else " (no delisting returns supplied)."))
    if unfilled:
        notes.append(f"{unfilled} rebalance order(s) could not be filled because the symbol had no bar at the fill time.")
    short = pl.n_eligible < pl.needed
    warm = int(np.argmax(~short)) if (~short).any() else int(short.size)
    later = int(short[warm:].sum())
    if warm:
        notes.append(f"The first {warm} rebalance date(s) came before {pl.needed} symbols had a score (warm-up); the portfolio held cash.")
    if later:
        notes.append(f"{later} later rebalance date(s) had fewer than {pl.needed} eligible symbols; the portfolio held cash until the next one.")
    sim = SimulationResult(
        equity=eq, returns=rets, position=pd.Series(held, index=cal), trades=tdf, open_position=None,
        total_commission=tot_comm, total_slippage=tot_slip, exposure=float(np.mean(held[1:] > 0)),
        turnover_annual=(notional / 2.0 / avg_eq / years) if avg_eq > 0 else None, n_fills=n_fills,
        zero_volume_fills=zero_vol, notes=notes, traded_notional=notional,
    )
    return RankingSimulation(sim, contrib, rebal, unfilled, conversions, notes)


def score_ic(panel: Panel, pl: RankingPlan) -> dict[str, Any]:
    """Spearman rank correlation, across the eligible symbols on each decision date, between the
    score and the close-to-close return to the next decision date (delisting return applied when a
    symbol's data ends inside the period). Periods do not overlap, so the plain t-statistic is used."""
    cal = panel.calendar
    C = _matrix(panel, "close")
    Cf = pd.DataFrame(C).ffill().to_numpy()
    _, last_idx = _span_indices(panel)
    dl = np.array([panel.delisting.get(s, 0.0) for s in panel.symbols], dtype=float)
    ics: list[float] = []
    dates: list[str] = []
    for i in range(len(pl.decisions) - 1):
        d0, d1 = int(pl.decisions[i]), int(pl.decisions[i + 1])
        el = pl.eligible[i]
        if el.sum() < MIN_IC_ELIGIBLE:
            continue
        fwd = Cf[d1] / C[d0] - 1.0
        ended = last_idx < d1
        fwd = np.where(ended, (1.0 + fwd) * (1.0 + dl) - 1.0, fwd)
        x, y = pl.scores[d0, el], fwd[el]
        ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() < MIN_IC_ELIGIBLE:
            continue
        rx, ry = pd.Series(x[ok]).rank().to_numpy(), pd.Series(y[ok]).rank().to_numpy()
        if np.std(rx) == 0 or np.std(ry) == 0:
            continue
        ics.append(float(np.corrcoef(rx, ry)[0, 1]))
        dates.append(str(cal[d0]))
    if len(ics) < MIN_IC_PERIODS:
        return {"available": False, "n_periods": len(ics),
                "reason": f"Needs at least {MIN_IC_PERIODS} rebalance periods with {MIN_IC_ELIGIBLE} or more eligible symbols."}
    a = np.array(ics)
    sd = float(np.std(a, ddof=1))
    t = float(a.mean() / (sd / np.sqrt(a.size))) if sd > 0 else None
    return {"available": True, "n_periods": int(a.size), "mean_ic": float(a.mean()), "sd_ic": sd, "t_stat": t,
            "share_positive": float(np.mean(a > 0)), "series": [{"date": d, "ic": v} for d, v in zip(dates, ics)],
            "method": "Spearman rank IC of the score on each decision date vs the return to the next decision date; t = mean / (sd / sqrt(n))."}


def delisting_stress(panel: Panel, pl: RankingPlan, base: RankingSimulation, costs: CostConfig, initial_capital: float,
                     periods_per_year: float, years: float | None, risk_free_rate: float = 0.0) -> dict[str, Any]:
    """Re-run assuming each DELISTING_STRESS return for every symbol that ends early, has no
    supplied delisting return and is held when its data ends. Hypothetical by design."""
    affected = [c["symbol"] for c in base.contributions if c["ends_early"] and c["delisting_return"] is None and _ended_held(base, c)]
    if not affected:
        return {"available": False, "reason": "No symbol ends early while held with no supplied delisting return."}

    def row(sim: SimulationResult, r: float | None, src: str) -> dict[str, Any]:
        a = sim.returns.to_numpy()
        return {"assumed_return": r, "source": src, "total_return": ts.total_return(a), "cagr": ts.cagr(a, years) if years else None,
                "sharpe": ts.sharpe_ratio(a, periods_per_year, risk_free_rate), "max_drawdown": ts.max_drawdown(a)}

    rows = [row(base.sim, None, "as supplied (no delisting return for these symbols)")]
    for r, src in DELISTING_STRESS:
        p2 = dataclasses.replace(panel, delisting={**panel.delisting, **{s: r for s in affected}})
        rows.append(row(simulate_ranking(p2, pl, costs, initial_capital, periods_per_year).sim, r, src))
    return {"available": True, "affected_symbols": affected, "scenarios": rows,
            "note": "Published average delisting returns applied to positions held when these symbols stop trading. Not data from your file."}


def _ended_held(base: RankingSimulation, c: dict[str, Any]) -> bool:
    """Was the symbol held when its data ended (i.e. converted to cash by the end-of-data rule)?"""
    t = base.sim.trades
    if not len(t):
        return False
    rows = t[(t["symbol"] == c["symbol"]) & (pd.DatetimeIndex(t["exit_time"]) > pd.Timestamp(c["last_bar"]))]
    return bool(len(rows))
