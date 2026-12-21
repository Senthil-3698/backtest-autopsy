# backend/

FastAPI service, package `backtest_autopsy` (in `src/`). Imports the `autopsy_engine` package.

```bash
pip install -e ../quantitative_engine -e .[dev]
uvicorn backtest_autopsy.api:app --port 8000     # OpenAPI docs at /docs
pytest tests
```

Modules: `config.py` (BA_* settings), `db.py` (models), `security.py` (owner cookie, uploads,
rate limiting), `jobs.py` (background runner, retention purge), `api.py` (routes),
`reports/pdf.py` (16-section PDF). Endpoints: `../documentation/API_DOCUMENTATION.md`.
