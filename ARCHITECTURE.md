# ARCHITECTURE.md

_Last updated: 2026-12-21_

## Shape

A modular monolith in three layers with one-way dependencies:

```
frontend (Next.js)  ──HTTP /api/*──▶  backend (FastAPI, backtest_autopsy)  ──import──▶  quantitative_engine (autopsy_engine)
                                             │
                                             ├── SQLAlchemy ─▶ SQLite (dev) / PostgreSQL (prod)
                                             └── storage.py ─▶ data_dir/uploads or an S3-compatible bucket (raw CSVs, retention-limited)
```

- The **engine** is pure Python and knows nothing about HTTP, databases or files on disk. It takes
  bytes or DataFrames plus an `AnalysisConfig` and returns a JSON-serialisable result dict.
- The **backend** owns persistence, ownership, jobs, rate limiting, PDF rendering and sharing.
- The **frontend** renders results. It performs no financial calculations of its own beyond
  formatting. Next.js rewrites proxy `/api/*` and `/health` to `BACKEND_URL`, so the browser only
  ever talks to one origin.

## Engine modules (`quantitative_engine/autopsy_engine/`)

| Module | Responsibility |
|---|---|
| `schemas.py` | Pydantic models: `Severity`, `Dimension`, `Finding`, `CostConfig`, `ClaimedMetrics`, `StrategyConfig`, `AnalysisConfig` |
| `ingestion.py` | Decoding, delimiter sniffing, header checks, synonym-based column mapping with confidence, file-kind detection |
| `validation.py` | Per-kind validation producing a `DataQualityReport`; derives missing fields; never silently drops rows |
| `metrics/timeseries.py`, `metrics/trades.py` | Performance metrics and trade statistics |
| `risk.py` | VaR/ES, normality, rolling stats, concentration, period concentration, benchmark relation |
| `costs.py` | Trade re-pricing, break-even bisection, cost grid, square-root impact |
| `strategies/` | Causal indicators, 8-strategy library with parameter constraints, bar simulator |
| `overfitting.py` | PSR, DSR, MinTRL, PBO (CSCV), purged k-fold, CPCV |
| `robustness.py` | Stationary bootstrap, Monte Carlo, perturbation, subperiods, regimes, walk-forward, parameter stability |
| `bias.py` | About 25 check functions, each returning a `Finding` |
| `trials.py` | Uploaded variant grids: parsing, validation, PBO/DSR inputs, selection diagnostics |
| `scoring.py` | Dimension scores, coverage, composite and outcome label |
| `autopsy.py` | The three workflow pipelines and `run_pipeline` |
| `synthetic.py` | Five labelled synthetic sample datasets with their configs |
| `fingerprint.py` | SHA-256 of datasets and configs for reproducibility |

## Backend modules (`backend/src/backtest_autopsy/`)

| Module | Responsibility |
|---|---|
| `config.py` | `Settings` from `BA_*` environment variables |
| `db.py` | ORM models `Dataset`, `Analysis`, `ShareLink`, `AuditLog`; SQLite pragmas; `Database.migrate` |
| `migrations/` | Alembic environment and revisions, applied automatically at startup |
| `storage.py` | `LocalStorage` and `S3Storage` for raw uploads, selected by `BA_STORAGE_BACKEND` |
| `security.py` | Owner cookie, upload checks, rate limiter, security headers |
| `jobs.py` | Database-backed job queue (conditional-UPDATE claims, heartbeats, one retry) feeding a local thread pool; stage progress; retention purge |
| `worker.py` | Stand-alone queue worker (`python -m backtest_autopsy.worker`) |
| `api.py` | Routes (see `documentation/API_DOCUMENTATION.md`), lifespan, middleware |
| `compare.py` | Side-by-side comparison built from stored results (no recomputation) |
| `reports/pdf.py` | ReportLab + Matplotlib 16-section PDF |

## Data flow for one audit

1. `POST /api/v1/datasets` stores the raw file and returns a preview with a suggested mapping.
2. `POST /api/v1/datasets/{id}/validate` returns the data-quality report for the chosen mapping.
3. `POST /api/v1/analyses` stores the request (mapping + full config) and submits a job.
4. The job runs `run_pipeline`, writes the result JSON to `Analysis.result_text`, and records
   dataset hash, config hash, engine version and seed.
5. The UI polls `GET /api/v1/analyses/{id}` and renders the dashboard; the PDF is rendered on demand.

## Key design decisions

See `MEMORY.md` section 3 for the dated decision log. The most consequential:

- The database is the job queue (no Redis): every API process (or separate worker) claims queued
  analyses with a conditional UPDATE, sends heartbeats, and a job whose worker dies is retried once.
  The same app therefore runs on one free instance or several behind a load balancer.
- No user accounts. Ownership is a random access key in a cookie whose SHA-256 is stored; the key
  can be moved to another device or rotated (Settings).
- Public hosting runs the website and API in one container (`Dockerfile.web`), the API bound to
  127.0.0.1 behind the website's `/api` proxy.
- Results are stored as JSON blobs rather than normalised tables. They are immutable once
  written and always read whole.

## Known architectural limits

- The rate limiter and job runner are per-process. Horizontal scaling needs a shared store.
- Uploads default to local disk. On hosts with ephemeral disks, set `BA_STORAGE_BACKEND=s3`.
