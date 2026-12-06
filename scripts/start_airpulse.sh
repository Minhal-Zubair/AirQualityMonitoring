#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="$ROOT/.venv/bin/python"
PID_DIR="$ROOT/run"
LOG_DIR="$ROOT/logs"

mkdir -p "$PID_DIR" "$LOG_DIR"

if [[ -z "${SPARK_LOCAL_IP:-}" ]]; then
  SPARK_LOCAL_IP="$(hostname -I | awk '{print $1}')"
  SPARK_LOCAL_IP="${SPARK_LOCAL_IP:-127.0.0.1}"
  export SPARK_LOCAL_IP
fi
export AIRPULSE_SPARK_UI_HOST="${AIRPULSE_SPARK_UI_HOST:-$SPARK_LOCAL_IP}"

if [[ ! -x "$PYTHON" ]]; then
  echo "ERROR: Python virtual environment not found: $PYTHON"
  exit 1
fi
export PYSPARK_PYTHON="$PYTHON"
export PYSPARK_DRIVER_PYTHON="$PYTHON"

if [[ ! -x "$ROOT/frontend/node_modules/.bin/vite" ]]; then
  echo "ERROR: Frontend dependencies missing. Run npm install in frontend first."
  exit 1
fi

start_job() {
  local name="$1"
  local pattern="$2"
  shift 2

  local existing
  existing="$(pgrep -f "$pattern" | head -n 1 || true)"

  if [[ -n "$existing" ]]; then
    echo "$existing" > "$PID_DIR/$name.pid"
    echo "[RUNNING] $name (existing PID $existing)"
    return
  fi

  setsid "$@" >> "$LOG_DIR/$name.log" 2>&1 < /dev/null &
  local pid=$!
  echo "$pid" > "$PID_DIR/$name.pid"
  sleep 2

  if kill -0 "$pid" 2>/dev/null; then
    echo "[STARTED] $name (PID $pid)"
  else
    echo "[ERROR] $name failed. Check logs/$name.log"
    return 1
  fi
}

echo "===== Starting Kafka ====="
docker compose -f infrastructure/kafka/docker-compose.yml up -d

echo "Waiting for Kafka health..."
for i in $(seq 1 60); do
  health="$(docker inspect --format '{{.State.Health.Status}}' airpulse-kafka 2>/dev/null || true)"
  if [[ "$health" == "healthy" ]]; then
    echo "[READY] Kafka is healthy"
    break
  fi
  if [[ "$i" -eq 60 ]]; then
    echo "[ERROR] Kafka did not become healthy."
    exit 1
  fi
  sleep 2
done

echo "===== Starting Spark pipeline ====="

start_job "m8_streaming" '[s]park/jobs/m8_streaming.py' \
  "$PYTHON" spark/jobs/m8_streaming.py --starting-offsets earliest

start_job "m10_windows" '[s]park/jobs/m10_windows.py' \
  "$PYTHON" spark/jobs/m10_windows.py \
  --starting-offsets earliest \
  --window-duration "5 minutes" \
  --watermark-delay "10 minutes" \
  --thresholds-json '{"pm25":{"value":35,"unit":"µg/m³"}}'

start_job "m11_persistence" '[s]park/jobs/m11_persistence.py' \
  "$PYTHON" spark/jobs/m11_persistence.py --starting-offsets earliest

echo "===== Starting data collector ====="
start_job "collector" '[p]roduce_air_quality.py' \
  "$PYTHON" -u scripts/produce_air_quality.py --interval-seconds 300

echo "===== Starting API backend ====="
start_job "backend" '[u]vicorn backend.app.main:app' \
  "$PYTHON" -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000

echo "===== Starting frontend ====="
start_job "frontend" '[v]ite.*--host 0.0.0.0' \
  bash -c 'cd "$1" && exec "$2" --host 0.0.0.0' _ \
  "$ROOT/frontend" "$ROOT/frontend/node_modules/.bin/vite"

echo
echo "======================================"
echo "AirPulse startup sequence completed."
echo "Dashboard: http://localhost:5173"
echo "API docs:  http://localhost:8000/docs"
echo "Logs:      $LOG_DIR/"
echo "Stop:      ./scripts/stop_airpulse.sh"
echo "======================================"
