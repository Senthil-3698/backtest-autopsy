"""Environment-based configuration. No secrets are hardcoded."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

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
    max_jobs_per_owner: int = 3  # concurrent queued/running analyses
    cookie_secure: bool = False  # set True in production behind HTTPS
    public_base_url: str = "http://localhost:3000"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
