"""CSV ingestion: decoding, delimiter sniffing, dataset-kind detection and column auto-mapping.

Nothing here drops rows. Parsing errors are surfaced to validation, which reports them.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd

from . import importers

DatasetKind = Literal["trades", "ohlcv", "returns", "signals"]

MAX_COLUMNS = 200

# Canonical field -> synonyms (normalised: lowercase, alphanumerics only).
TRADE_FIELDS: dict[str, list[str]] = {
    "trade_id": ["tradeid", "id", "tradeno", "tradenumber", "ticket", "orderid"],
    "symbol": ["symbol", "ticker", "instrument", "asset", "security", "market", "contract"],
    "entry_time": ["entrytime", "entrydate", "entrydatetime", "opentime", "opendate", "entry", "timein", "datein", "entrytimestamp"],
    "exit_time": ["exittime", "exitdate", "exitdatetime", "closetime", "closedate", "exit", "timeout", "dateout", "exittimestamp"],
    "entry_price": ["entryprice", "openprice", "pricein", "buyprice", "avgentryprice", "entrypx"],
    "exit_price": ["exitprice", "closeprice", "priceout", "sellprice", "avgexitprice", "exitpx"],
    "quantity": ["quantity", "qty", "size", "shares", "contracts", "units", "volume", "lots", "positionsize"],
    "direction": ["direction", "side", "type", "position", "longshort", "tradetype"],
    "gross_pnl": ["grosspnl", "grossprofit", "grosspl", "pnlgross", "profitgross", "grossprofitloss"],
    "net_pnl": ["netpnl", "netprofit", "netpl", "pnl", "profit", "pl", "profitloss", "pnlnet", "realizedpnl"],
    "commission": ["commission", "commissions", "fees", "fee", "brokerage"],
    "slippage": ["slippage", "slip", "slippagecost"],
    "strategy": ["strategy", "strategyname", "system", "model"],
    "adverse_excursion": ["adverseexcursion", "maximumadverseexcursion", "maxadverseexcursion", "mae"],
}

OHLCV_FIELDS: dict[str, list[str]] = {
    "timestamp": ["date", "datetime", "time", "timestamp", "dt", "tradedate", "bardate"],
    "open": ["open", "o", "openprice"],
    "high": ["high", "h", "highprice"],
    "low": ["low", "l", "lowprice"],
    "close": ["close", "c", "closeprice", "last", "price"],
    "adj_close": ["adjclose", "adjustedclose", "adjcloseprice", "closeadj"],
    "volume": ["volume", "vol", "v", "qty"],
    "symbol": ["symbol", "ticker", "instrument", "asset"],
    "delisting_return": ["delistingreturn", "dlret", "delistreturn", "delistret", "delistingret"],
}

RETURNS_FIELDS: dict[str, list[str]] = {
    "timestamp": ["date", "datetime", "time", "timestamp", "dt", "period"],
    "return": ["return", "returns", "ret", "dailyreturn", "strategyreturn", "pctchange", "r"],
    "benchmark": ["benchmark", "benchmarkreturn", "bench", "market", "marketreturn", "spy"],
}

# ML signals: one row per date, or per (date, symbol) for a cross-sectional panel. Every other
# numeric column is treated as a feature.
SIGNAL_FIELDS: dict[str, list[str]] = {
    "timestamp": ["date", "datetime", "time", "timestamp", "dt", "asof", "asofdate"],
    "label": ["label", "target", "y", "forwardreturn", "fwdreturn", "fwdret", "futurereturn", "nextreturn", "outcome"],
    "prediction": ["prediction", "pred", "predicted", "forecast", "yhat", "score", "signal", "modeloutput"],
    "label_end": ["labelend", "t1", "labelendtime", "eventend", "labelenddate", "horizonend"],
    "split": ["split", "set", "sample", "dataset", "partition", "istest", "oos"],
    "symbol": ["symbol", "ticker", "asset", "instrument", "security", "permno", "secid", "isin", "cusip", "stock"],
}

FIELDS_BY_KIND: dict[str, dict[str, list[str]]] = {
    "trades": TRADE_FIELDS,
    "ohlcv": OHLCV_FIELDS,
    "returns": RETURNS_FIELDS,
    "signals": SIGNAL_FIELDS,
}

REQUIRED_BY_KIND: dict[str, list[str]] = {
    "trades": ["entry_time", "exit_time"],  # plus either net_pnl or (prices+quantity) — checked in validation
    "ohlcv": ["timestamp", "open", "high", "low", "close"],
    "returns": ["timestamp", "return"],
    "signals": ["timestamp", "label"],
}


class IngestionError(ValueError):
    """Raised when a file cannot be parsed as a table at all."""


@dataclass
class ColumnMatch:
    field: str
    column: str | None
    confidence: float  # 0..1


@dataclass
class IngestionResult:
    frame: pd.DataFrame
    delimiter: str
    encoding: str
    kind: DatasetKind
    kind_scores: dict[str, float]
    mapping: dict[str, str | None]
    confidence: dict[str, float]
    warnings: list[str] = field(default_factory=list)
    source_format: str | None = None  # e.g. "tradingview" when a platform export was converted
    source_label: str | None = None
    source_rows: int | None = None
    platform_stats: dict[str, float] = field(default_factory=dict)  # figures the platform's report states itself


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def decode(raw: bytes) -> tuple[str, str]:
    """Decode bytes as UTF-16 (with BOM) or UTF-8 (with/without BOM), falling back to cp1252 then latin-1."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16"), "utf-16"
        except UnicodeDecodeError as exc:
            raise IngestionError("File starts with a UTF-16 marker but is not valid UTF-16.") from exc
    if b"\x00" in raw[:4096]:
        raise IngestionError("File appears to be binary, not a text CSV.")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise IngestionError("Unable to decode file as text.")  # pragma: no cover (latin-1 never fails)


def sniff_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:50])
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in (",", ";", "\t", "|")}
        best = max(counts, key=lambda d: counts[d])
        return best if counts[best] > 0 else ","


def read_table(raw: bytes) -> tuple[pd.DataFrame, str, str]:
    text, enc = decode(raw)
    if not text.strip():
        raise IngestionError("File is empty.")
    if importers.looks_like_html(text):
        deals = importers.html_deals_table(text)
        if deals is None:
            raise IngestionError("This HTML file is not a recognised report. Upload a CSV, or a MetaTrader 5 Strategy Tester report.")
        deals.attrs["platform_stats"] = importers.html_report_stats(text)
        return deals, "html", enc
    delim = sniff_delimiter(text)
    try:
        df = pd.read_csv(io.StringIO(text), sep=delim, dtype=str, keep_default_na=False, skipinitialspace=True)
    except (pd.errors.ParserError, ValueError) as exc:
        raise IngestionError(f"Could not parse CSV: {exc}") from exc
    if df.shape[1] > MAX_COLUMNS:
        raise IngestionError(f"Too many columns ({df.shape[1]} > {MAX_COLUMNS}).")
    df.columns = [str(c).strip() for c in df.columns]
    if len(set(df.columns)) != len(df.columns):
        raise IngestionError("Duplicate column names in header.")
    return df, delim, enc


def _score(column: str, synonyms: list[str]) -> float:
    n = _norm(column)
    if not n:
        return 0.0
    if n in synonyms:
        return 1.0 if synonyms.index(n) < 3 else 0.9
    for s in synonyms:
        if len(s) >= 3 and (n.startswith(s) or n.endswith(s)):
            return 0.7
    for s in synonyms:
        if len(s) >= 4 and s in n:
            return 0.5
    return 0.0


def suggest_mapping(columns: list[str], kind: DatasetKind) -> tuple[dict[str, str | None], dict[str, float]]:
    """Greedy one-to-one assignment of columns to canonical fields by match score."""
    fields = FIELDS_BY_KIND[kind]
    candidates: list[tuple[float, int, str, str]] = []
    order = list(fields)
    for f, syn in fields.items():
        for c in columns:
            s = _score(c, syn)
            if s > 0:
                candidates.append((s, -order.index(f), f, c))
    candidates.sort(reverse=True)
    mapping: dict[str, str | None] = {f: None for f in fields}
    conf: dict[str, float] = {f: 0.0 for f in fields}
    used: set[str] = set()
    for s, _, f, c in candidates:
        if mapping[f] is None and c not in used:
            mapping[f] = c
            conf[f] = s
            used.add(c)
    return mapping, conf


def detect_kind(columns: list[str]) -> tuple[DatasetKind, dict[str, float]]:
    scores: dict[str, float] = {}
    for kind in ("trades", "ohlcv", "returns", "signals"):
        mapping, conf = suggest_mapping(columns, kind)
        req = REQUIRED_BY_KIND[kind]
        req_score = sum(conf[f] for f in req) / len(req)
        opt = [f for f in mapping if f not in req]
        opt_score = sum(conf[f] for f in opt) / max(len(opt), 1)
        scores[kind] = round(0.75 * req_score + 0.25 * opt_score, 4)
    kind = max(scores, key=lambda k: scores[k])
    return kind, scores  # type: ignore[return-value]


def ingest(raw: bytes, kind: DatasetKind | None = None) -> IngestionResult:
    df, delim, enc = read_table(raw)
    if kind in (None, "trades"):
        imp = importers.recognise(df)
        if imp is not None:
            if imp.frame.shape[0] == 0:
                raise IngestionError(f"Recognised a {imp.label} export, but it contains no closed trades. "
                                     + " ".join(n for n in imp.notes if "excluded" in n or "skipped" in n))
            fields = TRADE_FIELDS
            mapping: dict[str, str | None] = {f: imp.mapping.get(f) for f in fields}
            conf = {f: 1.0 if mapping[f] else 0.0 for f in fields}
            scores = {"trades": 1.0, "ohlcv": 0.0, "returns": 0.0, "signals": 0.0}
            notes = [f"Recognised a {imp.label} export: {imp.source_rows} source rows became {len(imp.frame)} trades."] + imp.notes
            return IngestionResult(imp.frame, delim, enc, "trades", scores, mapping, conf, notes, imp.platform, imp.label, imp.source_rows, imp.stats)
    cols = list(df.columns)
    detected, scores = detect_kind(cols)
    use_kind: DatasetKind = kind or detected
    mapping, conf = suggest_mapping(cols, use_kind)
    warnings = []
    if kind and kind != detected:
        warnings.append(f"Requested kind '{kind}' differs from detected kind '{detected}'.")
    missing = [f for f in REQUIRED_BY_KIND[use_kind] if mapping[f] is None]
    if missing:
        warnings.append(f"Required fields not auto-mapped: {', '.join(missing)}. Map them manually.")
    return IngestionResult(df, delim, enc, use_kind, scores, mapping, conf, warnings)
