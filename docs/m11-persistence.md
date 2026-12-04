# M11 — SQLite and Parquet Persistence

## Pipeline boundary
M11 subscribes to `air-quality-processed` (M8 canonical records) and
`air-quality-alerts` (M10 configured alert events). It is a downstream sink:
it does not write to Kafka and does not modify M8/M10 topics.

## Storage responsibilities
- SQLite `records`: recent/queryable canonical and alert payloads.
- SQLite `processed_batches`: completed micro-batch ledger.
- Parquet: analytical history, one deterministic directory per Spark batch,
  partitioned by Kafka topic.

## Identity and deduplication
Canonical messages use `record_id`; alerts use `alert_id`. The value is stored
in the common SQLite `record_id` column. The primary key `(topic, record_id)`
allows an updated observation with the same identity to replace the previous
row instead of creating a duplicate. Batch completion is unique on
`(query_name, batch_id)`.

## Failure/retry ordering
1. Check the SQLite batch ledger.
2. Write Parquet to `batch_id=<id>` using overwrite mode.
3. Upsert rows and insert the batch ledger entry in one SQLite transaction.
4. Spark commits its streaming checkpoint after foreachBatch returns.

This ordering makes a retry overwrite the same Parquet batch path if the
SQLite commit did not happen. If SQLite did commit but Spark checkpoint
commit did not, the ledger makes the retry a no-op. SQLite and Parquet are
not one atomic distributed transaction; use one active query per storage
directory and back up both stores together.

## Validation
Run `python -m unittest spark.tests.test_m11_persistence -v`.
Then verify with a live Kafka broker and restart the query using the same
checkpoint directory. Confirm records in SQLite and Parquet before declaring
end-to-end acceptance.
