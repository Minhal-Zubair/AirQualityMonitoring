# AirPulse Pakistan — M20: PDC Performance & System Health

This is an overlay ZIP for the existing M18/M19 repository. Extract it into the project root and merge/replace the included paths. It adds two dashboard pages and makes the existing `/api/v1/pdc` and `/api/v1/system` contracts evidence-backed.

## What it adds

- **PDC Performance:** reads actual `data/benchmarks/m19-*/summary.json` files through `GET /api/v1/pdc`; shows run count, fixture row count, sequential baseline, Spark partition timing, throughput, speedup, efficiency, environment, and recorded limitations.
- **System Health:** calls `GET /api/v1/system`; shows API request availability and the repository's database probe. Kafka, Spark, collector and WebSocket remain `Unknown` because no live probes/heartbeats are configured.
- 15-second UI refresh for the system-health snapshot; this is only a UI poll interval, not a claim about provider update frequency.
- Backend tests for artifact discovery, empty artifact behavior, and conservative health status.

## Important honesty rules

- M19 benchmark input is a deterministic test fixture, **not real air-quality observations**.
- A Spark run's saved summary does not establish current Spark job/stage/task or streaming-query status. Those live telemetry values are shown as unavailable.
- No Kafka, Spark, collector or active WebSocket status is inferred from API/database availability.
- If no valid summary artifact exists, the PDC page shows an empty state rather than sample/demo numbers.

## Merge

From Windows PowerShell, extract the ZIP into the existing `airpulse-pakistan` project directory and choose **Replace files** for the included paths. The ZIP does not include or replace M15–M18 pages, global CSS, package files, lockfiles, or M19 benchmark evidence.

## Verify backend (WSL Ubuntu)

From project root:

```bash
source .venv/bin/activate
python -m pytest backend/tests/test_observability.py -q
python -m pytest backend/tests -q
```

## Verify frontend (WSL Ubuntu)

```bash
cd frontend
npm run typecheck
npm run build
```

## Run

Start the backend and frontend using the project's existing M12/M14 commands. In the dashboard sidebar, open **PDC Performance** and **System Health**.

## API contracts

- `GET /api/v1/pdc` returns valid M19 summary artifacts newest-first, with `benchmark_artifacts_available`, `items`, `latest_run_id`, and a provenance note.
- `GET /api/v1/system` returns `components`, `details`, `observed_at_utc`, and a note explaining unknown states.

No new dependencies are required.
