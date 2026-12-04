#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
docker compose -f infrastructure/kafka/docker-compose.yml up -d
docker compose -f infrastructure/kafka/docker-compose.yml ps
