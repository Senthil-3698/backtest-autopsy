"""Stand-alone queue worker: ``python -m backtest_autopsy.worker``.

Runs queued analyses from the shared database without serving HTTP. Use it with
``BA_WORKER_ENABLED=false`` on the API instances to scale analysis capacity separately.
"""

from __future__ import annotations

import logging
import signal
import threading

from backtest_autopsy.config import get_settings
from backtest_autopsy.db import Database
from backtest_autopsy.jobs import JobRunner
from backtest_autopsy.storage import make_storage


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    s = get_settings()
    db = Database(s.database_url)
    db.migrate()
    runner = JobRunner(db, s.max_workers, make_storage(s), stale_seconds=s.job_stale_seconds, ml_probe_max_rows=s.ml_probe_max_rows, timeout_seconds=s.job_timeout_seconds)
    logging.getLogger("backtest_autopsy.worker").info("worker %s started with %d slot(s)", runner.worker_id, runner.max_workers)
    done = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: done.set())
    done.wait()
    runner.stop()


if __name__ == "__main__":
    main()
