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

from fastapi import HTTPException, Request, Response

OWNER_COOKIE = "ba_owner"
ALLOWED_EXTENSIONS = {".csv", ".tsv", ".txt"}
ALLOWED_MIME = {"text/csv", "text/plain", "application/vnd.ms-excel", "text/tab-separated-values", "application/csv", "application/octet-stream", ""}


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def owner_hash(request: Request, response: Response, secure: bool) -> str:
    tok = request.cookies.get(OWNER_COOKIE)
    if not tok or not re.fullmatch(r"[A-Za-z0-9_\-]{40,64}", tok):
        tok = new_token()
        response.set_cookie(OWNER_COOKIE, tok, max_age=365 * 86400, httponly=True, samesite="lax", secure=secure, path="/")
    return hash_token(tok)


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
        raise HTTPException(415, "Only .csv, .tsv or .txt files are accepted.")
    if (content_type or "").split(";")[0].strip().lower() not in ALLOWED_MIME:
        raise HTTPException(415, f"Unsupported content type '{content_type}'.")
    head = data[:8192]
    if b"\x00" in head:
        raise HTTPException(415, "File looks binary, not text.")
    sigs = (b"PK\x03\x04", b"%PDF", b"\x89PNG", b"GIF8", b"\xff\xd8\xff", b"MZ", b"\x7fELF")
    if head.startswith(sigs):
        raise HTTPException(415, "File content is not a text table.")


class RateLimiter:
    """Sliding-window limiter per key (in-process; use a shared store when running multiple replicas)."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                raise HTTPException(429, "Too many requests. Please wait a minute and retry.")
            q.append(now)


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
