# Architecture and Resource Profile

## Target flow
Validated provider adapters -> canonical records -> Kafka raw topic -> Spark Structured Streaming -> processed/alerts topics -> SQLite + Parquet -> FastAPI REST/WebSocket -> React dashboard.

## Resource profile
- Spark M8/M10/M11 use a constrained laptop profile: 512 MiB driver heap, `local[1]`, one configured shuffle partition, and a 500-record Kafka cap per micro-batch. Existing M10/M11 checkpoint metadata restored two shuffle partitions during the latest recovery; the checkpoints were preserved, so the configured value is not yet effective for those recovered queries.
- Kafka: one KRaft broker, replication factor 1, no Zookeeper, no Kafka UI.
- Docker: Kafka only; Spark/backend/frontend run in WSL for development.
- Service lifecycle: run source probe alone; later run Kafka smoke tests alone; only run Kafka + Spark together for streaming tests; start UI/backend after the data path works.
- Avoid large history downloads and excessive tiny Parquet files.

## Accurate PDC wording
`local[1]` keeps the three always-on streaming drivers within the memory budget of an 8 GB laptop; it still runs Spark Structured Streaming continuously, with the existing checkpoints, event-time windows, and watermark. The Kafka cap bounds catch-up batches without discarding offsets. This is local single-worker execution, not a distributed multi-machine cluster. Benchmark methodology may use a different local master for controlled comparisons.

## Reference repository observations
The supplied reference project uses OpenWeatherMap -> Kafka -> Spark Structured Streaming, with an optional Python fallback, Flask/Socket.IO dashboard, SQLite and Gradient Boosting prediction. Useful reference ideas: end-to-end pipeline separation, explicit stream processing, persistent storage, alert/insight panels and AQI-focused UI. The blueprint stack is retained instead: FastAPI + React/TypeScript, and the fallback processor will not be used to pretend Spark ran. The ML prediction model is not in the blueprint's required scope and is not part of the first implementation plan.
