"""Environment-based configuration. No secrets are hardcoded."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BA_", env_file=".env", extra="ignore")

    environment: str = "development"  # development | production
    database_url: str = "sqlite:///./data/backtest_autopsy.db"
    data_dir: Path = Path("./data")
    max_upload_mb: float = 50.0
    max_rows: int = 2_000_000
    retention_days: int = 30  # raw uploads deleted after this many days
    result_retention_days: int = 180
    share_link_days: int = 30
    cors_origins: str = "http://localhost:3000"
    rate_limit_per_minute: int = 30  # POST requests per client IP
    # Number of trusted reverse proxies in front of the API that APPEND to X-Forwarded-For
    # (most load balancers do; the Next.js rewrite proxy does not, so it does not count).
    # 0 = use the socket peer address. With N > 0 the client IP is the N-th entry from the end of
    # X-Forwarded-For, so a client cannot spoof it by sending its own header.
    trusted_proxy_hops: int = 0
    max_workers: int = 2
    # Upper bound on the ML-panel leakage probe's rows (its cost is quadratic). Small hosted CPUs
    # set this lower so one large panel cannot hold the queue for many minutes; the report
    # discloses the subset used. Defaults to the engine default (20,000), so a request cannot ask
    # for the 100,000-row maximum (25 times the work) on a shared server; None removes the cap.
    ml_probe_max_rows: int | None = 20_000
    # Sample audits are deterministic; reuse a finished identical run (same file, config hash and
    # engine version) instead of recomputing it for every visitor.
    reuse_sample_results: bool = True
    # Shared job queue: this process claims and runs queued analyses unless worker_enabled is off
    # (then run `python -m backtest_autopsy.worker` separately). A running job whose heartbeat is
    # older than job_stale_seconds is retried once, then failed.
    worker_enabled: bool = True
    job_stale_seconds: int = 120
    # After 10 quiet minutes, look for queued work only this often instead of every second, so a
    # database billed by active time (Neon) can suspend. New audits still start at once. Leave
    # unset when more than one process shares the queue.
    job_idle_poll_seconds: float | None = None
    # "memory" (one instance) or "database" (shared by every instance behind a load balancer).
    rate_limit_backend: str = "memory"
    max_jobs_per_owner: int = 3  # concurrent queued/running analyses
    # Queue length across all visitors. Beyond it new audits get 503 + Retry-After instead of
    # waiting for an hour behind others; reused sample results do not queue and still work.
    max_queued_jobs: int = 50
    # Wall-clock limit for one analysis. A thread cannot be killed safely, so the limit is checked
    # between analysis stages: an audit past it is failed at its next stage with a clear message.
    job_timeout_seconds: int = 900
    # Generated PDFs kept in memory (most recent first); a PDF is otherwise rebuilt on each download.
    pdf_cache_entries: int = 32
    cookie_secure: bool = False  # set True in production behind HTTPS
    # Base URL of the website, used in share links. Render provides RENDER_EXTERNAL_URL, which is
    # used when this is not set explicitly.
    public_base_url: str = Field(default_factory=lambda: os.environ.get("RENDER_EXTERNAL_URL", "http://localhost:3000"))
    # Public demo: only the synthetic samples can be audited; uploads are refused so no visitor
    # data is ever stored on a shared server.
    demo_mode: bool = False
    # Raw-upload storage. "local" keeps files under data_dir/uploads; "s3" uses an S3-compatible
    # bucket (credentials from the standard AWS_* variables, never from this file).
    storage_backend: str = "local"
    s3_bucket: str = ""
    s3_prefix: str = "uploads"
    s3_endpoint_url: str = ""
    s3_region: str = ""
    s3_sse: str = "AES256"  # server-side encryption; set empty for stores that reject the header

    @field_validator("database_url")
    @classmethod
    def _sqlalchemy_scheme(cls, v: str) -> str:
        """Hosts (Render, Heroku, Neon) hand out postgres:// or postgresql:// URLs; use psycopg 3."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
