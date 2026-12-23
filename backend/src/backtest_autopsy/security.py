"""Owner identity, upload checks, rate limiting and security headers.

Access model: there are no passwords. Each browser receives a random 256-bit owner key in an
HttpOnly, SameSite=Lax cookie. Only its SHA-256 hash is stored; every dataset, analysis and report
query is filtered by that hash. Losing the cookie means losing access (documented in SECURITY.md).
"""

from __future__ import annotations

import hashlib
import re
import secrets
import threading
import time
from collections import defaultdict, deque

from typing import TYPE_CHECKING

from fastapi import HTTPException, Request, Response

if TYPE_CHECKING:
    from backtest_autopsy.db import Database

OWNER_COOKIE = "ba_owner"
ALLOWED_EXTENSIONS = {".csv", ".tsv", ".txt", ".htm", ".html"}  # HTML only for MetaTrader 5 reports
ALLOWED_MIME = {"text/csv", "text/plain", "application/vnd.ms-excel", "text/tab-separated-values", "application/csv", "application/octet-stream", "text/html", ""}


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def owner_token(request: Request, response: Response, secure: bool) -> str:
    """This browser's access key (the cookie value), issuing a new one if absent or malformed."""
    tok = request.cookies.get(OWNER_COOKIE)
    if not tok or not re.fullmatch(r"[A-Za-z0-9_\-]{40,64}", tok):
        tok = new_token()
        response.set_cookie(OWNER_COOKIE, tok, max_age=365 * 86400, httponly=True, samesite="lax", secure=secure, path="/")
    return tok


def owner_hash(request: Request, response: Response, secure: bool) -> str:
    return hash_token(owner_token(request, response, secure))


def safe_display_name(name: str | None) -> str:
    base = (name or "upload.csv").replace("\\", "/").split("/")[-1]
    base = re.sub(r"[^A-Za-z0-9._\- ]", "_", base).strip(" .")[:120]
    return base or "upload.csv"


def check_upload(filename: str | None, content_type: str | None, data: bytes, max_bytes: int) -> None:
    if len(data) == 0:
        raise HTTPException(422, "File is empty.")
    if len(data) > max_bytes:
        raise HTTPException(413, f"File exceeds the {max_bytes // (1024 * 1024)} MB limit.")
    name = (filename or "").lower()
    ext = name[name.rfind("."):] if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Only .csv, .tsv or .txt files (or a MetaTrader 5 .htm report) are accepted.")
    if (content_type or "").split(";")[0].strip().lower() not in ALLOWED_MIME:
        raise HTTPException(415, f"Unsupported content type '{content_type}'.")
    head = data[:8192]
    utf16 = head.startswith((b"\xff\xfe", b"\xfe\xff"))  # MetaTrader writes UTF-16 reports with a byte-order mark
    if b"\x00" in head and not utf16:
        raise HTTPException(415, "File looks binary, not text.")
    sigs = (b"PK\x03\x04", b"%PDF", b"\x89PNG", b"GIF8", b"\xff\xd8\xff", b"MZ", b"\x7fELF")
    if head.startswith(sigs):
        raise HTTPException(415, "File content is not a text table.")


class RateLimiter:
    """Sliding-window limiter per key (in-process; use a shared store when running multiple replicas)."""

    PRUNE_EVERY = 1000  # checks between sweeps of idle keys

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()
        self._calls = 0

    def _prune(self, now: float) -> None:
        """Drop keys with no hit in the last minute, so a stream of new cookies or addresses
        cannot grow the table without bound."""
        for k in [k for k, q in self.hits.items() if not q or now - q[-1] > 60]:
            del self.hits[k]

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            self._calls += 1
            if self._calls % self.PRUNE_EVERY == 0:
                self._prune(now)
            q = self.hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                raise HTTPException(429, "Too many requests. Please wait a minute and retry.")
            q.append(now)


class DatabaseRateLimiter:
    """Fixed one-minute windows counted in the shared database, so every API instance enforces
    the same limit. Slightly more permissive than the sliding window at window edges (at most
    twice the limit across a boundary), which is the usual trade-off of fixed windows."""

    def __init__(self, per_minute: int, db: "Database") -> None:
        self.per_minute = per_minute
        self.db = db

    def check(self, key: str) -> None:
        from sqlalchemy import select, update
        from sqlalchemy.exc import IntegrityError

        from backtest_autopsy.db import RateHit

        window = int(time.time() // 60)
        key = key[:80]
        with self.db.Session() as s:
            res = s.execute(update(RateHit).where(RateHit.key == key, RateHit.window == window).values(count=RateHit.count + 1))
            if getattr(res, "rowcount", 0) == 0:
                s.add(RateHit(key=key, window=window, count=1))
                try:
                    s.commit()
                    return
                except IntegrityError:  # another instance inserted the row first
                    s.rollback()
                    s.execute(update(RateHit).where(RateHit.key == key, RateHit.window == window).values(count=RateHit.count + 1))
            s.commit()
            n = s.scalar(select(RateHit.count).where(RateHit.key == key, RateHit.window == window)) or 0
        if n > self.per_minute:
            raise HTTPException(429, "Too many requests. Please wait a minute and retry.")


def rate_limit_key(cookie: str | None, ip: str) -> str:
    """Bucket for the rate limiter.

    Requests carrying a well-formed owner cookie are limited per owner, so users behind a shared
    proxy (including the Next.js frontend, which does not add X-Forwarded-For) do not share one
    bucket. Requests without a cookie fall back to the client IP, which also throttles clients
    that discard cookies to obtain fresh buckets.
    """
    if cookie and re.fullmatch(r"[A-Za-z0-9_\-]{40,64}", cookie):
        return "owner:" + hash_token(cookie)
    return "ip:" + ip


def same_origin_request(sec_fetch_site: str | None, origin: str | None, allowed: set[str]) -> bool:
    """CSRF guard for state-changing requests.

    A cross-site form POST could otherwise replace the visitor's owner cookie (the SameSite=Lax
    cookie is not sent, so a new one would be issued) or plant an attacker's access key. Modern
    browsers send Sec-Fetch-Site: anything other than "cross-site" is accepted. Older browsers
    send only Origin, which must then be one of the site's own origins. Requests with neither
    header (curl, scripts, server-side callers) carry no ambient browser credentials and pass.
    """
    if sec_fetch_site:
        return sec_fetch_site.lower() in ("same-origin", "same-site", "none")
    if origin and origin.lower() != "null":
        return origin.rstrip("/") in allowed
    return origin is None


def client_ip(peer: str | None, forwarded_for: str | None, trusted_hops: int) -> str:
    """Client address for rate limiting.

    Each trusted proxy appends the address it received the request from, so with N trusted
    proxies the real client is the N-th entry from the right. Entries further left are
    client-controlled and are ignored.
    """
    if trusted_hops > 0 and forwarded_for:
        parts = [p.strip() for p in forwarded_for.split(",") if p.strip()]
        if len(parts) >= trusted_hops:
            return parts[-trusted_hops]
    return peer or "unknown"


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}
