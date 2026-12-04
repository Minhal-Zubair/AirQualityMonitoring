#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
docker compose -f "$ROOT/infrastructure/kafka/docker-compose.yml" exec -T kafka \
  kafka-topics.sh --bootstrap-server localhost:9092 --describe
