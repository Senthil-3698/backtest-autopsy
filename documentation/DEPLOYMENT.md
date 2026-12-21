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

## Option 2: free public demo (Vercel + Render)

| Piece | Host | Free-tier facts (source) |
|---|---|---|
| Frontend | Vercel Hobby | Free; functions up to 300 s; 100 GB data transfer; 4 active CPU-hours; 1M invocations per month ([vercel.com/docs/plans/hobby](https://vercel.com/docs/plans/hobby)). Hobby is intended for personal, non-commercial use; confirm the current fair-use terms. |
| API | Render free web service | Spins down after 15 minutes idle and takes about a minute to wake; 750 instance hours per month; **ephemeral filesystem, no persistent disk** ([render.com/docs/free](https://render.com/docs/free)) |
| Database | Render free Postgres | Expires 30 days after creation (14-day grace), 1 GB, one per workspace, no backups ([render.com/docs/free](https://render.com/docs/free)) |

Consequences you must accept or engineer around:

- With the default local storage, uploaded raw files are lost whenever the Render instance
  restarts or spins down (results in Postgres survive). Set `BA_STORAGE_BACKEND=s3` with an
  S3-compatible bucket to keep them (see below).
- The free database is deleted after 30 days. Use a longer-lived free Postgres (for example Neon;
  check its current limits) or accept a demo-only lifetime.
- Cold starts make the first request after idle slow; the UI shows job progress, but an upload can
  time out at the frontend proxy during a cold start. Retry once.
- A single instance is required: rate limiting and the job queue are in-process.

Steps:

1. **Render**: New Web Service from this repo, runtime Docker, Dockerfile at the root. Env:
   `BA_ENVIRONMENT=production`, `BA_DATABASE_URL=postgresql+psycopg://...` (from the Render
   database, change the scheme), `BA_CORS_ORIGINS=https://<your-vercel-domain>`,
   `BA_PUBLIC_BASE_URL=https://<your-vercel-domain>`, `BA_COOKIE_SECURE=true`. Health check path
   `/health/ready`.
2. **Vercel**: import the repo, root directory `frontend`, env `BACKEND_URL=https://<render-service>.onrender.com`
   (it is read at build time by the rewrites, so redeploy after changing it).
3. Open the Vercel URL, run a sample audit, download its PDF and create and revoke a share link.

Because the browser talks to the Vercel origin and Vercel proxies to Render, the owner cookie is
first-party on the Vercel domain.

## Object storage for uploads

Set `BA_STORAGE_BACKEND=s3`, `BA_S3_BUCKET`, and for non-AWS stores `BA_S3_ENDPOINT_URL`, plus
`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. Objects are written as `<prefix>/<dataset id>.csv`
with `ServerSideEncryption=AES256` unless `BA_S3_SSE` is empty. Give the credentials only
PutObject, GetObject and DeleteObject on that prefix, and keep the bucket private. Free tiers
change; check the provider's current limits before relying on one.

Verification so far: unit tests with an in-memory client, and a round trip through the real boto3
client against a local S3-protocol emulator (moto server). Not yet tested against a hosted
provider.

## Migrations

The API applies Alembic migrations at startup. To create a new one after changing `db.py`:
`cd backend && alembic revision --autogenerate -m "..."`. It compares the models with the
database named by `sqlalchemy.url` in `alembic.ini` (by default the local SQLite file the dev
server creates, which is at the current head). Review the generated file before committing.
A test fails if the models and migrations drift apart.

## Environment variables

All backend settings use the `BA_` prefix and are documented in `.env.example` and
`backend/src/backtest_autopsy/config.py`. The frontend needs only `BACKEND_URL` at build time.
