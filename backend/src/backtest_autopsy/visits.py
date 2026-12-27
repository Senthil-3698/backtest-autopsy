"""Anonymous visit counter.

Counts how often each area of the site is opened per day, and roughly where visits come from. Only
totals are kept: no cookie, address, browser details, full URL or anything else about a visitor is
stored, so nobody can be recognised or followed from one page to the next. Both labels come from the
fixed lists below, so a shared-report token or an unknown referring site can never be recorded.

Counts are held in memory and written with the hourly purge, so a visit does not wake a database
that is billed by active time. A crash can lose up to an hour of counts.
"""

from __future__ import annotations

import threading
from collections import Counter

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from backtest_autopsy.db import Database, VisitCount, utcnow

PAGES = frozenset({"home", "overview", "autopsy", "audits", "lab", "compare", "reports", "settings", "docs", "shared"})
SOURCES = frozenset({"direct", "whatsapp", "linkedin", "reddit", "x", "telegram", "facebook", "instagram", "youtube", "github", "email", "search"})
INTERNAL = "internal"  # moving around the site after arriving

# First match wins, so mail.google.com is email and not search.
_HOSTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("email", ("mail.google.com", "outlook.live.com", "outlook.office.com", "mail.yahoo.com", "com.google.android.gm")),
    ("whatsapp", ("whatsapp.com", "wa.me", "com.whatsapp")),
    ("linkedin", ("linkedin.com", "lnkd.in", "com.linkedin.android")),
    ("reddit", ("reddit.com", "com.reddit.frontpage")),
    ("x", ("x.com", "twitter.com", "t.co")),
    ("telegram", ("telegram.org", "t.me", "org.telegram.messenger")),
    ("facebook", ("facebook.com",)),
    ("instagram", ("instagram.com",)),
    ("youtube", ("youtube.com", "youtu.be")),
    ("github", ("github.com",)),
    ("search", ("bing.com", "duckduckgo.com", "yahoo.com", "ecosia.org", "search.brave.com", "com.google.android.googlequicksearchbox")),
)


def classify_source(referrer_host: str, tag: str) -> str:
    """Name the source of a visit from a link tag (``?ref=whatsapp``) or the referring host."""
    tag = tag.strip().lower()
    if tag in SOURCES:
        return tag
    host = referrer_host.strip().lower().rstrip(".")
    if not host:
        return "direct"
    for name, hosts in _HOSTS:
        if any(host == h or host.endswith("." + h) for h in hosts):
            return name
    # Google search uses country domains (google.co.uk, google.co.in).
    if host.startswith(("google.", "www.google.")):
        return "search"
    return "other"


class VisitCounter:
    def __init__(self, db: Database) -> None:
        self._db = db
        self._lock = threading.Lock()
        self._pending: Counter[tuple[str, str, str]] = Counter()

    def add(self, page: str, source: str) -> None:
        if page not in PAGES:
            page = "other"
        with self._lock:
            self._pending[(utcnow().date().isoformat(), page, source)] += 1

    def flush(self) -> int:
        """Add the pending counts to the database; on failure they stay pending."""
        with self._lock:
            batch, self._pending = self._pending, Counter()
        if not batch:
            return 0
        try:
            self._write(batch)
        except IntegrityError:  # another instance created the same row first: it exists now
            try:
                self._write(batch)
            except Exception:
                self._restore(batch)
                raise
        except Exception:
            self._restore(batch)
            raise
        return sum(batch.values())

    def _restore(self, batch: Counter[tuple[str, str, str]]) -> None:
        with self._lock:
            self._pending.update(batch)

    def _write(self, batch: Counter[tuple[str, str, str]]) -> None:
        with self._db.Session() as s:
            for (day, page, source), n in batch.items():
                hit = s.execute(update(VisitCount).where(VisitCount.day == day, VisitCount.page == page, VisitCount.source == source)
                                .values(count=VisitCount.count + n))
                if not getattr(hit, "rowcount", 0):
                    s.add(VisitCount(day=day, page=page, source=source, count=n))
                    s.flush()
            s.commit()
