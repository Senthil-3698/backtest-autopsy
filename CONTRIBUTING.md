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
pip install -e quantitative_engine[test] -e backend[dev]
pytest quantitative_engine/tests backend/tests

cd frontend && npm ci && npm run typecheck && npm run build
```

End-to-end: start the API on :8000 and `npm start` on :3000, install Playwright with Chromium,
then `node tests/e2e/smoke.mjs`. See `documentation/TESTING.md`.

## Pull requests

Describe the problem, the change, assumptions and how you validated it. For quantitative changes
include a small input and its expected output. Report security issues per `SECURITY.md`.
