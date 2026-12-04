# Architecture and Resource Profile

## Target flow
Validated provider adapters -> canonical records -> Kafka raw topic -> Spark Structured Streaming -> processed/alerts topics -> SQLite + Parquet -> FastAPI REST/WebSocket -> React dashboard.

## Resource profile
- Spark driver: start at 1 GiB; local master `local[2]`; shuffle partitions 2.
- Kafka: one KRaft broker, replication factor 1, no Zookeeper, no Kafka UI.
- Docker: Kafka only; Spark/backend/frontend run in WSL for development.
- Service lifecycle: run source probe alone; later run Kafka smoke tests alone; only run Kafka + Spark together for streaming tests; start UI/backend after the data path works.
- Avoid large history downloads and excessive tiny Parquet files.

## Accurate PDC wording
`local[2]` means Spark schedules tasks across two local worker threads. It demonstrates parallel processing on one computer, not a distributed multi-machine cluster. Spark UI jobs/stages/tasks and partition evidence will be captured in later Spark modules.

## Reference repository observations
The supplied reference project uses OpenWeatherMap -> Kafka -> Spark Structured Streaming, with an optional Python fallback, Flask/Socket.IO dashboard, SQLite and Gradient Boosting prediction. Useful reference ideas: end-to-end pipeline separation, explicit stream processing, persistent storage, alert/insight panels and AQI-focused UI. The blueprint stack is retained instead: FastAPI + React/TypeScript, and the fallback processor will not be used to pretend Spark ran. The ML prediction model is not in the blueprint's required scope and is not part of the first implementation plan.
