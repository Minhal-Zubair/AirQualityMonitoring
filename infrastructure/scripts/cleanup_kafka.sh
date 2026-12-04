#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
echo "This removes the Kafka container AND its persisted topic data."
read -r -p "Type DELETE-KAFKA-DATA to continue: " answer
[[ "$answer" == "DELETE-KAFKA-DATA" ]] || { echo "Cancelled."; exit 1; }
docker compose -f "$ROOT/infrastructure/kafka/docker-compose.yml" down -v
