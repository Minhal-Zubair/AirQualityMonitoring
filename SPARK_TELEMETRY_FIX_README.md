# AirPulse Live Spark Telemetry Fix

## What this patch fixes
- PySpark progress may be a Python dictionary. The old poller converted it with `str()`, producing single-quoted Python text in `progress_raw`.
- The poller now preserves dictionaries as structured JSON.
- Backend reads both the new structured format and legacy `progress_raw` values, so existing telemetry files become readable immediately.
- Spark UI REST timeout is increased from 1.2 to 2.8 seconds to reduce intermittent false-unavailable results.

## Files
- `spark/telemetry.py`
- `backend/app/services/spark_telemetry.py`
- `backend/tests/test_spark_telemetry.py`

## Apply
Extract this ZIP into the AirPulse project root and overwrite matching files.

## Verify
From the project root:

```bash
.venv/bin/python -m pytest backend/tests/test_spark_telemetry.py -q
.venv/bin/python -m pytest backend/tests -q
```

Then restart only the backend and M8/M10/M11 streaming processes using the project's normal startup procedure so the updated poller code is loaded. Do not delete `data/airpulse.db`, Kafka data, Spark checkpoints, or `data/parquet`.

After restart:

```bash
curl -sS --max-time 20 http://127.0.0.1:8000/api/v1/spark-telemetry
```

Expected: each stream with a saved progress snapshot has numeric `batch_id`, `num_input_rows`, and duration fields where Spark supplied them. A batch with zero input rows is a valid observed batch, not an error.

This patch does not modify database contents, Kafka offsets, checkpoints, or parquet data.
