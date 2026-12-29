"""Simulation: what does a trade audit say about robots that have no skill at all?

All data is simulated. Prices are a driftless random walk, so no strategy has an edge before costs.
Three robots trade it for two "test" years: fixed-size coin flips (the control), a grid that keeps
buying as price falls with no stop, and a martingale that doubles its stake after a loss. Each
test history that survived is audited from its MetaTrader-style deal list, and the same
robot is then run on for two more years to see whether it goes bust.

Usage: PYTHONPATH=quantitative_engine python scripts/hidden_loss_simulation.py [runs] [out.json]
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from autopsy_engine.autopsy import run_pipeline

HOURS=24*5; CAP=10_000.0; SPREAD=0.0001
def prices(seed, years):
    rng=np.random.default_rng(seed); n=int(years*52*HOURS)
    return 1.10*np.exp(np.cumsum(rng.normal(0,0.005/np.sqrt(24),n)))
def times(n):
    t=pd.date_range("2022-01-03",periods=int(n*7/5)+200,freq="h"); return t[t.day_of_week<5][:n]

def martingale(p):
    """coin-flip direction, 30-pip target = 30-pip stop, stake doubles after each loss"""
    rng=np.random.default_rng(int(p[0]*1e9)%2**32); eq=CAP; lot=0.02; out=[]; i=0; bust=None; low=0.0; peak=CAP
    while i<len(p)-1:
        side=1 if rng.random()<.5 else -1; e=p[i]; j=i+1
        while j<len(p)-1 and abs(p[j]-e)<0.0030: j+=1
        pnl=(side*(p[j]-e)-SPREAD)*1e5*lot
        out.append((i,j,side,lot,e,p[j],pnl)); eq+=pnl; peak=max(peak,eq); low=min(low,eq/peak-1)
        if eq<=0: bust=j; break
        lot=0.02 if pnl>0 else round(lot*2,2)
        i=j+1
    return out,bust,low
def grid(p):
    """buys 0.01 lots, buys the same size again every 25 pips lower (the 1.5x step rounds back to 0.01), closes the basket 10 pips above average; no stop"""
    eq=CAP; out=[]; pos=[]; bust=None; low=0.0; peak=CAP
    for i in range(len(p)):
        if not pos: pos=[(i,p[i],0.01)]; continue
        L=sum(l for *_,l in pos); avg=sum(q*l for _,q,l in pos)/L
        fl=sum((p[i]-q-SPREAD)*1e5*l for _,q,l in pos)
        peak=max(peak,eq); low=min(low,(eq+fl)/peak-1)
        if eq+fl<=0: 
            for k,q,l in pos: out.append((k,i,1,l,q,p[i],(p[i]-q-SPREAD)*1e5*l))
            bust=i; pos=[]; break
        if p[i]>=avg+0.0010+SPREAD:
            for k,q,l in pos:
                pnl=(p[i]-q-SPREAD)*1e5*l; out.append((k,i,1,l,q,p[i],pnl)); eq+=pnl
            pos=[]
        elif p[i]<=pos[-1][1]-0.0025: pos.append((i,p[i],round(pos[-1][2]*1.5,2)))
    for k,q,l in pos:
        if k<len(p)-1: out.append((k,len(p)-1,1,l,q,p[-1],(p[-1]-q-SPREAD)*1e5*l))
    return out,bust,low
def plain(p):
    rng=np.random.default_rng(int(p[0]*1e9)%2**32); out=[]; i=0; eq=CAP; peak=CAP; low=0
    while i<len(p)-1:
        side=1 if rng.random()<.5 else -1; e=p[i]; j=i+1
        while j<len(p)-1 and abs(p[j]-e)<0.0030: j+=1
        pnl=(side*(p[j]-e)-SPREAD)*1e5*0.3; out.append((i,j,side,0.3,e,p[j],pnl)); eq+=pnl; i=j+1
    return out,None,0
def mt5_csv(tr,t):
    H="Time,Deal,Symbol,Type,Direction,Volume,Price,Order,Commission,Swap,Profit,Balance,Comment"
    ev=[]
    for i,j,s,l,e,x,pnl in tr:
        ev.append((i,0,"buy" if s>0 else "sell","in",l,e,0.0)); ev.append((j,1,"sell" if s>0 else "buy","out",l,x,pnl))
    ev.sort(key=lambda r:(r[0],-r[1])); bal=CAP; rows=[H]
    for d,(i,_,ty,io_,l,pr,pnl) in enumerate(ev,2):
        c=-3.5*l; bal+=pnl+c; rows.append(f"{t[i]:%Y.%m.%d %H:%M:%S},{d},EURUSD,{ty},{io_},{l:.2f},{pr:.5f},{d},{c:.2f},0.00,{pnl:.2f},{bal:.2f},")
    return "\n".join(rows).encode()
def one(job):
    kind, seed = job
    years = 2
    p = prices(seed, 2 * years)
    n = years * 52 * HOURS
    robot = {"martingale": martingale, "grid": grid, "plain": plain}[kind]
    trades, bust, _ = robot(p[:n])
    total = sum(x[-1] for x in trades)
    row = {"kind": kind, "seed": seed, "survived": bust is None, "profitable": bust is None and total > 0}
    if not row["survived"]:
        return row
    row["later_bust"] = robot(p)[1] is not None
    out = run_pipeline(mt5_csv(trades, times(n + 5)), None, None, {"initial_capital": CAP, "n_simulations": 200})
    score = out.get("score") or out.get("scoring") or out.get("scores")
    row.update(label=score["outcome_label"], composite=score["composite"], profit=total / CAP,
               closed_drawdown=out["performance"]["timeseries"]["max_drawdown"])
    row["serious"] = [f["check_id"] for f in out["findings"] if str(f["severity"]).lower() in ("high", "critical")]
    return row


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    jobs = [(kind, seed) for kind in ("plain", "grid", "martingale") for seed in range(runs)]
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(one, jobs))
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w") as fh:
            json.dump(rows, fh, default=str)
    table = pd.DataFrame(rows)
    for kind, group in table.groupby("kind", sort=False):
        print(f"\n{kind}: {len(group)} runs, {int(group.survived.sum())} survived the test")
        survivors = group[group.survived]
        for name, audited in (("all survivors", survivors), ("profitable only", survivors[survivors.profitable.astype(bool)])):
            serious = pd.Series([c for checks in audited.serious for c in checks], dtype=object).value_counts().to_dict()
            print(f"  {name}: {len(audited)} audited, {int(audited.later_bust.astype(bool).sum())} bust in the next two years, "
                  f"median score {audited.composite.median():.0f}, median closed-trade drawdown {audited.closed_drawdown.median():.1%}")
            print(f"    outcomes: {audited.label.value_counts().to_dict()}")
            print(f"    High or Critical checks: {serious}")


if __name__ == "__main__":
    main()
