# DEPLOYMENT.md

_Free-tier facts checked on 2026-12-21. Providers change terms: re-check before deploying._
Nothing has been deployed by the project yet.

## Option 1: one machine with Docker (recommended for real use)

```bash
cp .env.example .env          # change POSTGRES_PASSWORD; set BA_COOKIE_SECURE=true behind HTTPS
docker compose up --build -d  # api, frontend, postgres 16; ports bound to 127.0.0.1
```

Put a TLS reverse proxy (Caddy, nginx) in front of port 3000. If that proxy appends to
`X-Forwarded-For` and also fronts the API directly, set `BA_TRUSTED_PROXY_HOPS=1`; otherwise leave 0.
Back up the `postgres_data` and `api_data` volumes. The API's database URL is built from
`POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`, so change the password in one place only.

Status: verified on 2026-12-21. Both images build, the stack starts on PostgreSQL 16, migrations
apply, the full Playwright journey passes against it, and data survives an API restart. CI repeats
this on every push to main.

## Option 2: free public demo (Render + Vercel), synthetic samples only

The repository ships a Render Blueprint (`render.yaml`) for the API and its database. The demo
runs with `BA_DEMO_MODE=true`: uploads are refused (HTTP 403) and the New Autopsy page explains
why, so no visitor data is ever stored on the shared server. Visitors can run the five synthetic
samples, open every dashboard tab, download PDFs, share links and compare audits.

| Piece | Host | Free-tier facts (checked 2026-12-21) |
|---|---|---|
| API | Render free web service | Spins down after 15 minutes idle and takes about a minute to wake; 750 instance hours per month; ephemeral filesystem ([render.com/docs/free](https://render.com/docs/free)) |
| Database | Render free Postgres | 1 GB; expires 30 days after creation with a 14-day grace period; no backups ([render.com/docs/free](https://render.com/docs/free)) |
| Frontend | Vercel Hobby | Free for personal, non-commercial use; 100 GB transfer; 1M function invocations per month ([vercel.com/docs/plans/hobby](https://vercel.com/docs/plans/hobby)) |

Measured locally with the API container limited to 0.1 CPU and 512 MB (an approximation of a
small free instance, not Render itself): startup about 30 s, each sample audit 13 to 16 s, a PDF
about 7 s, memory about 200 MB.

### Steps (about 10 minutes)

1. **Render** → New → Blueprint → connect `Senthil-3698/backtest-autopsy` → Render reads
   `render.yaml` and proposes the `backtest-autopsy-api` service and `backtest-autopsy-db`.
   When asked for `BA_PUBLIC_BASE_URL` and `BA_CORS_ORIGINS`, enter the Vercel URL you will get in
   step 2 (you can fill these in afterwards under the service's Environment tab). Apply.
   Wait for the deploy, then open `https://<service>.onrender.com/health/ready`: it should
   return `{"status":"ready", ...}`.
2. **Vercel** → Add New → Project → import the same repository → set **Root Directory** to
   `frontend` → add the environment variable `BACKEND_URL=https://<service>.onrender.com` →
   Deploy. The build fails on purpose if `BACKEND_URL` is missing.
3. Put the Vercel URL into the two Render variables from step 1 if you skipped them, and
   redeploy the API.
4. Open the Vercel URL, run a sample, open its PDF, and check that New Autopsy shows
   "Uploads are switched off on this public demo".

Things to know:

- The free database expires after 30 days. Recreate it (Render shows a notice), or point
  `BA_DATABASE_URL` at another Postgres such as Neon; `postgres://` and `postgresql://` URLs are
  accepted as-is.
- Results are kept 7 days and the rate limit is 60 write requests per minute per visitor
  (`render.yaml`), to stay inside the free database and CPU.
- `autoDeployTrigger: checksPass` redeploys the API only after CI passes on `main`.
- To accept real uploads on a hosted instance, remove `BA_DEMO_MODE`, use object storage for
  uploads (below), and read `SECURITY.md` first.

Verified locally on 2026-12-21: the API image with `PORT` injected, `BA_DEMO_MODE=true` and a
`postgresql://` URL; the frontend built as on Vercel (guard fails without `BACKEND_URL`, build
succeeds with it); `tests/e2e/demo.mjs` passes. Not yet deployed to Render or Vercel.

## Object storage for uploads

Set `BA_STORAGE_BACKEND=s3`, `BA_S3_BUCKET`, and for non-AWS stores `BA_S3_ENDPOINT_URL`, plus
`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. Objects are written as `<prefix>/<dataset id>.csv`
with `ServerSideEncryption=AES256` unless `BA_S3_SSE` is empty. Give the credentials only
PutObject, GetObject and DeleteObject on that prefix, and keep the bucket private. Free tiers
change; check the provider's current limits before relying on one.

Verification so far: unit tests with an in-memory client, and a round trip through the real boto3
client against a local S3-protocol emulator (moto server). Not yet tested against a hosted
provider.

## Dependency pinning

The API image installs exact versions from `requirements/runtime.lock` (pip constraints), and CI
audits that same file with `pip-audit`. To pick up security fixes, regenerate the lock files as
described in `CONTRIBUTING.md` and let CI run.

## Migrations

The API applies Alembic migrations at startup. To create a new one after changing `db.py`:
`cd backend && alembic revision --autogenerate -m "..."`. It compares the models with the
database named by `sqlalchemy.url` in `alembic.ini` (by default the local SQLite file the dev
server creates, which is at the current head). Review the generated file before committing.
A test fails if the models and migrations drift apart.

## Environment variables

All backend settings use the `BA_` prefix and are documented in `.env.example` and
`backend/src/backtest_autopsy/config.py`. The frontend needs only `BACKEND_URL` at build time.
