# AirPulse Pakistan — M11 Persistence Module

This is a standalone M11 patch for the existing AirQualityMonitoring repository.
Extract it at the repository root. It does not replace M7–M10.

## Scope
- Consume canonical records from `air-quality-processed` and alert events from `air-quality-alerts`.
- Store recent/queryable records and batch metadata in SQLite.
- Store analytical history as Parquet, organized by deterministic micro-batch and topic.
- Use stable `record_id` (canonical records) or `alert_id` (alerts) for SQLite upserts.
- Record completed Spark batch IDs in SQLite to make retries idempotent.
- Keep Parquet batch paths deterministic; retrying a batch overwrites that batch's output path.

## Requirements
- Python 3.11
- Java 17
- PySpark 3.5.8
- Existing Kafka broker at `localhost:9092`
- Existing topics: `air-quality-processed`, `air-quality-alerts`

## Run tests
```bash
python -m py_compile spark/jobs/m11_persistence.py
python -m unittest spark.tests.test_m11_persistence -v
```

## Run the streaming persistence job
Start Kafka and M8/M10 as required by your pipeline, then:
```bash
spark-submit \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m11_persistence.py
```

Optional paths:
```bash
spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m11_persistence.py \
  --sqlite-path data/airpulse.db \
  --parquet-path data/parquet \
  --checkpoint-path data/checkpoints/m11_persistence
```

## Data layout
SQLite:
- `records`: latest row per `(topic, record_id)`, with JSON payload and query columns.
- `processed_batches`: completed Spark micro-batches, unique by query name and batch ID.
- indexes on event time, city, pollutant, topic, and batch lookup.

Parquet:
- `batch_id=<id>/topic=<topic>/...`
- Each batch is written to a deterministic path in overwrite mode. Do not manually edit
  these batch directories while the stream is running.

## Delivery and limitations
SQLite writes are transactional and use `INSERT ... ON CONFLICT DO UPDATE`.
A micro-batch is skipped if its `(query_name, batch_id)` is already recorded.
Parquet is written before the SQLite transaction is committed. If a process fails
before the SQLite commit, Spark can retry and overwrite the same deterministic
Parquet batch path. If the SQLite commit succeeds but Spark has not committed its
checkpoint, the retry is skipped because the batch manifest already exists.

This design provides idempotent application-level persistence for a single
checkpoint/query identity. It is not a distributed transaction between SQLite
and the filesystem. Do not run two independent M11 queries against the same
storage paths at the same time. Back up SQLite and Parquet together.

## Verification status
The included tests verify helper-level SQLite behavior and Parquet layout locally.
A live Kafka run, checkpoint recovery, and full end-to-end ingestion must still
be verified on the target laptop before claiming runtime completion.
