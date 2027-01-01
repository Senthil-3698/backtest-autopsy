"""Side-by-side comparison of completed audits.

Pure function over stored result dicts: no metric is recomputed, every number is copied from
the audits being compared. The only transformation is rebasing each equity curve to 1.0 at
its first point so curves with different capital can share one axis. Notes explain when the
audits are not like-for-like (different data, workflow, configuration or engine version).
"""

from __future__ import annotations

from typing import Any

from autopsy_engine.schemas import DIMENSION_LABELS, Dimension

METRICS: list[tuple[str, str, str]] = [
    # key, label, format hint for the client (pct | num | bps)
    ("total_return", "Total return", "pct"),
    ("cagr", "CAGR", "pct"),
    ("annualized_volatility", "Annualised volatility", "pct"),
    ("sharpe", "Sharpe ratio", "num"),
    ("sortino", "Sortino ratio", "num"),
    ("max_drawdown", "Maximum drawdown", "pct"),
    ("calmar", "Calmar ratio", "num"),
    ("psr", "Probabilistic Sharpe (SR* = 0)", "num"),
    ("dsr", "Deflated Sharpe Ratio", "num"),
    ("pbo", "PBO (CSCV)", "pct"),
    ("break_even_bps", "Break-even extra cost (bps/side)", "bps"),
    ("observations", "Return observations", "int"),
]


def _metrics(r: dict[str, Any]) -> dict[str, Any]:
    tsb = ((r.get("performance") or {}).get("timeseries")) or {}
    ov = r.get("overfitting") or {}
    costs = r.get("costs") or {}
    out = {k: tsb.get(k) for k in ("total_return", "cagr", "annualized_volatility", "sharpe", "sortino", "max_drawdown", "calmar", "observations")}
    out["psr"] = ov.get("psr")
    out["dsr"] = (ov.get("dsr") or {}).get("dsr")
    out["pbo"] = (ov.get("pbo") or {}).get("pbo")
    out["break_even_bps"] = costs.get("break_even_extra_bps_per_side") if costs.get("available") else None
    return out


def _growth(r: dict[str, Any]) -> list[dict[str, Any]]:
    eq = ((r.get("charts") or {}).get("equity")) or []
    base = next((p["v"] for p in eq if p.get("v")), None)
    if not base:
        return []
    return [{"t": p["t"], "v": p["v"] / base if p.get("v") is not None else None} for p in eq]


def compare(items: list[tuple[Any, dict[str, Any]]]) -> dict[str, Any]:
    """``items``: (Analysis row, result dict) pairs, in the order requested."""
    analyses, checks, notes = [], {}, []
    for a, r in items:
        meta, sc = r.get("meta") or {}, r.get("scores") or {}
        analyses.append({
            "id": a.id, "name": a.name, "workflow": a.workflow, "created_at": a.created_at.isoformat() if a.created_at else None,
            "synthetic": bool(meta.get("synthetic")),
            "outcome_label": sc.get("outcome_label"), "outcome_reason": sc.get("outcome_reason"),
            "composite": sc.get("composite"), "coverage": sc.get("coverage"),
            "dimensions": {d["dimension"]: d.get("score") for d in sc.get("dimensions", [])},
            "metrics": _metrics(r),
            "dataset_sha256": meta.get("dataset_fingerprint_sha256"), "config_hash": meta.get("config_hash_sha256"),
            "engine_version": meta.get("engine_version"), "seed": (meta.get("config") or {}).get("seed"),
            "verification_level": meta.get("verification_level"),
            "growth": _growth(r),
        })
        for f in r.get("findings", []):
            c = checks.setdefault(f["check_id"], {"check_id": f["check_id"], "title": f["title"], "dimension": f.get("dimension"), "severity": {}})
            c["severity"][a.id] = f["severity"]
    for c in checks.values():
        for x in analyses:
            c["severity"].setdefault(x["id"], None)  # check not run for that workflow
    order = [d.value for d in Dimension]
    rows = sorted(checks.values(), key=lambda c: (order.index(c["dimension"]) if c["dimension"] in order else 99, c["title"]))
    hashes = {x["dataset_sha256"] for x in analyses}
    if len(hashes) == 1 and None not in hashes:
        if len({x["config_hash"] for x in analyses}) == 1:
            notes.append("Same data and identical configuration: the audits should match exactly; any difference indicates a change in engine version.")
        else:
            notes.append("Same dataset with different configurations: differences come from the assumptions you changed.")
    else:
        notes.append("The audits use different datasets, so they compare different strategies or periods, not the same evidence under different assumptions.")
    if len({x["workflow"] for x in analyses}) > 1:
        notes.append("The audits use different workflows. Some checks only exist in one workflow and appear as 'not run' for the other; outcome labels remain comparable as evidence ratings.")
    if len({x["engine_version"] for x in analyses}) > 1:
        notes.append("The audits were produced by different engine versions.")
    shaky = [x["name"] for x, (_, r) in zip(analyses, items) if ((r.get("performance") or {}).get("annualisation") or {}).get("stable") is False]
    if shaky:
        notes.append(f"CAGR, volatility, Sharpe, Sortino and Calmar are unstable for {', '.join(shaky)}: the record is too short to annualise.")
    thin = [x["name"] for x, (_, r) in zip(analyses, items) if ((r.get("scores") or {}).get("evidence") or {}).get("headline")]
    if thin:
        notes.append(f"Insufficient evidence to qualify {', '.join(thin)}: do not rank on the composite score.")
    if any(x["synthetic"] for x in analyses):
        notes.append("At least one audit uses SYNTHETIC sample data.")
    return {
        "analyses": analyses,
        "metrics": [{"key": k, "label": lab, "format": fmt} for k, lab, fmt in METRICS],
        "dimensions": [{"key": d.value, "label": DIMENSION_LABELS[d]} for d in Dimension],
        "checks": rows,
        "notes": notes,
        "growth_basis": "Each equity curve divided by its first value (growth of 1). For trade audits the curve is realised P&L on exit dates.",
    }
