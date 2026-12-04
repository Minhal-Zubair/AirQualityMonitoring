#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE=(docker compose -f "$ROOT/infrastructure/kafka/docker-compose.yml")
topics=(air-quality-raw air-quality-processed air-quality-alerts air-quality-dead-letter)
for topic in "${topics[@]}"; do
  "${COMPOSE[@]}" exec -T kafka kafka-topics.sh --bootstrap-server localhost:9092 \
    --create --if-not-exists --topic "$topic" --partitions 2 --replication-factor 1
done
"${COMPOSE[@]}" exec -T kafka kafka-topics.sh --bootstrap-server localhost:9092 --list
