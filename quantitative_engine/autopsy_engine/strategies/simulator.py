"""Bar-by-bar execution simulator with explicit timing and costs.

Timing model (documented in TECHNICAL_METHODOLOGY.md):
- target[t] is decided at the close of bar t;
- the position change is executed at the OPEN of bar t+1;
- equity is marked to market at each bar's close.

Costs per fill: slippage moves the fill price against the trader by ``slippage_bps`` of the
open; commission is ``commission_bps`` of fill notional plus ``fixed_per_trade``.

Sizing: on each new position, units = position_fraction x equity-at-open / fill price
(fractional units). Positions are not rebalanced while held.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from autopsy_engine.schemas import CostConfig


@dataclass
class SimulationResult:
    equity: pd.Series  # at each bar close, first value = initial capital at first bar close
    returns: pd.Series  # close-to-close equity returns, length n-1
    position: pd.Series  # units held at each bar close
    trades: pd.DataFrame  # closed trades in canonical trade schema
    open_position: dict[str, float | str] | None
    total_commission: float
    total_slippage: float
    exposure: float
    turnover_annual: float | None
    n_fills: int
    zero_volume_fills: int
    notes: list[str] = field(default_factory=list)
    traded_notional: float = 0.0


def simulate(
    bars: pd.DataFrame,
    target: np.ndarray,
    costs: CostConfig,
    initial_capital: float = 100_000.0,
    position_fraction: float = 1.0,
    periods_per_year: float = 252.0,
) -> SimulationResult:
    n = len(bars)
    if n < 2:
        raise ValueError("need at least two bars to simulate")
    if target.shape[0] != n:
        raise ValueError("target length must equal number of bars")
    o = bars["open"].to_numpy(float)
    c = bars["close"].to_numpy(float)
    vol = bars["volume"].to_numpy(float) if "volume" in bars else None
    idx = bars.index
    slip = costs.slippage_bps / 1e4
    comm = costs.commission_bps / 1e4
    fixed = costs.fixed_per_trade

    cash = float(initial_capital)
    units = 0.0
    direction = 0.0
    equity = np.empty(n)
    pos = np.empty(n)
    equity[0] = cash
    pos[0] = 0.0
    trades: list[dict[str, object]] = []
    entry: dict[str, float | int] = {}
    tot_comm = tot_slip = traded_notional = 0.0
    n_fills = zero_vol = 0

    def fill(t: int, qty: float) -> None:
        """Execute signed quantity at bar t open; update cash and costs."""
        nonlocal cash, tot_comm, tot_slip, traded_notional, n_fills, zero_vol
        side = 1.0 if qty > 0 else -1.0
        px = o[t] * (1.0 + side * slip)
        notional = abs(qty) * px
        fee = notional * comm + fixed
        cash -= qty * px + fee
        tot_comm += fee
        tot_slip += abs(qty) * o[t] * slip
        traded_notional += notional
        n_fills += 1
        if vol is not None and vol[t] == 0:
            zero_vol += 1

    for t in range(1, n):
        want = float(np.sign(target[t - 1])) if np.isfinite(target[t - 1]) else 0.0
        if want != direction:
            if direction != 0.0:
                q = units
                fill(t, -q)
                ep, xp = float(entry["open"]), o[t]
                gross = (xp - ep) * abs(q) * direction
                ec = float(entry["comm"]) + abs(q) * xp * (1 + -direction * slip) * comm + fixed
                es = abs(q) * (ep + xp) * slip
                trades.append({
                    "trade_id": str(len(trades) + 1),
                    "symbol": "SIM",
                    "entry_time": idx[int(entry["t"])],
                    "exit_time": idx[t],
                    "entry_price": float(entry["fill"]),
                    "exit_price": xp * (1.0 - direction * slip),
                    "quantity": abs(q),
                    "direction": "long" if direction > 0 else "short",
                    "gross_pnl": gross,
                    "commission": ec,
                    "slippage": es,
                    "net_pnl": gross - ec - es,
                    "entry_notional": abs(q) * float(entry["fill"]),
                    "bars_held": t - int(entry["t"]),
                })
                units = 0.0
                direction = 0.0
            if want != 0.0:
                eq_open = cash + units * o[t]
                px = o[t] * (1.0 + want * slip)
                if eq_open > 0:
                    q = want * position_fraction * eq_open / (px * (1.0 + comm))
                    fill(t, q)
                    units = q
                    direction = want
                    entry = {"t": t, "open": o[t], "fill": px, "comm": abs(q) * px * comm + fixed}
        equity[t] = cash + units * c[t]
        pos[t] = units
        if equity[t] <= 0:
            # Account wiped out: stop trading, record the loss honestly.
            equity[t:] = equity[t]
            pos[t:] = units
            break

    eq = pd.Series(equity, index=idx, name="equity")
    rets = eq.pct_change().iloc[1:]
    rets = rets.where(np.isfinite(rets), -1.0)
    tdf = pd.DataFrame(trades)
    if len(tdf):
        tdf["return_pct"] = tdf["net_pnl"] / tdf["entry_notional"]
    open_pos = None
    if direction != 0.0:
        open_pos = {
            "direction": "long" if direction > 0 else "short",
            "entry_time": str(idx[int(entry["t"])]),
            "entry_price": float(entry["fill"]),
            "quantity": abs(units),
            "unrealized_pnl": float((c[-1] - float(entry["open"])) * abs(units) * direction),
        }
    years = max((idx[-1] - idx[0]).total_seconds() / (365.25 * 86400), 1e-9) if isinstance(idx, pd.DatetimeIndex) else n / periods_per_year
    avg_eq = float(np.mean(equity))
    turnover = traded_notional / 2.0 / avg_eq / years if avg_eq > 0 else None
    notes = []
    if open_pos:
        notes.append("A position is open at the end of the data; it is marked to market in equity but excluded from closed-trade statistics.")
    return SimulationResult(
        equity=eq,
        returns=rets,
        position=pd.Series(pos, index=idx),
        trades=tdf,
        open_position=open_pos,
        total_commission=tot_comm,
        total_slippage=tot_slip,
        exposure=float(np.mean(pos[1:] != 0.0)),
        turnover_annual=turnover,
        n_fills=n_fills,
        zero_volume_fills=zero_vol,
        notes=notes,
        traded_notional=traded_notional,
    )
