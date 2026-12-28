"""Background analysis jobs: DB-backed status, in-process worker pool, stage-based progress."""

from __future__ import annotations

import json
import logging
import os
import secrets
import socket
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any

from autopsy_engine import ingestion, membership, trials, validation
from autopsy_engine.autopsy import load_live, run_ml_audit, run_returns_audit, run_strategy_audit, run_trade_audit
from autopsy_engine.schemas import AnalysisConfig
from sqlalchemy import delete, or_, select, update

from backtest_autopsy.db import Analysis, AuditLog, Database, Dataset, Feedback, RateHit, ResultBlob, utcnow
from backtest_autopsy.storage import Storage, StorageError, delete_raw, read_raw

log = logging.getLogger("backtest_autopsy.jobs")


class JobInputError(RuntimeError):
    """A problem with the user's inputs, safe to show to the user."""


class JobRunner:
    """Claims queued analyses from the database and runs them on a local thread pool.

    The database is the queue, so any number of API or worker processes can share it: a job is
    claimed with a conditional UPDATE (``status = 'queued'``) that only one claimer can win.
    Running jobs send a heartbeat; a job whose worker stops sending one for ``stale_seconds`` is
    put back in the queue once and failed on the second loss, so a job that crashes its worker
    cannot loop forever.

    With ``idle_poll_seconds`` set, a runner that has seen no queued or running job for
    ``idle_after_seconds`` looks at the database only that often, so a database that bills by
    active time (Neon) can suspend. ``submit`` still starts a job at once, but only in this
    process: leave it unset when another process queues the jobs.
    """

    def __init__(self, db: Database, max_workers: int, storage: Storage, *, stale_seconds: int = 120,
                 poll_seconds: float = 1.0, max_attempts: int = 2, start: bool = True, ml_probe_max_rows: int | None = None,
                 timeout_seconds: int | None = None, idle_poll_seconds: float | None = None, idle_after_seconds: float = 600.0) -> None:
        self.db = db
        self.storage = storage
        self.max_workers = max(1, max_workers)
        self.stale_seconds = stale_seconds
        self.poll_seconds = poll_seconds
        self.max_attempts = max_attempts
        self.ml_probe_max_rows = ml_probe_max_rows
        self.timeout_seconds = timeout_seconds
        self.idle_poll_seconds = idle_poll_seconds
        # Never idle before a job interrupted by a restart has gone stale and can be retried.
        self.idle_after_seconds = max(idle_after_seconds, 2.0 * stale_seconds) if idle_poll_seconds else idle_after_seconds
        self._deadlines: dict[str, float] = {}
        self.worker_id = f"{socket.gethostname()[:30]}-{os.getpid()}-{secrets.token_hex(4)}"
        self.pool = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="autopsy")
        self._slots = threading.Semaphore(self.max_workers)
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._mine: set[str] = set()
        self._mine_lock = threading.Lock()
        self._threads: list[threading.Thread] = []
        if start:
            self.start()

    # -------------------------------------------------------------- lifecycle

    def start(self) -> None:
        for target, name in ((self._dispatch_loop, "autopsy-dispatch"), (self._heartbeat_loop, "autopsy-heartbeat")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def submit(self, analysis_id: str) -> None:  # noqa: ARG002 - the row is already queued
        """Wake the dispatcher; the job itself is already queued in the database."""
        self._wake.set()

    # -------------------------------------------------------------- queue

    def claim_next(self) -> str | None:
        """Claim the oldest queued analysis for this worker, or return None."""
        # Losing a race means another worker claimed that row, so the queue shrank; keep going
        # until a claim succeeds or nothing is queued (bounded only as a guard against a broken DB).
        for _ in range(1000):
            with self.db.Session() as s:
                aid = s.scalar(select(Analysis.id).where(Analysis.status == "queued").order_by(Analysis.created_at).limit(1))
                if aid is None:
                    return None
                now = utcnow()
                # RETURNING names the row this statement actually changed, so the outcome does not depend on
                # the driver's rowcount (which the ORM's session synchronisation can obscure).
                res = s.execute(
                    update(Analysis)
                    .where(Analysis.id == aid, Analysis.status == "queued")
                    .values(status="running", stage="starting", worker_id=self.worker_id, heartbeat_at=now, attempts=Analysis.attempts + 1)
                    .returning(Analysis.id)
                    .execution_options(synchronize_session=False)
                )
                won = res.scalar_one_or_none() == aid
                s.commit()
                if won:
                    return aid
        return None

    def reap_stale(self) -> dict[str, int]:
        """Re-queue (once) or fail running jobs whose worker has stopped sending heartbeats."""
        cutoff = utcnow() - timedelta(seconds=self.stale_seconds)
        requeued = failed = 0
        with self.db.Session() as s:
            stale = list(s.scalars(select(Analysis).where(
                Analysis.status == "running",
                or_(Analysis.heartbeat_at.is_(None), Analysis.heartbeat_at < cutoff))))
            for a in stale:
                if a.worker_id == self.worker_id and a.id in self._mine:
                    continue  # ours and still running: the heartbeat is merely late
                if (a.attempts or 0) < self.max_attempts:
                    a.status, a.stage, a.progress, a.worker_id = "queued", "queued (retry after a server stopped)", 0.0, None
                    requeued += 1
                else:
                    a.status, a.stage, a.finished_at = "failed", "failed", utcnow()
                    a.error = "Interrupted twice by a server stopping. Please re-run; if it happens again the file may be too large for this server."
                    failed += 1
            s.commit()
        if requeued:
            self._wake.set()
        return {"requeued": requeued, "failed": failed}

    def _dispatch_loop(self) -> None:
        last_reap = 0.0
        last_active = time.monotonic()
        while not self._stop.is_set():
            try:
                if time.monotonic() - last_reap > max(5.0, self.stale_seconds / 4):
                    self.reap_stale()
                    last_reap = time.monotonic()
                while self._slots.acquire(blocking=False):
                    aid = self.claim_next()
                    if aid is None:
                        self._slots.release()
                        break
                    with self._mine_lock:
                        self._mine.add(aid)
                    self.pool.submit(self._run_claimed, aid)
                wait = self.poll_seconds
                if self.idle_poll_seconds and time.monotonic() - last_active > self.idle_after_seconds:
                    if self._has_unfinished():
                        last_active = time.monotonic()
                    else:
                        wait = max(self.poll_seconds, self.idle_poll_seconds)
            except Exception:  # noqa: BLE001 - the loop must survive database hiccups
                log.exception("job dispatcher error")
                wait = self.poll_seconds
            if self._wake.wait(wait):
                last_active = time.monotonic()
            self._wake.clear()

    def _has_unfinished(self) -> bool:
        with self.db.Session() as s:
            return s.scalar(select(Analysis.id).where(Analysis.status.in_(("queued", "running"))).limit(1)) is not None

    def _heartbeat_loop(self) -> None:
        interval = max(1.0, self.stale_seconds / 4)
        while not self._stop.wait(interval):
            with self._mine_lock:
                ids = list(self._mine)
            if not ids:
                continue
            try:
                with self.db.Session() as s:
                    s.execute(update(Analysis).where(Analysis.id.in_(ids), Analysis.worker_id == self.worker_id, Analysis.status == "running").values(heartbeat_at=utcnow()))
                    s.commit()
            except Exception:  # noqa: BLE001
                log.exception("heartbeat error")

    def _run_claimed(self, analysis_id: str) -> None:
        try:
            self._run(analysis_id)
        finally:
            with self._mine_lock:
                self._mine.discard(analysis_id)
            self._slots.release()
            self._wake.set()

    def _stage(self, analysis_id: str, stage: str, progress: float, status: str = "running") -> None:
        deadline = self._deadlines.get(analysis_id)
        if deadline is not None and time.monotonic() > deadline:
            mins = round((self.timeout_seconds or 0) / 60)
            raise JobInputError(f"The audit ran for more than {mins} minutes on this server and was stopped. "
                                "Try a shorter file, fewer simulations or a smaller parameter grid.")
        with self.db.Session() as s:
            a = s.get(Analysis, analysis_id)
            if a is None or a.worker_id != self.worker_id:
                return
            a.stage, a.progress, a.status, a.heartbeat_at = stage, progress, status, utcnow()
            s.commit()

    def _run(self, analysis_id: str) -> None:
        if self.timeout_seconds:
            self._deadlines[analysis_id] = time.monotonic() + self.timeout_seconds
        try:
            with self.db.Session() as s:
                a = s.get(Analysis, analysis_id)
                if a is None:
                    return
                req = dict(a.request_json)
                ds = s.get(Dataset, a.dataset_id)
                bench_ds = s.get(Dataset, a.benchmark_dataset_id) if a.benchmark_dataset_id else None
                if ds is None or not ds.storage_path:
                    raise JobInputError("Dataset file is no longer available (deleted or expired).")
                key, sha, kind = ds.storage_path, ds.sha256, req.get("kind") or ds.kind
                bench_key = bench_ds.storage_path if bench_ds and bench_ds.storage_path else None
                trial_ds = s.get(Dataset, req["trial_dataset_id"]) if req.get("trial_dataset_id") else None
                if req.get("trial_dataset_id") and (trial_ds is None or not trial_ds.storage_path):
                    raise JobInputError("The attached trial grid is no longer available (deleted or expired).")
                trial_key = trial_ds.storage_path if trial_ds else None
                mem_ds = s.get(Dataset, req["membership_dataset_id"]) if req.get("membership_dataset_id") else None
                if req.get("membership_dataset_id") and (mem_ds is None or not mem_ds.storage_path):
                    raise JobInputError("The attached membership file is no longer available (deleted or expired).")
                mem_key = mem_ds.storage_path if mem_ds else None
                live_ds = s.get(Dataset, req["live_dataset_id"]) if req.get("live_dataset_id") else None
                if req.get("live_dataset_id") and (live_ds is None or not live_ds.storage_path):
                    raise JobInputError("The attached live account file is no longer available (deleted or expired).")
                live_key = live_ds.storage_path if live_ds else None
            self._stage(analysis_id, "reading file", 0.1)
            raw = self._read(key, "uploaded file")
            cfg = AnalysisConfig.model_validate(req.get("config") or {})
            if self.ml_probe_max_rows and cfg.ml_probe_max_rows > self.ml_probe_max_rows:
                cfg = cfg.model_copy(update={"ml_probe_max_rows": self.ml_probe_max_rows})
            ing = ingestion.ingest(raw, kind)
            mapping = {**ing.mapping, **(req.get("mapping") or {})}
            bench = None
            if bench_key:
                try:
                    b_ing = ingestion.ingest(self._read(bench_key, "benchmark file"), "returns")
                    bdf, _ = validation.validate_returns(b_ing.frame, {**b_ing.mapping, **(req.get("benchmark_mapping") or {})})
                except (ValueError, ingestion.IngestionError, validation.ValidationError) as exc:
                    raise JobInputError(f"Benchmark file: {exc}") from exc
                bench = bdf["return"]
            grid = None
            if trial_key:
                self._stage(analysis_id, "validating trial grid", 0.2)
                grid = trials.parse_trial_matrix(self._read(trial_key, "trial grid"))
            members = None
            if mem_key:
                self._stage(analysis_id, "reading index membership", 0.22)
                members = membership.parse_membership(self._read(mem_key, "membership file"))
            live = None
            if live_key:
                self._stage(analysis_id, "reading live account", 0.24)
                try:
                    live = load_live(self._read(live_key, "live account file"))
                except (ValueError, ingestion.IngestionError, validation.ValidationError) as exc:
                    raise JobInputError(f"Live account file: {exc}") from exc
            self._stage(analysis_id, "validating data", 0.25)
            if kind == "trades":
                clean, rep = validation.validate_trades(ing.frame, mapping)
                self._stage(analysis_id, "running trade audit", 0.45)
                out = run_trade_audit(clean, rep.to_dict(), cfg, sha, benchmark=bench, grid=grid, platform=ing.platform_stats, live=live)
            elif kind == "ohlcv":
                clean, rep = validation.validate_ohlcv(ing.frame, mapping)
                self._stage(analysis_id, "simulating strategy and parameter grid", 0.45)
                out = run_strategy_audit(clean, rep.to_dict(), cfg, sha, benchmark=bench, members=members)
            elif kind == "signals":
                clean, rep = validation.validate_signals(ing.frame, mapping)
                self._stage(analysis_id, "measuring skill and probing for leakage", 0.45)
                out = run_ml_audit(clean, rep.to_dict(), cfg, sha, members=members)
            else:
                clean, rep = validation.validate_returns(ing.frame, mapping, req.get("percent"))
                if bench is not None:
                    clean = clean.assign(benchmark=bench.reindex(clean.index))
                self._stage(analysis_id, "running return-series audit", 0.45)
                out = run_returns_audit(clean, rep.to_dict(), cfg, sha, grid=grid)
            out["meta"]["analysis_id"] = analysis_id
            out["meta"]["column_mapping"] = mapping
            out["meta"]["ingestion"] = {"delimiter": ing.delimiter, "encoding": ing.encoding, "detected_kind": ing.kind, "kind_scores": ing.kind_scores,
                                        "warnings": ing.warnings, "source_format": ing.source_format, "source_label": ing.source_label,
                                        "source_rows": ing.source_rows}
            out["meta"]["dataset_name"] = req.get("dataset_name")
            out["meta"]["synthetic"] = bool(req.get("synthetic"))
            self._stage(analysis_id, "assembling report", 0.9)
            sc = out["scores"]
            with self.db.Session() as s:
                a = s.get(Analysis, analysis_id)
                if a is None or a.worker_id != self.worker_id:
                    return  # deleted, or reaped and handed to another worker
                a.result_text = json.dumps(out)
                a.status, a.stage, a.progress = "completed", "completed", 1.0
                a.finished_at = utcnow()
                a.config_hash = out["meta"]["config_hash_sha256"]
                a.engine_version = out["meta"]["engine_version"]
                a.outcome_label = sc["outcome_label"]
                a.composite_score = sc["composite"]
                a.coverage = sc["coverage"]
                a.n_concerns = sum(sc["counts"].get(k, 0) for k in ("critical", "high", "moderate"))
                a.data_quality_score = out["data_quality"].get("score")
                s.add(AuditLog(owner_hash=a.owner_hash, action="analysis_completed", object_id=analysis_id))
                s.commit()
        except (JobInputError, ValueError, ingestion.IngestionError, validation.ValidationError) as exc:
            self._fail(analysis_id, str(exc))
        except Exception as exc:  # noqa: BLE001 - recorded, never swallowed
            log.error("analysis %s failed: %s", analysis_id, traceback.format_exc())
            self._fail(analysis_id, f"Internal error during analysis ({type(exc).__name__}). The failure has been logged.")
        finally:
            self._deadlines.pop(analysis_id, None)

    def _read(self, key: str, what: str) -> bytes:
        try:
            return read_raw(self.storage, key)
        except StorageError as exc:
            # With local disk storage on a host whose disk is cleared on restart, the database can
            # outlive the file. Say so plainly instead of reporting an internal error.
            raise JobInputError(f"The {what} is no longer stored on the server (it may have been cleared when the service restarted). Please upload it again.") from exc

    def _fail(self, analysis_id: str, message: str) -> None:
        with self.db.Session() as s:
            a = s.get(Analysis, analysis_id)
            if a is None or a.worker_id != self.worker_id:
                return
            a.status, a.stage, a.error, a.finished_at = "failed", "failed", message, utcnow()
            s.commit()


FEEDBACK_DAYS = 365


def purge_expired(db: Database, result_days: int, storage: Storage) -> dict[str, int]:
    """Delete raw files past their expiry and analyses past result retention."""
    now = utcnow()
    files = analyses = 0
    with db.Session() as s:
        for ds in s.query(Dataset).filter(Dataset.expires_at < now, Dataset.storage_path.is_not(None)).all():
            try:
                delete_raw(storage, ds.storage_path)  # type: ignore[arg-type]
            except Exception:  # noqa: BLE001 - never let one file block the purge
                log.warning("could not remove %s", ds.id)
            ds.storage_path = None
            files += 1
            s.add(AuditLog(owner_hash=ds.owner_hash, action="raw_file_expired", object_id=ds.id))
        cutoff = now - timedelta(days=result_days)
        for a in s.query(Analysis).filter(Analysis.created_at < cutoff).all():
            s.delete(a)
            analyses += 1
        s.flush()
        # Dataset rows whose file is gone and that no remaining analysis uses (as data or benchmark).
        used = select(Analysis.dataset_id).union(select(Analysis.benchmark_dataset_id).where(Analysis.benchmark_dataset_id.is_not(None)))
        rows = s.execute(delete(Dataset).where(Dataset.storage_path.is_(None), Dataset.created_at < cutoff, Dataset.id.not_in(used)))
        datasets = int(getattr(rows, "rowcount", 0) or 0)
        # The activity log holds no row contents; keep it for the result period or 90 days, whichever is longer.
        s.execute(delete(AuditLog).where(AuditLog.at < now - timedelta(days=max(result_days, 90))))
        # Shared sample results that no analysis refers to any more.
        s.execute(delete(ResultBlob).where(ResultBlob.id.not_in(select(Analysis.result_blob_id).where(Analysis.result_blob_id.is_not(None)))))
        s.execute(delete(Feedback).where(Feedback.day < (now - timedelta(days=FEEDBACK_DAYS)).date().isoformat()))
        s.execute(delete(RateHit).where(RateHit.window < int(time.time() // 60) - 2))
        s.commit()
    return {"files_purged": files, "analyses_purged": analyses, "datasets_purged": datasets}


def summarize(a: Analysis) -> dict[str, Any]:
    return {
        "id": a.id, "name": a.name, "workflow": a.workflow, "status": a.status, "stage": a.stage, "progress": a.progress,
        "outcome_label": a.outcome_label, "composite_score": a.composite_score, "coverage": a.coverage, "n_concerns": a.n_concerns,
        "data_quality_score": a.data_quality_score, "created_at": a.created_at.isoformat() if a.created_at else None,
        "finished_at": a.finished_at.isoformat() if a.finished_at else None, "error": a.error, "dataset_id": a.dataset_id,
        "synthetic": bool((a.request_json or {}).get("synthetic")), "feedback_sent": bool(a.feedback_sent),
    }
