"""Equal-capital multi-asset portfolios built from independent per-symbol sleeves.

Construction (documented in TECHNICAL_METHODOLOGY.md, section 12):

- Every usable symbol receives ``initial_capital / N`` at the start of the panel.
- Each sleeve runs the same strategy on its own bars with the single-instrument simulator
  (signal at the close of bar t, fill at the open of bar t+1, costs per fill). Signals use only
  that symbol's own history, so no information crosses between symbols.
- Sleeves are never rebalanced and do not share cash.
- The portfolio calendar is the union of all symbols' timestamps. Before a symbol's first bar its
  sleeve is cash; on calendar dates the symbol did not trade, the sleeve keeps its last mark;
  after the symbol's last bar the sleeve value is frozen at the last mark. A position still open
  when a symbol's data ends is therefore valued at its last close with no exit cost and no
  delisting return. This is disclosed in every portfolio report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from autopsy_engine.metrics import timeseries as ts
from autopsy_engine.schemas import CostConfig
from autopsy_engine.strategies.simulator import SimulationResult, simulate

MIN_SLEEVE_BARS = 20  # a symbol with fewer usable bars cannot carry a sleeve


@dataclass
class Panel:
    symbols: list[str]
    bars: dict[str, pd.DataFrame]
    calendar: pd.DatetimeIndex
    excluded: dict[str, str] = field(default_factory=dict)


def split_panel(bars: pd.DataFrame) -> Panel:
    """Split a validated multi-symbol OHLCV frame (timestamp index, ``symbol`` column)."""
    out: dict[str, pd.DataFrame] = {}
    excluded: dict[str, str] = {}
    for sym, g in bars.groupby("symbol", sort=True):
        g = g.sort_index()
        if len(g) < MIN_SLEEVE_BARS:
            excluded[str(sym)] = f"only {len(g)} usable bars (at least {MIN_SLEEVE_BARS} needed)"
            continue
        out[str(sym)] = g
    if len(out) < 2:
        raise ValueError("a portfolio audit needs at least two symbols with "
                         f"{MIN_SLEEVE_BARS} or more usable bars each")
    cal = pd.DatetimeIndex(sorted(set().union(*(g.index for g in out.values()))))
    return Panel(sorted(out), out, cal, excluded)


def sleeve_on_calendar(equity: pd.Series, calendar: pd.DatetimeIndex, capital: float) -> np.ndarray:
    """Sleeve value on the portfolio calendar: cash before the first bar, last mark otherwise."""
    return np.asarray(equity.reindex(calendar).ffill().fillna(capital), dtype=float)


def _tail_gap(n_after: int, n_cal: int) -> bool:
    """A symbol "ends early" when at least max(5, 1%) of calendar bars come after its last bar."""
    return n_after >= max(5, int(np.ceil(0.01 * n_cal)))


@dataclass
class PortfolioSimulation:
    sim: SimulationResult  # aggregated, same interface as a single-instrument simulation
    sleeves: list[dict[str, Any]]


def simulate_portfolio(panel: Panel, targets: dict[str, np.ndarray], costs: CostConfig, initial_capital: float,
                       position_fraction: float, periods_per_year: float) -> PortfolioSimulation:
    cal = panel.calendar
    n_sym = len(panel.symbols)
    cap = initial_capital / n_sym
    total = np.zeros(len(cal))
    held = np.zeros(len(cal))
    trades: list[pd.DataFrame] = []
    sleeves: list[dict[str, Any]] = []
    tot_comm = tot_slip = notional = 0.0
    n_fills = zero_vol = 0
    open_list: list[str] = []
    for sym in panel.symbols:
        b = panel.bars[sym]
        s = simulate(b, targets[sym], costs, cap, position_fraction, periods_per_year)
        total += sleeve_on_calendar(s.equity, cal, cap)
        held += (s.position.reindex(cal).ffill().fillna(0.0).to_numpy() != 0.0) & (cal <= b.index[-1])
        if len(s.trades):
            t = s.trades.copy()
            t["trade_id"] = sym + "-" + t["trade_id"].astype(str)
            t["symbol"] = sym
            trades.append(t)
        tot_comm += s.total_commission
        tot_slip += s.total_slippage
        notional += s.traded_notional
        n_fills += s.n_fills
        zero_vol += s.zero_volume_fills
        if s.open_position:
            open_list.append(sym)
        a = s.returns.to_numpy()
        n_after = int((cal > b.index[-1]).sum())
        n_before = int((cal < b.index[0]).sum())
        sleeves.append({
            "symbol": sym, "first_bar": str(b.index[0]), "last_bar": str(b.index[-1]), "bars": int(len(b)),
            "ends_early": _tail_gap(n_after, len(cal)), "starts_late": _tail_gap(n_before, len(cal)),
            "bars_after_end": n_after, "n_trades": int(len(s.trades)), "net_pnl": float(s.equity.iloc[-1] - cap),
            "contribution": float((s.equity.iloc[-1] - cap) / initial_capital), "total_return": ts.total_return(a),
            "sharpe": ts.sharpe_ratio(a, periods_per_year), "max_drawdown": ts.max_drawdown(a),
            "exposure": s.exposure, "open_at_end": s.open_position is not None,
        })
    eq = pd.Series(total, index=cal, name="equity")
    rets = eq.pct_change().iloc[1:]
    tdf = pd.concat(trades, ignore_index=True).sort_values("exit_time", kind="stable").reset_index(drop=True) if trades else pd.DataFrame()
    years = max((cal[-1] - cal[0]).total_seconds() / (365.25 * 86400), 1e-9)
    avg_eq = float(np.mean(total))
    notes = [f"Equal-capital portfolio of {n_sym} sleeves ({cap:,.2f} each); sleeves are not rebalanced."]
    if open_list:
        notes.append(f"{len(open_list)} sleeve(s) hold a position at the end of their data ({', '.join(open_list[:10])}{'…' if len(open_list) > 10 else ''}); "
                     "these are marked to market and excluded from closed-trade statistics.")
    early = [x["symbol"] for x in sleeves if x["ends_early"]]
    if early:
        notes.append(f"{len(early)} symbol(s) stop trading before the end of the sample ({', '.join(early[:10])}); their sleeves are frozen at the last close, "
                     "with no exit cost and no delisting return.")
    if panel.excluded:
        notes.append(f"{len(panel.excluded)} symbol(s) excluded for too little history: " + "; ".join(f"{k}: {v}" for k, v in list(panel.excluded.items())[:10]) + ".")
    agg = SimulationResult(
        equity=eq, returns=rets, position=pd.Series(held, index=cal), trades=tdf, open_position=None,
        total_commission=tot_comm, total_slippage=tot_slip, exposure=float(np.mean(held[1:] / n_sym)),
        turnover_annual=(notional / 2.0 / avg_eq / years) if avg_eq > 0 else None, n_fills=n_fills,
        zero_volume_fills=zero_vol, notes=notes, traded_notional=notional,
    )
    return PortfolioSimulation(agg, sleeves)


def buy_and_hold(panel: Panel, initial_capital: float) -> pd.Series:
    """Equal-capital buy-and-hold of the same symbols, same sleeve conventions, no costs."""
    cap = initial_capital / len(panel.symbols)
    total = np.zeros(len(panel.calendar))
    for sym in panel.symbols:
        c = panel.bars[sym]["close"]
        total += sleeve_on_calendar(cap * c / c.iloc[0], panel.calendar, cap)
    return pd.Series(total, index=panel.calendar, name="buy_and_hold")
