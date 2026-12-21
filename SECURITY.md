# SECURITY.md

_Last updated: 2026-12-21_

## Reporting a vulnerability

Please open a private GitHub security advisory on this repository rather than a public issue.

## Data handling (honest summary)

- Uploaded files are processed **on the server that runs the API**. Nothing runs only in the
  browser, and the UI says so.
- No dataset, result or metadata is sent to any third-party AI or analytics service.
- Raw uploads are stored under `BA_DATA_DIR/uploads`, or in an S3-compatible bucket when
  `BA_STORAGE_BACKEND=s3` (objects written with server-side encryption by default, credentials
  from the standard AWS variables), and deleted after `BA_RETENTION_DAYS`
  (default 30). Results are deleted after `BA_RESULT_RETENTION_DAYS` (default 180). A purge runs
  at startup and hourly.
- Users can delete a dataset (cascades to its analyses and share links), an analysis, or
  everything they own (`DELETE /api/v1/me`, exposed in Settings).
- An `AuditLog` table records actions (upload, delete, share) by owner hash, never file contents.

## Public demo mode

With `BA_DEMO_MODE=true` the API refuses dataset and trial-grid uploads (403) and only audits
synthetic samples, so a shared demo server never holds visitor data. Tested in the API suite and
by `tests/e2e/demo.mjs`.

## Identity and access

- There are no accounts yet. The first request sets a random 256-bit `ba_owner` cookie
  (HttpOnly, SameSite=Lax, `Secure` when `BA_COOKIE_SECURE=true`). The server stores only its
  SHA-256 hash, and every dataset and analysis query is filtered by that hash. Another owner's ids
  return 404, not 403, so their existence is not disclosed.
- Losing the cookie (clearing browser data) loses access to that data. This is a known limitation.

## Share links

- Opt-in per analysis, random 256-bit token, stored hashed, expiring after `BA_SHARE_LINK_DAYS`
  (default 30), revocable at any time.
- Shared views are **redacted**: no dataset file name, no column mapping, and data-quality issue
  messages are replaced by issue codes so raw row values never leak. Raw files are never
  downloadable through a share link.

## Upload validation

- Extensions `.csv`, `.tsv`, `.txt` only; MIME allow-list; size limit `BA_MAX_UPLOAD_MB`
  (default 50) enforced while reading; row limit `BA_MAX_ROWS` (default 2,000,000); max 200 columns.
- Rejects binaries: null bytes and magic signatures of ZIP/XLSX, PDF, executables, images and gzip.
- Stored under a server-generated id; the original name is sanitised and used for display only,
  so path traversal in filenames has no effect (tested).
- Parsing uses pandas with `dtype=str`; no formula evaluation, pickle or eval.

## HTTP hardening

- API responses: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer`, a deny-all `Content-Security-Policy`, `Cache-Control: no-store`.
- The frontend sets matching headers. CORS is restricted to `BA_CORS_ORIGINS`; in the default
  setup the browser reaches the API through the Next.js proxy on the same origin.
- Rate limit on POST and DELETE under `/api/` (`BA_RATE_LIMIT_PER_MINUTE`, default 30 per client)
  and at most `BA_MAX_JOBS_PER_OWNER` (default 3) concurrent analyses per owner.
- Containers run as a non-root user; compose binds ports to 127.0.0.1.

## Dependency auditing

CI runs `pip-audit` over the runtime Python dependencies (including the postgres and s3 extras)
and `npm audit --audit-level=high` on every push to main and every pull request. Both were clean on
2026-12-21.

## Secrets

No secrets are in the repository. Configuration comes from environment variables (`.env.example`
documents them). The default setup's only credential is the PostgreSQL password in `.env`; S3 credentials, when
used, also come from the environment. Storage keys are server-generated and validated, so a key
can never point outside the upload directory or bucket prefix (tested).

## Known gaps

- The rate limiter is in-memory and per-process; behind several instances it needs Redis or the
  host's edge rate limiting. It keys on the client IP as seen by the API, so behind a proxy it
  must be configured to trust forwarded headers (not done yet).
- No accounts, so no cross-device access and no MFA.
- No antivirus scanning of uploads (files are parsed as text only).
- No CSRF token; mitigated by SameSite=Lax cookies and JSON bodies, which need a CORS preflight.
