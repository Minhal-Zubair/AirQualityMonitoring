# AirPulse source logging backend patch

This patch implements persisted collector-cycle telemetry for the Data Sources page.

## Files
- `scripts/produce_air_quality.py`: logs each completed collection/publish cycle and Kafka producer startup failures.
- `spark/jobs/m11_persistence.py`: creates the source_logs table idempotently without changing existing records.
- `backend/app/repositories/sqlite.py`: reads source log history and aggregate counts.
- `backend/app/services/dashboard.py`: exposes persisted source telemetry through the existing `/api/v1/sources` endpoint.
- `frontend/src/api/client.ts`: adds typed source-log response definitions.
- `frontend/src/pages/SourcesPage.tsx`: displays real collection history and metrics, refreshes every 15 seconds.
- `frontend/src/styles/m18.css`: telemetry layout styles.
- `backend/tests/test_sources_logging.py`: source endpoint tests.

## Apply
1. Stop the running AirPulse services (collector, M11, backend and frontend).
2. Extract this ZIP into the existing `airpulse-pakistan` project root and replace matching files.
3. Do not delete `data/airpulse.db`; existing records and batches are preserved.
4. Restart the project using `./scripts/start_airpulse.sh` from the project root.
5. Keep the collector running for at least one completed collection cycle (default 300 seconds).
6. Open Data Sources and press Refresh, or wait for its 15-second refresh.

The table is created automatically by the updated collector and by M11 initialization. Existing databases are upgraded in place using `CREATE TABLE IF NOT EXISTS`; no observation data is dropped.

## Metric meanings and limits
- Success rate = successful collection cycles / all logged collection cycles.
- Partial cycles are counted separately and excluded from the successful numerator.
- Kafka acknowledgements count successful producer acknowledgements only. They do not prove Spark processing or SQLite persistence.
- Records collected are records returned by the provider collector; not a count of unique newly stored DB records.
- A missing table before the updated collector/M11 starts means no telemetry has been initialized yet. Historical cycles cannot be reconstructed retroactively.
- Provider is Open-Meteo/CAMS modelled data, not ground-sensor measurements.
- Polling interval is the configured request interval; it does not guarantee provider observation timestamps change every 5 minutes.

## Verification performed in this environment
- Python syntax checks: 4 modified Python files passed.
- Backend tests: 131 passed, 2 skipped.
- Added API tests verify persisted source telemetry and safe handling of a missing table.
- Frontend typecheck/build was not run in this environment. Run `npm run typecheck` and `npm run build` locally after applying.
