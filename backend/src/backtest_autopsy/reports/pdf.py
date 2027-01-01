"""Strategy Integrity Report (PDF) rendered with ReportLab; charts drawn with Matplotlib.

The PDF is built only from the analysis result document, so it reproduces exactly what the
dashboard shows. Every chart has labelled axes and units.
"""

from __future__ import annotations

import io
import math
from datetime import datetime
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle  # noqa: E402

INK = colors.HexColor("#0f172a")
MUTED = colors.HexColor("#475569")
LINE = colors.HexColor("#cbd5e1")
ACCENT = colors.HexColor("#0e7490")
SEV_COLORS = {
    "critical": colors.HexColor("#b91c1c"), "high": colors.HexColor("#c2410c"), "moderate": colors.HexColor("#a16207"),
    "low": colors.HexColor("#4d7c0f"), "none_detected": colors.HexColor("#15803d"), "unable_to_assess": colors.HexColor("#64748b"),
}
SEV_LABEL = {"critical": "Critical", "high": "High", "moderate": "Moderate", "low": "Low", "none_detected": "No issue detected", "unable_to_assess": "Unable to assess"}
SEV_ORDER = ["critical", "high", "moderate", "low", "none_detected", "unable_to_assess"]

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=15, textColor=INK, spaceBefore=6, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, textColor=ACCENT, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("b", parent=ss["BodyText"], fontName="Helvetica", fontSize=8.8, leading=11.5, textColor=INK, alignment=TA_LEFT)
SMALL = ParagraphStyle("s", parent=BODY, fontSize=7.5, leading=9.5, textColor=MUTED)
CELL = ParagraphStyle("c", parent=BODY, fontSize=7.8, leading=9.6)


def _esc(x: Any) -> str:
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pct(x: Any, d: int = 2) -> str:
    """Percentage with ``d`` decimals; a non-zero value that would print as zero keeps two significant digits."""
    if x is None:
        return "n/a"
    s = f"{x * 100:.{d}f}"
    if float(s) == 0:
        s = f"{0:.{d}f}" if x == 0 else f"{x * 100:.{min(d + 6, 1 - math.floor(math.log10(abs(x * 100))))}f}"
    return s + "%"


def num(x: Any, d: int = 2) -> str:
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        return f"{x:,.{d}f}"
    return _esc(x)


def _table(rows: list[list[Any]], widths: list[float] | None = None, header: bool = True) -> Table:
    data = [[Paragraph(_esc(c) if not isinstance(c, Paragraph) else "", CELL) if not isinstance(c, Paragraph) else c for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.25, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0"))]
    t.setStyle(TableStyle(style))
    return t


def _kv(pairs: list[tuple[str, str]], cols: int = 2) -> Table:
    rows, cur = [], []
    for k, v in pairs:
        cur += [Paragraph(f"<font color='#475569'>{_esc(k)}</font>", CELL), Paragraph(f"<b>{_esc(v)}</b>", CELL)]
        if len(cur) == 2 * cols:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur + [""] * (2 * cols - len(cur)))
    w = 180 * mm / (2 * cols)
    t = Table(rows, colWidths=[w * 1.15, w * 0.85] * cols)
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.25, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


def _fig_to_img(fig, width_mm: float = 175, height_mm: float = 62) -> Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=width_mm * mm, height=height_mm * mm)


def _style_ax(ax, title: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(title, fontsize=9, loc="left", color="#0f172a")
    ax.set_xlabel(xlabel, fontsize=7.5, color="#475569")
    ax.set_ylabel(ylabel, fontsize=7.5, color="#475569")
    ax.tick_params(labelsize=7, colors="#475569")
    ax.grid(alpha=0.25, linewidth=0.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def _ts(points: list[dict[str, Any]]) -> tuple[list[datetime], list[float]]:
    xs, ys = [], []
    for p in points:
        if p.get("v") is None:
            continue
        xs.append(datetime.fromisoformat(p["t"]))
        ys.append(p["v"])
    return xs, ys


def _line_chart(series: list[tuple[str, list[dict[str, Any]], str]], title: str, ylabel: str, percent: bool = False, fill: bool = False) -> Image | None:
    if not any(s[1] for s in series):
        return None
    fig, ax = plt.subplots(figsize=(7.2, 2.5))
    for label, pts, color in series:
        x, y = _ts(pts)
        if percent:
            y = [v * 100 for v in y]
        ax.plot(x, y, label=label, color=color, linewidth=1.1)
        if fill:
            ax.fill_between(x, y, 0, color=color, alpha=0.18)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    _style_ax(ax, title, "Date", ylabel)
    if len(series) > 1:
        ax.legend(fontsize=7, frameon=False)
    return _fig_to_img(fig)


def _bar_hist(h: dict[str, list[float]], title: str, xlabel: str, scale: float = 100.0) -> Image | None:
    if not h or not h.get("counts"):
        return None
    e, c = h["edges"], h["counts"]
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    mids = [(e[i] + e[i + 1]) / 2 * scale for i in range(len(c))]
    w = (e[1] - e[0]) * scale * 0.95
    ax.bar(mids, c, width=w, color="#257de0")
    ax.axvline(0, color="#0f172a", linewidth=0.6)
    _style_ax(ax, title, xlabel, "Frequency (count)")
    return _fig_to_img(fig, height_mm=55)


def _cost_chart(curve: list[dict[str, Any]], be: float | None) -> Image | None:
    pts = [c for c in curve if c.get("bps") is not None]
    if not pts:
        return None
    fig, ax = plt.subplots(figsize=(7.2, 2.4))
    x = [c["bps"] for c in pts]
    ax.plot(x, [c.get("net_profit") or 0 for c in pts], marker="o", markersize=3, color="#257de0", linewidth=1.2, label="Net profit")
    ax.axhline(0, color="#b91c1c", linewidth=0.7)
    if be is not None and be > 0:
        ax.axvline(be, color="#c2410c", linestyle="--", linewidth=0.8, label=f"Break-even ≈ {be:.1f} bps")
        ax.legend(fontsize=7, frameon=False)
    _style_ax(ax, "Net profit vs additional cost per side", "Additional cost per side (basis points)", "Net profit (currency)")
    return _fig_to_img(fig)


def _heatmap(hm: dict[str, Any]) -> Image | None:
    cells = hm.get("cells") or []
    if not cells or hm.get("y") is None:
        return None
    xs = sorted({c["x"] for c in cells})
    ys = sorted({c["y"] for c in cells})
    import numpy as np

    z = np.full((len(ys), len(xs)), np.nan)
    for c in cells:
        if c["sharpe"] is not None:
            z[ys.index(c["y"]), xs.index(c["x"])] = c["sharpe"]
    fig, ax = plt.subplots(figsize=(5.2, 2.9))
    lim = np.nanmax(np.abs(z)) if np.isfinite(z).any() else 1
    im = ax.imshow(z, cmap="RdBu", vmin=-lim, vmax=lim, aspect="auto", origin="lower")
    ax.set_xticks(range(len(xs)), [f"{v:g}" for v in xs])
    ax.set_yticks(range(len(ys)), [f"{v:g}" for v in ys])
    for i in range(len(ys)):
        for j in range(len(xs)):
            if np.isfinite(z[i, j]):
                ax.text(j, i, f"{z[i, j]:.2f}", ha="center", va="center", fontsize=6.5, color="white" if abs(z[i, j]) > 0.6 * lim else "#0f172a")
    ch = hm.get("chosen") or {}
    if ch.get(hm["x"]) in xs and ch.get(hm["y"]) in ys:
        from matplotlib.patches import Rectangle

        ax.add_patch(Rectangle((xs.index(ch[hm["x"]]) - 0.5, ys.index(ch[hm["y"]]) - 0.5), 1, 1, fill=False, edgecolor="#0f172a", linewidth=1.6))
    _style_ax(ax, "Annualised Sharpe across parameter grid", f"Parameter: {hm['x']}", f"Parameter: {hm['y']}")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax)
    cb.ax.tick_params(labelsize=6.5)
    cb.set_label("Sharpe", fontsize=7)
    return _fig_to_img(fig, 130, 72)


def _wf_chart(wf: list[dict[str, Any]]) -> Image | None:
    if not wf:
        return None
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    x = [f["fold"] for f in wf]
    ax.bar([i - 0.2 for i in x], [f["is_sharpe"] for f in wf], width=0.4, color="#94a3b8", label="In-sample (selected)")
    ax.bar([i + 0.2 for i in x], [f["oos_sharpe"] for f in wf], width=0.4, color="#257de0", label="Out-of-sample")
    ax.axhline(0, color="#0f172a", linewidth=0.6)
    ax.legend(fontsize=7, frameon=False)
    _style_ax(ax, "Walk-forward: in-sample vs out-of-sample Sharpe", "Fold", "Annualised Sharpe")
    return _fig_to_img(fig, height_mm=55)


BASIS_LABEL = {"published": "published", "informed": "informed by published evidence", "judgement": "documented judgement"}


def _short_citation(c: str) -> str:
    """'Bailey, D. H. & López de Prado, M. (2014). Title...' -> 'Bailey, D. H. & López de Prado, M. (2014)'."""
    i = c.find(")")
    return c[: i + 1] if i > 0 else c


def _scope(f: dict[str, Any]) -> str:
    """Narrows a clean label when the check saw only part of what it asks about."""
    return f" {_esc(f['scope'])}" if f.get("scope") and f["severity"] == "none_detected" else ""


def _finding_block(f: dict[str, Any]) -> KeepTogether:
    c = SEV_COLORS.get(f["severity"], MUTED)
    head = Paragraph(f"<font color='{c.hexval()}'><b>[{SEV_LABEL.get(f['severity'], f['severity'])}{_scope(f)}]</b></font> <b>{_esc(f['title'])}</b> <font color='#64748b'>· {_esc(f['category'])}</font>", BODY)
    parts = [head, Paragraph(f"<b>Plain English.</b> {_esc(f['plain_english'])}", BODY), Paragraph(f"<b>Technical.</b> {_esc(f['technical'])}", BODY)]
    if f.get("significance"):
        parts.append(Paragraph(f"<b>Why it matters.</b> {_esc(f['significance'])}", BODY))
    if f.get("limitations"):
        parts.append(Paragraph(f"<b>Limitations.</b> {_esc(f['limitations'])}", SMALL))
    b = f.get("threshold_basis")
    if b:
        src = "; ".join(_short_citation(r["citation"]) for r in b.get("references", []))
        parts.append(Paragraph(f"<b>Threshold basis ({BASIS_LABEL.get(b['basis'], b['basis'])}).</b> {_esc(b['rule'])}" + (f" Sources: {_esc(src)}." if src else ""), SMALL))
    parts.append(Spacer(1, 4))
    return KeepTogether(parts)


def _membership_block(st: list[Any], mem: dict[str, Any] | None) -> None:
    """Point-in-time membership evidence (portfolio and ML-panel audits)."""
    if not mem:
        return
    st.append(Paragraph("Point-in-time index membership", H2))
    f = mem.get("file") or {}
    st.append(Paragraph(f"Membership file: {f.get('n_symbols')} symbols, {f.get('n_periods')} membership periods, {f.get('rows_excluded', 0)} invalid rows excluded, "
                        f"{f.get('periods_merged', 0)} overlapping periods merged. {_esc(f.get('convention', ''))}", SMALL))
    if mem.get("note"):
        st.append(Paragraph(_esc(mem["note"]), BODY))
        return
    if mem.get("enforced"):
        st.append(Paragraph("Membership is enforced: on each decision date only symbols that were index members on that date could be selected.", BODY))
    cov = mem.get("coverage") or {}
    if cov.get("available"):
        st.append(_kv([("Members during the data's dates", num(cov.get("n_members"), 0)), ("Left the index (leavers)", num(cov.get("n_leavers"), 0)),
                       ("Coverage of leavers' member-days", pct(cov.get("coverage_leavers"), 0)), ("Coverage of stayers' member-days", pct(cov.get("coverage_stayers"), 0)),
                       ("Leaver / stayer coverage ratio", num(cov.get("ratio"), 2)), ("Members never in the data", num(cov.get("members_never_in_data"), 0))]))
        if cov.get("leavers_never_in_data"):
            st.append(Paragraph("Leavers missing from the data: " + _esc(", ".join(cov["leavers_never_in_data"][:30])), SMALL))
    else:
        st.append(Paragraph(f"Coverage not assessed: {_esc(cov.get('reason', ''))}", BODY))
    out = mem.get("outside") or {}
    if out.get("available"):
        st.append(Paragraph(f"{num(out['n_outside'], 0)} of {num(out['n'], 0)} {_esc(out['what'])} ({pct(out['share_outside'], 1)}) use a symbol on a date when it was not a member; "
                            f"{num(out['n_unknown_symbol'], 0)} use symbols the membership file does not list.", BODY))
    sm = mem.get("skill_members_only")
    if sm and sm.get("rank_ic") is not None:
        st.append(Paragraph(f"Mean rank IC using index members only: {num(sm['rank_ic'], 3)} over {sm['n']} dates (Newey-West p = {num(sm.get('p_value'), 4)}).", BODY))


def _delisting_stress_block(st: list[Any], ds: dict[str, Any]) -> None:
    if ds.get("available"):
        st.append(Paragraph(f"Delisting stress test (hypothetical) for {_esc(', '.join(ds['affected_symbols']))}: {_esc(ds['note'])}", BODY))
        st.append(_table([["Assumed delisting return", "Source", "Total return", "CAGR", "Sharpe", "Max DD"]]
                         + [["none (as supplied)" if r["assumed_return"] is None else pct(r["assumed_return"], 0), r["source"], pct(r["total_return"]), pct(r["cagr"]),
                             num(r["sharpe"]), pct(r["max_drawdown"])] for r in ds["scenarios"]],
                         [28 * mm, 62 * mm, 22 * mm, 20 * mm, 16 * mm, 22 * mm]))


def _ranking_block(st: list[Any], rk: dict[str, Any], membership: dict[str, Any] | None) -> None:
    """Cross-sectional ranking portfolio: construction, rebalancing, score IC, contributions."""
    st.append(Paragraph(f"Ranking portfolio over {rk['n_symbols']} symbols. {_esc(rk['construction'])} Schedule: {_esc(rk['schedule'])}. {_esc(rk['end_of_data_valuation'])}", BODY))
    st.append(_kv([("Positions per rebalance", num(rk["positions_per_rebalance"], 0)), ("Rebalances executed", f"{rk['n_rebalances']} ({rk['n_invested_rebalances']} invested)"),
                   ("Median eligible symbols", num(rk.get("median_eligible"), 0)), ("Membership enforced", "yes" if rk.get("membership_enforced") else "no (every symbol in the file is eligible)"),
                   ("Mean traded notional per rebalance", pct(rk.get("mean_traded_share_per_rebalance"), 1) + " of equity"), ("Mean cost per rebalance", num(rk.get("mean_cost_per_rebalance"))),
                   ("Orders that could not fill", num(rk.get("unfilled_orders"), 0)), ("Positions converted at end of data", num(rk.get("delisting_conversions"), 0))]))
    ic = rk.get("score_ic") or {}
    if ic.get("available"):
        st.append(Paragraph(f"Ranking score versus subsequent returns: mean Spearman rank IC {num(ic['mean_ic'], 3)} over {ic['n_periods']} rebalance periods "
                            f"(t = {num(ic.get('t_stat'))}; positive in {pct(ic['share_positive'], 0)}). {_esc(ic['method'])}", BODY))
    else:
        st.append(Paragraph(f"Ranking score IC not assessed: {_esc(ic.get('reason', ''))}", BODY))
    eff = rk.get("membership_effect")
    if eff:
        st.append(Paragraph(_esc(eff["note"]), BODY))
        st.append(_table([["Universe", "Total return", "CAGR", "Sharpe"]]
                         + [[lbl, pct(eff[k]["total_return"]), pct(eff[k]["cagr"]), num(eff[k]["sharpe"])] for lbl, k in (("Index members only (audited)", "members_only"), ("Any symbol in the file", "file_universe"))],
                         [70 * mm, 35 * mm, 35 * mm, 35 * mm]))
    rows = sorted(rk["contributions"], key=lambda x: -abs(x["contribution"]))
    top = rows[:15] + [x for x in rows[15:] if x["ends_early"]]
    st.append(Paragraph(f"Largest contributions (share of starting capital), {len(top)} of {len(rows)} symbols; every symbol that stops early is listed.", SMALL))
    st.append(_table([["Symbol", "First bar", "Last bar", "Times selected", "Time held", "Trades", "Share of capital", "History"]]
                     + [[x["symbol"], x["first_bar"][:10], x["last_bar"][:10], x["times_selected"], pct(x["exposure"], 0), x["n_trades"], pct(x["contribution"]),
                         ", ".join(w for w, f in (("starts late", x["starts_late"]), ("ends early", x["ends_early"]),
                                                     (f"delisting {pct(x.get('delisting_return'), 0)}", x.get("delisting_return") is not None)) if f) or "full"] for x in top],
                     [20 * mm, 21 * mm, 21 * mm, 20 * mm, 17 * mm, 14 * mm, 22 * mm, 35 * mm]))
    reb = rk.get("rebalances") or []
    if reb:
        st.append(Paragraph("Most recent rebalances", H2))
        st.append(_table([["Decision", "Fill", "Eligible", "Long", "Short", "Traded / equity", "Cost"]]
                         + [[r["decision_date"][:10], r["fill_date"][:10], r["n_eligible"], _esc(", ".join(r["long"][:6]) + ("…" if len(r["long"]) > 6 else "")) or "cash",
                             _esc(", ".join(r["short"][:6]) + ("…" if len(r["short"]) > 6 else "")) or "—", pct(r.get("traded_share_of_equity"), 1), num(r["cost"])] for r in reb[-6:]],
                         [20 * mm, 20 * mm, 15 * mm, 52 * mm, 30 * mm, 22 * mm, 17 * mm]))
    _delisting_stress_block(st, rk.get("delisting_stress") or {})
    _membership_block(st, membership)
    if rk.get("excluded_symbols"):
        st.append(Paragraph("Excluded symbols: " + _esc("; ".join(f"{k} ({v})" for k, v in rk["excluded_symbols"].items())), BODY))


def _ic_by_year_chart(rows: list[dict[str, Any]]) -> Image | None:
    rows = [r for r in rows if r.get("rank_ic") is not None]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(7, 2.4))
    ax.bar([str(r["year"]) for r in rows], [r["rank_ic"] for r in rows], color=["#257de0" if r["rank_ic"] >= 0 else "#dc3c3d" for r in rows], width=0.6)
    ax.axhline(0, color="#475569", lw=0.8)
    _style_ax(ax, "Rank IC by calendar year (rows used for the skill measurement)", "Year", "Rank IC")
    return _fig_to_img(fig)


def _ml_sections(st: list[Any], result: dict[str, Any], findings: list[dict[str, Any]]) -> None:
    """Sections 5-12 for an ML-signal audit, which has no equity curve or trade statistics."""
    ml = result.get("ml") or {}
    st.append(Paragraph("5. Predictive skill", H1))
    sk = ml.get("skill") or {}
    if sk.get("available") and sk.get("panel"):
        bs = sk.get("bootstrap") or {}
        st.append(Paragraph(f"Cross-sectional panel of {ml.get('n_symbols')} symbols. Measured on <b>{_esc(sk['scope'])}</b>: {sk['n']} dates, {num(sk['mean_assets_per_date'], 0)} assets per date on average. "
                            "Skill is the Spearman correlation between prediction and label across symbols on each date, averaged over dates.", BODY))
        st.append(_kv([("Mean rank IC", num(sk.get("rank_ic"), 3)), ("IC standard deviation", num(sk.get("ic_std"), 3)), ("ICIR (per date)", num(sk.get("icir"), 2)),
                       ("Dates with positive IC", pct(sk.get("positive_ic_share"), 1)), ("Newey-West t-stat", num(sk.get("t_stat"))), (f"Newey-West p-value (lag {sk.get('newey_west_lag')})", num(sk.get("p_value"), 4)),
                       ("p-value ignoring overlap", num((sk.get("naive") or {}).get("p_value"), 4)),
                       ("Bootstrap 95% interval (mean IC)", f"[{num(bs.get('lower'), 3)}, {num(bs.get('upper'), 3)}]" if bs.get("available") else "not available")]))
        qs = sk.get("quantile_spread") or {}
        if qs.get("available"):
            st.append(Paragraph(f"Quintile spread over {qs['n_dates']} dates: top minus bottom mean label {num(qs['mean_spread'], 4)} (t = {num(qs.get('t_stat'))}, positive on {pct(qs.get('hit_rate'), 0)} of dates). {_esc(qs['note'])}", BODY))
            st.append(_table([["Quintile (1 = lowest prediction)"] + [str(i + 1) for i in range(qs["n_quantiles"])], ["Mean label"] + [num(v, 4) for v in qs["mean_label_by_quantile"]]],
                             [50 * mm] + [24 * mm] * qs["n_quantiles"]))
        img = _ic_by_year_chart(sk.get("by_year") or [])
        if img:
            st.append(img)
    elif sk.get("available"):
        bs = sk.get("bootstrap") or {}
        st.append(Paragraph(f"Measured on <b>{_esc(sk['scope'])}</b>: {sk['n']} rows, effective sample size {num(sk['effective_n'], 1)} after label overlap.", BODY))
        st.append(_kv([("Rank IC (Spearman)", num(sk.get("rank_ic"), 3)), ("Pearson IC", num(sk.get("pearson_ic"), 3)), ("Hit rate (sign)", pct(sk.get("hit_rate"), 1)),
                       ("t-stat (effective n)", num(sk.get("t_stat"))), ("p-value (effective n)", num(sk.get("p_value"), 4)), ("p-value if rows were independent", num((sk.get("naive") or {}).get("p_value"), 4)),
                       ("Bootstrap 95% interval", f"[{num(bs.get('lower'), 3)}, {num(bs.get('upper'), 3)}]" if bs.get("available") else "not available"),
                       ("Bootstrap mean block length", num(bs.get("mean_block_length"), 1) if bs.get("available") else "n/a")]))
        img = _ic_by_year_chart(sk.get("by_year") or [])
        if img:
            st.append(img)
    else:
        st.append(Paragraph(f"Not performed: {_esc(sk.get('reason', ''))}", BODY))

    st.append(Paragraph("6. Label overlap", H1))
    ov = ml.get("label_overlap") or {}
    st.append(Paragraph(f"Label spans from the {_esc(ml.get('label_span_source', ''))}.", BODY))
    u = "dates" if ml.get("panel") else "rows"
    st.append(_kv([(f"Mean label span ({u})", num(ov.get("mean_span"), 1)), (f"Longest span ({u})", num(ov.get("max_span"), 0)), ("Mean concurrency", num(ov.get("mean_concurrency"), 2)),
                   ("Average uniqueness", num(ov.get("average_uniqueness"), 3)), (f"Effective sample size ({u})", num(ov.get("effective_n"), 1)),
                   ("Rows" if not ml.get("panel") else "Dates", num(ml.get("n_rows") if not ml.get("panel") else ml.get("n_dates"), 0))]))

    _membership_block(st, ml.get("membership"))

    st.append(Paragraph("7. Train / test comparison", H1))
    sp = ml.get("split") or {}
    if sp.get("available"):
        st.append(_kv([("Train rank IC", num(sp.get("train_ic"), 3)), ("Test rank IC", num(sp.get("test_ic"), 3)), ("Retention (test / train)", num(sp.get("retention"), 2)),
                       (f"Train {sp.get('unit', 'rows')}", num(sp.get("n_train"), 0)), (f"Test {sp.get('unit', 'rows')}", num(sp.get("n_test"), 0)), ("Test strictly after training", "yes" if sp.get("test_after_train") else "no (interleaved)")]))
    else:
        st.append(Paragraph(f"Not performed: {_esc(sp.get('reason', ''))}", BODY))

    st.append(Paragraph("8. Cross-validation leakage probe", H1))
    cv = ml.get("cv_probe") or {}
    if cv.get("available"):
        for label, p in [("All features", cv)] + ([(f"Without {', '.join(cv['excluding_flagged']['excluded'])}", cv["excluding_flagged"])] if (cv.get("excluding_flagged") or {}).get("available") else []):
            sc = p["schemes"]
            st.append(Paragraph(f"{_esc(label)}: {_esc(p['baseline'])}, {p['n_features']} features, {p['k']} folds, embargo {p['embargo']} {p.get('unit', 'rows')}."
                                + (f" Folds are blocks of dates; {_esc(p['score'])}." if p.get("unit") == "dates" else ""), BODY))
            st.append(_table([["Scheme", "Out-of-fold rank IC", "Folds"]] + [[name, num(sc[key]["rank_ic"], 3), sc[key]["folds"]] for key, name in
                              (("shuffled", "Shuffled k-fold"), ("contiguous", "Contiguous k-fold"), ("purged", "Purged + embargoed k-fold"))]
                             + [["Inflation (shuffled − purged)", num(p.get("inflation"), 3), ""]], [70 * mm, 45 * mm, 25 * mm]))
            cp = p.get("cpcv") or {}
            if cp.get("available"):
                st.append(Paragraph(f"CPCV: {cp['n_splits']} purged splits ({cp['n_groups']} groups, {cp['n_test_groups']} tested at a time) assembled into {cp['n_paths']} backtest paths. "
                                    f"Path rank IC: {', '.join(num(v, 3) for v in cp['path_rank_ic'])} (mean {num(cp['mean'], 3)}). "
                                    + ("Shuffled k-fold beats every honest path." if cp.get("shuffled_above_every_path") else "Shuffled k-fold stays within the range of honest paths."), SMALL))
        st.append(Paragraph("The probe fits a transparent baseline, not the user's model. It measures how much random-split validation would overstate skill on this data.", SMALL))
        if cv.get("sampling"):
            st.append(Paragraph(_esc(cv["sampling"]), SMALL))
    else:
        st.append(Paragraph(f"Not performed: {_esc(cv.get('reason', ''))}", BODY))

    st.append(Paragraph("9. Feature screen", H1))
    fs = ml.get("feature_screen") or []
    if fs:
        st.append(_table([["Feature", "Mean per-date rank correlation with label" if ml.get("panel") else "Same-row rank correlation with label"]] + [[d["feature"], num(d["rank_corr_with_label"], 3)] for d in fs[:20]], [90 * mm, 70 * mm]))
        if len(fs) > 20:
            st.append(Paragraph(f"{len(fs) - 20} further features not shown.", SMALL))
    else:
        st.append(Paragraph("No feature columns supplied.", BODY))

    st.append(PageBreak())
    st.append(Paragraph("10. Bias diagnostics and all findings", H1))
    for f in findings:
        st.append(_finding_block(f))
    st.append(Paragraph("11. Model and training procedure", H1))
    st.append(Paragraph("The model, its hyperparameter search and the way features were computed are not visible to the audit. Point-in-time availability of each feature is assumed, not verified.", BODY))
    st.append(Paragraph("12. Benchmark comparison", H1))
    st.append(Paragraph("Not applicable: ML-signal audits measure predictions against labels, not portfolio returns.", BODY))


def render_pdf(result: dict[str, Any], title: str) -> bytes:
    buf = io.BytesIO()
    meta = result.get("meta", {})
    synthetic = bool(meta.get("synthetic"))

    def on_page(canvas, doc):  # noqa: ANN001
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(15 * mm, 10 * mm, f"Backtest Autopsy · Strategy Integrity Report · analysis {str(meta.get('analysis_id', ''))[:12]} · engine {meta.get('engine_version')}")
        canvas.drawRightString(195 * mm, 10 * mm, f"Page {doc.page}")
        if synthetic:
            canvas.setFillColor(colors.HexColor("#b45309"))
            canvas.drawString(15 * mm, 287 * mm, "SYNTHETIC DATA — demonstration only, not real market or investment performance")
        elif (meta.get("config") or {}).get("declared_synthetic"):
            canvas.setFillColor(colors.HexColor("#b45309"))
            canvas.drawString(15 * mm, 287 * mm, "DECLARED SYNTHETIC BY THE USER — not real market or investment performance")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=f"Strategy Integrity Report — {title}", author="Backtest Autopsy")
    st: list[Any] = []
    sc = result.get("scores", {})
    perf = (result.get("performance") or {}).get("timeseries") or {}
    trades = (result.get("performance") or {}).get("trades") or {}
    findings = sorted(result.get("findings", []), key=lambda f: SEV_ORDER.index(f["severity"]) if f["severity"] in SEV_ORDER else 9)
    # Trade audits only: the drawdown when positions that were still open are counted (a lower bound).
    open_loss = (result.get("risk") or {}).get("open_loss")
    open_rows = [] if not open_loss else [("Max drawdown incl. open trades",
                 "unable to assess" if open_loss.get("drawdown_including_open") is None else f"{pct(open_loss['drawdown_including_open'])} or worse"),
                 ("How that was estimated", (open_loss.get("observed_by") or {}).get("label") or "no evidence in this file")]
    mdd_label = "Max realised drawdown (closed trades)" if open_loss else "Max drawdown"
    annual = (result.get("performance") or {}).get("annualisation") or {"stable": True, "note": None}
    mark = "" if annual["stable"] else " (unstable)"
    declared = (meta.get("config") or {}).get("declared_synthetic")

    st.append(Paragraph("Strategy Integrity Report", ParagraphStyle("t", parent=H1, fontSize=20)))
    st.append(Paragraph(f"<b>{_esc(title)}</b> · {_esc(meta.get('workflow', '')).replace('_', ' ')} · generated {_esc(meta.get('generated_at', ''))[:19]} UTC", SMALL))
    st.append(Spacer(1, 6))

    # 1. Executive summary
    st.append(Paragraph("1. Executive summary", H1))
    ev = sc.get("evidence") or {}
    if ev.get("headline"):
        # Comes before the label and the score: nothing below can be read without it.
        box = Table([[[Paragraph(f"<b>{_esc(ev['headline'])}</b>", ParagraphStyle("ev", parent=BODY, fontSize=12, leading=15))]
                      + [Paragraph(f"• {_esc(x)}", BODY) for x in ev["reasons"]]]], colWidths=[180 * mm])
        box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.2, SEV_COLORS["critical"]), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        st += [box, Spacer(1, 6)]
    st.append(Paragraph(f"<font size=13 color='{ACCENT.hexval()}'><b>{_esc(sc.get('outcome_label', 'n/a'))}</b></font>", BODY))
    st.append(Paragraph(_esc(sc.get("outcome_reason", "")), BODY))
    if sc.get("notice"):
        st.append(Paragraph(f"<b>Not checked.</b> {_esc(sc['notice'])}", BODY))
    composite_label = (
        "Composite of the checks that could run (not a qualification)"
        if ev.get("headline")
        else "Composite integrity score"
    )
    st.append(Paragraph(f"{composite_label}: <b>{sc.get('composite', 'n/a')}</b> / 100 (rounded to 5). Evidence coverage: <b>{pct(sc.get('coverage'), 0)}</b> of applicable checks could be performed. The label describes the quality of the supplied backtest evidence, not expected future returns.", BODY))
    counts = sc.get("counts", {})
    st.append(_table([["Critical", "High", "Moderate", "Low", "No issue detected", "Unable to assess"],
                      [counts.get(k, 0) for k in SEV_ORDER]], [30 * mm] * 6))
    top = [f for f in findings if f["severity"] in ("critical", "high")][:5]
    if top:
        st.append(Paragraph("Key concerns", H2))
        for f in top:
            st.append(Paragraph(f"• <b>{_esc(f['title'])}</b>: {_esc(f['plain_english'])}", BODY))
    st.append(Paragraph("Dimension scores", H2))
    st.append(_table([["Dimension", "Score", "Checks assessed", "Worst finding"]] + [[d["label"], d["score"] if d["score"] is not None else "not assessed", f"{d['assessed']} / {d['checks']}", SEV_LABEL.get(d["worst"] or "", "—")] for d in sc.get("dimensions", [])], [70 * mm, 30 * mm, 35 * mm, 45 * mm]))

    # 2-3. Strategy and dataset
    st.append(Paragraph("2. Strategy identification", H1))
    strat = result.get("strategy")
    if strat:
        st.append(_kv([("Strategy", strat["name"]), ("Execution", strat["execution"]), ("Parameters", ", ".join(f"{k}={v:g}" for k, v in strat["params"].items())),
                       ("Short selling", "allowed" if strat["allow_short"] else "long only"), ("Position fraction", num(strat["position_fraction"])), ("Description", strat["description"])]))
        pf = result.get("portfolio")
        if pf:
            st.append(Paragraph(f"Portfolio of {pf['n_symbols']} symbols: {_esc(pf['allocation'])}. Share of capital = sleeve net P&amp;L / total starting capital. {_esc(pf['end_of_data_valuation'])}", BODY))
            st.append(_table([["Symbol", "First bar", "Last bar", "Bars", "Trades", "Share of capital", "Sharpe", "Max DD", "History"]]
                             + [[x["symbol"], x["first_bar"][:10], x["last_bar"][:10], x["bars"], x["n_trades"], pct(x["contribution"]), num(x["sharpe"]), pct(x["max_drawdown"]),
                                 ", ".join(w for w, f in (("starts late", x["starts_late"]), ("ends early", x["ends_early"]),
                                                             (f"delisting {pct(x.get('delisting_return'), 0)}", x.get("delisting_return") is not None)) if f) or "full"] for x in pf["sleeves"]],
                             [20 * mm, 21 * mm, 21 * mm, 13 * mm, 14 * mm, 22 * mm, 15 * mm, 17 * mm, 27 * mm]))
            _delisting_stress_block(st, pf.get("delisting_stress") or {})
            _membership_block(st, result.get("membership"))
            if pf.get("excluded_symbols"):
                st.append(Paragraph("Excluded symbols: " + _esc("; ".join(f"{k} ({v})" for k, v in pf["excluded_symbols"].items())), BODY))
        if result.get("ranking"):
            _ranking_block(st, result["ranking"], result.get("membership"))
    else:
        if meta.get("workflow") == "ml_signal_audit":
            st.append(Paragraph("Supplied model predictions, realised labels and feature values. The model and its training procedure were not provided and are not evaluated.", BODY))
        else:
            what = "trade history" if meta.get("workflow") == "trade_audit" else "return series"
            st.append(Paragraph(f"Supplied {what}. The strategy's signal logic was not provided and is not evaluated.", BODY))
    st.append(Paragraph("3. Dataset information", H1))
    dq = result.get("data_quality", {})
    if result.get("ml"):
        perf = {"start": result["ml"].get("start", ""), "end": result["ml"].get("end", ""), "frequency": "one row per prediction date"}
    st.append(_kv([("Dataset", meta.get("dataset_name") or "(withheld)"), ("Kind", dq.get("kind")), ("Rows received", num(dq.get("rows_received"))), ("Rows analysed", num(dq.get("rows_usable"))),
                   ("Start", str(perf.get("start", ""))[:10]), ("End", str(perf.get("end", ""))[:10]), ("Frequency", perf.get("frequency")), ("Periods per year", num(perf.get("periods_per_year"), 0)),
                   ("SHA-256", str(meta.get("dataset_fingerprint_sha256", ""))[:32] + "…"), ("Built-in synthetic sample", "yes" if synthetic else "no"),
                   ("Data origin declared by the user", "not applicable" if synthetic else "synthetic" if declared else "not synthetic" if declared is False else "not stated")]))
    st.append(Paragraph("The declaration is the user's own statement. The audit cannot tell real from invented records.", SMALL))

    # 4. Data quality
    st.append(Paragraph("4. Data quality assessment", H1))
    st.append(Paragraph(f"Data-quality score {num(dq.get('score'), 1)} / 100. {dq.get('rows_excluded', 0)} rows were excluded for blocking problems; none were dropped silently.", BODY))
    ic = dq.get("issue_counts", {})
    if ic:
        st.append(_table([["Issue", "Count"]] + [[k.replace("_", " "), v] for k, v in ic.items()], [120 * mm, 30 * mm]))
    for a in dq.get("assumptions", []) + [f"Derived: {d}" for d in dq.get("derived_fields", [])]:
        st.append(Paragraph(f"• {_esc(a)}", SMALL))
    ing_meta = meta.get("ingestion") or {}
    if ing_meta.get("warnings"):
        st.append(Paragraph(_esc(f"Imported from {ing_meta['source_label']}:" if ing_meta.get("source_label") else "File reading notes:"), SMALL))
        for w in ing_meta["warnings"]:
            st.append(Paragraph(f"• {_esc(w)}", SMALL))

    if meta.get("workflow") == "ml_signal_audit":
        _ml_sections(st, result, findings)
    else:
        # 5. Performance verification
        st.append(Paragraph("5. Performance verification", H1))
        st.append(Paragraph(_esc((result.get("performance") or {}).get("basis", "")), SMALL))
        st.append(_kv([("Total return", pct(perf.get("total_return"))), ("CAGR" + mark, pct(perf.get("cagr"))), ("Annualised volatility" + mark, pct(perf.get("annualized_volatility"))),
                       ("Sharpe ratio" + mark, num(perf.get("sharpe"))), ("Sortino ratio" + mark, num(perf.get("sortino"))), ("Calmar ratio" + mark, num(perf.get("calmar"))),
                       (mdd_label, pct(perf.get("max_drawdown"))), ("Average drawdown", pct(perf.get("average_drawdown"))), ("Skewness", num(perf.get("skewness"))),
                       ("Excess kurtosis", num(perf.get("excess_kurtosis"))), ("Observations", num(perf.get("observations"))), ("Years", num(perf.get("years")))]
                      + ([("Net P&L (absolute)", num(trades.get("net_profit"))), ("Starting capital", num((result.get("performance") or {}).get("initial_capital")))] if trades.get("n_trades") else []) + open_rows))
        if annual["note"]:
            st.append(Paragraph(f"<b>Unstable.</b> {_esc(annual['note'])} The same applies to CAGR and Sharpe in every table below.", BODY))
        st.append(Paragraph("Drawdowns are changes from a running peak, so they are zero or negative.", SMALL))
        if trades.get("n_trades"):
            st.append(Paragraph("Trade-level statistics (closed trades; not time-series metrics)", H2))
            st.append(_kv([("Trades", num(trades.get("n_trades"))), ("Win rate", pct(trades.get("win_rate"), 1)), ("Profit factor", num(trades.get("profit_factor"))),
                           ("Expectancy / trade", num(trades.get("expectancy"))), ("Payoff ratio", num(trades.get("payoff_ratio"))), ("Avg holding (days)", num(trades.get("average_holding_days"))),
                           ("Best trade", num(trades.get("best_trade"))), ("Worst trade", num(trades.get("worst_trade"))), ("Max consecutive losses", num(trades.get("max_consecutive_losses"))),
                           ("Total costs", num((trades.get("total_commission") or 0) + (trades.get("total_slippage") or 0)))]))
        ver = result.get("verification") or []
        if ver:
            st.append(Paragraph("Claimed vs recalculated", H2))
            st.append(_table([["Metric", "Claimed", "Recalculated", "Difference", "Status"]] + [[v["metric"], num(v["claimed"], 4), num(v["recalculated"], 4), num(v["difference"], 4), v["status"]] for v in ver], [40 * mm, 30 * mm, 35 * mm, 35 * mm, 40 * mm]))
        ch = result.get("charts", {})
        img = _line_chart([("Strategy", ch.get("equity", []), "#257de0")] + ([(ch.get("benchmark_label", "Benchmark"), ch["benchmark_equity"], "#94a3b8")] if ch.get("benchmark_equity") else []), "Equity curve", "Equity (currency)")
        if img:
            st.append(img)

        # 6. Risk
        st.append(Paragraph("6. Risk analysis", H1))
        tails = (result.get("risk") or {}).get("tails") or {}
        st.append(_kv([(f"Historical VaR {pct(tails.get('level'), 0)} (loss size)", pct(tails.get("historical_var"))), ("Historical ES (loss size)", pct(tails.get("historical_es"))),
                       ("Gaussian VaR (model)", pct(tails.get("gaussian_var"))), ("Cornish–Fisher VaR", pct(tails.get("cornish_fisher_var"))),
                       ("Historical VaR 99%", pct(tails.get("historical_var_99"))), ("Jarque–Bera p-value", num(tails.get("p_value"), 4))]))
        st.append(Paragraph("VaR and ES are sizes of one-period losses, so a positive figure is a loss; drawdowns elsewhere are shown as negative changes. Gaussian and Cornish–Fisher figures are model-based and shown for comparison only.", SMALL))
        tc = (result.get("risk") or {}).get("trade_concentration") or {}
        if tc.get("top5pct_trades_count"):
            k, n = tc["top5pct_trades_count"], tc["n_trades"]
            st.append(Paragraph(f"Without the best 5% of trades ({k} of {n} removed, {pct(k / n, 1)}), net P&amp;L moves from {num(tc['net_without_top5pct_trades'] + tc['top5pct_trades_pnl'])} to {num(tc['net_without_top5pct_trades'])}.", BODY))
        img = _bar_hist(ch.get("return_histogram", {}), "Distribution of period returns", "Period return (%)")
        if img:
            st.append(img)
        img = _line_chart([("Rolling Sharpe", ch.get("rolling_sharpe", []), "#257de0")], "Rolling annualised Sharpe ratio", "Sharpe")
        if img:
            st.append(img)

        # 7. Costs
        st.append(Paragraph("7. Transaction cost stress testing", H1))
        cost = result.get("costs") or {}
        if cost.get("available"):
            be = cost.get("break_even_extra_bps_per_side")
            st.append(Paragraph(f"Break-even additional cost: <b>{'not reached in tested range' if be is None else f'{be:.1f} bps per side'}</b>. {_esc(cost.get('assumption', ''))}", BODY))
            st.append(_table([["Scenario", "Net profit", "Total return", "CAGR", "Sharpe", "Max DD", "Profit factor"]] + [[r["scenario"], num(r.get("net_profit")), pct(r.get("total_return")), pct(r.get("cagr")), num(r.get("sharpe")), pct(r.get("max_drawdown")), num(r.get("profit_factor"))] for r in cost.get("scenarios", [])],
                             [28 * mm, 28 * mm, 25 * mm, 22 * mm, 20 * mm, 22 * mm, 25 * mm]))
            img = _cost_chart(ch.get("cost_curve", []), be)
            if img:
                st.append(img)
            if cost.get("square_root_impact_bps_median") is not None:
                st.append(Paragraph(f"Indicative square-root market impact for simulated order sizes: median {cost['square_root_impact_bps_median']:.2f} bps, 95th percentile {cost['square_root_impact_bps_p95']:.2f} bps. {_esc(cost.get('impact_note', ''))}", SMALL))
        else:
            st.append(Paragraph(f"Not performed: {_esc(cost.get('reason', ''))}", BODY))

        # 8. Drawdown
        st.append(Paragraph("8. Drawdown analysis", H1))
        st.append(_kv([(mdd_label, pct(perf.get("max_drawdown"))), ("Drawdown episodes", num(perf.get("drawdown_episodes"))), ("Longest drawdown (periods)", num(perf.get("max_drawdown_duration_periods"))),
                       ("Recovery of deepest (periods)", num(perf.get("max_drawdown_recovery_periods")) if perf.get("max_drawdown_recovery_periods") is not None else "not recovered")] + open_rows))
        for f in findings:
            if f["check_id"] == "open_loss":
                st.append(Paragraph(f"{_esc(f['plain_english'])} {_esc(f['limitations'])}", SMALL))
        img = _line_chart([("Drawdown", ch.get("drawdown", []), "#dc3c3d")], "Drawdown from running peak", "Drawdown (%)", percent=True, fill=True)
        if img:
            st.append(img)
        mc = (result.get("robustness") or {}).get("monte_carlo") or {}
        if mc.get("available"):
            q = mc["permutation_mdd_quantiles"]
            st.append(Paragraph(f"Monte Carlo trade-order permutation ({mc['n_simulations']} runs, seed {mc['seed']}): median max drawdown {pct(q['0.5'])}, 5th percentile {pct(q['0.05'])}. Historical max drawdown sits at the {pct(mc['actual_mdd_percentile_in_permutations'], 0)} percentile. i.i.d. bootstrap probability of a net loss: {pct(mc['bootstrap_prob_loss'], 1)}.", BODY))

        lc = result.get("live_check")
        if lc:
            st.append(Paragraph("Live account against backtest", H2))
            if lc.get("available"):
                gap = lc["gap"]
                st.append(Paragraph(f"Shared dates {lc['from']} to {lc['to']}. Backtest positions {lc['backtest_trades']}, account positions {lc['live_trades']}: "
                                    f"{lc['matched']} matched, {lc['missed']} missed, {lc['extra']} not in the backtest. Both files are taken as supplied.", BODY))
                st.append(_table([["Profit at the account's size", "Amount"], ["Backtest", f"{lc['expected_net']:,.2f}"],
                                  ["Trades the account missed", f"{gap['missed_trades']:,.2f}"], ["Trades the backtest did not make", f"{gap['extra_trades']:,.2f}"],
                                  ["Different prices", f"{gap['price_differences']:,.2f}"], ["Different sizes", f"{gap['size_differences']:,.2f}"],
                                  ["Different costs", f"{gap['cost_differences']:,.2f}"], ["Account", f"{lc['live_net']:,.2f}"]], [90 * mm, 40 * mm]))
            else:
                st.append(Paragraph("Unable to assess: " + _esc(str(lc["reason"])), BODY))

        # 9. Robustness
        st.append(Paragraph("9. Robustness testing", H1))
        rob = result.get("robustness") or {}
        bs = rob.get("bootstrap_sharpe") or {}
        if bs.get("available"):
            st.append(Paragraph(f"Stationary bootstrap 95% interval for annualised Sharpe: [{bs['lower']:.2f}, {bs['upper']:.2f}] (mean block length {bs['mean_block_length']:.1f}, {bs['n_boot']} resamples).", BODY))
        wf = rob.get("walk_forward")
        if wf and wf.get("available"):
            st.append(Paragraph(f"Walk-forward ({len(wf['folds'])} folds): mean in-sample Sharpe {wf['mean_is_sharpe']:.2f}, stitched out-of-sample Sharpe {num(wf['oos_sharpe'])}, efficiency {num(wf.get('efficiency'))}."
                                + (" Re-selection over the uploaded trial grid: this tests the selection process behind the grid, not the audited series itself." if wf.get("source") == "uploaded trial grid" else ""), BODY))
            img = _wf_chart(ch.get("walk_forward", []))
            if img:
                st.append(img)
        ssp = rob.get("split_sample") or {}
        if ssp.get("available"):
            st.append(Paragraph(f"Chronological split: Sharpe {num(ssp['first_period']['sharpe'])} ({ssp['first_period']['start']} to {ssp['first_period']['end']}) vs {num(ssp['second_period']['sharpe'])} ({ssp['second_period']['start']} to {ssp['second_period']['end']}). {_esc(ssp['note'])}", BODY))
            if ssp.get("sensitivity"):
                st.append(_table([["Earlier part", "Split date", "Obs. early / late", "Sharpe early", "Sharpe late"]]
                                 + [[pct(r["fraction"], 0) + (" (selected)" if r["selected"] else ""), r["split_date"], f"{r['observations_early']} / {r['observations_late']}", num(r["sharpe_early"]), num(r["sharpe_late"])] for r in ssp["sensitivity"]],
                                 [35 * mm, 30 * mm, 35 * mm, 30 * mm, 30 * mm]))
                st.append(Paragraph(_esc(ssp["sensitivity_note"]), SMALL))
        cp = rob.get("change_point") or {}
        if cp.get("available"):
            st.append(Paragraph(f"Change in the average return: most likely after {_esc(cp['last_before'])} (CUSUM p {'&lt; 0.001' if cp['p_value'] < 0.001 else '= ' + num(cp['p_value'], 3)}). {_esc(cp['note'])}", BODY))
        rt = rob.get("rolling_trades") or {}
        if rt.get("available"):
            st.append(Paragraph(f"Rolling {rt['window']}-trade expectancy: lowest {num(rt['expectancy_min'])}, highest {num(rt['expectancy_max'])}, latest {num(rt['expectancy_last'])}; positive in {pct(rt['share_positive_expectancy'], 0)} of {rt['n_windows']} windows. "
                                f"Profit factor: lowest {num(rt['profit_factor_min'])}, latest {num(rt['profit_factor_last'])}. {_esc(rt['note'])}", BODY))
        since = rob.get("since_change")
        st.append(Paragraph("Before and after the last change", H2))
        if since and since.get("available"):
            a, b = since["before"], since["after"]
            st.append(Paragraph(f"Last changed {_esc(str(since['last_changed']))} (as supplied; not verified).", BODY))
            st.append(_table([["", "Up to the change", "After it"], ["Period", f"{a['start']} to {a['end']}", f"{b['start']} to {b['end']}"],
                              ["Sharpe (annualised)", num(a["sharpe"]), num(b["sharpe"])], ["Total return", pct(a["total_return"]), pct(b["total_return"])],
                              ["Max drawdown", pct(a["max_drawdown"]), pct(b["max_drawdown"])]], [40 * mm, 60 * mm, 60 * mm]))
        else:
            st.append(Paragraph("Unable to assess: " + _esc(str((since or {}).get("reason", "the date the strategy was last changed was not given."))), BODY))
        sub = rob.get("subperiods") or []
        if sub:
            st.append(Paragraph("Calendar-year subperiods", H2))
            st.append(_table([["Year", "Obs", "Return", "Sharpe", "Max DD", "Volatility"]] + [[r["period"], r["observations"], pct(r["total_return"]), num(r["sharpe"]), pct(r["max_drawdown"]), pct(r["volatility"])] for r in sub], [25 * mm, 20 * mm, 30 * mm, 25 * mm, 30 * mm, 30 * mm]))
        reg = rob.get("regimes") or {}
        vr = reg.get("volatility_regimes") or []
        if vr:
            st.append(Paragraph("Market regimes (volatility terciles, lagged)", H2))
            st.append(_table([["Regime", "Obs", "Ann. mean return", "Sharpe", "Total return"]] + [[r["regime"], r["observations"], pct(r["mean_return_annualized"]), num(r["sharpe"]), pct(r["total_return"])] for r in vr + (reg.get("trend_regimes") or [])], [50 * mm, 20 * mm, 35 * mm, 25 * mm, 30 * mm]))

        # 10. Bias diagnostics
        st.append(PageBreak())
        st.append(Paragraph("10. Bias diagnostics and all findings", H1))
        for f in findings:
            st.append(_finding_block(f))

        # 11. Parameter stability
        st.append(Paragraph("11. Parameter stability", H1))
        ps = rob.get("parameter_stability") or {}
        if ps.get("available"):
            st.append(Paragraph(f"{ps['n_combinations']} parameter combinations; {pct(ps['fraction_positive_sharpe'], 0)} with positive Sharpe; best {ps['best_sharpe']:.2f}, median {ps['median_sharpe']:.2f}. Neighbouring settings retain {pct(ps.get('neighbour_retention'), 0)} of the chosen Sharpe.", BODY))
            if ps.get("centre_variant"):
                st.append(Paragraph(f"Centre of the neighbourhood: {_esc(str(ps['centre_variant']))} ({_esc(str(ps.get('centre_source', '')))}).", BODY))
            hm = (rob.get("parameter_grid") or {}).get("heatmap") or {}
            img = _heatmap(hm)
            if img:
                st.append(img)
                st.append(Paragraph("The outlined cell is the centre setting." + (f" {_esc(hm['aggregation'])}" if hm.get("aggregation") else ""), BODY))
        else:
            st.append(Paragraph(f"Not performed: {_esc(ps.get('reason', 'no parameter grid supplied.'))}", BODY))
        ov = result.get("overfitting") or {}
        pbo = ov.get("pbo")
        trl = ov.get("min_track_record_context") or {}
        st.append(Paragraph("Overfitting statistics", H2))
        st.append(_kv([("PSR (SR* = 0)", num(ov.get("psr"), 3)), ("Min. track record (obs, 95%)" + (", not informative" if trl.get("informative") is False else ", conditional" if trl.get("informative") else ""), num(ov.get("min_track_record_length"), 0)),
                       ("Deflated Sharpe Ratio", num((ov.get("dsr") or {}).get("dsr"), 3) if ov.get("dsr") else "not assessed"),
                       ("PBO (CSCV)", pct(pbo["pbo"], 1) if pbo else "not assessed")]))
        if trl.get("note"):
            st.append(Paragraph(f"Minimum track record: {_esc(trl['note'])}", SMALL))
        if not pbo and ov.get("pbo_reason"):
            st.append(Paragraph(f"PBO not assessed: {_esc(ov['pbo_reason'])}", SMALL))
        grid = ov.get("trial_grid")
        if grid:
            sa = grid.get("trial_sharpe_annualised") or {}
            txt = (f"Uploaded trial grid: {grid['n_variants']} variants over {grid['n_observations']} complete dates; "
                   f"{pct(grid.get('fraction_positive_sharpe'), 0)} with positive Sharpe (annualised min {num(sa.get('min'))}, median {num(sa.get('median'))}, max {num(sa.get('max'))}).")
            sel = grid.get("selected")
            if sel and sel.get("found"):
                txt += f" Audited variant '{_esc(sel['name'])}' ranks at the {pct(sel['rank_percentile'], 0)} percentile" + (" (the best in the grid)." if sel.get("is_best") else ".")
            if pbo:
                txt += f" P(OOS loss of selected variant) = {pct(pbo.get('prob_oos_loss'), 1)} over {pbo['n_combinations']} splits."
            if grid.get("dsr_reason"):
                txt += f" {_esc(grid['dsr_reason'])}"
            st.append(Paragraph(txt, BODY))

        # 12. Benchmark
        st.append(Paragraph("12. Benchmark comparison", H1))
        bm = (result.get("risk") or {}).get("benchmark")
        if bm and bm.get("beta") is not None:
            st.append(Paragraph(f"Source: {_esc((result.get('risk') or {}).get('benchmark_source', 'user benchmark'))}.", SMALL))
            st.append(_kv([("Beta", num(bm.get("beta"))), ("Correlation", num(bm.get("correlation"))), ("Alpha (annualised)", pct(bm.get("alpha_annualized"))), ("Tracking error", pct(bm.get("tracking_error"))),
                           ("Information ratio", num(bm.get("information_ratio"))), ("Benchmark total return", pct(bm.get("benchmark_total_return")))]))
        else:
            st.append(Paragraph("No benchmark supplied.", BODY))

    # 13. Limitations
    st.append(Paragraph("13. Limitations and unverifiable claims", H1))
    for lim in result.get("limitations", []):
        st.append(Paragraph(f"• {_esc(lim)}", BODY))
    un = result.get("unable_to_assess", [])
    if un:
        st.append(Paragraph("Checks that could not be performed", H2))
        st.append(_table([["Check", "Reason"]] + [[u["title"], u["reason"]] for u in un], [55 * mm, 125 * mm]))

    # 14. Overall assessment
    st.append(Paragraph("14. Overall integrity assessment", H1))
    st.append(Paragraph(f"<b>{_esc(sc.get('outcome_label'))}</b>. {_esc(sc.get('outcome_reason'))}" + (f" <b>{_esc(ev['headline'])}.</b>" if ev.get("headline") else ""), BODY))
    st.append(Paragraph("Absence of a detected issue is not proof that the issue is absent. 'No issue detected' always means 'within the tested scope'.", SMALL))

    # 15. Methodology
    st.append(Paragraph("15. Technical methodology", H1))
    for line in (sc.get("methodology") or "").strip().splitlines():
        if line.strip():
            st.append(Paragraph(_esc(line.strip()), SMALL))
    st.append(Paragraph("Metric definitions follow TECHNICAL_METHODOLOGY.md in the project repository: simple returns, sample standard deviation (ddof = 1), annual risk-free rate converted per period, CAGR on elapsed calendar time, VaR/ES as positive losses, PSR/DSR per Bailey & López de Prado, PBO via CSCV per Bailey et al.", SMALL))

    # 16. Reproducibility
    st.append(Paragraph("16. Reproducibility information", H1))
    cfg = meta.get("config", {})
    st.append(_kv([("Analysis ID", meta.get("analysis_id", "")), ("Engine version", meta.get("engine_version")), ("Generated (UTC)", str(meta.get("generated_at", ""))[:19]),
                   ("Random seed", num(meta.get("seed"))), ("Dataset SHA-256", meta.get("dataset_fingerprint_sha256", "")), ("Config SHA-256", meta.get("config_hash_sha256", ""))], cols=1))
    if meta.get("workflow") == "ml_signal_audit":
        st.append(Paragraph(f"Label horizon {cfg.get('label_horizon')} row(s) where no label end is supplied; {cfg.get('cv_folds')} cross-validation folds; bootstrap resamples {cfg.get('n_simulations')}.", SMALL))
    else:
        st.append(Paragraph(f"Risk-free rate {pct(cfg.get('risk_free_rate'))} p.a.; initial capital {num(cfg.get('initial_capital'))}; costs {cfg.get('costs')}; VaR level {cfg.get('var_level')}; rolling window {cfg.get('rolling_window')}; simulations {cfg.get('n_simulations')}.", SMALL))
    if meta.get("result_reused"):
        st.append(Paragraph(_esc(meta["result_reused"].get("note", "")), SMALL))
    st.append(Spacer(1, 8))
    st.append(Paragraph(_esc(meta.get("disclaimer", "")), SMALL))
    doc.build(st, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()
