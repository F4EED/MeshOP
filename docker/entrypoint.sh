#!/bin/sh
set -eu

export PYTHONPATH=/app/server
python3 -c "from meshop.bootstrap import prepare; prepare()"

mosquitto -c /data/mosquitto.conf &
MOSQ_PID=$!

python3 -m uvicorn meshop.app:app --app-dir /app/server --host 0.0.0.0 --port 8080 &
UV_PID=$!

term() {
  kill "$MOSQ_PID" "$UV_PID" 2>/dev/null || true
}
trap term INT TERM

wait
