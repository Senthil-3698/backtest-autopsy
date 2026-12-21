"""Background analysis jobs: DB-backed status, in-process worker pool, stage-based progress."""

from __future__ import annotations

import json
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any

from autopsy_engine import ingestion, membership, trials, validation
from autopsy_engine.autopsy import run_ml_audit, run_returns_audit, run_strategy_audit, run_trade_audit
from autopsy_engine.schemas import AnalysisConfig

from backtest_autopsy.db import Analysis, AuditLog, Database, Dataset, utcnow
from backtest_autopsy.storage import Storage

log = logging.getLogger("backtest_autopsy.jobs")


class JobInputError(RuntimeError):
    """A problem with the user's inputs, safe to show to the user."""


class JobRunner:
    def __init__(self, db: Database, max_workers: int, storage: Storage) -> None:
        self.db = db
        self.storage = storage
        self.pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="autopsy")

    def submit(self, analysis_id: str) -> None:
        self.pool.submit(self._run, analysis_id)

    def _stage(self, analysis_id: str, stage: str, progress: float, status: str = "running") -> None:
        with self.db.Session() as s:
            a = s.get(Analysis, analysis_id)
            if a is None:
                return
            a.stage, a.progress, a.status = stage, progress, status
            s.commit()

    def _run(self, analysis_id: str) -> None:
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
            self._stage(analysis_id, "reading file", 0.1)
            raw = self.storage.get(key)
            cfg = AnalysisConfig.model_validate(req.get("config") or {})
            ing = ingestion.ingest(raw, kind)
            mapping = {**ing.mapping, **(req.get("mapping") or {})}
            bench = None
            if bench_key:
                b_ing = ingestion.ingest(self.storage.get(bench_key), "returns")
                bdf, _ = validation.validate_returns(b_ing.frame, {**b_ing.mapping, **(req.get("benchmark_mapping") or {})})
                bench = bdf["return"]
            grid = None
            if trial_key:
                self._stage(analysis_id, "validating trial grid", 0.2)
                grid = trials.parse_trial_matrix(self.storage.get(trial_key))
            members = None
            if mem_key:
                self._stage(analysis_id, "reading index membership", 0.22)
                members = membership.parse_membership(self.storage.get(mem_key))
            self._stage(analysis_id, "validating data", 0.25)
            if kind == "trades":
                clean, rep = validation.validate_trades(ing.frame, mapping)
                self._stage(analysis_id, "running trade audit", 0.45)
                out = run_trade_audit(clean, rep.to_dict(), cfg, sha, benchmark=bench, grid=grid)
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
            out["meta"]["dataset_name"] = req.get("dataset_name")
            out["meta"]["synthetic"] = bool(req.get("synthetic"))
            self._stage(analysis_id, "assembling report", 0.9)
            sc = out["scores"]
            with self.db.Session() as s:
                a = s.get(Analysis, analysis_id)
                if a is None:
                    return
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

    def _fail(self, analysis_id: str, message: str) -> None:
        with self.db.Session() as s:
            a = s.get(Analysis, analysis_id)
            if a is None:
                return
            a.status, a.stage, a.error, a.finished_at = "failed", "failed", message, utcnow()
            s.commit()


def purge_expired(db: Database, result_days: int, storage: Storage) -> dict[str, int]:
    """Delete raw files past their expiry and analyses past result retention."""
    now = utcnow()
    files = analyses = 0
    with db.Session() as s:
        for ds in s.query(Dataset).filter(Dataset.expires_at < now, Dataset.storage_path.is_not(None)).all():
            try:
                storage.delete(ds.storage_path)  # type: ignore[arg-type]
            except Exception:  # noqa: BLE001 - never let one file block the purge
                log.warning("could not remove %s", ds.id)
            ds.storage_path = None
            files += 1
            s.add(AuditLog(owner_hash=ds.owner_hash, action="raw_file_expired", object_id=ds.id))
        cutoff = now - timedelta(days=result_days)
        for a in s.query(Analysis).filter(Analysis.created_at < cutoff).all():
            s.delete(a)
            analyses += 1
        s.commit()
    return {"files_purged": files, "analyses_purged": analyses}


def summarize(a: Analysis) -> dict[str, Any]:
    return {
        "id": a.id, "name": a.name, "workflow": a.workflow, "status": a.status, "stage": a.stage, "progress": a.progress,
        "outcome_label": a.outcome_label, "composite_score": a.composite_score, "coverage": a.coverage, "n_concerns": a.n_concerns,
        "data_quality_score": a.data_quality_score, "created_at": a.created_at.isoformat() if a.created_at else None,
        "finished_at": a.finished_at.isoformat() if a.finished_at else None, "error": a.error, "dataset_id": a.dataset_id,
        "synthetic": bool((a.request_json or {}).get("synthetic")),
    }
