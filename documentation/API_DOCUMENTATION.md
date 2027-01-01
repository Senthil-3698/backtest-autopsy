# API_DOCUMENTATION.md

Base URL: the API (default `http://localhost:8000`) or the frontend origin, which proxies `/api/*`.
Interactive OpenAPI docs are served at `/docs`. All `/api/v1` data endpoints are scoped to the
`ba_owner` cookie, which the API sets on first use. Another owner's ids return 404.

## Health and metadata

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/health/ready` | Checks the database; returns engine and API versions |
| GET | `/api/v1/meta` | Limits, retention, disclaimer, engine and calibration versions |
| GET | `/api/v1/calibration` | Threshold registry: the basis (`published`, `informed`, `judgement`) and cited references of every severity rule, plus published examples run through the engine. Each finding in an analysis result also carries `threshold_basis` |
| GET | `/api/v1/strategies` | Built-in strategies with `kind` (`per_symbol` or `ranking`), default parameters and integer parameters. Ranking strategies need a multi-symbol OHLCV file (the analysis fails with a reason otherwise); files may hold up to 500 symbols for ranking and 50 for per-symbol sleeve portfolios |
| POST | `/api/v1/metrics` | `{"returns": [..], "periods_per_year"?: n, "risk_free_rate"?: x}` → summary metrics (stateless) |
| GET | `/api/v1/stats` | Counts for the current owner |

## Datasets

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/api/v1/datasets` | multipart: `file`, optional `kind` (`trades`/`ohlcv`/`returns`/`signals`) | 201 `{dataset, preview}`; preview has detected kind, suggested mapping with confidence, first rows |
| GET | `/api/v1/datasets` | | list |
| POST | `/api/v1/datasets/{id}/validate` | `{kind, mapping, percent?}` | `{mapping, report}` data-quality report |
| POST | `/api/v1/membership-files` | multipart: `file` with symbol, date added, optional date removed | 201 `{dataset, report}`; attach to a multi-symbol `ohlcv` or a `signals` panel audit with `membership_dataset_id` (422 for other kinds) |
| DELETE | `/api/v1/datasets/{id}` | | 204; cascades to analyses and share links |

Errors: 413 too large or too many rows, 415 wrong type, 422 unparseable or bad mapping, 410 raw
file purged by retention.

## Analyses

| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/analyses` | `{dataset_id, kind, name, mapping, config, benchmark_dataset_id?, percent?}` → 202 with status `queued`. `config` is `AnalysisConfig` (see `schemas.py`); `kind=ohlcv` requires `config.strategy`; `membership_dataset_id` (optional) attaches a membership file to `ohlcv` or `signals` audits; `kind=signals` (map `symbol` for a cross-sectional panel) uses `config.label_horizon` (1–2520) and `config.cv_folds` (3–20) and rejects a benchmark or trial grid (422); `config.split_fraction` (0.5–0.9) sets the early/late stability split and `config.declared_synthetic` (true/false/null) records the user's own statement about the data; `pbo_blocks` must be even; 429 if the owner already has 3 running |
| GET | `/api/v1/analyses` | Summaries, newest first (max 200) |
| GET | `/api/v1/analyses/{id}` | Status, progress stage, and `result` once completed |
| DELETE | `/api/v1/analyses/{id}` | 204 |
| GET | `/api/v1/analyses/{id}/report.pdf` | 16-section PDF |
| POST | `/api/v1/analyses/{id}/feedback` | `{useful, message?}` (up to 1,000 characters); 204, once per completed audit, stored without the owner or audit |
| POST | `/api/v1/analyses/{id}/share` | 201 `{url, token, expires_at}`; token shown once |
| DELETE | `/api/v1/analyses/{id}/share` | Revokes all links for the analysis |
| GET | `/api/v1/shared/{token}` | Redacted result (no file name, mapping or raw issue text) |
| GET | `/api/v1/shared/{token}/report.pdf` | Redacted PDF |

### Portfolio audits

An OHLCV dataset with a mapped `symbol` column holding 2 to 50 symbols is audited as an
equal-capital portfolio. The result then carries `portfolio` (`n_symbols`, `allocation`,
`calendar_bars`, `sleeves[]` with per-symbol first/last bar, trades, net P&L, `contribution`,
Sharpe, max drawdown, `ends_early`, `starts_late`, and `excluded_symbols`), plus
`strategy.symbols`, `strategy.open_positions_at_end` and a `universe_history` finding. An optional
`delisting_return` mapping (value on each symbol's last bar) adds `delisting_return` and
`delisting_pnl` to each sleeve. `portfolio.delisting_stress` holds the hypothetical −30% / −55% /
−100% scenarios when dropped symbols lack a supplied value. A
parameter grid is limited to 8,000 sleeve simulations; a larger one fails the analysis with that reason.

## Trial grids (optimisation results)

| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/trial-grids` | multipart `file`: wide (date + one return column per variant) or long (date, variant, return). 201 `{dataset, summary, report, all_variants}`; 422 if fewer than 2 usable variants or 20 complete dates |

Attach a grid to a trade or returns audit with `trial_dataset_id` in `POST /api/v1/analyses`, and
optionally name the audited variant with `config.selected_trial`. OHLCV audits reject a grid
(they build their own by re-simulation). A grid cannot be validated or audited on its own.

Variant names of the form `fast=10|slow=50` (or `lb:20 z:1.5`) add `robustness.parameter_grid`
(per-variant metrics and a heatmap with `chosen` and, beyond two parameters, `aggregation`) and
`robustness.parameter_stability` (with `centre_variant` and `centre_source`). Every grid also
adds `robustness.walk_forward` with `source: "uploaded trial grid"`. If names cannot be read,
`parameter_grid.reason` says why.

## Comparison

`GET /api/v1/compare?ids=a,b[,c,d]`: 2 to 4 of the caller's completed audits side by side:
outcome, composite, coverage, dimension scores, key metrics, every check's severity per audit,
reproducibility hashes, growth-of-1 curves and notes on whether the audits are like-for-like.
Values are copied from the stored results, never recomputed. 404 for another owner's audit,
409 if one has not completed.

## Samples (synthetic)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/samples` | The nine synthetic datasets with descriptions |
| GET | `/api/v1/samples/{id}/csv` | Download the CSV |
| POST | `/api/v1/samples/{id}/run` | Stores the sample as a dataset marked synthetic and queues its audit |

## Access key (cross-device access)

| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/access-key/reveal` | Returns `{key, analyses, datasets}` for this browser (`no-store`) |
| POST | `/api/v1/access-key/use` | `{"key": "..."}` switches this browser to that key; 404 if the key holds no data |
| POST | `/api/v1/access-key/rotate` | Moves all data to a new key and returns it; the old key stops working everywhere |

All POST and DELETE requests are refused with 403 when the browser marks them cross-site.

## Account data

`DELETE /api/v1/me` deletes every dataset, analysis and share link for the current owner.

## Limits

POST and DELETE under `/api/` are rate limited (default 30 per minute per owner cookie, or per
client IP without one). Responses carry security headers and `Cache-Control: no-store`.
