#!/usr/bin/env bash
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="$ROOT/run"

for name in frontend backend collector m11_persistence m10_windows m8_streaming; do
  file="$PID_DIR/$name.pid"

  if [[ ! -f "$file" ]]; then
    continue
  fi

  pid="$(cat "$file")"

  if kill -0 "$pid" 2>/dev/null; then
    echo "[STOPPING] $name (PID $pid)"
    pkill -TERM -P "$pid" 2>/dev/null || true
    kill -TERM "$pid" 2>/dev/null || true
  else
    echo "[NOT RUNNING] $name"
  fi

  rm -f "$file"
done

echo "Stopping Kafka..."
docker compose -f "$ROOT/infrastructure/kafka/docker-compose.yml" stop

echo "AirPulse stop sequence completed."
