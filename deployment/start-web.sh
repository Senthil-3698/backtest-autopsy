#!/bin/sh
# Starts the API on 127.0.0.1:8000 and the website on $PORT (default 10000). If either process
# exits, the other is stopped and the container exits, so the host restarts it as a whole.
set -eu
PORT="${PORT:-10000}"

uvicorn backtest_autopsy.api:app --host 127.0.0.1 --port 8000 --workers 1 &
API_PID=$!

# Wait up to 120 s for the API (migrations run at start-up) before opening the public port.
i=0
until python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)" 2>/dev/null; do
  i=$((i + 1))
  if [ "$i" -gt 120 ] || ! kill -0 "$API_PID" 2>/dev/null; then
    echo "API did not become ready" >&2
    kill "$API_PID" 2>/dev/null || true
    exit 1
  fi
  sleep 1
done

cd "${WEB_DIR:-/app/web}"
PORT="$PORT" HOSTNAME=0.0.0.0 node server.js &
WEB_PID=$!

trap 'kill "$API_PID" "$WEB_PID" 2>/dev/null || true' TERM INT
# Exit as soon as either process stops.
while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 2
done
kill "$API_PID" "$WEB_PID" 2>/dev/null || true
wait 2>/dev/null || true
exit 1
