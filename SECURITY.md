# SECURITY.md

_Last updated: 2026-12-22_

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
- Page visits are counted as daily totals per site area and kind of source (`visit_counts`, `visits.py`).
  No cookie, address, browser detail, full URL or referring address is stored, and the endpoint accepts
  only labels from fixed lists, so shared-report tokens cannot end up there. Anyone can inflate the
  totals, so treat them as a rough guide.
- Report feedback (`feedback`, `POST /api/v1/analyses/{id}/feedback`) stores the UTC day, useful or not, an
  optional message of up to 1,000 characters, the workflow and whether it was a sample. It holds no owner,
  audit id, address or time of day, so "Delete all my data" cannot remove it; the form says so before
  sending. The audit keeps only a flag that feedback was given, which limits it to one answer; on a
  quiet day that flag and the server log could still hint at who wrote, so this is unlinked, not anonymous
  against the operator. At most 500
  answers are stored per day, and they are deleted after 365 days. Messages are untrusted text: do not follow
  links or instructions in them. Off in demo mode.
- An `AuditLog` table records actions (upload, delete, share) by owner hash, never file contents.

## Public demo mode

With `BA_DEMO_MODE=true` the API refuses dataset and trial-grid uploads (403) and only audits
synthetic samples, so a shared demo server never holds visitor data. Tested in the API suite and
by `tests/e2e/demo.mjs`.

## Identity and access

- There are no accounts or passwords. The first request sets a random 256-bit `ba_owner` cookie
  (HttpOnly, SameSite=Lax, `Secure` when `BA_COOKIE_SECURE=true`): the visitor's **access key**.
  The server stores only its SHA-256 hash, and every dataset and analysis query is filtered by
  that hash. Another owner's ids return 404, not 403, so their existence is not disclosed.
- Cross-device access (Settings, "Access on another device"): `POST /api/v1/access-key/reveal`
  returns the key to the page (POST and `no-store`, so it is never prefetched or cached);
  `POST /api/v1/access-key/use` switches a browser to a key, and refuses keys that hold no data so
  a typo cannot silently show an empty workspace; `POST /api/v1/access-key/rotate` moves all data
  to a new key and revokes the old one everywhere. Anyone holding the key has full access to that
  workspace, as the UI states.
- Trade-off: the reveal endpoint makes the HttpOnly cookie value readable by the site's own
  scripts on request, so an XSS flaw could exfiltrate it. React escapes all rendered content, no
  HTML from users is rendered, and API responses carry a deny-all CSP. Rotating the key revokes a
  leaked one.

## Cross-site request protection

POST and DELETE requests under `/api/` are refused (403) when the browser marks them
`Sec-Fetch-Site: cross-site`, or, for browsers without that header, when `Origin` is not one of
the site's own origins (`BA_CORS_ORIGINS`, `BA_PUBLIC_BASE_URL`). Without this, a cross-site form
POST could replace a visitor's owner cookie (the Lax cookie is not sent, so a new one would be
issued) or plant an attacker's access key. JSON endpoints additionally reject non-JSON bodies.
Tested in `backend/tests/test_queue_and_access.py`.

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
- The website sets matching headers plus a Content-Security-Policy (`default-src 'self'`, scripts and styles
  from this origin and inline, `connect-src 'self'`, `object-src 'none'`, `base-uri 'self'`,
  `form-action 'self'`, `frame-ancestors 'none'`). CORS is restricted to `BA_CORS_ORIGINS`; in the default
  setup the browser reaches the API through the Next.js proxy on the same origin.
- Rate limit on POST and DELETE under `/api/` (`BA_RATE_LIMIT_PER_MINUTE`, default 30 per client)
  and at most `BA_MAX_JOBS_PER_OWNER` (default 3) concurrent analyses per owner.
- At most `BA_MAX_QUEUED_JOBS` (default 50) analyses wait in the queue site-wide; beyond that the API
  answers 503 with `Retry-After`. Request bodies larger than the upload limit are refused from
  `Content-Length` before they are read.
- Containers run as a non-root user; compose binds ports to 127.0.0.1.

## Dependency auditing

CI runs `pip-audit` over the runtime Python dependencies (including the postgres and s3 extras)
and `npm audit --audit-level=high` on every push to main and every pull request. Both were clean on
2026-12-21.

### Accepted advisories

| Advisory | Package | Why it is accepted | Review |
|---|---|---|---|
| CVE-2026-137940 (published 2026-12) | pillow 13.0.0 | Crash in `ImageMath` integer divide/modulo on a crafted mode-`I` image. No fixed release exists yet. Pillow is only a transitive dependency of Matplotlib and ReportLab for drawing our own charts; the app never opens user-supplied images (uploads are text tables only) and never calls `ImageMath`. | Remove the CI ignore and upgrade when a fixed Pillow is released |

## Secrets

No secrets are in the repository. Configuration comes from environment variables (`.env.example`
documents them). The default setup's only credential is the PostgreSQL password in `.env`; S3 credentials, when
used, also come from the environment. Storage keys are server-generated and validated, so a key
can never point outside the upload directory or bucket prefix (tested).

## Known gaps

- Several instances: set `BA_RATE_LIMIT_BACKEND=database` so every instance counts against the
  same limit (fixed one-minute windows in the shared database). Requests without an owner cookie
  are keyed on the client IP, which behind a proxy needs `BA_TRUSTED_PROXY_HOPS`.
- No accounts, so no MFA; access is by possession of the access key.
- No antivirus scanning of uploads (files are parsed as text only).
