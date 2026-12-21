# deployment/

The deployable files live at the repository root so tools find them by default:

- `Dockerfile`: API image (Python 3.12 slim, non-root, `/data` volume, health check)
- `frontend/Dockerfile`: Next.js standalone image (`BACKEND_URL` build arg)
- `compose.yaml`: API + frontend + PostgreSQL 16, bound to 127.0.0.1
- `.env.example`: every setting with its default
- `.github/workflows/ci.yml`: tests, typecheck, build and E2E

See [../documentation/DEPLOYMENT.md](../documentation/DEPLOYMENT.md) for procedures and free-tier limits.
