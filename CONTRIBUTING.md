# Contributing

Thanks for helping build Backtest Autopsy. The project is in early development; check `DEVELOPMENT_STATUS.md` and `ROADMAP.md` before proposing work.

## Development principles

- Do not claim a capability works until it is implemented and tested.
- Make calculations explicit, independently verifiable, and reproducible.
- Include units, return conventions, annualization assumptions, and limitations in metric changes.
- Prefer small, reviewable changes and focused tests. Never use real or confidential financial data in fixtures.
- Do not add a dependency without documenting its purpose and reviewing its maintenance and security posture.

## Local checks

Backend: `cd backend && python -m pip install -e '.[dev]' && pytest`

Frontend: `cd frontend && npm install && npm run typecheck && npm run build`

## Pull requests

Describe the problem, implementation, assumptions, and validation performed. Include sample inputs and expected outputs for quantitative changes. Explain limitations and any migration or security implications. Do not include secrets, personal financial data, or claims of investment performance.

## Issues

Use minimal synthetic examples. Security vulnerabilities should be reported according to `SECURITY.md`, not in public issues.
