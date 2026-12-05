# AirPulse live Spark telemetry patch

This patch adds read-only live Spark job/stage/task counters and Structured Streaming micro-batch progress to the PDC Performance page. The apply script also bootstraps the repository root into each job process because the jobs are launched by file path.

## Included
- `spark/telemetry.py`: polls each running Structured Streaming query's `lastProgress` and `status` into `data/telemetry/*.json` using atomic writes.
- `backend/app/services/spark_telemetry.py`: reads the progress snapshots and Spark UI REST endpoints.
- `scripts/apply_live_spark_telemetry_patch.py`: idempotently patches the three existing Spark jobs and adds the API route.
- Frontend API/page updates: polls `/api/v1/spark-telemetry` every five seconds and renders actual returned values.

## Merge and apply
1. Extract this ZIP into the existing project root, preserving folder structure and overwriting the two frontend files when prompted.
2. From WSL, in the project root, run:
   ```bash
   .venv/bin/python scripts/apply_live_spark_telemetry_patch.py
   ```
3. Re-run the apply script after merging an updated patch if the jobs previously failed with `ModuleNotFoundError: No module named 'spark'`; the corrected script repairs the import bootstrap idempotently. Then restart only M8, M10, M11 and the backend. Do not delete the database, Kafka data, or checkpoint directories.

Suggested controlled restart (project root):
```bash
for name in m8_streaming m10_windows m11_persistence; do
  if [ -f "run/$name.pid" ]; then kill "$(cat "run/$name.pid")" 2>/dev/null || true; rm -f "run/$name.pid"; fi
done
if [ -f run/backend.pid ]; then kill "$(cat run/backend.pid)" 2>/dev/null || true; rm -f run/backend.pid; fi
./scripts/start_airpulse.sh
```

The startup script may need a moment to bring the processes back. Verify:
```bash
curl -s http://localhost:4040/api/v1/applications
curl -s http://localhost:4041/api/v1/applications
curl -s http://localhost:4042/api/v1/applications
curl -s http://localhost:8000/api/v1/spark-telemetry
```

Expected ports: M8 4040, M10 4041, M11 4042. `spark.port.maxRetries=0` prevents silently shifting to a different port. If a port is occupied, that Spark process will fail to start; inspect `logs/m8_streaming.log`, `logs/m10_windows.log`, or `logs/m11_persistence.log`.

## Important
- No checkpoint path, Kafka offset, database row, or Parquet data is reset by this patch.
- Missing metrics display as `N/A`; the patch does not manufacture zeroes.
- Spark UI counters are based on the live Spark UI REST API. Micro-batch metrics are based on each query's `lastProgress` snapshot.
- On first start, micro-batch fields remain unavailable until the first batch completes and Spark reports progress.
- The collector, Kafka broker, and frontend do not need to be reset. Vite should hot-reload the updated page; restart the backend so the new route is registered.
