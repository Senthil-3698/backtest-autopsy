# API_DOCUMENTATION.md

Base URL: the API (default `http://localhost:8000`) or the frontend origin, which proxies `/api/*`.
Interactive OpenAPI docs are served at `/docs`. All `/api/v1` data endpoints are scoped to the
`ba_owner` cookie, which the API sets on first use. Another owner's ids return 404.

## Health and metadata

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/health/ready` | Checks the database; returns engine and API versions |
| GET | `/api/v1/meta` | Limits, retention, disclaimer |
| GET | `/api/v1/strategies` | Built-in strategies with default parameters and constraints |
| POST | `/api/v1/metrics` | `{"returns": [..], "periods_per_year"?: n, "risk_free_rate"?: x}` → summary metrics (stateless) |
| GET | `/api/v1/stats` | Counts for the current owner |

## Datasets

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/api/v1/datasets` | multipart: `file`, optional `kind` (`trades`/`ohlcv`/`returns`) | 201 `{dataset, preview}`; preview has detected kind, suggested mapping with confidence, first rows |
| GET | `/api/v1/datasets` | | list |
| POST | `/api/v1/datasets/{id}/validate` | `{kind, mapping, percent?}` | `{mapping, report}` data-quality report |
| DELETE | `/api/v1/datasets/{id}` | | 204; cascades to analyses and share links |

Errors: 413 too large or too many rows, 415 wrong type, 422 unparseable or bad mapping, 410 raw
file purged by retention.

## Analyses

| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/analyses` | `{dataset_id, kind, name, mapping, config, benchmark_dataset_id?, percent?}` → 202 with status `queued`. `config` is `AnalysisConfig` (see `schemas.py`); `kind=ohlcv` requires `config.strategy`; `pbo_blocks` must be even; 429 if the owner already has 3 running |
| GET | `/api/v1/analyses` | Summaries, newest first (max 200) |
| GET | `/api/v1/analyses/{id}` | Status, progress stage, and `result` once completed |
| DELETE | `/api/v1/analyses/{id}` | 204 |
| GET | `/api/v1/analyses/{id}/report.pdf` | 16-section PDF |
| POST | `/api/v1/analyses/{id}/share` | 201 `{url, token, expires_at}`; token shown once |
| DELETE | `/api/v1/analyses/{id}/share` | Revokes all links for the analysis |
| GET | `/api/v1/shared/{token}` | Redacted result (no file name, mapping or raw issue text) |
| GET | `/api/v1/shared/{token}/report.pdf` | Redacted PDF |

## Samples (synthetic)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/samples` | The five synthetic datasets with descriptions |
| GET | `/api/v1/samples/{id}/csv` | Download the CSV |
| POST | `/api/v1/samples/{id}/run` | Stores the sample as a dataset marked synthetic and queues its audit |

## Account data

`DELETE /api/v1/me` deletes every dataset, analysis and share link for the current owner.

## Limits

POST and DELETE under `/api/` are rate limited (default 30 per minute per owner cookie, or per
client IP without one). Responses carry security headers and `Cache-Control: no-store`.
