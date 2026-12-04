Start-Sleep -Seconds 30
docker compose -f infrastructure/kafka/docker-compose.yml ps#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE=(docker compose -f "$ROOT/infrastructure/kafka/docker-compose.yml")
topic="airpulse-m5-smoke-$(date +%s)"
cleanup() { "${COMPOSE[@]}" exec -T kafka kafka-topics.sh --bootstrap-server localhost:9092 --delete --topic "$topic" >/dev/null 2>&1 || true; }
trap cleanup EXIT
"${COMPOSE[@]}" exec -T kafka kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic "$topic" --partitions 1 --replication-factor 1 >/dev/null
message="airpulse-m5-smoke-$(date -u +%FT%TZ)"
printf '%s\\n' "$message" | "${COMPOSE[@]}" exec -T kafka kafka-console-producer.sh \
  --bootstrap-server localhost:9092 --topic "$topic"
received="$("${COMPOSE[@]}" exec -T kafka kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic "$topic" --from-beginning --max-messages 1 --timeout-ms 10000)"
[[ "$received" == "$message" ]]
echo "PASS: Kafka produce/consume smoke test"
