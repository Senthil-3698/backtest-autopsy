# Contributing

Read `CLAUDE.md` (rules), `DEVELOPMENT_STATUS.md` and `ROADMAP.md` before proposing work.

## Principles

- Do not claim a capability works until it is implemented and tested.
- Every metric needs a definition in `TECHNICAL_METHODOLOGY.md` / `documentation/QUANTITATIVE_FORMULAS.md`,
  a unit test, and preferably a hand-calculated check.
- Keep the engine free of web, database and network dependencies.
- Never use real or confidential financial data in fixtures. Synthetic data must be labelled synthetic.
- Never edit expected values just to make a test pass. Record the defect instead.
- New dependencies need a recorded reason in `MEMORY.md`.

## Setup and checks

```bash
python -m venv .venv && source .venv/bin/activate
pip install -c requirements/dev.lock -e quantitative_engine[test] -e backend[dev] mypy pandas-stubs scipy-stubs
(cd quantitative_engine && mypy autopsy_engine)      # strict mode, enforced in CI
pytest quantitative_engine/tests backend/tests

cd frontend && npm ci && npm run typecheck && npm run build
```

End-to-end: start the API on :8000 and `npm start` on :3000, install Playwright with Chromium,
then `node tests/e2e/smoke.mjs`. See `documentation/TESTING.md`.

## Dependency pinning

`requirements/runtime.lock` (what the Docker image installs) and `requirements/dev.lock` (CI and
development) are generated with [uv](https://github.com/astral-sh/uv) for Python 3.11 to 3.13 and
used as pip constraints, so every install resolves the same versions. After changing a
dependency range in a `pyproject.toml`, regenerate both:

```bash
uv pip compile --universal --python-version 3.11 quantitative_engine/pyproject.toml backend/pyproject.toml \
  --extra postgres --extra s3 -o requirements/runtime.lock
uv pip compile --universal --python-version 3.11 quantitative_engine/pyproject.toml backend/pyproject.toml \
  requirements/dev.in --extra postgres --extra s3 --extra dev --extra test -o requirements/dev.lock
```

## Pull requests

Describe the problem, the change, assumptions and how you validated it. For quantitative changes
include a small input and its expected output. Report security issues per `SECURITY.md`.
