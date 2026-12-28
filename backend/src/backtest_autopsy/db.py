"""Persistence: SQLAlchemy 2 models. SQLite locally, PostgreSQL in production (same models).

The schema is managed by Alembic (``backtest_autopsy/migrations``) and applied at startup by
``Database.migrate``. Databases created by the pre-migration ``create_all`` code are stamped at
revision 0001, which matches that schema exactly, and then upgraded.
"""

from __future__ import annotations

import json
import threading
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, Text, create_engine, event, false
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

SCHEMA_VERSION = 1  # informational; Alembic's alembic_version table is authoritative


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    owner_hash: Mapped[str] = mapped_column(String(64), index=True)
    display_name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16))
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    n_rows: Mapped[int] = mapped_column(Integer)
    n_columns: Mapped[int] = mapped_column(Integer)
    storage_path: Mapped[str | None] = mapped_column(String(300), nullable=True)  # None once purged
    synthetic: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    analyses: Mapped[list["Analysis"]] = relationship(back_populates="dataset", cascade="all, delete-orphan", foreign_keys="Analysis.dataset_id")


REUSE_NOTE = ("This sample result was reused from an identical earlier run: same file SHA-256, configuration hash and engine version, "
              "so every number is the same as a fresh run.")


class ResultBlob(Base):
    """One stored copy of a finished synthetic-sample result, shared by every visitor's run of it.

    Only results of the built-in synthetic samples are stored here (never a user's own data), so a
    single copy can back many visitors' analyses. The key is the SHA-256 of the text. A blob is removed
    by the retention purge once no analysis refers to it."""

    __tablename__ = "result_blobs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# Shared sample results kept in memory: every visitor who opens a sample reads the same few texts. The
# key is the SHA-256 of the text, so an entry can never be stale, and only synthetic samples are stored
# as blobs, so no user data stays in memory. Eight entries are about 3 MB.
_BLOB_CACHE_ENTRIES = 8
_blob_cache: OrderedDict[str, str] = OrderedDict()
_blob_lock = threading.Lock()


def _cached_blob(blob_id: str) -> str | None:
    with _blob_lock:
        if blob_id in _blob_cache:
            _blob_cache.move_to_end(blob_id)
        return _blob_cache.get(blob_id)


def _remember_blob(blob_id: str, text: str) -> str:
    with _blob_lock:
        _blob_cache[blob_id] = text
        _blob_cache.move_to_end(blob_id)
        while len(_blob_cache) > _BLOB_CACHE_ENTRIES:
            _blob_cache.popitem(last=False)
    return text


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (Index("ix_analyses_status_created", "status", "created_at"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    owner_hash: Mapped[str] = mapped_column(String(64), index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    benchmark_dataset_id: Mapped[str | None] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    workflow: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued|running|completed|failed
    stage: Mapped[str] = mapped_column(String(64), default="queued")
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    request_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    config_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    engine_version: Mapped[str | None] = mapped_column(String(16), nullable=True)
    outcome_label: Mapped[str | None] = mapped_column(String(40), nullable=True)
    composite_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    coverage: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_concerns: Mapped[int | None] = mapped_column(Integer, nullable=True)
    data_quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Hundreds of KB, so it is read only when a result is opened: lists, status checks, the purge and
    # the job queue never need it, and a hosted database counts every byte sent.
    result_text: Mapped[str | None] = mapped_column(Text, nullable=True, deferred=True)
    # A reused sample run stores no result of its own; it points at the shared copy instead.
    result_blob_id: Mapped[str | None] = mapped_column(ForeignKey("result_blobs.id"), nullable=True, index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Shared job queue: the worker that claimed the job, its last sign of life and how many times
    # it has been claimed (a job is retried once after a worker dies, then failed).
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Only that feedback was given, so it is asked for once. What was said is not linked to the audit.
    feedback_sent: Mapped[bool] = mapped_column(default=False, server_default=false())
    dataset: Mapped[Dataset] = relationship(back_populates="analyses", foreign_keys=[dataset_id])
    shares: Mapped[list["ShareLink"]] = relationship(back_populates="analysis", cascade="all, delete-orphan")
    result_blob: Mapped[ResultBlob | None] = relationship()

    @property
    def has_result(self) -> bool:
        return self.result_blob_id is not None or bool(self.result_text)

    @property
    def result(self) -> dict[str, Any] | None:
        if self.result_blob_id is None:
            return json.loads(self.result_text) if self.result_text else None
        text = _cached_blob(self.result_blob_id)
        if text is None:
            if self.result_blob is None:
                return None
            text = _remember_blob(self.result_blob_id, self.result_blob.text)
        # The shared copy is identical for every visitor; only these fields are specific to this run.
        out: dict[str, Any] = json.loads(text)
        meta = out.setdefault("meta", {})
        meta["result_reused"] = {"original_generated_at": meta.get("generated_at"), "note": REUSE_NOTE}
        meta["analysis_id"] = self.id
        meta["dataset_name"] = (self.request_json or {}).get("dataset_name", meta.get("dataset_name"))
        return out


class ShareLink(Base):
    __tablename__ = "share_links"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(default=False)
    analysis: Mapped[Analysis] = relationship(back_populates="shares")


class RateHit(Base):
    """Fixed one-minute window counters shared by every API instance."""

    __tablename__ = "rate_hits"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    window: Mapped[int] = mapped_column(Integer, primary_key=True)  # minutes since the Unix epoch
    count: Mapped[int] = mapped_column(Integer, default=0)


class VisitCount(Base):
    """Anonymous page totals per UTC day (see ``visits``). Holds nothing about any visitor."""

    __tablename__ = "visit_counts"
    day: Mapped[str] = mapped_column(String(10), primary_key=True)  # YYYY-MM-DD
    page: Mapped[str] = mapped_column(String(16), primary_key=True)
    source: Mapped[str] = mapped_column(String(16), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)


class Feedback(Base):
    """What a visitor said about a report. Holds no owner, audit id or time of day."""

    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    day: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD, UTC
    useful: Mapped[bool] = mapped_column()
    message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    workflow: Mapped[str] = mapped_column(String(32))
    sample: Mapped[bool] = mapped_column()


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    owner_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    action: Mapped[str] = mapped_column(String(40))
    object_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    detail: Mapped[str | None] = mapped_column(String(300), nullable=True)  # never row contents


def make_engine(url: str):
    kwargs: dict[str, Any] = {"future": True, "pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    eng = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _fk(dbapi_conn, _):  # noqa: ANN001
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    return eng


class Database:
    def __init__(self, url: str) -> None:
        self.engine = make_engine(url)
        self.Session = sessionmaker(self.engine, expire_on_commit=False)

    def create_all(self) -> None:
        """Create tables without migrations. Kept for scripts; the app uses ``migrate``."""
        Base.metadata.create_all(self.engine)

    def migrate(self) -> str | None:
        """Apply all Alembic migrations; returns the resulting revision."""
        from importlib.resources import files

        from alembic import command
        from alembic.config import Config
        from alembic.runtime.migration import MigrationContext
        from sqlalchemy import inspect

        cfg = Config()
        cfg.set_main_option("script_location", str(files("backtest_autopsy") / "migrations"))
        with self.engine.begin() as conn:
            cfg.attributes["connection"] = conn
            tables = set(inspect(conn).get_table_names())
            if "datasets" in tables and "alembic_version" not in tables:
                command.stamp(cfg, "0001")
            command.upgrade(cfg, "head")
            return MigrationContext.configure(conn).get_current_revision()
