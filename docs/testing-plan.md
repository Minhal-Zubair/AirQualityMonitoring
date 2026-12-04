# Testing plan

## Phase 1
- M0: `python3 scripts/verify_module0.py`
- M1: `python3 scripts/verify_environment.py`
- M2: run the provider probe; verify each saved fixture has retrieval timestamp, provider, city, response status and source classification; inspect units and measurement timestamps.

## Later phases
- M3 schema unit tests: valid/invalid payloads, null handling, units, timestamps, deterministic IDs.
- M4 adapter tests: timeout, retry, 429, empty response, outage and provenance.
- M5 Kafka smoke test: topic creation, produce/consume, restart.
- M7 Spark batch tests: schema, transformations, actions, SQL and expected aggregates.
- M8 streaming tests: Kafka -> Spark, checkpoint and restart.
- M9/M10 AQI/window tests: official boundary values, null/unsupported periods, event-time and late data.
- M11 persistence tests: idempotency, SQLite indexes and Parquet layout.
- M12–M18 API/UI tests: response contracts, websocket reconnect, empty/error/loading states, map provenance and filters.
- M19 benchmark: same input and equivalent work, repeated runs, warm-up/startup reported separately.
