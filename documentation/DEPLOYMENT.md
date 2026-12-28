# DEPLOYMENT.md

_Free-tier facts checked on 2026-12-21. Providers change terms: re-check before deploying._
Deployment needs the owner's own hosting account; see Option 2 for the one-click path.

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

## Option 2: free public website on Render (one click)

`render.yaml` deploys **one** free web service built from `Dockerfile.web` (the website and the
API in one container; the API listens on 127.0.0.1 and is reached through the site's `/api`
proxy) plus a free PostgreSQL database. One public URL serves everything; no CORS settings and no
second host are needed.

[Deploy to Render](https://render.com/deploy?repo=https://github.com/Senthil-3698/backtest-autopsy)

| Piece | Free-plan facts (checked 2026-12-21, [render.com/docs/free](https://render.com/docs/free)) |
|---|---|
| Web service | Spins down after 15 minutes idle and takes about a minute to wake; 750 instance hours per month per workspace; ephemeral filesystem; single instance |
| Database | 1 GB; expires 30 days after creation with a 14-day grace period; no backups; one free database per workspace |

Default settings in `render.yaml` (change them in the service's Environment tab):

- Uploads **on**, up to 10 MB and 200,000 rows (the instance has 512 MB of memory). Uploaded files
  are deleted after 1 day, audit results and share links after 7 days. The site states that files
  are processed on the server. Set `BA_DEMO_MODE=true` to allow the synthetic samples only.
- Because the filesystem is ephemeral, an upload is lost if the service restarts or spins down
  before it is audited; results already computed are in the database and survive. Set
  `BA_STORAGE_BACKEND=s3` with a bucket to keep uploads across restarts.
- One analysis runs at a time (`BA_MAX_WORKERS=1`); others wait in the queue.
- The images set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to 1. On a
  host that exposes many cores but grants a small CPU share, multi-threaded BLAS spends several
  times the CPU for the same work (measured locally: 57 s of CPU with 4 threads vs 13 s with one,
  for the ML panel sample); results are unchanged.
- The website's `/api` proxy waits up to 5 minutes (`experimental.proxyTimeout` in
  `frontend/next.config.ts`; the Next.js default of 30 s made PDF downloads fail on the free CPU).
- `BA_ML_PROBE_MAX_ROWS` can lower the ML-panel leakage probe's row budget (default 20,000) to
  save CPU. It is off by default because a smaller probe changes the result: on the ML panel
  sample, 6,000 rows rated CV leakage High instead of Moderate. The report states the subset used.
- Share links use Render's `RENDER_EXTERNAL_URL`; set `BA_PUBLIC_BASE_URL` for a custom domain.
- When hosting a copy on another domain, build with `NEXT_PUBLIC_SITE_URL=https://your-domain`
  (canonical links, previews and sitemap default to https://backtestautopsy.com).

CI builds `Dockerfile.web` on every push and runs the full browser journey against it with a
512 MB memory limit (job "Single-service image").

### Steps (about 5 minutes)

1. Open the **Deploy to Render** link above and sign in to Render (GitHub sign-in works).
2. Render shows the `backtest-autopsy` service and the `backtest-autopsy-db` database from
   `render.yaml`, and asks for `BA_DATABASE_URL`: paste a Neon connection string (see below), or
   the Render database's internal URL once it exists. Click **Deploy Blueprint**. The first build takes several minutes.
3. Open `https://<service>.onrender.com/health`: it returns `{"status":"ok"}` when the site is up.
4. Open `https://<service>.onrender.com`, run a sample, open its PDF.

### Alternative: separate API (Render) and website (Vercel)

Use `Dockerfile` for the API as a Render web service with `BA_CORS_ORIGINS` and
`BA_PUBLIC_BASE_URL` set to the Vercel URL, and import the repository into Vercel with Root
Directory `frontend` and `BACKEND_URL=https://<api>.onrender.com`. The Vercel build fails on
purpose if `BACKEND_URL` is missing.

Things to know:

- The free Render database expires after 30 days. Neon's free plan does not (checked 2026-12-26:
  1 GB per project, 100 CU-hours a month, compute suspends after 5 idle minutes). Paste its
  connection string into `BA_DATABASE_URL`; `postgres://` and `postgresql://` URLs are accepted
  as-is and the tables are created at startup. Audits in the old database are not copied.
- Keep `BA_JOB_IDLE_POLL_SECONDS=3600` with Neon. By default the job queue reads the database every
  second, which would keep a 0.25 CU compute awake all month (about 183 CU-hours) if the site
  itself never sleeps. With the setting, it checks hourly after 10 quiet minutes; audits started on
  the site still run at once. Do not set it when a separate worker process runs the audits.
- Neon's free plan also allows 5 GB of outgoing database traffic per project a month and suspends the
  compute until the next billing cycle once that is used (checked 2026-12-27). Watch "Network
  transfer" on the Neon overview page. Each opened audit of a visitor's own data reads its stored
  result, a few hundred KB; lists and sample audits read very little.
- Results are kept 7 days and the rate limit is 60 write requests per minute per visitor
  (`render.yaml`), to stay inside the free database and CPU.
- `autoDeployTrigger: checksPass` redeploys only after CI passes on `main`.
  It has not always started; if the Events page shows no deploy, use Manual Deploy, Deploy latest commit.
- Visits are counted without cookies or outside services and written about once an hour. To read them,
  run this in Neon's SQL Editor (days are UTC; `internal` is people moving around after arriving):
  `SELECT day, source, sum(count) AS visits FROM visit_counts WHERE source <> 'internal' GROUP BY day, source ORDER BY day DESC, visits DESC;`
  Tag shared links to name their source, for example `https://backtestautopsy.com/?ref=whatsapp`.
- Report feedback has no page of its own. To read it, run this in Neon's SQL Editor:
  `SELECT day, useful, message, workflow, sample FROM feedback ORDER BY id DESC LIMIT 100;`
- Read `SECURITY.md` before accepting uploads on any hosted instance.
- Visitors keep access to their audits through a private access key (Settings, "Access on another
  device"); there are no accounts or emails.

Verified locally on 2026-12-22: `deployment/start-web.sh` with the standalone website and the API
on 127.0.0.1 (the container layout), the full Playwright smoke journey through the single port,
and access-key transfer between two browsers. The container itself is built and tested in CI.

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
