"""HTTP API for Backtest Autopsy.

Privacy note: uploaded files are transmitted to and processed on this server. They are stored
under random IDs, scoped to the uploading browser's owner key, never sent to third parties, and
deleted on request or after the configured retention period.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import lru_cache
from typing import Any, Literal

import numpy as np
from fastapi.concurrency import run_in_threadpool
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError

from autopsy_engine import ENGINE_VERSION, calibration, ingestion, membership, trials, validation
from autopsy_engine.fingerprint import config_hash, sha256_bytes
from autopsy_engine.metrics import timeseries as ts
from autopsy_engine.schemas import AnalysisConfig
from autopsy_engine.strategies import STRATEGIES
from autopsy_engine.synthetic import SAMPLES, sample_csv, sample_membership_csv

from backtest_autopsy import __version__
from backtest_autopsy.config import Settings, get_settings
from backtest_autopsy.db import Analysis, AuditLog, Database, Dataset, Feedback, ResultBlob, ShareLink, new_id, utcnow
from backtest_autopsy.jobs import JobRunner, purge_expired, summarize
from backtest_autopsy.reports.pdf import render_pdf
from backtest_autopsy.compare import compare as build_comparison
from backtest_autopsy.visits import INTERNAL, VisitCounter, classify_source
from backtest_autopsy.storage import Storage, StorageError, delete_raw, make_storage, read_raw, shared_sample_key
from backtest_autopsy.security import SECURITY_HEADERS, DatabaseRateLimiter, RateLimiter, check_upload, client_ip, rate_limit_key, OWNER_COOKIE, hash_token, new_token, owner_hash, owner_token, safe_display_name, same_origin_request

logging.basicConfig(level=logging.INFO, format='{"t":"%(asctime)s","lvl":"%(levelname)s","log":"%(name)s","msg":"%(message)s"}')
log = logging.getLogger("backtest_autopsy.api")

PREVIEW_ROWS = 20


class State:
    settings: Settings
    db: Database
    jobs: JobRunner
    limiter: RateLimiter | DatabaseRateLimiter
    storage: Storage
    visits: VisitCounter
    stored_samples: set[str]  # shared sample files written to this storage by this process


state = State()


def _purge_loop(stop: threading.Event, visits: VisitCounter) -> None:
    while not stop.wait(3600):
        try:
            purge_expired(state.db, state.settings.result_retention_days, state.storage)
        except Exception:  # noqa: BLE001
            log.exception("purge failed")
        _flush_visits(visits)


def _flush_visits(visits: VisitCounter) -> None:
    try:
        visits.flush()
    except Exception:  # noqa: BLE001 - counting visits must never disturb the site
        log.exception("could not store visit counts")


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    state.settings = s
    state.db = Database(s.database_url)
    state.db.migrate()
    state.storage = make_storage(s)
    state.stored_samples = set()
    state.visits = visits = VisitCounter(state.db)
    # Jobs interrupted by a restart are not failed here: other instances may be running them.
    # The queue's heartbeat reaper retries them once, then fails them (see jobs.JobRunner).
    jobs = JobRunner(state.db, s.max_workers, state.storage, stale_seconds=s.job_stale_seconds, ml_probe_max_rows=s.ml_probe_max_rows, timeout_seconds=s.job_timeout_seconds, start=s.worker_enabled, idle_poll_seconds=s.job_idle_poll_seconds)
    state.jobs = jobs
    state.limiter = DatabaseRateLimiter(s.rate_limit_per_minute, state.db) if s.rate_limit_backend == "database" else RateLimiter(s.rate_limit_per_minute)
    purge_expired(state.db, s.result_retention_days, state.storage)
    stop = threading.Event()
    threading.Thread(target=_purge_loop, args=(stop, state.visits), daemon=True).start()
    yield
    stop.set()
    # Stop the runner this start-up created, not whatever state.jobs points at now: a second
    # lifespan in the same process (tests open two clients) would otherwise leave this one polling.
    jobs.stop()
    _flush_visits(visits)


app = FastAPI(
    title="Backtest Autopsy API",
    description="Independent auditing of trading-strategy backtests. Don't trust the backtest. Audit it.",
    version=__version__,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


VISITS_PATH = "/api/v1/visits"
UPLOAD_PATHS = ("/api/v1/datasets", "/api/v1/trial-grids", "/api/v1/membership-files")


@app.middleware("http")
async def security_mw(request: Request, call_next):
    if request.method == "POST" and request.url.path in UPLOAD_PATHS:
        # Refuse an oversized body before it is received and spooled; the file-size check after
        # reading still applies to bodies sent without a length.
        try:
            length = int(request.headers.get("content-length") or 0)
        except ValueError:
            length = 0
        if length > state.settings.max_upload_mb * 1024 * 1024 + 1024 * 1024:
            return JSONResponse({"detail": f"File exceeds the {state.settings.max_upload_mb:g} MB limit."}, status_code=413)
    if request.method in ("POST", "DELETE") and request.url.path.startswith("/api/"):
        if not same_origin_request(request.headers.get("sec-fetch-site"), request.headers.get("origin"), _allowed_origins()):
            return JSONResponse({"detail": "Cross-site requests are not accepted."}, status_code=403)
        if request.url.path == VISITS_PATH:
            # Not rate limited: it only adds to a fixed set of in-memory totals, and it must not use up
            # the allowance that first-time visitors share before they hold a cookie.
            return await call_next(request)
        ip = client_ip(request.client.host if request.client else None, request.headers.get("x-forwarded-for"), state.settings.trusted_proxy_hops)
        client = rate_limit_key(request.cookies.get(OWNER_COOKIE), ip)
        try:
            await run_in_threadpool(state.limiter.check, client)
        except HTTPException as e:
            return JSONResponse({"detail": e.detail}, status_code=e.status_code)
    t0 = time.perf_counter()
    resp = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        if k == "Content-Security-Policy" and request.url.path in ("/docs", "/redoc", "/openapi.json"):
            continue
        resp.headers.setdefault(k, v)
    log.info("%s %s %s %.0fms", request.method, request.url.path, resp.status_code, (time.perf_counter() - t0) * 1000)
    return resp


def _allowed_origins() -> set[str]:
    st = state.settings
    return {o.rstrip("/") for o in [*st.cors_origin_list, st.public_base_url] if o}


def owner(request: Request, response: Response) -> str:
    return owner_hash(request, response, state.settings.cookie_secure)


# ------------------------------------------------------------------ health / meta

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def ready() -> dict[str, str]:
    with state.db.Session() as s:
        s.execute(select(1))
    return {"status": "ready", "engine_version": ENGINE_VERSION, "api_version": __version__}


@app.get("/api/v1/meta")
def meta(request: Request, response: Response) -> dict[str, Any]:
    # Every page reads meta first, so the browser holds its owner cookie before its first POST.
    # Without it that POST is rate limited by address, and behind the website's proxy every new
    # visitor shares one address.
    owner_token(request, response, state.settings.cookie_secure)
    s = state.settings
    return {
        "engine_version": ENGINE_VERSION, "calibration_version": calibration.CALIBRATION_VERSION, "api_version": __version__, "max_upload_mb": s.max_upload_mb, "max_rows": s.max_rows,
        "retention_days": s.retention_days, "result_retention_days": s.result_retention_days,
        "processing": "Uploaded files are processed on this server. They are not shared with third parties or AI services.",
        "demo_mode": s.demo_mode,
    }


class Visit(BaseModel):
    page: str = Field(max_length=100)
    internal: bool = False
    referrer: str = Field(default="", max_length=253)
    tag: str = Field(default="", max_length=32)


@app.post(VISITS_PATH, status_code=204)
def count_visit(body: Visit) -> Response:
    """Add one to today's anonymous total for a site area. Nothing about the visitor is kept."""
    state.visits.add(body.page, INTERNAL if body.internal else classify_source(body.referrer, body.tag))
    return Response(status_code=204)


DEMO_UPLOAD_MESSAGE = ("Uploads are switched off on this public demo, so no visitor data is stored here. "
                       "Run the synthetic samples, or run Backtest Autopsy yourself to audit your own data.")


def _no_uploads_in_demo() -> None:
    if state.settings.demo_mode:
        raise HTTPException(403, DEMO_UPLOAD_MESSAGE)


@app.get("/api/v1/strategies")
def strategies() -> list[dict[str, Any]]:
    return [{"name": k, "kind": v.kind, "description": v.description, "defaults": v.defaults, "integer_params": list(v.integer_params)} for k, v in STRATEGIES.items()]


@app.get("/api/v1/calibration")
def calibration_registry(response: Response) -> dict[str, Any]:
    """Basis of every severity threshold, cited references and reproduced published examples."""
    response.headers["Cache-Control"] = "public, max-age=3600"
    return calibration.registry()


class MetricsRequest(BaseModel):
    returns: list[float] = Field(min_length=1, max_length=1_000_000)
    periods_per_year: int = Field(default=252, gt=0)
    risk_free_rate: float = 0.0


@app.post("/api/v1/metrics")
def calculate_metrics(request: MetricsRequest) -> dict[str, Any]:
    """Stateless metric calculator for equally spaced simple returns (annual risk-free rate)."""
    try:
        r = np.asarray(request.returns, dtype=float)
        out = ts.summary(r, float(request.periods_per_year), request.risk_free_rate)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    out["annualized_return"] = out["cagr"]
    out["sharpe_ratio"] = out["sharpe"]
    return {k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in out.items()}


# ------------------------------------------------------------------ datasets

def _preview(ing: ingestion.IngestionResult) -> dict[str, Any]:
    head = ing.frame.head(PREVIEW_ROWS)
    return {
        "columns": list(ing.frame.columns),
        "rows": head.to_dict(orient="records"),
        "n_rows": int(len(ing.frame)),
        "detected_kind": ing.kind,
        "kind_scores": ing.kind_scores,
        "mapping": ing.mapping,
        "confidence": ing.confidence,
        "fields": {k: list(v) for k, v in ingestion.FIELDS_BY_KIND.items()},
        "required": ingestion.REQUIRED_BY_KIND,
        "delimiter": ing.delimiter,
        "encoding": ing.encoding,
        "warnings": ing.warnings,
        "source_format": ing.source_format,
        "source_label": ing.source_label,
    }


def _dataset_out(ds: Dataset) -> dict[str, Any]:
    return {"id": ds.id, "name": ds.display_name, "kind": ds.kind, "sha256": ds.sha256, "size_bytes": ds.size_bytes, "n_rows": ds.n_rows,
            "n_columns": ds.n_columns, "synthetic": ds.synthetic, "created_at": ds.created_at.isoformat(), "expires_at": ds.expires_at.isoformat(),
            "file_available": ds.storage_path is not None}


def _store(owner_h: str, name: str, raw: bytes, kind: str | None, synthetic: bool = False) -> tuple[Dataset, ingestion.IngestionResult]:
    try:
        ing = ingestion.ingest(raw, kind)  # type: ignore[arg-type]
    except ingestion.IngestionError as e:
        raise HTTPException(422, str(e)) from e
    if len(ing.frame) > state.settings.max_rows:
        raise HTTPException(413, f"File has {len(ing.frame):,} rows; the limit is {state.settings.max_rows:,}.")
    if len(ing.frame) == 0:
        raise HTTPException(422, "The file has a header row but no data rows.")
    ds_id = new_id()
    key = f"{ds_id}.csv"
    state.storage.put(key, raw)
    ds = Dataset(id=ds_id, owner_hash=owner_h, display_name=name, kind=ing.kind, sha256=sha256_bytes(raw), size_bytes=len(raw), n_rows=len(ing.frame),
                 n_columns=ing.frame.shape[1], storage_path=key, synthetic=synthetic, expires_at=utcnow() + timedelta(days=state.settings.retention_days))
    with state.db.Session() as s:
        s.add(ds)
        s.add(AuditLog(owner_hash=owner_h, action="dataset_uploaded", object_id=ds_id, detail=f"{len(raw)} bytes, {len(ing.frame)} rows"))
        s.commit()
    return ds, ing


@app.post("/api/v1/datasets", status_code=201)
async def upload_dataset(file: UploadFile = File(...), kind: Literal["trades", "ohlcv", "returns", "signals"] | None = Form(None), owner_h: str = Depends(owner)) -> dict[str, Any]:
    _no_uploads_in_demo()
    max_bytes = int(state.settings.max_upload_mb * 1024 * 1024)
    raw = await file.read(max_bytes + 1)
    check_upload(file.filename, file.content_type, raw, max_bytes)
    # Parsing is CPU-bound; run it on a worker thread so other requests are served meanwhile.
    ds, ing = await run_in_threadpool(_store, owner_h, safe_display_name(file.filename), raw, kind)
    return {"dataset": _dataset_out(ds), "preview": await run_in_threadpool(_preview, ing)}


def _read(ds: Dataset) -> bytes:
    try:
        return read_raw(state.storage, ds.storage_path)  # type: ignore[arg-type]
    except StorageError as e:
        raise HTTPException(410, "The raw file is no longer stored on the server (it may have expired, or been cleared when the service restarted). Please upload it again.") from e


def _get_dataset(s, ds_id: str, owner_h: str) -> Dataset:  # noqa: ANN001
    ds = s.get(Dataset, ds_id)
    if ds is None or ds.owner_hash != owner_h:
        raise HTTPException(404, "Dataset not found.")
    return ds


@app.get("/api/v1/datasets")
def list_datasets(owner_h: str = Depends(owner)) -> list[dict[str, Any]]:
    with state.db.Session() as s:
        return [_dataset_out(d) for d in s.scalars(select(Dataset).where(Dataset.owner_hash == owner_h).order_by(Dataset.created_at.desc()))]


@app.post("/api/v1/trial-grids", status_code=201)
async def upload_trial_grid(file: UploadFile = File(...), owner_h: str = Depends(owner)) -> dict[str, Any]:
    """Upload the returns of every variant tried (optimisation grid) for PBO and DSR."""
    _no_uploads_in_demo()
    max_bytes = int(state.settings.max_upload_mb * 1024 * 1024)
    raw = await file.read(max_bytes + 1)
    check_upload(file.filename, file.content_type, raw, max_bytes)
    try:
        tm = await run_in_threadpool(trials.parse_trial_matrix, raw)
    except (validation.ValidationError, ingestion.IngestionError) as e:
        raise HTTPException(422, str(e)) from e
    ds_id = new_id()
    key = f"{ds_id}.csv"
    state.storage.put(key, raw)
    ds = Dataset(id=ds_id, owner_hash=owner_h, display_name=safe_display_name(file.filename), kind="trials", sha256=sha256_bytes(raw), size_bytes=len(raw),
                 n_rows=tm.report.rows_received, n_columns=int(tm.returns.shape[1]) + 1, storage_path=key,
                 expires_at=utcnow() + timedelta(days=state.settings.retention_days))
    with state.db.Session() as s:
        s.add(ds)
        s.add(AuditLog(owner_hash=owner_h, action="trial_grid_uploaded", object_id=ds_id, detail=f"{len(raw)} bytes, {tm.returns.shape[1]} variants"))
        s.commit()
    return {"dataset": _dataset_out(ds), "summary": tm.summary(), "report": tm.report.to_dict(), "all_variants": [str(c) for c in tm.returns.columns]}


@app.post("/api/v1/membership-files", status_code=201)
async def upload_membership(file: UploadFile = File(...), owner_h: str = Depends(owner)) -> dict[str, Any]:
    """Upload a point-in-time index membership history (symbol, date added, date removed)."""
    _no_uploads_in_demo()
    max_bytes = int(state.settings.max_upload_mb * 1024 * 1024)
    raw = await file.read(max_bytes + 1)
    check_upload(file.filename, file.content_type, raw, max_bytes)
    try:
        mem = await run_in_threadpool(membership.parse_membership, raw)
    except membership.MembershipError as e:
        raise HTTPException(422, str(e)) from e
    ds_id = new_id()
    key = f"{ds_id}.csv"
    state.storage.put(key, raw)
    ds = Dataset(id=ds_id, owner_hash=owner_h, display_name=safe_display_name(file.filename), kind="membership", sha256=sha256_bytes(raw), size_bytes=len(raw),
                 n_rows=mem.report["rows_received"], n_columns=3, storage_path=key, expires_at=utcnow() + timedelta(days=state.settings.retention_days))
    with state.db.Session() as s:
        s.add(ds)
        s.add(AuditLog(owner_hash=owner_h, action="membership_uploaded", object_id=ds_id, detail=f"{len(raw)} bytes, {mem.report['n_symbols']} symbols"))
        s.commit()
    return {"dataset": _dataset_out(ds), "report": mem.report}


class ValidateRequest(BaseModel):
    kind: Literal["trades", "ohlcv", "returns", "signals"]
    mapping: dict[str, str | None] = Field(default_factory=dict)
    percent: bool | None = None


@app.post("/api/v1/datasets/{ds_id}/validate")
def validate_dataset(ds_id: str, body: ValidateRequest, owner_h: str = Depends(owner)) -> dict[str, Any]:
    with state.db.Session() as s:
        ds = _get_dataset(s, ds_id, owner_h)
        if not ds.storage_path:
            raise HTTPException(410, "The raw file has been deleted under the retention policy.")
        if ds.kind == "trials":
            raise HTTPException(422, "Trial grids are validated when uploaded; attach them to an audit with trial_dataset_id.")
        if ds.kind == "membership":
            raise HTTPException(422, "Membership files are validated when uploaded; attach them to an audit with membership_dataset_id.")
        raw = _read(ds)
    try:
        ing = ingestion.ingest(raw, body.kind)
    except ingestion.IngestionError as e:
        raise HTTPException(422, str(e)) from e
    mapping = {**ing.mapping, **body.mapping}
    for k, v in mapping.items():
        if v is not None and v not in ing.frame.columns:
            raise HTTPException(422, f"Column '{v}' mapped to '{k}' does not exist in the file.")
    try:
        if body.kind == "trades":
            clean, rep = validation.validate_trades(ing.frame, mapping)
        elif body.kind == "ohlcv":
            clean, rep = validation.validate_ohlcv(ing.frame, mapping)
        elif body.kind == "signals":
            clean, rep = validation.validate_signals(ing.frame, mapping)
        else:
            clean, rep = validation.validate_returns(ing.frame, mapping, body.percent)
    except validation.ValidationError as e:
        raise HTTPException(422, str(e)) from e
    out = rep.to_dict()
    idx = clean.index if body.kind != "trades" else clean["entry_time"]
    out["span"] = {"start": str(idx.min()) if len(clean) else None, "end": str(idx.max()) if len(clean) else None}
    return {"mapping": mapping, "report": out}


@app.delete("/api/v1/datasets/{ds_id}", status_code=204)
def delete_dataset(ds_id: str, owner_h: str = Depends(owner)) -> Response:
    with state.db.Session() as s:
        ds = _get_dataset(s, ds_id, owner_h)
        if ds.storage_path:
            delete_raw(state.storage, ds.storage_path)
        s.delete(ds)  # cascades to analyses and share links
        s.add(AuditLog(owner_hash=owner_h, action="dataset_deleted", object_id=ds_id))
        s.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ analyses

class AnalysisRequest(BaseModel):
    dataset_id: str
    kind: Literal["trades", "ohlcv", "returns", "signals"]
    name: str = Field("Untitled audit", max_length=200)
    mapping: dict[str, str | None] = Field(default_factory=dict)
    config: AnalysisConfig = Field(default_factory=AnalysisConfig)
    benchmark_dataset_id: str | None = None
    trial_dataset_id: str | None = None
    membership_dataset_id: str | None = None
    live_dataset_id: str | None = None
    percent: bool | None = None


WORKFLOW = {"trades": "trade_audit", "ohlcv": "strategy_audit", "returns": "returns_audit", "signals": "ml_signal_audit"}


def _queue(owner_h: str, body: AnalysisRequest, synthetic: bool = False, extra: dict[str, Any] | None = None) -> Analysis:
    if body.kind == "ohlcv" and body.config.strategy is None:
        raise HTTPException(422, "OHLCV analysis requires a strategy configuration.")
    if body.config.pbo_blocks % 2:
        raise HTTPException(422, "pbo_blocks must be even.")
    with state.db.Session() as s:
        ds = _get_dataset(s, body.dataset_id, owner_h)
        if state.settings.demo_mode and not (synthetic or ds.synthetic):
            raise HTTPException(403, DEMO_UPLOAD_MESSAGE)
        if ds.kind == "trials":
            raise HTTPException(422, "A trial grid cannot be audited on its own; attach it to a trade or returns audit with trial_dataset_id.")
        if ds.kind == "membership":
            raise HTTPException(422, "A membership file cannot be audited on its own; attach it to a multi-symbol OHLCV or ML-signal audit with membership_dataset_id.")
        if body.membership_dataset_id:
            if body.kind not in ("ohlcv", "signals"):
                raise HTTPException(422, "A membership file applies to multi-symbol OHLCV audits and ML-signal panels.")
            mds = _get_dataset(s, body.membership_dataset_id, owner_h)
            if mds.kind != "membership":
                raise HTTPException(422, "membership_dataset_id must refer to an uploaded membership file.")
            if not mds.storage_path:
                raise HTTPException(410, "The membership file has been deleted under the retention policy.")
        if not ds.storage_path:
            raise HTTPException(410, "The raw file has been deleted under the retention policy.")
        if body.benchmark_dataset_id:
            if body.kind == "signals":
                raise HTTPException(422, "A benchmark applies to performance audits, not to ML-signal audits.")
            bds = _get_dataset(s, body.benchmark_dataset_id, owner_h)
            if bds.kind in ("trials", "membership"):
                raise HTTPException(422, "benchmark_dataset_id must refer to an uploaded return series.")
            if not bds.storage_path:
                raise HTTPException(410, "The benchmark file has been deleted under the retention policy.")
        if body.live_dataset_id:
            if body.kind != "trades":
                raise HTTPException(422, "A live account file applies to trade-history audits only.")
            lds = _get_dataset(s, body.live_dataset_id, owner_h)
            if lds.kind != "trades":
                raise HTTPException(422, "live_dataset_id must refer to an uploaded trade history.")
            if not lds.storage_path:
                raise HTTPException(410, "The live account file has been deleted under the retention policy.")
        if body.trial_dataset_id:
            if body.kind == "ohlcv":
                raise HTTPException(422, "OHLCV audits build their own variant grid; a trial grid applies to trade and return audits.")
            if body.kind == "signals":
                raise HTTPException(422, "A trial grid applies to trade and return audits, not to ML-signal audits.")
            tds = _get_dataset(s, body.trial_dataset_id, owner_h)
            if tds.kind != "trials":
                raise HTTPException(422, "trial_dataset_id must refer to an uploaded trial grid.")
            if not tds.storage_path:
                raise HTTPException(410, "The trial grid file has been deleted under the retention policy.")
        active = s.scalar(select(func.count()).select_from(Analysis).where(Analysis.owner_hash == owner_h, Analysis.status.in_(["queued", "running"])))
        if active and active >= state.settings.max_jobs_per_owner:
            raise HTTPException(429, "You already have analyses running. Wait for them to finish.")
        queued = s.scalar(select(func.count()).select_from(Analysis).where(Analysis.status == "queued")) or 0
        if queued >= state.settings.max_queued_jobs:
            raise HTTPException(503, "The server is busy with other audits. Please try again in a few minutes.", headers={"Retry-After": "120"})
        req = body.model_dump(mode="json") | {"dataset_name": ds.display_name, "synthetic": synthetic or ds.synthetic} | (extra or {})
        a = Analysis(owner_hash=owner_h, dataset_id=ds.id, benchmark_dataset_id=body.benchmark_dataset_id, name=body.name, workflow=WORKFLOW[body.kind], request_json=req)
        s.add(a)
        s.commit()
    state.jobs.submit(a.id)
    return a


@app.post("/api/v1/analyses", status_code=202)
def create_analysis(body: AnalysisRequest, owner_h: str = Depends(owner)) -> dict[str, Any]:
    return summarize(_queue(owner_h, body))


@app.get("/api/v1/analyses")
def list_analyses(owner_h: str = Depends(owner)) -> list[dict[str, Any]]:
    with state.db.Session() as s:
        return [summarize(a) for a in s.scalars(select(Analysis).where(Analysis.owner_hash == owner_h).order_by(Analysis.created_at.desc()).limit(200))]


def _get_analysis(s, a_id: str, owner_h: str) -> Analysis:  # noqa: ANN001
    a = s.get(Analysis, a_id)
    if a is None or a.owner_hash != owner_h:
        raise HTTPException(404, "Analysis not found.")
    return a


@app.get("/api/v1/analyses/{a_id}")
def get_analysis(a_id: str, owner_h: str = Depends(owner)) -> dict[str, Any]:
    with state.db.Session() as s:
        a = _get_analysis(s, a_id, owner_h)
        return summarize(a) | {"result": a.result, "request": a.request_json}


@app.delete("/api/v1/analyses/{a_id}", status_code=204)
def delete_analysis(a_id: str, owner_h: str = Depends(owner)) -> Response:
    with state.db.Session() as s:
        s.delete(_get_analysis(s, a_id, owner_h))
        s.add(AuditLog(owner_hash=owner_h, action="analysis_deleted", object_id=a_id))
        _forget_pdfs(a_id)
        s.commit()
    return Response(status_code=204)


_pdf_cache: OrderedDict[tuple[str, str, str, bool], bytes] = OrderedDict()
_pdf_lock = threading.Lock()


def _cached_pdf(a: Analysis, redacted: bool) -> bytes:
    """Render a report PDF once and keep the most recent ones in memory. A finished result never
    changes, so the analysis ID, finish time and name identify the PDF exactly."""
    key = (a.id, a.finished_at.isoformat() if a.finished_at else "", a.name, redacted)
    with _pdf_lock:
        if key in _pdf_cache:
            _pdf_cache.move_to_end(key)
            return _pdf_cache[key]
    result = a.result or {}
    pdf = render_pdf(_redact(result) if redacted else result, a.name)
    if state.settings.pdf_cache_entries > 0:
        with _pdf_lock:
            _pdf_cache[key] = pdf
            while len(_pdf_cache) > state.settings.pdf_cache_entries:
                _pdf_cache.popitem(last=False)
    return pdf


def _forget_pdfs(a_id: str) -> None:
    with _pdf_lock:
        for k in [k for k in _pdf_cache if k[0] == a_id]:
            del _pdf_cache[k]


def _pdf_response(a: Analysis) -> Response:
    if a.status != "completed" or not a.has_result:
        raise HTTPException(409, "Analysis is not complete.")
    pdf = _cached_pdf(a, redacted=False)
    fname = f"backtest-autopsy-{a.id[:8]}.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{fname}"'})


MAX_FEEDBACK_PER_DAY = 500  # a full day of spam stays under about 1 MB of the free database


class FeedbackRequest(BaseModel):
    useful: bool
    message: str = Field(default="", max_length=1000)


@app.post("/api/v1/analyses/{a_id}/feedback", status_code=204)
def send_feedback(a_id: str, body: FeedbackRequest, owner_h: str = Depends(owner)) -> Response:
    """Store one answer per audit, without recording whose it is or which audit it was about."""
    if state.settings.demo_mode:
        raise HTTPException(403, "Feedback is switched off on this public demo, so no visitor data is stored here.")
    message = body.message.replace("\x00", "").strip() or None  # PostgreSQL refuses NUL characters
    today = utcnow().date().isoformat()
    with state.db.Session() as s:
        a = _get_analysis(s, a_id, owner_h)
        if a.status != "completed":
            raise HTTPException(409, "Feedback can be sent once the audit has completed.")
        if (s.scalar(select(func.count()).select_from(Feedback).where(Feedback.day == today)) or 0) >= MAX_FEEDBACK_PER_DAY:
            raise HTTPException(503, "Feedback is full for today. Please try again tomorrow.")
        # Conditional update, so two quick clicks cannot both be stored.
        hit = s.execute(update(Analysis).where(Analysis.id == a_id, Analysis.feedback_sent.is_(False)).values(feedback_sent=True))
        if not getattr(hit, "rowcount", 0):
            raise HTTPException(409, "Feedback for this audit has already been sent.")
        s.add(Feedback(day=today, useful=body.useful, message=message, workflow=a.workflow, sample=bool((a.request_json or {}).get("synthetic"))))
        s.commit()
    return Response(status_code=204)


@app.get("/api/v1/compare")
def compare_analyses(ids: str, owner_h: str = Depends(owner)) -> dict[str, Any]:
    """Compare 2 to 4 of the caller's completed audits. ``ids`` is comma-separated."""
    wanted = list(dict.fromkeys(i.strip() for i in ids.split(",") if i.strip()))
    if not 2 <= len(wanted) <= 4:
        raise HTTPException(422, "Choose between two and four audits to compare.")
    items = []
    with state.db.Session() as s:
        for i in wanted:
            a = s.get(Analysis, i)
            if a is None or a.owner_hash != owner_h:
                raise HTTPException(404, "Analysis not found.")
            if a.status != "completed" or not a.has_result:
                raise HTTPException(409, f"Audit '{a.name}' has not completed.")
            items.append((a, a.result))
    return build_comparison(items)


@app.get("/api/v1/analyses/{a_id}/report.pdf")
def analysis_pdf(a_id: str, owner_h: str = Depends(owner)) -> Response:
    with state.db.Session() as s:
        return _pdf_response(_get_analysis(s, a_id, owner_h))


@app.post("/api/v1/analyses/{a_id}/share", status_code=201)
def share_analysis(a_id: str, owner_h: str = Depends(owner)) -> dict[str, Any]:
    with state.db.Session() as s:
        a = _get_analysis(s, a_id, owner_h)
        if a.status != "completed":
            raise HTTPException(409, "Only completed analyses can be shared.")
        tok = new_token()
        exp = utcnow() + timedelta(days=state.settings.share_link_days)
        s.add(ShareLink(token_hash=hash_token(tok), analysis_id=a.id, expires_at=exp))
        s.add(AuditLog(owner_hash=owner_h, action="share_created", object_id=a.id))
        s.commit()
    return {"token": tok, "url": f"{state.settings.public_base_url}/shared/{tok}", "expires_at": exp.isoformat(),
            "note": "The link shows results and charts only. Raw uploaded data is never exposed through share links."}


@app.delete("/api/v1/analyses/{a_id}/share", status_code=204)
def revoke_shares(a_id: str, owner_h: str = Depends(owner)) -> Response:
    with state.db.Session() as s:
        a = _get_analysis(s, a_id, owner_h)
        for sh in a.shares:
            sh.revoked = True
        s.commit()
    return Response(status_code=204)


def _shared(s, token: str) -> Analysis:  # noqa: ANN001
    sh = s.get(ShareLink, hash_token(token))
    if sh is None or sh.revoked or sh.expires_at.replace(tzinfo=sh.expires_at.tzinfo or utcnow().tzinfo) < utcnow():
        raise HTTPException(404, "Shared report not found or expired.")
    return sh.analysis


def _redact(result: dict[str, Any]) -> dict[str, Any]:
    r = dict(result)
    dq = dict(r.get("data_quality") or {})
    dq["issues"] = [{k: v for k, v in i.items() if k != "message"} | {"message": i.get("code")} for i in dq.get("issues", [])]
    r["data_quality"] = dq
    m = dict(r.get("meta") or {})
    m.pop("dataset_name", None)
    m.pop("column_mapping", None)
    r["meta"] = m
    return r


@app.get("/api/v1/shared/{token}")
def get_shared(token: str) -> dict[str, Any]:
    with state.db.Session() as s:
        a = _shared(s, token)
        return {"id": a.id, "name": a.name, "workflow": a.workflow, "result": _redact(a.result or {})}


@app.get("/api/v1/shared/{token}/report.pdf")
def shared_pdf(token: str) -> Response:
    with state.db.Session() as s:
        a = _shared(s, token)
        if not a.has_result:
            raise HTTPException(404, "Not available.")
        pdf = _cached_pdf(a, redacted=True)
        return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="backtest-autopsy-shared.pdf"'})


# ------------------------------------------------------------------ samples and dashboard

@app.get("/api/v1/samples")
def list_samples() -> list[dict[str, Any]]:
    return [{"id": s.id, "title": s.title, "description": s.description, "expected_story": s.expected_story, "kind": s.kind, "filename": s.filename, "synthetic": True, "has_membership": s.membership is not None} for s in SAMPLES.values()]


@app.get("/api/v1/samples/{sid}/membership.csv")
def sample_membership_file(sid: str) -> Response:
    raw = sample_membership_csv(sid) if sid in SAMPLES else None
    if raw is None:
        raise HTTPException(404, "This sample has no membership file.")
    return Response(raw, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{SAMPLES[sid].filename.replace(".csv", "_membership.csv")}"', "Cache-Control": "public, max-age=86400"})


@app.get("/api/v1/samples/{sid}/csv")
def sample_file(sid: str) -> Response:
    if sid not in SAMPLES:
        raise HTTPException(404, "Unknown sample.")
    return Response(sample_csv(sid), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{SAMPLES[sid].filename}"', "Cache-Control": "public, max-age=86400"})


@lru_cache(maxsize=None)
def _sample_profile(sid: str) -> tuple[str, int, int, str]:
    """Kind, rows, columns and SHA-256 of a sample file: fixed for a given engine, so parsed once."""
    raw = sample_csv(sid)
    ing = ingestion.ingest(raw, SAMPLES[sid].kind)
    return ing.kind, int(len(ing.frame)), int(ing.frame.shape[1]), sha256_bytes(raw)


_stored_lock = threading.Lock()


def _ensure_shared(key: str, raw: bytes) -> None:
    """Write a shared sample file once per storage backend and process (a restart re-writes it,
    which is harmless: the bytes are identical)."""
    with _stored_lock:
        if key in state.stored_samples:
            return
    state.storage.put(key, raw)
    with _stored_lock:
        state.stored_samples.add(key)


def _sample_dataset(owner_h: str, sid: str) -> tuple[Dataset, str | None]:
    """A dataset row (and membership row) for this visitor that points at the shared sample file."""
    smp = SAMPLES[sid]
    raw = sample_csv(sid)
    kind, n_rows, n_cols, sha = _sample_profile(sid)
    key = shared_sample_key(sid, sha)
    _ensure_shared(key, raw)
    exp = utcnow() + timedelta(days=state.settings.retention_days)
    ds = Dataset(id=new_id(), owner_hash=owner_h, display_name=smp.filename, kind=kind, sha256=sha, size_bytes=len(raw), n_rows=n_rows,
                 n_columns=n_cols, storage_path=key, synthetic=True, expires_at=exp)
    rows: list[Any] = [ds, AuditLog(owner_hash=owner_h, action="dataset_uploaded", object_id=ds.id, detail=f"sample {sid}")]
    mem_id = None
    mraw = sample_membership_csv(sid)
    if mraw is not None:
        msha = sha256_bytes(mraw)
        mkey = shared_sample_key(sid, msha, "-membership")
        _ensure_shared(mkey, mraw)
        mem_id = new_id()
        rows.append(Dataset(id=mem_id, owner_hash=owner_h, display_name=smp.filename.replace(".csv", "_membership.csv"), kind="membership", sha256=msha,
                            size_bytes=len(mraw), n_rows=mraw.count(b"\n") - 1, n_columns=3, storage_path=mkey, synthetic=True, expires_at=exp))
    with state.db.Session() as s:
        s.add_all(rows)
        s.commit()
    return ds, mem_id


@app.post("/api/v1/samples/{sid}/run", status_code=202)
def run_sample(sid: str, owner_h: str = Depends(owner)) -> dict[str, Any]:
    if sid not in SAMPLES:
        raise HTTPException(404, "Unknown sample.")
    smp = SAMPLES[sid]
    ds, mem_id = _sample_dataset(owner_h, sid)
    body = AnalysisRequest(dataset_id=ds.id, kind=smp.kind, name=smp.title, config=AnalysisConfig.model_validate(smp.config), membership_dataset_id=mem_id)  # type: ignore[arg-type]
    reused = _reuse_sample_result(owner_h, sid, ds, body)
    if reused is not None:
        return summarize(reused)
    return summarize(_queue(owner_h, body, synthetic=True, extra={"sample_id": sid}))


def _store_blob(text: str) -> str:
    """Store a synthetic sample result once, keyed by its SHA-256; concurrent callers converge."""
    key = sha256_bytes(text.encode())
    with state.db.Session() as s:
        if s.get(ResultBlob, key) is None:
            s.add(ResultBlob(id=key, text=text))
            try:
                s.commit()
            except IntegrityError:  # another request stored it first
                s.rollback()
    return key


def _reuse_sample_result(owner_h: str, sid: str, ds: Dataset, body: AnalysisRequest) -> Analysis | None:
    """Copy a finished run of the same sample instead of recomputing it.

    A sample audit is fully deterministic: the same file (SHA-256), the same effective configuration
    (hash, including the server's probe cap) and the same engine version reproduce every number. Only
    runs started through this endpoint (``sample_id`` in the request) qualify, so a user's own audit
    of a sample file with extra inputs (benchmark, grid) is never reused. The copy says so in its
    metadata, keeps the original generation time and has a new analysis ID owned by this visitor.
    """
    if not state.settings.reuse_sample_results:
        return None
    cfg = body.config
    cap = state.settings.ml_probe_max_rows
    if cap and cfg.ml_probe_max_rows > cap:
        cfg = cfg.model_copy(update={"ml_probe_max_rows": cap})
    h = config_hash(cfg.model_dump(mode="json"))
    with state.db.Session() as s:
        # Candidates are read without their results (hundreds of KB each); only the chosen one is loaded.
        q = (select(Analysis.id, Analysis.request_json).join(Dataset, Analysis.dataset_id == Dataset.id)
             .where(Analysis.status == "completed", Analysis.config_hash == h, Analysis.engine_version == ENGINE_VERSION,
                    or_(Analysis.result_text.is_not(None), Analysis.result_blob_id.is_not(None)), Dataset.sha256 == ds.sha256, Dataset.synthetic.is_(True))
             .order_by(Analysis.finished_at.desc()).limit(20))
        src_id = next((i for i, rj in s.execute(q) if (rj or {}).get("sample_id") == sid), None)
        src = s.get(Analysis, src_id) if src_id else None
        if src is None or not src.has_result:
            return None
        blob_id = src.result_blob_id or _store_blob(src.result_text or "")
        a = Analysis(owner_hash=owner_h, dataset_id=ds.id, name=body.name, workflow=WORKFLOW[body.kind],
                     request_json=body.model_dump(mode="json") | {"dataset_name": ds.display_name, "synthetic": True, "sample_id": sid, "reused_from_run": True})
        a.id = new_id()
        # One shared copy of the (synthetic) result instead of about 400 KB per visitor; the per-run
        # fields (analysis ID, file name, reuse note) are applied when the result is read.
        a.result_blob_id = blob_id
        a.status, a.stage, a.progress, a.finished_at = "completed", "completed", 1.0, utcnow()
        a.config_hash, a.engine_version = src.config_hash, src.engine_version
        a.outcome_label, a.composite_score, a.coverage = src.outcome_label, src.composite_score, src.coverage
        a.n_concerns, a.data_quality_score = src.n_concerns, src.data_quality_score
        s.add(a)
        s.add(AuditLog(owner_hash=owner_h, action="analysis_completed", object_id=a.id, detail="sample result reused from an identical run"))
        s.commit()
        s.refresh(a)
        s.expunge(a)
    return a


@app.get("/api/v1/stats")
def stats(owner_h: str = Depends(owner)) -> dict[str, Any]:
    with state.db.Session() as s:
        rows = list(s.scalars(select(Analysis).where(Analysis.owner_hash == owner_h)))
        n_ds = s.scalar(select(func.count()).select_from(Dataset).where(Dataset.owner_hash == owner_h)) or 0
    done = [a for a in rows if a.status == "completed"]
    labels: dict[str, int] = {}
    for a in done:
        labels[a.outcome_label or "unknown"] = labels.get(a.outcome_label or "unknown", 0) + 1
    dq = [a.data_quality_score for a in done if a.data_quality_score is not None]
    return {
        "total_audits": len(rows), "completed_audits": len(done), "datasets": int(n_ds),
        "strategies_analyzed": len({(a.request_json or {}).get("dataset_name") for a in done}),
        "average_data_quality": float(np.mean(dq)) if dq else None,
        "major_findings": int(sum(a.n_concerns or 0 for a in done)),
        "outcomes": labels,
    }


# ------------------------------------------------------------------ access key (cross-device access)

class AccessKeyBody(BaseModel):
    key: str = Field(min_length=40, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")


def _set_owner_cookie(response: Response, token: str) -> None:
    response.set_cookie(OWNER_COOKIE, token, max_age=365 * 86400, httponly=True, samesite="lax", secure=state.settings.cookie_secure, path="/")


def _owner_counts(s: Any, owner_h: str) -> dict[str, int]:
    n_a = s.scalar(select(func.count()).select_from(Analysis).where(Analysis.owner_hash == owner_h)) or 0
    n_d = s.scalar(select(func.count()).select_from(Dataset).where(Dataset.owner_hash == owner_h)) or 0
    return {"analyses": int(n_a), "datasets": int(n_d)}


@app.post("/api/v1/access-key/reveal")
def reveal_access_key(request: Request, response: Response) -> dict[str, Any]:
    """Return this browser's access key so the owner can open their audits on another device.

    POST (not GET) so it is never prefetched or cached; the response is marked no-store."""
    token = owner_token(request, response, state.settings.cookie_secure)
    with state.db.Session() as s:
        counts = _owner_counts(s, hash_token(token))
    return {"key": token, **counts}


@app.post("/api/v1/access-key/use")
def use_access_key(body: AccessKeyBody, response: Response) -> dict[str, Any]:
    """Switch this browser to another device's access key. Refused if the key holds no data, so a
    mistyped key cannot silently show an empty workspace."""
    h = hash_token(body.key)
    with state.db.Session() as s:
        counts = _owner_counts(s, h)
        if counts["analyses"] == 0 and counts["datasets"] == 0:
            raise HTTPException(404, "No audits or files are stored under that access key. Check it and try again.")
        s.add(AuditLog(owner_hash=h, action="access_key_used"))
        s.commit()
    _set_owner_cookie(response, body.key)
    return counts


@app.post("/api/v1/access-key/rotate")
def rotate_access_key(request: Request, response: Response) -> dict[str, Any]:
    """Issue a new access key and move every dataset and analysis to it. The old key, and any
    copy of it on another device, stops working immediately."""
    old_h = owner_hash(request, response, state.settings.cookie_secure)
    token = new_token()
    new_h = hash_token(token)
    with state.db.Session() as s:
        s.execute(update(Dataset).where(Dataset.owner_hash == old_h).values(owner_hash=new_h))
        s.execute(update(Analysis).where(Analysis.owner_hash == old_h).values(owner_hash=new_h))
        s.add(AuditLog(owner_hash=new_h, action="access_key_rotated"))
        s.commit()
        counts = _owner_counts(s, new_h)
    _set_owner_cookie(response, token)
    return {"key": token, **counts}


@app.delete("/api/v1/me", status_code=204)
def delete_everything(owner_h: str = Depends(owner)) -> Response:
    """Delete every dataset, analysis and share link belonging to this browser."""
    with state.db.Session() as s:
        for ds in s.scalars(select(Dataset).where(Dataset.owner_hash == owner_h)):
            if ds.storage_path:
                delete_raw(state.storage, ds.storage_path)
            s.delete(ds)
        for a in s.scalars(select(Analysis).where(Analysis.owner_hash == owner_h)):
            _forget_pdfs(a.id)  # cached PDFs are only reachable through the row, but free them now
            s.delete(a)
        s.add(AuditLog(owner_hash=owner_h, action="all_data_deleted"))
        s.commit()
    return Response(status_code=204)
