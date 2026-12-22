# Backtest Autopsy API (FastAPI + quantitative engine)
FROM python:3.12-slim AS api

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    BA_DATA_DIR=/data
WORKDIR /app
COPY requirements/runtime.lock ./requirements/runtime.lock
COPY quantitative_engine ./quantitative_engine
COPY backend ./backend
# Exact versions from the lock file (see documentation/DEPLOYMENT.md, "Dependency pinning").
RUN pip install --no-cache-dir -c requirements/runtime.lock ./quantitative_engine "./backend[postgres,s3]" \
 && useradd --system --uid 10001 autopsy && mkdir -p /data && chown autopsy /data
USER autopsy
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT', '8000'))"
# Hosts such as Render inject PORT; default 8000 for compose.
CMD ["sh", "-c", "exec uvicorn backtest_autopsy.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
